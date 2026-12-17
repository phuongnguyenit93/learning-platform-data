# Process, User, and Machine Scopes

You open PowerShell and run `$env:MY_TOOL_HOME = 'C:\Tools'`; in that window, the program receives the new value. However, when you open another terminal, the variable may be gone. Conversely, you edit a variable in the Windows **Environment Variables** UI, yet the already-open PowerShell still displays the old value. Or you put a path into `Path` at the User scope, and then a service running under another account cannot find the executable.

These behaviors usually come from confusing the three environment variable scopes on Windows:

- **Process:** the actual environment of **a running process**, typically inherited when creating child processes.
- **User:** environment values **persisted for a Windows account**, used when the environments of new processes are constructed by Windows/launcher mechanisms.
- **Machine:** environment values **persisted at the machine level**, applied as a shared configuration source for future processes according to system policy.

This lesson belongs to the **Windows Environment** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to understand environment variables when running CMD, PowerShell, and native programs; know how to query and edit the right scope, distinguish the **active** value from the **stored** value, protect `Path`/`PATHEXT`, and diagnose "works in this terminal, fails in another" issues. The examples prioritize **read-only operations or temporary Process-level changes**, avoiding edits to real User/Machine configurations without a clear need.

## 1. Mental Model: Process Is a Snapshot, User and Machine Are Configuration Sources

In Windows, each process has an **environment block**: a collection of **name → value** pairs, such as `TEMP`, `USERNAME`, `PATH`, and `COMSPEC`. Programs and shells inside that process read the variables that the **process currently holds**, rather than querying the registry on every variable expansion.

User and Machine, by contrast, are **persistent configuration sources**. When a new process is created, the process-creation component may construct the environment from system and user sources, or **copy the parent process's environment**, or even supply a custom block.

```mermaid
flowchart TD
    M["Machine variables<br/>system configuration"] --> L["Environment construction mechanism<br/>at logon/launch"]
    U["User variables<br/>account configuration"] --> L
    L --> E["Launcher environment block<br/>e.g., Explorer, terminal host"]
    E --> P["PowerShell/CMD process"]
    P -->|"inherits snapshot at creation"| C["Child process"]
    P -->|"modifies $env: or set"| P
    M -.->|"does not automatically rewrite every running process"| P
    U -.->|"does not automatically rewrite every running process"| P
```

**The diagram is a conceptual model**, not a guarantee that the variable-merging order is identical across all launchers, services, sessions, and Windows versions. A new process usually inherits the environment of the **program that actually creates it**, rather than automatically re-reading all User/Machine values from the registry.

### 1.1. Quick Comparison Table

| Property | Process | User | Machine |
| --- | --- | --- | --- |
| Primary target | A running process and the children that inherit it. | Persistent configuration for an account. | Shared machine-wide persistent configuration. |
| Automatically persisted for future logons? | **No** if only Process is modified. | **Yes** when written via an appropriate API/tool. | **Yes** when written via an appropriate API/tool. |
| Immediately active in the current PowerShell/CMD? | Yes, when modifying that process's own environment. | **Does not automatically** update already-open processes. | **Does not automatically** update already-open processes. |
| Modification permissions | Usually only requires permissions of the running process. | Permissions for the corresponding account's configuration. | Usually requires administrative privileges/permitted policy. |
| Where is the data stored? | Environment block in the process. | Typically in the registry under `HKCU\Environment`. | Typically in the registry under Session Manager's Environment key. |
| How to view in PowerShell | `$env:NAME`, `[Environment]::GetEnvironmentVariable(..., 'Process')`. | `[Environment]::GetEnvironmentVariable(..., 'User')`. | `[Environment]::GetEnvironmentVariable(..., 'Machine')`. |
| Appropriate use cases | Testing, wrapper scripts, temporary job variables, child processes. | User-specific tools, intentional workstation configuration. | Shared toolchains/policies requiring administration. |

**A Process change is not a "change to all processes."** A User/Machine change is not a "live update command for all open processes."

## 2. Process: The Actual Environment of the Current Process

In PowerShell on Windows:

```powershell
$env:DEMO_SCOPE = 'process-only'
"Current value: $env:DEMO_SCOPE"
```

`$env:DEMO_SCOPE` reads/writes the environment variable of the **current PowerShell process**. Other programs opened earlier do not automatically change. When PowerShell exits, this assignment **is not automatically saved to User/Machine configuration**.

In CMD:

```bat
set "DEMO_SCOPE=process-only"
echo %DEMO_SCOPE%
```

CMD's `set` command also sets a variable in the **current CMD's environment**. It does not persist to User/Machine. The `set "NAME=VALUE"` form helps avoid accidentally turning trailing whitespace into part of the value; the outer quotes are not part of the value under this syntax.

### 2.1. Environment Variables Are Process Data, Not Internal Shell Variables

PowerShell also has regular variables:

```powershell
$localValue = 'shell-variable'
$env:DEMO_SCOPE = 'environment-variable'

"PowerShell variable: $localValue"
"Environment variable: $env:DEMO_SCOPE"
```

`$localValue` is a PowerShell variable and does not automatically become an environment variable for native applications. `$env:DEMO_SCOPE` lives in the environment block so that child programs can normally receive it.

Similarly, `Set-Variable` or the `set` alias **in PowerShell** is not the same as the built-in `set` **in CMD**. When translating commands between the two shells, you must determine whether you are manipulating a PowerShell variable or a Windows environment variable.

### 2.2. Process Has No System-Wide Shared Scope

Two running PowerShell windows are **two separate processes**. If window A assigns `$env:DEMO_SCOPE`, window B is not automatically updated. A third application does not receive the value simply because a variable has the same name on the machine.

If you truly need to pass data between two already-existing processes, use an appropriate communication mechanism such as a file, pipe, socket, database, API, or other IPC. **Environment variables are not shared memory for directly synchronizing running processes.**

## 3. How Do Child Processes Receive Their Environment?

