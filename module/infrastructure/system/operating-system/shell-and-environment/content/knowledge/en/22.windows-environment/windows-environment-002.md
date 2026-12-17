# Environment Block and How Child Processes Receive Configuration

## 1. Real-World Problem: Why Do New Programs Still Read Old Values After Changing an Environment Variable?

Suppose you are using Command Prompt (CMD) on Windows:

```bat
set "LESSON_MODE=development"
cmd /d /c "set LESSON_MODE"
```

In this example, the new CMD typically prints `LESSON_MODE=development`, even though you never wrote this value to the Registry. Yet if you close the current CMD and open another window, the variable may be gone. Conversely, changing a variable in Windows **User** or **Machine** configuration **does not force** already-open CMD/PowerShell windows to pick up the new value.

The key point is: **each process has its own environment block**. When a process creates a child process, Windows normally gives the child **a snapshot of the environment configuration at launch time** — not a shared memory region automatically synchronized with the parent, nor a fresh Registry read every time a program accesses a variable.

This lesson belongs to the **Windows Environment** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The topic connects shells, quoting, paths, environment variables, PATH, pipelines, exit codes, and automation; the focus is **how Windows processes actually receive configuration** and how to control configuration passing between CMD, PowerShell, and child programs.

**Learning objectives:**

1. Define an **environment block** and distinguish process environment from persistently stored User/Machine configuration.
2. Explain the `CreateProcess` mechanism with an inherited environment block or an explicitly supplied block.
3. Demonstrate that variable changes in **parent**, **child**, **siblings**, and **new shells** do not automatically propagate bidirectionally.
4. Use `set`, `setlocal`, `endlocal`, `setx`, `$env:`, and appropriate .NET APIs correctly.
5. Control PATH, handle PowerShell version differences, and address shells launched from Explorer, Windows Terminal, Task Scheduler, or services.
6. Experiment and verify variable scopes without accidentally modifying system configuration or leaking secrets.

## 2. Basic Model: A Process Owns Its Environment Block

On Windows, a process's environment is commonly accessed as **name–value pairs**, such as `USERNAME`, `TEMP`, `PATH`, `COMSPEC`, and application-defined variables.

```text
LESSON_MODE=development
LESSON_REGION=ap-southeast
TEMP=C:\Users\Example\AppData\Local\Temp
COMSPEC=C:\Windows\System32\cmd.exe
PATH=C:\Windows\System32;C:\Windows;...
```

These values are illustrative only; **do not assume** every Windows machine has the same directories, user, PATH, or shell. A variable may be absent, empty, or created specifically by a program; variable names may appear in different casing.

The environment block is part of **process state**. A program can read or update its own environment copy via API/Runtime, while Windows separately manages other system state such as command line, current directory, tokens/privileges, and handles — these are not the same thing.

```mermaid
flowchart TD
    C["User/Machine configuration<br/>stored in Registry"] -->|"Assembled when creating logon env or by a program"| L["Launcher: Explorer / CMD / PowerShell / service"]
    L -->|"CreateProcess: copy env or custom block"| P["Child A<br/>Environment A"]
    L -->|"CreateProcess: copy env or custom block"| Q["Child B<br/>Environment B"]
    P -->|"Changes stay in Child A"| P
    Q -->|"Does not auto-receive A's changes"| Q
    L -->|"Changes after A and B are running"| L
```

Read the diagram by **point in time**: the launcher receives an initial environment based on how it was started; when the launcher spawns a child, variables are passed to the child per the choice made at creation time; subsequent edits in the launcher or child **do not alter the other running processes' environments**.

### 2.1. Environment Differs from Command-Line Arguments, Working Directory, and stdin

| Configuration channel | Example | Characteristics |
|---|---|---|
| Environment | `LESSON_MODE=development` | Per-process name–value pairs, typically passed to children |
| CLI arguments | `tool.exe --mode development` | Per-invocation configuration; decided by the program's parser |
| Current directory | `C:\Work\Project` | Working directory of the process; affects relative paths |
| stdin | Data from pipe or file | Data stream, not environment variables |
| Registry / config file | User PATH, `config.json` | Persistent storage source, only read by programs per timing/policy |
| Credentials/token | Process access token | OS identity and privilege mechanism, not environment strings |

Windows can inherit **many attributes** at process creation, but they are distinct mechanisms. Changing `PATH` does not change the current directory; redirecting stdout to a file does not change `TEMP`; having Administrator privileges does not mean a running process's PATH is refreshed from the Registry.

## 3. Environment Block at the Win32 Level

Windows APIs represent a process's Unicode environment block as a sequence of `name=value` strings, each terminated by a NUL character, with **an additional NUL character at the end of the entire block**:

```text
LESSON_MODE=development\0
LESSON_REGION=ap-southeast\0
TEMP=C:\Example\Temp\0
\0
```

`\0` in the diagram denotes a **NUL character**, not the two characters backslash and zero in memory. When accessed through Win32 Unicode APIs, strings use UTF-16 wide characters; a program normally does not need to parse the raw block manually, instead using APIs to read name–value pairs.

Key points to know:

- Win32 environment variable names are **normally case-insensitive**, so `Path`, `PATH`, and `path` typically refer to the same variable in Windows APIs. Do not rely on creating two variables differing only by case to store separate data.
- The **value** portion may contain `=` signs; when parsing a `name=value` text line, the boundary is the appropriate delimiter rather than splitting at every equals sign.
- Windows raw blocks can contain special entries starting with `=` such as `=C:=C:\SomeDir`, tied to CMD's traditional per-drive current directory handling. **Do not** treat them as normal application config variables or arbitrarily edit/remove them without understanding the impact.
- The semicolon `;` is the **PATH separator** on Windows in many contexts, **not** the separator between variable pairs in the environment block.
- In a standard Unicode block, entries must be properly formatted with valid block termination; when constructing a block manually for `CreateProcessW`, you must follow API ordering/encoding rules. Do not arbitrarily concatenate byte strings the way POSIX `environ` works.

### 3.1. Common APIs and Access Methods

| API/Concept | Purpose |
|---|---|
| `GetEnvironmentVariableW` | Read an environment variable from the current process |
| `SetEnvironmentVariableW` | Create/modify/delete a variable in the **current process** |
| `GetEnvironmentStringsW` | Get a copy of the current environment strings block |
| `FreeEnvironmentStringsW` | Free the buffer allocated by the API |
| `CreateProcessW` | Create a new process; takes a parameter for the child's environment |
| `CreateEnvironmentBlock` (Userenv) | Create an environment block for the appropriate user/token context |

A .NET or PowerShell program typically uses high-level APIs rather than calling Win32 P/Invoke directly. However, when diagnosing "variable didn't reach child process" issues, you need to know **where configuration is fetched and copied**.

### 3.2. Errors When Manually Constructing an Environment Block

When using native APIs with a custom block, errors can stem from invalid name/value syntax, missing terminators, missing essential system variables, wrong encoding, or omitting the proper Unicode flag. `CREATE_UNICODE_ENVIRONMENT` is used when passing a Unicode environment block to `CreateProcess` per the API contract.

On Windows, omitting variables such as `SystemRoot` or misconfiguring PATH can prevent a child from finding executables/DLLs or cause unexpected behavior. Therefore, **start from a copy of the current environment** and modify **only the keys needed** for the child, rather than building a block containing only a single new variable.

## 4. The `CreateProcess` Mechanism: Inherit or Pass a Custom Block

When calling `CreateProcessW`, the `lpEnvironment` parameter determines the child's initial environment:

1. **`lpEnvironment = NULL`:** the child receives an environment based on the calling process's environment when creating the child (normal inheritance behavior).
2. **`lpEnvironment` points to a valid block:** the caller provides a custom environment for the child; this block may contain a copy of the parent's environment with modifications or an intentionally constructed set of variables.

```mermaid
flowchart TD
    A["Parent process<br/>MODE=dev, REGION=vn"] --> B{"CreateProcessW<br/>lpEnvironment?"}
    B -->|"NULL: inherit"| C["Child 1<br/>MODE=dev, REGION=vn"]
    B -->|"Explicit block"| D["Child 2<br/>MODE=prod, REGION=sg"]
    A -->|"Later MODE=test"| A
    C -->|"Still MODE=dev"| C
    D -->|"Still MODE=prod"| D
```

Conceptually, both branches mean **the child has its own environment at startup**. It is not a shared map continuously synced by Windows whenever the parent modifies a variable.

### 4.1. Who Is the "Parent" Providing the Environment?

In normal operations, **the process performing the launch** determines the environment block. It might be CMD, PowerShell, Explorer, Windows Terminal, an IDE, Task Scheduler, a service manager, or another application. The process visible in a window is not always the ultimate environment source.

For APIs running under another user, a launcher can construct a block for the target user/token via Userenv instead of copying its own environment. Therefore, the statement "every child always receives all variables of the parent process" must be understood conditionally: **it is the common default behavior when no custom block is used**, not an invariant across all launch mechanisms.

### 4.2. Chronological Order and Snapshots

```text
T0: Parent MODE=A
T1: Parent creates Child #1 -> Child #1 MODE=A
T2: Parent changes MODE=B
T3: Parent creates Child #2 -> Child #2 MODE=B
T4: Child #1 changes MODE=C -> only Child #1 gets C
T5: Parent and Child #2 do not automatically get C
```

This is why the same command run in **two different PowerShell windows** can see two different values of PATH or an application variable, even when both use the same Windows account at the same time.

## 5. Changes in Parent, Child, and Siblings Do Not Automatically Propagate

Suppose a process named Parent spawns two children, A and B:

| Action | Parent | Child A | Child B |
|---|---|---|---|
| Parent sets `MODE=dev` **before** launching both children in inherited mode | dev | dev at creation | dev at creation |
| Parent changes `MODE=prod` **after** A and B are running | prod | Still dev | Still dev |
| A changes `MODE=test` | Still prod | test | Still dev |
| B spawns grandchild C with inherited environment | Still prod | test | B passes dev to C |

This resembles the POSIX environment concept: a child process is created with an initial configuration set. The difference is that **shells have different syntax**, and Windows has User/Machine Registry scopes and distinct process-creation APIs.

### 5.1. A Child Cannot "Export Back" Variables into the Parent Shell

A child program can print results to stdout, write a file, send IPC, or return an exit code so **the parent can actively update** its configuration. However, if the child simply calls an API to change environment variables, the parent shell's environment does not automatically change.

If a tool instructs you to run `mytool.exe activate` and promises to alter the parent CMD's PATH **without any cooperative mechanism**, that is a design red flag. Tools usually must provide a **script executed by the parent shell in the same process**, or output commands for the parent shell to explicitly execute when the user trusts the source.

Never use `eval` or execute command strings printed by an **untrusted** program, as that creates a command injection risk.

## 6. Three Common Scopes: Process, User, and Machine

Windows allows storing part of environment configuration **persistently** in locations tied to a user account or the whole system. Yet the variables **a program actually reads** are normally the ones in **that process's own environment**.

| Scope | Where it lives | Direct impact |
|---|---|---|
| **Process** | Current environment block inside the process | Running process and children created later if inherited |
| **User** | User's environment config (usually Registry under `HKCU\Environment`) | Source for building environments of **processes created later via eligible mechanisms** |
| **Machine** | Machine environment config (usually `HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment`) | Source for system-wide environments and new logon/processes per Windows mechanisms |

A process does not continuously query those two Registry keys on every variable lookup. When a logon session and launcher are created, Windows or the environment-building component may combine User/Machine with dynamic and inherited values; merging is not simply "User always overrides Machine" for every variable. In particular, `Path` has special value-merging rules during certain stages of environment construction.

### 6.1. "Persistent" Does Not Mean "Live"

When you edit User PATH in the **Environment Variables** GUI:

1. The persistently stored value can be updated.
2. Windows may send a `WM_SETTINGCHANGE` message with `lParam` carrying the string `Environment` to announce that environment configuration changed.
3. Some windowed programs (e.g., launchers handling/performing updates) may rebuild their own environment or use the new config when spawning processes.
4. **Already-running CMD, PowerShell, IDE, or service processes are not forced to replace their current environment block** just because a notification arrived or the Registry changed.

Thus, after updating User/Machine PATH, the practical fix is usually to **restart the specific application acting as launcher**, or log out/log back in if needed. Opening a new tab **inside an already-running Windows Terminal/IDE** may continue using the old environment depending on how the app spawns shells.

### 6.2. Environments of Other Accounts

A service running under LocalSystem, NetworkService, or a service account does not necessarily use the same User variables as the interactive desktop account. Likewise, Task Scheduler may run under a different token, session, and environment-creation mechanism.

Do not use the **PATH value of a personal PowerShell session** as proof that a service also has that PATH. You must inspect the **actual environment inside a process launched under the exact identity and launcher**.

### 6.3. Be Careful When Inspecting the Registry Directly

Reading values under `HKCU\Environment` or GUI settings shows the **persistent storage source**, not proof that a running process's runtime environment holds that value.

Editing the Registry or Machine configuration directly may require Administrator privileges, affect other programs, and require notifications/re-logon mechanisms. The exercises in this lesson **only modify the current process's environment or spawn demo child processes**, without modifying User/Machine Registry.

## 7. CMD: `set` Modifies Only `cmd.exe`'s Own Environment

In Command Prompt:

```bat
set "LESSON_STAGE=parent"
set LESSON_STAGE
```

The `set "NAME=value"` command sets a variable in the **current CMD process**. Wrapping the whole assignment in quotes prevents accidentally appending trailing spaces to the value; the two outer quotes do not become part of the variable content. `set LESSON_STAGE` lists variables whose names start with the prefix `LESSON_STAGE`; the test uses an unlikely name so results are easy to read.

### 7.1. Children Inherit the Parent CMD's Value

In a CMD window used for testing:

```bat
set "LESSON_STAGE=from-parent"
cmd /d /c "set LESSON_STAGE"
```

`cmd /c` spawns a child CMD to execute the command and exit. The `/d` option disables CMD's AutoRun to reduce unexpected effects from AutoRun configuration. The child CMD normally inherits `LESSON_STAGE=from-parent` from the calling CMD.

You do not need `setx` to pass a variable **only to the current session and its children**.

### 7.2. Child Changing a Variable Does Not Affect Parent

```bat
set "LESSON_STAGE=parent"
cmd /d /c "set LESSON_STAGE=child & set LESSON_STAGE"
set LESSON_STAGE
```

Typical output:

```text
LESSON_STAGE=child
LESSON_STAGE=parent
```

The `set` command in the child CMD only modifies the **child's environment copy**. After the child CMD exits, the parent CMD still has `LESSON_STAGE=parent`. A child spawned by the parent CMD **later** will receive `parent` (if not overridden).

