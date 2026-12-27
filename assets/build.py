#!/usr/bin/env python3
"""
Regenerate assets/generated/github-stats.svg for GitHub user tren-chvl.

Stdlib only. No token needed (public GitHub API + public contributions page).
Run from anywhere:  python3 assets/build.py
Output is written next to this script: assets/generated/github-stats.svg
"""
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

USER = "tren-chvl"
API = "https://api.github.com"
OUT = Path(__file__).resolve().parent / "generated" / "github-stats.svg"

LANG_COLORS = {
    "C": "#22d3ee",
    "C++": "#a78bfa",
    "Python": "#34d399",
    "Shell": "#f472b6",
    "HTML": "#fb923c",
    "CSS": "#38bdf8",
    "JavaScript": "#facc15",
    "TypeScript": "#60a5fa",
    "Solidity": "#c084fc",
    "Java": "#f87171",
    "Makefile": "#fb7185",
    "GLSL": "#e879f9",
    "Dockerfile": "#818cf8",
    "CMake": "#94a3b8",
    "Go": "#2dd4bf",
    "Rust": "#fdba74",
}
FALLBACK_COLORS = ["#22d3ee", "#a78bfa", "#34d399", "#f472b6", "#facc15", "#fb923c", "#38bdf8", "#e879f9"]
LEVEL_COLORS = ["#161b22", "#0e4d64", "#0e7490", "#06b6d4", "#a5f3fc"]


