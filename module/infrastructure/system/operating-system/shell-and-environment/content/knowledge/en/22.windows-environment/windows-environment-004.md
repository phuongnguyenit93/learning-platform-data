# Roles of `set`, `setx`, and the `System.Environment` API

You open **Command Prompt**, type `set APP_MODE=dev`, and run a tool: it receives the value `dev`. After closing the window, opening a new Command Prompt, and trying again, the variable may be gone. You switch to `setx APP_MODE dev`, see a success message, yet `echo %APP_MODE%` right in the old window does not display the new value. In PowerShell, `$env:APP_MODE = 'dev'` works immediately, while `[System.Environment]::SetEnvironmentVariable(..., 'User')` writes persistent configuration without simultaneously updating every running process.

These behaviors are intentional, not three equivalent ways of writing the same thing. To configure Windows environments properly, you must distinguish **the environment of a currently running process** from **values stored to construct environments for future processes**.

In the **Windows Environment** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson focuses on `cmd.exe`'s `set`, the `setx` utility, and the .NET `System.Environment` API, while contrasting PowerShell, `PATH`, shell startup, quoting, arguments, CWD, I/O streams, and exit codes. Examples prefer operating on a variable named `LESSON_ENV_DEMO` to avoid unintentionally altering real configurations.

After this lesson, you will be able to:

- Explain **Process**, **User**, and **Machine** as three distinct scopes of Windows environment configuration.
- Use `set` in CMD to read, set, delete, and bound the lifetime of variables within a session.
- Understand `setlocal`/`endlocal` and how `%VAR%` and `!VAR!` expand in batch files, avoiding block-parsing bugs.
- Know that `setx` **writes configuration for future processes**, without immediately updating the current terminal's environment.
- Use `[System.Environment]::GetEnvironmentVariable()` and `SetEnvironmentVariable()` with the right `EnvironmentVariableTarget` scope.
- Distinguish PowerShell's `$env:NAME` from ordinary PowerShell variables and the `set` alias.
- Edit `PATH` configuration in a controlled manner, avoiding truncating long strings or accidentally overwriting User/Machine sources.
- Diagnose differences among terminals, IDEs, CI, Windows Services, and processes launched from stale parents.
- Avoid printing secrets, editing the registry recklessly, or automating persistent environment writes unnecessarily.

## 1. Three Layers to Distinguish: Process, User, and Machine

On Windows, a process has an **environment block**: a set of variable names and values supplied when the process is created. A process can read, modify, and pass a copy of this environment to child processes. However, there are also values **persistently stored** at the User and Machine scopes, typically used by Windows and launchers as sources when building environments for new processes.

| Scope | Meaning | Typical persistence |
| --- | --- | --- |
| **Process** | Environment block of the current process | Lost when the process terminates |
| **User** | Persistent environment settings for the current account | Persists across sessions, depending on how launchers apply them |
| **Machine** | Shared machine-wide environment settings | Persists across sessions; usually requires administrative privileges to change |

**Do not think of User/Machine as "live-synced copies" alongside Process.** An open process can keep old values even though User/Machine config just changed; conversely, a newly set Process variable is not automatically saved to User or Machine.

For example, an IDE launched earlier has an old `PATH`, and then the user installs a tool and updates User `PATH`. New terminals spawned by that old IDE may still inherit the IDE's old environment.

## 2. Processes Receive Environments from Launchers, Not by Re-Reading the Registry on Every Lookup

A simple model:

```mermaid
flowchart TD
    A["Stored User / Machine settings"] --> B["Sign-in / launcher constructs initial environment"]
    B --> C["Explorer, terminal, IDE, or service manager"]
    C --> D["Child process receives environment when created"]
    D --> E["CMD set / PowerShell Env: edits current process"]
    A --> F["setx / System.Environment with User or Machine"]
    F -.-> G["May affect processes launched afterward"]
    E --> H["Subsequent child processes can inherit the new value"]
```

The diagram intentionally uses **"may"**: when a launcher refreshes its environment, how change notifications work, and how subsequent processes are started all affect the actual value. You cannot claim that merely calling `setx` causes **all** running programs or **all** new processes from any parent to automatically receive that value.

Practical rule: **measure inside the exact process using the variable** and note which parent spawned it.

## 3. `set` Is a CMD Built-In, Not a Registry-Writing Command

In **Command Prompt** (`cmd.exe`):

```bat
set "LESSON_ENV_DEMO=hello"
echo %LESSON_ENV_DEMO%
```

Output:

```text
hello
```

`set` changes the environment of the **current CMD process**. Child processes spawned **afterward**, if inheriting the environment normally, can receive `hello`.

Key properties:

- Does not require administrative privileges to set a variable solely for the current CMD.
- Does not write User/Machine environment to the registry.
- Does not modify the environment of the parent process that launched CMD.
- Does not alter the environment of other already-running CMD windows.
- Well suited for **temporary settings in a single session, script, or test**.

When setting a value with spaces in CMD, use `set "NAME=value"` syntax to avoid accidentally appending trailing whitespace to the value. The outer quotes are syntax delimiters for the built-in and **are not included in the variable's value**.

## 4. Reading and Deleting Variables Properly with `set`

In CMD:

```bat
set "LESSON_ENV_DEMO=temporary"
set LESSON_ENV_DEMO

set "LESSON_ENV_DEMO="
set LESSON_ENV_DEMO
```

Calling `set LESSON_ENV_DEMO` without `=` lists variables starting with that prefix (if any). After `set "LESSON_ENV_DEMO="`, the variable is **removed from the current CMD's environment**; the listing command may report the variable is not defined and return an error status.

Distinctions:

| CMD command | Effect |
| --- | --- |
| `set` | Lists all variables currently present in the current CMD |
| `set NAME` | Lists variable names having prefix `NAME`, not guaranteed to match a single exact name |
| `set "NAME=value"` | Sets value in the current CMD |
| `set "NAME="` | Deletes variable from the current CMD |
| `echo %NAME%` | Expands variable per CMD syntax and prints |

**Avoid posting `set` output with no arguments into CI logs or support tickets**: the environment may contain tokens, access keys, cookies, or private data. When checking, query only permitted variable names and mask sensitive values.

## 5. `set` Affects Children, Does Not Flow Back to the Parent Process

In a CMD window, try:

```bat
set "LESSON_ENV_DEMO=parent-value"
cmd /c "echo Child sees: %LESSON_ENV_DEMO%"
```

`cmd /c` spawns a child CMD process, normally inheriting the environment set by the parent. However, when `%LESSON_ENV_DEMO%` is expanded inside the command string, **the parent CMD may substitute the variable before the child process receives the command line**. Thus that snippet mainly illustrates the existing value rather than being **the cleanest independent measurement of the child's environment**.

