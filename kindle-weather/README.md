# Kindle weather display

Renders a 1236x1648 grayscale PNG (Paperwhite 5 / 11th gen) from Open-Meteo and
publishes it to GitHub Pages. The Kindle just downloads and displays the image.

## 1. Add the icon font (one-time)

The icon font is not included. Download Erik Flowers' Weather Icons from
https://github.com/erikflowers/weather-icons and copy

    font/weathericons-regular-webfont.ttf

into this repo as

    fonts/weathericons-regular-webfont.ttf

Check the license files that come with it (the font is SIL OFL 1.1 as far as I know,
but confirm before publishing the repo) and keep them alongside the font.

## 2. Preview locally

    pip install pillow
    python generate_weather.py --demo --out preview.png

Demo mode uses fake data and needs no network. If an icon looks wrong, the
codepoints are in the `ICON` dict at the top of `generate_weather.py`; compare
them with the cheat sheet on the Weather Icons site.

## 3. Publish on GitHub

1. Create a **public** repo and push this folder (the workflow file must be at
   `.github/workflows/weather.yml`, which is how it is laid out here).
2. Settings > Secrets and variables > Actions: add `WEATHER_LAT` and `WEATHER_LON`
   as secrets so your coordinates aren't in the repo.
3. Settings > Pages: set Source to **GitHub Actions**.
4. Actions tab > "Render weather image" > Run workflow.
5. Your image will be at `https://<user>.github.io/<repo>/weather.png`.

Notes:
- The image is generated every 30 minutes, 24/7. That costs the Kindle nothing; its
  battery is only used when *it* wakes and downloads.
- Cron runs are often 5-20 minutes late. Normal.
- GitHub disables scheduled workflows after 60 days without repo activity. Push a
  small commit every month or so, or re-enable it under the Actions tab.

## 4. Kindle side

Use kindle-dash (https://github.com/pascalw/kindle-dash). Point its image URL at
the PNG above and set its refresh schedule to cover 7:00am through the evening, with
the Kindle sleeping overnight. Check the kindle-dash README for the exact config
file and schedule syntax, since I could not verify it against firmware 5.18.3.
Before wiring up any scheduling, test a manual download and display with `fbink`.

If the download fails over HTTPS, suspect old certificate handling on the Kindle
first.
