#!/usr/bin/env python3
"""
Zero-dependency GitHub profile SVG card generator.
Uses only Python standard library and public GitHub endpoints.
Visual design matches zhangshi0512.github.io ("Design Meets Computer Science"):
warm obsidian (#130f0a), blueprint grid, warm ivory (#f3ebd9), architectural copper (#d96b27).
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_USERNAME", "zhangshi0512")
EXCLUDE_REPOS = {
    "flask_blog",
    "DevTools",
    "Leetcode",
    "cs5330_project06_landmark",
    "data-dashboard",
    "Quiz-App-Project",
    "microsoft-passport-challenge",
    "amplify-maps",
    "ycsb-data-backend",
    "Lennys-Podcast-Knowledge-Graph",
}

ROOT_DIR = Path(__file__).resolve().parent.parent
PROFILE_DIR = ROOT_DIR / "profile"

# Design tokens harmonized with zhangshi0512.github.io & shi-zhang-og-card.png
BG = "#130f0a"
SURFACE = "#19140e"
GRID = "#221b13"
BORDER = "#33291e"
BORDER_ACCENT = "#5e4630"
FG = "#f3ebd9"
FG_DIM = "#9c9182"
FG_MUTED = "#6d6458"
ACCENT = "#d96b27"
ACCENT_BRIGHT = "#eb8944"
ACCENT_SOFT = "#8c4a1c"

# Harmonized language colors (recognizable yet warm-tuned for obsidian)
LANG_COLORS = {
    "TypeScript": "#4f8fd6",
    "JavaScript": "#e6c35c",
    "Python": "#5b8ec4",
    "Java": "#c97b3a",
    "HTML": "#d96b27",
    "CSS": "#8a6fc9",
    "C++": "#d9637e",
    "C": "#8c857b",
    "Kotlin": "#a474d6",
    "Dart": "#4ea8b8",
    "Shell": "#7bb369",
    "Jupyter Notebook": "#d98236",
    "Vue": "#5ab382",
    "Go": "#56a8c7",
    "Rust": "#c97a54",
    "SQL": "#c9a85c",
    "SCSS": "#c46d96",
    "Swift": "#e0704a",
}
FALLBACK_PALETTE = ["#d96b27", "#c49a52", "#5b8ec4", "#7bb369", "#a474d6", "#d9637e"]

FONT_DISPLAY = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
FONT_MONO = "'Cascadia Mono', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"


def _headers(accept: str = "application/vnd.github+json") -> dict[str, str]:
    headers = {
        "User-Agent": f"{USERNAME}-profile-card-generator",
        "Accept": accept,
    }
    # Optional built-in GITHUB_TOKEN on GitHub Actions to avoid shared-IP rate limits.
    # No personal access token is required.
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_json(url: str) -> Any:
    req = urllib.request.Request(url, headers=_headers())
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_text(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"{USERNAME}-profile-card-generator",
            "Accept": "text/html,application/xhtml+xml",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_all_public_repos(username: str) -> list[dict[str, Any]]:
    repos: list[dict[str, Any]] = []
    page = 1
    while True:
        url = (
            f"https://api.github.com/users/{urllib.parse.quote(username)}"
            f"/repos?type=owner&sort=updated&per_page=100&page={page}"
        )
        batch = fetch_json(url)
        if not isinstance(batch, list) or not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def fetch_search_count(query: str) -> int:
    url = f"https://api.github.com/search/issues?q={urllib.parse.quote(query)}&per_page=1"
    data = fetch_json(url)
    return int(data.get("total_count", 0))


def fetch_yearly_contributions(username: str) -> int | None:
    """Parse yearly contribution count from the public GitHub contributions HTML fragment."""
    url = f"https://github.com/users/{urllib.parse.quote(username)}/contributions"
    page_html = fetch_text(url)
    match = re.search(
        r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year",
        page_html,
        re.IGNORECASE,
    )
    if match:
        return int(match.group(1).replace(",", ""))
    return None


def aggregate_languages(repos: list[dict[str, Any]]) -> list[tuple[str, float, int]]:
    lang_urls = [
        repo["languages_url"]
        for repo in repos
        if not repo.get("fork")
        and repo.get("name", "") not in EXCLUDE_REPOS
        and repo.get("languages_url")
    ]
    totals: dict[str, int] = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for lang_bytes in pool.map(fetch_json, lang_urls):
            if isinstance(lang_bytes, dict):
                for lang, count in lang_bytes.items():
                    if isinstance(count, int) and count > 0:
                        totals[lang] = totals.get(lang, 0) + count

    if not totals:
        raise RuntimeError("No language data returned from GitHub API.")

    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:6]
    top_sum = sum(v for _, v in ranked)
    return [(lang, (count / top_sum) * 100.0, count) for lang, count in ranked]


def fmt_num(value: int | None) -> str:
    if value is None:
        return "—"
    if value >= 10000:
        return f"{value / 1000:.1f}k"
    return f"{value:,}"


def _blueprint_defs(prefix: str, grid_size: int = 24) -> str:
    return f"""
  <defs>
    <pattern id="{prefix}-grid" width="{grid_size}" height="{grid_size}" patternUnits="userSpaceOnUse">
      <path d="M {grid_size} 0 L 0 0 0 {grid_size}" fill="none" stroke="{GRID}" stroke-width="0.75"/>
    </pattern>
    <radialGradient id="{prefix}-glow" cx="85%" cy="18%" r="55%">
      <stop offset="0%" stop-color="{ACCENT}" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="{BG}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="{prefix}-accent-line" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{ACCENT_BRIGHT}"/>
      <stop offset="100%" stop-color="{ACCENT}" stop-opacity="0.25"/>
    </linearGradient>
  </defs>"""


def _corner_marks(w: int, h: int, pad: int = 12, size: int = 6) -> str:
    return f"""
  <g stroke="{BORDER_ACCENT}" stroke-width="0.9" opacity="0.85">
    <path d="M {pad} {pad + size} V {pad} H {pad + size}" fill="none"/>
    <path d="M {w - pad - size} {pad} H {w - pad} V {pad + size}" fill="none"/>
    <path d="M {pad} {h - pad - size} V {h - pad} H {pad + size}" fill="none"/>
    <path d="M {w - pad - size} {h - pad} H {w - pad} V {h - pad - size}" fill="none"/>
  </g>"""


def render_hero_svg() -> str:
    w, h = 1200, 320
    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Shi Zhang — Engineer and Designer. Design Meets Computer Science.">
  <title>Shi Zhang (Simon) — Engineer &amp; Designer</title>
  <defs>
    <pattern id="hero-grid" width="28" height="28" patternUnits="userSpaceOnUse">
      <path d="M 28 0 L 0 0 0 28" fill="none" stroke="{GRID}" stroke-width="0.8"/>
    </pattern>
    <radialGradient id="hero-orb" cx="38%" cy="34%" r="65%">
      <stop offset="0%" stop-color="#f5a45d"/>
      <stop offset="55%" stop-color="{ACCENT}"/>
      <stop offset="100%" stop-color="#6b2e0e"/>
    </radialGradient>
    <radialGradient id="hero-ambient" cx="84%" cy="52%" r="42%">
      <stop offset="0%" stop-color="{ACCENT}" stop-opacity="0.16"/>
      <stop offset="65%" stop-color="{ACCENT}" stop-opacity="0.03"/>
      <stop offset="100%" stop-color="{BG}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="hero-rule" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{ACCENT_BRIGHT}"/>
      <stop offset="100%" stop-color="{ACCENT}" stop-opacity="0.15"/>
    </linearGradient>
    <clipPath id="topo-clip">
      <rect x="652" y="168" width="330" height="112" rx="8"/>
    </clipPath>
  </defs>

  <!-- Base Canvas -->
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{BG}" stroke="{BORDER}" stroke-width="1"/>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="11.5" fill="url(#hero-grid)"/>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="11.5" fill="url(#hero-ambient)"/>
  {_corner_marks(w, h, pad=16, size=8)}

  <!-- Top Metadata Strip -->
  <g font-family="{FONT_MONO}" font-size="10.5" letter-spacing="2.2">
    <rect x="56" y="42" width="6" height="6" fill="{ACCENT}"/>
    <text x="72" y="48.5" fill="{ACCENT_BRIGHT}">01 / AI SOFTWARE ENGINEER (CONVERSATIONAL AI) · AGORA</text>
    <text x="1144" y="48.5" text-anchor="end" fill="{FG_MUTED}">31.2304° N · 121.4737° E · SHANGHAI</text>
  </g>
  <line x1="56" y1="64" x2="1144" y2="64" stroke="{BORDER}" stroke-width="0.8"/>

  <!-- Left Editorial Identity -->
  <g>
    <text x="54" y="150" font-family="{FONT_DISPLAY}" font-size="74" font-weight="700" letter-spacing="8" fill="{FG}">SHI ZHANG</text>
    <rect x="56" y="168" width="112" height="2.5" rx="1.25" fill="url(#hero-rule)"/>
    <text x="56" y="206" font-family="{FONT_DISPLAY}" font-size="22" font-weight="500" letter-spacing="7" fill="{FG}" opacity="0.92">ENGINEER &amp; DESIGNER</text>
    <text x="56" y="236" font-family="{FONT_MONO}" font-size="12.5" letter-spacing="3.6" fill="{ACCENT_BRIGHT}">DESIGN MEETS COMPUTER SCIENCE</text>
    <text x="56" y="276" font-family="{FONT_MONO}" font-size="10.5" letter-spacing="1.6" fill="{FG_DIM}">B.ARCH RPI  ·  MS DESIGN UPENN  ·  MSCS NORTHEASTERN</text>
  </g>

  <!-- Right Architectural Composition -->
  <g>
    <!-- Top-left isometric wireframe panel -->
    <rect x="652" y="84" width="214" height="72" rx="8" fill="{SURFACE}" fill-opacity="0.72" stroke="{BORDER_ACCENT}" stroke-width="0.9"/>
    <g stroke="{FG_DIM}" stroke-width="0.65" opacity="0.5">
      <line x1="688" y1="120" x2="758" y2="94"/>
      <line x1="758" y1="94" x2="828" y2="120"/>
      <line x1="828" y1="120" x2="758" y2="146"/>
      <line x1="758" y1="146" x2="688" y2="120"/>
      <line x1="758" y1="88" x2="758" y2="152" stroke-dasharray="2 2"/>
      <line x1="674" y1="120" x2="842" y2="120" stroke-dasharray="2 2"/>
    </g>
    <polygon points="758,101 808,120 758,139 708,120" fill="{ACCENT}" fill-opacity="0.08" stroke="{ACCENT}" stroke-width="1"/>
    <!-- Registration dots inside iso panel -->
    <g fill="{ACCENT_BRIGHT}" opacity="0.7">
      <circle cx="668" cy="98" r="1.2"/><circle cx="678" cy="98" r="1.2"/><circle cx="688" cy="98" r="1.2"/>
      <circle cx="668" cy="108" r="1.2"/><circle cx="678" cy="108" r="1.2"/>
    </g>

    <!-- Top-right telemetry bars panel -->
    <rect x="880" y="84" width="102" height="72" rx="8" fill="{SURFACE}" fill-opacity="0.72" stroke="{BORDER_ACCENT}" stroke-width="0.9"/>
    <g>
      <rect x="896" y="102" width="4" height="4" fill="{ACCENT}"/>
      <line x1="908" y1="104" x2="962" y2="104" stroke="{FG}" stroke-width="1.4" opacity="0.75"/>
      <rect x="896" y="114" width="4" height="4" fill="{ACCENT}"/>
      <line x1="908" y1="116" x2="948" y2="116" stroke="{FG}" stroke-width="1.4" opacity="0.55"/>
      <rect x="896" y="126" width="4" height="4" fill="{ACCENT}"/>
      <line x1="908" y1="128" x2="966" y2="128" stroke="{FG}" stroke-width="1.4" opacity="0.65"/>
      <rect x="896" y="138" width="4" height="4" fill="{ACCENT_SOFT}"/>
      <line x1="908" y1="140" x2="932" y2="140" stroke="{FG}" stroke-width="1.4" opacity="0.4"/>
    </g>

    <!-- Bottom topographic contour panel -->
    <rect x="652" y="168" width="330" height="112" rx="8" fill="{SURFACE}" fill-opacity="0.72" stroke="{BORDER_ACCENT}" stroke-width="0.9"/>
    <g clip-path="url(#topo-clip)" fill="none">
      <path d="M 642 252 C 702 224, 742 192, 804 202 C 860 212, 902 184, 992 222" stroke="{ACCENT}" stroke-width="0.9" opacity="0.7"/>
      <path d="M 642 262 C 706 236, 748 202, 810 212 C 866 222, 908 196, 992 232" stroke="{FG_DIM}" stroke-width="0.8" opacity="0.48"/>
      <path d="M 642 272 C 710 248, 754 214, 816 224 C 872 234, 914 208, 992 244" stroke="{ACCENT}" stroke-width="0.8" opacity="0.45" stroke-dasharray="3 3"/>
      <path d="M 642 242 C 696 212, 738 182, 798 192 C 854 202, 896 176, 992 212" stroke="{FG_DIM}" stroke-width="0.7" opacity="0.32"/>
      <path d="M 642 282 C 714 258, 760 226, 822 236 C 878 246, 920 220, 992 256" stroke="{FG_DIM}" stroke-width="0.7" opacity="0.28"/>
      <!-- Tiny survey crosshairs -->
      <g stroke="{FG_DIM}" stroke-width="0.7" opacity="0.55">
        <path d="M 804 180 v 8 M 800 184 h 8"/>
        <path d="M 926 180 v 8 M 922 184 h 8"/>
      </g>
    </g>

    <!-- Connector lines & anchor nodes -->
    <g stroke="{BORDER_ACCENT}" stroke-width="0.85" fill="none">
      <line x1="726" y1="156" x2="726" y2="168"/>
      <line x1="932" y1="156" x2="932" y2="168"/>
      <path d="M 982 120 H 1074 V 172" stroke-dasharray="3 3" opacity="0.75"/>
      <line x1="982" y1="224" x2="1014" y2="224"/>
    </g>
    <rect x="723.5" y="153.5" width="5" height="5" fill="{FG_DIM}"/>
    <rect x="929.5" y="153.5" width="5" height="5" fill="{FG_DIM}"/>

    <!-- Copper focal orb & concentric crosshair -->
    <g transform="translate(1074, 224)">
      <circle cx="0" cy="0" r="56" stroke="{BORDER_ACCENT}" stroke-width="0.9" fill="none"/>
      <circle cx="0" cy="0" r="40" stroke="{BORDER}" stroke-width="0.8" stroke-dasharray="3 4" fill="none"/>
      <line x1="-68" y1="0" x2="68" y2="0" stroke="{BORDER_ACCENT}" stroke-width="0.75" opacity="0.75"/>
      <line x1="0" y1="-68" x2="0" y2="68" stroke="{BORDER_ACCENT}" stroke-width="0.75" opacity="0.75"/>
      <circle cx="0" cy="0" r="24" fill="url(#hero-orb)"/>
      <circle cx="0" cy="0" r="24" stroke="{ACCENT_BRIGHT}" stroke-width="0.75" stroke-opacity="0.55" fill="none"/>
    </g>
  </g>
</svg>
"""