When a process creates a child, the operating system and process-creation API usually allow the child to **inherit a copy of the environment** from the parent; the launcher can also specify a custom environment block.

Example in PowerShell on Windows:

```powershell
$env:DEMO_SCOPE = 'inherited-by-child'

& $env:ComSpec /d /c 'set DEMO_SCOPE'
```

On standard Windows systems, `$env:ComSpec` points to `cmd.exe`. A child CMD invoked directly from PowerShell will see the `DEMO_SCOPE` variable if no launcher modifies the environment.

**Key pattern:**

```text
Parent PowerShell: DEMO_SCOPE=inherited-by-child
       |
       +-- child cmd.exe: starts with DEMO_SCOPE=inherited-by-child
       |
       +-- child app.exe: usually receives DEMO_SCOPE similarly
```

The fact that a child inherits the initial value does not mean the child keeps a live link to the parent's variable. After launch:

- Parent changes its environment: the child **does not automatically sync**.
- Child changes its environment: the parent **does not automatically change**.
- A new child created later: usually inherits a snapshot **at the time the child is created**, if the launcher does not customize it.

### 3.1. Experiment: Modify Only Process and Restore State

The PowerShell snippet below modifies a test variable name in the **current Process**, runs a child CMD to read it, and then restores the previous value. It **does not write to the User/Machine registry**.

```powershell
$name = 'LP_SCOPE_PROCESS_DEMO'
$before = [Environment]::GetEnvironmentVariable(
    $name,
    [EnvironmentVariableTarget]::Process
)

try {
    [Environment]::SetEnvironmentVariable(
        $name,
        'child-can-see-this',
        [EnvironmentVariableTarget]::Process
    )

    "Parent: $env:LP_SCOPE_PROCESS_DEMO"
    & $env:ComSpec /d /c 'set LP_SCOPE_PROCESS_DEMO'
}
finally {
    [Environment]::SetEnvironmentVariable(
        $name,
        $before,
        [EnvironmentVariableTarget]::Process
    )
}
```

When `before` is `$null` (variable not present), the restore command removes the temporary Process value. If the test name already existed, the previous value is restored. Behavior with empty values may differ across PowerShell/.NET versions; the example uses an uncommon name to reduce collisions.

**Do not run the example in a PowerShell session holding a special hard-to-recreate environment** without understanding the code. The `finally` block helps restore on normal PowerShell errors, though it is not guaranteed to run if the process is forcibly terminated.

### 3.2. Why Might Opening a New PowerShell Still Show the Old Value?

Suppose you edit `User:MY_TOOL` in the Registry or GUI. An already-open **Windows Terminal** may still hold the old environment block. New PowerShell tabs created by that terminal host may continue inheriting the old block, depending on how the host constructs environments.

Similarly, a long-running IDE, CI agent, or service manager may spawn children with variables loaded when the manager started. **Opening a new tab does not necessarily rebuild the environment from the User/Machine registry.**

## 4. User: Account-Specific Persistent Environment Configuration

The **User** scope stores values for a Windows account, typically under the registry key:

```text
HKEY_CURRENT_USER\Environment
```

`HKEY_CURRENT_USER` (HKCU) is the registry hive of the **account running the process**. If you use a different account, another session, or a service account, the **User environment is different**.

### 4.1. Reading User Scope with PowerShell

```powershell
[Environment]::GetEnvironmentVariable(
    'DEMO_SCOPE',
    [EnvironmentVariableTarget]::User
)
```

This command queries the value stored at the User scope. It **does not necessarily match** `$env:DEMO_SCOPE` in the currently running PowerShell.

For a name that does not exist in User scope, the API typically returns `$null`. Do not infer from Process having a value that User scope must also have a value.

### 4.2. Writing User Scope Is a Persistent Change

The .NET/PowerShell syntax to write a User variable:

```powershell
# ILLUSTRATION ONLY: modifies persistent account configuration.
[Environment]::SetEnvironmentVariable(
    'LP_DEMO_USER_SETTING',
    'example-value',
    [EnvironmentVariableTarget]::User
)
```

This command actually **writes User configuration**, not just modifying the current Process. To delete a User variable you own:

```powershell
# ILLUSTRATION ONLY: deletes the User configuration with this name.
[Environment]::SetEnvironmentVariable(
    'LP_DEMO_USER_SETTING',
    $null,
    [EnvironmentVariableTarget]::User
)
```

**Do not run the two commands above as a default test on a work machine.** Only edit variables you own, after checking for name collisions with other applications and preparing a rollback plan. In particular, **do not delete or overwrite `Path`, `TEMP`, `USERPROFILE`, or organization-managed variables** just to test scopes.

### 4.3. User Does Not Mean "One Process Only"

User is a **long-term configuration source for the account**. Many future processes under that account can receive it when a launcher builds an appropriate environment. It is not tied to a single CMD window, nor does it automatically create an "instantly shared" variable across running CMD/PowerShell instances.

If an active application receives an environment change notification, the application **may** decide to reload its configuration; however, that is application/launcher logic, not Windows overwriting every process's environment block.

## 5. Machine: Machine-Wide Persistent Environment Configuration

The **Machine** scope is typically stored in the system registry key:

```text
HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment
```

A Machine variable can contribute to the default environment of many accounts, depending on how Windows and launchers construct process environments. Modifying Machine scope usually requires **administrative privileges** or specifically granted registry permissions.

### 5.1. Reading Machine Scope

In PowerShell:

```powershell
[Environment]::GetEnvironmentVariable(
    'DEMO_SCOPE',
    [EnvironmentVariableTarget]::Machine
)
```

Reading Machine scope does not always require admin privileges. However, some policies may restrict permissions or visibility of values.

### 5.2. Writing Machine Scope Has Broad Impact

Syntax to write Machine scope:

```powershell
# ILLUSTRATION ONLY, DO NOT RUN: modifies machine-level configuration.
[Environment]::SetEnvironmentVariable(
    'LP_DEMO_MACHINE_SETTING',
    'example-value',
    [EnvironmentVariableTarget]::Machine
)
```

