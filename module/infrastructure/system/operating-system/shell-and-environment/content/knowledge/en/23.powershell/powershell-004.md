# The Env: Provider and Variables with the env Prefix

In PowerShell, a statement such as `$env:APP_MODE = 'test'` behaves differently from `$APP_MODE = 'test'`. The `env:` prefix is not decoration on a variable name: it points to the **Environment provider**, where PowerShell exposes the environment variables of the **running process** as a logical drive `Env:`. You can read a variable with `$env:APP_MODE` or with provider cmdlets such as `Get-Item Env:APP_MODE`; both refer to the current process's environment, not a file on drive `C:`.

This lesson is part of the **PowerShell** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module covering shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, processes, and `PATH`. The specific learning target is **"The Env: Provider and Variables with the env Prefix"**: understanding the meaning of each syntax, reading/writing/removing variables properly, choosing the right scope of impact, and avoiding confusion between PowerShell and Bash or CMD.

**After this lesson, you will be able to:**

- Explain that `Env:` is a **PowerShell drive (PSDrive)** supplied by the Environment provider, not a physical drive or the registry.
- Distinguish `$name`, `$env:NAME`, `Env:NAME`, and `$PROFILE` by how data is managed.
- Read variables via `$env:NAME`, `Get-Item`, `Get-ChildItem`, `Test-Path`, and `[Environment]::GetEnvironmentVariable`.
- Create, update, and remove **Process** variables via variable syntax or provider cmdlets.
- Handle variable names incompatible with simple reference syntax using brace-delimited syntax or literal paths.
- Know the case-sensitivity rules on Windows compared to Linux/macOS.
- Understand the difference between an absent variable, an empty value, and a nonempty value, including PowerShell version caveats.
- Explain the relationship between the current process, child processes, User/Machine environment, and PowerShell profiles.
- Prepend/append `PATH` using the platform-appropriate separator, with checks to preserve existing entries.
- Practice safely, restore the environment after experiments, and avoid leaking secrets in output/debug logs.

## 1. What Is Env:?

PowerShell uses **providers** to offer a consistent tree/namespace management interface. The FileSystem provider represents files and directories; the Environment provider represents **the set of environment variables**.

~~~text
PowerShell
  |
  +-- FileSystem provider --> C:\, D:\ or /home/...
  |
  +-- Environment provider --> Env:
  |                              |
  |                              +-- Path
  |                              +-- TEMP
  |                              +-- APP_MODE
  |
  +-- Variable provider ----> Variable:
  +-- Alias provider -------> Alias:
  +-- Function provider ----> Function:
~~~

Under `Env:`, an "item" represents an environment variable with a **Name** and **Value**. PowerShell reuses the same cmdlets such as `Get-Item` or `Set-Item` across providers, while **the meaning of the data is still determined by each provider**.

Read-only example:

~~~powershell
Get-PSDrive -Name Env
Get-PSProvider -PSProvider Environment
~~~

`Env:` typically appears in a PowerShell session as a PSDrive named `Env` supplied by the Environment provider. It is **not a directory on disk, a network share, or a registry hive**.

### 1.1. Provider, PSDrive, and Item Differ

| Concept | In This Lesson | Do Not Mistake For |
| --- | --- | --- |
| Provider | `Environment` | A background subshell |
| PSDrive | `Env:` | Drive `C:` or a real directory |
| Item | `Env:APP_MODE` | A file named `APP_MODE` |
| Value | `'test'` | Content automatically saved to the User registry |
| Variable expression | `$env:APP_MODE` | Regular PowerShell variable `$APP_MODE` |

When you type `Get-ChildItem Env:`, PowerShell lists **the process's environment variables**, rather than scanning `.env` files on the filesystem.

### 1.2. Why Does the Syntax Look Like a Path?

Providers implement a unified interface so cmdlets can operate on "items," "child items," "paths," and "drives." `Env:Path` is a **provider path** inside the `Env` PSDrive, unlike `C:\Tools` which is a filesystem path, even though both use `Get-Item`.

~~~powershell
# Two providers, same cmdlet name, different data types.
Get-Item -LiteralPath 'Env:Path'
Get-Item -LiteralPath $PSHOME
~~~

The second command reads directory metadata for `$PSHOME` on the filesystem without accessing an environment variable.

## 2. `$env:NAME` Is Shorthand Syntax for the Environment Provider

PowerShell supports syntax of the form:

~~~powershell
$env:APP_MODE
~~~

This expression returns the **value** of the `APP_MODE` environment variable in the current process—usually a string, or absent per runtime semantics.

~~~powershell
$env:APP_MODE = 'development'
"Current APP_MODE = $env:APP_MODE"
~~~

This assignment modifies the **Process environment** of the currently running PowerShell process itself. Previously opened processes do not automatically pick up the new value, and this assignment **does not** persist to Windows User/Machine environment settings.

### 2.1. The Dollar Prefix vs. the `Env:` Path

~~~powershell
# Get the string value directly:
$env:APP_MODE

# Get the item from the provider:
Get-Item -LiteralPath 'Env:APP_MODE'
~~~

`Get-Item` returns an object containing metadata about the variable; `$env:APP_MODE` accesses the value. When checking whether a variable exists, the provider item is often better than relying on string truthiness alone.

### 2.2. Using Inside Interpolated Strings

~~~powershell
$env:DEMO_ENV = 'ready'

# Double quotes: expands variable:
"Status: $env:DEMO_ENV"

# Single quotes: keeps literal text:
'Status: $env:DEMO_ENV'
~~~

When adjacent characters could confuse PowerShell about where the variable name ends, use braces to clarify the boundary:

~~~powershell
"Value=${env:DEMO_ENV}; next=ok"
~~~

Do not assume from `$env:NAME` that every shell uses this prefix: Bash commonly uses `$NAME` or `${NAME}`, and CMD commonly uses `%NAME%`.

## 3. `$NAME` Is Not the Same as `$env:NAME`

A regular **PowerShell variable** lives in the engine's variable namespace. It does not automatically become a process environment variable.

~~~powershell
$APP_MODE = 'shell-variable'
$env:APP_MODE = 'environment-variable'

"PS variable: $APP_MODE"
"Environment: $env:APP_MODE"
~~~

Both share the name `APP_MODE`, yet reside in two distinct places. Commands running in child processes generally receive only the appropriate **environment**, not the parent's regular PowerShell variables.

### 3.1. `Variable:` and `Env:` Are Two Different Providers

~~~powershell
Get-Item -LiteralPath 'Variable:APP_MODE'
Get-Item -LiteralPath 'Env:APP_MODE'
~~~

| Creation Method | Namespace | Inherited by Subsequent Child Processes? |
| --- | --- | --- |
| `$APP_MODE = 'a'` | PowerShell variable | No |
| `Set-Variable -Name APP_MODE -Value 'a'` | PowerShell variable | No |
| `$env:APP_MODE = 'a'` | Environment | Typically yes, for children spawned afterward |
| `Set-Item -LiteralPath Env:APP_MODE -Value 'a'` | Environment provider | Typically yes, for children spawned afterward |

A variable like `$global:APP_MODE` only specifies **PowerShell variable scope**, not the Windows `Machine` or `User` environment target. "Global" here means scoped across the PowerShell session/runspace, **not system-wide across Windows**.

### 3.2. Do Not Use `set` Out of CMD Habit

In PowerShell, `set` is normally an alias for `Set-Variable`:

~~~powershell
Get-Alias -Name set
~~~

Thus typing `set APP_MODE development` in PowerShell is **not equivalent** to CMD's `set "APP_MODE=development"`. The explicit way to set an environment variable in PowerShell is:

