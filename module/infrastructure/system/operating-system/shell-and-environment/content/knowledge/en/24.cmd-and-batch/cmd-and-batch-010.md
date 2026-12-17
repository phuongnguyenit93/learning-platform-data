# Propagating Exit Codes When Exiting a Batch

A program running in Command Prompt (CMD) may execute dozens of commands and print "Finished", yet the system invoking it still needs to know **whether it succeeded or failed**. On Windows, that information is typically represented by an **exit code**. With batch files (`.bat`/`.cmd`), the most critical questions are: which command determines the final status, when is `exit /b N` needed, how does a child command pass its code back to the parent batch, and how do you avoid accidentally replacing a real error with a cleanup command's success status?

This lesson belongs to the **CMD and Batch** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**—exploring shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripting, and process management, while distinguishing Bash from PowerShell for safe, testable automation.

**Learning Objectives**

- Understand why a batch file must **return an intentional exit code** instead of merely printing a message.
- Distinguish `exit /b N`, `exit /b`, `exit N`, `goto :eof`, and reaching the end of the file.
- Know that `ERRORLEVEL` is CMD's command/process status while `%ERRORLEVEL%` is a value-expansion syntax with exceptions to understand.
- Use `if errorlevel N` properly as a threshold comparison rather than confusing it with equality.
- Propagate status across `call other.bat`, `call :label`, `exit /b N`, `cmd /c`, and external tools.
- Preserve the original error code before `echo`, cleanup, `setlocal`/`endlocal`, and other commands.
- Avoid `%...%` variable-expansion traps inside `(...)` blocks; know when to use delayed expansion `!...!`.
- Design batches with clear exit-code contracts for CI, Task Scheduler, PowerShell, and callers using process APIs.
- Write tests using dedicated files/paths, avoiding `exit` without `/b` in interactive CMD.
- Distinguish a **valid status code** from data correctness and cleanup completion.

## 1. What Does an Exit Code Communicate?

When a program or script finishes, the caller can read a numeric value describing the outcome. The common convention is **0 = success**, **nonzero = failure or special condition**. However, this convention does not automatically describe all business semantics; applications must publish what each code means.

Example contract table for an input-checking tool:

| Code | Tool-defined meaning |
| --- | --- |
| `0` | Verification succeeded |
| `2` | Missing parameter or invalid invocation |
| `3` | Input not found |
| `4` | Read or processing error |
| `5` | Result failed business criteria |

This table is an **illustrative contract**, not a mandatory standard across all Windows programs. A real tool may use different codes or treat nonzero codes as meaningful results that are not necessarily a "crash".

### 1.1. Messages and Exit Codes Are Two Separate Channels

~~~bat
@echo off
echo Task finished
exit /b 4
~~~

Someone reading stdout sees "Task finished", yet the caller receives status `4`. Conversely:

~~~bat
@echo off
echo ERROR: Something failed 1>&2
exit /b 0
~~~

Printing "ERROR" to stderr **does not automatically turn the exit code nonzero**. The second example returns `0`, which can mislead monitoring systems if their contract treats 0 as success.

**Rule:** stdout/stderr carry messages or data; exit codes carry machine-readable status. Both mechanisms must be consistent, yet neither automatically replaces the other.

## 2. `ERRORLEVEL` Is CMD's Observable Status

CMD maintains an internal status commonly called **ERRORLEVEL**. Some commands update this status; native programs also set status via their process exit code.

~~~bat
@echo off
rem A typical command that may return success or error.
dir "C:\not-a-guaranteed-existing-path" >nul 2>nul

echo ErrorLevel is %ERRORLEVEL%
~~~

The `echo` line illustrates accessing the value. If the path does not exist, `dir` normally reports nonzero; however, **not every CMD command sets `ERRORLEVEL` by the same rule**.

### 2.1. `ERRORLEVEL` and `%ERRORLEVEL%` Are Not Completely Identical

- **Internal `ERRORLEVEL`:** the status CMD tests in checks like `if errorlevel 1`.
- **`%ERRORLEVEL%`:** expansion of a variable name by the CMD parser. When no environment variable of that name exists and command extensions are active, CMD can supply a dynamic value reflecting current `ERRORLEVEL`.
- **Environment variable named `ERRORLEVEL`:** if someone intentionally sets this variable, `%ERRORLEVEL%` may expand to that variable **instead of** the dynamic status you meant to read.

Therefore, `if errorlevel 1` and `if "%ERRORLEVEL%"=="1"` are not equivalent tests in all circumstances.

### 2.2. Not Every Command Resets an Old Error to 0

A new native program can update `ERRORLEVEL` when it exits, yet some internal commands leave the previous status intact or have special rules. Never see `echo` or `rem` just executed and assume status is guaranteed to be 0.

The lowest-risk approach is **checking or capturing status immediately after the command you care about**.

## 3. `exit /b N`: Exiting a Batch and Returning an Explicit Code

In a batch file, the primary syntax is normally:

~~~bat
exit /b 0
exit /b 2
exit /b 4
~~~

At the main batch level, `exit /b N` ends the batch script and returns status `N` to the context that invoked it. Inside a subroutine entered via `call :label`, it exits **the subroutine** and returns the result to the `call` site.

~~~bat
@echo off
echo Running work...

rem Inside batch file: return error 7 to caller.
exit /b 7
~~~

Code `7` is chosen by the script. The caller can inspect it and decide to stop, retry, branch, or report an error.

### 3.1. Why Should `exit /b N` Be Placed Explicitly?

If a batch merely runs off the end of the file without an intentional final status, the caller may receive **the leftover status of earlier commands**. When a message or cleanup step appears at the end of the script, the remaining status may fail to reflect an important error that happened earlier.

~~~bat
@echo off
rem Anti-pattern: does not inspect business outcome.
some-tool.exe
echo Done
rem No explicit return-code contract.
~~~

Instead:

~~~bat
@echo off
some-tool.exe
set "rc=%ERRORLEVEL%"
if not "%rc%"=="0" exit /b %rc%

echo Done
exit /b 0
~~~

Here `set "rc=..."` sits on **a separate line after** the executable to capture the code; the next part prints "Done" only when status is 0. This assumes `some-tool.exe` is available and `%ERRORLEVEL%` is not shadowed by an environment variable of the same name.

### 3.2. `exit /b` Without `N`

~~~bat
exit /b
~~~

This syntax leaves the batch/subroutine **without explicitly setting a new number**; the current status continues as the basis passed back. When the result must clearly be a specific business code, `exit /b N` is clearer.

## 4. `exit N` Differs from `exit /b N`

Writing `exit` without `/b` can **terminate the entire CMD process** executing the command, rather than merely exiting the batch context.

~~~bat
rem DO NOT use in an interactive CMD session unless you want to close the window:
rem exit 7

rem For a batch returning status without intentionally closing the parent CMD:
exit /b 7
~~~

| Syntax | Inside a batch | Impact to understand |
| --- | --- | --- |
| `exit /b N` | Exits batch or subroutine | Returns N to the appropriate caller context |
| `exit /b` | Exits batch/subroutine | Does not explicitly assign a new N |
| `exit N` | Terminates CMD process | Can close the CMD window running the batch |
| `exit` | Terminates CMD process | Should not be used accidentally in an active working terminal |

### 4.1. When Is `exit N` Intentional?

If you **completely own a dedicated child CMD process** (for example, a program spawning `cmd.exe /c` to run one task), `exit N` can terminate that process with status N. Yet in ordinary batch files or when a parent shell exists, `exit /b N` usually avoids unintended side effects.

