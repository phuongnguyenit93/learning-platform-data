# Command-Chaining Syntax Differences Across Shells and Versions

## 1. One Command Line, Which Shell Is Parsing It?

Consider the command:

```bash
prepare && build || recover
```

In Bash, this is a conditional chain: run `build` only if `prepare` succeeds; `recover` may run if **the whole left-hand chain** finishes with failure. In PowerShell 7+, `&&` and `||` are also **pipeline chain operators** running the next step based on success state; however, **Windows PowerShell 5.1 does not support that syntax**. In `cmd.exe`, `&&` and `||` also exist, yet string parsing, variable expansion, exit codes, and command-grouping rules differ from Bash.

Therefore, **you cannot evaluate a chained command merely by looking at symbols**. You must know exactly which program is parsing it: Bash, POSIX `sh`, Zsh, `cmd.exe`, Windows PowerShell 5.1, or PowerShell 7+.

This lesson belongs to the **Pipelines and Command Chaining** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. While mastering the command line across shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, processes, and Bash/PowerShell scripts, you must pick syntax valid for the active interpreter and check status properly.

After this lesson, you will be able to:

- Distinguish **sequential execution**, **conditional execution**, **pipelines**, **background execution**, and **command grouping**.
- Read the exact meaning of `;`, `&&`, `||`, `|`, `&`, and `|&` per shell.
- Predict which commands actually run when a step returns a non-zero exit code.
- Understand differences among Bash/POSIX shells, `cmd.exe`, Windows PowerShell 5.1, and PowerShell 7+.
- Distinguish pipeline status, Bash/PowerShell `$?`, PowerShell `$LASTEXITCODE`, and `cmd.exe` `ERRORLEVEL`.
- Choose compatible approaches instead of short syntax that fails on the target version.
- Avoid pitfalls when embedding shell commands into strings containing untrusted data.

## 2. Orientation Table: Identical Symbols Do Not Guarantee Identical Meaning

| Symbol / intent | Bash and POSIX `sh` | PowerShell 5.1 | PowerShell 7+ | `cmd.exe` |
|---|---|---|---|---|
| Two sequential commands | `;` or newline | `;` or newline | `;` or newline | `&` or appropriate newline |
| Next step if previous succeeded | `&&` | `if ($?) { ... }` or explicit check | `&&` or `if` | `&&` |
| Next step if previous failed | `\|\|` | `if (-not $?) { ... }` or explicit check | `\|\|` or `if` | `\|\|` |
| Pipe output to input | `\|` passes bytes between processes | `\|` primarily object pipeline | `\|` primarily object pipeline | `\|` connects console handles/byte streams |
| Merge stderr into pipeline | Bash has `\|&`; POSIX `sh` usually uses `2>&1 \|` | `2>&1 \|` per PowerShell streams | `2>&1 \|` per PowerShell streams | `2>&1 \|` in applicable contexts |
| Background execution | `command &` | `Start-Job` or corresponding background mechanism | Has job/background operators by version; `Start-Job` remains clear | `start` to launch process per cmd rules |
| Invoke command name stored in variable | Controlled expansion, ideally array argv | `& $command` | `& $command` | Own rules, not PowerShell `&` |

This table is only a starting point. For instance, `&` in **Bash** runs a command asynchronously; in **cmd.exe**, it normally separates two commands; in **PowerShell**, `&` before an expression is the **call operator**. Misusing it creates completely different behavior.

**Do not treat the table as automatic syntax substitution.** What counts as "run next if succeeded" also depends on how each shell and target program defines success.

## 3. Five Distinct Relationships to Identify Before Chaining

1. **Sequential:** run A, then run B, without conditioning on A's success.
2. **Conditional AND:** run B only if A is considered successful.
3. **Conditional OR:** run B only if A is considered failed.
4. **Pipeline:** A's output becomes B's input, plus status-determination rules.
5. **Asynchronous:** launch A without waiting for A to complete before continuing other steps.

```mermaid
flowchart TD
    A["Need to coordinate two tasks"] --> B{"Primary goal?"}
    B -->|"Order, unconditional"| C["Sequential list"]
    B -->|"Only on success/failure"| D["Conditional && / || or if"]
    B -->|"Transfer data"| E["Pipeline |"]
    B -->|"Do not wait for completion"| F["Background work / job"]
    C --> G["Check shell and version"]
    D --> G
    E --> G
    F --> G
    G --> H["Verify exit codes, streams, and quoting"]
```

An important point: **`|` does not mean "run B only if A succeeded"**. Pipeline stages are normally created and wired together; a failure in A may only be detected via status mechanisms rather than stopping B from starting.

## 4. Bash: `;` and Newlines Express Order, Not Condition

```bash
printf 'Step one\n'; printf 'Step two\n'
```

The two commands run one after another. The second command is not **conditioned** on the first command's status.

```bash
false; printf 'Still continues\n'
```

`false` returns status 1, yet `printf` still runs in normal Bash context. This illustrates command separation, not a guarantee that execution "never stops" in all shell modes: options like `errexit` or syntax errors can alter execution flow.

Writing on two lines expresses the same sequential intent:

```bash
printf 'A\n'
printf 'B\n'
```

**Reading tip:** `;` terminates a command/list element, whereas `&&` and `||` express conditions based on status.

## 5. Bash: `&&` Runs the Right Side Only When the Left Side Succeeds

```bash
true && printf 'Runs because previous succeeded\n'
false && printf 'Not printed\n'
```

For simple commands, success normally means **exit code 0**. `true` returns 0; `false` returns 1.

A realistic example without files:

```bash
validate_input() {
  [[ -n "${1-}" ]]
}

validate_input 'data' && printf 'Valid input\n'
validate_input '' && printf 'Not printed\n'

unset -f validate_input
```

`&&` is a concise way to run the next step based on status. Yet if you need clear error messages, multiple branches, or cleanup, `if ...; then ...; else ...; fi` is usually easier to follow.

### The left side can be an entire pipeline

```bash
printf 'apple\nbanana\n' | grep -F banana && printf 'Found banana\n'
```

`&&` inspects the status of the **left-hand pipeline** per shell rules, not simply "run after stdout has data". In default Bash, pipeline status is normally determined by the last command. The `pipefail` section below explains the consequences.

## 6. Bash: `||` Runs the Right Side Only When the Left Side Fails

```bash
false || printf 'Previous step failed\n'
true  || printf 'Not printed\n'
```

`||` is often used to provide fallbacks, print warnings, or exit with a custom message:

```bash
required=''
[[ -n "$required" ]] || {
  printf 'Missing required value\n' >&2
}
```

This example omits `exit` because it illustrates behavior in a practice session. In production scripts, decide explicitly when to return an error code or exit to avoid proceeding in an invalid state.

### Caution: "no results" is not always a system error

`grep` normally returns:

- `0`: matching line(s) found;
- `1`: no matching lines found;
- `2` or another value: read error, invalid option, or other issue depending on implementation.

```bash
printf 'alpha\nbeta\n' | grep -F gamma || printf 'Not found (or error)\n'
```

`||` does not know why it failed. If distinguishing "no match" from I/O errors matters, capture and handle the **exact exit code**, rather than routing all non-zero statuses into the same branch.

## 7. Common Trap: `A && B || C` Is Not a Full `if/else`

A misleading pattern:

```bash
true && false || printf 'C still runs\n'
```

`A` succeeds so `B` runs; `B` fails so `C` still runs. Meaning `C` does not run only when `A` fails.

| A | Does B run? | B returns status | Can C run? |
|---|---|---|---|
| Succeeds | Yes | Succeeds | No |
| Succeeds | Yes | Fails | Yes |
| Fails | No | — | Yes |

When your intent is **"if A is true run B, otherwise run C"**, write:

```bash
if true; then
  printf 'Then branch\n'
else
  printf 'Else branch\n'
fi
```

The condition in Bash `if` checks the **exit status of a command or command list**, not directly whether stdout contains the text `"true"`.

### Aside: `&&` and `||` have their own associativity

In Bash/POSIX shells, AND-lists and OR-lists share the same precedence within this group and evaluate left to right. However, commands inside a pipeline bind tighter:

```bash
false || true && printf 'C still runs\n'
```

Do not assume Boolean operator precedence from other programming languages. When logic has multiple branches or non-trivial statuses, use `if` or explicit command grouping.

## 8. Bash: `|` Is a Pipeline, Not a Conditional Operator

```bash
printf 'one\ntwo\nthree\n' | grep -F two | wc -l
```

`|` connects the previous step's **stdout** to the next step's **stdin**. In Bash/Unix, this channel transfers bytes; tools interpret them as text or binary data.

Two different situations:

```bash
false && printf 'NOT RUN\n'
false | cat
```

- With `&&`, `printf` does not run because `false` returns non-zero.
- With `|`, `cat` still runs in the pipeline yet receives zero stdout bytes from `false`.

**A pipeline is not an automatic "run next only if A succeeded" mechanism.** The shell can start processes in a pipeline nearly concurrently. Overall pipeline status does not guarantee every child command succeeded.

### Stderr does not enter the pipe by default

```bash
(
  printf 'DATA\n'
  printf 'WARNING\n' >&2
) | grep -F DATA
```

`grep` reads only `DATA` from the left stdout. `WARNING` goes to separate stderr, normally the terminal. To merge intentionally:

```bash
(
  printf 'DATA\n'
  printf 'WARNING\n' >&2
) 2>&1 | grep -F WARNING
```

Merging stderr into stdout can break JSON/CSV expected by the consumer. Do not merge both streams merely to "see all logs" if the next step parses structured data.

## 9. Bash, POSIX `sh`, and the `|&` Operator

Bash offers:

```bash
(
  printf 'OUT\n'
  printf 'ERR\n' >&2
) |& grep -F ERR
```

`|&` is shorthand to send both stdout and stderr of the left command into the pipe. In Bash, `|&`'s implicit stderr redirection applies after other redirections on the left command; therefore do not use it carelessly alongside `>file` on the same command.

For scripts targeting POSIX `sh` compatibility, use the explicit form:

```sh
(
  printf 'OUT\n'
  printf 'ERR\n' >&2
) 2>&1 | grep -F ERR
```

The `|&` syntax is **not required by POSIX `sh`**. Some shells support it as an extension, yet working in Bash does not mean it works under `/bin/sh` everywhere.

**Check the shebang:** `#!/usr/bin/env bash` requests Bash; `#!/bin/sh` requests the system's `sh`. On many Linux distributions, `sh` links to `dash` or a shell other than Bash.

## 10. Bash: `&` Is Asynchronous Execution, Not a Sequential Separator

```bash
sleep 1 &
job_pid=$!
printf 'Started job with PID: %s\n' "$job_pid"
wait "$job_pid"
job_status=$?
printf 'Job exited: %s\n' "$job_status"
```

In Bash, `&` after a command or pipeline launches it **asynchronously**. The parent shell does not wait for the job to finish upon seeing `&`. `$!` normally provides the PID of the most recent asynchronous job; `wait` waits for the specified job and lets you collect its status.

**Never confuse `&` with `&&`:**

| Bash | Meaning |
|---|---|
| `A &` | Run A asynchronously |
| `A; B` | Run A then B in normal order |
| `A && B` | Run B if A succeeds |
| `A \| B` | Connect A's stdout to B's stdin |

Background execution provides no automatic file synchronization and does not guarantee a job finishes before a dependent write step. When B's data depends on A's output, use `wait` or an orchestration workflow with status checks.

## 11. Bash: Grouping Commands with `{ ...; }` vs. Subshells `(...)`

Grouping multiple commands affects both **variable scope** and redirection behavior:

```bash
value='outer'

{
  value='group'
  printf 'Inside group: %s\n' "$value"
}

printf 'After group: %s\n' "$value"
```

With normal `{ ...; }` in Bash, commands run in the current shell, so `value` becomes `group`.

In a subshell:

```bash
value='outer'

(
  value='subshell'
  printf 'Inside subshell: %s\n' "$value"
)

printf 'After subshell: %s\n' "$value"
```

Outside normally stays `outer`. Subshells provide an isolated scope for shell variables and state.

### Grouping combined with conditionals

```bash
if true; then
  {
    printf 'Step A\n'
    printf 'Step B\n'
  }
else
  printf 'Error step\n'
fi
```

In a block with multiple critical operations, check statuses of required steps rather than assuming the **status of the last line in the group** reflects all earlier failures.

## 12. Bash Operator Precedence: Pipelines First, Conditional Chains Second

Consider:

```bash
printf 'alpha\nbeta\n' | grep -F beta && printf 'Found\n'
```

Read as: the **data-filtering pipeline** yields success status, then `printf` runs.

Conceptual diagram:

```mermaid
flowchart LR
    A["producer"] -->|"stdout bytes"| B["grep"]
    B -->|"pipeline status"| C{"succeeded?"}
    C -->|"Yes"| D["printf Found"]
    C -->|"No"| E["Skipped"]
```

Bash does not use the same operator precedence as conditional operators in JavaScript/Python. Nested chains can be hard to follow even when valid. For multi-branch logic, prefer:

```bash
if printf 'alpha\nbeta\n' | grep -F beta > /dev/null; then
  printf 'Found\n'
else
  printf 'Not found or error\n'
fi
```

Still distinguish `grep`'s no-match exit code from tool errors if business logic requires it.

## 13. Bash Pipeline Status: Default vs. `pipefail`

In default Bash, pipeline status follows the **last command**:

```bash
false | true
status=$?
printf 'Default status: %s\n' "$status"
```

`false` failed yet `true` succeeded, so the overall pipeline status is normally `0`.

To inspect individual stages:

```bash
false | true
parts=("${PIPESTATUS[@]}")
printf 'status false=%s; true=%s\n' "${parts[0]}" "${parts[1]}"
```

`PIPESTATUS` is a Bash-specific array and must be **captured immediately after the pipeline**. Any subsequent command, even an assignment, can overwrite that state.

Bash provides `pipefail`:

```bash
(
  set -o pipefail
  false | true
  status=$?
  printf 'Status with pipefail: %s\n' "$status"
)
```

With `pipefail` on, the pipeline returns the status of the **rightmost failing command** if any failed, or 0 if all succeeded. Wrap in a subshell to avoid modifying the parent shell's options.

**Never copy `set -o pipefail` into POSIX `sh` assuming it always exists.** Some `sh` shells support it, others do not; it is not a portable feature you can assume across all shells.

## 14. `set -e` / `errexit` Does Not Turn Scripts into Transactions

A Bash script may enable:

```bash
set -e
```

This option makes the shell exit when certain commands fail, **yet has many contextual exceptions**: commands in `if` conditions, `&&`/`||` lists, pipelines, `!` negations, or functions called from such contexts are handled differently.

Hence, never rely on `set -e` as a general-purpose exception handler guaranteeing every error is caught. For steps that must not fail, use explicit checks:

```bash
important_step() {
  return 7
}

if important_step; then
  printf 'Step succeeded\n'
else
  step_status=$?
  printf 'Step failed with code %s\n' "$step_status" >&2
fi

unset -f important_step
```

