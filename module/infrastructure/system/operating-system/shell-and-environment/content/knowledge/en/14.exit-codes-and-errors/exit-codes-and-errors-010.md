# `ERRORLEVEL` in CMD and Batch Scripts

> **Chapter:** Exit Codes and Errors
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell to automate work safely and testably.

An automated task on Windows runs a backup program, checks log files, and moves on to the next step. Many status lines may appear on screen, yet the critical question for a `.bat` or `.cmd` script is: **What code did the just-finished program return, and what does that code mean?**

In **Command Prompt (CMD)**, this status is usually referred to as **`ERRORLEVEL`**. It corresponds to the previous program's exit code, yet using it involves two forms that are easily confused:

- `if errorlevel N` is a **threshold check**: true when the current status code is **greater than or equal to `N`**.
- `%ERRORLEVEL%` is a **variable-like expansion** in CMD when command extensions are active, normally reflecting the current code unless an environment variable with the same name shadows it.

These two forms are not identical. Furthermore, CMD has a rule of **expanding variables before running an entire parenthesized command block**, causing `echo %ERRORLEVEL%` inside `(...)` to print the **old value**. This lesson explains those rules, along with `exit /b`, `call`, `setlocal`, `&&`, `||`, pipelines, and tools like `findstr` and `robocopy`, to help you design batch scripts with accurate exit codes.

## 1. Learning Objectives

After this lesson, you can:

1. Explain `ERRORLEVEL` in CMD and distinguish the **actual exit code** from stdout/stderr text.
2. Predict `if errorlevel N` conditions accurately and test thresholds in **descending order** when classifying errors.
3. Read and save `%ERRORLEVEL%` in the right place without losing the code to inspect.
4. Understand the difference between the **dynamic value** `%ERRORLEVEL%` and an environment variable named `ERRORLEVEL`.
5. Explain the **early `%...%` expansion** bug inside `(...)` blocks and use `!ERRORLEVEL!` with delayed expansion when appropriate.
6. Use `exit /b N`, `call :label`, `call child.cmd`, and `cmd /c` to pass exit codes between scripts.
7. Recognize the effect of `setlocal`/`endlocal` on environment scope and status codes.
8. Use `&`, `&&`, `||`, `if`, stdout/stderr redirection, and pipelines without accidentally masking errors.
9. Interpret exit codes per **each tool's contract**, especially `findstr`, `fc`, and `robocopy`.
10. Distinguish CMD's `ERRORLEVEL` from `$?` in Bash/POSIX and `$LASTEXITCODE` in PowerShell.
11. Build, test, and hand off a batch script with clear success/failure conditions.

## 2. What Is an Exit Code and How Does It Differ from Error Messages?

A Windows process can write data to standard streams and terminate with a **status code** chosen by the program. CMD tracks the control status of executed commands so subsequent commands can evaluate conditions.

```mermaid
flowchart LR
    A["CMD invokes program"] --> B["Process"]
    B --> C["stdout: data"]
    B --> D["stderr: diagnostics"]
    B --> E["Exit code"]
    E --> F["ERRORLEVEL in CMD"]
    F --> G["if / && / || / parent script"]
```

| Information | Role | Automatically Determines Success? |
| --- | --- | --- |
| **stdout** | Prints results, file lists, text, or machine-readable data. | **No.** Having data does not mean the command succeeded. |
| **stderr** | Prints errors, warnings, or diagnostic info. | **No.** Having warnings can still accompany success. |
| **Exit code** | Reports status to CMD/invoking process. | **Yes**, according to the program's own convention. |

The common convention for command-line programs is:

- **`0`**: success.
- **Non-zero**: failure or a special outcome requiring interpretation per program documentation.

Do not infer that every program returns `1` on failure and `0` in all other cases. For instance, `findstr` has a "no match" code, while `robocopy` can return `1` when it **copied files successfully**. That is why `ERRORLEVEL` is a **status protocol**, not merely a Boolean error flag.

## 3. A Minimal Experiment: Producing Exit Codes 0, 7, and 12

To test without **closing your interactive CMD session**, let a **child** CMD process exit with codes you choose:

```bat
@echo off

cmd /d /c exit /b 0
echo Status after success: %ERRORLEVEL%

cmd /d /c exit /b 7
echo Status after failure: %ERRORLEVEL%

cmd /d /c exit /b 12
echo Status after another failure: %ERRORLEVEL%
```

Save as `basic-errorlevel.cmd` and run:

```cmd
cmd /d /c basic-errorlevel.cmd
```

Expected output in standard CMD when no user-set `ERRORLEVEL` environment variable shadows the dynamic value:

```text
Status after success: 0
Status after failure: 7
Status after another failure: 12
```

Explanation:

- `cmd /c` runs the command string and terminates the **child CMD** afterward.
- `/d` disables CMD AutoRun settings for the child session, making experiments reproducible.
- `exit /b N` in the child CMD sets the desired status code.
- The parent CMD observes the exit code of the just-finished child process.

**Do not type `exit N` directly in your main terminal to test:** without `/b`, `exit` can close the command interpreter session you are working in. Inside a batch file, `exit /b N` is the appropriate way to return a code to the caller without closing an interactive CMD window.

## 4. `if errorlevel N` Means **Greater Than or Equal to N**

This is the most important rule when reading batch scripts:

```cmd
if errorlevel 5 echo Status at least five
```

The condition is true if the **current code is ≥ 5**, not strictly equal to `5`.

Example:

```bat
@echo off
cmd /d /c exit /b 7

if errorlevel 1 echo At least 1
if errorlevel 5 echo At least 5
if errorlevel 7 echo At least 7
if errorlevel 8 echo At least 8
```

The first three `if` statements print their messages; `if errorlevel 8` does not print because the code is `7`.

| Current Code | `if errorlevel 1` | `if errorlevel 5` | `if errorlevel 8` |
| ---: | :---: | :---: | :---: |
| `0` | False | False | False |
| `1` | True | False | False |
| `5` | True | True | False |
| `7` | True | True | False |
| `8` | True | True | True |
| `12` | True | True | True |

### What Does `if not errorlevel N` Mean?

It negates the threshold check:

```cmd
if not errorlevel 1 echo Status below 1
```

This means the code is **less than `1`**, not an arithmetic "equal to `0`" check in every case. For programs returning only non-negative codes, it is often used to recognize `0`; however, if a process returns a negative code as observed by CMD, `not errorlevel 1` must be understood as a **threshold comparison**, not an equality operator.

**Microsoft Learn documentation:** [IF — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if) confirms `if errorlevel number` is true when the returned code is **greater than or equal to** that number.

## 5. Classifying Multiple Codes Using Descending Thresholds

Suppose an application defines:

- `0`: success.
- `1`–`3`: warning or minor condition.
- `4`–`7`: processing failure requiring investigation.
- `8` and above: severe failure.

**If using `if errorlevel`, you must check higher thresholds first:**

