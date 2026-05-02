# Podcast Episode Finder

Searches Apple Podcasts' global directory for shows matching a keyword, then pulls each show's RSS feed and returns **only episodes published today**. Results are saved to a CSV.

This works across Spotify, YouTube Music, Buzzsprout, etc. because virtually every podcast on those platforms is also indexed in the Apple Podcasts directory and publishes via RSS — RSS is the underlying source for all of them.

## Setup

1. Make sure Python 3.9+ is installed (`python --version`)
2. Install the one dependency:

```bash
pip install requests
```

That's it. No API keys needed.

## Usage

```bash
# Basic — search for "AI" podcasts, check today's episodes (UTC)
python podcast_finder.py "AI"

# With your local timezone (recommended)
python podcast_finder.py "startups" --timezone Africa/Lagos

# Check more shows (default 50, max 200)
python podcast_finder.py "true crime" --limit 200 --timezone America/New_York
```

## Output

A CSV file is saved in the current folder, named like:

```
results_AI_2026-05-01.csv
```

Columns:

- `show` — podcast name
- `episode_title`
- `published_local` — publish time in your timezone
- `episode_url`
- `audio_url` — direct MP3 link
- `description` — first 300 chars
- `feed_url`

## Running on GitHub

To run this manually from a GitHub repo:

1. Push `podcast_finder.py` and a `requirements.txt` containing `requests` to your repo
2. Add the workflow file `.github/workflows/run.yml` (see below)
3. Go to the **Actions** tab → select the workflow → click **Run workflow**, enter your keyword, and download the CSV from the run's artifacts

```yaml
name: Find Today's Podcasts

on:
  workflow_dispatch:
    inputs:
      keyword:
        description: 'Search keyword (e.g. AI, startups)'
        required: true
        default: 'AI'
      timezone:
        description: 'Your timezone'
        required: false
        default: 'UTC'

jobs:
  run:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install requests
      - run: python podcast_finder.py "${{ github.event.inputs.keyword }}" --timezone "${{ github.event.inputs.timezone }}"
      - uses: actions/upload-artifact@v4
        with:
          name: podcast-results
          path: results_*.csv
```

## Notes & Limitations

- "Today" is determined by the timezone you pass. Default is UTC.
- iTunes caps search results at 200 shows per query. For broad keywords you'll only see the top 200 most-relevant shows.
- Some podcasts publish without proper `pubDate` fields and will be skipped.
- The script sleeps 0.15s between feed fetches to be polite to RSS hosts.
