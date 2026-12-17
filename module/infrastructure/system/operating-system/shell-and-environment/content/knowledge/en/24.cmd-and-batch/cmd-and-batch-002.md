# Distinguishing Internal Commands from External Programs

> **Chapter:** CMD and Batch
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell for safe, testable automation.

You open **Command Prompt (CMD)** and type `dir`; the file list appears immediately. Type `where.exe dir`, and sometimes the tool reports that `dir` cannot be found. Type `cd`, and the working directory of the window itself changes, yet there is no `cd.exe` file anywhere. Meanwhile, `where.exe`, `findstr.exe`, `robocopy.exe`, and `ping.exe` are programs with their own executable files; CMD locates and launches them according to Windows environment rules.

This distinction is not merely a matter of naming. It determines **who parses the syntax**, **whether a new process must be created**, **where the command is resolved from**, **whether environment variables or the working directory persist in the current CMD**, and **how to invoke it from PowerShell, Python, CI, or Windows Task Scheduler**. Familiar errors such as "`dir` is not an executable program", "`where` cannot find `echo`", "naming a file `copy.cmd` still calls `copy`", or "changing directory in a child command leaves the parent CMD unchanged" can all be explained by this single model.

This lesson covers the **Windows CMD** mechanism, without applying Bash or PowerShell rules to CMD. Examples default to **read-only, display-only, or modifying temporary variables in a test process**. Commands that can delete, overwrite, change permissions, or alter configuration are illustrated as concepts to recognize, not actions you must execute.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define an **internal/built-in command** in CMD and an **external command/program**.
2. Classify common commands such as `dir`, `cd`, `set`, `echo`, `copy`, `if`, `for`, `where.exe`, `findstr.exe`, `robocopy.exe`, `ping.exe`.
3. Explain why an internal command does not require a `dir.exe`/`cd.exe` file of the same name.
4. Understand the role of `cmd.exe` when parsing and executing internal commands.
5. Distinguish a native `.exe` program from a `.cmd`/`.bat` script and a `.com` program.
6. Use `where.exe` to locate actual executables without drawing wrong conclusions when it does not find internal commands.
7. Understand the effects of current directory, `PATH`, `PATHEXT`, and command extensions on command resolution.
8. Know why `start` is an internal command even though it typically launches another program.
9. Use `cmd /d /c` to invoke CMD internal commands from another calling program.
10. Understand why `cd` or `set` run inside a child CMD does not change the parent shell.
11. Distinguish CMD's `echo` from `echo` in PowerShell, Bash, or an `echo.exe` file.
12. Pass paths containing spaces properly to external executables.
13. Understand that `|`, `>`, `<`, `2>&1`, `&`, `&&`, `||` are interpreted by CMD before executing the command.
14. Predict cases where an internal command inside a pipeline may run in a child CMD.
15. Read exit codes via `ERRORLEVEL` and avoid assuming every command sets codes identically.
16. Distinguish `call`, executing a batch file, and launching a native executable.
17. Choose the right tool when invoking commands from PowerShell, Python, Node.js, or a job runner.
18. Avoid command injection risks, resolving the wrong executable, and unwanted overrides via `PATH`.
19. Test the mechanics with a command matrix that neither creates nor deletes data.
20. Design automated batch scripts with explicit dependency and error checking.

## 2. Core Concept: Who Executes the Command?

When a user types:

```cmd
dir
```

CMD receives, parses, and then executes a **built-in command**. The name `dir` is part of the CMD language; you do not need a `dir.exe` program in any directory.

When a user types:

```cmd
where.exe cmd.exe
```

CMD must locate the appropriate `where.exe` executable file and then create a process per the Windows mechanism to run that program. `where.exe` processes its arguments, prints the results, and returns an exit code.

### Quick Comparison

| Criterion | CMD internal command | External program |
| --- | --- | --- |
| Where does it live? | Provided by CMD as part of its language/commands. | Has an executable file or script opened via the corresponding mechanism. |
| Is a file of the same name required? | No; `dir` does not need `dir.exe`. | Has a target for the system to find and run, such as `findstr.exe`. |
| Who understands command syntax? | CMD (and certain built-in-specific rules). | CMD parses the invocation line first; the target app parses its own options. |
| Always gets a separate process? | No; simple commands can run within the current CMD. | Native executables normally run as a separate process. |
| Can it change the current CMD's state? | Yes, e.g., `cd`, `set`, `setlocal`. | Cannot directly alter environment variables/working directory of the parent CMD process. |
| Does `where.exe` find it? | Not merely because the built-in exists. | Can locate the file when the search path matches. |
| Role of `PATH` | No file lookup needed for the built-in itself. | Usually governs locating executables by short name. |

Note: CMD also has **batch scripts** and special invocation mechanisms. Distinguishing internal/external is a starting point, not the entirety of the Windows process creation model.

## 3. Command Processing Model in CMD

```mermaid
flowchart TD
    A["User or batch sends command line"] --> B["CMD parses syntax\n%variables%, quotes, metacharacters"]
    B --> C{"Is name a CMD internal command?"}
    C -->|Yes| D["CMD executes built-in"]
    C -->|No| E["Resolve command/path/PATHEXT"]
    E --> F{"Target type?"}
    F -->|EXE/COM| G["Launch external program"]
    F -->|BAT/CMD| H["Execute batch via CMD"]
    F -->|Not found| I["Report unrecognized command error"]
    D --> J["Output/status/state"]
    G --> J
    H --> J
```

This is a **conceptual diagram**, not a trace of every API call. For example, pipelines or certain complex expressions can cause CMD to spawn a child CMD to run a branch, and batch files have their own control-transfer rules.

### Two Important Layers

- **CMD layer:** recognizes `|`, `>`, `&&`, expands `%VAR%`, processes quotes, and selects the command.
- **External program layer:** receives argv/command-line string and interprets `-n`, `/q`, `--help`, or business parameters on its own.

An error saying "invalid option" may come from the **external program**, whereas "is not recognized as an internal or external command" usually comes from **CMD failing to resolve the command name**.

## 4. Common Groups of Internal Commands

Common commands provided by CMD include:

| Group | Internal examples | Purpose |
| --- | --- | --- |
| Listing/reading content | `dir`, `type`, `ver`, `vol` | View files, simple text content, and system info. |
| Navigation | `cd`/`chdir`, `pushd`, `popd` | Change CMD's working directory. |
| Environment and display | `set`, `path`, `prompt`, `echo`, `cls`, `color`, `title` | Read/modify CMD session state. |
| Batch constructs | `if`, `for`, `goto`, `call`, `shift` | Control batch execution flow. |
| Variable scoping | `setlocal`, `endlocal` | Manage environment localization in batches. |
| Termination and waiting | `exit`, `pause` | End a branch or wait interactively. |
| Files/directories | `copy`, `del`/`erase`, `ren`/`rename`, `move`, `md`/`mkdir`, `rd`/`rmdir` | Filesystem operations via CMD commands. |
| Launching | `start` | Instruct CMD to launch a command/program in an appropriate context. |
| Comments | `rem` | Comments in batch files. |

**This is not advice to run every command.** `del`, `rd`, `move`, `ren`, and `copy` can delete, move, or overwrite data. In labs, observe only non-destructive commands.

### Command Extensions

Some CMD features and syntaxes depend on **command extensions**, normally enabled on modern Windows but modifiable via configuration or options. For instance, `setlocal EnableExtensions` in a batch lets you make your assumption explicit. That does not turn a built-in into an external executable.

## 5. Common Groups of External Programs

On modern Windows, typical examples include:

| Common name | Typical file | Role |
| --- | --- | --- |
| `where` | `where.exe` | Find files matching a command name/pattern. |
| `findstr` | `findstr.exe` | Search for strings or patterns in text. |
| `find` | `find.exe` | Search text using the Windows utility's syntax. |
| `sort` | `sort.exe` | Sort text lines. |
| `ping` | `ping.exe` | Network diagnostic tool. |
| `ipconfig` | `ipconfig.exe` | Display/configure IP information per options. |
| `whoami` | `whoami.exe` | Display current identity/security context. |
| `tasklist` | `tasklist.exe` | List processes per permissions and environment. |
| `robocopy` | `robocopy.exe` | Copy directory trees with many options. |
| `xcopy` | `xcopy.exe` | Legacy file/directory-tree copy utility. |
| `reg` | `reg.exe` | Registry manipulation tool; be cautious with write commands. |
| `schtasks` | `schtasks.exe` | Manage scheduled tasks. |
| `choice` | `choice.exe` | Wait for user character selection; differs from `pause`. |
| `timeout` | `timeout.exe` | Wait for a duration; differs from CMD `pause`. |

