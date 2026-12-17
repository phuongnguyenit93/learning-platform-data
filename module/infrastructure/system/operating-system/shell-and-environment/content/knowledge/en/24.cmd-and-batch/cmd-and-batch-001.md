# cmd.exe Sessions and How to Use Command Execution Modes

You open **Command Prompt** on Windows, type `cmd /C "echo hello"`, and the program prints `hello` and then returns to the original window. However, `cmd /K "echo hello"` leaves you in a new CMD session; `cmd /D /C ...` bypasses the AutoRun mechanism when creating a session; and a `.bat` file can execute dozens of commands without the user typing each line. These differences are not UI details: they determine **which process runs the command, which session remains alive, which scope environment variables belong to, and how errors are propagated**.

This lesson belongs to the **CMD and Batch** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Within the scope of learning the command-line environment, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and automation, this lesson focuses on **`cmd.exe` sessions and the modes for invoking it to run commands**. You will practice `/C`, `/K`, `/D`, recognize related options, handle batch files, and understand when to use PowerShell instead of assuming the two shells are equivalent.

> **Principle:** `cmd.exe` is both a Windows program that can be launched as a new process and a **command interpreter**. The same command string can be typed in an interactive session, passed via `/C`, run from `.bat`/`.cmd`, or invoked by another program. **The caller, quoting, environment, and exit method** determine the result.

## 1. CMD, Console, and Windows Terminal Are Not the Same Concept

In the Windows environment:

| Component | Responsibility | Example |
| --- | --- | --- |
| **`cmd.exe`** | Windows shell/command interpreter: parses `&`, `|`, `%VAR%`, and executes internal commands | `dir`, `set`, `echo`, `if`, `for` |
| **Command Prompt** | Common name for the CMD command-typing experience | A window running `cmd.exe` |
| **Windows Terminal** | Terminal emulator managing tabs/panes, rendering, and profiles | One CMD tab, one PowerShell tab |
| **Conhost/console infrastructure** | Console infrastructure used by command-line applications | Console I/O of Windows programs |
| **PowerShell** | A different shell with its own parser, cmdlets, object pipeline, and profiles | `Get-ChildItem`, `$env:PATH` |
| **Batch file** | A text file containing commands for CMD to process according to batch rules | `build.cmd`, `deploy.bat` |

Windows Terminal **does not natively understand** `%PATH%`, `IF ERRORLEVEL`, or `CALL` the way CMD does. It opens a profile and then the shell process inside executes the commands. Two tabs that look alike may be running `cmd.exe`, `powershell.exe`, `pwsh.exe`, WSL, or another program.

### 1.1. Identifying the Current Session

In CMD:

```bat
ver
echo COMSPEC=%COMSPEC%
echo CD=%CD%
```

`ver` shows the system version information according to CMD. `%COMSPEC%` typically points to the configured command interpreter, but it is a **modifiable** environment variable; it is not proof of the process currently displayed. `%CD%` is the current working directory when command extensions support this dynamic value.

If you type `$env:PATH` into CMD, it does **not** have the same meaning as in PowerShell. If you type `echo %PATH%` into PowerShell, `%PATH%` is also not automatically expanded by the PowerShell parser in the CMD way. To compare, run each syntax in **the right shell**.

### 1.2. What Layers of State Does a "CMD Session" Have?

A CMD process has:

- Process environment, such as `PATH`, `TEMP`, and `APP_ENV`;
- Current working directory and current drive according to the Windows/CMD mechanism;
- Command extensions and delayed expansion states;
- Result/exit status of recently executed commands;
- Changes from `set`, `cd`, `pushd`, `setlocal`, and batch scripts;
- Connections of stdin/stdout/stderr to a console, file, pipe, or parent.

Closing a CMD process loses variables **that belong only to that process**. However, written files, other launched programs, or modified persistent configurations **do not automatically roll back** just because the CMD window closes.

## 2. Three Common Usage Patterns: Open Session, `/C`, and `/K`

In an interactive CMD window, a simple command:

```bat
echo Hello CMD
```

is processed in **the currently open session** and returns the prompt upon completion.

You can also spawn **a child CMD** from the current CMD:

```bat
cmd /C "echo Hello from a child"
```

or:

```bat
cmd /K "echo Hello from a nested session"
```

| Invocation | Main behavior | When to use |
| --- | --- | --- |
| `cmd` | Creates a new CMD session with interactive input using the existing connection | Testing environment/command changes separately |
| `cmd /C command` | Executes the command and then **terminates the child CMD process** | Automation, a single command, or a command chain |
| `cmd /K command` | Executes the command and then **keeps the new CMD session active** | Debugging or continuing to type commands |
| `cmd /D /C command` | Bypasses AutoRun in the new CMD, runs the command, and exits | Reducing dependence on startup config |
| `cmd /D /K command` | Bypasses AutoRun, runs the command, and keeps the CMD | Debugging session with less AutoRun dependency |

`/C` and `/K` are **parameters of the `cmd.exe` executable**. Use them with Windows CMD; do not pass `/K` to `pwsh` expecting PowerShell to have the same syntax.

### 2.1. Observing `/C`

```bat
echo BEFORE
cmd /D /C "echo INSIDE CHILD"
echo AFTER
```

Typical output:

```text
BEFORE
INSIDE CHILD
AFTER
```

The child CMD runs the command and terminates; the parent CMD continues to the next line. `/D` in the example excludes AutoRun from the child CMD to make the demonstration more reproducible. A statement like `cmd /C "echo ..."` does not guarantee that every external command invoked inside has zero side effects; `echo` is simply a safe example.

### 2.2. Observing `/K`

```bat
cmd /D /K "echo NESTED CMD STARTED"
```

After printing the greeting line, the new CMD **does not exit automatically**; you continue typing commands in the child session. To return to the parent CMD:

```bat
exit
```

If the parent is PowerShell, `exit` in the child CMD only terminates the **child CMD**, returning control to the parent PowerShell. Do not use `cmd /K` in a CI job that lacks a mechanism to provide input/exit cleanly, because the job may **hang indefinitely**.

### 2.3. `/K` Does Not Necessarily Open a New Graphical Window

If you run `cmd /K` from the current terminal, the child CMD usually shares **the same console/terminal connection**. `/K` specifies the interpreter lifecycle, **not a command forcing Windows to open a separate window**. Opening a separate tab/window belongs to the launcher or tools such as `start` and Windows Terminal profiles.

## 3. Parent and Child Processes: Where Does the Environment Change?

Suppose the parent CMD window runs:

```bat
set "DEMO_LEVEL=parent"
echo Parent=%DEMO_LEVEL%
cmd /D /C "set DEMO_LEVEL"
```

The child normally receives `DEMO_LEVEL=parent` through a copy of the environment at creation time. However, if the child modifies the variable itself, the parent does not change automatically:

```bat
set "DEMO_LEVEL=parent"
cmd /D /C "set DEMO_LEVEL=child & set DEMO_LEVEL"
echo Parent after child=%DEMO_LEVEL%
```

The child CMD usually prints `DEMO_LEVEL=child`, while the parent CMD prints `parent`.

**Why use `set DEMO_LEVEL` instead of `echo %DEMO_LEVEL%` in the second part?** When CMD processes a line containing multiple commands, `%VAR%` may be expanded **before the `set` command on the same line runs**. Using `set DEMO_LEVEL` to read state at execution time avoids misinterpreting the test.

### 3.1. Process Variables Are Not Persistent User/Machine Variables

- `set "DEMO_LEVEL=parent"`: changes the environment of the **current CMD**, and children created later typically inherit it.
- `setx DEMO_LEVEL value`: writes persistent environment via the `setx` mechanism, **without** immediately updating the current CMD.
- Modifying User/Machine environment in Windows Settings/Registry: affects the configuration source for appropriate processes/sessions **later**, without turning every existing process into the same value.

Do not use `setx PATH ...` to "quick-fix" a child CMD that is missing a tool. It can overwrite/truncate/duplicate the persistent PATH and still does not update the current process.

### 3.2. What State Does a Child CMD Inherit?

A child typically inherits the environment (unless the launcher supplies a different block), but **not every state of the parent is passed through the same mechanism**. For example, console configurations, current directories, drive mappings, code pages, and command processor options may depend on process creation APIs, sessions, platforms, and launchers.

**Do not assume** that opening a new tab in Windows Terminal from the same CMD A window will inherit `set` changes from A: the tab may have the **Windows Terminal app** as its parent, not CMD A.

## 4. `/C`: Run a Command and Return Its Exit Code to the Caller

`cmd /C` is appropriate when the caller only needs to execute a command and know the result. In CMD:

```bat
cmd /D /C "echo Task completed"
echo Last command status=%ERRORLEVEL%
```

After a successful `echo` command, `%ERRORLEVEL%` usually reflects the status maintained by the command interpreter. To demonstrate a **deterministic** non-zero code, use the `exit /B` builtin inside the child CMD:

```bat
cmd /D /C "exit /B 7"
echo Child status=%ERRORLEVEL%
```

With the syntax above, the child CMD typically returns status `7` while the parent CMD remains active. `/C` does not mean the status is always `0`: the result may reflect the failure of an internal command or an invoked program.

### 4.1. When PowerShell Calls CMD

In PowerShell:

```powershell
cmd.exe /D /C 'exit /B 7'
$LASTEXITCODE
```

`$LASTEXITCODE` typically records the exit code of the **native executable `cmd.exe`** that PowerShell just invoked. Unlike PowerShell's `$?` (the most recent Boolean success/failure status according to PowerShell semantics), you should not mix the two variables or read `$LASTEXITCODE` after another native command has run.

### 4.2. Do Not Confuse a Shell Wrapper's Code with Business Status

If a command inside `cmd /C` swallows errors, prints "success", and does not return an appropriate status, the caller cannot infer the business outcome from a line of text. Batch design should propagate error codes according to contract:

```bat
@echo off
rem illustrates a batch file returning an input error
echo ERROR: invalid input 1>&2
exit /B 2
```

`exit /B` in a batch file terminates the current batch according to CMD rules and returns the code to the caller. Using `exit` **without `/B`** may terminate the **entire CMD session**, even when the batch was called from a window that needs to stay open.

## 5. `/K`: Keep the Environment for Post-Execution Debugging

`cmd /K` is useful when you need to run an initialization step and then inspect interactively:

```bat
cmd /D /K "set DEMO_STAGE=debug & echo Debug CMD ready"
```

In the new session, try:

```bat
echo DEMO_STAGE=%DEMO_STAGE%
cd
set DEMO_STAGE
```

And then `exit` to return to the parent.

### 5.1. Why Can `/K` Cause Automation Incidents?

- The process does not exit automatically after the command.
- The worker may keep waiting for input from the console/pipe.
- A parent waiting for the child to exit may wait indefinitely.
- Variables and the working directory stay alive simply because the session has not ended.
- If a script passes a secret on the command line and keeps `/K`, the window may expose state unnecessarily.

**Rule:** Use `/C` for **run-and-exit** jobs. Only use `/K` in **interactive debugging workflows with a human managing the session** or with an explicit exit contract.

### 5.2. Knowing Where You Are in Nested CMDs

Nesting `cmd /K` multiple times can make a user think `exit` closed the terminal, when in fact it only returned to the parent CMD. Use easily recognizable notes/labels in demo environments and exit level by level; do not blindly run `exit` multiple times in a terminal holding unsaved work.

## 6. `/D`: Bypass the Command Processor's AutoRun Mechanism

On Windows, CMD can automatically execute **AutoRun commands** configured for the Command Processor in the Registry when `cmd.exe` starts under applicable conditions. These commands can:

- Set environment variables or modify `PATH`;
- Change the current directory;
- Print a banner or notice to stdout;
- Run personal plugins/scripts;
- Cause delays if connecting to the network or waiting for input;
- Cause remote/CI commands to receive unexpected output.

`cmd /D` instructs **disabling AutoRun processing for the new CMD instance**:

```bat
cmd /D /C "echo AutoRun disabled for this child"
```

Note: `/D` does not mean a completely clean environment. CMD can still **inherit** variables previously modified by the parent; it only bypasses a startup mechanism of the Command Processor itself.

### 6.1. Comparing With and Without `/D`

Read-only example in CMD:

```bat
cmd /C "echo normal child"
cmd /D /C "echo child without AutoRun"
```

If the two runs differ in banner, directory, or variables, AutoRun is a hypothesis worth checking. However, it is **not sufficient** to conclude it is the sole cause: the launcher, invoked scripts, or parent environment can also alter the result.

### 6.2. Viewing AutoRun Configuration Without Editing the Registry

If reading the Windows Registry is permitted, the relevant AutoRun values are typically located under:

```bat
reg query "HKCU\Software\Microsoft\Command Processor" /v AutoRun
reg query "HKLM\Software\Microsoft\Command Processor" /v AutoRun
```

If the key/value does not exist or permission is denied, the command may return an error; that alone does not prove CMD is malfunctioning. **Do not use `reg add` or `reg delete`** during initial diagnostics.

### 6.3. Why `/D` Is Useful for Scripts but Is Not a Sandbox

`/D` helps reduce the impact of AutoRun on a child CMD, especially when you want machine-readable output without a banner. It does **not**:

- Clear `PATH` and inherited variables;
- Disable all untrusted executables on `PATH`;
- Prevent executed commands from writing files or accessing the network;
- Isolate privileges from the Windows account;
- Remove logic inside a batch file invoked by `/C`;
- Protect against tools that have been replaced on the filesystem.

Use `/D` as a **startup-dependency reduction measure**, not as a replacement for controlling executables, permissions, and inputs.

## 7. Common `cmd.exe` Switches

You can view the help on the exact Windows version:

```bat
cmd /?
```

Common options:

| Switch | Main effect | Notes |
| --- | --- | --- |
| `/C` | Runs command and exits | Suitable for automation |
| `/K` | Runs command and keeps session | Can cause CI to hang |
| `/D` | Disables AutoRun for the new CMD | Does not clear inherited environment |
| `/S` | Adjusts quote handling rules around the command string with `/C`/`/K` | Easy to get wrong with nested quoting |
| `/Q` | Turns off command echo in the new session | Does not automatically hide program stdout |
| `/E:ON` / `/E:OFF` | Enables/disables **command extensions** per CMD mechanism | Affects several builtins |
| `/V:ON` / `/V:OFF` | Enables/disables **delayed environment variable expansion** | `!VAR!`, watch out for data containing `!` |
| `/F:ON` / `/F:OFF` | Controls file/directory name completion in the console | Mainly related to interactive input experience |
| `/A` / `/U` | Selects internal command output format to pipe/file per CMD mechanism | Can affect encoding; does not apply to all external executables |

**Not every option relates to "running a single command" mode.** For this lesson, `/C`, `/K`, and `/D` are the main axis; the other options explain why parsers/outputs/sessions may differ.

### 7.1. Command Extensions: `/E:ON` Does Not Enable PowerShell Features

```bat
cmd /D /E:ON /C "echo Command extensions enabled"
```

Command extensions affect the behavior of certain builtins such as `IF`, `FOR`, `SET`, and `CD`, according to the documentation for the CMD version in use. It does not turn CMD into Bash, does not create PowerShell cmdlets, and does not add `$env:VAR`.

In many modern Windows versions extensions are enabled by default, though they can be altered by switches or configuration. If a batch requires an extensions feature, **select/verify the target environment** instead of testing only on the author's machine.

### 7.2. Delayed Expansion: `/V:ON` and `!VAR!`

```bat
cmd /D /V:ON /C "set DEMO_FLAG=ready & echo !DEMO_FLAG!"
```

If no other parser layer modifies the string, the child CMD reads `!DEMO_FLAG!` via **delayed expansion** and usually prints `ready`. Run this command line in **CMD**; when invoked from PowerShell, PowerShell's quoting/argument passing is another layer to consider.

Enabling `/V:ON` is not a magic fix for "all wrong variable expansions": it causes `!` characters in input content to be processed specially. With filenames or user data containing `!`, choose a safe strategy for the context.

### 7.3. `/Q` Does Not Turn Off Application Output

```bat
cmd /D /Q /C "echo Visible output"
```

`/Q` affects **command echo** mode; it does not make your `echo` command silent. Command output can still appear on stdout; to suppress data output, change the program logic or redirect the appropriate stream.

### 7.4. `/A`, `/U`, and Output Encoding

```bat
rem Illustrative example, may create a file if executed:
rem cmd /D /U /C "echo Hello" > output.txt
```

`/U` selects Unicode format for **internal commands** output when redirected to a pipe/file, typically described as UTF-16 little-endian on Windows; `/A` selects ANSI correspondingly. External commands and code page environments may behave differently.

Do not assume adding `/U` alone will make every child executable output UTF-8 or fix all batch encoding bugs. For JSON/CSV or protocols with a fixed encoding, verify the encoding of both the **data-producing program** and the downstream parser.

## 8. `cmd /C` Quoting: There Are at Least Two Parsing Passes

A string like:

```bat
cmd /D /C "echo one & echo two"
```

is read by the **parent** shell first, and then the child CMD receives the command string to parse. The same characters `"`, `&`, `^`, `%`, `!`, `|`, `<`, `>`, and parentheses can carry different meanings depending on **which parser is currently processing them**.

### 8.1. `&` and `&&` Are Two Different Mechanisms

```bat
cmd /D /C "echo first & echo second"
```

`&` chains two commands in order without requiring the first command to succeed.

```bat
cmd /D /C "echo first && echo second"
```

`&&` only executes the right side if the left side has a success status according to CMD rules.

For failures:

```bat
cmd /D /C "exit /B 4"
echo Child exit code=%ERRORLEVEL%
```

To chain commands **depending on exit code** in the parent CMD, carefully note the difference between `&`, `&&`, `||`, and `IF ERRORLEVEL`. Do not equate them with operators in PowerShell 5.1, which does not have the same syntax set.

### 8.2. `/S` and Nested Quotes

CMD has special rules for handling quotes around the command string following `/C`/`/K`; `/S` affects the rule for stripping/keeping quotes at that layer. A common example is **running an executable whose path contains spaces**:

```bat
rem ILLUSTRATIVE SYNTAX ONLY; file does not necessarily exist:
rem cmd /D /C ""C:\Program Files\Example\tool.exe" --version"
```

The outer quotes for `cmd /C` and the quotes protecting the executable path **do not perform the same job**. In multi-level situations like CMD → PowerShell → program, quote/escape rules may need verification on the actual shell and version.

**Do not use `/S` as a universal trick in place of proper quoting.** Read `cmd /?` on the target system and test with safe arguments; whenever possible, invoke executables by explicit path via a process API instead of building a command string from user input.

### 8.3. PowerShell Passing a Command String to CMD

In PowerShell:

```powershell
cmd.exe /D /C 'echo first & echo second'
```

Here the single-quoted string is a **PowerShell string token**, and then the child CMD interprets `&` inside it. If you omit PowerShell's quotes, `&` may be processed or rejected as an error by PowerShell's parser before CMD receives the string.

Between Windows PowerShell 5.1 and PowerShell 7, how **native arguments** with embedded quotes are passed has differences that should be tested in the actual version. Do not treat a complex nested quoting pattern that works in PowerShell 7 as proof that it works identically in older versions.

## 9. CMD Metacharacters and Safe Automation Goals

Key characters:

| Character | Common role in CMD | Notes |
| --- | --- | --- |
| `&` | Chains commands regardless of success | Input containing `&` can be turned into a command |
| `&&` | Runs next command if previous status succeeded | Requires clear error codes |
| `||` | Runs next command if previous status failed | Does not replace explicit stateful error handling |
| `|` | Pipes stdout of left command to right | Process/stage status follows CMD rules |
| `>`, `>>` | Redirects stdout to file | Can overwrite or append |
| `2>`, `2>&1` | Redirects stderr and merges streams | Redirection order matters |
| `<` | Redirects stdin from file | Not a less-than operator when unescaped |
| `^` | Escapes many special characters or continues lines in CMD | Across multiple parser layers may need multiple escapes |
| `%NAME%` | Expands environment variable per CMD rules | Expansion timing may precede command execution |
| `!NAME!` | Delayed expansion when enabled | Watch out for `!` in data |
| `(`, `)` | Groups commands and conditional blocks | Frequently interacts with early expansion |
| `"` | Quotes arguments/paths in many situations | CMD quoting is not identical to POSIX sh |

### 9.1. Do Not Concatenate Untrusted Input into a Command String

**Unsafe** example if `userInput` comes from a user:

```powershell
# DO NOT execute this pattern with unverified input:
# cmd.exe /C "echo $userInput"
```

If the data contains CMD metacharacters, it can be interpreted as syntax instead of text. Even enclosing it in quotes is not enough to handle every expansion (`%`, `!`) and escaping layer.

Prefer:

- Using process creation APIs with a **specific executable** and structured arguments, rather than building commands via `cmd /C`;
- Using CMD only if you genuinely need CMD builtins or batch syntax;
- Separating data inputs from program-constructed commands;
- For shell commands requiring dynamic values, using strict validation, least privilege, and special-character testing;
- Not using `eval`/`Invoke-Expression` or arbitrary string concatenation just to avoid handling quoting.

### 9.2. Example of Escaping a Literal Ampersand

When using CMD directly:

```bat
echo A ^& B
```

usually prints `A & B` because `^&` is interpreted by CMD as a literal ampersand. If the command passes through **a parent CMD and a child CMD**, the number of escape layers can increase; do not extrapolate from a single simple line to nested quotes without testing.

## 10. When Do You Need `cmd /C` vs. Calling an Executable Directly?

Many programs can be launched **directly**, without a CMD layer:

```powershell
# In PowerShell, if a trusted executable is already on PATH:
git --version
```

However, some operations are **internal commands** of CMD:

```bat
dir
set
if
for
call
```

These builtins are parsed or executed by CMD; they **do not necessarily have a standalone `dir.exe` or `set.exe`** for another process to invoke via API.

### 10.1. Comparing Execution Approaches

| Goal | Usually suitable | Reason |
| --- | --- | --- |
| Run a trusted program `tool.exe` | Call executable directly | No extra CMD parser layer needed |
| Perform `dir` or `set` from another program | `cmd.exe /D /C "... "` if CMD is truly needed | Builtins belong to CMD |
| Run batch script `build.cmd` | CMD or Windows batch mechanism | Interpreter must understand batch grammar |
| Type manually and keep context for debugging | Interactive CMD or `/K` | A human actively terminates it |
| Run a CI job and exit | `/C`, use exit code | Does not hang waiting for a prompt |
| Run bulk system operations with dedicated parsers | Prefer tool/language APIs if available | Reduces escaping/code injection bugs |

### 10.2. Do Not Assume `cmd /C` Makes Commands Run "Just Like the Terminal"

`cmd /C` simply creates a child CMD with the given options. It may differ from a personal terminal because:

- AutoRun is enabled or disabled;
- The parent provides a different environment;
- The current directory differs;
- The user/Windows token differs;
- There is no interactive console/TTY;
- The code page and encoding differ;
- The CMD parser differs from PowerShell/Bash parsers;
- `PATH` resolves executables differently.

For automation, set environment and paths **explicitly**, rather than using "it worked when I typed it in my terminal" as proof.

## 11. `PATH`, `PATHEXT`, and How CMD Finds Programs

When you type a program name without an absolute path, CMD has a mechanism to locate internal commands or executables based on `PATH`, the current directory, and related rules.

### 11.1. Values to Inspect

```bat
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
where.exe git
where.exe python
```

`PATH` typically separates directories with `;` on Windows; `PATHEXT` is the list of extensions used in certain executable lookups when a name is typed without an extension. `where.exe` is a separate program that may return nonzero if no file is found.

**Do not publish the full `PATH` in public logs/tickets** if it contains internal paths or sensitive usernames. During real troubleshooting, record only authorized entries.

### 11.2. Internal Commands Are Not Necessarily Files on `PATH`

```bat
dir
echo Hello
set DEMO_FLAG
```

`dir`, `echo`, and `set` are commands directly supported by CMD. Do not infer that `where.exe dir` must return a result in order for `dir` to run.

Conversely, `git` or `python` may reside in different directories depending on `PATH`. Success when typing a bare name **does not prove the executable is the expected version or publisher**.

### 11.3. Current Directory and Safety Concerns

CMD has lookup rules that may check the current directory differently from PowerShell. If a project places an executable with the same name as a system tool in the current directory, typing the bare name can pick the wrong one.

For critical jobs:

- Use explicit executable paths when the environment allows;
- Verify the source/version/permission state of the program;
- Do not prepend directories writable by others to `PATH`;
- Do not add `.` to `PATH` just for "typing convenience";
- Separate toolchain management from personal profiles.

### 11.4. `setx` Is Not the First Choice for Fixing `PATH`

```bat
rem DO NOT run the following example as a quick fix:
rem setx PATH "C:\Tools;%PATH%"
```

This command can drop entries, change ordering, or write unwanted values to persistent `PATH`. It also does not immediately update the current CMD's environment. If a job needs a tool for a single run, prefer modifying the **Process** scope or the job's toolchain configuration.

## 12. Directories and Drives in a CMD Session

CMD works with Windows paths. Some basic commands:

```bat
cd
cd ..
dir
```

`cd` without arguments normally prints the current directory. `cd ..` moves up one level per CMD semantics; `dir` lists the directory.

### 12.1. `cd` and `cd /D`

In CMD:

```bat
rem Illustrative only when the target directory actually exists:
rem cd "D:\Work\Project"
rem cd /D "D:\Work\Project"
```

`cd` without `/D` may change the current directory **of another drive** without switching the active drive, under CMD's per-drive current directory mechanism. `cd /D` changes both the current directory and the active drive.

If a script needs to access files in another directory, consider **full paths** rather than relying on whichever drive the user happens to be on.

### 12.2. Using `pushd`/`popd` for Temporary Operations

```bat
rem Use in a batch file on a machine with a real demo directory:
rem pushd "C:\Work\Demo"
rem dir
rem popd
```

`pushd` pushes the current directory onto a stack and switches; `popd` restores from the stack. Some behavior with UNC paths also depends on command extensions and temporary mappings. A batch file should handle `pushd` errors and ensure cleanup if a branch fails.

### 12.3. UNC Paths and Working Directories

A UNC path has the form:

```text
\\server\share\project
```

