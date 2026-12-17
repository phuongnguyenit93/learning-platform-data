# Diagnosing Terminal Windows Receiving Different Values

You open two **Windows Terminal** tabs on the same Windows machine. Tab A runs `python --version` normally; Tab B reports `python` cannot be found. One PowerShell tab shows `$env:APP_ENV = 'dev'`, while the other shows `prod`. You just edited **Environment Variables** in Windows Settings, yet the open CMD window still uses the old PATH. These are common symptoms of **different process environments, process creation sources, and startup configurations**; Windows is not necessarily broken.

This lesson belongs to the **Windows Environment** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to systematically diagnose discrepancies across CMD, PowerShell, Windows Terminal, IDE integrated terminals, and script-running shells; applying knowledge of environment variables, `PATH`, command lookup, startup profiles, process scope, quoting, exit status, and automation to fix the true root cause **without corrupting machine configuration**.

> **Core rule:** Every Windows process has **its own environment variable block**. A child process normally receives an environment copy supplied by its parent process at creation time, not a live variable table that every terminal auto-updates synchronously when one window or the Registry changes.

## 1. Starting from Four Easily Confused Symptoms

| Observed symptom | Possible explanation | What to check |
| --- | --- | --- |
| Window A sees `APP_ENV=dev`, B sees `prod` | Two processes have separate environments, different startup hooks, or different parents | **Process** value in each window, process tree |
| Edited User PATH yet old terminal misses it | Running process has not received the new environment | Close/reopen the **right parent process**, inspect Process value |
| Command runs in PowerShell, fails in CMD | Alias/function/cmdlet, profile, or PATH differs | `Get-Command -All`, `where.exe`, `PATH`, and `PATHEXT` |
| Runs in terminal yet fails in CI/Task Scheduler | Different user, session, working directory, environment, and profile | Execution account, launcher command, runtime, stdout/stderr |

Several causes can also appear at once: for instance, Windows Terminal opened from an old Explorer while a PowerShell profile also appends a folder to PATH. **Never edit the Registry before pinpointing the exact layer producing the difference.**

### 1.1. False Conclusions to Avoid

- "Same machine means all windows must have identical variables." — False: environments belong to individual processes.
- "Same Windows Terminal means every tab runs the same shell." — False: each profile/tab can run a distinct program.
- "Editing Environment Variables updates every running process immediately." — Not guaranteed.
- "`echo %PATH%` in CMD and `$env:PATH` in PowerShell are always identical." — Not if the process, parent, or startup config differs.
- "Having the command folder in PATH means the exact same command gets picked." — False; aliases, functions, cmdlets, current directory, `PATHEXT`, and versions also matter.
- "Closing a tab and opening a new tab guarantees receiving the new value." — False if the **parent app creating tabs** still holds the old environment.

## 2. Model: Parent Process Creates Child Process with Its Environment

A simple model:

```text
Windows sign-in / session
          |
          +---- Explorer.exe (environment at creation time)
          |        |
          |        +---- WindowsTerminal.exe
          |                 |
          |                 +---- PowerShell tab A
          |                 |
          |                 +---- CMD tab B
          |
          +---- IDE.exe (may be opened from another parent)
                   |
                   +---- integrated terminal: pwsh
```

This diagram is **illustrative** and does not claim every real Windows session has an identical process tree. Windows Terminal can use single-instance/activation mechanics, spawning tabs through an already-living process/application, or processes can be launched from another parent. Task Scheduler, Windows Services, SSH servers, `runas`, WSL, and CI runners also have their own ways of supplying environments.

### 2.1. Environment Is a Snapshot Across the Process Lifecycle

A typical sequence:

1. You sign in; processes in the session receive environments per Windows mechanisms and session config.
2. Explorer/terminal/IDE starts, each holding an **environment block**.
3. The terminal spawns a child shell; the shell inherits its parent's environment or receives a launcher-supplied block.
4. A shell profile or command like `$env:APP_ENV = 'test'` alters **that shell's environment**.
5. The shell creates child processes; children normally receive the shell's values at creation time.
6. You edit User/Machine environment in Settings; already-running processes **do not automatically synchronize** with the new persistent values.

Two windows opened seconds apart can hold different values if created from **two different parents** or from a parent that has not restarted.

### 2.2. Child Processes Do Not Push Variable Changes Back to Parent

Example in PowerShell:

```powershell
$env:DEMO_COLOR = 'blue'
cmd /D /C "set DEMO_COLOR=red & set DEMO_COLOR"
Write-Output "parent=$env:DEMO_COLOR"
```

The child CMD prints `DEMO_COLOR=red` when queried via `set DEMO_COLOR`, while the parent PowerShell still prints `parent=blue`. Checking via `set` also avoids the **early `%VAR%` expansion** trap on the same CMD line. To check the inherited value without changing it, use a simple call:

```powershell
$env:DEMO_COLOR = 'blue'
cmd /D /C "echo child=%DEMO_COLOR%"
Write-Output "parent=$env:DEMO_COLOR"
```

If no startup hook overrides the value, the child CMD normally receives `blue` and the parent PowerShell keeps `blue` after CMD exits. A `set` command run inside a child CMD **cannot directly alter the parent PowerShell's environment**.

**Lesson:** Every example manipulating demo variables should use **dedicated non-sensitive names**, avoiding editing `PATH` or production variables just to test scopes.

## 3. Three Scopes to Distinguish: Process, User, Machine

On Windows, many tools manage environment variables at these levels:

| Scope | Practical meaning | Check example |
| --- | --- | --- |
| **Process** | Active variables of the current process | `$env:NAME`; `[Environment]::GetEnvironmentVariable('NAME','Process')` |
| **User** | Persistent configuration applied for that user in sessions/processes constructed per OS mechanisms | `[Environment]::GetEnvironmentVariable('NAME','User')` |
| **Machine** | Machine-wide persistent configuration; usually requires admin rights to edit | `[Environment]::GetEnvironmentVariable('NAME','Machine')` |

**Do not** think of User and Machine as two hash maps that CMD/PowerShell query live on every command. Persistent values are **sources for building environments** for future processes/sessions; actual Process values may have been modified by parents, profiles, service managers, or launchers.

### 3.1. Reading All Three Sources in PowerShell Without Changing Config

```powershell
$name = 'DEMO_COLOR'

[pscustomobject]@{
    Name    = $name
    Process = [Environment]::GetEnvironmentVariable($name, 'Process')
    User    = [Environment]::GetEnvironmentVariable($name, 'User')
    Machine = [Environment]::GetEnvironmentVariable($name, 'Machine')
} | Format-List
```

If one scope returns `$null`, the other scopes are not necessarily empty. **The Process value is what a process actually uses**, whereas User/Machine help trace persistent config sources.

For variables like `PATH`, the process value may result from combining multiple sources or launcher transformations; do not expect it to equal User or Machine verbatim.

### 3.2. PowerShell `Env:` Reflects the Running Process Environment

```powershell
$env:DEMO_COLOR
Get-Item Env:DEMO_COLOR -ErrorAction SilentlyContinue
Get-ChildItem Env: | Where-Object Name -Like 'DEMO_*'
```

`Env:` is the **environment provider**. Reading it in PowerShell A never gives you PowerShell B's values directly. Note this before comparing two windows.

### 3.3. Do Not Edit Persistent Scopes in the First Diagnostic Step

APIs such as:

```powershell
# HAS PERSISTENT IMPACT if executed with User/Machine scope:
# [Environment]::SetEnvironmentVariable('DEMO_COLOR', 'blue', 'User')
# [Environment]::SetEnvironmentVariable('DEMO_COLOR', 'blue', 'Machine')
```

can alter configuration for future processes/sessions. Never run them "to see if it works" before knowing ownership, privileges, and which apps depend on that variable.

## 4. CMD, PowerShell, and Windows Terminal Are Three Distinct Layers

| Component | Function | How variables are read |
| --- | --- | --- |
| **CMD.exe** | Windows batch-style shell/command parser | `%NAME%`, `set NAME` |
| **Windows PowerShell 5.1** | Shell/runtime based on Windows PowerShell/.NET Framework | `$env:NAME`, `Get-ChildItem Env:` |
| **PowerShell 7+ (pwsh)** | Modern cross-platform PowerShell shell/runtime | `$env:NAME`, environment provider |
| **Windows Terminal** | Terminal app managing tabs/panes/profiles and display | Not a user-command shell parser |
| **Conhost/console** | Windows console display infrastructure | Not equivalent to an environment script |

Windows Terminal can run `cmd.exe`, `powershell.exe`, `pwsh.exe`, WSL, or another program depending on profile. Two tabs sharing the same look **do not imply** they run the same interpreter, same user, same environment, or same startup files.

### 4.1. First Step: Identify the Exact Shell Program

In PowerShell:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
(Get-Process -Id $PID).ProcessName
Get-Location
```

In CMD:

```bat
echo COMSPEC=%COMSPEC%
ver
cd
```

`COMSPEC` normally points to the CMD program used by the system in applicable cases, yet **is insufficient to prove which program manages the current window**. `ver` reports the Windows OS version, not the PowerShell version.

## 5. Minimal Comparison Commands Across Two Windows

In **both PowerShell windows**, run **the exact same read-only commands**, printing no secrets:

```powershell
"PID=$PID"
"Shell=$($PSVersionTable.PSVersion)"
"Location=$((Get-Location).Path)"
"APP_ENV=$env:APP_ENV"
"DEMO_COLOR=$env:DEMO_COLOR"

