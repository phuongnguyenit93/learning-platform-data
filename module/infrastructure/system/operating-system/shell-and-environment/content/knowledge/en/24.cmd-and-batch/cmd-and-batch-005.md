# `setlocal`, `endlocal`, and Environment Change Scope

Suppose you run a `build.cmd` file that prepends a tool directory to `PATH` and invokes a compiler. The build succeeds, yet afterward every command in that CMD window uses the altered `PATH` order. Another batch enables **delayed expansion** to handle a loop, and when it finishes, the calling shell's environment is affected as well. The fundamental solution is **limiting the scope of changes** using the `setlocal` and `endlocal` command pair.

In the **CMD and Batch** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains how `cmd.exe` manages local environment layers, the difference between process environment variables and User/Machine settings, how `%NAME%` and `!NAME!` expand, and how to design batches that do not pollute the calling session. The material connects with shell concepts, quoting, `PATH`, paths, exit codes, processes, and Bash–PowerShell automation; all examples use only `LESSON_DEMO` variables, test directories, or read-only commands unless explicitly noted.

After this lesson, you will be able to:

- Understand how **`setlocal` saves environment state for restoration** and how `endlocal` returns to the previous layer.
- Distinguish **scope within a batch** from the **process environment** and persistent User/Machine variables on Windows.
- Use nested `setlocal`/`endlocal`, combined with `call`, `exit /b`, and error branches.
- Know when `EnableDelayedExpansion` is needed, how `%VAR%` is parsed per command block, and the pitfalls of `!`.
- Prevent `PATH` and temporary variables from leaking into the calling shell; recognize what **`setlocal` does not automatically undo** such as files, CWD, or child processes.
- Return **one selected result** from a local scope to the calling batch without carrying over other changes.
- Propagate exit codes, restore directories, manage quoting, and validate errors in CI batches.
- Compare CMD mechanisms with PowerShell/Bash, avoiding copying syntax from other shells.

## 1. Thinking About "Scope" Before Writing a Batch

In CMD, environment variables are name–value pairs attached to **the CMD process**. When CMD starts a child program, the child normally receives a copy of the environment at launch time. A batch file executed by CMD can directly modify the environment of the CMD executing it.

Distinguish clearly:

| Scope | Example | Controlled by `setlocal`? |
| --- | --- | --- |
| Current CMD environment variables | `set "APP_MODE=dev"` | **Yes**, if changes occur within `setlocal` scope |
| CMD settings like delayed expansion and command extensions | `setlocal EnableDelayedExpansion` | **Yes**, restores corresponding flags on layer exit |
| Environment values passed to a child | `cmd /c ...` | Child receives environment at creation time; **not retroactive** |
| Persistent User/Machine environment | `setx` or .NET API | **No**; persistent writes are a separate operation |
| Current working directory (CWD) | `cd /d ...` | **Should not be assumed restored** by `endlocal` |
| Files, registry, network, services, other processes | File write/delete, external tools | **No**; requires separate cleanup/rollback |

**`setlocal` is not a system-wide transaction.** It primarily scopes **environment state and certain CMD modes**, without undoing all side effects performed by the script.

## 2. A Standalone `set` Command Creates No Local Scope

In a CMD window, try:

```bat
set "LESSON_DEMO=outer"
echo Before: %LESSON_DEMO%
set "LESSON_DEMO=inner"
echo After: %LESSON_DEMO%
```

The variable changes from `outer` to `inner` in the same process. If a batch is invoked via `call build.cmd` from this CMD session and runs `set "LESSON_DEMO=inner"` without `setlocal`, the calling CMD session's environment may still hold `inner` after the batch returns control.

This differs from `setx`: `set` **does not write** to Windows User/Machine settings. Changes persist in **the current CMD** until reassigned, deleted, or the process closes, without syncing to other open CMD windows.

## 3. `setlocal` Opens a Separate Environment Layer

Example file `local-demo.cmd`:

```bat
@echo off
set "LESSON_DEMO=outside"
echo Before: %LESSON_DEMO%

setlocal
set "LESSON_DEMO=inside"
echo Inside: %LESSON_DEMO%
endlocal

echo After: %LESSON_DEMO%
```

Expected output:

```text
Before: outside
Inside: inside
After: outside
```

When `setlocal` runs, CMD saves the relevant environment state so it can **revert**. Subsequent changes apply only to the current layer. `endlocal` closes this layer, restoring the values that existed prior to `setlocal`.

It is not strictly required to place `setlocal` right after `@echo off` in every script, yet **putting it at the top of batches needing variable isolation** is a simple rule to prevent accidentally leaking `PATH`, temporary variables, or parse modes.

## 4. `endlocal` Restores Modified, Newly Created, and Deleted Variables

`endlocal` does not restore only a single variable named `LESSON_DEMO`. Within the local scope, CMD can modify, add, or delete many variables; when the layer ends, they revert to their pre-`setlocal` state.

```bat
@echo off
set "LESSON_DEMO=original"
set "LESSON_NEW="

setlocal
set "LESSON_DEMO=changed"
set "LESSON_NEW=temporary"
set "LESSON_DEMO="
echo During: [%LESSON_DEMO%] / [%LESSON_NEW%]
endlocal

echo After: [%LESSON_DEMO%] / [%LESSON_NEW%]
```

At `echo During`, `LESSON_DEMO` no longer exists in the local layer and `LESSON_NEW` holds `temporary`. After `endlocal`, `LESSON_DEMO` returns to `original` and `LESSON_NEW` is nonexistent again (assuming it did not exist before running).

**Note on CMD expanding empty variables:** some uses of `echo %VAR%` can make CMD treat it as `echo` with no arguments and print the echo status instead of an "empty string". When inspecting, wrap with delimiters such as `echo [%VAR%]`.

## 5. Multiple `setlocal` Layers Can Be Nested Like a Stack

Each `setlocal` pushes a new layer; each `endlocal` reverts to **the nearest still-open layer**:

```bat
@echo off
set "LESSON_DEMO=level-0"

setlocal
set "LESSON_DEMO=level-1"
echo First: %LESSON_DEMO%

setlocal
set "LESSON_DEMO=level-2"
echo Second: %LESSON_DEMO%

endlocal
echo Back to first: %LESSON_DEMO%

endlocal
echo Back to outer: %LESSON_DEMO%
```

Diagram:

```text
Initial CMD                LESSON_DEMO=level-0
  setlocal (layer 1)       LESSON_DEMO=level-1
    setlocal (layer 2)     LESSON_DEMO=level-2
    endlocal               -> level-1
  endlocal                 -> level-0
```

This is a **LIFO** (*last in, first out*) structure. Closing the wrong number of layers restores the environment at an unintended point. In long batches, clarify which code section owns each `setlocal` and avoid creating layers merely to tweak one variable without an `endlocal` plan.

## 6. Exiting a Batch Without `endlocal`: Implicit Restoration Occurs

CMD has an **implicit `endlocal` rule** for any open `setlocal` layers when a batch ends. Thus:

```bat
@echo off
setlocal
set "LESSON_DEMO=temporary"
echo During: %LESSON_DEMO%
rem Batch ends without calling endlocal explicitly.
```

Normally, the calling CMD's environment is restored when the batch finishes.

However, this is **not a reason to omit every `endlocal`**: if you still need outer-layer variables before the batch ends, want to return an intentional output, or must handle exit codes explicitly, `endlocal` makes code clearer.

In particular, batch termination does not make the OS delete files, roll back registry edits, restore all CWDs, stop background workers, or erase side effects of other programs. Do not equate **environment cleanup** with **workflow cleanup**.

## 7. `setlocal` Also Controls Command Extensions and Delayed Expansion

Besides protecting variables, `setlocal` accepts options:

```bat
setlocal EnableExtensions
setlocal DisableExtensions
setlocal EnableDelayedExpansion
setlocal DisableDelayedExpansion
```

They can be combined:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

rem Subsequent commands run in an environment layer with the settings above.

endlocal
```

Two mechanisms to distinguish:

- **Command extensions:** expands certain `cmd.exe` features and syntaxes such as variants of `if`, `for`, `set`, and several built-in commands.
- **Delayed expansion:** enables `!NAME!` to retrieve variable values at the appropriate execution stage, typically solving `%NAME%` inside parenthesized blocks and loops.

`Enable...`/`Disable...` options apply to **the current layer**. `endlocal` restores the mode state from before that layer. This is why a batch can enable delayed expansion internally without forcing the calling CMD session to keep that setting.

**Do not assume every CMD environment has identical command extensions/delayed expansion defaults.** Code depending on a feature should declare it explicitly and test on the exact target runtime.

## 8. `%NAME%` Is Expanded When CMD Parses the Command

Example:

```bat
@echo off
setlocal
set "LESSON_DEMO=before"

(
    set "LESSON_DEMO=after"
    echo Value: %LESSON_DEMO%
)

endlocal
```

You might be surprised to see `Value: before`, even though the `set` right above assigned `after`. In batch, CMD can **read and expand an entire parenthesized block** as a single unit before executing each statement inside.

When encountering a `(...)` block, `%LESSON_DEMO%` can be replaced with the value existing **before the block runs**. This is the difference between **parse time** and **execution time**, not a bug in `setlocal`.

Scope and expansion timing are two separate topics:

1. `setlocal` determines **which variable values will be restored when the layer ends**.
2. `%VAR%` expansion determines **which value is substituted into a statement when CMD parses**.

Therefore, adding `setlocal` **does not automatically fix** "variable does not update in a loop" bugs.

## 9. `!NAME!` and Delayed Expansion for Loop Blocks

With delayed expansion enabled:

```bat
@echo off
setlocal EnableDelayedExpansion

set "COUNT=0"
for %%N in (1 2 3) do (
    set /a COUNT+=1 >nul
    echo Iteration %%N: !COUNT!
)

echo Final inside local scope: !COUNT!
endlocal
```

The example is saved as a **`.cmd` file**, because inside batch files loop variables use `%%N`; if typing `for` directly at the CMD prompt, loop variable syntax is normally `%N`.

In each iteration, `!COUNT!` expands at the appropriate time to see the incremented `COUNT`, instead of freezing the pre-block value under `%COUNT%` rules.

However, delayed expansion carries a major pitfall: if input contains `!` characters, CMD can interpret or drop part of the data depending on how statements are parsed. Do not enable `EnableDelayedExpansion` carelessly when handling **filenames, passwords, tokens, or user content** containing exclamation marks.

## 10. Confining Delayed Expansion Scope to Only Where Needed

A clean design is:

```bat
@echo off
setlocal DisableDelayedExpansion

rem Process external data while delayed expansion is off.
set "LESSON_DEMO=hello!"

setlocal EnableDelayedExpansion
set "COUNT=0"
for %%N in (1 2 3) do (
    set /a COUNT+=1 >nul
    echo !COUNT!
)
endlocal

rem Outer layer returns to DisableDelayedExpansion.
echo Safe variable in outer scope: %LESSON_DEMO%

endlocal
```

This illustrative snippet uses fixed content `hello!` to clarify the idea; it is **not a safe parser for arbitrary data**. With input containing `&`, `|`, `<`, `>`, `^`, quotes, and `%`, parsing/quoting must still be analyzed separately.

Key point: you can **nest `setlocal` to enable delayed expansion only for the numeric-processing block**, then `endlocal` to restore the safer mode for data containing `!`.

For untrusted data or complex structures, prefer APIs or languages with explicit parsers rather than trying to "escape everything" in batch.

## 11. `setlocal` Can Affect `ERRORLEVEL`

In CMD, `ERRORLEVEL` is command status maintained by the shell mechanism, commonly checked with `if errorlevel N` or `%ERRORLEVEL%` when matching command extensions are active.

**A pitfall:** `setlocal` itself can adjust error level. Per documented CMD behavior, calling `setlocal` with options can set error level differently than calling it without options. Therefore **do not read the status of a critical command after running another `setlocal`**.

Example capturing status immediately after a real tool:

```bat
@echo off
setlocal

