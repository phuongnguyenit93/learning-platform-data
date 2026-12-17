# Conditional and Sequential Command Chaining

## 1. Objectives and Opening Problem

An automation script typically needs several steps: create a directory, check a file, run a program, write results, and report status. Picking the wrong command-chaining operator can let a script continue **even when a previous step failed**, or ignore a failure in the first element of a pipeline.

For example, in POSIX sh/Bash:

```sh
mkdir -p ./reports; printf 'Reached the next step\n'
mkdir -p ./reports && printf 'Printed only if mkdir succeeded\n'
```

The `;` symbol denotes **sequential chaining**, whereas `&&` denotes **conditional chaining on success**. They cannot be swapped arbitrarily.

This lesson belongs to the **Pipelines and Command Chaining** chapter, `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. It connects with shells, quoting, paths, environment variables, I/O streams, pipelines, exit codes, processes, and safe, testable automation; most examples target POSIX sh/Bash, followed by comparisons with PowerShell and CMD.

After this lesson, you can distinguish `;`, `&&`, `||`, `|`, and `&`; understand exit codes, short-circuiting, associativity, `pipefail`, and `set -e`; and write explicit error-handling flows instead of chaining fragile one-liners.

## 2. The Operators and High-Level View

| POSIX sh/Bash syntax | Role | Does B run when A fails? |
|---|---|---|
| `A; B` | Execute A then consider executing B | **Yes**, if the shell keeps running |
| A followed by **newline** B | Two sequential commands in a script | **Yes**, in normal shell mode |
| `A && B` | Run B only if A succeeds | **No** |
| `A || B` | Run B only if A fails | **Yes**; skipped if A succeeds |
| `A \| B` | Connect A's stdout to B's stdin | Not a conditional chaining operator |
| `A &` | Start A asynchronously; shell does not wait for A to finish | Not a result-checking operator |

**Key point:** `&&` and `||` inspect the **exit status** of the command or pipeline on the left, not whether stdout is empty. By POSIX convention, code **0** means success; **non-zero** codes generally indicate failure or a program-specific condition.

```mermaid
flowchart TD
    Start["Execute A"] --> Test{"Exit code of A?"}
    Test -->|"0"| AndYes["A && B: run B"]
    Test -->|"non-zero"| AndNo["A && B: skip B"]
    Test -->|"0"| OrNo["A || B: skip B"]
    Test -->|"non-zero"| OrYes["A || B: run B"]
    Seq["A ; B"] --> Next["Evaluate/run B after A, regardless of exit status"]
```

This describes a standard command list. Pressing Ctrl+C, shell exit, syntax errors, or auto-exit options can still stop B from running even with `;`.

## 3. Sequential Chaining: `;` and Newlines

In a shell without `errexit`, both snippets continue after `false`:

```sh
false
printf 'Still runs after false\n'

false; printf 'Still runs after semicolon\n'
```

`false` is a builtin/utility returning a non-zero status. Both `printf` commands still execute. `;` only separates commands in the same list—it **does not** mean "only if succeeded".

Sequential chaining fits independent steps:

```sh
pwd
date
```

However, when the second command depends on the first, it can be dangerous:

```sh
# DO NOT run on directories holding real data
cd './workspace'; rm -f './temporary-output.txt'
```

If `cd` fails, `rm` can delete a file in the **original directory**. Fix this by requiring `cd` to succeed first:

```sh
cd './workspace' && printf 'Entered workspace properly\n'
```

Or check explicitly in a **script**:

```sh
if ! cd './workspace'; then
    printf 'Could not enter workspace\n' >&2
    exit 1
