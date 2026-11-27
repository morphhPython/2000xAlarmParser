#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Парсер смешных будильников и старых мобильных рингтонов.

Источники:
  * WAP  — архив Runet PDA & WAP 00's-10's (будильники, юмор, приколы);
  * PHONE — старые Nokia / Sony Ericsson / Motorola / Siemens на Internet Archive;
  * MYINSTANTS — современные мемные звуки.

Скачивает MP3, WAV или оба формата. MIDI/IMY/RMF не собирает.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

# archive.org отдаёт сертификат, который есть в хранилище Windows, но не в certifi.
try:
    import truststore

    truststore.inject_into_ssl()
except ModuleNotFoundError:
    pass

try:
    import requests
except ModuleNotFoundError:
    sys.exit(
        "Не хватает библиотеки requests.\n"
        "Установите зависимости: pip install -r requirements.txt"
    )

try:
    from mutagen import File as MutagenFile
except ModuleNotFoundError:
    MutagenFile = None


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_OUT_DIR = BASE_DIR / "sounds"
CACHE_DIR = BASE_DIR / "cache"
METADATA_PATH = BASE_DIR / "metadata.json"

MYINSTANTS_API = "https://www.myinstants.com/api/v1/instants/"
MYINSTANTS_BASE = "https://www.myinstants.com"
ARCHIVE_SEARCH = "https://archive.org/advancedsearch.php"
ARCHIVE_METADATA = "https://archive.org/metadata/"
ARCHIVE_DOWNLOAD = "https://archive.org/download/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36 AlarmParser/2.0"
    ),
    "Accept": "*/*",
}

# Только то, что реально можно привести к mp3/wav.
SOURCE_EXTS = {"mp3", "wav", "m4a", "aac", "ogg", "oga", "amr", "opus"}
CONVERTIBLE_EXTS = SOURCE_EXTS
EXT_PRIORITY = {
    "mp3": 0,
    "m4a": 1,
    "aac": 2,
    "ogg": 3,
    "oga": 3,
    "opus": 3,
    "wav": 4,
    "amr": 5,
}

DEFAULT_QUERIES = [
    "просыпайся мой хозяин",
    "вставай штанишки одевай",
    "вставай хозяин",
    "пора вставать",
    "смешной будильник",
    "доброе утро",
    "подъем",
    "будильник",
    "alarm",
]

STOP_WORDS = {
    "мой", "моя", "мое", "моё", "твой", "твоя", "the", "my", "your",
    "и", "в", "на", "с", "по", "для", "от", "до", "а", "но", "или",
    "and", "or", "to", "of", "for", "a", "an", "in", "on", "with",
}

SYNONYMS = {
    "alarm": ("будильник", "подъем", "вставай", "просыпайся", "wake"),
    "будильник": ("alarm", "clock", "wake"),
    "вставай": ("wake", "get up", "подъем", "просыпайся"),
    "вставать": ("wake", "подъем", "вставай"),
    "просыпайся": ("wake", "alarm", "проснись"),
    "проснись": ("wake", "просыпайся"),
    "хозяин": ("master", "owner"),
    "доброе": ("good", "morning"),
    "утро": ("morning", "good morning"),
    "подъем": ("wake", "alarm", "вставай"),
    "nokia": ("нокиа", "nokia"),
    "sony": ("ericsson", "sony ericsson"),
    "ericsson": ("sony", "sony ericsson"),
}

ALARM_WORDS = (
    "будильник", "вставай", "вставать", "просыпайся", "проснись",
    "хозяин", "утро", "подъем", "спать", "пора", "разбуди",
    "alarm", "wake", "clock", "rooster", "morning", "bell",
)

RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}

CACHE_VERSION = 3


@dataclass
class Candidate:
    title: str
    url: str
    source: str
    context: str = ""
    ext: str = ""
    size: int = 0
    page: str = ""
    priority: int = 0
    score: float = 0.0
    query: str = ""

    def key(self) -> tuple[str, str]:
        return normalize(self.title), normalize(self.context)


def log(message: str = "") -> None:
    print(message, flush=True)


def normalize(text: str) -> str:
    text = str(text).casefold().replace("ё", "е")
    text = re.sub(r"[^\w\s]+", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def dedupe_title_key(title: str) -> str:
    """Ключ для отсева повторов: без расширения, хвостовых _123456 и (2)."""
    raw = str(title).strip()
    raw = re.sub(
        r"\.(mp3|wav|m4a|aac|ogg|oga|amr|opus)\s*$", "", raw, flags=re.IGNORECASE
    )
    raw = re.sub(r"\s*\(\d+\)\s*$", "", raw)
    raw = re.sub(r"_\d{4,}\s*$", "", raw)
    return normalize(raw)


def meaningful_terms(query: str) -> list[str]:
    terms = []
    for word in normalize(query).split():
        if len(word) >= 3 and word not in STOP_WORDS and word not in terms:
            terms.append(word)
    return terms


def score_candidate(candidate: Candidate, query: str) -> float:
    title = normalize(candidate.title)
    context = normalize(candidate.context)
    q = normalize(query)
    terms = meaningful_terms(query)
    score = 0.0

    if q and q in title:
        score += 20
    elif q and q in context:
        score += 8

    for term in terms:
        if term in title:
            score += 5
        elif term in context:
            score += 2
        for synonym in SYNONYMS.get(term, ()):
            synonym = normalize(synonym)
            if synonym and synonym in title:
                score += 2
            elif synonym and synonym in context:
                score += 1

    for word in ALARM_WORDS:
        if word in title:
            score += 1

    return score


def sanitize_filename(name: str) -> str:
    name = html.unescape(str(name)).replace("\u00a0", " ")
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    name = name[:85].rstrip(" .")
    if not name:
        name = "alarm"
    if name.upper() in RESERVED_NAMES:
        name = "_" + name
    return name


def unique_path(directory: Path, base: str, suffix: str, used: set[str]) -> Path:
    base = sanitize_filename(base)
    candidate = f"{base}{suffix}"
    index = 2
    while candidate.casefold() in used or (directory / candidate).exists():
        candidate = f"{base} ({index}){suffix}"
        index += 1
    used.add(candidate.casefold())
    return directory / candidate


def format_size(size: int) -> str:
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} МБ"
    return f"{size / 1024:.0f} КБ"


