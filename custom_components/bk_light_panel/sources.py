"""Where the plane screens get their aircraft from. No Home Assistant imports.

- receiver: your own readsb / dump1090 / tar1090 aircraft.json (address given
  in the action, admin users and automations only);
- adsb.lol, adsb.fi, airplanes.live: free community networks with a "near a
  point" query; their replies use the same fields as aircraft.json;
- OpenSky Network: state vectors in a box around home, optionally signed in
  with an API client (OAuth2 client credentials).

Every network address is fixed here, so nobody can point Home Assistant at
another (internal) address through the community or OpenSky sources. Home is
sent rounded to 0.01 degree (about 1 km); exact distances are worked out
locally from the precise position.
"""

from __future__ import annotations

import math
import time
from typing import Any

RECEIVER = "receiver"
ADSB_LOL = "adsb_lol"
ADSB_FI = "adsb_fi"
AIRPLANES_LIVE = "airplanes_live"
OPENSKY = "opensky"
SOURCES = (RECEIVER, ADSB_LOL, ADSB_FI, AIRPLANES_LIVE, OPENSKY)

# name, credit line (licence / terms) and the "near a point" address
COMMUNITY: dict[str, tuple[str, str, str]] = {
    ADSB_LOL: (
        "adsb.lol",
        "Data: adsb.lol, Open Database License (ODbL)",
        "https://api.adsb.lol/v2/lat/{lat}/lon/{lon}/dist/{nm}",
    ),
    ADSB_FI: (
        "adsb.fi",
        "Data: adsb.fi open data (personal, non-commercial use)",
        "https://opendata.adsb.fi/api/v2/lat/{lat}/lon/{lon}/dist/{nm}",
    ),
    AIRPLANES_LIVE: (
        "airplanes.live",
        "Data: airplanes.live (non-commercial use)",
        "https://api.airplanes.live/v2/point/{lat}/{lon}/{nm}",
    ),
}
OPENSKY_NAME = "OpenSky Network"
OPENSKY_CREDIT = "Data: The OpenSky Network (non-commercial use)"
OPENSKY_TOKEN_URL = (
    "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token"
)
OPENSKY_STATES_URL = "https://opensky-network.org/api/states/all"

# How long one reply is reused. The community networks ask for at most about one
# request a second; OpenSky counts credits per day (1 per small box): about 1,440
# a day signed in (4,000 allowed), 360 without an account (400 allowed).
CACHE_SECONDS = {ADSB_LOL: 10, ADSB_FI: 10, AIRPLANES_LIVE: 10}
OPENSKY_CACHE_SECONDS = 60
OPENSKY_ANONYMOUS_CACHE_SECONDS = 240

MAX_NM = 250  # the community networks answer up to 250 nautical miles
ROUND_MARGIN_KM = 2.0  # covers the rounding of home to 0.01 degree
KM_PER_DEG = 111.32
METRES_PER_FOOT = 0.3048
MS_TO_KNOTS = 1.943844


def source_name(source: str) -> str:
    if source in COMMUNITY:
        return COMMUNITY[source][0]
    if source == OPENSKY:
        return OPENSKY_NAME
    return "own receiver"


def source_credit(source: str) -> str | None:
    if source in COMMUNITY:
        return COMMUNITY[source][1]
    if source == OPENSKY:
        return OPENSKY_CREDIT
    return None


def rounded_home(lat: float, lon: float) -> tuple[float, float]:
    """Home as sent to a network: 0.01 degree, about 1 km."""
    return round(lat, 2), round(lon, 2)


def community_url(source: str, lat: float, lon: float, max_km: float) -> str:
    """'Aircraft near a point' address, home rounded, radius in nautical miles."""
    rlat, rlon = rounded_home(lat, lon)
    nm = min(MAX_NM, max(1, math.ceil((max_km + ROUND_MARGIN_KM) / 1.852)))
    return COMMUNITY[source][2].format(lat=f"{rlat:.2f}", lon=f"{rlon:.2f}", nm=nm)


def opensky_box(lat: float, lon: float, max_km: float) -> dict[str, str]:
    """Bounding box around (rounded) home that holds the whole circle."""
    rlat, rlon = rounded_home(lat, lon)
    km = max_km + ROUND_MARGIN_KM
    dlat = km / KM_PER_DEG
    dlon = km / (KM_PER_DEG * max(0.05, math.cos(math.radians(rlat))))
    return {
        "lamin": f"{max(-90.0, rlat - dlat):.3f}",
        "lamax": f"{min(90.0, rlat + dlat):.3f}",
        "lomin": f"{max(-180.0, rlon - dlon):.3f}",
        "lomax": f"{min(180.0, rlon + dlon):.3f}",
    }


def opensky_credits(box: dict[str, str]) -> int:
    """Credits one /states/all request costs for this box (OpenSky's table)."""
    area = (float(box["lamax"]) - float(box["lamin"])) * (float(box["lomax"]) - float(box["lomin"]))
    return 1 if area <= 25 else 2 if area <= 100 else 3 if area <= 400 else 4


def _opensky_aircraft(data: dict[str, Any]) -> list[dict[str, Any]]:
    """OpenSky state vectors as aircraft.json-style entries (feet, knots)."""
    now = data.get("time") or time.time()
    planes: list[dict[str, Any]] = []
    for s in data.get("states") or []:
        if not isinstance(s, list) or len(s) < 11:
            continue
        lon, lat = s[5], s[6]
        if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            continue
        entry: dict[str, Any] = {
            "hex": str(s[0] or "").lower(),
            "flight": s[1] or "",
            "lat": lat,
            "lon": lon,
        }
        if isinstance(s[3], (int, float)):
            entry["seen_pos"] = max(0.0, now - s[3])
        if s[8]:
            entry["alt_baro"] = "ground"
        elif isinstance(s[7], (int, float)):
            entry["alt_baro"] = s[7] / METRES_PER_FOOT
        if len(s) > 13 and isinstance(s[13], (int, float)) and not s[8]:
            entry["alt_geom"] = s[13] / METRES_PER_FOOT
        if isinstance(s[9], (int, float)):
            entry["gs"] = s[9] * MS_TO_KNOTS
        if isinstance(s[10], (int, float)):
            entry["track"] = s[10]
        planes.append(entry)
    return planes


def normalise(source: str, data: Any) -> dict[str, list[dict[str, Any]]]:
    """Any source's reply as {"aircraft": [...]} in aircraft.json fields."""
    if not isinstance(data, dict):
        return {"aircraft": []}
    if source == OPENSKY:
        return {"aircraft": _opensky_aircraft(data)}
    planes = data.get("aircraft")
    if planes is None:
        planes = data.get("ac")  # the community networks' v2 replies
    return {"aircraft": [p for p in planes or [] if isinstance(p, dict)]}
