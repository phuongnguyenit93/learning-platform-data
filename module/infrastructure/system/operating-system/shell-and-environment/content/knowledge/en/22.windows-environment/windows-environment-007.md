# Distinguishing Variable Deletion from Empty Assignment by Tool or Version

> **Chapter:** Windows Environment  
> **Focus:** A **non-existent** environment variable (*unset/missing*) differs from a variable that **exists but holds an empty string** (*set to empty string*). On Windows, command-line tools may display both states identically, and assigning `''` behaves differently across **cmd.exe, Windows PowerShell 5.1, PowerShell 7.5+, .NET runtimes, Win32 APIs**, or variable storage scopes. This lesson presents safe inspection methods and consequences for scripts, child processes, PATH, and application configuration.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **missing variable**, **empty value**, **whitespace-only**, **string `'0'`**, and **PowerShell `$null`**.
2. Explain why `set "DEMO="` in `cmd.exe` **deletes the variable** in the current environment rather than creating a persistent empty value.
3. Know the **PowerShell 7.5** milestone: `$env:DEMO = ''` can keep the variable present yet empty; in Windows PowerShell 5.1 and PowerShell before 7.5, the corresponding behavior normally deletes the variable.
4. Use `Remove-Item Env:\NAME` to **delete with explicit intent** and use `Test-Path`/`Get-Item` to check presence instead of merely printing values.
5. Distinguish `[Environment]::SetEnvironmentVariable()` for Process from `User` and `Machine` overloads; understand the **.NET 9** change.
6. Avoid confusing variables in the **current process** with persistent variables in **User/Machine** Registry; understand why running processes do not auto-sync new environments.
7. Avoid using `setx` as a delete command, avoid overwriting `PATH`, and know when administrative privileges are required.
8. Explain the consequences of empty strings on **program arguments, config variables, conditionals, and child processes**.
9. Contrast Bash `unset NAME` with `export NAME=''` and differences across native Windows, WSL, and Git Bash.
10. Practice with dummy variables, including verification/restoration, without modifying system variables or secrets.

**Convention:** Examples always use the test name `LP_ENV_EMPTY_DEMO_2026`. Never apply deletion commands to `PATH`, `PATHEXT`, `TEMP`, `COMSPEC`, `HOME`, access tokens, or real service configuration variables.

## 2. Data Model: Variable Names Can Be Absent or Hold a Value

For environment variables, looking only at `echo` output is usually insufficient to distinguish states:

~~~text
Environment of a process:

Case A: key absent                    Case B: key present, empty value
  {...}                                {...}
  (no DEMO)                            DEMO = ""

Case C: key present, whitespace value
  DEMO = " "

Case D: key present, numeric string
  DEMO = "0"
~~~

| State | Key named `DEMO` exists? | Value | Assessment |
|---|---|---|---|
| **Unset/missing** | No | No value | "No configuration supplied." |
| **Set but empty** | Yes | String of length **0** | "Configuration supplied, intentionally empty." |
| **Whitespace** | Yes | e.g., a single space character | Not the same as empty string; may be invalid per app rules. |
| **String zero** | Yes | String `0` | Not empty; not numeric 0 unless parsed by the app. |
| **Literal text null** | Yes | String `null` | Not PowerShell `$null`. |

### 2.1. Why Do Missing and Empty States Matter?

An application may decide:

~~~text
APP_REGION does not exist --> use default "auto"
APP_REGION=""             --> intentionally select no region / report empty input error
APP_REGION="west"         --> use region west
~~~

This is only an **illustrative application contract**: some apps treat both states identically, while others require distinguishing them. When scripting, do not guess semantics; check the target program's documentation.

### 2.2. Programming-Language Null Differs from Empty String

In PowerShell:

~~~powershell
$empty = ''
$nothing = $null

$null -eq $empty         # False
$empty.Length            # 0
~~~

`$null` is PowerShell's special null value. `''` is a `System.String` of length 0. However, when either is passed into **environment variable APIs**, handling depends on the API, runtime, and PowerShell version.

**Note:** `[string]::IsNullOrEmpty($value)` returns `True` both when `$value` is `$null` and when it is `''`; this check **does not confirm whether the environment variable key still exists**.

## 3. Three Windows Environment Variable Scopes

You cannot answer "has the variable been deleted?" while ignoring **scope**.

~~~text
Registry (persistent storage)
  Machine  ----+
  User     ----+----> environment created for a new process (per launcher environment)
                            |
                            v
                   Shell / application Process
                      |                 |
               PowerShell/cmd       new child process
                      |
                      +--> Process edits affect only this shell
                           and child processes launched afterward
~~~

### 3.1. Process: Exists in the Current Process

Example in PowerShell:

~~~powershell
$env:LP_ENV_EMPTY_DEMO_2026 = 'hello'
~~~

This modifies the **current PowerShell process's environment**. Child processes created **after** the edit normally receive an environment copy at launch time. It does not automatically alter the parent process, sibling processes, or any other terminal.

### 3.2. User: Configuration Stored for One Windows Account

Windows stores persistent User variables in a per-user configuration location, typically tied to Registry `HKEY_CURRENT_USER\Environment`. Management tools can update this value for **processes created afterward** per the launcher's environment-refresh mechanism.

A User change **does not mean** `$env:NAME` in the current PowerShell immediately matches the Registry. Likewise, already-open terminals may continue holding old environments.

### 3.3. Machine: System-Wide Configuration

Persistent Machine variables belong to machine-wide configuration and usually require administrative privileges to alter. A Machine variable can affect many applications/new sessions. **Do not practice deleting or setting Machine variables to empty in this lesson.**

### 3.4. Do Not Confuse Registry Values with the Active Environment

| Question | Where to check |
|---|---|
| Does `DEMO` exist in this PowerShell process? | `Env:` provider or `[Environment]::GetEnvironmentVariables('Process')`. |
| Is a User setting saved in persistent config? | `[Environment]::GetEnvironmentVariables('User')` on Windows or the corresponding Registry management tool. |
| Does the machine have a Machine setting? | `[Environment]::GetEnvironmentVariables('Machine')` with appropriate permissions, **read-only**. |
| What does a child process see? | Check **inside the child process** with the actual inherited environment. |

Precedence/merging order of User and Machine into a new process environment depends on the launcher, session, and system environment. Do not infer from one Registry value that every running process has received that same value.

## 4. Quick Table: Same Operation, Different Outcomes by Tool/Version

| Tool / runtime | Syntax | Effect on **Process** |
|---|---|---|
| `cmd.exe` | `set "DEMO="` | Deletes the variable from `cmd`'s environment. |
| Windows PowerShell **5.1** | `$env:DEMO = ''` | Normally **deletes** the variable. |
| PowerShell **7.0–7.4** | `$env:DEMO = ''` | Pre-7.5 behavior: **deletes** the variable. |
| PowerShell **7.5+** | `$env:DEMO = ''` | **Keeps variable present**, empty string value. |
| PowerShell **7.5+** | `$env:DEMO = $null` | **Deletes** variable from the session's environment. |
| PowerShell (`Env` provider) | `Remove-Item -LiteralPath 'Env:\DEMO'` | Deletes variable (check existence and errors). |
| `.NET Framework / .NET ≤ 8` | `SetEnvironmentVariable("DEMO", "")` | Legacy behavior: deletes variable. |
| `.NET 9+` | `SetEnvironmentVariable("DEMO", "")` | Creates/retains variable with empty string at Process scope. |
| Win32 `SetEnvironmentVariableW` | `lpValue = NULL` | Deletes process variable. |
| Win32 `SetEnvironmentVariableW` | `lpValue = L""` | Sets empty value (distinct from NULL at API level). |

**Trap:** There are at least **three version layers**: PowerShell version, .NET runtime version, and the API/cmdlet invoked. Do not assume that because a command is written in PowerShell 7.5, every .NET overload and every Windows tool shares the same semantics. The results above describe **Process**, not persistent User/Machine.

