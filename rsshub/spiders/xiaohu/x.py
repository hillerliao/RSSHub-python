"""𝕏 速递 · 小互 AI 解读站 (https://xiaohu.ai/x/).

The page is client-rendered; entries come from the site's own JSON API:

    GET https://xiaohu.ai/m/api/x/days                      -> available days
    GET https://xiaohu.ai/m/api/x/day?date=YYYY-MM-DD&lang= -> one day of tweets

Each tweet carries the Chinese translation (``tx``), the original text (``o``),
optional quoted/retweeted tweet (``in``), media (``m``) and engagement counts.
"""
import re
import time
from datetime import datetime
from html import escape
from urllib.parse import urlsplit

import requests

from rsshub.extensions import cache
from rsshub.utils import DEFAULT_HEADERS, fetch_with_deadline

SITE = 'https://xiaohu.ai'
API = SITE + '/m/api/x'
LANGS = ('zh', 'en', 'ja')
# The API returns ~1100 entries per day; keep the feed bounded so readers
# do not pull a multi-megabyte document on every refresh.
MAX_ITEMS = 1000
# Default page of one day's feed; readers rarely need all ~1100 entries.
DEFAULT_ITEMS = 100
DAYS_CACHE_KEY = 'xiaohu:x:days'
XML_INVALID = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]')


def clean(value):
    return XML_INVALID.sub('', str(value or '')).strip()


def text_html(value):
    return escape(clean(value)).replace('\n', '<br>')


def safe_url(value):
    url = clean(value)
    parts = urlsplit(url)
    if parts.scheme in ('http', 'https') and parts.netloc:
        return url
    return ''


def media_html(media):
    html = ''
    for entry in media or []:
        url = safe_url(entry.get('u'))
        if not url:
            continue
        attr = escape(url, quote=True)
        if entry.get('v'):
            video = safe_url(entry.get('vu'))
            if url.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.gif')):
                html += f'<p><img src="{attr}" alt=""></p>'
            if video:
                html += f'<p><a href="{escape(video, quote=True)}">▶ 视频</a></p>'
            else:
                html += f'<p><a href="{attr}">▶ 视频</a></p>'
        else:
            html += f'<p><img src="{attr}" alt=""></p>'
    return html


def first_line(value, limit=120):
    line = clean(value).split('\n', 1)[0]
    return line if len(line) <= limit else line[:limit - 1] + '…'


def parse_item(tweet, accounts):
    tweet_id = clean(tweet.get('id'))
    link = safe_url(tweet.get('u'))
    if not tweet_id or not link:
        return None
    handle = clean(tweet.get('h'))
    account = accounts.get(handle.lower()) or {}
    name = clean(account.get('n')) or handle or 'X'
    quoted = tweet.get('in') or {}
    quoted_handle = clean(quoted.get('h'))
    quoted_link = safe_url(quoted.get('u'))
    quoted_name = clean((accounts.get(quoted_handle.lower()) or {}).get('n')) or quoted_handle
    kind = clean(tweet.get('k'))
    translated = clean(tweet.get('tx'))
    original = clean(tweet.get('o'))
    if kind == 'rt' and quoted:
        headline = clean(quoted.get('tx')) or clean(quoted.get('o'))
    else:
        headline = translated or original

    description = ''
    role = ' · '.join(part for part in (clean(account.get('g')),
                                        clean(account.get('r'))[:80]) if part)
    header = f'<strong>{escape(name)}</strong> @{escape(handle)}'
    if role:
        header += f' · {escape(role)}'
    description += f'<p>{header}</p>'

    if kind == 'rt' and quoted:
        description += (f'<p><em>转推 @{escape(quoted_handle)}'
                        f'（{escape(quoted_name)}）</em></p>')
        if translated:
            description += f'<p>{text_html(translated)}</p>'
        if headline:
            description += f'<blockquote><p>{text_html(headline)}</p></blockquote>'
        if original and original != headline:
            description += f'<blockquote><p>{text_html(original)}</p></blockquote>'
        description += media_html(quoted.get('m'))
        if quoted_link:
            description += f'<p><a href="{escape(quoted_link, quote=True)}">查看原推</a></p>'
    else:
        if translated:
            description += f'<p>{text_html(translated)}</p>'
        if original and original != translated:
            description += (f'<blockquote><p><small>原文</small><br>'
                            f'{text_html(original)}</p></blockquote>')
        if kind == 'quote' and quoted:
            quote_header = f'@{escape(quoted_handle)}（{escape(quoted_name)}）'
            quote_body = clean(quoted.get('tx')) or clean(quoted.get('o'))
            description += f'<blockquote><p><small>引用 {quote_header}</small>'
            if quote_body:
                description += f'<br>{text_html(quote_body)}'
            description += '</p>'
            description += media_html(quoted.get('m'))
            description += '</blockquote>'

    description += media_html(tweet.get('m'))

    stats = []
    for label, key in (('赞', 'lk'), ('转', 'rt'), ('阅', 'vw')):
        value = tweet.get(key)
        if isinstance(value, int) and value:
            stats.append(f'{label} {value}')
    category = clean(tweet.get('c'))
    if category:
        stats.append(escape(category))
    if stats:
        description += f'<p><small>{" · ".join(stats)}</small></p>'
    footer_label = ('本条链接' if kind == 'rt' and quoted_link
                    and quoted_link != link else '查看原推')
    description += (f'<p><a href="{escape(link, quote=True)}">{footer_label}</a> · '
                    f'<a href="{SITE}/x/">𝕏 速递</a></p>')

    if kind == 'rt' and quoted:
        title = f'{name} 转推 @{quoted_handle}：{first_line(headline) or "[媒体]"}'
    else:
        title = f'{name}：{first_line(headline) or "[图片/视频]"}'

    return {
        'title': clean(title),
        'link': link,
        'description': description,
        'pubDate': clean(tweet.get('at')),
        'author': clean(name),
    }