def render_stats_svg(
    *,
    username: str,
    contributions: int | None,
    total_stars: int,
    total_prs: int,
    public_repos: int,
    total_issues: int,
    followers: int,
    updated_date: str,
) -> str:
    w, h = 540, 250
    metrics = [
        ("CONTRIBUTIONS · 1Y", fmt_num(contributions), True),
        ("STARS EARNED", fmt_num(total_stars), False),
        ("PULL REQUESTS", fmt_num(total_prs), False),
        ("PUBLIC REPOS", fmt_num(public_repos), False),
    ]

    cells_svg: list[str] = []
    positions = [(28, 86), (278, 86), (28, 152), (278, 152)]
    for (label, value, is_accent), (x, y) in zip(metrics, positions):
        val_color = ACCENT_BRIGHT if is_accent else FG
        cells_svg.append(
            f"""  <g transform="translate({x}, {y})">
    <rect x="0" y="0" width="234" height="54" rx="6" fill="{SURFACE}" fill-opacity="0.78" stroke="{BORDER}" stroke-width="0.9"/>
    <rect x="0" y="10" width="2.5" height="34" rx="1.25" fill="{ACCENT if is_accent else BORDER_ACCENT}"/>
    <text x="16" y="21" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="1.6" fill="{FG_DIM}">{html.escape(label)}</text>
    <text x="16" y="44" font-family="{FONT_DISPLAY}" font-size="22" font-weight="700" letter-spacing="0.8" fill="{val_color}">{html.escape(value)}</text>
  </g>"""
        )

    footer_text = f"ISSUES {fmt_num(total_issues)}  ·  FOLLOWERS {fmt_num(followers)}"
    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GitHub Telemetry for {html.escape(username)}">
  <title>{html.escape(username)} — GitHub Telemetry</title>
  {_blueprint_defs("stats")}

  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="10" fill="{BG}" stroke="{BORDER}" stroke-width="1"/>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="9.5" fill="url(#stats-grid)"/>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="9.5" fill="url(#stats-glow)"/>
  {_corner_marks(w, h)}

  <!-- Header -->
  <rect x="28" y="24" width="5" height="5" fill="{ACCENT}"/>
  <text x="41" y="30" font-family="{FONT_MONO}" font-size="10" letter-spacing="2" fill="{ACCENT_BRIGHT}">02 / GITHUB TELEMETRY</text>
  <text x="{w - 28}" y="30" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="1.4" fill="{FG_MUTED}">@{html.escape(username.upper())}</text>
  <text x="28" y="58" font-family="{FONT_DISPLAY}" font-size="20" font-weight="700" letter-spacing="2.4" fill="{FG}">ENGINEERING METRICS</text>
  <line x1="28" y1="71" x2="{w - 28}" y2="71" stroke="url(#stats-accent-line)" stroke-width="1"/>

  <!-- 2x2 Metrics Grid -->
{chr(10).join(cells_svg)}

  <!-- Footer -->
  <line x1="28" y1="219" x2="{w - 28}" y2="219" stroke="{BORDER}" stroke-width="0.8"/>
  <text x="28" y="236" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="1.3" fill="{FG_MUTED}">{html.escape(footer_text)}</text>
  <text x="{w - 28}" y="236" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="1.2" fill="{FG_MUTED}">SYNCED {html.escape(updated_date)}</text>