fi
# Place directory-dependent operations only after this check.
```

`exit 1` terminates the running script/shell; do not paste it casually into an interactive session you want to keep open.

## 4. Chaining on Success: `&&`

`A && B` executes B **only if A returns 0** (*short-circuit*):

```sh
true && printf 'This prints\n'
false && printf 'This does not print\n'
```

Practice with paths containing spaces:

```sh
project='./demo project'
mkdir -p "$project" && cd "$project" && pwd
```

If `mkdir` fails, neither `cd` nor `pwd` runs in that list. If directory creation succeeds yet `cd` fails, `pwd` is skipped. Quoting `"$project"` keeps the path as one argument.

`&&` **does not check** how many bytes were printed or scan stderr for `"ERROR"`. It relies strictly on the **exit code**. An app might print a warning and return 0, or print nothing and return non-zero.

## 5. Chaining on Failure: `||`

`A || B` runs B **only if A returns a non-zero status**:

```sh
true || printf 'Not printed\n'
false || printf 'Fallback branch called\n'
```

Used to warn when a file is missing:

```sh
test -f './config.env' || printf 'Missing config.env\n' >&2
```

Yet this is only a **warning**. If `printf` succeeds, the status of the whole list can return to 0 even though the config is still missing. If a missing file is fatal, use:

```sh
if [ ! -f './config.env' ]; then
    printf 'config.env not found\n' >&2
    exit 1
fi
```

With `grep -q`, status 0 means pattern found, 1 means not found, and codes greater than 1 normally mean other errors. Therefore:

```sh
grep -q 'READY' './status.txt' || printf 'READY not found or unreadable file\n' >&2
```

cannot distinguish "no match" from "access error". When different handling is needed, inspect the **specific exit code** instead of using a single `||` branch.

## 6. Combining `&&` and `||`: Precedence Is Not Mathematical AND/OR

In POSIX sh/Bash, `&&` and `||` in an AND-OR list have **equal precedence** and associate **left to right**. This differs from the intuition "AND binds tighter than OR" found in many other languages.

```sh
# Logical grouping: (A && B) || C
A && B || C

# Logical grouping: (A || B) && C
A || B && C
```

`A`, `B`, and `C` are **illustrative placeholders**, not commands to run. Test with built-in utilities:

```sh
# true skips the first || branch, yet && is still evaluated.
true || printf 'Fallback branch\n' && printf 'Final step\n'

# false skips the first && branch, then || invokes the fallback.
false && printf 'Not printed\n' || printf 'Fallback branch ran\n'
```

Result:

```text
Final step
Fallback branch ran
```

### 6.1. Why isn't `A && B || C` a full `if/else`?

Consider:

```sh
true && false || printf 'C still runs\n'
```

A succeeds, B **fails**, and C still runs. Yet in this structure:

```sh
if true; then
    false
else
    printf 'C does not run in this example\n'
fi
```

the `else` branch does not run when condition A succeeds, even if a command inside `then` fails. **The two constructs are not equivalent.**

| A | B (if executed) | Does `A && B || C` run C? |
|---|---|---|
| Succeeds | Succeeds | No |
| Succeeds | Fails | **Yes** |
| Fails | Does not run | **Yes** |

When the real intent is "if condition holds do B, otherwise do C", use `if/then/else`:

```sh
if [ -r './input.txt' ]; then
    printf 'Readable at check time\n'
else
    printf 'Cannot read file\n' >&2
fi
```

Checking permissions at one moment does not guarantee a later read will succeed. Always handle errors on the actual operation.

## 7. Grouping Commands: Clarifying Scope and Exit Codes

In POSIX sh/Bash, parentheses and braces have **different effects**:

| Syntax | Execution context | Consequence |
|---|---|---|
| `( list )` | Inside a **subshell** | `cd`, shell variables, and `IFS` changes do not affect the parent shell |
| `{ list; }` | Inside the **current shell** | Assignments and `cd` persist afterward |

Subshell grouping example:

```sh
(
    cd './demo project' || exit 1
    printf 'Inside: %s\n' "$PWD"
)
printf 'Outside: %s\n' "$PWD"
```

`cd` inside the subshell does not change the parent shell's working directory. Conversely, a brace group can share a redirection:

```sh
if [ -d './logs' ]; then
    {
        printf 'Start check\n'
        printf 'End check\n'
    } > scan.log
fi
```

`{` and `}` must appear in proper syntactic positions (with whitespace/command terminators); `;` or a newline is required before `}`. Redirection `> scan.log` applies to the **entire group** and can truncate the file before group commands execute.

### A group's exit status does not automatically aggregate all failures

```sh
{ false; true; } && printf 'Group reported success\n'
```

The message still prints: the group takes the status of the **last command executed**, namely `true` (0). There is no default rule failing a group whenever any inner command fails. For dependent steps, chain with `&&` or check statuses individually.

To group conditional operators:

```sh
# Run the B/C group only if A succeeds
A && (B || C)