### 4.1. Official Documentation Confirming the Milestone Changes

Microsoft documents that starting in **PowerShell 7.5**, environment variables can be retained with empty values using `$env:NAME = ''` and `Set-Item Env:NAME ''`. **.NET 9** compatibility docs also describe the change from treating `string.Empty` as variable deletion to accepting it as an empty value. Reference links are at the end of the lesson.

### 4.2. Trickiest Case: `$null` with the .NET API

Do not generalize `$env:NAME = $null` to `[Environment]::SetEnvironmentVariable('NAME',$null)`. **PowerShell syntax**, the **Environment provider**, and the **.NET API** are three distinct interfaces; documentation for certain versions describes different `$null` outcomes in the API. If the goal is **explicit deletion**, use `Remove-Item Env:\NAME` in PowerShell and verify the key is gone; if calling .NET APIs from code, follow docs for the **exact runtime/overload** and test it yourself.

## 5. Check Versions Before Choosing an Assignment Method

### 5.1. In PowerShell

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
[System.Environment]::Version
~~~

Output depends on the machine. `$PSVersionTable.PSVersion` is the PowerShell version; `[System.Environment]::Version` reports part of the runtime version, **not replacing** specific details about the host, API, or provider being invoked.

### 5.2. In `cmd.exe`

~~~bat
ver
where.exe powershell.exe
where.exe pwsh.exe
~~~

`where.exe pwsh.exe` may report not found if PowerShell 7 is not installed or not on PATH. Windows PowerShell 5.1 normally uses `powershell.exe`, whereas PowerShell 7 uses `pwsh.exe`. **Do not** use the presence of both executables to infer which shell version is currently running; query `$PSVersionTable` inside the exact shell being checked.

## 6. `cmd.exe`: `set NAME=` Deletes, Not Assigns Empty String

### 6.1. Safe Syntax for Spaces and Special Characters

In `cmd.exe`, use:

~~~bat
set "LP_ENV_EMPTY_DEMO_2026=hello world"
~~~

The `set "NAME=value"` pattern avoids putting quotes into the value and reduces the risk of trailing spaces at the end of the line. Compared with:

~~~bat
set LP_ENV_EMPTY_DEMO_2026=hello world
~~~

where the variable's value takes every character after the equals sign, including trailing spaces if any. In scripts edited with other tools, invisible trailing whitespace causes hard-to-spot comparison failures.

### 6.2. Deleting a Variable in the `cmd` Process

~~~bat
set "LP_ENV_EMPTY_DEMO_2026="
~~~

In CMD, an empty value in `set` syntax **removes the variable** from the current CMD process's environment. This rule is explicitly documented by Microsoft for `set VARIABLE=`. It is not a "key present with empty value" state observable by `set`.

### 6.3. `if defined`: Querying Presence Under CMD's Model

~~~bat
set "LP_ENV_EMPTY_DEMO_2026=alpha"
if defined LP_ENV_EMPTY_DEMO_2026 echo variable is defined

set "LP_ENV_EMPTY_DEMO_2026="
if not defined LP_ENV_EMPTY_DEMO_2026 echo variable is not defined
~~~

Typical output:

~~~text
variable is defined
variable is not defined
~~~

This works when CMD **itself sets or deletes** the variable. If a native process creates a variable with an empty value at the Win32 level, do not rely solely on every CMD display method to conclude its true state; check the API section and inspect with a tool that distinguishes key vs. value.

### 6.4. `echo %NAME%` Is Not a Presence Check

