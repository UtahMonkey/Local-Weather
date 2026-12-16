#!/usr/bin/env python3
"""Render a 1236x1648 grayscale weather image for a Kindle Paperwhite 5 (11th gen).

Data: Open-Meteo (no API key). Icons: Erik Flowers' Weather Icons font.

Usage:
    LAT=40.0 LON=-82.0 python generate_weather.py --out site/weather.png
    python generate_weather.py --demo --out preview.png     # fake data, no network
"""
import argparse
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------- config
W, H = 1236, 1648
MARGIN = 40
TZ_NAME = os.environ.get("TZ_NAME", "America/New_York")
TZ = ZoneInfo(TZ_NAME)

HERE = Path(__file__).parent
ICON_FONT_PATH = HERE / "fonts" / "weathericons-regular-webfont.ttf"
TEXT_FONT_CANDIDATES = [
    HERE / "fonts" / "text-bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]
TEXT_FONT = None  # resolved in main()

BLACK, GRAY, WHITE = 0, 90, 255

# Vertical bands (top, bottom). They add up to exactly 1648.
HEADER = (0, 130)
HERO = (130, 620)
TODAY = (620, 790)
HOURS = (790, 1070)
DAYS = (1070, 1520)
FOOTER = (1520, 1648)

# ------------------------------------------------- Weather Icons codepoints
# Verify against the font's cheat sheet if any icon looks wrong.
ICON = {
    "clear_day": 0xF00D,
    "clear_night": 0xF02E,
    "partly_day": 0xF002,
    "partly_night": 0xF086,
    "cloudy": 0xF013,
    "fog": 0xF014,
    "drizzle": 0xF01C,
    "showers": 0xF01A,
    "rain": 0xF019,
    "snow": 0xF01B,
    "sleet": 0xF0B5,
    "thunder": 0xF01E,
    "sunrise": 0xF051,
    "sunset": 0xF052,
}

SNOW_CODES = {71, 73, 75, 77, 85, 86}
SLEET_CODES = {56, 57, 66, 67}

LABELS = {
    0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Freezing fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    56: "Freezing drizzle", 57: "Freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    66: "Freezing rain", 67: "Freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Light showers", 81: "Showers", 82: "Heavy showers",
    85: "Snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm, hail", 99: "Thunderstorm, hail",
}


def wmo_to_icon(code, is_day):
    if code in (0, 1):
        return "clear_day" if is_day else "clear_night"
    if code == 2:
        return "partly_day" if is_day else "partly_night"
    if code == 3:
        return "cloudy"
    if code in (45, 48):
        return "fog"
    if code in (51, 53, 55):
        return "drizzle"
    if code in SLEET_CODES:
        return "sleet"
    if code in (61, 63, 65):
        return "rain"
    if code in (80, 81, 82):
        return "showers"
    if code in SNOW_CODES:
        return "snow"
    if code in (95, 96, 99):
        return "thunder"
    return "cloudy"


def precip_word(code):
    if code in SNOW_CODES:
        return "Snow"
    if code in SLEET_CODES:
        return "Ice"
    return "Rain"


# ---------------------------------------------------------------- data
def fetch(lat, lon):
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,apparent_temperature,weather_code,is_day",
        "hourly": "temperature_2m,weather_code,is_day",
        "daily": ("weather_code,temperature_2m_max,temperature_2m_min,"
                  "precipitation_probability_max,sunrise,sunset"),
        "temperature_unit": "fahrenheit",
        "timezone": TZ_NAME,
        "forecast_days": 7,
    }
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "kindle-weather/1.0"})
    last_err = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:  # network hiccup: retry a couple of times
            last_err = e
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"Open-Meteo request failed: {last_err}")


