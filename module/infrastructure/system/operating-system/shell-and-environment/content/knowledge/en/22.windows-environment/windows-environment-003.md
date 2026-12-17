# Distinguishing Current-Session Changes from Persistent Configuration

A user opens PowerShell, runs `$env:APP_HOME = 'C:\Tools\App'`, and sees the application work. After closing the terminal and opening another window, the variable's value disappears. Another person runs `setx APP_HOME C:\Tools\App`, sees a success message, yet typing `$env:APP_HOME` in **the very same open PowerShell window** shows no change. Both phenomena make complete sense once you distinguish **the current process's environment** from **configuration stored for creating future processes**.

This lesson belongs to the **Windows Environment** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering shells, PATH, quoting, environment variables, data streams, scripts, processes, and differences between Bash and PowerShell for safe, verifiable automation.

The lesson focuses on Windows, using PowerShell and Command Prompt (CMD) to illustrate three scopes: **Process**, **User**, and **Machine**. These scopes are related rather than **a single variable store read live by all applications at every moment**.

**After this lesson, you can:**

- Explain why an environment variable change only takes effect in the current terminal and child processes launched from it.
- Distinguish environment variables at the **Process** scope from persistent configurations for **User** and **Machine**.
- Use `$env:NAME`, `[Environment]::SetEnvironmentVariable(...)`, `set`, and `setx` for their intended purposes.
- Read and compare variable values across each scope instead of relying on the output of a single `echo` command.
- Understand why saving a User/Machine variable does not automatically update already-running processes' environments.
- Know when to open a new shell, restart a terminal host, sign out/sign in, or restart a service.
- Modify `PATH` carefully without accidentally overwriting shared configurations or dropping existing directories.
- Distinguish persistent environment variable configuration from **PowerShell profiles**, CMD AutoRun, and Bash startup files.
- Practice **Process-scope-only** tests before considering writing persistent configurations.
- Diagnose "terminal sees it, but IDE/service/CI doesn't" scenarios with a verifiable procedure.

## 1. Three Important Environment Scopes on Windows

| Scope | Where state is managed | When it usually takes effect | Persistence |
| --- | --- | --- | --- |
| **Process** | Environment block of a single process | Immediately when that process updates and when it launches child processes afterward | Lost when the process terminates |
| **User** | Environment configuration for a Windows account | For **future processes** created from an appropriately updated environment | Persists across shell openings/sign-ins |
| **Machine** | Machine-wide environment configuration | For **future processes** after the environment is appropriately updated | Persists system-wide; usually requires administrative privileges to modify |

Variables set in User/Machine **are not shared memory that running processes continuously re-query**. Windows creates an environment for a process at launch. From then on, the process can modify its own environment copy without altering its parent process or other processes.

### 1.1. Visualizing with a Diagram

~~~text
Persistent configuration:
 User environment ───┐
                     ├──> constructs appropriate env at sign-in /
 Machine environment ┘     when host receives updates
                              |
                              v
                     Explorer / Terminal / IDE (parent process)
                              |
                    copies environment when creating child
                              |
                  +-----------+------------+
                  |                        |
             PowerShell A               PowerShell B
                  |
          edits $env:APP_MODE
                  |
                  +----> Child C launched after the change
                         can inherit the new value
~~~

Changing `$env:APP_MODE` in PowerShell A **does not reach back** to edit Explorer and does not propagate sideways to PowerShell B, which is already running.

### 1.2. "Persistent" Does Not Mean "Instantly Synchronized"

Writing a variable at the User or Machine scope means the configuration is stored for environment-creation mechanisms to use later. It **does not broadcast assignments into every existing process**. A program may only read environment variables at startup, so even if its process environment were modified via API, the app might still not re-read it.

**Rule of thumb:** a Process change happens **directly in the running process**; a User/Machine change is **configuration for future environment creations**.

## 2. Environment Blocks and Inheritance

When Windows creates a process, the process typically receives **a copy of the environment** provided by whoever creates the process. Most programs launching a child use the parent's current environment, though some launchers/service APIs can pass a **custom environment**.

~~~text
Parent environment at child creation time:
APP_MODE=development
APP_DATA=C:\Data\A
          |
          v
Child created with a copy:
APP_MODE=development
APP_DATA=C:\Data\A
~~~

After the child is created, if the parent changes `APP_MODE` to `production`, the child **does not automatically change**. Conversely, if the child changes its variable, it does not push that value back to the parent.

### 2.1. Experiment in PowerShell, Changing Only Process

~~~powershell
$env:DEMO_SCOPE = 'parent-before'

# This command reads the value right in the current process.
"Parent: $env:DEMO_SCOPE"

# If a child PowerShell is created in the next step,
# the child usually inherits the value at launch time.
$env:DEMO_SCOPE = 'parent-after'

"Parent now: $env:DEMO_SCOPE"
~~~

There is no persistent write in this example. When that PowerShell session ends, the change **does not turn into User/Machine configuration**.

### 2.2. Opening a New Terminal Does Not Always Mean a New Parent

A new tab in Windows Terminal or a command window spawned by an IDE may be created by an **already-running host process** that still holds the old environment. Thus, after changing User PATH, opening a "new tab" may not be enough; you may need to close and reopen the terminal/IDE application or restart the relevant launcher.

Do not blame PowerShell when the true source is a **parent process still holding an old environment**.

## 3. PowerShell: Current-Session Changes Using $env:

PowerShell uses the environment provider with `$env:NAME` syntax:

~~~powershell
# Affects only the current PowerShell process's environment.
$env:DEMO_SCOPE = 'temporary-value'

# Read value.
$env:DEMO_SCOPE

# Observe another variable if present.
$env:TEMP
~~~

Variable names on Windows are normally handled **case-insensitively**:

~~~powershell
$env:DEMO_SCOPE = 'testing'

$env:demo_scope
$env:Demo_Scope
~~~

The latter two expressions read the same variable on Windows. On Unix-like systems, environments are usually case-sensitive; do not carry Windows assumptions into Bash/Linux.

### 3.1. Changing $env:PATH in the Current Process

~~~powershell
# Illustration: use only with verified trusted directories.
$trustedDirectory = 'C:\Tools\MyApp\bin'

# The new PATH value exists only in the current process and subsequent children.
$env:Path = "$trustedDirectory;$env:Path"
~~~

On Windows, PATH lists are normally separated by `;`. The example concatenation can add duplicate directories if run repeatedly, and can change executable lookup precedence. **Do not use it directly on a real machine without verifying the directory, PATH contents, and security consequences.**

### 3.2. Deleting a Value in Process Does Not Delete User/Machine

~~~powershell
# Illustrates effect only in the current scope:
$env:DEMO_SCOPE = $null
~~~

This assignment has subtle differences across PowerShell versions when distinguishing a **non-existent** variable from one with an **empty value**. In PowerShell 7.5 and later, assigning an empty string can keep the variable present with an empty value; earlier versions behave differently. When consistent results across versions matter, verify the target runtime's behavior and distinguish `Get-Item Env:NAME` from ordinary value reads.

Even if the Process variable is removed, previously stored User/Machine configurations may still remain; they **are not deleted merely by this command**.