### 4.2. Never Use `exit N` to "Guarantee Returning a Code"

Many online snippets use `exit 1` because it makes the calling tool see failure, yet for a batch invoked via `call` inside an active CMD, it can kill **the entire interpreter**, leaving caller code no chance to clean up or aggregate statuses. Choose the right level to terminate, not just syntax carrying a number.

## 5. Reaching End-of-File Is Not a Good Status Contract

A batch without `exit /b N` can end naturally at EOF. That does not prove business logic succeeded, because the observed status depends on whichever command ran and how it handled `ERRORLEVEL`.

~~~bat
@echo off
rem Illustrative anti-pattern.
some-tool.exe
echo Processing complete.
rem File ends without defining status.
~~~

A good entry point should have explicit success and failure branches:

~~~bat
@echo off
some-tool.exe

if errorlevel 1 (
    echo Processing failed 1>&2
    exit /b 4
)

echo Processing complete.
exit /b 0
~~~

Here the script intentionally **maps the tool's nonzero status** to business code `4`. This fits if the contract states all tool errors are "processing failure 4". If the tool's original code must be preserved, capture and forward that code instead of hardcoding one.

### 5.1. Pass-Through vs. Remapping Codes?

Both can be valid depending on the contract:

- **Pass-through:** caller needs the child program's original status.
- **Mapping:** batch acts as a higher-level API, grouping many failures into stable meaningful codes.
- **Aggregating multiple results:** batch checks several steps and picks a final code by policy.

Do not collapse every error into `exit /b 1` if the caller genuinely needs to distinguish missing arguments, missing files, and permission errors.

## 6. Batch Calling Another Batch: `CALL` Governs Control Flow

Suppose there are two files in a **dedicated practice directory**:

~~~text
lab/
  main.bat
  worker.bat
~~~

`worker.bat`:

~~~bat
@echo off
echo Worker received a request.
exit /b 6
~~~

`main.bat`:

~~~bat
@echo off
echo Before worker

call worker.bat
set "worker_rc=%ERRORLEVEL%"

echo Worker status: %worker_rc%
echo Back in main

exit /b %worker_rc%
~~~

When running `main.bat`, `call worker.bat` invokes the child script and **returns to the next line in main** when worker exits. Worker's `exit /b 6` sets status for main to inspect; main can pass the code through via `exit /b %worker_rc%`.

### 6.1. Without `CALL`, Behavior Differs

~~~bat
@echo off
echo Before worker

rem Do not use as an example where caller must keep running after worker.
worker.bat

echo This line should not be assumed to run.
exit /b 0
~~~

In CMD batch processing, calling another batch **without `call`** normally transfers control to that script instead of returning to the next line of the first script. Thus code after the call is not a reliable place to capture status. Use `call` whenever you truly want to continue in the parent batch.

### 6.2. Is `CALL` Needed When Calling `.exe` Executables?

Normally **no**. Once a native executable finishes, CMD continues to the next statement:

~~~bat
@echo off
some-tool.exe
set "rc=%ERRORLEVEL%"
exit /b %rc%
~~~

`call` here is primarily needed for **batch-to-batch** calls or **in-batch subroutines**, not every external command. Avoid putting `call` unconditionally before every program without understanding its syntax and re-parsing timing.

### 6.3. Using Paths Containing Spaces

~~~bat
@echo off
rem Illustrative example: verify file existence before use.
call "C:\My Scripts\worker.bat"
set "rc=%ERRORLEVEL%"
exit /b %rc%
~~~

Quoting avoids splitting paths containing spaces. However, CMD has many special characters (`&`, `|`, `<`, `>`, `^`, `%`, `!`); a string taken from untrusted input cannot be considered safe merely because it sits inside quotes. Constrain inputs and never assemble strings into arbitrary commands.

## 7. Subroutines: `CALL :label` and `EXIT /B`

CMD batches can organize code into **labels** and invoke them like subroutines via `call :label`:

~~~bat
@echo off

echo Before check
call :check_input
set "rc=%ERRORLEVEL%"

echo Subroutine status=%rc%
exit /b %rc%

:check_input
echo Checking input
exit /b 5
~~~

`call :check_input` enters the sub-label; `exit /b 5` exits that subroutine and returns `5` to the next statement in main.

### 7.1. Why Must Fall-Through into Subroutine Code Be Blocked?

If you place `:check_input` right after main logic **without an `exit /b` or `goto :eof` ending main**, execution flow can continue straight into the label body even when you did not call the subroutine.

A clean, readable layout:

~~~bat
@echo off
call :main %*
exit /b %ERRORLEVEL%

:main
echo Main work here
exit /b 0

:helper
echo Helper work
exit /b 0
~~~

`exit /b` right after `call :main` guarantees the entry point does not accidentally fall through into helper labels below. Depending on needs, you may avoid passing `%*` this way if parameters could hold special characters; the example simply illustrates control-flow layout.

### 7.2. Returning Codes per the Sub-Label's Contract

A subroutine does not need to know whether the top caller is CI or PowerShell. It only needs to fulfill its contract:

~~~bat
:validate
if "%~1"=="" exit /b 2
if not exist "%~1" exit /b 3
exit /b 0
~~~

The caller can run `call :validate ...` and read status. In production code, account for special pathnames, directories vs. files, and improperly quoted inputs; `if exist` is only a preliminary existence check.

## 8. How Do `GOTO :EOF` and `EXIT /B` Differ?

CMD has pseudo-label `:EOF` for exiting a **batch context or subroutine context**:

~~~bat
:helper
echo Helper finished
goto :eof
~~~

`goto :eof` jumps to the end of the corresponding context; **it does not specify a new return code in its syntax**. Thus when you want to return a specific business code, prefer:

~~~bat
:helper
echo Validation failed
exit /b 4
~~~

| Mechanism | Primary goal | Specifies code in syntax? |
| --- | --- | --- |
| `goto :eof` | Leaves appropriate context | No |
| `exit /b` | Leaves context, keeping current status | No |
| `exit /b N` | Leaves context and sets N | Yes |
| `goto :label` | Transfers control to label | Does not create a call with a return address |

### 8.1. `GOTO` to a Label Is Not `CALL :label`

~~~bat
goto :helper
echo This line is skipped.

:helper
echo We jumped here.
~~~

`goto` moves execution position, **without recording a return point** like `call :helper`. If code needs to return a result and resume after the helper, use `CALL` syntax properly.

### 8.2. `:EOF` Does Not Require a User-Defined Label

`goto :eof` is handled specially when command extensions are enabled; you do not need to create a literal `:eof` line for it to work. If an environment disables command extensions or runs a different interpreter, behavior can differ; confirm the supported CMD mode before relying on it.

## 9. `IF ERRORLEVEL N`: Threshold Check, Not Equality to N

Syntax:

~~~bat
if errorlevel 1 echo Some nonzero or higher status was observed.
~~~

In CMD, `if errorlevel N` tests whether status is **greater than or equal to N**, not "equal to N".

| Current `ERRORLEVEL` | `if errorlevel 1` | `if errorlevel 3` | `if errorlevel 5` |
| --- | --- | --- | --- |
| 0 | False | False | False |
| 1 | True | False | False |
| 3 | True | True | False |
| 5 | True | True | True |
| 7 | True | True | True |

Therefore:

~~~bat
if errorlevel 1 echo There was a failure.
~~~

is typically useful under **the convention 0 = success and positive error codes**. If an application can return codes represented as **signed negative numbers** in CMD context, `if errorlevel 1` will not serve as a general "nonzero" check.