This does not mean **every machine, Windows edition, or `PATH`** must have the exact same files/versions. When building real scripts, verify dependencies and use trusted paths when exact execution matters.

**Note:** `powershell.exe`, `pwsh.exe`, `python.exe`, and `git.exe` are also external programs from CMD's perspective, though not all of them come preinstalled with Windows.

## 6. `dir`: Why Does It Run Without a `dir.exe`?

Try in a CMD window:

```cmd
dir /b
```

`/b` requests short output (*bare format*) according to built-in `dir` syntax.

Next:

```cmd
where.exe dir
```

On a normal Windows system, `where.exe` may report that no matching file could be found, because **`dir` is an internal command**. This does not mean CMD does not know `dir`.

### Do Not Overgeneralize the Test

If a directory in the current directory/`PATH` **actually contains** a `dir.exe` or `dir.cmd` file, `where.exe dir` may find it. The existence of that file **does not prove the internal command was removed or replaced**.

The right conclusion is: **`where.exe` searches for files; it does not query CMD's built-in list**.

## 7. `where.exe` Is Not Bash's `type` or PowerShell's `Get-Command`

In Bash:

```bash
type cd
```

can recognize a shell builtin.

In PowerShell:

```powershell
Get-Command Get-ChildItem
```

can recognize a cmdlet, function, alias, or application.

In CMD:

```cmd
where.exe cd
```

only looks for **files** with matching names/extensions. It does not fully answer "does CMD treat `cd` as a built-in or an executable?".

### More Reliable Approaches

1. Cross-check the command against **CMD documentation**.
2. Use command help, such as `dir /?`, `set /?`, `cmd /?`.
3. Use `where.exe` **only to find external files**.
4. When needing to prove an actual executable, use the **full path** and observe behavior.

There is no single `where.exe NAME` check sufficient to classify every CMD command by exit code alone.

## 8. Calling `where.exe` Properly

In CMD:

```cmd
where.exe cmd.exe
where.exe ping.exe
where.exe findstr.exe
```

These commands only search for files; they do not run `ping` or `findstr`.

To check a dependency in a batch file:

```bat
@echo off
where.exe findstr.exe >nul 2>nul

if errorlevel 1 (
    echo findstr.exe is not available on the search path. 1>&2
    exit /b 3
)

echo findstr.exe was found.
exit /b 0
```

### Limitations

- Finding a file does not guarantee execute permissions or valid runtime dependencies.
- A matching file may reside in an **untrusted directory** ahead of the system file.
- Multiple matches can exist; checking only the first result is insufficient for security validation.
- Search state can change between check time and execution time.
- For built-ins, checking via `where.exe` does not have the same meaning.

In scripts requiring high reliability, consider **controlled paths** rather than relying solely on `PATH` command lookup.

## 9. Current Directory and `PATH` Participate in Finding Executables

When typing an external program's name without a path:

```cmd
findstr.exe
```

CMD/Windows must locate the file to run according to the relevant search rules, including the current directory, directories in `PATH`, and specific system factors.

Inspect the current CMD environment:

```cmd
echo %CD%
echo %PATH%
```

On Windows, the `PATH` variable is typically a list of paths separated by **semicolons `;`**.

Example:

```text
C:\Windows\System32;C:\Windows;C:\Tools
```

These paths are examples. `PATH` ordering affects which executable takes precedence when multiple files share the same name.

### Behavior and Risks

- The current directory can cause an **unwanted executable** to run in certain situations.
- A `PATH` entry writable by untrusted users can have a fake file placed with a legitimate tool's name.
- `PATH` in Task Scheduler/CI may differ from the window you are testing in.
- A command may work on a developer's machine yet fail in a runner because its directory is missing from `PATH`.

Do not prepend untrusted directories to `PATH` just to "fix command not found errors".

## 10. `PATHEXT`: Why Can You Type `where` Instead of `where.exe`?

`PATHEXT` is a Windows environment variable listing the extensions that the command processor can consider when the user enters a command name without an extension.

Inspect:

```cmd
echo %PATHEXT%
```

A common example:

```text
.COM;.EXE;.BAT;.CMD;...
```

Therefore:

```cmd
where cmd
```

can find `cmd.exe`, and:

```cmd
where.exe where
```

can find `where.exe`.

**Do not assume `PATHEXT` order/values are always identical**: users, policies, or installers can modify them. When you want to invoke a specific executable, include the extension and/or full path.

### Internals Do Not Need `PATHEXT`

`echo`, `set`, and `dir` do not need `.EXE` in `PATHEXT` to be built-ins. `PATHEXT` affects **file** lookup, not the creation of new internal commands.

## 11. `.exe`, `.com`, `.bat`, `.cmd` Are Not the Same Kind of File

| File extension | Key property | Things to watch out for |
| --- | --- | --- |
| `.exe` | Native executable per appropriate format and runtime. | Normally launched as a separate process. |
| `.com` | Legacy executable type or certain Windows utilities. | Do not assume `.com` is always 16-bit DOS; inspect actual file and OS. |
| `.bat` | Batch script for CMD. | Interpreted by CMD; has expansion and control flow. |
| `.cmd` | Command script for CMD. | Interpreted by CMD; close to `.bat` with historical/contextual differences. |
| `.ps1` | PowerShell script. | Not a CMD internal command; requires PowerShell host/appropriate invocation. |

A `.cmd` file is an **external file**, yet its contents may consist entirely of **internal commands**. For example:

```bat
@echo off
echo Hello from a batch file.
```

Do not equate "a `.cmd` file runs via CMD" with "every line in the file is an external executable".

## 12. Command Resolution: Internal First or External First?

CMD recognizes internal commands as part of its own language. In normal usage, a built-in name like `dir` or `copy` is handled by CMD as a built-in rather than searching for a `dir.exe`/`copy.exe` file just because one exists on `PATH`.

If you **intentionally** want to run an executable file of the same name, use an **explicit path** or include the extension:

```cmd
"C:\TrustedTools\copy.exe" /?
```

This syntax is illustrative: `C:\TrustedTools\copy.exe` may not exist on your machine.

### What Not to Do

Do not place a `copy.cmd` on `PATH` assuming it will safely override the built-in `copy`. Also do not rename or disable system files to test precedence.

In short: **built-in resolution and executable resolution are two separate paths**; when certainty is needed, avoid ambiguous names.

## 13. Changing Directory with `cd` Is the Clearer Example of Internal State

In CMD:

```cmd
cd
```

normally prints the current directory.

Example call:

```cmd
cd /d C:\Windows
```

makes the **current CMD** switch directory to `C:\Windows` if the directory exists and is accessible. `/d` also allows changing the drive per CMD rules.

**Do not run directory-change commands in an important session if relying on its CWD**; the labs below use a child CMD to avoid changing the current terminal's CWD.

### Why Must `cd` Be Internal?

If `cd` were merely an external process, that process could change **its own working directory**, but could not arbitrarily change the parent CMD's current directory when it exits.

The built-in `cd` can affect the current shell because CMD itself is the process managing that state.

## 14. `set` Changes the Current CMD Process's Environment

Try reading:

```cmd
set TEMP
```

This syntax displays variables starting with the prefix `TEMP` in CMD—it is not looking for a `set.exe` file.

Setting a variable:

```cmd
set "LAB_COLOR=blue"
echo %LAB_COLOR%
```

makes `LAB_COLOR` exist in the **current CMD process**. It does not write persistent User/Machine environment settings to the Windows Registry.

### Why Use `set "NAME=value"`?

The quotes prevent accidentally appending trailing spaces to the value when writing batch scripts, and clearly delimit the assignment. This is a CMD idiom, **not PowerShell or Bash variable assignment syntax**.

If `NAME` is empty or the variable does not exist, expansion can differ from expectations; when accepting untrusted data containing `%`, `!`, `^`, `&`, simple quoting is not a complete security measure.

## 15. Child Processes Do Not Modify the Parent CMD's Environment

Consider this scenario:

```cmd
cmd.exe /d /c "set LAB_SCOPE=inside & echo child=%LAB_SCOPE%"
```

Important note: `%LAB_SCOPE%` on the line typed in the **parent CMD** may be expanded **before** the child receives the command; therefore this example is **not suitable** for directly proving the child assigned the variable.

A clearer and more accurate test:

```cmd
cmd.exe /d /c "set LAB_SCOPE=inside"
echo parent=%LAB_SCOPE%
```

After the child CMD terminates, the parent's variable does **not** become `inside`. If the parent previously had a `LAB_SCOPE`, the output reflects the old value; do not conclude anything solely from an empty string.

### Process Rules

- Child processes typically inherit a **copy of the environment** when created.
- A child can modify its own copy.
- Child changes **do not propagate backward** to the parent.
- Changing directory in a child also does not change the parent's CWD.
- External side effects (writing files, network, registry) can still persist—that is a separate matter.

Thus, if you want a batch to modify the running CMD's environment, the batch/`call` invocation and scope must be explicitly designed, not by running `cmd /c ...` and expecting the variable to appear in the parent.

## 16. `cmd.exe /c` and `/k` Differ

Two common options:

```cmd
cmd.exe /d /c ver
```

```cmd
cmd.exe /d /k ver
```

- `/c`: the child CMD runs the command and **exits**.
- `/k`: CMD runs the command and **stays open in that CMD session**.
- `/d`: skips CMD AutoRun commands per the corresponding mechanism; useful when testing with minimal machine-config interference.

### Suitable for Automation?

To run an internal command from Python/PowerShell/another runner, normally use `cmd.exe /d /c ...`, not `/k`, because `/k` keeps the process open waiting for input and causes automated jobs to hang.

**Be careful with quoting:** `cmd /c` takes command text for CMD to parse; with untrusted data strings, it cannot be treated as an unconditionally safe argv API.

## 17. Why Can't Python or Process APIs "Run `dir`" Directly?

Suppose an application uses a Windows process API to create a process named `dir`:

```text
CreateProcess("dir", ...)
```

There is no mandatory `dir.exe` executable for the API to open, so the application may report that the command was not found. `dir` exists **inside CMD**, not as an OS program with its own file.

To use an internal command, an application can **invoke CMD**:

```text
cmd.exe /d /c dir
```

However, data then passes through the **CMD parser**. If the task only needs to list files, the programming language's filesystem API is usually better:

- PowerShell: `Get-ChildItem -LiteralPath ...`.
- Python: `pathlib.Path.iterdir()` or `os.scandir()`.
- Node.js: `fs.readdir()`.
- .NET: `Directory.EnumerateFiles()`.

Using APIs avoids relying on locale-dependent output formatting, CMD quoting, and intermediate shell parsers.

## 18. `start` Is an Internal Command That Can Create a New Process

In CMD:

```cmd
start
```

is a **built-in command**. It can launch a program, open a document by file association, or create a new command window depending on parameters and environment.

This illustrates the distinction between:

- **Who provides the command:** `start` is a CMD internal command.
- **What the command does:** It can ask Windows to create an external process.

### Pitfall: The First Quoted Argument Is the Window Title

Common pattern when the executable path contains spaces:

```cmd
start "" "C:\Program Files\Example\tool.exe"
```

The first `""` is an **empty window title**, followed by the executable path.

If you omit the title:

```cmd
start "C:\Program Files\Example\tool.exe"
```

CMD may interpret the first quoted string as the **title**, not the path you intended.

**Do not run either sample command without a trusted executable and a reason to launch it.** For this lesson, understanding the syntax is enough.

## 19. `start /wait` Does Not Turn an External Command into an Internal One

Illustrative example:

```cmd
start "" /wait "C:\TrustedTools\tool.exe" --check
```

If the specified file exists and is permitted, CMD uses the built-in `start` to launch it and then **waits** per the `/wait` option.

However:

- The executable is still an external program.
- It has its own option parser.
- `start`'s exit code and waiting behavior have nuances depending on target type.
- Not every shortcut/document/GUI app shares the same process lifecycle.
- It does not enforce a timeout if the application hangs.

For a CLI tool inside a batch file, **calling the executable directly** and checking `ERRORLEVEL` is usually clearer than nesting layers of `start`.

## 20. `call` Is Also a Built-In, Used to Manage Batch Files

In a batch file:

```bat
@echo off
call another-task.cmd
echo Returned to caller.
```

`call` allows **returning** to the running batch after the called batch completes, per CMD rules. For a subroutine:

```bat
@echo off
call :ShowMessage
echo Main continues.
exit /b 0

:ShowMessage
echo Hello from subroutine.
exit /b 0
```

Here `call`, `echo`, and `exit` are all commands processed by CMD; the `:ShowMessage` label is part of the batch mechanism.

### Why Does Behavior Differ Without `call`?

When a batch directly invokes **another batch** without `call`, control may transfer to the other batch without **automatically returning to the next statement** of the first batch as intended.

Do not apply this rule mechanically to calling `.exe` files: a normal executable exits and CMD proceeds to the next statement under normal execution flow.

## 21. Do Not Confuse a Batch File with an Internal Command

Example:

```bat
@echo off
set "LAB_TITLE=demo"
echo %LAB_TITLE%
```

All three commands in the file are CMD built-ins, yet **the `.bat` file is an external file** read and executed by CMD. There is no contradiction here.

A batch file can:

- Call built-ins directly.
- Call external `.exe` programs.
- Call other batches via `call`.
- Use `for`, `if`, redirection, and pipelines.
- Modify environment variables within the current CMD scope.
- Return status to the caller via `exit /b N`.

**Do not classify an entire file as an "internal command" simply because its contents mostly use `echo` and `set`.**

## 22. `echo`, `type`, and `findstr` Are Three Different Layers

Consider:

```cmd
echo Hello
```

`echo` is a built-in that prints text.

```cmd
type "C:\SomeFolder\example.txt"
```

`type` is a built-in that reads and prints file contents as plain text; the path is illustrative and not guaranteed to exist.

```cmd
findstr.exe /I /C:"Hello" "C:\SomeFolder\example.txt"
```

`findstr.exe` is an external executable for searching text, with its own option set such as `/I` and `/C:`. This syntax is also illustrative when the file does not exist.

### Should Every Built-In Be Replaced with an External Executable?

Not necessarily. Use built-ins for simple tasks suited to CMD context. Use external tools when specialized features are needed, such as searching patterns across many files or copying directory trees with retry/logging rules.

However, **external tools are dependencies** that require checking availability, version, exit codes, and permissions.

## 23. Pipelines Combining Internal Commands and External Programs

Read-only example:

```cmd
dir /b | findstr.exe /I /C:".txt"
```

Here:

1. `dir` is a CMD **internal** command.
2. `|` is the **pipeline operator** parsed by CMD.
3. `findstr.exe` is an **external** process.
4. STDOUT of the left side becomes STDIN of the right side via the pipe mechanism.

This is a tool for observing filenames, without modifying data.

### Understand the Example's Limitations

- `findstr /C:".txt"` searches for the literal string `.txt`, not necessarily matching only the **`.txt` extension**; a name like `notes.txt.bak` can also match.
- Text encoding and code pages can affect non-ASCII filenames.
- When one side of a pipeline fails, CMD does not provide a Bash-style `pipefail` by default to summarize all statuses.
- Do not treat receiving output from the right side as proof that every command succeeded.

If you need to check files strictly by extension in a script, choose tools and syntax with an appropriate contract.

## 24. Pipelines Can Create a Child CMD for Internal Commands

In CMD, each side of a pipeline can be executed in **a separate command processor context**, especially for built-ins or command groups. Therefore, `set` variable or `cd` directory changes on the left side **should not be expected** to persist in the parent CMD after the pipeline.

Counterexample for reasoning:

```cmd
set "LAB_PIPE=before"
echo data | set "LAB_PIPE=after"
echo %LAB_PIPE%
```

Do not use the second line as a way to modify a parent variable. `set` in a pipeline branch is not a reliable assignment for passing state to the calling shell, and piped `data` input is not an environment-variable API.

**Principle:** Pipelines pass **data through streams**, not bidirectional environment updates between processes.

If you need a result from an external program, use validated stdout data or an explicitly managed file; do not expect an external child to update the parent CMD's variables.

