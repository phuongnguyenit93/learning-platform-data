# GUI Applications, Launchers, and the Inherited Environment

A Windows application opened normally from the **Start menu** reports "Git not found"; yet the exact same application launched from **PowerShell** finds `git.exe`. An IDE opened from a Desktop shortcut does not pick up a newly updated `JAVA_HOME` variable, whereas an IDE opened from a fresh terminal picks it up properly. A script using `Start-Process` starts a program yet fails to find `config.json` when the program accesses a relative path.

These scenarios are not necessarily bugs in the program itself. On Windows, a process receives an initial **environment block** when created, along with a **current working directory**, **token/privileges**, **standard handles**, and executable-lookup behavior determined by the **launcher**. Double-clicking a file, opening via Explorer, running from `cmd.exe`, PowerShell, Windows Terminal, Task Scheduler, or a service can go through **different mechanisms**.

The lesson **"GUI Applications, Launchers, and the Inherited Environment"** belongs to the **Windows Environment** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The goal is to connect shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, and processes; and distinguish Bash from PowerShell to build **verifiable, safe, and consistent** workflows.

> **Scope:** Examples focus on modern Windows 10/11 and Windows Server, with PowerShell 7+ or Windows PowerShell 5.1 where noted. Start menu UI details, broker processes, and software installation paths vary by OS version, application, and system administration. Examples only inspect, spawn test processes, and modify **process-scoped variables**; they do not require editing the registry, machine-wide PATH, UAC, or security policies.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the Windows process **environment block** and inheritance at process creation time.
- Distinguish **Process**, **User**, and **Machine** variables and the effect of updating them on running processes.
- Understand why Explorer, the Start menu, shortcuts, PowerShell, `cmd.exe`, IDEs, Task Scheduler, services, and SSH can create processes with different environments.
- Distinguish `PATH`, `PATHEXT`, `App Paths`, Windows **App Execution Aliases**, and file associations when locating/running programs.
- Use `$env:VAR`, `Get-ChildItem Env:` within safe bounds, and `[Environment]::GetEnvironmentVariable` for diagnostics.
- Use `Start-Process`, the call operator `&`, and `System.Diagnostics.ProcessStartInfo` appropriately; understand quoting/argv limits.
- Know the distinct problems solved by `-WorkingDirectory`, `-ArgumentList`, `-Wait`, `-PassThru`, `-NoNewWindow`, and `-RedirectStandardOutput`.
- Distinguish GUI applications from console applications in how they communicate via stdin/stdout/stderr, windows, and exit codes.
- Explain why opening a URL/document from a shell is not the same as running an executable directly.
- Inspect the impact of **UAC elevation**, security tokens, user profiles, Session 0, and background services.
- Design a test matrix running the same application across different launchers, recording PID, environment, working directory, stdout/stderr, and exit codes.
- Distinguish PowerShell/cmd/WSL/Bash when setting and accessing environment variables.
- Avoid leaking secrets, misquoting, process injection, reckless PATH edits, and relying on incidental GUI environments.

## 2. Big Picture: Who Opens the Application?

~~~mermaid
flowchart TD
    U["User / scheduler / service"] --> A{"Launch source"}
    A --> E["Explorer / Start / shortcut"]
    A --> P["PowerShell / cmd"]
    A --> I["IDE / Windows Terminal / SSH"]
    A --> S["Task Scheduler / Service Control Manager"]
    E --> L["Shell launch / association / broker"]
    P --> C["Direct native command / Start-Process / cmd start"]
    I --> C
    S --> X["Corresponding process/session manager"]
    L --> N["New process"]
    C --> N
    X --> N
    N --> V["Initial environment block"]
    N --> W["Working directory"]
    N --> T["Token, session, desktop"]
    N --> H["stdin, stdout, stderr, console"]
    N --> R["Executable + arguments + config"]
~~~

**An identical executable path does not guarantee two runs share the same environment.** Beyond `PATH`, inspect **which process acts as the launcher**, the environment it supplies, current directory, account, privileges, TTY/console, and how arguments are passed.

Nor should you assume "clicking the Start menu means `Explorer.exe` is always the direct parent." Across Windows versions and application types, shells, brokers, app containers, or services may participate in process creation. The **functional launcher** matters more than a fixed parent PID name.

## 3. What Is a Process's Environment Block?

Windows supplies a process with a set of environment **name = value** pairs. Inside the process, a program can read values like `PATH` or `TEMP` via Win32 APIs, the .NET runtime, or language libraries.

Example in PowerShell:

~~~powershell
$env:PATH
$env:TEMP
$env:USERPROFILE
~~~

### Key Rules

1. A new process normally **receives an initial environment copy** taken from the process that created it, unless the launcher specifies a different block.
2. That is an initial state **at creation time**, not a live reference linking all processes.
3. Changing the environment **inside process A** does not automatically update already-existing process B.
4. A child changing its own variable does not automatically change the parent's environment.
5. Two processes running the same executable can hold different environment variables.
6. The environment is not a secure vault for sharing secrets across accounts or serving as persistent configuration storage.

Conceptual example:

~~~text
PowerShell A: APP_MODE=development
    │ creates
    └── Process B: APP_MODE=development (initial copy)
          │ changes itself APP_MODE=testing
          └── Process C: APP_MODE=testing

PowerShell A still has APP_MODE=development.
Process B/C do not automatically see subsequent changes in A.
~~~

**Note:** This model illustrates default inheritance. A launcher may construct a custom environment block, filter/override variables, run under another account, or delegate creation to a broker/service. Therefore, not every process that "looks like a child" receives the full environment of the UI you clicked.

## 4. Process, User, and Machine Are Three Distinct Scopes

Windows supports configuring environment variables at multiple scopes. In .NET/PowerShell on Windows, three scopes are commonly distinguished:

| Scope | Meaning | When it takes effect |
| --- | --- | --- |
| **Process** | Current environment of a single process | Immediately in that process; child processes created afterward can inherit it |
| **User** | Persistent environment config for the current user | New environment blocks appropriately built from user config |
| **Machine** | Machine-wide persistent environment config | New environment blocks subject to policy and access permissions |

On Windows, common persistent values are stored in locations such as:

~~~text
User:    HKEY_CURRENT_USER\Environment
Machine: HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment
~~~

This describes **configuration locations**, not advice to edit the registry manually. Certain special variables come from other sources; profiles, logon, and system components can construct environment blocks using their own rules.

### PATH Is a Notable Case

`PATH` can be constructed/combined from User and Machine segments as Windows/session manager builds the environment, plus edits made by launchers. Do not naively assume:

~~~text
PATH_process always equals Machine_PATH + User_PATH
~~~

for **every process**, because a process may have inherited a modified PATH, runtime appends, a venv PATH, or been launched with a custom environment.

## 5. Inherited Environment Is a "Snapshot," Not a Live Control Board

Suppose you open PowerShell A:

~~~powershell
$env:DEMO_SETTING = 'first'
~~~

From PowerShell A, launch PowerShell B:

~~~powershell
pwsh -NoProfile -Command '$env:DEMO_SETTING'
~~~

B normally receives `first` when created.

Then A modifies:

~~~powershell
$env:DEMO_SETTING = 'second'
~~~

This **does not automatically update** process B if B is still running. A process C created **afterward** from A can receive `second`.

### Environment Variables Do Not Propagate Backward Across Process Boundaries

B can run:

~~~powershell
$env:DEMO_SETTING = 'child-value'
~~~

yet A retains its own value.

### Do Not Treat a Registry Update as a "Direct Broadcast to All Processes"

When a user or tool updates persistent environment configuration, **running** processes do not automatically replace their existing environment blocks. Some Windows components may receive environment change notifications and update **how they launch subsequent processes**, yet there is no guarantee that all old processes sync.

## 6. Changing Process-Scoped Variables in PowerShell

In PowerShell:

~~~powershell
$env:APP_STAGE = 'diagnostic'
Write-Output $env:APP_STAGE
~~~

This modifies only the **current PowerShell process**. A child process created afterward can inherit this value via inheritance.

Restoring the value in the **same process**:

~~~powershell
$old = [Environment]::GetEnvironmentVariable(
    'APP_STAGE',
    [EnvironmentVariableTarget]::Process
)

try {
    $env:APP_STAGE = 'diagnostic'
    # Run test task here.
    Write-Output $env:APP_STAGE
}
finally {
    [Environment]::SetEnvironmentVariable(
        'APP_STAGE',
        $old,
        [EnvironmentVariableTarget]::Process
    )
}
~~~

**Design note:** Instead of altering your main session's environment and trying to roll back, opening a **separate test process** or building a custom environment for the child is usually easier to isolate. When a script runs concurrent operations in the same process/runspace, temporarily mutating `$env:PATH` can affect other commands running at the same time.

### Avoid Changing User/Machine During Diagnostic Exercises

Do not run:

~~~powershell
# DO NOT run just to test a GUI error:
# [Environment]::SetEnvironmentVariable(
#     'PATH', 'C:\Something', 'Machine'
# )
~~~

That command can affect many apps or break command lookup if old values are not merged properly. Persistent changes require review, backups, and administrative authorization.

## 7. `cmd.exe` Represents Environment Variables Differently from PowerShell

In Command Prompt:

~~~bat
set APP_STAGE=diagnostic
echo %APP_STAGE%
~~~