Do not use this example as an experiment on a production/work machine. Editing the Machine environment is a **high-impact administrative change**: future processes, services, toolchains, or other accounts may be affected.

If a real change is needed, follow your organization's configuration management process, verify permissions, back up old values, identify applications/agents needing restart, and have a rollback plan. **Running PowerShell as administrator does not make an incorrect change safe.**

### 5.3. Machine Is Not a Kernel Environment Shared by All Processes

There is no single Machine environment block "live-attached" to every running process. Machine data is stored at the system level, while each process still has its **own environment** created before or after the change.

A service may have its own environment configured via Service Control Manager, its service account, a manager, or additional application variables. Changing the Machine environment **does not guarantee** a running service will pick up the new value; restarting the service/manager via the proper procedure is sometimes required.

## 6. Same Variable Name Across Multiple Scopes: Which One Takes Effect?

Suppose both Machine and User have `APP_MODE` with different values, while a running PowerShell sets `$env:APP_MODE='local-test'`.

Three values can coexist **in three different places**:

| Where it is read | Example value | What it reflects |
| --- | --- | --- |
| `[Environment]::GetEnvironmentVariable('APP_MODE','Machine')` | `machine-default` | Value stored at Machine. |
| `[Environment]::GetEnvironmentVariable('APP_MODE','User')` | `user-choice` | Value stored at User for the current account. |
| `$env:APP_MODE` or target `'Process'` | `local-test` | Value that the current PowerShell **is actively using**. |

When Windows constructs a normal user environment, a same-named User value generally takes precedence in configuration merging, but **you should not apply a single simple precedence rule to every process/launcher**: a launcher can supply its own environment block, a parent can override, and services have their own mechanisms. In particular, **`Path` has special User/Machine merging behavior** and should not be treated like a regular variable overwritten as a single string.

What is decisive for **a running program** is the **value inside that process's own environment**, not the value you observe in a particular registry scope.

### 6.1. PowerShell: Inspect All Three Scopes Without Changing Anything

```powershell
$name = 'APP_MODE'

foreach ($scope in @('Process', 'User', 'Machine')) {
    $value = [Environment]::GetEnvironmentVariable($name, $scope)

    if ($null -eq $value) {
        ('{0}: <not defined>' -f $scope)
    }
    else {
        ('{0}: [{1}]' -f $scope, $value)
    }
}
```

This is a **read-only** pattern. Replace `APP_MODE` with the name you want to check. Do not use the output to publicly expose variables containing tokens, passwords, or private data.

**Note:** PowerShell can interpret `$scope:` according to variable scope/drive syntax rules. Therefore, the example above uses a **format string** to build the output line instead of placing `:` immediately after the variable name. In other scripts, you can also write `${scope}:` to clarify the variable name boundary:

```powershell
'{0} = [{1}]' -f $scope, $value
```

In production code, explicit formatting is usually easier to read and less prone to parser errors.

### 6.2. Modify the Right Scope Instead of Only Looking at Matching Names

If you run:

```powershell
$env:APP_MODE = 'local-test'
```

you have changed **Process**, not User. If you run:

```powershell
[Environment]::SetEnvironmentVariable(
    'APP_MODE', 'user-choice', 'User'
)
```

you have written **User** via .NET. The current Process may **still** see `local-test`, because a registry change does not automatically alter the existing environment block.

Do not write code that reads User, writes Process, and claims "User has been changed." Clearly identify the **read target**, **write target**, and **when the application needs to receive the value**.

## 7. PowerShell: `$env:`, `Env:`, and the `System.Environment` API

In PowerShell, environment variables are exposed through the **Environment provider**, with the `Env:` drive.

Read-only examples:

```powershell
$env:PATH
Get-ChildItem Env:
Get-Item Env:PATH
```

These commands display the environment **of the current PowerShell**. They do not separately list all stored User and Machine configurations.

### 7.1. Common Commands

| PowerShell syntax | Primary scope | Notes |
| --- | --- | --- |
| `$env:DEMO = 'x'` | Current Process. | Children launched afterward normally inherit it. |
| `$env:DEMO` | Read current Process. | May differ from User/Machine registry. |
| `Get-ChildItem Env:` | List Process environment. | Easy to leak sensitive info when sharing output. |
| `Remove-Item Env:DEMO` | Remove variable from current Process. | Does not delete User/Machine configuration. |
| `[Environment]::GetEnvironmentVariable('DEMO','Process')` | Read Process. | Corresponds to the active environment block. |
| `[Environment]::GetEnvironmentVariable('DEMO','User')` | Read stored User value. | Windows-specific with respect to registry persistence. |
| `[Environment]::GetEnvironmentVariable('DEMO','Machine')` | Read stored Machine value. | Does not automatically reflect every process. |
| `[Environment]::SetEnvironmentVariable('DEMO','x','User')` | Persist User. | Does not update `$env:DEMO` immediately by default. |
| `[Environment]::SetEnvironmentVariable('DEMO','x','Machine')` | Persist Machine. | Higher privileges and broader impact. |

In the example calls, PowerShell can convert the strings `'User'`/`'Machine'` to the `System.EnvironmentVariableTarget` enum. For more strongly typed code:

```powershell
[Environment]::GetEnvironmentVariable(
    'DEMO',
    [EnvironmentVariableTarget]::Process
)
```

### 7.2. Removing from Process Differs from Removing from User/Machine

Removing a test Process value:

```powershell
Remove-Item Env:LP_SCOPE_PROCESS_DEMO -ErrorAction SilentlyContinue
```

This command **does not** remove that name from the User/Machine registry. Conversely, `SetEnvironmentVariable(name, $null, 'User')` deletes the persistent **User** value; if a running Process holds a copy, it may continue using its copy until changed separately.

### 7.3. Empty Values, Missing Variables, and PowerShell Versions