CMD has limitations/quirks with UNC as the **current directory**. A common workaround where permitted is `pushd` on a UNC path per CMD capabilities, though it can create a temporary drive mapping; never create mappings or access production shares just to test an example.

When calling applications with UNC paths, verify that the program supports UNC, access permissions, quoting, and appropriate credentials.

### 12.4. Directory Changes in a Child Do Not Pull the Parent Along

```bat
echo Parent directory before=%CD%
cmd /D /C "cd"
echo Parent directory after=%CD%
```

The two parent values remain unchanged when the child only inspects the directory. If the child runs `cd`, the parent **does not automatically change its current directory** either. However, a batch executed inside the **same CMD process** can change that session's directory if restoration is not properly organized.

## 13. `.bat` and `.cmd` Batch Files: Commands Running in One Interpreter

A batch file is text containing commands processed by CMD. Two common extensions are `.bat` and `.cmd`. Both use CMD syntax, though there are historical/error-handling detail differences depending on environment; for basic goals, it is more important to define **the interpreter, invocation method, and exit code contract** than to pick an extension by preference.

### 13.1. A Minimal Batch Script

```bat
@echo off
echo Start example
echo Working directory=%CD%
echo End example
```

If saved to a file `hello.cmd`, in CMD you can invoke it via an appropriate path:

```bat
rem Example when the file actually exists:
rem call ".\hello.cmd"
```

`@echo off` generally disables printing every batch command line before execution; `@` suppresses printing the `echo off` line itself. It does **not** silence `echo Start example`.

### 13.2. Why Do Batch Files Need `@echo off`?

By default, depending on CMD's echo mode, a batch file can print **the command line itself before running it**, not just its output. For scripts emitting CSV/JSON to another program, this causes noise.

However, `@echo off` does not suppress program output and does not hide secrets accidentally printed by `echo`/other tools. Do not rely on it as a security mechanism.

### 13.3. Batch Arguments

A file `report.cmd` can read positional arguments:

```bat
@echo off
setlocal

echo Script path=%~f0
echo First argument=%~1
echo All arguments=%*

endlocal
```

`%0` relates to the batch name/invocation; `%1` is the first argument, and `%*` represents the argument string according to batch semantics. Modifiers like `%~f0` or `%~dp0` are **batch parameter expansions**, not ordinary environment variables.

**Warning:** If arguments come from users or contain `&`, `|`, `%`, `!`, control characters, or quotes, do not arbitrarily print/concatenate them into command strings. Stripping quotes via `%~1` does not automatically sanitize data.

## 14. `%~dp0`: Finding the Directory Containing the Batch File

A script is often run from a directory different from where it is stored. In batch, `%~dp0` is a modifier for parameter `%0`, typically representing **the drive and path of the running batch file**.

```bat
@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
echo Script directory=%SCRIPT_DIR%

rem Illustrates only a file placed next to the batch:
rem if exist "%SCRIPT_DIR%config\settings.ini" echo Config found

endlocal
```

`%~dp0` usually has a trailing `\` when the directory is resolved. It does not verify that the config file exists, check permissions, or resolve every symlink/special-path case.

### 14.1. `%CD%` Is Not Synonymous with `%~dp0`

| Expression | Meaning |
| --- | --- |
| `%CD%` | Current working directory of CMD via the dynamic environment variable mechanism |
| `%0` | Argument representing how the batch was invoked |
| `%~f0` | Full path form derived from batch parameter `%0` |
| `%~dp0` | Drive and directory portion of batch parameter `%0` |
| `%1` | First argument to the batch |
| `%~1` | First argument after stripping outer quote pairs per modifier |

### 14.2. Avoid Reflexively Using `cd /D "%~dp0"`

Some batches automatically run:

```bat
rem Affects CMD's current directory:
rem cd /D "%~dp0"
```

This can be helpful when a tool requires running from a specific directory, but it can also alter relative paths, output locations, or the caller's context. If needed, state the impact explicitly and use `pushd`/`popd` with error handling; in many cases you only need **full data paths** built from `%~dp0`.

## 15. `CALL`: Returning to the Parent Batch and Calling Subroutines

In CMD, one batch file can invoke another batch file. However, **calling one batch from another without `CALL`** can transfer control to the second batch without **returning** to the next line of the first batch.

### 15.1. Parent and Child File Model

Suppose `parent.cmd`:

```bat
@echo off
echo Parent before

call ".\child.cmd"

echo Parent after
exit /B 0
```

and `child.cmd`:

```bat
@echo off
echo Child running
exit /B 0
```

When both files reside in the appropriate directory, the parent can print in order:

```text
Parent before
Child running
Parent after
```

`CALL` does something crucial: after `child.cmd` finishes, CMD resumes processing the parent batch. If in `parent.cmd` you simply write `".\child.cmd"` without `call`, batch chaining behavior differs and `Parent after` may **not run**.

### 15.2. What If the Child Is Invoked via `cmd /C`?

```bat
@echo off
echo Parent before

cmd /D /C "call .\child.cmd"

echo Parent after
```

Here the parent waits for a **child CMD process** created by `cmd /C`, then continues. Using a child CMD differs from `CALL` in the **same CMD process**:

| Invocation | Process and environment | Ability to return to parent |
| --- | --- | --- |
| `call ".\child.cmd"` | Usually runs in the same CMD interpreter context | Returns to caller batch after child batch completes |
| `".\child.cmd"` from another batch, without `call` | Transfers batch processing per CMD rules | Next line of parent is not guaranteed to run |
| `cmd /D /C "call .\child.cmd"` | Child CMD process, separate environment | Child process exits and parent continues |
| `start ...` | Launcher creates a separate process per options | Does not wait by default like `CALL` |

### 15.3. `CALL` Is Also Used with Labels Inside a Batch File

With appropriate command extensions:

```bat
@echo off
setlocal EnableExtensions

echo Main begins
call :SayHello
echo Main resumes
exit /B 0

:SayHello
echo Hello from subroutine
exit /B 0
```

`CALL :SayHello` invokes a label as a subroutine within **the same batch**; `EXIT /B` returns to the caller or leaves the batch depending on context. If using `goto :eof` as a return point, understand command extensions and the active batch semantics.

### 15.4. Do Not Use `CALL` to Process Untrusted Input

`CALL` can trigger **an extra pass of variable expansion and parsing** in certain cases. With arguments containing `%`, `^`, `!`, or metacharacters, "adding `call` to make it work" can turn text into unintended commands. Use `CALL` for **structured batch control flow**, not as an automatic user-string escaping tool.

## 16. `EXIT` and `EXIT /B`: Two Different Termination Levels

In CMD:

```bat
exit
```

usually terminates the **current CMD process**. If a user types `exit` in CMD managed by Windows Terminal, the CMD shell ends and the tab may close or display a status according to Terminal settings.

In a batch file:

```bat
exit /B 5
```

usually terminates the current batch/subroutine with code `5` without necessarily closing the **entire interactive CMD** that called it.

### 16.1. Distinguishing Three Situations

| Situation | Expected result |
| --- | --- |
| User types `exit` in interactive CMD | Terminates current CMD process |
| Batch runs `exit /B N` | Leaves batch or subroutine, passing code N per context |
| `cmd /D /C "exit /B N"` | Child CMD exits with code N, parent stays alive |
| `cmd /D /K "exit"` | Child CMD may end immediately; `/K` does not stop `exit` from terminating the session |
| Batch runs `exit` without `/B` | May terminate the entire CMD interpreter, affecting caller |

### 16.2. Contract-Based Status Return Pattern

```bat
@echo off
setlocal

if "%~1"=="" (
    echo ERROR: missing argument 1>&2
    exit /B 2
)

echo Argument was provided
exit /B 0
```

Suppose this is saved in `check.cmd`; when a caller runs `cmd /D /C "call check.cmd"`, the returned code can decide the next step. If `%~1` contains special data, safe validation/quoting design is still needed; the example only illustrates **branching and exit codes**.

### 16.3. `EXIT /B` Does Not Stop Any Windows Service or Arbitrary Process

It is a **CMD/batch control flow mechanism**, not a signal request like Unix `kill` and not a replacement for `Stop-Process` or the Service Control Manager. Do not take batch syntax, apply it to a PowerShell script, and expect the same lifecycle.

## 17. `SETLOCAL`/`ENDLOCAL`: Scoping Environment Changes in Batch

A batch file may need to set temporary variables without leaving them behind in the caller CMD:

```bat
@echo off
setlocal

set "DEMO_MODE=inside-batch"
echo Inside=%DEMO_MODE%