### 3.3. Inspecting the Environment Provider

~~~powershell
# Read only a specific value; avoid dumping all secrets.
Get-Item -Path Env:DEMO_SCOPE -ErrorAction SilentlyContinue

# Inspect the provider generally.
Get-PSDrive Env
~~~

`Env:` is a PowerShell provider/drive, not a physical disk directory. Do not use `Set-Location Env:` thinking it is a way to enter a Windows folder containing registry variables.

## 4. CMD: The `set` Command Modifies Only the Current Command Prompt

In `cmd.exe`, the `set` command manages environment variables of the **current CMD process**:

~~~bat
@echo off
set "DEMO_SCOPE=temporary-value"
echo %DEMO_SCOPE%
~~~

The `set "NAME=value"` syntax is useful because quotes enclose the assignment expression, preventing trailing spaces at the end of the line from accidentally becoming part of the value.

### 4.1. Deleting a Variable in the Current CMD

~~~bat
set "DEMO_SCOPE="
~~~

This command removes the value from the current CMD process's environment per `set` behavior, **without deleting persistent configuration** stored in the User/Machine registry.

### 4.2. CMD Does Not Use PowerShell Syntax

| Task | CMD | PowerShell |
| --- | --- | --- |
| Assign Process variable | `set "NAME=value"` | `$env:NAME = 'value'` |
| Read variable | `echo %NAME%` | `$env:NAME` |
| Use variable as pathname | `"%NAME%\file.txt"` | `Join-Path $env:NAME 'file.txt'` |
| Delete Process variable | `set "NAME="` | Delete in `Env:` or assign `$null` per runtime |

If you run `set APP_MODE=...` in a **child CMD process**, the parent PowerShell does not automatically receive that variable. If you run `$env:APP_MODE=...` in PowerShell, an already-open CMD window does not automatically update either.

## 5. PowerShell .NET API: Explicitly Choosing Process, User, or Machine

PowerShell can invoke `System.Environment`:

~~~powershell
# Read from all three scopes; read-only observation.
[Environment]::GetEnvironmentVariable('DEMO_SCOPE', 'Process')
[Environment]::GetEnvironmentVariable('DEMO_SCOPE', 'User')
[Environment]::GetEnvironmentVariable('DEMO_SCOPE', 'Machine')
~~~

On Windows, these overloads let you inspect **three distinct sources**. Use them to distinguish "what the process currently sees" from "what the registry has stored," rather than checking `$env:DEMO_SCOPE` alone.

### 5.1. Updating Only Process via .NET

~~~powershell
[Environment]::SetEnvironmentVariable(
    'DEMO_SCOPE',
    'process-only',
    'Process'
)

$env:DEMO_SCOPE
~~~

`Process` in the .NET API refers to the current process scope. The value is only inherited by children through normal launch paths; it **does not become a persistent User/Machine variable**.

### 5.2. Updating User Scope

This command **writes persistent configuration**; there is no need to run it in basic exercises:

~~~powershell
# ILLUSTRATION, DO NOT RUN AUTOMATICALLY:
# [Environment]::SetEnvironmentVariable(
#     'MYAPP_CONFIG',
#     'C:\Users\Example\MyApp\config',
#     'User'
# )
~~~

On Windows, this API writes account-level environment configuration. When successful, the value can be seen by new processes whose environments are appropriately constructed/refreshed. **It does not automatically modify `$env:MYAPP_CONFIG` in the PowerShell executing the command.**

### 5.3. Updating Machine Scope

~~~powershell
# ILLUSTRATION, DO NOT RUN AUTOMATICALLY:
# [Environment]::SetEnvironmentVariable(
#     'MYAPP_CONFIG',
#     'C:\ProgramData\MyApp\config',
#     'Machine'
# )
~~~

Writing the Machine environment typically requires administrative privileges and affects multiple accounts/applications. This is a system configuration task, not a workaround for a current terminal window missing PATH.

**Do not use Administrator privileges just to try an exercise about Process scope.**

## 6. Where Are User and Machine Stored?

On Windows, many persistent environment variables are stored in the registry. Common locations:

| Scope | Common location |
| --- | --- |
| User | `HKEY_CURRENT_USER\Environment` |
| Machine | `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment` |

Not every environment value of every program comes solely from these two keys. A process can also receive variables provided by a launcher, service, logon session, policy, app, or container/CI. Certain special values are also generated or handled by Windows via dedicated mechanisms.

### 6.1. Do Not Edit the Registry Directly When Safer Interfaces Exist

PowerShell/.NET APIs and the Windows **Environment Variables** UI are usually easier to verify than manual registry edits. Editing the wrong registry value type, PATH, or system entry can prevent new processes from finding critical commands.

If registry management at deployment scale is required, use proper configuration tools, controlled changes, backups, and a rollback procedure.

### 6.2. Do Not Guess Another Account's HKCU

`HKEY_CURRENT_USER` reflects the hive of the **account/security context running the process**, not necessarily the account the user sees on the desktop. When running a script as a service account, scheduled task, or under different credentials, the User environment may belong to **that account**, not the desktop user.

## 7. CMD: `setx` Saves for Later, Does Not Change the Current Window

Windows provides the `setx` command to write persistent environment variables:

~~~bat
rem ILLUSTRATION ONLY - this command writes User configuration:
rem setx MYAPP_MODE development

rem ILLUSTRATION ONLY - /M writes Machine configuration,
rem usually requiring Administrator privileges:
rem setx /M MYAPP_MODE production
~~~

Comparison with `set`:

| CMD command | Primary affected scope | Running CMD sees it immediately? | Persists after closing terminal? |
| --- | --- | --- | --- |
| `set "MYAPP_MODE=dev"` | Current Process | Yes | No |
| `setx MYAPP_MODE dev` | User persistence | **Does not auto-update** | Yes, for processes whose environments are appropriately constructed/restored |
| `setx /M MYAPP_MODE prod` | Machine persistence | **Does not auto-update** | Yes, if written with appropriate privileges |

An **easily misunderstood** example:

~~~bat
rem Theoretical example; do not run unless you want to persist a User variable.
setx DEMO_PERSIST "saved"

rem This CMD may still see the old value or no variable:
echo %DEMO_PERSIST%
~~~

`setx` writes persistent configuration, but does not edit the environment block of the CMD process running the command. To see a value in the current process, use `set` or launch a shell from an **updated environment source**.

### 7.1. `setx` Is Unsuitable for Arbitrary PATH Edits

**Do not use** a command like the following to append PATH by guesswork:

~~~bat
rem NOT RECOMMENDED:
rem setx PATH "%PATH%;C:\Tools\MyApp\bin"
~~~

Risks:

- `%PATH%` is usually the **combined PATH** from multiple sources, even containing Process-only values; writing it back to User PATH mixes scopes.
- `setx` can **expand variable references** inside the written value, turning `%SystemRoot%` or `%JAVA_HOME%` into concrete pathnames.
- `setx` has **value-length handling limits** depending on version/tool; there is a risk of long PATH values being truncated or unintentionally altered.
- Running it multiple times creates duplicate directories and bloats PATH length.
- The change does not update open CMD/PowerShell windows, causing operators to repeat the command thinking it failed.