def get_json(url, attempts=3):
    """Fetch JSON, retrying on the connection resets this host hands out."""
    # One day payload is ~700 KB gzipped and often takes 5-8 s to arrive.
    payload = None
    for attempt in range(1, attempts + 1):
        try:
            response = fetch_with_deadline(url, headers=DEFAULT_HEADERS,
                                           deadline=25.0, timeout=20.0)
            payload = response.json()
            break
        except (requests.ConnectionError, requests.Timeout):
            if attempt == attempts:
                raise
            time.sleep(1.5 * attempt)
    if not isinstance(payload, dict):
        raise ValueError('Xiaohu API returned an invalid response')
    return payload


def available_days():
    cached = cache.get(DAYS_CACHE_KEY)
    if cached:
        return cached
    payload = get_json(f'{API}/days')
    days = [clean(day.get('d')) for day in payload.get('days') or []
            if isinstance(day, dict)]
    days = [day for day in days if day]
    if not days:
        raise ValueError('Xiaohu API returned no available days')
    cache.set(DAYS_CACHE_KEY, days, timeout=1800)
    return days


def ctx(date=None, lang='zh', account=None, category=None, limit=DEFAULT_ITEMS):
    if lang not in LANGS:
        raise ValueError(f'unsupported lang: {lang}')
    if date is not None:
        datetime.strptime(date, '%Y-%m-%d')
        days = available_days()
        if date not in days:
            raise LookupError(f'date not available: {date}')
    else:
        days = available_days()

    payload = get_json(f'{API}/day?date={date or days[0]}&lang={lang}')
    tweets = payload.get('tw')
    if not isinstance(tweets, list):
        raise ValueError('Xiaohu API returned an invalid day payload')
    accounts = payload.get('acc') if isinstance(payload.get('acc'), dict) else {}

    wanted_account = clean(account).lower() or None
    wanted_category = clean(category) or None
    items = []
    seen = set()
    for tweet in tweets:
        if not isinstance(tweet, dict):
            continue
        if wanted_account and clean(tweet.get('h')).lower() != wanted_account:
            continue
        if wanted_category and clean(tweet.get('c')) != wanted_category:
            continue
        item = parse_item(tweet, accounts)
        if item and item['link'] not in seen:
            seen.add(item['link'])
            items.append(item)
    if tweets and not items:
        raise LookupError('Xiaohu day contains no matching entries')
    items.sort(key=lambda item: item['pubDate'], reverse=True)
    try:
        keep = int(limit)
    except (TypeError, ValueError):
        keep = DEFAULT_ITEMS
    items = items[:max(1, min(keep, MAX_ITEMS))]

    day = clean(payload.get('date')) or date or days[0]
    title = f'𝕏 速递 {day} · 小互'
    if wanted_account:
        title += f' · @{clean(account)}'
    if wanted_category:
        title += f' · {wanted_category}'
    description = (f'{day} 小互「𝕏 速递」：AI 公司、创始人与博主在 X 上的发言，'
                   f'中文翻译按时间排序。当前 {len(items)} 条（默认 {DEFAULT_ITEMS} 条，最多 {MAX_ITEMS}）；'
                   f'可用 ?date= / ?account= / ?category= / ?limit= 过滤。')
    return {
        'title': title,
        'link': f'{SITE}/x/',
        'description': description,
        'author': '小互',
        'items': items,
    }