`set` modifies variables **in the current `cmd` process**. Processes spawned from it afterward normally inherit the value, while programs running elsewhere do not change automatically.

In PowerShell:

~~~powershell
$env:APP_STAGE = 'diagnostic'
Write-Output $env:APP_STAGE
~~~

**Do not use `%APP_STAGE%` in PowerShell** and do not use `$env:APP_STAGE` in `cmd.exe` expecting the two interpreters to share syntax.

### Using `setlocal` in Batch Files

~~~bat
@echo off
setlocal
set "APP_STAGE=diagnostic"
echo %APP_STAGE%
endlocal
~~~

`setlocal`/`endlocal` bound batch changes per `cmd.exe` rules. The `set "NAME=value"` syntax helps prevent accidental trailing whitespace at the end of the value.

### `setx` Does Not Replace `set`

`setx` is normally used to **save persistent environment values** for future processes; it **does not immediately update the running `cmd`/PowerShell's environment**. Uncontrolled `setx PATH ...` risks corrupting PATH or losing/altering data due to expansion differences/implementation limits.

**During diagnostics, do not use `setx` to "refresh" a current session.** Prefer process-local `set` or `$env:...`.

## 8. Which Environment Does a GUI Opened from the Start Menu or Explorer Receive?

When a user clicks an app icon in the Start menu, Explorer, or a shortcut, the Windows Shell (and potentially associated brokers) executes launch logic. The app's environment can come from the **actual launcher/broker creating the process**, the user's logon environment, or an intentionally supplied block.

### Why Does It Differ from a Terminal?

Suppose in PowerShell:

~~~powershell
$env:TOOL_HOME = 'C:\Tools\Lab'
~~~

Then you:

1. Run the app from this PowerShell.
2. Open the app from its Start menu icon.

The instance opened from PowerShell can receive `TOOL_HOME`. The instance opened from the Start menu **does not automatically receive** the process-local edit just made in PowerShell, because it was not created via inheritance from that process.

### Do Not Assume "Explorer Always Auto-Updates"

Some User/Machine environment settings update at logon or after system notifications in responsive launchers. Yet a long-running Explorer/IDE can keep using stale state, and brokers can handle things separately.

**Diagnostic step:** Compare the app launched from a **new terminal**, an **old terminal**, and a **GUI launcher**. If they differ, capture the process environment or spawn a controlled observation app; do not guess the root cause solely from window titles.

## 9. Windows Terminal Is Only One Link in the Launch Chain

A common diagram:

~~~text
User opens Windows Terminal
    └── Windows Terminal/host
          └── PowerShell tab
                └── git.exe
~~~

However, Windows Terminal, conhost/OpenConsole, ConPTY, shell profiles, and intermediate processes can yield different concrete structures across versions.

### Factors That Can Affect the Environment

- Whether the terminal was opened from the Start menu or from an old PowerShell.
- Which executable and startup directory the terminal settings/profile select.
- Whether a shell profile script edits PATH or environment variables after startup.
- A new tab starts a new shell process, which receives an environment based on the launcher and terminal config.
- An already-open Terminal app may hold an environment different from a Terminal app launched after updates.

**Do not equate "new tab" with "new logon."** It may be a fresh shell inside a long-running terminal host.

### Inspecting the Current PowerShell Process

~~~powershell
[pscustomobject]@{
    PID = $PID
    Shell = $PSVersionTable.PSEdition
    Version = $PSVersionTable.PSVersion.ToString()
    Cwd = (Get-Location).Path
    Path = $env:PATH
}
~~~

`$env:PATH` can be long or contain sensitive paths; trim or redact appropriately before sharing logs.

## 10. `.lnk` Shortcuts and the "Start in" Field Differ from the Executable Path

A GUI shortcut may contain:

- **Target**: program or resource to open.
- **Arguments**: parameters passed.
- **Start in**: initial working directory for the launched process in applicable scenarios.
- **Run mode**: window display mode.
- App/shell-specific settings.

Example:

~~~text
Target:   C:\Tools\My App\app.exe
Args:     --config "C:\Data\Project A\settings.json"
Start in: C:\Data\Project A
~~~

`Start in` is **not** the `.exe` location, and does not default to `%USERPROFILE%`.

### Risk of Relative Paths

An app loading:

~~~text
.\settings.json
~~~

searches relative to the **process's current working directory**, not automatically the executable's folder. When launched from a shortcut with a different `Start in`, the app may load the wrong file or fail.

**Resilient design:** specify config using an absolute path, or rely on a location explicitly defined by the application's contract. Never assume `.\` means "the directory containing the app."

## 11. File Associations: Opening a Document Is Not Running a CLI Program

When double-clicking `report.csv` or opening `https://example.org`, the Shell looks up the **file association/protocol handler**, picks the default app, and sends an open request.

In PowerShell:

~~~powershell
Invoke-Item -LiteralPath 'C:\Work\report.csv'
~~~

Or with a resource you trust:

~~~powershell
Start-Process -FilePath 'C:\Work\report.csv'
~~~

These methods aim to **open using a registered application**, not reliably invoke a CLI and capture stdout/stderr.

### Limitations to Understand

- The file may not exist or may lack an association.
- An existing GUI app instance may **receive the open-file request** without spawning a separate new process.
- Default apps can vary by user/policy.
- Opening can trigger side effects; untrusted document files can still trigger macros or malicious content depending on the app.
- The exit code of "opening a document" is not the business-processing exit code of the target app.

**Do not use `Start-Process report.csv` to verify that CSV processing succeeded.** For automation, pick an executable and processing API with verifiable results.

## 12. Windows "Run" and Start Menu Search Are Not Pure PATH

When typing a program name into **Win+R**, Start menu search, Explorer's address bar, or File Open dialogs, Windows may use **ShellExecute**, application registrations, associations, App Paths, search UI, or custom logic.

That differs from command lookup in PowerShell or `cmd.exe`:

~~~powershell
Get-Command mytool -All
~~~

~~~bat
where mytool
~~~

If an app opens from Win+R yet `Get-Command mytool` finds nothing, **you cannot conclude PATH is broken**. The GUI launcher may resolve the name via another mechanism.

### Lookup Layers to Keep Separate

| Mechanism | What is it used for? | Example |
| --- | --- | --- |
| `PATH` | Directory list for finding executables per CLI rules | `C:\Windows\System32` |
| `PATHEXT` | Extensions considered for certain Windows command lookups | `.COM;.EXE;.BAT;.CMD` |
| App Paths registry | Shell can locate executables via app registrations | Launching app by name in certain shell paths |
| File association | Opening `.txt`, `.pdf`, protocols | Double-clicking documents |
| App Execution Alias | CLI name can redirect to another app/installer/shortcut | Certain aliases in `WindowsApps` |
| Current directory | Can participate in lookup depending on interpreter/API | `.\mytool.exe` |

**There is no single lookup algorithm** shared across every GUI launcher, PowerShell, CMD, Windows API, ShellExecute, and WSL.

## 13. `PATH` on Windows: A List of Directories, Not Files

In PowerShell on Windows:

~~~powershell
$env:PATH -split ';'
~~~

In `cmd.exe`:

~~~bat
echo %PATH%
~~~

PATH normally consists of **directories**, separated by semicolons (`;`) on Windows. When a cross-platform PowerShell expression is needed:

~~~powershell
$entries = $env:PATH -split [IO.Path]::PathSeparator
$entries
~~~

`[IO.Path]::PathSeparator` selects the separator character for the active OS. On Unix-like systems it is normally `:`.

### Common Pitfalls

- PATH in an old GUI process differs from PATH in a new terminal.
- A required directory was not added to the PATH of the **process launching the application**.
- A path with spaces was concatenated/quoted incorrectly in startup config or commands.
- PATH points to a directory with a different executable version.
- An untrusted directory sits at the front of PATH.
- PATH was edited by a persistent tool that dropped older entries.
- The tool actually lives only inside a virtual environment/SDK.

### PATH Security

Never put the working directory, Downloads, or world-writable directories ahead of trusted paths just to "fix command not found." Doing so can cause a process to execute a **spoofed executable** matching a legitimate command name.

## 14. `PATHEXT` and Extensionless Commands

On Windows, `PATHEXT` can affect how commands typed without an extension execute in `cmd.exe` and certain environments.

Inspect:

~~~powershell
$env:PATHEXT -split ';'
~~~

Common extensions:

~~~text
.COM
.EXE
.BAT
.CMD
~~~

The exact list depends on configuration. Some setups add `.PS1` or other file types; **do not treat them as sharing identical execution or security rules**.

### Do Not Assume Every API Uses `PATHEXT` Like CMD

- `cmd.exe` has its own command resolution.
- PowerShell has its own command types (alias, function, cmdlet, script, application) and script execution policies.
- `CreateProcess` has its own executable-naming rules.
- ShellExecute can use associations/App Paths.
- WSL Bash uses Linux PATH rules.

When writing precise automation, prefer **full executable paths** and explicit arguments instead of relying on `PATHEXT` or unverified associations.

## 15. App Paths: Why Can a GUI Launcher Open an App Even When `Get-Command` Misses It?

The Windows Shell can use **App Paths** registry registrations to locate an application by executable name during certain shell launches.

Commonly involved registry paths:

~~~text
HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\App Paths
HKEY_LOCAL_MACHINE\Software\Microsoft\Windows\CurrentVersion\App Paths
~~~