rem mytool.exe is an illustrative name; run only tools you control.
mytool.exe
set "TOOL_RC=%ERRORLEVEL%"

echo Tool exit code: %TOOL_RC%
endlocal
```

This records the error level right when `mytool.exe` exits. However, after `endlocal`, `TOOL_RC` disappears as a local variable—we still need to address **returning the error code to the caller** below.

Besides `setlocal`, many built-ins/commands can change error status. Capture `%ERRORLEVEL%` **before running unrelated commands**, and avoid creating an ordinary environment variable named `ERRORLEVEL` because it can shadow the dynamic pseudo-variable in certain situations.

## 12. Environment Variables, `ERRORLEVEL`, and Exit Status Are Three Related Layers

Suppose a compiler fails with code `2`. Distinguish:

- Code `2` of **the compiler process**.
- The error status **CMD records** after that call.
- The `TOOL_RC` value the batch may save for later use.
- The final exit status **the batch returns to the scheduler/CI**.

If a batch runs several commands and ends with `exit /b 0`, CI may see success even though the compiler failed earlier. If `TOOL_RC` was created inside `setlocal` and then erased at `endlocal`, the batch may also lose the error code it needed to return.

Thus a reliable wrapper must:

1. Invoke the tool.
2. **Immediately record the tool's exit code**.
3. Clean up environment and other resources.
4. **Return the proper exit code** to the calling batch or CI per contract.

`setlocal` helps step 3 for the environment, yet does not automatically perform steps 2 and 4.

## 13. Returning an Exit Code After `endlocal` via a Single Chained Line

Batch wrapper pattern:

```bat
@echo off
setlocal DisableDelayedExpansion

rem Demo returning code 7 without altering the system.
cmd /d /c exit /b 7
set "TOOL_RC=%ERRORLEVEL%"

endlocal & exit /b %TOOL_RC%
```

Both parts on **the same physical line**:

```bat
endlocal & exit /b %TOOL_RC%
```

are parsed by CMD while `TOOL_RC` still exists in the local layer. After `%TOOL_RC%` is replaced with `7`, `endlocal` restores the previous environment and `exit /b 7` returns the code to the caller. This pattern fits when `TOOL_RC` is a **controlled integer code** taken from an exit status.

Do not split into:

```bat
rem INCORRECT for returning a local variable after it is lost:
rem endlocal
rem exit /b %TOOL_RC%
```

After `endlocal`, `TOOL_RC` may be gone. Also **never** apply this chaining pattern directly to arbitrary input strings, as special CMD characters could be parsed as command code.

## 14. Distinguishing `exit /b`, `exit`, and End-of-Batch

```bat
exit /b 3
```

`exit /b N` normally leaves **the current batch or subroutine context** with code `N`, without intentionally closing the entire CMD window.

Distinguish:

- `exit /b N`: exits current batch/routine with code N per CMD rules.
- `exit N` without `/b`: can terminate **the running CMD process itself**, dangerous if you only meant to exit the script.
- Reaching end of file: returns control if the call style permits; open `setlocal` layers are implicitly restored.

In a subroutine invoked via `call :label`, `exit /b` normally returns to **the subroutine call site**, rather than immediately exiting the entire batch. Know which level it sits at to avoid continuing down a failed branch.

In CI, verify **the final exit code** using the exact method the runner uses to invoke the script, not merely by reading a `done` line.

## 15. Returning Exactly One Result Variable to the Outer Layer

Sometimes a batch must intentionally export one variable without leaking temporary variables:

```bat
@echo off
setlocal DisableDelayedExpansion

set "TEMP_CALC=12"
set "LESSON_RESULT=OK"

endlocal & set "LESSON_RESULT=%LESSON_RESULT%"
exit /b 0
```

CMD expands `%LESSON_RESULT%` **before** `endlocal` restores the previous layer, and then sets `LESSON_RESULT` in the outer layer. `TEMP_CALC` is not exported and disappears.

After `call` from another batch, `LESSON_RESULT` exists in the calling CMD process. This is **output via environment**, distinct from stdout, files, or exit codes.

**Warning:** if the result comes from untrusted users/files containing `"`, `&`, `|`, `%`, `!`, or newlines, this pattern can misparse or become dangerous. Do not treat `endlocal & set "X=%X%"` as a safe way to export arbitrary strings. For arbitrary data, use schema-bound output or an appropriate API.

## 16. Why Does `endlocal & set ...` Differ from Two Separate Lines?

Example:

```bat
@echo off
set "LESSON_RESULT=outer"
setlocal
set "LESSON_RESULT=inner"
endlocal & set "LESSON_RESULT=%LESSON_RESULT%"
echo Result: %LESSON_RESULT%
```

Before the `endlocal & set ...` line, the variable holds `inner`. CMD parses the whole line and replaces `%LESSON_RESULT%` with `inner`. Then:

1. `endlocal` returns to the outer layer, where `LESSON_RESULT=outer`.
2. `set "LESSON_RESULT=inner"` executes in the outer layer.
3. `echo` on the next line sees `inner`.

If written as two separate lines:

```bat
endlocal
set "LESSON_RESULT=%LESSON_RESULT%"
```

then `%LESSON_RESULT%` already belongs to **the outer layer**, no longer `inner`. **Parse timing** both enables exporting a controlled result and explains why embedding unchecked content into a CMD line is dangerous.

## 17. `call child.cmd` Usually Shares the Same CMD Process

Caller file:

```bat
rem parent.cmd
@echo off
set "LESSON_DEMO=parent"
call child.cmd
echo After child: %LESSON_DEMO%
```

Called file:

```bat
rem child.cmd
@echo off
set "LESSON_DEMO=child"
exit /b 0
```