**Note on `&`:** in CMD, it chains **two sequential commands**. In POSIX `sh`, `&` runs a command list asynchronously; in PowerShell, `&` serves different roles. Do not copy this symbol's meaning across shells.

### 7.3. Deleting a Variable in the Current CMD Environment

```bat
set "LESSON_STAGE="
```

This form normally **deletes the variable** from the current CMD environment, rather than creating a variable with a distinguishable empty string as in some other runtimes. To preserve initial state, use `setlocal` in test batch files rather than arbitrarily deleting a real user variable.

## 8. CMD `setlocal` / `endlocal`: Temporary Scope Within the Same Process

In batch scripts, `setlocal` creates a local state region for a subset of CMD settings, including environment variables. `endlocal` restores the state prior to that region.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_STAGE=inside-batch"
echo Inside: %LESSON_STAGE%
cmd /d /c "set LESSON_STAGE"

endlocal
rem Do not assume LESSON_STAGE has any value in the caller.
```

At `cmd /d /c`, the child receives `inside-batch`. When `endlocal` executes, CMD restores the environment from before `setlocal` in the **same CMD session**, without altering children already launched during that interval.

### 8.1. Batch Scope Differs from Process Scope

**Do not confuse them:** `setlocal` is not a kernel API creating a new process. It is CMD's scoping mechanism within the **process running the batch file**. When the batch modifies a variable and invokes `tool.exe`, the tool is created as a child and receives CMD's current environment at launch time.

Consequence:

```text
CMD running batch:
  setlocal
  set MODE=A
  launch child -> child receives MODE=A
  endlocal -> CMD restores old MODE

The already-created child still retains the MODE=A snapshot.
```

Do not expect `endlocal` to "revoke" variables of child programs that **have already run**.

### 8.2. Supplying a Dedicated Variable for Exactly One Program

If you want to avoid changing the environment of a long-lived CMD window, you can spawn a child CMD and set the variable **inside the child before calling the target command**:

```bat
cmd /d /c "set LESSON_STAGE=only-child & set LESSON_STAGE"
```

This is a small demo technique. With user-supplied values, **do not concatenate command strings into `cmd /c` without escaping/validating**: `&`, `|`, `^`, quotes, `%`, and `!` are meaningful to the CMD parser and easily create command injection.

For production applications or untrusted values, use a process-launch API with an **environment dictionary** rather than constructing a shell command string.

## 9. CMD `setx`: Writes Future Configuration, Does Not Edit Current Process

The Windows `setx` utility is typically used to **persist environment variables** at User scope (or Machine scope with appropriate options/privileges).

```bat
rem ILLUSTRATION ONLY. THIS COMMAND WRITES USER CONFIG AND NEED NOT BE RUN IN THIS EXERCISE.
rem setx LESSON_STAGE production
```

If you run `setx LESSON_STAGE production`, the User value is written for eligible future environment creations, but it **does not automatically update `LESSON_STAGE` in the CMD that executed the command**. Likewise, other running CMD/PowerShell windows do not automatically change variables just because `setx` completed.

**Do not use `setx` to try "passing a variable to a child for a few seconds."** Doing so can make future environments differ from the current one and complicate diagnostics, especially with `PATH`.

### 9.1. Risks When Saving PATH with `setx`

A dangerous habit is reading the current PATH (already composed of multiple sources) and using `setx PATH ...` to write the whole string back. Consequences can include overwriting User PATH configuration, duplicating Machine entries into User, losing variable-expansion capability, hitting utility/version length limits, or creating duplicate entries.

**Do not run commands like `setx PATH "%PATH%;C:\SomeTool"` for practice** on a real work machine. If persistent PATH configuration is needed, use the environment management UI or controlled deployment tools, back up the configuration first, and verify the effect on newly created processes.

### 9.2. Quick Decision Table on CMD

| Need | Appropriate approach |
|---|---|
| Change variable only for the current CMD | `set "KEY=value"` |
| Use temporary variables only inside a batch file | `setlocal` + `set` + `endlocal` |
| New child needs a variable from CMD | Set the variable in CMD **before launching the child** |
| Child needs its own variable without affecting parent | Launch child with a dedicated environment/API |
| Persist value for future sessions | Manage User/Machine variables in a controlled manner; `setx` has persistent effect |
| Change variable of an already-running child | No automatic sync exists; requires the application's own IPC/API |

## 10. CMD Variable Expansion Is Not Runtime Environment Lookup

In CMD, `%NAME%` is **shell variable expansion syntax**, typically evaluated when CMD parses a line or **a parenthesized command block**. It does not mean the child program reads the parent's environment directly at the exact moment a value is processed.

### 10.1. Early Expansion Trap in Parenthesized Blocks

```bat
@echo off
setlocal DisableDelayedExpansion
set "LESSON_COUNTER=before"

(
    set "LESSON_COUNTER=after"
    echo Expanded in parenthesized block: %LESSON_COUNTER%
)

echo After block: %LESSON_COUNTER%
endlocal
```

CMD normally parses **the entire parenthesized block** before running individual commands. Thus the `echo` line **inside the block** may still print `before`, even though the variable was `set` to `after` on the preceding line in the same block. After the block, it prints `after`.

**This is a CMD expansion-timing issue**, not Windows refusing to update the process's environment. A child program launched after the `set` command can receive the new value, even though `%NAME%` syntax in the CMD block was expanded early.

### 10.2. Delayed Expansion `!NAME!` and Data with Exclamation Marks

CMD supports delayed expansion when configured:

```bat
@echo off
setlocal EnableDelayedExpansion
set "LESSON_COUNTER=before"
(
    set "LESSON_COUNTER=after"
    echo Runtime expansion: !LESSON_COUNTER!
)
endlocal
```

When enabled, `!LESSON_COUNTER!` can expand at execution time, producing `after`. However, delayed expansion can alter data containing `!` characters (such as filenames or secrets), especially with `for` loops and untrusted input. **Do not enable it blindly in all batch files.**

### 10.3. Double Expansion When Calling a Child Shell

With `cmd /c`, there can be **two parsing stages**: the parent CMD builds the command line, and then the child CMD parses the passed content. This is why strings containing `%VAR%`, `!VAR!`, quotes, or metacharacters can yield surprising results.

When you only want to **prove the child receives the environment**, use `cmd /d /c "set LESSON_STAGE"` as in section 7: the child CMD reads the variable directly via its built-in `set`, instead of having the parent CMD substitute `%LESSON_STAGE%` into a string before invoking the child.

If you need to pass arbitrary data, prefer **arguments that do not go through a subshell** or a process-launch API accepting an environment dictionary, rather than hand-crafting `cmd /c` quoting unless you fully understand the parser rules.

## 11. PowerShell: `$env:` Is the Environment of the PowerShell Process Itself

PowerShell provides the `Env:` provider to read and modify environment variables in the **current PowerShell process**:

```powershell
$env:LESSON_STAGE = 'from-powershell'
$env:LESSON_STAGE
Get-Item Env:LESSON_STAGE
```

This example writes to the **process environment**, not automatically to the User/Machine Registry. If you launch a native child after setting the variable, the child will normally inherit this value.

```powershell
$env:LESSON_STAGE = 'from-parent'
& $env:ComSpec /d /c 'set LESSON_STAGE'
```

The `&` at the start of the call is the **PowerShell call operator**, used to invoke the executable path stored in `$env:ComSpec`. The child CMD runs `set LESSON_STAGE` and typically displays `LESSON_STAGE=from-parent`. This is process environment inheritance, not PowerShell calling `setx`.

### 11.1. Changing a Variable in a Native Child Does Not Change the Parent PowerShell

```powershell
$env:LESSON_STAGE = 'parent'
& $env:ComSpec /d /c 'set LESSON_STAGE=child & set LESSON_STAGE'
"Parent after child: $env:LESSON_STAGE"