endlocal
```

`SETLOCAL` creates a local scope for environment changes per CMD rules; `ENDLOCAL` ends that scope. This pattern helps keep a batch from polluting the calling session's environment.

### 17.1. `SETLOCAL` Does Not Roll Back All Side Effects

It does not automatically:

- Delete files created by the batch;
- Undo network commands or API requests;
- Stop launched child processes;
- Roll back User/Machine Registry entries modified by other tools;
- Restore all application UI/console states.

Therefore, `SETLOCAL` is not a sandbox. Wrapping a change inside `SETLOCAL` in a batch only protects **part of the environment state**; it does not render impactful commands harmless.

### 17.2. Enabling Extensions/Delayed Expansion Within Batch Scope

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "DEMO_VALUE=safe"
echo Value=%DEMO_VALUE%

endlocal
```

`EnableExtensions` turns on appropriate command extensions; `DisableDelayedExpansion` helps avoid processing `!` characters in data when delayed expansion is unnecessary. If `!VAR!` is needed inside a block, enable delayed expansion only for the **code section that truly needs it**, while defining how data containing `!` is preserved.

### 17.3. Batch Scope Differs from a Child Process

Both patterns can prevent modifying the parent CMD, though via different mechanisms:

- `SETLOCAL`: modifies the environment within the batch scope of the **current CMD interpreter** and restores it when the scope ends.
- `cmd /D /C batch.cmd`: creates a **new CMD process** with its own environment from the start.

Choose the mechanism by goal: if the script only needs to **return to the parent batch**, `CALL` and `SETLOCAL` are usually suitable; if the caller wants full CMD process isolation and an exit code, `/C` is usually clearer.

## 18. `ERRORLEVEL`: Status Code, Not Just Text on Screen

In CMD, many commands set a status code checked by `IF ERRORLEVEL` or the dynamic value `%ERRORLEVEL%` in environments with command extensions.

Safe example:

```bat
cmd /D /C "exit /B 7"
echo Status=%ERRORLEVEL%
```

**Read it immediately** after the relevant command; running an additional command can alter the status. Do not treat an `echo ERROR` line as proper error reporting if the batch still returns `0` to the caller.

### 18.1. `IF ERRORLEVEL N` Is Not Equality with N

A batch pattern:

```bat
@echo off
where.exe git >nul 2>nul

if errorlevel 1 (
    echo ERROR: git not found 1>&2
    exit /B 127
)

echo git is available
exit /B 0
```

`IF ERRORLEVEL 1` tests whether **status is greater than or equal to 1** per CMD semantics, not exactly equal to `1`. In the example, any positive status is treated as not found or check failed; production code may need finer-grained error classification.

### 18.2. Checking Status at the Right Time in a Batch Block

```bat
@echo off
setlocal EnableDelayedExpansion

(
    cmd /D /C "exit /B 7"
    echo Status inside block=!ERRORLEVEL!
)

endlocal
```

When delayed expansion is enabled, `!ERRORLEVEL!` is read closer to command execution time inside the block. If `%ERRORLEVEL%` is used inside **a parenthesized block**, it may already have been expanded when the block was parsed before `cmd /C` ran.

### 18.3. Do Not Arbitrarily Define an Environment Variable Named `ERRORLEVEL`

With command extensions, `%ERRORLEVEL%` is normally a **dynamic pseudo-variable** if no real environment variable of the same name exists. If you set `set ERRORLEVEL=...`, expansion of `%ERRORLEVEL%` can be shadowed by that environment variable.

Do not treat a string printed by `echo %ERRORLEVEL%` as absolute proof when the environment has been modified without control. For batches requiring strict error control, use `IF ERRORLEVEL` and design status propagation to the parent explicitly.

## 19. Chaining Commands by Status: `&`, `&&`, `||`

| CMD operator | When does the next command run? | Situation |
| --- | --- | --- |
| `&` | In order, regardless of whether previous command succeeded | Two independent operations |
| `&&` | When previous command has a success status | Run next step only if previous completed |
| `||` | When previous command failed per CMD rules | Fallback or error notice |

Example:

```bat
cmd /D /C "echo first & echo second"
cmd /D /C "echo first && echo second"
```

With an intentional error:

```bat
cmd /D /C "exit /B 7"
if errorlevel 1 echo Child failed
```

For error handling in **large batches**, do not rely solely on a complex `&&`/`||` chain. When there are multiple steps, save the status and use explicit `IF`, labels, or subroutines to avoid swallowing errors.

### 19.1. Do Not Apply Bash or PowerShell Syntax to CMD

- Bash has `$?` and `set -o pipefail`.
- PowerShell has Boolean `$?` and `$LASTEXITCODE` for native commands.
- CMD has `ERRORLEVEL`, `IF ERRORLEVEL`, and command chaining per the CMD parser.

From the same underlying exit code, all three shells can **interpret and propagate results** differently when nested across levels. Specify the exact interpreter and verify on the real runtime.

## 20. I/O Streams When Invoking `cmd /C`

Every CMD process has stdin, stdout, and stderr. In an interactive window they usually connect to the console; when CMD is invoked by CI, another program, or via a pipe, the file descriptors may point to files/pipes instead of the screen.

### 20.1. Stdout and Stderr Are Not One Stream

```bat
cmd /D /C "echo stdout message & echo stderr message 1>&2"
```

`echo stdout message` normally writes to stdout, while `1>&2` redirects stdout of `echo stderr message` to stderr. A user may see both lines on the same screen, but at the process level, the caller can redirect them separately.

### 20.2. Redirecting from the Caller to Files

```bat
rem Example may OVERWRITE two files if run; use only in a test location:
rem cmd /D /C "echo OUT & echo ERR 1>&2" > output.txt 2> error.txt
```

`>` writes/overwrites stdout to a file; `2>` redirects stderr. `>>` appends to an existing file. Choose test files in a directory with appropriate permissions, never filenames holding important data.

### 20.3. Redirection Order Matters

```bat
rem Illustrative only; do not run if files contain real data:
rem some.exe > output.log 2>&1
rem some.exe 2>&1 > output.log
```

In the first pattern, stdout goes to the file, and stderr is redirected to **stdout's current destination** (the file). In the second pattern, stderr is attached to stdout **before stdout is changed to the file**, so it can still go to the old console/pipe. Do not treat the two lines as equivalent.

### 20.4. `NUL`: Only Use When You Truly Want to Discard Output

```bat
where.exe git >nul 2>nul
if errorlevel 1 echo Git unavailable or lookup failed
```

`NUL` is a special device used to discard output data in Windows. In scripts, this pattern is suitable when you only care about the **error code** of a command lookup.

**Do not use `2>nul` to hide errors while debugging.** During investigation, re-run the command with stderr visible or written to an authorized log.

## 21. Pipeline `|` in CMD and Exit Code Propagation Limits

```bat
cmd /D /C "echo ready | findstr /C:ready"
```

Output of `echo ready` is passed to stdin of `findstr` through the pipeline. The two parts may run in separate command processors/processes per CMD's mechanism, especially when internal commands appear on either side of the pipe.

### 21.1. Do Not Expect `SET` in a Pipeline to Modify the Parent CMD

```bat
rem Illustrative example; do not use a pipeline to change parent variables:
rem set DEMO_FLAG=one | findstr /C:one
```

Environment variables changed in a pipeline process/stage do not automatically propagate back into the parent CMD. If a script needs to store state for a later step, use appropriate batch syntax **outside the pipeline**, or design an explicit input/output protocol.

### 21.2. CMD Does Not Have Bash's `pipefail` by Default

When a stage in a pipeline fails, the completion code observed by the caller **does not automatically aggregate all stage failures**. Do not use a single pipeline result as proof that every command succeeded.

If a critical workflow must know each stage's status, use intermediate files/pipes or design separate steps whose **error codes are collected and verified**. Do not copy Bash's `set -o pipefail` into CMD expecting it to work.

### 21.3. `FINDSTR` Can Return Nonzero When There Is No Match

```bat
echo hello | findstr /C:world
echo Status=%ERRORLEVEL%
```

`findstr` normally returns nonzero when it finds no matching string per the tool's rules. This can be a normal **"no match"** result, not necessarily a broken pipeline. Application goals determine whether "no match" is a business error.

## 22. `START` Differs from `cmd /C` and `cmd /K`

`START` is a CMD internal command used to launch a program/command in a console environment according to options. It is often used when an operator wants to open **a separate window/process**.

### 22.1. Syntax with a Title

```bat
rem Example may open a new CMD when run on desktop:
rem start "" cmd /D /K "echo New CMD window"
```

The string `""` is an **empty window title**. With `START`, the first quoted argument can be interpreted as the title rather than the executable; forgetting the title placeholder when a program path contains spaces is a common source of bugs.

### 22.2. `START /WAIT` Waits for the Object It Launches

```bat
rem Illustrative only; launches a real process if "rem" is removed:
rem start "" /WAIT cmd /D /C "echo task finished"
```

`/WAIT` instructs `START` to wait for the program it launched per the semantics of the tool and Windows version. This differs from `cmd /K`, which keeps a new CMD session open, and from `CALL` within the same batch interpreter.

