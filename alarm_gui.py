# -*- coding: utf-8 -*-
"""Современный PyQt6-интерфейс для парсера будильников и старых рингтонов."""

from __future__ import annotations

import json
import math
import os
import random
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from string import Template

import requests
from PyQt6.QtCore import (
    QPointF,
    QRectF,
    QSettings,
    QThread,
    QTimer,
    QUrl,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QDesktopServices,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

try:
    from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer

    MULTIMEDIA_AVAILABLE = True
except Exception:  # pragma: no cover - зависит от сборки PyQt6
    QAudioOutput = None  # type: ignore[assignment]
    QMediaPlayer = None  # type: ignore[assignment]
    MULTIMEDIA_AVAILABLE = False

import alarm_parser as core


# ---------------------------------------------------------------------------
# Темы оформления
# ---------------------------------------------------------------------------

# Позиции «жидких» пятен на фоне: x, y, радиус, скорость, фаза.
BLOB_SPECS = (
    (0.82, 0.10, 0.46, 0.9, 0.0),
    (0.08, 0.86, 0.52, 0.7, 1.7),
    (0.62, 0.76, 0.38, 1.1, 3.1),
    (0.28, 0.18, 0.32, 0.8, 4.6),
)

THEMES = {
    "violet": {
        "name": "Фиолетовый закат",
        "tagline": "Неон, стекло и мягкие градиенты",
        "bg": "#0e0b1a",
        "blobs": ((168, 85, 247, 115), (34, 211, 238, 70), (236, 72, 153, 85), (124, 58, 237, 60)),
        "panel": "rgba(28, 23, 48, 170)",
        "panel_strong": "rgba(21, 17, 36, 195)",
        "border": "rgba(255, 255, 255, 30)",
        "text": "#f5f1ff",
        "text_soft": "#e9e3ff",
        "muted": "#a79dc4",
        "dim": "#7d739c",
        "nav": "#c3b8e0",
        "input": "#171329",
        "input_focus": "#1d1735",
        "header_bg": "rgba(28, 23, 48, 225)",
        "log_bg": "rgba(14, 11, 26, 170)",
        "log_text": "#a79dc4",
        "dialog_bg": "#171329",
        "accent": "#a855f7",
        "accent_hover": "#b975f8",
        "accent2": "#22d3ee",
        "accent2_hover": "#4be0f2",
        "accent3": "#d946ef",
        "accent3_hover": "#e35cf2",
        "accent_pressed": "#8b3fd4",
        "accent_soft": "rgba(168, 85, 247, 55)",
        "accent_soft_low": "rgba(168, 85, 247, 30)",
        "accent_soft_mid": "rgba(168, 85, 247, 72)",
        "accent_border": "rgba(192, 132, 252, 95)",
        "accent_border_strong": "rgba(192, 132, 252, 165)",
        "stat1": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7c3aed, stop:0.45 #c026d3, stop:1 #f472b6)",
        "stat2": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2563eb, stop:0.5 #0891b2, stop:1 #22d3ee)",
        "stat3": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #241d40, stop:1 #171329)",
        "logo_grad": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #a855f7, stop:1 #22d3ee)",
        "primary_grad": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #a855f7, stop:0.5 #d946ef, stop:1 #22d3ee)",
        "primary_grad_hover": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #b975f8, stop:0.5 #e35cf2, stop:1 #4be0f2)",
        "scroll": "#5a4a82",
        "scroll_hover": "#725fa3",
        "button_dark": "#2a2346",
        "button_dark_hover": "#3a2f60",
        "success": "#4ade80",
        "warning": "#fbbf24",
        "danger": "#fb7185",
    },
    "ocean": {
        "name": "Глубокий океан",
        "tagline": "Холодная синева и бирюзовое свечение",
        "bg": "#04101d",
        "blobs": ((37, 99, 235, 125), (6, 182, 212, 80), (20, 184, 166, 70), (59, 130, 246, 60)),
        "panel": "rgba(10, 25, 42, 172)",
        "panel_strong": "rgba(7, 19, 33, 198)",
        "border": "rgba(125, 211, 252, 32)",
        "text": "#eef8ff",
        "text_soft": "#d9efff",
        "muted": "#8fb3cc",
        "dim": "#5f839e",
        "nav": "#a9cbe0",
        "input": "#0a1828",
        "input_focus": "#0d2033",
        "header_bg": "rgba(10, 25, 42, 225)",
        "log_bg": "rgba(5, 15, 26, 172)",
        "log_text": "#8fb3cc",
        "dialog_bg": "#0a1828",
        "accent": "#38bdf8",
        "accent_hover": "#60cdfa",
        "accent2": "#2dd4bf",
        "accent2_hover": "#5ee0cf",
        "accent3": "#3b82f6",
        "accent3_hover": "#60a5fa",
        "accent_pressed": "#0ea5e9",
        "accent_soft": "rgba(56, 189, 248, 55)",
        "accent_soft_low": "rgba(56, 189, 248, 30)",
        "accent_soft_mid": "rgba(56, 189, 248, 72)",
        "accent_border": "rgba(56, 189, 248, 95)",
        "accent_border_strong": "rgba(56, 189, 248, 165)",
        "stat1": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1d4ed8, stop:0.5 #0891b2, stop:1 #2dd4bf)",
        "stat2": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0e7490, stop:0.5 #2563eb, stop:1 #38bdf8)",
        "stat3": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0b1e33, stop:1 #071626)",
        "logo_grad": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #38bdf8, stop:1 #2dd4bf)",
        "primary_grad": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3b82f6, stop:0.5 #06b6d4, stop:1 #2dd4bf)",
        "primary_grad_hover": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #60a5fa, stop:0.5 #22d3ee, stop:1 #5ee0cf)",
        "scroll": "#2d5570",
        "scroll_hover": "#3d6d8c",
        "button_dark": "#123049",
        "button_dark_hover": "#1b4364",
        "success": "#4ade80",
        "warning": "#fbbf24",
        "danger": "#fb7185",
    },
    "emerald": {
        "name": "Изумрудный лес",
        "tagline": "Спокойная зелень и тёплый лайм",
        "bg": "#06120e",
        "blobs": ((16, 185, 129, 110), (132, 204, 22, 65), (6, 182, 212, 60), (52, 211, 153, 55)),
        "panel": "rgba(10, 28, 22, 172)",
        "panel_strong": "rgba(7, 21, 16, 198)",
        "border": "rgba(167, 243, 208, 30)",
        "text": "#f0fff8",
        "text_soft": "#dcfce9",
        "muted": "#94b8a8",
        "dim": "#638774",
        "nav": "#b0d4c2",
        "input": "#0a1b15",
        "input_focus": "#0d241b",
        "header_bg": "rgba(10, 28, 22, 225)",
        "log_bg": "rgba(5, 16, 12, 172)",
        "log_text": "#94b8a8",
        "dialog_bg": "#0a1b15",
        "accent": "#34d399",
        "accent_hover": "#5ee0b0",
        "accent2": "#a3e635",
        "accent2_hover": "#b9ef62",
        "accent3": "#10b981",
        "accent3_hover": "#34d399",
        "accent_pressed": "#059669",
        "accent_soft": "rgba(52, 211, 153, 50)",
        "accent_soft_low": "rgba(52, 211, 153, 28)",
        "accent_soft_mid": "rgba(52, 211, 153, 66)",
        "accent_border": "rgba(52, 211, 153, 92)",
        "accent_border_strong": "rgba(52, 211, 153, 162)",
        "stat1": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #059669, stop:0.5 #10b981, stop:1 #a3e635)",
        "stat2": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0f766e, stop:0.5 #06b6d4, stop:1 #34d399)",
        "stat3": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0a2119, stop:1 #071710)",
        "logo_grad": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #34d399, stop:1 #a3e635)",
        "primary_grad": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10b981, stop:0.5 #34d399, stop:1 #a3e635)",
        "primary_grad_hover": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #34d399, stop:0.5 #5ee0b0, stop:1 #b9ef62)",
        "scroll": "#2f5a4a",
        "scroll_hover": "#3f7661",
        "button_dark": "#15352a",
        "button_dark_hover": "#1f4a3a",
        "success": "#4ade80",
        "warning": "#fbbf24",
        "danger": "#fb7185",
    },
    "sunset": {
        "name": "Оранжевый закат",
        "tagline": "Тёплый янтарь и розовый горизонт",
        "bg": "#160a12",
        "blobs": ((249, 115, 22, 105), (236, 72, 153, 85), (244, 63, 94, 70), (251, 191, 36, 55)),
        "panel": "rgba(38, 19, 30, 172)",
        "panel_strong": "rgba(27, 13, 22, 198)",
        "border": "rgba(253, 186, 116, 32)",
        "text": "#fff5f0",
        "text_soft": "#ffe8dc",
        "muted": "#c9a596",
        "dim": "#9c7466",
        "nav": "#e0b8a8",
        "input": "#21101a",
        "input_focus": "#2a1521",
        "header_bg": "rgba(38, 19, 30, 225)",
        "log_bg": "rgba(18, 8, 13, 172)",
        "log_text": "#c9a596",
        "dialog_bg": "#21101a",
        "accent": "#fb7185",
        "accent_hover": "#fc8b9b",
        "accent2": "#fbbf24",
        "accent2_hover": "#fcd34d",
        "accent3": "#f97316",
        "accent3_hover": "#fb923c",
        "accent_pressed": "#e11d48",
        "accent_soft": "rgba(251, 113, 133, 55)",
        "accent_soft_low": "rgba(251, 113, 133, 30)",
        "accent_soft_mid": "rgba(251, 113, 133, 72)",
        "accent_border": "rgba(251, 113, 133, 95)",
        "accent_border_strong": "rgba(251, 113, 133, 165)",
        "stat1": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #f43f5e, stop:0.5 #f97316, stop:1 #fbbf24)",
        "stat2": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #be123c, stop:0.5 #ec4899, stop:1 #fb7185)",
        "stat3": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2a141f, stop:1 #190c13)",
        "logo_grad": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #fb7185, stop:1 #fbbf24)",
        "primary_grad": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #f43f5e, stop:0.5 #f97316, stop:1 #fbbf24)",
        "primary_grad_hover": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #fb7185, stop:0.5 #fb923c, stop:1 #fcd34d)",
        "scroll": "#6b3b4a",
        "scroll_hover": "#8a4c5e",
        "button_dark": "#3a1c28",
        "button_dark_hover": "#4f2635",
        "success": "#4ade80",
        "warning": "#fbbf24",
        "danger": "#fb7185",
    },
    "neon": {
        "name": "Розовый неон",
        "tagline": "Синтвейв, магента и электрик",
        "bg": "#0b0714",
        "blobs": ((236, 72, 153, 120), (34, 211, 238, 75), (168, 85, 247, 75), (59, 130, 246, 50)),
        "panel": "rgba(27, 18, 42, 172)",
        "panel_strong": "rgba(19, 12, 30, 198)",
        "border": "rgba(244, 114, 182, 32)",
        "text": "#fff0fb",
        "text_soft": "#ffe3f7",
        "muted": "#c39bb8",
        "dim": "#946c8a",
        "nav": "#ddb3d1",
        "input": "#170f24",
        "input_focus": "#1e1430",
        "header_bg": "rgba(27, 18, 42, 225)",
        "log_bg": "rgba(11, 7, 20, 172)",
        "log_text": "#c39bb8",
        "dialog_bg": "#170f24",
        "accent": "#f472b6",
        "accent_hover": "#f78cc6",
        "accent2": "#22d3ee",
        "accent2_hover": "#4be0f2",
        "accent3": "#a855f7",
        "accent3_hover": "#b975f8",
        "accent_pressed": "#db2777",
        "accent_soft": "rgba(244, 114, 182, 55)",
        "accent_soft_low": "rgba(244, 114, 182, 30)",
        "accent_soft_mid": "rgba(244, 114, 182, 72)",
        "accent_border": "rgba(244, 114, 182, 95)",
        "accent_border_strong": "rgba(244, 114, 182, 165)",
        "stat1": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #db2777, stop:0.5 #a855f7, stop:1 #22d3ee)",
        "stat2": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7c3aed, stop:0.5 #ec4899, stop:1 #f472b6)",
        "stat3": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #251735, stop:1 #150d21)",
        "logo_grad": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #f472b6, stop:1 #22d3ee)",
        "primary_grad": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #db2777, stop:0.5 #a855f7, stop:1 #22d3ee)",
        "primary_grad_hover": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #f472b6, stop:0.5 #c084fc, stop:1 #4be0f2)",
        "scroll": "#5c3a55",
        "scroll_hover": "#764b6d",
        "button_dark": "#31203f",
        "button_dark_hover": "#432b56",
        "success": "#4ade80",
        "warning": "#fbbf24",
        "danger": "#fb7185",
    },
    "graphite": {
        "name": "Графит",
        "tagline": "Сдержанный металл и голубой акцент",
        "bg": "#0a0b0e",
        "blobs": ((100, 116, 139, 95), (148, 163, 184, 55), (71, 85, 105, 60), (56, 189, 248, 38)),
        "panel": "rgba(23, 25, 31, 174)",
        "panel_strong": "rgba(16, 18, 23, 200)",
        "border": "rgba(203, 213, 225, 28)",
        "text": "#f4f6fa",
        "text_soft": "#e2e6ee",
        "muted": "#a0a8b8",
        "dim": "#6f7787",
        "nav": "#bcc4d2",
        "input": "#13151b",
        "input_focus": "#181b23",
        "header_bg": "rgba(23, 25, 31, 228)",
        "log_bg": "rgba(10, 11, 14, 174)",
        "log_text": "#a0a8b8",
        "dialog_bg": "#13151b",
        "accent": "#94a3b8",
        "accent_hover": "#aebbcb",
        "accent2": "#38bdf8",
        "accent2_hover": "#60cdfa",
        "accent3": "#64748b",
        "accent3_hover": "#7b8ca1",
        "accent_pressed": "#64748b",
        "accent_soft": "rgba(148, 163, 184, 45)",
        "accent_soft_low": "rgba(148, 163, 184, 25)",
        "accent_soft_mid": "rgba(148, 163, 184, 60)",
        "accent_border": "rgba(148, 163, 184, 82)",
        "accent_border_strong": "rgba(148, 163, 184, 150)",
        "stat1": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #475569, stop:0.5 #64748b, stop:1 #94a3b8)",
        "stat2": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1e3a5f, stop:0.5 #0369a1, stop:1 #38bdf8)",
        "stat3": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1b1e25, stop:1 #101216)",
        "logo_grad": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #94a3b8, stop:1 #38bdf8)",
        "primary_grad": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #64748b, stop:0.5 #94a3b8, stop:1 #38bdf8)",
        "primary_grad_hover": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7b8ca1, stop:0.5 #aebbcb, stop:1 #60cdfa)",
        "scroll": "#4b5563",
        "scroll_hover": "#64748b",
        "button_dark": "#242833",
        "button_dark_hover": "#323847",
        "success": "#4ade80",
        "warning": "#fbbf24",
        "danger": "#fb7185",
    },
}

DEFAULT_THEME = "violet"


# ---------------------------------------------------------------------------
# Настройки запуска
# ---------------------------------------------------------------------------


@dataclass
class RunSettings:
    harvest: bool
    query: str
    sources: tuple[str, ...]
    fmt: str
    limit: int
    max_total: int
    delay: float = 0.5
    min_duration: float = 0.5
    max_duration: float = 180.0
    max_size_mb: float = 25.0
    timeout: float = 90.0


# ---------------------------------------------------------------------------
# Фоновый обработчик: каталог -> поиск -> скачивание
# ---------------------------------------------------------------------------


class ParserWorker(QThread):
    log = pyqtSignal(str)
    catalog = pyqtSignal(int)
    planned = pyqtSignal(list)
    progress = pyqtSignal(int, int)
    status = pyqtSignal(int, str, str)
    finished_ok = pyqtSignal(int, int, int)
    failed = pyqtSignal(str)

    def __init__(self, settings: RunSettings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._stop = False

    def stop(self) -> None:
        self._stop = True

    def _emit_log(self, message: str = "") -> None:
        self.log.emit(str(message))

    def run(self) -> None:  # noqa: C901 - линейный сценарий
        core.log = self._emit_log
        try:
            self._run()
        except Exception:
            self.log.emit(traceback.format_exc())
            self.failed.emit("Не удалось выполнить задачу. Подробности в логе.")

    def _run(self) -> None:
        settings = self.settings
        base_dir = core.BASE_DIR
        out_dir = base_dir / "sounds"
        cache_dir = base_dir / "cache"
        metadata_path = base_dir / "metadata.json"
        out_dir.mkdir(parents=True, exist_ok=True)
        cache_dir.mkdir(parents=True, exist_ok=True)

        session = requests.Session()
        session.headers.update(core.HEADERS)
        client = core.ArchiveClient(session, settings.timeout, 100.0)

        sources: list = []
        if "wap" in settings.sources:
            self.log.emit("[WAP] Читаю старые WAP/PDA-архивы...")
            sources.append(
                core.WapSource(
                    client=client,
                    cache_dir=cache_dir,
                    refresh=False,
                    cache_days=7,
                    all_items=True,
                    allowed_exts=core.SOURCE_EXTS,
                )
            )
        if "phones" in settings.sources:
            self.log.emit("[PHONE] Читаю коллекции старых телефонов...")
            sources.append(
                core.PhoneSource(
                    client=client,
                    cache_dir=cache_dir,
                    refresh=False,
                    cache_days=7,
                    discover=False,
                    max_discover=0,
                    allowed_exts=core.SOURCE_EXTS,
                    deep=settings.harvest,
                )
            )
        if "myinstants" in settings.sources:
            self.log.emit("[MYINSTANTS] Подключаю мемные звуки...")
            sources.append(core.MyInstantsSource(session, settings.timeout))

        total_catalog = sum(len(getattr(source, "candidates", []) or []) for source in sources)
        self.catalog.emit(total_catalog)
        self.log.emit(f"В каталоге доступно: {total_catalog} звуков")

        ffmpeg = core.find_ffmpeg()
        if settings.fmt in ("wav", "both") and not ffmpeg:
            self.failed.emit("Для WAV нужен ffmpeg. Установите imageio-ffmpeg.")
            return

        metadata = core.load_metadata(metadata_path)
        known_urls = {
            entry.get("url")
            for entry in metadata.get("sounds", [])
            if entry.get("url")
            and core.entry_files_exist(entry, base_dir)
            and core.entry_satisfies_format(entry, settings.fmt)
        }
        known_hashes = {
            entry.get("sha256")
            for entry in metadata.get("sounds", [])
            if entry.get("sha256")
            and core.entry_files_exist(entry, base_dir)
            and core.entry_satisfies_format(entry, settings.fmt)
        }
        known_titles = {
            core.dedupe_title_key(entry.get("title", ""))
            for entry in metadata.get("sounds", [])
            if entry.get("title")
            and core.entry_files_exist(entry, base_dir)
            and core.entry_satisfies_format(entry, settings.fmt)
        }

        queries = [settings.query] if settings.query.strip() else core.DEFAULT_QUERIES
        self.log.emit("[ПОИСК] Подбираю звуки...")
        selected = core.select_candidates(
            sources=sources,
            queries=queries,
            limit=settings.limit,
            fmt=settings.fmt,
            ffmpeg=ffmpeg,
            max_total=settings.max_total,
            exclude_urls=known_urls,
            exclude_titles=known_titles,
            harvest=settings.harvest,
        )

        plan = [
            {
                "title": candidate.title,
                "source": core.source_label(candidate),
                "ext": candidate.ext,
            }
            for candidate in selected
        ]
        self.planned.emit(plan)
        self.log.emit(f"Выбрано новых: {len(selected)}")

        if not selected:
            self.finished_ok.emit(0, 0, 0)
            return

        max_bytes = int(settings.max_size_mb * 1024 * 1024)
        used_names = {name.casefold() for name in os.listdir(out_dir)}
        downloaded = skipped = errors = 0

        for index, candidate in enumerate(selected):
            if self._stop:
                self.log.emit("Остановлено пользователем.")
                break

            self.progress.emit(index, len(selected))
            self.status.emit(index, "Скачивание", "")
            self.log.emit(f"[{index + 1}/{len(selected)}] {candidate.title}")

            try:
                temp_path, _size, digest = core.download_to_temp(
                    session=session,
                    url=candidate.url,
                    out_dir=out_dir,
                    ext=candidate.ext or "mp3",
                    max_bytes=max_bytes,
                    timeout=settings.timeout,
                )
            except Exception as exc:
                self.status.emit(index, "Ошибка", str(exc))
                self.log.emit(f"  ! {exc}")
                errors += 1
                continue

            duration = core.audio_duration(temp_path)
            if duration is not None and not (
                settings.min_duration <= duration <= settings.max_duration
            ):
                temp_path.unlink(missing_ok=True)
                reason = f"длительность {duration:.1f} с"
                self.status.emit(index, "Пропуск", reason)
                self.log.emit(f"  пропуск: {reason}")
                skipped += 1
                continue

            if digest in known_hashes:
                temp_path.unlink(missing_ok=True)
                self.status.emit(index, "Дубликат", "такой звук уже есть")
                self.log.emit("  дубликат по содержимому, пропускаю")
                skipped += 1
                continue

            try:
                files, total_size = core.finalize_candidate(
                    candidate=candidate,
                    temp_path=temp_path,
                    digest=digest,
                    duration=duration,
                    out_dir=out_dir,
                    fmt=settings.fmt,
                    ffmpeg=ffmpeg,
                    used_names=used_names,
                )
            except Exception as exc:
                temp_path.unlink(missing_ok=True)
                self.status.emit(index, "Ошибка", str(exc))
                self.log.emit(f"  ! ошибка сохранения: {exc}")
                errors += 1
                continue

            try:
                relative_files = [str(file.relative_to(base_dir)) for file in files]
            except ValueError:
                relative_files = [str(file) for file in files]

            entry = {
                "title": candidate.title,
                "source": candidate.source,
                "query": settings.query if not settings.harvest else "",
                "context": candidate.context,
                "url": candidate.url,
                "page": candidate.page,
                "duration_sec": round(duration, 2) if duration is not None else None,
                "size_bytes": total_size,
                "sha256": digest,
                "files": relative_files,
                "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            core.upsert_metadata(metadata, entry)
            core.save_metadata(metadata_path, metadata)
            known_hashes.add(digest)
            known_titles.add(core.dedupe_title_key(candidate.title))
            downloaded += 1

            detail = (
                f"{duration:.1f} с · {core.format_size(total_size)}"
                if duration is not None
                else core.format_size(total_size)
            )
            self.status.emit(index, "Готово", detail)
            self.log.emit(f"  + {', '.join(file.name for file in files)} ({detail})")
            self.progress.emit(index + 1, len(selected))
            time.sleep(max(settings.delay, 0))

        self.progress.emit(len(selected), len(selected))
        self.finished_ok.emit(downloaded, skipped, errors)


# ---------------------------------------------------------------------------
# Декоративный фон
# ---------------------------------------------------------------------------


class BackgroundWidget(QWidget):
    """Живой фон: медленно плавающие градиентные пятна под стеклом."""

    def __init__(self, theme: dict | None = None, parent=None):
        super().__init__(parent)
        self.theme = theme or THEMES[DEFAULT_THEME]
        self._phase = 0.0
        self._animated = True
        self._timer = QTimer(self)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_theme(self, theme: dict) -> None:
        self.theme = theme
        self.update()

    def set_animation_enabled(self, enabled: bool) -> None:
        self._animated = enabled
        if enabled and not self._timer.isActive():
            self._timer.start()
        elif not enabled:
            self._timer.stop()
        self.update()

    def _tick(self) -> None:
        if not self._animated or not self.isVisible():
            return
        self._phase += 0.045
        # Перерисовываем всё окно, чтобы пятна «протекали» сквозь стекло.
        window = self.window()
        if window is not None:
            window.update()
        else:
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(self.theme["bg"]))

        width = max(self.width(), 1)
        height = max(self.height(), 1)
        phase = self._phase if self._animated else 0.0
        for (bx, by, br, speed, offset), color in zip(
            BLOB_SPECS, self.theme["blobs"]
        ):
            cx = width * (bx + 0.035 * math.sin(phase * speed + offset))
            cy = height * (by + 0.028 * math.cos(phase * speed * 0.8 + offset))
            radius = max(width, height) * br * (
                1.0 + 0.045 * math.sin(phase * speed * 0.6 + offset)
            )
            gradient = QRadialGradient(cx, cy, radius)
            core_color = QColor(*color)
            gradient.setColorAt(0.0, core_color)
            gradient.setColorAt(0.55, QColor(core_color.red(), core_color.green(), core_color.blue(), max(color[3] // 2, 0)))
            gradient.setColorAt(1.0, QColor(core_color.red(), core_color.green(), core_color.blue(), 0))
            painter.setBrush(QBrush(gradient))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QRectF(cx - radius, cy - radius, radius * 2, radius * 2))

        # Мягкая вуаль сверху, чтобы стекло читалось ещё лучше.
        veil = QLinearGradient(0, 0, 0, height)
        veil.setColorAt(0.0, QColor(255, 255, 255, 12))
        veil.setColorAt(0.35, QColor(255, 255, 255, 0))
        veil.setColorAt(1.0, QColor(0, 0, 0, 60))
        painter.fillRect(self.rect(), QBrush(veil))
        painter.end()


# ---------------------------------------------------------------------------
# Мелкие виджеты
# ---------------------------------------------------------------------------


def add_shadow(widget: QWidget, blur: int = 28, dy: int = 8, alpha: int = 90) -> None:
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setColor(QColor(0, 0, 0, alpha))
    effect.setOffset(0, dy)
    widget.setGraphicsEffect(effect)


class Card(QFrame):
    """Стеклянная панель: полупрозрачный фон + блик сверху."""

    def __init__(self, object_name: str = "card", parent=None, radius: int = 20):
        super().__init__(parent)
        self.setObjectName(object_name)
        self.corner_radius = radius
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, self.corner_radius, self.corner_radius)
        painter.setClipPath(path)

        sheen = QLinearGradient(0, 0, 0, self.height())
        sheen.setColorAt(0.0, QColor(255, 255, 255, 38))
        sheen.setColorAt(0.28, QColor(255, 255, 255, 10))
        sheen.setColorAt(0.62, QColor(255, 255, 255, 0))
        painter.fillPath(path, QBrush(sheen))

        glow = QRadialGradient(
            rect.left() + rect.width() * 0.18,
            rect.top(),
            max(rect.width() * 0.65, 1.0),
        )
        glow.setColorAt(0.0, QColor(255, 255, 255, 26))
        glow.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillPath(path, QBrush(glow))
        painter.end()


class StatCard(Card):
    def __init__(self, title: str, value: str, subtitle: str, object_name: str, parent=None):
        super().__init__(object_name, parent, radius=20)
        self.setMinimumHeight(112)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 16, 22, 16)
        layout.setSpacing(2)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.dot = QLabel("●")
        self.dot.setStyleSheet("color: rgba(255,255,255,0.72); font-size: 10px;")
        top.addWidget(self.dot)
        self.title_label = QLabel(title.upper())
        self.title_label.setStyleSheet(
            "color: rgba(255,255,255,0.78); font-size: 10px; font-weight: 700; letter-spacing: 1px;"
        )
        top.addWidget(self.title_label)
        top.addStretch()
        layout.addLayout(top)

        self.value_label = QLabel(value)
        self.value_label.setStyleSheet(
            "color: white; font-size: 27px; font-weight: 700;"
        )
        layout.addWidget(self.value_label)

        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setStyleSheet(
            "color: rgba(255,255,255,0.62); font-size: 11px;"
        )
        layout.addWidget(self.subtitle_label)
        layout.addStretch()

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class NavButton(QPushButton):
    def __init__(self, text: str, checkable: bool = True, parent=None):
        super().__init__(text, parent)
        self.setObjectName("nav")
        self.setCheckable(checkable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(44)


class ChipButton(QPushButton):
    def __init__(self, text: str, checked: bool = True, parent=None):
        super().__init__(text, parent)
        self.setObjectName("chip")
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class TabButton(QPushButton):
    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setObjectName("tab")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(34)


# ---------------------------------------------------------------------------
# Вкладка «Темы»
# ---------------------------------------------------------------------------


class ThemePreview(QWidget):
    def __init__(self, theme: dict, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setFixedHeight(104)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 14, 14)
        painter.setClipPath(path)
        painter.fillRect(self.rect(), QColor(self.theme["bg"]))

        width = max(self.width(), 1)
        height = max(self.height(), 1)
        for (bx, by, br, _speed, _offset), color in zip(
            BLOB_SPECS, self.theme["blobs"]
        ):
            radius = max(width, height) * br
            gradient = QRadialGradient(width * bx, height * by, radius)
            core_color = QColor(*color)
            gradient.setColorAt(0.0, core_color)
            gradient.setColorAt(
                1.0,
                QColor(core_color.red(), core_color.green(), core_color.blue(), 0),
            )
            painter.setBrush(QBrush(gradient))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(
                QRectF(width * bx - radius, height * by - radius, radius * 2, radius * 2)
            )

        panel = QRectF(14, height - 54, width - 28, 38)
        painter.setBrush(QColor(255, 255, 255, 24))
        painter.setPen(QPen(QColor(255, 255, 255, 46), 1))
        painter.drawRoundedRect(panel, 10, 10)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self.theme["accent"]))
        painter.drawRoundedRect(QRectF(panel.left() + 10, panel.top() + 10, 46, 8), 4, 4)
        painter.setBrush(QColor(self.theme["accent2"]))
        painter.drawRoundedRect(QRectF(panel.left() + 10, panel.top() + 24, 72, 5), 2.5, 2.5)
        painter.setBrush(QColor(255, 255, 255, 65))
        painter.drawRoundedRect(QRectF(panel.left() + 92, panel.top() + 24, 38, 5), 2.5, 2.5)

        painter.setClipping(False)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 38), 1))
        painter.drawPath(path)
        painter.end()