~~~powershell
$env:APP_MODE = 'development'
~~~

## 4. Reading an Environment Item with `Get-Item`

~~~powershell
# Read an item via its Env: path
Get-Item -LiteralPath 'Env:Path'

# Access Name/Value:
$item = Get-Item -LiteralPath 'Env:Path'
$item.Name
$item.Value
~~~

`Get-Item` returns an item representing the variable, not a filesystem file. If the variable does not exist, `Get-Item` may emit a "cannot find path" error depending on `-ErrorAction`.

### 4.1. Safe Reading When a Variable Might Not Exist

~~~powershell
$name = 'MYAPP_EXAMPLE_NOT_SET'

$item = Get-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue

if ($null -eq $item) {
    'Not found in the current process environment'
}
else {
    'The variable exists in this process'
}
~~~

Avoid printing `$item.Value` to logs when the value might hold tokens or sensitive data. This example checks existence only.

### 4.2. Using `Test-Path` Before Reading

~~~powershell
if (Test-Path -LiteralPath 'Env:Path') {
    'The current process has a Path environment variable'
}
~~~

`Test-Path` checks whether the item exists in the provider. It does not assert that pathnames stored inside `Path` are valid or that executables in `PATH` can run.

### 4.3. A Read Error Does Not Mean the Variable Is Empty

An unset variable and a variable holding an empty string **can differ**, depending on PowerShell version and provider. Do not conflate the two states merely because both print a blank line; a later section explains checking existence and null/empty semantics.

## 5. Listing `Env:` with `Get-ChildItem`

~~~powershell
# Display environment items of the current process.
Get-ChildItem Env:
~~~

The output consists of environment item objects (with `Name` and `Value`), easy to filter, sort, and pipe.

~~~powershell
# List variable names without printing values.
Get-ChildItem Env: |
    Sort-Object Name |
    Select-Object -ExpandProperty Name
~~~

Or search only for application-related names:

~~~powershell
Get-ChildItem Env: |
    Where-Object { $_.Name -like 'MYAPP_*' } |
    Select-Object Name
~~~

### 5.1. Be Careful Running `Get-ChildItem Env:` in CI

The environment may contain access tokens, connection strings, credentials, or private paths. Unfiltered `Get-ChildItem Env:` can **expose both names and values** to terminals and logs.

For diagnostics, output only allowlisted fields such as variable names or an "exists: true/false" flag. Avoid dumping the entire environment into CI artifacts, issue trackers, or public chats.

### 5.2. Can You Use `gci`, `dir`, or `ls`?

Aliases like `gci` typically point to `Get-ChildItem`; formatting and availability of aliases such as `dir` or `ls` in PowerShell can depend on version/profile and can shadow native commands of the same name.

In documentation and maintainable scripts, prefer the full name `Get-ChildItem Env:` to avoid confusion with Bash `ls` or CMD `dir`.

## 6. Provider Operations and Value Syntax

| Need | PowerShell Syntax | Result Type |
| --- | --- | --- |
| Read value | `$env:MYAPP_MODE` | Environment value in process |
| Read item | `Get-Item -LiteralPath 'Env:MYAPP_MODE'` | Item object |
| Check existence | `Test-Path -LiteralPath 'Env:MYAPP_MODE'` | Boolean |
| List | `Get-ChildItem Env:` | Multiple items |
| Assign Process | `$env:MYAPP_MODE = 'dev'` | Modifies current process |
| Set item | `Set-Item -LiteralPath 'Env:MYAPP_MODE' -Value 'dev'` | Modifies current process |
| Create item | `New-Item -Path 'Env:MYAPP_MODE' -Value 'dev'` | Creates Process variable |
| Remove item | `Remove-Item -LiteralPath 'Env:MYAPP_MODE'` | Removes Process variable |

This table describes the **PowerShell provider**, not operations on Windows User/Machine registry entries. If persistence across Windows sessions is the goal, use a dedicated configuration API/mechanism with appropriate permissions.

### 6.1. No Need to `cd Env:` to Use These Commands

~~~powershell
Get-ChildItem Env:
Get-Item Env:Path
~~~

Even though the provider supports familiar PSDrive navigation, you do not have to change your current location to `Env:` to read variables. Especially in scripts, use **explicit provider paths** because relative paths depend on PowerShell's current location.
## 7. Creating or Updating Variables with `$env:` and `Set-Item`

Two common ways to set an environment variable in the current process:

~~~powershell
$env:MYAPP_FEATURE = 'enabled'

Set-Item -LiteralPath 'Env:MYAPP_FEATURE' -Value 'disabled'

$env:MYAPP_FEATURE
~~~

Both act on the **environment of the current PowerShell process**. Previously opened processes do not see the change; child processes spawned afterward generally inherit the updated environment unless a launcher supplies a custom environment.

### 7.1. `Set-Item` Uses a Provider Path

~~~powershell
$env:MYAPP_REGION = 'initial'
Set-Item -LiteralPath 'Env:MYAPP_REGION' -Value 'apac'
~~~

`Env:MYAPP_REGION` is an Environment provider path, not a file or the `$MYAPP_REGION` variable. `-LiteralPath` prevents wildcard interpretation in variable names.

By contrast:

~~~powershell
Set-Variable -Name MYAPP_REGION -Value 'eu'
~~~

modifies only the **PowerShell variable**, leaving `$env:MYAPP_REGION` untouched.

### 7.2. `New-Item` When Explicitly Creating a New Item

~~~powershell
# Create a Process variable for demonstration.
New-Item -Path 'Env:MYAPP_SAMPLE' -Value 'first-value'
Get-Item -LiteralPath 'Env:MYAPP_SAMPLE'
~~~

If the item already exists, `New-Item` may error depending on provider/`-Force`. When updating a known variable, `Set-Item` or `$env:NAME = ...` is usually clearer.

### 7.3. `ErrorAction Stop` for Explicit Error Handling

~~~powershell
try {
    Set-Item -LiteralPath 'Env:MYAPP_SAMPLE' -Value 'updated' -ErrorAction Stop
    $result = Get-Item -LiteralPath 'Env:MYAPP_SAMPLE' -ErrorAction Stop
    "Updated to $($result.Value)"
}
catch {
    Write-Error "Cannot update variable: $($_.Exception.Message)"
}
~~~

In this example, `Write-Error` only emits a non-terminating error. For CI scripts needing a nonzero exit code, the entry point must establish a clear `throw`/`exit` contract rather than printing an error and letting the pipeline succeed.

## 8. Deleting an Environment Variable at Process Scope

~~~powershell
Remove-Item -LiteralPath 'Env:MYAPP_SAMPLE' -ErrorAction SilentlyContinue
Test-Path -LiteralPath 'Env:MYAPP_SAMPLE'
~~~

`Remove-Item Env:...` does not delete files on disk and **does not automatically delete variables stored in the Windows User/Machine registry**.

### 8.1. Assigning `$null` Removes the Variable from the Session

~~~powershell
$env:MYAPP_SAMPLE = 'temporary'

$env:MYAPP_SAMPLE = $null
~~~

This affects only **Process** scope. If the Windows User environment defines the same name, a newly launched process inheriting from that environment source can still receive the saved User value.

### 8.2. Deletion vs. Empty String

~~~powershell
# Remove the item:
$env:MYAPP_SAMPLE = $null

# Set an empty value:
$env:MYAPP_SAMPLE = ''
~~~

Assigning an **empty string** depends on the PowerShell version. PowerShell 7.5 and later support keeping a variable present with an empty value in scenarios where earlier versions could remove the variable on empty-string assignment. Do not assume `''` and `$null` behave identically across every version.