### 9.1. Checking Multiple Codes: Go From Largest to Smallest

~~~bat
@echo off
rem Suppose program returns codes 0, 1, 2, 3...
some-tool.exe

if errorlevel 3 goto :critical
if errorlevel 2 goto :invalid
if errorlevel 1 goto :general
goto :success

:critical
echo Critical error
exit /b 3

:invalid
echo Invalid input
exit /b 2

:general
echo General error
exit /b 1

:success
echo Success
exit /b 0
~~~

If you check `if errorlevel 1` first, statuses 2 and 3 match immediately and code cannot classify properly. For non-contiguous codes, threshold interpretation may not fit; capture status and compare exact values per contract.

### 9.2. `IF NOT ERRORLEVEL 1` Does Not Always Mean Equal to 0

`if not errorlevel 1` negates `>= 1`, so it covers all values less than 1. When software uses negative statuses or special conventions, it is not an exact `= 0` check.

## 10. Exact Comparison After Capturing Status

When the caller needs to know whether status **equals 0**, a common method is capturing the code into a variable right after the command and comparing:

~~~bat
@echo off
some-tool.exe
set "rc=%ERRORLEVEL%"

if "%rc%"=="0" (
    echo Success
    exit /b 0
)

echo Failed with status=%rc% 1>&2
exit /b %rc%
~~~

This works cleanly when the command runs **outside parenthesized blocks** and no `ERRORLEVEL` environment variable shadows the dynamic value. `set` itself can affect status, yet the original code is already preserved as text in `rc`.

### 10.1. Do Not Capture Status Late

~~~bat
@echo off
some-tool.exe
echo Tool finished.

rem Design bug: at this point status may no longer belong to the tool.
set "rc=%ERRORLEVEL%"
~~~

Although commands like `echo` typically do not reset `ERRORLEVEL` on success, there is no reason to put another step between a critical command and its status capture. A step inserted later could alter status, causing the script to lose real failures.

### 10.2. Capturing Status Does Not Guarantee Valid Output

Even when `rc=0`, output may be missing a file, fail schema checks, or violate business rules. If output quality is a success criterion, the batch must **validate output separately** and pick a combined exit code per contract.

## 11. `%ERRORLEVEL%` Expansion Pitfall Inside Parenthesized Blocks

CMD parses and expands `%NAME%` differently from many languages. Specifically, inside a `(...)` command group, percent expansion can occur **when the entire block is parsed**, before commands inside execute.

~~~bat
@echo off
set "result=before"

(
    set "result=after"
    echo Inside block: %result%
)

echo After block: %result%
~~~

In standard batch execution, the line inside the block prints `before` despite `set "result=after"` preceding it. The line after the block normally sees `after`.

### 11.1. Capturing `ERRORLEVEL` Inside Parentheses Can Capture the Old Value

~~~bat
@echo off

rem Illustrates parse-too-early bug:
(
    some-tool.exe
    set "rc=%ERRORLEVEL%"
)

echo Captured rc=%rc%
~~~

`%ERRORLEVEL%` can be expanded **before the tool runs**, because CMD parses the whole block at once. When needing a tool's status, it is clearest to run the tool and capture status on **separate lines outside the block**:

~~~bat
@echo off
some-tool.exe
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" exit /b %rc%
exit /b 0
~~~

### 11.2. `IF (...) ELSE (...)` and `FOR (...)` Are Also Affected

~~~bat
@echo off
set "count=0"

for %%N in (1 2 3) do (
    set "count=%%N"
    echo Value: %count%
)
~~~

In batch files, `%%N` is `FOR` variable syntax, unlike environment-variable expansion `%count%`. Do not take `%%N` updating on each iteration as proof that `%NAME%` references update at the same time.

## 12. Delayed Expansion and `!ERRORLEVEL!`

CMD supports **delayed expansion**: when enabled, `!NAME!` can be expanded when commands execute inside a block.

~~~bat
@echo off
setlocal EnableDelayedExpansion

set "count=0"

for %%N in (1 2 3) do (
    set "count=%%N"
    echo Value: !count!
)

endlocal
exit /b 0
~~~

Expected: `Value: 1`, `2`, `3` instead of repeating the old value. Delayed expansion applies to variable expansion timing; it does not transform the rest of CMD's parser into another shell.

### 12.1. Using `!ERRORLEVEL!` When Status Must Be Handled Inside a Block

~~~bat
@echo off
setlocal EnableDelayedExpansion

(
    some-tool.exe
    set "rc=!ERRORLEVEL!"
    echo Tool returned !rc!
)

endlocal & exit /b %rc%
~~~

In the right context, `!ERRORLEVEL!` reads status after the tool executes, and then `rc` is passed out of `setlocal`. **Prerequisite:** ensure no environment variable named `ERRORLEVEL` shadows the dynamic status; verify the command actually updates status.

### 12.2. Risks with the `!` Character

When delayed expansion is enabled, `!` can be parsed as a variable-expansion delimiter, altering text/pathnames containing this character. This poses a risk for external inputs:

~~~bat
rem Use when delayed expansion is not needed:
setlocal DisableDelayedExpansion
~~~

Do not turn on delayed expansion for an entire batch just for convenience on one line if paths or data may contain `!`. Whenever possible, organize code to capture status **outside command groups**, which is easier to reason about.

### 12.3. `ENDLOCAL & EXIT /B` and Expansion Timing

~~~bat
endlocal & exit /b %rc%
~~~

On a **standalone line outside parenthesized blocks**, `%rc%` normally expands before `endlocal` runs. That lets you pass a code captured in the local environment out to `exit /b`. If that line sits inside a large pre-parsed block, it can still read the wrong value.

## 13. Do Not Let Cleanup Mask the Main Error

A batch may run main work, write logs, and clean up temporary files. If it returns only the final command's status, the original error can be overwritten by cleanup's code.

~~~bat
@echo off
some-tool.exe
set "work_rc=%ERRORLEVEL%"

echo Main task status: %work_rc%

call cleanup.bat
set "cleanup_rc=%ERRORLEVEL%"

if not "%work_rc%"=="0" exit /b %work_rc%
if not "%cleanup_rc%"=="0" exit /b 9

exit /b 0
~~~

This is an **illustrative policy**: if main work fails, prioritize the original code; if main work succeeds yet cleanup fails, map it to 9. Code 9 is an application choice, not a standard Windows cleanup code.

### 13.1. Reasonable Status Return Policies

- **Pass-through:** return the exact code of the tool or cleanup.
- **Mapping:** map raw codes onto a batch-defined code set.
- **First failure:** retain the first failure across multi-step workflows.
- **Severity priority:** pick the highest-severity failure if priorities are defined.
- **Aggregate:** log/manifest each step's status separately and return a combined code.

No single formula fits every workflow. What matters is that callers understand the contract and the script **never masks errors behind a "Done" message**.

### 13.2. Cleanup Failures Can Have Security Implications

If temporary files holding secrets fail to delete, a warning alone may be insufficient. Depending on policy, the batch must report cleanup failures explicitly and set final status to failed or requiring intervention rather than always exiting 0.

### 13.3. Anti-Pattern: Returning Only Whatever Status Remains in CMD

~~~bat
@echo off
some-tool.exe
call cleanup.bat
exit /b %ERRORLEVEL%
~~~

This can return cleanup's status instead of the main work's status. To propagate the right code, **capture status immediately after each step needing inspection**, using separate names like `work_rc` and `cleanup_rc`.