When editing PATH persistently, read **User PATH or Machine PATH separately**, prepare the new value, verify no existing entries are lost, and choose the right tool and write permissions.

### 7.2. `setx` Is Not for "Quick Testing"

Because `setx` actually writes registry configuration, it is not an inspection or temporary testing tool. Basic exercises should use `set` or PowerShell `$env:` to avoid altering subsequent logins.

## 8. The Windows Environment Variables UI

Windows provides a UI for editing persistent environment variables, typically accessed via system search for "Edit environment variables for your account" or **System Properties → Advanced → Environment Variables**. Screen names may vary by Windows version.

The UI normally separates two groups:

- **User variables:** configuration for the relevant user account.
- **System variables:** machine-wide configuration for processes under applicable conditions.

Select the right scope before editing. Configuration for a personal application generally does not require changing Machine variables.

### 8.1. Line-by-Line PATH Editor Is Easier to Verify

Modern PATH editors typically display entries one per line. When editing:

1. Determine whether User PATH or Machine PATH is needed.
2. Record the old value for rollback.
3. Add only the directory containing the **trusted executable**, not the `.exe` filename.
4. Do not delete system entries whose purpose you do not know.
5. Check for duplicates, empty paths, non-existent directories, or unsafe write permissions.
6. Confirm, save, and test in a **new process from an updated environment**.
7. If another program breaks, restore the saved configuration.

Administrator privileges are not needed to change the active account's User variables when policy allows; System/Machine variables typically require elevation.

### 8.2. Saved UI Does Not Mean Every Open Program Changes

Even when the dialog displays the new value, already-running PowerShell, CMD, IDE, or service processes may still hold old environment blocks. Some hosts react to change notifications, but **there is no guarantee every process updates automatically**.

## 9. `WM_SETTINGCHANGE` and Update Propagation Limits

Windows has a notification mechanism such as `WM_SETTINGCHANGE` to inform interested applications that system/user settings changed. Some tools and configuration UIs broadcast this message after writing environment changes.

However, this is **not a command overwriting every process's environment block**:

~~~text
User/Machine configuration changes
                 |
                 v
       Notification may be sent
                 |
        +--------+--------+
        |                 |
 Process A handles    Process B ignores
 notification         or lacks support
        |                 |
 May refresh how      Keeps the old
 it spawns children   environment
~~~

A program wanting new values can re-read settings or build a fresh environment for children. Many programs **do not do this**.

### 9.1. Explorer, Windows Terminal, and IDEs

Explorer may react to notifications so that processes launched later from Explorer receive updated settings. However, actual behavior depends on Windows version, launcher, and logon environment.

Windows Terminal, IDEs, or previously opened shell hosts may spawn new tabs/terminals from a **host process still holding the old environment**. Thus opening a new tab does not always take effect; you may need to close/reopen the appropriate host.

### 9.2. When Is Sign-Out or Service Restart Needed?

- Changing only Process scope: **no need** to sign out for the current process to use the value.
- Writing User/Machine scope: a **new process from an updated environment source** is usually enough.
- Parent still holds old environment: consider restarting the **parent/launcher application**.
- Already-running service: update service configuration or **restart the service** per procedure.
- Certain logon/session/policy scenarios may require **logoff/logon**.
- Do not promise "always reboot the whole machine"; nor promise "opening a new tab is definitely enough."

## 10. PATH on Windows: Three Scopes Can Have Different Values

`Path` is the environment variable used to locate executables. On Windows, a process's PATH is normally built from Machine and User settings, and launchers or applications may modify it further.

~~~powershell
$processPath = [Environment]::GetEnvironmentVariable('Path', 'Process')
$userPath    = [Environment]::GetEnvironmentVariable('Path', 'User')
$machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')

# Print lengths only; do not dump full paths.
"Process length: $(([string]$processPath).Length)"
"User length: $(([string]$userPath).Length)"
"Machine length: $(([string]$machinePath).Length)"
~~~

If a variable does not exist, the API may return `$null`. Casting to `[string]` in the example merely helps display length; when checking **unset vs. empty**, preserve the distinction between `$null` and an empty string.

### 10.1. Do Not Write Process PATH Back into User PATH

Process PATH is usually the result of **combining multiple sources and parent edits**. It is not simply equal to `User Path` or `Machine Path` alone.

~~~text
Process PATH does not simply equal User PATH
Process PATH does not simply equal Machine PATH
~~~

Windows normally combines Machine PATH and User PATH when building a user environment, though the final value can differ due to the launcher. Do not use all of `$env:Path` to overwrite User PATH, as that easily mixes sources and duplicates/drops entries.

### 10.2. Read-Only Inspection Without Changing PATH

~~~powershell
# Entries the current process sees on Windows.
$env:Path -split ';'

# Where does PowerShell resolve the command from?
Get-Command git -ErrorAction SilentlyContinue

# Look only for matching native executables.
Get-Command git -All -CommandType Application -ErrorAction SilentlyContinue
~~~

`Get-Command` can match aliases/functions/cmdlets if CommandType is not filtered. To verify the exact executable, inspect `-CommandType Application` and the actual pathname.

### 10.3. Services and CI Do Not Use the Desktop User's PATH by Default

A service or CI job may run under a different account or be passed a custom environment by its launcher. It does not automatically pick up the User PATH of the account visible in the GUI. For essential dependencies, pin executable paths and versions reproducibly within the **actual execution context**.

## 11. When User and Machine Share the Same Variable Name

Suppose Windows stores two values:

~~~text
Machine: MYAPP_MODE=shared
User:    MYAPP_MODE=personal
~~~

In a normal user environment, the **User** value of an ordinary variable may take precedence over a same-named Machine value when constructing the environment. `Path` is handled differently, typically involving **combining** components from Machine and User.

Do not write your own function merging all User/Machine variables with a naive rule: Windows has special variables, expansion steps, launcher-supplied environments, and policies where construction differs.

### 11.1. Verify All Three Sources Instead of Guessing

~~~powershell
$names = @('MYAPP_MODE', 'TEMP', 'Path')

foreach ($name in $names) {
    $processValue = [Environment]::GetEnvironmentVariable($name, 'Process')
    $userValue = [Environment]::GetEnvironmentVariable($name, 'User')
    $machineValue = [Environment]::GetEnvironmentVariable($name, 'Machine')

    [pscustomobject]@{
        Name          = $name
        ProcessIsSet  = $null -ne $processValue
        UserIsSet     = $null -ne $userValue
        MachineIsSet  = $null -ne $machineValue
    }
}
~~~

This example displays **presence only**, avoiding printing values that might hold secrets to the screen. If actual PATH analysis is needed, do it in controlled logs and filter sensitive entries per policy.

### 11.2. User Scope Does Not Necessarily Mean the Desktop User

A scheduled task, Windows service, or process launched via `Run as different user` may be started under another account. In that case `User` environment is determined by the **account context and how logon/launcher loads environments**; do not attribute every variable in the desktop account's `HKCU` to a service account.

## 12. A New Process May Still Receive Old Values

