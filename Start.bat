@echo off
setlocal
if not exist "%~dp0App\ParaParaSketch.html" (
  echo Please extract the whole ZIP, including the App folder.
  pause
  exit /b 1
)
start "" "%~dp0App\ParaParaSketch.html"