[pscustomobject]@{
    ScopeProcess = [Environment]::GetEnvironmentVariable('DEMO_COLOR', 'Process')
    ScopeUser    = [Environment]::GetEnvironmentVariable('DEMO_COLOR', 'User')
    ScopeMachine = [Environment]::GetEnvironmentVariable('DEMO_COLOR', 'Machine')
} | Format-List
```

To diagnose `PATH`, **do not post the full output publicly** because PATH can contain usernames, sensitive project folders, or internal paths. When permitted locally:

```powershell
$env:PATH -split [regex]::Escape([IO.Path]::PathSeparator) |
    ForEach-Object { "PATH entry: $_" }
```

On Windows, PATH normally uses `;` as delimiter. `[IO.Path]::PathSeparator` avoids hardcoding the delimiter when lessons are also read in cross-platform PowerShell. Because `-split` uses regex, `[regex]::Escape(...)` explicitly splits on the literal delimiter.

### 5.1. Record PID to Avoid Confusing "Window" with "Process"

`$PID` is the ID of the **current PowerShell process**, not the Windows Terminal tab ID. A tab can launch a fresh shell, restart, or attach to its own process. Comparing PIDs tells you whether you are inspecting **two different processes**, though PIDs alone do not prove they share a parent or were created with the same environment.

### 5.2. Equivalent CMD Reads

```bat
echo APP_ENV=%APP_ENV%
echo DEMO_COLOR=%DEMO_COLOR%
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
cd
```

In CMD, `%NAME%` is expansion syntax. If a variable is unset, `%NAME%` may expand to an empty string; a line like `echo NAME=%NAME%` cannot distinguish "unset" from "set to empty string" in all cases.

To test whether a variable is defined:

```bat
if defined DEMO_COLOR (
    echo DEMO_COLOR is defined
) else (
    echo DEMO_COLOR is not defined
)
```

**Do not treat PowerShell and CMD snippets as identical parsers.** Part of the difference you see may come from **expansion rules**, not differing underlying environments.

## 6. Why Didn't Editing Environment Variables Reach Old Terminals?

On Windows, users can change persistent environments via the **Environment Variables** UI in System Properties/Settings or equivalent tools. The trap is that saving the **configuration source** does not automatically replace the environment blocks of already-running processes.

A realistic timeline:

```text
09:00  Explorer A starts with APP_ENV=dev
09:05  Windows Terminal B opens from A, inheriting APP_ENV=dev
09:06  PowerShell C opens inside B, receiving APP_ENV=dev
09:10  User changes User APP_ENV=prod in Environment Variables
09:11  User scope now returns prod; PowerShell C still holds dev
09:12  If tab D is spawned by a parent still holding dev, D also gets dev
09:15  A new process from a properly refreshed parent can receive prod
```

Timestamps and process names are illustrative. Windows' change notification mechanism does not turn the environment into a "live global variable."

### 6.1. When Does Opening a New Terminal Still Receive Old Variables?

- **Windows Terminal is still running:** Closing a tab may not exit the parent/broker app.
- **IDE is still running:** New integrated terminals normally inherit the environment from the IDE launched before User/Machine changed.
- **Explorer/session has not updated:** The process spawning new apps may still hold an old snapshot.
- **Command runs via its own launcher:** Task Scheduler, Windows Services, or process managers supply custom blocks.
- **Shell profile overrides:** Even if the process received the new value, a PowerShell profile or CMD AutoRun overwrites it with an old value.
- **Different user:** Elevated windows, `runas`, Remote Desktop, or service accounts can have different User sources.

Do not equate "window opened afterward" with "process created from the latest persistent environment."

### 6.2. Change Notifications Are Not Forced Updates

Windows has an environment configuration notification mechanism such as `WM_SETTINGCHANGE` for Environment topics aimed at interested apps. Some programs receive it and update part of their environment, yet **there is no guarantee every process, shell, child, or terminal tab will immediately get the new value**.

Therefore, merely sending or observing a notification is not proof the issue is fixed. You must **measure the Process value again in the exact target shell**.

### 6.3. Low-Risk Refresh Workflow

1. **Save open work**; do not hastily kill terminals, IDEs, or Explorer.
2. Check persistent User/Machine via read-only API; confirm the edit actually saved.
3. Check Process in old and new windows; note creation times and launcher sources.
4. Exit **every instance of the terminal/IDE app** needing refresh, not just one tab if background processes remain.
5. Relaunch from a parent source holding the right environment; when needed and permitted, start a fresh logon session.
6. If still wrong, inspect profiles/AutoRun and accounts. Do not repeatedly edit User/Machine PATH without knowing what is overwriting it.

In production, service managers have dedicated **restart service/job** workflows; never try to alter a running process's environment by clicking through the Windows UI hoping it auto-updates.

## 7. Distinguishing Parent Process and Child Process Environments

A decisive distinction: **where the process was launched from**.

Suppose you set a variable only inside PowerShell A:

```powershell
$env:DEMO_BRANCH = 'A'
```

And from that very PowerShell A run:

```powershell
cmd /D /C "echo DEMO_BRANCH=%DEMO_BRANCH%"
```

The child CMD normally sees `A`. Yet if you open **a new tab from Windows Terminal B that was already running earlier**, that tab will not inherit the variable just set in PowerShell A.

### 7.1. When Does a Child Process Inherit?

On Windows, at process creation, APIs can let the child receive a copy of the parent's environment **or supply a custom environment block**. Task Scheduler, service managers, launchers, IDEs, container runtimes, and CI tools can use custom blocks.

Thus "a child always copies its parent verbatim" is a **common default**, not an absolute law of every process-creation API.

### 7.2. Tracing Parent PID on Windows

In PowerShell on Windows, when `Get-CimInstance` and `Win32_Process` are available:

```powershell
$me = Get-CimInstance Win32_Process -Filter "ProcessId = $PID"

[pscustomobject]@{
    ProcessId       = $me.ProcessId
    ParentProcessId = $me.ParentProcessId
    Name            = $me.Name
} | Format-List
```

A parent PID helps guide investigation, though:

- PIDs may have been reused or the parent may have exited.
- The actual process tree may differ from intuition due to terminal brokers, launchers, or services.
- WMI/CIM access may be restricted by permissions or policy.
- **Never publish full command lines of processes** just for investigation, as they can contain tokens/sensitive arguments.

### 7.3. You Cannot Edit Another Window's Variables with a `set` Command

```powershell
$env:DEMO_BRANCH = 'A'
```

modifies only the current PowerShell process and normally children launched **afterward**. It does not change already-running PowerShell B, edit User/Machine registry, or update the Windows Terminal broker or parent IDE.

For future windows to share a value, choose the appropriate **configuration source and process creation timing** instead of setting it in one shell and expecting every tab to know.

## 8. Process Variables Can Legitimately Differ from User and Machine

A Process value differing from User/Machine is not automatically a bug. Examples:

- A dev tool sets `APP_ENV=test` for a single build.
- A venv or SDK launcher prepends directories to PATH for child processes.
- A terminal profile runs an init script setting new variables.
- Both User and Machine define the same variable name; the OS/launcher resolves them during environment construction.
- A program invokes `CreateProcess` or an equivalent API with a custom environment block.

### 8.1. Do Not Manually Concatenate User + Machine for Every Variable

For PATH, Windows has a mechanism merging configuration sources in standard scenarios. For other variables such as `APP_ENV`, however, you **should not concatenate User and Machine** and call it Process.

Even for PATH, exact order and expansion depend on how the process was created and modified afterward. **The Process value at execution time** is what determines executable lookup in the current process.

### 8.2. A Diagnostic to Spot "Overwritten at Startup"

In PowerShell A:

```powershell
$name = 'APP_ENV'
$processValue = [Environment]::GetEnvironmentVariable($name, 'Process')
$userValue = [Environment]::GetEnvironmentVariable($name, 'User')
$machineValue = [Environment]::GetEnvironmentVariable($name, 'Machine')