## 14. `SETLOCAL` Can Change `ERRORLEVEL`

`setlocal` opens a local environment scope in batch, restoring variables at `endlocal`. However, `setlocal` itself has `ERRORLEVEL`-modifying behavior: calling it with no arguments vs. with options like `EnableExtensions`/`EnableDelayedExpansion` can yield different statuses afterward.

~~~bat
@echo off
some-tool.exe

rem Capture status before other operations:
set "work_rc=%ERRORLEVEL%"

setlocal EnableExtensions DisableDelayedExpansion
rem Processing inside local scope.
endlocal

exit /b %work_rc%
~~~

`work_rc` was set before `setlocal`, so it persists after leaving the local scope. Never place `setlocal` **between** a business command and capturing its status unless you know `setlocal`'s exact `ERRORLEVEL` rules.

### 14.1. When `SETLOCAL` Is at the Top of the Script

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

some-tool.exe
set "work_rc=%ERRORLEVEL%"

endlocal & exit /b %work_rc%
~~~

`work_rc` exists only in local scope, yet `%work_rc%` on `endlocal & exit /b %work_rc%` expands before `endlocal` runs. That passes the code outside scope and exits the batch.

### 14.2. `SETLOCAL` Does Not Create a New Process

`setlocal`/`endlocal` manages the CMD batch's environment state, unlike spawning a child CMD via `cmd /c`. It is not a synchronization tool, creates no separate job table, and does not control termination of child processes.

### 14.3. Do Not Fake Status via an `ERRORLEVEL` Variable

Setting an environment variable named `ERRORLEVEL` does not update **CMD's internal status**. It can even make `%ERRORLEVEL%` expand to a bogus value. For a batch to return a specific code, use **`exit /b N`**.

## 15. `ENDLOCAL & EXIT /B`: Compact Code-Passing Pattern

~~~bat
@echo off
setlocal

some-tool.exe
set "rc=%ERRORLEVEL%"

endlocal & exit /b %rc%
~~~

### 15.1. `&`, `&&`, and `||` Differ

| CMD operator | Meaning |
| --- | --- |
| `A & B` | Runs B after A without requiring A to succeed |
| `A && B` | Runs B if A succeeded per CMD status |
| `A || B` | Runs B if A failed per CMD status |

Because `endlocal & exit /b %rc%` must always return `rc`, `&` is intentional; never replace it casually with `&&`.

### 15.2. Be Careful Inside Blocks

~~~bat
@echo off
setlocal
(
    some-tool.exe
    set "rc=%ERRORLEVEL%"
    endlocal & exit /b %rc%
)
~~~

**Anti-pattern:** `%ERRORLEVEL%` and `%rc%` can expand when the entire block is read, failing to reflect the new result. Place capture and exit **outside the block**, or design delayed expansion carefully.

### 15.3. Choose a Value Range Easy to Pass Across Tools

Windows process exit codes use a 32-bit representation at the API level, yet tools can display signed/unsigned forms differently. For application codes, a small, non-negative, well-documented set integrates cleanly across CMD, PowerShell, CI, and monitoring systems.

## 16. Multiple Steps: Fail-Fast, First-Failure, or Aggregate?

A batch may pass through three stages:

~~~text
Validate input
      |
      v
Transform
      |
      v
Verify output
      |
      v
Return final status
~~~

| Policy | Rule | Best suited for |
| --- | --- | --- |
| Fail-fast | Stop at first error | Later step depends on earlier step |
| First failure | Keep first error code, keep running independent steps | Gathering multiple diagnostics |
| Aggregate | Record each step's result and return combined code | Multiple independent tasks |
| Severity mapping | Most severe failure dictates code | Systems with priority levels |
| Always cleanup | Clean up resources then return per policy | Workflows with staging/temp files/locks |

### 16.1. Fail-Fast with Standardized Codes

~~~bat
@echo off
call validate.bat
if errorlevel 1 exit /b 2

call transform.bat
if errorlevel 1 exit /b 4

call verify.bat
if errorlevel 1 exit /b 5

exit /b 0
~~~

This pattern assumes errors are **positive codes** per the three steps' contracts. If a tool can return nonzero status that is not positive in CMD comparisons, `if errorlevel 1` misses it; test exact inequality with 0 after capturing the value.

### 16.2. Recording the First Failure

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "first_failure=0"

call step_one.bat
set "rc=%ERRORLEVEL%"
if "%first_failure%"=="0" if not "%rc%"=="0" set "first_failure=%rc%"

call step_two.bat
set "rc=%ERRORLEVEL%"
if "%first_failure%"=="0" if not "%rc%"=="0" set "first_failure=%rc%"

endlocal & exit /b %first_failure%
~~~

`first_failure` is preserved even if the later step succeeds. Continue to step two only when **both steps are sufficiently independent**; if step two requires valid output from step one, fail-fast is safer.

### 16.3. An Exit Code Holds Only Part of the Outcome

One integer cannot describe every step failure, cleanup issue, output artifact, and timing detail. Use structured logs or reports for details; the exit code is a compact signal helping the caller branch.

## 17. Exit Codes Must Pass Through Every Orchestration Layer

A workflow can consist of:

~~~text
CI / Task Scheduler / parent program
               |
               v
           cmd.exe /c
               |
               v
            top.bat
               |
       call middle.bat
               |
        call leaf.bat
               |
      exit /b leaf_status
~~~

For the top caller to see the right code, **each layer must pass through or map errors**. Just one intermediate batch unconditionally running `exit /b 0` is enough to hide an error occurring deeper down.

### 17.1. Three Example Files in the Same Lab Folder

`leaf.bat`:

~~~bat
@echo off
exit /b 7
~~~

`middle.bat`:

~~~bat
@echo off
call leaf.bat
set "leaf_rc=%ERRORLEVEL%"
exit /b %leaf_rc%
~~~

`top.bat`:

~~~bat
@echo off
call middle.bat
set "middle_rc=%ERRORLEVEL%"
exit /b %middle_rc%
~~~

Expected: `7` propagates from leaf through middle to top, assuming all files exist, run in the right interpreter, and no `ERRORLEVEL` environment variable shadows dynamic status.

### 17.2. One Layer Returning 0 Can Mask All Errors

~~~bat
@echo off
call leaf.bat
echo Leaf finished.
exit /b 0
~~~

This intentionally **ignores leaf's result** and reports success to the caller. Unless specified by product policy, this is a bug that printing "Leaf finished." will not cure.

### 17.3. `CALL` Is Needed to Continue in the Calling Batch

If `middle.bat` invokes `leaf.bat` without `call`, flow can transfer outright to leaf without returning to the code-forwarding lines. Do not just insert `call` and consider the job done: **code after `call`** must still capture and forward the status properly.

## 18. `CMD /C`: Returning a Code from a Child CMD Process

`cmd /c` executes a command and then exits that CMD process. From another CMD, you can test:

~~~bat
@echo off
cmd /d /c "call top.bat"
set "child_rc=%ERRORLEVEL%"

echo Child CMD status=%child_rc%
exit /b %child_rc%
~~~

- `/d` disables CMD AutoRun where applicable, keeping the test free of startup-script interference.
- `/c` executes and exits the child interpreter.
- `call top.bat` keeps batch flow explicit.
- Status is captured **immediately after the child CMD exits**.

### 18.1. `CMD /K` Is Unsuitable for Waiting on a One-Shot Task's Final Code