Remove-Item Env:LESSON_STAGE -ErrorAction SilentlyContinue
```

The child CMD prints `LESSON_STAGE=child`, while the final line in PowerShell usually prints `Parent after child: parent`. If you run this snippet in a PowerShell that already had this variable set beforehand, the final `Remove-Item` will remove the variable from the **current session**; only run the example with a demo variable name and when that session effect is acceptable.

### 11.2. A PowerShell Function Is Not a Child Process

An important nuance:

```powershell
function Set-LessonStage {
    $env:LESSON_STAGE = 'changed-in-function'
}

Set-LessonStage
$env:LESSON_STAGE
```

PowerShell functions normally execute **in the same process**. Although regular PowerShell variables have **scope** rules like local/script/global, setting `$env:LESSON_STAGE` inside a function still alters the **environment of the PowerShell process itself**, and subsequent commands see the new value.

In principle, this also applies to a `.ps1` script executed in the **same PowerShell process**: running a script in its own script scope does not automatically create a child Windows process, so `$env:...` changes made by the script can persist in the calling process. Conversely, `pwsh -File child.ps1` or `powershell.exe -File child.ps1` is a **different process**, so environment changes in the child do not flow back to the parent.

**Distinction:**

| Construct | Creates another OS process? | Effect of `$env:KEY = value` |
|---|---|---|
| Normal PowerShell function | No | Modifies the shared environment of the PowerShell process |
| `.ps1` script run in the same PowerShell | Usually no | Can modify the current process's environment |
| `& pwsh -File child.ps1` | Yes | Modifies only the child PowerShell's environment |
| `Start-Process` | Yes | New process inherits/receives environment per options |
| Default `Start-Job` | Usually uses a separate job PowerShell process | Has the job's environment; does not write back to caller's |
| Thread job / runspace in the same process | Not necessarily | Can share **process-level environment**; avoid races between tasks |

The thread job row does not mean every runspace shares regular PowerShell variables; it highlights that **the OS environment is a process-level property**, whereas PowerShell scopes are a language concept.

### 11.3. Reading Process/User/Machine State via .NET

```powershell
$name = 'LESSON_STAGE'

$processValue = [Environment]::GetEnvironmentVariable($name, 'Process')
$userValue    = [Environment]::GetEnvironmentVariable($name, 'User')
$machineValue = [Environment]::GetEnvironmentVariable($name, 'Machine')

"Process scope: $processValue"
"User scope:    $userValue"
"Machine scope: $machineValue"
```

On Windows, these values may differ or be null. `Process` reads the runtime environment; `User` and `Machine` query their respective stored sources. If the demo variable was never persisted, the last two lines may have no value.

Do not judge a process as having the "wrong environment" merely because `$env:NAME` differs from `GetEnvironmentVariable(NAME, 'User')`; **independence between layers** is the behavior to understand.

### 11.4. Writing to User/Machine via .NET Has Persistent Impact

The corresponding calls:

```powershell
# API ILLUSTRATION ONLY: do not execute unless you intend to modify persistent config.
# [Environment]::SetEnvironmentVariable('LESSON_STAGE', 'prod', 'User')
# [Environment]::SetEnvironmentVariable('LESSON_STAGE', 'prod', 'Machine')
```

are completely different from `$env:LESSON_STAGE = 'prod'`. User/Machine write to Windows persistent environment configuration subject to permissions and runtime; this update **does not automatically alter the current process's environment** or already-running processes. Writing Machine usually requires appropriate privileges and can affect multiple users.

For this lesson, **do not execute the User/Machine write lines**. Only work with demo variables in the Process scope to avoid unintended machine changes.

## 12. Passing Custom Configuration to a Single Child with `ProcessStartInfo`

A more robust design than mutating a global temporary variable before launch is to **prepare the child's own environment**, so the caller does not have to alter its own environment.

In Windows PowerShell 5.1 and PowerShell 7 running on Windows, you can use `System.Diagnostics.ProcessStartInfo`. Example launching only a child CMD to print a demo variable:

```powershell
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $env:ComSpec
$psi.Arguments = '/d /c set LESSON_SCOPE'
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.CreateNoWindow = $true

# Start from ProcessStartInfo's default environment and override only for this child.
$psi.EnvironmentVariables['LESSON_SCOPE'] = 'only-this-child'

$proc = [System.Diagnostics.Process]::Start($psi)
$stdout = $proc.StandardOutput.ReadToEnd()
$stderr = $proc.StandardError.ReadToEnd()
$proc.WaitForExit()

"Child output: $($stdout.Trim())"
"Child exit code: $($proc.ExitCode)"
if ($stderr) {
    Write-Warning "Child stderr: $stderr"
}
"Parent environment: $env:LESSON_SCOPE"
```

The `ProcessStartInfo.EnvironmentVariables` object holds the configuration set used when creating the child with `UseShellExecute = false`. Writing the `LESSON_SCOPE` key here **does not set that variable in the parent PowerShell process**.

The child output is typically `LESSON_SCOPE=only-this-child`, even if the caller's `$env:LESSON_SCOPE` is absent or holds another value. The exit code of `cmd /c set LESSON_SCOPE` is typically 0 when the variable exists in the child.

### 12.1. Note on Redirected I/O

The example above reads stdout then stderr **sequentially**, which works because the child CMD prints only a very short line. For a child producing substantial output on **both stdout and stderr**, blocking sequential reads can deadlock when one pipe's buffer fills up.

In production programs, **read both streams asynchronously/concurrently**, bound logs, handle timeouts, and capture exit codes properly. Never concatenate untrusted input into `$psi.Arguments` containing a `cmd /c` command, because CMD still parses metacharacters. The example uses a fixed demo variable to avoid that risk.

### 12.2. The `UseShellExecute = false` Requirement

In .NET, redirecting standard streams and setting a custom environment via `ProcessStartInfo` requires `UseShellExecute = false` per the API. Letting the Windows shell handle opening files or associations results in different launch/environment behavior.

Choose a trusted executable path for `FileName`. Do not rely on matching names in `PATH` added by untrusted processes, and avoid `cmd /c` when an API can invoke the executable directly with a proper argument list.

## 13. `Start-Process`, PowerShell Sessions, and Version Differences

In PowerShell on Windows:

```powershell
$env:LESSON_STAGE = 'snapshot-value'

$proc = Start-Process -FilePath $env:ComSpec `
    -ArgumentList '/d', '/c', 'set LESSON_STAGE' `
    -Wait -PassThru -NoNewWindow

"Child exit code: $($proc.ExitCode)"
```

The child normally receives `LESSON_STAGE=snapshot-value`. `-NoNewWindow` lets the child share the console when supported by the host; it **does not** alter environment block inheritance rules.

### 13.1. Passing Dedicated Variables via Supported PowerShell Options

PowerShell 7.4+ adds the `-Environment` parameter to `Start-Process`, allowing you to supply child environment keys without changing the caller's variables. This parameter **does not exist in Windows PowerShell 5.1**:

```powershell
# Example for PowerShell 7.4+ supporting -Environment.
Start-Process -FilePath $env:ComSpec `
    -ArgumentList '/d', '/c', 'set LESSON_STAGE' `
    -Environment @{ LESSON_STAGE = 'only-child' } `
    -Wait -NoNewWindow
```