# Run C if either A or B fails
(A && B) || C
```

Here letters are **syntax placeholders**; replace with real commands. For non-trivial logic, `if` is clearer and less error-prone than nested parentheses and operators.

## 8. Exit Codes, `$?`, and Status Negation

The exit status of the most recent command or pipeline is held in `$?` in POSIX sh/Bash:

```sh
grep -q 'READY' './status.txt'
status=$?
printf 'grep code: %s\n' "$status"
```

**Save the code right after the command you want to inspect.** Subsequent operations like `printf`, `test`, or another command can overwrite `$?`.

Handling `grep`'s three status groups separately:

```sh
grep -q 'READY' './status.txt'
status=$?
case "$status" in
    0) printf 'Ready\n' ;;
    1) printf 'No READY line\n' ;;
    *) printf 'grep error, code %s\n' "$status" >&2; exit "$status" ;;
esac
```

Each utility defines what its exit codes mean. `grep` uses 1 for "no match"; `diff` typically uses 1 for "differences found"; some Windows tools use bitmasks. Never apply a blanket rule "non-zero is always fatal" across every program.

Negating status with `!`:

```sh
if ! grep -q 'ERROR' './app.log'; then
    printf 'ERROR not found or grep encountered an error\n'
fi
```

`!` inverts the pipeline's success/failure status, **without distinguishing error kinds**. It does not undo side effects performed by the command.

## 9. Pipelines and Conditionals: Know Which Status Is Tested

A pipeline uses `|` to feed A's stdout into B's stdin:

```sh
printf 'one\ntwo\n' | wc -l
```

Both elements can run **concurrently**. `|` does not mean "run B only if A succeeds", completely unlike `||`.

By default in POSIX sh and Bash, a pipeline's status is the status of the **last command** (absent negation `!`). Try:

```sh
false | true
printf 'Default pipeline code: %s\n' "$?"

false | true && printf 'Pipeline treated as successful\n'
```

The pipeline code is normally 0 because the final `true` succeeds. Hence the right side of `&&` still runs even though `false` returned 1. When the first command produces critical data, this can hide failures.

### 9.1. Bash `pipefail`

Bash has the `pipefail` option: the pipeline status becomes the status of the **rightmost failing command**, or 0 if no element failed.

```bash
(
    set -o pipefail
    false | true
    printf 'Code with pipefail: %s\n' "$?"
)
```

The output is 1. The subshell prevents changing the outer session's options. **Never assume `pipefail` exists on every `/bin/sh`**: it is not universally required by POSIX sh.

In Bash, the `PIPESTATUS` array records the status of **each element** right after pipeline completion:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )
printf 'Per-element codes: %s\n' "${codes[*]}"
```

Typical output is `1 0`. Save `PIPESTATUS` **immediately**; another command can overwrite the array. This is a Bash-specific feature.

**Important exception:** A program that reads very little data and exits early, such as `grep -q`, can close the pipe read end before the producer finishes writing. The writer can receive `SIGPIPE`; with `pipefail`, the pipeline may be treated as failed even though `grep -q` found the pattern. Understand each tool's behavior rather than assuming every pipeline error equals bad data.

### 9.2. Precedence of pipelines relative to conditional lists

```sh
# Logically: (command1 | command2) && command3
command1 | command2 && command3
```

`command1` etc. are syntax placeholders. Pipelines bind tighter than AND-OR lists before deciding whether to run `command3`; the pipeline's status follows shell rules and does not necessarily reflect all stages.

## 10. `set -e` Is No Substitute for Explicit Error Handling

`set -e` (or `errexit`) can make the shell exit when **certain** commands fail. Yet the mechanism has **exceptions**: commands inside `if`/`while` conditions, several positions in `&&`/`||` lists, non-final pipeline elements, and commands negated with `!`.

```bash
#!/usr/bin/env bash
set -euo pipefail

if grep -q 'READY' './status.txt'; then
    printf 'Ready\n'
else
    printf 'Not ready or file unreadable\n' >&2
fi
```

