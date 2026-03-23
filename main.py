import os
import sys
from io import BytesIO
from pathlib import Path

import fitz
from PIL import Image
from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QIcon,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

def resource_path(relative_path: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    return base / relative_path


ACCENT = "#4f6df5"
ACCENT_HOVER = "#3a56d4"
ACCENT_PRESSED = "#2d44b8"
BG = "#f5f7fb"
CARD_BG = "#ffffff"
TEXT_PRIMARY = "#1a1d26"
TEXT_SECONDARY = "#6b7280"
BORDER = "#e2e6ef"
SUCCESS = "#10b981"
DANGER = "#ef4444"

STYLESHEET = f"""
QMainWindow {{
    background-color: {BG};
}}
QWidget#bottomBar {{
    background-color: {BG};
}}
QLabel {{
    color: {TEXT_PRIMARY};
    font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
}}
QLabel#titleLabel {{
    font-size: 22px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}
QLabel#subtitleLabel {{
    font-size: 13px;
    color: {TEXT_SECONDARY};
    margin-bottom: 4px;
}}
QLabel#sectionLabel {{
    font-size: 13px;
    font-weight: 600;
    color: {TEXT_SECONDARY};
    text-transform: uppercase;
    letter-spacing: 1px;
}}
QLabel#fileInfoLabel {{
    font-size: 12px;
    color: {TEXT_SECONDARY};
    padding: 2px 0;
}}
QLabel#statusLabel {{
    font-size: 13px;
    font-weight: 500;
    color: {TEXT_SECONDARY};
}}

/* Cards */
QFrame#card {{
    background-color: {CARD_BG};
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 0px;
}}

/* Drop Zone */
QFrame#dropZone {{
    background-color: {CARD_BG};
    border: 2px dashed #c5cde0;
    border-radius: 12px;
}}
QFrame#dropZone:hover {{
    border-color: {ACCENT};
    background-color: #f0f3ff;
}}
QFrame#dropZoneActive {{
    background-color: {CARD_BG};
    border: 2px solid {ACCENT};
    border-radius: 12px;
}}

/* Line Edits */
QLineEdit {{
    font-size: 13px;
    font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
    padding: 8px 12px;
    border: 1px solid {BORDER};
    border-radius: 8px;
    background-color: {CARD_BG};
    color: {TEXT_PRIMARY};
    selection-background-color: {ACCENT};
}}
QLineEdit:focus {{
    border-color: {ACCENT};
    outline: none;
}}

/* Buttons */
QPushButton {{
    font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
    font-size: 13px;
    border-radius: 8px;
    padding: 8px 16px;
    border: 1px solid {BORDER};
    background-color: {CARD_BG};
    color: {TEXT_PRIMARY};
}}
QPushButton:hover {{
    background-color: #f0f2f8;
    border-color: #c5cde0;
}}
QPushButton:pressed {{
    background-color: #e4e8f0;
}}
QPushButton#primaryBtn {{
    background-color: {ACCENT};
    color: white;
    border: none;
    font-size: 15px;
    font-weight: 600;
    padding: 12px 24px;
    border-radius: 10px;
}}
QPushButton#primaryBtn:hover {{
    background-color: {ACCENT_HOVER};
}}
QPushButton#primaryBtn:pressed {{
    background-color: {ACCENT_PRESSED};
}}
QPushButton#primaryBtn:disabled {{
    background-color: #a8b5d6;
}}
QPushButton#presetBtn {{
    font-size: 12px;
    padding: 6px 14px;
    border-radius: 6px;
    border: 1px solid {BORDER};
    background-color: {CARD_BG};
    color: {TEXT_SECONDARY};
}}
QPushButton#presetBtn:hover {{
    border-color: {ACCENT};
    color: {ACCENT};
    background-color: #f0f3ff;
}}
QPushButton#presetBtn:checked {{
    border-color: {ACCENT};
    color: white;
    background-color: {ACCENT};
}}

/* Sliders */
QSlider::groove:horizontal {{
    height: 6px;
    background: #e2e6ef;
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: {ACCENT};
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
    border: 2px solid white;
}}
QSlider::handle:horizontal:hover {{
    background: {ACCENT_HOVER};
    width: 18px;
    height: 18px;
    margin: -6px 0;
    border-radius: 9px;
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 3px;
}}

/* SpinBox */
QSpinBox {{
    font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
    font-size: 13px;
    padding: 6px 8px;
    border: 1px solid {BORDER};
    border-radius: 8px;
    background-color: {CARD_BG};
    color: {TEXT_PRIMARY};
}}
QSpinBox:focus {{
    border-color: {ACCENT};
}}
QSpinBox::up-button, QSpinBox::down-button {{
    width: 20px;
    border: none;
    background: transparent;
}}

/* Progress Bar */
QProgressBar {{
    height: 8px;
    border: none;
    border-radius: 4px;
    background-color: #e2e6ef;
    text-align: center;
}}
QProgressBar::chunk {{
    border-radius: 4px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 {ACCENT}, stop:1 #818cf8);
}}
"""


def format_size(size_bytes):
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / 1024 / 1024:.2f} MB"