### 8.3. Only Delete Items You Control

~~~powershell
$name = 'MYAPP_SAMPLE'
$path = 'Env:' + $name

if (Test-Path -LiteralPath $path) {
    Remove-Item -LiteralPath $path -ErrorAction Stop
    'Removed in current process'
}
else {
    'Not present in current process'
}
~~~

Never run deletion examples on `Path`, `SystemRoot`, or `TEMP` in an active working terminal; subsequent commands may lose the ability to find executables or temp directories.

## 9. Missing, Empty, and Nonempty Are Three Distinct States

| State | Meaning | How to Check |
| --- | --- | --- |
| **Absent** | Not declared | `Test-Path Env:NAME` returns false |
| **Present, empty** | Exists with empty value | `Test-Path` true, `Value` is `''` |
| **Present, nonempty** | Has a nonempty value | `Test-Path` true, `Value` differs from `''` |

In PowerShell versions supporting empty-valued variables:

~~~powershell
$name = 'MYAPP_OPTION'
$path = 'Env:' + $name

if (-not (Test-Path -LiteralPath $path)) {
    'Absent'
}
else {
    $item = Get-Item -LiteralPath $path -ErrorAction Stop
    if ($item.Value -eq '') {
        'Present and empty'
    }
    else {
        'Present and nonempty'
    }
}
~~~

### 9.1. Truthiness Is Not an Existence Check

~~~powershell
if ($env:MYAPP_OPTION) {
    'Truthy value'
}
else {
    'Could be absent or empty'
}
~~~

This is not an existence check. Nonempty strings such as `'false'` also do not automatically convert to Boolean `$false` when treated merely as configuration values.

### 9.2. `IsNullOrEmpty` Has Its Own Purpose

~~~powershell
$value = $env:MYAPP_OPTION
[string]::IsNullOrEmpty($value)
~~~

This method returns true for both null and empty strings. Use it when the application intentionally treats both states identically; if the contract distinguishes them, check `Test-Path`/`Get-Item` and PowerShell version.

## 10. Special Variable Names and `LiteralPath`

Not every environment variable name consists only of letters and underscores. On Windows, a familiar name contains parentheses:

~~~text
ProgramFiles(x86)
~~~

Use brace-delimited variable syntax or an API taking a string name:

~~~powershell
# PowerShell syntax for names with special characters:
${env:ProgramFiles(x86)}

[Environment]::GetEnvironmentVariable('ProgramFiles(x86)', 'Process')

Get-Item -LiteralPath 'Env:ProgramFiles(x86)' -ErrorAction SilentlyContinue
~~~

Names containing dots can also be used through the provider:

~~~powershell
Set-Item -LiteralPath 'Env:MYAPP.CONFIG' -Value 'demo'
Get-Item -LiteralPath 'Env:MYAPP.CONFIG'
${env:MYAPP.CONFIG}
~~~

Braces clearly delimit the variable name without altering the item name being read. Avoid inventing unusual names unnecessarily, as they can reduce cross-OS/shell compatibility.

### 10.1. Validate Names Taken from Input

~~~powershell
$name = 'MYAPP_CONFIG'

# Example validation rule, not an OS-wide limit on all environment names.
if ($name -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') {
    throw 'Unsupported variable name'
}

$path = 'Env:' + $name
Get-Item -LiteralPath $path -ErrorAction SilentlyContinue
~~~

### 10.2. Never Use `Invoke-Expression`

~~~powershell
# DO NOT use with names from untrusted input:
# Invoke-Expression ('$env:' + $name)
~~~

Pass the name as a string to `-LiteralPath` or `[Environment]::GetEnvironmentVariable`; never turn input data into code.

## 11. Case Sensitivity on Windows vs. Unix-Like Systems

On **Windows**, environment variable names are generally **case-insensitive**:

~~~powershell
$env:MYAPP_MODE = 'windows'
$env:myapp_mode
$env:MyApp_Mode
~~~

On **Linux/macOS**, environment variable names are typically **case-sensitive**:

~~~powershell
# Illustrative only when running PowerShell on Linux/macOS:
$env:MYAPP_MODE = 'uppercase'
$env:myapp_mode = 'lowercase'

"Upper = $env:MYAPP_MODE"
"Lower = $env:myapp_mode"
~~~

### 11.1. A Convention to Prevent Cross-Platform Bugs

Choose uppercase names consistently. Do not use `MYAPP_MODE` and `myapp_mode` as two distinct business variables if your script must run on both Windows and Unix-like OSes.

### 11.2. Same OS, Two Shells Still Have Different Syntax

PowerShell on Linux uses `$env:NAME`; Bash on Linux uses `$NAME` or `${NAME}`. Both access the OS environment mechanism, yet **their language syntax is not the same**.

## 12. Process Environment Is Not User/Machine Persistence

`Env:` exposes the environment of the **current PowerShell process**, not an automatic management interface for Windows User/Machine registry values.

On Windows, .NET supports reading:

~~~powershell
[Environment]::GetEnvironmentVariable('MYAPP_MODE', 'Process')
[Environment]::GetEnvironmentVariable('MYAPP_MODE', 'User')
[Environment]::GetEnvironmentVariable('MYAPP_MODE', 'Machine')
~~~

All three targets can hold **different values** for the same variable name.

### 12.1. Why Doesn't `Env:` Auto-Update When a User Variable Changes?

An already running process keeps its own environment. Writing new User/Machine configuration does not overwrite the environment of an already open PowerShell process.

~~~powershell
# Check existence only, without leaking values.
$current = [Environment]::GetEnvironmentVariable('MYAPP_MODE', 'Process')
$saved   = [Environment]::GetEnvironmentVariable('MYAPP_MODE', 'User')

"Process exists: $($null -ne $current)"
"User exists: $($null -ne $saved)"
~~~

### 12.2. Writing User/Machine Is Different from the `Env:` Provider

~~~powershell
# ILLUSTRATION ONLY - writes User configuration on Windows:
# [Environment]::SetEnvironmentVariable(
#     'MYAPP_MODE', 'production', 'User'
# )
~~~

Do not run `User`/`Machine` write calls merely to practice the Env provider. They have persistent effects on future processes and writing `Machine` typically requires administrator privileges.

On Linux/macOS, do not assume the .NET API's `User` and `Machine` targets imply **Windows registry persistence**. Long-term environment configuration depends on shell startup files, login/session managers, and service configuration.
## 13. `PATH` Is a Special Environment Variable

`PATH` (often displayed as `Path` on Windows) is the directory list shells and the OS search for executables. These two commands read PowerShell's **Process PATH**:

~~~powershell
$env:PATH
Get-Item -LiteralPath 'Env:PATH'
~~~

They do not directly read Windows User `PATH` or Machine `PATH` separately.

### 13.1. Separators by OS

| OS | PATH Separator | Example |
| --- | --- | --- |
| Windows | `;` | `C:\Windows\System32;C:\Tools\Bin` |
| Linux/macOS | `:` | `/usr/bin:/opt/myapp/bin` |

Do not hardcode `;` in cross-platform PowerShell:

~~~powershell
$separator = [IO.Path]::PathSeparator
$parts = $env:PATH -split [regex]::Escape([string]$separator)
~~~

On Unix-like systems, `PATH` differs from `Path` due to case sensitivity; use `$env:PATH` in portable code.

### 13.2. `PATH` Order Affects Command Lookup

~~~powershell
Get-Command git -ErrorAction SilentlyContinue
Get-Command git -All -CommandType Application -ErrorAction SilentlyContinue
~~~