The parent's `$env:LESSON_STAGE` does not need to change to `only-child`. Read the documentation for your exact version, especially how this parameter handles **PATH**, and do not treat it as a raw drop-in replacement with identical semantics across all scenarios.

If an application must also support Windows PowerShell 5.1, `ProcessStartInfo` with `UseShellExecute=false` (section 12) can supply a custom environment to the child.

### 13.2. `-UseNewEnvironment` Differs from Inheriting Parent Environment

On Windows, `Start-Process -UseNewEnvironment` in supported versions actively alters how the environment is constructed; it may start from default Machine values and omit the caller's full User environment.

**Do not enable `-UseNewEnvironment` just to "fix PATH" when you do not yet know why a child cannot find a command.** Compare the child's actual environment, the launcher, and the specific parameters first.

### 13.3. Avoiding Races When Multiple Children Run Concurrently

```powershell
# Anti-pattern illustration: the same process repeatedly mutating a global variable.
$env:LESSON_REGION = 'A'
# Launch child A ...
$env:LESSON_REGION = 'B'
# Launch child B ...
```

If multiple threads/runspaces or callbacks in the **same process** mutate environment variables concurrently, do not rely on implicit ordering to know which child captures which value. Instead of treating the parent's environment as a shared scratchpad, construct a **dedicated environment for each child** via the launch API.

## 14. PATH, PATHEXT, and Executable Resolution

On Windows, PATH is normally a semicolon-separated (`;`) list of directories. CMD also uses `PATHEXT` to resolve command name extensions where applicable (such as `.EXE`, `.CMD`, `.BAT`).

```bat
echo %PATH%
echo %PATHEXT%
where cmd.exe
```

These commands inspect the current environment; do not post your full PATH/env to public logs if it contains sensitive directories or values. The `where` tool has its own lookup behavior; do not assume it matches every Win32 API or PowerShell rule exactly.

### 14.1. A Child's PATH Is a Snapshot

In a test batch file:

```bat
@echo off
setlocal
set "LESSON_PATH=C:\DemoTools"
set "PATH=%LESSON_PATH%;%PATH%"
cmd /d /c "set PATH"
endlocal
```

The child CMD receives the modified PATH **within the setlocal region**. The `C:\DemoTools` path is illustrative only and need not exist. After `endlocal`, the batch-running CMD's PATH is restored. A child **created earlier** still keeps its own environment and is not retroactively updated.

### 14.2. PATH Is Not the Only Mechanism Choosing a Program

A name such as `python` or `git` may be resolved based on:

- Absolute path vs. relative command name.
- Invoking shell: CMD, PowerShell, or an app calling `CreateProcess`.
- Current directory, file extension, `PATHEXT`, PowerShell aliases/functions/cmdlets, and environment precedence policies.
- Windows App Execution Aliases or other launcher mechanisms when configured.
- File permissions, process architecture, and required dependencies.

Consequently, the same command name can run different executables when called from CMD, PowerShell, an IDE, a CI runner, or a service. For stability, determine the **actual executable path and version** used rather than merely printing PATH and jumping to conclusions.

### 14.3. PATH Is a Security Surface

If a directory writable by others is placed at the **front of PATH**, a spoofed executable can be chosen before the intended application. The risk is greater when the task runs with Administrator privileges or as a service.

Operational rules:

1. Avoid placing download directories or untrusted shared folders at the front of PATH for privileged processes.
2. Do not edit Machine PATH just to try a lesson exercise.
3. Prefer verified absolute executable paths for sensitive actions.
4. Do not trust PATH provided by an untrusted process without verification.
5. When providing a minimal environment to a child, consider essential system variables/directories the child requires.

### 14.4. Diagnosing a Tool-Lookup Failure

| Symptom | Hypothesis | Verification step |
|---|---|---|
| Old PowerShell tab cannot find new tool | Tab/launcher still holds old PATH | Compare with a session started from a restarted launcher |
| Runs in CMD but fails in a service | Different user, token, environment block, or working directory | Inspect actual config/process under the service's identity |
| Child sees right PATH but grandchild does not | Child actively supplies a custom environment or modifies PATH | Inspect environment at each layer |
| `where tool` and `Get-Command tool` differ | Shell has aliases/functions and its own lookup rules | Use `Get-Command -All`; check native paths |
| PATH has the right directory yet command fails | Wrong name/extension, permissions, dependencies, or binary architecture | Check executable, exit code, stderr |

## 15. Environment Values Are Strings, Not Auto-Evaluated Shell Expressions

The environment block stores **value strings**. For example, if a variable's value contains the literal text `%TEMP%\demo`, merely storing that value does not force Windows to replace `%TEMP%` with the real path at every point in time.

Separate three types of expansion:

1. **User/Machine configuration:** some Registry values have type `REG_EXPAND_SZ` and are expanded by the environment-building component according to its rules.
2. **CMD:** CMD's parser expands `%VAR%` syntax in the command line before running a program.
3. **Applications:** may explicitly call `ExpandEnvironmentStringsW` or an equivalent API to expand references inside a string.

`CreateProcessW` does not mean "read every variable and re-run CMD's parser on every value." When expansion is needed, identify **who performs it and when**.

### 15.1. Quoting Paths with Spaces

```bat
set "LESSON_HOME=C:\Work Files\Demo"
echo %LESSON_HOME%
if exist "%LESSON_HOME%" echo Demo directory exists
```

The variable holds a path containing spaces; quoting should be applied **where it is used as an argument**. In PowerShell:

```powershell
$env:LESSON_HOME = 'C:\Work Files\Demo'
Test-Path -LiteralPath $env:LESSON_HOME
```

`-LiteralPath` avoids wildcard interpretation in cmdlets that support it. Passing arguments to native executables must still follow PowerShell and Windows rules rather than reusing Bash escaping as-is.

### 15.2. Unicode, Code Pages, and Length Limits

Win32's native Unicode environment can store Vietnamese text and valid UTF-16 strings. However, `cmd.exe`, legacy native programs, console code pages, or string-to-byte conversions may use **different encodings**. If Vietnamese characters print incorrectly through CMD, the environment block did not necessarily lose them: it may be a **display/decoding** error.

Environment blocks, individual variable values, and command lines also have length/format limits depending on the API and runtime. Do not store huge datasets or large JSON blobs in env assuming every launcher will receive them. For lengthy configuration, prefer **a properly protected config file** and pass only the path or identifier via the environment.

## 16. The Environment Is Not a Secret Vault or Security Boundary

Environment variables are a way to pass **configuration**, not an encrypted container with independent access control. Once given to a child, values can be read by the child and by libraries/subprograms the child launches.

### 16.1. Risks of Putting Secrets into the Environment

Key risks:

- Child programs or callers with appropriate privileges can read variables via APIs, and debuggers/crash dumps/logs may capture them.
- When a process spawns a **grandchild**, secrets can continue to be inherited unintentionally if the passed environment is not restricted.
- `set`, `Get-ChildItem Env:`, or dumping the environment to logs can expose tokens to log viewers.
- Tasks running under another account do not necessarily share the same secret store or decryption rights, yet placing a secret in the task's environment does not turn it into an OS security boundary.
- Deleting a variable after use does not guarantee copies of the secret string are gone from memory or dumps.

**Do not include real secrets in examples.** When credentials are needed, prefer platform-appropriate secret/credential managers, apply least privilege, restrict which processes receive values, avoid logging, and limit data lifetime.