## 25. Redirection Applies to Both Built-Ins and External Programs

CMD handles redirection such as:

```cmd
dir /b > "listing.txt"
```

or:

```cmd
where.exe cmd.exe > "where-result.txt"
```

Both commands can write output files. **The `>` part is CMD syntax**; it does not prove the command on the left is internal.

Common symbols:

| Symbol | Basic effect |
| --- | --- |
| `>` | Writes stdout to a file, potentially **truncating/overwriting** old contents. |
| `>>` | Appends stdout to a file. |
| `<` | Reads stdin from a file. |
| `2>` | Redirects stderr. |
| `2>&1` | Points stderr to where stdout is pointing at the moment of application. |
| `|` | Creates a pipeline between commands. |

**Warning:** Examples with `>` create or overwrite files. Do not run them on important filenames. When practicing, use a dedicated lab directory with verified paths.

## 26. Redirection Order Can Change the Result

Compare in CMD:

```cmd
external-tool.exe > result.log 2>&1
```

with:

```cmd
external-tool.exe 2>&1 > result.log
```

In the first pattern, stderr is directed to the same destination as stdout (the file). In the second pattern, stderr may still go to the stdout destination **before** stdout is redirected to the file.

This is a **CMD redirection rule**, not an internal feature of `external-tool.exe`.

Similarly, a built-in like `dir` can redirect output under those same rules. Understand the command processor **wrapping the call** before analyzing an executable's options.

## 27. `&`, `&&`, `||` Are CMD Operators, Not Part of Program Names

Examples:

```cmd
echo first & echo second
```

CMD executes both commands in sequence whether the first succeeds or fails.

```cmd
where.exe cmd.exe && echo found
```

`echo found` runs only if the preceding command returns a success status per `&&` rules.

```cmd
where.exe nonexistent-file-name-zzzz.exe || echo not found
```

The second part runs only when the preceding command fails.

### Security

If you concatenate user data into a string for `cmd /c`, characters `&`, `|`, `<`, `>`, and quotes can alter **command structure**. Do not use:

```text
cmd.exe /c "echo <untrusted input>"
```

as a way to pass arbitrary data to a process. Prefer APIs accepting argv/files/stdin and invocation methods that do not re-parse data via CMD.

## 28. `%VARIABLE%` Is Expanded by CMD Before Running the Command

In CMD:

```cmd
set "LAB_NAME=demo"
echo %LAB_NAME%
```

`%LAB_NAME%` is replaced by CMD with its corresponding value during command parsing.

This also applies when the following command is an **external executable**:

```cmd
where.exe "%ComSpec%"
```

If `%ComSpec%` contains the path to `cmd.exe`, CMD substitutes the value before `where.exe` receives the argument. `where.exe` does not interpret `%ComSpec%` syntax in the CMD style itself; that is a step performed by the calling shell.

### Difference Inside a Parenthesized Block

In batch:

```bat
set "LAB_COUNT=before"
(
    set "LAB_COUNT=after"
    echo Inside percent expansion: %LAB_COUNT%
)
```

CMD can expand `%LAB_COUNT%` for **the entire block** during pre-parsing, causing the printed value to be `before` instead of `after`.

This is behavior of the **CMD parser**, independent of whether `echo` is a built-in.

## 29. Delayed Expansion and Warnings About `!`

In a batch file you can use:

```bat
@echo off
setlocal EnableDelayedExpansion

set "LAB_COUNT=before"

(
    set "LAB_COUNT=after"
    echo Inside delayed expansion: !LAB_COUNT!
)

endlocal
```

`!LAB_COUNT!` is expanded via delayed expansion, useful inside loops/command blocks.

**Important limitation:** When delayed expansion is enabled, data containing `!` can be altered if placed in the right parsing context. Do not unconditionally enable `EnableDelayedExpansion` when handling paths or untrusted text containing `!`.

`setlocal`/`endlocal` managing CMD variables is another example showing that **internal commands** can affect shell state directly.

## 30. `setlocal`/`endlocal` Is Not Like Creating a New Process

In batch:

```bat
@echo off
set "LAB_MODE=outer"

setlocal
set "LAB_MODE=inner"
echo During local scope: %LAB_MODE%
endlocal

echo After endlocal: %LAB_MODE%
```

Meaning:

- `setlocal` creates a local environment scope per CMD rules.
- `set` inside that scope changes local state.
- `endlocal` ends the scope to restore the previous environment.

This is not the same mechanism as `cmd.exe /c` creating **another process**. Both approaches can isolate changes, but their data/status propagation paths differ.

### When Writing Production Scripts

Prefer starting batches with:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
```

when appropriate for the script content. After an external call, capture `ERRORLEVEL` immediately, avoiding unrelated checks/logging commands that could overwrite the code to return.

## 31. `ERRORLEVEL`: A Common Status Model, Yet Not Uniform

External executables normally return a **process exit code**. Built-ins can also affect CMD's error state, though exact behavior **varies by command and option**.

Deterministic example with a child CMD:

```cmd
cmd.exe /d /c exit /b 7
echo Status=%ERRORLEVEL%
```

`exit /b 7` sets the exit code of the batch/command processor per context. In a normal CMD, you expect to see `7`.

### What Not to Infer

- Do not assume every successful internal command resets `ERRORLEVEL` to `0`.
- Do not assume a failed built-in always uses the same code as an external tool.
- Do not assume `ERRORLEVEL=1` always means an error the same way across all programs.
- Do not use the status of a subsequent `echo` command to infer the earlier status.
- Do not treat stderr output as proof of a nonzero exit code.

Read **each command's contract** and capture status immediately when needed.

## 32. `if errorlevel N` Means "Greater Than or Equal To"

In batch:

```bat
if errorlevel 1 (
    echo Prior command returned code 1 or higher.
)
```

Traditional `if errorlevel N` syntax tests whether **current ERRORLEVEL is greater than or equal to N**, not necessarily exactly N.

Example:

```bat
@echo off
cmd.exe /d /c exit /b 7

if errorlevel 1 echo Nonzero status observed.
if errorlevel 7 echo At least 7.
if errorlevel 8 echo This line should not run for code 7.
```

### Exact Code Comparison

When needing to branch on an exact exit code, capture `%ERRORLEVEL%` **outside a parenthesized block that might cause parse-time expansion**, then compare the value:

```bat
cmd.exe /d /c exit /b 7
set "rc=%ERRORLEVEL%"