**Do not treat `START /WAIT` as proof that all descendants or out-of-process tasks have finished.** If CI requires deterministic exit codes/timeouts, test the runner's start/wait mechanism or use the environment's process APIs.

### 22.3. Why Not Use `START` Arbitrarily in CI?

`START` can alter process/window behavior and spawn background work outside the expected lifecycle. If the runner only waits for the parent batch to finish, still-running child processes may be missed or make the job unstable.

For a sequential command with a clear exit status, `cmd /D /C` or invoking the executable directly is usually preferable.

## 23. Debugging CMD Sessions and Batches in Order

A diagnostic pass can move from the minimal environment to the real command:

1. **Identify the shell:** CMD or PowerShell, version, user?
2. **Determine the invocation:** direct, `/C`, `/K`, `START`, batch, or task runner?
3. **Check AutoRun:** is there a difference when `/D` is used?
4. **Check env:** are `PATH`, `PATHEXT`, and app variables correct in that exact process?
5. **Check PWD:** are the current drive and directory right?
6. **Check parser:** are `%VAR%`, `!VAR!`, quotes, carets, parentheses, or `&` being interpreted too early?
7. **Check command lookup:** builtin, alias/shim/executable, or absolute path?
8. **Check I/O:** are stdout/stderr redirected properly? Are banners/echo mixed into data?
9. **Check status:** is `ERRORLEVEL` read right after the command? Is `IF ERRORLEVEL N` logic right?
10. **Check lifecycle:** did the child CMD exit, or is `/K` or a background process still open?
11. **Check real runtime:** which user/service/runner executes the automation?
12. **Fix the actual root cause**, then reproduce and record evidence.

### 23.1. Getting Help from the Target Session

```bat
cmd /?
help
help call
help setlocal
help exit
help if
```

These commands typically display help on Windows systems with a matching CMD. `help` and help pages can vary by system and language. When switch syntax differs from expectations, check the documentation and `cmd /?` on **the actual execution host**, not just an online example.

### 23.2. Using Controlled `ECHO ON` When Debugging Batch

```bat
@echo off
echo Starting demo
echo on
echo Visible command tracing for the next command
@echo off
echo Done
```

When echo is on, CMD can print processed commands, which helps debugging. However, they may contain expanded environment values and expose secrets/paths. **Do not enable long-lived command echo in CI handling credentials.**

### 23.3. Do Not Debug by Removing All Quoting

If a script only fails on paths like `C:\Program Files\...`, removing quotes to "make it easier to see" introduces new bugs. Reduce the example to a **fixed executable and safe arguments**, separate parser layers, and inspect state/paths at the exact step.

## 24. CMD Invoked from PowerShell, an IDE, or Another Application

A command string may be parsed **twice**: first by the calling shell/launcher, then by the child CMD. This makes simple examples appear to work easily, while multi-level quoting can vary greatly across PowerShell versions and execution environments.

### 24.1. PowerShell Calling a CMD Internal Command

```powershell
cmd.exe /D /C 'echo hello from cmd'
$LASTEXITCODE
```

PowerShell passes the string `echo hello from cmd` to native `cmd.exe`. CMD parses `echo` and exits; `$LASTEXITCODE` typically gives the exit code of `cmd.exe`.

Do not use PowerShell's `$?` as an integer substitute for CMD's `%ERRORLEVEL%`; `$?` is a Boolean success/failure flag for the most recent operation per PowerShell semantics.

### 24.2. PowerShell Does Not Have CMD's Builtin `dir`

In PowerShell, `dir` is normally an alias for `Get-ChildItem` rather than CMD's internal command. The two commands look similar, but:

- They have different output/pipe models (PowerShell object pipeline vs. CMD text streams);
- They parse arguments/quotes differently;
- They handle errors differently;
- They may format output differently even for the same file list.

To execute **the actual CMD builtin**, use `cmd.exe /D /C 'dir'` or an appropriate mechanism; however, if writing a PowerShell script, it is usually better to use **PowerShell cmdlets directly** instead of spawning an extra CMD.

### 24.3. From a Process API, Pass Structured Executable and Arguments

If you are building a .NET application or using a job runner, prefer passing **a specific executable** and argument list via the runtime's API instead of assembling a complex string for `cmd /C`. A shell layer is only needed if you genuinely want CMD operators `&`, pipes, redirects, or CMD builtins.

**Security:** Do not concatenate user filenames/branches/arguments into `cmd /C "..."` and trust a pair of double quotes to prevent command injection. There are multiple expansion levels in CMD and the parent shell.

## 25. Using `cmd.exe` in Task Scheduler, Services, and CI

Automation systems usually have no human waiting at a prompt. Therefore, the invocation must have a **deterministic termination point**, useful exit codes, and a well-defined environment.

### 25.1. Task Scheduler: Program, Arguments, and Start In Are Three Separate Settings

An illustrative task:

```text
Program/script: C:\Windows\System32\cmd.exe
Add arguments:  /D /C ""C:\Tools\Scripts\report.cmd" daily"
Start in:       C:\Tools\Scripts
```

This is an **illustrative configuration**, not guaranteed final quoting on every Windows version. When paths contain spaces and multiple quote layers, test from the actual Task Scheduler/launcher. If the task allows specifying the batch path and arguments directly, verify what mechanism the launcher actually uses.

Key points:

- `Program/script` specifies only the interpreter/executable.
- `Arguments` holds switches such as `/D`, `/C`, and the command string.
- `Start in` sets the working directory per Task Scheduler rules; it does not automatically use the batch file's directory.
- The task runs under the configured account/credentials, not necessarily the user opening a terminal.
- `/K` can cause the task to hang; `/C` is usually more suitable for one-shot jobs.

### 25.2. CI: No Prompt Needed, Output and Status Contracts Required

A runner may call:

```bat
cmd /D /C "call build.cmd"
```

If `build.cmd` returns a nonzero status, the CI system should capture that code and classify the job as failed per policy. Do not append `exit /B 0` to the end of every batch just to get "green" logs; you can erase evidence that the real work failed.

### 25.3. Do Not Use a User Profile to Supply Dependencies to a Service

A CMD spawned by a Windows Service/CI agent can use the **service's environment block**, not the `PATH` from a newly opened user window. Changing Environment Variables at User scope or opening CMD manually does not automatically update a running service.

Configure the executable, `PATH`, working directory, and credentials at the **service/runner**, then restart through an authorized process and verify a real job. Do not kill a service just to test a `PATH` hypothesis.

### 25.4. Avoid Programs Requiring Interactive Input

A batch containing:

```bat
pause
```

may be fine when a learner runs it manually. But in CI or Task Scheduler without suitable input, it can wait or fail. For automated jobs, design explicit CLI parameters and check for missing inputs **before running**, instead of waiting for a keypress.

## 26. Quick Troubleshooting Table for `cmd.exe` Errors

| Symptom | Possibilities to check | Remediation |
| --- | --- | --- |
| `cmd /K` finishes command but CI never completes | CMD is still waiting for command input | Use `/C` for one-shot jobs |
| `cmd /C` prints unexpected banner before JSON | AutoRun or batch startup output | Try `/D` and inspect stdout |
| Child CMD has different `PATH` than parent shell | Parent launcher/AutoRun/`setlocal` | Measure environment directly inside child |
| PowerShell runs command name but CMD errors | Different alias/cmdlet/`PATH` | Invoke the exact executable/builtin |
| `where.exe` does not find `dir` | `dir` is a CMD builtin | Do not look up builtins as external files |
| `tool` resolves to a different file | `PATH`/`PATHEXT`/current directory | Verify path, version, and source |
| Forgetting `/D` makes behavior machine-dependent | Personal AutoRun | Use a controlled environment |
| Adding `/D` still shows old `PATH` | `PATH` was already inherited | Relaunch proper parent/runner |
| `cmd /C` with nested quotes fails | Two parser layers/`/S`/paths with spaces | Simplify example, test target command explicitly |
| `echo %VAR%` outputs stale value in block | Early percent expansion | Delayed expansion or restructure logic |
| `!VAR!` corrupts filenames containing `!` | Delayed expansion is enabled | Disable in data-handling section or design escaping |
| After `CALL`, parent batch stops running | Missing `CALL` when calling batch from batch | Use `CALL` in the right context |
| An `exit` command closes the entire console | `exit` without `/B` | Use `exit /B` in batches meant to return to caller |
| Batch alters variables in interactive CMD user session | Missing `SETLOCAL`, same process | Use batch scope or child CMD |
| Batch works from this directory, fails elsewhere | Wrong relative paths | Check `%CD%`, `%~dp0`, and Start in |
| Pipe produces expected output but job failed | Stage error or masked pipeline code | Collect/check status per step |
| Output mixes commands and logs | Echo mode, banner, stream redirect | `@echo off`, separate stdout/stderr |
| Task Scheduler exit code differs from manual CMD | Different account/working dir/arguments | Reproduce in the exact task context |
| `start` finishes while work runs in background | Launcher did not wait for descendants | Manage lifecycle via job/process API |
| Batch file Unicode displays incorrectly | Code page/encoding and output mode | Verify encoding of each source and consumer |