</svg>
"""


def render_langs_svg(
    *,
    languages: list[tuple[str, float, int]],
    repo_count: int,
    updated_date: str,
) -> str:
    w, h = 540, 250
    bar_x, bar_y, bar_w, bar_h = 28, 86, 484, 10

    segments: list[str] = []
    cur_x = 0.0
    for idx, (lang, pct, _) in enumerate(languages):
        color = LANG_COLORS.get(lang, FALLBACK_PALETTE[idx % len(FALLBACK_PALETTE)])
        seg_w = bar_w - cur_x if idx == len(languages) - 1 else (pct / 100.0) * bar_w
        segments.append(
            f'      <rect x="{cur_x:.2f}" y="0" width="{max(seg_w, 0):.2f}" height="{bar_h}" fill="{color}"/>'
        )
        cur_x += seg_w

    legend_items: list[str] = []
    col_x = [28, 278]
    row_y = [118, 150, 182]
    for idx, (lang, pct, _) in enumerate(languages[:6]):
        col = idx // 3
        row = idx % 3
        x = col_x[col]
        y = row_y[row]
        color = LANG_COLORS.get(lang, FALLBACK_PALETTE[idx % len(FALLBACK_PALETTE)])
        legend_items.append(
            f"""  <g transform="translate({x}, {y})">
    <rect x="0" y="0" width="234" height="26" rx="4" fill="{SURFACE}" fill-opacity="0.65" stroke="{BORDER}" stroke-width="0.75"/>
    <rect x="10" y="9" width="8" height="8" rx="1.5" fill="{color}"/>
    <text x="26" y="17" font-family="{FONT_DISPLAY}" font-size="12.5" font-weight="600" letter-spacing="0.4" fill="{FG}">{html.escape(lang)}</text>
    <text x="222" y="17" text-anchor="end" font-family="{FONT_MONO}" font-size="11" fill="{FG_DIM}">{pct:.1f}%</text>
  </g>"""
        )

    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Most Used Languages">
  <title>Most Used Languages</title>
  {_blueprint_defs("langs")}
  <clipPath id="langs-bar-clip">
    <rect x="0" y="0" width="{bar_w}" height="{bar_h}" rx="3"/>
  </clipPath>

  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="10" fill="{BG}" stroke="{BORDER}" stroke-width="1"/>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="9.5" fill="url(#langs-grid)"/>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="9.5" fill="url(#langs-glow)"/>
  {_corner_marks(w, h)}

  <!-- Header -->
  <rect x="28" y="24" width="5" height="5" fill="{ACCENT}"/>
  <text x="41" y="30" font-family="{FONT_MONO}" font-size="10" letter-spacing="2" fill="{ACCENT_BRIGHT}">03 / CODE COMPOSITION</text>
  <text x="{w - 28}" y="30" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="1.4" fill="{FG_MUTED}">BY BYTE VOLUME</text>
  <text x="28" y="58" font-family="{FONT_DISPLAY}" font-size="20" font-weight="700" letter-spacing="2.4" fill="{FG}">MOST USED LANGUAGES</text>
  <line x1="28" y1="71" x2="{w - 28}" y2="71" stroke="url(#langs-accent-line)" stroke-width="1"/>

  <!-- Segmented Language Bar -->
  <g transform="translate({bar_x}, {bar_y})">
    <rect x="0" y="0" width="{bar_w}" height="{bar_h}" rx="3" fill="{SURFACE}"/>
    <g clip-path="url(#langs-bar-clip)">
{chr(10).join(segments)}
    </g>
    <rect x="0.4" y="0.4" width="{bar_w - 0.8}" height="{bar_h - 0.8}" rx="2.8" stroke="{BORDER_ACCENT}" stroke-width="0.8" fill="none"/>
  </g>

  <!-- 2x3 Legend -->
{chr(10).join(legend_items)}

  <!-- Footer -->
  <line x1="28" y1="219" x2="{w - 28}" y2="219" stroke="{BORDER}" stroke-width="0.8"/>
  <text x="28" y="236" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="1.3" fill="{FG_MUTED}">INDEXED {repo_count} PUBLIC REPOS</text>
  <text x="{w - 28}" y="236" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" letter-spacing="1.2" fill="{FG_MUTED}">SYNCED {html.escape(updated_date)}</text>
</svg>
"""