This is a very common point of confusion:

~~~text
T0: Explorer/IDE/Terminal host starts, reads environment E0
T1: User saves new User variable E1
T2: Host process from T0 is still running with E0
T3: Host launches a child shell -> may pass E0
T4: User sees a "new" shell yet the variable is still old
~~~

What needs to change is the **environment source the child shell receives**, not necessarily a config file on disk.

### 12.1. Distinguishing "New Tab" from "New Host"

- Closing a tab and opening a tab in the **same Windows Terminal process**: may still inherit the old environment from the host.
- Closing the host completely and reopening the application from an updated Explorer: has a chance to receive the new environment.
- Opening a shell from an un-restarted IDE: may still use the environment the IDE held previously.
- Using a command that spawns a child with a custom environment block: the result may **differ from Explorer**, even under the same user account.

Do not make rigid promises that all hosts follow the same auto-refresh rule; verify on the exact app/OS.

### 12.2. Reading the Registry Is Not the Same as Process Variables

If:

~~~powershell
[Environment]::GetEnvironmentVariable('MYAPP_MODE', 'User')
~~~

returns `production`, while:

~~~powershell
$env:MYAPP_MODE
~~~

is still `development`, there is **no contradiction**. The value stored for User scope can differ from the environment already received and modified by the current process.

## 13. PowerShell Profile Is Not the User Environment Registry

PowerShell has **profile scripts**, usually `.ps1` files run when a PowerShell session starts depending on host and profile options.

~~~powershell
# Observe paths only:
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
~~~

A profile may assign:

~~~powershell
# Illustrates profile content only.
# $env:MYAPP_MODE = 'profile-session'
~~~

When the profile executes, this assignment normally **only modifies the running PowerShell process's environment**. It is **not the same as writing a User/Machine value to the registry** via `SetEnvironmentVariable(..., 'User')`.

### 13.1. Why Might a New PowerShell See It While CMD Does Not?

If a value is assigned only in a PowerShell profile:

- A new PowerShell session that runs the profile can receive the value.
- A new CMD **does not run PowerShell profiles**, so it does not automatically get assigned that value.
- PowerShell run with `-NoProfile` may **not receive assignments from the profile**.
- Whether scripts running in a new child PowerShell get the profile depends on invocation flags.

A value "persisting across multiple PowerShell openings" **does not prove** it was saved in the User environment registry.

### 13.2. CMD AutoRun Is Not the User Environment Registry Either

CMD can be configured to execute startup commands (AutoRun) in certain circumstances. `cmd /d` bypasses AutoRun when appropriate. If AutoRun invokes `set NAME=value`, CMD's environment may change on startup, but that is **CMD startup code**, not proof of a persistent User/Machine variable.

Do not use shell startup mechanisms to paper over an application/service missing a configuration variable that needs an explicit contract.

## 14. Interaction Between PowerShell, CMD, Bash, and WSL

Different shells use **different syntax** to read and modify the environments of processes they manage:

| Environment | Assign Process variable | Read variable | Writes Windows User/Machine directly? |
| --- | --- | --- | --- |
| PowerShell on Windows | `$env:MYAPP_MODE = 'dev'` | `$env:MYAPP_MODE` | Yes via Windows API/tools, if permitted |
| CMD | `set "MYAPP_MODE=dev"` | `%MYAPP_MODE%` | Yes via `setx` or Windows UI |
| Bash on Linux | `export MYAPP_MODE=dev` | `$MYAPP_MODE` | Does not use Windows registry scopes |
| Bash in WSL | `export MYAPP_MODE=dev` | `$MYAPP_MODE` | Does not automatically mirror Windows User/Machine environment |
| Git Bash/MSYS | `export MYAPP_MODE=dev` | `$MYAPP_MODE` | Has its own Windows interop; do not assume PowerShell syntax |

Bash in WSL is a Linux process inside the WSL environment, so environment variables and PATH inside it do not **automatically** reflect every Windows User/Machine change through the same mechanism native CMD/PowerShell use. WSL has its own environment interoperability/configuration mechanisms, such as `WSLENV` in appropriate contexts.

### 14.1. Do Not Mechanically Translate PATH Separators

On Windows, PATH uses `;`. In Bash/Linux/WSL, PATH normally uses `:`. A Windows PATH string such as:

~~~text
C:\Windows\System32;C:\Tools\MyApp\bin
~~~

cannot be copied verbatim into Linux Bash expecting the same executable list. Paths also have different structures (`C:\...` vs. `/mnt/c/...` in some WSL configurations).

### 14.2. Processes Launched from PowerShell Can Inherit Environment

If PowerShell sets:

~~~powershell
$env:MYAPP_MODE = 'windows-shell'
~~~

and then launches a child CMD, CMD can receive this value via **environment inheritance at process creation**. This is not because CMD reads the PowerShell profile or PowerShell writes the registry.

## 15. Safe Experiment: Modify Process, Observe in Child, Restore

The goal of this lab is to see **Process changes and child inheritance** without **writing User/Machine configuration** and without Administrator privileges.

Run in PowerShell on Windows:

~~~powershell
# Use a dedicated variable name for the lab.
$name = 'MYAPP_SCOPE_DEMO'

$hadVariable = Test-Path "Env:$name"
$oldValue = [Environment]::GetEnvironmentVariable($name, 'Process')

try {
    # Modifies only the current PowerShell process.
    $env:MYAPP_SCOPE_DEMO = 'created-in-parent'
    "Parent sees: $env:MYAPP_SCOPE_DEMO"

    # Choose the available PowerShell executable on Windows.
    $executableName = if ($PSVersionTable.PSEdition -eq 'Core') {
        'pwsh.exe'
    }
    else {
        'powershell.exe'
    }

    $childExe = Join-Path $PSHOME $executableName

    # New child process reads the snapshot from parent.
    & $childExe -NoProfile -Command '$env:MYAPP_SCOPE_DEMO'

    # Parent still sees the value it set.
    "Parent after child: $env:MYAPP_SCOPE_DEMO"
}
finally {
    # Restore exact observed state; do not delete User configuration.
    if ($hadVariable) {
        [Environment]::SetEnvironmentVariable($name, $oldValue, 'Process')
    }
    else {
        Remove-Item -Path "Env:$name" -ErrorAction SilentlyContinue
    }
}
~~~

**Expected result:** parent and child print `created-in-parent`. If the child executable does not exist at the expected location in an unusual installation/packaging, the lab should report an error rather than **attempting to install/overwrite anything**.

### 15.1. Why Use try/finally?

If spawning the child throws an error, the `finally` block still gets a chance to restore the test session's **process environment**. This applies only when the PowerShell process can continue cleanup; it is not a guaranteed transaction if the host is forcibly killed.

### 15.2. Check User Scope Before and After the Lab

~~~powershell
# Read-only: same variable name in User scope (if any).
[Environment]::GetEnvironmentVariable('MYAPP_SCOPE_DEMO', 'User')
~~~

The lab does not call APIs writing `User` or `Machine`, so it does not alter those two persistent configurations. If a User value with the same name existed beforehand, it will still remain after the lab even though the Process variable was restored.