`grep` inside `if` can return non-zero without making the script abort immediately via `errexit`, allowing the `else` branch to run. You still need to distinguish "no match" from "read error" if business logic differs.

Do not paste `set -euo pipefail` verbatim into POSIX `#!/bin/sh`: `pipefail` may be unsupported, and `set -u` requires guarding unset variables. `errexit` also has subtle behavior across functions, subshells, and command substitutions. For critical operations, use `if`, `case`, and explicit exit-code checks.

## 11. Designing Error-Checked Command Workflows

### 11.1. Dependent steps: stop on the first error

A short chain can use `&&`:

```sh
# Example when Git is installed and inside a valid repository
git diff --check && git status --short
```

`git status` runs only if `git diff --check` returns 0. With multiple steps, explicit code is easier to diagnose than a long one-liner:

```sh
#!/bin/sh

if ! command -v git >/dev/null 2>&1; then
    printf 'Git missing from PATH\n' >&2
    exit 1
fi

if ! git diff --check; then
    printf 'Whitespace/diff check failed\n' >&2
    exit 1
fi

if ! git status --short; then
    printf 'Could not read repository status\n' >&2
    exit 1
fi

printf 'Checks completed\n'
```

`command -v` checks whether the tool is discoverable by the shell; `>/dev/null 2>&1` suppresses stdout/stderr. These Git commands make sense only inside an actual repository. `if ! ...` works when only a binary pass/fail is needed; when you need the **exact exit code**, do not let `!` hide the original status.

### 11.2. When you need to know which exact step failed

```sh
command_a
code_a=$?
if [ "$code_a" -ne 0 ]; then
    printf 'Step A failed with code %s\n' "$code_a" >&2
    exit "$code_a"
fi

command_b
code_b=$?
if [ "$code_b" -ne 0 ]; then
    printf 'Step B failed with code %s\n' "$code_b" >&2
    exit "$code_b"
fi
```

`command_a` and `command_b` are **placeholders** to replace with real programs. Note that shell exit codes are commonly represented in the 0–255 range on POSIX systems, yet each value's meaning depends on the program; never infer an error category from a number alone.

### 11.3. Continuing after an expected non-zero step

Continuing must be a **deliberate decision**, not an accidental consequence of `;`. For example, cleaning up a temp file **if present** and continuing:

```sh
if [ -f './temp.txt' ]; then
    rm -- './temp.txt' || {
        printf 'Failed to remove temp.txt\n' >&2
        exit 1
    }
fi
printf 'Continuing after temp file handling\n'
```

This pattern uses `rm --` on systems supporting end-of-options markers; for strict POSIX across all implementations, prefix `./temp.txt` and verify tool support. Crucially, a removal error is **not swallowed** by a subsequent success message.

### 11.4. `|| true` can mask real errors

```sh
some_tool || true
printf 'Continuing\n'
```

This intentionally converts failure into success for the AND-OR list, yet ignores **every kind of error**, including real faults the script should report. If only "no result" is acceptable, catch **that exact code**:

```sh
grep -q 'READY' './status.txt'
rc=$?
case "$rc" in
    0) printf 'READY present\n' ;;
    1) printf 'No READY (acceptable)\n' ;;
    *) printf 'grep error: %s\n' "$rc" >&2; exit "$rc" ;;
esac
```

## 12. Chaining Is Neither a Transaction Nor Background Execution

### 12.1. `&&` does not keep data intact if A fails

Test only on a newly created file in a demo folder:

```sh
printf 'ORIGINAL\n' > demo.txt

# DO NOT use on important data:
cat demo.txt > demo.txt && printf 'Finished\n'
```

The shell normally **opens and truncates the destination at `> demo.txt` before `cat` actually reads anything**. `cat` can return 0 after successfully reading an empty file, causing "Finished" to print. `&&` checks program exit status, not data integrity.

To transform an existing file, write to a **temporary file at a different path**, verify output, and replace only after success. Example using Bash + GNU utilities:

```bash
#!/usr/bin/env bash
set -euo pipefail

source='./input.txt'
dir=$(dirname -- "$source")
temp=$(mktemp "$dir/.edit.XXXXXXXX")
trap 'rm -f -- "$temp"' EXIT

if sed 's/old/new/g' "$source" > "$temp" && test -s "$temp"; then
    mv -f -- "$temp" "$source"
    trap - EXIT
else
    printf 'Transform failed or empty result\n' >&2
    exit 1
fi
```

This example requires **non-empty output**; if an empty file is valid, replace `test -s` with another check. `mktemp` creates a unique temp file; `trap` cleans up on script exit. Renaming within the same filesystem can atomically replace the filename, yet does not automatically preserve ownership, ACLs, symlinks, hard links, or guarantee data is synced to disk. Use backups/locks when required.

### 12.2. `&` in sh/Bash creates an asynchronous job

```sh
sleep 1 &
pid=$!
printf 'Background job has PID %s\n' "$pid"

if wait "$pid"; then
    printf 'Background job completed successfully\n'
else
    printf 'Background job failed\n' >&2
fi
```

`&` is not `&&`; without `wait`, the shell does not wait for the background command to finish before moving to the next command. `$!` is the PID of the relevant background job, and `wait` returns the awaited job's completion status. With multiple background jobs, track each job's PID, result, and error handling individually.

**Do not confuse with CMD:** `&` in CMD chains commands **sequentially**, not in the background as in POSIX sh. In PowerShell, `&` is the **call operator** for executing command expressions/paths, also not "run in background".

## 13. PowerShell: Semicolons, Pipelines, and Conditionals

PowerShell distinguishes **cmdlets** (receiving/returning objects) from **native executables** (reading arguments and exit codes by their own rules). Chaining syntax also depends on **version**.

### 13.1. Semicolons `;` and pipelines `|`

In both Windows PowerShell 5.1 and PowerShell 7:

```powershell
Write-Output 'Step one'; Write-Output 'Step two'

Get-ChildItem -LiteralPath '.' -File |
    Where-Object { $_.Extension -eq '.log' } |
    Select-Object -ExpandProperty Name
```

`;` separates statements to run in order; `|` passes **PowerShell objects** from one cmdlet to another. PowerShell pipelines are not necessarily stdout → stdin byte streams like native Unix pipes; PowerShell has its own stream, conversion, and parameter-binding engine.

### 13.2. `&&` and `||` exist only in PowerShell 7+

**PowerShell 7 and later** support *pipeline chain operators* `&&` and `||`:

```powershell
# Example on Windows with where.exe and notepad.exe
where.exe notepad.exe && 'Program found'

# Native program example intentionally returning code 1
cmd.exe /d /c 'exit /b 1' || 'Fallback ran because exit code was non-zero'
```

These operators rely on the success/failure state of the **preceding PowerShell pipeline**, reflected by `$?`. For native programs, the exit code normally determines success (0) or failure (non-zero); for cmdlets, PowerShell's error-reporting mechanism governs status. They **do not inspect whether a returned object is `$true`**.

An important trap:

```powershell
# Test-Path succeeds and RETURNS the value $false when the file does not exist.
Test-Path -LiteralPath '.\missing-example.txt' && 'May still print this line'
```

When `Test-Path` simply returns `$false` **without throwing an error**, the pipeline status is still success and `&&` runs. To test Boolean results, use `if (Test-Path ...)`:

```powershell
if (Test-Path -LiteralPath '.\config.json' -PathType Leaf) {
    'config.json exists'
} else {
    'Missing config.json'
}
```

Never use `&&`/`||` in **Windows PowerShell 5.1**: its parser does not support these pipeline chain operators.

### 13.3. `$?`, `$LASTEXITCODE`, and cmdlet errors

`$?` is the Boolean success status of the last PowerShell operation and can be overwritten by the next command; `$LASTEXITCODE` holds the **numeric exit code of the last native program** (with certain PowerShell script exceptions). Capture native codes immediately after the call:

```powershell
git.exe --version
$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Git failed to run: $code"
}
```

This snippet requires Git to be installed. Cmdlets can raise **non-terminating** errors, so for critical work, pass `-ErrorAction Stop` on supporting cmdlets and wrap with `try/catch`:

```powershell
try {
    Get-Content -LiteralPath '.\config.txt' -ErrorAction Stop |
        Set-Content -LiteralPath '.\config-copy.txt' -ErrorAction Stop
    'Read and write succeeded'
}
catch {
    Write-Error "Could not process config.txt: $($_.Exception.Message)"
}
```

This uses a **separate destination file** so it does not read and overwrite the same file. If `Set-Content` already created a file before an error occurred, `catch` does not automatically undo side effects. For critical updates, write to a temp file and replace after verifying success.

### 13.4. Windows PowerShell 5.1: use `if` instead of pipeline chains

In 5.1, instead of `A && B`, write:

```powershell
& where.exe notepad.exe
$code = $LASTEXITCODE
if ($code -eq 0) {
    'Found notepad.exe'
} else {
    'Not found or where.exe failed'
}
```

This runs in PowerShell 7 as well. Read `$?` right after a cmdlet when you only need pass/fail, or use `try/catch` and `-ErrorAction Stop` for explicit error handling.

## 14. Windows CMD: `&`, `&&`, `||`, and `ERRORLEVEL`

Command Prompt (**CMD**) also has sequential and conditional chaining operators, yet **does not use `;` as a command separator** like POSIX sh/Bash or PowerShell:

| CMD | Meaning |
|---|---|
| `A & B` | Run A then run B **regardless** of A's result |
| `A && B` | Run B if A **succeeded** per CMD status |
| `A || B` | Run B if A **failed** per CMD status |
| `A \| B` | Pipe data/processes, **not** conditional |
| `A ; B` | Not standard sequential chaining syntax in CMD |

Try inside **CMD**, not by typing these verbatim as Bash syntax:

```bat
ver & echo CMD continued
where.exe notepad.exe >nul 2>&1 && echo Found Notepad
where.exe some_program_that_does_not_exist_987654 >nul 2>&1 || echo Not found
```

`ver` normally succeeds and prints the Windows version. `where.exe` is a native Windows tool that finds programs; `>nul 2>&1` hides stdout/stderr in the example. If found and `where.exe` returns 0, `&&` runs; if missing and non-zero, `||` runs.

### 14.1. Control flow in batch files

When a `.bat` or `.cmd` file invokes another batch file and needs control to return afterward, use `call`:

```bat
@echo off
call build.cmd
if errorlevel 1 (
    echo Build failed 1>&2
    exit /b 1
)

call test.cmd
if errorlevel 1 (
    echo Test failed 1>&2
    exit /b 1
)

echo Steps completed
```

Here `build.cmd` and `test.cmd` are placeholder names—replace with real batch scripts. `call` ensures control returns after the child batch finishes. `exit /b 1` exits the current batch script with code 1 without closing the calling interactive CMD session.

**Important:** in CMD, `if errorlevel N` means status level **greater than or equal to N**, not "equal to N". For tools using negative codes, bitmasks, or non-zero success conventions, do not rely on `if errorlevel 1` as the sole pass/fail check; consult the tool's specification.

### 14.2. Variable expansion and parentheses in CMD

`%ERRORLEVEL%` is CMD's variable expansion form, with a subtle pitfall: inside a parenthesized block, `%VAR%` expressions can be **expanded when CMD parses the entire block**, before inner commands update the value.

```bat
@echo off
set "COUNT=0"
(
    set "COUNT=1"
    echo Value may still be: %COUNT%
)
```

Never copy Bash's `$?` usage directly to `%ERRORLEVEL%` inside a CMD block expecting the latest value. When accessing updated values inside a block, consider `EnableDelayedExpansion` and `!VAR!`, while understanding how `!` affects literal data. For simple error flows, placing `if errorlevel` right after `call` as above is usually clearer.

**Quoting note:** `&`, `|`, `(`, `)`, `>`, and `^` are special in CMD. Avoid concatenating user input into strings passed to `cmd.exe /c`. When invoking an `.exe` from PowerShell, invoke it directly with separate arguments rather than adding another CMD parser layer.

## 15. Same Symbols, Different Shell Languages