### 16.2. Untrusted Input and Runtime-Control Variables

A child inheriting an environment can be influenced by caller-supplied variables such as PATH, HOME/TEMP, proxy settings, or runtime/application variables. Certain variables are used by libraries/applications to load plugins, specify paths, or select diagnostic modes.

For privileged processes, do not inherit a variable set from an **untrusted** source if those variables can alter execution behavior. Construct the child's environment from an allowlist, specify explicit binary paths, and know which system variables the process requires to run.

### 16.3. Do Not Paste the Entire Environment into Support Tickets

Instead of running:

```powershell
# Not recommended for support tickets if the machine holds sensitive data:
# Get-ChildItem Env: | Out-String
```

inspect **an intentional set of non-sensitive keys**:

```powershell
$keys = 'LESSON_STAGE', 'ComSpec'
foreach ($key in $keys) {
    $value = [Environment]::GetEnvironmentVariable($key, 'Process')
    if ($null -eq $value) {
        "$key is missing"
    } else {
        "$key is present"
    }
}
```

The example prints only **present/missing** status. If technical support needs actual values for diagnosis, verify beforehand whether values could contain sensitive data and use an appropriate secure channel.

## 17. Common Launchers and Subtle Differences

A new process's environment comes from **the actual launch mechanism**, not directly from "the window you see on screen." Common cases:

| Launcher/Context | What may differ | How to verify |
|---|---|---|
| **Explorer** opening CMD/PowerShell | Explorer has its own environment initialized from the logon session and may update some values on notification | Reopen the launcher if needed; read the new process's environment |
| **Windows Terminal** opening a new tab | The terminal host may have already existed before User PATH changed | Try opening a new Windows Terminal instance from an updated launcher |
| **IDE/editor** running an integrated terminal | The IDE has its own environment and may add build/toolchain variables | Restart the IDE; compare the exact child process |
| **Task Scheduler** | Tasks run under a different account/token/session; working directory may differ from a shell | Log only selected keys inside the **actual task** |
| **Windows service** | Service account and environment from service manager, not the signed-in desktop user's | Inspect service config and process environment under that identity |
| **CI agent** | Runner already running before PATH changes, plus per-job env additions | Restart runner when policy allows; inspect values inside the job itself |
| **PowerShell Start-Job** | Jobs have their own host/process and receive environments per job mechanism | Have the script block print a demo variable; retrieve via `Receive-Job` |
| **WSL** | Linux processes have POSIX environments; paths and PATH separators differ | Do not mechanically apply CMD `%VAR%` to Bash in WSL |

### 17.1. Registry Changes Are Not Direct Pushes to Every Process

A program may respond to environment change notifications by updating the values it uses for **subsequent child launches**. Another process may ignore notifications or lack a window to receive them, keeping old values.

Hence, two windows owned by the same user opened before and after a PATH change **do not necessarily share the same environment**. When diagnosing, prioritize:

1. Identifying the actual process running the application.
2. Identifying which process **created** it and when.
3. Checking whether a custom block was passed or the launcher modified the environment.
4. Comparing the running process's environment with persistent User/Machine values.
5. Restarting **only the relevant launcher/service/runner** when authorized; do not reboot the whole machine as a knee-jerk reaction.

### 17.2. Children Launched Under Another Account

A tool launched under a different identity may use APIs that build an environment for the target user, rather than inheriting the calling process's User variables intact. This is especially important for **service accounts**, scheduled tasks, UAC/elevation, and `runas`.

**Do not assume** that "opening PowerShell with Run as administrator" gets the same PATH as a normal session or automatically reloads all User variables. Check the target process's actual runtime environment and permissions.

### 17.3. WSL and Unix Environments on the Same Windows Machine

WSL runs Linux programs using POSIX-convention environment variables. Variable sets can be initialized/mapped between Windows and Linux via WSL mechanisms, but:

- Linux is normally case-sensitive for variable names.
- Linux PATH uses a colon `:` separator, whereas Windows normally uses `;`.
- `export FOO=value` belongs to Unix shells, not CMD `set`.
- Passing PATH, paths, or quoted characters across the boundary requires explicit conversion rules.

Do not treat the variables seen by `cmd.exe` and those seen by `bash` in WSL as **the same live environment block**. Use clear configuration-passing contracts at each system boundary.

## 18. Practice: Observing a Child Process's Environment Without Editing the Registry

### 18.1. CMD Experiment: Child Receives a Copy and Modifies Its Own

Create a file `env-demo.cmd` in a demo directory with the contents:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_SCOPE=from-parent"
echo [Parent before child]
set LESSON_SCOPE

echo [Child sets its own value]
cmd /d /c "set LESSON_SCOPE=from-child & set LESSON_SCOPE"

echo [Parent after child]
set LESSON_SCOPE

endlocal
exit /b 0
```

Expected output (ignoring printed labels):

```text
LESSON_SCOPE=from-parent
LESSON_SCOPE=from-child
LESSON_SCOPE=from-parent
```

`setlocal` ensures the experiment does not leave `LESSON_SCOPE` in the CMD calling the batch file after `endlocal`. There are no User/Machine changes and no Administrator privileges required.

### 18.2. PowerShell Experiment: Restoring the Process Variable

This pattern **only modifies the current PowerShell session's environment**, then restores the old value:

```powershell
$key = 'LESSON_SCOPE'
$before = [Environment]::GetEnvironmentVariable($key, 'Process')