On Windows, environment variable names are case-insensitive in standard lookups, but **values** can still have case significance to applications. Assigning an empty string to `Env:` varies across PowerShell/.NET versions: some older versions treat assigning `''` as deleting the variable, while newer versions allow distinguishing an empty value from an undefined variable under the corresponding rules.

When writing scripts portable between Windows PowerShell 5.1 and PowerShell 7+:

- Use exact variable names; do not rely on case differences to create two variables.
- Use `$null` or an **explicit** delete operation when you want a variable not to exist.
- Use explicit tests to distinguish *undefined* from *empty* if the application depends on it.
- Check the version and platform before relying on provider/encoding details.

Do not assume `$null` and `''` are identical in all cases.

## 8. CMD: `set` Is Process, `setx` Is Persistent Configuration

In **Command Prompt (`cmd.exe`)**:

```bat
set "DEMO_SCOPE=from-current-cmd"
echo %DEMO_SCOPE%
```

sets a variable **in the current CMD process**. For children spawned from CMD, the variable can be inherited under Windows mechanisms. When CMD closes, values set via `set` are not automatically written to User/Machine.

### 8.1. Listing and Inspecting Variables in CMD

```bat
set
set PATH
echo %PATH%
```

- `set` with no arguments usually lists the environment of the **current CMD**.
- `set PATH` lists variable names starting with the prefix `PATH` per CMD rules.
- `echo %PATH%` expands the variable into a string as soon as CMD parses the line.

**Do not post raw `set` output to public issues**: the environment may contain secrets, internal URLs, hostnames, or private paths.

### 8.2. `setlocal` and `endlocal` Limit Changes in Batch Scripts

In a `.cmd`/`.bat` file:

```bat
@echo off
setlocal

set "LP_SCOPE_CMD_DEMO=inside-batch"
echo In batch: %LP_SCOPE_CMD_DEMO%

endlocal
```

`setlocal` starts a local environment scope for the batch file; `endlocal` restores the environment state per CMD rules. This is a technique to prevent a batch file from unintentionally altering the calling CMD's environment.

Complex cases with `endlocal & set ...`, delayed expansion, or nested batch calls have their own parsing rules; do not treat `setlocal` like Bash `local` or a filesystem sandbox.

### 8.3. `setx` Writes Persistent Values, Does Not Update Open CMD

Windows includes the `setx` utility, commonly used as:

```bat
rem ILLUSTRATION ONLY, DO NOT RUN: writes persistent User variable.
setx LP_DEMO_USER_SETTING example-value
```

And a Machine variant:

```bat
rem ILLUSTRATION ONLY, DO NOT RUN: requires Machine privileges and policy.
setx LP_DEMO_MACHINE_SETTING example-value /M
```

These examples **modify real configuration** if run; they are not Process-only exercises. `setx` generally **does not change the variable in the calling CMD itself**. Thus:

```bat
setx DEMO_SCOPE new-value
echo %DEMO_SCOPE%
```

may still print the old value or nothing, even though the User store has changed. Opening a new terminal only receives the new value if the terminal's launcher constructs an updated environment.

### 8.4. Why Avoid `setx PATH ...`?

`setx` has documented risks across Windows/tooling versions:

- Length limits/truncation in certain versions and contexts (historically `setx` has a **1,024-character** limit for the written value).
- Expanding variable references and losing the original reference structure, such as `%SystemRoot%` segments.
- Overwriting the entire `Path` instead of safely appending a single entry.
- Not updating the running Process.
- With `/M`, the impact scope is Machine and usually requires administrative privileges.

**Do not edit User or Machine Path by running `setx PATH "%PATH%;..."`**. `%PATH%` in the current CMD is usually already the **effective combined string** from multiple sources; writing it wholesale into one scope can duplicate entries, create value loops, or break precedence.

If a persistent change is needed, prefer the Environment Variables UI or controlled API/automation that reads the **exact target scope**, backs up, and verifies after writing.

## 9. Where Are User/Machine Stored in the Registry?

Common locations on Windows:

| Scope | Common registry key | Meaning |
| --- | --- | --- |
| User | `HKEY_CURRENT_USER\Environment` | Persistent environment configuration for the current account. |
| Machine | `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment` | Persistent machine-wide environment configuration. |
| Process | **No single Process registry key** | Environment block belonging to a running process. |

**Read-only** examples from CMD:

```bat
reg query "HKCU\Environment"
reg query "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment"
```

**Note:** `reg query` can print many values, including sensitive paths or internal configurations. When looking up a specific variable, you can use the tool's `/v NAME` parameter to reduce exposed data.

### 9.1. Registry Queries and .NET Queries Are Not Completely Identical

The registry can store value types such as `REG_SZ` or `REG_EXPAND_SZ`; a string containing `%SystemRoot%` can be processed according to expansion rules when the environment is constructed. .NET APIs and registry tools may present/interpret values differently in some situations.

When investigating an unusual `Path`, distinguish:

1. **Raw stored value** in the registry (unexpanded paths or references).
2. **Value returned by the API** for a specific scope.
3. **Actual active Process value** after the environment has been constructed/overridden.

Do not use a single registry read to conclusively infer what environment an application actually has.

### 9.2. Do Not Edit the Registry Directly When Unnecessary

`reg add`, `reg delete`, or Registry Editor can change persistent variables without checking application contracts. A bad write to `Path` can affect many programs, including after the next logon.

Prefer the Windows Environment Variables UI or APIs designed for environment variables, following configuration change policies. If direct registry editing is unavoidable, you must understand registry value types, expansion behavior, change notifications, permissions, and rollback; this lesson **does not require** performing that operation.

## 10. Do User/Machine Changes Reach Every Open Terminal?

**Not automatically.** Windows does not force every running process to alter its environment block just because the User or Machine registry changed.

Windows has a mechanism to broadcast a **`WM_SETTINGCHANGE`** message with content related to `Environment`, giving interested applications/launchers an opportunity to detect that configuration has changed. However:

- Applications may not handle the message.
- Services, terminal hosts, IDEs, or processes without an appropriate message loop may not reload.
- New children may inherit the **old** environment from a running parent.
- A process that set a Process variable itself will not automatically drop its override when the registry changes.
- CI/containers/remote sessions may construct environments according to their own policies.

Therefore, there is no single answer valid for every situation such as "just open a new tab" or "always reboot the machine."

### 10.1. How to Diagnose After Editing a Persistent Variable

1. Read the exact User/Machine scope via API to confirm the **stored** value.
2. Read `$env:NAME` in the current PowerShell to confirm the **Process value**.
3. Identify the process that actually **spawns the new terminal**: Explorer, Windows Terminal, IDE, SSH server, CI agent, or service manager.
4. Check whether it has updated its environment; if not, **close/reopen the launcher following safe procedures**, log off/log on, or restart the service when appropriate.
5. Open a new session and inspect the Process scope right inside that session.
6. If it differs from expectations, check same-named variables in User/Machine, process overrides, and profile/startup scripts.

**Do not restart services or request a reboot just to test.** In an organizational environment, restarting can disrupt others' work; confirm the owner and an appropriate time.

### 10.2. PowerShell Profile Differs from Windows User Scope

A PowerShell profile may contain:

```powershell
$env:APP_MODE = 'from-profile'
```

Each time an applicable PowerShell loads that profile, it **sets the variable in Process**. This is **not** a write to the User environment registry, even though the profile resides in the user's directory and runs across many sessions.

Conversely, a User variable written to the registry can appear in processes **not running PowerShell**, if the launcher constructs the environment from that source. Do not confuse `$PROFILE` with the `'User'` argument of `[Environment]::SetEnvironmentVariable`.

## 11. `Path` Is a Special Case: Scope Merging and Executable Lookup

On Windows, the `Path`/`PATH` variable contains a list of directory paths, typically separated by **`;`**. CMD, PowerShell, and native process launching mechanisms have executable lookup rules involving `Path`, though they are **not completely identical**.

### 11.1. Merging Machine Path and User Path

When Windows builds a standard user environment, `Path` from Machine and User are normally **combined** using a special rule rather than simply letting User replace Machine entirely as with an ordinary variable.

Illustration:

```text
Machine Path: C:\Windows\System32;C:\Windows
User Path:    C:\Users\Example\Tools
Effective Process Path (illustrative):
              C:\Windows\System32;C:\Windows;C:\Users\Example\Tools
```

**Illustrative only**, not the actual value on your machine, nor a guarantee that every launcher preserves the same order or string. Processes or launchers may add, drop, reorder, or set a custom `Path`.

Therefore, when comparing:

```powershell
$env:Path
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
```

the three strings can differ without it **being an error**. `Process Path` is usually what matters most when finding the executable that **a specific process** will invoke.

### 11.2. Finding Executables in Context

In CMD:

```bat
where cmd
echo %PATH%
echo %PATHEXT%
```

In PowerShell:

```powershell
Get-Command cmd.exe -All
Get-Command git -All
$env:Path
$env:PATHEXT
```

- `where.exe`/`where` in CMD context finds files/executables according to the tool's rules.
- `Get-Command` shows how PowerShell resolves commands, including aliases/functions/cmdlets depending on the name.
- `PATHEXT` affects command extension lookup on Windows in applicable contexts.
- `CreateProcess`, CMD, and PowerShell have precedence rules beyond `Path` itself, so do not deduce exact behavior solely from string order.

In PowerShell, `where` can be an alias for `Where-Object`; when you need the Windows utility, use `where.exe` to avoid ambiguity.

### 11.3. Temporarily Adding to Path in Process Without Writing to Registry

PowerShell example **modifying Process only**:

```powershell
$toolDirectory = Join-Path $HOME 'Tools'

if (Test-Path -LiteralPath $toolDirectory -PathType Container) {
    $entries = $env:Path -split ';'

    if ($entries -notcontains $toolDirectory) {
        $env:Path = "$env:Path;$toolDirectory"
    }
}
```

The example appends to the end of `Path` to reduce the risk of **shadowing** existing system executables. It also has limitations:

- It does not normalize slash variants, trailing `\`, junctions/symlinks, or environment references.
- `-notcontains` is a match suitable for a simple string list, not a complete path canonicalizer.
- Only add **trusted** directories managed by you or your organization.
- It does not guarantee the program in the directory has the desired version and signature.
- It does not update the User/Machine store; the change is lost when the Process exits.

In **critical scripts**, use verified executable paths or a versioned toolchain manager instead of mutating `PATH` and hoping the right command gets selected.

## 12. When Should You Choose Process, User, or Machine?

| Need | Usually appropriate scope | Explanation |
| --- | --- | --- |
| Test configuration for one command or one script. | **Process** | Easy to limit; leaves no registry changes. |
| Pass a temporary token to a child in a job. | **Process** or dedicated secret channel. | Avoids persisting secrets, though environment/process logs must still be protected. |
| Add a personal CLI for a user account, per policy. | **User** when persistence is needed. | Does not affect all other accounts. |
| Managed machine-wide shared toolchain. | **Machine** when authorized and required. | Requires change management for future users/processes. |
| Variable specific to a Windows Service. | **Service/manager configuration** if supported. | Cleaner operational boundary than writing machine-wide Machine scope. |
| Per-job value in CI. | CI **job/process environment**. | Reproducible, explicit dependencies, avoids runner registry pollution. |
| A variable for running apps to update immediately. | **No environment scope solves this directly** | Use IPC/reloadable configuration; do not treat User/Machine as shared memory. |
| Change PATH for a single terminal session. | **Process** | Prevents experimental changes from affecting later sessions. |
| Shared configuration across containers. | **Orchestrator/job specification** | Host Windows registry is not automatically the container's environment source. |

**Decision questions:** **how long** must the variable exist, **who is allowed to see it**, **which processes need to receive it**, **who owns rollback**, and **when does the launcher create a new environment**?

## 13. Access Permissions and Security Risks

Environment variables are a convenient way to pass configuration, **not a secure secret vault by default**.

### 13.1. Why Not Put Secrets Arbitrarily in User/Machine?

- Values are stored persistently and can be exposed via admin tools, logs, dumps, or inspection mechanisms with appropriate permissions.
- Every child process inheriting the environment may unintentionally receive unnecessary data.
- Debuggers or scripts like `Get-ChildItem Env:` may print tokens.
- Machine scope broadens configuration exposure compared to a job-scoped variable.
- Setting a variable for an account does not grant read access exclusively to one program.

For credentials, prefer a **secret store/job- or app-scoped issuance mechanism** with permission management, expiration, and rotation. If passing via environment is unavoidable, restrict lifetime, receiving processes, logging, and access permissions.

### 13.2. `PATH` and `PATHEXT` Are Inputs Affecting Execution

Putting a directory writable by others at the front of `PATH` can cause names like `git`, `python`, or `node` to resolve to a different file. `PATHEXT` can affect which extensions are tried.

For a Machine or User variable capable of altering many processes' environments:

1. Verify executable sources.
2. Check `Path` order in the **actual Process**.
3. Avoid adding untrusted temporary/CWD directories.
4. Pin versions and use explicit paths for sensitive operations.
5. Never take command names from user data and concatenate them into shell strings for `cmd /c` or `Invoke-Expression`.

### 13.3. Admin Privileges Are Not a Reason to Write Machine

Even when running PowerShell as administrator, use the **least impactful** scope. If a tool is only for one user, writing Machine can cause machine-wide `PATH` conflicts. If a variable is only needed for one task, Process or job configuration is better than User.

This principle is **least privilege for configuration**, not just process permissions.

## 14. Error-Prone Differences Between PowerShell and CMD

| Question | PowerShell | CMD |
| --- | --- | --- |
| Read Process variable | `$env:NAME` | `%NAME%` |
| Set Process variable | `$env:NAME = 'value'` | `set "NAME=value"` |
| Remove Process variable | `Remove-Item Env:NAME` | `set "NAME="` |
| List Process | `Get-ChildItem Env:` | `set` |
| Write User | `.NET SetEnvironmentVariable(..., 'User')` | `setx NAME VALUE` or appropriate tool |
| Write Machine | `.NET SetEnvironmentVariable(..., 'Machine')` | `setx NAME VALUE /M` or admin tool |
| Limit variable in script | Variable and process scopes; `Env:` remains the process environment. | `setlocal`/`endlocal` in batch. |
| Shell-internal variables | `$name`, `$script:name`, etc. | `set` manipulates CMD environment; no PowerShell variable model. |
| How to check executable | `Get-Command`, `where.exe` if needed. | `where`, `%PATH%`, `%PATHEXT%`. |
| Help sources | `Get-Help`, `about_Environment_Variables`. | `help set`, `set /?`, `setx /?`. |

Commands with the same name can have different meanings: `set` in PowerShell is usually an alias for `Set-Variable`, whereas in CMD it is the environment built-in. `where` in PowerShell is usually an alias for `Where-Object`, whereas in CMD it is a file-finding utility. **Always identify the shell before copying syntax.**

### 14.1. `%` Syntax and `$env:` Are Not Directly Interchangeable

In CMD:

```bat
echo %DEMO_SCOPE%
```

In PowerShell:

```powershell
"Demo: $env:DEMO_SCOPE"
```

If you write `%DEMO_SCOPE%` in PowerShell as literal text, it is not expanded as in CMD. If you write `$env:DEMO_SCOPE` in CMD, CMD does not understand it the PowerShell way.

When invoking `cmd /c` from PowerShell, pay attention to **both PowerShell and CMD parsers**; quoting and special characters like `&`, `|`, `^`, `%`, and `!` can be processed at different layers. Do not concatenate command strings with untrusted input.

### 14.2. CMD Expands Variables Early Inside Parenthesized Blocks

Example in a `.cmd` file:

```bat
@echo off
setlocal EnableDelayedExpansion
set "COUNT=0"

for /L %%I in (1,1,3) do (
    set /a COUNT+=1
    echo !COUNT!
)

endlocal
```

`!COUNT!` undergoes delayed expansion when delayed expansion is enabled. `%COUNT%` inside a parenthesized block can be expanded **at the moment the parser reads the whole block**, yielding stale results.

Delayed expansion can alter data containing `!`; do not enable it blindly for arbitrary pathnames or input.

## 15. Safe Experiment: Separating the Three Sources with Read Operations

A **read-only, no-registry-write** exercise in PowerShell:

```powershell
$names = @('TEMP', 'Path', 'DEMO_SCOPE')