`cmd /k` runs the command yet keeps the shell open. The caller does not receive that process's exit code until CMD actually closes. For one-shot automation, `cmd /c` usually manages lifecycle far better.

### 18.2. Multi-Layer Quoting Requires Separate Testing

`cmd /c` has special rules for quoted strings and paths containing spaces. Never combine quotes by intuition when calling from CMD or PowerShell, or when `&`/`%`/`!` appear. Start labs in a directory with a simple path, then test the exact invocation your real application will use.

## 19. When the Caller Is PowerShell: Inspect `$LASTEXITCODE`

When PowerShell runs a native executable, `$LASTEXITCODE` normally holds the exit code of the native program that just ended. A child CMD invoked from PowerShell is also a native program:

~~~powershell
# Run in the lab directory containing top.bat.
& $env:ComSpec /d /c 'call top.bat'

$childExit = $LASTEXITCODE
"CMD child returned $childExit"
~~~

`$env:ComSpec` normally points to the CMD executable on Windows; in customized environments, verify it points to a trusted executable.

### 19.1. `$LASTEXITCODE` Differs from `$?`

- `$LASTEXITCODE`: exit code saved after a matching native command; **can remain from an earlier native command** if later statements do not update it.
- `$?`: Boolean success status of **the immediately preceding PowerShell command/pipeline**; can change as soon as you run another command.

Do not use `$?` after several `Write-Host`/`Get-Item` calls to infer the exit code of an earlier child CMD. Capture `$LASTEXITCODE` **immediately after the native command**.

### 19.2. PowerShell Wrappers Must Forward Codes Explicitly

If the entry point is a PowerShell script calling a CMD batch and exiting, state the return-code contract:

~~~powershell
& $env:ComSpec /d /c 'call top.bat'
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    Write-Error "Batch failed with status $rc"
}

exit $rc
~~~

`exit $rc` returns the code from the PowerShell wrapper in an appropriate entry-point context. Avoid using `exit` inside functions/libraries so you do not terminate an entire script/session unintentionally.

### 19.3. Never Infer Status from a Stdout Line

A batch can print `OK` and return status `7`, or print `ERROR` and return `0`. PowerShell must inspect **exit code** and **output** as two independent checks when both matter to business logic.

## 20. CI, Schedulers, and Batch-Invoking Tools

A CI runner may launch `cmd /c ...`, PowerShell, a build tool, or a process API wrapper. Any layer can run extra logic after the main script, so **do not assume** the last line of a batch determines the CI outcome if an intermediate wrapper intentionally alters codes.

### 20.1. Batch Entry-Point Template for CI

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

call build-step.bat
set "build_rc=%ERRORLEVEL%"

if not "%build_rc%"=="0" (
    echo Build failed with status %build_rc% 1>&2
)

endlocal & exit /b %build_rc%
~~~

Status is captured after the build step, used to print diagnostics, and returned outside local scope. When run via `cmd /c` or supporting runners, callers observe the result.

### 20.2. Task Scheduler Has Last Run Result, Yet Know Its Source

Windows Task Scheduler displays **Last Run Result** for tasks. The observed value can reflect the action process's code or a scheduler-specific status code. If the action launches `cmd.exe`, the process value to inspect is that of the CMD wrapper and properly forwarded batch.

Do not assume every value shown in Scheduler is "the error code of the third line inside the batch". Check the exact command line, execution account, working directory, logs, and process status.

### 20.3. `START` Can Spawn an Independent Process

A batch using `start ...` to create a new process may **not wait** for the child task to finish. In that case, the batch returning success from launching the process **does not prove the child completed its work**.

`start /wait` enables waiting in appropriate cases, though you must check exact application type, invocation, and status collection on the target Windows version. When reliable status is needed, prefer running directly, using process-management APIs, or supervisors with clear wait/exit-code capture.

## 21. Operators `&&`, `||`, and Pipelines Do Not Replace an Exit-Code Policy

CMD supports command chaining:

~~~bat
call validate.bat && call build.bat
~~~

This normally runs `build` only if `validate` is deemed successful. Yet do not confuse conditional operators with a **complete status table of every step**.

### 21.1. `A && B || C` Is Not a General `IF ELSE`

~~~bat
call validate.bat && call build.bat || echo Something failed
~~~

The final branch can run because `validate` failed **or** because `build` failed. When needing to pinpoint the failure source, capture each command's code and use explicit `if`/`goto`/subroutines.

### 21.2. CMD Pipelines Lack Bash's `pipefail` Guarantee

~~~bat
some-tool.exe | findstr /c:"READY" >nul
set "pipe_rc=%ERRORLEVEL%"
~~~

Observed status after a pipeline normally reflects **the last component** (`findstr`) per CMD rules, not a full status set across producers. The left tool may fail while the right sees matching text, or vice versa.

If you need **both the producer's code and output content**, run the tool directly, capture status right away, save output to a temp location you own, and parse afterward; do not assume CMD pipelines aggregate all errors.

### 21.3. Redirection Also Does Not Turn Text into Status

~~~bat
some-tool.exe >nul 2>nul
set "rc=%ERRORLEVEL%"
~~~

`>nul` and `2>nul` discard the specified output without **turning a failing program into a succeeding one**. Still, redirect target open errors, I/O errors, or command syntax errors can affect execution, so verify the actual command and status.

## 22. `FOR /F` Reads Output Yet Provides No Automatic Error-Code Forwarding

`for /f` can read lines from a file or a command's output into loop variables. Batch example:

~~~bat
@echo off
for /f "delims=" %%L in ('some-tool.exe') do (
    echo Output line: %%L
)
~~~

This is a **text-output processing mechanism**, not a reliable API to obtain full exit status of the single-quoted command. CMD may spawn a separate command-processing context to run the inner command, making `ERRORLEVEL` inspection from outside less direct than running directly.

### 22.1. Why Not Simply Check `ERRORLEVEL` After the `FOR` Loop?