class ThemeCard(Card):
    clicked = pyqtSignal(str)

    def __init__(self, key: str, theme: dict, parent=None):
        super().__init__("themeCard", parent, radius=20)
        self.key = key
        self.theme = theme
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMinimumHeight(196)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(8)

        self.preview = ThemePreview(theme)
        layout.addWidget(self.preview)

        row = QHBoxLayout()
        row.setSpacing(8)
        name = QLabel(theme["name"])
        name.setObjectName("themeName")
        name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        row.addWidget(name)
        row.addStretch()
        self.badge = QLabel("АКТИВНА")
        self.badge.setObjectName("themeBadge")
        self.badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.badge.hide()
        row.addWidget(self.badge)
        layout.addLayout(row)

        tagline = QLabel(theme["tagline"])
        tagline.setObjectName("themeTagline")
        tagline.setWordWrap(True)
        tagline.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(tagline)
        layout.addStretch()

    def set_active(self, active: bool) -> None:
        self.setObjectName("themeCardActive" if active else "themeCard")
        self.badge.setVisible(active)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.rect().contains(event.position().toPoint())
        ):
            self.clicked.emit(self.key)
        super().mouseReleaseEvent(event)


# ---------------------------------------------------------------------------
# Lo-Fi радио
# ---------------------------------------------------------------------------