When chaining `&&`/`||`, remember status is a **code from the command**. A command may treat "not found" as a non-zero status even though it is an expected application outcome.

## 15. Windows PowerShell 5.1: `;` Exists, `&&`/`||` Do Not

In **Windows PowerShell 5.1**, writing:

```powershell
Write-Output 'A'; Write-Output 'B'
```

is valid: `;` separates two statements. However:

```powershell
# DOES NOT RUN in Windows PowerShell 5.1:
# Write-Output 'A' && Write-Output 'B'
```

Pipeline chain operators `&&` and `||` **exist only starting in PowerShell 7**. In Windows PowerShell 5.1, those tokens cause parser errors.

### 5.1 compatibility: use `if` with command status

```powershell
Test-Path -LiteralPath '.'
$ok = $?

if ($ok) {
    Write-Output 'Previous step succeeded.'
}
else {
    Write-Output 'Previous step failed.'
}
```

This is a simple example of **saving `$?` right after the command being checked**. In real work, `Test-Path` also emits a Boolean output value; distinguish:

- **Returned result:** e.g., `$false` indicating the path does not exist.
- **Whether the command hit an execution error:** reflected via `$?` per PowerShell rules.

`Test-Path` returns `$false` for a missing path while still **executing successfully**. Thus `if ($?)` is no replacement for checking `Test-Path`'s Boolean output value.

Clearer example:

```powershell
$exists = Test-Path -LiteralPath './not-created-by-this-lesson.txt'

if ($exists) {
    Write-Output 'File exists'
}
else {
    Write-Output 'File missing'
}
```

Check **the data returned by the cmdlet**, rather than forcing every Boolean result into an error status.

## 16. Windows PowerShell 5.1: Running the Next Step Only Without Errors

For cmdlets, choose explicit error behavior:

```powershell
try {
    Get-Item -LiteralPath './missing-file-for-lesson-011.txt' -ErrorAction Stop |
        Out-Null

    Write-Output 'Runs only if Get-Item succeeded.'
}
catch {
    Write-Output "Could not get file: $($_.Exception.Message)"
}
```

Because `-ErrorAction Stop` converts many cmdlet **non-terminating errors** into **terminating errors**, `catch` can handle them. Note that parse/syntax errors or errors outside the cmdlet error contract may behave differently; do not treat all PowerShell errors identically.

For a cmdlet raising a non-terminating error without `-ErrorAction Stop`, the pipeline can keep running subsequent stages. Hence, to implement "run B only if A succeeded", **the shortest code is not always the safest**: use `try/catch`, `-ErrorAction Stop`, and check outputs where needed.

## 17. PowerShell 7+: Pipeline Chain Operators `&&` and `||`

PowerShell 7 and later allow:

```powershell
Write-Output 'A' && Write-Output 'B'
```

`&&` runs the right-hand pipeline when the left-hand pipeline is deemed successful per PowerShell execution status. Similarly:

```powershell
& { Write-Error 'Error occurred' -ErrorAction Continue } ||
    Write-Output 'Runs when the left pipeline reports failure.'
```

These are **pipeline chain operators**. They **do not** check "whether the previous command's stdout was empty" or the Boolean returned by a command.

Boolean output example:

```powershell
# Test-Path returns False if the path does not exist,
# yet Test-Path itself can still execute successfully:
Test-Path -LiteralPath './missing-file-for-lesson-011.txt' &&
    Write-Output 'Test-Path command executed successfully.'
```

If you only want to run code when the file exists, inspect the return value directly in `if`:

```powershell
if (Test-Path -LiteralPath './missing-file-for-lesson-011.txt') {
    Write-Output 'File exists.'
}
else {
    Write-Output 'File does not exist.'
}
```

### Do not use `&&` as if it were `-and`

In PowerShell:

- `&&`, `||` are **pipeline chain operators** (PowerShell 7+).
- `-and`, `-or` are **expression logical operators**, normally operating on Boolean values.
- `;` separates statements without creating conditions.

Valid in both Windows PowerShell 5.1 and PowerShell 7+:

```powershell
$hasInput = $true
$enabled = $false

if ($hasInput -and (-not $enabled)) {
    Write-Output 'Boolean condition is true.'
}
```

Do not turn a native call with side effects into an `-and` operand merely because it looks like `&&`. Choose syntax expressing whether you are **testing a value** or **testing command execution success**.

## 18. PowerShell 7+: Same `A && B || C` Trap as Bash

Pattern:

```powershell
Write-Output 'A' && Write-Output 'B' || Write-Output 'C'
```

evaluates based on pipeline status, not a guaranteed "if A then B else C" in all cases.

If `A` succeeds yet `B` fails, `C` can run. When a genuine `else` branch is needed, prefer:

```powershell
$canRun = $true

if ($canRun) {
    Write-Output 'Then branch'
}
else {
    Write-Output 'Else branch'
}
```

`Write-Output` in the first snippet almost always succeeds, so it only proves syntax validity. To test failures, use a function/test with deterministic outcomes rather than destructive file operations.

### Why avoid uncontrolled failure examples?