~~~bat
echo(%LP_ENV_EMPTY_DEMO_2026%
~~~

In batch files, `%NAME%` expansion can yield identical output whether the variable does not exist or holds an empty value. Use `if defined` within CMD's limits, and when you truly must distinguish empty variables created by APIs, use PowerShell 7.5+ or supporting libraries/APIs.

**Note on expansion timing:** When multiple commands are placed inside one CMD `(...)` block, `%NAME%` is normally expanded when the entire block is parsed, *before* individual `set` commands run. Therefore, do not assume:

~~~bat
(
    set "LP_ENV_EMPTY_DEMO_2026=new"
    echo %LP_ENV_EMPTY_DEMO_2026%
)
~~~

will print `new`. That is a **parsing/expansion** topic separate from deletion vs. empty state. When updated values are needed across statements inside a block, learn delayed expansion `!NAME!` or split blocks properly, noting the impact of `!` characters on data.

### 6.5. `setlocal` and `endlocal`: Scoping Within Batch Files

~~~bat
@echo off
setlocal DisableDelayedExpansion

set "LP_ENV_EMPTY_DEMO_2026=temporary"
echo Inside local scope: %LP_ENV_EMPTY_DEMO_2026%

set "LP_ENV_EMPTY_DEMO_2026="
if not defined LP_ENV_EMPTY_DEMO_2026 echo Deleted within local scope

endlocal
~~~

In a **batch file**, `setlocal` scopes environment changes and `endlocal` restores the CMD process's environment from before entering the scope. This is a safer way to test and write batch scripts than mutating session-wide variables. Do not assume `setlocal` works identically across all interactive command-line contexts outside batch files.

### 6.6. `cmd /C` Modifies Only the Child Process

~~~powershell
cmd.exe /D /C 'set "LP_ENV_EMPTY_DEMO_2026=temp"'
~~~

This command invoked **from PowerShell** illustrates that the edit happens only in the child `cmd.exe` and vanishes when it exits. Do not expect `$env:LP_ENV_EMPTY_DEMO_2026` in the parent PowerShell to be updated by this CMD call.

To inspect the same CMD process after assignment, place the commands inside one `.cmd` file or a single child CMD session; do not launch two independent `cmd /C` calls expecting shared state.

## 7. PowerShell: Distinguishing `''` and `$null` by Version

### 7.1. Windows PowerShell 5.1 and PowerShell Before 7.5

In Windows PowerShell 5.1 and PowerShell 7 versions prior to 7.5, assigning:

~~~powershell
$env:LP_ENV_EMPTY_DEMO_2026 = ''
~~~

is handled as **deleting the environment variable** from the session. Assigning:

~~~powershell
$env:LP_ENV_EMPTY_DEMO_2026 = $null
~~~

also means deletion in this scenario. Do not assume that because `''` is an empty string in PowerShell's language, the provider in every version retains an empty key.

### 7.2. PowerShell 7.5 and Later

PowerShell 7.5 changes this behavior:

~~~powershell
$env:LP_ENV_EMPTY_DEMO_2026 = ''
Test-Path -LiteralPath 'Env:\LP_ENV_EMPTY_DEMO_2026'
~~~

In a supporting environment, the result is:

~~~text
True
~~~

The variable **exists**, with a value of length 0. Delete with:

~~~powershell
$env:LP_ENV_EMPTY_DEMO_2026 = $null
Test-Path -LiteralPath 'Env:\LP_ENV_EMPTY_DEMO_2026'
~~~

Result:

~~~text
False
~~~

This is a change in **PowerShell environment variable syntax**. Do not confuse it with `$null` in a regular PowerShell variable, where types and APIs differ.

### 7.3. Explicit-Intent Deletion That Works Across Versions

~~~powershell
$path = 'Env:\LP_ENV_EMPTY_DEMO_2026'
if (Test-Path -LiteralPath $path) {
    Remove-Item -LiteralPath $path -ErrorAction Stop
}
~~~

Advantages:

- The `Remove-Item` cmdlet explicitly expresses **remove** intent instead of relying on an empty-string trick.
- On provider/permission errors, `-ErrorAction Stop` lets the script handle failures via `try/catch`.
- Does not depend on empty-value retention introduced in PowerShell 7.5.

If variable names could contain wildcard characters per provider rules, `-LiteralPath` prevents wildcard expansion. For variable names taken from input, still validate allowed constraints before building the path.

### 7.4. `Set-Item` Also Differs with `''`

~~~powershell
Set-Item -LiteralPath 'Env:\LP_ENV_EMPTY_DEMO_2026' -Value 'present'
Set-Item -LiteralPath 'Env:\LP_ENV_EMPTY_DEMO_2026' -Value ''
~~~

PowerShell documentation confirms that starting in **7.5**, the Environment provider with `Set-Item` can keep the value `''` without deleting the key. On older versions, do not rely on the second statement to create a "present-but-empty" variable.

Instead of relying solely on `Get-Item` output after assignment, measure both **existence** and **length**.

### 7.5. `Remove-Item` vs. `Clear-Item`

PowerShell has two verbs with distinct intents: `Remove-Item` removes the item, whereas `Clear-Item` clears the item's content as supported by the provider. For the Environment provider, how "clear" is interpreted depends on implementation/version. **Do not use `Clear-Item` as a cross-version guarantee to keep a variable present with an empty string** across all PowerShell versions.

When you need to delete: use `Remove-Item`. When you need to preserve an empty variable: verify PowerShell `7.5+` and confirm with `Test-Path`; on older environments, use child-launch environment mechanisms or supporting native APIs.

### 7.6. Avoid Commands That Accidentally Delete Essential Configuration Variables

Do not adapt the following example to real variables:

~~~powershell
# DO NOT practice on system variables:
# $env:PATH = ''
# $env:TEMP = $null
# Remove-Item Env:\COMSPEC
~~~

In particular, an empty/deleted `PATH` can break executable, toolchain, or subsequent script lookups. Use only lab names and restore state when testing.

## 8. Distinguishing States via APIs Instead of Just Printing Values

### 8.1. `Test-Path Env:` Checks Presence

~~~powershell
$name = 'LP_ENV_EMPTY_DEMO_2026'
$envPath = 'Env:\LP_ENV_EMPTY_DEMO_2026'

if (Test-Path -LiteralPath $envPath) {
    Write-Output 'present'
}
else {
    Write-Output 'missing'
}
~~~

With PowerShell 7.5+ and a variable set to an empty string, the `present` branch is still taken. In PowerShell 5.1, the same `$env:NAME = ''` assignment beforehand usually deleted the variable, so the `missing` branch is taken.

### 8.2. `Get-Item` Reads Value Once Confirmed Present

~~~powershell
if (Test-Path -LiteralPath $envPath) {
    $item = Get-Item -LiteralPath $envPath -ErrorAction Stop
    Write-Output ('present; length={0}' -f $item.Value.Length)
}
else {
    Write-Output 'missing'
}
~~~

Do not access `.Value.Length` without checking existence first: the variable might not be found and the cmdlet would error. In production, the item could still change between check and retrieval (*time of check/time of use*); when critical, wrap in `try/catch`.

### 8.3. `GetEnvironmentVariables()`: Checking the Key in the Dictionary

~~~powershell
$name = 'LP_ENV_EMPTY_DEMO_2026'
$map = [Environment]::GetEnvironmentVariables()

if ($map.Contains($name)) {
    $value = [string]$map[$name]
    Write-Output ('present; length={0}' -f $value.Length)
}
else {
    Write-Output 'missing'
}
~~~

`GetEnvironmentVariables()` (with no arguments) returns a dictionary of names and values for the **current process's** environment. When the key exists with value `''`, `$map.Contains($name)` is still true and length is `0`. This avoids conflating "missing key" with "null/empty value" at the display layer.

On Windows, environment variable names are normally **case-insensitive** per system rules. However, when comparing/merging data from the Registry, JSON, other OSes, and language dictionaries, do not rely on one universal case rule across all sources.

### 8.4. `GetEnvironmentVariable()` Alone Is Insufficient in All Environments

~~~powershell
$value = [Environment]::GetEnvironmentVariable('LP_ENV_EMPTY_DEMO_2026')
Write-Output ('null-or-empty={0}' -f [string]::IsNullOrEmpty($value))
~~~

If the variable does not exist, the method normally returns `$null`. If it exists with an empty value on a supporting runtime, the method can return `''`. Yet `IsNullOrEmpty` returns `True` for **both**; check presence separately whenever the app contract requires distinguishing them.

### 8.5. Do Not Use "Truthy" Checks for Empty-Sensitive Config

~~~powershell
# Insufficient when missing and empty must be distinguished:
if ($env:LP_ENV_EMPTY_DEMO_2026) {
    Write-Output 'nonempty value'
}
~~~

This condition only tests whether the value is "truthy" in PowerShell; `$null`, `''`, and certain other values all take the false branch. If the app must distinguish them, check **key presence** and **value content** separately:

~~~powershell
if (-not (Test-Path -LiteralPath 'Env:\LP_ENV_EMPTY_DEMO_2026')) {
    Write-Output 'config missing; consider a default'
}
elseif ($env:LP_ENV_EMPTY_DEMO_2026 -eq '') {
    Write-Output 'config explicitly empty'
}
else {
    Write-Output 'config has a nonempty value'
}
~~~

## 9. .NET: Important Change Starting in .NET 9

### 9.1. Process-Scope API Behavior Before and After .NET 9

Conceptual C# example:

~~~csharp
Environment.SetEnvironmentVariable("LP_ENV_EMPTY_DEMO_2026", "");
~~~

Per Microsoft's compatibility breaking-change documentation:

| Runtime | Passing `string.Empty` to `Environment.SetEnvironmentVariable(name, value)` | Passing `null` |
|---|---|---|
| .NET Framework / .NET prior to **9** | Deletes Process variable. | Deletes Process variable. |
| .NET **9+** | Creates/keeps Process variable with empty value. | Deletes Process variable per .NET contract. |

This is an **intentional behavioral change**, not a syntax error. A .NET application upgraded across runtimes may start distinguishing two states that previously both caused variable deletion.

### 9.2. Separate the **Runtime** from **PowerShell Commands**

PowerShell 7.5 runs on a newer .NET runtime than prior versions; `$env:NAME = ''` is handled by PowerShell through its provider. The C# compiler, `ProcessStartInfo`, .NET APIs, and the PowerShell Env provider are not a single unified interface.

When consistent behavior across runtimes matters, **never silently substitute `$null` for `''` or vice versa**. .NET 9 compatibility guidance states to pass `null` to delete in the Process overload, and `string.Empty` to keep an empty variable.

### 9.3. `ProcessStartInfo.Environment` Has Its Own Rules

In C#/.NET, an application can spawn a child process with a custom-edited environment:

~~~csharp
using System;
using System.Diagnostics;

var psi = new ProcessStartInfo("example-program");
psi.UseShellExecute = false;

// Pass a present key with an empty value to the child:
psi.Environment["LP_ENV_EMPTY_DEMO_2026"] = "";

// If the goal is no key at all, remove explicitly:
psi.Environment.Remove("LP_ENV_EMPTY_DEMO_2026");

// Do not run psi in this example: the executable is a placeholder.
~~~

This snippet illustrates **how to configure a child's environment before launch**, without executing a real program. Editing `psi.Environment` does not alter the current process's environment.

The .NET 9 breaking-change documentation also notes that previously:

~~~csharp
psi.Environment["LP_ENV_EMPTY_DEMO_2026"] = null;
~~~

could produce an **empty value** for the child, whereas starting in .NET 9 it means **remove the key from the child's environment**. Therefore, avoid relying on `null` to represent an empty string; use `""` for empty and `Remove` for missing.

### 9.4. Why Prefer `Remove` Over "Assigning a Special Value"?

An operation named `Remove` is clearer and less affected by changes in how `null` or empty strings are translated:

~~~csharp
psi.Environment.Remove("LP_ENV_EMPTY_DEMO_2026");
~~~

Similarly in PowerShell, `Remove-Item -LiteralPath 'Env:\NAME'` explicitly conveys deletion intent.

### 9.5. Caution Regarding `User` and `Machine` Overloads

`SetEnvironmentVariable(name, value, EnvironmentVariableTarget.Process)` and the `User` / `Machine` overloads **differ in storage scope**. The .NET 9 empty-string change does not imply that calling `User` / `Machine` preserves an empty value in the Registry.

According to PowerShell documentation for Windows persistent variables, **assigning an empty string in User/Machine scope is used to delete the persistent value**. This lesson only **introduces** this and does not run Registry-altering examples.

## 10. Win32 API: Distinguishing NULL Pointer from Zero-Length String

Windows provides the `SetEnvironmentVariableW` API at the native layer:

~~~c
// Conceptual API example; do not compile or run in the lab.
SetEnvironmentVariableW(L"LP_ENV_EMPTY_DEMO_2026", L"");
SetEnvironmentVariableW(L"LP_ENV_EMPTY_DEMO_2026", NULL);
~~~

Here:

- `L""` is an **empty** Unicode string. It is not a null pointer.
- `NULL` is a null pointer; Microsoft docs state that `lpValue = NULL` **deletes the variable from the current process's environment**.
- The function affects only the **current process**, without changing other processes' environments or persistent User/Machine variables.

This is why the Windows API model **can represent** a present variable with an empty string even though `cmd.exe set NAME=` provides no way to create that state. Do not try to fake "true empty" using space-escaping or quote tricks in CMD: `' '` is whitespace, and `'""'` stores two literal quote characters as the value, **not** an empty string.

### 10.1. Verifying API Outcomes

If developing programs calling Win32 directly, distinguish:

1. Return value of `SetEnvironmentVariableW`.
2. Error code via `GetLastError` when the call fails.
3. Whether the key exists afterward.
4. Zero-length value vs. non-empty value.

Do not merely call `GetEnvironmentVariableW` and check length while ignoring return-value rules and `GetLastError`: length 0 may require distinguishing "empty variable" from "non-existent variable."

## 11. Persistent User/Machine: Do Not Blindly Apply Process Rules

### 11.1. Read Persistent Variables Only for Observation

In PowerShell running **on Windows**, you can read User/Machine configuration:

~~~powershell
$userVars = [Environment]::GetEnvironmentVariables('User')
$machineVars = [Environment]::GetEnvironmentVariables('Machine')

# Check only the dummy name; do not print the whole environment:
$userVars.Contains('LP_ENV_EMPTY_DEMO_2026')
$machineVars.Contains('LP_ENV_EMPTY_DEMO_2026')
~~~

If the test variable was never stored persistently, both results are typically `False`. Do not run persistent writes just to try producing `True`; simply understand that these dictionaries represent **scopes distinct** from Process.

### 11.2. APIs That Write User/Machine Configuration

**Theoretical** examples, intentionally commented out:

~~~powershell
# DO NOT run in the lab, as it can affect persistent configuration.
# [Environment]::SetEnvironmentVariable('LP_ENV_EMPTY_DEMO_2026', 'hello', 'User')
# [Environment]::SetEnvironmentVariable('LP_ENV_EMPTY_DEMO_2026', '', 'User')
# [Environment]::SetEnvironmentVariable('LP_ENV_EMPTY_DEMO_2026', '', 'Machine')
~~~

On Windows, `User` and `Machine` overloads modify Registry-backed environments. Per Microsoft guidance, **setting an empty string in these scopes deletes the persistent variable**, unlike the semantics of an empty string at Process scope on modern runtimes.

Only modify `User` or `Machine` when there is a real configuration requirement, approved scope, backup, and post-change verification. `Machine` usually requires admin privileges and has broad impact.

### 11.3. A Variable Can "Disappear" from User Yet Remain in Process

Suppose:

~~~text
Before:
  User Registry:   DEMO = "user-value"
  Process A:       DEMO = "user-value"

After deleting from User Registry:
  User Registry:   (no DEMO)
  Process A:       DEMO = "user-value"   <-- still holds old environment
  Process B:       depends on launcher and parent environment at creation
~~~

Already-running processes usually **do not auto-sync** their environment with the Registry. Conversely, deleting `$env:DEMO` in Process A does not delete `DEMO` stored in User/Machine.

### 11.4. Environment Change Notifications Do Not Directly Edit Every Process

Windows and system configuration tools have mechanisms to broadcast environment setting changes, such as `WM_SETTINGCHANGE` in applicable scenarios. However, applications decide whether to react or reload settings. **Do not** treat this notification as an automatic update of every running process's environment.

## 12. `setx.exe`: Persistent Saving Is Not a Current-Session Delete Command

`setx` differs from CMD's `set`:

| Command | Typical modified scope | Must know |
|---|---|---|
| `cmd.exe: set "DEMO=abc"` | Current CMD Process. | Later children can inherit; parent process unchanged. |
| `cmd.exe: set "DEMO="` | Deletes variable from CMD Process. | Does not delete persistent User/Machine. |
| `setx DEMO abc` | Saves User variable for future sessions per Windows config. | Does not update the current CMD. |
| `setx DEMO abc /M` | Saves Machine variable (requires proper permissions). | Machine-wide impact; do not use casually. |

### 12.1. Why Not Use `setx` to Delete?

Microsoft documentation states `setx` **creates/modifies** persistent variables, **not deletes** stored User/Machine values. Do not infer from `set "NAME="` that `setx NAME ""` has the same Registry effect; quote and value handling can differ.

If you truly need to delete a persistent variable, use an approved Windows configuration UI or appropriate User/Machine API and verify postconditions — do not experiment with `setx`.

### 12.2. `setx` Does Not Update the Running Window

~~~text
Current CMD:
  setx APP_MODE test    --> writes persistent configuration
  echo %APP_MODE%       --> may still be the previous value

New terminal/app:
  APP_MODE depends on the environment provided by the launcher at process creation
~~~

Do not misread "command reported success" as "every running terminal now has the new value." When the current script needs a variable, modify Process scope right inside that process or supply it directly to the command.

### 12.3. Risks with PATH and Long Values

Microsoft warns `setx` can **expand** variable references inside values when writing, and documentation also notes length/truncation limits in usage scenarios. This is especially dangerous for `PATH`: writing back an expanded/long PATH can drop components or break variable references.

Do not practice:

~~~bat
rem DO NOT run: illustrates behavior risky to system configuration.
rem setx PATH "%PATH%;C:\Tools"
rem setx PATH "C:\Tools" /M
~~~

If persistent PATH edits are needed, follow proper administrative procedures, back up old values, and verify results and scope. If a tool is only needed in one script, prefer the current process's `PATH` without touching the Registry.

## 13. Parent Process, Child Process, and "Temporary Deletion"

### 13.1. Child Receives Environment at Launch

~~~text
PowerShell A (parent)
  DEMO = "parent"
       |
       +--> start cmd.exe B
                    |
                    +--> B receives copy DEMO="parent"
                    +--> B deletes DEMO with set "DEMO="
                    +--> B exits

PowerShell A still has DEMO="parent".
~~~

There is no automatic mechanism for a child using `set` or `$env:` to directly modify the parent's environment variables. Results can differ if parent and child **communicate via files, IPC, or another management API**, but that is a custom protocol rather than default environment inheritance.

### 13.2. Deleting Before Running a Child to Prevent Passing a Variable

Suppose a child application must not receive a variable containing a secret. In a controller shell, you can construct a dedicated environment **for the child** instead of altering the global/parent environment. Exact mechanisms depend on the launcher:

- With .NET `ProcessStartInfo.Environment`, call `Remove(name)` on the child's dedicated environment.
- With CMD in a batch file, use `setlocal` and delete within that scope before invoking the child.
- With PowerShell, use supported version/runtime mechanisms to pass a custom environment or spawn the child under a fresh environment; avoid accidentally deleting variables from a long-lived working session.

**Do not print secrets to verify.** Only check **whether the key exists** in the child process and ensure policy prohibits exposing values.

### 13.3. Distinguish "Unset" Before vs. After Start

| Timing | Outcome |
|---|---|
| Parent deletes variable before creating child | New child normally does not receive the variable from parent. |
| Parent deletes variable after child has started | Running child normally does not lose the value it already received. |
| Child deletes variable in its own session | Parent does not automatically change. |
| User/Machine changes after both are running | Neither process is guaranteed to automatically pick up the change. |

This is also why environment testing must run **inside the actual business process**, not just in a development terminal.

## 14. Similar Syntax on Unix and Bash: `unset` Is Not `empty`

In POSIX shell or Bash:

~~~sh
unset LP_ENV_EMPTY_DEMO_2026

LP_ENV_EMPTY_DEMO_2026=''
export LP_ENV_EMPTY_DEMO_2026
~~~

Unlike CMD, the two commands have different intents:

- `unset NAME`: removes the shell/environment variable from the current shell context.
- `NAME=''` then `export NAME`: creates an exported environment variable with an empty string.

Checking presence with POSIX parameter expansion:

~~~sh
if [ "${LP_ENV_EMPTY_DEMO_2026+x}" = x ]; then
    printf '%s\n' 'variable is set'
else
    printf '%s\n' 'variable is unset'
fi
~~~

For a variable that is present yet empty, `-z` still evaluates true:

~~~sh
if [ -z "$LP_ENV_EMPTY_DEMO_2026" ]; then
    printf '%s\n' 'empty or unset by value-only check'
fi
~~~

Therefore, combine checks for **presence** and **value** if the application must distinguish them. In WSL, Git Bash, Cygwin, or MSYS2, know which Unix-like shell the script runs in and whether the target process is native Windows or Unix; never apply `cmd.exe set` semantics to Bash.

### 14.1. Comparison Table of Four Common Syntaxes

| Goal | POSIX sh/Bash | `cmd.exe` | PowerShell 7.5+ |
|---|---|---|---|
| Set value `hello` | `export NAME=hello` | `set "NAME=hello"` | `$env:NAME = 'hello'` |
| **Delete** key | `unset NAME` | `set "NAME="` | `Remove-Item Env:\NAME` or `$env:NAME=$null` |
| **Keep empty key** | `export NAME=''` | Not possible using `set NAME=`. | `$env:NAME = ''` |
| Check missing vs. empty | `${NAME+x}` and `-z` | `if defined` within CMD limits | `Test-Path Env:\NAME` and `Get-Item` |

This is a **semantic comparison**, not commands you can copy directly across columns. On PowerShell 5.1, the "keep empty key" row using `$env:NAME = ''` **does not achieve that goal**.

## 15. Practical Implications: Defaults, Overrides, and Secrets

### 15.1. A Program Uses a Default When a Key Is **Missing**

Suppose an application has the contract:

~~~text
LP_APP_ENDPOINT missing  --> use default endpoint
LP_APP_ENDPOINT ""       --> report error "endpoint was explicitly cleared"
LP_APP_ENDPOINT "...url" --> use operator-supplied URL
~~~

If a script simply writes:

~~~powershell
if ([string]::IsNullOrEmpty($env:LP_APP_ENDPOINT)) {
    Write-Output 'use default'
}
~~~

it has **collapsed two distinct states**. Better read-only pattern:

~~~powershell
if (-not (Test-Path -LiteralPath 'Env:\LP_APP_ENDPOINT')) {
    Write-Output 'configuration missing'
}
elseif ($env:LP_APP_ENDPOINT -eq '') {
    Write-Output 'configuration explicitly empty'
}
else {
    Write-Output 'configuration supplied'
}
~~~

This illustrates contract handling; never print endpoint/secret values to logs. On PowerShell prior to 7.5, the "explicitly empty" branch is rarely created via `$env:...=''` yet can still arrive from an environment launched by another mechanism.

### 15.2. Empty Does Not Mean "Disable an Option" in Every App

A tool may specify:

- Missing: use default.
- Empty: invalid configuration.
- `false`, `0`, or `off`: disable feature.

Do not put `NAME=''` into a deployment script just to mean "do not use the old value" without knowing how the app interprets empty. In CMD it can **delete the variable**, causing the app to fall back to the default—the exact opposite of an "explicit empty configuration."

### 15.3. Secrets: Deleting Environment Does Not Revoke Already-Exposed Data

If a variable held a token, deleting it in one shell:

- Does not revoke a token already read by an app, stored in memory, or sent over the network.
- Does not remove the token from child processes launched earlier.
- Does not scrub the secret from logs, dumps, or shell history.
- Does not replace the system's **rotate/revoke credential** workflow.

When verification is unavoidable, print only **present/missing** status and never the value.

### 15.4. Empty PATH and Deleted PATH Can Produce Different Errors

Windows uses `PATH` for executable lookup; many tools also have fallback logic or separate environment references. A script assigning an empty `PATH` and then running `cmd`, `powershell`, or external utilities may fail to find programs.

An even riskier case is:

~~~bat
rem Do not run on a real machine; can break command lookup in CMD.
rem set "PATH="
~~~

If you genuinely need to alter a child process's PATH for testing, use a launcher with a custom environment and **absolute executable paths**, test on dummy data, and never modify machine-wide variables. You can inspect executables using `Get-Command` or `where.exe` per the active environment.

### 15.5. A String Containing Spaces Is Not Empty

~~~powershell
$testValue = ' '
Write-Output $testValue.Length                           # 1
Write-Output ([string]::IsNullOrEmpty($testValue))       # False
Write-Output ([string]::IsNullOrWhiteSpace($testValue))  # True
~~~

`IsNullOrWhiteSpace` has its own meaning and must not replace `IsNullOrEmpty` unconsciously. Some settings allow whitespace as valid data; blindly calling `Trim()` can also break an app contract.

### 15.6. Windows Environment Variable Names Are Case-Insensitive

In native Windows, `DEMO` and `demo` normally refer to the same environment variable per system name-comparison rules. This differs from Unix environments, where `FOO` and `foo` can be **two separate variables**. When passing variables across WSL, containers, SSH, or cross-platform launchers, do not assume naming rules are always identical.

## 16. Common Pitfalls and Diagnostics

### 16.1. "Setting `$env:NAME = ''` makes the variable vanish on this machine, yet stay on another"

**Cause:** Different PowerShell versions; 7.5+ supports retaining empty values. **Fix:** Check `$PSVersionTable.PSVersion`, check presence via `Test-Path Env:`, and specify clearly whether empty or delete is desired.

### 16.2. "`set NAME=` does not create an empty variable in CMD"

**Cause:** CMD `set` treats an empty value as deletion. **Fix:** If missing is wanted, that is the right command. If present-but-empty is needed, use an API/launcher that supports it and verify in the target process.

### 16.3. "`echo %NAME%` prints nothing so I thought the variable doesn't exist"

**Cause:** Empty values and missing variables can print identically. **Fix:** Check the key itself rather than reading output text; when true distinction is required, use a provider or API representing empty state.

### 16.4. "`GetEnvironmentVariable()` returned empty so I assumed it was deleted"

**Cause:** Result could be `$null` or `''`; `IsNullOrEmpty` does not distinguish them. **Fix:** Combine with `GetEnvironmentVariables().Contains(name)`.

### 16.5. "`Set-Item Env:\NAME -Value ''` behaves differently on two machines"

**Cause:** Environment provider supports retaining empty strings starting in PowerShell 7.5. **Fix:** Choose semantics per version and verify with `Test-Path`.

### 16.6. "`Remove-Item` reports path not found"

**Cause:** Variable was already deleted or never existed. **Fix:** Check presence before `Remove-Item`; decide per requirements whether already-missing counts as success or error.

### 16.7. "`Clear-Item` did not yield the desired state"

**Cause:** Clear means clearing value per provider, not a cross-version guarantee of present-but-empty. **Fix:** Use `Remove-Item` to delete; use verified `''` assignment on a supporting version when empty is needed.

### 16.8. "Upgrading to .NET 9 made the API keep `string.Empty` instead of deleting"

**Cause:** .NET 9 breaking change. **Fix:** To delete, pass `null` per .NET 9's `Environment.SetEnvironmentVariable` contract, or use the appropriate dictionary `Remove` API; write regression tests.

### 16.9. "`ProcessStartInfo.Environment[name]=null` deletes the variable after runtime upgrade"

**Cause:** .NET 9 changed how `null` is handled in the child's environment dictionary. **Fix:** Use `""` when the child should receive empty, and `Remove` when missing is wanted.

### 16.10. "Set variable via `setx` yet current CMD doesn't see it"

**Cause:** `setx` writes persistent config for future environments without editing the running process's environment. **Fix:** Spawn a new process via an appropriate launcher, or set a Process variable separately if needed immediately.

### 16.11. "Used `setx` to delete yet couldn't remove the persistent variable"

**Cause:** `setx` is not a deletion tool for Registry-backed User/Machine env. **Fix:** Use the configuration UI or proper API, avoiding real variables without a backup.

### 16.12. "Deleted User variable yet old terminal still has the value"

**Cause:** Each process keeps its own environment copy. **Fix:** Inspect Process/User/Machine separately; do not expect automatic sync.

### 16.13. "Child still sees token after parent deleted it"

**Cause:** Child was created before deletion; value was already inherited. **Fix:** Control environment right at launch, revoke the token if leaked; don't just edit the parent afterward.

### 16.14. "Two tools report differently on a variable with the same name"

**Cause:** They run in different processes, different runtimes, or one reads Registry scope while the other reads Process. **Fix:** Record process, timestamp, version, scope, and API for each check.

### 16.15. "Differently cased variable names created two entries in an environment"

**Cause:** Mixing Windows and Unix outputs or unnormalized dictionaries. **Fix:** Apply case rules matching the target OS/process; never overwrite another key merely via case conversion.

### 16.16. "Assigned a single space to fake empty"

**Cause:** `' '` has length 1, not an empty string. **Fix:** Use whitespace only when the app contract accepts it.

### 16.17. "Deleting PATH prevented subsequent tools from running"

**Cause:** PATH controls command lookup. **Fix:** Never experiment on system variables; isolate tests in a child using explicit executable paths.

### 16.18. "Writing values with `setx` truncated PATH or expanded references"

**Cause:** `setx` limits/behavior on length and reference expansion. **Fix:** Avoid `setx PATH ...` as a habit; use configuration management with backup and verification.

### 16.19. "Variable is absent yet application still runs with old value"

**Cause:** The application cached configuration in memory or uses defaults/another config file. **Fix:** Check the application contract, inspect the target process, and check when it reads the environment.

### 16.20. "Used `$env:NAME` as a boolean condition and skipped `'0'`"

**Cause:** Mixing boolean, string, missing, and empty semantics. **Fix:** Check presence first and parse according to schema; avoid implicit conversions.

## 17. PowerShell Lab: Same Assignment, Different Versions

**Goal:** Directly observe `present`, `missing`, and `length=0` in the running PowerShell. The lab **modifies only a dummy variable in the current process**, touching no Registry, User/Machine, PATH, or files. If the test name already exists, the lab **stops before changing anything** so existing data is untouched.

### 17.1. Run the Whole Block in PowerShell

~~~powershell
& {
    $name = 'LP_ENV_EMPTY_DEMO_2026'
    $path = 'Env:\LP_ENV_EMPTY_DEMO_2026'

    if (Test-Path -LiteralPath $path) {
        throw 'Demo variable already exists; use a separate test session'
    }

    function Show-DemoEnvironment {
        param(
            [string]$Step,
            [string]$Name
        )

        $map = [Environment]::GetEnvironmentVariables()
        if ($map.Contains($Name)) {
            $value = [string]$map[$Name]
            Write-Output ('{0}: present length={1}' -f $Step, $value.Length)
        }
        else {
            Write-Output ('{0}: missing' -f $Step)
        }
    }

    try {
        Write-Output ('PowerShell version: {0}' -f $PSVersionTable.PSVersion)

        $env:LP_ENV_EMPTY_DEMO_2026 = 'alpha'
        Show-DemoEnvironment -Step 'nonempty' -Name $name

        $env:LP_ENV_EMPTY_DEMO_2026 = ''
        Show-DemoEnvironment -Step 'assigned-empty' -Name $name

        $env:LP_ENV_EMPTY_DEMO_2026 = $null
        Show-DemoEnvironment -Step 'assigned-null' -Name $name

        $env:LP_ENV_EMPTY_DEMO_2026 = 'beta'
        Set-Item -LiteralPath $path -Value '' -ErrorAction Stop
        Show-DemoEnvironment -Step 'set-item-empty' -Name $name

        if (Test-Path -LiteralPath $path) {
            Remove-Item -LiteralPath $path -ErrorAction Stop
        }
        Show-DemoEnvironment -Step 'removed' -Name $name
    }
    finally {
        # Clean up only the test variable; do not touch other user variables.
        if (Test-Path -LiteralPath $path) {
            Remove-Item -LiteralPath $path -ErrorAction Stop
        }
    }
}
~~~

### 17.2. Expected Results on Windows PowerShell 5.1 / PowerShell Prior to 7.5

~~~text
PowerShell version: 5.1.x   (or 7.0–7.4)
nonempty: present length=5
assigned-empty: missing
assigned-null: missing
set-item-empty: missing
removed: missing
~~~

### 17.3. Expected Results on PowerShell 7.5+

~~~text
PowerShell version: 7.5.x   (or newer)
nonempty: present length=5
assigned-empty: present length=0
assigned-null: missing
set-item-empty: present length=0
removed: missing
~~~

The actual version number printed comes from the learner's session, not a literal `x`. If output differs from expectations, inspect the version/provider/runtime or how the environment was initialized. The lab measures **actual state** instead of forcing an expected result.

### 17.4. Explaining Each State Transition

1. `'alpha'` sets a value of length 5.
2. `''` branches behavior according to PowerShell version.
3. `$null` via `$env:` syntax means deletion in newer PowerShell; in older versions it also deletes.
4. `Set-Item Env:` gained empty-retention support starting in 7.5.
5. `Remove-Item` explicitly deletes if the key still exists.
6. `finally` cleans up the test variable if an error occurs after creation.

### 17.5. Extension Exercises

1. Change `'alpha'` to `' '`. What are the length and `IsNullOrWhiteSpace`?
2. After `assigned-empty`, add `Test-Path -LiteralPath $path`. How do the two versions differ?
3. Change `'beta'` to `'0'`. Does the variable still exist and what is its length?
4. After `assigned-null`, try `[Environment]::GetEnvironmentVariables().Contains($name)` instead of printing `$env:NAME`. What does it prove?
5. Propose a way to **guarantee the key exists and is empty** on Windows PowerShell 5.1. Why not rely solely on `$env:NAME=''`?

**Pass criteria:** Correctly explain the versioned output table; leave no leftover test variables and do not edit persistent User/Machine settings.

## 18. `cmd.exe` Lab: `setlocal`, Non-Empty Value, and Deletion

**Goal:** Verify that `set "NAME="` means deletion in CMD, and see how `setlocal` restores the batch environment. Requires no admin privileges and does not touch the Registry.

### 18.1. Create a New Batch File in a Practice Directory

Create `demo-env-delete.cmd` in a directory you own, **without overwriting existing files**. Contents:

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LP_ENV_EMPTY_DEMO_2026=alpha"
if defined LP_ENV_EMPTY_DEMO_2026 (
    echo after-set: defined
) else (
    echo after-set: missing
)

set "LP_ENV_EMPTY_DEMO_2026="
if defined LP_ENV_EMPTY_DEMO_2026 (
    echo after-empty: defined
) else (
    echo after-empty: missing
)

endlocal
echo batch completed
~~~

### 18.2. Run in CMD, or from PowerShell via a Child CMD

In CMD:

~~~bat
cmd.exe /D /C demo-env-delete.cmd
~~~

In PowerShell, if the file is in the working directory:

~~~powershell
& cmd.exe /D /C '.\demo-env-delete.cmd'
~~~

### 18.3. Expected Output

~~~text
after-set: defined
after-empty: missing
batch completed
~~~

`setlocal` confines environment edits to the batch scope and `endlocal` restores the environment of the CMD process invoking the batch. When run from PowerShell, all edits stay inside the child CMD and never propagate back to the parent PowerShell.

### 18.4. Controlled Experiments

- Add a space **after** `alpha` in an unquoted `set NAME=alpha ` to observe the trailing-whitespace hazard; never do this on real variables.
- Try `set "NAME= "` then `if defined NAME`. A one-space string is still a **non-empty** value.
- Add `set "NAME=0"`; that is a one-character string, not a deleted variable.
- Nest `setlocal` blocks if you want to see how environments revert to outer scopes.

Never use the demo to delete `PATH`, `TEMP`, or `COMSPEC`. If a batch command produces unexpected output, verify it actually ran under `cmd.exe`, whether it sits inside parentheses causing early percent expansion, and whether delayed expansion is enabled.

## 19. .NET Lab in PowerShell: Observing Runtime Changes

**Goal:** Use `[Environment]::SetEnvironmentVariable()` in **Process scope**, check the key via the dictionary, and observe the .NET version milestone. The lab does not touch User/Machine or the Registry.

### 19.1. Run the Small Snippet

~~~powershell
& {
    $name = 'LP_ENV_EMPTY_DEMO_2026'
    $path = 'Env:\LP_ENV_EMPTY_DEMO_2026'

    if (Test-Path -LiteralPath $path) {
        throw 'Demo variable already exists; skip this test'
    }

    try {
        [Environment]::SetEnvironmentVariable($name, 'alpha')
        Write-Output ('value-set: {0}' -f
            [Environment]::GetEnvironmentVariables().Contains($name))

        [Environment]::SetEnvironmentVariable($name, '')
        $map = [Environment]::GetEnvironmentVariables()

        if ($map.Contains($name)) {
            Write-Output ('after-empty: present length={0}' -f
                ([string]$map[$name]).Length)
        }
        else {
            Write-Output 'after-empty: missing'
        }
    }
    finally {
        if (Test-Path -LiteralPath $path) {
            Remove-Item -LiteralPath $path -ErrorAction Stop
        }
    }
}
~~~

### 19.2. Expected Results by Runtime

| Runtime executing .NET calls | First line | Second line |
|---|---|---|
| Prior to .NET 9 / .NET Framework | `value-set: True` | `after-empty: missing` |
| .NET 9+ | `value-set: True` | `after-empty: present length=0` |

This difference comes from `Environment.SetEnvironmentVariable`, not from a change in CMD's `set`. In PowerShell 7.5+, the runtime likely aligns with the newer branch; nonetheless, when diagnosing issues, record the **actual runtime version** instead of guessing.

### 19.3. Why Not Test `$null` in the Same Lab?

Documentation across PowerShell and .NET generations describes `$null` in .NET method calls differently. To avoid teaching one rule across all runtimes/overloads, the lab tests only **empty strings** and uses **`Remove-Item`** for cleanup. In real .NET applications, follow exact version documentation (especially the .NET 9 breaking change), choose APIs with explicit semantics, and test them.

## 20. Designing Regression Tests for Apps Depending on Empty Variables

### 20.1. Do Not Test Display Output Alone

A thorough test should check at least:

| What to test | Example condition | Why |
|---|---|---|
| Key **does not exist** | `Contains(name) == false` | Proves unset, not merely "printed blank." |
| Key exists, empty value | `Contains(name) == true` and `value.Length == 0` | Proves present-but-empty. |
| Whitespace value | `value.Length == 1` when value is `' '` | Avoid confusing whitespace with empty. |
| Value `'0'` | `value == '0'` | Prevent unintended Boolean/numeric coercion. |
| Child inheritance | Inspect environment **inside child** | Do not infer from parent state. |
| User/Machine settings | Compare with persistent source **read-only** | Separate Registry and Process scopes. |
| No secret leaks | Log only status / length as appropriate | Avoid printing sensitive values. |

### 20.2. Minimum Pre-Deployment Matrix

| Platform | Program | Two behaviors to confirm |
|---|---|---|
| Windows | `cmd.exe` | `set "NAME="` deletes; `setlocal` restores. |
| Windows | Windows PowerShell 5.1 | `$env:NAME=''` normally deletes; `Remove-Item` deletes explicitly. |
| Windows | PowerShell 7.5+ | `$env:NAME=''` keeps empty; `$env:NAME=$null` deletes. |
| Windows | .NET Framework / .NET 8 | `SetEnvironmentVariable` with empty uses legacy behavior. |
| Windows | .NET 9+ | `SetEnvironmentVariable` with empty keeps present-but-empty. |
| Windows | `ProcessStartInfo` launcher | `"name" = ""` vs. `Remove("name")`. |
| Linux/WSL | POSIX sh/Bash | `unset NAME` vs. `export NAME=''`. |

Every system need not install all versions; the goal is to **document the dependency** so tests run on the actual target environments. If an app runs on only one version, pin that version and write matching tests rather than extrapolating broadly.

### 20.3. Write Postconditions Instead of Trusting Exit Codes Alone

After a delete or assignment operation:

1. Re-read the **exact scope** and **exact process**.
2. Verify **whether the key still exists**.
3. If it exists, verify exact value and string length.
4. If launching a child, inspect the environment the child actually receives.
5. Record the PowerShell/.NET/cmd version of the test pipeline.

A script can finish with exit code 0 while leaving an environment state **violating the contract** due to a version difference. Tests should fail if postconditions are not met.

## 21. Self-Check Questions

1. What is the fundamental difference between a **missing** environment variable and a **present-but-empty** one?
2. Is `' '` an empty string?
3. Is `'0'` a non-existent variable?
4. Why is `[string]::IsNullOrEmpty()` insufficient to confirm a variable is present?
5. In CMD, what does `set "NAME="` mean?
6. Which CMD syntax avoids accidental trailing spaces at the end of a value?
7. Why is `echo %NAME%` unreliable for distinguishing missing vs. empty?
8. What do `setlocal` and `endlocal` accomplish in a `.cmd` file?
9. Why does setting a variable in a child CMD not alter the parent PowerShell's environment?
10. In Windows PowerShell 5.1, what does `$env:NAME = ''` normally do?
11. Starting in which PowerShell version can `$env:NAME = ''` keep an empty key?
12. On PowerShell 7.5+, what is the effect of `$env:NAME = $null`?
13. Which command deletes an `Env:` item with explicit intent and works across PowerShell versions?
14. Does `Set-Item Env:\NAME -Value ''` behave the same in 5.1 and 7.5+?
15. Why shouldn't `Clear-Item` be relied upon as a cross-version guarantee for keeping empty values?
16. What does `Test-Path -LiteralPath Env:\NAME` check?
17. How can `GetEnvironmentVariables()` distinguish missing vs. empty?
18. What is the difference between `GetEnvironmentVariable(name)` and `GetEnvironmentVariables().Contains(name)`?
19. What behavior did .NET 9 change in `Environment.SetEnvironmentVariable(name, string.Empty)`?
20. How did `ProcessStartInfo.Environment[name] = null` change meaning starting in .NET 9?
21. In `ProcessStartInfo.Environment`, what is the clearest way to express deletion?
22. At the Win32 layer, how does `lpValue = NULL` differ from `lpValue = L""`?
23. How does `EnvironmentVariableTarget.Process` differ from `User` and `Machine`?
24. Why does deleting a variable in the User Registry not remove it from already-open terminals?
25. What risks do Machine environment changes carry?
26. How do `setx` and `set` differ in scope?
27. Should `setx` be used to delete a persistent variable?
28. Why can `setx PATH ...` corrupt PATH?
29. If a variable is deleted in the parent after a child starts, does it vanish from the child?
30. How do you ensure a child does not receive a sensitive variable?
31. How does Bash `unset NAME` differ from `export NAME=''`?
32. Why shouldn't Windows variable-naming rules be applied to Unix environments?
33. Is deleting a variable containing a token enough to revoke credentials?
34. Why might an assignment of `''` that worked as expected on .NET 8 change results on .NET 9?
35. What post-operation verification step is mandatory after setting/deleting a variable?

## 22. Suggested Answers

1. Missing has no key; present-but-empty has the key with string length 0.
2. No. It contains one space character.
3. No. `'0'` is a single-character string value.
4. Because it returns True for both `$null` and `''`.
5. Deletes the environment variable from the current CMD process.
6. `set "NAME=value"`.
7. Because expansion can yield identical display output for missing and empty.
8. Scopes changes and restores the environment upon leaving the batch scope.
9. The child has its own environment copy and does not auto-update the parent.
10. Normally deletes the variable from the session environment.
11. Starting in PowerShell 7.5.
12. Deletes the variable from the session's environment.
13. `Remove-Item -LiteralPath 'Env:\NAME'` (with existence and error checks).
14. No. Starting in 7.5 the Env provider can retain empty strings.
15. Because `Clear` semantics depend on provider/version and do not universally mean "preserve empty."
16. Checks whether the environment variable exists in the current process's provider.
17. Use `Contains(name)` for presence, then inspect value/`Length`.
18. The single-name method returns a value, whereas the dictionary can check key existence separately.
19. Prior to .NET 9 it normally deleted; from .NET 9+ it sets/keeps an empty string.
20. Prior to .NET 9 it could set empty in the child's environment; from 9+ `null` deletes it.
21. `psi.Environment.Remove(name)`.
22. Native `NULL` deletes; a pointer to an empty string represents an empty value.
23. Process belongs only to the process; User/Machine are persistent Windows configurations.
24. Running processes hold their own previously created environments.
25. Can affect many new sessions/services and require appropriate privileges.
26. `set` alters the current CMD environment; `setx` writes persistent config for future processes.
27. No. Use the appropriate User/Machine management UI or API.
28. Risks reference expansion and data truncation per tool limits.
29. Not automatically; the child already received its environment copy at launch.
30. Configure a dedicated environment **before launch**, e.g., `Remove` from `ProcessStartInfo.Environment`.
31. `unset` deletes the key; exporting an empty string keeps the key exported to children.
32. Windows is case-insensitive for variable names, whereas Unix can be case-sensitive.
33. No; revocation/rotation and already-exposed copies must be managed.
34. Because it is a behavioral breaking change requiring runtime-targeted regression tests.
35. Re-read the exact process/scope, verify key presence and desired value, and test inheritance if relevant.

## 23. Safe Operation Selection Checklist

| Question before editing a variable | Practice rule |
|---|---|
| **Do I want to delete the key or create an empty key?** | Explicitly specify `unset/delete` or `set-empty` in requirements; never conflate them. |
| **Am I using `cmd.exe` or PowerShell?** | CMD `set "NAME="` deletes; PowerShell has version-specific rules. |
| **Is PowerShell 5.1 or 7.5+?** | Check `$PSVersionTable.PSVersion` before relying on `''`. |
| **Does the command use the Env provider or a .NET method?** | Do not assume identical `$null` meaning across APIs. |
| **Is the .NET runtime 9 or newer?** | Check before relying on `SetEnvironmentVariable(name,"")`. |
| **Is the target Process, User, or Machine?** | Pick the right scope and avoid persistent writes unless needed. |
| **Need to delete in the current session?** | In CMD use `set "NAME="`; in PowerShell use `Remove-Item`. |
| **Need present-but-empty?** | PowerShell 7.5+ supports `$env:NAME=''`; verify other APIs/runtimes. |
| **Need to strip from a child's environment?** | Remove from the child's prepared environment **before starting**. |
| **Am I testing on PATH/TEMP/PATHEXT?** | Never; use dummy variables so toolchains aren't broken. |
| **Could the value be `'0'` or `' '`?** | Compare strings accurately using a schema; avoid implicit Boolean coercion. |
| **Using `setx`?** | Remember `setx` creates/edits persistent config, never deletes; avoid `setx PATH`. |
| **Just modified the Registry?** | Running processes may keep old copies; verify inside the target process. |
| **Are User/Machine permissions needed?** | Edit only when authorized, with backups and impact assessment. |
| **Could debugging expose secrets?** | Log presence/empty status instead of value contents. |
| **Is error handling in place?** | Catch errors and verify postconditions; exit code 0 alone is insufficient. |
| **Tested across multiple versions?** | Use a matrix covering CMD / Windows PS 5.1 / PS 7.5+ / applicable .NET. |

### 23.1. Quick Decision Tree by Intent

~~~text
            Need to change an environment variable?
                             |
                             v
                  Select scope to modify
                  /                   \
             Process               User/Machine
                |                      |
                v                      v
       Want the key to exist?     Change approved?
          /           \             /        \
        No            Yes          No        Yes
         |             |            |         |
   Explicit delete   Empty         Stop    Appropriate persistent
   Remove-Item /     value?                API/tool + backup
   cmd set NAME=     /     \                     |
                   Yes     No                    v
                    |       |           Verify Registry
               Check      Set value     and new process
               version
                    |
                    v
               Run test and verify
               presence + value length
~~~

### 23.2. Four Easy-to-Remember Rules

1. **A missing variable does not equal an empty value.**
2. **An empty string does not equal `$null` in every API.**
3. **A process's environment does not equal User/Machine configuration.**
4. **When a tool changes behavior across versions, tests must record the version.**

## 24. Official References

The following sources help verify behavior for the **exact version**:

- [Microsoft Learn — about_Environment_Variables (PowerShell 7.5)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables?view=powershell-7.5). Introduces `$env:NAME = ''`, `$null`, the Environment provider, and Windows scopes.
- [Microsoft Learn — .NET 9 breaking change: Support for empty environment variables](https://learn.microsoft.com/en-us/dotnet/core/compatibility/core-libraries/9.0/empty-env-variable). Milestones for `Environment.SetEnvironmentVariable` and `ProcessStartInfo.Environment`.
- [Microsoft Learn — Environment.SetEnvironmentVariable API](https://learn.microsoft.com/en-us/dotnet/api/system.environment.setenvironmentvariable). Documents overloads, Process/User/Machine, and runtimes.
- [Microsoft Learn — Windows cmd.exe set](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/set_1). Specifies deletion behavior when calling `set NAME=`.
- [Microsoft Learn — Windows cmd.exe setx](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setx). Persistent scopes and risks when modifying PATH.
- [Microsoft Learn — Win32 SetEnvironmentVariableW](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-setenvironmentvariablew). Distinguishes `lpValue=NULL` from an empty Unicode string in a process.

**Note on multiple API layers:** When PowerShell docs and .NET API docs describe `$null` differently in an example, do not guess from matching names that every overload behaves identically. Record the PowerShell/.NET versions, verify **postconditions** in the real process, and use explicit deletion operations when deletion is intended.

## 25. Summary

On Windows, a **missing variable** and a **variable present with an empty value** differ in data state, yet not every tool preserves that distinction. `cmd.exe set "NAME="` **deletes the variable**. In PowerShell, milestone **7.5** lets `$env:NAME = ''` retain an empty key; earlier versions typically treated it as deletion. In .NET, milestone **9** changed how `string.Empty` is handled in `Environment.SetEnvironmentVariable` and `null` in environment dictionaries prepared for child processes.

For safe operations, separate **Process** from **User/Machine**. `setx` and persistent-storage APIs do not update all running terminals; deleting a variable in a child does not alter the parent, and deleting a variable in a parent after a child has started does not revoke the environment copy the child already received.

**End-of-lesson takeaway:** When the requirement is **delete**, use an explicit deletion operation and verify the key is absent. When the requirement is **assign empty**, verify whether the **tool, runtime, and version** support retaining an empty key, and verify **presence + length** in the **exact target process and scope**. Never test these rules by deleting PATH or real system variables.