With `call child.cmd`, both batches normally run inside **the same CMD session**. Because the child does not use `setlocal`, variables altered in the child can remain after control returns to the parent.

If the child uses:

```bat
@echo off
setlocal
set "LESSON_DEMO=child"
exit /b 0
```

then the `setlocal` layer is restored when the child exits; the parent continues seeing `parent`.

Note: when a batch directly invokes another batch **without `call`**, control can **transfer** to the new batch rather than returning to the call site. When you need to return to the caller, use `call` per contract.

## 18. `cmd /c` Creates a Different Process Than `call`

Compare:

```bat
@echo off
set "LESSON_DEMO=parent"
cmd /d /c child.cmd
echo After CMD child: %LESSON_DEMO%

set "LESSON_DEMO=parent"
call child.cmd
echo After CALL: %LESSON_DEMO%
```

If `child.cmd` uses `set "LESSON_DEMO=child"` **without `setlocal`**:

- `cmd /d /c child.cmd` creates a child CMD process. It receives an environment copy; child changes **do not return** to the parent CMD.
- `call child.cmd` uses the same CMD process per batch call semantics; changes can **persist** in the parent.

`cmd.exe`'s `/d` option disables **AutoRun commands** per the relevant mechanism, eliminating a hidden configuration source during diagnostics. It does not create a sandbox or clear the entire inherited environment.

## 19. `call :label` Does Not Automatically Create a Local Scope

CMD lets a batch invoke a subroutine:

```bat
@echo off
set "LESSON_DEMO=top"
call :ChangeValue
echo After subroutine: %LESSON_DEMO%
exit /b 0

:ChangeValue
set "LESSON_DEMO=from-subroutine"
exit /b 0
```

`call :ChangeValue` **does not create an environment scope on its own**. Thus variables changed inside the subroutine remain visible after returning.

If a subroutine only needs temporary variables, use `setlocal`/`endlocal` carefully. If it needs to return results, declare an explicit return mechanism (exit status, controlled output variable, or parsed stdout data) instead of letting all temporary variables leak into the caller.

Do not transfer Bash `local` syntax or PowerShell scope rules into CMD: **each shell has a different model**.

## 20. `PATH`: A Classic Use Case for `setlocal`

A batch needs to prepend a compiler directory to `PATH` solely during the build:

```bat
@echo off
setlocal DisableDelayedExpansion

set "PATH=C:\Tools\Compiler\bin;%PATH%"
where compiler.exe >nul 2>&1
if errorlevel 1 (
    echo ERROR: compiler not available. 1>&2
    endlocal
    exit /b 127
)

echo Tool is available.
endlocal
exit /b 0
```

This snippet **only checks** an illustrative executable name; it does not invoke the compiler. Child programs spawned inside the local scope inherit the temporary `PATH`. After `endlocal`, the calling CMD's `PATH` is restored.

Notes: `where compiler.exe` does not certify binary origin or version; directories added to `PATH` must be trusted; `setlocal` does not modify User/Machine `PATH`, update already-running processes, or stop children.

## 21. Children Created Inside a Local Scope Keep Their Environment Copy

```text
Parent CMD: PATH=original
  |
  +-- setlocal
  |     PATH=temporary
  |     +-- child.exe receives PATH=temporary when created
  |
  +-- endlocal
        Parent CMD: PATH=original
```

After `endlocal`, an **already-created** child can still see `PATH=temporary`. A child's environment is formed at process startup; `endlocal` does not alter existing children's environments.

If the child continues running in the background or spawns grandchildren, it can keep using those inherited variables. **Restoring parent variables does not equal stopping children.** A workflow needing to wait for workers must use separate monitoring/waiting and cleanup mechanisms.

## 22. `setlocal` Does Not Automatically Restore the Current Working Directory

A batch can change CWD via:

```bat
@echo off
setlocal
cd /d "%TEMP%"
echo Current directory: %CD%
endlocal
```

`endlocal` **is not a CWD-restoring operation**. If a batch changes directories within the same CMD process, actively use `pushd`/`popd`:

```bat
@echo off
setlocal

pushd "%TEMP%"
if errorlevel 1 (
    echo ERROR: Cannot change directory. 1>&2
    endlocal
    exit /b 1
)

echo Work in: %CD%
popd
endlocal
exit /b 0
```

`pushd` saves the CWD and switches to the new directory, while `popd` returns to the saved location. When `pushd` fails, **do not call `popd` as though the push succeeded**. With UNC/network paths, `pushd` behavior also depends on command extensions, network state, and permissions.

## 23. `%CD%`, `%~dp0`, and Environment Variables Do Not Mean the Same Thing

In batch, these values serve different purposes:

| Expression | Common meaning |
| --- | --- |
| `%CD%` | Current directory of CMD at expansion time |
| `%~dp0` | Drive and directory of the path used to invoke the batch file itself |
| `%TEMP%` | Temporary directory from process environment |
| `%PATH%` | List of directories for executable lookup |

Example:

```bat
@echo off
setlocal DisableDelayedExpansion
echo Current directory: "%CD%"
echo Batch directory: "%~dp0"
echo Temporary directory: "%TEMP%"
endlocal
```

`%~dp0` is a **batch parameter transformation**, not an environment variable usable arbitrarily in every shell. CWD can differ from the batch's directory, for instance when a job calls a file by absolute path from a different workspace directory.

For relative paths such as `.\config.ini`, determine whether they are relative to **the current CWD** or should be built from the batch's location. Having `setlocal` does not resolve that ambiguity.

## 24. `setx` and Registry Changes Are Outside Local Scope

Do not run this illustrative snippet on a work machine just to test `setlocal`:

```bat
@echo off
setlocal
rem DO NOT RUN:
rem setx LESSON_DEMO persistent-value
endlocal
```

`setx` **writes persistent User/Machine variables** per its options, rather than a simple Process value like `set`. `endlocal` **does not undo** User/Machine writes.