try {
    [Environment]::SetEnvironmentVariable($key, 'parent', 'Process')

    'From PowerShell parent:'
    [Environment]::GetEnvironmentVariable($key, 'Process')

    'From child CMD (inherited):'
    & $env:ComSpec /d /c 'set LESSON_SCOPE'

    'From child CMD (changed only inside child):'
    & $env:ComSpec /d /c 'set LESSON_SCOPE=child & set LESSON_SCOPE'

    'From PowerShell parent again:'
    [Environment]::GetEnvironmentVariable($key, 'Process')
}
finally {
    [Environment]::SetEnvironmentVariable($key, $before, 'Process')
}
```

Run in PowerShell on Windows with a valid `ComSpec`. Parent normally prints `parent`, child inherits `parent`, child changes itself to `child`, parent remains `parent`. `finally` restores the original value, including when the variable originally did not exist (passing `null` via the API deletes it).

When testing on a non-Windows PowerShell host, `$env:ComSpec` may not exist; that is why the example is explicitly scoped to **Windows**.

### 18.3. Custom Environment Experiment with .NET

Use the `ProcessStartInfo` snippet in section 12; set `$psi.EnvironmentVariables['LESSON_SCOPE'] = 'only-this-child'` and compare the output with `[Environment]::GetEnvironmentVariable('LESSON_SCOPE','Process')`.

**Test requirements:**

1. The child reads the exact value from its dedicated block.
2. The parent retains its original value.
3. Two children given two separate blocks can receive two different values.
4. No Registry writes or `setx` calls are needed.
5. Check the child's exit code and stderr, rather than trusting stdout alone.

With real programs, also test values containing **spaces, equals signs, Unicode**, and differently cased key names, and verify quoting when passing through CMD/PowerShell.

## 19. Diagnostic Framework: Missing Variables, Stale Variables, and Inconsistent Behavior

Before editing the Registry or rebooting the machine, clearly answer **which layer you are looking at**. A practical diagnostic workflow:

### Step 1 — Identify Variable Name and Observed Environment

In PowerShell, read the **specific key** in the process:

```powershell
[Environment]::GetEnvironmentVariable('LESSON_SCOPE', 'Process')
```

In CMD:

```bat
set LESSON_SCOPE
```

Do not assume a variable name must be printed with identical casing to refer to the same key on Windows. Yet distinguish **non-existent** variables from empty values when it matters; shell commands and APIs can behave differently with empty strings depending on version.

### Step 2 — Check the Actual Process and Launcher

Ask: was the command run from an open CMD, a PowerShell script, a Windows Terminal tab, Explorer, an IDE, Task Scheduler, a service, or a custom process launcher?

If the launcher started **before the User/Machine value changed**, the child may receive the old environment. If the launcher supplies a custom block, the child may **intentionally** differ from the launcher's environment. If the user/token differs, initial User variables may also differ.

### Step 3 — Compare All Three Scopes Without Changing Them

```powershell
foreach ($scope in 'Process', 'User', 'Machine') {
    $value = [Environment]::GetEnvironmentVariable('LESSON_SCOPE', $scope)
    if ($null -eq $value) {
        "$scope : (missing)"
    } else {
        "$scope : (present, length=$($value.Length))"
    }
}
```

This snippet checks only presence/absence and length of a **non-secret demo variable**. For sensitive variables, even logging metadata must consider logging policies. If User/Machine changed while Process has not, that is usually the expected behavior of **non-auto-syncing environments**.

### Step 4 — Prove What the Child Receives with an Independent Test

```powershell
$env:LESSON_SCOPE = 'snapshot-test'
& $env:ComSpec /d /c 'set LESSON_SCOPE'
```

Use only a low-collision demo variable. If the child prints `snapshot-test`, default Process → child propagation works. If the real application still does not see it, the application or its launcher likely **replaces or strips the environment** on launch, or reads configuration from another channel.

### Step 5 — Check How the Application Reads and Refreshes Configuration

A program may:

- Read environment variables **once at startup** and cache them in memory.
- Re-read **its own process** environment when handling new requests.
- Use CLI flags/files/Registry with different precedence than environment variables.
- Spawn subprocesses with a **filtered** or rewritten variable set.
- Use an intermediate launcher that forwards only an allowlisted set of keys.

Changing a running process's environment via its own API (if supported) and changing a **config file** are not the same operation. To reload an app, use that app's documented reload mechanism rather than assuming a Registry write suffices.

### 19.1. Common Error Table

| Symptom | Root confusion | Resolution |
|---|---|---|
| Child CMD sees variable but a new CMD window does not | `set` affects only the current process and its children | To persist for future runs, use User/Machine config and launch via an updated launcher |
| `setx` succeeds yet current CMD still sees old value | `setx` stores persistently; does not alter running CMD's block | Read runtime separately; open a new session from an updated launcher |
| User PATH just changed yet IDE terminal stays old | IDE retains the environment received at startup | Restart IDE/launcher when authorized; re-verify |
| PowerShell script calls a function and `$env:KEY` changes | Function runs in the same process, not a separate OS child | Restore variable via `try/finally` or avoid mutating process env |
| Child PowerShell sets `$env:KEY` but parent doesn't change | Child has an independent environment | Use stdout/file/IPC so parent reads results explicitly |
| `Start-Job` returns unexpected variable value | Job has its own host/environment or passes different values | Pass explicit parameters/job config and read inside the job |
| In batch `echo %KEY%` still sees old value | CMD expands early in blocks | Understand parser; consider controlled delayed expansion |
| Tool command not found even though PATH lists the directory | Lookup/quoting/permissions or wrong actual file | Inspect executable path, stderr, and version |
| Service process misses operator's User variable | Service uses a different identity/launcher | Configure the service account and its environment block properly |
| Editing environment does not make daemon reload | Application cached configuration | Use supported reload/restart API |
| Both `Path` and `PATH` appear in some tool's dump | Display quirk or non-standard manually built block | Rely on Windows case-insensitive APIs; avoid keys differing only by case |
| Task cannot access `%USERPROFILE%` as expected | Different account, unloaded profile, or non-desktop environment | Use explicitly configured paths and verify identity |

### 19.2. Checklist Before Shipping a Script That Spawns Children

1. Have you identified **who the launcher is** and under what identity/token it runs?
2. Does the variable belong to Process, User, or Machine, and which layer is being updated?
3. Is the child created **before or after** the parent changes its environment?
4. Are you using `CreateProcess` with a custom block, `ProcessStartInfo`, `Start-Process -Environment`, or `-UseNewEnvironment`?
5. Are required variables like `PATH`, `SystemRoot`, `TEMP`, and `COMSPEC` present in the child?
6. Might you accidentally print the full environment to logs or leak secrets to grandchildren?
7. Is there a command injection risk from passing values through `cmd /c`?
8. Have you tested values with spaces/Unicode and missing variables?
9. Have you captured the child's exit code, stdout, and stderr instead of only checking whether it launched?
10. Do you have a plan to restore the parent's environment after tests or temporary configuration?

## 20. Practice Exercises with Answers

### Exercise A — How Long Does Configuration Last?

In CMD:

```bat
set "LESSON_FLAG=enabled"
cmd /d /c "set LESSON_FLAG"
```

**Question:** Does the child CMD receive the variable? If you close the parent CMD and open another independent CMD, is the variable guaranteed to remain?

**Answer:** The child CMD normally receives `LESSON_FLAG=enabled` because the environment is inherited at creation. A new independent CMD is **not guaranteed** to have it, because `set` only modifies the initial CMD process and does not write User/Machine config.

### Exercise B — Can a Child Modify a Variable in the Parent?

```bat
set "LESSON_FLAG=parent"
cmd /d /c "set LESSON_FLAG=child & set LESSON_FLAG"
set LESSON_FLAG
```

**Answer:** The command in the child prints `child`; the command in the parent prints `parent`. The child receives its own environment and has no automatic way to modify the parent's environment back using `set` alone.

### Exercise C — Distinguishing the Environment Block from the Registry

Someone edits the User variable `LESSON_MODE` in the Windows Environment Variables GUI, yet an already-open PowerShell still prints the old value.

**Answer:** Not necessarily an error. The GUI updates the persistent configuration source; the running PowerShell holds the **current process's** environment block. Which launchers are restarted and how environment change notifications are handled determine what future sessions receive.

### Exercise D — Why Does `setx` Not Solve Immediate Variable Passing?

**Question:** Should you run `setx LESSON_FLAG yes` and expect `echo %LESSON_FLAG%` in the already-open CMD to return `yes` immediately?

**Answer:** No. `setx` updates persistent configuration rather than immediately changing the calling CMD's environment block. To use it in the running CMD, use `set "LESSON_FLAG=yes"` (or a scoped environment dedicated to the child); do not use `setx` in this exercise.

### Exercise E — What Are Semicolons Used for in the Block?

**Question:** PATH uses `;` to separate directories, so does a Windows environment block separate variable pairs with semicolons?

**Answer:** No. Each string in the block represents one `name=value` pair terminated by NUL; the entire block ends per NUL termination rules. The semicolon is a **Windows PATH value content convention**, not a separator between variables.

### Exercise F — Two Child Launches Receive Two Snapshots

**Scenario:** Parent has `MODE=A`, spawns Child 1; then changes `MODE=B`, spawns Child 2. Both children use default inheritance.

**Answer:** Child 1 receives `A`, Child 2 receives `B`. Changing `MODE` in the parent **after Child 1 is running** does not automatically give Child 1 `B`.

### Exercise G — CMD Early Expansion Pitfall

```bat
@echo off
setlocal DisableDelayedExpansion
set "LESSON_VALUE=old"
(
    set "LESSON_VALUE=new"
    echo %LESSON_VALUE%
)
endlocal
```

**Answer:** The echo line inside the block typically prints `old` because CMD expands `%LESSON_VALUE%` before executing commands in the block. This is **parser expansion**, not `set` failing to update the environment. Enabling delayed expansion can allow runtime reading, though data containing `!` must be handled carefully.

### Exercise H — Does `endlocal` Erase an Already-Running Child's Environment?

**Answer:** No. `endlocal` only restores the environment/scope of the CMD running the batch file. A child created **earlier** already has its own environment. It does not revert to the parent's restored value when the parent calls `endlocal`.

### Exercise I — Does a PowerShell Function Create a Child Process?

```powershell
function Set-EnvDemo {
    $env:LESSON_MODE = 'from-function'
}