To observe the variable directly inside the child, use a program printing its own environment or place it in a test batch file executed by the child:

```bat
rem Inside child-check.cmd:
@echo off
echo Child sees: %LESSON_ENV_DEMO%
```

Then in the parent CMD:

```bat
set "LESSON_ENV_DEMO=parent-value"
cmd /c child-check.cmd
```

If `child-check.cmd` contains `set "LESSON_ENV_DEMO=child-only"`, that value does not automatically travel back to the parent CMD after the child exits.

## 6. `setlocal` and `endlocal` Isolate Changes Inside Batch Files

Batch scripts can use `setlocal` to bound the scope of environment changes:

```bat
@echo off
set "LESSON_ENV_DEMO=outer"

setlocal
set "LESSON_ENV_DEMO=inner"
echo Inside: %LESSON_ENV_DEMO%
endlocal

echo Outside: %LESSON_ENV_DEMO%
```

Expected output:

```text
Inside: inner
Outside: outer
```

`setlocal` begins a local environment scope inside the batch file; `endlocal` restores the previous state. Multiple `setlocal` levels can be nested, though scope closing order must be designed clearly.

Many batch files use `setlocal EnableExtensions DisableDelayedExpansion` or `EnableDelayedExpansion` to control parsing behavior. This is a **CMD batch mechanism**, not a way to store User/Machine environment settings.

## 7. `%NAME%` in CMD Can Expand Before Commands Inside a Block Run

CMD has **parse-time** variable expansion rules, causing surprising results inside parenthesized blocks:

```bat
@echo off
set "LESSON_ENV_DEMO=before"

(
    set "LESSON_ENV_DEMO=after"
    echo Percent expansion: %LESSON_ENV_DEMO%
)
```

`%LESSON_ENV_DEMO%` may still print `before`, because CMD parsed and expanded the **entire command block** before executing the `set` inside it.

To reference values at execution time in batch files, there is **delayed expansion**:

```bat
@echo off
setlocal EnableDelayedExpansion
set "LESSON_ENV_DEMO=before"

(
    set "LESSON_ENV_DEMO=after"
    echo Delayed expansion: !LESSON_ENV_DEMO!
)
endlocal
```

With delayed expansion enabled, `!LESSON_ENV_DEMO!` typically receives `after`. However, `!` characters can be specially interpreted in input data and strings with special characters; **do not enable delayed expansion indiscriminately on unvalidated content**, especially when handling filenames.

## 8. `set /a` and `set /p` Are Not Persistent Variable Tools

CMD also has other forms of `set`:

```bat
set /a COUNTER=3+4
echo %COUNTER%
```

`set /a` evaluates **integer arithmetic** expressions per CMD rules. The result is a variable in the current CMD, not automatically persisted to User/Machine config.

```bat
set /p "ANSWER=Enter name: "
echo You entered: %ANSWER%
```

`set /p` reads a line of text from **stdin** and does not distinguish whether input comes from a terminal or a pipe. Do not use it to ask for confirmation of dangerous actions in a CI step where stdin is data. When input is empty/EOF, check status and content per contract rather than assuming an answer was supplied.

These two options alter **how CMD produces values**, not the storage scope. Nor do they replace quoting, exit-code checking, and safe input handling.

## 9. `setx` Solves a Different Problem than `set`

Windows provides the `setx.exe` utility to store environment variables at **User** or **Machine** scope for subsequent processes.

In CMD:

```bat
setx LESSON_ENV_DEMO "persisted-value"
```

This command aims to **persist** `LESSON_ENV_DEMO=persisted-value` in User environment configuration, rather than merely assigning a variable in the current CMD process.

Points to remember:

- `setx` is an **external utility**, whereas `set` is a `cmd.exe` built-in.
- `setx` defaults to **User** scope; `/M` targets **Machine** scope.
- `setx` **does not modify the calling CMD window's environment**.
- Already-running processes **are not automatically updated** just because the registry changed.
- A future terminal can receive the new value if its launcher/session picks up the updated environment.

Example checking immediately after `setx`:

```bat
set "LESSON_ENV_DEMO=temporary"
setx LESSON_ENV_DEMO "persisted-value"
echo %LESSON_ENV_DEMO%
```

In the current CMD, `echo` still prints `temporary`. That is **correct by design**. Do not repeat `setx` multiple times hoping the old window will update.

## 10. `setx` Is Not a "Sync All Windows" Mechanism

After saving a variable with `setx`:

1. The **current CMD** retains its existing value.
2. The **current PowerShell** does not automatically update `$env:...`.
3. An **already-running IDE** may keep using its old environment copy.
4. **New children of the old IDE** may inherit the old environment, even if spawned after `setx`.
5. **A new process from a launcher with an updated environment** can receive the new value.

Therefore, "close and reopen the terminal" is often a useful tip, yet **not guaranteed to suffice** if the parent is still a long-lived application holding the old environment. You may need to restart the IDE/launcher itself, sign out and back in, or use an environment-refresh mechanism supported by your deployment system.

Do not write persistent environment edits as a side effect of every script run just to "make sure" child processes receive a variable. When you need a variable for **a single command**, pass it directly to that process.

## 11. User Scope of `setx`

Under a Windows account:

```bat
setx LESSON_ENV_DEMO "user-setting"
```

normally stores configuration for the **current user**, without requiring administrative privileges to edit variables owned by the account. On Windows, User environment values are typically stored in a registry location such as:

```text
HKEY_CURRENT_USER\Environment
```

That is a **storage location description** to explain the mechanism, not advice to edit the registry manually. The registry also involves rules for value types, variable expansion, update notifications, and permissions; missteps can break the logon environment.

To check the **stored value** without waiting for a new CMD, PowerShell can use the `System.Environment` API with the `User` target (later section). Reading the User value via API checks the **storage source**; it does not prove every process has received that value.

## 12. `setx /M` Affects Machine Scope

Syntax example:

```bat
rem ILLUSTRATION ONLY; DO NOT run on machines where you lack admin authorization:
setx LESSON_ENV_DEMO "machine-setting" /M
```

`/M` requests saving a **machine-wide** environment variable, normally requiring appropriate privileges (e.g., an elevated administrative CMD session). On Windows, Machine environment settings are typically stored under the registry key:

```text
HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment
```

Do not use `/M` to fix **a personal script**: it makes a persistent change that can affect multiple users and applications.

When both User and Machine declare the same name, the constructed process value also depends on how the session/launcher combines environments. **`Path` is a special case** that typically uses rules combining User/Machine entries; do not rely on a formula like "User always completely replaces Machine" for every key and launch mechanism.

## 13. `setx` Is Frequently Misused with `PATH`

A common yet dangerous command:

```bat
rem NOT RECOMMENDED:
rem setx PATH "%PATH%;C:\Tools"
```

Reasons:

1. `%PATH%` is currently the **effective process value**, which may already combine User/Machine segments as well as temporary edits.
2. Writing that entire string back into **User Path** can create **duplicate** directories, break command lookup order, or obscure the true source.
3. `setx` may expand variable references in the data before saving, losing the intent to preserve strings like `%SystemRoot%`.
4. The `setx` tool has length-handling limits noted in Windows documentation; certain versions/situations can **truncate** long data (a commonly cited limit is 1,024 characters).
5. The current CMD window still does not get the new `PATH`, so users repeat the command and corrupt configuration further.

**When you need to add a directory to persistent User Path**, prefer the Windows Environment Variables UI or a validated API that reads the **exact User target**, normalizes, deduplicates, and preserves existing data. Do not take effective `PATH` and blindly write the whole thing to another target.

For a single-run need:

```bat
set "PATH=C:\Tools;%PATH%"
tool.exe
```

is usually better than modifying the registry. Even so, check whether `C:\Tools` is trusted and should take precedence over other directories.

## 14. Limitations of `setx` When Values Contain Special Characters

In CMD, characters such as `&`, `|`, `<`, `>`, `^`, `%`, and quotes can carry special meaning during **command-line parsing**. Therefore:

```bat
setx LESSON_ENV_DEMO "D:\Team Reports"
```

may work for a simple path with spaces, but does not guarantee every arbitrary input string is preserved intact.

In particular, `%NAME%` can be **expanded by CMD before `setx.exe` receives its arguments**, and `setx` also has its own behavior when handling variable references. When values come from user data, **never build shell command strings by text concatenation and invoke `cmd /c`**.

In PowerShell, calling the .NET API with the value as a method argument generally avoids a CMD parsing layer:

```powershell
[Environment]::SetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    'D:\Team Reports',
    [EnvironmentVariableTarget]::User
)
```

This command **actually persists a User setting** when run on Windows with proper permissions. Test only with a lesson-specific variable; do not apply it directly to `Path`, secrets, or production app variables.

## 15. When a Single Command Needs a Variable Immediately: Prefer Process Scope, Not `setx`

If the goal is "only this run needs `APP_MODE=debug`," the right way is to set it for the **current process and child**:

CMD:

```bat
setlocal
set "APP_MODE=debug"
my-app.exe
endlocal
```

PowerShell:

```powershell
$env:APP_MODE = 'debug'
& '.\my-app.exe'
```

`my-app.exe` is an illustrative name for an executable you are authorized to run. In real runs, verify the path, quoting, and exit code; never assume software exists.

**Why not `setx APP_MODE debug`?** Because it writes a persistent User setting whose blast radius exceeds a single run, while also **failing to update the current process**. Tasks needing per-run configuration should especially avoid modifying User/Machine.

## 16. `System.Environment` Is an API, Not Another Shell Command

In .NET, the `System.Environment` class provides methods to **read and set environment variables** for the process or OS-supported persistent scopes.

PowerShell can call it directly:

```powershell
[System.Environment]::GetEnvironmentVariable('LESSON_ENV_DEMO')
```

This form passes no `EnvironmentVariableTarget`, so it reads the **Process** environment per the API contract.

With an explicit target:

```powershell
[Environment]::GetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    [EnvironmentVariableTarget]::Process
)
```

`[Environment]` is shorthand when `System.Environment` is resolved; the `EnvironmentVariableTarget` enum selects the exact scope. These overloads **do not return a merged variable across all three targets when you request a specific target**.

## 17. Values of `EnvironmentVariableTarget`

On Windows, the .NET enum has these common values:

| Target | Read/write meaning | Example |
| --- | --- | --- |
| `Process` | Environment of the current process | `[EnvironmentVariableTarget]::Process` |
| `User` | Persistent environment of the current user | `[EnvironmentVariableTarget]::User` |
| `Machine` | Persistent environment of the machine | `[EnvironmentVariableTarget]::Machine` |

Example reading the three sources separately:

```powershell
$name = 'LESSON_ENV_DEMO'
foreach ($target in @('Process', 'User', 'Machine')) {
    $value = [Environment]::GetEnvironmentVariable($name, $target)
    Write-Output "$target : <$value>"
}
```

This example uses a **non-sensitive** variable name. When querying variables that may hold tokens, do not print real values to terminals/logs. If User and Machine values differ, that **does not by itself tell you** which value every process will pick when launched.

On **Linux/macOS**, .NET's `User`/`Machine` overloads have different behavior/support than on Windows. This lesson targets Windows; do not transfer registry-persistence expectations to PowerShell 7 running on Unix.

## 18. Reading vs. Writing: `GetEnvironmentVariable` and `SetEnvironmentVariable`

Both calls live on `System.Environment` but mean different things:

```powershell
$value = [Environment]::GetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    'User'
)
```

This command **only reads** the stored User value.

```powershell
[Environment]::SetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    'api-user-value',
    'User'
)
```

This command **writes a persistent change** to the User environment on Windows. Before running it for study, pick a dedicated test variable such as `LESSON_ENV_DEMO`, understand that it can affect future processes, and have a cleanup plan afterward.

PowerShell converts strings `'User'`/`'Process'`/`'Machine'` to the enum on invocation. For clarity in longer code and to prevent typos, you can use the explicit enum type.

## 19. `SetEnvironmentVariable` Does Not Default Target to User

A common mistake is writing:

```powershell
[Environment]::SetEnvironmentVariable('LESSON_ENV_DEMO', 'value')
```

and expecting configuration to persist in future windows. **This two-parameter overload sets the variable in the current Process**, without writing to User/Machine.

Scope equivalent:

```powershell
[Environment]::SetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    'value',
    [EnvironmentVariableTarget]::Process
)
```

Similarly, `GetEnvironmentVariable('NAME')` reads the current Process and does not automatically read User/Machine if the process lacks that variable.

For persistence, you must **explicitly specify the User or Machine target** and execute on a supported runtime/platform.

## 20. Deleting a Variable by Target Using `null` in the API

On Windows, to **delete** a stored variable at User scope, you can use the API with `$null`:

```powershell
[Environment]::SetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    $null,
    [EnvironmentVariableTarget]::User
)
```

This is a **persistent write/delete** operation; run it only on variables you created for testing, never arbitrarily on `Path`, `TEMP`, `TMP`, or real application variables.

To delete a variable from the current **Process**:

```powershell
[Environment]::SetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    $null,
    [EnvironmentVariableTarget]::Process
)
```

The two operations are distinct. Deleting User does not force running processes to drop their copies; deleting Process does not remove values stored in User/Machine.

**Do not treat `setx NAME ""` as a reliable variable-deletion API across all versions.** When you need to delete in a specific scope, use the management UI or the API with an explicit target and delete operation.