if "%rc%"=="7" echo Exact code 7.
```

**Note:** `ERRORLEVEL` can be shadowed by an environment variable of the same name, whereas `%ERRORLEVEL%` is a dynamic pseudo-variable when unshadowed. Do not run `set ERRORLEVEL=...` in a batch to manage exit codes; use `exit /b N` and a separate variable such as `rc`.

## 33. `&&`/`||` and Status of Internal Commands

In CMD:

```cmd
where.exe cmd.exe >nul 2>nul && echo cmd.exe exists
```

the right side of `&&` runs only when `where.exe` returns a success status.

With a built-in:

```cmd
cd /d "C:\Windows" && echo Changed directory
```

`cd`'s side effect (changing the current CWD) and its status can matter to the subsequent command.

**Do not apply a single universal exit-code contract** to all internal commands, because some built-ins do not set `ERRORLEVEL` the same way. When robust logic is needed, pick commands with documented status rules and test failure cases.

## 34. `where.exe` Can Return Multiple Results

Observe:

```cmd
where.exe python.exe
```

On a machine with multiple Python installations, you may see multiple paths. This is valid; it simply reflects the files found along the search path.

### Command Lookup Pitfalls

- The first file is not guaranteed to be the version you intend to use.
- The path may be an alias/launcher rather than the final runtime.
- `PATH` differs between interactive terminals and services.
- An untrusted directory early in `PATH` can create a security risk.
- A file can disappear after `where` runs.

In strict builds/releases, **pin the executable path and version** or manage the runner's environment explicitly. Do not use `where` as a trust-verification mechanism for files.

## 35. Testing Built-Ins from PowerShell

In PowerShell, the statement:

```powershell
dir
```

is normally an alias for `Get-ChildItem`, **not CMD's built-in `dir`**.

To invoke **the actual CMD internal command**:

```powershell
& $env:ComSpec '/d' '/c' 'dir /b'
```

or:

```powershell
cmd.exe /d /c dir /b
```

These commands spawn a **CMD process** to parse and execute `dir`.

### Do Not Confuse Output Objects

- `Get-ChildItem` returns PowerShell objects in the pipeline.
- `cmd.exe /c dir` prints text according to CMD formatting and locale.
- A PowerShell script needing structured file handling should generally use `Get-ChildItem -LiteralPath` or .NET APIs, not parse `dir` text.

When switching from CMD to PowerShell, **identical command names do not guarantee identical mechanisms**.

## 36. `where` in PowerShell Is a Common Point of Confusion

In PowerShell, `where` can be an alias for `Where-Object`. Thus:

```powershell
where
```

is not necessarily the Windows executable finder.

Call explicitly:

```powershell
where.exe cmd.exe
```

to run the external Windows program.

### Inspecting PowerShell Command Resolution

```powershell
Get-Command -All where
Get-Command -All dir
Get-Command -All cmd
```

Results may show aliases, functions, cmdlets, or applications depending on the environment.

**Do not use `Get-Command dir` output to conclude CMD lost its built-in `dir`.** That is PowerShell's own command table.

## 37. Bash, Git Bash, and WSL Do Not Share CMD's Built-In List

In Bash:

```bash
cd /tmp
```

`cd` is also typically a shell builtin, yet its syntax, paths, environment variables, quoting, and exit statuses differ from CMD.

The statement:

```bash
dir
```

on a Unix-like system may run a separate executable like GNU coreutils `dir`, or another tool if `PATH` is configured; it is **not Windows CMD's built-in** merely because the name matches.

### Do Not Infer by Name

- `echo` can be a builtin in many shells, yet option/escape semantics differ.
- `set` in CMD manages environment variables; `set` in Bash has different purposes/syntax.
- `type` in CMD prints text file contents; `type` in Bash classifies commands.
- `where` in CMD/PowerShell has different meanings.
- `copy` in CMD is a built-in; POSIX typically uses external executable `cp` or corresponding utilities.

Every automation document must specify **which shell is in use**.

## 38. Command Lookup Also Depends on PowerShell, Python, Node.js Callers

A program outside CMD may create processes in different ways:

| Caller | Typical method | When CMD built-ins are needed |
| --- | --- | --- |
| CMD/batch | `dir`, `where.exe` | Call built-ins directly in CMD. |
| PowerShell | `& $exe @args` | `cmd.exe /d /c 'dir /b'` or use cmdlets instead. |
| Python | `subprocess.run([...], shell=False)` | Use `cmd.exe /d /c ...` carefully; better to use `pathlib` if only handling files. |
| Node.js | `spawn(file, args, ...)` | Use `cmd.exe` when CMD grammar is truly needed; usually prefer `fs` API. |
| Task Scheduler | Run `.exe` file or script via appropriate host. | Specify `cmd.exe` with arguments or a reviewed `.cmd`. |
| CI runner | Depends on the shell selected for the step. | Declare Windows CMD shell if the workflow needs CMD built-ins. |

**Security:** `cmd /c` examples pass data through an extra shell parser. With untrusted input, do not simply concatenate a command string. Use file/process APIs or validate inputs per contract.

## 39. Distinguishing `PATH` from an Explicit Executable Path

In a script requiring a specific executable to run:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "tool=C:\TrustedTools\tool.exe"

if not exist "%tool%" (
    echo Required executable was not found. 1>&2
    exit /b 3
)

"%tool%" --version
set "rc=%ERRORLEVEL%"

endlocal & exit /b %rc%
```

This is an **illustrative pattern**; `C:\TrustedTools\tool.exe` does not exist by default. The pattern helps because it:

- Does not rely on `PATH` to pick a different file of the same name.
- Quotes an executable path containing spaces.
- Reports a clear error when the file is missing.
- Saves the executable's status.
- Uses `endlocal & exit /b %rc%` to pass the code outside the scope in an appropriate batch context.

**However:** An `if exist` check does not prove the file is a valid or trustworthy executable. In critical operations, also verify publisher, signature/hash/version, and permissions per policy.

## 40. Passing Paths with Spaces to External Executables

In CMD:

```cmd
"C:\Program Files\Example\tool.exe" "--input" "C:\Work Files\data.txt"
```

This example makes sense only if the executable exists and is permitted to run.

Practical rules:

1. Quote the entire executable path if it contains spaces.
2. Quote input/output paths as individual arguments if they contain spaces.
3. Do not wrap the whole command of executable + arguments in **one** string expecting CMD to split it properly.
4. Do not concatenate untrusted data into `cmd /c "..."`.
5. For quotes **inside data**, understand both the CMD parser and the target executable's parser; there is no single universal escape for all tools.

### Risk Example

An `inputPath` variable containing `&` or `%` can be parsed by CMD as syntax if placed in the wrong context. Quotes keep paths with spaces together, but **do not automatically make arbitrary data safe** across multiple parsing passes.

## 41. `cmd /d /c` Acts as a Sub-Shell; Do Not Overuse It

You can write:

```cmd
cmd.exe /d /c "where.exe cmd.exe"
```

but when you are already **inside CMD**, this is an unnecessary child shell layer; you can invoke:

```cmd
where.exe cmd.exe
```

directly.

Benefits when `cmd /c` is **needed**:

- Caller is not CMD but wants a built-in.
- Exact CMD parsing/command logic is required.
- You want to isolate environment/CWD changes in a separate process.

Drawbacks:

- Adds a quoting/expansion layer.
- Spawns an extra process.
- Requires propagating status properly.
- Risks turning untrusted data into command text.
- Output/encoding may differ when captured by a runner.

Do not nest `cmd.exe /c` multiple times as a fix for quoting bugs; that usually makes the problem harder.

## 42. `/d`, `/e`, `/v` Options Belong to CMD, Not External Tools

When calling:

```cmd
cmd.exe /d /v:on /c "echo demo"
```

`/d`, `/v:on`, and `/c` are **parameters to `cmd.exe`**. They are not options of `echo`.

Whereas in:

```cmd
findstr.exe /I /C:"demo" data.txt
```

`/I` and `/C:` are options of **`findstr.exe`**.

### Rule for Pinpointing Where to Fix Errors

- Wrong command extensions, delayed expansion, or AutoRun → check **`cmd.exe`**.
- Wrong `/I`, `/R`, or regex search → check **`findstr.exe`**.
- Wrong `--version`, `--output` → check **the specific native app**.
- Wrong `%VAR%` in batch → check **CMD parsing**.

Not every option starting with `/` shares a universal meaning on Windows; each program has its own contract.

## 43. `exit` and `exit /b` Are Built-Ins Distinct from Process Termination APIs

In CMD:

```cmd
exit
```

instructs CMD to terminate per context; if typed in a CMD session you are actively using, it can **close the current window/session**.

In batch:

```bat
exit /b 4
```

ends the script/subroutine per batch context and sets return code `4` without necessarily closing the entire command interpreter.

### Lab Using Child CMD

Instead of typing `exit` directly, run:

```cmd
cmd.exe /d /c exit /b 4
echo Child exit was %ERRORLEVEL%
```

Code `4` belongs to the **child CMD** that just ended. The parent CMD remains open to run the `echo` statement.

**Do not use `exit` directly in a working terminal unless you intend to close that session.**

## 44. `pause` and `choice.exe` Differ

`pause` is a **CMD built-in** that normally prints a prompt and waits for a keypress:

```bat
pause
```

`choice.exe` is an **external executable** for selecting a value, supporting default choices and timeouts:

```cmd
choice.exe /C YN /N /T 5 /D N /M "Continue?"
```

This sample illustrates `choice.exe`'s API. In headless automation, there is no user to respond; having a timeout tool does not prove every interactive situation is handled safely.

### Notes for CI/Task Scheduler

- Do not put `pause` on automated execution paths.
- If configuration is needed, use arguments/config files.
- If destructive decisions are needed, use an appropriate approval gate.
- Do not consider `choice.exe` a built-in just because it is commonly used in batches.
- Read exit codes per `choice.exe`'s contract if using it in scripts.

## 45. `timeout.exe` Differs from Runner Timeouts

On modern Windows, `timeout.exe` is an executable usable in CMD to wait for a duration:

```cmd
timeout.exe /T 3 /NOBREAK
```

Depending on session/input conditions, it can behave differently when stdin is redirected. Some environments do not provide a suitable console.