Similarly, when a script inside local scope writes files, edits the Registry, or invokes PowerShell:

```powershell
# API description only; do not run against real configuration.
# [Environment]::SetEnvironmentVariable(
#     'LESSON_DEMO', 'persistent', 'User'
# )
```

changes to **external configuration sources** persist after `endlocal`. Rolling back requires identifying the exact storage scope and building a separate restoration step.

**Principle:** use `setlocal` + `set` for single-run settings; change User/Machine only when persistence is genuinely needed and administratively authorized.

## 25. `setlocal` Does Not Make Variables Secret

A variable existing only in CMD's local scope can still be **passed to children** created inside that scope.

```bat
rem parent.cmd
@echo off
setlocal
set "LESSON_DEMO=visible-to-child"
call child-check.cmd
endlocal
```

```bat
rem child-check.cmd
@echo off
echo Child received: [%LESSON_DEMO%]
```

These two files are **illustrative examples** for learners to create in a test folder if needed; they are not pre-existing module files.

`LESSON_DEMO` can be read by the child through environment inheritance; `endlocal` only limits the calling CMD's scope. **It does not encrypt values** and does not erase copies in children, logs, process dumps, or external tools.

Never print secrets to stdout, stderr, traces, support tickets, or command history. If a program needs tokens, use secret manager/credential store mechanisms and appropriate passing policies.

## 26. `setlocal` Is Batch Syntax, Not a Generic Shell "Export Local"

`setlocal` and `endlocal` are internal commands of **`cmd.exe`**, primarily used inside **`.bat` or `.cmd` batch files**. Do not treat them as APIs that run independently in every shell:

```powershell
# In PowerShell, this is NOT equivalent syntax:
# setlocal
# $env:LESSON_DEMO = 'temporary'
# endlocal
```

In PowerShell, `$env:LESSON_DEMO` is an environment variable of **the current PowerShell process**. To scope temporary changes, save the old value and restore it in `try/finally`, or spawn a child process with a separate environment:

```powershell
$original = [Environment]::GetEnvironmentVariable(
    'LESSON_DEMO', [EnvironmentVariableTarget]::Process
)

try {
    $env:LESSON_DEMO = 'temporary'
    Write-Output "Value in current process: $env:LESSON_DEMO"
}
finally {
    [Environment]::SetEnvironmentVariable(
        'LESSON_DEMO', $original,
        [EnvironmentVariableTarget]::Process
    )
}
```

In Bash, `VAR=value command` or `( ... )` creates a different kind of scope; standard Bash syntax has no `setlocal`/`endlocal` pair. **Sharing the word "scope" does not give shells the same implementation.**

## 27. How `for` and `if` Combine with Delayed Expansion

In batch, a counter example:

```bat
@echo off
setlocal EnableDelayedExpansion
set "COUNT=0"

for %%I in (one two three) do (
    set /a COUNT+=1 >nul
    echo Step %%I / count !COUNT!
)

echo Total: !COUNT!
endlocal
```

This uses **fixed data** with names containing no special characters. With `%COUNT%` inside the block, the value can be expanded before the loop runs; `!COUNT!` reads via delayed expansion as expected.

At a direct CMD prompt, loop syntax is normally `%I`, whereas inside a `.cmd` file it is `%%I`. This is a frequent pitfall when copying a test snippet from a terminal into a batch.

When looping over file lists or text lines containing `!`, be cautious: delayed expansion can alter untrusted content during parsing. One solution is **disabling delayed expansion while receiving data**, enabling it only for controlled calculation sections, or picking a language with proper data APIs.

## 28. `if defined` vs. Checking `%NAME%`

In CMD with command extensions, `if defined NAME` checks whether an environment variable is currently defined:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LESSON_DEMO=ready"
if defined LESSON_DEMO (
    echo The variable is defined.
) else (
    echo The variable is not defined.
)

endlocal
```

This test avoids directly interpolating the variable's contents into a conditional expression like `if "%NAME%"=="..."`, which easily breaks when the value has quotes or syntax control characters.

However, `if defined` only proves **the variable exists**; it does not guarantee the value is meaningful for business logic, non-empty in the app's sense, properly formatted, or from a trusted source. For data needing complex validation, do not merely check existence and then pass it verbatim into a shell command.

Windows generally treats **environment variable names case-insensitively**, so `LESSON_DEMO` and `lesson_demo` should not be treated as two separate variables in CMD.

## 29. `if errorlevel N` Is a Threshold Test

In CMD:

```bat
@echo off
setlocal
cmd /d /c exit /b 3

set "RC=%ERRORLEVEL%"
if %RC% GEQ 3 echo Saved error level is at least 3.
if %RC% GEQ 1 echo Saved error level is at least 1.
endlocal & exit /b %RC%
```

Here `RC` is saved **immediately after the test command**. `GEQ` is an `if` numeric comparison operator when appropriate command extensions are enabled, allowing you to inspect the saved copy of the error code independent of commands in between.

Semantically, `if errorlevel N` checks whether the current error level is **greater than or equal to N**, not exact equality to N. That is why `if errorlevel 1` is commonly used to detect nonzero error codes, yet it is **not an exact check for every possible business code**, especially if a tool uses negative codes or custom conventions.

If a tool returns `1` for "record not found" and `2` for a severe error, check **specific codes per contract**. Right after running a command, capture `%ERRORLEVEL%` before diagnostic/setup commands can alter status.

When using `%ERRORLEVEL%` inside a `(...)` block, apply the **early parse** rule again. Do not read an error code inside a block after multiple commands assuming it reflects the latest command.

## 30. Case Study: Build Wrapper Keeping `PATH` Clean and Error Codes Intact

A wrapper invoking a **real tool passed by path**, setting a custom `PATH`, and returning its exit code:

```bat
@echo off
setlocal DisableDelayedExpansion

if "%~1"=="" (
    echo Usage: build-wrapper.cmd "C:\Path\To\tool.exe" 1>&2
    endlocal
    exit /b 2
)

