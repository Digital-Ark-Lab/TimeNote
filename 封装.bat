@echo off
set APP_NAME=老照片批量备注工具 时光笔记 (TimeNote)
set MAIN_FILE=main.py
set ICON_ICO=logo.ico
set ICON_PNG=logo.png
:: 保留两个 logo格式，用于不同的环境


echo 正在打包 [%APP_NAME%] ...

python -m PyInstaller --noconfirm --onefile --windowed ^
--add-data "%ICON_PNG%;." ^
--add-data "logos;logos" ^
--icon="%ICON_ICO%" ^
--name "%APP_NAME%" ^
"%MAIN_FILE%"

echo 打包完成！
pause