"Process: $processValue"
"User:    $userValue"
"Machine: $machineValue"
```

If User is `prod` while Process is `dev`, hypotheses to investigate include **stale parent, startup script, launcher override, or different session**. That alone is insufficient to conclude the Registry is broken.

## 9. Different PATHs: Different Values or Different Command Lookup Rules?

On Windows, `PATH` is a list string of directories searched when resolving executables in applicable mechanisms. Yet "typing a command name" also passes through the **shell's resolution layer**.

| Command | Key points |
| --- | --- |
| `where.exe git` | Windows utility finding files per `where.exe` rules, PATH, and supported extensions |
| `Get-Command git -All` | PowerShell displays commands found via PowerShell mechanics, including aliases/functions/cmdlets/applications |
| `Get-Alias git` | Checks whether a matching alias exists |
| `Get-Item Env:PATH` | Inspects the **current PowerShell's** PATH string |
| `echo %PATH%` | Inspects PATH in the current CMD |
| `echo %PATHEXT%` | Inspects executable extensions searched by CMD per `PATHEXT` rules |

### 9.1. Watch Out for `where` in PowerShell

In PowerShell, `where` is normally an alias for `Where-Object`, **not** the Windows executable finder. Call it explicitly:

```powershell
where.exe python
Get-Command python -All -ErrorAction SilentlyContinue
```

`where.exe` does not reflect PowerShell **aliases/functions/cmdlets**. Differing results do not necessarily mean PATH differs; **command lookup rules** may differ.

### 9.2. `PATHEXT` and CMD Executable Selection

In CMD, a bare name like `tool` can be tried with extensions in `PATHEXT`, typically `.COM`, `.EXE`, `.BAT`, `.CMD`. Extension and directory order can affect which file is chosen.

```bat
echo PATHEXT=%PATHEXT%
where.exe git
where.exe python
```

PowerShell also has application lookup rules on Windows, yet **do not assume CMD and PowerShell always pick the same command type merely because `PATHEXT` matches**. PowerShell adds precedence for cmdlets/functions/aliases.

### 9.3. Current Directory and Bare Names

CMD and PowerShell can also differ in how they treat executables in the current directory. In PowerShell, for an executable in the current directory, an **explicit path** is normally required:

```powershell
.\tool.exe
```

If `tool.exe` actually exists in the current directory without collision, that syntax targets that file clearly. Typing bare `tool` prioritizes commands per PowerShell and PATH rules; do not treat the two invocations as equivalent.

**Safety:** Avoid adding the current directory or stranger-writable folders to the front of PATH just for typing convenience. That can create an unwanted code-execution path.

## 10. App Execution Aliases and Command Sources Beyond Familiar PATH

On Windows, executable names such as `python.exe` may resolve via **App Execution Aliases** or dedicated shims/launchers. Then `where.exe python` may point to a stub/alias inside a folder like `WindowsApps` (depending on machine config), rather than the Python runtime your team intends to use.

Other sources of version mismatch include:

- Microsoft Store/App Execution Aliases;
- Python launcher or side-by-side installed versions;
- Conda/venv/Poetry/Pipenv activation;
- Node version managers, Java SDK managers;
- Scoop, Chocolatey, or winget-installed apps;
- VS Code terminal profiles or task runners;
- WSL/Docker providing a separate filesystem and PATH.

### 10.1. Procedure to Identify What `python` Really Is

In PowerShell:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source, Definition

where.exe python
```

Then, if the command exists and the source is trusted:

```powershell
python --version
```

Caution: running an executable from PATH **executes a real program**. If PATH contains untrusted directories, verify the path/source before running it. `python --version` is usually low-impact, yet still executes code from the chosen file.

### 10.2. Do Not Edit Machine PATH Just Because an Alias Takes Precedence

If `WindowsApps` or a shim appears ahead of your desired Python, identify the **specific mechanism** and install/toolchain policy. Changing global Machine PATH can affect many other apps; often a better fix is invoking an explicit interpreter path or configuring a project venv/launcher.

### 10.3. File Permissions Also Matter

A tool name appearing in `where.exe` does not prove:

- The file still exists at subsequent execution time;
- The user has permission to run it or access required dependencies;
- The binary matches the expected publisher and version;
- It is not shadowed by a same-named executable in an earlier directory.

When diagnosing toolchains, record **command path, version, and installation source** within permitted data bounds, not just "name found."

## 11. `set`, `setx`, and the .NET API: Similar Names, Different Scopes

A classic mistake: a user types `setx APP_ENV prod` in CMD and immediately runs `echo %APP_ENV%`. The second command still prints the old value. That does not prove `setx` failed: `setx` primarily **writes persistent configuration for future processes**, without updating the running CMD's environment block.

| Operation | Primary scope | Does current window change immediately? |
| --- | --- | --- |
| CMD `set "APP_ENV=dev"` | Current CMD process | Yes |
| PowerShell `$env:APP_ENV = 'dev'` | Current PowerShell process | Yes |
| PowerShell `[Environment]::SetEnvironmentVariable('APP_ENV','dev','Process')` | Current process | Yes |
| `setx APP_ENV dev` | Persistent user config per `setx` rules | **Does not** auto-update current CMD |
| `setx APP_ENV dev /M` | Persistent Machine config; needs privileges | **Does not** auto-update running processes |
| `[Environment]::SetEnvironmentVariable(..., 'User')` | Persistent user config | Not guaranteed to change current process |
| `[Environment]::SetEnvironmentVariable(..., 'Machine')` | Machine-wide persistent config | Not guaranteed to change current process |

### 11.1. Safe Demo: Process Variables Only

In a demo PowerShell:

```powershell
$env:DEMO_SOURCE = 'current-process'

"PowerShell sees: $env:DEMO_SOURCE"
[Environment]::GetEnvironmentVariable('DEMO_SOURCE', 'Process')
```

Both reads normally show `current-process`. Opening a tab **not spawned from this process** has no reason to receive that variable automatically.

In a demo CMD:

```bat
set "DEMO_SOURCE=cmd-current-process"
echo DEMO_SOURCE=%DEMO_SOURCE%
```

These commands modify/read that CMD's environment without writing to User/Machine persistent scopes.

### 11.2. `setx` Should Not Be Used as an Immediate PATH Fix

```bat
rem ILLUSTRATION ONLY — do not run to experiment casually:
rem setx APP_ENV production
rem setx PATH "C:\SomeFolder;%PATH%"
```

Risks when persisting PATH via `setx` or string-concatenating scripts:

- Overwriting old values or executable lookup order.
- Saving context-dependent expanded strings unintentionally.
- Dropping entries or truncating values at tool/version limits.
- Duplicating paths or putting untrusted executables at the front.
- Failing to update the current window as expected.

**Do not edit User/Machine PATH when only a single build needs to run.** Use Process environment in the build session, runner settings, or invoke the binary by explicit path.

### 11.3. When You Must Edit Persistent Scope

This is an administrative operation with impact beyond a single tab. Before editing:

1. Identify the **exact account and scope**.
2. Record the old value using an approved backup method, keeping secrets out of logs.
3. Confirm the path/value and ownership.
4. Use standard UI/management APIs rather than overwriting the entire PATH with a snippet copied from the web.
5. Verify the saved persistent value.
6. Launch a new process from an updated parent and re-measure **Process**.
7. Have a rollback plan if other tools are impacted.

### 11.4. Inspecting User/Machine via Registry for Diagnostics Without Manual Edits

On Windows with the Registry, some persistent environment settings reside in:

- `HKEY_CURRENT_USER\Environment`;
- `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment`.

A read-only command using a demo name:

```bat
reg query "HKCU\Environment" /v DEMO_SOURCE
```

If the key or value does not exist, `reg query` returns nonzero. Do not conclude Process lacks a variable merely because the User key lacks a matching value. **Never run `reg add`/`reg delete` to fix an undiagnosed problem.**

## 12. CMD: Expansion Can Make Two Lines That Look Identical Differ

CMD evaluates `%VAR%` with specific **timing**; inside parenthesized blocks, percent expansion can occur before individual commands in the block execute.

### 12.1. Example of a Parenthesized Block

```bat
@echo off
setlocal
set "DEMO_COUNT=old"

(
    set "DEMO_COUNT=new"
    echo Inside block with percent: %DEMO_COUNT%
)

echo After block: %DEMO_COUNT%
endlocal
```

In this scenario, `Inside block with percent` may print `old`, even though `set` inside the block already assigned `new`. After the block, `echo After block` is parsed later and prints `new`.

**This is parsing behavior inside the same CMD**, not proof Windows used different environments between the two lines.

### 12.2. Delayed Expansion Uses `!VAR!`

```bat
@echo off
setlocal EnableDelayedExpansion
set "DEMO_COUNT=old"

(
    set "DEMO_COUNT=new"
    echo Inside block delayed: !DEMO_COUNT!
)

endlocal
```

With delayed expansion enabled, `!DEMO_COUNT!` in this example prints `new`. However, literal `!` characters in real data can be altered unexpectedly when delayed expansion is active. Never enable it unconditionally on unfamiliar path/secret data.

### 12.3. `SETLOCAL` Is Batch Scope, Not User Environment

```bat
@echo off
set "DEMO_MODE=caller"

setlocal
set "DEMO_MODE=inside"
echo Inside=%DEMO_MODE%
endlocal

echo Outside=%DEMO_MODE%
```

This illustrates `SETLOCAL`/`ENDLOCAL` scoping environment edits inside a batch file per CMD rules. It does not promise rolling back files, Registry, network state, or already-executed child programs. If typing interactively in CMD, use `set` in a test window and avoid confusing batch scope with persistent User/Machine environment.

### 12.4. Quoting in CMD Is Not PowerShell Quoting

In CMD, the form:

```bat
set "DEMO_PATH=C:\Program Files\Acme\bin"
```

avoids putting stray quotes into the variable's **value** upon assignment. In PowerShell:

```powershell
$env:DEMO_PATH = 'C:\Program Files\Acme\bin'
```

