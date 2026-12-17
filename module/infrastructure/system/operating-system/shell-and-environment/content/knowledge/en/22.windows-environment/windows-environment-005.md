# Impact of Changes on Already-Running Applications

## 1. Why Does an Application Still Report Command Not Found Right After Editing PATH?

A common scenario on Windows:

1. You install a command-line tool and add its directory to **PATH** in the **Environment Variables** UI.
2. In a PowerShell or CMD window opened earlier, you run the tool's name and get a not-found error.
3. You open another shell window and the command works; or even the new window still fails to pick up the change if it was launched from a parent application holding the old environment.

This is not necessarily an installation failure. The core reason is that **environment variables in Windows exist across multiple scopes**. Each process has its own **environment block**, normally created from the parent process's environment at the time the child process is created. Changing a value stored at User or Machine level **does not automatically overwrite the environment of every running process**.

Conceptual illustration:

~~~text
10:00  Explorer/launcher  [PATH version A]
             |
             +-- Old PowerShell        [PATH version A]
             |       +-- child.exe     [inherits A if not overridden]
             |
10:05  Update User/Machine PATH to version B
             |
             +-- Old PowerShell        [may still hold A]
             |       +-- new.exe       [may still inherit A]
             |
10:10  Launcher refreshed environment [PATH version B]
             |
             +-- New PowerShell        [inherits B]
~~~

The diagram shows only one **possible scenario**. Windows does not guarantee that every launcher will refresh its environment after a Registry change. **Which parent process** opens the new window is what matters; the phrase "new window" by itself does not guarantee new variables.

This lesson belongs to the **Windows Environment** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module aims to master shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, and exit codes; practice scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, verifiable automation. This lesson focuses on the question: **how does an environment change affect already-running applications, future applications, and processes launched afterward?**

**After this lesson, you will be able to:**

- Distinguish the **Process**, **User**, and **Machine** scopes of Windows environment variables.
- Explain why running applications usually **do not automatically pick up** a new PATH variable.
- Predict whether a child process will inherit the old or new environment based on the **actual launcher**.
- Use PowerShell and CMD to inspect and modify **Process scope**, experimenting without causing permanent changes.
- Understand the Registry, <code>WM_SETTINGCHANGE</code> notifications, Explorer, Windows Terminal, services, and schedulers.
- Distinguish updating the environment from an application **re-reading config files** or self-reloading.
- Choose the appropriate remedy: edit the current shell's environment, spawn a new process, restart the launcher, or restart a service when needed.
- Verify PATH, command lookup, quoting, and exit codes without corrupting machine configuration.

## 2. Environment Block: Each Process's Own Snapshot

On Windows, a process has a set of **variable name → value** pairs, for example:

~~~text
TEMP=C:\Users\Example\AppData\Local\Temp
USERPROFILE=C:\Users\Example
PATH=C:\Windows\System32;C:\Windows;C:\Tools
MY_APP_MODE=development
~~~

These values are **illustrative only**, not the standard PATH on every machine. A process created by an API such as <code>CreateProcess</code> normally receives an environment block **copied from the process that created it**, unless the caller passes a custom-built block or uses another launch mechanism.

Therefore:

- Process A may have <code>MY_APP_MODE=old</code>.
- Process B spawned later from A may inherit <code>old</code>.
- Process C launched from a different launcher may have <code>MY_APP_MODE=new</code>.
- All three coexist on **one Windows machine under the same account**.

There is no single "live running environment variable table" that every process automatically syncs with in real time.

### 2.1. Configuration Levels and Processes Are Not the Same Thing

| Scope | Where stored / how to think of it | Who normally sees the change? |
| --- | --- | --- |
| **Process** | Environment block of the **current process** | That process and children created afterward if inherited |
| **User** | Persistent environment config of a **user account**; on Windows normally managed via Registry | Environments constructed/refreshed from user config after the change |
| **Machine** | Persistent environment config at the **machine** level; usually requires elevated privileges to edit | Environments constructed/refreshed using machine config |
| **Custom child** | Environment constructed/passed by a launcher to a child | Only that child and eligible descendants |
| **Application config** | App-specific file/Registry/settings | Depends on whether the app reloads; **distinct from environment block** |

A Process variable can share the same name as a User or Machine variable yet hold a **different value**. When inspecting a value from a shell, you normally see **the value inside that shell's environment**, not the result of a live Registry query.

### 2.2. Environment Is Inherited at Child Creation Time

~~~mermaid
flowchart TD
    A["Parent PowerShell: MY_MODE=old"] -->|"Creates child #1"| B["Child #1 receives old"]
    A -->|"Parent changes MY_MODE=new"| C["Parent PowerShell now has new"]
    C -->|"Creates child #2"| D["Child #2 receives new"]
    B --> E["Child #1 normally still has old"]
    D --> F["Child #2 uses new"]
~~~

This is the **default case when a launcher lets children inherit its environment**. A launcher may pass a custom environment, or a child may modify its own environment after startup; in such cases values can differ from the diagram.

### 2.3. What Does Not Propagate Automatically?

- A child editing its environment variable **does not automatically change** its parent's environment.
- A parent editing its own variable **does not automatically alter** a child **already created earlier**.
- Updating User/Machine in the Registry **does not automatically rewrite** the environment of every living process.
- Merely closing a tab and opening a new tab **is not guaranteed** to pick up new variables if the app managing tabs still holds the old environment.

**Core principle:** the parent–child relationship describes the **initialization/inheritance** path, not a bidirectional synchronization channel afterward.

## 3. Seen from PowerShell: Three Distinct Scopes

PowerShell on Windows has two common ways to work with environment variables:

1. The <code>Env:</code> provider (e.g., <code>$env:MY_VAR</code>) to read/change the **current PowerShell process's** environment.
2. The .NET <code>[Environment]</code> API with <code>EnvironmentVariableTarget</code> values <code>Process</code>, <code>User</code>, and <code>Machine</code> to operate on a requested scope.

### 3.1. Reading the Running Process Environment

~~~powershell
$env:Path

Get-Item Env:Path

[Environment]::GetEnvironmentVariable('Path', 'Process')
~~~

These commands inspect the PATH value **in the current PowerShell**. Windows normally treats environment variable names **case-insensitively**, so <code>Path</code> and <code>PATH</code> usually refer to the same variable on Windows. Do not assume that applies identically on Linux, macOS, or Bash.

To avoid printing a very long PATH or internal info into shared logs, test a small exercise variable instead of dumping the entire environment.

### 3.2. Reading User and Machine Configuration

~~~powershell
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
~~~

These statements query values by **User** or **Machine** target on Windows, which may differ from the Process value. Do not manually concatenate them and claim you have reproduced Process PATH exactly:

- The process's environment may have been customized by its launcher.
- Variables may be expanded/processed according to Registry value types and OS rules.
- User and Machine PATH are normally merged when building an environment, yet the **exact rules and actual components** depend on the launcher/account.
- Apps or shells may have added their own directories after startup.

### 3.3. Changing a Value in the Current PowerShell

~~~powershell
$env:LESSON_WIN_ENV = 'alpha'
Write-Output "Current process: $env:LESSON_WIN_ENV"

[Environment]::SetEnvironmentVariable(
    'LESSON_WIN_ENV',
    'beta',
    'Process'
)

Write-Output "After process change: $env:LESSON_WIN_ENV"

Remove-Item Env:LESSON_WIN_ENV
~~~

This experiment modifies only the **current PowerShell process**; it does not create persistent User/Machine configuration. Exiting or removing the variable in this same session does not touch the User/Machine Registry.

If <code>LESSON_WIN_ENV</code> existed beforehand, you should **save and restore its original value** instead of deleting it; later practice sections use dedicated names and existence checks to reduce collision risk.

### 3.4. Setting User/Machine Is a Persistent Change

