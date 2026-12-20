# -*- coding: gb18030 -*-
import sys
import os
import ctypes
from concurrent.futures import ThreadPoolExecutor, as_completed
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPushButton, QFileDialog, QLabel, 
                             QProgressBar, QListWidget, QMessageBox, QCheckBox, 
                             QDialog, QTextEdit, QSplitter, QAbstractItemView, QColorDialog)
from PySide6.QtCore import Qt, QThread, Signal, QSize
from PySide6.QtGui import QPixmap, QImage, QPainter, QColor, QFont, QIcon
from PIL import Image, ImageDraw, ImageFont

def resource_path(relative_path):
    """ 获取资源绝对路径，兼容 PyInstaller 单文件模式 """
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

# 设置任务栏图标
try:
    myappid = 'mycompany.oldphoto.notetool.v31' 
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
except:
    pass

SQUARE_STYLE = """
    QPushButton { border: 1px solid #999; border-radius: 0px; padding: 5px; background-color: #f0f0f0; color: #333; }
    QPushButton:hover { background-color: #e0e0e0; }
    QPushButton:checked { background-color: #d0d0d0; border: 2px solid #2E7D32; }
    QTextEdit, QListWidget { border: 1px solid #ccc; border-radius: 0px; background-color: #ffffff; color: #333; }
    QProgressBar { border: 1px solid #ccc; border-radius: 0px; background-color: #f0f0f0; text-align: center; color: #333; }
    QProgressBar::chunk { background-color: #2E7D32; }
"""

class DragListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        
    def paintEvent(self, event):
        super().paintEvent(event)
        if self.count() == 0:
            painter = QPainter(self.viewport())
            painter.setPen(QColor(150, 150, 150))
            font = QFont("微软雅黑", 14, QFont.Bold)
            painter.setFont(font)
            rect = self.viewport().rect()
            painter.drawText(rect, Qt.AlignCenter, "请将照片或文件夹拖拽到此处")