assigns according to PowerShell syntax. Never copy `%`, `$env:`, or escaping rules from one shell into another.

## 13. PowerShell Profiles Can Make OS-Identical Windows Hold Different Variables

Each PowerShell session can load profiles depending on version and host. Profiles commonly configure prompts, aliases, completions, module imports, SDKs, and environments.

Inspect profile paths for the **current session itself**:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition

$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
```

Paths/hosts can differ across Windows PowerShell 5.1, PowerShell 7+, VS Code's integrated terminal, and standard consoles. A profile file might not exist yet; use `Test-Path -LiteralPath` to check.

### 13.1. Start a New Shell Without Loading Profiles to Isolate Causes

If PowerShell 7 is available:

```powershell
pwsh -NoProfile
```

Or Windows PowerShell:

```powershell
powershell.exe -NoProfile
```

In the new process, check `$env:APP_ENV` and `$env:PATH`, then run `exit` to return to the parent. `-NoProfile` **does not clear inherited parent variables**, yet isolates PowerShell profile effects from inherited values.

If new sessions with and without profiles differ, suspect profile scripts or startup module imports. If they match each other yet differ from an older window, inspect parent/session/snapshot.

### 13.2. `$PROFILE` Is Not One Shared Path Across Every Host

Someone edits `powershell.exe`'s profile while running `pwsh.exe`, or edits Windows Terminal's `CurrentUserCurrentHost` profile while VS Code's integrated terminal uses a different host. Result: one window gets the new PATH/plugin while another does not.

**Good diagnostic:** Record `$PSVersionTable`, `$PROFILE`, host, and loaded config before editing multiple profile files at once.

### 13.3. Modifying Variables in a Profile Is a Post-Creation Shell Side Effect

```powershell
# Illustrative example in a profile, not necessarily recommended:
$env:DEMO_PROFILE = 'from-profile'
```

The value can appear in PowerShell sessions loading that profile, yet be absent in `pwsh -NoProfile`. That is expected because profiles execute after the process is created.

Automation scripts should run profile-independently and receive environments via **explicit configuration contracts**, rather than sourcing personal profiles in CI to obtain a variable.

## 14. CMD AutoRun and Windows PowerShell Do Not Initialize Identically

CMD has a Command Processor **AutoRun** mechanism per Windows configuration. AutoRun commands can alter the environment, working directory, or print banners every time CMD starts.

To test skipping AutoRun **for a child CMD**:

```bat
cmd /D /C "echo Child APP_ENV=%APP_ENV%"
```

In CMD, `/D` disables AutoRun processing for that invocation; `/C` executes the command and exits. When invoking from **PowerShell**, be careful with quoting and where expansion occurs; the snippet above shows a CMD command, not a template valid across all parsers.

### 14.1. Comparing With AutoRun vs. Without AutoRun

If a value differs only in regular CMD while `cmd /D` sees another source, inspect the **active AutoRun configuration** with appropriate permissions. Do not delete Registry keys right away, because another app may depend on them.

### 14.2. PowerShell Profiles Differ from CMD AutoRun

- `pwsh -NoProfile`: skips PowerShell profiles via PowerShell's flag.
- `cmd /D`: skips AutoRun via CMD's flag.
- Windows Terminal: is a host launcher and **does not replace** either mechanism.
- Scripts run from Task Scheduler: may have their own command parser/launcher and task-supplied environment.

Thus "opening a new terminal in Windows Terminal" is insufficient to assume CMD and PowerShell commands used identical startup configs.

## 15. Windows Terminal Settings and IDE Integrated Terminals

Layers that can modify the environment before you type a command:

- Profile configuration choosing the executable (`cmd.exe`, `powershell.exe`, `pwsh.exe`, WSL).
- Startup commands/arguments in profiles or shortcuts.
- Default working directory of the tab/pane.
- Settings/launcher options that supply environment blocks or init commands.
- IDEs injecting variables for integrated terminals or task execution.
- SDK/venv/terminal extension plugins appending to PATH.

### 15.1. Launch Target Matters More Than Tab Label

Two tabs both labeled `PowerShell` may run:

```text
Tab A: powershell.exe  (Windows PowerShell)
Tab B: pwsh.exe        (PowerShell 7+)
```

With different profile files and different command discovery. Even two tabs both running `pwsh.exe` can receive different environments if spawned by different launchers or at different times.

### 15.2. IDE Terminals and IDE Tasks Need Not Match

An integrated terminal in VS Code can inherit VS Code's environment from when the app opened. A **task** or debug configuration may supply a custom environment, use a different shell, set a custom working directory, or run via a different process than terminal tabs.

If `python` works in a terminal tab yet a `build` task fails, inspect the **command/task runner itself**, not just the tab's profile.

### 15.3. Relaunch the Right Application, Not Just Close a Tab

If the parent IDE/Windows Terminal still runs with an old environment, opening child tabs can keep inheriting the same snapshot. When safe for open work, **completely exit** the parent application and reopen it from an updated source; verify with `$PID`, parent process, and Process values.

**Do not kill Explorer or bulk-terminate processes** just to "refresh env" without knowing the impact. In managed sessions, signing out/signing back in via approved procedures is cleaner than repeatedly editing the Registry.

## 16. Users, Administrator Privileges, and Different Logon Sessions

A standard terminal and one opened with **Run as administrator** can differ in multiple ways:

- Access token, integrity level, and execution privileges.
- Parent/launcher and process creation time.
- Initial working directory.
- Actual user account, especially when UAC prompts for **another account's credentials**.
- PowerShell/CMD profiles and inherited environment.
- Registry User scope if the process runs under a different account.

**Do not claim every Administrator window always has a different PATH.** Under the same account and equivalent launcher, many values can match; what matters is **measuring the exact account and process**.

### 16.1. Identifying User and Privileges

In PowerShell on Windows:

```powershell
whoami
whoami /user
whoami /groups
```

`whoami /groups` displays SIDs and group states for privilege investigation. Do not publish detailed output from sensitive environments if it reveals internal information.

Verify which Windows identity a process actually uses with authorized tools; do not rely solely on `Administrator: PowerShell` in the title bar.

### 16.2. UAC Does Not Guarantee User Environment Always Comes from the Same Account

If UAC elevates **the same user**, User environment may correspond to that user while the token differs. If you enter **another user's credentials**, the persistent User source and profile belong to that other account.

A common mistake: installing a tool "for User A," then opening a terminal as Admin B and expecting `where.exe tool` to find files in `C:\Users\A\...`. Conversely, installing software under Admin B can leave User A without the PATH entry.

### 16.3. Do Not Use Administrator Blindly to Fix PATH

Elevating privileges can make a command succeed because of different paths, UAC, or file permissions, without fixing the real root cause. An important question: **which user must run the script in production?** Verify and manage PATH/credentials for that exact user or service account.

## 17. Task Scheduler, Windows Services, and CI Runners Use Separate Environments

Windows automation tools normally run in a **different process/session** than a signed-in user's terminal.

| Execution method | Common differences | Config sources to check |
| --- | --- | --- |
| Task Scheduler | Different user, logon type, working directory, environment | Task action, account, "Start in", process env |
| Windows Service | Service account, lifecycle, environment manager | Service config, startup, credential policy |
| CI agent on Windows | Agent may run as a service; PATH frozen at startup | Runner config, toolchain, process env |
| PowerShell Remoting | Remote session created by host; separate profile/session config | Remote account, endpoint, version, PATH |
| Remote Desktop | Separate session; possibly different user/account | Logon session, launcher, env snapshot |
| IDE task | Task runner may use custom env/working directory | Task/debug config and parent IDE |

### 17.1. Task Scheduler and "Start in"

If a task specifies:

```text
Program/script: C:\Tools\report.cmd
Arguments:      --mode daily
Start in:       C:\Work\Reports
```

then **Start in** sets the task's current working directory per Task Scheduler behavior. If left blank, do not assume the task defaults to the directory holding `report.cmd` or the directory your terminal currently sits in.

When a script uses `.\config.json`, determine the **task process's own** working directory; a better solution is usually specifying explicit config paths.

### 17.2. Tasks and Services Do Not Auto-Read Personal PowerShell Profiles

If a task launches `powershell.exe`/`pwsh.exe`, startup depends on flags and the exact binary invoked. A task command passing `-NoProfile` will not pick up personal profile aliases or PATH additions.

Similarly, a Windows Service is not an interactive terminal loading user profiles the way opening a tab does. Supply variables, permissions, and dependencies in the **service/task runner**.

### 17.3. Editing User/Machine PATH May Not Affect a Running Service

A running CI agent/service holds its environment block until updated or recreated by its manager. Thus after editing persistent PATH, check your organization's approved **agent restart/refresh policy**; never assume the next job automatically gets the new PATH.

**Operational safety:** Never restart a production service solely to test a PATH hypothesis; require a change window, authorization, and impact assessment.

## 18. WSL, Git Bash, and MSYS: Similar Shell Names, Non-Equivalent Environments

Windows Terminal can open a **WSL Bash** tab next to a PowerShell tab. These are not two shells operating on the same environment block with identical semantics:

| Environment | Typical paths | How to inspect |
| --- | --- | --- |
| PowerShell on Windows | `C:\Tools\bin`, `;` in PATH | `$env:PATH` |
| CMD on Windows | `C:\Tools\bin`, `%PATH%` | `echo %PATH%` |
| Bash in WSL | `/usr/bin`, `/mnt/c/...`, `:` in PATH | `printf '%s\n' "$PATH"` |
| Git Bash/MSYS | POSIX-like paths plus Windows translation layer | `printf '%s\n' "$PATH"` and `type -a` |

WSL has interop and environment-translation features with Windows, such as settings controlling whether Windows PATH is appended to WSL. Never assume editing Windows User PATH **immediately** updates an already-running WSL session, or that `C:\Tools` works verbatim as a Bash path.

### 18.1. Inspection Commands in WSL Bash

```bash
printf 'Shell=%s\n' "$0"
printf 'PATH=%s\n' "$PATH"
pwd
command -v python3
```

When the actual shell is WSL Bash, these commands inspect the **Linux process** environment. `command -v python3` may pick Linux Python, unlike `where.exe python` in Windows PowerShell.

### 18.2. Git Bash Is Not WSL

Git Bash runs via the MSYS/Git for Windows environment with its own path/argument translation rules and startup files. WSL runs a Linux environment under the subsystem. Even though both show a `$` prompt, never carry PATH, process, or toolchain conclusions between them without measuring.

### 18.3. Paths with Spaces and Escape Syntax

In PowerShell:

```powershell
& 'C:\Program Files\Example\tool.exe' --version
```

In CMD:

```bat
"C:\Program Files\Example\tool.exe" --version
```

In Bash/WSL:

```bash
"/mnt/c/Program Files/Example/tool.exe" --version
```

The paths and tool in all three snippets are **illustrative only** and need not exist on disk. The goal is seeing that **quoting and pathnames depend on the shell**, rather than copying quotes into PATH entries or commands for another environment.

## 19. Windows Environment Variables Are Neither Filesystems Nor Security Tokens

Windows normally treats environment variable names **case-insensitively**, yet shell display syntax and APIs differ; Unix/WSL shells are normally **case-sensitive**.

```powershell
$env:DEMO_MODE = 'one'
$env:demo_mode
```

On Windows, both names normally access the same environment variable. On Linux/Bash, `DEMO_MODE` and `demo_mode` are two separate names. **Never write cross-platform scripts relying on Windows' automatic case folding.**

### 19.1. Empty Values, Missing Variables, and Default Values

In PowerShell, to read a potentially absent variable without guessing:

```powershell
$value = [Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')
if ($null -eq $value) {
    'DEMO_MODE is not present in this process'
} else {
    "DEMO_MODE is present: $value"
}
```

Depending on PowerShell version, assigning an empty string to `Env:` can behave differently; if distinguishing empty vs. unset matters, verify the exact **runtime and API**. In CMD, `set "NAME="` normally deletes the variable from CMD's environment.

### 19.2. Do Not Use the Environment as an Uncontrolled Secret Store

Environments may hold secrets injected by CI/launchers, yet diagnostic commands like `Get-ChildItem Env:` or `set` **print names and values in bulk** to console/logs. Never dump the full environment to tickets or public chat.

When debugging PATH issues, read only **the specific variables needed**; mask user paths or tokens in logs per policy. Environment variables are not an authorization boundary: a process can show `APP_ENV=prod` while its credentials lack production permissions.

## 20. Decision Flowchart: Process, User, or Startup Difference?

```text
Two windows receive different values
                  |
                  v
      Read Process in both windows
                  |
        +---------+----------+
        |                    |
   Different values     Identical values
        |                    |
        v                    v
 Check User/Machine       Check parser /
 and process creation     lookup / profile /
                          working directory
        |
    +---+--------------------+
    |                        |
 User/Machine also        Persistent matches
 differs across accounts  yet Process differs
    |                        |
    v                        v
 Identify account /       Stale parent snapshot?
 session / credentials    Startup hook overwrite?
                          Launcher/task override?
                                |
                                v
                      Test shell -NoProfile
                      / CMD /D + inspect
                      parent, PID, and timing
                                |
                                v
                       Fix the exact source,
                       spawn new process,
                       verify Process
```

### 20.1. Each Layer Answers Only Part of the Question

- `User/Machine`: which persistent source was stored?
- `Process`: what do commands in the **current** shell see?
- **Parent/launcher**: where was the environment passed from?
- **Startup profile/AutoRun**: did anything modify environment **after process creation**?
- **Command lookup**: which file or alias does `python`/`git` resolve to?
- **Working directory**: where do relative paths point?
- **Token/account**: whose resource permissions apply?

**Do not jump from "two PATHs differ" to "must edit the Registry"** before identifying which layer differs.

## 21. Playbook for Diagnosing Two Windows Without Editing Config

The goal is collecting **enough evidence to isolate the cause**, not dumping the entire Registry/environment onto the screen. Pick **one non-sensitive variable** such as `DEMO_MODE` or `APP_ENV`, and **one command** such as `python`/`git` to inspect.

### Step 1 — Record What Is Being Compared

In PowerShell A and B:

```powershell
"PID: $PID"
"PowerShell version: $($PSVersionTable.PSVersion)"
"PowerShell edition: $($PSVersionTable.PSEdition)"
"Working directory: $((Get-Location).Path)"
```

Note whether each window is Windows Terminal, PowerShell console, IDE terminal, or task runner; they are not equivalent.

### Step 2 — Compare Process, User, Machine

```powershell
$name = 'APP_ENV'

foreach ($scope in 'Process', 'User', 'Machine') {
    $value = [Environment]::GetEnvironmentVariable($name, $scope)
    '{0,-8} {1}' -f $scope, $value
}
```

**Use only variable names without secrets.** If a scope has no value, output may show a blank column; in reports, you can add a `<unset>` label.

### Step 3 — Check Which Command Resolves

```powershell
Get-Command git -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source, Definition

where.exe git
```

Results can differ due to aliases/functions. If `where.exe` reports not found, that does not mean PowerShell lacks a **same-named cmdlet/function**.

### Step 4 — Isolate Profile Effects

From a window permitted to spawn test processes:

```powershell
pwsh -NoProfile
```

Inside the child, re-run Steps 2–3, then:

```powershell
exit
```

If the machine only has Windows PowerShell 5.1, substitute `powershell.exe -NoProfile`. **Compare the same interpreter/version** when possible; switching between PowerShell 5.1 and 7+ simultaneously can also change command/module behavior.

### Step 5 — Check Parent and Config-Change Timing

If Process differs while User/Machine matches, check whether the parent app/IDE/Windows Terminal started before the persistent environment edit. **Do not start by killing Explorer**; save work and relaunch a terminal/IDE from a trusted environment source.

### Step 6 — Check the Actual Target Runtime

If the target is Task Scheduler, a CI service, a container, or an IDE task, verify **inside that exact runtime**. An interactive terminal using the same shell name does not prove a service receives the same PATH.

### Step 7 — Report Findings Precisely

```text
Observed:
  Window A Process APP_ENV=dev
  Window B Process APP_ENV=prod
  Both User APP_ENV=prod
  Both Machine APP_ENV=unset

Hypothesis:
  A inherited an older snapshot or was overwritten at startup.

Next verification:
  Compare A startup profile / parent and relaunch from updated parent.

Not concluded:
  Registry is corrupt.
```

Clearly separate **observations** from **hypotheses**; never state an unverified cause as fact.

## 22. Read-Only PowerShell Helper to Compare Scopes

The helper below reads only **operator-approved variable names**, avoiding dumping the whole environment:

```powershell
function Show-EnvironmentScope {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidatePattern('^[A-Za-z_][A-Za-z0-9_]*$')]
        [string[]] $Name
    )

    foreach ($item in $Name) {
        foreach ($scope in 'Process', 'User', 'Machine') {
            $value = [Environment]::GetEnvironmentVariable($item, $scope)

            [pscustomobject]@{
                PID   = $PID
                Name  = $item
                Scope = $scope
                Value = if ($null -eq $value) { '<unset>' } else { $value }
            }
        }
    }
}