~~~powershell
# API illustration only; DO NOT run unless you intentionally want to change config:
# [Environment]::SetEnvironmentVariable('MY_TOOL_HOME', 'C:\Tools', 'User')
# [Environment]::SetEnvironmentVariable('MY_TOOL_HOME', 'C:\Tools', 'Machine')
~~~

- Target <code>User</code> updates the account's persistent configuration on Windows.
- Target <code>Machine</code> updates system-wide persistent configuration and usually requires administrative privileges.
- **There is no promise** that already-open PowerShell windows will immediately update <code>$env:MY_TOOL_HOME</code>.
- You must understand the **environment notification/refresh mechanism** and how launchers spawn new children.

Persistent edits should not be made casually in exercises. In particular, avoid modifying Machine PATH on a work machine solely to demonstrate inheritance.

## 4. Where Does Windows Store Persistent Environment Configuration?

Windows normally stores many environment variable settings in Registry locations such as:

~~~text
User:
  HKEY_CURRENT_USER\Environment

Machine:
  HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment
~~~

These are **common configuration locations on Windows**, not where every process reads on each variable access. Windows also has environment values originating from sessions, profiles, or launchers; the Registry locations listed above **do not describe the entirety** of an actual process's environment.

### 4.1. Distinguishing Stored Config from the Active Copy

~~~mermaid
flowchart LR
    U["User configuration"] --> B["Launcher / OS builds environment"]
    M["Machine configuration"] --> B
    X["Custom variables added by launcher"] --> B
    B --> P["Process A environment block"]
    P -->|"Spawn with inheritance"| C["Child B environment block"]
    U -.->|"Subsequent User edit"| N["New persistent configuration"]
    N -.->|"Does not auto-update old processes"| P
~~~

If you edit User PATH, the persistent config changes right away, yet the running PowerShell process still retains its own process PATH. **Changing stored configuration and changing a process's environment are two separate operations.**

### 4.2. Do Not Edit Registry PATH with Naive String Concatenation

An existing PATH may contain vital system entries, part User and part Machine. Overwriting the whole PATH with a new string can prevent applications from finding executables, system utilities, or build tools.

If you must update persistent PATH in real work:

1. Decide whether to edit **User** or **Machine**.
2. Read and back up the **exact scope** before making changes.
3. Normalize path segments and avoid adding duplicates.
4. Never remove entries you do not own.
5. Apply the change according to policy and appropriate privileges.
6. Verify in **a new process started by the right launcher** instead of only looking at the old shell.
7. Have a rollback path and clearly communicate which apps/services must be restarted.

**Do not** use exercises in this chapter to overwrite real Registry PATH.

## 5. Do User/Machine Changes Take Effect Immediately in Running Apps?

**Normally no.** A running process keeps its own environment block. If the app calls an API to read an environment variable from **its own process** environment, it normally gets the current value in that block — not automatically seeing Registry edits made by another process.

There are important exceptions that must be named accurately:

- **Apps that actively watch/poll the Registry** or re-read their own config: they **may** update internal settings without restarting.
- **Apps that handle change notifications** and proactively refresh configuration or environment: results depend on app design.
- **Apps that modify their own environment** via API: subsequent environment reads inside the process may see the new value, though already-cached config may not change.
- **New processes spawned from a launcher that refreshed its environment**: they can receive the new value normally.
- **New processes from an unrefreshed launcher**: may still carry old values.

Do not call any of these "Windows automatically synchronizes environment variables." These are **specific behaviors of the application, launcher, or process-creation system**.

### 5.1. Does the Application Read Variables Once or Repeatedly?

Suppose a service does:

~~~text
Startup:
  appLogDir = getenv("MY_APP_LOG_DIR")
  open log file at appLogDir

Runtime:
  every 1 second append log to the already-open file
~~~

Even if that process's <code>MY_APP_LOG_DIR</code> variable is later updated, the **already-open** log file will not automatically move to the new directory. The application needs explicit logic to close/reopen files or reload config.

Therefore, distinguish:

- **The process's current environment value.**
- **Configuration already read and cached by the app.**
- **Already-open resources** (files, sockets, handles).
- **Persistent configuration values** in User/Machine.

Changing one of the four layers does not mean the other three automatically change.

### 5.2. Changing Files on Disk Is a Different Story

You can edit a config file while an application is running; that changes only data **on disk**. The app may re-read the file on each operation, use a file watcher, or keep cached contents until restart.

This lesson focuses on the environment, yet the reasoning rule is the same: before concluding "the change takes effect immediately," know **where and when the application reads its data**.

## 6. `WM_SETTINGCHANGE`: Change Notification Is Not System-Wide Synchronization

When User/Machine environment configuration is modified through appropriate Windows mechanisms, the system or update tool may broadcast a **<code>WM_SETTINGCHANGE</code>** notification to windows so apps know certain system settings changed. For environment changes, the notification typically uses <code>lParam</code> carrying the string <code>Environment</code>.

~~~mermaid
flowchart LR
    A["Tool modifies User/Machine config"] --> B["Registry configuration changes"]
    A --> C["May notify WM_SETTINGCHANGE / Environment"]
    C --> D["App or launcher with message loop"]
    D --> E{"Does app handle it?"}
    E -->|Yes| F["May reload config / refresh state"]
    E -->|No| G["Keeps active state"]
    B -.->|"Does not auto-replace"| H["Environment block of all old processes"]
~~~

**Key limitations:**

- <code>WM_SETTINGCHANGE</code> is only a **notification**; it does not copy new values into every process's environment block.
- Not every process has a **window/message loop**, especially console processes, background workers, and Windows services.
- Receiving the notification **does not force** an application to update PATH/environment: handling logic is required.
- A tool editing variables may update the Registry **without broadcasting the proper notification**, or the notification may not reach every intended target.
- Even if a launcher refreshes, child processes **already created earlier** still do not change automatically.

Therefore, the claim "Windows broadcasts so every app immediately receives the new PATH" is **incorrect**.

### 6.1. Explorer Sometimes Helps Users See New Configuration

Windows Explorer (<code>explorer.exe</code>) often acts as the launcher for many GUI apps. In applicable Windows environments and versions, Explorer can react to environment change notifications and refresh certain values, so apps **freshly launched from Explorer** receive the update.

However:

- Explorer is not the sole parent of every app.
- A program opened from a running terminal normally inherits the **terminal/host process's** environment, not necessarily the latest Explorer's.
- A new window/tab may be created by an older terminal process with no path to pick up new values.
- Refresh behavior also depends on version/launcher/notifications and logon session policies.

**Best verification:** open the exact kind of window/app you intend to use, print the value from the **new process**, and compare with User/Machine config; do not treat one Explorer behavior as a system-wide guarantee.

### 6.2. Must You Always Sign Out or Reboot?

No. Many environment changes take effect for new processes once the **launcher has the right environment**, without rebooting.

However, if a launcher or service still holds an old environment, you may need to:

- Start a new shell/process from an already-refreshed launcher.
- Restart the **launcher application** holding the old environment, if safe and permitted.
- Restart a **service/job** following system procedures, after ensuring proper cleanup and downtime handling.
- Sign out/sign in or restart the machine **only when** policy, the environment, or specific software genuinely requires it.

Do not suggest rebooting the whole machine as a first step when only an old PowerShell lacks PATH.

## 7. Explorer, Windows Terminal, and IDEs: "Opening a New Window" Is Not Enough

To reason about a new process's environment, ask: **who actually creates this process?**

~~~text
Explorer (environment may have refreshed)
  ├── IDE (started before change, holds old env)
  │    └── New integrated terminal
  │          └── New PowerShell (may still inherit old env)
  └── Windows Terminal (opened before change)
       ├── PowerShell Tab A (already running)
       └── PowerShell Tab B (created later; via launcher may still get old env)
~~~

