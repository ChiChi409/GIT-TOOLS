param(
    [switch]$InstallVisible
)

$ErrorActionPreference = "Stop"

$AppTitle = "Git 备份小工具"
$AppDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$AppPath = Join-Path $AppDir "app.py"

function Show-Message {
    param(
        [string]$Text,
        [int]$Icon = 64
    )
    $shell = New-Object -ComObject WScript.Shell
    $null = $shell.Popup($Text, 0, $AppTitle, $Icon)
}

function Refresh-Path {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$machine;$user"
}

function Join-QuotedArguments {
    param([string[]]$Items)
    $quoted = foreach ($item in $Items) {
        '"' + ($item -replace '"', '\"') + '"'
    }
    return ($quoted -join " ")
}

function Test-PythonCommand {
    param(
        [string]$Exe,
        [string[]]$Args = @()
    )
    try {
        $check = "import sys, tkinter; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)"
        $process = Start-Process -FilePath $Exe -ArgumentList (Join-QuotedArguments ($Args + @("-c", $check))) -Wait -PassThru -WindowStyle Hidden
        return $process.ExitCode -eq 0
    } catch {
        return $false
    }
}

function Get-PythonRuntime {
    $candidates = New-Object System.Collections.Generic.List[object]

    foreach ($root in @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python"),
        (Join-Path $env:ProgramFiles "Python"),
        ${env:ProgramFiles(x86)}
    )) {
        if ($root -and (Test-Path $root)) {
            Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue |
                Where-Object { $_.Name -like "Python3*" } |
                Sort-Object Name -Descending |
                ForEach-Object {
                    $python = Join-Path $_.FullName "python.exe"
                    $pythonw = Join-Path $_.FullName "pythonw.exe"
                    if (Test-Path $python) {
                        $candidates.Add([pscustomobject]@{
                            Exe = $python
                            Args = @()
                            WindowExe = $(if (Test-Path $pythonw) { $pythonw } else { $python })
                            WindowArgs = @()
                        })
                    }
                }
        }
    }

    foreach ($commandName in @("python.exe", "py.exe")) {
        $command = Get-Command $commandName -ErrorAction SilentlyContinue
        if ($command) {
            if ($commandName -eq "py.exe") {
                $pyw = Join-Path (Split-Path -Parent $command.Source) "pyw.exe"
                $candidates.Add([pscustomobject]@{
                    Exe = $command.Source
                    Args = @("-3")
                    WindowExe = $(if (Test-Path $pyw) { $pyw } else { $command.Source })
                    WindowArgs = @("-3")
                })
            } else {
                $pythonw = Join-Path (Split-Path -Parent $command.Source) "pythonw.exe"
                $candidates.Add([pscustomobject]@{
                    Exe = $command.Source
                    Args = @()
                    WindowExe = $(if (Test-Path $pythonw) { $pythonw } else { $command.Source })
                    WindowArgs = @()
                })
            }
        }
    }

    foreach ($candidate in $candidates) {
        if (Test-PythonCommand -Exe $candidate.Exe -Args $candidate.Args) {
            return $candidate
        }
    }

    return $null
}

function Test-Git {
    try {
        $command = Get-Command git.exe -ErrorAction SilentlyContinue
        if (-not $command) {
            return $false
        }
        $process = Start-Process -FilePath $command.Source -ArgumentList "--version" -Wait -PassThru -WindowStyle Hidden
        return $process.ExitCode -eq 0
    } catch {
        return $false
    }
}

function Install-WithWinget {
    param(
        [string]$Id,
        [string]$Name
    )
    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
    if (-not $winget) {
        throw "没有找到 winget，无法自动安装 $Name。"
    }

    Write-Host ""
    Write-Host "正在安装 $Name ..."
    $arguments = @(
        "install",
        "--id", $Id,
        "-e",
        "--source", "winget",
        "--accept-package-agreements",
        "--accept-source-agreements",
        "--disable-interactivity"
    )
    $process = Start-Process -FilePath $winget.Source -ArgumentList (Join-QuotedArguments $arguments) -Wait -PassThru
    if ($process.ExitCode -ne 0) {
        throw "$Name 安装失败，winget 退出代码：$($process.ExitCode)"
    }
}

function Start-App {
    param([object]$Python)
    $arguments = Join-QuotedArguments ($Python.WindowArgs + @($AppPath))
    Start-Process -FilePath $Python.WindowExe -ArgumentList $arguments -WorkingDirectory $AppDir
}

$python = Get-PythonRuntime
$hasGit = Test-Git
$missing = @()
if (-not $python) { $missing += "Python 3.9+（需要包含 tkinter 图形界面库）" }
if (-not $hasGit) { $missing += "Git" }

if ($missing.Count -gt 0 -and -not $InstallVisible) {
    Show-Message "检测到缺少运行环境：`n`n$($missing -join "`n")`n`n接下来会打开安装窗口，自动下载安装缺少的环境。"
    Start-Process -FilePath "powershell.exe" -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -InstallVisible" -WindowStyle Normal
    exit
}

if ($missing.Count -gt 0) {
    Write-Host "检测到缺少运行环境："
    foreach ($item in $missing) {
        Write-Host " - $item"
    }
    Write-Host ""

    try {
        if (-not $python) {
            Install-WithWinget -Id "Python.Python.3.11" -Name "Python 3.11"
        }
        if (-not $hasGit) {
            Install-WithWinget -Id "Git.Git" -Name "Git"
        }
        Refresh-Path
        $python = Get-PythonRuntime
        $hasGit = Test-Git
    } catch {
        Show-Message "自动安装失败：`n`n$($_.Exception.Message)`n`n请先安装 Python 和 Git 后再启动。`n`nPython: https://www.python.org/downloads/windows/`nGit: https://git-scm.com/download/win" 16
        Start-Process "https://www.python.org/downloads/windows/"
        Start-Process "https://git-scm.com/download/win"
        exit 1
    }
}

if (-not $python -or -not $hasGit) {
    Show-Message "运行环境仍不完整，请确认 Python 3.9+ 和 Git 已安装后再启动。" 16
    exit 1
}

Start-App -Python $python