class CompressWorker(QThread):
    progress = pyqtSignal(int, int)
    finished = pyqtSignal(str, float, float)
    error = pyqtSignal(str)

    def __init__(self, input_pdf, output_pdf, dpi, quality):
        super().__init__()
        self.input_pdf = input_pdf
        self.output_pdf = output_pdf
        self.dpi = dpi
        self.quality = quality

    def run(self):
        try:
            self.compress_pdf()
        except Exception as e:
            self.error.emit(str(e))

    def compress_pdf(self):
        doc = fitz.open(self.input_pdf)
        total_pages = len(doc)
        processed_xrefs = set()

        for page_num in range(total_pages):
            self.progress.emit(page_num + 1, total_pages)

            page = doc.load_page(page_num)
            image_list = page.get_images(full=True)

            for img in image_list:
                xref = img[0]
                if xref in processed_xrefs:
                    continue
                processed_xrefs.add(xref)

                try:
                    base_image = doc.extract_image(xref)
                except Exception:
                    continue
                image_bytes = base_image["image"]

                image = Image.open(BytesIO(image_bytes))
                original_width, original_height = image.size

                scale = self.dpi / 300
                if scale < 1:
                    new_size = (
                        max(1, int(original_width * scale)),
                        max(1, int(original_height * scale)),
                    )
                    image = image.resize(new_size, Image.Resampling.LANCZOS)

                if image.mode in ("RGBA", "P"):
                    image = image.convert("RGB")

                img_buffer = BytesIO()
                image.save(
                    img_buffer,
                    format="JPEG",
                    quality=self.quality,
                    dpi=(self.dpi, self.dpi),
                )
                img_buffer.seek(0)
                compressed_bytes = img_buffer.read()

                if len(compressed_bytes) < len(image_bytes):
                    page.replace_image(xref, stream=compressed_bytes)

        doc.save(
            self.output_pdf,
            garbage=4,
            deflate=True,
            clean=True,
        )
        doc.close()

        original_size = os.path.getsize(self.input_pdf)
        compressed_size = os.path.getsize(self.output_pdf)
        self.finished.emit(self.output_pdf, original_size, compressed_size)


class DropZone(QFrame):
    file_dropped = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setObjectName("dropZone")
        self.setMinimumHeight(100)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(6)

        icon_label = QLabel("📄")
        icon_label.setStyleSheet(
            "font-size: 32px; background: transparent; border: none;"
        )
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon_label)

        hint = QLabel("拖放 PDF 文件到此处，或点击选择")
        hint.setStyleSheet(
            f"font-size: 13px; color: {TEXT_SECONDARY}; background: transparent; border: none;"
        )
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(".pdf"):
                    event.acceptProposedAction()
                    self.setObjectName("dropZoneActive")
                    self.style().unpolish(self)
                    self.style().polish(self)
                    return
        event.ignore()

    def dragLeaveEvent(self, event):
        self.setObjectName("dropZone")
        self.style().unpolish(self)
        self.style().polish(self)

    def dropEvent(self, event: QDropEvent):
        self.setObjectName("dropZone")
        self.style().unpolish(self)
        self.style().polish(self)
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith(".pdf"):
                self.file_dropped.emit(path)
                return

    def mousePressEvent(self, event):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择 PDF 文件", "", "PDF 文件 (*.pdf)"
        )
        if file_path:
            self.file_dropped.emit(file_path)