In PowerShell, cmdlets have *non-terminating errors*, terminating errors, logical streams, and native programs returning non-zero codes. These are **not always equivalent**. Using small controlled tests and observing `$?`/`$LASTEXITCODE` avoids false conclusions about "what failed".

## 19. PowerShell: Native Executables and `$LASTEXITCODE`

When PowerShell runs a native program, its exit code is normally recorded in `$LASTEXITCODE`. This is a numeric value separate from `$?`, which reflects PowerShell's status for the last command/pipeline.

On machines with Python:

```powershell
python -c 'import sys; sys.exit(7)'
$nativeCode = $LASTEXITCODE
Write-Output "Native exit code: $nativeCode"
```

Expected output is `7`. Do not read `$LASTEXITCODE` **after several other cmdlets** assuming it reflects the latest cmdlet's status: it can retain the code from an earlier native call.

### Checking native commands in a way compatible with PowerShell 5.1

```powershell
# Example only when Python is actually installed:
python -c 'import sys; sys.exit(7)'
$nativeCode = $LASTEXITCODE

if ($nativeCode -eq 0) {
    Write-Output 'Native command succeeded.'
}
else {
    Write-Output "Native command failed: $nativeCode"
}
```

Explicit numeric checking is easy to reason about when supporting Windows PowerShell 5.1, which lacks `&&`/`||`. Newer PowerShell versions also offer settings controlling native error handling; for high-assurance systems, verify the exact version and executable contract.

### An example without Python on Windows

In PowerShell on Windows, a native program like `cmd.exe` can produce an intentional exit code, yet never confuse that invocation with PowerShell syntax. Anything passed to `cmd.exe /c` is interpreted by **`cmd.exe`'s parser**.

## 20. PowerShell: `;`, `|`, and `&` Are Three Different Mechanisms

In PowerShell:

```powershell
Write-Output 'A'; Write-Output 'B'
```

`;` separates statements.

```powershell
1, 2, 3 | ForEach-Object { $_ * 10 }
```

`|` passes **objects** between cmdlets. Do not confuse with Bash/Unix pipes transferring bytes between processes.

```powershell
$commandName = 'Get-Date'
& $commandName
```

`&` before an expression is the **call operator**, executing the specified command. It is **not** a sequential command separator like `&` in `cmd.exe`.

Newer PowerShell versions offer background pipeline operators alongside job cmdlets; verify version and job-management models. When a pattern working clearly in Windows PowerShell 5.1 is needed, use `Start-Job` for supported tasks and `Wait-Job`/`Receive-Job` to collect results; jobs have separate scopes and serialization, differing from Bash jobs in many respects.

## 21. PowerShell: Script Blocks and Compound Command Scope

PowerShell uses `{ ... }` to define a **script block**; do not assume braces in PowerShell share the same syntax as Bash `{ ...; }` groups.

```powershell
& {
    Write-Output 'Inside script block'
    Write-Output 'Second step'
}
```

`&` before the script block **invokes** it. Meanwhile, Bash executes a group:

```bash
{
  printf 'Inside group\n'
  printf 'Second step\n'
}
```

PowerShell also has dot-sourcing `. { ... }` with different scoping meaning; Bash's dot command `. ./file.sh` sources a shell file instead. Similar-looking symbols do not guarantee identical variable/function side effects.

When chaining logic becomes complex, prefer defining functions with clear inputs/outputs and using `try/catch` or `if` instead of hard-to-trace statement chains.

## 22. `cmd.exe`: `&`, `&&`, `||`, and `|`

In Windows **Command Prompt (`cmd.exe`)**:

```bat
echo A & echo B
```

`&` separates commands sequentially—not Bash-style background execution.

```bat
echo A && echo B
```

`&&` runs the next command if the previous is deemed successful per `cmd.exe` rules (normally based on exit code).

```bat
cmd /c exit /b 7 || echo Previous step failed
```

`||` runs the right branch when the left status indicates failure; this example uses a child `cmd` without modifying files. Run within `cmd.exe`; quoting rules change when wrapping this inside PowerShell or another program.

And:

```bat
echo alpha | findstr alpha
```

`|` connects left stdout to right stdin per console program stream rules.

### Why is it different from Bash?

`cmd.exe` uses `^` to escape many metacharacters, uses `%VAR%` and `!VAR!` variables when delayed expansion is enabled, and has different `(...)` grouping and piping rules from Bash.

Do not copy:

```bash
command &
```

from Bash to `cmd.exe` assuming it runs a background job. In `cmd.exe`, `&` is a separator expecting another command on the right; launching asynchronously uses `start` or suitable APIs.

## 23. `cmd.exe`: Variable Expansion and Command Groups Can Surprise You

In `cmd.exe` batch scripts, `%VAR%` variables can be expanded **when the parser reads an entire command block**, before individual statements inside the block update values. Thus:

```bat
@echo off
set "N=old"
(
  set "N=new"
  echo %N%
)
```

`echo %N%` can still print `old` because `%N%` was expanded when the block was parsed. This is not how Bash `$N` or PowerShell `$N` variables behave.

When you must read updated values **within the same batch block**, `cmd.exe` offers **delayed expansion**:

```bat
@echo off
setlocal EnableDelayedExpansion
set "N=old"
(
  set "N=new"
  echo !N!
)
endlocal
```

This normally prints `new`. **Warning:** when data contains `!`, delayed expansion can alter content. Never enable it blindly in scripts processing arbitrary text; choose parsing/escaping carefully.

This shows that even though `&&` and `||` look like Bash, execution environments and variable expansion can yield markedly different outcomes.

## 24. More Accurate Behavioral Comparison Table

| Goal | Bash / POSIX shell | Windows PowerShell 5.1 | PowerShell 7+ | `cmd.exe` |
|---|---|---|---|---|
| Run A then B | `A; B` | `A; B` | `A; B` | `A & B` |
| Run B only if A succeeded | `A && B` | `A; $ok=$?; if ($ok) { B }` | `A && B` | `A && B` |
| Run B if A failed | `A \|\| B` | `A; $ok=$?; if (-not $ok) { B }` | `A \|\| B` | `A \|\| B` |
| Send A's output to B | `A \| B` (bytes) | `A \| B` (objects/native bridge) | `A \| B` (objects/native bridge) | `A \| B` (console streams) |
| Merge stderr into pipeline | `A 2>&1 \| B` | `A 2>&1 \| B` (Error stream) | `A 2>&1 \| B` (Error stream) | `A 2>&1 \| B` |
| Get native exit code | `$?` right after command | `$LASTEXITCODE` | `$LASTEXITCODE` | `%ERRORLEVEL%` / `if errorlevel` |
| Common backgrounding | `A &` then `wait` | `Start-Job` | `Start-Job` and other job mechanisms | `start` with proper syntax |
| Check Boolean result | `if command; then ...` when command returns status | `if (expression) { ... }` | `if (expression) { ... }` | `if` per cmd syntax |

**Order and status caveat:** the table cannot cover every precedence, stream, exception, or nested-parser nuance. In pipelines, overall status can hide earlier step failures. In PowerShell, `$?` is command execution status; Boolean output `$false` does not mean the command failed.

## 25. Remember the Difference Between "Result Is False" and "Command Failed"

The same check "path does not exist" has two expressions:

In Bash:

```bash
if [[ -e './file-khong-ton-tai-011.txt' ]]; then
  printf 'File exists\n'
else
  printf 'File missing\n'
fi
```

`[[ ... ]]` returns a pass/fail exit status for the condition, so it works directly in `if` or `&&`/`||`.

In PowerShell:

```powershell
$result = Test-Path -LiteralPath './file-khong-ton-tai-011.txt'

if ($result) {
    Write-Output 'File exists'
}
else {
    Write-Output 'File missing'
}
```

`Test-Path` returns a Boolean value; `$false` here is **valid output data from the command**, not an execution error. Writing `Test-Path ... && Write-Output ...` in PowerShell 7+ tests whether the cmdlet succeeded, **not whether it returned `$false`**.

When porting scripts, ask: **do you care about a Boolean result or an execution status?** Two answers lead to two different conditional structures.

## 26. Conversion Rules When Invoking Another Shell

A CI script may be invoked under PowerShell even though the author wrote Bash syntax, or invoked via `sh` instead of Bash:

- `Bash`: `./script.sh` or `bash ./script.sh` per project contract.
- `POSIX sh`: `sh ./script.sh` only when the script actually uses portable syntax.
- `PowerShell`: `pwsh -File ./script.ps1` on PowerShell 7+, or `powershell.exe -File ...` for Windows PowerShell.
- `cmd.exe`: `cmd.exe /c some-command`; cmd applies its quoting/escaping rules through another parser layer.

### Do not mix syntaxes in the same file

```text
Bash:        step1 && step2
PowerShell:  step1 && step2      (PowerShell 7+ only)
cmd.exe:     step1 && step2
```

Identical surface syntax **is no proof** that subcommands, variables, quoting, or exit codes behave identically.

When invoking another shell from the current shell, use an **explicit interpreter name and controlled script file** rather than building complex dynamic command strings for `-c`, `-Command`, or `/c` containing untrusted input.

A Bash example explicitly requesting Bash in the child shell:

```bash
bash -c 'printf "Running in child Bash\n"'
```

This is safe because the script string is literal and contains no user data. In real workflows, pass data into scripts via argv or stdin instead of interpolating it into shell code.

## 27. Version Compatibility: Checklist Before Using Newer Operators

Check Bash:

```bash
printf 'Bash: %s\n' "$BASH_VERSION"
```

`$BASH_VERSION` is meaningful only in Bash; under `sh`, it may be unset.

Check PowerShell:

```powershell
$PSVersionTable.PSVersion.ToString()
```

To use PowerShell chain operators `&&`/`||`, you need **PowerShell 7 or later**, not merely Windows 10/11 or having PowerShell 7 installed somewhere else on the machine.

### Note that the terminal does not determine the shell

Windows Terminal, VS Code's terminal, or an SSH terminal is a **host/UI**. It can run `cmd`, Windows PowerShell, PowerShell 7, Bash/WSL, or another shell.