The diagram illustrates **possible launch paths**; the OS and apps can use intermediate launchers or custom environments, so do not treat it as a fixed PID tree.

### 7.1. Windows Terminal Can Reuse a Host Process

When opening a tab in Windows Terminal, a terminal-management process may already exist and spawn the new shell. In some cases, the new tab still carries old variables if the managing process has not refreshed or the launch simply inherits from the old environment.

Diagnostic steps:

1. Read Process PATH in the **current tab**.
2. Read User/Machine PATH to know the stored config.
3. Launch a shell **the exact way it will actually be used**; read PATH there.
4. If still stale, identify the launcher process and see whether the terminal/IDE app must be safely restarted.
5. Do not assume clicking "New Tab" alone suffices.

### 7.2. IDEs, Editors, and Extensions Are Also Launchers

For example, an integrated terminal inside an IDE is spawned from the IDE process. If the IDE has been alive since before PATH was updated, the new terminal **may** inherit the environment the IDE still holds.

Closing the terminal tab does not close the IDE. When a refresh is needed, check how the IDE builds environments for terminals, whether extensions override PATH, and the IDE restart procedure; save work before restarting.

### 7.3. Windows Services Are a Separate Case

A Windows service is normally managed by **Service Control Manager** and runs in its own account/session. Its environment may be constructed from its account, service configuration, system settings, or launcher, rather than from the logged-in user's Explorer.

Thus:

- Changing the **personal account's** User PATH does not change the environment of a service running under **LocalSystem**, NetworkService, or another account.
- Changing Machine PATH does not automatically force an already-running service process to reload.
- Restarting a service impacts data/users: understand graceful shutdown, dependencies, maintenance windows, and permissions.
- Some services have their own config-reload mechanisms separate from environment variables; use the application's official mechanism.

**Do not run <code>Restart-Service</code> on a production service just to test an environment variable.**

## 8. CMD: `set` Changes the Current Process, `setx` Saves Configuration for the Future

CMD has two easily confused tools: the built-in <code>set</code> and the <code>setx</code> program.

### 8.1. `set` Is a Temporary Operation in the Current CMD

~~~cmd
set "LESSON_WIN_ENV=alpha"
echo %LESSON_WIN_ENV%
~~~

The value exists in the **current CMD process**. A child spawned by CMD afterward normally inherits it; however, other already-running CMD/PowerShell windows **do not automatically receive it**.

To delete the variable in CMD:

~~~cmd
set "LESSON_WIN_ENV="
~~~

Quoting the whole expression avoids accidentally including trailing whitespace in the value. This command **does not edit the User/Machine Registry**.

### 8.2. `setlocal`/`endlocal` Limit Impact Inside a Batch File

~~~cmd
@echo off
setlocal
set "LESSON_WIN_ENV=inside"
echo Within scope: %LESSON_WIN_ENV%
endlocal
~~~

In batch files, <code>setlocal</code> temporarily scopes environment edits for that section; <code>endlocal</code> restores the environment per CMD rules. Children run **inside** that scope can inherit the temporary value unless the launcher overrides it.

This is a good pattern so batch scripts do not pollute the calling CMD's environment after finishing.

### 8.3. `setx` Creates a Persistent Change, Does Not Change the Running Shell

~~~cmd
REM Illustration; DO NOT run unless you want to modify User environment:
REM setx MY_TOOL_HOME "C:\Tools\MyApp"
~~~

<code>setx</code> on Windows normally writes persistent environment values into **User** configuration, or **Machine** mode with appropriate privileges. It **does not modify the environment block of the calling CMD/PowerShell window itself**.

A common mistake:

~~~cmd
REM Suppose you just ran setx:
REM setx LESSON_WIN_ENV "new"
echo %LESSON_WIN_ENV%
~~~

The subsequent <code>echo</code> may still show the old value or an undefined variable in the current CMD. That is environment-scope behavior, not necessarily a <code>setx</code> failure.

### 8.4. Be Especially Careful with `setx PATH`

Do not use patterns like the following in practice exercises:

~~~cmd
REM NOT RECOMMENDED: risks corrupting persistent PATH
REM setx PATH "%PATH%;C:\MyTools"
~~~

Because:

- <code>%PATH%</code> is the expanded value in the **current CMD process**, which may be a merge of User/Machine and app edits.
- Writing it to **User PATH** can duplicate or mistakenly move Machine entries into User scope.
- <code>setx</code> has version-specific length/string-handling limits; there is a risk of **truncation** or altering variable references.
- A broken persistent PATH can prevent many new tools from finding executables.

When editing PATH, prefer the Windows Environment Variables UI or administrative tools that control each scope with rollback support. This lesson **does not require modifying real PATH**.

### 8.5. CMD Has a Variable-Expansion Trap Inside Command Blocks

In batch files:

~~~cmd
@echo off
set "LESSON_WIN_ENV=before"
(
    set "LESSON_WIN_ENV=after"
    echo %LESSON_WIN_ENV%
)
echo %LESSON_WIN_ENV%
~~~

CMD may expand <code>%VAR%</code> for the **entire parenthesized block** at parse time before executing individual commands; thus the inner <code>echo</code> does not necessarily show <code>after</code>. This is a **CMD syntax expansion-timing issue**, not evidence of slow Registry or child-process syncing.

In batch scripts intentionally using delayed expansion, <code>setlocal EnableDelayedExpansion</code> and <code>!VAR!</code> syntax may be needed, though you must consider the effect on data containing <code>!</code>. Do not apply a generic fix without understanding actual input.

## 9. PowerShell: Syntax and Process/User/Machine Scopes

### 9.1. `$env:VAR` Updates the Running Process

~~~powershell
$env:LESSON_WIN_ENV = 'before'
Write-Output "PowerShell sees $env:LESSON_WIN_ENV"

$env:LESSON_WIN_ENV = 'after'
Write-Output "PowerShell now sees $env:LESSON_WIN_ENV"
~~~

In normal Windows environments, updating <code>$env:</code> modifies PowerShell's process environment without modifying the User/Machine Registry.

To check whether a variable exists:

~~~powershell
Test-Path Env:LESSON_WIN_ENV
Get-Item Env:LESSON_WIN_ENV -ErrorAction SilentlyContinue
~~~

### 9.2. `SetEnvironmentVariable` Takes an Explicit Target

~~~powershell
# Modifies current process only:
[Environment]::SetEnvironmentVariable(
    'LESSON_WIN_ENV', 'value', 'Process'
)

# Illustration only; do not casually run edits to User/Machine:
# [Environment]::SetEnvironmentVariable('LESSON_WIN_ENV','value','User')
# [Environment]::SetEnvironmentVariable('LESSON_WIN_ENV','value','Machine')
~~~

There is a distinction between **modifying target Process** and **writing target User/Machine**. When persistent operations are needed, the operator must have authorization, a rollback plan, and confirmed account/scope.

### 9.3. Comparing Values Across Targets Without Modifying Them

~~~powershell
$name = 'Path'

[pscustomobject]@{
    Process = [Environment]::GetEnvironmentVariable($name, 'Process')
    User    = [Environment]::GetEnvironmentVariable($name, 'User')
    Machine = [Environment]::GetEnvironmentVariable($name, 'Machine')
}
~~~

This is a **read** operation. The fields can differ completely and be very long. Do not automatically copy the output and write it back to the Registry. If sharing logs, check whether internal path segments should remain private.

### 9.4. Process Creation Depends on the Launcher's Environment

PowerShell can invoke native commands or <code>Start-Process</code>. In many cases the child inherits the environment from the current PowerShell, though certain launcher APIs/options allow supplying or adjusting a custom environment.

For automation, know the **actual launch path** and options such as environment overrides. Do not assume every new process on the machine reads the User/Machine Registry right at launch time.

## 10. Practice Lab: What Values Do the Process and a New Child See?