## 21. Viewing All Three Targets Without Accidentally Writing Environment

A **read-only** PowerShell inspection script:

```powershell
$variableName = 'LESSON_ENV_DEMO'

$targets = @(
    [EnvironmentVariableTarget]::Process
    [EnvironmentVariableTarget]::User
    [EnvironmentVariableTarget]::Machine
)

foreach ($target in $targets) {
    $value = [Environment]::GetEnvironmentVariable(
        $variableName, $target
    )

    if ($null -eq $value) {
        Write-Output "$target -> <not set>"
    }
    else {
        Write-Output "$target -> <$value>"
    }
}
```

This snippet shows why the current process can read `temporary` while the User target stores `persisted`, or Machine holds yet another value.

**Do not use a report printing full values for sensitive variable names.** If you only need to compare presence, replace `$value` output with `present`/`missing` markers; even value hashes or lengths can leak information in certain contexts.

## 22. The API Shows Stored Values, Not a Way to Update All Processes

Suppose a running PowerShell executes:

```powershell
$env:LESSON_ENV_DEMO = 'process-old'
[Environment]::SetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    'user-new',
    'User'
)
```

Within the same session, the outputs of:

```powershell
$env:LESSON_ENV_DEMO
[Environment]::GetEnvironmentVariable('LESSON_ENV_DEMO', 'User')
```

can be `process-old` and `user-new` respectively. There is no contradiction: one call inspects **Process**, the other inspects the **User store**.

If subsequent work in **this same session** must use the new value, set Process explicitly:

```powershell
$env:LESSON_ENV_DEMO = 'user-new'
```

Even this Process change will not automatically "broadcast" to other processes. If the goal is editing a User setting, separate persisting it from setting it for the current process.

## 23. PowerShell `Env:` Is the Process Environment, Not a Regular PowerShell Variable

PowerShell has the **Environment provider**:

```powershell
$env:LESSON_ENV_DEMO = 'process-only'
Get-Item Env:LESSON_ENV_DEMO
```

Or:

```powershell
[Environment]::GetEnvironmentVariable(
    'LESSON_ENV_DEMO',
    [EnvironmentVariableTarget]::Process
)
```

Both target the environment of the **current PowerShell process**.

By contrast:

```powershell
$LessonEnvDemo = 'ordinary-powershell-variable'
Get-Variable LessonEnvDemo
```

defines an **ordinary PowerShell variable**, not an environment variable passed to native child programs.

Therefore, if an external application reads `LESSON_ENV_DEMO` from the environment, `$LessonEnvDemo` does not substitute for `$env:LESSON_ENV_DEMO`.

## 24. `set` in PowerShell Is Usually an Alias, Not the CMD Built-In

In PowerShell, try:

```powershell
Get-Alias set
```

In standard default configurations, `set` is an alias for **`Set-Variable`**, not `cmd.exe`'s `set` command.

Thus:

```powershell
set LESSON_ENV_DEMO 'ordinary-variable'
```

normally sets a **PowerShell variable**, not an environment variable or registry entry as CMD users might expect.

To set an environment variable in PowerShell:

```powershell
$env:LESSON_ENV_DEMO = 'process-value'
```

To invoke CMD's `set` command for real, you must launch `cmd.exe`; however, a `set` run inside a **child CMD** does not automatically change the **parent PowerShell's** environment:

```powershell
cmd /c 'set "LESSON_ENV_DEMO=child-only"'
```

Once this call finishes, the child CMD exits. When you need to modify the PowerShell process, use `Env:` or `System.Environment` with target `Process`.

## 25. Empty Strings vs. Non-Existent Variables in PowerShell

For configuration inputs, distinguish:

- **Unset:** the variable does not exist in the environment.
- **Empty:** the variable has an empty string value, if the runtime supports storing that state.
- **Value:** the variable has a non-empty value, including `'0'` or `'false'`.

PowerShell versions are not identical in how assigning `''` or `$null` to `Env:` behaves. For instance, PowerShell 7.5 can preserve an **environment variable with an empty string value**, whereas Windows PowerShell 5.1 may treat that assignment as deleting the variable. Therefore, do not build cross-version tooling that implicitly depends on "empty/unset" distinction without testing the target runtime.

Example checking with the Process API:

```powershell
$name = 'LESSON_ENV_DEMO'
$value = [Environment]::GetEnvironmentVariable($name, 'Process')

if ($null -eq $value) {
    Write-Output 'Unset'
}
elseif ($value -eq '') {
    Write-Output 'Empty'
}
else {
    Write-Output 'Has value'
}
```

If an application needs an empty string to **clear a lower-precedence setting**, design an explicit contract: support a separate `--clear` flag, a typed configuration field, or a parser tracking "was provided" instead of relying on every shell handling empty strings identically.

## 26. Comparing CMD, PowerShell, and the API in One Table

| Task | CMD | PowerShell | .NET API |
| --- | --- | --- | --- |
| Read Process value | `echo %NAME%` or `set NAME` | `$env:NAME` | `GetEnvironmentVariable('NAME')` |
| Set Process value | `set "NAME=value"` | `$env:NAME = 'value'` | `SetEnvironmentVariable('NAME','value','Process')` |
| Delete Process value | `set "NAME="` | Deletion varies by version; API is clearest | `SetEnvironmentVariable('NAME',$null,'Process')` |
| Save User value | `setx NAME value` | Call API with `User` | `SetEnvironmentVariable('NAME','value','User')` |
| Save Machine value | `setx NAME value /M` | Call API with `Machine` | `SetEnvironmentVariable('NAME','value','Machine')` |
| Read User/Machine separately | Registry tools/API or PowerShell | Call API with target | `GetEnvironmentVariable('NAME','User'/'Machine')` |
| Limit batch scope | `setlocal`/`endlocal` | Manage Process value manually; not equivalent to command scope | Provides no automatic rollback |

Three key takeaways:

1. CMD's `set` **differs from PowerShell's `set` alias**.
2. `setx` **does not alter the current Process**.
3. `System.Environment` can target **the exact scope**, yet writing User/Machine is persistent rather than a local assignment.

## 27. Variable Names on Windows Are Normally Case-Insensitive

On Windows, environment variable name lookups are generally **case-insensitive**. For example, the spellings:

```text
Path
PATH
path
```

normally refer to the same variable name in a Windows process environment.

Conversely, on many Unix systems, `PATH` and `Path` can be **two distinct variables**.

This matters when:

- A PowerShell script that works on Windows is ported to Linux/macOS.
- You configure differently cased variables in JSON, config files, or pipelines.
- Tooling merges variable names from multiple sources and accidentally creates colliding names on Windows.

**Creating two variables differing only by case is discouraged** in cross-platform applications. Choose one canonical name, document it, and validate configuration with explicit rules.