A tab labeled "Terminal" is not enough to infer syntax. Check the running shell executable and version; for scripts, check the shebang or runner config.

## 28. Command Chaining and Option Injection Are Separate Issues

Suppose a user supplies a filename:

```text
--help
```

Even when passed as a single argument to an executable, the target program may interpret `--help` as an option. That is **option injection**, distinct from shell injection where `;` or `&&` in data gets parsed as shell syntax.

Safer Bash example when the tool supports `--`:

```bash
filename='--help'
printf 'User-supplied filename: %s\n' "$filename"

# A tool supporting end-of-options can receive:
# tool -- "$filename"
```

In PowerShell, cmdlet parameters follow binding rules, `-LiteralPath` handles paths containing wildcards, and native programs still run their own option parsers.

**Never use `eval`, `Invoke-Expression`, or `cmd.exe /c` with strings concatenated from user data** to "simplify" command chaining. That turns data into code and makes multi-layer quoting/parsing unmanageable.

## 29. Lab A: Bash Testing Every Operator with Deterministic Statuses

Uses only builtins and changes no files:

```bash
printf '%s\n' '--- ; (sequential) ---'
false; printf 'B still runs\n'

printf '%s\n' '--- && (on success) ---'
true && printf 'B ran\n'
false && printf 'Not printed\n'

printf '%s\n' '--- || (on failure) ---'
false || printf 'Fallback ran\n'
true || printf 'Not printed\n'

printf '%s\n' '--- A && B || C ---'
true && false || printf 'C runs because B failed\n'
```

**Observation:** `;` ignores the preceding result; `&&` and `||` are conditional; `A && B || C` cannot replace every `if/else` case.

### Testing pipeline status

```bash
false | true
parts=("${PIPESTATUS[@]}")
printf 'false=%s true=%s\n' "${parts[0]}" "${parts[1]}"

(
  set -o pipefail
  false | true
  code=$?
  printf 'pipefail=%s\n' "$code"
)
```

Note `$?` must be captured immediately after the command under test. `pipefail` is enabled inside a subshell so the current session is unaffected.

## 30. Lab B: Code Running on Both PowerShell 5.1 and 7+

The following uses `if` and Boolean results, so it runs on both Windows PowerShell 5.1 and PowerShell 7+:

```powershell
$items = @('a', 'b')

if ($items.Count -gt 0) {
    Write-Output 'List is non-empty.'
}
else {
    Write-Output 'List is empty.'
}

Get-Date -Format 'yyyy-MM-dd'
$ok = $?

if ($ok) {
    Write-Output 'Get-Date cmdlet executed successfully.'
}
```

Creates no files; input data is built in memory. `Get-Date` succeeding provides a simple status check without using the date output to branch.

### Run the following only on PowerShell 7+

```powershell
Write-Output 'A' && Write-Output 'B'

Write-Output 'A'; Write-Output 'C'
```

In Windows PowerShell 5.1, the first line is **invalid syntax**; use `if` instead of trying to "guard" it inside an unexecuted branch, because syntax errors trigger during script parsing.

## 31. Lab C: Distinguishing Byte Pipes from Object Pipelines

In Bash:

```bash
printf '1\n2\n3\n' | grep -F 2 | wc -l
```

`printf` emits text bytes, `grep` filters lines, and `wc` counts LFs. No `System.Int32` objects travel across the pipe between programs.

In PowerShell:

```powershell
1, 2, 3 |
    Where-Object { $_ -gt 1 } |
    ForEach-Object { $_ * 10 }
```

PowerShell's pipeline passes typed object values without text splitting. The `|` symbols look alike yet carry **different data contracts**.

When PowerShell calls a native program, stdout is normally decoded into strings; you are crossing the **native → PowerShell object boundary**. Never assume arbitrary binary data survives decoding intact.

## 32. Troubleshooting Table for Common Chaining Errors

| Symptom | Cause to check | Fix |
|---|---|---|
| `&&` throws parser error in PowerShell | Running on Windows PowerShell 5.1 | Use `if` or run under PowerShell 7+ |
| `A && B \|\| C` runs both B and C | B failed after A succeeded | Use an explicit `if/else` structure |
| `A; B` still runs B after A fails | `;` does not condition B | Use `&&`/`if` or check status |
| Bash `command &` makes next step run too early | Async job hasn't finished yet | Use `wait` or proper synchronization |
| `&` in PowerShell doesn't act like Bash | `&` is the call operator | Use `& $command` to invoke; use managed jobs for backgrounding |
| PowerShell `Test-Path ... && ...` runs despite missing file | Cmdlet returned `False` yet executed successfully | `if (Test-Path ...)` |
| Bash pipeline returns 0 though first command failed | Default pipeline status follows last command | `PIPESTATUS`/`pipefail` |
| Downstream receives error logs mixed into data | `2>&1` or merged streams | Separate diagnostics from main data |
| Bash script fails under `sh` | Used non-portable `\|&`, arrays, or process substitution | Declare Bash via shebang or write POSIX shell |
| Batch inside parentheses prints stale variable | `cmd.exe` expands `%VAR%` per block | Understand delayed expansion and quote data |
| PowerShell native exit code read wrongly | Checked `$LASTEXITCODE` too late or after a cmdlet | Capture immediately after native call |
| Pipeline with `sort` uses lots of memory | Step must collect substantial data | Choose streaming or bound input |
| Command works interactively yet fails in CI | Different shell, version, cwd, `PATH`, or encoding | Record runner config and actual shell |
| User data turns `;`/`&&` into commands | Concatenated strings and re-evaluated/parsed | Keep data in argv/streams, never re-eval as code |