Application keys can register an **executable path** and helper metadata such as auxiliary PATH for Shell launches. This is **not** a general mechanism for every command invoked in `cmd.exe` or PowerShell.

### Why Distinguish Them?

| Invocation | Question |
| --- | --- |
| Double-click shortcut | How will the shortcut/Shell resolve the target? |
| Win+R with app name | Can Shell look up App Paths/aliases/associations? |
| `Get-Command app -All` | Which PowerShell command types match? |
| `where.exe app` | Which executable files exist in PATH per `where.exe`? |
| `CreateProcess` with file path | Does the API have an explicit executable path and which environment block? |

App Paths is a **launch registration** layer, not proof that the app's directory must appear in every process's PATH.

### Do Not Edit App Paths to Fix a Missing CLI Command

If automation runs `& "C:\Tools\App\app.exe" ...`, keep the absolute executable path or explicit dependency config. Never create machine-wide App Paths registry entries just to avoid specifying a path in one script.

## 16. App Execution Aliases and the `WindowsApps` Folder

Some Windows installations include **App Execution Aliases**, mapping a command name such as `python.exe` or another app name to an app/installer stub. Available aliases depend on Windows version, installed apps, and user settings.

PowerShell:

~~~powershell
Get-Command python -All -ErrorAction SilentlyContinue
where.exe python
~~~

If a command points to a folder like `WindowsApps`, it may be an alias stub rather than a full Python runtime. **Do not assume certainty** from the filename alone; verify the command's actual behavior and version.

### Common Situations

- Multiple Pythons installed via Store, installer, package manager, or virtual environment.
- `python` and `py` may go through **different launchers**.
- Windows Terminal opened from a process with a different PATH invokes a different alias/binary.
- An IDE uses a project-configured interpreter path rather than the shell's PATH.
- A WSL terminal uses Linux `/usr/bin/python3`, not the identically named Windows alias.

### How to Verify

1. Record the shell session and PATH.
2. Inspect `Get-Command -All` or `where.exe`.
3. Invoke the program with a supported version flag.
4. Use the absolute path to the interpreter/venv if the workflow needs a specific version.
5. Avoid deleting/disabling all machine aliases before distinguishing which tool is used.

## 17. `Get-Command`, `where.exe`, and `where` Are Three Different Things

In PowerShell:

~~~powershell
Get-Command git -All -ErrorAction SilentlyContinue
where.exe git
~~~

`Get-Command` can return:

- Alias.
- Function.
- Cmdlet.
- Script.
- External application.

`where.exe` is a Windows executable that locates files per `where.exe`'s rules, useful for checking multiple PATH candidates.

### Classic Trap: Typing `where` in PowerShell

~~~powershell
Get-Alias where
~~~

In PowerShell, `where` is normally an alias for `Where-Object`, not `where.exe`. To invoke the external tool, specify explicitly:

~~~powershell
where.exe git
~~~

In Command Prompt:

~~~bat
where git
~~~

Normally invokes Windows `where.exe` per CMD command lookup.

**Warning:** These tools do not guarantee returning "the exact program ShellExecute/Start menu will open." They inspect **one specific lookup mechanism**.

## 18. PowerShell Call Operator `&`: When the Executable Is Explicit

In PowerShell:

~~~powershell
$exe = 'C:\Program Files\My Tool\tool.exe'
& $exe --version
$rc = $LASTEXITCODE
~~~

This is an illustrative pattern; run only when the executable exists and supports `--version`.

### Why Is `&` Needed?

When an executable path contains spaces and is stored in a variable/string, `&` tells PowerShell to **invoke that value as a command**.

Incorrect:

~~~powershell
# Does not execute as a command:
# 'C:\Program Files\My Tool\tool.exe' --version
~~~

Discouraged:

~~~powershell
# Risk: turns data into PowerShell code:
# Invoke-Expression "$exe --version"
~~~

### Arguments Are Data, Not a Command String

~~~powershell
$exe = 'C:\Tools\safe-check.exe'
$file = 'C:\Data\Project A\input.json'

& $exe --input $file
~~~

PowerShell receives argument tokens using the current version's native-command invocation syntax. Rules for passing arguments to native Windows processes **differ between Windows PowerShell 5.1 and modern PowerShell 7**; test arguments containing quotes, spaces, or empty strings separately.

**Never use `Invoke-Expression` to fix quoting.** It introduces the risk of user data executing as code.

## 19. `Start-Process` and Controlling Application Launches

PowerShell:

~~~powershell
Start-Process -FilePath 'notepad.exe'
~~~

On Windows with Notepad, this can request opening the GUI application. It is an interactive example; do not run it in headless environments without a desktop.

### Notable Parameters

| Parameter | Role |
| --- | --- |
| `-FilePath` | Executable or resource handled per launcher capabilities |
| `-ArgumentList` | Arguments passed to the application |
| `-WorkingDirectory` | Initial working directory per launch mechanism |
| `-Wait` | Waits according to cmdlet and platform contract |
| `-PassThru` | Returns a process object when possible |
| `-NoNewWindow` | Uses the current console window in eligible cases |
| `-WindowStyle` | Window presentation hint on supported platforms |
| `-Verb RunAs` | Requests elevation via shell mechanism when eligible |
| `-RedirectStandardOutput` | Directs stdout to a file if the process supports it |
| `-RedirectStandardError` | Directs stderr to a file if the process supports it |
| `-Environment` | Sets child environment on PowerShell versions supporting it |
| `-UseNewEnvironment` | Chooses a fresh environment per cmdlet contract, with Windows caveats |

Not all parameters can be combined simultaneously. Parameters such as `-Verb` normally rely on ShellExecute, while redirection/custom environments usually require a different process-creation path.

### Check Parameters on Your Actual Version

~~~powershell
(Get-Command Start-Process).Parameters.Keys |
    Sort-Object
~~~

This is safe when supporting both Windows PowerShell 5.1 and PowerShell 7+, because **a parameter present in a newer version may not exist in older versions**.

## 20. `Start-Process -WorkingDirectory`: Fixing Relative-File Errors Properly

Suppose an app reads `.\config.json` from the working directory. Instead of hoping "the exe's folder" is used, specify the working directory explicitly:

~~~powershell
Start-Process -FilePath 'C:\Tools\My App\app.exe' -WorkingDirectory 'C:\Work\Project A'
~~~

This example is meaningful only when the executable and folder exist.

### Distinguish Three Paths

~~~text
Executable:         C:\Tools\My App\app.exe
Working directory:  C:\Work\Project A
Config argument:    C:\Work\Project A\settings.json
~~~

These three paths serve **three separate needs**.

If the application accepts `--config`, prefer passing an **absolute config path** instead of relying on relative paths:

~~~powershell
Start-Process -FilePath 'C:\Tools\My App\app.exe' -ArgumentList @('--config', '"C:\Work\Project A\settings.json"') -WorkingDirectory 'C:\Work\Project A'
~~~

Note that `Start-Process -ArgumentList` normally **joins the array into a single command-line string**, rather than guaranteeing each array element becomes one argv entry the way readers intuitively expect. The pre-quoted string example highlights the need to verify quoting; for untrusted data or complex parsers, use an argv API with an explicit contract, test the target app, or pass config via file/IPC.

## 21. `Start-Process -ArgumentList` and Quoting Traps

Windows APIs pass a single command-line string to a process; the **target program's runtime** then parses that string into arguments according to its own rules. There is no single argv splitting rule identical across every Windows executable.

Example filename with spaces:

~~~text
C:\Data\Project A\report.csv
~~~

If passed as two arguments `C:\Data\Project` and `A\report.csv`, the program may report "file not found."

### Ways to Reduce Risk

1. Invoke native CLIs directly with PowerShell `&` when suitable.
2. Keep file paths as **single string variables** rather than splitting on spaces.
3. Never build shell command strings from unvalidated input.
4. If using `Start-Process -ArgumentList`, verify **how the target program actually parses argv**, especially quotes and backslashes.
5. For strict per-argument control, consider `ProcessStartInfo.ArgumentList` on supporting .NET runtimes; Windows PowerShell 5.1/.NET Framework lacks the same modern .NET API by default.
6. Use a test executable in a sandbox that simply prints its arguments to confirm rather than guessing.

### Two Parser Layers If Nesting `cmd.exe /c`

~~~text
PowerShell parse → cmd.exe parse → executable parse
~~~

More interpreters mean greater risk of **double expansion, quote mismatch, or command injection**. In automation, invoke executables directly whenever possible instead of wrapping needlessly in `cmd.exe /c`.

## 22. `cmd.exe start`: The First Quoted String Can Be Treated as Window Title

In Command Prompt:

~~~bat
start "" "C:\Program Files\My App\app.exe"
~~~

After `start`, the first quoted argument can be interpreted as the **window title**. Thus the empty string `""` acts as a title placeholder, and the second string is the app path.

An error-prone form:

~~~bat
rem Careful: the first quoted argument may be treated as a title.
rem start "C:\Program Files\My App\app.exe"
~~~

That command may fail to launch the intended app.

### `start` Differs from Running an Exe Directly

- `start` is a `cmd.exe` built-in, not a standalone executable called like ordinary CLIs.
- It can open files via association or create a new window.
- It supports options like `/wait` with semantics depending on command type and environment.
- Paths, titles, quotes, and working directories follow special rules.