## 28. `Path` Is More Than One String: There Are User Path and Machine Path

Windows normally combines information from multiple sources to construct a process's effective `Path` variable. Actual executable lookup locations also depend on the shell, invoking app, directory order, and Windows-specific command-resolution mechanisms.

In PowerShell, **read each source separately before editing**:

```powershell
$userPath = [Environment]::GetEnvironmentVariable(
    'Path', [EnvironmentVariableTarget]::User
)
$machinePath = [Environment]::GetEnvironmentVariable(
    'Path', [EnvironmentVariableTarget]::Machine
)
$processPath = [Environment]::GetEnvironmentVariable(
    'Path', [EnvironmentVariableTarget]::Process
)

Write-Output ('User chars: {0}' -f $userPath.Length)
Write-Output ('Machine chars: {0}' -f $machinePath.Length)
Write-Output ('Process chars: {0}' -f $processPath.Length)
```

This snippet computes **lengths** rather than printing the whole directory list; for `$null`, PowerShell typically evaluates `.Length` to 0 when accessing the property directly, though production code should check `$null` explicitly.

**Do not assume Process Path always equals simply concatenating User Path + Machine Path.** Windows, session manager, launchers, parent processes, applications, or environment-activation tools (such as virtual environments) can add to or alter it.

## 29. Safely Updating User Path with `System.Environment`

When you **genuinely want a persistent change** adding a directory to User Path, read the **User target** instead of taking effective `$env:Path` and writing it back to User.

PowerShell example for **learners to inspect and approve before running**:

```powershell
# Simulation only: does not write to the registry.
$candidate = 'C:\Tools\Demo'
$userPath = [Environment]::GetEnvironmentVariable(
    'Path', [EnvironmentVariableTarget]::User
)

$parts = @($userPath -split ';' | Where-Object { $_ -ne '' })
$alreadyPresent = $parts |
    Where-Object { $_.TrimEnd('\') -ieq $candidate.TrimEnd('\') }

if ($alreadyPresent) {
    Write-Output 'Directory is already in User Path'
}
else {
    $newParts = @($parts) + @($candidate)
    $newPath = $newParts -join ';'
    Write-Output ("Planned addition: {0}" -f $candidate)
    Write-Output ("Entry count after addition: {0}" -f $newParts.Count)

    # Only after verifying path, backup, and write permissions:
    # [Environment]::SetEnvironmentVariable('Path', $newPath, 'User')
}
```

**Intentional limitations of this pattern:**

- It is a **simulation** with the write line commented out; it does not alter the machine automatically.
- Duplicate checking uses only one simple comparison, not handling `%SystemRoot%` expansion, `/` vs. `\`, symbolic links, junctions, or full canonicalization.
- You must verify whether `$candidate` is the right directory, safe, and appropriate to put on `Path`.
- If User Path uses variable references or special registry formatting, modifying via this API may change how the data is represented. Save a backup copy first and test on the target environment.
- When multiple programs edit `Path` concurrently, a "read-then-write" sequence can overwrite another party's change; a UI/configuration management tool with transactions/proper rollout is safer.

## 30. `setx` and the API Are Not Secure Secret Stores

Environment variables are designed to **pass configuration into processes**, not to serve as an encrypted store with strict isolation guarantees.

Common risks:

- `setx API_TOKEN value` arguments can appear in shell history, logs, or command-line inspection tools depending on platform/configuration.
- User/Machine environments can be read or inherited by processes with sufficient OS privileges.
- Dumping the environment in CI logs exposes tokens.
- Child processes accidentally receive excessive variables by inheriting the parent's environment.
- Error messages or `echo`/`Write-Output` commands print sensitive content.

Therefore, **storing passwords, long-lived tokens, or private keys with `setx` is discouraged**. Use a secret manager, Windows Credential Manager, service/scheduler credential mechanisms, or an organization-supported vault; limit permissions and secret lifetimes.

Even when setting a secret only in Process scope, it can still be leaked via debugging/tracing, memory dumps, or child processes inheriting the environment. Treat it as **a distribution channel requiring control**, not encrypted storage.

## 31. User/Machine Can Be Saved Properly Yet an App Still Misses It

Suppose the API returns:

```powershell
[Environment]::GetEnvironmentVariable('LESSON_ENV_DEMO', 'User')
```

as `persisted-value`, yet the application's process still sees `$null` or an old value. Common causes:

1. The application **was already running before the update**.
2. The application was spawned by a **launcher/IDE/service manager** still holding the old environment.
3. The process runs under a **different account**, so its User target belongs to a different user.
4. The Process variable was **overridden** by the launcher/application.
5. A Windows Service or scheduled task launched via its own mechanism.
6. The process is **PowerShell 7 on WSL/Linux**, not sharing the Windows User/Machine store.
7. Typo in the variable name, or the script accidentally reads an ordinary PowerShell variable.

**Do not repeatedly edit the User/Machine store before finding the parent process and actual runtime.** The most informative test is reading the **Process target inside the failing application itself**, then tracing backward to the environment's origin.

## 32. Environment Update Notifications and `WM_SETTINGCHANGE`

On Windows, updating persistent environment variables may be accompanied by system notifications such as `WM_SETTINGCHANGE` so interested components/launchers know settings changed.

This **does not mean Windows directly edits every existing environment block**. An application must have event-handling logic, spawn a new process from the updated source, or use its own mechanism to reload config.

Do not send system broadcast notifications repeatedly as a way to "force every app to change `PATH`." If an enterprise environment-management tool or launcher reads the registry via custom rules, use that system's configuration API.

When verifying a `setx` change, distinguish three questions:

- **Was it saved?** Read `User`/`Machine` via API.
- **What does the current Process have?** Read `Process` inside that process.
- **How does the launcher create new children?** Check the environment in a new child and the launch path.

## 33. Modifying the Environment in a PowerShell Process Safely with Restoration

A test scenario needs `LESSON_ENV_DEMO` only within **a single code block**. Avoid letting the script leave the calling PowerShell session's environment altered afterward:

```powershell
$name = 'LESSON_ENV_DEMO'
$original = [Environment]::GetEnvironmentVariable($name, 'Process')