class ProcessorThread(QThread):
    progress = Signal(int)
    finished = Signal(str, str)

    def __init__(self, task_dict, use_white_bar, align="left", text_color=(50,50,50)):
        super().__init__()
        self.task_dict = task_dict
        self.use_white_bar = use_white_bar
        self.align = align
        self.text_color = text_color
        self.font_path = self.get_system_font()

    def get_system_font(self):
        local_font = resource_path("msyh.ttc")
        if os.path.exists(local_font): return local_font
        fonts = ["C:\\Windows\\Fonts\\msyh.ttc", "C:\\Windows\\Fonts\\simhei.ttf", "C:\\Windows\\Fonts\\simsun.ttc"]
        for f in fonts:
            if os.path.exists(f): return f
        return None

    def get_wrapped_text(self, text, font, max_width):
        lines = []
        if not text or text.strip() == "": return [" "]
        current_line = ""
        for char in text:
            test_line = current_line + char
            if font.getlength(test_line) <= max_width:
                current_line = test_line
            else:
                lines.append(current_line); current_line = char
        lines.append(current_line)
        return lines

    def process_image(self, file_path, remark, preview_mode=False):
        try:
            img = Image.open(file_path).convert("RGB")
            if preview_mode and (img.width > 2000 or img.height > 2000):
                img.thumbnail((1500, 1500))
            w, h = img.size
            side_margin = int(w * 0.05) 
            max_text_area_w = w - (side_margin * 2)
            base_size = int(max(w, h) * 0.025)
            font = ImageFont.truetype(self.font_path, base_size) if self.font_path else ImageFont.load_default()
            lines = self.get_wrapped_text(remark, font, max_text_area_w)
            line_spacing = int(base_size * 0.4)
            total_text_height = len(lines) * base_size + (len(lines) - 1) * line_spacing

            if self.use_white_bar:
                padding_v = int(h * 0.04) 
                bar_h = total_text_height + padding_v * 2
                canvas = Image.new("RGB", (w, h + bar_h), (245, 245, 245))
                canvas.paste(img, (0, 0))
                draw = ImageDraw.Draw(canvas)
                for i, line in enumerate(lines):
                    y_pos = h + padding_v + i * (base_size + line_spacing)
                    line_w = font.getlength(line)
                    if self.align == "center": x_pos = (w - line_w) // 2
                    elif self.align == "right": x_pos = w - side_margin - line_w
                    else: x_pos = side_margin
                    draw.text((x_pos, y_pos), line, fill=self.text_color, font=font)
            else:
                canvas = img.copy()
                draw = ImageDraw.Draw(canvas)
                padding_v = int(h * 0.04)
                for i, line in enumerate(reversed(lines)):
                    y_pos = h - padding_v - (i + 1) * base_size - i * line_spacing
                    line_w = font.getlength(line)
                    if self.align == "center": x_pos = (w - line_w) // 2
                    elif self.align == "right": x_pos = w - side_margin - line_w
                    else: x_pos = side_margin
                    draw.text((x_pos+2, y_pos+2), line, fill=(0,0,0,100), font=font)
                    draw.text((x_pos, y_pos), line, fill=self.text_color if self.text_color != (50,50,50) else (255, 120, 0), font=font)
            return canvas if preview_mode else (canvas, file_path)
        except: return None

    def run(self):
        last_dir = ""
        completed = 0
        with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as executor:
            futures = {executor.submit(self.process_image, path, text): path for path, text in self.task_dict.items()}
            for future in as_completed(futures):
                res = future.result()
                if res and not isinstance(res, Image.Image):
                    canvas, path = res
                    out_dir = os.path.join(os.path.dirname(path), "备注导出")
                    if not os.path.exists(out_dir): os.makedirs(out_dir)
                    canvas.save(os.path.join(out_dir, os.path.basename(path)), quality=95)
                    last_dir = out_dir
                completed += 1
                self.progress.emit(completed)
        self.finished.emit("批量导出任务已完成！", last_dir)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("老照片批量备注工具 时光笔记 (TimeNote)")
        self.setMinimumSize(1100, 750)
        self.setAcceptDrops(True)
        self.setStyleSheet(SQUARE_STYLE)
        
        # 加载 Logo
        self.logo_path = resource_path("logo.png")
        if os.path.exists(self.logo_path):
            self.setWindowIcon(QIcon(self.logo_path))

        self.selected_files = []
        self.remarks_dict = {}
        self.current_align = "left"
        self.current_color = QColor(50, 50, 50)
        self.setup_ui()

    def setup_ui(self):
        main_widget = QWidget(); layout = QHBoxLayout(main_widget)
        left_panel = QWidget(); left_panel.setFixedWidth(340); left_layout = QVBoxLayout(left_panel)
        self.list_widget = DragListWidget()
        self.list_widget.itemSelectionChanged.connect(self.on_selection_changed)
        
        self.txt_remark = QTextEdit()
        self.txt_remark.setFixedHeight(100)
        # 添加示例提示文字
        self.txt_remark.setPlaceholderText("例如：1998年我们在广州白云山……")
        self.txt_remark.textChanged.connect(self.sync_remark)
        
        ctrl_layout = QHBoxLayout()
        self.btn_left = QPushButton("左"); self.btn_left.setCheckable(True); self.btn_left.setChecked(True)
        self.btn_center = QPushButton("中"); self.btn_center.setCheckable(True)
        self.btn_right = QPushButton("右"); self.btn_right.setCheckable(True)
        self.btn_left.clicked.connect(lambda: self.set_align("left"))
        self.btn_center.clicked.connect(lambda: self.set_align("center"))
        self.btn_right.clicked.connect(lambda: self.set_align("right"))
        self.btn_color = QPushButton("文字颜色"); self.btn_color.clicked.connect(self.choose_color)
        ctrl_layout.addWidget(self.btn_left); ctrl_layout.addWidget(self.btn_center); ctrl_layout.addWidget(self.btn_right); ctrl_layout.addWidget(self.btn_color)

        self.btn_apply_all = QPushButton("同步当前文字到列表所有照片"); self.btn_apply_all.clicked.connect(self.apply_to_all)
        self.chk_white_bar = QCheckBox("使用底栏白边模式 (推荐)"); self.chk_white_bar.setChecked(True); self.chk_white_bar.stateChanged.connect(self.update_preview)

        btn_box = QHBoxLayout(); btn_sel = QPushButton("选择照片"); btn_sel.clicked.connect(self.select_files)
        btn_clear = QPushButton("清空"); btn_clear.clicked.connect(self.clear_all); btn_box.addWidget(btn_sel); btn_box.addWidget(btn_clear)

        self.progress_bar = QProgressBar()
        self.btn_start = QPushButton("处理照片"); self.btn_start.setFixedHeight(45); self.btn_start.setStyleSheet("background-color: #2E7D32; color: white; font-weight: bold;")
        self.btn_start.clicked.connect(self.start_process)
        self.btn_help = QPushButton("软件介绍与开发背景"); self.btn_help.clicked.connect(self.show_tutorial)

        left_layout.addWidget(self.list_widget); left_layout.addWidget(QLabel("请输入背景故事:")); left_layout.addWidget(self.txt_remark)
        left_layout.addLayout(ctrl_layout); left_layout.addWidget(self.btn_apply_all); left_layout.addWidget(self.chk_white_bar)
        left_layout.addLayout(btn_box); left_layout.addSpacing(10); left_layout.addWidget(self.progress_bar)
        left_layout.addWidget(self.btn_start); left_layout.addWidget(self.btn_help)
        
        self.preview_label = QLabel("预览区域"); self.preview_label.setAlignment(Qt.AlignCenter); self.preview_label.setStyleSheet("background: #dcdcdc; border: 1px solid #ccc;")
        splitter = QSplitter(Qt.Horizontal); splitter.addWidget(left_panel); splitter.addWidget(self.preview_label); splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter); self.setCentralWidget(main_widget)

    def show_tutorial(self):
        """完全自适应高度的教程页面，修复关闭Bug"""
        tutorial_dialog = QDialog(self)
        tutorial_dialog.setWindowTitle("软件介绍与开发背景")
        tutorial_dialog.setFixedWidth(750) 
        # 修复右上角 X 按钮无效的 Bug
        tutorial_dialog.setWindowFlags(Qt.Window | Qt.WindowTitleHint | Qt.WindowCloseButtonHint)
        tutorial_dialog.setStyleSheet("background-color: #ffffff; border-radius: 0px;")
        
        # 主布局
        main_v_layout = QVBoxLayout(tutorial_dialog)
        main_v_layout.setContentsMargins(0, 0, 0, 0)
        main_v_layout.setSpacing(0)

        # 使用 QLabel 代替 QTextEdit 实现自适应高度
        content_label = QLabel()
        content_label.setWordWrap(True) # 允许自动换行
        # 核心补丁：允许打开外部链接，开启点击跳转功能
        content_label.setOpenExternalLinks(True) 
        content_label.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
        content_label.setStyleSheet("background: white; padding: 30px; border: none; line-height: 150%;")

        content = """
<div style='font-family: "微软雅黑", "Microsoft YaHei", sans-serif; color: #333; line-height: 1.6; padding: 5px;'>
    <h2 style='color: #2E7D32; text-align: center; margin-top: 0;'>老照片批量备注工具 时光笔记 (TimeNote) - 软件介绍与开发背景 </h2>
    <hr style='border: none; border-top: 1px solid #eee; margin-bottom: 20px;'>

    <section>
        <p><b>一、 开发者信息</b><br>
        制作单位：01数字化与共享中心<br>
        开发者：阿冰<br>
        联系方式：imliubing123（微信，如有建议、bug、欢迎与我沟通）<br>
        开发语言：基于 Python 构建。</p>
    </section>

    <section>
        <p><b>二、 软件介绍</b><br>
        本软件是一款专为“抢救家庭记忆”设计的数字化工具，旨在解决老照片扫描后信息丢失的痛点。<br>
        <b>核心特性：</b><br>
        ● <b>正背双面整合：</b> 支持将纸质照片背后的手写文字、签章等关键信息，以数字化方式补充到电子版照片中。<br>
        ● <b>多维记忆标注：</b> 可手动添加拍摄年代、地点及当时发生的故事背景，让静态影像变身动态档案。<br>
        ● <b>抢救性数字化：</b> 专门针对高龄长辈进行口述历史留存，确保家族往事不因人物离去而湮灭。</p>
    </section>

    <section>
        <p><b>三、 授权与法律说明</b><br>
        ● <b>防骗提醒：</b>本软件由阿冰个人出于爱好开发，完全免费分享。<br>
        ● <b>软件属性：</b>自由软件 (Free Software)。支持个人及商业用户免费使用、自由分发。<br>
        ● <b>字体说明：</b>本软件不内置、不分发商业字体文件。运行过程中仅调用您本地 Windows 系统内置字体。</p>
    </section>

    <section>
        <p><b>四、 开发者心声</b><br>
        <b>● 背景介绍</b><br>
        阿冰是 90 后 IT 佬，也是一个社工 social worker（转行做了 4 年社工，也是物质到精神的历程，很开心）拍摄爱好者，10 多年来拍摄了几十万张照片，后兼职开了淘宝小店，做高质量照片印制，部分顾客也有为照片做后期处理的需求，很多软件不允许商用。</p>
        <p>于是我自己开发，这就是「照片时间戳」和「照片水印」等这些软件的由来。</p>

        <p style='margin-top: 20px;'><b>● 高质量兼职业务：</b></p>
        
        <div style='margin-bottom: 18px; padding: 12px 15px; background-color: #f0f4f0; border-radius: 4px; border-left: 3px solid #2E7D32;'>
            <p style='margin: 0;'><span style='background-color: #2E7D32; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.9em; margin-right: 8px;'>高质量印照片</span><br>
            <span style='display: block; margin-top: 5px;'>微喷打印，原装进口耗材，自费做了 SGS 无毒认证，色彩和分辨率都远超一般冲印技术。</span></p>
        </div>

        <div style='margin-bottom: 18px; padding: 12px 15px; background-color: #f0f4f0; border-radius: 4px; border-left: 3px solid #2E7D32;'>
            <p style='margin: 0;'><span style='background-color: #2E7D32; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.9em; margin-right: 8px;'>高质量扫描</span><br>
            <span style='display: block; margin-top: 5px;'>全系进口扫描设备、独立数字化工作室、硬核科普先行者（扫描行业中第一个做 DPI 科普的）。</span></p>
        </div>

        <p style='color: #2E7D32; font-style: italic; margin-left: 15px; margin-bottom: 25px;'>照片印了 20 万张，扫描了 10 多万张，口碑极佳。</p>
        <div style='border-top: 1px dashed #ccc; padding-top: 15px;'>
            <p><b>● 个人与社会责任：</b><br>
            关注环保 10 多年，现店里面的发货（打包）物料 80% 由全降解材料组成，尽可能降低环境负担。</p>
        </div>

        <p><b>● 非营利：</b><br>
        如果您觉得好用，欢迎关注我淘宝小店
        <a href='https://shop183295350.taobao.com/' style='color: #0000FF; text-decoration: underline; font-weight: bold;'>『小三洗照片』</a>
        给予支持（无需消费，点个关注即是最大的鼓励）。</p>
        
        <p style='text-align: center; margin-top: 30px; color: #888; font-size: 0.9em;'>后续，我应该还会陆续开发相关小软件共享出来，独乐乐不如众乐乐( ^ω^)</p>
    </section>
</div>"""
        content_label.setText(content)
        main_v_layout.addWidget(content_label)

        # 按钮区
        btn_container = QWidget()
        btn_layout = QVBoxLayout(btn_container)
        btn_layout.setContentsMargins(30, 0, 30, 30)
        
        close_btn = QPushButton("确 定")
        close_btn.setFixedHeight(45)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("background-color: #2E7D32; color: white; font-weight: bold; border: none;")
        close_btn.clicked.connect(tutorial_dialog.accept)
        btn_layout.addWidget(close_btn)
        
        main_v_layout.addWidget(btn_container)

        # 核心：根据内容自动调整对话框尺寸
        tutorial_dialog.adjustSize() 
        tutorial_dialog.exec()

    def set_align(self, align):
        self.current_align = align; self.btn_left.setChecked(align == "left")
        self.btn_center.setChecked(align == "center"); self.btn_right.setChecked(align == "right"); self.update_preview()

    def choose_color(self):
        color = QColorDialog.getColor(self.current_color, self, "选择文字颜色")
        if color.isValid(): self.current_color = color; self.update_preview()

    def on_selection_changed(self):
        items = self.list_widget.selectedItems()
        if not items: return
        path = self.selected_files[self.list_widget.row(items[0])]
        self.txt_remark.blockSignals(True); self.txt_remark.setPlainText(self.remarks_dict.get(path, "")); self.txt_remark.blockSignals(False); self.update_preview()

    def sync_remark(self):
        text = self.txt_remark.toPlainText()
        for item in self.list_widget.selectedItems(): self.remarks_dict[self.selected_files[self.list_widget.row(item)]] = text
        self.update_preview()

    def apply_to_all(self):
        text = self.txt_remark.toPlainText()
        if not self.selected_files: return
        for path in self.selected_files: self.remarks_dict[path] = text
        QMessageBox.information(self, "成功", f"已应用到全部 {len(self.selected_files)} 张照片。"); self.update_preview()

    def select_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "选择图片", "", "Images (*.jpg *.jpeg *.png)")
        if files:
            for f in files:
                f_norm = os.path.normpath(f)
                if f_norm not in self.selected_files:
                    self.selected_files.append(f_norm); self.list_widget.addItem(os.path.basename(f_norm))
                    if f_norm not in self.remarks_dict: self.remarks_dict[f_norm] = ""
            self.progress_bar.setMaximum(len(self.selected_files))

    def dropEvent(self, event):
        valid_files = []
        for url in event.mimeData().urls():
            path = os.path.normpath(url.toLocalFile())
            if os.path.isdir(path):
                for f in os.listdir(path):
                    if f.lower().endswith(('.jpg', '.jpeg', '.png')): valid_files.append(os.path.join(path, f))
            elif path.lower().endswith(('.jpg', '.jpeg', '.png')): valid_files.append(path)
        for vf in valid_files:
            vf_norm = os.path.normpath(vf)
            if vf_norm not in self.selected_files:
                self.selected_files.append(vf_norm); self.list_widget.addItem(os.path.basename(vf_norm))
                if vf_norm not in self.remarks_dict: self.remarks_dict[vf_norm] = ""
        self.progress_bar.setMaximum(len(self.selected_files))

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls(): event.accept()
        else: event.ignore()

    def clear_all(self):
        self.selected_files.clear(); self.remarks_dict.clear(); self.list_widget.clear(); self.preview_label.clear(); self.txt_remark.clear()

    def update_preview(self):
        items = self.list_widget.selectedItems()
        if not items: return
        path = self.selected_files[self.list_widget.row(items[0])]
        rgb = (self.current_color.red(), self.current_color.green(), self.current_color.blue())
        processor = ProcessorThread({}, self.chk_white_bar.isChecked(), self.current_align, rgb)
        preview_img = processor.process_image(path, self.remarks_dict.get(path, ""), preview_mode=True)
        if preview_img:
            width, height = preview_img.size
            data = preview_img.convert("RGB").tobytes("raw", "RGB")
            qimg = QImage(data, width, height, width * 3, QImage.Format_RGB888)
            pixmap = QPixmap.fromImage(qimg.copy())
            self.preview_label.setPixmap(pixmap.scaled(self.preview_label.size() - QSize(40, 40), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def start_process(self):
        if not self.selected_files: return
        tasks = {path: self.remarks_dict.get(path, "") for path in self.selected_files}
        rgb = (self.current_color.red(), self.current_color.green(), self.current_color.blue())
        self.btn_start.setEnabled(False)
        self.thread = ProcessorThread(tasks, self.chk_white_bar.isChecked(), self.current_align, rgb)
        self.thread.progress.connect(self.progress_bar.setValue); self.thread.finished.connect(self.on_finished); self.thread.start()

    def on_finished(self, msg, out_dir):
        self.btn_start.setEnabled(True); self.progress_bar.setValue(0); QMessageBox.information(self, "完成", msg)
        if out_dir: os.startfile(out_dir)

if __name__ == "__main__":
    app = QApplication(sys.argv); app.setStyle("Fusion"); w = MainWindow(); w.show(); sys.exit(app.exec())