In PowerShell, `start` is normally an **alias for `Start-Process`**, not `cmd.exe start` syntax:

~~~powershell
Get-Alias start
~~~

**Do not copy `start "" "C:\...exe"` from CMD into PowerShell** expecting both interpreters to parse it the same way.

## 23. `Start-Process -Wait -PassThru` and Exit Codes

For **a standard console executable**:

~~~powershell
$exe = (Get-Command 'whoami.exe' -CommandType Application -ErrorAction Stop).Source

$process = Start-Process -FilePath $exe -Wait -PassThru
Write-Output "PID=$($process.Id) ExitCode=$($process.ExitCode)"
~~~

This example runs only on Windows systems having `whoami.exe`.

`-PassThru` returns a process object carrying `Id` and `ExitCode` once the process exits. `-Wait` requests waiting per the cmdlet's contract.

### For GUIs, "Waiting" Has Real-World Exceptions

- A GUI app may **reuse an already-running instance** and merely send an open-document request.
- A tiny launcher executable may start another process and exit immediately.
- An app may be spawned by a broker in another process/session.
- Some GUI apps return no meaningful business exit code even when the final process closes.
- Waiting for descendant processes can vary by API/cmdlet/OS.

Therefore, **never treat a launcher process exiting 0 as proof that a document saved, an import finished, or a GUI workflow succeeded**. When automation needs verification, use the app's dedicated CLI/API or business logs/results.

## 24. Distinguishing GUI Apps from Console Apps via Standard Handles

Many CLIs run inside a console with stdin/stdout/stderr wired to terminals or pipes:

~~~text
Parent PowerShell
    │ stdin/stdout/stderr
    ▼
CLI executable
    ├── stdout: data
    └── stderr: diagnostics
~~~

By contrast, a GUI app normally communicates through **windows, a message loop, IPC, and GUI controls**. It may write nothing to stdout/stderr, or it might use them if explicitly programmed to do so.

### Do Not Assume Absolute Rules

- A GUI executable can write logs to files, ETW, or stderr when configured.
- A console app can create a GUI window.
- A GUI app may have no console yet still parse CLI flags.
- A program opened via file association may hand off requests to another instance.

**Diagnostic goal:** know **where** actual output goes. If the app emits nothing to stdout, redirection will not turn GUI dialogs into text logs.

## 25. Redirecting stdout/stderr: Capturing Only What the App Actually Writes

Example using a Windows CLI:

~~~powershell
$exe = (Get-Command 'whoami.exe' -CommandType Application -ErrorAction Stop).Source
$logPath = Join-Path $env:TEMP 'whoami-diagnostic.txt'

$process = Start-Process -FilePath $exe -RedirectStandardOutput $logPath -Wait -PassThru

$content = Get-Content -LiteralPath $logPath -Raw
Write-Output "ExitCode=$($process.ExitCode)"
Write-Output $content
~~~

Run only in a test directory you manage; `whoami-diagnostic.txt` may be created/overwritten, and output contains account information. Do not upload logs publicly.

### Distinguishing Cases

| Symptom | Possible explanation |
| --- | --- |
| Stdout file contains text | App actually writes to stdout |
| Stdout empty, GUI shows popup | App likely does not write to stdout |
| Exit code 0, GUI does nothing | Launcher/instance broker, separate business processing |
| Stderr empty, app fails | App writes errors to event log/UI/another file |
| Log has garbled characters | Encoding/console code page or binary output |
| Redirection fails with some startup options | Incompatible launch/redirection mode |

When stdout/stderr is a byte stream, encoding must also be specified/checked per app and PowerShell version. Do not assume data is corrupted when it is merely decoded wrongly.

## 26. `Start-Process -Environment` and Compatibility Limits

In **PowerShell 7.4+**, `Start-Process` supports `-Environment`, letting you specify environment variables for the **created process** without altering the calling PowerShell's entire environment.

Check first:

~~~powershell
$command = Get-Command Start-Process
$command.Parameters.ContainsKey('Environment')
~~~

If it returns `True` and the target app is suitable:

~~~powershell
$exe = (Get-Command 'notepad.exe' -CommandType Application -ErrorAction Stop).Source

Start-Process -FilePath $exe -Environment @{
    APP_DIAGNOSTIC = 'enabled'
}
~~~

This GUI example should only run when a desktop is present and you genuinely want to open Notepad. It shows **how to request an environment value for a child**; it is not a tool for inspecting Notepad's variables, and the app might reuse an already-running process.

### Do Not Treat `-Environment` as a "Completely Clean Environment"

The parameter follows `Start-Process`'s variable merging/overriding rules; special names such as `PATH` may receive conditional handling depending on implementation. It **does not automatically create a sandbox** or completely isolate User/Machine environments.

If `-Environment` is absent in PowerShell 5.1, do not try passing a nonexistent flag; use a compatible method such as `ProcessStartInfo` or a wrapper with a custom-configured environment.

## 27. `-UseNewEnvironment` Is Not Equivalent to Bash `env -i`

PowerShell's `Start-Process` has a `-UseNewEnvironment` parameter on Windows in supporting versions. It does not simply "erase all variables."

In Windows environments, this parameter can build an environment from **Machine-level defaults**, omitting the caller's full User environment; PowerShell documentation even warns that values like `USERNAME` can become `SYSTEM` under that mechanism.

**Do not blindly use `-UseNewEnvironment` to "fix a GUI missing PATH."** Doing so can strip critical variables from the user profile, proxy, SDKs, home directory, or authentication context.

### Accurate Comparison

| Tool | What it controls |
| --- | --- |
| Bash `env -i` | Creates an empty environment per the utility, then adds declared variables |
| PowerShell `-NoProfile` | Skips running PowerShell profile scripts |
| `Start-Process -Environment` | Specifies variables when creating a child per the cmdlet |
| `Start-Process -UseNewEnvironment` | Selects fresh initialization behavior per Windows/cmdlet rules |
| `ProcessStartInfo` | Fine-grained control of process creation fields via .NET API |
| Container/VM | Isolates runtime/filesystem/processes per configuration, not magically absolute security |

Ask: **do you want to isolate startup scripts, environment variables, user account, or the whole OS runtime?** They are separate layers.

## 28. `ProcessStartInfo`: Launching a Process with an Explicit Environment

When .NET-level process creation control is needed, `System.Diagnostics.ProcessStartInfo` is the standard choice. On Windows, the following example runs a console executable (`whoami.exe`) and reads **stdout**:

~~~powershell
$exe = (Get-Command 'whoami.exe' -CommandType Application -ErrorAction Stop).Source

$info = [System.Diagnostics.ProcessStartInfo]::new()
$info.FileName = $exe
$info.UseShellExecute = $false
$info.RedirectStandardOutput = $true
$info.RedirectStandardError = $true
$info.CreateNoWindow = $true
$info.WorkingDirectory = (Get-Location).Path

# In .NET Framework/Windows PowerShell, EnvironmentVariables is available.
$info.EnvironmentVariables['APP_DIAGNOSTIC'] = 'isolated-check'

$process = [System.Diagnostics.Process]::Start($info)

try {
    $stdout = $process.StandardOutput.ReadToEnd()
    $stderr = $process.StandardError.ReadToEnd()
    $process.WaitForExit()

    [pscustomobject]@{
        Id = $process.Id
        ExitCode = $process.ExitCode
        StdOut = $stdout.TrimEnd()
        StdErr = $stderr.TrimEnd()
    }
}
finally {
    $process.Dispose()
}
~~~

### Breakdown

1. `UseShellExecute = $false`: creates the process via the path supporting redirection/custom environments.
2. `FileName`: verified executable, not relying on file associations.
3. `WorkingDirectory`: current directory of the child process.
4. `EnvironmentVariables`: sets/overrides values for the child without altering the caller's environment.
5. `RedirectStandardOutput/Error`: captures streams the app actually writes.
6. `WaitForExit` and `ExitCode`: observes process outcome per API.
7. `Dispose`: frees caller handles, **not** "kill the process."

**Example limitation:** Calling `ReadToEnd` sequentially on each stream can **deadlock** if the program writes enough data to the other stream to fill its pipe buffer. In production apps, read both streams **concurrently/asynchronously**, apply timeouts, and bound output size. `whoami.exe` emits tiny output, so the example suffices to illustrate the API.

### How Does `UseShellExecute = $true` Differ?

With shell execution, Windows can handle file associations/verbs, yet stdout redirection and custom environment via `ProcessStartInfo` are restricted. No single API call simultaneously gives every ShellExecute convenience and full CreateProcess parameter control.

## 29. GUI Processes Can Exist Outside Visible Windows

A user double-clicks a file or opens an app, yet work may happen inside:

- An already-running GUI process (single-instance).
- A background helper or broker.
- A new process that runs briefly and exits after forwarding the request.
- A process with no immediately visible window.
- A background service communicating with the GUI.
- A UWP/packaged app with Windows-managed lifecycle.

Thus **never equate window count with process count** or vice versa. One process can own many windows, zero windows, or multiple processes may cooperate to present one app.

### Inspecting the Right Target

~~~powershell
Get-Process | Where-Object {
    $_.ProcessName -like '*notepad*'
} | Select-Object Id, ProcessName, StartTime
~~~

This is read-only observation; fields may be unavailable due to permissions or processes exiting mid-query.