Show-EnvironmentScope -Name DEMO_MODE,APP_ENV | Format-Table -AutoSize
```

- `[Environment]::GetEnvironmentVariable` here is **read-only**.
- `$PID` distinguishes processes, yet does not reveal the parent by itself.
- `ValidatePattern` validates name syntax, **not whether the variable holds secrets**.
- Review the name list before printing to consoles/logs.
- PATH can be long and expose internal details; avoid publishing the full string just to diagnose.

The helper runs inside the **current PowerShell**. It does not read another PID's environment remotely: run it in each window being compared, or use admin-approved inspection tools.

### 22.1. Controlled Difference Demo

In PowerShell A:

```powershell
$env:DEMO_MODE = 'A'
Show-EnvironmentScope -Name DEMO_MODE | Format-Table
```

In an independent PowerShell B:

```powershell
$env:DEMO_MODE = 'B'
Show-EnvironmentScope -Name DEMO_MODE | Format-Table
```

Two different Process values are **expected behavior**. Modifying only Process leaves User/Machine untouched by those two assignments.

### 22.2. Restoring the Demo Process Variable

If you are certain `DEMO_MODE` did not exist before the test, in the demo PowerShell you can remove it:

```powershell
Remove-Item Env:DEMO_MODE -ErrorAction SilentlyContinue
```

Do not delete variables that had prior values. If a variable existed beforehand, save and restore its original state; even better, test in a separate child PowerShell and then run `exit`.

## 23. Testing Environment Inheritance Without Writing to the Registry

Example using only a Process demo variable:

```powershell
$env:DEMO_INHERIT = 'value-from-parent'

