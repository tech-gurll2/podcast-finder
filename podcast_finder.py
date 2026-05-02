"""
Podcast Episode Finder
----------------------
Searches the iTunes/Apple Podcasts directory for shows matching a keyword,
then pulls each show's RSS feed and returns ONLY episodes published today.

Usage:
    python podcast_finder.py "AI"
    python podcast_finder.py "startups" --limit 100
    python podcast_finder.py "true crime" --timezone America/New_York

Output:
    A CSV file in the current directory:  results_<keyword>_<date>.csv
"""

import argparse
import csv
import sys
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

import requests

ITUNES_SEARCH_URL = "https://itunes.apple.com/search"
USER_AGENT = "PodcastFinder/1.0 (+https://example.com)"
REQUEST_TIMEOUT = 15  # seconds per HTTP call


def search_podcasts(keyword: str, limit: int = 50) -> list[dict]:
    """Search iTunes for podcasts matching a keyword. Returns a list of show metadata."""
    params = {
        "term": keyword,
        "media": "podcast",
        "entity": "podcast",
        "limit": min(limit, 200),  # iTunes caps at 200
    }
    print(f"🔎  Searching iTunes for podcasts matching '{keyword}'...")
    try:
        r = requests.get(
            ITUNES_SEARCH_URL,
            params=params,
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"❌  iTunes search failed: {e}")
        return []

    data = r.json()
    results = data.get("results", [])
    print(f"   Found {len(results)} shows. Now checking RSS feeds for today's episodes...\n")
    return results


def parse_pub_date(date_str: str) -> datetime | None:
    """Parse an RSS pubDate string into a timezone-aware datetime."""
    if not date_str:
        return None
    try:
        dt = parsedate_to_datetime(date_str.strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (TypeError, ValueError):
        return None


def fetch_today_episodes(
    feed_url: str, show_name: str, target_date, user_tz: ZoneInfo
) -> list[dict]:
    """Fetch the RSS feed and return only episodes published on target_date (in user_tz)."""
    if not feed_url:
        return []

    try:
        r = requests.get(
            feed_url,
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        r.raise_for_status()
    except requests.RequestException:
        return []

    try:
        root = ET.fromstring(r.content)
    except ET.ParseError:
        return []

    episodes = []
    # RSS feeds: items live at channel/item
    for item in root.iter("item"):
        title_el = item.find("title")
        link_el = item.find("link")
        pubdate_el = item.find("pubDate")
        desc_el = item.find("description")

        if pubdate_el is None or pubdate_el.text is None:
            continue

        pub_dt = parse_pub_date(pubdate_el.text)
        if pub_dt is None:
            continue

        # Convert to user's local time and compare dates
        local_dt = pub_dt.astimezone(user_tz)
        if local_dt.date() != target_date:
            continue

        # Find audio enclosure URL
        enclosure = item.find("enclosure")
        audio_url = enclosure.get("url") if enclosure is not None else ""

        episodes.append({
            "show": show_name,
            "episode_title": (title_el.text or "").strip() if title_el is not None else "",
            "published_local": local_dt.strftime("%Y-%m-%d %H:%M %Z"),
            "episode_url": (link_el.text or "").strip() if link_el is not None else "",
            "audio_url": audio_url,
            "description": (desc_el.text or "").strip()[:300] if desc_el is not None else "",
            "feed_url": feed_url,
        })

    return episodes


def main():
    parser = argparse.ArgumentParser(description="Find podcast episodes published today by keyword.")
    parser.add_argument("keyword", help="Search term (e.g. 'AI', 'startups')")
    parser.add_argument("--limit", type=int, default=50,
                        help="Max number of shows to check (default 50, max 200)")
    parser.add_argument("--timezone", default="UTC",
                        help="Your timezone, e.g. 'Africa/Lagos', 'America/New_York' (default UTC)")
    args = parser.parse_args()

    try:
        user_tz = ZoneInfo(args.timezone)
    except Exception:
        print(f"❌  Invalid timezone '{args.timezone}'. Using UTC.")
        user_tz = ZoneInfo("UTC")

    today_local = datetime.now(user_tz).date()
    print(f"📅  Target date: {today_local} ({user_tz})\n")

    shows = search_podcasts(args.keyword, args.limit)
    if not shows:
        print("No shows found. Exiting.")
        sys.exit(0)

    all_episodes = []
    for i, show in enumerate(shows, 1):
        show_name = show.get("collectionName", "Unknown")
        feed_url = show.get("feedUrl")
        print(f"  [{i}/{len(shows)}] {show_name[:60]}", end=" ")

        if not feed_url:
            print("→ no feed URL")
            continue

        episodes = fetch_today_episodes(feed_url, show_name, today_local, user_tz)
        if episodes:
            print(f"→ ✅  {len(episodes)} new episode(s)!")
            all_episodes.extend(episodes)
        else:
            print("→ nothing today")

        # Be polite to RSS hosts
        time.sleep(0.15)

    # Save CSV
    if not all_episodes:
        print(f"\n📭  No new episodes published today for '{args.keyword}'.")
        sys.exit(0)

    safe_keyword = "".join(c if c.isalnum() else "_" for c in args.keyword)
    out_path = Path.cwd() / f"results_{safe_keyword}_{today_local}.csv"

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "show", "episode_title", "published_local",
            "episode_url", "audio_url", "description", "feed_url",
        ])
        writer.writeheader()
        writer.writerows(all_episodes)

    print(f"\n✅  Saved {len(all_episodes)} episode(s) to: {out_path.name}")


if __name__ == "__main__":
    main()