try {
    [Environment]::SetEnvironmentVariable(
        $name,
        'temporary-debug',
        [EnvironmentVariableTarget]::Process
    )
    Write-Output "Process scope now: $env:LESSON_ENV_DEMO"

    # Place test commands depending solely on this scoped environment here.
}
finally {
    [Environment]::SetEnvironmentVariable(
        $name,
        $original,
        [EnvironmentVariableTarget]::Process
    )
}
```

The `finally` block executes when the block finishes normally or via handled exceptions, restoring the previous Process value (or unsetting it when the original value was `$null`).

**Limitation:** this is a **process-wide** change, not a variable scoped only to one thread or function. If parallel tasks in the same process read/modify that variable simultaneously, they can race. Forcibly terminating the process may skip `finally`, though Process variables of a terminated process do not persist anyway.

## 34. Passing Environment Directly When Launching a Child via .NET

Instead of editing User/Machine for a single run, on Windows and PowerShell you can configure a dedicated environment for a **child process** using process-creation APIs.

PowerShell example using `System.Diagnostics.ProcessStartInfo`, spawning only a child CMD to print a test variable:

```powershell
$startInfo = [System.Diagnostics.ProcessStartInfo]::new()
$startInfo.FileName = 'cmd.exe'
$startInfo.Arguments = '/d /c echo %LESSON_ENV_DEMO%'
$startInfo.UseShellExecute = $false
$startInfo.RedirectStandardOutput = $true
$startInfo.Environment['LESSON_ENV_DEMO'] = 'child-specific'