### 15.3. Second Lab: CMD Process-Only

In a separate CMD window:

~~~bat
@echo off
set "MYAPP_SCOPE_DEMO=cmd-only"
echo Parent CMD: %MYAPP_SCOPE_DEMO%

cmd /d /c set MYAPP_SCOPE_DEMO
~~~

In the child command, `set MYAPP_SCOPE_DEMO` lists variables starting with that name without needing `%NAME%` syntax across two CMD layers. This avoids **early variable expansion** bugs in the parent CMD. The lab modifies only the running CMD's and child's environment, without using `setx` or writing to the registry.

## 16. When Should You Persist Configuration?

Before writing User/Machine environment, determine:

1. **Who needs the variable?** Just one task, one account, or every account/service?
2. **Does it need to survive across new sessions?** If not, Process scope suffices.
3. **Does it contain secrets?** Prefer a secret store instead of the User/Machine registry.
4. **Is there a name collision?** Check Process, User, and Machine.
5. **Which processes need restarting?** Launcher, terminal host, IDE, or service?
6. **How to roll back?** Know the old value, including whether the variable was absent.
7. **Who has write permission?** User scope and Machine scope have different permission requirements.

| Scenario | Usually appropriate scope | Reason |
| --- | --- | --- |
| One-off build | Process | Does not affect other runs |
| Script in the current terminal | `$env:NAME` / CMD `set` | Takes effect directly |
| Personal app needing a stable value | User or app config file | Persists across sessions |
| Shared multi-user configuration | Machine or system configuration | Centralized management; requires permission control |
| Windows service | Service manager/dedicated environment | Does not rely on user shell |
| CI credential | Secret manager/CI injection | Avoids storing secrets broadly |
| PowerShell prompt/alias | PowerShell profile | Interactive only |

**Choose the narrowest scope that meets the requirement.**

### 16.1. Example of Writing User Configuration (Reference Only)

~~~powershell
# WARNING: Lines below modify persistent User configuration if uncommented.
# [Environment]::SetEnvironmentVariable(
#     'MYAPP_DATA',
#     'C:\Users\Example\AppData\Local\MyApp',
#     'User'
# )
~~~

After a real write, **verify User scope** and separately verify **a future process** spawned from an updated environment. The two checks are not equivalent.

### 16.2. Deleting a User Value Is Also a Persistent Change

~~~powershell
# Do not run without confirming ownership and intent to delete the variable:
# [Environment]::SetEnvironmentVariable('MYAPP_DATA', $null, 'User')
~~~

Passing `$null` with a User/Machine target in the corresponding Windows API is normally used to delete configuration in that scope. Deleting a User variable does not automatically delete a same-named Machine variable; already-running processes may continue using the old value.

## 17. Immediate and Persistent Effect Requires Considering Both Scopes

Suppose an application needs to see `MYAPP_HOME` in the **current PowerShell** while also preserving it when opening new terminals. In principle, two separate operations are required:

~~~powershell
# ILLUSTRATION ONLY, DO NOT EXECUTE AUTOMATICALLY.
# $value = 'C:\Tools\MyApp'
#
# # Write User scope.
# [Environment]::SetEnvironmentVariable('MYAPP_HOME', $value, 'User')
#
# # Write Process scope for current PowerShell.
# $env:MYAPP_HOME = $value
~~~

If you only write User, `$env:MYAPP_HOME` in the running window may stay stale. If you only write Process, the value is lost when the process exits. The two writes are also **not an atomic transaction**: each step requires error checking and a rollback plan.

### 17.1. Do Not "Refresh" the Entire Environment by Overwriting Everything

A hasty workaround is reading all User/Machine variables and overwriting `$env:` wholesale. That can wipe out Process-only variables, build toolchain PATH entries, IDE/CI-supplied environments, or injected secrets.

**Prefer updating only the specific variable needed**, or spawning a new process from the right launcher/environment.

## 18. Unset, Empty String, and Non-Empty Value

Three states have distinct meanings:

| State | Example meaning |
| --- | --- |
| Does not exist (Unset) | Apply application default |
| Exists but empty | May mean intentionally cleared or misconfigured |
| Non-empty content | Use after validation |

Reading by scope:

~~~powershell
$value = [Environment]::GetEnvironmentVariable('MYAPP_OPTION', 'User')

if ($null -eq $value) {
    'Variable is absent at User scope'
}
elseif ($value -eq '') {
    'User variable is empty'
}
else {
    'User variable is nonempty'
}
~~~

`if ($env:MYAPP_OPTION)` normally cannot distinguish the first two cases. PowerShell 7.5 introduced changes regarding assigning an empty string to an environment variable compared to earlier versions; when compatibility matters, verify the PowerShell version and presence via provider/API.

## 19. CMD: Expansion Time Differs from Assignment Time

CMD reads `%NAME%` according to parsing rules. With a `(...)` command group, variable expansion via `%NAME%` in batch files can happen **before the `set` command inside the group executes**:

~~~bat
@echo off
set "MYAPP_STEP=before"

(
    set "MYAPP_STEP=after"
    echo Seen by percent expansion: %MYAPP_STEP%
)
~~~

The `echo` line can display `before` even though `set` already updated the Process environment. This is **variable expansion timing**, not a failure to write the environment.

CMD has delayed expansion `!NAME!` when enabled via the appropriate option, though it has its own escaping rules and data containing `!` can be affected. Do not use it as a universal fix without checking input.

### 19.1. `setx` Does Not Edit the Current Process

`setx NAME value` writes persistent configuration, yet `echo %NAME%` in the open CMD may still display the old value. Do not run `setx` repeatedly; check User/Machine scope and spawn a new process from an appropriate environment source.

### 19.2. PowerShell `set` Differs from CMD `set`

In PowerShell, `set` is normally an alias for `Set-Variable`:

~~~powershell
Get-Alias set -ErrorAction SilentlyContinue
~~~

It is **not equivalent** to the CMD built-in `set`. To modify the process environment in PowerShell, use `$env:NAME` rather than pasting batch examples verbatim into PowerShell.

## 20. Passing Environment from PowerShell to a Child CMD

~~~powershell
# Modifies only the current Process.
$env:MYAPP_SCOPE_DEMO = 'from-powershell'

# Child CMD uses inherited environment.
# Single quotes in PowerShell prevent interpolation of %...% characters.
& $env:ComSpec /d /c 'set MYAPP_SCOPE_DEMO'
~~~

`$env:ComSpec` normally points to the CMD executable on Windows. If the variable was altered or is missing, verify the executable path before invoking; never use a path from untrusted input.

The child CMD sees the value via **environment inheritance** at creation time, not because PowerShell saved a User variable. A process launched by a launcher with a custom environment may receive values different from the parent; inheritance is the common default, **not an invariant of every `CreateProcess` invocation**.

## 21. Environment Variables vs. Application Configuration Files

| Value type | Appropriate option |
| --- | --- |
| Temporary build directory | Job Process variable |
| App-specific config | Config file or User variable |
| Machine-wide config | Machine variable after approval |
| Multi-field structured data with schema | JSON/TOML/config parser |
| Token/password/key | Credential store/secret manager |
| Alias, prompt, completion | PowerShell profile |
| Windows service config | Service-specific configuration |
| Single-run parameter | CLI argument |