**Never use `Stop-Process -Name notepad` to "clean up" a test** if the user has other Notepad sessions open. To stop a test instance, track only the exact process object/PID you spawned, keeping in mind single-instance/brokers can obscure ownership.

## 30. UAC Elevation Changes Privileges and Can Change the Launch Path

When an application runs via **Run as administrator**, Windows can create the process with an **elevated token**, going through a different launch/elevation flow than standard commands.

### What Can Differ

- **Integrity level** and active privileges.
- Working directory.
- File/registry/network share accessibility.
- Account context if the elevation prompt asks for **another user's** credentials.
- Environment block received by the process.
- Ability to communicate/drag-drop/IPC with non-elevated processes.

**Never assume "an elevated app always keeps the exact environment of the calling terminal"** in every scenario. Depending on UAC mechanics, the app may receive different variables or context; if credentials for another user are entered, `USERPROFILE` and user settings can also differ.

### PowerShell Example Requesting Elevation

~~~powershell
# Syntax illustration only; do not run without valid need and authorization:
# Start-Process -FilePath 'C:\Tools\My App\app.exe' -Verb RunAs
~~~

Never use admin rights just to "see if the PATH error goes away." Success when elevated may come from **different permissions**, a different executable, or different config—not proof the app requires admin.

### A Common Mistake

An "access denied" error in a GUI app may result from:

- NTFS ACLs.
- Account lacking privileges.
- File locked by another handle.
- Windows Defender/application control policy.
- Elevation boundary.
- Wrong working directory.
- App attempting to write to Program Files instead of user data directories.

**Turning on admin is not a default fix**; identify the exact resource and permission needed per least privilege.

## 31. Explorer and User Logon Sessions Differ from Service Control Manager

A Windows service is normally started by **Service Control Manager (SCM)** under a service account and configuration. It is not a GUI app opened by a user from Explorer.

A service may run under:

- LocalSystem.
- NetworkService/LocalService.
- A dedicated service account.
- A user account configured for the service.

### Service Environment and Profile

A service may have:

- An environment different from an interactive user session.
- Different `PATH` and `TEMP`.
- Different working directory (many apps see the system directory if none is configured).
- Different filesystem/network permissions.
- No interactive desktop like a user's terminal.

Do not assume changing the logged-in account's `PATH` immediately affects a running service. **A running service has its own environment**, and how a new block is constructed depends on the service host, account, session, and config.

### Session 0 Isolation

Modern services normally run in **Session 0**, unable to interact directly with the signed-in user's desktop like a standard GUI app. A service attempting to open a modal dialog waiting for user input can hang or remain invisible.

**Proper design:** services use logs, events, IPC, or separate admin UIs; never rely on a window needing a user click in an interactive session.

## 32. Task Scheduler Spawns Processes Outside Your Open PowerShell's Environment

Windows Task Scheduler can run tasks:

- Whether the user is logged on or not, depending on config.
- Under a specific account/token.
- With highest privileges enabled.
- On a schedule or trigger.
- With **Start in (optional)** on the action.
- With non-interactive session and desktop policies.

Therefore, a script that works in interactive PowerShell yet fails in a scheduled task may suffer from **working directory, environment, account, network drive, or UI** differences.

### Details to Determine

| Task field | Question |
| --- | --- |
| Program/script | Does it specify an absolute executable/script path? |
| Arguments | Are paths with spaces properly quoted? |
| Start in | Is the working directory explicitly set? |
| Run as user | Which account, and does it have an eligible profile/credentials? |
| Run whether user logged on or not | Does the task lack an interactive desktop? |
| Run with highest privileges | Does it alter token/privileges and context? |
| Trigger | Runs at startup, logon, or on a schedule? |
| Output | Where are logs/stdout/stderr written? |
| Result | Are status and exit code verifiable? |

### Do Not Rely on Mapped Drives

Drive letters like `Z:`/`X:` may exist in an interactive user session yet be absent in a scheduled task/service session. When network resources are needed, use **UNC paths** with properly configured access permissions:

~~~text
\\fileserver\share\reports\input.csv
~~~

UNC paths still require network availability and credentials; they are not a universal default for every host.

### Never Prompt for Interactive Input in a Scheduled Task

A `Read-Host` waiting on user input, a GUI file picker, or a UAC dialog can hang or remain invisible when a task has no desktop. Automation must receive inputs via parameters, config files, or an appropriate secret store.

## 33. IDE Launchers and Environments "Frozen" by the Parent Process

An IDE like VS Code, IntelliJ, or a GUI tool can be opened:

1. From the Start menu or a shortcut.
2. From a PowerShell with an edited `PATH`.
3. From a terminal in WSL.
4. From a launcher/broker or an already-running IDE process.

Each path can yield **different contexts**.

### A PATH Example

~~~powershell
$env:PATH = 'C:\Tools\Lab;' + $env:PATH
~~~

If you launch a brand-new IDE process from **this exact PowerShell**, the IDE can receive the added PATH.

However, if the IDE is already running and the command merely sends a request to open a workspace in the **existing instance**, that IDE may **keep the old PATH**. Re-invoking the app does not guarantee a new IDE process is created.

### Integrated Terminals Are Not Equivalent to Login Terminals

A terminal opened **inside an IDE** can be spawned from the IDE's environment and then further modified by shell profiles. Thus:

~~~text
Explorer → old IDE → new integrated terminal → script
~~~

can differ from:

~~~text
New PowerShell → script
~~~

even with the same user and shell executable. Identify **long-lived IDE instances** and terminal-integration mechanics before editing system PATH.

### How to Check

- Compare `$env:PATH` and `Get-Command mytool -All` in both terminals.
- Compare PowerShell version/shell executable and cwd.
- Try opening **a new IDE process** via a controlled path when policy permits.
- Check whether the IDE has settings specifying terminal/debugger environments or interpreters.
- Do not rely on a "Reload Window" menu action as proof the host process's environment was completely rebuilt.

## 34. Application Launchers Can Modify a Child's Environment Themselves

Not every app receives the launcher's environment untouched. A launching program may actively:

- Set `JAVA_HOME` for worker children.
- Prepend virtualenv/SDK paths to `PATH`.
- Strip secrets from the environment.
- Set `LANG`, `TMPDIR`, or the working directory.
- Spawn processes via a service/broker under a different identity.
- Supply a custom environment block via Windows APIs.
- Run through a wrapper or installer bootstrapper.

Thus the right analysis asks not only "who is the parent PID?", but also:

**Which API did the launcher use to create the process, did it supply a custom environment, which variables were overridden, and what does the app configure itself after startup?**

### Verification Rule

To prove what environment a program receives, best practice is to **instrument the program itself or a test helper you control** to log allowed variable names, PID, cwd, and status.

Never read another GUI process's memory, never dump full environments/secrets with unauthorized tools, and never extrapolate from `echo %PATH%` in an unrelated shell.

## 35. PowerShell Profile Scripts Do Not Automatically Run for GUI Apps

In PowerShell, a user can configure `$PROFILE` to edit PATH:

~~~powershell
$env:PATH = 'C:\MyTools;' + $env:PATH
~~~

When a PowerShell process reads the profile, the environment **inside that process** changes. A GUI app opened from the **Start menu** does not automatically run PowerShell profiles merely because it shares the user.

### When Can a GUI Receive This Change?

If PowerShell modified `$env:PATH` and then that very PowerShell launches an eligible GUI process:

~~~powershell
# Example meaningful only when the application exists:
# Start-Process -FilePath 'C:\Tools\My App\app.exe'
~~~

the GUI child can inherit the PATH PowerShell modified per launcher mechanics. Yet if the app opens via a broker/instance-reuse mechanism, verify empirically.

### Editing Profiles Differs from Editing User/Machine PATH

| Action | Direct impact |
| --- | --- |
| Edit `$env:PATH` in PowerShell | Current PowerShell and eligible children spawned afterward |
| Edit `$PROFILE` | Future PowerShell processes **that load that profile** |
| Edit persistent User PATH | Newly built user environment blocks per policy |
| Edit persistent Machine PATH | New environment blocks per policy/system; requires careful management |
| Restart GUI app | May receive new environment from launcher, depending on actual mechanism |
| Close a terminal tab | Does not modify environments of other GUI processes |

**Never edit `$PROFILE` aiming to "set PATH for all Windows GUIs."** Those are two distinct startup layers.

## 36. WSL, Bash, and Windows Environments Do Not Share One Single PATH

A common setup:

~~~text
Windows Terminal on Windows
    ├── PowerShell (Windows process, Windows PATH)
    └── WSL Bash (Linux process, Linux PATH)
          └── Linux executable
~~~

WSL has Windows–Linux interoperability; appending Windows paths to Linux PATH or invoking `.exe` from WSL depends on version/config. However:

- `C:\Tools\app.exe` is a Windows path; Linux Bash uses paths like `/mnt/c/Tools/app.exe` when mapped appropriately.
- Windows PATH normally uses `;`; Linux PATH uses `:`.
- PowerShell on Windows reads `$env:PATH`; Bash in WSL uses `$PATH`.
- Linux processes and Windows processes are two distinct runtime environments; not every variable propagates bidirectionally.
- WSL has mechanisms such as `WSLENV` for interop cases, though it should not be viewed as instant environment synchronization across all processes.

### Do Not Use WSL `which git` to Conclude a Windows GUI Finds Git