def demo_data():
    now = datetime.now(TZ)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    hours = [midnight + timedelta(hours=i) for i in range(7 * 24)]
    codes = [71, 73, 3, 2, 0, 61, 95]
    days = [midnight + timedelta(days=i) for i in range(7)]
    return {
        "current": {
            "time": now.strftime("%Y-%m-%dT%H:%M"),
            "temperature_2m": 34.2,
            "apparent_temperature": 24.6,
            "weather_code": 71,
            "is_day": 1 if 7 <= now.hour < 17 else 0,
        },
        "hourly": {
            "time": [h.strftime("%Y-%m-%dT%H:%M") for h in hours],
            "temperature_2m": [30 + 8 * math.sin((h.hour - 9) / 24 * 2 * math.pi) for h in hours],
            "weather_code": [codes[(i // 6) % len(codes)] for i in range(len(hours))],
            "is_day": [1 if 7 <= h.hour < 17 else 0 for h in hours],
        },
        "daily": {
            "time": [d.strftime("%Y-%m-%d") for d in days],
            "weather_code": [71, 73, 3, 2, 0, 61, 95],
            "temperature_2m_max": [38, 36, 33, 41, 45, 50, 44],
            "temperature_2m_min": [27, 25, 22, 28, 31, 38, 36],
            "precipitation_probability_max": [70, 20, 5, 10, 0, 60, 85],
            "sunrise": [d.strftime("%Y-%m-%dT07:42") for d in days],
            "sunset": [d.strftime("%Y-%m-%dT17:08") for d in days],
        },
    }


# ------------------------------------------------------------- helpers
def parse(s):
    """Open-Meteo returns local, timezone-less ISO strings when `timezone` is set."""
    return datetime.fromisoformat(s).replace(tzinfo=TZ)


def fmt_time(dt):
    return f"{dt.hour % 12 or 12}:{dt.minute:02d}{'a' if dt.hour < 12 else 'p'}"


def hour_label(dt):
    return f"{dt.hour % 12 or 12}{'a' if dt.hour < 12 else 'p'}"


@lru_cache(maxsize=None)
def font(path, size):
    return ImageFont.truetype(str(path), size)


def tf(size):
    return font(TEXT_FONT, size)


def put_text(d, xy, s, size, fill=BLACK, anchor="mm"):
    d.text(xy, s, font=tf(size), fill=fill, anchor=anchor)


def put_icon(d, xy, name, size, fill=BLACK):
    if ICON_FONT_PATH.exists():
        d.text(xy, chr(ICON[name]), font=font(ICON_FONT_PATH, size), fill=fill, anchor="mm")
    else:  # demo placeholder so layout can be previewed without the icon font
        x, y = xy
        r = size // 2
        d.rectangle((x - r, y - r, x + r, y + r), outline=fill, width=4)
        put_text(d, xy, name.split("_")[0][:5], max(16, size // 5), fill)


def put_icon_boxed(d, xy, name, size, box, fill=BLACK):
    """Draw an icon centred on its visible shape, shrunk if needed to fit in box=(w, h).

    The icon font's glyphs sit at different heights (sun rays above, rain below),
    so centring on the font's em box lets some of them hit nearby text."""
    if not ICON_FONT_PATH.exists():
        return put_icon(d, xy, name, size, fill)
    ch = chr(ICON[name])
    l, t, r, b = font(ICON_FONT_PATH, size).getbbox(ch, anchor="mm")
    scale = min(1.0, box[0] / (r - l), box[1] / (b - t))
    if scale < 1.0:
        size = int(size * scale)
        l, t, r, b = font(ICON_FONT_PATH, size).getbbox(ch, anchor="mm")
    x = xy[0] - (l + r) / 2
    y = xy[1] - (t + b) / 2
    d.text((x, y), ch, font=font(ICON_FONT_PATH, size), fill=fill, anchor="mm")


def rule(d, y):
    d.rectangle((MARGIN, y - 2, W - MARGIN, y + 2), fill=BLACK)


# -------------------------------------------------------------- render
def render(data):
    cur, hourly, daily = data["current"], data["hourly"], data["daily"]
    now = datetime.now(TZ)
    cur_time = parse(cur["time"])

    # index of today in the daily arrays
    d0 = next(i for i, t in enumerate(daily["time"]) if t == cur_time.strftime("%Y-%m-%d"))

    # index of the current hour in the hourly arrays
    hour_times = [parse(t) for t in hourly["time"]]
    h0 = next(i for i, t in enumerate(hour_times) if t >= cur_time.replace(minute=0))

    img = Image.new("L", (W, H), WHITE)  # 8-bit grayscale, no alpha
    d = ImageDraw.Draw(img)

    # ---- header: date + updated time
    mid = (HEADER[0] + HEADER[1]) // 2
    put_text(d, (MARGIN, mid), f"{now:%a, %b} {now.day}", 56, anchor="lm")
    put_text(d, (W - MARGIN, mid), f"Updated {fmt_time(now)}", 44, GRAY, anchor="rm")
    rule(d, HEADER[1])

    # ---- hero: icon + huge temp + condition (+ feels like when it differs)
    temp = round(cur["temperature_2m"])
    feels = round(cur["apparent_temperature"])
    # icon lives between the header rule (130) and the condition label (~445)
    put_icon_boxed(d, (310, 290), wmo_to_icon(cur["weather_code"], cur["is_day"]), 270, (380, 270))
    put_text(d, (850, 300), f"{temp}°", 270)
    put_text(d, (W // 2, 480), LABELS.get(cur["weather_code"], ""), 64)
    if abs(feels - temp) >= 5:
        put_text(d, (W // 2, 555), f"Feels like {feels}°", 44, GRAY)
    rule(d, HERO[1])

    # ---- today: high / low / precip chance
    hi = round(daily["temperature_2m_max"][d0])
    lo = round(daily["temperature_2m_min"][d0])
    parts = f"H {hi}°   L {lo}°"
    prob = daily["precipitation_probability_max"][d0]
    if prob is not None:
        parts += f"   {precip_word(daily['weather_code'][d0])} {round(prob)}%"
    put_text(d, (W // 2, (TODAY[0] + TODAY[1]) // 2), parts, 64)
    rule(d, TODAY[1])

    # ---- hour blocks: now, +3h, +6h, +9h, +12h
    col_w = (W - 2 * MARGIN) / 5
    for k in range(5):
        i = h0 + 3 * k
        if i >= len(hour_times):
            break
        x = MARGIN + col_w * (k + 0.5)
        label = "now" if k == 0 else hour_label(hour_times[i])
        put_text(d, (x, HOURS[0] + 40), label, 44, GRAY)
        put_icon(d, (x, HOURS[0] + 135), wmo_to_icon(hourly["weather_code"][i], hourly["is_day"][i]), 100)
        put_text(d, (x, HOURS[0] + 225), f"{round(hourly['temperature_2m'][i])}°", 60)
    rule(d, HOURS[1])

    # ---- 5-day rows
    row_h = (DAYS[1] - DAYS[0]) // 5
    for n in range(5):
        i = d0 + 1 + n
        y = DAYS[0] + row_h * n + row_h // 2
        name = datetime.strptime(daily["time"][i], "%Y-%m-%d").strftime("%a")
        put_text(d, (MARGIN, y), name, 56, anchor="lm")
        put_icon(d, (330, y), wmo_to_icon(daily["weather_code"][i], True), 72)
        hi_s = f"{round(daily['temperature_2m_max'][i])}°"
        put_text(d, (470, y), hi_s, 56, anchor="lm")
        hi_w = d.textlength(hi_s, font=tf(56))
        put_text(d, (470 + hi_w, y), f" / {round(daily['temperature_2m_min'][i])}°", 56, GRAY, anchor="lm")
        p = daily["precipitation_probability_max"][i]
        if p is not None:
            put_text(d, (W - MARGIN, y), f"{round(p)}%", 56, anchor="rm")
    rule(d, DAYS[1])

    # ---- footer: sunrise / sunset (tomorrow's once today's sunset has passed)
    d_sun = d0
    if cur_time > parse(daily["sunset"][d0]):
        d_sun = d0 + 1
    sunrise = parse(daily["sunrise"][d_sun])
    sunset = parse(daily["sunset"][d_sun])
    y = (FOOTER[0] + FOOTER[1]) // 2
    put_icon(d, (250, y), "sunrise", 70)
    put_text(d, (320, y), fmt_time(sunrise), 56, anchor="lm")
    put_icon(d, (750, y), "sunset", 70)
    put_text(d, (820, y), fmt_time(sunset), 56, anchor="lm")

    return img


def find_text_font():
    for c in TEXT_FONT_CANDIDATES:
        if Path(c).exists():
            return str(c)
    sys.exit("No bold text font found. Put a bold .ttf at fonts/text-bold.ttf")


def main():
    global TEXT_FONT
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="site/weather.png")
    ap.add_argument("--demo", action="store_true", help="use fake data (no network, no secrets)")
    args = ap.parse_args()

    TEXT_FONT = find_text_font()

    if args.demo:
        data = demo_data()
    else:
        if not ICON_FONT_PATH.exists():
            sys.exit(f"Missing icon font: {ICON_FONT_PATH}")
        lat, lon = os.environ.get("LAT"), os.environ.get("LON")
        if not lat or not lon:
            sys.exit("Set LAT and LON environment variables.")
        data = fetch(lat, lon)

    img = render(data)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG", optimize=True)
    print(f"Wrote {out} ({img.size[0]}x{img.size[1]}, mode {img.mode})")


if __name__ == "__main__":
    main()