The following experiments are for **PowerShell on Windows**, using dedicated variables and **without modifying real PATH, User, or Machine environments**. If the test variable name already exists in the current session, back it up and restore it instead of deleting it.

### 10.1. Parent Changes Value Before Spawning Another Child

~~~powershell
$env:LESSON_WIN_ENV_DEMO = 'before'

Write-Output "Parent = $env:LESSON_WIN_ENV_DEMO"
cmd.exe /d /c 'echo Child-1 = %LESSON_WIN_ENV_DEMO%'

$env:LESSON_WIN_ENV_DEMO = 'after'

Write-Output "Parent = $env:LESSON_WIN_ENV_DEMO"
cmd.exe /d /c 'echo Child-2 = %LESSON_WIN_ENV_DEMO%'

Remove-Item Env:LESSON_WIN_ENV_DEMO
~~~

Typical output:

~~~text
Parent = before
Child-1 = before
Parent = after
Child-2 = after
~~~

Explanation: Child-1 was created when parent had <code>before</code>; Child-2 was created after parent changed to <code>after</code>. This **does not prove old children auto-update**; Child-1 already ran and exited before the parent changed the variable.

The example modifies only the PowerShell process and its children. There is no Registry write step. The final remove command is only appropriate if this variable **did not exist beforehand**.

### 10.2. A Living Child Does Not Automatically Receive Parent Changes

Consider the timeline:

~~~text
T0 Parent environment: LESSON_WIN_ENV_DEMO=before
T1 Parent spawns a worker child; worker stays running
T2 Worker reads variable: before
T3 Parent changes variable IN PARENT to after
T4 Worker re-reads variable from WORKER'S OWN environment: normally still before
T5 Parent spawns a new worker: the new worker can receive after
~~~

Each process has its own environment block. Editing the parent's block at T3 does not automatically write to the old worker's block at T4.

If testing with two already-open CMD/PowerShell windows, change a Process variable in window A and inspect B: B does not auto-update. No tool installation or registry edits are needed to verify this.

### 10.3. Process, User, and Machine Can Differ Right Inside One Window

~~~powershell
$name = 'LESSON_WIN_ENV_DEMO'

[pscustomobject]@{
    Process = [Environment]::GetEnvironmentVariable($name, 'Process')
    User    = [Environment]::GetEnvironmentVariable($name, 'User')
    Machine = [Environment]::GetEnvironmentVariable($name, 'Machine')
}
~~~

If you just created a Process-only variable, User and Machine may still have no value. This is the expected result, not a sync bug.

## 11. Experiment in CMD: Two Windows and One Child

Open two standard CMD windows without Administrator privileges.

**Window A:**

~~~cmd
set "LESSON_WIN_ENV_DEMO=from-A"
echo A: %LESSON_WIN_ENV_DEMO%
~~~

**Window B opened earlier:**

~~~cmd
echo B: %LESSON_WIN_ENV_DEMO%
~~~

B does not automatically receive <code>from-A</code>, because the two CMD processes have separate environments.

A subtle trap: when CMD A runs:

~~~cmd
cmd.exe /d /c "echo Child: %LESSON_WIN_ENV_DEMO%"
~~~

the string <code>%LESSON_WIN_ENV_DEMO%</code> may have already been **expanded by CMD A when parsing the command line**, before the child runs. Thus this is not the ideal test to prove the child reads its own environment.

From CMD A, you can invoke a child PowerShell that reads its environment via API:

~~~cmd
powershell.exe -NoProfile -Command "[Environment]::GetEnvironmentVariable('LESSON_WIN_ENV_DEMO','Process')"
~~~

The child PowerShell is spawned from CMD A and normally receives the value from A via inheritance. If run from B, it reflects the environment B passes down.

### 11.1. Why Not Use `setx` to Test?

<code>setx</code> makes a **persistent** change that can affect processes launched later. Inheritance exercises only need <code>set</code>/<code>$env:</code>, which are safer and easier to revert.

## 12. PATH: How Are Commands Resolved After a Change?

PATH is used by certain shells and launchers when looking up executables by name. Yet lookup also depends on the shell/API, current directory, file extensions, aliases/functions, built-in commands, and how applications cache paths.

### 12.1. Inspecting PATH Entries from PowerShell

~~~powershell
$env:Path

$env:Path -split ';' |
    Where-Object { $_ -ne '' }
~~~

On Windows, PATH normally uses <code>;</code> to separate directories. Output may reveal internal machine/company paths; avoid sharing the full list unnecessarily.

Checking for a specific entry:

~~~powershell
$toolDir = 'C:\Tools\Example'
($env:Path -split ';') -contains $toolDir
~~~

This performs only a string match; it does not normalize trailing slashes, junctions, unexpanded variables, or equivalent path representations.

### 12.2. Temporarily Modifying Process PATH and Restoring

~~~powershell
$oldPath = $env:Path

try {
    $candidate = 'C:\Tools\Example'
    $env:Path = "$candidate;$oldPath"

    Write-Output 'PATH changed only for this PowerShell process'
    # Only invoke executables after installing and verifying source.
    # Get-Command example-tool -ErrorAction SilentlyContinue
}
finally {
    $env:Path = $oldPath
}
~~~

When control passes through <code>finally</code>, Process PATH is restored. This is not a User/Machine Registry operation; if PowerShell is forcibly terminated, <code>finally</code> may not run, yet Process edits do not persist after process exit anyway.

**Security:** a new directory at the front of PATH can take precedence over same-named executables. Only run programs from directories you trust.

### 12.3. `Get-Command` and `where.exe` Do Not Always Return the Same Result

~~~powershell
Get-Command git -ErrorAction SilentlyContinue
where.exe git
~~~

- <code>Get-Command</code> can match aliases, functions, cmdlets, scripts, and executables per PowerShell rules.
- <code>where.exe</code> searches for files per that Windows utility's rules; it does not reflect all PowerShell command resolution.
- In PowerShell, bare <code>where</code> is usually an alias for <code>Where-Object</code>; use <code>where.exe</code> when intentionally invoking the Windows utility.

If results differ, inspect how the command is actually resolved rather than concluding PATH is broken.

### 12.4. Applications Can Cache Tool Paths

A running application may store the path to a compiler, Java, Python, or another tool right at startup. Even if the app process's PATH is updated, it might not re-search for the executable if its logic uses a cached path.

When debugging, inspect the **application's own tool settings**, command discovery, and the exact absolute path the app uses.

## 13. How Should Each Situation Be Handled?

| Situation | Appropriate approach | What to verify |
| --- | --- | --- |
| Current PowerShell lacks a variable for a build step | Set <code>$env:VAR</code> right in the process | Do children spawned afterward receive it properly? |
| Current CMD needs a new PATH | Use controlled <code>set</code> or open a new CMD from a refreshed launcher | Process PATH and command lookup |
| Edited User PATH yet old shell is still wrong | Spawn a new shell from a launcher with the updated environment | Do not blindly trust a New Tab button |
| New Windows Terminal tab still sees old | Check whether the launcher/host reuses the old environment | Which process actually spawns the new tab |
| New IDE terminal still sees old | Check whether the IDE was open beforehand or overrides PATH | Environment of the IDE and child shell |
| Windows service needs new variable | Configure for the right account; restart/reload per procedure if needed | Downtime, dependencies, service logs |
| CI has a different PATH than desktop | Set variables in the right runner/job step | Account, launcher, shell, and image |
| App has its own config file | Use its documented reload feature | Does the app actually re-read the file? |
| New window still sees old | Identify the parent process and its environment | The Registry is not necessarily wrong |
| Want all running apps to change immediately | No global auto-sync guarantee from User/Machine | Reload each app or intentionally recreate processes |

Handling sequence:

1. Read the value **inside the failing process**.
2. If needed, compare with User/Machine configuration.
3. Identify **who launched** that process and whether it overrides the environment.
4. Check whether the application caches config/tool paths.
5. Pick the least disruptive action: update Process, spawn a new child, restart launcher, or reload/restart service.
6. Verify from the **actual process that will run the workflow**.
7. For persistent edits, prepare a rollback plan and check impact.

Do not rush to reboot or repeatedly overwrite the Registry before distinguishing the two environment sources.

## 14. Not Just PATH: Variables Also Affect Initialized Resources

| Variable/group | Commonly used for | Impact on an already-running application |
| --- | --- | --- |
| <code>PATH</code> / <code>Path</code> | Executable lookup | Only if the lookup mechanism uses the new process value |
| <code>TEMP</code>/<code>TMP</code> | Temporary file directory | Does not automatically move already-open temp files |
| <code>HTTP_PROXY</code>/<code>HTTPS_PROXY</code> | Some HTTP clients | Depends on whether the library re-reads or caches it |
| <code>JAVA_HOME</code> | Java toolchain/launchers | Does not automatically alter a running JVM |
| <code>PYTHONPATH</code> | Module import path at startup/resolution | Does not alter <code>sys.path</code> or already-imported modules |
| <code>NODE_ENV</code> | Selects app mode if supported | Depends on whether the app re-reads it |
| <code>LANG</code> / locale | Some locale-aware runtimes/tools | Depends on platform and read timing |
| App-defined variables | Port, endpoint, log directory, feature flag | Check the app's reload contract |

For example, a server reads <code>APP_PORT</code> at startup and binds a socket on port 8000. Changing User environment to 9000 **does not make the open socket switch ports**. The app must reload/rebind via its own mechanism or restart.

Changing <code>TEMP</code> does not move already-created files; changing proxy settings does not necessarily alter open connections. Even in multithreaded processes, updating the environment does not guarantee software that cached config behaves differently right away.

**The environment is a configuration data source, not a mechanism for reconfiguring live active resources.**

## 15. Persistent PATH Changes: Responsible Verification and Rollback

When an installer appends a directory to User/Machine PATH, the goal is to help **new processes** find executables by name. Do not conflate that with editing the PATH of an already-open PowerShell window.

### 15.1. Read Each Layer Before Deciding to Edit

In PowerShell on Windows, **read-only**:

~~~powershell
$processPath = [Environment]::GetEnvironmentVariable('Path', 'Process')
$userPath    = [Environment]::GetEnvironmentVariable('Path', 'User')
$machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')

Write-Output "Process PATH length: $($processPath.Length)"
Write-Output "User PATH length: $($userPath.Length)"
Write-Output "Machine PATH length: $($machinePath.Length)"
~~~

The script checks lengths instead of printing the entire PATH. When a target returns <code>$null</code>, accessing <code>.Length</code> on null in PowerShell typically evaluates to empty/null in certain modes; in production scripts, handle null explicitly instead of relying on implicit semantics.

### 15.2. A New Path Should Not Drop Existing Entries

Before modifying User/Machine PATH in real work:

- Capture the **exact original value at the exact target** and store it in a location with proper access controls.
- Split entries by <code>;</code> per Windows convention; check for empties, duplicates, and path formatting.
- Confirm the added directory is a **trusted path** where others cannot place unwanted executables.
- Preserve existing system entry ordering and avoid duplicating Machine PATH into User PATH.
- Verify the tool after the change using a **process spawned by the intended launcher**.
- Have a scope-accurate rollback plan and notify which services/runners need refreshing.

On Windows, some environment Registry entries have a value type supporting references like <code>%SystemRoot%</code>. Editing values with a tool unaware of data types/expansion can strip dynamic references or change semantics. Prefer appropriate management UIs and APIs instead of manipulating complex Registry strings directly.

### 15.3. Before Restarting a Process, Check Active Work State

Changing PATH does not force a running build to stop. If a build/IDE/service must be restarted to pick up a new PATH, save state, ensure artifact files are not half-written, and check whether workers/children are still active.

**The goal is to recreate only the process needing the new environment**, not to stop every process matching a tool name or unnecessarily reboot the entire machine.

### 15.4. Registry Updates and Broadcasts Can Also Be Asynchronous

An environment-updating tool may write configuration successfully while notifications are not yet processed or fail to reach the launcher in use. Do not treat "clicked OK in the GUI" as proof that an old app now has the new PATH.

Verify both that the **persistent configuration changed** and the **actual environment value** inside a newly created process.

## 16. Windows Services, Scheduled Tasks, and CI Runners

In automation, a process's environment depends not only on the account, but also on **how it is launched**.

### 16.1. Which Account Does the Service Run Under?

A Windows service can run under identities such as LocalSystem, LocalService, NetworkService, or a dedicated account. The desktop user's User environment **does not become the service's User environment by default**.

Proper diagnostic approach:

1. Identify the account/service identity and permissions.
2. Determine whether the service executable/launcher passes a custom environment.
3. Compare PATH **inside the service/worker process**, not just an administrator PowerShell's PATH.
4. Check whether the application reads variables at startup or natively supports reload.
5. If a restart is needed, plan downtime, dependencies, and rollback.

**Do not log in with a personal account and edit User PATH assuming a service under LocalSystem will pick up that change.**

### 16.2. Scheduled Tasks Have Their Own Launcher/Session

Task Scheduler can run jobs when no user is logged in, with privileges and a session different from a terminal session. A Scheduled Task does not necessarily share the same environment as a PowerShell just opened in Windows Terminal.

If a job needs a specific tool:

- Specify the executable/toolchain via a trusted path or explicit PATH configuration inside the job.
- Select an appropriate run-as account and working directory.
- Log bounded diagnostic details on shell, PATH version, or resolved path.
- Verify exit codes and actual read/write permissions.
- Do not rely on environment edits made in an open GUI window.

### 16.3. Long-Lived CI Runners Can Retain Old Environments

A CI runner/service or agent can be a long-running process. After you edit Machine PATH, the **already-running runner** may still hold the old environment and pass it down to new child jobs.

In that case, creating a new job is not enough; check whether the **runner launcher** refreshes its environment or can be safely restarted per procedure. Some runners also construct custom environments per job, so exact rules depend on runner documentation.

### 16.4. Do Not Edit Machine PATH Just to Fix One Job

If a single build needs one tool, configuring it inside the **job step** or dedicated launcher is safer than editing Machine PATH:

~~~powershell
$old = $env:Path

try {
    $env:Path = "C:\TrustedTools;$old"
    # Run the real command only after verifying C:\TrustedTools.
    # & 'C:\TrustedTools\build-tool.exe' --version
}
finally {
    $env:Path = $old
}
~~~

This is a structural example. Before putting it into CI, ensure the directory actually exists, write permissions belong only to authorized principals, and toolchain versions are controlled.

## 17. PowerShell, CMD, Git Bash, WSL: Not the Same Environment World

### 17.1. PowerShell and CMD Are Both Windows Processes

Whether a command runs in PowerShell or CMD, native Windows processes normally have their own environment blocks. The main differences lie in **syntax and how the shell resolves commands**:

| Goal | PowerShell on Windows | CMD on Windows |
| --- | --- | --- |
| View a variable | <code>$env:MY_VAR</code> | <code>%MY_VAR%</code> |
| Temporarily change in process | <code>$env:MY_VAR = 'value'</code> | <code>set "MY_VAR=value"</code> |
| Delete Process variable | <code>Remove-Item Env:MY_VAR</code> | <code>set "MY_VAR="</code> |
| Update User/Machine | Authorized .NET API/Windows settings | Windows settings/<code>setx</code> per policy |
| Read native status | <code>$LASTEXITCODE</code> in applicable context | <code>%ERRORLEVEL%</code> |
| Inherit from parent | Usually yes | Usually yes |
| Auto-receive new User/Machine in old process | **Not guaranteed** | **Not guaranteed** |