WSL may use `/usr/bin/git`, while Windows PowerShell uses `C:\Program Files\Git\cmd\git.exe` or another installation. The same name `git` does not mean the same executable, version, config, or credentials.

### Be Careful When Calling a Windows GUI from WSL

Launching and translating arguments/paths from Bash/WSL to a Windows process depends on interop. Do not pass unquoted Windows paths or mix up slashes/escaping and then blame PATH. Use absolute paths and supported path-conversion utilities when needed.

## 37. Launcher Exit Code Differs from GUI Business Status

One of the most common modeling mistakes:

~~~text
Launcher process:
  successfully sent open-file request
  → exit code 0

GUI app:
  still importing the file
  or displaying an error dialog
  or forwarded the request to another instance
~~~

**A launcher's exit code 0 does not prove GUI work completed.**

### Signals to Identify

| Source | Can indicate |
| --- | --- |
| Process `ExitCode` | Termination status of the **observed process** |
| Standard output/error | Data written by that process itself |
| Application log | App diagnostics/transaction events |
| Windows Event Log | OS/app events if logged |
| Output file | Output exists and can be validated |
| IPC/API result | Business result from app/service |
| GUI window/dialog | Display state; does not automatically form a stable API |

For repeatable automation, prefer **CLIs/APIs with result contracts**. If only a GUI exists, use authorized UI automation tools and recognize that a window opening/closing is not a complete business measurement.

## 38. Environment, Quoting, and Secrets: Security Boundaries

Environment variables typically carry configuration; sometimes they also carry credentials. However, the environment is **not a secret vault**.

Risks:

- Environment printed into diagnostic logs.
- Untrusted child processes inheriting tokens.
- App crash dumps/telemetry recording sensitive variables.
- Process command lines exposing passwords in process listings.
- Untrusted executables in PATH getting selected during lookup.
- Scripts using `Invoke-Expression` or `cmd /c` concatenating unvalidated input.
- RunAs/elevation giving apps excessive privileges.

### Reducing Risk

1. Pass only **necessary variables** to children when policy permits.
2. Never output all of `Env:` or registry values to public logs.
3. Use proper secret stores/credential mechanisms instead of embedding passwords in argument strings.
4. Keep executable paths explicit and from trusted sources.
5. Never put temporary/Downloads directories at the front of PATH.
6. Distinguish ShellExecute "open file" from CreateProcess running an executable.
7. Never automatically request admin just because of a diagnostic error.
8. When supplying a custom environment, ensure critical runtime/certificate variables for the target app are not dropped.
9. Verify ownership before stopping/killing a GUI process.

### File Associations Are an Execution Path

Double-clicking a file can launch an application that processes untrusted content. If the goal is merely checking a filename or metadata, use safe read operations instead of invoking an unvetted GUI handler.

## 39. Launcher-Matrix Diagnostic Workflow

When an app receives different environments, hold **the same executable, same arguments, same input, and account** constant as far as possible, varying **one launcher** at a time.

~~~mermaid
flowchart TD
    A["A GUI/CLI app behaves differently"] --> B["Identify executable and launch method"]
    B --> C["Record PID, cwd, account, and permitted variables"]
    C --> D{"Run from PowerShell with explicit path?"}
    D --> E["Compare with CMD/Terminal/Explorer/shortcut"]
    E --> F{"Different environment/cwd/privileges?"}
    F -->|Yes| G["Isolate launcher, PATH, Start in, token"]
    F -->|No| H["Check app config, instance reuse, broker, I/O"]
    G --> I["Retest with one change"]
    H --> I
    I --> J["Verify exit status/business outcome"]
    J --> K["Propose fix in the narrowest scope"]
~~~

### Suggested Test Matrix

| Scenario | Launcher | Variables to inspect | Potential differences |
| --- | --- | --- | --- |
| A | Previously open PowerShell | PATH, APP_STAGE, cwd | Profile/process-local state |
| B | New PowerShell in Windows Terminal | PATH, APP_STAGE, cwd | Terminal host state and shell profile |
| C | Newly opened CMD | PATH, PATHEXT, cwd | CMD lookup; profile does not run |
| D | GUI shortcut on Desktop | PATH, cwd, token | Start in/association/Shell launch |
| E | Start menu | PATH, token | Broker/instance reuse |
| F | Task Scheduler test run | PATH, cwd, account | No interactive desktop/Start in |
| G | Windows service (if authorized to inspect) | PATH, temp, service account | Session 0/SCM/permissions |
| H | WSL Bash | Linux PATH/WSLENV | Different OS runtime/interpreter |

You do not need to run every scenario if irrelevant. What matters is isolating the **minimal difference explaining the failure**.

## 40. Safe Read Operations to Diagnose a Launcher

Useful values to read in PowerShell:

~~~powershell
[pscustomobject]@{
    Pid = $PID
    Edition = $PSVersionTable.PSEdition
    ShellVersion = $PSVersionTable.PSVersion.ToString()
    WorkingDirectory = (Get-Location).Path
    UserProfile = $env:USERPROFILE
    ComSpec = $env:ComSpec
    Temp = $env:TEMP
    PathEntryCount = @($env:PATH -split [IO.Path]::PathSeparator).Count
}
~~~

### Checking a Single Executable

~~~powershell
Get-Command 'git.exe' -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
~~~

### Checking User/Machine Values in Read Mode

~~~powershell
[Environment]::GetEnvironmentVariable(
    'APP_STAGE',
    [EnvironmentVariableTarget]::Process
)

[Environment]::GetEnvironmentVariable(
    'APP_STAGE',
    [EnvironmentVariableTarget]::User
)

[Environment]::GetEnvironmentVariable(
    'APP_STAGE',
    [EnvironmentVariableTarget]::Machine
)
~~~

Behavior of persistent targets differs on Unix/cross-platform PowerShell; the list above applies to **Windows**.

**Never print raw secret-bearing values** in a shared report. When investigating PATH, report entry counts, paths holding target executables, and authorized unusual paths rather than dumping the entire environment.

## 41. Building a CLI Launcher Pattern with Verifiable Status

When the goal is invoking a CLI with an explicit path and capturing status:

~~~powershell
$exe = (Get-Command 'whoami.exe' -CommandType Application -ErrorAction Stop).Source

& $exe
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "whoami.exe failed with exit code $rc"
}
~~~

### When a Custom Environment Is Needed Without Altering the Caller

In PowerShell 7.4+, consider `Start-Process -Environment` subject to version constraints. For fine-grained control, use `ProcessStartInfo` as in section 28.

### When a GUI Is Needed

Do not treat `Start-Process` as a promise that the app finished processing data. Use the app's CLI/API if available; otherwise use an authorized business-level verification mechanism outside the GUI.

**Key point:** GUI launch flows, CLI execution flows, and environment configuration methods should be decided by the application's contract, not merely PowerShell syntax convenience.

## 42. Practical Case: GUI Misses a Tool Yet PowerShell Finds It

### Context

A GUI application needs to invoke `git.exe` to process a repository. When opened via its Start menu icon, the GUI reports:

~~~text
Git executable not found
~~~

Yet in an open PowerShell:

~~~powershell
Get-Command git.exe -CommandType Application
~~~

returns a valid executable.

**Do not rush to edit machine-wide PATH.** There are at least five hypotheses:

1. PowerShell uses a PATH modified by a profile or venv/SDK that the Start menu GUI lacks.
2. The GUI is an older instance opened before PATH changed.
3. The GUI searches another directory due to working directory/relative config.
4. The GUI has its own Git executable setting and does not use PATH.
5. The GUI was launched via a broker or under another elevated account.

### Step 1 — Identify What Has Been Proven

`Get-Command` output proves only that **the current PowerShell** finds the executable via PowerShell's lookup. It **does not prove** the GUI has the same PATH.

Record:

~~~powershell
$git = Get-Command git.exe -CommandType Application -ErrorAction Stop

[pscustomobject]@{
    ShellPid = $PID
    GitPath = $git.Source
    GitVersion = (& $git.Source --version)
    CurrentDirectory = (Get-Location).Path
}
~~~

Do not log the entire environment when only one specific executable is relevant.

### Step 2 — Check Whether the GUI Lets You Configure an Absolute Path

If the app has a **Git executable path** setting, enter the path verified in Step 1 via the official settings UI.

When the GUI works with an absolute path yet fails with bare `git`, that proves the issue lies in **command discovery/environment/config**, though not yet specifically where in PATH it fails.

### Step 3 — Try Launching the App via a Controlled Launcher

If the app supports opening a new instance with no data-overwrite risk:

~~~powershell
# Syntax illustration only; replace with a real, trusted executable.
# Start-Process -FilePath 'C:\Tools\GUI\app.exe' -WorkingDirectory 'C:\Work\Project'
~~~

Then compare with the app opened from the Start menu.

Check whether the app uses **single-instance** behavior: if it merely forwards the request to the old app, test results do not represent a fresh process's environment.

### Step 4 — Compare PATH Without Editing the Registry

- In the current PowerShell: check whether the directory containing `git.exe` is in PATH.
- In the GUI: use the app's diagnostic feature or an authorized helper test if supported.
- In a new PowerShell from the Start menu: compare results with the old terminal.
- Check whether PowerShell profiles add PATH.
- Check whether the GUI's launcher/shortcut changes the working directory or launches under another account.