```bat
@echo off
cmd /d /c exit /b 7

if errorlevel 8 (
    echo Severe failure
) else if errorlevel 4 (
    echo Processing failure
) else if errorlevel 1 (
    echo Warning or special condition
) else (
    echo Success
)
```

With code `7`, the output is `Processing failure`. If `if errorlevel 1` were checked **first**, it would match every code `1`, `4`, `7`, `8`..., preventing higher classification branches from ever running.

The `) else (` syntax must stay properly positioned for CMD's block parser. Do not split `else` onto a separate standalone statement if you want to keep its association with `if`.

### Checking an Exact Specific Code

When you need to test **strictly equal to** `7` rather than `≥7`, capture the value into a separate variable and compare:

```bat
@echo off

cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"

if "%rc%"=="7" (
    echo Exactly seven
) else (
    echo Another result
)
```

The `set "rc=..."` idiom reduces the risk of trailing spaces sneaking into the assigned value. Ideally, **capture status right after the program to check** before logging or running other commands.

## 6. `%ERRORLEVEL%` Is Expansion, Not `if errorlevel` Syntax

In CMD with **command extensions** enabled, when no real environment variable named `ERRORLEVEL` exists, the expansion:

```cmd
echo %ERRORLEVEL%
```

retrieves the **dynamic status value** CMD is tracking. This is the usual way to **print, store, or compare** the code.

Meanwhile:

```cmd
if errorlevel 7 echo At least seven
```

is **dedicated conditional syntax** inspecting the status code without requiring `%ERRORLEVEL%` expansion.

These two forms **cannot be swapped mechanically**:

| Syntax | Function | Notes |
| --- | --- | --- |
| `if errorlevel 7 ...` | Tests current code **≥ 7**. | Not an equality check. |
| `echo %ERRORLEVEL%` | Expands value for display. | Subject to expansion rules and shadowing env vars. |
| `set "rc=%ERRORLEVEL%"` | Captures code as text into `rc`. | Run immediately after the target command and outside blocks when appropriate. |
| `if "%rc%"=="7" ...` | Compares **saved value** against string `7`. | Useful after subsequent commands have run. |
| `if %rc% GEQ 8 ...` | Numeric comparison via `GEQ` with extensions enabled and valid `rc`. | Must ensure the value is numeric and non-empty. |

### Never Create Your Own Variable Named `ERRORLEVEL`

An easily overlooked pitfall: `%ERRORLEVEL%` can be shadowed by a **real environment variable of the same name**.

Illustrative example inside a `setlocal`-scoped batch script:

```bat
@echo off
setlocal EnableExtensions

set "ERRORLEVEL=custom-text"
cmd /d /c exit /b 7

echo Expanded value: %ERRORLEVEL%
if errorlevel 7 echo Numeric condition still checks the process status

endlocal
```

When a real environment variable named `ERRORLEVEL` is defined, `%ERRORLEVEL%` can print `custom-text` instead of the status code. Meanwhile, the `if errorlevel 7` condition syntax still inspects the process status per CMD semantics.

**Rule:** Never use `set ERRORLEVEL=...` to "simulate" an exit code. To report a clear code from a command or batch file, use `exit /b N`, or run a process returning that code and capture `%ERRORLEVEL%`. Use distinct variable names like `rc`, `result_code`, or `copy_status` to store results.

## 7. Save the Code Right After a Potentially Failing Command

In longer scripts, the exit code is not a permanent "error history." Subsequent commands can alter the status—or fail to alter it in the way you expect.

Recommended pattern:

```bat
@echo off
setlocal EnableExtensions

cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"

echo Child returned %rc%

if "%rc%"=="0" (
    echo Success
) else (
    echo Failed with code %rc%
)

endlocal & exit /b %rc%
```

On the final line, `%rc%` is expanded before `endlocal` discards local variables, allowing the saved code to be returned via `exit /b`. In real scripts, keep `endlocal & exit /b %rc%` **outside** multi-line parenthesized blocks when relying on `%...%` expansion.

### Why Not Run `echo` Before Reading Status?

```bat
some-program.exe
echo Logging something
echo Status is %ERRORLEVEL%
```

This snippet does not guarantee the final code belongs to `some-program.exe`: another command executed in between. Some builtins like `echo` may leave prior error status untouched, yet **relying on that is brittle design**. Capture first, log second.

### Does `set "rc=%ERRORLEVEL%"` Alter `ERRORLEVEL`?

The purpose of that line is **saving the value into `rc`**, not using `set` as a way to set an exit code. Do not inspect `set`'s own status afterward as if it were the previous program's status. Once `rc` is captured, base all checks on **`rc`** or return it via `exit /b %rc%`.

## 8. `(...)` Blocks: Why `%ERRORLEVEL%` Can Be an **Old** Value

CMD typically reads and expands `%NAME%` references when **parsing an entire parenthesized command block**, before executing the statements inside one by one. This causes a very common batch bug.

Example:

```bat
@echo off
setlocal EnableExtensions

cmd /d /c exit /b 0

(
    cmd /d /c exit /b 7
    echo Inside block: %ERRORLEVEL%
)

echo After block: %ERRORLEVEL%
endlocal
```

In standard CMD:

```text
Inside block: 0
After block: 7
```

Why?

1. Before the `(...)` block, the status is `0`.
2. CMD parses the entire block and substitutes `%ERRORLEVEL%` with the value **at the time the block was parsed**.
3. The child CMD inside the block returns code `7`.
4. The line `echo Inside block: %ERRORLEVEL%` had already been expanded beforehand to `echo Inside block: 0`.
5. After the block finishes, `echo After block: %ERRORLEVEL%` is parsed at a new step and sees code `7`.

**The same rule applies to `%rc%`** if assigned and referenced inside the same block:

```bat
(
    cmd /d /c exit /b 7
    set "rc=%ERRORLEVEL%"
    echo Saved: %rc%
)
```

With standard percent expansion, both `%ERRORLEVEL%` and `%rc%` can be expanded **before the commands inside the block execute**, causing `rc` to get the old value and `echo` to print wrong information.

### This Is Not a Race Condition

It is **CMD's parse/expand rule**, not a child process running too fast or too slow. Adding `timeout` or `ping` to "wait for the variable to update" will never fix the root cause. You must fix **how variables are expanded** or restructure the block.

## 9. Delayed Expansion with `!ERRORLEVEL!`

CMD provides **delayed environment variable expansion**: when enabled, `!NAME!` syntax is expanded near the execution time of each command instead of expanding `%NAME%` for the entire block up front.

Example:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

cmd /d /c exit /b 0

(
    cmd /d /c exit /b 7
    set "rc=!ERRORLEVEL!"
    echo Captured inside block: !rc!
)

endlocal & exit /b %rc%
```

Expected output:

```text
Captured inside block: 7
```

`!ERRORLEVEL!` reads the status after the child process exits; `!rc!` reads the variable just assigned in the block. The last line sits **outside the block**, so `%rc%` expands before `endlocal` at the right moment.

### `setlocal` Also Affects `ERRORLEVEL`

Per Microsoft documentation, `setlocal EnableDelayedExpansion` or options like `EnableExtensions`, `DisableExtensions`, etc., set status to **`0`** when applied successfully; `setlocal` **without arguments** sets status to **`1`**. Therefore, **do not run `setlocal` between a command to check and the step capturing its code** if you want to preserve that command's status.

```bat
@echo off