### 26.1. Do Not Fix by Blindly Elevating Privileges

If CMD reports "Access is denied", it may be ACLs, UAC, controlled folder access, a protected path/file, or a security policy. Do not treat "Run as Administrator" as a standard fix: higher privileges can change User `PATH` and credentials, making troubleshooting harder.

### 26.2. Do Not Enable Echo or Dump Full Environment to Sensitive Logs

`set` with no arguments can print all environment variables, including tokens or passwords provided by a runner. For support logs, read only **authorized variable names** and mask sensitive values.

### 26.3. Status Codes Do Not Replace Business Verification

A batch returning `0` proves the program returned success according to its rules; it does **not necessarily** prove a database commit, queue drain, or service restart succeeded. Business postconditions must be verified against the relevant system itself.

## 27. Safe Practice Workflow: From Interactive to One-Shot CMD

A way to learn without modifying persistent `PATH`, Registry, or services:

1. Open a test CMD under a regular account.
2. Run `cmd /?` to inspect actual switches.
3. Run a simple `echo` in the open CMD.
4. Run `cmd /D /C "echo child"` and observe that the parent stays alive.
5. Run `cmd /D /K "echo nested"`, then type `exit` to return to the parent.
6. Choose a demo variable `DEMO_SESSION`, use `set` in the parent and read it in the child.
7. Change `DEMO_SESSION` in the child and verify the parent is unchanged.
8. Run `cmd /D /C "exit /B 7"` and read `%ERRORLEVEL%` immediately.
9. Test `&`, `&&`, and `||` using demo commands that write no files.
10. Compare the output of `cmd /D /C "echo one"` when invoked from PowerShell.
11. If you have a trusted test batch file, practice `CALL` and `EXIT /B`.
12. Record your conclusions: **who spawns the child CMD, why it exits/stays open, and how status is propagated**.

**There is no need to create Registry keys, Task Scheduler jobs, or services** to understand the essence of `cmd.exe` modes. If testing with batch files, create demo files only in authorized locations and never target production data.

## 28. Practice Exercises with Answers

**Rule:** Use `echo`, `set` with `DEMO_*` names, and child CMD `/D`. Registry, service, and Task Scheduler cases are for analysis only—do not execute administrative actions.

### Exercise A — Does `/C` Keep the Child Session?

```bat
cmd /D /C "echo hello"
```

**Answer:** Prints `hello` and then the child CMD terminates; the parent continues.

### Exercise B — How Does `/K` Differ?

```bat
cmd /D /K "echo hello"
```

**Answer:** The child CMD prints `hello` and keeps the session open for typing commands. Type `exit` in the child to return to the parent. Do not use `/K` for one-shot CI.

### Exercise C — Does `/K` Open a New Window?

**Answer:** Not necessarily. `/K` only governs CMD lifecycle; creating a separate window/tab belongs to the launcher or `START`.

### Exercise D — What Is `/D` For?

```bat
cmd /D /C "echo AutoRun bypassed"
```

**Answer:** Bypasses Command Processor AutoRun for the child CMD; it does **not** clear inherited environment variables and is not a sandbox.

### Exercise E — Two Windows Terminal Tabs Have Different `PATH`?

**Answer:** Could be due to the parent app holding an older snapshot, different profile/AutoRun, or a different account. Inspect Process `PATH` in the exact CMD before modifying persistent `PATH`.

### Exercise F — Child Receives Variables from Parent

```bat
set "DEMO_TEST=parent"
cmd /D /C "set DEMO_TEST"
```

**Answer:** The child CMD usually prints `DEMO_TEST=parent` if the launcher does not override it. Use `set DEMO_TEST` so the **child CMD itself reads** its environment; `echo %DEMO_TEST%` in the command string could be expanded early by the parent CMD.

### Exercise G — Can a Child Modify a Parent Variable?

```bat
set "DEMO_TEST=parent"
cmd /D /C "set DEMO_TEST=child & set DEMO_TEST"
echo parent=%DEMO_TEST%
```

**Answer:** The parent usually keeps `parent`. The child only modifies its own environment.

### Exercise H — Why Can `echo %VAR%` After `set` on the Same Line Be Stale?

**Answer:** CMD can expand `%VAR%` when parsing the line before the `set` command executes. Use `set VAR` to inspect or delayed expansion in the proper context.

### Exercise I — Child Exit Code 7

```bat
cmd /D /C "exit /B 7"
echo STATUS=%ERRORLEVEL%
```

**Answer:** The parent CMD stays active, and `STATUS` is usually `7` immediately after the child CMD.

### Exercise J — How Does PowerShell Receive CMD's Exit Code?

```powershell
cmd.exe /D /C 'exit /B 7'
$LASTEXITCODE
```

**Answer:** `$LASTEXITCODE` holds the code of the native `cmd.exe` that just ran, not equivalent to PowerShell's Boolean `$?`.

### Exercise K — Does `/Q` Hide All Output?

```bat
cmd /D /Q /C "echo visible"
```

**Answer:** No. `/Q` turns off command echo, but `echo visible` still writes to stdout.

### Exercise L — Does `/E:ON` Make CMD Understand PowerShell Cmdlets?

**Answer:** No. It enables CMD's command extensions, without switching the parser to PowerShell.

### Exercise M — `/V:ON` Reading `!VAR!`

```bat
cmd /D /V:ON /C "set DEMO_X=ready & echo !DEMO_X!"
```

**Answer:** Enables delayed expansion in the child CMD. Data containing `!` requires careful handling.

### Exercise N — Does `/S` Replace Proper Quoting?

**Answer:** No. It affects how CMD handles quotes around the command string, but does not solve all escaping layers of CMD and the parent shell.

### Exercise O — Which Commands Does `&` Run?

```bat
cmd /D /C "echo one & echo two"
```

**Answer:** Both `echo` commands in sequence; `&` does not require the preceding part to succeed.

### Exercise P — `&&` After a Failed Command

A command A returns nonzero and is chained as `A && B`.

**Answer:** B does not run because `&&`'s success condition is not met.

### Exercise Q — When to Use `||`?

**Answer:** Usually used for a fallback step when the preceding command errors. For large batches, handling explicitly with `IF` and status variables can be easier to read.

### Exercise R — `where.exe dir` Finds No File

**Answer:** `dir` is a CMD builtin, not an executable required to exist as `dir.exe` in `PATH`.

### Exercise S — What Does `PATHEXT` Affect?

**Answer:** It participates in determining extensions when CMD looks up a command by name without an extension, such as `.EXE` and `.CMD`.

### Exercise T — How Is `cd /D` Better Than `cd`?

**Answer:** `cd /D` switches both the active drive and the current directory; `cd` without `/D` may only change the remembered directory of another drive.

### Exercise U — How Does `%CD%` Differ from `%~dp0`?

**Answer:** `%CD%` is the current working directory, while `%~dp0` is typically the drive and directory of the running batch file. They can differ if you invoke the batch from another directory.

### Exercise V — Calling a Child Batch Without `CALL`

A `parent.cmd` invokes `child.cmd` like a regular command and expects the next line to run.

**Answer:** Batch chaining can transfer control to the child without returning to the parent. Use `call "child.cmd"` if you want to resume per batch rules.

### Exercise W — When to Use `EXIT /B`?

**Answer:** In a batch/subroutine that needs to end a logical unit and return a code to the caller without closing the entire interactive CMD. `exit` without `/B` can terminate the entire interpreter.

### Exercise X — What Does `SETLOCAL` Protect?

**Answer:** It scopes environment changes and certain states per batch rules, without rolling back file/Registry/network side effects.

### Exercise Y — Does `IF ERRORLEVEL 2` Mean Equal to 2?

**Answer:** No. It checks whether status is **greater than or equal to 2** per CMD semantics, not exact equality to 2.

### Exercise Z — Stale `%ERRORLEVEL%` Inside a Block?

```bat
setlocal EnableDelayedExpansion
(
  cmd /D /C "exit /B 7"
  echo !ERRORLEVEL!
)
endlocal
```

**Answer:** `!ERRORLEVEL!` with delayed expansion can read the status after the command, avoiding the case where `%ERRORLEVEL%` is expanded when the entire block is parsed. Do not arbitrarily set a real environment variable named `ERRORLEVEL`.

### Exercise AA — Should `>nul 2>nul` Be Used While Debugging?

**Answer:** Only when you intentionally discard output and rely solely on status. When diagnosing errors, hiding stderr can lose crucial information.

### Exercise AB — Does Pipeline Have `pipefail` Like Bash?

**Answer:** CMD does not have Bash's default `set -o pipefail` mechanism. A pipeline may not reflect every stage failure; separate steps and collect statuses if critical.

### Exercise AC — Does `START` Wait for Job Completion by Default?