$process = [System.Diagnostics.Process]::Start($startInfo)
try {
    $output = $process.StandardOutput.ReadToEnd()
    $process.WaitForExit()
    Write-Output $output.TrimEnd()
    if ($process.ExitCode -ne 0) {
        throw "Child failed: $($process.ExitCode)"
    }
}
finally {
    $process.Dispose()
}
```

In the child CMD, `%LESSON_ENV_DEMO%` expands **inside the child itself**, receiving `child-specific` from `ProcessStartInfo.Environment`. This requires no `setx`, makes no registry changes, and does not alter the parent PowerShell's Process environment.

Notes:

- The example uses the modern .NET `Environment` property. On **Windows PowerShell 5.1/.NET Framework**, you may need to use `ProcessStartInfo`'s `EnvironmentVariables` instead; verify against your actual runtime.
- `cmd.exe` is a Windows illustration; do not run verbatim on Linux/macOS.
- When passing **arbitrary data** on the command line, do not concatenate strings into `cmd /c` or unquoted `Arguments`. Prefer runtime API argument lists or an executable taking explicit argv.
- If the child can write large outputs to both stdout and stderr, design concurrent reading of both streams to avoid deadlocks; the simple pattern redirects only short stdout.

## 35. CMD `setx` and PowerShell Differ in Quoting/Escaping

Look at two ways of assigning a path with spaces:

CMD:

```bat
set "LESSON_ENV_DEMO=C:\Team Reports"
```

PowerShell:

```powershell
$env:LESSON_ENV_DEMO = 'C:\Team Reports'
```

In CMD, `set "..."` is built-in syntax; in PowerShell, quotes form a **string value**. When calling `setx.exe` from PowerShell, you are passing **native executable arguments**, and argument-encoding rules can differ across Windows PowerShell 5.1, PowerShell 7+, and the target application.

Therefore, the statements:

```text
set NAME=value
setx NAME value
$env:NAME = 'value'
[Environment]::SetEnvironmentVariable('NAME','value','User')
```

cannot be swapped interchangeably like syntax variants in one language. Each belongs to a different parser and a different scope. Do not drop CMD commands into PowerShell scripts without confirming the executable and invocation syntax.

## 36. Scheduled Tasks and Windows Services Receive Environments from Dedicated Launchers

A scheduled task may run under the exact same **Windows account** you use interactively, yet that process is created by Task Scheduler, potentially with a different working directory, access token, profile load state, privileges, and environment than a terminal.

Similarly, a Windows Service is started by **Service Control Manager** with a specific account and service configuration. It does not automatically load a user terminal's PowerShell profile, nor automatically re-read User/Machine environment after an application API call.

Important diagnostic questions:

1. Under which **actual account and privileges** does the task/service run?
2. Is the executable specified by **absolute path** or does it rely on `PATH`?
3. What is the working directory? Where are relative filenames resolved from?
4. Was the process created **before or after** the User/Machine change?
5. Does the launcher apply a custom environment policy or cache the environment?
6. Does the application modify its own Process value after startup?

For a job needing `APP_MODE=prod`, it is better to **configure the job/service directly** or have the application read an explicit config file/secret store, rather than asking an administrator to run `setx /M` to alter a machine-wide variable.

## 37. CI/CD and Build Tools: Each Step May Run in a Fresh Process

In CI, one step might execute:

```powershell
$env:BUILD_MODE = 'test'
Write-Output "BuildMode: $env:BUILD_MODE"
```

The next step may run in **another PowerShell process** or on a different machine/container. It does not necessarily inherit the previous step's `BUILD_MODE`.

Do not edit User/Machine environment on the runner just to pass variables between two steps:

- Can affect other jobs sharing the runner.
- Can leave stale state after the job completes.
- Does not guarantee the next step receives the modified environment.
- If the runner uses ephemeral containers or fresh agents, User/Machine registry edits on an earlier machine will not exist.

Use the **CI provider's official variables/outputs mechanism**, or pass values via controlled artifacts/config files. If a tool only runs once, use Process environment for the invoking process.

## 38. Case Study: `setx` Reports Success Yet `echo` Is Still Empty

**Scenario:** someone opens CMD and runs:

```bat
set "LESSON_ENV_DEMO="
setx LESSON_ENV_DEMO "hello"
echo %LESSON_ENV_DEMO%
```

`setx` may have saved successfully to User, yet `echo` still sees the **Process scope** lacking `LESSON_ENV_DEMO`. Because of empty variable expansion in CMD, `echo` can even behave according to the `echo` built-in's rules (e.g., printing `ECHO is on.`) rather than printing a blank line as expected.

**Proper diagnosis:**

```powershell
[Environment]::GetEnvironmentVariable('LESSON_ENV_DEMO', 'User')
[Environment]::GetEnvironmentVariable('LESSON_ENV_DEMO', 'Process')
```

If User is `hello` while Process is `$null`, everything is consistent. To use it immediately in the current CMD:

```bat
set "LESSON_ENV_DEMO=hello"
```

Do not call `setx` repeatedly, and do not modify Machine scope just because Process has not updated. For new sessions, verify the parent launcher rather than assuming re-login is always required.

## 39. Case Study: Installed CLI and Updated User Path, Yet IDE Still Fails to Find Command

**Context:** a tool is installed in `C:\Users\Alice\Tools`. The user appends the folder to User `Path`, opens a new terminal tab **inside an already-open IDE**, yet the command still reports "not recognized."

A sensible check sequence:

1. Confirm the actual executable exists in the expected directory and is not a spoofed file.
2. Inside the IDE terminal, measure the real **Process Path** via `$env:Path` or CMD `set Path`, rather than trusting the Windows Settings window.
3. Read User Path separately via API to confirm configuration was saved.
4. Check whether the IDE started **before** the change.
5. If policy allows, restart the **IDE/launcher**, then open a new terminal to test.
6. For builds triggered via the Run button, verify whether the **Run/Debug configuration** inherits the right process environment.
7. If the executable is still not recognized, inspect shell command resolution and `Path` ordering rather than adding the same directory multiple times.

Temporarily test with an **absolute path**:

```powershell
& 'C:\Users\Alice\Tools\mytool.exe' --version
```

`mytool.exe` and the path are examples; only run verified executables. If the absolute path works while the bare name fails, the issue likely lies in **command lookup/Path**, not necessarily permissions or package installation.

## 40. Case Study: CMD and PowerShell Display Different Values

In CMD A:

```bat
set "LESSON_ENV_DEMO=from-cmd-A"
```

In an **independently** opened PowerShell B:

```powershell
$env:LESSON_ENV_DEMO
```

PowerShell B may not see `from-cmd-A`. CMD A modified only its own process environment; PowerShell B is not a child spawned afterward from CMD A.

However, if CMD A invokes a child PowerShell:

```bat
powershell.exe -NoProfile -Command "Write-Output $env:LESSON_ENV_DEMO"
```

**Warning about the example:** in CMD, `$` does not expand variables per CMD syntax; the child PowerShell evaluates `$env:...`. With Windows PowerShell 5.1 installed, this command typically prints `from-cmd-A`. If using `pwsh.exe`, specify the 7+ executable and matching syntax.

Key takeaway: the **parent → child relationship** determines environment inheritance. Two independently opened windows do not synchronize Process variables.

## 41. A Safe Workflow When Editing User/Machine Environment

For **persistent** changes, follow this sequence:

1. **Confirm real need:** is the variable needed for one run or across multiple future processes?
2. **Choose minimum scope:** Process first, User when personal persistence is needed, Machine only when machine-wide changes are authorized.
3. **Read pre-change state:** for the exact target only; save a copy/backup via an organization-approved method.
4. **Validate variable name, type, and value:** never edit sensitive/core variables from untrusted input.
5. **Apply the right API:** `set` or `$env:` for Process; `setx`/`System.Environment` with target for User/Machine.
6. **Check write error status:** do not assume success just because a command printed no warning.
7. **Read back the exact changed target:** confirm the stored value.
8. **Test a new process from an identified launch source:** avoid assuming old parents pick up new config.
9. **Document rollback steps**: remove only variables you created; never delete system `Path`/`TEMP`.
10. **Monitor impact:** verify the tools that actually need the new variable, not just string contents.

A Machine-level change can affect services, new logons, and applications across multiple accounts; it must follow proper administrative change management. For CI scripts, avoid "self-configuring the whole machine" unless explicitly required.

## 42. Test Matrix for This Lesson

| Scenario | Current Process | User/Machine store | What to verify |
| --- | --- | --- | --- |
| CMD `set "X=one"` | Has `one` | Unmodified | Affects only current process/children |
| CMD `setlocal` + edit `X` | Changes inside scope | Unmodified | `endlocal` restores |
| CMD `setx X two` | May still hold old value | User has `two` | No instant sync |
| CMD `setx X two /M` | May still hold old value | Machine has `two` if permitted | Machine scope and permissions |
| PS `$env:X='three'` | Has `three` | Unmodified | PowerShell `Env:` is Process |
| API setting `Process` | Has value just set | Unmodified | Two-arg overload is also Process |
| API setting `User` | May keep old | User updated | Explicit target distinction |
| API deleting `User` | Process may stay unchanged | User deleted | Scope-specific rollback |
| Child of an old parent | May see old environment | Not directly involved | Snapshot from launcher |
| Child created via `ProcessStartInfo.Environment` | Receives explicitly specified value | Unmodified | Per-child configuration |
| CI script in subsequent step | May differ from previous step | No need for persistent edits | Official output/variable passing |
| Long User `Path` | May differ from User store | Risk of corruption if `setx` misused | Do not truncate/mix sources |

**Do not test `/M` or edit real `Path` on shared machines to complete this lesson.** Use the test variable `LESSON_ENV_DEMO` and stick to read-only operations, Process scope, or isolated environments.

## 43. Diagnostic Checklist for "Set the Variable Yet App Doesn't See It"

Answer in order:

1. Was the command `set`, `setx`, `$env:...`, or `System.Environment`? Did you use **the right shell**?
2. Was it set in **Process**, **User**, or **Machine**? Was the target explicitly specified?
3. **Which process** are you inspecting? Is it the same process that set the variable?
4. Was the failing process's parent launcher already running **before the User/Machine edit**?
5. Does the application itself overwrite or delete the variable after startup?
6. Is the user context correct? Is it running under a service account, scheduled task, or different account?
7. Is the variable `0`, `false`, empty string, or absent? How does the script handle those states?
8. For `Path`, are you mistaking **User Path** for the **combined Process Path**?
9. Is the target command a real executable, alias, PowerShell function, or script? What do `Get-Command`/`where.exe` show?
10. Is PowerShell running version 5.1 or 7+? Does the .NET runtime support the overload/property called?
11. Is the error **command not found**, **permission denied**, **wrong CWD**, or a **nonzero exit code**? Are different errors being conflated?
12. Is another config source overriding it (IDE launch config, activation script, CI variables, service manager)?
13. Have sensitive values been redacted before collecting logs and diagnostics?

When comparing, use **a known non-secret test variable name**, read Process/User/Machine separately, and document the context. Avoid posting full `set`, `env:`, or registry dumps to public systems.

## 44. Practice Exercises

**Exercise 1 — Process and User differ.** Explain why `set "LESSON_ENV_DEMO=alpha"` in CMD works immediately yet disappears in a new window. Did that command modify the registry?

**Exercise 2 — `set` syntax.** In CMD try `set "LESSON_ENV_DEMO=hello world"` and then `set LESSON_ENV_DEMO`. Then delete it with `set "LESSON_ENV_DEMO="`. Why should quotes wrap the entire `NAME=value`?

**Exercise 3 — Parent-to-child inheritance.** Set a variable in a parent CMD and run `child-check.cmd` to print it. Modify the variable inside the child, close the child, and read it again in the parent. What happened?

**Exercise 4 — `setlocal`/`endlocal`.** Write a batch file setting `LESSON_ENV_DEMO=outer`, changing it to `inner` inside `setlocal`, and using `endlocal` to restore. Ensure User/Machine environment is untouched.

**Exercise 5 — Block parsing.** Why can `echo %LESSON_ENV_DEMO%` inside a `(...)` block print the value from before the inner `set` executes? Compare with `!LESSON_ENV_DEMO!` under `EnableDelayedExpansion`.

**Exercise 6 — `!` in data.** Why can delayed expansion alter how a string containing `!` is processed? Design a test case using dummy data only and state when this feature should stay disabled.

**Exercise 7 — `set /p`.** Write a simple single-line prompt, then analyze behavior when stdin is connected to a file or pipe. Why cannot such a prompt serve as a safe approval gate in CI?

**Exercise 8 — `setx`.** On a Windows test environment you manage, describe the expected result of `setx LESSON_ENV_DEMO "persisted"` compared with `echo %LESSON_ENV_DEMO%` right in the old CMD. You need not execute the write command if not authorized to alter User environment.

**Exercise 9 — User vs. Machine.** How do `setx NAME value` and `setx NAME value /M` differ in scope? Why does `/M` usually require administrative privileges?

**Exercise 10 — Verifying stored state.** Write a PowerShell expression using `GetEnvironmentVariable('LESSON_ENV_DEMO','User')` to read User config, and compare it with `GetEnvironmentVariable(...,'Process')`.

**Exercise 11 — Default API scope.** In .NET, which scope does `SetEnvironmentVariable('LESSON_ENV_DEMO','x')` target? What must change to write User?

**Exercise 12 — Deleting the right target.** Contrast `set "LESSON_ENV_DEMO="` in CMD with `[Environment]::SetEnvironmentVariable('LESSON_ENV_DEMO',$null,'User')`. Why should you not use User-target deletion on a real system variable?

**Exercise 13 — PowerShell Env:.** Set `$env:LESSON_ENV_DEMO = 'temporary'` and use `Get-Item Env:LESSON_ENV_DEMO` and `GetEnvironmentVariable(...,'Process')` to verify they share the same scope.

**Exercise 14 — The `set` alias.** Run `Get-Alias set` in PowerShell and explain why `set LESSON_ENV_DEMO 'value'` is not equivalent to CMD's `set "LESSON_ENV_DEMO=value"`.

**Exercise 15 — Empty strings.** Run a controlled test on Windows PowerShell 5.1 and PowerShell 7.5 (if available) to observe assigning `''` to an environment variable. If results differ, propose a version-independent configuration contract.

**Exercise 16 — Case sensitivity.** Explain how `Path` and `PATH` lookups work on Windows vs. Unix. When writing cross-platform applications, should you create two keys differing only by case?

**Exercise 17 — `setx PATH` pitfalls.** State at least four risks of `setx PATH "%PATH%;C:\Tools"`. Why is `%PATH%` not a proper source to write verbatim into User Path?

**Exercise 18 — Simulating User Path.** Use the PowerShell snippet from section 29 with `$candidate` as a hypothetical directory. Check whether the entry exists, **without uncommenting the registry write line**.

**Exercise 19 — Effective Path.** Use the API to compare User Path, Machine Path, and Process Path on a test machine. Why can you not assume Process Path equals a fixed string concatenation?

**Exercise 20 — Stale parent IDE.** A user added User Path, yet a new terminal inside the IDE still sees the old value. Propose a diagnostic sequence that does not modify the registry again.

**Exercise 21 — Different User.** A scheduled task runs under a service account. Why is the personal account's User environment not guaranteed to be visible to that task?

**Exercise 22 — ProcessStartInfo.** Describe how to use `ProcessStartInfo.Environment` to pass a variable solely to a **child**. Does it modify the parent PowerShell or the User/Machine store?

**Exercise 23 — .NET versions.** Contrast `ProcessStartInfo.Environment` and `EnvironmentVariables` across applicable .NET runtimes. Why verify the actual platform of Windows PowerShell 5.1 vs. PowerShell 7+?

**Exercise 24 — CI/CD.** One PowerShell step sets `$env:BUILD_MODE = 'test'`, and the next step misses it. Explain process isolation and propose the CI runner's official output/variable mechanism instead of `setx /M`.

**Exercise 25 — Security.** List ways environment variables can leak: `set` logs, command-line arguments, process dumps, child inheritance, and persistent registry. Propose safer token-distribution alternatives.

**Exercise 26 — Integrated case study.** Design a configuration workflow for a tool across three cases: temporary run in CMD, multi-session User config, and a CI job. For each case, select `set`, `setx`, `System.Environment`, or a process-launch API; state rationale and impact scope.

**Exercise 27 — Rollback.** For a test variable `LESSON_ENV_DEMO` you create in an isolated Windows session, plan how to save initial values for each scope, set test values, read back, and restore/delete **the exact scope**. Never delete `Path` or any production variable.

**Exercise 28 — Error analysis.** A CMD script runs `setx LESSON_ENV_DEMO value` and immediately invokes an executable requiring that variable, yet the executable sees the old value. Write two fixes: pass a Process value in CMD or configure a custom environment when launching the child.

**Exercise 29 — Exit codes and validation.** Write a script that fails with an error when the User store lacks a required variable, without printing the real value to logs. Distinguish a target-read failure from an unset variable.

**Exercise 30 — Comparing three sources.** Create a three-column Process/User/Machine table, choose a **non-sensitive** variable, read each target, and explain the results even when all three are empty or unset. State why you cannot infer other processes' states from that table alone.

## 45. Takeaways

- **`set` is a CMD built-in:** modifies variables in the **current process** and can affect child processes spawned afterward; does not save to User/Machine.
- **`setlocal`/`endlocal` isolate batch changes**, while `%NAME%` and delayed expansion `!NAME!` have different expansion timings.
- **`setx` persists User/Machine configuration for the future**; User is default, `/M` is Machine; it **does not update open CMD/PowerShell windows**.
- **`setx PATH "%PATH%;..."` is a dangerous pattern** because it can write combined values, lose variable references, duplicate entries, or truncate data.
- **`System.Environment.GetEnvironmentVariable` reads exact targets**; two-argument `SetEnvironmentVariable` targets Process, whereas three arguments with `User`/`Machine` persist on Windows.
- **Writing User/Machine does not directly edit all Process environments.** Account for launchers, startup timing, and inherited variable sources.
- **PowerShell's `$env:NAME` is Process environment**, distinct from `$NAME` PowerShell variables; `set` in PowerShell is usually an alias for `Set-Variable`, not the CMD command.
- **Do not assume empty and unset are treated identically** across all PowerShell versions; validate types/states per contract.
- **`Path` must be managed per exact User/Machine/Process scope.** Do not write effective Process Path back into User/Machine without checking sources and preserving values.
- **Prefer Process or per-child environments for single runs**; use User for persistent personal config, Machine when clearly justified administratively.
- **Never treat environment variables as a secret vault.** Do not dump entire environments to logs, and avoid passing secrets via `setx` when a secure secret manager exists.
- **Diagnose in the exact failing process:** inspect shell, scope, parent launcher, `PATH`, CWD, permissions, and exit code before touching the registry.

Understanding **the roles of `set`, `setx`, and the `System.Environment` API** enables you to control the blast radius of Windows configurations, explain why two windows under the same account receive different variables, and write reproducible CMD–PowerShell scripts without corrupting `PATH` or users' persistent environments.