cmd /d /c exit /b 7
setlocal EnableDelayedExpansion
echo Code now: !ERRORLEVEL!
endlocal
```

The value observed at `echo` is no longer guaranteed to be `7`, because `setlocal` just altered the status itself. Enable `setlocal` at the **start of the batch file** and run tasks afterward.

### Risk of `!` Characters in Data

Delayed expansion can interpret or mangle data strings containing **exclamation marks `!`**, especially when reading variables, paths, or text lines inside loop blocks. Therefore, **never enable delayed expansion blindly** in scripts processing arbitrary user data.

When you only need status checks, use `if errorlevel N` directly after the command inside a block, or move code capture **outside** the block instead of routing all data through `!NAME!`. If you genuinely must use delayed expansion with data containing `!`, design enable/disable boundaries carefully and test edge cases.

## 10. `if` Comparison Operators

When CMD has command extensions enabled, `if` supports comparison operators:

| Operator | Meaning |
| --- | --- |
| `EQU` | Equal (`==` in comparison semantics). |
| `NEQ` | Not equal. |
| `LSS` | Less than. |
| `LEQ` | Less than or equal. |
| `GTR` | Greater than. |
| `GEQ` | Greater than or equal. |

Example classifying a **saved** code:

```bat
@echo off
setlocal EnableExtensions

cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"

if %rc% GEQ 8 (
    echo Severe failure
) else if %rc% GEQ 4 (
    echo Processing failure
) else if %rc% GEQ 1 (
    echo Warning or special condition
) else (
    echo Success
)

endlocal & exit /b %rc%
```

Here `rc` comes from a known child process and holds a valid integer. **Never** place an arbitrary user-supplied string directly into `%rc%` inside `if %rc% GEQ 8`: unvalidated data can break CMD syntax or alter how the statement is parsed.

### Comparing `if errorlevel 8` vs. `if %rc% GEQ 8`

- `if errorlevel 8`: checks the current status, not a separate text variable.
- `if %rc% GEQ 8`: checks the value stored in `rc` when expanded as a valid numeric expression.
- If additional commands ran after capturing the code, `rc` may still be `7` while `if errorlevel` reflects a different status.
- Inside a `(...)` block, `%rc%` may expand early; see sections 8–9.

## 11. `exit /b N`, `exit N`, and `goto :eof`

In batch scripts, `exit /b N` is the standard way to **exit the current batch context** and return a code to the caller.

```bat
@echo off

if "%~1"=="" (
    echo Missing required argument 1>&2
    exit /b 2
)

echo Received: %~1
exit /b 0
```

- `exit /b 2`: exits the current batch with code `2`, typically an argument error per custom contract.
- `exit /b 0`: exits successfully.
- `exit N` without `/b` can close the **entire running CMD process**. That is different behavior and should not be used to return codes in child scripts if the calling session must stay open.

### Can `goto :eof` Replace `exit /b N`?

`goto :eof` exits a batch file or subroutine when command extensions are enabled, yet it **does not express an explicit exit code** like `exit /b N`.

```bat
goto :eof
```

When you must guarantee "argument error returns `2`" or "child tool returned `7` so wrapper must return `7`," use `exit /b 2` or `exit /b %rc%` so intent is clearly testable.

### Rule to Avoid Losing Codes

Do not end a batch file with an `echo` or `setlocal` statement expecting the exit status to automatically remain that of the most important task. **Save `rc`, handle errors, and finally call `exit /b %rc%`**.

## 12. `call` and Subroutines: Passing Exit Codes Across Batch Layers

In CMD, calling one `.bat` or `.cmd` **from inside another batch file** requires attention to control transfer:

```bat
call child.cmd
```

`call` runs the child batch file and **returns to the next line** in the parent batch. If the parent batch invokes another batch directly **without `call`**, control may transfer permanently to the new batch instead of returning to the rest of the parent script.

Example `parent.cmd`:

```bat
@echo off
setlocal EnableExtensions

call child.cmd
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo Child succeeded
) else (
    echo Child failed with code %rc% 1>&2
)

endlocal & exit /b %rc%
```

Example `child.cmd`:

```bat
@echo off
rem Chi minh hoa, khong thay doi he thong.
echo Doing work
exit /b 7
```

When running `parent.cmd` from another CMD, the parent batch receives code `7`, prints the message, and returns `7` to its caller. Each file is an **illustrative snippet**; this lesson does not create extra files on your machine automatically.

### Subroutines in the Same File with `call :label`

You do not need a separate child batch file. `call :label` invokes a label within the same script:

```bat
@echo off
setlocal EnableExtensions

call :check
set "rc=%ERRORLEVEL%"

echo Subroutine status=%rc%
endlocal & exit /b %rc%

:check
cmd /d /c exit /b 5
exit /b %ERRORLEVEL%
```

This pattern uses `exit /b` to **return from the subroutine** with code `5` and then lets the main script return that code outward.

**Note:** When using `call :label`, never allow main execution flow to **fall through into the subroutine label** without an explicit termination point. Place `exit /b` or `goto :eof` at the appropriate exit.

## 13. `cmd /c` and `cmd /k`: Process Scope Matters

Two common flags exist:

| Invocation | Meaning |
| --- | --- |
| `cmd /c command` | Opens CMD, runs the command, then **exits**; caller can observe the exit code. |
| `cmd /k command` | Opens CMD, runs the command, and **keeps CMD open**; unsuitable when automation expects the child process to exit promptly. |
| `cmd /d /c command` | Like `/c`, while disabling CMD AutoRun for the child session. |
| `cmd /v:on /c command` | Enables delayed expansion for the child CMD session; understand data containing `!`. |

Example:

```cmd
cmd /d /c exit /b 7
```

After the child CMD finishes, the caller can check the status. To receive the numeric native code from PowerShell, read `$LASTEXITCODE` after calling `cmd.exe`:

```powershell
& cmd.exe /d /c "exit /b 7"
$code = $LASTEXITCODE
Write-Output "CMD exit code: $code"
```

Note: Passing command strings via `/c` follows CMD's own quoting rules, especially with `&`, `|`, `(`, `)`, quotes, or paths with spaces. For important operations, **avoid concatenating arbitrary data into a command string** for `cmd /c`; prefer invoking programs with controlled arguments or pre-authored scripts.

## 14. `setlocal`/`endlocal`: Variable Scope and Impact on Exit Codes

`setlocal` creates a local environment scope in a batch file; `endlocal` restores the previous environment scope. It helps when a script temporarily modifies `PATH`, adds helper variables, or toggles delayed expansion.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LOCAL_NOTE=demo"
echo Working inside local environment

endlocal
```