Diagnostic sequence: **which shell parses → which version → what the chaining operator means → which status is checked → where stdout/stderr go → whether a second parser layer exists**. When changing syntax, verify each point rather than swapping symbols until it appears to run.

## 33. Rules for Choosing Syntax in Long-Lived Scripts

1. **Declare the interpreter explicitly**: Bash, POSIX `sh`, Windows PowerShell 5.1, or PowerShell 7+.
2. **Pick expressions matching intent:** sequential (`;`), conditional (`&&`/`||` or `if`), data transfer (`|`), backgrounding (jobs/`&` per shell).
3. **Never use `A && B || C` as a complete `if/else`** if B can fail.
4. **Prefer `if`/`try-catch` for complex branches**, error messages, and resource cleanup.
5. **Capture status promptly**: Bash `$?`/`PIPESTATUS`, PowerShell `$?`/`$LASTEXITCODE`, `cmd` `ERRORLEVEL` in context.
6. **Define how "success" is judged.** For cmdlets returning Booleans, `$false` can be valid output, not an error status.
7. **Never merge stderr into data needing parsing** unless the downstream protocol accepts it.
8. **Never assume pipelines run strictly sequentially or in parallel as desired.** Understand jobs, buffering, scope, and exit codes.
9. **Never mix shell syntaxes in one file** without explicitly invoking a child interpreter.
10. **Never interpolate untrusted data into command strings** passed to `eval`, `Invoke-Expression`, or `cmd /c`.
11. **Test on the actual runtime environment**: a terminal host is not the shell; the OS does not dictate the PowerShell version.
12. **Write tests covering failures of both A and B**, commands emitting no stdout, paths with spaces, and native tools returning non-zero statuses.

## 34. Self-Check Questions and Guiding Answers

1. How does Bash `;` differ from `&&` regarding running the next command?
2. Why does `false && printf ...` print nothing, while `false; printf ...` can still print?
3. Is `A && B || C` equivalent to `if A; then B; else C; fi` in every case?
4. In Bash, what does `|` pass? Does it force B to run only if A succeeds?
5. Is `|&` portable POSIX `sh` syntax?
6. Why can `false | true` have status 0 in default Bash?
7. How do `PIPESTATUS` and `pipefail` differ in the information they provide?
8. Why must `$?` be captured right after a pipeline or native command?
9. How does Bash `command &` differ from `cmd.exe` `A & B`?
10. What does `&` do in PowerShell's `& $commandName`?
11. In Windows PowerShell 5.1, can you write `A && B` directly?
12. Which major PowerShell version introduced pipeline chain operators `&&` and `||`?
13. Is `-and` a complete synonym for `&&` in PowerShell?
14. Why can `Test-Path './missing' && Write-Output ...` run `Write-Output` in PowerShell 7+ even though `Test-Path` returns False?
15. How do PowerShell's `$LASTEXITCODE` and `$?` differ?
16. What should you watch for when using `try/catch` with cmdlets that raise non-terminating errors?
17. In `cmd.exe`, does `&` mean background execution like Bash?
18. Why can `%N%` inside a batch parenthesized block reflect an old value?
19. Why pay attention to object-vs-byte boundaries when translating a Bash pipeline to PowerShell?
20. When scripts run in CI, what must be verified to choose the right chaining syntax?

**Suggested answers:** (1) `;` is sequential, `&&` is conditional; (2) `false` returns status 1; (3) no, B failing can trigger C; (4) stdout to stdin, independent of status; (5) no, use `2>&1 |`; (6) pipeline defaults to last command's status; (7) array of each command vs. rightmost non-zero aggregate status; (8) subsequent commands overwrite status; (9) Bash runs async, cmd separates sequentially; (10) call operator; (11) no; (12) PowerShell 7; (13) no, `-and` is an expression logical operator; (14) command succeeded execution while emitting Boolean False data; (15) most recent PowerShell command status vs. native exit code; (16) normally add `-ErrorAction Stop` when catching is needed; (17) no; (18) `%VAR%` expands at block parse time; (19) PowerShell pipelines normally pass objects and convert at native boundaries; (20) verify shell, version, syntax, status, environment, encoding, and how the runner invokes the interpreter.

**Takeaway:** `;`, `&&`, `||`, `|`, and `&` do not carry universal semantics independent of the shell. Identify the **shell and version**, the **chaining intent** (sequential, conditional, pipeline, or background), and the **success/failure mechanism**. Bash, `cmd.exe`, and PowerShell share look-alike symbols yet differ in parsers, status, data, and scope. For safe, testable scripts, favor explicit structures and verify results at the right layer.
