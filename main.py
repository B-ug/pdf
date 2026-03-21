import sys
import os
from pathlib import Path
from io import BytesIO

import fitz
from PIL import Image
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QSpinBox, QSlider, QFileDialog,
    QProgressBar, QMessageBox, QGroupBox, QFormLayout
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont


class CompressWorker(QThread):
    """后台线程处理PDF压缩"""
    progress = pyqtSignal(int, int)  # 当前页, 总页数
    finished = pyqtSignal(str)  # 完成消息
    error = pyqtSignal(str)  # 错误消息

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
        """压缩PDF文件 - 只压缩图片，保留文字和其他内容"""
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
                    new_size = (max(1, int(original_width * scale)), max(1, int(original_height * scale)))
                    image = image.resize(new_size, Image.Resampling.LANCZOS)

                if image.mode in ("RGBA", "P"):
                    image = image.convert("RGB")

                img_buffer = BytesIO()
                image.save(img_buffer, format="JPEG", quality=self.quality, dpi=(self.dpi, self.dpi))
                img_buffer.seek(0)
                compressed_bytes = img_buffer.read()

                if len(compressed_bytes) < len(image_bytes):
                    page.replace_image(xref, stream=compressed_bytes)

        doc.ez_save(self.output_pdf)
        doc.close()

        # 计算压缩后文件大小
        original_size = os.path.getsize(self.input_pdf)
        compressed_size = os.path.getsize(self.output_pdf)
        ratio = (1 - compressed_size / original_size) * 100
        
        self.finished.emit(
            f"压缩完成！\n"
            f"原文件大小: {original_size / 1024 / 1024:.2f} MB\n"
            f"压缩后大小: {compressed_size / 1024 / 1024:.2f} MB\n"
            f"压缩率: {ratio:.1f}%"
        )


class PDFCompressorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF 压缩工具")
        self.setMinimumSize(500, 350)
        self.init_ui()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        # 文件选择区域
        file_group = QGroupBox("文件设置")
        file_layout = QFormLayout()
        file_layout.setSpacing(10)

        # 源文件选择
        source_layout = QHBoxLayout()
        self.source_edit = QLineEdit()
        self.source_edit.setPlaceholderText("选择要压缩的PDF文件...")
        self.source_edit.textChanged.connect(self.on_source_changed)
        source_btn = QPushButton("浏览...")
        source_btn.setFixedWidth(80)
        source_btn.clicked.connect(self.select_source_file)
        source_layout.addWidget(self.source_edit)
        source_layout.addWidget(source_btn)
        file_layout.addRow("源文件:", source_layout)

        # 输出目录选择
        output_layout = QHBoxLayout()
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("默认为源文件所在目录")
        output_btn = QPushButton("浏览...")
        output_btn.setFixedWidth(80)
        output_btn.clicked.connect(self.select_output_dir)
        output_layout.addWidget(self.output_edit)
        output_layout.addWidget(output_btn)
        file_layout.addRow("输出目录:", output_layout)

        file_group.setLayout(file_layout)
        layout.addWidget(file_group)

        # 压缩参数区域
        params_group = QGroupBox("压缩参数")
        params_layout = QFormLayout()
        params_layout.setSpacing(10)

        # DPI设置
        dpi_layout = QHBoxLayout()
        self.dpi_slider = QSlider(Qt.Orientation.Horizontal)
        self.dpi_slider.setRange(50, 300)
        self.dpi_slider.setValue(140)
        self.dpi_slider.valueChanged.connect(self.on_dpi_slider_changed)
        self.dpi_spin = QSpinBox()
        self.dpi_spin.setRange(50, 300)
        self.dpi_spin.setValue(140)
        self.dpi_spin.setFixedWidth(70)
        self.dpi_spin.valueChanged.connect(self.on_dpi_spin_changed)
        dpi_layout.addWidget(self.dpi_slider)
        dpi_layout.addWidget(self.dpi_spin)
        params_layout.addRow("DPI (分辨率):", dpi_layout)

        # 质量设置
        quality_layout = QHBoxLayout()
        self.quality_slider = QSlider(Qt.Orientation.Horizontal)
        self.quality_slider.setRange(10, 100)
        self.quality_slider.setValue(80)
        self.quality_slider.valueChanged.connect(self.on_quality_slider_changed)
        self.quality_spin = QSpinBox()
        self.quality_spin.setRange(10, 100)
        self.quality_spin.setValue(80)
        self.quality_spin.setFixedWidth(70)
        self.quality_spin.valueChanged.connect(self.on_quality_spin_changed)
        quality_layout.addWidget(self.quality_slider)
        quality_layout.addWidget(self.quality_spin)
        params_layout.addRow("质量 (1-100):", quality_layout)

        params_group.setLayout(params_layout)
        layout.addWidget(params_group)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        # 状态标签
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)

        # 开始按钮
        self.start_btn = QPushButton("开始压缩")
        self.start_btn.setFixedHeight(40)
        self.start_btn.setFont(QFont("Microsoft YaHei", 11))
        self.start_btn.clicked.connect(self.start_compression)
        layout.addWidget(self.start_btn)

        layout.addStretch()

    def select_source_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择PDF文件", "", "PDF文件 (*.pdf)"
        )
        if file_path:
            self.source_edit.setText(file_path)

    def on_source_changed(self, text):
        """源文件改变时自动设置输出目录"""
        if text and os.path.exists(text):
            dir_path = os.path.dirname(text)
            if not self.output_edit.text():
                self.output_edit.setText(dir_path)

    def select_output_dir(self):
        dir_path = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if dir_path:
            self.output_edit.setText(dir_path)

    def on_dpi_slider_changed(self, value):
        self.dpi_spin.blockSignals(True)
        self.dpi_spin.setValue(value)
        self.dpi_spin.blockSignals(False)

    def on_dpi_spin_changed(self, value):
        self.dpi_slider.blockSignals(True)
        self.dpi_slider.setValue(value)
        self.dpi_slider.blockSignals(False)

    def on_quality_slider_changed(self, value):
        self.quality_spin.blockSignals(True)
        self.quality_spin.setValue(value)
        self.quality_spin.blockSignals(False)

    def on_quality_spin_changed(self, value):
        self.quality_slider.blockSignals(True)
        self.quality_slider.setValue(value)
        self.quality_slider.blockSignals(False)

    def start_compression(self):
        input_path = self.source_edit.text().strip()
        output_dir = self.output_edit.text().strip()

        # 验证输入
        if not input_path:
            QMessageBox.warning(self, "警告", "请选择要压缩的PDF文件！")
            return

        if not os.path.exists(input_path):
            QMessageBox.warning(self, "警告", "源文件不存在！")
            return

        # 设置输出路径
        if not output_dir:
            output_dir = os.path.dirname(input_path)

        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        # 生成输出文件名
        filename = Path(input_path).stem
        output_path = os.path.join(output_dir, f"{filename}_compressed.pdf")

        # 获取参数
        dpi = self.dpi_spin.value()
        quality = self.quality_spin.value()

        # 开始压缩
        self.start_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("正在压缩...")

        self.worker = CompressWorker(input_path, output_path, dpi, quality)
        self.worker.progress.connect(self.on_progress)
        self.worker.finished.connect(self.on_finished)
        self.worker.error.connect(self.on_error)
        self.worker.start()

    def on_progress(self, current, total):
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)
        self.status_label.setText(f"正在处理第 {current}/{total} 页...")

    def on_finished(self, message):
        self.start_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_label.setText("压缩完成！")
        QMessageBox.information(self, "完成", message)

    def on_error(self, message):
        self.start_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_label.setText("压缩失败")
        QMessageBox.critical(self, "错误", f"压缩过程中发生错误:\n{message}")


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = PDFCompressorWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
