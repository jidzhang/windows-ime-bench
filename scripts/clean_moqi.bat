@echo off
rem Moqi IME full cleanup (2026-10-25): uninstall + wipe all user data dirs.
rem For absolutely-clean black-box benchmark runs.
rem IMPORTANT: keep this file ASCII-only. cmd.exe reads .bat as ANSI/GBK;
rem UTF-8 Chinese text becomes mojibake and breaks line parsing (2026-10-25
rem incident: fragments of comments got executed as commands).
rem Run as Administrator.

net session >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ABORT] Administrator rights required. Right-click and "Run as administrator".
    pause
    exit /b 1
)

echo ==== 1/4 kill processes (launcher FIRST, it respawns the backend) ====
taskkill /IM MoqiLauncher.exe /F >nul 2>&1
taskkill /IM MoqiLaunch.exe  /F >nul 2>&1
taskkill /IM MoqiIME.exe     /F >nul 2>&1
timeout /t 2 /nobreak >nul

echo ==== 2/4 silent uninstall ====
set "INSTDIR=%ProgramFiles(x86)%\MoqiIM"
if not defined ProgramFiles(x86) set "INSTDIR=%ProgramFiles%\MoqiIM"
set "MQ_ROAM=%APPDATA%\Moqi"
set "MQ_LOCAL=%LOCALAPPDATA%\MoqiIM"
set "UNINST=%INSTDIR%\unins000.exe"
if exist "%UNINST%" (
    "%UNINST%" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
    echo uninstaller exit code %ERRORLEVEL%
) else (
    echo [WARN] uninstaller not found, maybe already uninstalled, skip.
)

echo ==== 3/4 wipe leftover directories ====
if exist "%INSTDIR%" rd /s /q "%INSTDIR%" 2>nul
if exist "%MQ_ROAM%" rd /s /q "%MQ_ROAM%" 2>nul
if exist "%MQ_LOCAL%" rd /s /q "%MQ_LOCAL%" 2>nul

echo ==== 4/4 verify ====
set CLEAN=YES
if exist "%INSTDIR%" (
    echo   [DIR] Program Files\MoqiIM still present
    set CLEAN=NO
)
if exist "%MQ_ROAM%" (
    echo   [DIR] Roaming\Moqi still present
    set CLEAN=NO
)
if exist "%MQ_LOCAL%" (
    echo   [DIR] Local\MoqiIM still present
    set CLEAN=NO
)
tasklist | findstr /i "MoqiIME MoqiLaunch MoqiLauncher" >nul 2>&1
if not ERRORLEVEL 1 (
    echo   [PROC] Moqi processes still running
    set CLEAN=NO
)

if "%CLEAN%"=="YES" (
    echo.
    echo ==== CLEAN: all dirs removed, all processes stopped. Ready to install. ====
) else (
    echo.
    echo ==== Items listed above are NOT cleaned ^(likely held by explorer/IME host^).
    echo ==== Log off, log back on, run this script again to finish. ====
)
pause