def ext_from_name(name: str) -> str:
    return Path(urllib.parse.unquote(name)).suffix.lower().lstrip(".")


def load_cache(path: Path, max_age_days: float) -> list[Candidate] | None:
    if not path.exists():
        return None
    if max_age_days > 0 and time.time() - path.stat().st_mtime > max_age_days * 86400:
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if data.get("version") != CACHE_VERSION:
        return None
    try:
        return [Candidate(**item) for item in data.get("items", [])]
    except TypeError:
        return None


def save_cache(path: Path, candidates: list[Candidate]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": CACHE_VERSION,
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "items": [asdict(item) for item in candidates],
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )


class ArchiveClient:
    """Небольшой клиент Internet Archive с повторами и понятными ошибками."""

    def __init__(self, session: requests.Session, timeout: float, max_listing_mb: float):
        self.session = session
        self.timeout = timeout
        self.max_listing_bytes = int(max_listing_mb * 1024 * 1024)

    def _get(self, url: str, **kwargs) -> requests.Response:
        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                response = self.session.get(url, timeout=(15, self.timeout), **kwargs)
                if response.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(f"HTTP {response.status_code}")
                response.raise_for_status()
                return response
            except requests.exceptions.SSLError as exc:
                raise RuntimeError(
                    "SSL-ошибка при обращении к archive.org. "
                    "Установите truststore: pip install truststore"
                ) from exc
            except requests.RequestException as exc:
                last_error = exc
                if attempt < 3:
                    time.sleep(2 * attempt)
        raise RuntimeError(f"archive.org не отвечает: {last_error}")

    def metadata(self, identifier: str) -> dict:
        response = self._get(ARCHIVE_METADATA + urllib.parse.quote(identifier))
        try:
            return response.json()
        except ValueError as exc:
            raise RuntimeError("archive.org вернул не JSON (возможно, сайт временно недоступен)") from exc

    def search(self, query: str, rows: int = 20, sort: str | None = None) -> list[dict]:
        params = {
            "q": query,
            "fl[]": ["identifier", "title", "year", "downloads"],
            "rows": rows,
            "page": 1,
            "output": "json",
        }
        if sort:
            params["sort[]"] = sort
        response = self._get(ARCHIVE_SEARCH, params=params)
        try:
            data = response.json()
        except ValueError as exc:
            raise RuntimeError("archive.org вернул не JSON при поиске") from exc
        return data.get("response", {}).get("docs", [])

    def zip_listing(self, identifier: str, zip_name: str) -> str:
        url = (
            ARCHIVE_DOWNLOAD
            + urllib.parse.quote(identifier)
            + "/"
            + urllib.parse.quote(zip_name)
            + "/"
        )
        response = self._get(url, stream=True)
        chunks = []
        total = 0
        for chunk in response.iter_content(chunk_size=65536):
            if not chunk:
                continue
            total += len(chunk)
            if total > self.max_listing_bytes:
                response.close()
                raise RuntimeError(f"листинг ZIP больше {self.max_listing_bytes // (1024 * 1024)} МБ")
            chunks.append(chunk)
        text = b"".join(chunks).decode(response.encoding or "utf-8", errors="replace")
        if "Temporarily Offline" in text[:10000]:
            raise RuntimeError("Internet Archive временно недоступен")
        return text