def fetch(url, accept="application/vnd.github+json"):
    headers = {
        "User-Agent": f"{USER}-github-stats-card",
        "Accept": accept,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith(API):
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def fetch_json(url):
    return json.loads(fetch(url))


def get_repos():
    repos, page = [], 1
    while True:
        batch = fetch_json(f"{API}/users/{USER}/repos?per_page=100&page={page}&type=owner")
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def get_languages(repos):
    """Sum language bytes over owned non-fork repos. Fallback: primary
    language weighted by repo size if the per-repo calls fail (rate limit)."""
    totals = defaultdict(int)
    errors = 0
    for repo in repos:
        if repo.get("fork"):
            continue
        try:
            langs = fetch_json(repo["languages_url"])
            for name, size in langs.items():
                totals[name] += int(size)
        except Exception:
            errors += 1
            if repo.get("language"):
                totals[repo["language"]] += max(int(repo.get("size") or 1), 1) * 1024
    return dict(totals), errors


def get_contributions():
    """Return {date: level} for the public contribution graph, or {} on failure."""
    try:
        page = fetch(f"https://github.com/users/{USER}/contributions", accept="text/html")
    except Exception as exc:
        print(f"WARNING: contributions fetch failed: {exc}", file=sys.stderr)
        return {}
    days = {}
    # Current markup: <td ... data-date="2026-12-26" ... data-level="3" ...>
    for tag in re.findall(r"<td[^>]*>", page):
        d = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        lvl = re.search(r'data-level="(\d)"', tag)
        if d and lvl:
            y, m, dd = map(int, d.group(1).split("-"))
            days[date(y, m, dd)] = int(lvl.group(1))
    if not days:
        print("WARNING: contributions page parsed but no day cells found", file=sys.stderr)
    return days


def esc(text):
    return html.escape(str(text), quote=True)


def build_svg(stats, languages, contributions):
    width, height = 1000, 540
    total_bytes = sum(languages.values()) or 1
    top = sorted(languages.items(), key=lambda kv: -kv[1])[:6]
    shown = sum(v for _, v in top)
    # Keep the bar honest: if top 6 < 100%, the remainder is an "Other" segment.
    segments = [(name, size) for name, size in top]
    if total_bytes - shown > 0:
        segments.append(("Other", total_bytes - shown))

    def color(name, idx):
        return LANG_COLORS.get(name, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])

    parts = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="GitHub activity stats for {USER}">'
    )
    parts.append(
        """<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#0d1117"/>
    <stop offset="0.55" stop-color="#0d1117"/>
    <stop offset="1" stop-color="#11141f"/>
  </linearGradient>
  <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#22d3ee"/>
    <stop offset="1" stop-color="#a78bfa"/>
  </linearGradient>
  <clipPath id="langbar"><rect x="40" y="238" width="920" height="14" rx="7"/></clipPath>
</defs>"""
    )
    parts.append(f'<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="14" fill="url(#bg)" stroke="#0e3a4a" stroke-width="2"/>')
    parts.append('<rect x="1" y="1" width="6" height="538" rx="3" fill="url(#accent)"/>')

    mono = "ui-monospace, Menlo, Consolas, 'Liberation Mono', monospace"
    sans = "-apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"

    # Header
    parts.append(f'<circle cx="48" cy="42" r="5" fill="#34d399"/>')
    parts.append(f'<text x="64" y="48" font-family="{mono}" font-size="17" font-weight="700" letter-spacing="2" fill="#67e8f9">02 // GITHUB STATS</text>')
    parts.append(f'<text x="960" y="48" text-anchor="end" font-family="{mono}" font-size="14" letter-spacing="2" fill="#7dd3fc">LIVE://GITHUB</text>')
    parts.append('<line x1="40" y1="66" x2="960" y2="66" stroke="#0e3a4a" stroke-width="1"/>')

    # Stat boxes
    boxes = [
        (stats["repos"], "REPOSITORIES"),
        (stats["stars"], "TOTAL STARS"),
        (stats["followers"], "FOLLOWERS"),
        (stats["following"], "FOLLOWING"),
    ]
    box_w, gap, y0 = 218, 16, 86
    for i, (value, label) in enumerate(boxes):
        x = 40 + i * (box_w + gap)
        parts.append(f'<rect x="{x}" y="{y0}" width="{box_w}" height="86" rx="10" fill="#0d1117" fill-opacity="0.72" stroke="#0f4258"/>')
        parts.append(f'<text x="{x+20}" y="{y0+42}" font-family="{sans}" font-size="34" font-weight="800" fill="#f0f9ff">{value}</text>')
        parts.append(f'<text x="{x+20}" y="{y0+66}" font-family="{mono}" font-size="12" letter-spacing="2" fill="#7dd3fc">{label}</text>')

    # Language distribution
    parts.append(f'<text x="40" y="216" font-family="{mono}" font-size="13" letter-spacing="2" fill="#a5b4fc">LANGUAGE DISTRIBUTION // BYTES ACROSS OWNED PUBLIC REPOSITORIES</text>')
    x = 40.0
    for i, (name, size) in enumerate(segments):
        w = 920 * size / total_bytes
        if w > 0.5:
            parts.append(f'<rect x="{x:.1f}" y="238" width="{w:.1f}" height="14" fill="{color(name, i)}" clip-path="url(#langbar)"/>')
        x += w
    parts.append('<rect x="40" y="238" width="920" height="14" rx="7" fill="none" stroke="#0f4258"/>')

    legend_x = 40
    for i, (name, size) in enumerate(segments):
        pct = 100 * size / total_bytes
        label = f"{name} {pct:.1f}%"
        parts.append(f'<circle cx="{legend_x+5}" cy="278" r="5" fill="{color(name, i)}"/>')
        parts.append(f'<text x="{legend_x+16}" y="283" font-family="{mono}" font-size="14" fill="#e0f2fe">{esc(label)}</text>')
        legend_x += 24 + len(label) * 8.6
        if legend_x > 880:
            break

    # Contribution grid: 53 columns (weeks, Sunday-first rows), ending this week.
    parts.append(f'<text x="40" y="326" font-family="{mono}" font-size="13" letter-spacing="2" fill="#a5b4fc">CONTRIBUTION SIGNAL // LAST 53 WEEKS</text>')
    today = max(contributions) if contributions else date.today()
    # Sunday of the current week (GitHub rows start on Sunday).
    sunday = today - timedelta(days=(today.weekday() + 1) % 7)
    start = sunday - timedelta(weeks=52)
    cell, step, gx, gy = 12, 16.6, 40, 344
    for week in range(53):
        for dow in range(7):
            day = start + timedelta(weeks=week, days=dow)
            if day > today:
                continue
            level = contributions.get(day, 0)
            cx = gx + week * step
            cy = gy + dow * step
            parts.append(
                f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="3" '
                f'fill="{LEVEL_COLORS[min(level, 4)]}"><title>{day.isoformat()}</title></rect>'
            )
    if not contributions:
        parts.append(f'<text x="500" y="410" text-anchor="middle" font-family="{mono}" font-size="14" fill="#7dd3fc">CONTRIBUTION DATA UNAVAILABLE</text>')

    # Footer
    parts.append('<line x1="40" y1="484" x2="960" y2="484" stroke="#0e3a4a" stroke-width="1"/>')
    parts.append(f'<text x="960" y="510" text-anchor="end" font-family="{mono}" font-size="12" letter-spacing="2" fill="#34d399">SELF-HOSTED DATA // NO THIRD-PARTY CARD SERVICE</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    user = fetch_json(f"{API}/users/{USER}")
    repos = get_repos()
    languages, lang_errors = get_languages(repos)
    contributions = get_contributions()
    stats = {
        "repos": user.get("public_repos", len(repos)),
        "stars": sum(int(r.get("stargazers_count") or 0) for r in repos),
        "followers": user.get("followers", 0),
        "following": user.get("following", 0),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(build_svg(stats, languages, contributions), encoding="utf-8")

    total = sum(languages.values()) or 1
    print(json.dumps({
        "user": USER,
        **stats,
        "repos_fetched": len(repos),
        "language_errors": lang_errors,
        "languages_pct": {
            name: round(100 * size / total, 1)
            for name, size in sorted(languages.items(), key=lambda kv: -kv[1])
        },
        "contribution_days": len(contributions),
        "contribution_range": (
            [min(contributions).isoformat(), max(contributions).isoformat()]
            if contributions else None
        ),
        "active_days": sum(1 for v in contributions.values() if v > 0),
        "output": str(OUT),
    }, indent=2))


if __name__ == "__main__":
    main()