**Do not confuse** with the GNU `timeout` utility, which runs a command with a time limit. `timeout.exe /T 3` on Windows **does not mean** "run the entire job for at most three seconds and then cancel it".

For CI, time limits must be enforced at **runner/process supervision** or an appropriate timeout API, not merely by adding a sleep command.

## 46. `copy` Is Built-In, Whereas `xcopy.exe`/`robocopy.exe` Are External

An easy-to-remember comparison:

| Command | Category | Suitable for |
| --- | --- | --- |
| `copy` | CMD built-in | Basic file copying per CMD syntax. |
| `xcopy.exe` | External utility | Copying files/directories per utility options. |
| `robocopy.exe` | External utility | Copying directory trees, retries, logging, and advanced scenarios. |

They **do not share the same syntax or exit-code contract**. In particular, `robocopy.exe` uses **bitmask exit codes**; codes `0` through `7` typically indicate non-failure copy outcomes, while `8` and above indicate copy errors per documentation.

Illustrative check concept after an **approved** `robocopy.exe` run:

```bat
robocopy.exe "source" "destination" /E
set "rc=%ERRORLEVEL%"

if %rc% GEQ 8 (
    echo Robocopy reported copy failures. 1>&2
    exit /b %rc%
)
```

**Do not run this example without verified and approved source/destination**: it can create and overwrite files at the destination. Labs use read-only commands rather than testing real data copying.

## 47. `for` and `forfiles.exe` Are Not the Same

`for` is a **CMD internal construct**:

```cmd
for %F in (*.txt) do @echo %F
```

When typed **directly in CMD**, use `%F`. When written in a batch file:

```bat
@echo off
for %%F in (*.txt) do echo %%F
```

use `%%F`. This is a batch parser rule, not an external program option.

Meanwhile, `forfiles.exe` is an external utility for selecting files by criteria, with its own syntax and the ability to **launch commands** via options. Do not view `forfiles.exe` as a verbose form of CMD `for`; each tool has a different contract.

## 48. `if` Is Built-In, but the Command After It Can Be External

In batch:

```bat
@echo off

if exist "sample.txt" (
    echo File exists.
) else (
    echo File missing.
)
```

This combines the **internal commands** `if` and `echo`.

With the same condition:

```bat
@echo off
if exist "sample.txt" (
    findstr.exe /I /C:"hello" "sample.txt"
)
```

`if` is the built-in controlling whether **external `findstr.exe`** runs.

### Why Is the Difference Helpful?

- If the condition fails → usually inspect the path and CMD syntax.
- If `findstr.exe` is missing → check external dependencies/`PATH`.
- If regex/search fails → check `findstr.exe` options.
- If the batch breaks when `)`/`&` appear in a path → check CMD parser/quoting.

A batch snippet can combine multiple error layers; do not blame every failure on "CMD could not find the command".

## 49. When an Internal Command Is Invoked from Another Shell

Applications sometimes ask to "run `set`, then run another tool and preserve the variable". An incorrect model:

```text
Process A
  ├── spawn cmd.exe /c set DEMO=1
  └── spawn tool.exe  (expecting tool to see DEMO=1)
```

The child CMD in the first branch cannot update Process A's environment. The subsequent branch does not inherit that variable.

Correct model:

```text
Process A
  └── spawn cmd.exe /c "set DEMO=1 && tool.exe"
```

However, **concatenated CMD strings** are only suitable when command parts are constants/trusted and quoting is properly designed. A better approach with dynamic data is to **set environment variables directly in Process A's spawn configuration** and launch `tool.exe` directly, avoiding an intermediate shell parser.

### For PowerShell

```powershell
$env:LAB_DEMO = '1'
& $exe '--check'
```

sets the environment in the current PowerShell and then invokes the executable in that same session, if the application needs to see the variable.

## 50. Command Chains and `|` Do Not Create a "New" Program

A statement:

```cmd
dir /b | sort.exe
```

does not have an executable named `dir | sort`. CMD parses **two commands** and connects stdout/stdin.

A statement:

```cmd
where.exe cmd.exe && echo found
```

does not have an executable named `where.exe cmd.exe && echo found`.

This is why APIs expecting **an executable filename** cannot take a whole CMD statement as a "process name". To handle pipelines and `&&`, the caller must either:

- Consciously invoke **CMD** and accept the CMD parser, or
- Use process/stream APIs to connect data and conditional logic without CMD.

The internal/external distinction helps decide **whether a shell is needed as an intermediary**.

## 51. Case Study: A `.cmd` File Calling an `.exe` Program

A batch file might contain:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

where.exe cmd.exe >nul 2>nul
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    echo Dependency check failed. 1>&2
    endlocal & exit /b %rc%
)

echo Dependency found.
endlocal & exit /b 0
```

The `where.exe` line is an external command. `@echo`, `setlocal`, `set`, `if`, `echo`, `endlocal`, and `exit` are syntax/commands interpreted by CMD.

### Note on `@echo`

The `@` character at the start of a command line in batch is CMD syntax to **suppress echoing that line itself**. It does not turn `echo` into a different program.

If stdout carries structured data (CSV/JSON), `@echo off` is typically used to prevent echoing batch commands into the data stream.

## 52. Do Not Rely on Output Text to Classify a Command

Examples:

```cmd
dir /?
```

and:

```cmd
where.exe /?
```

can both print help text.

Displaying a help page, supporting `/?`, or having a single-word command name **does not** distinguish internal from external. Many built-ins and executables both support Windows-style switches.

Likewise, an executable can run very fast and look like a built-in; a built-in can perform a slow operation (such as scanning a directory tree).

**Do not use speed, output, or whether a new window appears as classification criteria.** Use the command-processor and executable-file model.

## 53. How to Read the "is not recognized" Message

A message of the form:

```text
'example-tool' is not recognized as an internal or external command,
operable program or batch file.
```

usually means CMD could not resolve the name in command position to:

1. A valid internal command.
2. A matching external executable/script along the search path and configuration.

Things to check:

- Was the name mistyped?
- Did the command start with a misplaced quote character?
- Does the executable file actually exist at the expected path?
- Are `PATH`/`PATHEXT` of the **running CMD** correct?
- Is the current directory different from expected?
- Did an environment variable in the command expand incorrectly?
- Is the command actually a **PowerShell cmdlet/Bash builtin** that does not exist in CMD?
- Did batch syntax cause a data token to be parsed by CMD as a command name?

Do not try to "fix" the message by appending `.exe` to every command: `dir.exe` normally does not exist because `dir` is internal.

## 54. Lab A — Comparing Built-Ins and Executables Read-Only

In a **CMD window** (not PowerShell), run:

```cmd
cmd.exe /d /c ver
cmd.exe /d /c dir /b
where.exe cmd.exe
where.exe where.exe
where.exe findstr.exe
```

All are read-only/display-only under normal conditions.

### Observations

1. `ver` and `dir` run via CMD internals.
2. `where.exe` is an external executable invoked directly.
3. `where.exe cmd.exe` may return multiple locations depending on the environment, not necessarily just one.
4. `where.exe` does not need to know how built-in `dir` is executed.
5. Each `cmd.exe /d /c` runs in a child CMD and exits after the command.

**Lab conclusion:** A command running successfully does not prove a file of the same name exists; `where` verifies files, not built-ins.

## 55. Lab B — `where.exe dir` Is Not a Built-In Test

Try in CMD:

```cmd
dir /b
where.exe dir
echo where exit code=%ERRORLEVEL%
```

On a machine with no matching `dir.*` file, `where.exe dir` may fail even though `dir /b` just succeeded.

### What If `where.exe dir` Returns a Result?

Inspect the path found. It may be an external file of the same name in the current directory/`PATH`. That **does not** turn CMD `dir` into an external command.

Do not run an unexpected `dir.exe` file just to test; a file matching a system command name in an untrusted location can be dangerous.

## 56. Lab C — Observing Parent and Child Environments

In CMD, use test variable names and **do not edit the Registry**:

```cmd
set "LAB_PARENT_TOKEN=outside"
echo Parent before: %LAB_PARENT_TOKEN%

cmd.exe /d /c "set LAB_PARENT_TOKEN=inside"