User/Machine environments broadly affect future processes within their scope. If a value pertains to only one application, a config file or CLI parameter is usually easier to version, validate, and roll back.

## 22. Scenario: Tool Installed, Terminal Still Doesn't See It

Suppose an installer adds the directory containing `mytool.exe` to **User PATH**. In a PowerShell opened before installation:

~~~powershell
Get-Command mytool -CommandType Application -ErrorAction SilentlyContinue
~~~

finds no tool. Yet after completely closing Windows Terminal and reopening it from a fresh environment, the command works.

**Explanation:**

1. The installer wrote persistent User PATH.
2. The earlier Windows Terminal/PowerShell still kept the old Process PATH.
3. A new tab might still have been spawned from the old host.
4. Once the relevant app/launcher was restarted with the updated environment, the new child received the new PATH.
5. `Get-Command` only finds the tool when the directory containing the executable is in Process PATH with proper access permissions.

### 22.1. Diagnosing Without Modifying PATH

~~~powershell
$tool = Get-Command mytool -CommandType Application -ErrorAction SilentlyContinue

if ($null -eq $tool) {
    'mytool unavailable in this process'
}
else {
    "mytool path: $($tool.Source)"
}

$storedPath = [Environment]::GetEnvironmentVariable('Path', 'User')
$processPath = [Environment]::GetEnvironmentVariable('Path', 'Process')

"User Path exists: $($null -ne $storedPath)"
"Process Path exists: $($null -ne $processPath)"
~~~

Do not run `setx PATH ...` again before determining the root cause; the risk of duplication/truncation outweighs any benefit.

### 22.2. It Might Not Be a PATH Error

If refreshing the process still does not reveal the tool, verify the tool **is actually installed**, matches architecture/OS, is not blocked, has execute permissions, and is not shadowed by a same-named executable/alias.

## 23. Scenario: Windows Service Does Not Receive User Variable

A service running under a dedicated account requires `MYAPP_DATA_DIR`. An administrator writes this variable into the **desktop account's** User variables and restarts PowerShell; the service still does not receive it.

This is not necessarily a PowerShell bug: services normally run under a **different identity, launcher, and lifecycle**.

Proper workflow:

1. Identify the actual service account.
2. Determine whether the service gets its environment from Service Control Manager, policy, or an application config.
3. Check the service account's permissions on the target directory.
4. Provide configuration at the **service scope** if the service supports it.
5. Restart the service per procedure, then inspect the **new service process**.
6. Do not promote a variable from User to Machine just because the service missed it: Machine scope affects many other applications.

Do not place service secrets in User/Machine environment without controls; use an approved credential provider or secret management.

## 24. Scenario: IDE Terminal Sees Old PATH

An IDE opens at `T0`, then User PATH is edited at `T1`. An integrated terminal opened at `T2` still misses the tool, whereas a new PowerShell opened from Explorer sees it.

~~~text
T0: IDE host creates environment E0
T1: User PATH saves E1
T2: IDE host E0 spawns child terminal -> E0
T3: PowerShell from environment source E1 -> E1
~~~

Distinguish a **new terminal** from a **new host process**. If the IDE host still has E0, restart the appropriate IDE/launcher after verifying User PATH. Do not overwrite PATH repeatedly to test.

### 24.1. The Launcher May Live Outside the IDE

An IDE manager app or background daemon can also hold an environment from an older session. If restarting the IDE still fails, identify which process actually launches the terminal/IDE and which environment that launcher uses.

## 25. Workflow for Diagnosing Why a Variable Doesn't Appear

Follow this order:

1. Identify the shell: PowerShell, CMD, Bash/WSL, or direct executable.
2. Identify the process needing the variable and the account running it.
3. Read **Process scope** inside the exact process under inspection.
4. Read **User and Machine scopes** using read-only APIs or UI.
5. Verify whether the variable has duplicate names, overrides, or is empty.
6. Determine whether the editor used `set`, `setx`, `$env:`, PowerShell profile, or Windows Settings.
7. Check whether the launcher/host opened **before or after** the variable was saved.
8. For PATH, check actual executables and directory order, not just string length.
9. Restart only the appropriate host/service per procedure; avoid rebooting the whole machine unnecessarily.
10. Pick the narrowest modification scope and prepare rollback if persistence is needed.

### 25.1. Symptom and Cause Table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `$env:NAME` lost on PowerShell close | Only Process changed | Configure User/app if persistence needed |
| `setx` succeeds yet old CMD sees old value | `setx` does not update running process | Verify User scope; launch a new process |
| New tab in Windows Terminal misses new PATH | Terminal host holds E0 | Restart the right host |
| IDE terminal cannot find tool | Parent IDE still has old PATH | Restart appropriate IDE/launcher |
| Service misses desktop User variable | Different service account/environment | Use service configuration |
| CI misses PATH from personal terminal | CI runner has a different environment | Install/declare dependency in CI |
| User and Machine share name; unexpected Process value | Scope resolution or parent edits | Read all three scopes |
| CMD `set` doesn't survive new window | Process scope | Choose User/app config |
| PowerShell `set` doesn't update `$env:` | `Set-Variable` alias differs from CMD `set` | Use `$env:NAME` |
| PATH duplicated or truncated | `setx PATH "%PATH%;..."` or repeated concatenation | Restore individual User/Machine sources |
| PowerShell profile sets var yet CMD misses it | Profile does not write User registry | Choose the right scope |
| User variable deleted yet process keeps it | Old process snapshot | Restart relevant process or edit Process |
| Empty string treated as missing variable | Truthiness logic and runtime | Distinguish null/empty |
| Tool runs wrong version | PATH order/alias collision | `Get-Command -All`, verify executable |
| Elevated shell has different variables than desktop shell | Different identity/launcher | Verify account and scope |

### 25.2. Do Not Dump All Variables to Logs

`Get-ChildItem Env:` or CMD `set` without arguments can print tokens, passwords, or private data. When debugging production/CI, output only **the presence of a specific variable**, and do not disclose sensitive values.

### 25.3. Environment Is Not a Secure Secret Store

Environments can be accessed by child processes, crash dumps, or debug/monitoring tools depending on privileges. User/Machine persistence makes data outlive intended lifetimes. Use an approved secret manager/credential store with least privilege.

## 26. Previewing a User PATH Change Without Writing to the Registry

A script wanting to add `C:\Tools\MyApp\bin` to User PATH should not blindly assign:

~~~powershell
# NOT RECOMMENDED:
# [Environment]::SetEnvironmentVariable(
#     'Path', "$env:Path;C:\Tools\MyApp\bin", 'User'
# )
~~~

Reason: `$env:Path` is the **combined Process PATH**, whereas the `'User'` target expects the User PATH value alone. Overwriting can create duplicate directories, lose references, expand values unintentionally, or alter executable lookup precedence.

### 26.1. Building a Preview in a Local Variable Only

~~~powershell
# Does not write User/Machine; calculates only.
$directoryToAdd = 'C:\Tools\MyApp\bin'

