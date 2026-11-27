@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo First run: creating venv and installing dependencies...
    python -m venv .venv
    if errorlevel 1 goto :error
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto :error
)

if "%~1"=="" (
    echo No arguments - running harvest mode...
    ".venv\Scripts\python.exe" alarm_parser.py --all
) else (
    ".venv\Scripts\python.exe" alarm_parser.py %*
)
if errorlevel 1 goto :error

echo.
pause
exit /b 0

:error
echo.
echo Something went wrong. See the error text above.
pause
exit /b 1