def find_ffmpeg() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def convert_audio(ffmpeg: str, source: Path, target: Path, fmt: str) -> None:
    codec = ["-c:a", "libmp3lame", "-b:a", "192k"] if fmt == "mp3" else ["-c:a", "pcm_s16le"]
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(source), "-vn", "-ac", "1", "-ar", "44100",
        *codec, str(target),
    ]
    result = subprocess.run(
        command, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ffmpeg завершился с ошибкой")


WAP_ITEMS = {
    "pda_alarm_sounds": {
        "title": "Runet WAP/PDA — будильники",
        "default": True,
    },
    "pda_ringtones_humor": {
        "title": "Runet WAP/PDA — юмор и приколы",
        "default": True,
    },
    "pda_audio_pranks": {
        "title": "Runet WAP/PDA — розыгрыши",
        "default": False,
    },
    "pda_sounds_for_sms": {
        "title": "Runet WAP/PDA — SMS-звуки",
        "default": False,
    },
    "pda_sounds_from_movies": {
        "title": "Runet WAP/PDA — кино и мультфильмы",
        "default": False,
    },
    "pda_ads_ringtones": {
        "title": "Runet WAP/PDA — реклама",
        "default": False,
    },
    "pda_named_based_ringtones": {
        "title": "Runet WAP/PDA — именные",
        "default": False,
    },
    "pda_games_ringtones": {
        "title": "Runet WAP/PDA — игры",
        "default": False,
    },
    "pda_animals_ringtones": {
        "title": "Runet WAP/PDA — животные",
        "default": False,
    },
}

PHONE_ITEMS = {
    "nokia-tune": "Nokia E52 — сигналы будильника",
    "rockstar_202608": "Sony Ericsson W300i (2006)",
    "sonyericsson_w8_ringtones": "Sony Ericsson W8",
    "nokia-7260-rm-17-ringtones-date-29-03-2005": "Nokia 7260 (2005)",
    "nokia-6131-rm-115-ringtones-date-15-02-2006": "Nokia 6131 (2006)",
    "nokia-6270-rm-56-ringtones-date-15-06-2005": "Nokia 6270 (2005)",
    "nokia-6680-rm-36-ringtones-date-24-02-2005": "Nokia 6680 (2005)",
    "nokia-3220-rh-37-ringtones-date-02-06-2007": "Nokia 3220 (2007)",
    "nokia-6030-rm-74-ringtones-date-31-07-2005": "Nokia 6030 (2005)",
    "nokia-1110i-rh-93-ringtones-date-20-08-2006": "Nokia 1110i (2006)",
    "nokia-5220xmRingtonesAlertTones": "Nokia 5220 XM (2008)",
    "20050101-nokia": "Nokia 2005",
    "20060911-nokia": "Nokia 6233 (2006)",
    "floating_202404": "Nokia E71 (2008)",
    "Nokiaringingphonetones-n-sf2": "Nokia 2005 — тоны",
    "ultimate-nokia-ringtone-collection_202304": "Ultimate Nokia Ringtone Collection",
    "nokia_202303": "Nokia (2000)",
    "nokia_iphone": "Nokia iPhone (мем)",
    "thomas-tibert-ringtones": "Nokia / Sony Ericsson — Thomas Tibert",
    "great-midi-archive-polyphonic-ringtones-nokia-siemens-sony-ericsson-imy-rmf-4-csb-by-copperkidd": "Nokia / Siemens / Sony Ericsson (2004)",
    "c333_rt": "Motorola C333",
    "hq-motorola-ringtones": "Motorola HQ MP3 (2003)",
    "motorola-radio-tones": "Motorola Radio Tones",
    "oldringtonesm": "Motorola Rokr (1999)",
    "transmission_202608": "Motorola Milestone (2009)",
    "ringtone-motorola-nextel_202303": "Motorola Nextel",
    "siemens-gigaset-s450-ringtones": "Siemens Gigaset S450",
    "samsung-gt-s5230-ringtones": "Samsung GT-S5230 (2009)",
    "nec-n703id-ringtones": "NEC N703iD (2007)",
    "smaftune": "SMAF-тоны (2001)",
    "cherrymobile-oldringtones": "Cherry Mobile — старые рингтоны",
    "classic-ringtones-24022026": "Classic Ringtones Collection",
    "changelog_20220521": "Стандартные рингтоны и будильники разных телефонов",
}


def archive_download_url(identifier: str, filename: str) -> str:
    return (
        ARCHIVE_DOWNLOAD
        + urllib.parse.quote(identifier)
        + "/"
        + urllib.parse.quote(filename, safe="/")
    )


def parse_zip_listing(
    text: str,
    identifier: str,
    context: str,
    source: str,
    priority: int,
    allowed_exts: set[str],
) -> list[Candidate]:
    entries: list[Candidate] = []
    seen: set[str] = set()
    link_re = re.compile(r'<a href="([^"]+)">(.*?)</a>', flags=re.IGNORECASE | re.DOTALL)
    for href, _label in link_re.findall(text):
        href = html.unescape(href).strip()
        if not href or href.startswith("#"):
            continue
        full_url = urllib.parse.urljoin("https://archive.org", href)
        parsed = urllib.parse.urlparse(full_url)
        path = urllib.parse.unquote(parsed.path)
        if path.endswith("/"):
            continue
        name = path.split("/")[-1]
        ext = ext_from_name(name)
        if ext not in allowed_exts or not name or full_url in seen:
            continue
        seen.add(full_url)
        entries.append(
            Candidate(
                title=Path(name).stem,
                url=full_url,
                source=source,
                context=context,
                ext=ext,
                size=0,
                page=f"https://archive.org/details/{identifier}",
                priority=priority,
            )
        )
    return entries


def dedupe_by_title(entries: list[Candidate]) -> list[Candidate]:
    """Убирает дубли MP3/WAV одного и того же трека, оставляя лучший формат."""
    best: dict[tuple[str, str], Candidate] = {}
    for entry in entries:
        key = entry.key()
        old = best.get(key)
        if old is None or EXT_PRIORITY.get(entry.ext, 99) < EXT_PRIORITY.get(old.ext, 99):
            best[key] = entry
    return list(best.values())


def candidates_from_metadata(
    client: ArchiveClient,
    identifier: str,
    metadata: dict,
    source: str,
    priority: int,
    fallback_title: str,
    allowed_exts: set[str],
    dedupe_titles: bool,
    zip_filter: tuple[str, ...] | None = None,
    max_zips: int = 500,
) -> list[Candidate]:
    meta = metadata.get("metadata") or {}
    title = meta.get("title") or fallback_title
    if isinstance(title, list):
        title = " ".join(str(part) for part in title)
    title = html.unescape(str(title))
    year = meta.get("year")
    context = f"{title} ({year})" if year else title
    files = metadata.get("files") or []
    zips = [
        str(item.get("name"))
        for item in files
        if str(item.get("name", "")).lower().endswith(".zip")
    ]
    if zip_filter:
        zips = [
            name for name in zips
            if any(token in name.casefold() for token in zip_filter)
        ]
    if len(zips) > max_zips:
        log(f"    ZIP: беру первые {max_zips} из {len(zips)}")
        zips = zips[:max_zips]

    entries: list[Candidate] = []
    if zips:
        log(f"    ZIP-архивов: {len(zips)}")

        def load_zip(zip_name: str) -> list[Candidate]:
            listing = client.zip_listing(identifier, zip_name)
            return parse_zip_listing(
                listing, identifier, context, source, priority, allowed_exts
            )

        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = {executor.submit(load_zip, name): name for name in zips}
            for future in as_completed(futures):
                zip_name = futures[future]
                try:
                    found = future.result()
                except Exception as exc:
                    log(f"    ! ZIP {zip_name}: {exc}")
                    continue
                log(f"    ZIP {zip_name}: {len(found)}")
                entries.extend(found)
    else:
        for item in files:
            name = item.get("name")
            if not name:
                continue
            ext = ext_from_name(name)
            if ext not in allowed_exts:
                continue
            entries.append(
                Candidate(
                    title=Path(urllib.parse.unquote(name)).stem,
                    url=archive_download_url(identifier, name),
                    source=source,
                    context=context,
                    ext=ext,
                    size=int(item.get("size") or 0),
                    page=f"https://archive.org/details/{identifier}",
                    priority=priority,
                )
            )

    if dedupe_titles:
        entries = dedupe_by_title(entries)
    return entries


class MyInstantsSource:
    name = "myinstants"
    priority = 1

    def __init__(self, session: requests.Session, timeout: float):
        self.session = session
        self.timeout = timeout

    def _api_search(self, query: str, max_results: int) -> list[dict]:
        results: list[dict] = []
        url = MYINSTANTS_API
        params = {"name": query}
        while url and len(results) < max_results:
            response = self.session.get(
                url, params=params, timeout=(10, self.timeout)
            )
            response.raise_for_status()
            data = response.json()
            results.extend(data.get("results") or [])
            next_url = data.get("next")
            url = urllib.parse.urljoin(MYINSTANTS_BASE, next_url) if next_url else ""
            params = None
            if url and len(results) < max_results:
                time.sleep(0.25)
        return results

    def search(self, query: str, limit: int) -> list[Candidate]:
        raw = self._api_search(query, max(limit * 3, 12))
        if not raw:
            words = [
                word for word in re.findall(r"[\w\-]+", query, flags=re.UNICODE)
                if len(word) >= 4
            ]
            for word in sorted(words, key=len, reverse=True):
                raw = self._api_search(word, max(limit * 3, 12))
                if raw:
                    break

        found: list[Candidate] = []
        for item in raw:
            sound_url = (item.get("sound") or "").strip()
            if not sound_url:
                continue
            slug = item.get("slug") or ""
            candidate = Candidate(
                title=item.get("name") or "MyInstants sound",
                url=sound_url,
                source=self.name,
                context="MyInstants — мемные звуки",
                ext=ext_from_name(sound_url) or "mp3",
                page=f"{MYINSTANTS_BASE}/ru/instant/{slug}/" if slug else "",
                priority=self.priority,
            )
            score = score_candidate(candidate, query)
            if score > 0:
                found.append(replace(candidate, score=score, query=query))

        found.sort(key=lambda item: (-item.score, len(item.title), item.title))
        return found[: limit * 4]


class WapSource:
    name = "wap"
    priority = 3

    def __init__(
        self,
        client: ArchiveClient,
        cache_dir: Path,
        refresh: bool,
        cache_days: float,
        all_items: bool,
        allowed_exts: set[str],
    ):
        self.client = client
        self.cache_dir = cache_dir
        self.refresh = refresh
        self.cache_days = cache_days
        self.all_items = all_items
        self.allowed_exts = allowed_exts
        self.candidates: list[Candidate] = []
        self._load()

    def _load(self) -> None:
        items = {
            identifier: meta
            for identifier, meta in WAP_ITEMS.items()
            if self.all_items or meta["default"]
        }
        for identifier, meta in items.items():
            cache_path = self.cache_dir / f"wap_{identifier}.json"
            cached = None if self.refresh else load_cache(cache_path, self.cache_days)
            if cached is not None:
                log(f"  [cache] {meta['title']}: {len(cached)} звуков")
                self.candidates.extend(cached)
                continue
            log(f"  {meta['title']}...")
            try:
                metadata = self.client.metadata(identifier)
                entries = candidates_from_metadata(
                    self.client,
                    identifier,
                    metadata,
                    self.name,
                    self.priority,
                    meta["title"],
                    self.allowed_exts,
                    dedupe_titles=False,
                )
            except Exception as exc:
                log(f"    ! {exc}")
                continue
            save_cache(cache_path, entries)
            log(f"    звуков: {len(entries)}")
            self.candidates.extend(entries)

    def search(self, query: str, limit: int) -> list[Candidate]:
        scored: list[Candidate] = []
        for candidate in self.candidates:
            score = score_candidate(candidate, query)
            if score > 0:
                scored.append(replace(candidate, score=score, query=query))
        scored.sort(key=lambda item: (-item.score, len(item.title), item.title))
        return scored[: limit * 4]


class PhoneSource:
    name = "phones"
    priority = 2

    def __init__(
        self,
        client: ArchiveClient,
        cache_dir: Path,
        refresh: bool,
        cache_days: float,
        discover: bool,
        max_discover: int,
        allowed_exts: set[str],
        deep: bool = False,
    ):
        self.client = client
        self.cache_dir = cache_dir
        self.refresh = refresh
        self.cache_days = cache_days
        self.allowed_exts = allowed_exts
        self.deep = deep
        self.items = dict(PHONE_ITEMS)
        if discover:
            self._discover(max_discover)
        self.candidates: list[Candidate] = []
        self._load()

    def _discover(self, max_items: int) -> None:
        query = (
            '(title:(nokia OR "sony ericsson" OR motorola OR siemens) '
            'AND (ringtones OR ringtone OR "alarm tones")) '
            "AND mediatype:audio AND year:[1998 TO 2012]"
        )
        log("  Ищу дополнительные старые коллекции на archive.org...")
        try:
            docs = self.client.search(query, rows=max_items * 2, sort="downloads desc")
        except Exception as exc:
            log(f"    ! поиск не удался: {exc}")
            return
        added = 0
        for doc in docs:
            identifier = doc.get("identifier")
            if not identifier or identifier in self.items:
                continue
            self.items[identifier] = doc.get("title") or identifier
            added += 1
            if added >= max_items:
                break
        log(f"    добавлено коллекций: {added}")

    def _load(self) -> None:
        for identifier, label in self.items.items():
            cache_path = self.cache_dir / (
                f"phone_{identifier}{'_deep' if self.deep else ''}.json"
            )
            cached = None if self.refresh else load_cache(cache_path, self.cache_days)
            if cached is not None:
                log(f"  [cache] {label}: {len(cached)} звуков")
                self.candidates.extend(cached)
                continue
            log(f"  {label}...")
            try:
                metadata = self.client.metadata(identifier)
                entries = candidates_from_metadata(
                    self.client,
                    identifier,
                    metadata,
                    self.name,
                    self.priority,
                    label,
                    self.allowed_exts,
                    dedupe_titles=True,
                    max_zips=500 if self.deep else 12,
                )
            except Exception as exc:
                log(f"    ! {exc}")
                continue
            save_cache(cache_path, entries)
            log(f"    звуков: {len(entries)}")
            self.candidates.extend(entries)

    def search(self, query: str, limit: int) -> list[Candidate]:
        scored: list[Candidate] = []
        for candidate in self.candidates:
            score = score_candidate(candidate, query)
            if score > 0:
                scored.append(replace(candidate, score=score, query=query))
        scored.sort(key=lambda item: (-item.score, len(item.title), item.title))
        return scored[: limit * 4]


def find_mp3_sync(data: bytes) -> int | None:
    for index in range(min(len(data) - 1, 8192)):
        if data[index] == 0xFF and (data[index + 1] & 0xE0) == 0xE0:
            return index
    return None


def trim_leading_padding(path: Path, ext: str) -> bool:
    """Срезает нулевой мусор перед MP3-кадром (в архивах такие файлы есть)."""
    if ext.lower() != "mp3":
        return False
    try:
        data = path.read_bytes()
    except OSError:
        return False
    if data.startswith(b"ID3"):
        return False
    index = find_mp3_sync(data[:8192])
    if index is None or index == 0:
        return False
    path.write_bytes(data[index:])
    return True


def looks_like_audio(path: Path, ext: str) -> bool:
    try:
        with path.open("rb") as fh:
            head = fh.read(4096)
    except OSError:
        return False
    if not head:
        return False
    low = head.lower()
    if low.startswith(b"<!doctype") or low.startswith(b"<html"):
        return False
    ext = ext.lower()
    if ext == "mp3":
        return head.startswith(b"ID3") or find_mp3_sync(head) is not None
    if ext == "wav":
        return b"RIFF" in head or b"RF64" in head
    if ext in ("m4a", "aac"):
        return b"ftyp" in head or (head[0] == 0xFF and (head[1] & 0xF0) == 0xF0)
    if ext in ("ogg", "oga", "opus"):
        return b"OggS" in head
    if ext == "amr":
        return b"#!AMR" in head
    return True


def audio_duration(path: Path) -> float | None:
    if MutagenFile is None:
        return None
    try:
        audio = MutagenFile(path)
        if audio is not None and audio.info is not None:
            return float(audio.info.length)
    except Exception:
        return None
    return None


def download_to_temp(
    session: requests.Session,
    url: str,
    out_dir: Path,
    ext: str,
    max_bytes: int,
    timeout: float,
) -> tuple[Path, int, str]:
    suffix = f".part.{ext}" if ext else ".part"
    fd, temp_name = tempfile.mkstemp(prefix=".alarm_", suffix=suffix, dir=out_dir)
    os.close(fd)
    temp_path = Path(temp_name)
    last_error: Exception | None = None

    try:
        for attempt in range(1, 4):
            try:
                with session.get(
                    url, headers=HEADERS, stream=True, timeout=(15, timeout)
                ) as response:
                    response.raise_for_status()
                    declared = response.headers.get("Content-Length")
                    declared_size = 0
                    if declared:
                        try:
                            declared_size = int(declared)
                        except (TypeError, ValueError):
                            declared_size = 0
                    if declared_size > max_bytes:
                        raise ValueError(
                            f"файл больше {max_bytes / (1024 * 1024):.0f} МБ"
                        )

                    digest = hashlib.sha256()
                    size = 0
                    with temp_path.open("wb") as fh:
                        for chunk in response.iter_content(chunk_size=65536):
                            if not chunk:
                                continue
                            size += len(chunk)
                            if size > max_bytes:
                                raise ValueError(
                                    f"файл больше {max_bytes / (1024 * 1024):.0f} МБ"
                                )
                            fh.write(chunk)
                            digest.update(chunk)

                if size < 1024:
                    raise ValueError("файл слишком маленький")
                if trim_leading_padding(temp_path, ext):
                    size = temp_path.stat().st_size
                    digest = hashlib.sha256(temp_path.read_bytes())
                if not looks_like_audio(temp_path, ext):
                    raise ValueError("сервер вернул не аудио")
                return temp_path, size, digest.hexdigest()
            except Exception as exc:
                last_error = exc
                temp_path.unlink(missing_ok=True)
                if attempt < 3:
                    time.sleep(1.5 * attempt)
        raise RuntimeError(str(last_error))
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def load_metadata(path: Path) -> dict:
    if not path.exists():
        return {"sounds": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"sounds": []}
    if not isinstance(data, dict) or not isinstance(data.get("sounds"), list):
        return {"sounds": []}
    return data


def save_metadata(path: Path, metadata: dict) -> None:
    path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def entry_files_exist(entry: dict, base_dir: Path) -> bool:
    files = entry.get("files") or []
    return bool(files) and all((base_dir / str(name)).exists() for name in files)


def entry_satisfies_format(entry: dict, fmt: str) -> bool:
    exts = {Path(str(name)).suffix.lower().lstrip(".") for name in entry.get("files", [])}
    if fmt == "mp3":
        return "mp3" in exts
    if fmt == "wav":
        return "wav" in exts
    return {"mp3", "wav"}.issubset(exts)


def upsert_metadata(metadata: dict, entry: dict) -> None:
    sounds = metadata.setdefault("sounds", [])
    sounds[:] = [
        item
        for item in sounds
        if item.get("url") != entry.get("url")
        and not (entry.get("sha256") and item.get("sha256") == entry.get("sha256"))
    ]
    sounds.append(entry)
    metadata["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")


def source_label(candidate: Candidate) -> str:
    if candidate.source == "wap":
        return "WAP"
    if candidate.source == "myinstants":
        return "MyInstants"
    context = candidate.context.casefold()
    if "sony ericsson" in context:
        return "Sony Ericsson"
    for brand in ("nokia", "motorola", "siemens", "samsung", "alcatel"):
        if brand in context:
            return brand.title()
    return "Phone"


def is_supported(candidate: Candidate, fmt: str, ffmpeg: str | None) -> bool:
    ext = candidate.ext.lower()
    if ext not in SOURCE_EXTS:
        return False
    if fmt == "both":
        return ffmpeg is not None
    if ext == fmt:
        return True
    return ffmpeg is not None


HARVEST_WORDS = (
    "будильник", "вставай", "просыпайся", "проснись", "хозяин", "утро",
    "подъем", "разбуди", "прикол", "смешн", "юмор", "ржач", "мем",
    "alarm", "wake", "morning", "rooster", "clock",
)


def harvest_rank(candidate: Candidate) -> int:
    text = normalize(candidate.title + " " + candidate.context)
    rank = sum(3 for word in HARVEST_WORDS if word in text)
    for brand in ("nokia", "sony", "ericsson", "motorola", "siemens"):
        if brand in text:
            rank += 2
            break
    if candidate.ext == "mp3":
        rank += 1
    return rank


def select_candidates(
    sources: list,
    queries: list[str],
    limit: int,
    fmt: str,
    ffmpeg: str | None,
    max_total: int,
    exclude_urls: set[str] | None = None,
    exclude_titles: set[str] | None = None,
    harvest: bool = False,
) -> list[Candidate]:
    exclude_urls = exclude_urls or set()
    exclude_titles = exclude_titles or set()

    if harvest:
        log("Режим «всё»: беру весь каталог коллекций...")
        pool: list[Candidate] = []
        for source in sources:
            items = getattr(source, "candidates", None)
            if not items:
                if source.name == "myinstants":
                    log(f"  {source.name}: добираю мемы по запросам")
                    for term in ("alarm", "ringtone", "будильник", "meme"):
                        try:
                            pool.extend(source.search(term, 20))
                        except Exception as exc:
                            log(f"    ! {term}: {exc}")
                    continue
                log(f"  {source.name}: нет каталога для режима «всё», пропускаю")
                continue
            log(f"  {source.name}: {len(items)} звуков")
            pool.extend(items)

        by_title: dict[str, Candidate] = {}
        for candidate in pool:
            if candidate.url in exclude_urls:
                continue
            title_key = dedupe_title_key(candidate.title)
            if title_key in exclude_titles:
                continue
            candidate = replace(candidate, score=float(harvest_rank(candidate)))
            old = by_title.get(title_key)
            if old is None or candidate.score > old.score:
                by_title[title_key] = candidate
        result = list(by_title.values())
        result.sort(
            key=lambda item: (
                -item.score, item.priority, len(item.title), item.title
            )
        )
        log(f"  доступно новых: {len(result)}")
        if len(result) > max_total:
            log(f"  беру первые {max_total} (--max-total)")
            result = result[:max_total]
        return result

    selected: dict[str, Candidate] = {}
    seen_titles = set(exclude_titles)
    for query in queries:
        log(f"Ищу: {query}")
        pool = []
        for source in sources:
            try:
                found = source.search(query, limit)
            except Exception as exc:
                log(f"  ! {source.name}: {exc}")
                continue
            supported = [item for item in found if is_supported(item, fmt, ffmpeg)]
            log(f"  {source.name}: {len(supported)}")
            pool.extend(supported)

        by_url = {}
        for candidate in pool:
            if candidate.url in exclude_urls:
                continue
            old = by_url.get(candidate.url)
            if old is None or candidate.score > old.score:
                by_url[candidate.url] = candidate
        pool = list(by_url.values())
        pool.sort(key=lambda item: (-item.score, -item.priority, len(item.title), item.title))

        chosen: list[Candidate] = []
        for candidate in pool:
            title_key = dedupe_title_key(candidate.title)
            if title_key in seen_titles:
                continue
            chosen.append(candidate)
            seen_titles.add(title_key)
            if len(chosen) >= limit:
                break

        log(f"  выбрано: {len(chosen)}")
        for candidate in chosen:
            old = selected.get(candidate.url)
            if old is None or candidate.score > old.score:
                selected[candidate.url] = candidate

    result = list(selected.values())
    result.sort(key=lambda item: (-item.score, -item.priority, len(item.title), item.title))
    if len(result) > max_total:
        log(f"Ограничиваю общий список: {len(result)} -> {max_total}")
        result = result[:max_total]
    return result


def finalize_candidate(
    candidate: Candidate,
    temp_path: Path,
    digest: str,
    duration: float | None,
    out_dir: Path,
    fmt: str,
    ffmpeg: str | None,
    used_names: set[str],
) -> tuple[list[Path], int]:
    prefix = source_label(candidate)
    base = candidate.title
    if prefix.casefold() not in base.casefold():
        base = f"{prefix} - {base}"

    formats = ["mp3"] if fmt == "mp3" else ["wav"] if fmt == "wav" else ["mp3", "wav"]
    produced: dict[str, Path] = {}
    source_path = temp_path

    try:
        for target_fmt in formats:
            target = unique_path(out_dir, base, f".{target_fmt}", used_names)
            if candidate.ext.lower() == target_fmt:
                source_path.replace(target)
                source_path = target
            else:
                if ffmpeg is None:
                    raise RuntimeError("для конвертации нужен ffmpeg")
                convert_audio(ffmpeg, source_path, target, target_fmt)
            produced[target_fmt] = target

        if source_path.exists() and source_path not in produced.values():
            source_path.unlink(missing_ok=True)
    except Exception:
        for file in produced.values():
            file.unlink(missing_ok=True)
        if source_path.exists():
            source_path.unlink(missing_ok=True)
        raise

    files = list(produced.values())
    total_size = sum(file.stat().st_size for file in files)
    return files, total_size


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Скачивает смешные будильники и старые рингтоны Nokia/Sony Ericsson "
            "с Internet Archive, WAP-архивов и MyInstants."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Примеры:\n"
            '  python alarm_parser.py --all\n'
            '  python alarm_parser.py --all --max-total 2000\n'
            '  python alarm_parser.py --all --max-total 30 --dry-run\n'
            '  python alarm_parser.py -q "просыпайся мой хозяин" -q "вставай штанишки одевай"\n'
            '  python alarm_parser.py --sources phones -q "nokia" -q "sony ericsson" -n 8\n'
            '  python alarm_parser.py --sources wap --format both -n 5\n'
            '  python alarm_parser.py --discover --sources phones\n'
        ),
    )
    parser.add_argument(
        "-q", "--query", action="append", dest="queries",
        help="поисковый запрос (можно указать несколько раз)",
    )
    parser.add_argument(
        "-n", "--limit", type=int, default=10,
        help="сколько звуков выбрать на каждый запрос (по умолчанию 10)",
    )
    parser.add_argument(
        "--max-total", type=int, default=500,
        help="общий лимит скачиваний за запуск (по умолчанию 500)",
    )
    parser.add_argument(
        "--all", "--harvest", action="store_true", dest="harvest",
        help="не искать по словам, а выгребать весь каталог коллекций подряд",
    )
    parser.add_argument(
        "--sources", default="wap,phones,myinstants",
        help="источники через запятую: wap, phones, myinstants",
    )
    parser.add_argument(
        "--format", choices=("mp3", "wav", "both"), default="mp3",
        help="итоговый формат (по умолчанию mp3)",
    )
    parser.add_argument(
        "-o", "--out", type=Path, default=Path("sounds"),
        help="папка для звуков (по умолчанию sounds)",
    )
    parser.add_argument(
        "--min-duration", type=float, default=0.5,
        help="минимальная длительность, секунд (по умолчанию 0.5)",
    )
    parser.add_argument(
        "--max-duration", type=float, default=180.0,
        help="максимальная длительность, секунд (по умолчанию 180)",
    )
    parser.add_argument(
        "--max-size-mb", type=float, default=25.0,
        help="максимальный размер одного файла, МБ (по умолчанию 25)",
    )
    parser.add_argument(
        "--delay", type=float, default=0.5,
        help="пауза между скачиваниями, секунд (по умолчанию 0.5)",
    )
    parser.add_argument(
        "--timeout", type=float, default=90.0,
        help="таймаут чтения, секунд (по умолчанию 90)",
    )
    parser.add_argument(
        "--cache-days", type=float, default=7.0,
        help="сколько дней хранить каталоги в cache/ (по умолчанию 7)",
    )
    parser.add_argument(
        "--refresh-cache", action="store_true",
        help="заново прочитать каталоги archive.org",
    )
    parser.add_argument(
        "--discover", action="store_true",
        help="поискать дополнительные старые коллекции на archive.org",
    )
    parser.add_argument(
        "--max-discover", type=int, default=12,
        help="сколько дополнительных коллекций добавить (по умолчанию 12)",
    )
    parser.add_argument(
        "--wap-all", action="store_true", default=True,
        help="брать все разделы WAP/PDA-архива (включено по умолчанию)",
    )
    parser.add_argument(
        "--wap-minimal", action="store_false", dest="wap_all",
        help="только будильники и юмор из WAP/PDA-архива",
    )
    parser.add_argument(
        "--max-listing-mb", type=float, default=100.0,
        help="максимальный размер HTML-листинга ZIP, МБ (по умолчанию 100)",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="скачать заново, даже если запись уже есть в metadata.json",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="только показать, что найдено, ничего не скачивать",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    base_dir = Path(__file__).resolve().parent
    out_dir = args.out if args.out.is_absolute() else base_dir / args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = base_dir / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    metadata_path = base_dir / "metadata.json"

    queries = [query.strip() for query in (args.queries or DEFAULT_QUERIES) if query.strip()]
    if not queries and not args.harvest:
        parser.error("не задано ни одного поискового запроса")

    source_names = [name.strip().lower() for name in args.sources.split(",") if name.strip()]
    unknown_sources = set(source_names) - {"wap", "phones", "myinstants"}
    if unknown_sources:
        parser.error(f"неизвестные источники: {', '.join(sorted(unknown_sources))}")
    if not source_names:
        parser.error("не выбран ни один источник")

    if args.limit < 1:
        parser.error("--limit должен быть больше нуля")
    if args.max_total < 1:
        parser.error("--max-total должен быть больше нуля")
    if args.min_duration < 0 or args.max_duration <= args.min_duration:
        parser.error("проверьте --min-duration и --max-duration")

    ffmpeg = find_ffmpeg()
    if args.format in ("wav", "both") and not ffmpeg:
        sys.exit(
            "Для WAV нужен ffmpeg.\n"
            "Установите: pip install imageio-ffmpeg\n"
            "Или добавьте ffmpeg.exe в PATH."
        )
    if not ffmpeg:
        log("! ffmpeg не найден: смогу сохранять только готовые MP3.")
        log("  Для WAV и конвертации: pip install imageio-ffmpeg")
        log()

    if MutagenFile is None:
        log("! mutagen не установлен: длительность проверяться не будет.")
        log("  Установите: pip install -r requirements.txt")
        log()

    log("=" * 64)
    log("ПАРСЕР СМЕШНЫХ БУДИЛЬНИКОВ И СТАРЫХ РИНГТОНОВ")
    log("=" * 64)
    log(f"Источники: {', '.join(source_names)}")
    log(f"Режим: {'всё подряд' if args.harvest else 'поиск по запросам'}")
    if not args.harvest:
        log(f"Запросов: {len(queries)}, до {args.limit} звуков на запрос")
    else:
        log(f"За запуск: до {args.max_total} звуков")
    log(f"Формат: {args.format}")
    log(f"Папка: {out_dir}")
    log()

    session = requests.Session()
    session.headers.update(HEADERS)
    client = ArchiveClient(session, args.timeout, args.max_listing_mb)
    sources: list = []

    try:
        if "wap" in source_names:
            log("[WAP] Старые WAP/PDA-архивы...")
            sources.append(
                WapSource(
                    client=client,
                    cache_dir=cache_dir,
                    refresh=args.refresh_cache,
                    cache_days=args.cache_days,
                    all_items=args.wap_all,
                    allowed_exts=SOURCE_EXTS,
                )
            )
            log()

        if "phones" in source_names:
            log("[PHONE] Старые Nokia / Sony Ericsson / Motorola / Siemens...")
            sources.append(
                PhoneSource(
                    client=client,
                    cache_dir=cache_dir,
                    refresh=args.refresh_cache,
                    cache_days=args.cache_days,
                    discover=args.discover,
                    max_discover=args.max_discover,
                    allowed_exts=SOURCE_EXTS,
                    deep=args.harvest,
                )
            )
            log()

        if "myinstants" in source_names:
            log("[MYINSTANTS] Современные мемные звуки...")
            sources.append(MyInstantsSource(session, args.timeout))
            log()
    except KeyboardInterrupt:
        log("\nПрервано.")
        return 130

    metadata = load_metadata(metadata_path)
    known_urls = {
        entry.get("url")
        for entry in metadata.get("sounds", [])
        if entry.get("url")
        and entry_files_exist(entry, base_dir)
        and entry_satisfies_format(entry, args.format)
    }
    known_hashes = {
        entry.get("sha256")
        for entry in metadata.get("sounds", [])
        if entry.get("sha256")
        and entry_files_exist(entry, base_dir)
        and entry_satisfies_format(entry, args.format)
    }
    known_titles = {
        dedupe_title_key(entry.get("title", ""))
        for entry in metadata.get("sounds", [])
        if entry.get("title")
        and entry_files_exist(entry, base_dir)
        and entry_satisfies_format(entry, args.format)
    }

    log("[ПОИСК]")
    try:
        selected = select_candidates(
            sources=sources,
            queries=queries,
            limit=args.limit,
            fmt=args.format,
            ffmpeg=ffmpeg,
            max_total=args.max_total,
            exclude_urls=None if args.force else known_urls,
            exclude_titles=None if args.force else known_titles,
            harvest=args.harvest,
        )
    except KeyboardInterrupt:
        log("\nПрервано.")
        return 130

    log()
    if not selected:
        log("Ничего нового не найдено.")
        log("Попробуйте --all, --discover, другие запросы или проверьте archive.org.")
        return 1

    if args.dry_run:
        log(f"Dry-run: выбрано {len(selected)} звуков, ничего не скачиваю.")
        log()
        for index, candidate in enumerate(selected, 1):
            log(f"{index:2}. [{candidate.score:>4.0f}] {source_label(candidate)} — {candidate.title}")
            log(f"     {candidate.url}")
        return 0

    used_names: set[str] = set()
    downloaded = 0
    skipped = 0
    errors = 0
    max_bytes = int(args.max_size_mb * 1024 * 1024)

    log("[СКАЧИВАНИЕ]")
    try:
        for index, candidate in enumerate(selected, 1):
            log(f"[{index}/{len(selected)}] {source_label(candidate)} — {candidate.title}")

            if candidate.url in known_urls and not args.force:
                log("  уже есть в каталоге, пропускаю (--force чтобы скачать заново)")
                skipped += 1
                continue
            if dedupe_title_key(candidate.title) in known_titles and not args.force:
                log("  повтор по названию, пропускаю")
                skipped += 1
                continue

            try:
                temp_path, downloaded_size, digest = download_to_temp(
                    session=session,
                    url=candidate.url,
                    out_dir=out_dir,
                    ext=candidate.ext or "mp3",
                    max_bytes=max_bytes,
                    timeout=args.timeout,
                )
            except Exception as exc:
                log(f"  ! {exc}")
                errors += 1
                continue

            duration = audio_duration(temp_path)
            if duration is not None and not (
                args.min_duration <= duration <= args.max_duration
            ):
                log(
                    f"  пропуск: длительность {duration:.1f} с "
                    f"(нужно {args.min_duration:.1f}-{args.max_duration:.1f} с)"
                )
                temp_path.unlink(missing_ok=True)
                skipped += 1
                continue

            if digest in known_hashes:
                log("  дубликат по содержимому, пропускаю")
                temp_path.unlink(missing_ok=True)
                skipped += 1
                continue

            try:
                files, total_size = finalize_candidate(
                    candidate=candidate,
                    temp_path=temp_path,
                    digest=digest,
                    duration=duration,
                    out_dir=out_dir,
                    fmt=args.format,
                    ffmpeg=ffmpeg,
                    used_names=used_names,
                )
            except Exception as exc:
                log(f"  ! ошибка сохранения/конвертации: {exc}")
                temp_path.unlink(missing_ok=True)
                errors += 1
                continue

            try:
                relative_files = [str(file.relative_to(base_dir)) for file in files]
            except ValueError:
                relative_files = [str(file) for file in files]

            entry = {
                "title": candidate.title,
                "source": candidate.source,
                "query": candidate.query,
                "context": candidate.context,
                "url": candidate.url,
                "page": candidate.page,
                "duration_sec": round(duration, 2) if duration is not None else None,
                "size_bytes": total_size,
                "sha256": digest,
                "files": relative_files,
                "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            upsert_metadata(metadata, entry)
            save_metadata(metadata_path, metadata)
            known_urls.add(candidate.url)
            known_hashes.add(digest)
            downloaded += 1

            duration_text = f"{duration:.1f} с" if duration is not None else "длительность ?"
            log(
                f"  + {', '.join(file.name for file in files)} "
                f"({duration_text}, {format_size(total_size)})"
            )
            time.sleep(max(args.delay, 0))
    except KeyboardInterrupt:
        log("\nПрервано. Уже скачанное сохранено в metadata.json.")
        return 130

    log()
    log(f"Готово. Скачано: {downloaded}, пропущено: {skipped}, ошибок: {errors}.")
    log(f"Звуки: {out_dir}")
    log(f"Каталог: {metadata_path}")
    return 0 if errors == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())