RADIO_API_HOSTS = (
    "de1.api.radio-browser.info",
    "at1.api.radio-browser.info",
    "nl1.api.radio-browser.info",
)

RADIO_TAGS = (
    "lofi", "lo-fi", "chillhop", "chillout", "chill", "jazz", "smooth jazz",
    "ambient", "downtempo", "study", "sleep", "lounge", "trip hop",
    "bossa nova", "piano", "rain", "coffee", "synthwave", "vaporwave", "relax",
)

RADIO_NAME_QUERIES = ("lofi", "lo-fi", "chill", "jazz", "ambient")

RADIO_CACHE_PATH = core.BASE_DIR / "cache" / "radio_stations.json"

FALLBACK_STATIONS = [
    {
        "uuid": "fallback-soma-groove-salad",
        "name": "SomaFM · Groove Salad",
        "url": "https://ice1.somafm.com/groovesalad-128-mp3",
        "country": "США",
        "tags": "ambient, downtempo, chillout",
        "codec": "MP3",
        "bitrate": 128,
        "clicks": 9999,
    },
    {
        "uuid": "fallback-soma-drone-zone",
        "name": "SomaFM · Drone Zone",
        "url": "https://ice1.somafm.com/dronezone-128-mp3",
        "country": "США",
        "tags": "ambient, atmospheric",
        "codec": "MP3",
        "bitrate": 128,
        "clicks": 9998,
    },
    {
        "uuid": "fallback-soma-deep-space-one",
        "name": "SomaFM · Deep Space One",
        "url": "https://ice1.somafm.com/deepspaceone-128-mp3",
        "country": "США",
        "tags": "ambient, space",
        "codec": "MP3",
        "bitrate": 128,
        "clicks": 9997,
    },
    {
        "uuid": "fallback-soma-secret-agent",
        "name": "SomaFM · Secret Agent",
        "url": "https://ice1.somafm.com/secretagent-128-mp3",
        "country": "США",
        "tags": "lounge, spy jazz",
        "codec": "MP3",
        "bitrate": 128,
        "clicks": 9996,
    },
    {
        "uuid": "fallback-soma-lush",
        "name": "SomaFM · Lush",
        "url": "https://ice1.somafm.com/lush-128-mp3",
        "country": "США",
        "tags": "chillout, female vocals",
        "codec": "MP3",
        "bitrate": 128,
        "clicks": 9995,
    },
    {
        "uuid": "fallback-soma-beat-blender",
        "name": "SomaFM · Beat Blender",
        "url": "https://ice1.somafm.com/beatblender-128-mp3",
        "country": "США",
        "tags": "deep house, downtempo",
        "codec": "MP3",
        "bitrate": 128,
        "clicks": 9994,
    },
    {
        "uuid": "fallback-soma-fluid",
        "name": "SomaFM · Fluid",
        "url": "https://ice1.somafm.com/fluid-128-mp3",
        "country": "США",
        "tags": "instrumental hip-hop, lofi",
        "codec": "MP3",
        "bitrate": 128,
        "clicks": 9993,
    },
    {
        "uuid": "fallback-iloveradio-chillhop",
        "name": "I Love Radio · Chillhop",
        "url": "https://streams.ilovemusic.de/iloveradio17.mp3",
        "country": "Германия",
        "tags": "chillhop, lofi",
        "codec": "MP3",
        "bitrate": 128,
        "clicks": 9992,
    },
    {
        "uuid": "fallback-iloveradio-chillout",
        "name": "I Love Radio · Chillout",
        "url": "https://streams.ilovemusic.de/iloveradio10.mp3",
        "country": "Германия",
        "tags": "chillout, ambient",
        "codec": "MP3",
        "bitrate": 128,
        "clicks": 9991,
    },
    {
        "uuid": "fallback-swiss-jazz",
        "name": "Radio Swiss Jazz",
        "url": "https://stream.srg-ssr.ch/m/rsj/mp3_128",
        "country": "Швейцария",
        "tags": "jazz, smooth",
        "codec": "MP3",
        "bitrate": 128,
        "clicks": 9990,
    },
    {
        "uuid": "fallback-jazz24",
        "name": "Jazz24",
        "url": "https://live.wostreaming.net/direct/ppm-jazz24aac-ibc1",
        "country": "США",
        "tags": "jazz, smooth jazz",
        "codec": "AAC",
        "bitrate": 96,
        "clicks": 9989,
    },
    {
        "uuid": "fallback-nightride",
        "name": "Nightride FM",
        "url": "https://stream.nightride.fm/nightride.m4a",
        "country": "США",
        "tags": "synthwave, retrowave",
        "codec": "AAC",
        "bitrate": 128,
        "clicks": 9988,
    },
]