foreach ($name in $names) {
    Write-Output "Variable: $name"

    foreach ($target in @(
        [EnvironmentVariableTarget]::Process,
        [EnvironmentVariableTarget]::User,
        [EnvironmentVariableTarget]::Machine
    )) {
        $value = [Environment]::GetEnvironmentVariable(
            $name, $target
        )

        if ($null -eq $value) {
            Write-Output ('  {0}: <undefined>' -f $target)
        }
        else {
            Write-Output ('  {0}: {1}' -f $target, $value)
        }
    }
}
```

Values you may observe include:

- `TEMP` specific to Process supplied by the launcher.
- `Path` in Process longer/different than User or Machine.
- `DEMO_SCOPE` absent from all three scopes if not yet defined.

**Do not publicly post the full output** because `Path`/`TEMP` may contain account names, personal paths, or internal locations. Redact sensitive information before sharing.

### 15.1. When Results Differ from Expectations, Ask the Right Questions

Example:

```text
Process APP_MODE = local
User APP_MODE    = dev
Machine APP_MODE = prod
```

It is not "Windows has three conflicting variables and two must be deleted." These are three configuration layers. Ask **which process is running the app**, **where it received its value from**, and **whether the goal is to change the current instance or future processes**.

If you want Process to temporarily use `dev`:

```powershell
# Illustration: Process only, does not modify User registry.
$env:APP_MODE = 'dev'
```

If you want every new process in a job to use `dev`, it is better to declare it in the **launcher/job definition**. If you want it persisted for the account, you need proper authorization and a process for editing User scope, not just assigning `$env:`.

## 16. Why Might a New Process Not Have the Newly Edited User/Machine Value?

Common causes:

1. **Old launcher:** Windows Terminal/IDE/Explorer or agent has not refreshed its environment.
2. **Child inherits old snapshot:** a new `cmd.exe` spawned from an old PowerShell.
3. **Process override:** a script/profile sets `$env:NAME` or CMD `set NAME=...`.
4. **Different account scope:** a service runs under a separate account; HKCU differs from the signed-in user.
5. **Same-named variable:** User and Machine have different values; environment construction determines the effective value.
6. **Special Path merging:** cannot be deduced from a single registry `Path` alone.
7. **Expandable registry type:** the value contains references requiring expansion during environment construction.
8. **Runner/container customizes environment:** job configuration can alter variables outside the registry.
9. **PowerShell profile:** resets Process variables at shell startup.
10. **Missing permissions/wrong registry view:** actual tool or account is not what you assumed.

Do not repeatedly edit the User/Machine store before identifying **which process has the wrong value and where it was spawned from**. Repeated writes can create a configuration history that is hard to roll back.

## 17. Variables in Services, Scheduled Tasks, CI, and Containers

### 17.1. Windows Service

A Windows Service can be started by Service Control Manager, running under LocalSystem, NetworkService, or a dedicated service account. The logged-in user's **User** scope is not the service's User scope by default.

A running service has its own environment. If Machine scope changes, check **the mechanism by which the service receives its environment** and the proper restart/refresh procedure. Do not restart critical services just to guess variables.

### 17.2. Task Scheduler

A Scheduled Task may run when no desktop session is open or under a different account. The variables it receives depend on the task configuration, account, launcher, and execution environment.

Do not assume a task has all variables from your interactive PowerShell; provide data via the task definition, an appropriate config file, or a managed wrapper.

### 17.3. CI Runner

CI runners and long-lived agents can inherit the environment from when the service/runner started. If a job needs a toolchain, declare the variables right in the job or runner config rather than relying on a `setx` run from a developer terminal.

Jobs may also use **process isolation** or containers. The Windows host's Machine/User environment is not necessarily passed automatically into a container and usually **should not** be passed wholesale due to risks of leaking configuration/secrets.

### 17.4. WSL and Unix Shells

In WSL Bash:

```bash
export DEMO_SCOPE='bash-process'
```

is a variable of the **Bash/Unix process** environment and eligible children, not a direct write to `HKCU\Environment` or `HKLM\...\Environment`.

WSL has interoperability mechanisms with the Windows environment depending on configuration, but Bash `export` should not be assumed equivalent to writing Windows User/Machine. Similarly, PowerShell 7+ running on Linux/macOS has a process environment, but **Windows registry-backed User/Machine persistent scopes** do not apply identically outside Windows.

## 18. Adjusting Persistent Configuration via the Windows UI

On many Windows versions, users can open **Environment Variables** from System Properties/Advanced system settings or search in Start/Search for phrases like *Edit environment variables*. The UI usually separates **User variables** and **System variables**.

Safe modification procedure:

1. **Identify the scope** actually needed and authorized permissions.
2. Record the current value at the **exact target scope**; for `Path`, back up the entries and order separately.
3. Confirm the new directory/executable is trusted and exists.
4. For `Path`, use the **per-entry** edit UI when available, avoiding pasting over the entire string.
5. Make only one small change; do not touch unrelated system variables.
6. Save configuration and read back User/Machine via API.
7. Spawn a **new process from a launcher updated** per policy, then read `$env:NAME`.
8. Verify the program actually runs the right executable/version.
9. If unsuccessful, roll back to the recorded value.

**Do not alter Machine Path or delete other software's entries on your own.** It is a shared resource that can affect services, developer tools, and system operation.

## 19. Common Mistakes with `Path`

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using `$env:Path=...` and expecting persistence. | Changes only the running Process. | Use User/Machine as required or job config. |
| Using `setx Path "%Path%;X"`. | May write merged string, duplicate/drop entries, truncate/expand wrongly. | Read and edit the **exact scope**; back up first. |
| Writing `Path` to Machine when only one user needs it. | Broad impact and higher privileges needed. | Choose User or Process. |
| Checking only User Path and assuming process lacks Machine Path. | Overlooks special merging mechanism. | Compare all three scopes. |
| Adding an untrusted path to the front of PATH. | A spoofed executable could take precedence. | Control permissions/ownership; choose proper order. |
| Editing registry then only opening a new tab in an old terminal host. | Child still inherits old snapshot. | Check/refresh launcher, not just the tab. |
| Using `where` in PowerShell and confusing the alias. | Runs `Where-Object` instead of `where.exe`. | `Get-Command`, `where.exe`. |
| Using a path with spaces without quoting in a CLI call. | Arguments split or misparsed. | Quote properly for the shell and API. |
| Adding the same directory multiple times. | Path bloats; lookup order becomes hard to trace. | Check for duplicates in the scope being edited. |
| Updating Machine Path in ephemeral CI. | Wrong ownership; hard to roll back. | Configure job/container environment. |

## 20. Diagnostic Checklist for Process / User / Machine

1. **Which Windows environment and shell are running?** CMD, Windows PowerShell 5.1, PowerShell 7+, WSL Bash?
2. **Which process is using the variable?** Terminal, IDE, service, scheduled task, CI agent, or child?
3. **What is the value in Process?** `$env:NAME` or `set NAME`.
4. **What does the User store hold?** `[Environment]::GetEnvironmentVariable('NAME','User')`.
5. **What does the Machine store hold?** `[Environment]::GetEnvironmentVariable('NAME','Machine')`.
6. **Is the same name present across multiple scopes?** User, Machine, and Process can all differ.
7. **Has the launcher refreshed?** Child processes can inherit an old snapshot.
8. **Is the account running the app correct?** Service accounts and current users differ.
9. **Does a script/profile override Process?** `$PROFILE`, CMD batch, CI variables, service config.
10. **If it is `Path`, did you account for special merging?** Do not inspect a single scope alone.
11. **Did you check executable lookup?** `Get-Command`, `where.exe`, permissions, and version.
12. **Did you distinguish PowerShell `set` from CMD `set`?** Do not copy blindly.
13. **Did `setx` cause truncation/expansion?** Check raw/stored registry value at the right scope.
14. **Could the variable contain secrets?** Do not print the entire environment into logs.
15. **Does the change have backup/rollback?** Especially for User/Machine Path.
16. **Can persistent variables be avoided via job/process config?** Choose the narrowest scope that meets the goal.

## 21. Practice Exercises

### Exercise A — Classifying the Three Scopes

Given three scenarios:

1. You only want `DEMO_MODE=test` while running a single script.
2. You want a personal CLI recognized across future logins.
3. An administrator needs to configure a shared toolchain for multiple users.

Choose Process, User, or Machine; explain lifetime, impact scope, modification permissions, and who is responsible for rollback.

### Exercise B — Process Snapshot and Child Inheritance

In PowerShell, set a test Process variable, invoke a child CMD to read it, and restore the variable using the `try/finally` pattern in section 3.1. Why does the child see the initial value, and why can the child not modify the parent PowerShell's environment back via a normal `set` command?

### Exercise C — Reading All Three Scopes Without Writing to the Registry

Use:

```powershell
[Environment]::GetEnvironmentVariable('TEMP', 'Process')
[Environment]::GetEnvironmentVariable('TEMP', 'User')
[Environment]::GetEnvironmentVariable('TEMP', 'Machine')
```

Predict why the results can differ or why one scope returns `$null`. If Process has `TEMP`, can you conclude the variable exists in User? Why or why not?

### Exercise D — CMD `set` vs. `setx`

Explain:

```bat
set "LP_DEMO=one"
echo %LP_DEMO%
```

and the illustrative syntax:

```bat
rem DO NOT RUN ON A PRODUCTION MACHINE FOR TESTING ONLY
setx LP_DEMO two
```

Which command changes Process? Which changes the User store? When running `echo %LP_DEMO%` immediately after `setx`, why might you still see `one`?

### Exercise E — Same Variable Name Across Three Scopes

Suppose Machine `APP_MODE=prod`, User `APP_MODE=dev`, Process `APP_MODE=test`. State the results of the three `GetEnvironmentVariable` calls by target; which value does an application running in Process actually receive?

### Exercise F — `Path` Is Not an Ordinary Variable

Machine Path contains `C:\Windows\System32`, User Path contains `C:\Users\Example\Tools`. Why can Process Path contain both? Why should you **not** take all of `$env:Path` and write that entire string back to User Path?

### Exercise G — What Are the Risks of `setx PATH`?

Someone intends to run:

```bat
rem DANGEROUS PATTERN, DO NOT RUN
setx PATH "%PATH%;C:\Example\Bin"
```

List at least four risks related to length, merged strings from multiple scopes, `%VAR%` references, path duplication, and not updating the current CMD. Propose a safer procedure to edit a Path entry.

### Exercise H — New Terminal Still Sees the Old Value

After changing a User variable via the GUI, a new PowerShell tab in Windows Terminal still sees the old value. Explain this in terms of the **terminal host** environment, parent-child relationship, and snapshot timing. Which API should you use to verify the User store before deciding to restart the launcher?

### Exercise I — PowerShell `set` Is Not CMD `set`

In PowerShell, use `Get-Command set` to see what alias/command resolves. Explain why:

```powershell
set DEMO_SCOPE value
```

cannot be assumed equivalent to:

```bat
set "DEMO_SCOPE=value"
```

in CMD. Write the correct way to set a Process environment variable in both shells.

### Exercise J — Service Account and Machine

A Windows Service runs under a different account than the signed-in user. The user sets `MY_TOOL_HOME` at User scope, but the service does not see it. Why can this be completely normal? Where should variables intended specifically for the service be configured, and why is modifying Machine scope not necessarily required?

### Exercise K — CI Runner Using an Old Environment

A CI agent has been running as a service. Someone changes Machine Path and reruns a job, yet the job still finds the old tool. Design a diagnostic procedure: Machine store, service/runner environment, job's Process Path, executable resolution, and owner-managed restart/rollout. Why should you not unilaterally restart a runner on a machine serving multiple jobs?

### Exercise L — Protecting Secrets in the Environment

A diagnostic script proposes posting the full output of `Get-ChildItem Env:` into an issue. State the risks and design a safer report: select only the required variable names, mask sensitive values, record presence/absence or length when appropriate, and avoid exposing tokens.

### Exercise M — WSL Configuration Differs from Windows User

In WSL Bash, someone runs:

```bash
export DEMO_SCOPE='value'
```

Can you conclude Windows `HKCU\Environment` has changed? Why not? Compare the Bash Process environment with Windows User/Machine configuration sources.

### Exercise N — Designing an Experiment with Rollback

A team wants to verify that a new executable only runs properly when added to Path. Propose a test that **modifies only Process Path** in a child PowerShell or dedicated test session, confirms the executable with `Get-Command`, checks its version, and closes the session. Once enough data is collected, describe the review steps before deciding whether to persistently modify User or Machine Path.

**Expected outcome:** learners distinguish **Process (active environment)**, **User (persistent account configuration)**, and **Machine (machine-wide configuration)**; understand inheritance/snapshots, how to read/write the right scope in PowerShell/CMD, `setx` limitations, how `Path` is combined, and why editing the registry does not update all existing processes; and apply least-scope, appropriate privileges, secret protection, and rollback principles when configuring Windows environments.