$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if ($null -eq $userPath) {
    $userPath = ''
}

# Split only by Windows separator for illustration.
$existingDirectories = @(
    $userPath -split ';' | Where-Object { $_ -ne '' }
)

$alreadyPresent = $existingDirectories -contains $directoryToAdd

if ($alreadyPresent) {
    'Directory already appears in User Path'
}
else {
    $previewUserPath = if ([string]::IsNullOrEmpty($userPath)) {
        $directoryToAdd
    }
    else {
        "$userPath;$directoryToAdd"
    }

    "Current User Path length: $($userPath.Length)"
    "Preview User Path length: $($previewUserPath.Length)"
    'No configuration was changed'
}
~~~

`-contains` in PowerShell on Windows normally performs case-insensitive string comparison, yet **does not** canonicalize symlinks, `..`, slashes, or equivalent path forms. This is a preview for a specific pathname, **not a complete production PATH editor**.

Before real-world application, also add:

- `Test-Path -LiteralPath $directoryToAdd -PathType Container` for basic directory validation.
- Verification of directory write permissions and trustworthiness of contained executables.
- Checks for empty/duplicate entries, path expansion, quoting, and length limits.
- Backup of old User PATH and diff inspection.
- Authorization to modify User/Machine configuration.
- A rollback plan in case another executable is shadowed.

### 26.2. Rollback Is Not "Capture Process PATH and Reassign"

When persisting User PATH changes, rollback must restore the **User PATH value saved prior to the change**, not take a terminal's active Process PATH. The two scopes can differ from the start.

If the variable **did not exist previously**, rollback must distinguish "deleting the added User value" from "writing an empty string." For machine-level config, rollback also requires corresponding permissions and policies.

## 27. Team Workflow and Configuration Deployment Rules

Machine/account environment variables are **system state**, so changes can affect code outside the project being worked on. When deploying:

1. **Describe purpose**: variable name, allowed values, scope, and consuming apps.
2. **Define owner**: who has change authority and review process.
3. **Record pre-change state**: variable presence, old value, User vs. Machine.
4. **Avoid secrets**: place only suitable environment values, no long-lived passwords/tokens.
5. **Separate shared config from per-job config**.
6. **Script the rollout**: config UI, API, installer, GPO, or service deployment.
7. **Verify after change in a new process** spawned from the right host.
8. **Check integrity of other applications** if changing PATH or system variables.
9. **Have rollback and support contacts** if other processes are impacted.
10. **Document provenance**: why the variable exists, at which scope, and when it is used.

### 27.1. Avoid Unreproducible Manual Configurations

One developer edits User PATH via UI, another edits a PowerShell profile, another uses `setx`. The same final variable name can come from **multiple sources**, causing discrepancies across terminals, CI, IDEs, and services.

Projects should explicitly declare:

~~~text
Dependency:
  tool: mytool
  version: tested version
  source: approved installer/package
  environment scope: Job Process
  expected PATH entry: verified path
  validation: Get-Command + version check
~~~

For apps with automated deployment, job/CI configuration and infrastructure-as-code usually yield better auditing and rollback than ad-hoc User/Machine edits by individuals.

### 27.2. Do Not Change Machine PATH to Fix a Display Issue

If an old terminal does not see a new PATH, rerunning the installer or editing Machine PATH does not fix the root cause and widens blast radius. Check the parent/host's environment snapshot first.

## 28. Practice Exercises

### Exercise A — `set` and `setx`

In CMD, a user runs:

~~~bat
set "MYAPP_MODE=dev"
echo %MYAPP_MODE%
~~~

Then closes the window and opens a new CMD. Is the `dev` value guaranteed to remain?

**Answer:** No. `set` modifies the current CMD process's environment; unless a persistent source/launcher supplies it again, the value is lost when the old CMD closes.

### Exercise B — `setx` Succeeds Yet `echo` Is Still Stale

Someone runs `setx MYAPP_MODE prod`, then `echo %MYAPP_MODE%` in the same old CMD still prints `dev`. Why?

**Answer:** `setx` updates persistent User configuration, without overwriting the current CMD process's environment. Inspect User scope and a new process created from an updated environment.

### Exercise C — PowerShell `$env:` and User Scope

~~~powershell
$env:MYAPP_MODE = 'temporary'
[Environment]::GetEnvironmentVariable('MYAPP_MODE', 'User')
~~~

Must the second call return `temporary`?

**Answer:** No. `$env:` modifies only Process scope; User scope may lack the variable or contain another stored value.

### Exercise D — User Persistence

Suppose User configuration stores `MYAPP_HOME=C:\Tools\MyApp`, yet a previously open PowerShell has `$env:MYAPP_HOME='C:\OldApp'`. Did the User write fail?

**Guidance:** Cannot be concluded from Process value alone. Read `[Environment]::GetEnvironmentVariable('MYAPP_HOME','User')`, then test a new process from an appropriate host environment.

### Exercise E — Parent and Child

PowerShell A assigns `$env:DEMO_SCOPE='one'` and launches child B. Afterward A changes to `'two'`. Does B automatically switch to `two`?

**Answer:** No. B normally retains the environment snapshot from launch time unless app B has its own refresh mechanism.

### Exercise F — Two Independent PowerShells

PowerShell A and B are already open. A modifies `$env:DEMO_SCOPE`. Does B auto-update?

**Answer:** No. Each process maintains its own environment; A does not push upward to the launcher or sideways to B.

### Exercise G — Windows Terminal New Tab

User PATH changed, yet a new tab still sees the old PATH. Does that prove Windows failed to save the new value?

**Answer:** No. The tab may receive its environment from the old Windows Terminal host. Verify User PATH, then restart the appropriate host if needed.

### Exercise H — PATH Written with `setx`

Why should the following command not be used to add PATH persistently?

~~~bat
setx PATH "%PATH%;C:\Tools\MyApp\bin"
~~~

**Guidance:** Mixes Process PATH (which may combine User/Machine and other edits) into User PATH, risking lost structure, duplicates, expansion, and `setx` length limits.

### Exercise I — Executable Not Found

PowerShell sees `C:\Tools\MyApp\bin` in PATH yet `Get-Command mytool -CommandType Application` is still empty. What else is possible?

**Guidance:** File does not exist, wrong directory, insufficient permissions, incompatible executable, or PATH entry not parsed as expected. Do not edit the registry before verifying the actual tool.

### Exercise J — Service Account

A service runs under a separate account, and desktop User PATH contains `C:\Tools\X`. Is the service guaranteed to receive that entry?

**Answer:** No. A service receives its environment per service account/launcher/config; verify the exact identity and deployment.

### Exercise K — Profile Is Not the Registry

A line in a PowerShell profile:

~~~powershell
$env:MYAPP_MODE = 'profile-value'
~~~

does that cause a new CMD opened from Explorer to automatically receive the variable?

**Answer:** No. The profile runs in applicable PowerShell sessions; it does not automatically write to the User/Machine environment registry.

### Exercise L — User vs. Machine

User and Machine both declare `MYAPP_MODE` with different values. Do all processes see the same thing?