PowerShell also enforces alias/function/cmdlet precedence. Having a directory in `PATH` **does not prove** the intended executable is what runs.

## 14. Modify Process `PATH` Only and Restore Afterward

~~~powershell
$directory = Join-Path $HOME 'myapp-bin'

if (-not (Test-Path -LiteralPath $directory -PathType Container)) {
    throw "Directory does not exist: $directory"
}

$separator = [IO.Path]::PathSeparator
$originalPath = $env:PATH

try {
    $entries = @()
    if (-not [string]::IsNullOrEmpty($originalPath)) {
        $entries = @(([string]$originalPath) -split [regex]::Escape([string]$separator))
    }
    if ($entries -notcontains $directory) {
        $env:PATH = if ([string]::IsNullOrEmpty($originalPath)) {
            $directory
        }
        else {
            "$directory$separator$originalPath"
        }
    }

    'PATH was changed for this process only'
}
finally {
    $env:PATH = $originalPath
}
~~~

This is an **illustrative pattern for a verified directory**, not a production PATH editor: it does not normalize symlinks/`..` or verify ownership. The example handles an originally empty `PATH` to avoid creating an empty entry when joining, and does not write to the User/Machine registry.

### 14.1. Why Are Empty Entries and Untrusted Directories Dangerous?

In many Unix-like lookup mechanisms, an empty `PATH` entry can cause the shell to search for executables in the **working directory**. Windows also has non-PATH executable lookup rules depending on the API. Never prepend a directory writable by untrusted users to the `PATH` of a privileged application.

### 14.2. Never Write the Combined Process `PATH` into User `PATH`

~~~powershell
# NOT RECOMMENDED:
# [Environment]::SetEnvironmentVariable('Path', $env:PATH, 'User')
~~~

Process `PATH` may already merge Machine `PATH`, User `PATH`, and launcher edits. Writing it back into User `PATH` causes duplicates and alters executable lookup order.

## 15. `Env:` Differs from PowerShell Profiles

PowerShell supports **profile scripts** that run when a shell session starts depending on host/options. A profile can set `$env:NAME`, but that still only modifies the **Process environment**, not the Windows User registry.

~~~powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
~~~

Example line in a profile (without writing a real file):

~~~powershell
$env:MYAPP_THEME = 'dark'
~~~

### 15.1. `-NoProfile` Does Not Clear Inherited Environment

A child `pwsh -NoProfile` skips normal PowerShell profile scripts, yet **still inherits the environment** of its parent. If the parent set `MYAPP_THEME` before spawning the child, the child can see it even without loading profiles.

### 15.2. `$PROFILE` Differs from `$env:PROFILE`

`$PROFILE` is a PowerShell automatic variable containing the profile pathname. `$env:PROFILE` is an environment variable named `PROFILE`, if one exists. Similarly, `$HOME` and `$env:HOME` do not always come from the same source on Windows.
## 16. Environment Inheritance When Spawning Child Processes

~~~text
PowerShell parent: MYAPP_STAGE=before
     |
     +-- Child A spawned -> typically receives before
     |
     +-- Parent sets MYAPP_STAGE=after
     |
     +-- Child B spawned -> typically receives after
~~~

Parent and child maintain **independent environments**. Child A changing a variable in its own environment does not update the PowerShell parent. Launchers can supply custom environments, so there is no guarantee every child receives an identical copy of the parent.

### 16.1. Functions Differ from External Executables

A PowerShell function running in the same process can set `$env:NAME`, and subsequent code in that process sees the change. An external executable usually runs in a child process; environment assignments inside it **do not propagate back** to the PowerShell caller.

For the same reason, dot-sourcing a script into the current shell differs from launching a new PowerShell process to run a script regarding what environment changes remain afterward.

## 17. PowerShell, CMD, and Bash Use Different Syntax

| Shell | Reading Environment | Assigning in Current Process |
| --- | --- | --- |
| PowerShell | `$env:MYAPP_STAGE` | `$env:MYAPP_STAGE = 'test'` |
| CMD | `%MYAPP_STAGE%` | `set "MYAPP_STAGE=test"` |
| Bash | `$MYAPP_STAGE` or `${MYAPP_STAGE}` | `export MYAPP_STAGE=test` |

### 17.1. PowerShell Launching CMD on Windows

~~~powershell
$env:MYAPP_STAGE = 'from-powershell'

# Child CMD receives the environment from parent, unless launcher overrides.
& $env:ComSpec /d /c 'set MYAPP_STAGE'
~~~

`$env:ComSpec` typically points to the CMD executable on Windows. In untrusted or customized environments, verify the executable before calling it. `/d` tells CMD to ignore AutoRun when supported.

CMD seeing the variable does not mean PowerShell wrote the User registry; it is **Process environment inheritance**.

### 17.2. WSL/Git Bash Have Their Own Rules

Bash inside WSL uses a Linux environment and an interoperability layer rather than native PowerShell's User/Machine registry. Git Bash/MSYS also performs its own `PATH` translation. When porting scripts, verify the actual OS, shell, variable passing mechanism, and separator.

## 18. Environment Values Are Strings, Not Typed Objects

~~~powershell
$env:MYAPP_RETRIES = '3'
$env:MYAPP_ENABLED = 'false'
~~~

A nonempty string `'false'` is still truthy in PowerShell:

~~~powershell
if ($env:MYAPP_ENABLED) {
    'This text is nonempty, not necessarily boolean true'
}
~~~

Parse and validate according to contract:

~~~powershell
[int]$retries = 0
if (-not [int]::TryParse($env:MYAPP_RETRIES, [ref]$retries)) {
    throw 'MYAPP_RETRIES must be an integer'
}

[bool]$enabled = $false
if (-not [bool]::TryParse($env:MYAPP_ENABLED, [ref]$enabled)) {
    throw 'MYAPP_ENABLED must be true or false'
}

"Retries=$retries Enabled=$enabled"
~~~

### 18.1. PowerShell Arrays Do Not Automatically Pass with Type Intact to Children

If you need a list of directories or modes, define an explicit **string format** such as a separator-delimited `PATH` list or schema-validated JSON, and parse/validate it. Children receive the environment in OS representation, not as a live PowerShell array object.

### 18.2. Unset Differs from Empty and Default

An application might specify that absent `MYAPP_RETRIES` defaults to 3, empty string is an error, and `'0'` disables retries. `if ($env:MYAPP_RETRIES)` collapses several cases together. Check existence via the provider before parsing.
## 19. Safe Lab: Reading, Creating, Updating, and Restoring `Env:`

This lab modifies **only one Process variable** with a custom name, touching neither the User/Machine registry nor files or directories. If the variable already exists in your session, the code saves its original state to restore in `finally`.

~~~powershell
$name = 'MYAPP_ENV_PROVIDER_LAB'
$path = 'Env:' + $name

$originalExists = Test-Path -LiteralPath $path
$originalValue = if ($originalExists) {
    (Get-Item -LiteralPath $path).Value
}
else {
    $null
}

try {
    # Create/modify value in the current PowerShell process only.
    if (Test-Path -LiteralPath $path) {
        Set-Item -LiteralPath $path -Value 'created-for-lab' -ErrorAction Stop
    }
    else {
        New-Item -Path $path -Value 'created-for-lab' -ErrorAction Stop | Out-Null
    }

    "Exists: $(Test-Path -LiteralPath $path)"

    $item = Get-Item -LiteralPath $path -ErrorAction Stop
    "Item name: $($item.Name)"
    "Item value: $($item.Value)"

    Set-Item -LiteralPath $path -Value 'updated-for-lab' -ErrorAction Stop
    "Updated: $env:MYAPP_ENV_PROVIDER_LAB"

    Remove-Item -LiteralPath $path -ErrorAction Stop
    "Exists after remove: $(Test-Path -LiteralPath $path)"
}
finally {
    # Restore Process environment to its state upon entering the lab.
    if ($originalExists) {
        Set-Item -LiteralPath $path -Value $originalValue -ErrorAction Stop
    }
    else {
        Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue
    }
}
~~~