| Purpose | POSIX sh / Bash | PowerShell 7+ | Windows PowerShell 5.1 | CMD |
|---|---|---|---|---|
| Sequential | `;` or newline | `;` or newline | `;` or newline | `&` or next line |
| Run next if previous succeeded | `&&` | `&&` | `if ($?) { ... }` or explicit native check | `&&` |
| Run next if previous failed | `\|\|` | `\|\|` | `if (-not $?) { ... }` or `try/catch` | `\|\|` |
| Pipe output to next command | `\|` for stdout → stdin | `\|` usually object pipeline; native has stream rules | Similar PowerShell object pipeline | `\|` for CMD pipeline |
| Most recent status | `$?` (number) | `$?` (Boolean); native: `$LASTEXITCODE` | Similar, with version differences | `ERRORLEVEL` / `%ERRORLEVEL%` |
| `&` symbol | Background execution in lists | Call operator `&` for commands/expressions | Call operator `&` | Sequential command chaining |
| Multi-branch logic | `if ...; then ...; else ...; fi` | `if (...) { ... } else { ... }` | Same as PowerShell | `if errorlevel`, `if ... (...) else (...)` |

Most confusing trap: `&&` looks identical in Bash, PowerShell 7, and CMD, yet **the definition of command success**, pipeline status aggregation, and error handling differ. **PowerShell 5.1 rejects `&&`/`||` syntax**, and `&` across the three shell families has **three completely different meanings**.

## 16. Common Pitfalls and How to Fix Them

| Symptom | Cause | Better approach |
|---|---|---|
| Script runs step B despite A failing | Used `;` between dependent steps | Use `A && B` or `if` with error handling |
| Branch C runs even though A succeeded | Used `A && B \|\| C` and B failed | Use `if A; then B; else C; fi` |
| First pipeline command fails yet `&&` still runs | Default pipeline returns last command's status | Bash `pipefail` when appropriate or check steps individually |
| `\|\|` branch misclassifies "not found" as system error | Relied solely on 0/non-zero | Read the program's specific exit codes |
| `set -e` does not exit when command in `if` fails | `errexit` exception | Handle conditional branches explicitly |
| Script reports success despite lost data | `>` can truncate target before command reads | Write temp file, verify, then replace |
| `A && B` throws syntax error in PowerShell 5.1 | Syntax added in PowerShell 7 | Use `if`, `$?`, or native exit codes |
| `Test-Path` returns `$false` yet PowerShell `&&` runs | Cmdlet succeeded; Boolean false is not an error status | `if (Test-Path ...)` |
| Writing `A; B` in CMD fails to behave like Bash | CMD uses `&` for sequential chaining | Use CMD syntax or switch to PowerShell |
| Wrong exit code read inside CMD `(...)` block | `%ERRORLEVEL%` expanded when block is parsed | Place `if errorlevel` appropriately or use controlled delayed expansion |
| Calling `build.cmd` from batch never returns | Invoked child batch without `call` | Use `call build.cmd` when control must return |

### Checklist before automating

For any data-processing chain, determine:

1. Which commands **must succeed** before the next step may run?
2. Which non-zero codes are **real errors**, and which merely mean "no matches" or "differences found"?
3. Is there a pipeline? If so, **which stage's status** determines overall success?
4. Does any command **overwrite or truncate a target file** before finishing? Need a temp file or backup?
5. Is the runtime POSIX sh, Bash, PowerShell 5.1, PowerShell 7, or CMD?
6. Are paths, quotes, environment variables, and special characters handled properly for the **actual shell**?

## 17. Guided Practice and Answers

### Exercise A — Predict which commands execute

Run in POSIX sh or Bash:

```sh
false; printf 'A\n'
false && printf 'B\n'
false || printf 'C\n'
true || printf 'D\n' && printf 'E\n'
```

**Question:** Which letters print and why?

**Answer:** Prints `A`, `C`, `E`. A runs because `;` does not check prior status; B is skipped due to `false`; C runs via `||`; D is skipped due to `true`, while E runs because `&&` and `||` associate left to right.

### Exercise B — When does `if` differ from `&&`/`||`?

```sh
true && false || printf 'Fallback\n'

if true; then
    false
else
    printf 'Fallback\n'
fi
```