In PowerShell, <code>$LASTEXITCODE</code> is not the status of every cmdlet; and CMD has its own parse/expansion rules. Comparing environment variables also requires knowing **which process** reads the variable before comparing exit status.

### 17.2. Git Bash/MSYS Has a Path-Translation Layer

Git Bash runs on Windows with its own runtime/translation layer. When calling native Windows executables, POSIX-style PATH and paths may be translated/transformed; Bash uses the syntax:

~~~bash
printf '%s\n' "$PATH"
export MY_VAR='value'
~~~

Do not take <code>$PATH</code> output in Git Bash, compare it character-for-character with <code>$env:Path</code> in PowerShell, and conclude the two processes did not inherit environments. Account for how MSYS/Git Bash represents and translates PATH between the two worlds.

### 17.3. WSL Is a Linux Process Environment

Bash/PowerShell running **inside WSL Linux** follow Linux process and environment rules. The Windows–WSL interoperability layer has mechanisms to bridge certain environment variables across the boundary, yet not every Windows User/Machine edit automatically refreshes running WSL shells.

Moreover, Windows PATH uses <code>;</code> while Unix PATH uses <code>:</code>; syntax like <code>C:\Tools</code> also differs from Linux path syntax. When troubleshooting, verify **whether the process is running on Windows or Linux** before editing PATH.

### 17.4. Windows Terminal Is Not a Shell

Windows Terminal is a terminal/launcher application; a tab may run PowerShell, CMD, WSL, or another program. Each program has its own environment and startup rules.

Thus "the same Windows Terminal window" does not suffice to prove a PowerShell tab and a WSL tab share the same PATH. Identify the process/OS and how the launcher passes environments to each tab.

## 18. Security: The Environment Is Not a Secret Vault and PATH Is an Execution Surface

### 18.1. Environment Variables Can Be Written to Logs

APIs, debuggers, crash reports, CI runners, or diagnostic tools can print the environment. If a variable holds a secret (token, password, connection string), dumping all of <code>Get-ChildItem Env:</code> or <code>set</code> can leak sensitive data.

Therefore:

- Never post the full environment to tickets/CI logs.
- Never include secrets in exercise examples or shared scripts.
- Use organization-supported secret stores and authorization mechanisms.
- Do not assume persistent User/Machine variables are a safe place for passwords just because they are hidden from normal screen output.

### 18.2. PATH Hijacking and Directory Order

If a directory at the front of PATH has improper write permissions, an identically named executable can be chosen instead of the intended tool. The risk is especially high in privileged jobs or shared runners.

Example:

~~~text
PATH=C:\UntrustedWritable;C:\Windows\System32;...
~~~

This is a **risk illustration**, not a recommended configuration. Do not use a <code>PATH</code> starting with an uncontrolled directory and then invoke privileged tools by bare name.

When certainty about the executable is required, use the absolute path to a trusted binary and verify installation source, signature/hash if workflow policy requires.

### 18.3. Do Not Arbitrarily Modify Another Process's Environment

Normally, there is no simple user-level API for a PowerShell window A to edit a running process B's environment block in a way that is **guaranteed safe and properly acted upon by the app**. Techniques that alter another process's memory or inject code carry high risk and may violate policy.

The right solution is **reload support inside the app**, communicating with the app via a documented API, or a controlled process restart from a launcher with the new environment.

### 18.4. Machine Modification Privileges Must Be Controlled

Machine environment edits can impact many accounts, services, and jobs spawned afterward. Perform them only when authorized and with verification/rollback mechanisms; do not elevate privileges merely to make a "command not found" error in a personal shell go away.

## 19. Do Not Confuse Environment Changes with App-Specific Registry/Config Changes

An application may have:

- Environment variables read at startup.
- Windows User/Machine configuration.
- Application config files.
- Application-specific Registry keys.
- Runtime settings adjusted by the user in the UI.
- Command-line arguments passed at launch.

Each source has **different reading rules and application timing**. If an app has a **Reload configuration** button, that button may only re-read the app's config file rather than asking Windows to refresh the environment block.

When explaining why a change did or did not take effect, ask:

1. **Where does the application actually get the value from?**
2. **When does it read it?** At startup, on every operation, on a timer, on signal/event, or when the user clicks Reload?
3. **Does it cache values or hold open handles?**
4. **Can it reload safely or is a restart required?**
5. **Is the application running under a different account/launcher?**

That is the right way to reason about Windows environments, rather than just asking "I edited Environment Variables, why hasn't the program changed yet?"

## 20. Diagnostic Table: Edited Settings Yet Application Hasn't Picked Them Up

| Symptom | Common hypothesis | Check the right layer |
| --- | --- | --- |
| Old PowerShell doesn't see new PATH | Process environment still holds old value | Read <code>$env:Path</code> and compare User/Machine |
| Old CMD doesn't see variable just created via `setx` | <code>setx</code> writes persistent config, doesn't modify calling process | Use <code>set</code> if only the current session needs it |
| New Tab still uses old PATH | Terminal/IDE launcher still running with old environment | Check which process spawns the new shell |
| Shell opened from Explorer sees new value but IDE one doesn't | Two launchers have different environments | Compare Process PATH of both |
| Service still uses old endpoint | Service read and cached variable at startup | Check app reload contract, service account |
| Restarted shell yet still misses User config | Launcher didn't refresh or process spawned by another service | Compare Process/User/Machine and process tree |
| Changed PATH yet app still uses old compiler | App caches tool path or has its own toolchain config | Check executable path/version app actually uses |
| CI runner misses new Machine PATH | Agent is long-lived, spawning jobs from old environment | Check runner lifecycle and job step environment |
| <code>where.exe</code> finds file yet <code>Get-Command</code> differs | Shells have different command lookup rules | Check aliases/functions/cmdlets and paths |
| User PATH shows repeated system entries | Process PATH was written into User PATH | Check scopes, backups, roll back per policy |
| <code>setx</code> truncated PATH or expanded references | String storage limits/transformations | Restore from original value; avoid `setx PATH` |
| Task Scheduler runs differently than manual typing | Different account, working directory, launcher | Check task principal, command, and environment |
| Running app picks up new config file but not PATH | File reload handled by app; env block untouched | Distinguish data sources and read timing |
| Windows app and WSL Bash print different PATH | Different OS/translation/path separator | Check whether process is Windows or Linux |
| Change visible in Machine yet Process stays old | Persistent config hasn't become a new block | Launch via right launcher or design reload |
| Program still holds old log file or port | Resource opened before change | App needs reload/reopen/restart via official API |

### 20.1. Ten-Step Investigation Procedure

1. **Record the exact symptom**: command not found, wrong executable, old port, or stale env value?
2. **Identify the failing process**: PID, app name, account, Windows shell or WSL?
3. **Read that process's environment**, when the app offers a safe diagnostic check, instead of assuming an admin PowerShell's environment.
4. **Read User/Machine config** via API, without editing until the cause is clear.
5. **Identify the launcher and process creation time**: Explorer, Windows Terminal, IDE, service, scheduler, or CI runner?
6. **Check whether the app caches config**: is the environment read at startup or on each use?
7. **Check command lookup**: Process PATH, actual executable path, aliases/functions, and tool version.
8. **Pick the least disruptive action**: update Process for one job, spawn a new shell, restart launcher, reload app, or restart service.
9. **Verify with a properly recreated/reloaded process**, checking output, status, and executable source.
10. **Record rollback**: if a persistent change was made, back up the exact target and steps to restore the original config.

### 20.2. There Is No Default Tool Allowing Arbitrary Reads of Every Process's Environment

<code>Get-Process</code> normally provides process identity/status, **not the full environment block of another process** as an arbitrarily readable object. Specialized diagnostic tools may have special access privileges, yet you should not assume any user can inspect or edit every process's environment.