def render_nav_pill_svg(label: str, accent: bool = False) -> str:
    text = label.upper()
    w = max(52, len(text) * 8 + 38)
    h = 28
    stroke = BORDER_ACCENT if accent else BORDER
    dot = ACCENT_BRIGHT if accent else ACCENT
    fg = FG if accent else FG_DIM
    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{html.escape(label)}">
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="6" fill="{BG}" stroke="{stroke}" stroke-width="1"/>
  <rect x="12" y="11.5" width="5" height="5" fill="{dot}"/>
  <text x="25" y="17.5" font-family="{FONT_MONO}" font-size="10.5" font-weight="600" letter-spacing="1.6" fill="{fg}">{html.escape(text)}</text>
</svg>
"""


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    tmp.replace(path)


def update_readme_cache_buster(version: str) -> None:
    readme_path = ROOT_DIR / "README.md"
    if not readme_path.exists():
        return
    content = readme_path.read_text(encoding="utf-8")
    updated = re.sub(
        r"(\./profile/(?:banner|telemetry|languages)\.svg)(?:\?v=[^\"'\s>]+)?",
        rf"\1?v={version}",
        content,
    )
    if updated != content:
        atomic_write(readme_path, updated)


def main() -> int:
    try:
        user = fetch_json(f"https://api.github.com/users/{urllib.parse.quote(USERNAME)}")
        repos = fetch_all_public_repos(USERNAME)
        non_fork_repos = [r for r in repos if not r.get("fork")]
        indexed_lang_repos = [r for r in non_fork_repos if r.get("name") not in EXCLUDE_REPOS]

        total_stars = sum(int(r.get("stargazers_count", 0)) for r in non_fork_repos)
        public_repos = int(user.get("public_repos", len(non_fork_repos)))
        followers = int(user.get("followers", 0))
        total_prs = fetch_search_count(f"author:{USERNAME} type:pr")
        total_issues = fetch_search_count(f"author:{USERNAME} type:issue")
        contributions = fetch_yearly_contributions(USERNAME)
        languages = aggregate_languages(repos)
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, ValueError, RuntimeError) as exc:
        print(f"[generate_cards] Failed to fetch GitHub data: {exc}", file=sys.stderr)
        return 1

    now_utc = dt.datetime.now(dt.timezone.utc)
    updated_date = now_utc.strftime("%Y-%m-%d")
    cache_version = now_utc.strftime("%Y%m%d%H%M")

    hero_svg = render_hero_svg()
    stats_svg = render_stats_svg(
        username=USERNAME,
        contributions=contributions,
        total_stars=total_stars,
        total_prs=total_prs,
        public_repos=public_repos,
        total_issues=total_issues,
        followers=followers,
        updated_date=updated_date,
    )
    langs_svg = render_langs_svg(
        languages=languages,
        repo_count=len(indexed_lang_repos),
        updated_date=updated_date,
    )

    atomic_write(PROFILE_DIR / "banner.svg", hero_svg)
    atomic_write(PROFILE_DIR / "telemetry.svg", stats_svg)
    atomic_write(PROFILE_DIR / "languages.svg", langs_svg)

    nav_items = [
        ("portfolio", "Portfolio", True),
        ("resume", "Resume", False),
        ("essays", "Essays", False),
        ("linkedin", "LinkedIn", False),
        ("x", "X", False),
        ("behance", "Behance", False),
        ("email", "Email", False),
    ]
    for slug, label, is_accent in nav_items:
        atomic_write(PROFILE_DIR / f"nav-{slug}.svg", render_nav_pill_svg(label, accent=is_accent))

    update_readme_cache_buster(cache_version)

    print(
        f"[generate_cards] Updated SVGs for {USERNAME}: "
        f"contributions={contributions}, stars={total_stars}, prs={total_prs}, "
        f"issues={total_issues}, repos={public_repos}, top_lang={languages[0][0]} ({languages[0][1]:.1f}%)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