### Step 5 — Fix at the Exact Right Layer

| Finding | Appropriate fix |
| --- | --- |
| GUI supports absolute executable path | Configure Git path explicitly, avoiding PATH dependence |
| PATH added only in PowerShell profile | Do not expect profiles to affect GUIs; use an app-supported config mechanism |
| App is an old instance | Close/reopen the right instance when safe; confirm a fresh process actually started |
| Task Scheduler runs under service account | Configure environment and permissions for the task account |
| Wrong working directory | Set `-WorkingDirectory`/Start in or absolute config paths |
| Untrusted executable sits first in PATH | Verify and fix lookup path per security policy |
| GUI has dedicated config | Edit the GUI's config rather than changing system PATH |

### Diagnostic Completion Criteria

- Know **which app process** invokes Git.
- Know which Git executable is resolved by the original launcher and the test launcher.
- Reproduce success/failure consistently with the same input.
- Fix in the **narrowest scope**.
- Have post-fix verification beyond merely "the window opened."

## 43. Common Errors and Remedies

| Symptom | Possible cause | Check step |
| --- | --- | --- |
| GUI misses tool, PowerShell finds it | PowerShell's PATH/profile does not carry over to Start menu | Compare launchers and real process environments |
| Old GUI misses new User PATH | Process environments do not auto-refresh | Spawn a fresh process controllably; inspect launcher |
| New terminal tab still has old PATH | Terminal host was running beforehand | Check parent/host and shell profile |
| `setx` succeeds yet current `cmd` keeps old value | Persistent update does not edit current process | Use `set`/`$env:VAR` for process-local tests |
| Command opens via Win+R yet `Get-Command` misses it | Shell App Paths/association/alias | Distinguish ShellExecute from CLI lookup |
| `where git` in PowerShell behaves unexpectedly | `where` is an alias for `Where-Object` | Invoke `where.exe git` |
| `python` opens Store/installer | App Execution Alias or other mapping | `Get-Command -All`, `where.exe`, interpreter path |
| CMD runs `mytool` yet PowerShell runs a function | Different command resolution by interpreter | `Get-Command -All` and `where.exe` |
| Executable path with spaces fails | Quoting/argv mismatch | `& $exe $arg` or verify `Start-Process -ArgumentList` |
| `cmd start "C:\App\app.exe"` fails to open app | First quoted argument may be treated as window title | Use `start "" "C:\App\app.exe"` |
| GUI fails to read `.\config.json` | Current directory differs from assumption | `-WorkingDirectory`, Start in, absolute path |
| Task Scheduler cannot find file | Different Start in/cwd/account | Inspect action, path, and permissions |
| Task misses mapped drive | Drive mapping scoped to interactive logon/session | UNC path and authorized credentials |
| Service misses user PATH | Service environment/identity differs from Explorer | Inspect SCM account, config, and restart policy |
| Service opens GUI yet nothing shows | Session 0, no interactive desktop | Use service IPC/logs instead of GUI prompts |
| UAC elevated app sees different files | Different token/account/profile | Identify account, integrity, and paths |
| IDE misses new PATH | IDE holds old environment or reused instance | Test fresh launcher/instance |
| GUI opens yet stdout file is empty | App does not write stdout | Use app logs/APIs instead of expecting TTY |
| `-Wait` finishes while GUI still works | Launcher handed off request to another instance | Use business completion API/logs |
| `-UseNewEnvironment` drops user variables | Different environment-init behavior | Do not treat like `env -i`; declare needed variables |
| `-Environment` unrecognized | PowerShell version lacks support | Check `Get-Command Start-Process` |
| `Start-Process` won't redirect alongside `-Verb` | ShellExecute and redirection mechanisms differ | Pick appropriate launch API; separate needs |
| Child cannot edit parent's variable | Environments are not two-way linked | Pass output/IPC intentionally |
| Process exits yet business task unfinished | Launcher/helper exit differs from app workflow | Verify app result/status, not exit code alone |
| WSL has `git`, Windows GUI lacks it | Linux and Windows PATH differ | Verify executable path/runtime |
| Calling GUI via SSH/CI shows no window | No eligible desktop/session | Use CLI/headless app/appropriate scheduler |
| Printing `Env:` leaks token | Overly broad diagnostics | Log only allowed keys; redact secrets |
| `Start-Process` opens existing instance | Single-instance activation/broker | Distinguish real process from document-open request |
| PATH points to wrong version | Directory/alias order changed | Resolve absolute executable and version |
| PID reused before cleanup | Tracking process by old ID | Keep process handle and verify ownership |

### Error-Handling Principle

**Do not overhaul the entire Windows environment just for one GUI error.** Identify the executing process, launcher, permissions, executable path, and working directory first; diagnose with one small, reversible, verifiable change.

## 44. Exercises with Answers

### Exercise 1 — What Is an Environment Block?

**Question:** When PowerShell spawns a child process, does the child see all future environment changes made by the parent?

**Answer:** No. The child receives an **initial environment at process creation**, either by default from the parent or supplied by the launcher. Subsequent parent changes are not pushed into already-existing children.

### Exercise 2 — Process-Local Environment

**Requirement:** Set `APP_STAGE=development` only inside the current PowerShell process.

**Answer:**

~~~powershell
$env:APP_STAGE = 'development'
~~~

The command creates no persistent User/Machine value and does not alter another running GUI process's environment.

### Exercise 3 — CMD Differs from PowerShell

**Requirement:** In Command Prompt, set a variable for the current session.

**Answer:**

~~~bat
set "APP_STAGE=development"
echo %APP_STAGE%
~~~

`set` belongs to CMD; in PowerShell use `$env:APP_STAGE`.

### Exercise 4 — What Does `setx` Solve?

**Question:** Does `setx APP_STAGE development` immediately change `%APP_STAGE%` in the running `cmd`?

**Answer:** No. `setx` writes persistent config for future processes constructed per Windows rules; it does not directly edit the running `cmd`'s environment. Be cautious with `setx PATH`.

### Exercise 5 — User/Machine/Process Differ

**Answer:** Process scope is the active state inside one process; User/Machine are persistent configuration sources Windows/launchers may use when constructing new environment blocks. Do not assume a process's environment reflects the registry instantaneously.

### Exercise 6 — PowerShell Profile and Start Menu

**Scenario:** `$PROFILE` adds `C:\SDK\bin` to PATH. Why does an app opened from the Start menu still miss the SDK?

**Answer:** The Start menu does not run PowerShell profiles. That PATH edit happens only in PowerShell processes loading the profile and eligible children; GUI launchers may receive a different block.

### Exercise 7 — Windows Terminal New Tab

**Question:** Is a new tab in Windows Terminal guaranteed to receive the latest environment from the registry?

**Answer:** No. The terminal host may have been running beforehand; new shell processes receive environments from the launcher/host and profiles. Inspect each layer instead of equating a new tab with a new logon session.

### Exercise 8 — Quoting an Executable Path

**Requirement:** Invoke an executable whose path contains spaces from PowerShell without using `Invoke-Expression`.

**Answer:**

~~~powershell
$exe = 'C:\Program Files\My Tool\tool.exe'
& $exe --help
~~~

Runs only when the real file exists. `&` invokes the variable value as a command, with arguments following the current version's PowerShell/native syntax.

### Exercise 9 — What to Do When `where` Returns No Path?

**Answer:** In PowerShell, `where` is normally an alias for `Where-Object`. Use:

~~~powershell
where.exe git
Get-Command git -All
~~~

The two commands use different lookup mechanics; do not infer Win+R behavior from them.

### Exercise 10 — `PATHEXT`

**Question:** Why can typing `tool` in CMD run `tool.exe` or `tool.cmd`?

**Answer:** In part due to `PATHEXT` and CMD's executable/script lookup. ShellExecute, PowerShell, and CreateProcess have different lookup rules; when precision matters, specify the executable/extension explicitly.

### Exercise 11 — App Paths

**Scenario:** An app opens when typed into Win+R yet is absent in `where.exe`.

**Answer:** The shell may use App Paths, associations, or aliases instead of CLI PATH lookup. Check the launcher mechanism before editing PATH.

### Exercise 12 — App Execution Alias

**Question:** If `python.exe` points into `WindowsApps`, is it guaranteed to be the Python runtime you installed for your project?

**Answer:** No. It may be an alias/launcher stub. Check command resolution, version, and project interpreter path; use an explicit absolute path/virtual environment.

### Exercise 13 — Shortcut "Start in"

**Scenario:** An app reads `.\config.json` from an unexpected folder when launched from a shortcut.

