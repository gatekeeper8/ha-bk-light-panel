# Changelog

## 0.11.0
- **Planes without your own receiver.** `show_nearest_aircraft` has a new `source`:
  your receiver (`url`, as before), **adsb.lol**, **adsb.fi**, **airplanes.live** or the
  **OpenSky Network**. All screens (plane, 64x16 flight board with flags) work the same.
- **Options screen** (admin only, Configure on the integration): the default source,
  and an optional OpenSky API client (OAuth2 client credentials, checked on save).
- Each network is reached only at its own fixed address; home is sent rounded to
  about 1 km, distances are worked out locally. Replies are reused for 10 s
  (community), 60 s (OpenSky signed in) or 4 min (OpenSky without an account, to stay
  within its 400 daily credits). OpenSky's sign-in token is reused until it expires,
  renewed once on a 401, and after a 429 nothing is sent until OpenSky's wait is over.
- The response now names the `source` and its licence or terms (`credit`).
- `url` is optional now (needed only for your own receiver).
- Example packages: helper "LED panel - plane source" to pick the source.
- README: new section "Aircraft data sources".

## 0.10.6
Fixes from the HACS review.

- **Security: no fetching of user-chosen addresses by non-admins.**
  `show_nearest_aircraft` fetches the `url` it is given and returns the data or the
  error text, so a non-admin account could use it to probe devices and ports on the
  internal network. It is now an admin action (`async_register_admin_service`):
  admin users and automations started by their own triggers (no user) keep working,
  other users get "Unauthorized".