However, `setlocal` **also has its own exit status**:

- `setlocal` **with no options** sets `ERRORLEVEL` to `1`.
- `setlocal` with options such as `EnableExtensions`, `DisableExtensions`, `EnableDelayedExpansion`, or `DisableDelayedExpansion` sets `ERRORLEVEL` to `0`.

This behavior is documented in [Microsoft Learn — setlocal](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal).

### Common Pitfall: `setlocal` Before Capturing an Error

```bat
cmd /d /c exit /b 7

setlocal EnableExtensions
echo Status now: %ERRORLEVEL%
endlocal
```

Once those options are applied, the prior code may already have been overwritten by `setlocal`. The snippet above is **not a way to preserve code `7`**.

### Pattern for Preserving Status Across `endlocal`

```bat
@echo off
setlocal EnableExtensions

cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"

rem Co the log hoac don dep trong pham vi local.
echo Operation status: %rc%

endlocal & exit /b %rc%
```

`%rc%` is expanded **before** `endlocal` discards local variables, and `exit /b` returns the captured code to the caller.

In complex environments—especially inside multi-line parentheses or with delayed expansion—verify **variable expansion timing** rather than copying this pattern without testing.

## 15. `&`, `&&`, and `||`: Three Different Command-Chaining Operators

CMD supports familiar command-chaining operators:

| Operator | Condition for Running Right-Hand Command |
| --- | --- |
| `A & B` | Runs `B` **regardless of `A`'s status**. |
| `A && B` | Runs `B` only if `A` **succeeded**. |
| `A || B` | Runs `B` only if `A` **failed**. |

Safe examples:

```cmd
cmd /d /c exit /b 0 && echo First succeeded
cmd /d /c exit /b 7 || echo First failed
cmd /d /c exit /b 7 & echo Always runs
```

The final line still prints `Always runs`, even though the first command returned `7`.

### `A && B || C` Is Not a Strict `if–else`

Like many other shells, the construct:

```cmd
A && B || C
```

is not strictly equivalent to "if A succeeds then B, else C." If **A succeeds yet B fails**, `C` can still run. When specific error codes need handling, capture the code and write readable, testable `if` branches.

### Chaining Does Not Replace a Status Variable

After an `A & B` sequence, the observed status may reflect the final steps rather than preserving A's code. If A matters, save A's status before executing B:

```bat
A
set "rc=%ERRORLEVEL%"
B
if not "%rc%"=="0" echo A failed earlier
```

`A` and `B` are illustrative placeholders. In real scripts, they are concrete commands that can change `ERRORLEVEL`.

## 16. Pipelines `|` in CMD and the Risk of Masking Errors

CMD has the `|` operator connecting one command's output to another's input. However, **never assume `ERRORLEVEL` after a pipeline reveals the exit code of each left-hand command**.

Example:

```cmd
cmd /d /c exit /b 7 | more
echo Pipeline status: %ERRORLEVEL%
```

If `more` finishes successfully reading empty data, the status can reflect success on the right side even though the left CMD returned `7`. Some details of CMD pipelines depend on how child commands/builtins are launched, so the reliable rule is **never use overall pipeline status to infer every step succeeded**.

### Scripting Principles

- If the first step matters, run it **separately**, capture `%ERRORLEVEL%`, verify it, and only then pass data to the next step.
- If intermediate results are needed, use a **temporary file in a controlled directory**, check status, and then proceed; manage cleanup and error codes carefully.
- For complex workflows needing statuses from multiple pipelined processes, consider an orchestrator or scripting language with clearer result reporting.
- Never copy Bash's `set -o pipefail` or `${PIPESTATUS[@]}` into CMD; CMD does **not** provide that syntax.

This is a key distinction between "a pipeline **producing plausible-looking output**" and "a pipeline able to **prove every step succeeded**."

## 17. `for /f` Collects Output, Not Complete Error Codes

In batch files, `for /f` can read lines of text from a file or a command's stdout:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

for /f "delims=" %%L in ('ver') do (
    echo Line from command: %%L
)

endlocal
```

`%%L` is the loop variable inside a **batch file**; when typed directly at the CMD prompt, syntax usually uses `%L`. The `ver` command simply illustrates a basic text source.

**Caution:** `for /f` is a **line-based text parser** that can skip empty lines, apply its own delimiter/encoding rules, and does not easily expose the inner command's exact exit code to the caller. Do not treat `for /f` as a way to "capture both stdout and reliably know the child process's exit code."

When failure status matters, run the original command **directly**, capture `%ERRORLEVEL%`, and only afterward parse the resulting stdout file if needed.

## 18. Unix Codes 126/127 Are Not CMD's Code Table

Some Bash/POSIX documents mention:

- `126`: command found but cannot execute.
- `127`: command not found.

These are **Unix-style shell conventions**, not mandatory codes for CMD. On Windows, when CMD does not recognize a command, users usually see a "not recognized" message and may observe codes like `9009` in some situations, yet **never treat `9009` as a universal standard code for every command-not-found case**.

If a script needs to verify a program is on `PATH`, check upfront:

```bat
@echo off
setlocal EnableExtensions

where.exe git.exe >nul 2>nul
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    echo Git executable was not found on PATH 1>&2
    endlocal & exit /b 3
)

echo A matching executable path was found.
endlocal & exit /b 0
```

`where.exe` searches along `PATH`, yet finding a path **does not guarantee** the program runs successfully or is the right version. You must invoke the actual program, check its exit code, and validate its output when the task requires it.

### Do Not Confuse `where.exe` with `Where-Object`

In PowerShell, `where` can be an alias for `Where-Object`, distinct from Windows `where.exe`. When checking native command paths on Windows from PowerShell, call `where.exe` explicitly or use `Get-Command` per PowerShell syntax.

## 19. `findstr`: Match, No Match, and Error

`findstr` is CMD's string-search tool. It uses return codes to express distinct states:

| Common `findstr` Code | Meaning |
| --- | --- |
| `0` | Matching line(s) found. |
| `1` | No matching lines found. |
| `2` | Error during invocation, reading, or syntax. |

Literal string example:

```bat
@echo off
setlocal EnableExtensions

findstr /L /C:"ERROR" "C:\Logs\example.log"
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo Found ERROR in the log.
) else if "%rc%"=="1" (
    echo No matching line.
) else (
    echo Could not complete search; code=%rc% 1>&2
)

endlocal & exit /b %rc%
```

The path `C:\Logs\example.log` is an **example**; do not assume the file exists on your machine. Options:

- `/L`: treat pattern as **literal**, not regex.
- `/C:"ERROR"`: specify one complete search string, even with spaces.
- The filename is quoted to avoid splitting on spaces.

### Depending on Business Rules, "No Match" Can Be Success

If you are building a CI step "the log **must not** contain ERROR," then:

- `findstr` returns `0` (ERROR found) → **the check step must fail**.
- `findstr` returns `1` (no ERROR found) → **the check step succeeds**.
- `findstr` returns `2` (unable to inspect) → **the check step fails**, never reporting pass.

Thus, the **tool's code** and the **orchestrator script's code** can map differently according to requirements. Never use `if errorlevel 1` to lump `1` and `2` together as "no match."

## 20. `fc`: Data Differences Are Not Launch Errors

`fc` (*File Compare*) compares two files. Common statuses:

| `fc` Code | Common Meaning |
| --- | --- |
| `0` | Both files are identical under the chosen comparison mode. |
| `1` | Both files differ. |
| `2` | Comparison error, e.g., unable to open a file. |

Example:

```bat
@echo off

