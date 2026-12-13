
#!/usr/bin/env python3
"""Index ONLY public, previously exported GitHub story metadata.

No Notion API and no Notion token. No blocks/body text is stored in the index.
Does not change any source site's data; each source site remains the reading host.
If any required source is unavailable or malformed, fail without changing the output.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data' / 'collections.json'
TARGET = ROOT / 'data' / 'public-index.json'
USER = 'Eliasxin'

SOURCE_REPOS: dict[str, str] = {
    'first-note': 'first-note-of-love',
    'love-casting': 'love-casting',
    'top-gun': 'top-gun-archive',
    'unknown': 'unknown-archive',
    'shin-ji': 'bittersweet-archive',
}

SLUG = re.compile(r'^[a-zA-Z0-9][a-zA-Z0-9_-]*$')
BASE = 'https://raw.githubusercontent.com/'


def read_json(url: str) -> Any:
    req = urllib.request.Request(
        url,
        headers={
            'User-Agent': 'SAKURAI-Literary-Catalog/1.0'
        }
    )

    try:
        with urllib.request.urlopen(
            req, timeout=40
        ) as response:

            if response.status != 200:
                raise RuntimeError(
                    f'HTTP {response.status} for {url}'
                )

            raw = response.read(
                12 * 1024 * 1024 + 1
            )

            if len(raw) > 12 * 1024 * 1024:
                raise RuntimeError(
                    f'Source exceeds size limit: {url}'
                )

            return json.loads(raw)

    except (
        urllib.error.URLError,
        json.JSONDecodeError
    ) as error:

        raise RuntimeError(
            f'Cannot read public exported JSON '
            f'from {url}: {error}'
        ) from None


def public_rows(payload: Any) -> list[dict]:

    if isinstance(payload, list):
        rows = payload

    elif isinstance(payload, dict) and isinstance(
        payload.get('chapters'), list
    ):
        rows = payload['chapters']

    else:
        raise ValueError(
            'Expected a list of public chapters '
            'or {"chapters": [...]}'
        )

    if not all(
        isinstance(row, dict) for row in rows
    ):
        raise ValueError(
            'Malformed chapter collection'
        )

    return rows


def is_visible(row: dict) -> bool:

    if (
        row.get('isPublic') is False
        or row.get('websitePublic') is False
        or row.get('網站公開') is False
        or row.get('published') is False
    ):
        return False

    status = row.get(
        'status',
        row.get('發布狀態')
    )

    if status is not None:

        if isinstance(status, dict):
            status = status.get('name')

        if str(status).strip() not in (
            '已發布',
            '已發佈',
            'published',
            'Published'
        ):
            return False

    return True


def make_url(
    work_id: str,
    row: dict,
    base_url: str
) -> str | None:

    # First Note of Love
    if work_id == 'first-note':

        public_id = str(
            row.get('id')
            or row.get('order')
            or ''
        ).strip()

        if (
            not public_id
            or len(public_id) > 160
            or any(
                ord(ch) < 32
                for ch in public_id
            )
        ):
            return None

        return (
            f'{base_url}#/read/'
            f'{urllib.parse.quote(public_id, safe="")}'
        )

    # Double Shuffle
    if work_id == 'shin-ji':

        public_id = row.get('id')

        if (
            not isinstance(public_id, str)
            or not SLUG.fullmatch(public_id.strip())
        ):
            return None

        return (
            f'{base_url}#/read/'
            f'{urllib.parse.quote(public_id.strip(), safe="")}'
        )

    # Other sites
    slug = str(
        row.get('slug', '')
    ).strip()

    if not SLUG.fullmatch(slug):
        return None

    slug = urllib.parse.quote(
        slug,
        safe=''
    )

    # Love Casting
    if work_id == 'love-casting':
        return f'{base_url}#/read/{slug}'

    # Top Gun and Unknown
    if work_id in ('top-gun', 'unknown'):

        section = str(
            row.get('work', '')
        ).strip()

        if not SLUG.fullmatch(section):
            return None

        return (
            f'{base_url}#read/'
            f'{urllib.parse.quote(section, safe="")}'
            f'/{slug}'
        )

    return None


def normalize(
    source_id: str,
    work: dict,
    rows: list[dict]
) -> list[dict]:

    result: list[dict] = []

    base_url = work['url']

    if (
        not base_url.startswith('https://')
        or not base_url.endswith('.pages.dev/')
    ):
        raise ValueError(
            f'Unsupported site URL for {source_id}'
        )

    for row in rows:

        # First Note publication safety
        if source_id == 'first-note' and not (
            row.get('published') is True
            and str(
                row.get('status', '')
            ).strip() in (
                '已發布',
                '已發佈'
            )
        ):
            continue

        # Double Shuffle publication safety
        if source_id == 'shin-ji' and not (
            row.get('published') is True
            and row.get('status') in (
                '已發布',
                '已發佈'
            )
            and isinstance(row.get('id'), str)
            and row['id'].strip()
            and isinstance(row.get('title'), str)
            and row['title'].strip()
            and isinstance(row.get('content'), str)
            and row['content'].strip()
        ):
            continue

        if not is_visible(row):
            continue

        title = str(
            row.get('title') or ''
        ).strip()

        url = make_url(
            source_id,
            row,
            base_url
        )

        if not title or not url:
            continue

        pair = (
            row.get('cp')
            or row.get('pairs')
            or []
        )

        if isinstance(pair, str):
            pair = [pair]

        if not isinstance(pair, list):
            pair = []

        section = row.get('work', '')

        if source_id == 'unknown':

            section = {
                'serial': 'The Distance Between Us',
                'shorts': '獨立短篇集'
            }.get(section, '')

        elif source_id == 'top-gun':

            section = {
                'song_maketh_wingman':
                    'Song Maketh Wingman',
                'top_gun_random_writings':
                    '隨寫系列'
            }.get(section, '')

        elif source_id == 'first-note':

            section = '戀習曲'

        elif source_id == 'shin-ji':

            section = '苦盡甘來未必來'

        else:

            section = ''

        result.append({
            'workId': work['id'],
            'workTitle': work['title'],
            'title': title[:250],
            'subtitle': str(
                row.get('subtitle') or ''
            )[:250],
            'section': section,
            'cp': [
                str(c)[:100]
                for c in pair
                if isinstance(c, str)
            ][:10],
            'readUrl': url,
        })

    return result


def build() -> dict:

    works_data = json.loads(
        SOURCE.read_text(
            encoding='utf-8'
        )
    )

    works = {
        w['id']: w
        for w in works_data['collections']
        if w.get('chaptersSource')
    }

    collected: list[dict] = []

    for work_id, repo in SOURCE_REPOS.items():

        if work_id not in works:
            raise ValueError(
                f'Missing {work_id} catalog entry'
            )

        url = (
            f'{BASE}{USER}/{repo}/'
            f'main/data/chapters.json'
        )

        rows = public_rows(
            read_json(url)
        )

        normalized = normalize(
            work_id,
            works[work_id],
            rows
        )

        print(
            f'{work_id}: public JSON '
            f'{len(rows)} records, indexed '
            f'{len(normalized)} usable titles'
        )

        collected.extend(normalized)

    collected.sort(
        key=lambda row: (
            row['workId'],
            row['title'].casefold()
        )
    )

    old = None

    if TARGET.exists():

        try:
            old = json.loads(
                TARGET.read_text(
                    encoding='utf-8'
                )
            )

        except (ValueError, OSError):
            pass

    new = {
        'updatedAt': dt.datetime.now(
            dt.timezone.utc
        ).isoformat(),
        'status': 'ready',
        'chapters': collected
    }

    if (
        isinstance(old, dict)
        and old.get('chapters') == collected
        and old.get('status') == 'ready'
    ):
        new['updatedAt'] = old.get('updatedAt')

    return new


def main() -> None:

    # Write only after every source succeeds.
    payload = build()

    rendered = json.dumps(
        payload,
        ensure_ascii=False,
        indent=2
    ) + '\n'

    if (
        not TARGET.exists()
        or TARGET.read_text(
            encoding='utf-8'
        ) != rendered
    ):
        TARGET.write_text(
            rendered,
            encoding='utf-8'
        )

    print(
        f'Public story index: '
        f'{len(payload["chapters"])} titles; '
        'no Notion credentials or article bodies copied.'
    )


if __name__ == '__main__':
    main()
