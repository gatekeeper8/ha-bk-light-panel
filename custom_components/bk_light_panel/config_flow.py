"""Config flow: panels are found via Bluetooth, or entered by address."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_ADDRESS,
    CONF_AIRCRAFT_SOURCE,
    CONF_OPENSKY_CLIENT_ID,
    CONF_OPENSKY_CLIENT_SECRET,
    DOMAIN,
)
from .sources import OPENSKY_TOKEN_URL, RECEIVER, SOURCES

_LOGGER = logging.getLogger(__name__)

NAME_PREFIX = "LED_BLE_"
MAC_RE = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$")
MANUAL = "manual"


class BkLightConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a BK-Light panel."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return BkLightOptionsFlow()

    def __init__(self) -> None:
        self._discovery: BluetoothServiceInfoBleak | None = None
        self._found: dict[str, str] = {}

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        await self.async_set_unique_id(discovery_info.address.upper())
        self._abort_if_unique_id_configured()
        self._discovery = discovery_info
        self.context["title_placeholders"] = {"name": discovery_info.name}
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        assert self._discovery is not None
        if user_input is not None:
            return self.async_create_entry(
                title=self._discovery.name,
                data={CONF_ADDRESS: self._discovery.address.upper()},
            )
        self._set_confirm_only()
        return self.async_show_form(
            step_id="bluetooth_confirm",
            description_placeholders={"name": self._discovery.name},
        )

    async def _create(self, address: str, title: str) -> ConfigFlowResult:
        await self.async_set_unique_id(address)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=title, data={CONF_ADDRESS: address})

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            if address == MANUAL:
                return await self.async_step_manual()
            return await self._create(address, self._found.get(address, address))

        configured = self._async_current_ids(include_ignore=False)
        # look at everything HA has heard, not only "connectable" devices:
        # some proxies report the panel's advertisements as non-connectable
        for connectable in (True, False):
            for info in async_discovered_service_info(self.hass, connectable=connectable):
                address = info.address.upper()
                name = info.name or ""
                _LOGGER.debug(
                    "Seen %s %s connectable=%s source=%s", address, name, info.connectable, info.source
                )
                if name.startswith(NAME_PREFIX) and address not in configured:
                    self._found.setdefault(address, name)

        if not self._found:
            return await self.async_step_manual()
        choices = {addr: f"{name} ({addr})" for addr, name in self._found.items()}
        choices[MANUAL] = "Enter the address by hand"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): vol.In(choices)}),
        )

    async def async_step_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip().upper().replace("-", ":")
            if MAC_RE.match(address):
                return await self._create(address, f"{NAME_PREFIX}{address.replace(':', '')[-8:]}")
            errors[CONF_ADDRESS] = "invalid_address"
        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): str}),
            errors=errors,
        )


class BkLightOptionsFlow(OptionsFlow):
    """Plane data source and the OpenSky API client (admin users only)."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            options = {k: v.strip() if isinstance(v, str) else v
                       for k, v in user_input.items() if v not in (None, "")}
            client_id = options.get(CONF_OPENSKY_CLIENT_ID)
            secret = options.get(CONF_OPENSKY_CLIENT_SECRET)
            if bool(client_id) != bool(secret):
                errors["base"] = "opensky_incomplete"
            elif client_id:
                errors.update(await self._check_opensky(client_id, secret))
            if not errors:
                return self.async_create_entry(data=options)

        current = {**self.config_entry.options, **(user_input or {})}
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_AIRCRAFT_SOURCE, default=current.get(CONF_AIRCRAFT_SOURCE, RECEIVER)
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=list(SOURCES),
                        translation_key=CONF_AIRCRAFT_SOURCE,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(
                    CONF_OPENSKY_CLIENT_ID,
                    description={"suggested_value": current.get(CONF_OPENSKY_CLIENT_ID)},
                ): TextSelector(),
                vol.Optional(
                    CONF_OPENSKY_CLIENT_SECRET,
                    description={"suggested_value": current.get(CONF_OPENSKY_CLIENT_SECRET)},
                ): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)

    async def _check_opensky(self, client_id: str, secret: str) -> dict[str, str]:
        """Ask OpenSky for a token once, so a typo shows up here, not as no planes."""
        try:
            async with asyncio.timeout(15):
                response = await async_get_clientsession(self.hass).post(
                    OPENSKY_TOKEN_URL,
                    data={
                        "grant_type": "client_credentials",
                        "client_id": client_id,
                        "client_secret": secret,
                    },
                )
                if response.status in (400, 401, 403):
                    return {"base": "opensky_invalid_auth"}
                response.raise_for_status()
                token = (await response.json(content_type=None) or {}).get("access_token")
        except (TimeoutError, aiohttp.ClientError, ValueError) as err:
            _LOGGER.debug("OpenSky sign-in check failed: %s", type(err).__name__)
            return {"base": "opensky_cannot_connect"}
        return {} if token else {"base": "opensky_invalid_auth"}