For your own apps, the clearest approach is letting the app **print a few non-sensitive variables** in diagnostic mode or inspect configuration published by the app; never dump secrets.

## 21. Exercises with Guided Answers

### Exercise 1. Does Changing User PATH Immediately Update a Running PowerShell?

**Question:** PowerShell A opened at 9:00. At 10:00, the user edits User PATH in the GUI. At 10:01, A reads <code>$env:Path</code>. Is A guaranteed to see the new value?

**Answer:** No. A has its own process environment; updating User/Machine config does not automatically overwrite every process's block. A can keep the old PATH until it updates itself or exits.

### Exercise 2. Why Does a New Window Still See the Old PATH?

**Question:** A user opens a new tab in a terminal running since morning; PATH is still old.

**Answer:** The new tab may be a child of a terminal host/launcher still holding the old environment. The label "new tab" does not prove the parent process refreshed. Inspect the actual launcher.

### Exercise 3. Parent Modifies Variable After Child Is Created

~~~powershell
$env:LESSON_WIN_ENV_DEMO = 'old'
# Spawn running worker child
$env:LESSON_WIN_ENV_DEMO = 'new'
~~~

**Question:** Does the living child automatically see <code>new</code>?

**Answer:** Normally no. A child spawned while <code>old</code> was set keeps its own environment copy. Only if the child is designed to refresh environment/config itself or receives IPC notifications can it get the new data.

### Exercise 4. Process Scope vs. User Scope

~~~powershell
$env:LESSON_WIN_ENV_DEMO = 'alpha'
[Environment]::GetEnvironmentVariable('LESSON_WIN_ENV_DEMO','User')
~~~

**Question:** Must the second statement return <code>alpha</code>?

**Answer:** No. <code>$env:</code> modifies Process, whereas the User target reads persistent config. The two scopes are independent.

### Exercise 5. CMD `set` and `setx`

**Question:** Does <code>set "X=1"</code> automatically save to User environment for the next logon? Does <code>setx X 1</code> automatically modify <code>%X%</code> in the current CMD?

**Answer:** Neither, in the way the question implies. <code>set</code> modifies the current CMD Process; <code>setx</code> normally updates persistent configuration without modifying the calling CMD's environment block.

### Exercise 6. CMD Expansion Mistaken for Inheritance

~~~cmd
set "X=before"
cmd.exe /c "echo %X%"
~~~

**Question:** Is this conclusive proof that the child read its own environment?

**Answer:** No. The parent CMD may expand <code>%X%</code> right when parsing the line before the child is created. To prove the child reads it itself, use an API inside the child or an invocation form that does not expand in the parent.

### Exercise 7. Why Not Use `setx PATH "%PATH%;..."`?

**Answer:** <code>%PATH%</code> may be a combined Process value modified by launchers. Writing that string to target User can duplicate Machine entries, alter variable references, and risk truncation, corrupting persistent PATH.

### Exercise 8. What Does `WM_SETTINGCHANGE` Guarantee?

**Question:** An app receives a <code>WM_SETTINGCHANGE</code> notification with <code>Environment</code>; does its environment block automatically update?

**Answer:** No guarantee. It is a notification; the app/launcher must have logic to re-read and update state accordingly. Console processes/services may not receive notifications the same way.

### Exercise 9. Services and User PATH

**Question:** A user edits their personal account's User PATH; is a service running under LocalSystem guaranteed to use the new PATH?

**Answer:** No. The service has its own identity, session, and launcher; check actual configuration/launch path along with restart/reload policies.

### Exercise 10. If `TEMP` Changes, Do Open Files Move?

**Answer:** No. The environment can affect where **new files are created** if the application re-reads the variable, but files/handles already open in the old directory do not relocate automatically.

### Exercise 11. `Get-Command` vs. `where.exe`

**Question:** Do differing outputs from <code>Get-Command tool</code> and <code>where.exe tool</code> prove PATH is broken?

**Answer:** No. PowerShell recognizes aliases/functions/cmdlets/scripts/native commands; `where.exe` searches for files in its own way. Check command type and executable path before concluding.

### Exercise 12. CI Runner Receives a Different Environment than Desktop

**Question:** In the same repository, a command run from desktop PowerShell finds the compiler, yet CI cannot find it.

**Guided answer:** Check the runner account, the runner/job's Process PATH, the actual executable, the toolchain image, and how the launcher starts jobs. Do not conclude Machine PATH must be edited; PATH can be set at the job step.

### Exercise 13. WSL PATH and Windows PATH

**Question:** PATH in WSL Bash and PATH in Windows PowerShell use different separators—are they broken?

**Answer:** No. Linux PATH uses <code>:</code> and Linux paths; Windows PATH normally uses <code>;</code> and Windows paths. Account for the OS and cross-environment translation mechanisms.

### Exercise 14. App Reloaded Yet Still Uses Old Port

**Question:** An app has a Reload configuration button, the user edits <code>APP_PORT</code> in User environment, yet the app keeps the old socket.

**Answer:** Not necessarily a Windows bug. The Reload button may only read the app's own config file, while the socket was bound at startup. An official reload/rebind contract or controlled app restart is needed.

### Exercise 15. Distinguishing Saved Value from Process Value

A PowerShell reports:

~~~text
Process MY_FLAG = old
User    MY_FLAG = new
Machine MY_FLAG = (empty)
~~~

**Question:** Which value appears when a script running inside that same PowerShell reads <code>$env:MY_FLAG</code>?

**Answer:** Normally <code>old</code> from the Process environment, not the newly saved User config <code>new</code>.

### Exercise 16. Security When Modifying PATH

A privileged script has a PATH starting with a directory where other users have write access to executables.

**Question:** Is it safe to invoke system tools solely by bare name?

**Answer:** There is a PATH hijacking risk; control write permissions, PATH ordering, or use absolute paths to trusted executables per policy.

### Exercise 17. Should You Reboot the Whole Machine?

**Question:** Only one PowerShell tab misses the new User PATH, while another PowerShell has already picked it up properly. Is an immediate reboot needed?

**Answer:** No. First identify the failing tab's launcher/Process environment. Recreating the right shell/launcher or updating Process for the current session may suffice; rebooting is high-cost and not the first step.

## 22. Integrated Scenario: Tool Installed Yet CI Runner Still Uses Old PATH

A development team installs <code>report-cli.exe</code> into a managed directory, updates **Machine PATH** on a Windows build machine, and tests from a new PowerShell opened via Explorer: the command succeeds. Yet the CI job still reports:

~~~text
report-cli : The term 'report-cli' is not recognized...
~~~

### 22.1. Do Not Jump to Concluding the Installation Failed

One possible diagram:

~~~mermaid
flowchart TD
    A["Windows machine updates Machine PATH"] --> B["New Registry PATH"]
    B --> C["Explorer/launcher refreshed"]
    C --> D["New PowerShell: finds report-cli"]
    A --> E["CI runner service still running"]
    E --> F["Runner holds old process environment"]
    F --> G["CI job child inherits old PATH"]
    G --> H["report-cli not found"]
~~~

The new PowerShell succeeding proves only that **that launch path** has working environment/command lookup. The CI runner service may have been running earlier and used its old environment to spawn child jobs. In addition, the CI runner may use a **different account**, PATH overrides, or a separate toolchain.

### 22.2. Collect Diagnostics in the Right Place

Inside the **CI job itself** using PowerShell on Windows, read only non-sensitive information:

~~~powershell
Write-Output "PowerShell: $($PSVersionTable.PSVersion)"
Write-Output "Working directory: $(Get-Location)"

$cmd = Get-Command report-cli -ErrorAction SilentlyContinue
if ($null -eq $cmd) {
    Write-Output 'report-cli unavailable in this job'
}
else {
    Write-Output "Found: $($cmd.Source)"
}