# CMD spawned as a child of the current PowerShell.
cmd /D /C "echo CMD sees %DEMO_INHERIT%"

"PowerShell parent sees $env:DEMO_INHERIT"
```

Without launcher overrides, the child CMD normally sees the value set by the parent PowerShell. Try changing the value **inside the child**:

```powershell
$env:DEMO_INHERIT = 'parent'

cmd /D /C "set DEMO_INHERIT=child & set DEMO_INHERIT"

"PowerShell still sees $env:DEMO_INHERIT"
```

In the two-command CMD line, `set DEMO_INHERIT` on the second half **reads the live variable** at runtime, avoiding `%DEMO_INHERIT%` early-expansion pitfalls. The parent PowerShell stays unchanged because the two processes have separate environments.

### 23.1. Process Variables Do Not Act Backward in Time

A child already running before the parent changes `DEMO_INHERIT` does not auto-update. Children created afterward normally receive the value at creation time unless overridden by the launcher. No Machine PATH edit is needed to demonstrate this.

### 23.2. Startup Profiles Can Override Inherited Values

If a profile contains:

```powershell
# Example; no need to set for real:
$env:DEMO_INHERIT = 'profile-overridden'
```

a child PowerShell loading that profile can overwrite `DEMO_INHERIT=parent` after startup. `pwsh -NoProfile` isolates the startup-profile layer while **preserving environment passed from the parent**.

## 24. Verifying the True Root Cause Was Fixed

Do not stop as soon as `where.exe tool` returns something and call it done. Verify against **required postconditions**:

| Goal | Evidence needed |
| --- | --- |
| Two windows receive the same variable | Correct `Process` value in **both processes** |
| CLI picks the right executable | `Get-Command -All`/`where.exe`, path, and version verified |
| Persistent User config takes effect | User scope correct **and** a new process from an eligible launcher receives it |
| CMD and PowerShell stay consistent | Verified parser/aliases/functions/`PATHEXT` after comparing environments |
| IDE task runs properly | Re-ran the **actual task runner**, not just a terminal tab |
| Task Scheduler/CI runs properly | Real job reports expected status, tool path, and exit code per contract |
| Production service uses new config | Service restarted/reconfigured per procedure and verified at runtime |
| No unintended side effects | User/Machine untouched when only Process was needed |

### 24.1. Verifiable Root-Cause Report

```text
Issue:
  Integrated terminal resolves old tool; standalone PowerShell sees new.

Evidence:
  User PATH updated at 10:00.
  IDE parent started before 10:00.
  New standalone PowerShell from updated launcher resolves expected tool.

Action:
  Save work and restart IDE through approved workflow.

Validation:
  New IDE terminal Process PATH and Get-Command match expected tool.