def _clean_radio_text(value) -> str:
    return " ".join(str(value or "").split()).strip()


def _radio_api(host: str, params: dict) -> list:
    response = requests.get(
        f"https://{host}/json/stations/search",
        params=params,
        headers={"User-Agent": "AlarmHunter/3.0 (Lo-Fi radio)"},
        timeout=20,
    )
    response.raise_for_status()
    data = response.json()
    return data if isinstance(data, list) else []


def fetch_radio_stations(progress=None) -> list[dict]:
    """Тянет максимум Lo-Fi/чилл-станций из Radio Browser и убирает дубли."""
    queries = [("tag", tag) for tag in RADIO_TAGS]
    queries += [("name", name) for name in RADIO_NAME_QUERIES]

    def work(kind: str, value: str) -> list:
        params = {
            kind: value,
            "limit": 500,
            "hidebroken": "true",
            "order": "clickcount",
            "reverse": "true",
        }
        last_error: Exception | None = None
        for host in RADIO_API_HOSTS:
            try:
                return _radio_api(host, params)
            except Exception as exc:
                last_error = exc
        if progress is not None:
            progress(f"Не ответил запрос «{value}»: {last_error}")
        return []

    stations: dict[str, dict] = {}
    seen_urls: set[str] = set()
    total_queries = len(queries)
    done = 0

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {
            pool.submit(work, kind, value): (kind, value)
            for kind, value in queries
        }
        for future in as_completed(futures):
            done += 1
            if progress is not None and (done == 1 or done % 4 == 0 or done == total_queries):
                progress(f"Станции: {done}/{total_queries} запросов, найдено {len(stations)}")
            try:
                items = future.result()
            except Exception:
                continue
            for item in items:
                url = _clean_radio_text(item.get("url_resolved") or item.get("url"))
                if not url.startswith("http"):
                    continue
                lowered = url.lower()
                if ".pls" in lowered or ".m3u" in lowered:
                    continue
                codec = _clean_radio_text(item.get("codec")).upper()
                if codec and codec not in {
                    "MP3", "AAC", "AAC+", "OGG", "OPUS", "M4A", "MP4",
                }:
                    continue
                try:
                    bitrate = int(item.get("bitrate") or 0)
                except (TypeError, ValueError):
                    bitrate = 0
                if 0 < bitrate < 32:
                    continue
                key = _clean_radio_text(item.get("stationuuid")) or url
                if key in stations or url in seen_urls:
                    continue
                seen_urls.add(url)
                stations[key] = {
                    "uuid": key,
                    "name": _clean_radio_text(item.get("name")) or "Без названия",
                    "url": url,
                    "country": _clean_radio_text(item.get("country")),
                    "tags": _clean_radio_text(item.get("tags")),
                    "codec": codec or "MP3",
                    "bitrate": bitrate,
                    "clicks": int(item.get("clickcount") or 0),
                    "homepage": _clean_radio_text(item.get("homepage")),
                }

    result = list(stations.values())
    result.sort(key=lambda item: (-item.get("clicks", 0), item["name"].casefold()))
    return result


def load_radio_cache() -> tuple[list[dict], str | None]:
    if not RADIO_CACHE_PATH.exists():
        return [], None
    try:
        data = json.loads(RADIO_CACHE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return [], None
    stations = data.get("stations")
    if not isinstance(stations, list):
        return [], None
    return stations, data.get("updated_at")


def save_radio_cache(stations: list[dict]) -> None:
    RADIO_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(stations),
        "stations": stations,
    }
    RADIO_CACHE_PATH.write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )


class RadioLoader(QThread):
    loaded = pyqtSignal(list)
    failed = pyqtSignal(str)
    progress = pyqtSignal(str)

    def run(self) -> None:
        try:
            stations = fetch_radio_stations(self.progress.emit)
            if not stations:
                self.failed.emit("Не удалось получить список станций.")
                return
            save_radio_cache(stations)
            self.loaded.emit(stations)
        except Exception as exc:
            self.failed.emit(str(exc))


# ---------------------------------------------------------------------------
# Регулятор громкости
# ---------------------------------------------------------------------------


class VolumeKnob(QWidget):
    """Красивый круглый регулятор громкости с градиентной дугой."""

    valueChanged = pyqtSignal(int)

    def __init__(self, value: int = 70, theme: dict | None = None, parent=None):
        super().__init__(parent)
        self._value = max(0, min(100, int(value)))
        self.theme = theme or THEMES[DEFAULT_THEME]
        self._hover = False
        self.setFixedSize(156, 156)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"Громкость: {self._value}%")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def value(self) -> int:
        return self._value

    def set_value(self, value: int, emit: bool = True) -> None:
        value = max(0, min(100, int(value)))
        if value == self._value:
            return
        self._value = value
        self.setToolTip(f"Громкость: {value}%")
        self.update()
        if emit:
            self.valueChanged.emit(value)

    def set_theme(self, theme: dict) -> None:
        self.theme = theme
        self.update()

    def _value_from_pos(self, pos: QPointF) -> int:
        center = QPointF(self.width() / 2, self.height() / 2)
        dx = pos.x() - center.x()
        dy = center.y() - pos.y()
        if abs(dx) < 0.01 and abs(dy) < 0.01:
            return self._value
        angle = math.degrees(math.atan2(dy, dx)) % 360
        t = (225 - angle) % 360
        if t > 270:
            if t > 315:
                t = 0
            else:
                t = 270
        return int(round(t / 270 * 100))

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.set_value(self._value_from_pos(event.position()))
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.set_value(self._value_from_pos(event.position()))
        super().mouseMoveEvent(event)

    def wheelEvent(self, event) -> None:  # noqa: N802
        steps = event.angleDelta().y() / 120
        self.set_value(self._value + int(steps * 3))
        event.accept()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height())
        rect = QRectF(
            (self.width() - side) / 2 + 8,
            (self.height() - side) / 2 + 8,
            side - 16,
            side - 16,
        )
        center = rect.center()
        accent = QColor(self.theme["accent"])
        accent2 = QColor(self.theme["accent2"])

        glow = QRadialGradient(center, side * 0.52)
        glow.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 55 if self._hover else 32))
        glow.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
        painter.setBrush(QBrush(glow))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(center, side * 0.52, side * 0.52)

        painter.setBrush(QColor(255, 255, 255, 12))
        painter.setPen(QPen(QColor(255, 255, 255, 34), 1))
        painter.drawEllipse(rect)

        arc_rect = rect.adjusted(13, 13, -13, -13)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(QColor(255, 255, 255, 30), 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        painter.drawArc(arc_rect, 225 * 16, -270 * 16)

        if self._value > 0:
            gradient = QConicalGradient(center, 225)
            gradient.setColorAt(0.0, accent)
            gradient.setColorAt(0.55, QColor(self.theme["accent3"]))
            gradient.setColorAt(1.0, accent2)
            painter.setPen(
                QPen(QBrush(gradient), 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            )
            painter.drawArc(arc_rect, 225 * 16, int(-270 * 16 * self._value / 100))

        angle = math.radians(225 - 270 * self._value / 100)
        radius = arc_rect.width() / 2
        dot = QPointF(
            center.x() + radius * math.cos(angle),
            center.y() - radius * math.sin(angle),
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(accent2.red(), accent2.green(), accent2.blue(), 70))
        painter.drawEllipse(dot, 10, 10)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(dot, 4.5, 4.5)

        painter.setPen(QColor(self.theme["text"]))
        font = QFont("Segoe UI", 20)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        value_rect = QRectF(center.x() - 60, center.y() - 30, 120, 40)
        painter.drawText(value_rect, Qt.AlignmentFlag.AlignCenter, f"{self._value}%")

        painter.setPen(QColor(self.theme["muted"]))
        font = QFont("Segoe UI", 7)
        font.setWeight(QFont.Weight.DemiBold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.2)
        painter.setFont(font)
        label_rect = QRectF(center.x() - 70, center.y() + 12, 140, 20)
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, "ГРОМКОСТЬ")
        painter.end()


class EqBars(QWidget):
    """Маленький эквалайзер, оживающий при воспроизведении."""

    def __init__(self, theme: dict | None = None, parent=None):
        super().__init__(parent)
        self.theme = theme or THEMES[DEFAULT_THEME]
        self._active = False
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._tick)
        self.setFixedSize(92, 34)

    def set_active(self, active: bool) -> None:
        self._active = active
        if active and not self._timer.isActive():
            self._timer.start()
        elif not active:
            self._timer.stop()
        self.update()

    def set_theme(self, theme: dict) -> None:
        self.theme = theme
        self.update()

    def _tick(self) -> None:
        self._phase += 0.5
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        accent = QColor(self.theme["accent"])
        accent2 = QColor(self.theme["accent2"])
        count = 5
        gap = 5
        bar_width = (self.width() - gap * (count - 1)) / count
        for index in range(count):
            wave = abs(math.sin(self._phase + index * 1.15))
            wave2 = abs(math.cos(self._phase * 0.7 + index * 0.8))
            level = 0.25 + 0.75 * max(wave, wave2) if self._active else 0.18
            height = 5 + (self.height() - 7) * level
            x = index * (bar_width + gap)
            y = self.height() - height
            gradient = QLinearGradient(0, y, 0, self.height())
            gradient.setColorAt(0.0, accent2)
            gradient.setColorAt(1.0, accent)
            painter.setBrush(QBrush(gradient))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(QRectF(x, y, bar_width, height), 2.5, 2.5)
        painter.end()