echo Parent after: %LAB_PARENT_TOKEN%
```

The parent is expected to remain `outside`.

To inspect in detail, you could launch a child CMD running a separate script with `set` and `echo`, though it is **unnecessary** for this lab. The key property has been observed: a child does not update the parent's environment.

### Cleaning Up the Test Variable in the Same CMD

```cmd
set "LAB_PARENT_TOKEN="
```

In CMD, an empty assignment like this removes the variable from the current process's environment. If the variable already had a value before the lab, **do not run this cleanup and lose old data**; better to open a fresh CMD solely for the lab or capture the original value beforehand.

## 57. Lab D — Comparing Parent and Child `cd`

In CMD:

```cmd
cd
cmd.exe /d /c "cd /d C:\Windows & cd"
cd
```

Expected: the `cd` inside the child prints `C:\Windows` if the directory is accessible, while the final `cd` prints **the parent CMD's directory**.

This checks via output inspection without modifying files. Use a real system path in your environment; if Windows is installed elsewhere or policy blocks access, pick an authorized lab directory.

**Do not run `cd` directly in the parent if the goal is to verify child isolation.**

## 58. Lab E — Comparing Status from External Commands and Built-Ins

In CMD:

```cmd
where.exe cmd.exe >nul 2>nul
echo Found command rc=%ERRORLEVEL%