**Answer:** The first line **prints Fallback** because B (`false`) fails so the `||` branch runs. The `if` block **does not print Fallback**: the condition was true, so `else` is never entered. To handle errors occurring **inside the `then` branch**, write a check inside that branch itself.

### Exercise C — Does the pipeline succeed or fail?

```sh
false | true
printf 'Default code: %s\n' "$?"
```

**Answer:** On default POSIX sh/Bash, the code is `0` because the last element `true` succeeded. In Bash, if `set -o pipefail` is enabled beforehand, the code becomes `1`. `pipefail` is not a universal POSIX option.

### Exercise D — Checking conditions against real data

Create files only in a demo directory:

```sh
mkdir -p './demo-chain'
printf 'READY\n' > './demo-chain/status.txt'

if grep -q 'READY' './demo-chain/status.txt'; then
    printf 'READY present\n'
else
    printf 'No READY or read error\n' >&2
fi
```

**Answer:** With the newly created file, `READY present` prints. Change the pattern to `PENDING` to hit `else`. Pointing to a missing file also enters `else`; thus when the two cases must be distinguished, save `$?` and use `case` as in Section 8.

### Exercise E — PowerShell 7: Boolean output is not exit status

Run **only in PowerShell 7 or later**:

```powershell
Test-Path -LiteralPath '.\missing-chain-demo.txt' &&
    'May still print this line'
```

**Answer:** When `Test-Path` returns `$false` without the cmdlet erroring, `&&` can still run the right side. To check whether the file actually exists:

```powershell
if (Test-Path -LiteralPath '.\missing-chain-demo.txt') {
    'File exists'
} else {
    'File does not exist'
}
```

**Windows PowerShell 5.1:** use the `if` block above; do not try `&&` because this version does not support it.

### Exercise F — CMD and the difference of `&`

In **Command Prompt**:

```bat
ver & echo Second command executed
where.exe notepad.exe >nul 2>&1 && echo Found
where.exe no_such_application_98765 >nul 2>&1 || echo Not found
```

**Answer:** `&` chains sequentially in CMD; `&&` and `||` depend on the previous command's status. Pasting these CMD commands verbatim into Bash or PowerShell without adjusting syntax will behave differently due to `&`, `>nul`, and program invocation rules.

### Exercise G — Why doesn't `&&` protect against overwriting a file?

Examine **without running on a real file**:

```sh
sort records.txt > records.txt && printf 'Sorted\n'
```

**Answer:** The shell can truncate `records.txt` before `sort` reads the source. If `sort` reads an empty file and returns 0, the message still prints. Use `sort -o records.txt records.txt` **only when** the tool explicitly supports using the same path for input and output (such as GNU sort), or write to a **separate temp file**, verify, and then replace.

## 18. Key Takeaways and Reference Links

Sequential and conditional chaining differ by only a couple of characters yet produce completely different execution flows:

- `;` or newline: **proceed in order**, without checking success.
- `&&`: **run next step if previous succeeded**.
- `||`: **run next step if previous failed**.
- `|`: **transfer data**, not a conditional operator; pipeline status follows its own rules.
- `A && B || C`: **not** a complete `if/else` if B can fail.
- Bash `pipefail` and `set -e` help, yet do not replace understanding exit codes, checking errors, and preventing side effects.
- PowerShell 7 has `&&`/`||`, Windows PowerShell 5.1 does not; CMD uses `&` for sequential chaining, while POSIX sh uses `&` for backgrounding.

**Practical rule:** When a command sequence affects data, deployments, or system permissions, prefer explicit `if` statements, check exit codes, and clearly log the failing step. Never assume success merely because commands kept running, stdout had output, or an output file was created.

### Technical references

- [GNU Bash Manual — Lists of Commands](https://www.gnu.org/software/bash/manual/html_node/Lists.html).
- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [GNU Bash Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html).
- [POSIX Shell Command Language — Lists, Pipelines, Exit Status](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [Microsoft Learn — about_Pipeline_Chain_Operators](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipeline_chain_operators).
- [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables).
- [Microsoft Learn — CMD command-line reference](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).
- [Microsoft Learn — IF command reference](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if).