**Answer:** Do not assume so. `START` has a `/WAIT` option, but you must understand which process is waited on and whether descendants remain. Do not use it in place of critical job management mechanisms.

### Exercise AD — Use `/C` or `/K` in CI?

**Answer:** Usually use `/C` or invoke the executable directly so the job has a termination point and exit code. `/K` keeps CMD alive and can make CI hang waiting.

## 29. Self-Check Questions

1. **What is `cmd.exe`?** The Windows command interpreter, with its own builtins and parser.
2. **Is Windows Terminal CMD?** No; it is a terminal emulator capable of running multiple shells.
3. **What state does a CMD session contain?** Environment, current directory/drive, options, I/O, command status.
4. **What does `cmd /C` do?** Runs a command and then terminates the child CMD.
5. **What does `cmd /K` do?** Runs a command and then keeps the child CMD active.
6. **Does `/K` automatically open another graphical window?** Not necessarily; that belongs to the launcher.
7. **What does `/D` disable?** Command Processor AutoRun in the child CMD.
8. **Does `/D` clear all inherited environment variables?** No.
9. **Can AutoRun corrupt stdout?** Yes; for example, startup printing a banner into the data stream.
10. **How do you view CMD switch help?** `cmd /?` on the target system.
11. **Does `/Q` block stdout of `echo`?** No; it controls command echo.
12. **What does `/E:ON` affect?** CMD command extensions.
13. **Which mechanism does `/V:ON` use?** Delayed environment variable expansion `!VAR!`.
14. **Is `/S` used to solve all nested quotes?** No.
15. **What do `/A` and `/U` relate to?** Output format of internal commands to files/pipes per CMD mechanism.
16. **How do internal commands differ from external executables?** Builtins are handled by CMD without requiring a separate `.exe` file.
17. **Can `where.exe dir` find no file while `dir` still runs?** Yes, because `dir` is a builtin.
18. **What are `PATH` and `PATHEXT` used for?** Looking up directories and extensions during command resolution.
19. **Does a child CMD receive the environment from its parent?** Usually receives a snapshot unless the launcher overrides it.
20. **Does a child `set` modify the parent's environment?** No.
21. **Does `setx` immediately update the current CMD process?** Do not expect it to; it usually affects the persistent environment.
22. **How do `&` and `&&` differ?** `&` runs in order regardless of status; `&&` requires the prior command to succeed.
23. **What is `||` usually used for?** A branch run when the previous command fails.
24. **What is `^` used for?** Escaping many special characters per the CMD parser.
25. **Why must quotes be considered twice when using `cmd /C`?** Both the parent shell and the child CMD may parse the command string.
26. **Can `%VAR%` inside a block be stale?** Yes, due to early expansion.
27. **When should `!VAR!` be used?** When delayed expansion is enabled and the context genuinely requires it.
28. **Is `!` in data safe by default when delayed expansion is enabled?** No.
29. **Are `%CD%` and `%~dp0` the same?** No; current directory versus the directory containing the batch.
30. **How does `CD /D` help when changing drives?** Switches the active drive and directory together.
31. **What is `CALL` used for between two batches?** Calls a child batch and then returns to the parent batch.
32. **What mechanism does `CALL :label` belong to?** Calling a batch subroutine when the environment supports command extensions.
33. **How does `EXIT /B` differ from `EXIT`?** Leaves the batch/subroutine and returns a code instead of terminating the whole CMD process.
34. **Does `SETLOCAL` roll back written files?** No.
35. **Does `IF ERRORLEVEL N` test equality with N?** No; it tests greater than or equal to N.
36. **How is a child's status read from PowerShell?** Usually `$LASTEXITCODE` immediately after the native process.
37. **Does CMD have `pipefail` like Bash?** Not via Bash's mechanism.
38. **Does `START /WAIT` confirm all descendants have finished?** No.
39. **Does Task Scheduler automatically take the working directory from the batch file?** Do not assume so; check "Start in" and the runner.
40. **What is the principle for CMD automation?** Choose the right interpreter/process, prefer `/C` for single runs, and control environment, quoting, output, and exit status.

## 30. Checklist Before Operating a Command or Batch via CMD

### 30.1. Choosing the Right Interpreter and Execution Mode

- [ ] Confirmed the program is **`cmd.exe`**, not PowerShell, WSL, or Git Bash?
- [ ] Distinguished Windows Terminal/conhost from the CMD shell running inside it?
- [ ] Identified whether an **interactive session** is needed or just run-and-exit?
- [ ] If invoking one-shot, preferred `cmd /C` or direct executable over `/K`?
- [ ] If using `/K` for debugging, ensured a clear `exit` path so jobs do not hang?
- [ ] Considered `/D` when wanting to exclude unwanted AutoRun in a child CMD?
- [ ] Checked switches via `cmd /?` on the target Windows runtime?
- [ ] Understood `/Q` only controls command echo, without hiding command output?
- [ ] Known when `/E:ON` or `/V:ON` is needed and their consequences?
- [ ] Distinguished `/S` quote handling from safe argument escaping?

### 30.2. Command Parsing and Lookup

- [ ] Noted which **parent shell** invokes CMD and whether an extra parser layer exists?
- [ ] Distinguished CMD builtins from actual executables on the filesystem?
- [ ] Verified `PATH`, `PATHEXT`, and the exact executable selected?
- [ ] Avoided prepending untrusted directories to `PATH`?
- [ ] Quoted paths containing spaces and tested across parser levels?
- [ ] Understood `&`, `&&`, `||`, pipes, and redirects belong to CMD, without copying Bash/PowerShell verbatim?
- [ ] Handled data containing `&`, `|`, `>`, `<`, `^`, `%`, `!`, and quotes?
- [ ] Avoided concatenating untrusted input into a `cmd /C` string?
- [ ] Avoided homemade `CALL`/`EVAL` tricks to bypass proper data escaping?
- [ ] Checked for early `%VAR%` expansion inside parenthesized blocks?
- [ ] If delayed expansion is enabled, considered the impact on `!` characters?

### 30.3. Batch Control Flow, Environment, and Paths

- [ ] Does the batch file have `@echo off` when clean stdout is required?
- [ ] If a batch calls another batch and needs to return, used `CALL` properly?
- [ ] Distinguished `EXIT` from `EXIT /B`?
- [ ] Used `SETLOCAL` to scope environment changes appropriately?
- [ ] Understood `SETLOCAL` does not roll back file or network side effects?
- [ ] Identified `%CD%`, current drive, and the runner's working directory?
- [ ] Used `%~dp0` or explicit paths when needing data located next to the batch?
- [ ] Avoided calling `cd`/`pushd` without accounting for caller/context impact?
- [ ] Identified the right User/Process environment and avoided using `setx PATH` as a quick workaround?
- [ ] Distinguished a child CMD's inherited environment from persistent User/Machine settings?

### 30.4. Results, I/O, and Automation

- [ ] Does stdout contain only the data downstream expects, free of command echo/banners?
- [ ] Is stderr handled separately when needed, without hiding errors via `2>nul` during debugging?
- [ ] Checked the order of `>`, `>>`, `2>`, `2>&1` redirections?
- [ ] Understood CMD pipelines do not inherently have Bash's `pipefail`?
- [ ] Checked `ERRORLEVEL` immediately after the relevant command?
- [ ] Remembered `IF ERRORLEVEL N` tests **greater than or equal to N**?
- [ ] Avoided setting a real environment variable named `ERRORLEVEL` that shadows the dynamic value?
- [ ] Does the batch return a clear nonzero code on failure rather than always `EXIT /B 0`?
- [ ] Verified in PowerShell callers that `$LASTEXITCODE` is read for native CMD?
- [ ] Avoided `START` for jobs needing exit-code waiting without explicit process management?
- [ ] Do Task Scheduler/CI have the right Program, Arguments, "Start in", account, and `PATH`?
- [ ] Tested in the real non-interactive/runner environment rather than only in a personal terminal?
- [ ] Managed encoding/code page per output format rather than expecting `/U` to fix every tool?
- [ ] Avoided printing tokens, passwords, or the entire environment into diagnostic logs?
- [ ] Verified job postconditions rather than merely seeing a "Success" line?
- [ ] Prepared a rollback plan if configuration changes affect other processes?

**Takeaway:** `cmd.exe` is a **command interpreter with its own process lifecycle**. `/C` runs a command and exits; `/K` runs a command and keeps the session; `/D` disables AutoRun for the child CMD without **clearing the inherited environment**. In batch, `CALL` determines whether control returns to the caller, `EXIT /B` returns a status without necessarily closing the terminal, `SETLOCAL` scopes variables within the batch, and `ERRORLEVEL` tells the caller the outcome. In automation, **choose the right shell, control `PATH` and quoting, keep stdout/stderr clean, capture exit status at the right moment, and avoid processes waiting for interactive input**. That is the foundation for coordinating CMD, PowerShell, and other runtimes safely and testably.