def make_card():
    frame = QFrame()
    frame.setObjectName("card")
    return frame


def add_shadow(widget, blur=20, offset_y=4, opacity=30):
    shadow = QGraphicsDropShadowEffect()
    shadow.setBlurRadius(blur)
    shadow.setOffset(0, offset_y)
    shadow.setColor(QColor(0, 0, 0, opacity))
    widget.setGraphicsEffect(shadow)


class PDFCompressorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF 压缩工具")
        icon_path = resource_path("assets/压缩文件.ico")
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.setMinimumSize(520, 560)
        self.resize(540, 620)
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        root = QVBoxLayout(scroll_content)
        root.setSpacing(14)
        root.setContentsMargins(28, 24, 28, 12)

        # ── 标题 ──

        subtitle = QLabel("压缩 PDF 中的图片以减小文件体积，文字内容保持不变")
        subtitle.setObjectName("subtitleLabel")
        root.addWidget(subtitle)

        # ── 拖放区域 ──
        self.drop_zone = DropZone()
        self.drop_zone.file_dropped.connect(self.on_file_selected)
        add_shadow(self.drop_zone, blur=16, offset_y=2, opacity=20)
        root.addWidget(self.drop_zone)

        # ── 文件信息 ──
        self.file_info_label = QLabel("")
        self.file_info_label.setObjectName("fileInfoLabel")
        self.file_info_label.setVisible(False)
        root.addWidget(self.file_info_label)

        # ── 输出目录 ──
        output_card = make_card()
        output_inner = QVBoxLayout(output_card)
        output_inner.setContentsMargins(16, 12, 16, 12)
        output_inner.setSpacing(6)

        output_title = QLabel("输出目录")
        output_title.setObjectName("sectionLabel")
        output_inner.addWidget(output_title)

        output_row = QHBoxLayout()
        output_row.setSpacing(8)
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("默认保存到源文件所在目录")
        output_btn = QPushButton("浏览")
        output_btn.setFixedWidth(72)
        output_btn.clicked.connect(self.select_output_dir)
        output_row.addWidget(self.output_edit)
        output_row.addWidget(output_btn)
        output_inner.addLayout(output_row)

        add_shadow(output_card, blur=12, offset_y=2, opacity=15)
        root.addWidget(output_card)

        # ── 压缩参数 ──
        params_card = make_card()
        params_inner = QVBoxLayout(params_card)
        params_inner.setContentsMargins(16, 12, 16, 12)
        params_inner.setSpacing(10)

        params_title = QLabel("压缩参数")
        params_title.setObjectName("sectionLabel")
        params_inner.addWidget(params_title)

        # 预设按钮
        preset_row = QHBoxLayout()
        preset_row.setSpacing(8)
        self.presets = []
        for name, dpi, quality in [
            ("高质量", 200, 90),
            ("均衡", 140, 75),
            ("最小体积", 80, 50),
        ]:
            btn = QPushButton(name)
            btn.setObjectName("presetBtn")
            btn.setCheckable(True)
            btn.clicked.connect(
                lambda checked, d=dpi, q=quality, b=btn: self.apply_preset(d, q, b)
            )
            preset_row.addWidget(btn)
            self.presets.append(btn)
        preset_row.addStretch()
        params_inner.addLayout(preset_row)

        # DPI
        dpi_row = QVBoxLayout()
        dpi_row.setSpacing(2)
        dpi_header = QHBoxLayout()
        dpi_label = QLabel("DPI（分辨率）")
        dpi_label.setStyleSheet(
            f"font-size: 13px; color: {TEXT_PRIMARY}; font-weight: 500;"
        )
        self.dpi_value_label = QLabel("140")
        self.dpi_value_label.setStyleSheet(
            f"font-size: 13px; color: {ACCENT}; font-weight: 600;"
        )
        dpi_header.addWidget(dpi_label)
        dpi_header.addStretch()
        dpi_header.addWidget(self.dpi_value_label)
        dpi_row.addLayout(dpi_header)

        self.dpi_slider = QSlider(Qt.Orientation.Horizontal)
        self.dpi_slider.setRange(50, 300)
        self.dpi_slider.setValue(140)
        self.dpi_slider.valueChanged.connect(self.on_dpi_changed)
        dpi_row.addWidget(self.dpi_slider)

        range_hint = QHBoxLayout()
        lo = QLabel("50")
        lo.setStyleSheet(f"font-size: 11px; color: {TEXT_SECONDARY};")
        hi = QLabel("300")
        hi.setStyleSheet(f"font-size: 11px; color: {TEXT_SECONDARY};")
        range_hint.addWidget(lo)
        range_hint.addStretch()
        range_hint.addWidget(hi)
        dpi_row.addLayout(range_hint)
        params_inner.addLayout(dpi_row)

        # Quality
        quality_row = QVBoxLayout()
        quality_row.setSpacing(2)
        quality_header = QHBoxLayout()
        quality_label = QLabel("图片质量")
        quality_label.setStyleSheet(
            f"font-size: 13px; color: {TEXT_PRIMARY}; font-weight: 500;"
        )
        self.quality_value_label = QLabel("80")
        self.quality_value_label.setStyleSheet(
            f"font-size: 13px; color: {ACCENT}; font-weight: 600;"
        )
        quality_header.addWidget(quality_label)
        quality_header.addStretch()
        quality_header.addWidget(self.quality_value_label)
        quality_row.addLayout(quality_header)

        self.quality_slider = QSlider(Qt.Orientation.Horizontal)
        self.quality_slider.setRange(10, 100)
        self.quality_slider.setValue(80)
        self.quality_slider.valueChanged.connect(self.on_quality_changed)
        quality_row.addWidget(self.quality_slider)

        q_range_hint = QHBoxLayout()
        q_lo = QLabel("10")
        q_lo.setStyleSheet(f"font-size: 11px; color: {TEXT_SECONDARY};")
        q_hi = QLabel("100")
        q_hi.setStyleSheet(f"font-size: 11px; color: {TEXT_SECONDARY};")
        q_range_hint.addWidget(q_lo)
        q_range_hint.addStretch()
        q_range_hint.addWidget(q_hi)
        quality_row.addLayout(q_range_hint)
        params_inner.addLayout(quality_row)

        add_shadow(params_card, blur=12, offset_y=2, opacity=15)
        root.addWidget(params_card)

        # ── 结果卡片（隐藏，完成后显示） ──
        self.result_card = make_card()
        self.result_card.setVisible(False)
        result_inner = QVBoxLayout(self.result_card)
        result_inner.setContentsMargins(16, 12, 16, 12)
        result_inner.setSpacing(6)

        self.result_title = QLabel("")
        self.result_title.setStyleSheet(
            f"font-size: 14px; font-weight: 600; color: {SUCCESS};"
        )
        result_inner.addWidget(self.result_title)

        self.result_detail = QLabel("")
        self.result_detail.setObjectName("fileInfoLabel")
        self.result_detail.setWordWrap(True)
        result_inner.addWidget(self.result_detail)

        self.open_folder_btn = QPushButton("打开所在文件夹")
        self.open_folder_btn.setFixedWidth(140)
        self.open_folder_btn.clicked.connect(self.open_output_folder)
        result_inner.addWidget(self.open_folder_btn)

        add_shadow(self.result_card, blur=12, offset_y=2, opacity=15)
        root.addWidget(self.result_card)

        root.addStretch()

        scroll.setWidget(scroll_content)
        self.scroll_area = scroll
        outer.addWidget(scroll, 1)

        # ── 底部固定区域（进度 + 按钮），不参与滚动 ──
        bottom = QWidget()
        bottom.setObjectName("bottomBar")
        bottom_layout = QVBoxLayout(bottom)
        bottom_layout.setContentsMargins(28, 8, 28, 16)
        bottom_layout.setSpacing(8)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        bottom_layout.addWidget(self.progress_bar)

        self.status_label = QLabel("")
        self.status_label.setObjectName("statusLabel")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setFixedHeight(20)
        bottom_layout.addWidget(self.status_label)

        self.start_btn = QPushButton("开始压缩")
        self.start_btn.setObjectName("primaryBtn")
        self.start_btn.setFixedHeight(46)
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.clicked.connect(self.start_compression)
        bottom_layout.addWidget(self.start_btn)

        outer.addWidget(bottom)

        self.source_path = ""
        self.last_output_path = ""

    # ── Slots ──

    def on_file_selected(self, path):
        self.source_path = path
        size = os.path.getsize(path)
        name = Path(path).name
        self.file_info_label.setText(f"已选择: {name}  ({format_size(size)})")
        self.file_info_label.setVisible(True)
        self.result_card.setVisible(False)

        if not self.output_edit.text():
            self.output_edit.setText(str(Path(path).parent))

    def select_output_dir(self):
        dir_path = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if dir_path:
            self.output_edit.setText(dir_path)

    def on_dpi_changed(self, value):
        self.dpi_value_label.setText(str(value))
        self.uncheck_presets()

    def on_quality_changed(self, value):
        self.quality_value_label.setText(str(value))
        self.uncheck_presets()

    def apply_preset(self, dpi, quality, btn):
        for b in self.presets:
            b.setChecked(b is btn)
        self.dpi_slider.setValue(dpi)
        self.quality_slider.setValue(quality)

    def uncheck_presets(self):
        for b in self.presets:
            if b.isChecked():
                cur_dpi = self.dpi_slider.value()
                cur_q = self.quality_slider.value()
                for name, d, q in [
                    ("高质量", 200, 90),
                    ("均衡", 140, 75),
                    ("最小体积", 80, 50),
                ]:
                    if b.text() == name and (d != cur_dpi or q != cur_q):
                        b.setChecked(False)

    def start_compression(self):
        if not self.source_path:
            QMessageBox.warning(self, "提示", "请先选择要压缩的 PDF 文件")
            return

        if not os.path.exists(self.source_path):
            QMessageBox.warning(self, "提示", "源文件不存在，请重新选择")
            return

        output_dir = self.output_edit.text().strip()
        if not output_dir:
            output_dir = str(Path(self.source_path).parent)

        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        filename = Path(self.source_path).stem
        output_path = os.path.join(output_dir, f"{filename}_compressed.pdf")

        dpi = self.dpi_slider.value()
        quality = self.quality_slider.value()

        self.start_btn.setEnabled(False)
        self.start_btn.setText("压缩中…")
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.result_card.setVisible(False)
        self.status_label.setText("正在压缩，请稍候…")

        self.worker = CompressWorker(self.source_path, output_path, dpi, quality)
        self.worker.progress.connect(self.on_progress)
        self.worker.finished.connect(self.on_finished)
        self.worker.error.connect(self.on_error)
        self.worker.start()

    def on_progress(self, current, total):
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)
        self.status_label.setText(f"正在处理  {current} / {total}  页")

    def on_finished(self, output_path, original_size, compressed_size):
        self.last_output_path = output_path
        self.start_btn.setEnabled(True)
        self.start_btn.setText("开始压缩")
        self.progress_bar.setVisible(False)
        self.status_label.setText("")

        ratio = (1 - compressed_size / original_size) * 100 if original_size else 0

        if compressed_size < original_size:
            self.result_title.setText(f"压缩完成  —  体积减少 {ratio:.1f}%")
            self.result_title.setStyleSheet(
                f"font-size: 14px; font-weight: 600; color: {SUCCESS};"
            )
        else:
            self.result_title.setText("压缩完成  —  文件已是最优，无法进一步缩小")
            self.result_title.setStyleSheet(
                f"font-size: 14px; font-weight: 600; color: {TEXT_SECONDARY};"
            )
        self.result_detail.setText(
            f"{format_size(original_size)}  →  {format_size(compressed_size)}\n"
            f"保存至: {output_path}"
        )
        self.result_card.setVisible(True)

        QTimer.singleShot(
            50,
            lambda: self.scroll_area.verticalScrollBar().setValue(
                self.scroll_area.verticalScrollBar().maximum()
            ),
        )

    def on_error(self, message):
        self.start_btn.setEnabled(True)
        self.start_btn.setText("开始压缩")
        self.progress_bar.setVisible(False)
        self.status_label.setText("")
        QMessageBox.critical(self, "压缩失败", f"处理过程中发生错误:\n{message}")

    def open_output_folder(self):
        if self.last_output_path:
            folder = str(Path(self.last_output_path).parent)
            os.startfile(folder)


def main():
    app = QApplication(sys.argv)
    icon_path = resource_path("assets/压缩文件.ico")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)

    font = QFont("Microsoft YaHei", 10)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    app.setFont(font)

    window = PDFCompressorWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