Set-EnvDemo
$env:LESSON_MODE
```

**Answer:** A normal PowerShell function runs in the **same process**. It modifies the PowerShell process's environment, so the next line sees `from-function`. This differs from calling `pwsh -File child.ps1` to create an OS child. Delete/restore the demo variable when finished.

### Exercise J — Using `ProcessStartInfo` to Supply a Dedicated Variable

**Requirement:** A parent PowerShell has `LESSON_SCOPE=parent`, but a single child CMD needs `LESSON_SCOPE=child` without modifying the parent. What mechanism fits?

**Answer:** Create `System.Diagnostics.ProcessStartInfo`, set `UseShellExecute=false`, add/set `EnvironmentVariables['LESSON_SCOPE'] = 'child'`, and launch the child CMD; or use `Start-Process -Environment` on supported PowerShell versions. At startup, the child receives the custom value; the parent stays `parent`. No `setx` needed.

### Exercise K — PowerShell `GetEnvironmentVariable` with Three Scopes

```powershell
[Environment]::GetEnvironmentVariable('LESSON_MODE','Process')
[Environment]::GetEnvironmentVariable('LESSON_MODE','User')
[Environment]::GetEnvironmentVariable('LESSON_MODE','Machine')
```

**Answer:** The three calls access three different sources/scopes. Process returns the **active** runtime value, while User/Machine return the respective persistent configurations per API/runtime. They can differ or be absent; one scope having a value does not prove the process is using that value.

### Exercise L — Should You Use `setx PATH` in Production?

**Question:** A tool needs to add `C:\Tools` to PATH. Should it write the entire current `%PATH%` via `setx PATH ...` for a "quick update"?

**Answer:** Do not do that blindly. Current PATH may already contain merged Machine/User segments and temporary process edits; writing it back into User configuration can duplicate components, alter ordering, lose expandable expressions, or hit tool limits. Use a controlled PATH management mechanism and test in staging.

### Exercise M — New Windows Terminal Tab Does Not See Newly Changed PATH

**Question:** A user updated PATH via the Windows UI, opened a new tab in Windows Terminal, and still could not find the tool. Did the Registry fail to save?

**Answer:** Not necessarily. The Windows Terminal host may still hold an environment created before the PATH edit; new tabs may receive configuration from that host. Verify User/Machine sources, restart the appropriate launcher when permitted, open a new session, and measure the actual process PATH.

### Exercise N — Running a Task Under Another Account

A script run from a personal PowerShell sees `USERPROFILE`, yet the same script in Task Scheduler receives a different path.

**Answer:** The task may run under a different user/token and logon environment, so the user profile, User variables, PATH, and working directory can differ. Do not treat personal PowerShell values as guaranteed task configuration. Pass paths explicitly, verify identity, and log selectively inside the task.

### Exercise O — Unicode in the Environment

**Question:** A value containing Vietnamese characters displays correctly in PowerShell but becomes garbled when running `echo %NAME%` in CMD. Can you conclude the Windows environment is broken?

**Answer:** No. The Win32 Unicode environment and CMD's code page/encoding/console output are **different layers**. Check the value via Unicode APIs and inspect display/decoding before concluding where data is being lost.

### Exercise P — Are Environment Variables a Secure Place for Secrets?

**Question:** If a child is given `API_TOKEN` via environment, can only that process know the value?

**Answer:** No. The child may forward variables to grandchildren, logs/crash dumps may capture values, and appropriately privileged processes or tools can inspect the environment. The environment is a **configuration-delivery channel**, not an encryption/secret store. Supply only necessary secrets, limit inheritance, avoid logging, and use managed secret storage/delivery.

## 21. Summary: Thinking in Terms of Environment Lifecycle

To keep Windows behavior straight, stick to five questions:

1. **What is the configuration source?** A value stored in User/Machine, a `set` command, `$env:`, or a custom block built by a launcher?
2. **Who creates the process?** CMD, PowerShell, Explorer, an IDE, a service, Task Scheduler, or a direct API?
3. **When is the child created?** A child normally gets an environment snapshot **at launch time**, not tracking later parent changes.
4. **Which block does the child receive?** Default inheritance or a custom block supplied via `CreateProcess`/`ProcessStartInfo`/launcher API?
5. **Does the app re-read configuration?** Registry edits or another process changing a variable will not update a running app unless it has explicit logic to do so.

### 21.1. Rules by Shell

- **CMD:** `set "KEY=value"` modifies the current environment; `setlocal` limits batch scope; `setx` deals with future persistent configuration and requires caution.
- **PowerShell:** `$env:KEY` and `Env:` modify the process environment; `[Environment]::GetEnvironmentVariable` distinguishes Process/User/Machine; `Start-Process` and `ProcessStartInfo` control children according to version capabilities.
- **Win32:** `CreateProcessW` inherits the parent's environment by default when `lpEnvironment=NULL`, or takes an explicitly supplied block.
- **When multiple processes run concurrently:** the environment is not a synchronized distributed data structure; for dynamic config changes, applications need explicit APIs/IPC/reload contracts.
- **Security:** guard PATH, avoid command injection via CMD, and never treat the environment as a secret vault.

Once you grasp this model, issues like "set it yet child didn't see it," "edited PATH yet terminal didn't update," and "child changed variable yet parent stayed old" become scenarios you can **explain and verify by process, launcher, timing, and scope**, rather than randomly editing the Registry or rebooting.

### Technical References

- [Microsoft Learn — Environment Variables (Windows)](https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables).
- [Microsoft Learn — CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw).
- [Microsoft Learn — GetEnvironmentStringsW](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-getenvironmentstringsw).
- [Microsoft Learn — SetEnvironmentVariableW](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-setenvironmentvariablew).
- [Microsoft Learn — CreateEnvironmentBlock](https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-createenvironmentblock).
- [Microsoft Learn — WM_SETTINGCHANGE](https://learn.microsoft.com/en-us/windows/win32/winmsg/wm-settingchange).
- [Microsoft Learn — set (Windows command)](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/set_1).
- [Microsoft Learn — setlocal](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal).
- [Microsoft Learn — setx](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setx).
- [Microsoft Learn — about_Environment_Variables (PowerShell)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables).
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process).
- [Microsoft Learn — ProcessStartInfo.EnvironmentVariables](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.environmentvariables).
- [Microsoft Learn — Environment.GetEnvironmentVariable](https://learn.microsoft.com/en-us/dotnet/api/system.environment.getenvironmentvariable).
- [Microsoft Learn — Environment.SetEnvironmentVariable](https://learn.microsoft.com/en-us/dotnet/api/system.environment.setenvironmentvariable).