**Expected:** after `Set-Item`, the item exists with the set value. After `Remove-Item`, `Test-Path` returns false. At the end of the lab, the variable is restored to its initial state in the current process.

### 19.1. Why `try/finally`?

An error while reading or writing a variable can exit `try` early. While the process stays alive and PowerShell performs normal unwinding, `finally` gets a chance to restore state. However, `finally` **is not guaranteed to run** if the process is forcibly terminated or the OS crashes.

### 19.2. If the Variable Originally Held an Empty String

On runtimes supporting empty-valued variables, `$originalExists` distinguishes an existing item with `Value = ''` from an absent item. On older runtimes, empty-string operations can have different semantics; test on the target version if preserving empty state matters.

### 19.3. Never Use System Variable Names for Experiments

Never experiment on `PATH`, `SystemRoot`, `ComSpec`, `TEMP`, or variables other tools depend on. A custom variable with a distinct prefix reduces the risk of breaking other terminal commands.

## 20. Lab: Child PowerShell Sees an Environment Snapshot

If the environment supports local `Start-Job`, you can start a PowerShell background job (usually a separate process) to observe the value inherited from the parent.

~~~powershell
$name = 'MYAPP_ENV_CHILD_LAB'
$path = 'Env:' + $name

$wasPresent = Test-Path -LiteralPath $path
$oldValue = if ($wasPresent) {
    (Get-Item -LiteralPath $path).Value
}
else {
    $null
}

$job = $null

try {
    $env:MYAPP_ENV_CHILD_LAB = 'value-before-job'

    $job = Start-Job -ErrorAction Stop -ScriptBlock {
        # Read-only environment access inside the job.
        [pscustomobject]@{
            ProcessId = $PID
            Value     = $env:MYAPP_ENV_CHILD_LAB
        }
    }

    # Modify parent after the job has started.
    $env:MYAPP_ENV_CHILD_LAB = 'value-after-job'

    Wait-Job -Job $job | Out-Null
    $result = Receive-Job -Job $job -ErrorAction Stop

    "Parent now: $env:MYAPP_ENV_CHILD_LAB"
    "Child reported: $($result.Value)"
}
finally {
    if ($null -ne $job) {
        if ($job.State -eq 'Running') {
            Stop-Job -Job $job -ErrorAction SilentlyContinue
        }
        Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
    }

    if ($wasPresent) {
        Set-Item -LiteralPath $path -Value $oldValue
    }
    else {
        Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue
    }
}
~~~

**Expected in a typical local process job:** the parent sees `value-after-job`, while the child sees `value-before-job` if the job initialized its environment before the parent modified it. However, **process launch timing and job execution can vary**, and other job types have distinct context-serialization mechanisms. The key lesson is distinguishing environment snapshots and lifecycles rather than relying on incidental timing as a synchronization API.

### 20.1. `Start-Job` Differs from an In-Process Function

A function called directly in PowerShell does not spawn a new process and can modify the parent's `$env:NAME`. `Start-Job` normally runs out-of-process; remote, custom, and thread jobs each have their own semantics. Never pick a job type without checking its isolation and sharing model.

### 20.2. Do Not Use Sleep as Production Synchronization

A child running `Start-Sleep -Seconds 1` does not prove readiness to receive data; startup latency depends on machine load. When you need certainty that a worker has initialized, use a proper **readiness** protocol or IPC instead of increasing sleep seconds and hoping for stability.

## 21. Security: The Environment Can Contain Secrets

A process environment often holds tokens, connection strings, or keys injected by CI or the host. Because `Get-ChildItem Env:` can list **every value**, pasting its output into tickets, commit logs, or messages can leak secrets.

Avoid:

~~~powershell
# DO NOT run in CI with secrets if logs are public:
# Get-ChildItem Env: | Out-File './all-environment.txt'
# Get-ChildItem Env: | ConvertTo-Json
~~~

Instead:

~~~powershell
$names = @('MYAPP_REGION', 'MYAPP_MODE')

foreach ($name in $names) {
    [pscustomobject]@{
        Name   = $name
        Exists = Test-Path -LiteralPath ('Env:' + $name)
    }
}
~~~

Print only allowlisted names and presence flags. Even variable names can reveal internal architecture, so avoid exporting unnecessary lists.

### 21.1. Child Processes Can Inherit Secret Environment Variables

If a parent holds `$env:API_TOKEN`, a child spawned with an inherited environment receives that token. Launch only trusted executables and apply **least privilege and environment scrubbing/scoping** when appropriate.

### 21.2. Environment Variables Are Not a Long-Term Secret Vault

On Windows, storing secrets directly in User/Machine environment registry entries widens their lifetime and exposure. On Unix-like systems, exporting secrets can expose them to unintended child processes. Prefer secret stores, credential providers, CI secret injection, and organization-approved mechanisms.

### 21.3. Variable Names from Untrusted Sources

Never concatenate names into `Invoke-Expression`. Validate names and pass strings to `-LiteralPath` or string-based APIs. Avoid accepting untrusted environment variables that override `PATH`, `PSModulePath`, or variables affecting command and module loading.
## 22. Common Environment Variables in PowerShell

| Variable | Typical Role | Notes |
| --- | --- | --- |
| `PATH` / `Path` | Locate executables | Separator/case depends on OS |
| `TEMP`, `TMP` | Temporary file location in many environments | Name not guaranteed identical across OSes |
| `USERPROFILE` | Common Windows home directory | Not automatically synonymous with `$HOME` |
| `HOME` | Home directory in many Unix-like environments | May be absent on Windows |
| `ComSpec` | Common Windows CMD executable | Not present on normal Linux/macOS |
| `PSModulePath` | Directories PowerShell searches for modules | Affects module discovery/loading |
| `CI` | Flag set by some CI runners | Not automatically created by every PowerShell |
| `APP_*` | Application conventions | Meaning defined by the application |

Never alter system variables merely to experiment with the Env provider; modifying these variables can break subsequent tools.

### 22.1. `$PWD` and `$env:PWD` Are Not the Same

~~~powershell
$PWD
Get-Location

# Only reads an environment variable named PWD if present.
$env:PWD
~~~

`$PWD` is a PowerShell automatic variable tracking the current location. `$env:PWD` is an environment variable named `PWD` that may not exist. Assigning `$env:PWD` **does not change PowerShell's working directory**.

### 22.2. `PSModulePath` and Trust

~~~powershell
# Observe only in non-sensitive environments.
$env:PSModulePath

# PowerShell discovers available modules.
Get-Module -ListAvailable
~~~

`PSModulePath` governs module discovery. A directory writable by another user, if prepended, can cause PowerShell to discover and load untrusted modules. Verify paths, ownership, permissions, and module sources before editing it.

### 22.3. Variables Ending in `HOME` Do Not Auto-Expose Executables

`$env:MYAPP_HOME` may hold a directory path, yet PowerShell does not automatically add that directory to `PATH` simply because the variable ends in `HOME`. Applications must explicitly define how such variables are used.

## 23. `Env:` Differs from `FileSystem`, `Variable:`, and `Registry`

~~~powershell
Get-Item -LiteralPath 'Env:PATH'
Get-Item -LiteralPath 'Variable:PATH' -ErrorAction SilentlyContinue
Get-Item -LiteralPath $PSHOME
~~~