$machinePath = [Environment]::GetEnvironmentVariable(
    'Path', 'Machine'
)
Write-Output "Machine PATH available: $(-not [string]::IsNullOrWhiteSpace($machinePath))"

# In production scripts, print only strictly needed information.
# Do not dump the entire environment into CI logs.
~~~

In this example, <code>report-cli</code> is an illustrative name. <code>Get-Command</code> shows whether PowerShell inside the job resolves the command name. If verifying version is needed, invoke the executable **only after verifying its source**.

Avoid printing the full PATH/Registry when logs are widely shared; internal paths can be sensitive.

### 22.3. Hypotheses to Distinguish

| Hypothesis | Signal | Remedy |
| --- | --- | --- |
| Tool not installed on the job host | Executable absent at expected path | Install in the right environment; don't just edit PATH |
| Job has stale Process PATH | Machine PATH updated yet job lacks directory | Inspect runner process/launcher and restart controllably if needed |
| Runner uses a separate account | Job differs from desktop User PATH | Configure proper account or job-level PATH |
| Tool at a different path | <code>Get-Command</code> returns another executable | Pin version or call absolute path |
| Runner actively overrides environment | Job-level PATH differs from default | Edit runner/job config per documentation |
| App cached tool location | New PATH yet app still uses old binary | Reload app via supported mechanism or restart |
| Command called via CMD instead of PowerShell | Different parse/lookup; <code>where.exe</code> has own rules | Identify real shell and invocation method |

### 22.4. Low-Impact Resolution

If the tool serves only one job, prefer configuring the **executable's absolute path** or a temporary PATH inside the job step. Sketch example:

~~~powershell
$toolRoot = 'C:\TrustedTools\Report'
$exe = Join-Path $toolRoot 'report-cli.exe'

if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
    Write-Error "Missing tool: $exe"
    exit 2
}

# In a real job, verify the file/tool comes from a trusted source.
& $exe --version
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    Write-Error "report-cli failed: $rc"
    exit $rc
}
~~~

This snippet illustrates the pattern only and should not invoke an unverified executable on a real machine. Using an absolute path avoids depending on launcher PATH; however, it **does not solve** tampered binaries or unsafe directory permissions.

If multiple jobs depend on the new Machine PATH, you may need to **restart the runner service** per operational procedure: check running jobs, graceful shutdown, downtime, dependencies, account, and rollback. Do not restart a service while active builds need their output preserved.

### 22.5. Completion Criteria for the Fix

Consider the issue resolved only when:

1. The real job runs on the right runner and account.
2. The job finds/launches the **exact executable and exact version**.
3. Exit code and output are verified, not merely a "Found" message.
4. No existing PATH entries were lost and no other jobs were disrupted.
5. The configuration is reproducible across future runner/job runs.
6. Rollback is possible by restoring the exact target/launcher config.

**Scenario takeaway:** updating Machine PATH and the CI job using the new PATH are **two separate stages**. The second stage depends on the process launcher/runner, environment inheritance, and the application.

## 23. Decision Flowchart: Open New Shell, Reload, or Restart?

~~~mermaid
flowchart TD
    A["App hasn't seen the change"] --> B{"Editing Process or User/Machine?"}
    B -->|"Process in the exact shell"| C["Check process value and next command"]
    B -->|"User/Machine"| D["Compare stored value with process environment"]
    C --> E{"Has app cached or opened resources?"}
    D --> F{"Does launcher have new environment?"}
    F -->|Yes| G["Spawn new process from right launcher"]
    F -->|No| H["Safely refresh/restart launcher"]
    G --> E
    H --> G
    E -->|No| I["Re-check command/config/output"]
    E -->|Yes| J["Use official reload or restart application"]
    J --> I
    I --> K{"Right value, tool, and state?"}
    K -->|Yes| L["Done, document change"]
    K -->|No| M["Investigate account, override, tool path, runner"]
~~~

The diagram guides the next step; it is **not a rule that every service can be restarted immediately**. For critical processes, restarts/reloads must follow change management and data-safety procedures.

### 23.1. Use a Dedicated Variable to Verify Without Editing PATH

If the goal is testing environment propagation from parent to child, choose a non-business exercise variable name, for example:

~~~powershell
$env:LESSON_WIN_ENV_DEMO = 'test'
cmd.exe /d /c 'echo %LESSON_WIN_ENV_DEMO%'
Remove-Item Env:LESSON_WIN_ENV_DEMO
~~~

Test only in an exercise session and do not delete the variable if it existed beforehand. This avoids altering real PATH while still demonstrating inheritance.

### 23.2. When to Modify Process Instead of the Registry?

Choose **Process** when:

- Only one build/test/job needs configuration.
- You want to avoid impacting other users and services.
- Configuration can live in the launcher or script under source control.
- Output/status can be verified inside the job itself.

Choose **User/Machine** when:

- Cross-process/cross-session persistence needs are clearly designed.
- Appropriate permissions, deployment docs, and a rollback plan exist.
- You know which launchers/processes must be recreated to pick up the change.
- Impact on other jobs and PATH security have been evaluated.

## 24. Checklist Before Claiming "The Change Has Taken Effect"

- **Identify the exact variable** and desired value; PATH in particular is very long and easy to overwrite.
- **Distinguish Process/User/Machine**; do not treat Registry values as what every running process currently holds.
- **Read the failing app's Process environment** if a safe diagnostic check is available.
- **Identify the actual launcher**: Explorer, Windows Terminal, IDE, service, Task Scheduler, CI runner, or WSL.
- **Remember child creation time**: environments are normally copied at launch, not synced bidirectionally.
- **Do not treat New Tab as a fresh environment** if the terminal host still holds old values.
- **Do not treat `WM_SETTINGCHANGE` as a synchronous broadcast** updating every running process.
- **Know when the app reads config**: startup, every operation, reload, or cached.
- **Do not equate environment with already-open resources**: files, sockets, and resolved executables do not switch on their own.
- **Use CMD `set` for Process**, not confusing it with persistent `setx`.
- **Use PowerShell `$env:VAR` for Process**, and targeted APIs when reading User/Machine.
- **Do not use `setx PATH` to append to current PATH** due to duplication/truncation/semantic risks.
- **Distinguish `Get-Command` from `where.exe`** when looking up executables.
- **Verify the actual executable** and version, not merely whether PATH contains a directory.
- **Do not edit Machine environment casually**; require permissions, impact checks, and rollback.
- **Do not print the entire environment to logs** because it may contain sensitive data.
- **Do not place untrusted directories at the front of PATH** for privileged jobs.
- **Services and Task Scheduler have separate accounts/launchers**; desktop User PATH does not automatically reach them.
- **Long-lived CI runners can keep an old PATH** even when new jobs are spawned.
- **Windows PowerShell/CMD/WSL/Git Bash have different syntax and paths**.
- **Prefer job-local configuration** if only one workflow needs changes.
- **Restart in a controlled manner**, not rebooting the whole machine by reflex.
- **Verify with a newly created/reloaded process in the exact context**, checking both exit code and data.
- **Save original values and a rollback plan** before any persistent User/Machine edit.

---

**Takeaway:** On Windows, **every running application has its own environment block**; new processes normally receive a copy from their launcher at creation time. Editing **User/Machine** variables changes only persistent configuration, **without overwriting the environment of every active process**. <code>WM_SETTINGCHANGE</code> may notify interested apps/launchers to refresh their settings, yet does not guarantee every app reacts. CMD <code>set</code> and PowerShell <code>$env:</code> modify the current process's environment, while <code>setx</code> or User/Machine-targeted APIs persist within their respective scopes. When a tool still cannot find a new PATH, identify the **exact launcher, process, account, inheritance timing, and cached configuration** before deciding to open a new shell, reload, or restart. Safe configuration is **properly scoped, preserves PATH, is testable, and can be rolled back**.