class SettingsDialog(QDialog):
    def __init__(self, parent=None, delay=0.5, max_duration=180, max_size=25, timeout=90):
        super().__init__(parent)
        self.setWindowTitle("Настройки загрузки")
        self.setModal(True)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(14)

        title = QLabel("Настройки загрузки")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        form = QVBoxLayout()
        form.setSpacing(10)

        self.delay = QDoubleSpinBox()
        self.delay.setRange(0.0, 10.0)
        self.delay.setSingleStep(0.1)
        self.delay.setValue(delay)
        self.delay.setSuffix(" сек")
        form.addLayout(self._row("Пауза между файлами", self.delay))

        self.max_duration = QSpinBox()
        self.max_duration.setRange(5, 600)
        self.max_duration.setValue(max_duration)
        self.max_duration.setSuffix(" сек")
        form.addLayout(self._row("Макс. длительность", self.max_duration))

        self.max_size = QSpinBox()
        self.max_size.setRange(1, 300)
        self.max_size.setValue(max_size)
        self.max_size.setSuffix(" МБ")
        form.addLayout(self._row("Макс. размер файла", self.max_size))

        self.timeout = QSpinBox()
        self.timeout.setRange(10, 300)
        self.timeout.setValue(timeout)
        self.timeout.setSuffix(" сек")
        form.addLayout(self._row("Таймаут сети", self.timeout))

        for spin in (self.delay, self.max_duration, self.max_size, self.timeout):
            spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)

        layout.addLayout(form)
        layout.addStretch()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def _row(label: str, widget: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        text = QLabel(label)
        text.setStyleSheet("color: #b8aed6; font-size: 13px;")
        row.addWidget(text)
        row.addStretch()
        widget.setFixedWidth(140)
        row.addWidget(widget)
        return row


# ---------------------------------------------------------------------------
# Главное окно
# ---------------------------------------------------------------------------


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ALARM HUNTER — будильники, рингтоны и Lo-Fi радио")
        self.resize(1380, 900)
        self.setMinimumSize(1120, 760)

        self.worker: ParserWorker | None = None
        self.radio_worker: RadioLoader | None = None
        self.harvest = True
        self.delay = 0.5
        self.max_duration = 180
        self.max_size = 25
        self.timeout = 90
        self.downloaded_count = 0

        self.settings = QSettings(
            str(core.BASE_DIR / "settings.ini"), QSettings.Format.IniFormat
        )
        theme_key = str(self.settings.value("theme", DEFAULT_THEME))
        if theme_key not in THEMES:
            theme_key = DEFAULT_THEME
        self.theme_key = theme_key
        self.theme = THEMES[theme_key]
        self.animate_background = str(
            self.settings.value("animate", "true")
        ).lower() in ("1", "true", "yes", "on")
        try:
            self.volume = max(0, min(100, int(self.settings.value("radio_volume", 70))))
        except (TypeError, ValueError):
            self.volume = 70
        self.radio_muted = str(
            self.settings.value("radio_muted", "false")
        ).lower() in ("1", "true", "yes", "on")

        self.radio_stations: list[dict] = []
        self.radio_loaded = False
        self.current_station: dict | None = None
        self.player = None
        self.audio_output = None

        self.radio_filter_timer = QTimer(self)
        self.radio_filter_timer.setSingleShot(True)
        self.radio_filter_timer.setInterval(220)
        self.radio_filter_timer.timeout.connect(self._apply_radio_filter)

        self.volume_save_timer = QTimer(self)
        self.volume_save_timer.setSingleShot(True)
        self.volume_save_timer.setInterval(600)
        self.volume_save_timer.timeout.connect(self._save_radio_settings)

        self.setStyleSheet(build_style(self.theme))
        self._build_ui()
        self._init_player()
        self._apply_placeholder_colors()
        self._refresh_library_count()
        self._refresh_theme_cards()

    # -- построение интерфейса ------------------------------------------------

    def _build_ui(self) -> None:
        self.background = BackgroundWidget(self.theme)
        self.background.set_animation_enabled(self.animate_background)
        self.setCentralWidget(self.background)
        root = QHBoxLayout(self.background)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(18)

        root.addWidget(self._build_sidebar())
        root.addWidget(self._build_content(), 1)

    def _build_sidebar(self) -> QWidget:
        sidebar = Card("sidebar", radius=24)
        sidebar.setFixedWidth(238)
        add_shadow(sidebar, blur=36, dy=10, alpha=110)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(18, 24, 18, 18)
        layout.setSpacing(8)

        logo_row = QHBoxLayout()
        logo_row.setSpacing(12)
        mark = QLabel("A")
        mark.setObjectName("logoMark")
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setFixedSize(46, 46)
        logo_row.addWidget(mark)
        logo_text = QVBoxLayout()
        logo_text.setSpacing(0)
        name = QLabel("ALARM")
        name.setObjectName("logoName")
        sub = QLabel("HUNTER")
        sub.setObjectName("logoSub")
        logo_text.addWidget(name)
        logo_text.addWidget(sub)
        logo_row.addLayout(logo_text)
        logo_row.addStretch()
        layout.addLayout(logo_row)
        layout.addSpacing(22)

        section = QLabel("РЕЖИМ")
        section.setObjectName("sectionLabel")
        layout.addWidget(section)

        self.nav_search = NavButton("⌕   Поиск по фразе")
        self.nav_all = NavButton("↓   Всё подряд")
        self.nav_all.setChecked(True)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_group.addButton(self.nav_search)
        self.nav_group.addButton(self.nav_all)
        self.nav_search.clicked.connect(lambda: self._set_mode(False))
        self.nav_all.clicked.connect(lambda: self._set_mode(True))
        layout.addWidget(self.nav_search)
        layout.addWidget(self.nav_all)
        layout.addSpacing(18)

        section2 = QLabel("БИБЛИОТЕКА")
        section2.setObjectName("sectionLabel")
        layout.addWidget(section2)

        nav_library = NavButton("♫   Мои звуки", checkable=False)
        nav_library.clicked.connect(self._open_sounds)
        layout.addWidget(nav_library)

        nav_radio = NavButton("◉   Lo-Fi радио", checkable=False)
        nav_radio.clicked.connect(lambda: self._show_page(2))
        layout.addWidget(nav_radio)

        nav_themes = NavButton("◐   Темы", checkable=False)
        nav_themes.clicked.connect(lambda: self._show_page(1))
        layout.addWidget(nav_themes)

        nav_settings = NavButton("⚙   Настройки", checkable=False)
        nav_settings.clicked.connect(self._open_settings)
        layout.addWidget(nav_settings)

        layout.addStretch()

        footer = Card("sideFooter", radius=14)
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(14, 12, 14, 12)
        footer_layout.setSpacing(3)
        footer_title = QLabel("MP3 · WAV · LO-FI")
        footer_title.setObjectName("footerTitle")
        footer_text = QLabel("MIDI и прочая синтетика\nне скачиваются")
        footer_text.setObjectName("footerText")
        footer_layout.addWidget(footer_title)
        footer_layout.addWidget(footer_text)
        layout.addWidget(footer)

        version = QLabel("v3.0 · archive.org / WAP / MyInstants / Radio Browser")
        version.setObjectName("versionLabel")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version.setWordWrap(True)
        layout.addWidget(version)

        return sidebar

    def _build_content(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(14)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("Будильники, рингтоны и Lo-Fi")
        title.setObjectName("mainTitle")
        subtitle = QLabel("Старые WAP-сайты, Nokia, Sony Ericsson, Motorola, Siemens")
        subtitle.setObjectName("mainSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()

        tabs_frame = QFrame()
        tabs_frame.setObjectName("tabs")
        tabs_layout = QHBoxLayout(tabs_frame)
        tabs_layout.setContentsMargins(4, 4, 4, 4)
        tabs_layout.setSpacing(4)
        self.tab_parser = TabButton("Парсер")
        self.tab_themes = TabButton("Темы")
        self.tab_radio = TabButton("Lo-Fi радио")
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self.tab_buttons = (self.tab_parser, self.tab_themes, self.tab_radio)
        for index, tab in enumerate(self.tab_buttons):
            self.tab_group.addButton(tab)
            tabs_layout.addWidget(tab)
            tab.clicked.connect(lambda _checked, i=index: self._show_page(i))
        self.tab_parser.setChecked(True)
        header.addWidget(tabs_frame, 0, Qt.AlignmentFlag.AlignVCenter)

        status_pill = QLabel("●  archive.org")
        status_pill.setObjectName("statusPill")
        header.addWidget(status_pill, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_parser_page())
        self.pages.addWidget(self._build_themes_page())
        self.pages.addWidget(self._build_radio_page())
        layout.addWidget(self.pages, 1)
        return content

    def _show_page(self, index: int) -> None:
        if index < 0 or index >= len(self.tab_buttons):
            return
        self.pages.setCurrentIndex(index)
        for i, tab in enumerate(self.tab_buttons):
            tab.setChecked(i == index)
        if index == 2:
            self._ensure_radio_loaded()

    def _build_parser_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        stats = QHBoxLayout()
        stats.setSpacing(14)
        self.card_catalog = StatCard(
            "В каталоге", "0", "звуков доступно", "statPurple"
        )
        self.card_downloaded = StatCard(
            "Скачано", "0", "звуков в библиотеке", "statBlue"
        )
        self.card_format = StatCard(
            "Формат", "MP3", "без MIDI", "statDark"
        )
        for card in (self.card_catalog, self.card_downloaded, self.card_format):
            stats.addWidget(card, 1)
        layout.addLayout(stats)

        layout.addWidget(self._build_controls())
        layout.addWidget(self._build_results(), 1)
        layout.addWidget(self._build_log())
        return page

    def _build_controls(self) -> QWidget:
        card = Card("card")
        add_shadow(card, blur=30, dy=8, alpha=80)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(10)
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText(
            "Введите фразу: просыпайся мой хозяин, вставай штанишки одевай..."
        )
        self.search.setClearButtonEnabled(True)
        palette = self.search.palette()
        palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(self.theme["dim"]))
        self.search.setPalette(palette)
        self.search.returnPressed.connect(self._search_enter)
        top.addWidget(self.search, 1)

        self.start_button = QPushButton("Скачать всё подряд")
        self.start_button.setObjectName("primary")
        self.start_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_button.setFixedSize(210, 48)
        self.start_button.clicked.connect(self._on_start_clicked)
        add_shadow(self.start_button, blur=26, dy=6, alpha=120)
        top.addWidget(self.start_button)
        layout.addLayout(top)

        filters = QHBoxLayout()
        filters.setSpacing(8)
        filters.addWidget(self._filter_label("Источники"))
        self.chip_wap = ChipButton("WAP")
        self.chip_phones = ChipButton("Телефоны")
        self.chip_memes = ChipButton("MyInstants")
        for chip in (self.chip_wap, self.chip_phones, self.chip_memes):
            filters.addWidget(chip)

        filters.addSpacing(14)
        filters.addWidget(self._filter_label("Формат"))
        self.format_group = QButtonGroup(self)
        self.format_group.setExclusive(True)
        self.format_chips: dict[str, ChipButton] = {}
        for fmt, label in (("mp3", "MP3"), ("wav", "WAV"), ("both", "MP3 + WAV")):
            chip = ChipButton(label, checked=(fmt == "mp3"))
            chip.setToolTip(
                "MP3 — самый компактный\n"
                "WAV — без потерь, больше по размеру\n"
                "MP3 + WAV — сохранить оба варианта"
            )
            chip.clicked.connect(lambda _checked, value=fmt: self._format_changed(value))
            self.format_group.addButton(chip)
            self.format_chips[fmt] = chip
            filters.addWidget(chip)

        filters.addSpacing(10)
        filters.addWidget(self._filter_label("На запрос"))
        self.limit_spin = QSpinBox()
        self.limit_spin.setRange(1, 100)
        self.limit_spin.setValue(10)
        self.limit_spin.setFixedWidth(74)
        self.limit_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        filters.addWidget(self.limit_spin)

        filters.addSpacing(10)
        filters.addWidget(self._filter_label("Всего"))
        self.total_spin = QSpinBox()
        self.total_spin.setRange(1, 5000)
        self.total_spin.setValue(500)
        self.total_spin.setFixedWidth(86)
        self.total_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        filters.addWidget(self.total_spin)
        filters.addStretch()
        layout.addLayout(filters)

        progress_row = QHBoxLayout()
        progress_row.setSpacing(12)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(9)
        progress_row.addWidget(self.progress, 1)
        self.progress_label = QLabel("Готов к работе")
        self.progress_label.setObjectName("progressLabel")
        self.progress_label.setMinimumWidth(210)
        self.progress_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        progress_row.addWidget(self.progress_label)
        layout.addLayout(progress_row)

        return card

    def _build_results(self) -> QWidget:
        card = Card("card")
        add_shadow(card, blur=30, dy=8, alpha=80)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("Результаты")
        title.setObjectName("cardTitle")
        header.addWidget(title)
        self.results_count = QLabel("0 звуков")
        self.results_count.setObjectName("mutedLabel")
        header.addWidget(self.results_count)
        header.addStretch()
        open_button = QPushButton("Открыть папку")
        open_button.setObjectName("ghost")
        open_button.setCursor(Qt.CursorShape.PointingHandCursor)
        open_button.clicked.connect(self._open_sounds)
        header.addWidget(open_button)
        layout.addLayout(header)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["ЗВУК", "ИСТОЧНИК", "ДЛИТЕЛЬНОСТЬ", "СТАТУС"])
        for column in range(4):
            item = self.table.horizontalHeaderItem(column)
            if item is not None:
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                )
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.verticalHeader().setDefaultSectionSize(42)
        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table, 1)
        return card

    def _build_log(self) -> QWidget:
        card = Card("logCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(4)
        header = QHBoxLayout()
        title = QLabel("ЖУРНАЛ")
        title.setObjectName("sectionLabel")
        header.addWidget(title)
        header.addStretch()
        clear = QPushButton("Очистить")
        clear.setObjectName("link")
        clear.setCursor(Qt.CursorShape.PointingHandCursor)
        clear.clicked.connect(lambda: self.log_view.clear())
        header.addWidget(clear)
        layout.addLayout(header)

        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("log")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(600)
        self.log_view.setFixedHeight(92)
        layout.addWidget(self.log_view)
        return card

    @staticmethod
    def _filter_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("filterLabel")
        return label

    def _build_themes_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("Темы оформления")
        title.setObjectName("pageTitle")
        subtitle = QLabel(
            "Liquid glass: живой фон, полупрозрачное стекло и акцентные градиенты"
        )
        subtitle.setObjectName("pageSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        hint = QLabel("Выбор сохраняется автоматически")
        hint.setObjectName("mutedLabel")
        header.addWidget(hint, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(header)

        grid = QGridLayout()
        grid.setSpacing(14)
        self.theme_cards: dict[str, ThemeCard] = {}
        for index, (key, theme) in enumerate(THEMES.items()):
            card = ThemeCard(key, theme)
            card.clicked.connect(self.apply_theme)
            self.theme_cards[key] = card
            grid.addWidget(card, index // 3, index % 3)
        for column in range(3):
            grid.setColumnStretch(column, 1)
        layout.addLayout(grid)

        options = Card("card")
        add_shadow(options, blur=28, dy=7, alpha=70)
        options_layout = QHBoxLayout(options)
        options_layout.setContentsMargins(22, 16, 22, 16)
        options_layout.setSpacing(16)
        option_text = QVBoxLayout()
        option_text.setSpacing(2)
        option_title = QLabel("Liquid glass")
        option_title.setObjectName("optionTitle")
        option_sub = QLabel(
            "Градиентные пятна медленно плавают под стеклянными панелями"
        )
        option_sub.setObjectName("optionSubtitle")
        option_text.addWidget(option_title)
        option_text.addWidget(option_sub)
        options_layout.addLayout(option_text)
        options_layout.addStretch()
        self.animate_check = QCheckBox("Живой фон")
        self.animate_check.setChecked(self.animate_background)
        self.animate_check.toggled.connect(self._set_background_animation)
        options_layout.addWidget(self.animate_check)
        layout.addWidget(options)
        layout.addStretch()
        return page

    def _build_radio_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("Lo-Fi радио")
        title.setObjectName("pageTitle")
        subtitle = QLabel(
            "Chillhop, jazz, ambient и downtempo — тысячи станций Radio Browser"
        )
        subtitle.setObjectName("pageSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        self.radio_count = QLabel("0 станций")
        self.radio_count.setObjectName("mutedLabel")
        header.addWidget(self.radio_count, 0, Qt.AlignmentFlag.AlignVCenter)
        self.radio_refresh = QPushButton("Обновить станции")
        self.radio_refresh.setObjectName("ghost")
        self.radio_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.radio_refresh.clicked.connect(self._refresh_radio)
        header.addWidget(self.radio_refresh, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(14)

        now = Card("card")
        add_shadow(now, blur=30, dy=8, alpha=80)
        now_layout = QVBoxLayout(now)
        now_layout.setContentsMargins(22, 20, 22, 18)
        now_layout.setSpacing(10)

        live_row = QHBoxLayout()
        live_row.setSpacing(10)
        live_title = QLabel("СЕЙЧАС ИГРАЕТ")
        live_title.setObjectName("sectionLabel")
        live_row.addWidget(live_title)
        self.eq = EqBars(self.theme)
        live_row.addWidget(self.eq)
        live_row.addStretch()
        self.radio_live = QLabel("● LIVE")
        self.radio_live.setObjectName("radioLive")
        self.radio_live.setVisible(False)
        live_row.addWidget(self.radio_live)
        now_layout.addLayout(live_row)

        self.radio_name = QLabel("Выберите станцию")
        self.radio_name.setObjectName("radioName")
        self.radio_name.setWordWrap(True)
        now_layout.addWidget(self.radio_name)

        self.radio_meta = QLabel(
            "Двойной клик по станции справа — и музыка польётся."
        )
        self.radio_meta.setObjectName("radioMeta")
        self.radio_meta.setWordWrap(True)
        now_layout.addWidget(self.radio_meta)

        self.radio_status = QLabel("Готово к воспроизведению")
        self.radio_status.setObjectName("radioStatus")
        self.radio_status.setWordWrap(True)
        now_layout.addWidget(self.radio_status)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.play_button = QPushButton("▶  Слушать")
        self.play_button.setObjectName("primary")
        self.play_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_button.setFixedSize(154, 46)
        self.play_button.clicked.connect(self._toggle_play)
        add_shadow(self.play_button, blur=24, dy=6, alpha=110)
        buttons.addWidget(self.play_button)
        self.random_button = QPushButton("Случайная")
        self.random_button.setObjectName("ghost")
        self.random_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.random_button.clicked.connect(self._play_random)
        buttons.addWidget(self.random_button)
        buttons.addStretch()
        now_layout.addLayout(buttons)

        volume_row = QHBoxLayout()
        volume_row.setSpacing(14)
        self.volume_knob = VolumeKnob(self.volume, self.theme)
        self.volume_knob.valueChanged.connect(self._on_volume_changed)
        volume_row.addWidget(self.volume_knob, 0, Qt.AlignmentFlag.AlignHCenter)
        volume_side = QVBoxLayout()
        volume_side.setSpacing(6)
        volume_side.addStretch()
        self.volume_label = QLabel(f"{self.volume}%")
        self.volume_label.setObjectName("volumeValue")
        volume_side.addWidget(self.volume_label)
        self.mute_button = QPushButton()
        self.mute_button.setObjectName("ghost")
        self.mute_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mute_button.clicked.connect(self._toggle_mute)
        volume_side.addWidget(self.mute_button)
        volume_hint = QLabel("Колесо мыши\nили перетаскивание")
        volume_hint.setObjectName("volumeHint")
        volume_side.addWidget(volume_hint)
        volume_side.addStretch()
        volume_row.addLayout(volume_side, 1)
        now_layout.addLayout(volume_row)
        now_layout.addStretch()
        body.addWidget(now, 2)

        stations = Card("card")
        add_shadow(stations, blur=30, dy=8, alpha=80)
        stations_layout = QVBoxLayout(stations)
        stations_layout.setContentsMargins(18, 16, 18, 14)
        stations_layout.setSpacing(10)

        stations_head = QHBoxLayout()
        stations_title = QLabel("Станции")
        stations_title.setObjectName("cardTitle")
        stations_head.addWidget(stations_title)
        self.radio_filter_count = QLabel("")
        self.radio_filter_count.setObjectName("mutedLabel")
        stations_head.addWidget(self.radio_filter_count)
        stations_head.addStretch()
        stations_layout.addLayout(stations_head)

        self.radio_search = QLineEdit()
        self.radio_search.setObjectName("search")
        self.radio_search.setPlaceholderText(
            "Поиск: lofi, jazz, ambient, страна, жанр..."
        )
        self.radio_search.setClearButtonEnabled(True)
        self.radio_search.textChanged.connect(
            lambda _text: self.radio_filter_timer.start()
        )
        stations_layout.addWidget(self.radio_search)

        self.radio_table = QTableWidget(0, 4)
        self.radio_table.setHorizontalHeaderLabels(
            ["СТАНЦИЯ", "СТРАНА", "ЖАНР", "КБИТ/С"]
        )
        for column in range(4):
            item = self.radio_table.horizontalHeaderItem(column)
            if item is not None:
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                )
        self.radio_table.verticalHeader().setVisible(False)
        self.radio_table.setShowGrid(False)
        self.radio_table.setAlternatingRowColors(True)
        self.radio_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.radio_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.radio_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.radio_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.radio_table.verticalHeader().setDefaultSectionSize(40)
        radio_header = self.radio_table.horizontalHeader()
        radio_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        radio_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        radio_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        radio_header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.radio_table.cellDoubleClicked.connect(
            lambda row, _column: self._play_row(row)
        )
        stations_layout.addWidget(self.radio_table, 1)

        hint = QLabel("Двойной клик — играть · выбор сохраняется в кэше")
        hint.setObjectName("mutedLabel")
        stations_layout.addWidget(hint)
        body.addWidget(stations, 3)

        layout.addLayout(body, 1)
        return page

    # -- логика ---------------------------------------------------------------

    def _set_mode(self, harvest: bool) -> None:
        self.harvest = harvest
        self.nav_all.setChecked(harvest)
        self.nav_search.setChecked(not harvest)
        if harvest:
            self.search.setEnabled(False)
            self.search.setPlaceholderText("Режим «всё подряд»: поиск не нужен")
            self.start_button.setText("Скачать всё подряд")
        else:
            self.search.setEnabled(True)
            self.search.setPlaceholderText(
                "Введите фразу: просыпайся мой хозяин, вставай штанишки одевай..."
            )
            self.start_button.setText("Найти и скачать")

    def _search_enter(self) -> None:
        if self.worker and self.worker.isRunning():
            return
        self._set_mode(False)
        self._start_worker()

    def _format_changed(self, fmt: str) -> None:
        labels = {"mp3": "MP3", "wav": "WAV", "both": "MP3 + WAV"}
        self.card_format.set_value(labels.get(fmt, fmt.upper()))

    def _settings(self) -> RunSettings:
        fmt = next(
            (key for key, chip in self.format_chips.items() if chip.isChecked()),
            "mp3",
        )
        sources = []
        if self.chip_wap.isChecked():
            sources.append("wap")
        if self.chip_phones.isChecked():
            sources.append("phones")
        if self.chip_memes.isChecked():
            sources.append("myinstants")
        return RunSettings(
            harvest=self.harvest,
            query=self.search.text().strip(),
            sources=tuple(sources),
            fmt=fmt,
            limit=self.limit_spin.value(),
            max_total=self.total_spin.value(),
            delay=self.delay,
            max_duration=float(self.max_duration),
            max_size_mb=float(self.max_size),
            timeout=float(self.timeout),
        )

    def _on_start_clicked(self) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.start_button.setEnabled(False)
            self.start_button.setText("Останавливаю...")
            return
        self._start_worker()

    def _start_worker(self) -> None:
        settings = self._settings()
        if not settings.sources:
            QMessageBox.warning(self, "Нет источников", "Выберите хотя бы один источник.")
            return
        if settings.fmt in ("wav", "both") and not core.find_ffmpeg():
            QMessageBox.warning(
                self,
                "Нужен ffmpeg",
                "Для WAV установите imageio-ffmpeg:\n"
                ".venv\\Scripts\\python.exe -m pip install imageio-ffmpeg",
            )
            return

        self.table.setRowCount(0)
        self.results_count.setText("0 звуков")
        self.progress.setRange(0, 0)
        self.progress_label.setText("Загружаю каталоги...")
        self.start_button.setText("Остановить")
        self.start_button.setEnabled(True)
        self.append_log("=" * 58)
        self.append_log("Запуск: " + ("всё подряд" if settings.harvest else f"поиск «{settings.query}»"))
        self.append_log(f"Источники: {', '.join(settings.sources)} · формат: {settings.fmt}")

        self.worker = ParserWorker(settings, self)
        self.worker.log.connect(self.append_log)
        self.worker.catalog.connect(self._on_catalog)
        self.worker.planned.connect(self._on_planned)
        self.worker.progress.connect(self._on_progress)
        self.worker.status.connect(self._on_status)
        self.worker.finished_ok.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.finished.connect(self._on_worker_thread_finished)
        self.worker.start()

    def _on_catalog(self, count: int) -> None:
        self.card_catalog.set_value(f"{count:,}".replace(",", " "))

    def _on_planned(self, plan: list) -> None:
        self.table.setRowCount(len(plan))
        self.results_count.setText(f"{len(plan)} звуков")
        for row, item in enumerate(plan):
            title = QTableWidgetItem(str(item.get("title", "")))
            title.setToolTip(str(item.get("title", "")))
            title.setForeground(QColor("#f1ecff"))
            self.table.setItem(row, 0, title)

            source = QTableWidgetItem(str(item.get("source", "")))
            source.setForeground(QColor("#c084fc"))
            self.table.setItem(row, 1, source)

            duration = QTableWidgetItem("—")
            duration.setForeground(QColor("#8f86a8"))
            self.table.setItem(row, 2, duration)

            status = QTableWidgetItem("В очереди")
            status.setForeground(QColor("#8f86a8"))
            self.table.setItem(row, 3, status)

        self.progress.setRange(0, max(len(plan), 1))
        self.progress.setValue(0)
        self.progress_label.setText(f"В очереди: {len(plan)}")
        if plan:
            self.table.scrollToTop()

    def _on_progress(self, current: int, total: int) -> None:
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(current)
        self.progress_label.setText(f"Обработано {current} из {total}")

    def _on_status(self, row: int, status: str, detail: str) -> None:
        if row < 0 or row >= self.table.rowCount():
            return
        status_item = self.table.item(row, 3)
        if status_item is None:
            status_item = QTableWidgetItem()
            self.table.setItem(row, 3, status_item)
        status_item.setText(status)
        colors = {
            "Готово": "#4ade80",
            "Ошибка": "#fb7185",
            "Пропуск": "#fbbf24",
            "Дубликат": "#fbbf24",
            "Скачивание": "#c084fc",
            "В очереди": "#8f86a8",
        }
        status_item.setForeground(QColor(colors.get(status, "#c084fc")))
        status_item.setToolTip(detail)

        if detail and status in ("Готово", "Пропуск", "Дубликат"):
            duration_item = self.table.item(row, 2)
            if duration_item is not None:
                duration_item.setText(detail)
                duration_item.setForeground(
                    QColor("#d8d0ee") if status == "Готово" else QColor("#fbbf24")
                )
        if status == "Готово":
            self.downloaded_count += 1
            self.card_downloaded.set_value(str(self.downloaded_count))
            self.table.scrollToItem(status_item)

    def _on_finished(self, downloaded: int, skipped: int, errors: int) -> None:
        self.start_button.setEnabled(True)
        self.start_button.setText(
            "Скачать всё подряд" if self.harvest else "Найти и скачать"
        )
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.progress_label.setText(
            f"Готово: {downloaded} · пропуск: {skipped} · ошибок: {errors}"
        )
        self.append_log(
            f"Готово. Скачано: {downloaded}, пропущено: {skipped}, ошибок: {errors}."
        )
        self._refresh_library_count()

    def _on_failed(self, message: str) -> None:
        self.start_button.setEnabled(True)
        self.start_button.setText(
            "Скачать всё подряд" if self.harvest else "Найти и скачать"
        )
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress_label.setText("Ошибка")
        self.append_log("ОШИБКА: " + message)
        QMessageBox.critical(self, "Ошибка", message)

    def _on_worker_thread_finished(self) -> None:
        if self.sender() is self.worker:
            self.worker = None

    def _refresh_library_count(self) -> None:
        metadata = core.load_metadata(core.BASE_DIR / "metadata.json")
        count = len(metadata.get("sounds", []))
        self.downloaded_count = count
        self.card_downloaded.set_value(str(count))

    # -- темы -----------------------------------------------------------------

    def _refresh_theme_cards(self) -> None:
        if not hasattr(self, "theme_cards"):
            return
        for key, card in self.theme_cards.items():
            card.set_active(key == self.theme_key)

    def _apply_placeholder_colors(self) -> None:
        for widget in (
            getattr(self, "search", None),
            getattr(self, "radio_search", None),
        ):
            if widget is None:
                continue
            palette = widget.palette()
            palette.setColor(
                QPalette.ColorRole.PlaceholderText, QColor(self.theme["dim"])
            )
            widget.setPalette(palette)

    def apply_theme(self, key: str) -> None:
        if key not in THEMES:
            return
        self.theme_key = key
        self.theme = THEMES[key]
        self.setStyleSheet(build_style(self.theme))
        if hasattr(self, "background"):
            self.background.set_theme(self.theme)
        if hasattr(self, "volume_knob"):
            self.volume_knob.set_theme(self.theme)
        if hasattr(self, "eq"):
            self.eq.set_theme(self.theme)
        self._apply_placeholder_colors()
        self._refresh_theme_cards()
        self.settings.setValue("theme", key)
        self.settings.sync()

    def _set_background_animation(self, enabled: bool) -> None:
        self.animate_background = enabled
        self.background.set_animation_enabled(enabled)
        self.settings.setValue("animate", "true" if enabled else "false")
        self.settings.sync()

    # -- радио ----------------------------------------------------------------

    def _init_player(self) -> None:
        if not MULTIMEDIA_AVAILABLE:
            self.radio_status.setText(
                "QtMultimedia не найден: воспроизведение станций недоступно."
            )
            self.play_button.setEnabled(False)
            self.random_button.setEnabled(False)
            self.radio_live.setVisible(False)
            self._update_mute_button()
            return
        self.audio_output = QAudioOutput(self)
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.audio_output)
        self.player.playbackStateChanged.connect(self._on_playback_state)
        self.player.errorOccurred.connect(self._on_player_error)
        self.player.mediaStatusChanged.connect(self._on_media_status)
        self._apply_volume()
        self._update_mute_button()

    def _ensure_radio_loaded(self) -> None:
        if self.radio_loaded:
            return
        self.radio_loaded = True
        stations, updated_at = load_radio_cache()
        if stations:
            self._set_radio_stations(stations)
            self.radio_status.setText("Станции загружены из кэша")
            if self._radio_cache_stale(updated_at):
                self._start_radio_loader(quiet=True)
        else:
            self.radio_status.setText("Загружаю станции Radio Browser...")
            self._start_radio_loader()

    @staticmethod
    def _radio_cache_stale(updated_at: str | None) -> bool:
        if not updated_at:
            return True
        try:
            updated = datetime.fromisoformat(updated_at)
        except (TypeError, ValueError):
            return True
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - updated).total_seconds()
        return age > 24 * 3600

    def _start_radio_loader(self, quiet: bool = False) -> None:
        if self.radio_worker and self.radio_worker.isRunning():
            return
        self.radio_refresh.setEnabled(False)
        if not quiet:
            self.radio_refresh.setText("Загружаю...")
        self.radio_worker = RadioLoader(self)
        self.radio_worker.progress.connect(self._on_radio_progress)
        self.radio_worker.loaded.connect(self._on_radio_loaded)
        self.radio_worker.failed.connect(self._on_radio_failed)
        self.radio_worker.finished.connect(self._on_radio_thread_finished)
        self.radio_worker.start()

    def _refresh_radio(self) -> None:
        if self.radio_worker and self.radio_worker.isRunning():
            return
        self.radio_status.setText("Обновляю список станций...")
        self._start_radio_loader()

    def _on_radio_progress(self, message: str) -> None:
        self.radio_status.setText(message)

    def _on_radio_loaded(self, stations: list) -> None:
        self._set_radio_stations(stations)
        self.radio_status.setText(f"Загружено станций: {len(stations)}")
        self.radio_refresh.setEnabled(True)
        self.radio_refresh.setText("Обновить станции")

    def _on_radio_failed(self, message: str) -> None:
        self.radio_refresh.setEnabled(True)
        self.radio_refresh.setText("Обновить станции")
        if not self.radio_stations:
            self._set_radio_stations(list(FALLBACK_STATIONS))
            self.radio_status.setText(
                f"Сеть недоступна, включён локальный набор станций. {message}"
            )
        else:
            self.radio_status.setText(f"Не удалось обновить: {message}")

    def _on_radio_thread_finished(self) -> None:
        if self.sender() is self.radio_worker:
            self.radio_worker = None

    def _set_radio_stations(self, stations: list[dict]) -> None:
        self.radio_stations = list(stations)
        table = self.radio_table
        table.setUpdatesEnabled(False)
        table.clearContents()
        table.setRowCount(len(self.radio_stations))
        for row, station in enumerate(self.radio_stations):
            name_item = QTableWidgetItem(station.get("name") or "Без названия")
            name_item.setData(Qt.ItemDataRole.UserRole, station)
            name_item.setToolTip(station.get("url", ""))
            table.setItem(row, 0, name_item)
            table.setItem(
                row, 1, QTableWidgetItem(station.get("country") or "—")
            )
            tags = [
                part.strip()
                for part in str(station.get("tags") or "").split(",")
                if part.strip()
            ]
            table.setItem(row, 2, QTableWidgetItem(", ".join(tags[:3]) or "—"))
            bitrate = int(station.get("bitrate") or 0)
            bitrate_item = QTableWidgetItem(str(bitrate) if bitrate else "—")
            bitrate_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            table.setItem(row, 3, bitrate_item)
        table.setUpdatesEnabled(True)
        self.radio_count.setText(
            f"{len(self.radio_stations):,} станций".replace(",", " ")
        )
        self._apply_radio_filter()

    def _apply_radio_filter(self) -> None:
        if not hasattr(self, "radio_table"):
            return
        needle = self.radio_search.text().strip().casefold()
        visible = 0
        for row in range(self.radio_table.rowCount()):
            item = self.radio_table.item(row, 0)
            station = item.data(Qt.ItemDataRole.UserRole) if item else None
            if not station:
                continue
            haystack = " ".join(
                str(station.get(key) or "")
                for key in ("name", "country", "tags", "codec")
            ).casefold()
            show = not needle or needle in haystack
            self.radio_table.setRowHidden(row, not show)
            if show:
                visible += 1
        total = len(self.radio_stations)
        self.radio_filter_count.setText(
            f"{visible} из {total}" if needle else ""
        )
        self.radio_count.setText(f"{total:,} станций".replace(",", " "))

    def _selected_station(self) -> dict | None:
        row = self.radio_table.currentRow()
        if row >= 0 and not self.radio_table.isRowHidden(row):
            item = self.radio_table.item(row, 0)
            if item is not None:
                station = item.data(Qt.ItemDataRole.UserRole)
                if station:
                    return station
        for row in range(self.radio_table.rowCount()):
            if self.radio_table.isRowHidden(row):
                continue
            item = self.radio_table.item(row, 0)
            if item is not None:
                station = item.data(Qt.ItemDataRole.UserRole)
                if station:
                    return station
        return None

    def _play_row(self, row: int) -> None:
        if row < 0:
            return
        item = self.radio_table.item(row, 0)
        if item is None:
            return
        station = item.data(Qt.ItemDataRole.UserRole)
        if station:
            self._play_station(station)

    def _play_station(self, station: dict | None) -> None:
        if not station:
            return
        if self.player is None:
            self.radio_status.setText(
                "QtMultimedia недоступен: воспроизведение станций невозможно."
            )
            return
        self.current_station = station
        self.radio_name.setText(station.get("name") or "Без названия")
        details = []
        if station.get("country"):
            details.append(str(station["country"]))
        tags = [
            part.strip()
            for part in str(station.get("tags") or "").split(",")
            if part.strip()
        ]
        if tags:
            details.append(" · ".join(tags[:3]))
        codec = station.get("codec") or "MP3"
        bitrate = station.get("bitrate") or 0
        details.append(f"{codec} {bitrate} кбит/с" if bitrate else str(codec))
        self.radio_meta.setText("  ·  ".join(details))
        self.radio_status.setText("Подключаюсь к потоку...")
        self.player.stop()
        self.player.setSource(QUrl(str(station.get("url"))))
        self.player.play()
        self.play_button.setText("❚❚  Пауза")
        self.eq.set_active(True)
        self.radio_live.setVisible(True)

    def _toggle_play(self) -> None:
        if self.player is None:
            return
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        elif self.current_station is not None:
            self.player.play()
        else:
            self._play_station(self._selected_station())

    def _play_random(self) -> None:
        visible = []
        for row in range(self.radio_table.rowCount()):
            if self.radio_table.isRowHidden(row):
                continue
            item = self.radio_table.item(row, 0)
            if item is None:
                continue
            station = item.data(Qt.ItemDataRole.UserRole)
            if station:
                visible.append(station)
        if visible:
            self._play_station(random.choice(visible))

    def _on_playback_state(self, state) -> None:
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.play_button.setText("❚❚  Пауза" if playing else "▶  Слушать")
        self.eq.set_active(playing)
        self.radio_live.setVisible(playing)
        if playing:
            self.radio_status.setText("В эфире")
        elif state == QMediaPlayer.PlaybackState.PausedState:
            self.radio_status.setText("Пауза")

    def _on_player_error(self, error, error_string: str) -> None:
        self.radio_status.setText(f"Ошибка воспроизведения: {error_string}")
        self.play_button.setText("▶  Слушать")
        self.eq.set_active(False)
        self.radio_live.setVisible(False)

    def _on_media_status(self, status) -> None:
        if status in (
            QMediaPlayer.MediaStatus.BufferingMedia,
            QMediaPlayer.MediaStatus.StalledMedia,
        ):
            self.radio_status.setText("Буферизация...")
        elif status in (
            QMediaPlayer.MediaStatus.BufferedMedia,
            QMediaPlayer.MediaStatus.LoadedMedia,
        ) and self.player is not None:
            if (
                self.player.playbackState()
                == QMediaPlayer.PlaybackState.PlayingState
            ):
                self.radio_status.setText("В эфире")

    def _on_volume_changed(self, value: int) -> None:
        self.volume = max(0, min(100, int(value)))
        if self.volume > 0 and self.radio_muted:
            self.radio_muted = False
        self._apply_volume()
        self._update_mute_button()
        self.volume_label.setText(f"{self.volume}%")
        self.volume_save_timer.start()

    def _apply_volume(self) -> None:
        if self.audio_output is None:
            return
        self.audio_output.setVolume(
            0.0 if self.radio_muted else self.volume / 100.0
        )

    def _toggle_mute(self) -> None:
        self.radio_muted = not self.radio_muted
        self._apply_volume()
        self._update_mute_button()
        self._save_radio_settings()

    def _update_mute_button(self) -> None:
        if not hasattr(self, "mute_button"):
            return
        self.mute_button.setText("🔇  Тихо" if self.radio_muted else "🔊  Звук")

    def _save_radio_settings(self) -> None:
        self.settings.setValue("radio_volume", self.volume)
        self.settings.setValue(
            "radio_muted", "true" if self.radio_muted else "false"
        )
        self.settings.sync()

    def _open_sounds(self) -> None:
        path = core.BASE_DIR / "sounds"
        path.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _open_settings(self) -> None:
        dialog = SettingsDialog(
            self,
            delay=self.delay,
            max_duration=self.max_duration,
            max_size=self.max_size,
            timeout=self.timeout,
        )
        if dialog.exec():
            self.delay = dialog.delay.value()
            self.max_duration = dialog.max_duration.value()
            self.max_size = dialog.max_size.value()
            self.timeout = dialog.timeout.value()

    def append_log(self, message: str) -> None:
        self.log_view.appendPlainText(str(message))
        bar = self.log_view.verticalScrollBar()
        bar.setValue(bar.maximum())

    def closeEvent(self, event) -> None:  # noqa: N802
        self._save_radio_settings()
        if self.player is not None:
            self.player.stop()
        if self.radio_worker and self.radio_worker.isRunning():
            self.radio_worker.wait(1500)
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            if not self.worker.wait(3000):
                self.worker.terminate()
                self.worker.wait(1000)
        event.accept()


# ---------------------------------------------------------------------------
# Стили
# ---------------------------------------------------------------------------


STYLE_TEMPLATE = Template("""
* {
    font-family: "Segoe UI", "Inter", sans-serif;
    outline: none;
}
QMainWindow, QWidget {
    color: $text;
}
QToolTip {
    background: $dialog_bg;
    color: $text;
    border: 1px solid $border;
    padding: 6px 8px;
    border-radius: 8px;
}
QFrame#sidebar {
    background: $panel_strong;
    border: 1px solid $border;
    border-radius: 24px;
}
QFrame#card, QFrame#logCard {
    background: $panel;
    border: 1px solid $border;
    border-radius: 20px;
}
QFrame#statPurple {
    background: $stat1;
    border: none;
    border-radius: 20px;
}
QFrame#statBlue {
    background: $stat2;
    border: none;
    border-radius: 20px;
}
QFrame#statDark {
    background: $stat3;
    border: 1px solid $border;
    border-radius: 20px;
}
QLabel#logoMark {
    background: $logo_grad;
    border-radius: 15px;
    color: white;
    font-size: 23px;
    font-weight: 800;
}
QLabel#logoName {
    color: $text;
    font-size: 19px;
    font-weight: 800;
    letter-spacing: 2px;
}
QLabel#logoSub {
    color: $muted;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 4px;
}
QLabel#sectionLabel {
    color: $dim;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 1.5px;
    padding: 0 8px;
}
QPushButton#nav {
    text-align: left;
    padding: 11px 14px;
    border-radius: 12px;
    color: $nav;
    background: transparent;
    border: 1px solid transparent;
    font-size: 13px;
}
QPushButton#nav:hover {
    background: $accent_soft_low;
    color: $text;
}
QPushButton#nav:checked {
    background: $accent_soft;
    color: $text;
    border: 1px solid $accent_border;
}
QFrame#sideFooter {
    background: rgba(255, 255, 255, 10);
    border: 1px solid $border;
    border-radius: 14px;
}
QLabel#footerTitle {
    color: $text;
    font-size: 12px;
    font-weight: 700;
}
QLabel#footerText {
    color: $muted;
    font-size: 10px;
}
QLabel#versionLabel {
    color: $dim;
    font-size: 9px;
}
QLabel#mainTitle {
    color: $text;
    font-size: 25px;
    font-weight: 700;
}
QLabel#mainSubtitle {
    color: $muted;
    font-size: 12px;
}
QLabel#pageTitle {
    color: $text;
    font-size: 23px;
    font-weight: 700;
}
QLabel#pageSubtitle {
    color: $muted;
    font-size: 12px;
}
QLabel#statusPill {
    color: $success;
    background: rgba(74, 222, 128, 20);
    border: 1px solid rgba(74, 222, 128, 55);
    border-radius: 13px;
    padding: 6px 12px;
    font-size: 10px;
    font-weight: 600;
}
QLineEdit#search {
    background: $input;
    border: 1px solid $border;
    border-radius: 14px;
    padding: 11px 16px;
    color: $text;
    font-size: 13px;
    selection-background-color: $accent;
}
QLineEdit#search:focus {
    border: 1px solid $accent;
    background: $input_focus;
}
QLineEdit#search:disabled {
    color: $dim;
}
QPushButton#primary {
    background: $primary_grad;
    color: white;
    border: none;
    border-radius: 15px;
    font-size: 13px;
    font-weight: 700;
}
QPushButton#primary:hover {
    background: $primary_grad_hover;
}
QPushButton#primary:pressed {
    background: $accent_pressed;
}
QPushButton#primary:disabled {
    background: $button_dark;
    color: $dim;
}
QPushButton#chip {
    padding: 7px 14px;
    border-radius: 15px;
    background: rgba(255, 255, 255, 12);
    color: $nav;
    border: 1px solid $border;
    font-size: 11px;
}
QPushButton#chip:hover {
    background: $accent_soft_low;
    color: $text;
}
QPushButton#chip:checked {
    background: $accent_soft_mid;
    color: $text;
    border: 1px solid $accent_border_strong;
}
QPushButton#ghost {
    background: rgba(255, 255, 255, 12);
    color: $nav;
    border: 1px solid $border;
    border-radius: 10px;
    padding: 7px 12px;
    font-size: 11px;
}
QPushButton#ghost:hover {
    background: $accent_soft;
    color: $text;
}
QPushButton#link {
    background: transparent;
    border: none;
    color: $muted;
    font-size: 10px;
}
QPushButton#link:hover {
    color: $accent;
}
QLabel#filterLabel {
    color: $muted;
    font-size: 10px;
    padding-left: 4px;
}
QLabel#cardTitle {
    color: $text;
    font-size: 14px;
    font-weight: 700;
}
QLabel#mutedLabel {
    color: $muted;
    font-size: 10px;
}
QLabel#progressLabel {
    color: $muted;
    font-size: 10px;
}
QSpinBox, QDoubleSpinBox {
    background: $input;
    border: 1px solid $border;
    border-radius: 9px;
    padding: 6px 10px;
    color: $text;
    font-size: 11px;
    min-height: 18px;
}
QSpinBox:hover, QDoubleSpinBox:hover {
    border: 1px solid $accent_border;
}
QProgressBar {
    background: $input;
    border: none;
    border-radius: 4px;
}
QProgressBar::chunk {
    border-radius: 4px;
    background: $primary_grad;
}
QTableWidget {
    background: transparent;
    border: none;
    color: $text_soft;
    gridline-color: transparent;
    selection-background-color: $accent_soft_mid;
    alternate-background-color: rgba(255, 255, 255, 6);
    font-size: 12px;
}
QTableWidget::item {
    padding: 8px 6px;
    border-bottom: 1px solid rgba(255, 255, 255, 8);
}
QHeaderView {
    background: transparent;
    border: none;
}
QHeaderView::section {
    background: $header_bg;
    color: $dim;
    border: none;
    border-bottom: 1px solid $border;
    padding: 7px 8px;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 1px;
}
QPlainTextEdit#log {
    background: $log_bg;
    border: 1px solid $border;
    border-radius: 10px;
    color: $log_text;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 10px;
    padding: 6px;
}
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: $scroll;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background: $scroll_hover;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QDialog {
    background: $dialog_bg;
}
QLabel#dialogTitle {
    color: $text;
    font-size: 18px;
    font-weight: 700;
}
QDialogButtonBox QPushButton {
    background: $button_dark;
    color: $text;
    border: 1px solid $border;
    border-radius: 9px;
    padding: 7px 18px;
    font-size: 12px;
}
QDialogButtonBox QPushButton:hover {
    background: $button_dark_hover;
}
QMessageBox {
    background: $dialog_bg;
}
QFrame#tabs {
    background: rgba(255, 255, 255, 10);
    border: 1px solid $border;
    border-radius: 13px;
}
QPushButton#tab {
    background: transparent;
    color: $muted;
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 7px 18px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#tab:hover {
    color: $text;
    background: $accent_soft_low;
}
QPushButton#tab:checked {
    color: $text;
    background: $accent_soft;
    border: 1px solid $accent_border;
}
QFrame#themeCard {
    background: $panel;
    border: 1px solid $border;
    border-radius: 20px;
}
QFrame#themeCard:hover {
    background: rgba(255, 255, 255, 16);
    border: 1px solid $accent_border;
}
QFrame#themeCardActive {
    background: $accent_soft_low;
    border: 1px solid $accent_border_strong;
    border-radius: 20px;
}
QLabel#themeName {
    color: $text;
    font-size: 15px;
    font-weight: 700;
}
QLabel#themeTagline {
    color: $muted;
    font-size: 11px;
}
QLabel#themeBadge {
    color: $accent2;
    background: $accent_soft;
    border: 1px solid $accent_border;
    border-radius: 9px;
    padding: 3px 8px;
    font-size: 8px;
    font-weight: 700;
}
QLabel#optionTitle {
    color: $text;
    font-size: 14px;
    font-weight: 700;
}
QLabel#optionSubtitle {
    color: $muted;
    font-size: 11px;
}
QCheckBox {
    color: $nav;
    font-size: 12px;
    spacing: 10px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 5px;
    background: $input;
    border: 1px solid $border;
}
QCheckBox::indicator:hover {
    border: 1px solid $accent_border_strong;
}
QCheckBox::indicator:checked {
    background: $accent;
    border: 1px solid $accent;
}
QLabel#radioName {
    color: $text;
    font-size: 24px;
    font-weight: 700;
}
QLabel#radioMeta {
    color: $muted;
    font-size: 12px;
}
QLabel#radioStatus {
    color: $accent2;
    font-size: 10px;
}
QLabel#radioLive {
    color: $success;
    background: rgba(74, 222, 128, 20);
    border: 1px solid rgba(74, 222, 128, 55);
    border-radius: 10px;
    padding: 3px 9px;
    font-size: 9px;
    font-weight: 700;
}
QLabel#volumeValue {
    color: $text;
    font-size: 20px;
    font-weight: 700;
}
QLabel#volumeHint {
    color: $dim;
    font-size: 9px;
}
""")


def build_style(theme: dict) -> str:
    return STYLE_TEMPLATE.substitute(theme)



def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