These three commands can read three completely different sources:

- `Env:PATH`: process environment variable.
- `Variable:PATH`: PowerShell variable named `PATH`, **if it exists**.
- `$PSHOME`: PowerShell installation directory on the filesystem.

On Windows, the Registry provider exposes paths like `HKCU:\Environment` representing account-level registry values, which is not the Environment provider. **`Set-Item Env:NAME` does not write to `HKCU`.**

### 23.1. The `Env:` Provider Does Not Auto-Load `.env` Files

A project may contain a `.env` file:

~~~text
MYAPP_MODE=development
MYAPP_DATA=./data
~~~

However, `Get-Item Env:MYAPP_MODE` reads only the **process environment** and does not parse `.env` files on disk. A framework, tool, or script must explicitly read that file under its own contract.

Never source or pass an untrusted `.env` file to `Invoke-Expression` as PowerShell code; unvalidated data must never become executable commands.

### 23.2. Relative Paths Without a Provider Qualifier

~~~powershell
# May treat PATH as a file in the current filesystem location.
Get-Item PATH -ErrorAction SilentlyContinue

# Explicitly targets the Environment provider.
Get-Item -LiteralPath 'Env:PATH'
~~~

In scripts, specify `Env:` explicitly so results do not depend on PowerShell's current location.
## 24. Diagnosing Unexpected `Env:` Behavior

When reading or writing a variable fails to behave as expected, check in order:

1. **Shell**: PowerShell, CMD, or Bash?
2. **Version/platform**: `$PSVersionTable.PSVersion`, Windows or Unix-like?
3. **Namespace**: `$env:NAME` or `$NAME`/`Variable:NAME`?
4. **Process**: parent shell, child, job, or remote session?
5. **Variable name**: brackets/dots, case mismatch on Unix-like?
6. **Existence**: `Test-Path -LiteralPath 'Env:NAME'`?
7. **Value**: empty, missing, or invalid schema?
8. **Write command**: did `Set-Item` raise a non-terminating error?
9. **Scope**: Process only, or Windows User/Machine persistence required?
10. **PATH**: separator, directory order, real executable?
11. **Timing**: did parent spawn child before or after the edit?
12. **Security**: could secrets be printed to logs?

### 24.1. Read-Only Diagnostics Without Printing Values

~~~powershell
$names = @('MYAPP_MODE', 'MYAPP_CONFIG', 'PSModulePath')

$report = foreach ($name in $names) {
    [pscustomobject]@{
        Name     = $name
        IsSet    = Test-Path -LiteralPath ('Env:' + $name)
        ShellPid = $PID
    }
}

$report
~~~

This script prints no tokens, passwords, or full environment dumps—only selected names and presence flags.

### 24.2. The Root Cause May Not Be in the Environment Provider

`Get-Item Env:MISSING` errors because the variable does not exist. Yet `Get-Command mytool` failing to find an executable can also stem from missing installation, permissions, `PATH` order, alias/function shadowing, or a different launcher.

Determine the root cause before modifying User/Machine registry entries. Never delete `PATH`, `PSModulePath`, `SystemRoot`, or `ComSpec` in an active session just to test.

## 25. Case Study: Terminal A Sees the Tool, Terminal B Does Not

Suppose on Windows, a user runs in PowerShell A:

~~~powershell
# Conceptual example: the directory must be verified before use.
$env:PATH = "C:\Tools\MyApp\bin;$env:PATH"
~~~

`myapp.exe` resolves in A, but a previously opened PowerShell B cannot find it.

**Analysis:**

1. A modified only its **Process PATH**.
2. B is an independent running process and does not receive A's environment changes.
3. Children spawned afterward from A can inherit the updated `PATH`.
4. For future sessions to see the tool, configure the launcher, User scope, or appropriate installer setup.
5. Even after updating User `PATH`, existing terminal hosts or IDEs may still pass their older cached environment.
6. If the executable is not properly installed, editing `PATH` will not fix the underlying cause.

### 25.1. Safe Diagnostics

~~~powershell
"PowerShell PID=$PID"
"PowerShell version=$($PSVersionTable.PSVersion)"

Get-Command myapp -CommandType Application -ErrorAction SilentlyContinue

"Process PATH exists: $(Test-Path -LiteralPath 'Env:PATH')"
~~~

Only log actual `PATH` values into controlled logs. In services or CI, inspect the environment **inside the exact process and account running the job**, not merely in a personal terminal.

### 25.2. When Should You Persist Variables?

Persist User/Machine variables only when cross-session persistence is genuinely needed and authorized. For CI, services, and project toolchains, explicit environment setup by the runner, installer, or service unit is far more reproducible than manually altering Windows `PATH` for every process.
## 26. Common Errors and Diagnostic Guide

| Symptom | Possible Cause | How to Check or Fix |
| --- | --- | --- |
| `$MYAPP_MODE` differs from `$env:MYAPP_MODE` | `Variable:` vs. `Env:` | Check the namespace explicitly |
| `Get-Item Env:NAME` reports not found | Absent from Process | `Test-Path` and inspect configuration source |
| `Get-ChildItem Env:` prints secrets | Lists both `Name` and `Value` | Select only `Name` or existence flag |
| `Set-Variable` does not update environment | Modifies PowerShell variable | Use `Set-Item Env:` or `$env:` |
| `set` in PowerShell differs from CMD | `set` is `Set-Variable` alias | Use `$env:NAME = 'value'` |
| Variable disappears when shell closes | Only modified Process | Choose persistence only if truly required |
| New User variable invisible in old terminal | Stale environment snapshot | Restart the appropriate parent/host |
| Child sets variable but parent unchanged | Process isolation | Use output/IPC instead of pushing env upward |
| `$env:Path` fails on Linux | Case-sensitive Unix-like env | Use standard uppercase `PATH` |
| `$env:HOME` missing on Windows | Not all OSes populate `HOME` env var | Use `$HOME` or appropriate API |
| `'false'` enters `if` branch | Nonempty string is truthy | Parse Boolean per schema |
| `ProgramFiles(x86)` hard to reference | Parentheses in name | Use braces or `-LiteralPath` |
| Empty value treated as absent | Null/empty differs by version | `Test-Path` + `Get-Item` |
| In `PATH` yet executable won't run | Not installed, permissions, alias shadowing | `Get-Command -All` and verify file |
| `PATH` grows/duplicates across profile reloads | Repeated concatenation | Preserve original value, deduplicate |
| Process `PATH` differs from User `PATH` | Multiple sources/launcher edits | Inspect each scope separately |
| CI script behaves differently from local terminal | Different identity/CI environment | Declare dependencies explicitly in CI |
| Module not found | Wrong `PSModulePath`/module source | Verify trust and module discovery |
| Secret exposed in error report | Overly broad environment dump | Filter logs; handle secret leaks per policy |
| `Set-Item` fails yet script continues | Non-terminating error | Use `-ErrorAction Stop` and readback verify |

### 26.1. Never Modify Essential Variables Just to Experiment

Deleting `Env:PATH`, `Env:PSModulePath`, or `Env:TEMP` can break subsequent commands in your terminal. Always create a distinctly prefixed test variable, save its initial state, and clean up inside `try/finally`.

### 26.2. Variable Existence Does Not Guarantee Valid Application State

`Get-Item Env:MYAPP_DATA` may return a string, yet the application still fails if the directory does not exist, permissions are insufficient, the schema is invalid, or the command is shadowed. Validate **both the environment and business preconditions**.

### 26.3. Environment Values Are Data, Not Code