- **Security: `show_aurora` takes no address.** The `url` and `nowcast_url` fields are
  gone; it always uses NOAA's Kp forecast and OVATION nowcast addresses. Automations
  that passed either field must drop it (the defaults were NOAA's anyway).
- **No heavy work on the event loop.** The OVATION lookup (about 65,000 grid points)
  now runs in the executor, and only once per downloaded dataset and position, not
  on every call. Plane selection and the flight-board slide are drawn in the
  executor too, like every other screen.
- README: HACS installation starts with searching in HACS; new Security section.
- Test: a source check that keeps these fixed.

## 0.10.5
- Brand icon: the integration now ships its own icon (`brand/icon.png`, `icon@2x.png`),
  shown on the integrations page and in HACS from Home Assistant 2026.3. Drawn from the
  integration's own flip-clock face.
- GitHub checks: the HACS action now runs every check, brands included (needed for the
  HACS default store).

## 0.10.4
- Example packages: the 32x32 and 64x16 panels now show the same colours. A new template
  sensor, `sensor.led_panel_colours` (in `led_panel.yaml`), works out the temperature and
  PM2.5 colours once and both panels read it. Before, the 32x32 drew the temperature in
  one fixed colour and used its own PM scale, so the same reading could be yellow on one
  panel and green on the other.
- The 32x32 temperature now follows the smooth scale (violet-blue in frost to red in
  heat); PM2.5 on both panels follows the EEA bands (green up to 15, yellow 16-50, red
  from 51 µg/m³). Haunted-house mode keeps its own colours.
- README: picture of the 32x32 flip clock redrawn with the shared colours.
- No change to the integration code; the version is bumped so the release matches the
  examples.

## 0.10.3
- A Bluetooth call that never returned could freeze a panel for hours: after a run of
  dropped connections (GATT error 133) through an ESPHome proxy, one call hung while
  holding the panel's lock, so every later picture was silently skipped and the panel
  played its stored safety animation all night. Every GATT write, the notification
  subscription and the disconnect now give up after 10 s; the send then reconnects and
  retries like after any dropped write.

## 0.10.2
- Stored animations (retro screens, safety animation, `play_animation`): a panel can lose a
  stored GIF while the integration still thinks it holds it. Seen on a 64x16 panel: slots
  emptied after other uploads, and switching to an empty slot froze the screen, so the
  retro screens hardly ever appeared. There is no way to read a slot back, so now only the
  upload just made is trusted: a GIF is uploaded again unless it was the very last one.
  The record saved across restarts is no longer used to skip uploads.
- The safety animation is uploaded again when the panel goes back to it after another
  animation, and after every reconnect, so it is really there when the connection drops.
- The stored runner uses every second drawing step (32 frames, 14 KB instead of 27 KB),
  so its upload fits comfortably between two clocks.

## 0.10.1
- 64x16 clock with a date line: the temperature (line 1) and PM (line 2) beside the
  clock are now drawn in the same small font as the date, temperature level with the
  time, PM level with the date, both starting at the same column. The flip cards stay.
- Example 64x16 package: the temperature is coloured on a smooth scale from violet-blue
  (frost) through cyan, green and yellow to orange and red; PM2.5 by the European Air
  Quality Index bands (EEA, hourly): green up to 15, yellow 16-50, red from 51 µg/m³.
- Example 64x16 package: your own 64x16 GIF in the picture rotation (helper "LED panel 2 -
  own GIF", stored in slot 3, uploaded once).
- README: new pictures of the 64x16 screens, the clock colour scales and the stored
  animations (safety ember, terminal, chomper, runner, agent).
- No personal data in examples, docs or tests: the example receiver address is
  `adsb-receiver.local`, the tests use positions around Amsterdam.

## 0.10.0
- **Night mode with the panel's own brightness**: the example packages draw the red
  night clock (and readings, night aurora) at full strength and dim with
  `set_brightness` (the night slider) instead of darkening the pixels, so dim red stays
  readable; at day the panel goes back to 100 %. Both panels. `set_brightness` is sent
  only when the level changes; after a reconnect the wanted brightness (and the
  background playlist) is put back before the next picture, in case the panel was off.
- **Safety animation**: new action `set_safety_animation` stores a calm animation (a
  slowly breathing ember with a few stars, both panel sizes) and makes it the panel's
  playlist, so a dropped connection shows it instead of the phone app's programs.
  `tint` (e.g. red at night) and `style: black` (screen switched off) get their own
  slots (20 / 21 / 22), so switching between them costs only a playlist command. The
  live picture is sent again straight away; each loop starts dark, so the moment the
  panel switches does not flash. Both example packages keep it in step with night mode
  and the screen-off switch.
- **Retro screens from the panel's own memory**: `show_retro` uploads each built-in
  animation once to its own slot (atari 23 … agent 29), then only switches the
  playlist, so the panel animates smoothly with no Bluetooth traffic. Uploads are
  skipped while the slot holds the same GIF (CRC, remembered across restarts; `force:
  true` uploads again). Brightness is applied with the panel's own brightness, so the
  GIF never changes. The next live picture (the clock) takes over as before; the
  playlist and brightness are put back first. If the panel does not confirm a GIF, the
  screen is streamed live (`mode: live`) and that upload is not retried for 6 hours.
  `show_retro` now returns what it did (screen, mode, slot, uploaded).
- Runner animation: the castle ledge is darker, warmer sandstone with mortar lines (it
  showed almost white-pink on the panel).

## 0.9.0
- **Stored animations** (protocol read from the phone app's traffic): `play_animation`
  stores a GIF in one of the panel's slots and the panel plays it by itself, smoothly
  (e.g. 10 frames a second) and also while disconnected, until the next picture. Use a
  built-in animation or your own GIF. `set_playlist` chooses the slots that play in
  turn, `set_brightness` sets the panel's own brightness (full colour when dim).
- Pictures are sent in pieces of at most 244 bytes (one radio packet) instead of
  514: far fewer dropped connections through ESPHome Bluetooth proxies, especially
  with two panels on one proxy.
- Picture pieces stay acknowledged writes. A faster mode without per-piece receipts
  exists (`FAST_WRITES` in `const.py`) but is off: through an ESPHome proxy the
  panels missed pictures and every miss cost a reconnect.
- Wide 64×16 panels (Action ACT1025 / ACT1033): the size is read from the panel's
  handshake and every action picks a matching layout: flip or classic clock with the
  text lines beside it, pictures with the caption beside them, a flight-board line for
  the nearest plane, Kp bars with the peak for the aurora. Text, fill and your own
  images use the full 64×16. Existing 32×32 setups are unchanged.
- New action `show_readings`: temperature, humidity, PM2.5, PM10 and pressure with small
  icons, each coloured by level (2×2 grid on 64×16, four rows on 32×32).
- 64×16 text uses a new rounded 7-pixel font (two lines on the panel); the small font
  only where a text does not fit.
- `transition: slide` for `show_clock` and `show_readings`: the new screen pushes a
  different one out to the left. 64×16 flip cards are smaller with rounder corners.
- New `show_forecast` for both sizes: the weather in a few hours and tomorrow, each
  with its picture, hour or weekday (en / pl) and temperature.
- `show_clock` `date_text`: on 64×16 the clock moves up into a shorter band with a
  date line under it; line 1 is drawn in the clock's own digits level with the time,
  line 2 in the date's font level with the date.
- New 64×16 screens: `show_sky_graph` (24 h temperature from history and the hourly
  forecast, day warm with a sun, night blue with stars), `show_room` (a room's
  temperature and humidity or set point, with a steaming pot), `show_traffic` (network download / upload of the last
  minutes from history, e.g. SNMP sensors of a router), `show_retro` (blue and purple
  8-bit start-up screens, marching aliens, and four game-style animations: a root
  prompt running `rm -rf /*`, a green chomper munching gems in a maze chased by a bat,
  an adventurer long-jumping a gap and an agent fighting a drone, drawn with
  jointed, shaded figures and copper-gradient skies; all original designs). On 64×16 the nearest plane becomes a
  flight board showing the nearest planes in turn (`count`). 64×16 flip cards are 15
  pixels wide, with the digits centred between the pins.
- Example package `examples/led_panel_wide.yaml`: a 64×16 panel as a second clock with
  the date, alternating with the outdoor readings, red at night.

## 0.8.1
- Fix: the panel's stored phone-app animations flashed up briefly every 30th frame
  (every 10 minutes with the night clock). The integration no longer sends the
  "frame validation" command that caused it.

## 0.8.0
- Location-aware aurora: `show_aurora` also returns NOAA's OVATION nowcast for your
  location: chance overhead (`nowcast_local`) and the highest chance just north of you
  (`nowcast_horizon`, what you could see low in the north).
- Example package: the night break-through needs clear skies (Met.no clouds < 70 %) and
  real darkness; the phone notification is skipped when tonight is forecast overcast and
  includes the expected cloud cover.

## 0.7.0
- Night versions of the pictures that show the sun: sunny → moon and stars,
  partly cloudy → crescent moon behind the cloud, summer → moonlit sea.
  Automatic after sunset (`sun.sun`), or `night: true/false` in `show_icon`.

## 0.6.2
- LICENSE is now the plain MIT text, so GitHub and HACS recognise it
  (the Bk-Light-AppBypass credit stays in NOTICE.md and the README).

## 0.6.1
- Captions in English and Polish: follow Home Assistant's language, or `language: en|pl` in `show_icon`.
- README gallery in English, Polish copy in `images/pictures_pl.png`.

## 0.6.0
- Aurora forecast (`show_aurora`) from the NOAA SWPC Kp forecast, old and new data formats.
- Adjustable animation pace (`frame_interval`).
- Stays connected; restores the picture after a dropped connection; identical frames are not re-sent.
- Night tint for the clock.

## 0.4.0
- Flip clock with flip animation.
- Nearest aircraft with the flag of the country of registration.

## 0.3.0
- Smooth graphics (supersampled, gradients, glow), big-digit clock, nearest aircraft from ADS-B.

## 0.2.0
- Built-in weather, moon, season, smog and heating pictures.

## 0.1.0
- First version: text, colours, images over Bluetooth.