set "TOOL_EXE=%~1"
if not exist "%TOOL_EXE%" (
    echo ERROR: tool path does not exist. 1>&2
    endlocal
    exit /b 2
)

set "PATH=C:\Tools\Compiler\bin;%PATH%"

"%TOOL_EXE%" --version
set "TOOL_RC=%ERRORLEVEL%"

endlocal & exit /b %TOOL_RC%
```

Intent of the pattern:

1. `setlocal DisableDelayedExpansion` prevents process environment changes from leaking to the caller.
2. `%~1` reads the first argument with outer quotes stripped per batch syntax; `"%TOOL_EXE%"` runs an executable at a path that may contain spaces.
3. The tool is called only with `--version` for a **non-destructive** example.
4. The tool's exit code is saved **immediately after the call**.
5. `endlocal & exit /b %TOOL_RC%` restores the environment and returns the status to the runner.

This is a **minimal wrapper for learning scope**, not a secure arbitrary-file execution mechanism for untrusted inputs. `if not exist` only checks path presence—it **does not authenticate the executable** or guarantee the file stays unchanged between check and execution. Batch also has complex parsing rules for `%`, `^`, `&`, `!`; for untrusted inputs, use process-creation mechanisms with separate `argv` rather than concatenating into a CMD line.

If a real build has multiple steps, determine **which error is primary**, when cleanup is required, and when child tasks must be canceled. Never mask tool failures with `exit /b 0` just because the script finished printing a message.

## 31. Case Study: Subroutine Returning Status Without Leaking Temporary Variables

Simple pattern:

```bat
@echo off
setlocal

call :CheckValue
set "RC=%ERRORLEVEL%"
echo Subroutine exit code: %RC%

endlocal & exit /b %RC%

:CheckValue
setlocal
set "INTERNAL_ONLY=123"

rem Simulate a failure condition without calling an external tool:
cmd /d /c exit /b 4
set "CHECK_RC=%ERRORLEVEL%"

endlocal & exit /b %CHECK_RC%
```

Control flow:

1. Batch starts an outer scope.
2. `call :CheckValue` invokes the routine inside the same CMD process.
3. The routine creates **its own scope** with `setlocal`.
4. The routine saves error code `4`, restores scope, and returns `exit /b 4`.
5. The caller captures the error code immediately; `INTERNAL_ONLY` does not leak into the outer scope.
6. The batch ends the outer scope and returns `4` to its caller.

For routines with multiple `exit /b` points, explicitly decide which scopes must close and which resources need cleanup before returning. The implicit `endlocal` at batch termination does not replace an explicit cleanup plan inside complex routines.

## 32. Case Study: Exporting One Validated Status Without Exporting the Entire Environment

Suppose a routine only needs to report `OK` or `FAIL`:

```bat
@echo off
setlocal DisableDelayedExpansion
set "LESSON_RESULT=UNKNOWN"

call :Calculate
set "CALC_RC=%ERRORLEVEL%"

echo Routine status: %LESSON_RESULT%
endlocal & exit /b %CALC_RC%

:Calculate
setlocal DisableDelayedExpansion
set "WORK_TEMP=testing"
set "OUT_STATUS=OK"

rem Export only a value from a controlled constant set.
endlocal & set "LESSON_RESULT=%OUT_STATUS%"
exit /b 0
```

`WORK_TEMP` exists only inside the routine; `LESSON_RESULT` is intentionally exported to the batch scope that called the routine; the caller of **the entire batch** remains protected by the outer `setlocal`.

This is a strength of **layered scoping**: a subroutine can send exactly one result to the parent batch, while the entire batch keeps the terminal/CI caller's environment untouched.

Limitation: the pattern uses `OUT_STATUS=OK`, a **controlled constant value**. If data comes from untrusted filenames/JSON/CLI arguments, do not pass it raw through `endlocal & set ...`.

## 33. Pitfalls That Leak State Even When Using `setlocal`

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Calling CMD's `PATH` changed | `set "PATH=..."` ran before `setlocal` or after `endlocal` | Place `setlocal` before all temporary changes |
| Variable in caller was still modified | A subroutine lacked `setlocal`, or intentionally ran `endlocal & set ...` | Define explicitly which output variables may be exported |
| `!COUNT!` prints literal exclamation marks | Delayed expansion not enabled | `setlocal EnableDelayedExpansion` in the exact needed section |
| `%COUNT%` doesn't update inside `for` loop | Whole block was parsed before the loop | Use `!COUNT!` carefully or restructure |
| Filename with `!` loses characters | Delayed expansion applied to data containing `!` | Disable delayed when handling data; avoid string concatenation |
| Error code unexpectedly turns into 0/1 | Another command or `setlocal` ran between tool and errorlevel read | Save status immediately after the tool |
| Variable lost after `endlocal` | Variable was created inside the layer just closed | Export the authorized variable, or return via stdout/exit code |
| Wrong CWD after `endlocal` | Confused environment scope with process CWD | Use `pushd`/`popd` or explicit CWD restoration |
| Child still uses old/temporary `PATH` | Child was created before parent changed environment | Understand environment snapshots at process creation |
| `setx` effects persist long-term | `setx` writes User/Machine, outside `setlocal` scope | Avoid persistent edits unless needed |
| CMD window suddenly closes | Used `exit` instead of `exit /b` | Return control inside batches using `exit /b` |
| Calling batch stops executing | Invoked another batch directly without `call` | Use `call` when control must return |

**A single symptom can have multiple causes.** When seeing the wrong `PATH`, first check its value **before `setlocal`**, inside the scope, and after `endlocal`; do not immediately alter User/Machine `PATH`.

## 34. Diagnostic Checklist for CMD Variable Scope

When a batch behaves differently between terminal and CI, check in order:

1. **Interpreter:** is the file run by `cmd.exe`, PowerShell, another Windows Terminal profile, or `cmd /c`?
2. **Invocation:** does the caller use `call child.cmd`, run the batch directly, `cmd /c`, or a CI runner spawning a new process?
3. **Scope:** does the first `setlocal` come before or after environment-modifying commands?
4. **Nesting depth:** are there nested `setlocal` calls; does `endlocal` close the nearest expected layer?
5. **Startup flags:** are `EnableExtensions`/`DisableExtensions`, `EnableDelayedExpansion`/`DisableDelayedExpansion` present?
6. **Parse order:** do variables read in the same parenthesized block as an assignment use `%...%` and expand early?
7. **Special characters:** does data contain `!`, `%`, `^`, `&`, `|`, or quotes that alter syntax?
8. **Variable names:** is the same variable used with different casing (which normally does not create two distinct names on Windows)?
9. **Exit code:** was errorlevel saved **right after the tool**? Did any other command run before saving?
10. **Return channel:** should the batch pass values via environment variable, stdout, or exit status?
11. **`PATH`:** is the change a temporary Process `PATH` or persistent User/Machine `PATH`?
12. **CWD:** are there `cd`, `pushd`, or relative paths needing restoration?
13. **Child processes:** could a process still running after `endlocal` have inherited temporary values?
14. **CI runner:** do multiple steps share one CMD process or start a fresh environment per step?
15. **Security:** could sensitive values leak into `echo on`, bare `set`, logs, or `argv`?

Tip for checking **a non-sensitive variable**:

```bat
@echo off
echo Before: [%LESSON_DEMO%]

