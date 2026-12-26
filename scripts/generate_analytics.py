#!/usr/bin/env python3
"""Generate self-hosted GitHub Stats & Streak SVGs directly from GitHub's public pages.

No third-party card servers, no API tokens, zero 503/402 downtime.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import urllib.request

USERNAME = os.environ.get("GH_USERNAME", "MohdShahnawaz7465")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
os.makedirs(ASSETS, exist_ok=True)


def fetch(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; ProfileStatsBot/1.0)",
            "Accept": "text/html",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def fmt_date(iso: str | None) -> str:
    if not iso:
        return "—"
    d = dt.date.fromisoformat(iso)
    return d.strftime("%b %d").replace(" 0", " ")


def parse_contributions(html: str) -> dict:
    m_tot = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", html, re.I)
    total = int(m_tot.group(1).replace(",", "")) if m_tot else 0

    days = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html)
    # Deduplicate and sort chronologically
    by_date = {}
    for d_str, lvl in days:
        by_date[d_str] = max(int(lvl), by_date.get(d_str, 0))
    ordered = sorted(by_date.items())

    longest = cur = 0
    l_start = l_end = run_start = None
    for d_str, lvl in ordered:
        if lvl > 0:
            if cur == 0:
                run_start = d_str
            cur += 1
            if cur >= longest:
                longest = cur
                l_start, l_end = run_start, d_str
        else:
            cur = 0
            run_start = None

    # Allow today=0 so streak stays alive until end of day
    curr_seq = ordered[:]
    if curr_seq and curr_seq[-1][1] == 0:
        curr_seq = curr_seq[:-1]
    curr_streak = 0
    curr_start = None
    curr_end = curr_seq[-1][0] if curr_seq else None
    for d_str, lvl in reversed(curr_seq):
        if lvl > 0:
            curr_streak += 1
            curr_start = d_str
        else:
            break

    active_days = sum(1 for _, lvl in ordered if lvl > 0)
    first_date = ordered[0][0] if ordered else None
    last_date = ordered[-1][0] if ordered else None

    return {
        "total": total,
        "active_days": active_days,
        "first_date": first_date,
        "last_date": last_date,
        "curr_streak": curr_streak,
        "curr_start": curr_start,
        "curr_end": curr_end,
        "longest_streak": longest,
        "longest_start": l_start,
        "longest_end": l_end,
    }


def parse_profile(html: str) -> dict:
    def grab(pattern: str) -> int:
        m = re.search(pattern, html, re.S | re.I)
        return int(m.group(1).replace(",", "")) if m else 0

    return {
        "repos": grab(r'Repositories.*?<span[^>]*class="Counter"[^>]*>([\d,]+)</span>'),
        "stars": grab(r'Stars.*?<span[^>]*class="Counter"[^>]*>([\d,]+)</span>'),
        "followers": grab(r'>([\d,]+)</span>\s*followers'),
        "following": grab(r'>([\d,]+)</span>\s*following'),
    }


def render_stats_svg(c: dict, p: dict, updated: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="420" height="180" viewBox="0 0 420 180" role="img" aria-label="{USERNAME}'s GitHub Stats">
  <title>{USERNAME}'s GitHub Stats</title>
  <rect x="0.5" y="0.5" width="419" height="179" rx="10" fill="#0D1117" stroke="#21262D"/>
  <text x="22" y="34" fill="#58A6FF" font-family="Segoe UI, Ubuntu, -apple-system, Helvetica, Arial, sans-serif" font-size="15.5" font-weight="600">{USERNAME}&#39;s GitHub Stats</text>
  <text x="398" y="34" text-anchor="end" fill="#6E7681" font-family="Consolas, ui-monospace, monospace" font-size="10">Updated {updated}</text>

  <g font-family="Segoe UI, Ubuntu, -apple-system, Helvetica, Arial, sans-serif" font-size="13.5">
    <text x="22" y="68" fill="#C9D1D9">Contributions (1y)</text>
    <text x="246" y="68" text-anchor="end" fill="#F0F6FC" font-weight="700">{c["total"]:,}</text>

    <text x="22" y="96" fill="#C9D1D9">Active Days (1y)</text>
    <text x="246" y="96" text-anchor="end" fill="#F0F6FC" font-weight="700">{c["active_days"]}</text>

    <text x="22" y="124" fill="#C9D1D9">Public Repositories</text>
    <text x="246" y="124" text-anchor="end" fill="#F0F6FC" font-weight="700">{p["repos"]}</text>

    <text x="22" y="152" fill="#C9D1D9">Stars · Followers</text>
    <text x="246" y="152" text-anchor="end" fill="#F0F6FC" font-weight="700">{p["stars"]} · {p["followers"]}</text>
  </g>

  <line x1="270" y1="54" x2="270" y2="154" stroke="#21262D" stroke-width="1"/>

  <g transform="translate(338, 102)">
    <circle r="40" fill="none" stroke="#21262D" stroke-width="6"/>
    <circle r="40" fill="none" stroke="#58A6FF" stroke-width="6" stroke-dasharray="196 251" stroke-linecap="round" transform="rotate(-90)"/>
    <text y="-2" text-anchor="middle" fill="#F0F6FC" font-family="Segoe UI, Ubuntu, -apple-system, Helvetica, Arial, sans-serif" font-size="22" font-weight="700">{c["total"]}</text>
    <text y="16" text-anchor="middle" fill="#8B949E" font-family="Segoe UI, Ubuntu, -apple-system, Helvetica, Arial, sans-serif" font-size="8.5" letter-spacing="0.5">CONTRIBUTIONS</text>
  </g>
</svg>
"""