fc /b "C:\Data\left.bin" "C:\Data\right.bin"
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo Files are identical.
) else if "%rc%"=="1" (
    echo Files differ.
) else (
    echo Comparison could not be completed. 1>&2
)
```

The paths here are examples, not pre-created files. `fc /b` performs byte comparison; with other `fc` flags, text comparison rules can differ.

Whether "differing" is a **business error** depends on requirements. If using `fc` in a test asserting "output file must match golden baseline," code `1` should fail the job. If used merely to report whether changes exist, code `1` can be a normal outcome.

## 21. `robocopy`: Classic Case Where `ERRORLEVEL = 1` Is **Not a Failure**

`robocopy` is Windows' directory/file copy utility with its **own return code contract**. According to Microsoft documentation, codes **`0` through `7`** describe non-failure copy outcomes, while **`8` and above** indicate at least one copy failure.

| `robocopy` Code | Summary Meaning |
| ---: | --- |
| `0` | No files needed copying; no copy failures or mismatches reported per conditions. |
| `1` | Files needing copying were copied successfully. |
| `2` | Extra files/directories exist at destination; no files copied in this case. |
| `3` | Files were copied and extra files exist at destination; no copy failures reported. |
| `4` | Mismatches detected; review depending on business requirements. |
| `5`–`7` | Combinations of copied files, extra files, and mismatches; no copy failures per standard threshold. |
| `8` and above | At least one copy failure occurred. |

**Key point:** A script that runs `robocopy ...` followed by `if errorlevel 1 exit /b 1` will treat **even code `1` (copied successfully)** as a failure. This is a real-world bug in backup/CI batch scripts.

### Proper Threshold Check Pattern

```bat
@echo off
setlocal EnableExtensions

rem Minh hoa: chi chay sau khi da xac minh duong dan nguon/dich.
robocopy "C:\Example\Source" "C:\Example\Destination" /E
set "rc=%ERRORLEVEL%"

if %rc% GEQ 8 (
    echo Robocopy reported a copy failure, code=%rc% 1>&2
    endlocal & exit /b 1
)

echo Robocopy completed without a copy failure, code=%rc%
endlocal & exit /b 0
```

**Do not run the illustrative `robocopy` command on important data without verifying options and paths.** This tool performs real copies; options like `/MIR` can **delete destination data** to mirror the source and require extreme caution.

The sample normalizes `robocopy` to a simple CI script contract: **`0` if no copy failures occurred, `1` if a copy failure occurred**. Still, codes `4`–`7` can signal mismatches or extra files worth reviewing. If business requirements demand "both directories are strictly identical," do not mechanically treat every code below `8` as passing; design stricter checks.

**Microsoft Learn documentation:** [robocopy — Return codes](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy) specifies the copy-error threshold **≥8**.

## 22. Redirecting stdout/stderr Does Not Alter Exit Code Semantics

CMD supports redirection:

```cmd
some-program.exe > "C:\Logs\output.txt" 2> "C:\Logs\errors.txt"
```

- `>` redirects stdout to a file.
- `2>` redirects stderr to a file.
- `2>&1` merges stderr into stdout **at the moment of the redirection operation**.

Child CMD example:

```cmd
cmd /d /c exit /b 7 >nul 2>nul
echo Status: %ERRORLEVEL%
```

`>nul 2>nul` merely discards output without changing code `7`.

### Redirection Order Matters

```cmd
some-program.exe > "combined.log" 2>&1
```

differs from:

```cmd
some-program.exe 2>&1 > "stdout-only.log"
```

In the first form, stdout is redirected to the file first and stderr duplicates stdout's current target. In the second form, stderr duplicates stdout **before** stdout switches to the file; thus stderr may still go to the terminal or old stdout channel.

### What If Opening the Redirection File Fails?

An unwritable target file, nonexistent directory, or denied permission can make CMD fail **right at the redirection setup step**, before the program even runs normally. Therefore, always check status even when you think you are "just changing where logs go."

### `>` Can Overwrite

`>` normally creates or truncates an existing file, while `>>` appends. Never redirect to critical paths or unvalidated user-supplied paths. For long-lived logs, establish directory, permission, retention, and secret-redaction policies.

## 23. Checking a Command's Error Inside `if` and Parenthesized Blocks

A safe pattern when you **only need threshold classification** is checking status right after the command inside the same block:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

(
    cmd /d /c exit /b 7

    if errorlevel 8 (
        echo At least 8
    ) else if errorlevel 1 (
        echo Failed with a nonzero nonnegative code below 8
    ) else (
        echo No positive errorlevel
    )
)

endlocal
```

This example avoids reading `%ERRORLEVEL%` inside the block immediately after the child command. `if errorlevel N` is a **runtime status check when the command executes**, not the `%ERRORLEVEL%` string expanded at the start of the block.

**However:** intervening commands with their own statuses between the task and `if` can still alter the status. Place the check **immediately after** the command to classify.

### When You Need the Exact Value Inside a Block

Enable delayed expansion at the top of the batch file, then capture and check:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

(
    cmd /d /c exit /b 7
    set "rc=!ERRORLEVEL!"

    if "!rc!"=="7" (
        echo Exactly seven
    )
)

endlocal & exit /b %rc%
```

Because delayed expansion is enabled, `!rc!` reflects the updated value inside the block. For path data containing `!` characters, test thoroughly or avoid delayed expansion when handling filenames.

## 24. Another Warning: Percent Syntax in Batch Files vs. CMD Prompt

Inside a batch file, arguments are written `%1`, `%2`, `%*`; `for` loop variables use **two percent signs**, such as `%%F`. When typing directly at the CMD prompt, `for` loop variables use **one percent sign**, such as `%F`.

Example **inside a batch file**:

```bat
@echo off

for %%F in ("C:\Example\*.txt") do (
    echo Found: %%~fF
)
```

Do not paste `for %%F ...` verbatim into a CMD prompt expecting the parser to treat it like a `.cmd` file.

In exit-code examples, clearly distinguish:

- `%ERRORLEVEL%`: a variable expansion in CMD syntax.
- `if errorlevel N`: conditional operator of `if`.
- `%1`: first argument of a batch file.
- `%%F`: loop variable in a batch file.
- `!ERRORLEVEL!`: delayed expansion when enabled.

These constructs share similar symbols yet serve distinct purposes; merely remembering "CMD uses `%...%`" is not enough to avoid parse bugs.

## 25. Do Not Use `set /a` to Fake an Exit Code

CMD provides `set /a` for arithmetic:

```bat
@echo off
setlocal EnableExtensions