Never splice variable values into `Invoke-Expression`. Parse, validate, and pass them via appropriate API parameters so untrusted data never becomes executable commands.
## 27. Practice Exercises with Answers

These questions use demo variables or hypothetical scenarios only. Do not alter the Windows registry, active `PATH`, or User/Machine configuration.

### Exercise A — What Is `Env:`?

**Question:** Is `Env:` a physical drive, a registry hive, or a PowerShell drive supplied by a provider?

**Answer:** A PSDrive of the **Environment provider**, representing the environment variables in the **current process**.

### Exercise B — Two Variables with the Same Name

~~~powershell
$MYAPP_REGION = 'eu'
$env:MYAPP_REGION = 'apac'
~~~

**Question:** What do `$MYAPP_REGION` and `$env:MYAPP_REGION` return?

**Answer:** `eu` and `apac`, respectively; they belong to two different namespaces.

### Exercise C — Value vs. Item

~~~powershell
$env:MYAPP_FLAG = 'on'
$one = $env:MYAPP_FLAG
$two = Get-Item -LiteralPath 'Env:MYAPP_FLAG'
~~~

**Question:** Do `$one` and `$two` have the same type and meaning?

**Answer:** No. `$one` is the string value; `$two` is an Environment provider item object holding name/value metadata.

### Exercise D — Checking Existence

**Task:** Check whether `MYAPP_FLAG` exists in the process without printing its value.

~~~powershell
Test-Path -LiteralPath 'Env:MYAPP_FLAG'
~~~

### Exercise E — Setting and Deleting a Process Variable

~~~powershell
$env:MYAPP_FLAG = 'temporary'
Remove-Item -LiteralPath 'Env:MYAPP_FLAG'
~~~

**Question:** Does removing it automatically delete a User/Machine value in the Windows registry?

**Answer:** No. Assigning `$env:` and calling `Remove-Item Env:` here operate solely on the **Process environment**.

### Exercise F — Empty Can Still Mean Present

On a PowerShell runtime supporting empty variables, `Env:MYAPP_FLAG` exists with `Value = ''`. `if ($env:MYAPP_FLAG)` evaluates to false. Can you conclude the variable does not exist?

**Answer:** No. Use `Test-Path`, `Get-Item`, and verify the PowerShell version.

### Exercise G — Names with Parentheses

**Task:** Read `ProgramFiles(x86)` without relying on short-name parsing rules.

~~~powershell
${env:ProgramFiles(x86)}
[Environment]::GetEnvironmentVariable('ProgramFiles(x86)', 'Process')
~~~

### Exercise H — CMD and PowerShell Differ

**Question:** Is `set MYAPP_FLAG on` in PowerShell equivalent to CMD's `set "MYAPP_FLAG=on"`?

**Answer:** No. In PowerShell `set` is typically an alias for `Set-Variable`. Use `$env:MYAPP_FLAG = 'on'` to update the process environment.
### Exercise I — Variables in Child Processes

PowerShell A sets `$env:MYAPP_FLAG = 'parent'` and launches child PowerShell B. B changes the variable to `'child'` and exits.

**Question:** Does A automatically see `'child'`?

**Answer:** No. A child typically receives an environment copy; child changes do not propagate back to the parent.

### Exercise J — `PATH` Separator

**Question:** Is `;` used to split `PATH` in PowerShell on Linux the same way as on Windows?

**Answer:** No. Use `[IO.Path]::PathSeparator`: typically `;` on Windows and `:` on Unix-like systems.

### Exercise K — Case Differences Between Windows and Linux

**Question:** Are `$env:MYAPP_FLAG` and `$env:myapp_flag` always the same variable?

**Answer:** No. Windows is generally case-insensitive, while Unix-like systems are generally case-sensitive.

### Exercise L — Booleans Stored as Strings

~~~powershell
$env:MYAPP_ENABLED = 'false'

if ($env:MYAPP_ENABLED) {
    'Enabled?'
}
~~~

**Question:** Why can the message still be emitted?

**Answer:** `'false'` is a nonempty string, not Boolean false. Use `[bool]::TryParse` or a schema-appropriate parser.

### Exercise M — PowerShell Profile vs. User Environment

A profile contains:

~~~powershell
$env:MYAPP_THEME = 'dark'
~~~

**Question:** Will a freshly launched standalone CMD window necessarily see `MYAPP_THEME`?

**Answer:** No. A profile only modifies the environment of PowerShell processes that execute it; it does not save to the Windows User registry.

### Exercise N — Module Not Found

`Import-Module MyModule` fails. Should you add a random directory to `$env:PSModulePath`?

**Answer:** No. Verify the module is installed, confirm its exact name/version/path, permissions, and trusted source. Only then design minimal scoped changes to module lookup if needed.

### Exercise O — Process vs. User

~~~powershell
$env:MYAPP_MODE = 'test'
[Environment]::GetEnvironmentVariable('MYAPP_MODE', 'User')
~~~

**Question:** Must the second command return `test`?

**Answer:** No. The `User` target reads a different configuration source from the Process environment.

### Exercise P — Names Supplied from Input

A script receives an environment variable name from an API. Why should you not write:

~~~powershell
# DO NOT use with untrusted input:
# Invoke-Expression ('$env:' + $requestedName)
~~~

**Answer:** It turns input into PowerShell code, creating arbitrary command execution risk. Validate the name and pass a string to `Get-Item -LiteralPath ('Env:' + $requestedName)` or a .NET API.

## 28. Verification Workflow Before Using `Env:` in Real Scripts

A practical workflow for production scripts:

1. **Define the contract**: which variables are required, optional, or have defaults?
2. **Identify provisioning source**: CLI/CI, parent process, PowerShell profile, or Windows User/Machine?
3. **Identify shell/version**: PowerShell 5.1 or PowerShell 7.x and OS.
4. **Verify trust boundary**: who can set the variable, and can it alter `PATH`/module loading?
5. **Check existence first**: `Test-Path -LiteralPath` when absent vs. empty must be distinguished.
6. **Parse values**: never substitute truthiness for Boolean, integer, or schema validation.
7. **Modify Process only when testing**: use dedicated demo names and save old values.
8. **Protect cleanup**: use `try/finally` to restore the Process environment where possible.
9. **Test child invocation**: verify the snapshot actually inherited rather than inferring from parent variables.
10. **Verify command/module discovery** if changing `PATH` or `PSModulePath`.
11. **Avoid logging sensitive values**: report names/Booleans or masked values per policy.
12. **Assess persistence separately**: if cross-session persistence is needed, configure the launcher/User/app properly with rollback.
13. **Test absent, empty, valid, and invalid inputs**.
14. **Document scope of impact** in README/script usage; avoid vague claims like "set system-wide variable."

### 28.1. Input Guard for a PowerShell Script

~~~powershell
# Read-only variable check; does not write to the environment.
$path = 'Env:MYAPP_OUTPUT_DIR'

if (-not (Test-Path -LiteralPath $path)) {
    throw 'MYAPP_OUTPUT_DIR must be configured'
}

$value = (Get-Item -LiteralPath $path -ErrorAction Stop).Value

if ([string]::IsNullOrWhiteSpace($value)) {
    throw 'MYAPP_OUTPUT_DIR must be nonempty'
}

if (-not (Test-Path -LiteralPath $value -PathType Container)) {
    throw 'MYAPP_OUTPUT_DIR does not point to an existing directory'
}

'The directory has passed preliminary validation'
~~~

**Limitation:** `Test-Path` is only a preliminary check; the path can change before use, and existence does not verify read/write permissions or ensure it is not a symlink to an unintended location. For sensitive operations, use appropriate access-control and transactional APIs.