**Guidance:** Do not assume so. Ordinary variables are resolved by account context and launcher; `Path` has special merging rules, and processes can override further. Read all three scopes in the process being verified.

### Exercise M — CMD Delayed Expansion

Why can `echo %NAME%` inside a CMD command group `(...)` print the value from before `set "NAME=..."` runs?

**Guidance:** CMD parses/percent-expands per command block; understand `!NAME!` and delayed expansion when using it, though do not enable it without checking data containing `!`.

### Exercise N — Changing a User Variable and Rollback

An installer changes a User variable, and then another app breaks. What must be recorded before the change to roll back accurately?

**Guidance:** Save the old value **at the User scope**, recording whether the variable existed, its name, target scope, and timestamp; do not use a Process value to restore User configuration.

### Exercise O — Secrets in the Environment

Why shouldn't passwords be stored as User/Machine environment variables just for script convenience?

**Guidance:** Long-lived persistence, accessible to processes/children/debug tools per privileges, and risk of logging. Use an approved secret manager/credential store with narrow permissions and lifetime.

## 29. True/False Self-Check Table

| Statement | True/False | Why |
| --- | --- | --- |
| "`$env:MYAPP_MODE = 'dev'` saves the variable for the next logon" | False | Modifies only the current PowerShell's Process scope |
| "CMD `set` and `setx` have the same impact scope" | False | `set` is Process; `setx` writes persistent configuration |
| "`setx` updates the running CMD immediately" | False | The old window keeps its own environment block |
| "`[Environment]::SetEnvironmentVariable` accepts Process/User/Machine targets" | True | Must pass the right target and verify on Windows |
| "A child normally inherits a copy of its parent's environment" | True | Unless the launcher provides a custom environment |
| "Child modifying environment automatically changes parent" | False | No default two-way sharing |
| "Writing a User value means all open processes see the new value" | False | Old processes still hold their own snapshots |
| "Desktop account's User variable belongs to every Windows service" | False | Service identity and launcher may differ |
| "A new tab from an old Windows Terminal can get an old PATH" | True | The host process may retain pre-change environment |
| "Every User/Machine change requires rebooting the whole machine" | False | Usually a new process/host suffices |
| "`WM_SETTINGCHANGE` automatically overwrites every process's environment" | False | It is a notification; apps decide whether to react |
| "Machine variables usually affect a broader scope than User" | True | Requires appropriate privileges and protective procedures |
| "`Path` should be treated like a simple ordinary variable" | False | Has merging mechanism and important lookup ordering |
| "You can safely use raw `$env:Path` to write User PATH" | False | Process PATH may include Machine/User/launcher modifications |
| "`setx PATH "%PATH%;..."` risks corrupting PATH" | True | Expansion, length limits, duplication, and scope mixing |
| "PowerShell profile assigning `$env:` equals saving User registry" | False | Profile is a shell startup script |
| "PowerShell `set` and CMD `set` are the same command" | False | PowerShell `set` is usually an alias for `Set-Variable` |
| "Knowing a variable is empty suffices to conclude it doesn't exist" | False | Must check null/empty per API and runtime |
| "Bash in WSL and CMD share the same User/Machine registry mechanism" | False | WSL has its own Linux/interoperability environment |
| "User/Machine environment is always a good place to store tokens" | False | Data persists broadly/long-term and risks exposure |
| "Process-only testing is a low-risk starting point" | True | Can be restored without touching the registry |
| "A persistently stored value can still be absent in a running IDE" | True | The IDE may still hold an old environment |
| "Deleting a User variable deletes the Process copy in all open apps" | False | Old processes retain their own environment copies |
| "User PATH rollback must use the User PATH value from before the change" | True | Never use combined Process PATH as the original backup |

## 30. Checklist Before Modifying Windows Environment

- [ ] Do I know whether I am working in **PowerShell, CMD, or Bash/WSL**?
- [ ] Have I determined whether this variable is only needed at **Process**, **User**, or **Machine**?
- [ ] Do I clearly distinguish modifying the current session from persisting across new sessions?
- [ ] If only testing, am I using `$env:NAME` or CMD `set` instead of `setx`?
- [ ] Do I know `setx` does not update the running CMD/PowerShell environment?
- [ ] Have I read all three targets via `GetEnvironmentVariable(..., target)` when needed?
- [ ] Do I distinguish **missing variable**, **empty variable**, and **non-empty variable**?
- [ ] Do I know PowerShell versions can affect how empty environment variables are represented?
- [ ] Do I understand child processes normally inherit an environment snapshot at creation?
- [ ] Am I avoiding assuming parent or sibling processes receive changes from a child?
- [ ] Have I checked the **launcher/host process** of the terminal or IDE?
- [ ] When a new tab still sees old values, have I refrained from blindly writing PATH again?
- [ ] If a fresh environment is needed, do I know to restart the right terminal host/IDE/service as appropriate?
- [ ] Am I avoiding assuming every change requires restarting Windows?
- [ ] Do I understand `WM_SETTINGCHANGE` does not auto-update every process?
- [ ] Am I avoiding confusing PowerShell profiles/CMD AutoRun with User/Machine registry?
- [ ] For Windows services, have I verified the service account and service configuration?
- [ ] For CI, am I using CI environment/secret management instead of relying on desktop user config?
- [ ] Am I avoiding using CMD `set` syntax in PowerShell with assumed identical meaning?
- [ ] Am I avoiding `setx PATH "%PATH%;..."` for persistent PATH appending?
- [ ] Am I modifying **User PATH or Machine PATH from the exact source**, without writing combined Process PATH?
- [ ] Have I checked the real PATH directory, write permissions, and executable lookup order?
- [ ] Are there PATH length limits, duplicate values, or empty directories to handle?
- [ ] If persistent edits are needed, have I recorded pre-change values and rollback steps?
- [ ] Do I have clear authorization/policy before modifying Machine variables?
- [ ] Am I avoiding putting passwords, tokens, or keys arbitrarily into User/Machine environment?
- [ ] If calling native children, have I verified how environments are inherited or overridden?
- [ ] Am I avoiding assuming WSL PATH/Linux variables mirror Windows registry environments?
- [ ] Am I testing in **Process scope** and restoring afterward without leaving unwanted persistent config?
- [ ] Have I verified results in the **actual target process** needing the variable, not just my PowerShell?
- [ ] When values do not appear, do I distinguish persistent config errors from stale parent snapshots?
- [ ] Have I documented owner, purpose, scope, verification, and rollback for shared variables?

**Conclusion:** on Windows, a command like `$env:NAME = 'value'` in PowerShell or `set "NAME=value"` in CMD primarily alters **Process environment**, taking effect immediately in that process and normally inherited by children launched afterward. Conversely, `setx`, the Environment Variables UI, and `[Environment]::SetEnvironmentVariable(..., 'User'/'Machine')` can **save persistent configuration** without automatically altering already-running terminals, IDEs, or services. When both are needed, understand that they are **two operations across two distinct scopes**. For `PATH`, never overwrite User PATH with combined Process PATH; verify the exact source, ownership, executable ordering, and rollback plan. Safe practice starts in Process scope, verifies with a child process, and persists User/Machine configuration only when truly needed and properly controlled.