set /a "total=2+3" >nul
echo Total=%total%

endlocal
```

However, an **arithmetic variable's value** and a **command's exit code** are two different concepts. Setting `total=5` does not mean the script returned code `5`.

To return a designed code:

```bat
exit /b 5
```

In particular, `set /a` has its own arithmetic syntax and radix rules: numbers with a leading `0` can be parsed as octal, and malformed expressions can error out. Never feed unvalidated numeric strings into complex expressions and treat the outcome as a reliable status code.

## 26. Checking Programs, PATH, and Execution Permissions

A failure code can arise **even before program logic begins** because CMD cannot find the command, a path with spaces lacks quotes, or the user lacks permissions.

Diagnostic steps:

1. Verify the **program name** and `.exe`, `.cmd`, or `.bat` extension as appropriate.
2. Verify paths containing spaces are enclosed in double quotes.
3. Check the **current working directory** and the `PATH` actually used by CMD/CI.
4. Use `where.exe program.exe` when verifying discoverable paths.
5. Run the program, **save the code immediately**, and keep stderr instead of always sending it to `2>nul`.
6. Read the program's documentation to classify each code rather than assuming all non-zero codes mean the same error.

### Input Data Must Never Be Concatenated into Command Code

A batch script accepting user-supplied filenames or search patterns can encounter characters like `&`, `|`, `>`, `<`, `^`, `%`, `!`, parentheses, or quotes. Wrapping filenames in `"..."` is necessary yet **not an absolute safety guarantee** if untrusted data is interpolated into a string executed via `cmd /c`, `call`, or re-parsed syntax.

Constrain input formats, separate control logic from data, use program flags that accept literal values, and avoid re-evaluating user-supplied command strings.

## 27. How `ERRORLEVEL` Differs from PowerShell and Bash

The same Windows machine can run CMD, Windows PowerShell, PowerShell 7, Git Bash, or WSL. They **do not share the same syntax for reading status**.

| Goal | CMD / batch | POSIX `sh` / Bash | PowerShell |
| --- | --- | --- | --- |
| Read exit code of last command | `%ERRORLEVEL%` in CMD under proper expansion conditions. | `$?` (integer status). | `$LASTEXITCODE` for native commands; `$?` is Boolean. |
| Check threshold code | `if errorlevel 8 ...` (**≥8**). | `[ "$code" -ge 8 ]`. | `if ($code -ge 8) { ... }`. |
| Report code from script | `exit /b N`. | `exit N`. | `exit N`. |
| Call child batch and return | `call child.cmd`. | Invoke child script per shell rules. | `& .\child.cmd` or suitable native invocation. |
| Save status | `set "rc=%ERRORLEVEL%"`. | `rc=$?`. | `$rc = $LASTEXITCODE` for native programs. |
| Positional arguments | `%1`, `%2`, `%*`. | `$1`, `$2`, `"$@"`. | `param(...)`, `$args`, arrays/splatting. |

### Bash/POSIX: `$?` Has No Percent Signs

```sh
sh -c 'exit 7'
code=$?
printf 'Code=%s\n' "$code"
```

Bash uses `$?`, not `%ERRORLEVEL%`. `if [ "$code" -ge 8 ]` is an **arithmetic** comparison, not CMD's special `if errorlevel` condition.

### PowerShell: `$LASTEXITCODE` Is Numeric, `$?` Is Boolean

```powershell
& cmd.exe /d /c "exit /b 7"

$success = $?
$code = $LASTEXITCODE

Write-Output "Success=$success, native code=$code"
```

Capture `$?` **before** another assignment or PowerShell command if you want it to describe the native call itself. `$LASTEXITCODE` can retain the code from the last native command even after subsequent PowerShell cmdlets succeed; never use it as the status of **every** cmdlet.

### Windows PowerShell 5.1 vs. PowerShell 7

PowerShell versions differ in stderr handling, native error handling, encoding, and script invocation. For cross-platform wrappers, communicate across shells via the **process exit code** contract; inside each shell, follow **that shell's own syntax and status rules**.

## 28. Exit Codes in CI/CD and Windows Task Scheduler

A job launched by CMD can be judged successful or failed by CI systems or schedulers based on the **exit code of the CMD process or script**. Hence, these issues can make pipelines report inaccurately:

- Batch runs a program that returns an error, then runs `echo` and exits without propagating the error code.
- A `findstr` command returns `1` for no match, yet the job treats it as an infrastructure failure instead of a valid outcome.
- `robocopy` copies successfully with code `1`, yet CI treats **every non-zero** as failure.
- A helper batch file is invoked improperly, preventing the parent batch from regaining control to inspect status.
- CMD output is consumed in PowerShell, yet the script checks Boolean `$?` instead of `$LASTEXITCODE`.
- Log redirection to a file fails, yet the script never checks status afterward.
- A pipeline or chained command masks the original code.

### Clear Exit Pattern

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Chay cong cu chinh.
cmd /d /c exit /b 7
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    echo Job failed: code=%rc% 1>&2
)

endlocal & exit /b %rc%
```

If you run:

```cmd
cmd /d /c job-wrapper.cmd
```

the CMD process invoking `job-wrapper.cmd` receives `7`, not `0` caused by a succeeding log command accidentally masking the failure.

In Windows Task Scheduler, the "Last Run Result" value can reflect the task's or outer wrapper's exit status without explaining the full root cause. Keep proper logs and verify exactly how CMD/PowerShell is being invoked.

## 29. Practice Exercise: A Log-Checking Batch Script with a Clear Exit Contract

Suppose you need to check an existing log file. The program `verify-log.cmd` accepts **one filename**. Business requirements:

- File exists and is readable; **no lines contain `ERROR`** → code `0`.
- File contains an `ERROR` line → code `1` (validation failed).
- Missing argument or bad invocation → code `2`.
- Unable to read or search log → code `3`.

This **maps** `findstr` outcomes to the script's exit codes instead of using raw `findstr` status directly as the CI rule.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Chi nhan dung mot argument.
if "%~1"=="" (
    echo Usage: verify-log.cmd LOG_FILE 1>&2
    endlocal & exit /b 2
)
if not "%~2"=="" (
    echo Too many arguments. 1>&2
    endlocal & exit /b 2
)

rem Kiem tra duong dan co ton tai; findstr se kiem tra doc thuc te.
if not exist "%~1" (
    echo Log file does not exist. 1>&2
    endlocal & exit /b 3
)

findstr /L /C:"ERROR" "%~1" >nul
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo Validation failed: ERROR was found. 1>&2
    endlocal & exit /b 1
)

if "%rc%"=="1" (
    echo Validation passed: no ERROR found.
    endlocal & exit /b 0
)