```

Reporting this way prevents repeating "`setx` one more time" without evidence.

### 24.2. Never Treat UI Labels as Proof

A tab named `PowerShell 7`, a colorful prompt, or an IDE status bar saying `venv` can merely be a theme or launcher label. Verify the interpreter path, `$PSVersionTable`, Process environment, command path, and runtime **where the task will actually execute**.

### 24.3. Diagnosis Does Not Mean Executing Arbitrary Binaries

Even `python --version` or `git --version` **executes a program** from PATH. On production machines with untrusted PATHs, inspect the binary source first. Never elevate privileges, kill processes, edit the Registry, restart services, or alter persistent PATH without authorization and a confirmed root cause.

## 25. Symptom-Based Diagnostic Reference Table

| Symptom | First possibilities to check | How to distinguish |
| --- | --- | --- |
| One window has `APP_ENV=dev`, another `prod` | Process snapshot/parent/startup profile | Compare Process/User/Machine and `-NoProfile` |
| Edited User PATH yet old PowerShell doesn't change | Processes do not auto-refresh | Spawn new process from an updated parent |
| New Windows Terminal tab still sees old PATH | Terminal/broker/IDE parent still running | Exit the right app and relaunch controllably |
| CMD resolves `python` yet PowerShell runs another command | Alias/function/cmdlet/`PATHEXT` | `Get-Command -All` and `where.exe` |
| `where.exe python` points to `WindowsApps` | App Execution Alias/stub | Verify source and toolchain |
| Both processes share PATH yet versions differ | Command picked from function/alias or relative path | Check command type and resolved path |
| PowerShell 5.1 differs from PowerShell 7 | Different profiles/modules/runtimes | `$PSVersionTable` and `$PROFILE` |
| PowerShell `-NoProfile` differs from normal session | Profile modifies env or commands | Inspect loaded profile scripts |
| CMD `/D` differs from normal CMD | AutoRun | Inspect AutoRun configuration |
| `%DEMO%` prints old value inside a block | CMD early expansion | Test `!DEMO!` in a delayed-expansion demo |
| Elevated terminal differs from standard terminal | Account/token/parent/profile | `whoami`, user scope, process env |
| IDE integrated terminal differs from standalone | IDE opened from stale env or task overrides | Inspect parent/launch config |
| Task Scheduler cannot find `git` | Account, PATH, Start in, or launcher | Inspect the task's own runtime |
| Windows Service still uses old settings | Service running with stale environment | Authorized service management/restart procedure |
| WSL Bash sees Linux paths unlike CMD | Two environment models and path semantics | `echo "$PATH"` in WSL vs. `echo %PATH%` |
| Git Bash differs from WSL despite sharing `$` | Different runtime/translation/toolchain | `command -v` inside each shell |
| App reports access denied despite right PATH | File permissions/credentials/token differ | Identity, ACLs, and executable source |
| Window A gets new value after signing back in | Old session/parent snapshot | Compare Process before and after sign-in |

### 25.1. Recommended Investigation Order

1. **Right window and interpreter?** Record PID/shell version; don't trust titles.
2. **Right variable inspected?** Compare `Process` first, for only a few permitted names.
3. **What is User/Machine config?** Read only, without editing yet.
4. **Where did the process originate?** Parent, session, timestamp, launcher.
5. **Does startup overwrite it?** `-NoProfile`/`/D` in a test process.
6. **If a command fails, what resolves?** Alias/function/application/path/`PATHEXT`.
7. **Are accounts/privileges different?** UAC, runas, service user.
8. **Is WSL/MSYS/a runner involved?** Adjust env model to the platform.
9. **Root cause confirmed?** Fix the exact layer rather than editing Machine PATH indiscriminately.
10. **Postconditions met?** Re-verify inside the recreated real process/job.

### 25.2. What Should an Incident Report Never Do?

Never paste full `Get-ChildItem Env:` or `set` output into forums/tickets: environments can contain secrets. Never expose full PATH if it contains sensitive internal paths. Never ask others to run `setx PATH ...`, `reg delete`, or elevate privileges merely to test a hypothesis. Provide **sanitized minimal observations** and reproduction steps.

## 26. Practice Exercises and Answers

**Rule:** Initial exercises use read-only commands or `DEMO_*` Process-scoped variables, ideally run in a separate test window/child PowerShell. Exercises involving the Registry, system PATH, services, or Administrator accounts are for **analysis only** and do not require executing administrative changes.

### Exercise A — Two PowerShells with Different Process Values

In A:

```powershell
$env:DEMO_MODE = 'A'
```

In B:

```powershell
$env:DEMO_MODE = 'B'
```

**Answer:** Both windows have separate environment blocks. Assigning `$env:` leaves persistent User/Machine untouched. Two processes on the same machine holding different values is normal.

### Exercise B — Child Inherits Parent Value

```powershell
$env:DEMO_MODE = 'parent'
cmd /D /C "echo %DEMO_MODE%"
```

**Answer:** The child CMD normally receives `parent` from the PowerShell process that created it if the launcher supplies no custom block. No persistent User/Machine lookup is required to see this value.

### Exercise C — Does Child Changing a Variable Change Parent?

```powershell
$env:DEMO_MODE = 'parent'
cmd /D /C "set DEMO_MODE=child & set DEMO_MODE"
"Parent=$env:DEMO_MODE"
```

**Answer:** The child CMD prints `DEMO_MODE=child`, while the parent PowerShell keeps `parent`. Environment edits in a child do not sync back upward to the parent.

### Exercise D — `setx` vs. `set`

You run `setx DEMO_MODE dev` and immediately run `echo %DEMO_MODE%` in the same CMD.

**Answer:** `setx` writes persistent settings for future processes/sessions per Windows mechanisms; the current CMD may retain its old value. `set` modifies only the current process. No need to actually run `setx` to prove this lesson point.

### Exercise E — New User Value Yet Old Process Value

User scope has `APP_ENV=prod`, while an open PowerShell has `APP_ENV=dev`.

**Answer:** Either the shell started before User scope changed, or a parent/profile overrode it. Compare parent/timestamps and `-NoProfile`; there is **no evidence of Registry corruption**.

### Exercise F — Opening a New Tab Still Sees Old PATH

You close the PowerShell tab while the **Windows Terminal app** stays open, then open a new tab and still see the old PATH.

**Answer:** The process/launcher spawning the new tab may still hold an old snapshot. When authorized and work is saved, exit Terminal completely and relaunch from an updated source; measure Process PATH rather than trusting the UI.

### Exercise G — `where` in PowerShell

```powershell
where python
where.exe python
```

**Answer:** `where` can be an alias for `Where-Object`, not Windows `where.exe`. Invoke `where.exe` explicitly to locate applications and `Get-Command -All` to see full PowerShell resolution.

### Exercise H — Identical PATH Yet Command Yields Different Outcomes

PowerShell has a `git` function in its profile, whereas CMD has only `git.exe` on PATH.

**Answer:** `git` in PowerShell can resolve to the function ahead of the executable; CMD lacks that function. Check `Get-Command git -All`/`where.exe git` rather than comparing PATH strings alone.

### Exercise I — What Is `PATHEXT`?

```bat
echo %PATHEXT%
```

**Answer:** `PATHEXT` helps CMD determine executable extensions when a user invokes a name without an extension. Ordering/values can determine whether `tool.cmd` or `tool.exe` is chosen.

### Exercise J — CMD Block Reads Stale Value

```bat
set "DEMO_COUNT=old"
(
  set "DEMO_COUNT=new"
  echo %DEMO_COUNT%
)
```

**Answer:** CMD can expand `%DEMO_COUNT%` when parsing the entire block, thus printing `old`. That is **expansion timing**, not the process environment reverting between lines.

### Exercise K — What Does Delayed Expansion Fix?

```bat
setlocal EnableDelayedExpansion
set "DEMO_COUNT=old"
(
  set "DEMO_COUNT=new"
  echo !DEMO_COUNT!
)
endlocal
```

**Answer:** Inside the block, `!DEMO_COUNT!` prints `new` thanks to delayed expansion. Data containing `!` characters must be handled carefully because it can be altered.

### Exercise L — Does `SETLOCAL` Write User Settings?

A batch file uses `setlocal`, `set "DEMO_MODE=inner"`, and `endlocal`.

**Answer:** No. It is CMD/batch's environment scoping mechanism. It does not write persistent User/Machine environments and does not roll back files/Registry altered by other commands.

### Exercise M — What Does PowerShell `-NoProfile` Help Confirm?

PowerShell has a profile setting `$env:APP_ENV='test'`. A `pwsh -NoProfile` session receives `APP_ENV=dev`.

**Answer:** A profile can override values inherited from the parent. `-NoProfile` does not clear the environment, yet isolates one startup-hook layer. Compare the same version/host for a fair comparison.

### Exercise N — CMD `/D` Differs from Normal CMD

A command run in `cmd /D /C` no longer prints a banner and `DEMO_MODE` holds a different value.

**Answer:** Suspect CMD AutoRun printed the banner or set the variable. Inspect AutoRun settings with proper permissions without immediately deleting Registry keys.

### Exercise O — Should Administrator Automatically Have the Right PATH?

You run a tool as Administrator and see a different PATH than a standard user.

**Answer:** Account, parent, process creation time, or profile may differ. Elevation is not a standard fix for command lookup; determine the real identity and runtime first.

### Exercise P — VS Code Opened Before Editing User PATH

A user edits PATH and opens a new integrated terminal, yet the CLI still selects the old version.

**Answer:** The parent IDE may hold an old environment or terminal/task config may override it. Save work, restart the IDE per procedure, and verify inside the actual terminal/task.

### Exercise Q — Which Directory Does Task Scheduler Run From?

A task runs `C:\Tools\report.cmd` yet the script accesses `.\settings.json`.

**Answer:** `.\settings.json` resolves against the task process's working directory, not automatically the script's directory. Set "Start in" or use explicit config paths.

### Exercise R — Does a Windows Service Read `~/.bashrc`?

A service runs Python on Windows yet an administrator edited a PowerShell profile to change PATH.

**Answer:** Services have no reason to automatically read personal PowerShell profiles. Provide PATH/config via the service manager/runner and restart per procedure rather than relying on dotfiles.

### Exercise S — Does WSL Share Windows PATH?

In PowerShell `$env:PATH` has `C:\Tools`; in WSL Bash `$PATH` lacks the corresponding folder.

**Answer:** WSL uses Linux environment/path semantics with its own interop/config. Do not assume Windows User PATH values auto-sync into all WSL sessions.

### Exercise T — Git Bash and WSL Both Show `$`

Both show `$` prompts, yet `command -v python` returns different results.

**Answer:** They are two different runtimes/toolchains: one is Git Bash/MSYS on Windows, the other is Linux inside WSL. Matching prompts do not make PATH or executables identical.

### Exercise U — `WindowsApps` in Python Lookup Output

`where.exe python` finds a `WindowsApps` entry before the project's Python venv.

**Answer:** An App Execution Alias/stub or PATH ordering likely prioritizes that entry. Verify the real executable and version instead of rushing to edit global Machine PATH.

### Exercise V — Variable Names Differing in Case

On Windows, `$env:DEMO_MODE` and `$env:demo_mode` normally read the same value.

**Answer:** Windows environment names are normally case-insensitive; Bash on Linux/WSL is normally case-sensitive. Cross-platform scripts should use consistent casing and be tested on each target OS.

### Exercise W — Is a Missing Variable Identical to an Empty String?

In PowerShell, `[Environment]::GetEnvironmentVariable('DEMO_UNKNOWN','Process')` returns `$null`.

**Answer:** That indicates the variable is unset per that API. Never equate unset with an empty string when logic requires distinguishing them. Empty-string assignment semantics in `Env:` also depend on PowerShell version.

### Exercise X — Is Viewing All Environment Variables Safe to Share?

A colleague suggests running `Get-ChildItem Env:` and posting the full output to a public ticket.

**Answer:** No. Environments can contain access tokens, credentials, or internal paths. Extract only permitted variable names and mask sensitive values.

### Exercise Y — Is `setx PATH` a Quick Fix?

A machine has a long User PATH, and a learner wants to run `setx PATH "C:\Tool;%PATH%"`.

**Answer:** Risks overwriting/truncating/duplicating and unintended expansion; nor does it immediately update the current process. Manage PATH using proper sources, backups, scope separation, and real tool verification.

### Exercise Z — Process PATH Differs from User/Machine PATH

Both User PATH and Machine PATH look right, yet Process PATH still differs.

**Answer:** Process value is the effective environment at runtime. It may be built from multiple sources, inherited from a parent, and modified by profiles/toolchains. Never concatenate strings manually expecting an exact Process match.

### Exercise AA — Path Containing Spaces

```powershell
& 'C:\Program Files\Example\tool.exe' --version
```

**Answer:** In PowerShell, `&` invokes the quoted path as a command. This is a syntax example; the file need not exist. Never drop quotes when paths contain spaces.

### Exercise AB — Exit Status Is Not Environment State

```powershell
where.exe nonexistent-example-tool
$LASTEXITCODE
```

**Answer:** `$LASTEXITCODE` reflects the return code of the native program just executed; nonzero does not mean `PATH` is missing, only that the search utility did not find the target per applicable rules.

### Exercise AC — Why Not Edit the Registry Right Away?

Two terminals have different PATHs, and someone concludes `HKCU\Environment\Path` must be deleted.

**Answer:** Insufficient evidence. An old process or profile overwrite may be responsible; deleting persistent Registry values can break other apps. Compare Process/User/Machine and parents first, then fix the verified source.

### Exercise AD — What to Verify After Fixing?

You restart the IDE after fixing PATH. The integrated terminal now finds `python`, yet the build task still fails.

**Answer:** Inspect the **task runner itself**: shell/interpreter, executable path/version, environment, working directory, and exit code. Success in a terminal tab does not prove the task uses the same runtime.

## 27. Real-World Scenarios: Picking the Least-Disruptive Solution

### 27.1. Dev Just Installed Git; Old CMD Doesn't See It

**Observation:** `where.exe git` in the old CMD finds nothing, yet the new User PATH contains Git's directory and a new CMD from an updated parent finds it.

**Solution:** Close that old CMD or relaunch the parent app if needed; do not write PATH again. Verify `where.exe git` and version when the executable is trusted.

### 27.2. IDE Terminal Differs from Standalone PowerShell

**Observation:** IDE opened in the morning; User PATH was updated in the afternoon. A new standalone PowerShell finds the executable, while the integrated terminal still gets the old version.

**Solution:** Compare the IDE terminal's env with the new process, save work, and restart the IDE via an approved workflow. If tasks/debugging still differ, inspect dedicated terminal/task environment settings.

### 27.3. PowerShell Runs `gco` Yet CMD Doesn't Understand It

**Observation:** `Get-Command gco` reveals an alias/function defined in the profile, whereas CMD has no idea what `gco` is.

**Solution:** This is not a PATH bug. Invoke the Git executable with explicit arguments in scripts, or organize supported toolchain APIs; never try forcing CMD to load a PowerShell alias.

### 27.4. CI Agent Still Uses Old Tool After Editing Machine PATH

**Observation:** The runner runs as a Windows Service; a new admin console session uses the new tool, yet CI jobs keep picking the old tool.

**Solution:** Evaluate the **agent service's** environment, job toolchain settings, and approved restart procedures; never kill production agents without authorization/a change window.

### 27.5. Python in WSL Differs from Python on Windows Host

**Observation:** `command -v python3` in WSL points to `/usr/bin/python3`, while `Get-Command python` in PowerShell points to a Windows path.

**Solution:** Pin the interpreter and dependencies to the project's target execution environment; do not expect Windows and Linux PATHs to match or editing one side to fix the other.

## 28. Self-Check Questions

1. **Must two terminals on the same machine receive the same environment?** No. Each process has its own environment block.
2. **Where does a child process's environment normally come from?** From a copy provided by its parent/launcher at creation time.
3. **If a child modifies a variable, does the parent automatically change?** No.
4. **What is User Environment?** Persistent configuration tied to a user account, used to build environments for eligible processes/sessions.
5. **What is Machine Environment?** Machine-wide persistent configuration.
6. **How does Process Environment differ from User/Machine?** It is the **active** value inside the current process, which may have been inherited or modified.
7. **Which scope does editing `$env:NAME` in PowerShell affect?** The current PowerShell process.
8. **Does `set NAME=value` in CMD write to the User Registry?** No.
9. **Does `setx NAME value` immediately update the running CMD?** Do not expect it to; it mainly writes persistent config for future processes.
10. **What requires caution with `setx /M`?** Edits persistent Machine scope, usually requires elevated privileges, and has broad impact.
11. **After changing User PATH, closing a tab, and opening a new tab, why is it still old?** The parent Terminal/IDE/broker may still hold an old snapshot.
12. **Does `WM_SETTINGCHANGE` automatically update every running process's environment?** No guarantee; inspect Process directly.
13. **Is Windows Terminal a shell parser?** No; it is a terminal host app that can run CMD/PowerShell/WSL.
14. **Can two tabs both named PowerShell run different versions?** Yes; `powershell.exe` and `pwsh.exe` are different runtimes.
15. **What does `$PID` indicate in PowerShell?** The PID of the current PowerShell process.
16. **Does knowing the PID guarantee knowing the parent and environment?** No; inspect the process tree and launcher appropriately.
17. **Can process creation supply a custom environment block?** Yes, so a child does not always copy its parent verbatim.
18. **How do you read Process, User, and Machine in PowerShell?** `[Environment]::GetEnvironmentVariable(name, scope)`.
19. **Why can Process PATH still be wrong when User PATH is right?** Possible stale inherited snapshot, profile, or launcher override.
20. **Should you manually concatenate User PATH + Machine PATH to determine Process PATH?** No; read the process's actual effective environment.
21. **What does `Get-Command -All` show?** All commands PowerShell finds, covering multiple command types and applications.
22. **Why does `where.exe` differ from `where` in PowerShell?** `where` is normally an alias for `Where-Object`, whereas `where.exe` is a Windows executable.
23. **What is `PATHEXT` used for in CMD?** Specifies extensions tried during CMD's executable lookup.
24. **Does PowerShell pick executables from the current directory just like CMD?** Not completely; PowerShell normally requires an explicit path like `.\tool.exe`.
25. **What does `WindowsApps` in `where.exe python` output suggest?** Likely an App Execution Alias/stub; verify the actual interpreter.
26. **Can a PowerShell alias make the same PATH run a different command?** Yes.
27. **What does `pwsh -NoProfile` help isolate?** Skips PowerShell startup profiles while preserving inherited environment.
28. **Do PowerShell 5.1 and 7+ necessarily share the same profile path?** No.
29. **What is CMD `/D` used for?** Disables CMD AutoRun for that invocation.
30. **Can `%VAR%` in a CMD block display an old value?** Yes, due to expansion timing.
31. **Which syntax does delayed expansion use?** `!VAR!` when delayed expansion is enabled.
32. **Why does delayed expansion require care with data?** Content containing `!` may be altered unexpectedly.
33. **Do `SETLOCAL`/`ENDLOCAL` write persistent environments?** No; they control batch environment scope.
34. **Does an Administrator window always use a different User PATH?** No; check the actual account/token/launcher.
35. **Does Task Scheduler take its working directory from wherever you opened CMD?** Cannot assume that; check the task action and "Start in".
36. **Does a Windows Service automatically read the signed-in user's PowerShell profile?** Not by default.
37. **Does WSL Bash use the same PATH syntax as Windows?** No; Linux PATH normally uses `:` and different path formats.
38. **Is Git Bash the same as WSL?** No; runtimes and path translation differ.
39. **Are Windows environment names case-sensitive like Linux Bash?** Normally no; cross-platform scripts should use consistent names.
40. **Should you post full `Get-ChildItem Env:` output to tickets?** No; it can leak secrets and internal paths.
41. **Does having identical Process PATHs prove the exact same binary runs?** No; functions, aliases, extensions, and command lookup still matter.
42. **What does a nonzero return from `where.exe` indicate?** Exit code of the search utility, not the target program.
43. **Why not edit Machine PATH immediately when two windows differ?** The cause may be a process snapshot/profile/launcher, and Machine PATH edits have broad impact.
44. **What confirms a CI issue is actually fixed?** Re-running the **real job/runner** with the right interpreter, tool path, and expected results.
45. **What is the most important takeaway?** Diagnose by layer: Process → persistent User/Machine → parent/launcher → startup profiles/AutoRun → command lookup → actual runtime, then fix the exact source and re-verify.

## 29. Controlled Diagnostic and Remediation Checklist

### 29.1. Observe Before Editing

- [ ] Do I know whether the window runs CMD, Windows PowerShell, PowerShell 7, WSL, or Git Bash?
- [ ] Have I recognized Windows Terminal as a **host**, not a shell parser?
- [ ] Have I recorded PID, shell version, and working directory for each window?
- [ ] Have I picked **non-sensitive** variable names for comparison?
- [ ] Have I read `Process` in **each process**, not just User/Machine?
- [ ] Have I distinguished persistent User and Machine sources from the active environment?
- [ ] Have I checked account, UAC, session, and privileges when two processes differ?
- [ ] Have I identified the parent/launcher if a stale environment snapshot is suspected?
- [ ] Have I checked timestamps of persistent edits vs. process creation times?
- [ ] Have I checked whether startup profiles/AutoRun overwrite values?

### 29.2. Identify Command Lookup and PATH

- [ ] Have I checked `Get-Command -All` alongside `where.exe` in PowerShell?
- [ ] Do I remember `where` in PowerShell can be an alias for `Where-Object`?
- [ ] Have I checked `PATHEXT` and how CMD resolves extensionless executables?
- [ ] Have I ruled out aliases/functions/cmdlets shadowing executable names?
- [ ] Have I checked App Execution Aliases, shims, venvs, or version managers for Python/Node/Git?
- [ ] Have I distinguished `.\tool.exe` in PowerShell from CMD's executable lookup?
- [ ] Have I verified the actual tool path and version, not just PATH text?
- [ ] Have I verified PATH entries do not put folders writable by untrusted users in priority positions?
- [ ] Do I understand WSL/Git Bash PATH is not a literal copy of Windows PATH?

### 29.3. Fix and Verify at the Exact Scope

- [ ] Have I distinguished Process `set`/`$env:` from persistent `setx`/User/Machine?
- [ ] Did I avoid editing Machine/User PATH just to get one build process working?
- [ ] Did I avoid blindly copying via `setx PATH` risking overwrite/truncation?
- [ ] Do I have backups/change control before any persistent environment edit?
- [ ] Did I avoid killing Explorer, terminals, IDEs, or services with unsaved work?
- [ ] If relaunching, did I exit the right parent app via safe procedures?
- [ ] Did I test `pwsh -NoProfile`/`powershell.exe -NoProfile` or CMD `/D` when isolating startup?
- [ ] Did I verify the new value in a **recreated** process rather than only inspecting the Registry?
- [ ] Did I re-run the **actual** task, service, CI job, or IDE task needing the result?
- [ ] Did I separate environment differences from parser/quoting errors?
- [ ] Did I refrain from exposing tokens, passwords, or the entire environment in logs/tickets?
- [ ] Have I documented the root cause, evidence, and verification steps rather than just "opened a new tab"?

**Takeaway:** Every CMD/PowerShell/WSL window is a process/runtime context that may originate from **different parents, logon sessions, and startup configurations**. Windows Terminal is merely a host, while User/Machine Environment is a persistent source for future processes; the value in **Process** is what the running shell actually uses. `set` or `$env:` modifies the current process, whereas `setx` and User/Machine APIs modify persistent configuration sources via their own mechanisms. When two terminals differ, **compare Process → User/Machine → parent/launcher → startup profile/AutoRun → PATH and command lookup → actual runtime**, then fix the exact right layer and verify. Never elevate privileges, rewrite the entire PATH, or restart services merely to mask an unexplained discrepancy.