**Answer:** `.\` is the **process's** working directory, not the exe folder by default. Inspect **Start in** on the shortcut, use `-WorkingDirectory`, or pass an absolute config path.

### Exercise 14 — CMD `start` and the First Quoted String

**Requirement:** Launch an app whose path contains spaces using CMD `start`.

**Answer:**

~~~bat
start "" "C:\Program Files\My App\app.exe"
~~~

The `""` string serves as the window title placeholder; do not put a quoted executable path directly in the title position.

### Exercise 15 — `Start-Process -PassThru`

**Question:** What kind of object does it return when a process handle is available?

**Answer:** A Process object, normally `System.Diagnostics.Process`. To inspect its exit code, wait for the process to exit per the API contract. Do not use `Receive-Job`, because a process object is not a PowerShell Job.

### Exercise 16 — GUI Does Not Write stdout

**Scenario:** `Start-Process -RedirectStandardOutput` produces an empty file, yet the GUI app shows a warning dialog.

**Answer:** The GUI may not write that message to stdout. Use logs/APIs/events provided by the app or an appropriate inspection mechanism; redirection does not convert UI dialogs into byte streams.

### Exercise 17 — Launcher Exit Code 0

**Question:** If the launcher process exits with code 0, has the GUI definitely finished importing the file?

**Answer:** No. The launcher may have merely forwarded the request to another instance; business completion must be verified via app logs/APIs/output files.

### Exercise 18 — `Start-Process -Environment`

**Question:** When can you use this parameter, and does it create an empty environment?

**Answer:** It is available in modern PowerShell versions (PowerShell 7.4+); verify with `Get-Command Start-Process`. It specifies/overrides variables per the cmdlet contract rather than creating a completely blank environment by default.

### Exercise 19 — `-UseNewEnvironment`

**Question:** Can this be treated as a one-to-one Windows equivalent of Bash `env -i`?

**Answer:** No. It has Windows-specific semantics regarding default variables and can drop the User environment; check the runtime and use it only when you understand which variables the target app requires.

### Exercise 20 — `ProcessStartInfo`

**Requirement:** Name three settings to create a process with a custom environment and redirected stdout in .NET.

**Answer:**

~~~powershell
$info = [System.Diagnostics.ProcessStartInfo]::new()
$info.FileName = 'C:\Windows\System32\whoami.exe'
$info.UseShellExecute = $false
$info.RedirectStandardOutput = $true
$info.EnvironmentVariables['APP_DIAGNOSTIC'] = 'on'
~~~

This prepares the object without executing yet. The path assumes Windows has `whoami.exe`. In real runs, manage lifecycle, timeouts, stream reading, and `Dispose` properly.

### Exercise 21 — UAC

**Scenario:** An app runs only under "Run as administrator." Should every user run the app as admin?

**Answer:** No. Identify the permission error, working directory, config, and actual account; elevation can also alter the environment context. Fix permissions/paths at the required scope following least privilege.

### Exercise 22 — Scheduled Task Cannot Find Input

**Scenario:** Task Scheduler runs a script yet `.\input.csv` is not found, while running from a terminal works fine.

**Answer:** Inspect **Start in**, working directory, absolute path, account, and task permissions. Do not assume a scheduled task's cwd matches a user terminal.

### Exercise 23 — Service Does Not Display GUI

**Question:** Why does a service running under LocalSystem open a dialog box that no user sees?

**Answer:** The service runs in Session 0, detached from the user's interactive desktop. Use logs/IPC/APIs or a separate GUI client; never make a service wait for a desktop click.

### Exercise 24 — WSL PATH

**Scenario:** `which git` in WSL finds Linux Git, yet a Windows GUI reports Git is missing.

**Answer:** They are different processes/runtimes; Linux PATH differs from Windows PATH. Inspect executables and paths in the real Windows GUI environment.

### Exercise 25 — Mapped Drive in Scheduler

**Scenario:** Interactive PowerShell sees `Z:\Reports` yet a scheduled task does not.

**Answer:** Mapped drives may exist only within an interactive user/session. Access network resources using UNC paths and properly managed credentials, if policy allows.

### Exercise 26 — Do Not Log Secrets

**Requirement:** When diagnosing a GUI missing PATH, should you export `Get-ChildItem Env:` intact to a shared file?

**Answer:** No. The environment may hold tokens/secrets. Extract only necessary variables, redact sensitive paths/values, and store files with appropriate permissions/retention.

### Exercise 27 — Stopping Processes Safely

**Question:** Why avoid `Stop-Process -Name notepad` to clean up an exercise?

**Answer:** Multiple Notepad instances unrelated to the workflow may exist. Stop only the specific process you created and clearly own; single-instance/brokers can complicate this.

### Exercise 28 — Choosing Mechanisms for GUI vs. CLI

**Scenario:** You need to run a document converter and obtain a JSON status, while users also run a GUI editor opening the same file type.

**Answer:** Prefer a CLI/API with explicit output and exit-code contracts, invoking a clear executable and avoiding file associations/GUI launchers for verification. Never treat a GUI window's presence as proof conversion finished.

## 45. Checklist When Diagnosing Windows Applications

- [ ] Do I know whether the application to run is a **GUI, console executable, script, or document handler**?
- [ ] Do I distinguish the **initial** process environment from persistent User/Machine config?
- [ ] Am I avoiding expecting parent edits to update already-living children?
- [ ] Am I avoiding expecting a child to modify its parent's environment?
- [ ] Have I identified whether the app opened from Start, Explorer, shortcut, CMD, PowerShell, IDE, scheduler, or service?
- [ ] Am I avoiding assuming `Explorer.exe` is always the direct parent PID?
- [ ] Do I know PATH is not the GUI Shell's sole lookup algorithm?
- [ ] Do I distinguish PATH, PATHEXT, App Paths, aliases, and file associations?
- [ ] Am I using `Get-Command -All` and `where.exe` in the right environment?
- [ ] Do I remember `where` in PowerShell is normally an alias for `Where-Object`?
- [ ] Have I verified absolute executable paths and versions when reproducibility matters?
- [ ] Do I know `set` (CMD) differs from `$env:VAR` (PowerShell), and `setx` is a persistent update?
- [ ] Am I avoiding `setx PATH` or registry edits as a first diagnostic step?
- [ ] Am I avoiding equating a new terminal tab with a fresh logon?
- [ ] Have I checked whether a GUI instance was reused from an old process?
- [ ] Do I distinguish shortcut target, arguments, and **Start in**?
- [ ] Am I using absolute paths/`-WorkingDirectory` instead of ambiguous `.\`?
- [ ] Am I avoiding `Invoke-Expression` to build commands from data?
- [ ] Do I understand `Start-Process -ArgumentList` quoting/native parser nuances?
- [ ] Do I know CMD `start` needs a title placeholder when the target is double-quoted?
- [ ] Do I distinguish `Start-Process` from direct invocation `&` and `Invoke-Item`?
- [ ] Have I checked `-Environment` support against the actual PowerShell version?
- [ ] Am I avoiding treating `-UseNewEnvironment` as a portable clean environment?
- [ ] Am I setting `ProcessStartInfo.UseShellExecute = $false` when custom environments/redirection require it?
- [ ] Do I know stdout/stderr redirection captures only data the app actually writes to streams?
- [ ] Am I reading the exit code of the **actual tracked process**, not just a helper launcher?
- [ ] Am I avoiding treating "GUI window appeared" as proof of business success?
- [ ] Have I checked UAC account/token and permissions per least privilege?
- [ ] Do I remember Windows services have sessions/environments distinct from interactive GUIs?
- [ ] Do I remember Task Scheduler has its own account, Start in, and desktop policies?
- [ ] Am I avoiding relying on mapped drives visible only in interactive logons?
- [ ] Do I know an IDE host can retain an old environment after updates?
- [ ] Do I distinguish WSL/Linux PATH from Windows PATH?
- [ ] Am I logging only needed variables without dumping secret-bearing environments?
- [ ] Am I avoiding placing untrusted directories at the front of PATH?
- [ ] Am I avoiding stopping all processes by name to clean up a test launcher?
- [ ] Am I maintaining a test matrix with equivalent executable/inputs/account?
- [ ] Am I fixing the exact launcher/environment scope instead of altering all Windows config?
- [ ] Do I have post-change verification and a rollback plan if needed?

## 46. Takeaways

**Windows environments are tied to individual processes, not a system-wide live variable table.** When a process is created, it receives an initial environment block determined by the launcher and OS; subsequent edits in the parent or registry **do not automatically update** existing processes. Process, User, and Machine variables govern distinct scopes, and `setx` does not replace `set`/`$env:...` to immediately fix a running terminal.

**The launcher determines far more than the executable filename.** Explorer/Start menu/shortcuts, `cmd.exe start`, PowerShell `Start-Process`, Windows Terminal, IDEs, Task Scheduler, and Service Control Manager can differ in **PATH, working directory, user token, desktop/console, file associations, and argument-passing mechanisms**. Thus the same app can behave differently depending on how it is opened. On Windows, **PATH/PATHEXT, App Paths, App Execution Aliases, and file associations** are separate lookup layers; never edit PATH when ShellExecute or app config is the actual cause.

**A GUI is not merely a CLI with a window.** A GUI app may not write stdout/stderr, may reuse an old instance, may forward file-open requests to another process, or may show status unreflected in the launcher's exit code. `-PassThru`/`-Wait` track processes per API contract, yet **business success** must be verified via application results/logs/APIs. When automation needs parseable output and reliable error codes, prefer a CLI executable or API with explicit arguments and working directory.

**Good diagnosis is controlled comparison.** Keep the same executable/arguments/inputs, then vary the launcher, PATH, cwd, or account **one factor at a time**. Record PID, executable location, and necessary variables; inspect `Get-Command`, `where.exe`, and profile/IDE environments; avoid dumping secrets, elevating privileges casually, or editing machine-wide registry keys. The goal is to **know which program actually ran, which environment it received and from where, and what evidence confirms work succeeded**. That is the foundation for automating Windows across PowerShell, CMD, and GUIs safely, consistently, and verifiably.