setlocal
set "LESSON_DEMO=temporary"
echo Inside: [%LESSON_DEMO%]
endlocal

echo After: [%LESSON_DEMO%]
```

Never dump the entire environment with bare `set` into public logs; tokens, internal configuration details, or personal data may appear in it.

## 35. CI/CD: Do Not Use Session Environment as a "Database"

In CI, two steps may be **two separate CMD processes** or even two different machines/containers. A variable set with `set` or `setlocal` in step A **does not automatically reach step B**.

Model:

```text
CI step A: cmd /c build.cmd
    setlocal
    set BUILD_MODE=debug
    run tool
    endlocal
    exit /b code

CI step B: cmd /c package.cmd
    environment supplied by runner
    does not automatically know step A's local variables
```

To pass outputs between steps, use **the CI provider's official variables/outputs/artifacts mechanism**, never `setx /M` as a shared state store. Writing persistent variables on a shared runner machine can affect other jobs and make builds non-reproducible.

If the runner must detect a build failure, the script must return a nonzero code per contract. **`setlocal` restoring the environment does not guarantee the final exit code reflects the compiler**: save and pass the right code via `exit /b`.

## 36. Windows Terminal, PowerShell, and CMD Do Not Synchronize Process Variables

Two tabs in Windows Terminal can launch two independent `cmd.exe` processes. When tab A runs:

```bat
set "LESSON_DEMO=tab-A"
```

tab B does not automatically receive that value, even under **the same Windows account**. `setlocal` only controls scope **inside one process/batch**, not synchronization across windows.

PowerShell also has its own way to set Process environment:

```powershell
$env:LESSON_DEMO = 'powershell-process'
```

It is not equivalent to a CMD `set "LESSON_DEMO=..."` run in another process. A `pwsh` launched as a **child of CMD** can inherit the environment at launch time; if opened independently, it receives its environment from its own launcher.

**Do not debug by checking values in a different tab.** Measure variables directly inside the process producing the error, and identify its parent process and startup method.

## 37. Hands-On Exercises

Perform the exercises below in a **dedicated test directory** using variables starting with `LESSON_`. Do not modify User/Machine `PATH`, do not call `setx` on real settings, and do not run commands that delete or terminate processes you do not manage.

**Exercise 1 — Before, inside, and after scope.** Write a batch setting `LESSON_DEMO=outer`, opening `setlocal` and changing it to `inner`, then `endlocal`. Print all three values wrapped in `[...]` and explain the output.

**Exercise 2 — Without `setlocal`.** Write `child.cmd` setting `LESSON_DEMO=changed`, then run `call child.cmd` from `parent.cmd`. What happens to the parent's variable? Fix the child using `setlocal`.

**Exercise 3 — Add, modify, delete.** Inside one `setlocal` layer, create `LESSON_NEW`, modify `LESSON_DEMO`, and delete `LESSON_OLD`. Predict the state of all three variables after `endlocal`.

**Exercise 4 — LIFO.** Open two nested `setlocal` layers setting `LESSON_DEMO=first`/`second`. Print values after each `endlocal`. Why is the innermost layer restored first?

**Exercise 5 — Implicit end-of-batch.** Write a batch with `setlocal` and no explicit `endlocal`. Run via `call` from a calling CMD and inspect state after the batch ends. Explain why this cleanup does not undo file operations.

**Exercise 6 — Command extensions.** Explore the roles of `EnableExtensions` and `DisableExtensions` in `setlocal`. How do they differ from `EnableDelayedExpansion`?

**Exercise 7 — Block parsing.** Predict the output of `set "LESSON_DEMO=before"` followed inside `(...)` by assigning `after` and `echo %LESSON_DEMO%`. Explain by parse timing.

**Exercise 8 — Delayed expansion.** Use `setlocal EnableDelayedExpansion` to count three iterations of `for %%I in (...)`. Compare `%COUNT%` and `!COUNT!` inside the block.

**Exercise 9 — Filenames containing `!`.** Describe why enabling delayed expansion on untrusted file data can drop/alter characters. Design a workflow that disables delayed expansion when reading inputs.

**Exercise 10 — Parse mode scope.** Use two `setlocal` layers: outer `DisableDelayedExpansion` and inner `EnableDelayedExpansion`. After closing the inner layer, which expansion mode returns?

**Exercise 11 — `ERRORLEVEL`.** Run `cmd /d /c exit /b 7` in a test batch. Save the status right after the command. Why should another `setlocal` not be called before reading the error level?

**Exercise 12 — Returning error codes.** Use `endlocal & exit /b %TOOL_RC%` to return `7`. Why can splitting `endlocal` and `exit /b %TOOL_RC%` into two lines lose the value?

**Exercise 13 — `exit` vs. `exit /b`.** Write an explanation of their impact on the CMD process and caller. Do not deliberately test `exit` without `/b` in a window holding important work.

**Exercise 14 — Exporting one result.** Set `LESSON_RESULT=OK` in local scope and use `endlocal & set "LESSON_RESULT=%LESSON_RESULT%"`. Verify other temporary variables do not leak out.

**Exercise 15 — Untrusted data.** List at least five characters that make inserting arbitrary content into `endlocal & set ...` dangerous. Propose another output channel for arbitrary text data.

**Exercise 16 — `call`.** Create `parent.cmd` and `child.cmd`, having the child modify the environment without `setlocal`. Compare with a child that uses `setlocal` and explain where control returns.

**Exercise 17 — `cmd /c`.** Run the same `child.cmd` via `cmd /d /c child.cmd` and via `call child.cmd`. Why can only one of them alter the calling CMD's environment?

**Exercise 18 — Subroutines.** Create `call :Compute`, setting `LESSON_TEMP=internal` inside. Without `setlocal`, does the variable remain after the routine returns? Design a non-leaking version.

**Exercise 19 — CWD.** Change directory with `cd /d` inside `setlocal`. Explain why `pushd`/`popd` must be managed separately. Test in a temporary folder you created.

**Exercise 20 — `%~dp0`.** Run a batch from a directory different from where the file lives. Print `%CD%` and `%~dp0`; use them to explain why `.\config.ini` can look in the wrong place.

**Exercise 21 — Local `PATH`.** Write a batch prepending a hypothetical directory to `PATH` after `setlocal`; print the necessary values to compare before and after, **without using `setx`**.

**Exercise 22 — Child inheritance.** Explain why a child process spawned inside a scope can keep using old/temporary variables after `endlocal` in the parent. Can `endlocal` stop the child?

**Exercise 23 — `setx`.** Why doesn't calling `setx` inside `setlocal` make User/Machine writes a transaction rollbackable by `endlocal`?

**Exercise 24 — Secrets.** A script sets a token with `set "API_TOKEN=..."` in local scope. List ways the token can still leak and better mechanisms when running in CI.

**Exercise 25 — Parsing `if errorlevel`.** Explain the difference between `if errorlevel 3` and checking an exact error code equal to `3`. Why must error level be recorded before other commands?

**Exercise 26 — Build wrapper.** Analyze the case study in section 30: which variables are restored, how output/error codes are passed out, and what **is not undone by `setlocal`**?

**Exercise 27 — Failing subroutine.** Run the `:CheckValue` test from section 31; why does the caller receive code `4` even though `INTERNAL_ONLY` vanished?

**Exercise 28 — One allowed output.** In the section 32 case study, does `WORK_TEMP` remain in the batch after `call :Calculate`? Why is `LESSON_RESULT` allowed across one layer yet does not necessarily leak to the CI caller?

**Exercise 29 — CMD and PowerShell.** Compare `setlocal/endlocal` with `$env:LESSON_DEMO` in PowerShell and a `try/finally` environment restoration block. Why can't syntax be copied between shells?

**Exercise 30 — Synthesis design.** Design a `run-tests.cmd` batch with `setlocal`, `DisableDelayedExpansion`, tool checking, temporary `PATH`, CWD management via `pushd/popd`, exit-status capture, exporting only a validated result, and returning the exact code to CI. Build a test matrix for success, missing tool, mid-run failure, input with spaces, still-running child, and repeated runs.

## 38. Key Takeaways

- **`setlocal` saves a local environment layer**, and `endlocal` restores the nearest layer. Multiple layers can be nested in **LIFO** order.
- **`set` in CMD does not create a scope by itself**. If a batch modifies `PATH` or other variables without `setlocal`, changes can leak into the calling CMD.
- **When a batch exits, remaining open `setlocal` layers close implicitly**, yet that does not mean files, registry, CWD, child processes, or external side effects are rolled back.
- **`setlocal EnableDelayedExpansion` and `DisableDelayedExpansion` control expansion mode**, not only environment variables. `endlocal` restores the previous layer's mode state.
- **`%NAME%` can be expanded when parsing an entire block**, while `!NAME!` with appropriate delayed expansion reads updated values inside loops.
- **Data containing `!` and special CMD characters** can be misprocessed. Do not enable delayed expansion or inject untrusted content into commands without validation.
- **`call child.cmd` normally shares the CMD process with the calling batch**, whereas `cmd /c` spawns a new process with a copy of the environment; `call :label` does not automatically create a local scope.
- **`exit /b` returns control/exit codes**, unlike `exit` without `/b` which can close the CMD process.
- **Save `%ERRORLEVEL%` right after the main tool**; do not let other commands overwrite the error code. `if errorlevel N` checks **greater than or equal to N**.
- **`endlocal & exit /b %RC%`** is the pattern to pass a controlled integer code across the scope boundary; **`endlocal & set "OUT=%OUT%"`** can export one selected value, yet is not safe by default for arbitrary data.
- **`setlocal` is best suited for `PATH` and temporary variables of a single run**. User/Machine writes via `setx` or .NET APIs fall outside its undo mechanism.
- **Restoring the environment differs from restoring CWD or stopping child processes**. Use `pushd/popd`, worker waiting/cleanup, and dedicated rollback when workflows require them.
- **In CI and multi-shell apps, specify the exact process, interpreter, `PATH`, and output contract**. Never use a single step's local variables as a cross-step state store.

Understanding **`setlocal`, `endlocal`, and environment change scope** helps you write self-contained batches that do not break the caller CMD's configuration, do not leave permanent `PATH` changes, and return verifiable results to scripts/CI. A solid batch always knows **which changes are temporary, which are external side effects, and exactly what is allowed across the scope boundary**.