echo Could not complete log search, code=%rc% 1>&2
endlocal & exit /b 3
```

### Step-by-Step Analysis

1. `setlocal EnableExtensions DisableDelayedExpansion` scopes variables and keeps delayed expansion from accidentally altering data containing `!`.
2. `"%~1"` checks the first parameter after CMD strips surrounding quotes. `"%~2"` ensures there is no second parameter; this sample accepts **one path**.
3. `if not exist` checks existence early, yet still handles errors from `findstr` because permissions or files can change after the check.
4. `findstr /L /C:"ERROR" "%~1" >nul` searches literally without flooding stdout with log lines.
5. `set "rc=%ERRORLEVEL%"` captures status **immediately after `findstr`** and **outside parenthesized blocks**.
6. `rc=0` means **ERROR was found**, yet business logic requires **returning `1`**.
7. `rc=1` means no ERROR found, so the script **returns `0`**.
8. Any other code means the search could not complete, so the script returns `3` rather than falsely passing.
9. Every exit point ends with `endlocal & exit /b N` so the parent CMD or CI sees the exact code.

### Limitations of This Example

This is a sample for **simple text logs**, not a JSON/CSV parser or security scanner. `findstr` has limits with encoding, long lines, and matching rules; if data uses complex Unicode or structured fields, use an appropriate parser or program.

For paths or search patterns from untrusted sources, CMD has expansion/escaping risks hard to solve generically. Constrain inputs by contract rather than relying solely on double quotes.

## 30. Testing Batch Files Without Touching Real Data

You can create a **fresh test directory** under `%TEMP%` to verify behavior. Before running, ensure no colliding directory name exists.

Example file `test-verify-log.cmd`:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "lab=%TEMP%\errorlevel-lab-%RANDOM%-%RANDOM%"

if exist "%lab%" (
    echo Lab folder already exists; aborting. 1>&2
    endlocal & exit /b 2
)

md "%lab%"
if errorlevel 1 (
    echo Could not create lab folder. 1>&2
    endlocal & exit /b 3
)

> "%lab%\clean.log" echo INFO all good
> "%lab%\warn.log" echo INFO starting
>> "%lab%\warn.log" echo ERROR example

call verify-log.cmd "%lab%\clean.log"
set "clean_rc=%ERRORLEVEL%"

call verify-log.cmd "%lab%\warn.log"
set "warn_rc=%ERRORLEVEL%"

echo Clean file result: %clean_rc%
echo File with ERROR result: %warn_rc%
echo Lab directory: %lab%

if not "%clean_rc%"=="0" (
    endlocal & exit /b 1
)
if not "%warn_rc%"=="1" (
    endlocal & exit /b 1
)

echo PASS: expected return codes were observed.
endlocal & exit /b 0
```

Expected output:

```text
Validation passed: no ERROR found.
Validation failed: ERROR was found.
Clean file result: 0
File with ERROR result: 1
PASS: expected return codes were observed.
```

The test script assumes `verify-log.cmd` is discoverable by CMD, e.g., in the current working directory. The test **does not auto-delete** the folder so you can inspect its contents. When cleaning up, verify the exact path and never run `rmdir /s` with an unverified variable.

This is an **exit-code contract test**, not proof that `findstr` behaves identically across all Windows versions for all log formats and encodings.

## 31. Common Mistakes When Handling `ERRORLEVEL`

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `if errorlevel 1` also fires when code is `7`. | It is a **≥1** check, not `==1`. | Check descending thresholds or capture `rc` and compare exact equality. |
| `echo %ERRORLEVEL%` inside a block prints an old code. | `%...%` expanded when CMD parsed the **whole block**. | Use `!ERRORLEVEL!` with delayed expansion or move capture outside the block. |
| After `setlocal`, code no longer reflects the prior task. | `setlocal` sets its own status, depending on options. | Enable `setlocal` before the task; capture code right after the task. |
| `%ERRORLEVEL%` shows an arbitrary string. | A real env var named `ERRORLEVEL` shadows the dynamic value. | Never define a variable with that name; use a separate variable like `rc`. |
| Parent batch stops executing after child batch. | Invoked another batch directly without `call` when expecting return. | Use `call child.cmd` and inspect code upon return. |
| Batch returns `0` even though an earlier step failed. | Status overwritten by another command or missing explicit `exit /b N`. | Save and return code via `exit /b %rc%`. |
| `robocopy` returns `1`, CI marks failure. | `robocopy` has its own code contract: `1` can mean successful copy. | Check threshold **≥8** for copy failures, adding business checks if needed. |
| `findstr` returns `1`, script reports "unreadable file." | Code `1` usually means **pattern not found**. | Classify `0`, `1`, and `2` separately. |
| Unrecognized command returns a code other than `127`. | `127` is a Bash/POSIX convention, not mandatory in CMD. | Check stderr, verify `PATH`, invoke right executable. |
| Pipeline has empty input and status `0`. | Earlier step's failure may not appear in final command's status. | Check critical steps outside pipelines when needed. |
| Logs lack error messages yet job still failed. | stderr was redirected to `nul` or another file. | Preserve diagnostics appropriately and check status separately. |
| Batch breaks when filenames contain `!`. | Delayed expansion can alter data containing `!`. | Disable delayed expansion during arbitrary data handling or escape properly. |
| PowerShell reads stale `$LASTEXITCODE` from an earlier run. | Subsequent cmdlets do not necessarily update native code. | Save `$LASTEXITCODE` right after the native command. |
| Batch uses `exit` and closes the active window. | `exit` without `/b` terminates CMD. | Use `exit /b` in batch files when returning codes. |

## 32. Self-Check Exercises

### Exercise 1 — Threshold Condition

```bat
cmd /d /c exit /b 5
if errorlevel 1 echo A
if errorlevel 5 echo B
if errorlevel 6 echo C
```

**Question:** Which letters are printed?

**Suggested Answer:** `A` and `B`. Code `5` satisfies `≥1` and `≥5`, not `≥6`.

### Exercise 2 — Exact Equality Comparison

**Question:** Why can't `if errorlevel 1` check for "code strictly equal to 1"? Write how to check once the value is saved in `rc`.

**Suggested Answer:**

```bat
if "%rc%"=="1" echo Exactly one
```

`if errorlevel 1` is true for every code ≥1; comparing the saved value is true only when `rc` equals `1`.

### Exercise 3 — Classification Order

A script must separate codes `>=8` (error), `1..7` (warning/other status), and `0` (success).

**Suggested Answer:**

```bat
if errorlevel 8 (
    echo Failure
) else if errorlevel 1 (
    echo Nonfatal status
) else (
    echo No positive errorlevel
)
```

If the tool can return negative codes, expand conditions so negative values are not confused with `0`.

### Exercise 4 — Variable Expansion Inside a Block

```bat
cmd /d /c exit /b 0
(
    cmd /d /c exit /b 7
    echo %ERRORLEVEL%
)
```

**Question:** Why might this print `0` instead of `7`?

**Suggested Answer:** CMD expanded `%ERRORLEVEL%` when parsing the entire block, before the child CMD returned the new code. Use `!ERRORLEVEL!` with delayed expansion or move capture outside the block.

### Exercise 5 — Effect of `setlocal`