~~~bat
@echo off
for /f "delims=" %%L in ('some-tool.exe') do echo(%%L
echo Status after FOR: %ERRORLEVEL%
~~~

Even if output appeared, you should not treat `%ERRORLEVEL%` after `for /f` as a **guaranteed proof** of `some-tool.exe`'s exit code inside the inner command context. Outcomes depend on commands, line counts, parser behavior, and how CMD handles loops.

### 22.2. When Both Output and Code Are Needed, Split into Two Controlled Steps

An easily testable design:

~~~text
Run producer directly
        |
        +--> Write stdout to an owned temporary file
        |
        +--> Capture ERRORLEVEL right after producer
        |
        +--> If status invalid: report error, do not parse output as success
        |
        +--> If status valid: parse file and validate data
        |
        +--> Clean up temp, return combined status
~~~

This is only a **policy diagram**. When writing real files, also handle file-open errors, permissions, encoding, secure temp files, cleanup failures, and race conditions. Avoid auto-creating/deleting user files in lessons solely to demonstrate status errors.

### 22.3. `FOR /F` Is Not a Parser for All Formats

`for /f` has token-splitting rules, skips blank lines, and applies default comment/escape handling. If output must preserve exact bytes, special newlines, `!` characters, or different encodings, use a better parser API/tool. Even a proper status check does not make text parsing lossless.

## 23. An Environment Variable Named `ERRORLEVEL` Can Shadow Dynamic Status

CMD provides dynamic pseudo-variable `%ERRORLEVEL%` when command extensions are suitable and no same-named variable exists in the environment. If someone creates a **real environment variable** named `ERRORLEVEL`, percent expansion can read that variable instead of the status just set by a command.

Risk illustration:

~~~bat
@echo off
set "ERRORLEVEL=not-a-status"

rem Run child CMD for a chosen exit code:
cmd /d /c "exit /b 5"

rem May print the assigned environment string, not 5:
echo Percent expansion: %ERRORLEVEL%

rem IF ERRORLEVEL queries internal status:
if errorlevel 5 echo Internal ERRORLEVEL is at least 5
~~~

Therefore, **never** use `ERRORLEVEL` as an application variable name. Use `rc`, `work_rc`, `child_rc`, or `last_tool_code` instead of conflicting names.

### 23.1. Should `SET ERRORLEVEL=N` Be Used to "Return a Code"?

No. `set "ERRORLEVEL=5"` only sets an environment variable per `set` semantics, **not equivalent** to `exit /b 5`. It also makes debugging confusing because `if errorlevel` and `%ERRORLEVEL%` report conflicting information.

### 23.2. `IF ERRORLEVEL` Still Requires a Numeric Contract

`if errorlevel N` tests internal status against a threshold, yet **does not prove every code above 0 is a business failure**. A tool may use 1 or 2 to indicate "data found for processing" or "changes detected"—always read the tool's contract.

### 23.3. Safely Capturing Integers When Shadowed Is a Separate Problem

If an environment arrives with `ERRORLEVEL` pre-set by an untrusted source, `set "rc=%ERRORLEVEL%"` is no longer reliable. Most batches should **reject/clear anomalous environment variables** at entry point or use internal-status checks free of fake variables while bounding expected codes. Never claim a single portable CMD trick handles shadowing + negative codes + block expansion simultaneously.

## 24. Do Not Assume Every Nonzero Code Means "Failure"

The 0 = success, nonzero = failure convention is widespread, yet exact meaning is determined by **each individual executable**.

### 24.1. Example with `robocopy`

Some nonzero `robocopy` codes **do not represent serious copy errors**. In many Robocopy usage contracts, codes below 8 represent completion with various informational statuses, whereas **codes 8 and above** indicate copy failures where files could not be copied.

~~~bat
@echo off
rem ILLUSTRATIVE EXAMPLE - do not run on real data without verification.
rem robocopy "C:\Source" "C:\Destination" *.txt
rem set "rc=%ERRORLEVEL%"
rem if %rc% GEQ 8 exit /b 4
rem exit /b 0
~~~

This snippet is a **mapping policy**, not a copy requirement in this lesson. In real use, verify exact tool documentation/version, copy/delete options, and data state.

### 24.2. "Pattern Not Found" Can Be a Normal Result

A text-search tool can return 1 when **no matching string was found**, not necessarily an I/O error. If business logic simply asks "present or absent?", code 1 can be a valid answer requiring its own branch.

### 24.3. `EXIT /B` Carries the Code, Does Not Interpret It

`exit /b N` merely carries number N across a batch/subroutine boundary. It **does not turn** "code 1 means no match" into "code 1 means failure" or vice versa. That is the responsibility of the caller or mapping layer.

## 25. Undefined Status Cases: Cancellation, OS Errors, and Crashes

A batch interrupted mid-run does not necessarily reach its final `exit /b N` line. For instance, a user closes the terminal, the OS terminates the process, power fails, or a tool is forcibly terminated.

When that happens:

- There is **no guarantee** batch cleanup finishes.
- There is **no guarantee** the caller receives a batch-defined code.
- A wrapper may report an OS- or scheduler-assigned code.
- Data/output state may be unverified.
- A log containing "Started" cannot by itself prove the job completed.

### 25.1. Ctrl+C Is Not a Universal POSIX Signal Code on Windows CMD

Do not mechanically apply the Unix-like `128 + signal number` convention to interpret every Ctrl+C case in CMD/Windows. Console control events, CMD, child programs, and hosts have distinct behaviors.

### 25.2. High-Reliability Workflows Require Out-of-Process Supervision

If a batch is a critical processing step, an external supervisor should record start/end timestamps, deadlines, observed exit codes, output validation results, and recovery state. A batch setting `exit /b 0` is only a signal, not proof that a transaction or output file is actually complete.

## 26. Complete Example: Validating Input and Returning Clear Codes

The following `verify-input.bat` applies simple policies:

- Never modifies or deletes input.
- Missing parameter: `2`.
- Path does not exist: `3`.
- `type` cannot read it: `4`.
- Read succeeded: `0`.
- Passes codes through both `call :label` and `endlocal & exit /b`.
- Never uses `exit` without `/b`, avoiding closing active working CMDs.

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Entry point: input filename is the first parameter.
if "%~1"=="" (
    echo Usage: %~nx0 INPUT_FILE 1>&2
    endlocal & exit /b 2
)

if not exist "%~1" (
    echo Input does not exist 1>&2
    endlocal & exit /b 3
)

call :check_readable "%~1"
set "read_rc=%ERRORLEVEL%"

if not "%read_rc%"=="0" (
    echo Input could not be read 1>&2
)

endlocal & exit /b %read_rc%

:check_readable
setlocal DisableDelayedExpansion

rem Read input only, without printing data to screen.
type "%~1" >nul 2>nul
set "type_rc=%ERRORLEVEL%"

if not "%type_rc%"=="0" (
    endlocal & exit /b 4
)

endlocal & exit /b 0
~~~

### 26.1. Explaining Execution Flow

1. `@echo off` avoids echoing every script command.
2. `setlocal` protects the caller's environment from internal variables.
3. `%~1` retrieves the first argument per CMD syntax, not a safe pathname parser for all inputs.
4. On missing argument or nonexistent file, the batch immediately returns `2`/`3`.
5. `call :check_readable` invokes the subroutine and establishes a return point.
6. `type` attempts to read the file, discarding stdout and stderr to `NUL`.
7. The subroutine captures `type`'s status right after the command, mapping errors to `4` or success to `0`.
8. Entry point captures subroutine status into `read_rc` before printing diagnostics.
9. `endlocal & exit /b %read_rc%` exits local scope and returns the final code.

### 26.2. This Is Neither a Transaction nor a Content Validator

`if exist` and `type` are only preliminary point-in-time checks. A file can change between the two commands; `type` does not validate schemas/checksums or guarantee the file remains intact for subsequent app usage. In production applications, open and verify data via dedicated APIs/tools with proper I/O failure handling.

### 26.3. Note on Special Characters in Arguments

CMD processes `%`, `!`, `^`, `&`, `|`, and quotes across multiple passes. `CALL` also has cases where commands are re-parsed. Therefore, the example uses simple lab paths and is **not a safe parser for untrusted arbitrary input**. When complex data is required, use PowerShell or APIs passing structured arguments and validate ownership.

## 27. Lab: Observing Return Codes Without Touching Important Files

Create a **new practice directory** and save `verify-input.bat` from section 26 inside it. Run the commands below only inside that lab directory, avoiding colliding with existing files.

### 27.1. Readable Input Case

~~~bat
rem Run only inside dedicated lab directory.
echo Sample input>input-demo.txt

call verify-input.bat input-demo.txt
set "rc=%ERRORLEVEL%"
echo Expected 0, actual=%rc%
~~~

### 27.2. Missing Parameter

~~~bat
call verify-input.bat
set "rc=%ERRORLEVEL%"
echo Expected 2, actual=%rc%
~~~

### 27.3. Nonexistent Input

~~~bat
call verify-input.bat file-not-created-in-lab.txt
set "rc=%ERRORLEVEL%"
echo Expected 3, actual=%rc%
~~~

If that example file happens to exist, status will differ; verify directory contents before running.

### 27.4. From a Child CMD Process

~~~bat
cmd /d /c "call verify-input.bat input-demo.txt"
set "rc=%ERRORLEVEL%"
echo Child CMD status=%rc%
~~~

This tests codes propagating across a **CMD process boundary**.

### 27.5. From PowerShell

~~~powershell
# Run when working directory is the lab and cmd.exe is trusted.
& $env:ComSpec /d /c 'call verify-input.bat input-demo.txt'

$rc = $LASTEXITCODE
"CMD child returned $rc"
~~~

### 27.6. Expected Outcomes

| Invocation | Condition | Status |
| --- | --- | --- |
| `verify-input.bat input-demo.txt` | Readable text file | 0 |
| `verify-input.bat` | Missing parameter | 2 |
| `verify-input.bat file-not-created.txt` | File absent | 3 |
| `verify-input.bat unreadable-file` | File exists yet `type` fails | 4 |
| `cmd /d /c "call verify-input.bat input-demo.txt"` | Child CMD succeeds | 0 |

Never generate errors via destructive commands like `del`, `rd /s`, `format`, or try closing the terminal with `exit`. Case `4` can be difficult to reproduce consistently across systems due to permissions/locks/paths; recognizing the branch via code review or an isolated sandbox suffices.

## 28. Practice Exercises and Answers

### Exercise A — Meaning of `exit /b 7`

~~~bat
@echo off
echo Ready
exit /b 7
~~~

**Question:** If the caller sees "Ready", does it mean the batch succeeded?

**Answer:** No. That is stdout; the batch intentionally returns status `7`. The caller must check the return code per contract rather than inferring from text.

### Exercise B — `EXIT` and `EXIT /B`

**Question:** Why should batches running inside interactive CMD prefer `exit /b 3` over `exit 3`?

**Answer:** `exit /b` exits the batch/subroutine, whereas `exit` without `/b` can close the entire executing CMD process. Scripts should avoid terminating an interpreter they do not own.

### Exercise C — What If There Is No Number?

**Question:** Are `exit /b` and `exit /b 0` guaranteed to behave identically?

**Answer:** No. `exit /b` exits the context without explicitly assigning a new status; `exit /b 0` actively returns 0.

### Exercise D — `CALL` Passing Status Through a Child Layer

`worker.bat`:

~~~bat
@echo off
exit /b 5
~~~

`main.bat`:

~~~bat
@echo off
call worker.bat
set "rc=%ERRORLEVEL%"
exit /b %rc%
~~~

**Question:** With existing files and proper interpreter, what code does `main` return?

**Answer:** `5`. `call` allows returning to the caller, `set` captures status, and `exit /b` forwards the saved code.

### Exercise E — Forgetting `CALL`

~~~bat
@echo off
worker.bat
echo Back to main
~~~

**Question:** Why should the `echo` line not be assumed to run?

**Answer:** Inside a batch, invoking another batch without `call` normally transfers control to that batch. When you need to resume after worker finishes, use `call worker.bat`.

### Exercise F — `GOTO :EOF` and `EXIT /B`

**Question:** Does `goto :eof` specify a new return code on its own?

**Answer:** No. It exits the batch/subroutine context per CMD rules; to assign a specific number, use `exit /b N`.

### Exercise G — What Comparison Is `IF ERRORLEVEL`?

Suppose internal `ERRORLEVEL` = 4:

~~~bat
if errorlevel 1 echo A
if errorlevel 4 echo B
if errorlevel 5 echo C
~~~

**Answer:** A and B match; C does not. `if errorlevel N` is a **`>= N`** comparison, not exact equality to N.

### Exercise H — Order of Check Branches

**Question:** Why check `if errorlevel 5` before `if errorlevel 1` when classifying errors by threshold?

**Answer:** Because 5 also satisfies threshold 1; checking lower thresholds first catches higher values early, losing classification accuracy.

### Exercise I — Negative Codes

**Question:** Does `if errorlevel 1` always catch every nonzero status?

**Answer:** No. If a code is interpreted as negative, `>= 1` does not catch it. Understand the value range and how tools propagate/map statuses.

### Exercise J — Early Expansion

~~~bat
@echo off
set "status=old"
(
    set "status=new"
    echo %status%
)
~~~

**Question:** Why might it print `old`?

**Answer:** `%status%` can be expanded when CMD parses the entire parenthesized block before `set` inside runs.

### Exercise K — Delayed Expansion

**Question:** Which reference syntax reads updated values inside a `for (...) do (...)` loop when delayed expansion is on?

**Answer:** `!NAME!`. Still, evaluate risks for inputs containing `!` and avoid enabling globally without care.

### Exercise L — `SETLOCAL` Overwriting Status

A tool just returned 8, and the script runs `setlocal` before capturing status.

**Question:** Can you still assume `ERRORLEVEL` remains 8?

**Answer:** No. `setlocal` can alter `ERRORLEVEL`. Capture the code **right after the tool**, before other commands.

### Exercise M — `ENDLOCAL & EXIT /B`

~~~bat
@echo off
setlocal
some-tool.exe
set "rc=%ERRORLEVEL%"
endlocal & exit /b %rc%
~~~

**Question:** Why does `rc` still work even though `endlocal` discards local variables?

**Answer:** `%rc%` is expanded on that exact line before `endlocal` executes, and `exit /b` receives the expanded value. Condition: do not place the line inside an early-parsed block.

### Exercise N — Losing Errors Because of Cleanup

Main work returns 6; cleanup returns 0; the batch simply runs `exit /b %ERRORLEVEL%` after cleanup.

**Question:** What is the problem?

**Answer:** The caller can receive 0 even though main work failed. Save `work_rc` before cleanup and decide the final status per policy.

### Exercise O — PowerShell Reading CMD Status

~~~powershell
& $env:ComSpec /d /c 'call worker.bat'
$rc = $LASTEXITCODE
~~~

**Question:** Which variable retrieves the native CMD process's exit code?

**Answer:** `$LASTEXITCODE` right after the call. `$?` is only a Boolean for the most recent PowerShell command/pipeline, not CMD's integer code.

### Exercise P — CMD Pipelines

~~~bat
some-tool.exe | findstr /c:"OK" >nul
set "rc=%ERRORLEVEL%"
~~~

**Question:** Is `rc` guaranteed to be `some-tool.exe`'s exit code?

**Answer:** No. After a CMD pipeline, status normally reflects the final component; to get the producer's code, run and capture the producer directly in a controlled structure.

### Exercise Q — `ERRORLEVEL` Shadowed

~~~bat
set "ERRORLEVEL=fake"
cmd /d /c "exit /b 5"
echo %ERRORLEVEL%
~~~

**Question:** Why can you not assume `echo` is guaranteed to print 5?

**Answer:** An environment variable named `ERRORLEVEL` can shadow dynamic `%ERRORLEVEL%` expansion. `if errorlevel 5` queries internal CMD status via a different mechanism.

### Exercise R — Valid Nonzero Codes

A copy tool uses code `1` to signify that files were copied successfully.

**Question:** Should you automatically return `exit /b 1` to CI and mark the whole workflow failed?

**Guidance:** Not automatically. Check the tool's contract, verify output, and **map status** to workflow pass/fail semantics. Robocopy is a classic example requiring code inspection before mapping pass/fail.

### Exercise S — `FOR /F` and Status

**Question:** If reading stdout via `for /f` with a subcommand, can you assume `ERRORLEVEL` after the loop is the subcommand's original code?

**Answer:** No. Loops and command-processing contexts have their own semantics; when both output and status are needed, call directly and capture verified status.

### Exercise T — Lab Success Criteria

Section 26's `verify-input.bat` checks that a file exists and is readable, then returns 0.

**Question:** Does this prove the file has the right schema and will never change?

**Answer:** No. That is only a preliminary I/O check at that point in time. Business validity requires explicit validation, especially under races or data-integrity requirements.

## 29. True/False Self-Check Table

| Statement | True/False | Explanation |
| --- | --- | --- |
| "Having `echo Success` makes the batch return 0 automatically" | False | Stdout data does not set status on its own |
| "`exit /b 3` sets return code 3 for the batch/subroutine" | True | Specifies number when leaving context |
| "`exit 3` and `exit /b 3` always behave identically" | False | `exit` without `/b` can close the CMD process |
| "`exit /b` without arguments always forces code to 0" | False | Does not explicitly set a new number |
| "Reaching the end of a batch file always means success" | False | Status depends on prior commands |
| "`call worker.bat` lets the parent batch continue running" | True | `CALL` establishes a return path |
| "Calling another batch without `CALL` always runs the next line" | False | Can transfer control outright to the other batch |
| "`call :label` and `goto :label` share the same return address" | False | `GOTO` only jumps to a location |
| "`goto :eof` takes a parameter to set exit code" | False | Does not specify a new code |
| "`if errorlevel 3` means status equals exactly 3" | False | Checks `>= 3` |
| "Checking higher thresholds before lower ones aids classification" | True | Lower thresholds also match higher values |
| "`if errorlevel 1` catches all negative statuses" | False | Negative numbers are not `>= 1` |
| "`%ERRORLEVEL%` can be shadowed by a same-named environment variable" | True | Dynamic expansion depends on conditions |
| "`set ERRORLEVEL=7` is like `exit /b 7`" | False | One sets a variable; the other sets return code |
| "`%NAME%` inside a block can expand early" | True | CMD parses the whole block |
| "Delayed expansion carries zero risk with `!`" | False | Data containing `!` can be altered |
| "`setlocal` never affects `ERRORLEVEL`" | False | Has status semantics depending on options |
| "`endlocal & exit /b %rc%` normally exports local code outward" | True | When used on an appropriate standalone line |
| "Successful cleanup proves the main task succeeded" | False | Must preserve main task status |
| "Every tool with a nonzero code is a business failure" | False | Codes depend on each tool's contract |
| "`cmd /c` runs a command and exits the child CMD process" | True | Lets caller observe process status |
| "`cmd /k` always exits right after the command" | False | `/k` keeps the interpreter open |
| "PowerShell `$LASTEXITCODE` captures native command codes" | True | Should be captured right after invocation |
| "PowerShell `$?` is the batch's integer code" | False | It is a Boolean status |
| "CMD pipelines aggregate statuses of all components automatically" | False | Lacks Bash's `pipefail` guarantee |
| "`FOR /F` automatically guarantees forwarding the inner command's status" | False | It is primarily an output-parsing construct |
| "A terminated process always reaches the final `exit /b`" | False | Can be interrupted mid-execution |
| "Code 0 proves the output checksum is valid" | False | Requires separate data validation |
| "Every wrapper layer must forward or map codes when needed" | True | One layer unconditionally returning 0 masks errors |

## 30. Checklist Before Handing Off a Batch

- [ ] Do I know whether the caller is interactive CMD, another batch, PowerShell, CI, a scheduler, or a process API?
- [ ] Do I understand `0 = success` is a common convention yet still depends on tool contracts?
- [ ] Did I avoid using `echo Done` in place of exit codes?
- [ ] Does the batch have an explicit `exit /b 0` on its success path?
- [ ] Does every failure branch have `exit /b N` matching a documented code table?
- [ ] Did I avoid using `exit N` to report errors in batches that may run from a user's CMD?
- [ ] Did I distinguish `exit /b` without arguments from `exit /b N`?
- [ ] Do I know `goto :eof` does not explicitly set a new return code?
- [ ] Did I use `call` when a parent batch must continue after a child batch?
- [ ] Did I use `call :label` properly as a subroutine rather than confusing it with `goto :label`?
- [ ] Did I block main from falling through into subroutine labels below?
- [ ] Did I capture `ERRORLEVEL` immediately after critical commands, before logging/cleanup?
- [ ] Do I remember `if errorlevel N` means status **`>= N`**, not exact equality?
- [ ] When classifying thresholds, did I check higher thresholds first?
- [ ] Do I know `if errorlevel 1` is not always equivalent to "any nonzero"?
- [ ] Did I avoid declaring an environment variable named `ERRORLEVEL` to hold app status?
- [ ] Did I avoid relying on `%ERRORLEVEL%` if a same-named variable might shadow it?
- [ ] Do I know `%NAME%` inside `(...)` blocks can expand before commands execute?
- [ ] If using delayed expansion, did I check for data containing `!`?
- [ ] Did I avoid running `setlocal`/extra commands before capturing a needed status?
- [ ] Did I place `endlocal & exit /b %rc%` where it won't expand prematurely in a block?
- [ ] Did I separate `work_rc` and `cleanup_rc` instead of letting cleanup mask the main failure?
- [ ] Does the workflow have an explicit policy: fail-fast, first-failure, mapping, or aggregate?
- [ ] Is the next step safe to execute when a prior step fails?
- [ ] Do intermediate batch wrapper layers all forward or map statuses?
- [ ] If using `cmd /c`, do I know the caller receives the child CMD process's status?
- [ ] If using `cmd /k`, do I understand the process stays open after the main command?
- [ ] When calling from PowerShell, did I capture `$LASTEXITCODE` right after the native command?
- [ ] Did I avoid treating PowerShell's `$?` as the CMD process's integer exit code?
- [ ] Did I avoid using CMD pipelines as an error-aggregating mechanism across producers?
- [ ] Did I avoid assuming `for /f` preserves exit codes of inner commands?
- [ ] Did I check which tools use nonzero as a valid non-error status?
- [ ] Are paths with spaces and special characters quoted/validated properly for context?
- [ ] Did I avoid using untrusted input to build arbitrary command strings?
- [ ] Do labs use only dedicated files without deleting or modifying production data?
- [ ] Did I test missing parameters, nonexistent files, and unreadable-file cases?
- [ ] Did I avoid treating `if exist` and status 0 as eternal proof of output integrity?
- [ ] Did I consider cases where CMD/processes are terminated before reaching the final `exit /b`?
- [ ] Do CI/services/schedulers persist exit codes alongside logs and output validation results?
- [ ] Did I test across at least two wrapper layers and observe how the caller sees the outcome?
- [ ] Does script documentation list the return-code table, reasons, and remediation steps?

**Conclusion:** to **propagate exit codes reliably when exiting a batch**, use `exit /b N` intentionally, capture `ERRORLEVEL` right after the decisive command, and forward/map codes across every layer of `CALL`, subroutines, `cmd /c`, and PowerShell/CI wrappers. Never forget that `if errorlevel N` tests a **threshold**, `%ERRORLEVEL%` can expand early or be shadowed by a same-named environment variable, and `setlocal`/`endlocal` requires proper code-passing syntax. Logs, cleanup, pipelines, and `FOR /F` do not preserve main-task status on their own. Exit codes are **compact status signals**; output content, cleanup completion, and mid-run termination cases must still be verified via business contracts, safe testing, and recovery mechanisms where needed.