cmd.exe /d /c exit /b 7
echo Child CMD exit rc=%ERRORLEVEL%
```

Expected:

- `where.exe cmd.exe` normally succeeds on a valid Windows system.
- `cmd /d /c exit /b 7` returns code `7` to the parent.

### Why Capture Immediately?

If you run another command between the call you want to measure and `echo`, `ERRORLEVEL` can change. The lab puts `echo` right after the command. In production batches, it is usually best to run:

```bat
set "rc=%ERRORLEVEL%"
```

right after the external command and then use `%rc%` for subsequent branches.

## 59. Lab F — Classifying via Help Without Modifying the System

In CMD:

```cmd
dir /?
set /?
cmd.exe /?
where.exe /?
findstr.exe /?
```

These commands can print many lines of help. You can run each command individually.

Questions:

- Are `dir` and `set` external executables just because they print help? **No.**
- Is `cmd.exe` an internal command? **No**; it is the command interpreter executable.
- Are `where.exe` and `findstr.exe` built-ins? **No**; they are external programs.
- Does help clearly explain options and limitations? **Possibly**, depending on version.

### Do Not Use Data-Writing Commands in Labs

There is no need to test `del /?`, `reg add`, `robocopy /MIR`, `format`, or permission-modifying commands to learn the distinction. If you want to read their docs, read official documentation only without executing real operations.

## 60. Calling-Environment Comparison Matrix

| Call | Receiving shell/parser | Interpretation |
| --- | --- | --- |
| CMD: `dir` | CMD | CMD built-in. |
| CMD: `where.exe dir` | CMD → where.exe | Searches for files named `dir`; does not query built-ins. |
| CMD: `where.exe cmd.exe` | CMD → where.exe | Searches for executable `cmd.exe`. |
| CMD: `set "X=1"` | CMD | Changes variable in current CMD process. |
| CMD: `cmd /d /c "set X=1"` | Parent CMD → Child CMD | Changes variable in child CMD; does not return state to parent. |
| CMD: `dir /b \| findstr.exe /I txt` | CMD and pipeline | Built-in connects stdout to external executable. |
| PowerShell: `dir` | PowerShell | Normally alias for `Get-ChildItem`. |
| PowerShell: `where.exe cmd.exe` | PowerShell → external | Searches for executable via `where.exe`. |
| PowerShell: `cmd /d /c dir` | PowerShell → Child CMD | Calls CMD built-in via intermediate shell. |
| Bash: `type cd` | Bash | Checks command type per Bash, does not query CMD. |

**Conclusion:** The same names `dir`, `where`, `set` can carry different meanings when **the shell owning the command line** differs.

## 61. Common Errors and How to Handle Them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `where.exe dir` does not find `dir`. | `dir` is a built-in, no file needed. | Do not use `where` to check built-ins. |
| `cd.exe` does not exist. | `cd` is handled by CMD. | Use `cd` in CMD or the calling language's API. |
| PowerShell `dir` prints different objects than CMD. | `dir` is alias for `Get-ChildItem`. | Use `cmd /d /c dir` when CMD is genuinely needed. |
| CMD reports `Get-ChildItem` unrecognized. | It is a PowerShell cmdlet. | Run in PowerShell or use a CMD equivalent. |
| `where` in PowerShell filters objects. | Alias for `Where-Object`. | Call `where.exe`. |
| Task Scheduler won't run `dir` as an executable. | No `dir.exe` exists to launch directly. | Run `cmd.exe /d /c ...` or use file APIs. |
| Batch calls child batch and never returns. | Missing `call` in batch flow. | Use `call another.cmd` if return is needed. |
| `set` in child doesn't change parent. | Environments are per-process. | Set env in caller or pass env on spawn. |
| `cd` in pipeline doesn't change parent folder. | Pipe stages have separate process context. | Place `cd` directly in the CMD that should change. |
| `findstr.exe` is not found. | `PATH`/OS/tool availability. | Check executable, path, and version. |
| `.cmd` file runs differently from `.exe` of same name. | Different parser and batch semantics. | Specify explicit path/extension. |
| `copy.cmd` doesn't override `copy`. | `copy` has a built-in of the same name. | Choose clear names and call files by path if needed. |
| Path with spaces invokes the wrong command. | Quotes do not enclose executable path. | Quote executable and each path argument. |
| `start "path.exe"` fails to open intended file. | First quoted argument is window title. | Use `start "" "path.exe"`. |
| `echo` leaks into JSON/CSV output. | Batch echoes commands or debug text. | `@echo off`, stdout for data, stderr for errors. |
| `ERRORLEVEL` doesn't reflect earlier step. | Checked too late or built-in has different semantics. | Capture immediately and read command contract. |
| `if errorlevel 1` matches code 7 too. | Checks **>= N**, not equality. | Compare exact code via captured variable if needed. |
| `for %F` fails inside batch file. | Batch requires `%%F`. | Distinguish console vs. `.bat` syntax. |
| Variable in `(...)` block keeps old value. | `%VAR%` parse-time expansion. | Use delayed expansion or split structure. |
| Data containing `!` is altered. | Delayed expansion is active. | Pick proper expansion mode and validate. |
| Runner resolves wrong executable of same name. | `PATH`/`PATHEXT`/current dir precedence. | Pin paths and verify trust/version. |
| `cmd /c` with user input runs unintended actions. | Injection via CMD metacharacters. | Do not embed data in command text; use API/argv. |
| `timeout.exe` does not limit job runtime. | Sleep command, not a supervisor timeout. | Use dedicated runner/process timeouts. |

## 62. Self-Check Exercises

### Exercise 1 — Classify `dir`

**Question:** In CMD, is `dir` internal or external?

**Answer:** It is a **CMD internal command**. It does not need a `dir.exe` file.

### Exercise 2 — Classify `where.exe`

**Question:** What is `where.exe`?

**Answer:** It is an **external program** used to find files matching a command name/pattern; it is not CMD's built-in lookup table.

### Exercise 3 — `where` Does Not Find It

**Question:** `dir /b` works, yet `where.exe dir` reports not found. Is there a contradiction?

**Answer:** No. `dir` is a built-in; `where.exe` only finds files. Even if a machine had an external file named `dir.exe`, `where.exe` might find that file without changing the built-in nature of CMD `dir`.

### Exercise 4 — `cd`

**Question:** Why is `cd` a classic example of an internal command?

**Answer:** It needs to change the **current directory of the running CMD process**. A child executable cannot directly modify its parent's CWD.

### Exercise 5 — `set`

**Question:** Does `set "X=1"` in a child CMD make the parent see `X=1`?

**Answer:** No. A child process has its own environment; changes do not propagate back up to the parent.

### Exercise 6 — `.cmd`

**Question:** A `build.cmd` file contains only `echo`, `if`, and `set`. Is the file itself an internal command?

**Answer:** No. A `.cmd` file is an **external batch script** interpreted by CMD; the lines inside can be built-ins.

### Exercise 7 — `copy` and `robocopy.exe`

**Question:** Which command is built into CMD?

**Answer:** `copy` is built-in; `robocopy.exe` is an external executable with different options/exit codes.

### Exercise 8 — `start`

**Question:** Is `start` internal or external if it can open another program?

**Answer:** `start` is a **CMD internal command**; its effect can be launching an external executable.

### Exercise 9 — Path with Spaces for `start`

**Question:** Why is `start "" "C:\Program Files\...\tool.exe"` commonly written?

**Answer:** The first quoted argument to `start` is interpreted as the **window title**; `""` sets an empty title so the path is properly treated as the command.

### Exercise 10 — `PATHEXT`

**Question:** What does `PATHEXT` affect?

**Answer:** It lists the extensions CMD can try when resolving executables/scripts by extensionless name; it is not a list of built-ins.

### Exercise 11 — `PATH`

**Question:** Is adding a directory to `PATH` needed for CMD to understand `echo`?

**Answer:** No. `echo` is already a built-in; `PATH` primarily participates in locating **external executables**.

### Exercise 12 — `cmd /c`

**Question:** Why does calling `dir` from an application using `CreateProcess` normally require `cmd.exe /c dir`?

**Answer:** Because `dir` is a CMD command, not a standalone executable that can be launched directly.

### Exercise 13 — `/c` and `/k`

**Question:** Which option runs to completion and exits?

**Answer:** `/c`; `/k` keeps the command interpreter running. In automation, `/k` is normally avoided unless there is a specific reason.

### Exercise 14 — `call`

**Question:** When batch A wants to run batch B and then continue the lines after it, which built-in is typically used?

**Answer:** `call B.cmd` per batch rules.

### Exercise 15 — Pipeline

**Question:** What components make up `dir /b | findstr.exe txt`?

**Answer:** `dir` is a built-in, `|` is a CMD operator, and `findstr.exe` is an external executable.

### Exercise 16 — Redirection

**Question:** Does `>` apply only to external executables?

**Answer:** No. CMD performs redirection for both built-ins and external programs; `>` can overwrite/truncate files.

### Exercise 17 — `%VAR%`

**Question:** Why can `%X%` inside a `(...)` block still show the old value after `set X=...`?

**Answer:** CMD normally expands percent variables across the whole block at parse time. If you need the updated value in the same block, delayed expansion can be used per appropriate rules.

### Exercise 18 — `ERRORLEVEL`

**Question:** Is `if errorlevel 3` true when the code is `7`?

**Answer:** Yes. This syntax tests **greater than or equal to `3`**, not exact equality to `3`.

### Exercise 19 — Console vs. Batch `for`

**Question:** Why use `%F` when typing directly, but `%%F` inside a batch file?

**Answer:** That is the CMD parser rule for `for` in the two contexts.

### Exercise 20 — PowerShell `dir`

**Question:** Does PowerShell `dir` always invoke CMD built-in `dir`?

**Answer:** No. It is usually an alias for `Get-ChildItem`; to have CMD execute `dir`, use `cmd.exe /d /c dir` or `$env:ComSpec` appropriately.

### Exercise 21 — Security

**Question:** Why is `cmd.exe /c "echo $untrusted"` in a wrapper more dangerous than calling an API directly?

**Answer:** Untrusted data passes through the **CMD parser** and may contain metacharacters that change command structure. Do not use string concatenation to pass arbitrary data.

### Exercise 22 — Checking Dependencies

**Question:** Can `where.exe ping.exe` verify everything about `ping.exe`?

**Answer:** No. It only helps locate files along the search path; you still need to check file origin, executability, version, permissions, and exit codes as required.

### Exercise 23 — `timeout`

**Question:** Why is `timeout.exe /T 5` not equivalent to limiting the entire program to at most five seconds?

**Answer:** It is a **waiting** utility, not a job supervisor/cancellation mechanism.

### Exercise 24 — Classifying Multiple Names

**Question:** Classify `echo`, `setlocal`, `for`, `where.exe`, `findstr.exe`, `choice.exe`, `start`.

**Answer:** Built-ins: `echo`, `setlocal`, `for`, `start`. External executables: `where.exe`, `findstr.exe`, `choice.exe`.

## 63. Checklist Before Putting a Batch into Automation

- [ ] Identified the **executing shell** as CMD, PowerShell, Bash, or another runner?
- [ ] Distinguished internal commands from external executables/scripts?
- [ ] Avoided using `where.exe` to conclude a built-in "does not exist"?
- [ ] Verified required external executables are found at trusted paths?
- [ ] Understood `PATH` and `PATHEXT` inside the **actual running process**?
- [ ] Avoided relying on a current directory that can vary in CI/Task Scheduler?
- [ ] Used the exact path and extension when a specific executable is needed?
- [ ] Quoted the executable path and every input path containing spaces?
- [ ] If using `start`, reserved the window title position properly?
- [ ] If using `call`, verified the need to return to the calling batch?
- [ ] Distinguished `cmd /c` from `/k` and the reason for `/d`?
- [ ] Avoided needlessly nesting `cmd /c` just to launch an `.exe` directly?
- [ ] Avoided passing untrusted data into command text for `cmd /c`?
- [ ] Understood `&`, `&&`, `||`, `|`, `>`, `<` at the CMD layer?
- [ ] Avoided using pipelines to pass environment changes from child to parent?
- [ ] If using `setlocal`, defined the scope and how `ERRORLEVEL` is returned?
- [ ] Handled parse-time `%VAR%` inside parenthesized blocks?
- [ ] If delayed expansion is enabled, accounted for data containing `!`?
- [ ] Captured external command status **immediately after execution**?
- [ ] Avoided confusing `if errorlevel N` with equality comparison?
- [ ] Avoided assuming all nonzero exit codes across tools share the same meaning?
- [ ] Separated data stdout from diagnostic stderr?
- [ ] Avoided placing `pause` in headless execution paths?
- [ ] Avoided using `timeout.exe` as an overall process deadline?
- [ ] Avoided write/delete commands (`del`, `rd`, `robocopy /MIR`) in observation labs?
- [ ] Tested built-ins, executables, and batches separately in an isolated CMD?
- [ ] Verified the same script when invoked from PowerShell or CI if applicable?
- [ ] Restricted file/directory permissions and verified executable names are not shadowed?
- [ ] Provided explicit exit codes for callers and kept secrets out of logs?

## 64. Official Reference Documentation

Cross-check against your deployed Windows/CMD version:

1. [Microsoft Learn — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/windows-commands).
2. [Microsoft Learn — `cmd`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).
3. [Microsoft Learn — `where`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/where).
4. [Microsoft Learn — `dir`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/dir).
5. [Microsoft Learn — `set`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/set_1).
6. [Microsoft Learn — `for`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/for).
7. [Microsoft Learn — `call`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/call).
8. [Microsoft Learn — `start`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/start).
9. [Microsoft Learn — `if`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if).
10. [Microsoft Learn — `robocopy`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy).
11. [Microsoft Learn — PowerShell `about_Command_Precedence`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_command_precedence).

**Limitation:** Built-in lists, options, default extensions, and executable availability can vary across Windows versions, shell configurations, and organizational policies. Before deploying critical batches, verify help/command resolution and exit codes on **the actual target host**.

## 65. Summary

**Internal commands** are commands provided directly by **`cmd.exe`**, such as `dir`, `cd`, `set`, `echo`, `if`, `for`, `call`, and `start`; they do not require an executable of the same name. **External programs** such as `where.exe`, `findstr.exe`, `ping.exe`, and `robocopy.exe` are located by file/path and executed via Windows mechanisms. A `.cmd`/`.bat` file is an external script file interpreted by CMD, even if its contents consist purely of built-ins.

`where.exe` locates **files**, rather than listing CMD built-ins. `PATH` and `PATHEXT` primarily participate in command resolution for external programs, while `cmd.exe /c` lets another shell ask CMD to process internal commands. Built-ins that alter environment/CWD affect **the current CMD**, whereas if run in a **child process**, those changes do not automatically propagate back to the parent shell.

Finally, CMD parses `&`, `&&`, `||`, pipelines, redirection, and `%VAR%` **before** an external program receives its arguments. Therefore, when invoking from PowerShell, Python, or CI, choose the right shell or API, quote paths properly, verify real executables, capture `ERRORLEVEL` immediately after critical steps, and avoid turning untrusted data into code for `cmd /c`.

When you clearly understand the boundaries between **command processor**, **executable**, **batch script**, and **process state**, you know exactly which commands can be invoked directly, which require CMD, and how to troubleshoot safely and verifiably.