**Question:** A batch runs a task returning `7`, then calls `setlocal EnableDelayedExpansion`, and only then checks `ERRORLEVEL`. What goes wrong?

**Suggested Answer:** `setlocal` can set `ERRORLEVEL` to `0`, losing the task's code `7`. Enable `setlocal` before the task or capture the code before calling other commands.

### Exercise 6 — Exiting a Batch File

**Question:** Distinguish `exit /b 2` from `exit 2` in CMD.

**Suggested Answer:** `exit /b 2` exits the batch file/subroutine with code `2` without closing the entire command interpreter; `exit 2` can terminate the CMD process. Use `/b` in scenarios returning codes to a batch caller.

### Exercise 7 — Calling a Child Batch File

**Question:** When a parent batch must resume after `child.cmd`, what syntax is used and how do you capture its exit code?

**Suggested Answer:**

```bat
call child.cmd
set "rc=%ERRORLEVEL%"
echo Child status: %rc%
```

`call` returns to the parent batch; `rc` captures the status right when the child batch finishes.

### Exercise 8 — Robocopy

**Question:** Why can `if errorlevel 1 exit /b 1` after `robocopy` report a false failure? Which threshold per Microsoft indicates at least one copy failure?

**Suggested Answer:** `robocopy` code `1` can mean **files were copied successfully**. The threshold for copy failures is **`8` or higher**; use `if errorlevel 8 ...` and check other warning codes if business rules require it.

### Exercise 9 — Findstr

**Question:** For the task "log must not contain ERROR," how do you map `findstr`'s three common codes into application codes?

**Suggested Answer:** `findstr=0` (ERROR present) → script returns `1`; `findstr=1` (no ERROR) → script returns `0`; `findstr=2` (error) → script returns an error code such as `3`.

### Exercise 10 — Pipelines

**Question:** Why can a pipeline whose first command returns `7` and final command succeeds leave code `0`? Should that be taken as proof every step succeeded?

**Suggested Answer:** Overall status generally does not expose per-command status inside a pipeline; CMD has no simple equivalent to Bash's `PIPESTATUS`. No—check critical steps individually.

### Exercise 11 — PowerShell and CMD

**Question:** In PowerShell calling `cmd.exe /c "exit /b 7"`, which variable gives CMD's **numeric** code? Can `$?` be used like `%ERRORLEVEL%`?

**Suggested Answer:** Use `$LASTEXITCODE` for numeric code `7`. PowerShell's `$?` is a Boolean indicating success/failure, not a numeric equivalent of `%ERRORLEVEL%`.

### Exercise 12 — Avoiding Status Loss While Logging

**Question:** Why should `set "rc=%ERRORLEVEL%"` precede `echo`, `setlocal`, or cleanup operations?

**Suggested Answer:** Because intervening commands can alter the current status. Saving `rc` lets you handle, log, and finally `exit /b %rc%` without overwriting the original code.

### Exercise 13 — `&&` and `||`

**Question:** In `A && B || C`, if A succeeds yet B fails, does C run?

**Suggested Answer:** **Yes**, because B returned a failure status. Do not treat that construct as a strict `if A then B else C`; use an `if` block when branching strictly on A's status.

### Exercise 14 — `ERRORLEVEL` Environment Variable

**Question:** Why can `%ERRORLEVEL%` fail to print the latest process code even when `if errorlevel N` still works properly?

**Suggested Answer:** A **real** environment variable named `ERRORLEVEL` can shadow the dynamic value in `%ERRORLEVEL%` expansion. Never create a variable with that name; use a custom variable like `rc`.

## 33. Checklist Before Handing Off Batch Scripts to CI or Others

Before running on production machines, verify:

- [ ] Is the target shell confirmed as `cmd.exe`, not PowerShell/Bash?
- [ ] Is it documented which program returns which codes and what defines "success" per its contract?
- [ ] Is `if errorlevel N` used accurately as **`>=N`**, not confused with equality?
- [ ] When exact codes are needed, is `%ERRORLEVEL%` captured right after the relevant command?
- [ ] Could an environment variable named `ERRORLEVEL` shadow the dynamic value?
- [ ] Is `%ERRORLEVEL%` used inside a `(...)` block where the value changes within the block?
- [ ] If using delayed expansion, has data containing `!` been tested?
- [ ] Does any `setlocal` alter status before capturing the code?
- [ ] When calling another `.bat`/`.cmd`, is `call` used whenever control must return to the caller?
- [ ] Does every exit path have `exit /b N` or propagate the right status?
- [ ] Could a pipeline, `&`, `&&`, `||`, or `for /f` mask a checked step's status?
- [ ] Are any tools returning **non-zero yet non-failure** codes, like `robocopy`, `findstr`, `fc`?
- [ ] Is stderr preserved for diagnostics without containing passwords, tokens, or private data?
- [ ] Have filenames/paths with spaces, special chars, or `!` been tested?
- [ ] When invoked from PowerShell/CI, does the exit code propagate cleanly to the parent process?
- [ ] Have codes `0`, `1`, `>1`, missing files, and I/O error states been tested?

## 34. Official References

The Microsoft Learn references below help verify syntax and behavior across Windows environments:

1. [IF — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if): rule that `if errorlevel N` tests **greater than or equal to N**, along with operators `EQU`, `GEQ`, `LSS`, etc.
2. [EXIT — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/exit_2): `exit /b` and CMD/batch exit codes.
3. [SETLOCAL — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal): local environments, delayed expansion, and `setlocal`'s effect on `ERRORLEVEL`.
4. [CMD — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd): `cmd /c`, `/k`, `/d`, special character rules, and CMD invocation syntax.
5. [Robocopy — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy): return code table and copy-failure threshold **≥8**.
6. [SET — Windows commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/set_1): environment variables, `set /a`, and value manipulation in batch files.

When working with specific tools beyond `findstr`, `fc`, and `robocopy`, read **that specific tool's exit-code documentation** instead of applying a generic error table.

## 35. Summary

**`ERRORLEVEL` is the CMD and batch mechanism for reflecting the status of the most recent command or process**, yet not every non-zero value carries the same business meaning. Remember three key points:

- **`if errorlevel N` checks `>=N`**, so when classifying by threshold, check larger values first.
- **`%ERRORLEVEL%` is a value expansion**, governed by CMD's parsing rules: inside `(...)` blocks it can read stale statuses; with delayed expansion enabled, `!ERRORLEVEL!` reads at execution time yet carries risks for data containing `!`.
- **Capture status immediately and propagate errors intentionally with `exit /b`**, especially with `setlocal`, `call`, pipelines, logging, or tools returning special codes like `robocopy`.

Compared to Bash/POSIX using `$?` and PowerShell using `$LASTEXITCODE` for native commands, CMD has its own syntax and comparison rules. A reliable batch script does not merely print "success"; it **returns the right code to the parent program**, preserves diagnostic messages, and lets CI/CD distinguish **success, warnings, non-matching outcomes, and genuine failures**.