### 28.2. Scripts Should Not Implicitly Write User Variables

A library script that only needs to read `MYAPP_OUTPUT_DIR` should never call `SetEnvironmentVariable(..., 'User')` to "fix a missing variable." Persistent writes can cause unexpected side effects for other applications. If bootstrap configuration is required, provide an explicit setup flow with authorization and rollback.
## 29. True/False Self-Check Table

| Statement | True/False | Explanation |
| --- | --- | --- |
| "`Env:` is a physical disk drive" | False | It is a PSDrive of the Environment provider |
| "`$env:NAME` reads the process environment" | True | Accesses values via the environment namespace |
| "`$NAME` is always identical to `$env:NAME`" | False | PowerShell variables and environment variables differ |
| "`Get-Item Env:NAME` returns the same data type as `$env:NAME`" | False | Item object vs. string value |
| "`Get-ChildItem Env:` can list secrets" | True | It can display sensitive values |
| "`Set-Item Env:NAME` writes to the Windows User registry by default" | False | Operates on the Process environment |
| "`New-Item Env:NAME` creates a new file on disk" | False | Creates an environment item |
| "`Remove-Item Env:NAME` also deletes Machine variables" | False | Does not touch Machine configuration |
| "`$env:NAME = $null` removes a Process variable" | True | Per PowerShell environment variable semantics |
| "Assigning `''` and `$null` is identical in all PowerShell versions" | False | Empty-string behavior varies across versions |
| "`Test-Path Env:NAME` checks item existence" | True | Rather than relying on truthiness alone |
| "A variable named `ProgramFiles(x86)` requires appropriate syntax" | True | Use braces or `-LiteralPath` |
| "Windows and Linux handle environment name casing identically" | False | Windows is generally insensitive; Unix-like is sensitive |
| "On Linux, `$env:Path` is always identical to `$env:PATH`" | False | They can be two distinct names |
| "The `PATH` separator in PowerShell is always `;`" | False | Depends on the OS |
| "`$env:PSModulePath` can affect module loading" | True | It specifies module search paths |
| "`$PROFILE` is the same variable as `$env:PROFILE`" | False | Different namespaces |
| "`pwsh -NoProfile` clears inherited environment variables" | False | Skips profile scripts; keeps parent's inherited environment |
| "When a child process modifies its environment, the parent updates automatically" | False | Processes generally keep separate copies |
| "An in-process function can modify the caller's `$env:NAME`" | True | Normal calls do not spawn a new process |
| "`'false'` is automatically treated as Boolean false" | False | It is a string and must be parsed |
| "`Set-Variable` is equivalent to `Set-Item Env:NAME`" | False | Different providers/namespaces |
| "A `.env` file automatically appears in the `Env:` provider" | False | It must be loaded explicitly by an app/tool |
| "Modifying Process `PATH` requires writing back to User `PATH`" | False | They are separate scopes |
| "A new User variable is guaranteed to appear in already-open terminals" | False | Existing environment snapshots remain stale |
| "`Env:` exercises should test with dedicated Process-only variables" | True | Limits impact and simplifies rollback |
| "The environment should not be dumped into public CI logs" | True | It may contain credentials or tokens |
| "Variable existence proves the directory inside it is valid" | False | Paths and permissions must still be validated |
## 30. Checklist Before Using `Env:` in Production Scripts

- [ ] Do I know `Env:` is the Environment provider's PSDrive, **not a filesystem or registry location**?
- [ ] Do I distinguish `$NAME`, `$env:NAME`, and `Env:NAME`?
- [ ] Do I know `$PROFILE` differs from `$env:PROFILE`?
- [ ] When I need the item, do I use `Get-Item -LiteralPath` instead of confusing it with a string value?
- [ ] Do I understand `Get-ChildItem Env:` can expose sensitive data?
- [ ] Do I select only allowlisted names/values for logging?
- [ ] Do I use `Test-Path` for existence checks instead of `if ($env:NAME)` alone?
- [ ] Have I handled absent, empty, and nonempty states appropriately for my runtime?
- [ ] Am I aware empty-string behavior can differ across PowerShell versions?
- [ ] Do I use `$null` or `Remove-Item` when I genuinely intend to remove a Process variable?
- [ ] Do I know `New-Item`, `Set-Item`, and `Remove-Item` on `Env:` affect Process scope only?
- [ ] Do I avoid assuming `Set-Variable` or the `set` alias updates the environment?
- [ ] Are variables with parentheses/dots read via `-LiteralPath` or brace syntax?
- [ ] Are variable names from input validated instead of passed to `Invoke-Expression`?
- [ ] Do I know Windows environment names are usually case-insensitive while Linux/macOS are usually case-sensitive?
- [ ] In cross-platform PowerShell, do I write `$env:PATH` in uppercase?
- [ ] Do I use `[IO.Path]::PathSeparator` instead of hardcoding `;` across OSes?
- [ ] Do I add directories to `PATH` only if they exist and are trusted?
- [ ] Have I verified executable lookup order when `PATH` changes?
- [ ] Do I avoid writing combined Process `PATH` back into Windows User `PATH`?
- [ ] Do I understand how `PSModulePath` affects module discovery and code-loading trust?
- [ ] Do I avoid modifying essential variables like `PATH`, `TEMP`, or `SystemRoot` casually during experiments?
- [ ] Do I distinguish how an in-process function vs. an external process affects the caller's environment?
- [ ] Have I identified **which** parent, child, job, or remote process needs the value?
- [ ] Do I avoid expecting child environment changes to flow back to the parent?
- [ ] Have I separated Process environment from Windows User/Machine configuration?
- [ ] Do I know updated User/Machine values do not auto-refresh open terminals/IDEs?
- [ ] If persistence is required, do I have proper authorization, review, backup, and rollback?
- [ ] Do I avoid using a PowerShell profile as app/service configuration without clarifying scope?
- [ ] Do I understand `-NoProfile` does not strip the environment inherited from the parent?
- [ ] Are variables parsed into typed values per schema rather than relying on string truthiness?
- [ ] When distinguishing missing vs. empty matters, does the logic use the right API/version?
- [ ] Does the script use `-ErrorAction Stop` or readback verification on mandatory steps?
- [ ] Do I use `try/finally` to restore demo Process-only variables after experiments?
- [ ] Do I avoid storing secrets in User/Machine environments or dumping all of `Env:` into uncontrolled logs?
- [ ] Do I launch children only from trusted executables and review inherited child environments?
- [ ] Are `.env` files parsed strictly as data per schema rather than evaluated as code?
- [ ] Have I tested success, missing, empty, invalid input, child inheritance, and `PATH` lookup?
- [ ] Are final results verified in **the exact process and account** running the app, not only in my personal terminal?

**Conclusion:** In PowerShell, `Env:` is an **Environment provider PSDrive**, and `$env:NAME` is shorthand syntax to access environment variable values in the **current process**. `Get-ChildItem`, `Get-Item`, `Test-Path`, `Set-Item`, `New-Item`, and `Remove-Item` operate on the same namespace while returning or modifying **items** per provider semantics. `$NAME`, `Variable:NAME`, and `$PROFILE` are not environment variables merely because of similar names. On Windows, **Process**, **User**, and **Machine** are three distinct scopes; changing `Env:` does not automatically persist or update already running processes. On Linux/macOS, variable names can be case-sensitive and the `PATH` separator differs from Windows. To use the environment reliably, **validate names and values, control permissions and code sources, experiment with dedicated Process variables, restore state afterward, never leak secrets**, and choose persistence only when genuinely needed.