def render_streak_svg(c: dict) -> str:
    yr_range = f"{fmt_date(c['first_date'])} – {fmt_date(c['last_date'])}"
    cur_range = f"{fmt_date(c['curr_start'])} – {fmt_date(c['curr_end'])}"
    lng_range = f"{fmt_date(c['longest_start'])} – {fmt_date(c['longest_end'])}"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="420" height="180" viewBox="0 0 420 180" role="img" aria-label="{USERNAME}'s GitHub Streak">
  <title>{USERNAME}'s GitHub Streak</title>
  <rect x="0.5" y="0.5" width="419" height="179" rx="10" fill="#0D1117" stroke="#21262D"/>

  <line x1="140" y1="28" x2="140" y2="152" stroke="#21262D" stroke-width="1"/>
  <line x1="280" y1="28" x2="280" y2="152" stroke="#21262D" stroke-width="1"/>

  <g font-family="Segoe UI, Ubuntu, -apple-system, Helvetica, Arial, sans-serif" text-anchor="middle">
    <!-- Left: Total Contributions -->
    <text x="70" y="79" fill="#F0F6FC" font-size="27" font-weight="700">{c["total"]:,}</text>
    <text x="70" y="106" fill="#C9D1D9" font-size="11" font-weight="600">Total Contributions</text>
    <text x="70" y="128" fill="#8B949E" font-size="10">{yr_range}</text>

    <!-- Center: Current Streak -->
    <circle cx="210" cy="68" r="36" fill="none" stroke="#58A6FF" stroke-width="4.5"/>
    <rect x="196" y="25" width="28" height="14" rx="7" fill="#0D1117"/>
    <path d="M210 20 C213 26, 217 28, 215 35 C214 38, 211 39, 210 39 C207 39, 204 36, 205 32 C205.5 29, 207 28, 208 27 C208.5 25, 209 22, 210 20 Z" fill="#58A6FF"/>
    <text x="210" y="76" fill="#F0F6FC" font-size="26" font-weight="700">{c["curr_streak"]}</text>
    <text x="210" y="124" fill="#58A6FF" font-size="12" font-weight="700">Current Streak</text>
    <text x="210" y="144" fill="#8B949E" font-size="10">{cur_range}</text>

    <!-- Right: Longest Streak -->
    <text x="350" y="79" fill="#F0F6FC" font-size="27" font-weight="700">{c["longest_streak"]}</text>
    <text x="350" y="106" fill="#C9D1D9" font-size="11" font-weight="600">Longest Streak</text>
    <text x="350" y="128" fill="#8B949E" font-size="10">{lng_range}</text>
  </g>
</svg>
"""


def main() -> None:
    contrib_html = fetch(f"https://github.com/users/{USERNAME}/contributions")
    profile_html = fetch(f"https://github.com/{USERNAME}")
    c = parse_contributions(contrib_html)
    p = parse_profile(profile_html)
    updated = dt.datetime.now(dt.timezone.utc).strftime("%b %d").replace(" 0", " ")

    stats_path = os.path.join(ASSETS, "github-stats.svg")
    streak_path = os.path.join(ASSETS, "github-streak.svg")
    with open(stats_path, "w", encoding="utf-8") as f:
        f.write(render_stats_svg(c, p, updated))
    with open(streak_path, "w", encoding="utf-8") as f:
        f.write(render_streak_svg(c))

    print("Contributions:", c)
    print("Profile:", p)
    print("Wrote:", stats_path, streak_path)


if __name__ == "__main__":
    main()
