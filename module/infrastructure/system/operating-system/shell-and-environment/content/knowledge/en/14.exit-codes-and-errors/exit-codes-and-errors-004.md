# Exit Status of the Last Command, Pipelines, and Command Groups

## 1. Objectives and Opening Problem

A program can report an error, return partial data, or fail midway, yet the **final status recorded by the shell** may not reflect every command that ran. Three POSIX sh/Bash examples:

```sh
false
printf 'Single command: %s\n' "$?"

false | true
printf 'Pipeline: %s\n' "$?"

( false; true )
printf 'Command group: %s\n' "$?"
```

In common shells under default settings, the results are **1, 0, 0** respectively: `false` returns 1; the pipeline usually takes the code of its **last element** `true`; the parenthesized group returns the status of the **last command in the group**, which is also `true`.

This is the focus of **Exit Status of the Last Command, Pipelines, and Command Groups** in the **Exit Codes and Errors** chapter of module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. The concepts connect to mastering shells, paths, quoting, environment variables, I/O streams, pipelines, processes, PATH, and safe, testable Bash/PowerShell automation.

After this lesson, you will know how to:

1. Distinguish **stdout/stderr data** from **exit status**.
2. Read `$?` immediately after a command without accidentally checking a different command's result.
3. Understand overall pipeline codes in POSIX sh and Bash, the `pipefail` option, and the `PIPESTATUS` array.
4. Explain the status of `{ ...; }` and `( ... )` groups, functions, command substitutions, and background jobs.
5. Write conditional error branches that separate real errors from "no results found."
6. Choose the right status variables in PowerShell (`$?`, `$LASTEXITCODE`) and CMD (`ERRORLEVEL`).

## 2. Exit Status Differs from Output Content

An external command typically has three observable outputs: **stdout** (descriptor 1), **stderr** (descriptor 2), and an **exit code**. POSIX defines status **0** as success, and **non-zero** as failure or a utility-defined condition. Printing the word "ERROR" or writing data to stdout **does not automatically determine** the exit status.

```sh
true                    # prints no data, usually returns 0
false                   # prints no data, usually returns 1
printf 'Done\n'         # prints data, usually returns 0
```

Each program defines the meaning of its own codes. For example:

| Tool | Common Codes | Meaning |
|---|---|---|
| `grep` | 0 / 1 / greater than 1 | Match found / no match / error |
| `diff` | 0 / 1 / greater than 1 | No differences / differences found / error |
| `true` | 0 | Success |
| `false` | 1 | Failure by convention |
| `robocopy.exe` (Windows) | Bitmask | 0 through 7 are generally not fatal errors; 8 and above generally indicate errors |

**Do not assume every non-zero code is a critical operational failure.** A search check returning 1 when there are no matches can still be a valid business outcome.

### Special Codes When the Shell Cannot Run a Program

In POSIX sh/Bash, when the shell **cannot find a command**, the code is usually **127**; when it finds a file but **cannot execute it**, the code is usually **126**. Example:

```sh
totally_missing_command_987654
code=$?
printf 'Not-found code: %s\n' "$code"
```

A program can also return 126/127 itself, so looking only at the number is insufficient to tell whether the error came from the shell or the application. When a process is terminated by a signal, Bash usually reports a code above 128, commonly via `128 + signal number`; **do not treat this as a strictly portable representation** across all shells and operating systems.

On many Unix systems, shells observe values in the **0–255** range; values outside this range used with `exit N` may be transformed. Document a small, stable set of codes rather than relying on arbitrary integers.

## 3. `$?` Records the Most Recent Status, Not the "Most Recent Error"

`$?` is a **special parameter** in POSIX sh/Bash reflecting the status of the most recently completed synchronous pipeline or command/group.

```sh
false
printf 'Code of false: %s\n' "$?"
printf 'Code right now: %s\n' "$?"
```

The first line usually prints 1; the second line usually prints 0 because the preceding `printf` ran successfully.

### Save the Code Immediately After the Command to Check

```sh
some_tool --check './data file.txt'
rc=$?

printf 'Tool returned code %s\n' "$rc"
if [ "$rc" -ne 0 ]; then
    printf 'Check failed\n' >&2
fi
```

`some_tool` is an illustrative name; replace it with an actual tool. If you insert `printf`, `test`, or another command **before** assigning `rc=$?`, the checked value may already belong to the inserted command.

**Logically wrong:**

```sh
some_tool --check './data file.txt'
printf 'Ran check\n'
if [ "$?" -ne 0 ]; then
    printf 'Error from tool\n' >&2
fi
```

The `if` branch here actually checks `printf`, **not** `some_tool`.

When you only need a success/failure branch, it is usually simpler to write:

```sh
if some_tool --check './data file.txt'; then
    printf 'Data verified\n'
else
    printf 'Tool returned unsuccessful status\n' >&2
fi
```

If you need to classify errors by **numeric code**, you still must save the code at the right moment.

## 4. What Codes Do Sequential and Conditional Command Lists Return?

The status of a command list usually reflects the **last command executed**, rather than aggregating all codes of preceding commands.

```sh
false; true
printf 'Sequential list: %s\n' "$?"

true && false
printf 'AND list: %s\n' "$?"

false || true
printf 'OR list: %s\n' "$?"
```

The respective outputs are **0, 1, 0**:

- `;` separates two sequential commands; `true` runs last and returns 0.
- `&&` runs the right-hand side only when the left returns 0; here `false` runs last and returns 1.
- `||` runs the right-hand side only if the left returns non-zero; the fallback `true` runs last and returns 0.

If a branch is **skipped**, the list's status is usually the status of the command/pipeline **that actually executed last**:

```sh
false && printf 'Skipped\n'
printf 'Code after AND: %s\n' "$?"

true || printf 'Skipped\n'
printf 'Code after OR: %s\n' "$?"
```

The outputs are **1** then **0**. Short-circuiting does not "fix" a failure; it only decides whether the other side runs.

### `A && B || C` Is Not a General if/else

```sh
true && false || printf 'Fallback still ran\n'
```

A succeeds and B fails, so C still runs. With `if A; then B; else C; fi`, the `else` branch does not run just because B failed. In POSIX sh/Bash, `&&` and `||` have equal precedence and associate left-to-right. For multi-branch logic, prefer clear `if`/`case` structures.

### The `!` Token Inverts Status but Masks the Original Code

```sh
! false
printf 'After negation: %s\n' "$?"
```

The output is 0. However, `! grep -q 'ERROR' ./app.log` does not tell you whether `grep` returned **1 (no match)** or **another code (read error)**. Use `!` when you only need a success/failure Boolean; when classification is needed, save the **original code**.

## 5. Default POSIX sh/Bash Pipeline Status

A pipeline `A | B` feeds A's stdout into B's stdin. Elements typically execute **concurrently**, rather than waiting for A to succeed before starting B. By default, POSIX sh and Bash take the **status of the last element** as the status of the entire pipeline (except when preceded by `!`).

```sh
false | true
printf 'Pipeline code: %s\n' "$?"

true | false
printf 'Swapped order code: %s\n' "$?"
```

The outputs are usually **0** and **1**. The same child command fails, yet the overall code differs when element positions change.

```mermaid
flowchart LR
    A["Source: returns 1"] -->|"stdout via pipe"| B["Sink: returns 0"]
    B --> C["Default pipeline: 0"]
    D["Source: returns 0"] -->|"stdout via pipe"| E["Sink: returns 2"]
    E --> F["Default pipeline: 2"]
```

### Why Conditions After Pipelines Sometimes Violate Intent

```sh
false | true && printf 'Pipeline treated as successful\n'
```

The `&&` branch runs because the shell sees the **overall pipeline's status**: `0` from `true`.

In log processing:

```sh
grep 'ERROR' './app.log' | sort | uniq
```

If `grep` finds no matching lines and returns 1, the two downstream commands can still complete on empty input and the pipeline reports 0. That is **not necessarily wrong**: you may intentionally want to print any existing errors and accept an empty result. Determine the business requirement before deciding whether this outcome counts as failure.

Negation `!` before a pipeline inverts the **overall code**, not A's code alone:

```sh
! false | true
printf 'Code after !: %s\n' "$?"
```

The original pipeline returns 0, so the code after `!` is **1**.

## 6. Bash `pipefail` and `PIPESTATUS`

Bash has the `pipefail` option. When enabled, a pipeline's status is the **non-zero code of the rightmost failing element**, or 0 if all elements succeed.

```bash
(
    set -o pipefail
    false | true
    printf 'With pipefail: %s\n' "$?"

    true | false | true
    printf 'Middle error: %s\n' "$?"
)
```

The results of both pipelines are **1** instead of 0 under default mode. Parentheses create a subshell so the outer shell's options are not altered.

| Element codes, left to right | Default | Bash with pipefail |
|---|---:|---:|
| `0, 0, 0` | 0 | 0 |
| `1, 0, 0` | 0 | 1 |
| `0, 2, 0` | 0 | 2 |
| `1, 2, 0` | 0 | 2 |
| `1, 0, 3` | 3 | 3 |

Do not assume `pipefail` is always present in every `/bin/sh`: it is not a universal POSIX sh requirement. When portability is needed, check each step's status through a separate workflow.

### 6.1. Bash `PIPESTATUS` Preserves Individual Codes

Immediately after a pipeline, Bash populates the special array `PIPESTATUS` with each element's status in exact order:

```bash
false | true | false
codes=( "${PIPESTATUS[@]}" )
printf 'Element count: %s\n' "${#codes[@]}"
printf 'Per-step code: <%s>\n' "${codes[@]}"
```

The resulting array is typically **1, 0, 1**. **Copy it immediately** with `codes=( "${PIPESTATUS[@]}" )`: even `echo` or `printf` used for debugging can update `PIPESTATUS` and erase the pipeline statuses you wanted to check.

`PIPESTATUS` is a Bash-specific feature, **not** part of POSIX sh. If you want to manually select the rightmost failing non-zero code:

```bash
false | true | false
codes=( "${PIPESTATUS[@]}" )
result=0
for code in "${codes[@]}"; do
    if (( code != 0 )); then
        result=$code
    fi
done
printf 'Rightmost failing code: %s\n' "$result"
```

This computes from a **copy of the array**, not by directly altering the shell's `$?`. If you want to exit the script with the computed code, use `exit "$result"` where appropriate.

### 6.2. `SIGPIPE` When a Reader Stops Early

If a reader only needs part of the output and closes the pipe, the writer may receive **SIGPIPE**. This commonly appears with `head` or `grep -q`:

```bash
(
    set -o pipefail
    yes | head -n 1
    printf 'Pipeline code: %s\n' "$?"
)
```

`yes` continuously emits lines; `head` takes one line and exits. The producer can hit `SIGPIPE`, causing a pipefail pipeline to report non-zero even though the requirement to **grab one line** was fulfilled. Exact statuses also depend on OS/scheduling. You must understand program semantics rather than just "turn on `pipefail` and call it done."

## 7. Pipelines and Variable Scope

In Bash, pipeline elements usually run in subshell environments; exceptions exist in configurations like `lastpipe`. Variable changes inside a pipeline loop usually **do not** appear in the parent shell:

```sh
count=0
printf 'a\nb\n' | while IFS= read -r line; do
    count=$((count + 1))
done
printf 'After pipeline: count=%s\n' "$count"
```

Many shells print `0` because the loop runs in a subshell. However, some shells and configurations treat the last element differently, so **do not rely on this variable outcome** if you want a portable script.

If the source is a file, use redirection without creating a pipeline:

```sh
count=0
while IFS= read -r line || [ -n "$line" ]; do
    count=$((count + 1))
done < './lines.txt'
printf 'Read %s lines\n' "$count"
```

If the source is a data-producing command, Bash provides `< <(command)`, called process substitution:

```bash
count=0
while IFS= read -r line; do
    count=$((count + 1))
done < <(printf 'a\nb\n')
printf 'Read %s lines\n' "$count"
```

Process substitution is **not POSIX sh**; the status of the producer process does not automatically become the loop's exit code either. If the source must succeed, check it through a separate mechanism.

## 8. Status of `{ ...; }` and `( ... )` Groups

Both POSIX sh/Bash grouping constructs have the **status of the inner list**, yet differ in execution scope:

| Property | `{ list; }` | `( list )` |
|---|---|---|
| Environment | Current shell | Subshell |
| Changes to `cd`, variables, `IFS` | Can affect subsequent commands | Do not affect parent shell |
| Overall code | Code of the list inside the group | Code of the list inside the subshell |
| Automatically aggregates all child errors? | No | No |
| Can apply `> file` to the whole group? | Yes | Yes |

### 8.1. Curly Braces: Code of the Last Executed Command

```sh
{ false; true; }
printf 'Brace group code: %s\n' "$?"
```

The result is **0** even though `false` inside failed, because `true` at the end of the group returned 0.

```sh
name='initial'
{ name='changed'; printf 'Inside: %s\n' "$name"; }
printf 'Outside: %s\n' "$name"
```

The outer variable becomes `changed`: curly braces do **not** create a subshell. Syntax requires spaces and a `;` or newline before `}`.

### 8.2. Parentheses: Group Runs in a Subshell

```sh
name='initial'
( name='in subshell'; false; true )
group_code=$?
printf 'Outside: %s; group code: %s\n' "$name" "$group_code"
```

The outer `name` variable stays `initial`, and `group_code` is **0**. Variable changes in a subshell do not propagate back to the parent shell. The subshell's code still reflects the last command in its list.

If you accidentally run another command after the group:

```sh
( false )
printf 'Message after group\n'
printf 'Current code: %s\n' "$?"
```

then the final code comes from the preceding `printf` (usually 0), **no longer** `1` from `( false )`. Save the code right after the closing parenthesis.

### 8.3. Redirecting a Group Is Not a Rollback

```sh
{ false; printf 'Still continues\n'; } > './group.log'
status=$?
printf 'Group reported %s\n' "$status"
```

The group usually returns 0 because the final `printf` succeeded. Meanwhile, `> group.log` can **open and truncate the target file before the group executes**. A group reporting success does not prove every subcommand succeeded or that prior data was preserved.

When steps must all succeed together, place explicit conditions:

```sh
{
    command_a &&
    command_b
} || {
    printf 'A step failed\n' >&2
    exit 1
}
```

The names `command_a` and `command_b` are illustrative placeholders and must be replaced with real tools. `exit 1` in the example aims to terminate a **script**, so do not test it in an interactive terminal you want to keep open; also, the original error code will be replaced with 1 unless saved beforehand.

## 9. What Status Do Shell Functions and Conditionals Have?

### 9.1. Functions Return the Last Code or an Explicit `return` Code

In POSIX sh/Bash, a function takes the status of the last command run inside it unless `return` explicitly decides:

```sh
check_one() {
    false
    printf 'Still running inside function\n'
}

check_one
printf 'Function code: %s\n' "$?"
```

If `printf` succeeds, the function code is **0** even though `false` earlier returned 1. Functions do not automatically aggregate errors.

Function returning an explicit code:

```sh
check_file() {
    if [ ! -r "$1" ]; then
        printf 'Cannot read: %s\n' "$1" >&2
        return 2
    fi

    grep -q 'READY' "$1"
    return $?
}

check_file './status.txt'
result=$?
printf 'check_file returned: %s\n' "$result"
```

Here, code 2 is **intentionally** reserved for an unreadable file, while `grep` returns 0 when the pattern exists or 1 when absent. When designing a function API, document which codes represent business states and which represent errors.

**Caution:** code 2 can also arise when `grep` itself encounters an error, so if you need to distinguish every cause precisely, do not mix uncontrolled codes into the same range without a convention.

### 9.2. `if`, Loops, and `case` Return Statuses by Construct Rules

```sh
if false; then
    printf 'Skipped\n'
else
    printf 'Else branch ran\n'
fi
printf 'Code of if: %s\n' "$?"
```

The status of `if` is the status of the command list in the chosen branch, or 0 if no condition was true and there is no `else` branch (per POSIX sh). In the example above, `printf` in the `else` branch usually returns 0, so `if` also returns 0—**not** code 1 from the `false` condition.

Similarly, `while`, `until`, and `for` do not automatically aggregate all errors across iterations. Under standard conditions, status is usually based on the **last command executed in the body**, or 0 if the loop body never executed. Check the specification of each construct if you plan to use its aggregate code as a contract.

With `case`:

```sh
value='ok'
case "$value" in
    ok)  printf 'Valid\n' ;;
    *)   printf 'Invalid\n' >&2; false ;;
esac
printf 'case code: %s\n' "$?"
```

Because the `ok` branch prints successfully, `case`'s code is 0. A matched branch can set a non-zero status if required.

## 10. Command Substitution Can Mask Error Codes

`$(command)` runs a command to capture its stdout as a string. **The status of the command containing the substitution** depends on the **entire outer statement**, not always the child command's status.

In POSIX sh/Bash:

```sh
output=$(false)
printf 'Code right now: %s\n' "$?"
```

The `printf` line expands `$?` before running itself, so it usually **prints 1**, the code of the preceding assignment. Still, reading `$?` directly inside a print statement is brittle when adding logging later; if you need to handle the code in multiple places, save it separately:

```sh
output=$(false)
rc=$?
printf 'Assignment code: %s\n' "$rc"
```

Because this is a **command consisting only of an assignment and command substitution**, its status is usually that of the last command substitution, i.e., 1.

However, when the outer command is `printf`:

```sh
printf 'Result: <%s>\n' "$(false)"
printf 'printf code: %s\n' "$?"
```

`false` runs during expansion, yet the outer command `printf` usually returns **0**, masking the non-zero code of the substitution.

**Bash note:** writing `local output=$(some_command)` inside a function can cause the `local` builtin's status to mask the command substitution's failure. `local` is not a mandatory POSIX sh feature. In Bash, split it into two statements when you need to preserve the exact code:

```bash
work() {
    local output rc
    output=$(some_command)
    rc=$?
    if (( rc != 0 )); then
        printf 'some_command failed: %s\n' "$rc" >&2
        return "$rc"
    fi
    printf 'Result: %s\n' "$output"
}
```

`some_command` is only an illustrative name. The example uses Bash specifically to separate declaration and assignment. When output has binary data or meaningful trailing newlines, remember command substitution is unsuitable for preserving every byte; POSIX/Bash strips trailing newlines from the result.

## 11. Background Commands: Launch Status Is Not Completion Status

The `&` operator after a command or list in POSIX sh/Bash means the work is **started asynchronously**. The shell can report an asynchronous list launch status of 0 before the background work actually finishes. To get the completion code, use `wait`:

```sh
( exit 7 ) &
pid=$!

printf 'Started background job, PID=%s\n' "$pid"
wait "$pid"
rc=$?
printf 'Background job completion code: %s\n' "$rc"
```

`rc` is usually **7**. `$!` holds the PID of the most recent applicable background job, while `wait "$pid"` waits for that job and returns its completion status.

Two different values:

```sh
( exit 9 ) &
started=$?
pid=$!

wait "$pid"
finished=$?

printf 'Async list code: %s; job code: %s\n' "$started" "$finished"
```

`started` is usually 0, while `finished` is 9. Do not use `$?` right after `&` to conclude the background work succeeded.

With **multiple** background jobs, save the PID and result of each job; waiting for only the final job can miss failures in other jobs. In scenarios involving job control, signals, killed processes, or shell exits, `wait` has additional rules documented in the shell manual.

## 12. Why Isn't `set -e` a General-Purpose Error Checker?

`set -e` (*errexit*) causes the shell to exit in **certain contexts** upon encountering a failure status. However, commands used as conditions in `if` or `while`, or in certain positions of `&&`/`||` lists, pipelines, and `!` negations have **exceptions**.

```bash
#!/usr/bin/env bash
set -euo pipefail

if grep -q 'READY' ./status.txt; then
    printf 'Ready\n'
else
    printf 'READY not found or read error\n' >&2
fi
```

A non-zero status from `grep` inside the `if` condition does not cause `errexit` to halt the script before the `else` branch is evaluated. Access errors and "not found" still need to be classified if their business meanings differ.

### 12.1. A Function Called in a Condition May Not Stop at a Failing Command

```bash
#!/usr/bin/env bash
set -e

do_work() {
    false
    printf 'Step after false can still run\n'
}

if do_work; then
    printf 'Function treated as successful\n'
fi
```

In Bash, when a function is called in the **conditional context** of `if`, `errexit` behavior for commands inside it can be disabled in that context. `printf` after `false` can still run and make the function's code 0. That is why you should not design function APIs relying solely on `set -e` to propagate all errors.

### 12.2. A File-Writing Command Can Corrupt Data Before Returning an Error

```sh
# DO NOT run on real data
cat ./data.txt > ./data.txt
```

The shell can truncate the target file **before** `cat` reads its content. `cat` may then even return **0** because it read the now-empty file. `set -e` and `$?` checks do not automatically detect that data was just lost.

Therefore, a success status **does not guarantee the data is valid**. When processing important files, write to a temporary file, verify the contents, and only then replace the target.

### 12.3. When to Use `trap`?

In Bash, `trap` can clean up resources when a script exits:

```bash
#!/usr/bin/env bash
set -euo pipefail

tmp=$(mktemp)
trap 'rm -f -- "$tmp"' EXIT

printf '%s\n' 'Test content' > "$tmp"
test -s "$tmp"
printf 'Temp file verified\n'
```

`trap EXIT` cleans up the temporary file when the script exits along normal exit paths where traps execute. It **does not** replace backups, cannot run after every type of signal/sudden termination, and does not undo data writes that already occurred. In Bash, `trap ERR` and `set -E` also have specific rules and many exceptions tied to `errexit`; do not treat `ERR` as a guaranteed callback for every failure in every context.

**Good design:** define a step as "successful" using both the **exit code** and **postcondition checks** (output file exists, valid format, valid record count), rather than relying solely on fail-fast flags.

## 13. PowerShell: Last Command Status Has Two Different Variables

PowerShell uses object pipelines and has a cmdlet error system distinct from native programs. Two key variables:

| Variable | Type | Meaning |
|---|---|---|
| `$?` | Boolean `$true`/`$false` | Success status of the most recent PowerShell operation |
| `$LASTEXITCODE` | Integer when populated | Exit code of the most recent native program (and certain script cases) |

When calling a native program:

```powershell
& cmd.exe /d /c 'exit /b 7'
$nativeCode = $LASTEXITCODE
$nativeSucceeded = $?

"Exit code: $nativeCode"
"PowerShell status: $nativeSucceeded"
```

Save both variables **right after the call** (the `$nativeCode` assignment itself succeeds, which can cause `$?` on the next line to stop reflecting the native call). Thus **the snippet above intentionally illustrates a pitfall**: `$nativeSucceeded` has usually become `$true` because of the preceding assignment. Correct way if you need both:

```powershell
& cmd.exe /d /c 'exit /b 7'
$succeeded = $?
$nativeCode = $LASTEXITCODE

"Native returned $nativeCode; command status is $succeeded"
```

Expect `nativeCode=7` and `succeeded=False` when no special configuration alters execution. `$LASTEXITCODE` is **not updated by every cmdlet**; do not read it after a series of cmdlets and assume it is the exit code of the last cmdlet.

### 13.1. A Cmdlet Returning `$false` Has Not Necessarily Failed

```powershell
$exists = Test-Path -LiteralPath '.\does-not-exist-98765.txt'
"Return value: $exists"
```

`Test-Path` can run completely successfully in technical terms while returning the Boolean value `$false` because the path does not exist. That is **not** the same thing as `$?` being `$false` due to a command error.

PowerShell 7 has `&&` and `||` operators for *pipeline chains*:

```powershell
# PowerShell 7+: this checks pipeline status, NOT the Boolean return value.
Test-Path -LiteralPath '.\does-not-exist-98765.txt' && 'Right side can still run'
```

To check **whether the path exists**, use `if (Test-Path ...)`:

```powershell
if (Test-Path -LiteralPath '.\config.json' -PathType Leaf) {
    'config.json exists'
} else {
    'config.json does not exist'
}
```

**Windows PowerShell 5.1 does not support** the pipeline-chain operators `&&` and `||`. On that version, use `if`, `try/catch`, and explicit status checks.

### 13.2. PowerShell 5.1 and PowerShell 7 Differ on `$?` Inside Parentheses

According to Microsoft Learn, **prior to PowerShell 7**, wrapping a statement in parentheses `(...)`, subexpression `$(...)`, or array expression `@(...)` could **reset `$?` to True**, even if a command inside failed. Starting in PowerShell 7, this variable more accurately reflects the command status inside those expressions.

Additionally, **PowerShell** parentheses `( ... )` are expression syntax, **not equivalent** to a POSIX subshell `( list )`. Do not transfer a Bash rule to PowerShell without checking version and syntactic intent.

### 13.3. Cmdlet Errors and `try/catch`

PowerShell has **non-terminating** and **terminating** errors; not every cmdlet error enters `catch` by default. For cmdlets that support it, use `-ErrorAction Stop` to turn many non-terminating errors into terminating ones:

```powershell
try {
    $text = Get-Content -LiteralPath '.\config.txt' -ErrorAction Stop
    "Read $($text.Count) lines"
}
catch {
    Write-Error "Cannot read config.txt: $($_.Exception.Message)"
}
```

With **native executables**, a non-zero code does not automatically become an exception for `try/catch` under all configurations. PowerShell 7.4+ has `$PSNativeCommandUseErrorActionPreference` allowing changes to how native error policies apply; for portability, save and check `$LASTEXITCODE` directly.

### 13.4. PowerShell Pipelines Are Not Quite Like Unix Pipelines

Between cmdlets, PowerShell passes **objects**, not merely stdout bytes. Cmdlets can report non-terminating errors, while native programs write stdout/stderr and return their own exit codes. Therefore, do not assume Bash's `PIPESTATUS` formula or `pipefail` calculation applies directly to PowerShell pipelines.

If individual steps are critical, you can split them intentionally:

```powershell
try {
    $files = Get-ChildItem -LiteralPath '.\logs' -File -ErrorAction Stop
    $names = $files | ForEach-Object { $_.Name }
    $names | Set-Content -LiteralPath '.\names.txt' -ErrorAction Stop
}
catch {
    throw "List processing failed: $($_.Exception.Message)"
}
```

This pattern writes a file and only guarantees **catching errors**, not rolling back if the output file was already created/truncated; use a temporary file when data integrity matters.

## 14. CMD on Windows: `ERRORLEVEL` and Parenthesized Blocks

In `cmd.exe`, program status is observed through the **ERRORLEVEL** mechanism, not via Unix/Bash's `$?` shell variable.

```bat
@echo off
where.exe notepad.exe >nul 2>&1
if errorlevel 1 (
    echo Notepad not found or where.exe failed 1>&2
    exit /b 1
)
echo Found
```

`where.exe` searches for files/programs on PATH; the snippet above is a Windows-only example. After the call, `if errorlevel 1` tests whether the error level is **greater than or equal to 1**, **not** strictly equal to 1.

| CMD | Meaning |
|---|---|
| `if errorlevel 1 ...` | True if current error level is **≥ 1** |
| `if errorlevel 2 ...` | True if current error level is **≥ 2** |
| `%ERRORLEVEL%` | Expands to current status text when command extensions are enabled and not shadowed by an environment variable named `ERRORLEVEL` |
| `exit /b N` | Exit the current batch script with code N |
| `call child.cmd` | Run a child batch file and return to the parent batch after the child finishes |

### 14.1. Why Can `%ERRORLEVEL%` Inside Parentheses Be "Stale"?

CMD has a rule that **expands `%NAME%` when parsing an entire command block** enclosed in parentheses, before the commands inside execute:

```bat
@echo off
set "COUNT=0"
(
    set "COUNT=1"
    echo COUNT may still be %COUNT%
)
```

The output can be `0`, not 1. Similarly, `%ERRORLEVEL%` read inside a `(...)` block after calling a command may not reflect the freshly updated status as expected.

If you need variables expanded at execution time in CMD, you can use **delayed expansion** (e.g., `setlocal EnableDelayedExpansion` and reference `!COUNT!`), though literal `!` characters in data also need handling. For simple error checks, placing `if errorlevel` right after the relevant call is usually easier to understand.

### 14.2. Status of a CMD Command Block Can Also Be Masked

```bat
@echo off
where.exe missing_program_98765 >nul 2>&1
echo Tried to find program
```

Do not use the **success of a status-printing command** to claim `where.exe` found the program. Capture `where.exe`'s own status right where appropriate, or place commands inside conditional branches.

Also, when CMD invokes another batch file, use `call child.cmd` if you want execution to continue in the parent batch. Do not assume an internal CMD command updates ERRORLEVEL the exact same way an `.exe` does.

### 14.3. CMD Pipelines Do Not Have Bash's `PIPESTATUS` Array

CMD uses `|` to connect streams between commands and may spawn child interpreter sessions for elements. Do not use `PIPESTATUS` or `set -o pipefail` in CMD. If you need to know exactly which step failed, separate the commands, check ERRORLEVEL, and store intermediate data in a controlled location.

## 15. How to Design a Testable Automation Step

A safe processing step usually has four clear parts: **run command**, **save status**, **validate data**, and **decide next step**.

### 15.1. POSIX sh: Filter Exit Codes with Multiple Meanings

Suppose `grep` searches for `READY` in `status.txt`. Write:

```sh
grep -q 'READY' './status.txt'
rc=$?

case "$rc" in
    0)
        printf 'Ready\n'
        ;;
    1)
        printf 'READY not present yet; this may be a normal state\n'
        ;;
    *)
        printf 'grep could not check file, code %s\n' "$rc" >&2
        exit "$rc"
        ;;
esac
```

This example avoids conflating "READY not present" with "cannot read file." A simpler `grep ... || echo fail` cannot distinguish those two cases.

### 15.2. Bash: A File-Generating Step Must Both Report Success and Produce Valid Output

Bash pattern using GNU tools `mktemp`, `sed`, and `mv`:

```bash
#!/usr/bin/env bash
set -euo pipefail

target='./config.txt'
dir=$(dirname -- "$target")
temp=$(mktemp "$dir/.build.XXXXXXXX")
trap 'rm -f -- "$temp"' EXIT

if sed 's/old/new/g' "$target" > "$temp" && test -s "$temp"; then
    mv -f -- "$temp" "$target"
    trap - EXIT
else
    printf 'Tool failed or output was empty\n' >&2
    exit 1
fi
```

**The `test -s` condition is appropriate only if empty output is disallowed.** If empty output can be valid, replace it with another criterion (such as syntax validation or record count). The temporary file should be in the same directory as the target to support replacement via rename on the same filesystem; replacement does not automatically preserve metadata, hard links, symlinks, ACLs, or guarantee durable sync. If multiple processes can modify the same file, add locking/version checks.

### 15.3. PowerShell: Distinguishing Cmdlet Errors from Native Codes

```powershell
try {
    $files = Get-ChildItem -LiteralPath '.\logs' -File -ErrorAction Stop
    $files | Select-Object -ExpandProperty Name |
        Set-Content -LiteralPath '.\log-names.txt' -ErrorAction Stop
}
catch {
    throw "Unable to create log-names.txt: $($_.Exception.Message)"
}
```

Here, `-ErrorAction Stop` catches cmdlet errors. However, if a native application performs another step, check `$LASTEXITCODE` immediately after the call; and do not treat a `Set-Content` failure as proof that the destination file was never created or partially written.

## 16. Reference Table: Where Does the "Final Code" Actually Belong?

| Situation | Observed/Used Status | Warning |
|---|---|---|
| `false; true` (POSIX/Bash) | 0 from final `true` | Earlier failure may be masked |
| `true && false` | 1 from `false` | Conditional execution of right side |
| OR list: `false` then fallback `true` | 0 from `true` | Restoring status 0 does not guarantee the root cause was fixed |
| Pipeline: `false` piped to `true` (default) | 0 from last element | Does not check all elements |
| Pipeline: `false` piped to `true` (Bash pipefail) | 1 from rightmost failing element | Can hit SIGPIPE due to early consumer termination |
| Bash `PIPESTATUS` | Array of individual statuses | Must copy immediately |
| `{ false; true; }` | 0 from last command in group | Group does not automatically collect errors |
| `( false; true )` | 0 from list in subshell | Does not pass variable changes back to parent |
| `result=$(false)` | Usually 1 if assignment only | Enclosing command can mask command substitution's code |
| `( exit 7 ) &` | Initially usually 0; `wait` returns 7 | Must wait on the right PID |
| PowerShell `$?` | Boolean status of last operation | Not a Boolean value output by a cmdlet |
| PowerShell `$LASTEXITCODE` | Last native code | Cmdlets do not necessarily update it |
| CMD `if errorlevel 1` | Checks code `>=1` | Not strictly equal to 1 |

### Common Diagnostic Mistakes

| Symptom | Cause | How to Fix |
|---|---|---|
| Reports success even though tool failed | `$?` was read after a `printf`/`echo` command | Save `rc=$?` immediately |
| Error at start of pipeline vanishes | Pipeline defaults to last code | Use Bash pipefail/PIPESTATUS or split steps |
| Group contains `false` yet reports 0 | Last command in group succeeded | Design group status explicitly via `return`/`exit`/conditions |
| Using `! grep` loses error vs. no-match distinction | Negation shows only 0/non-zero | Read `grep`'s original code |
| `set -e` does not stop function | Function is in a condition/logical chain with errexit exception | Check each step's code |
| Background script just launched and reports 0 | Async launch code is not completion code | Use `wait "$pid"` |
| PowerShell `$LASTEXITCODE` looks "stale" | Running cmdlets rather than native executables | Use `$?` or try/catch for cmdlets |
| PowerShell `Test-Path` yields `$false` yet `&&` chain still runs | Data Boolean differs from success status | Use `if (Test-Path ...)` |
| CMD `if errorlevel 1` misbehaves | This is a greater-than-or-equal check | Choose right condition or numeric comparison per context |
| Code reports 0 yet file is empty | Command read/wrote wrong file, or pipeline/group masked error | Also inspect output content, temp files, and backups |

## 17. Practice Exercises with Answers

### Exercise A — Which List's Last Command?

Run in POSIX sh/Bash:

```sh
( false; true )
code_a=$?

{ true; false; }
code_b=$?

printf 'A=%s B=%s\n' "$code_a" "$code_b"
```

**Answer:** `A=0 B=1`. Subshell A ends with `true`, while group B ends with `false`. Parentheses and braces do not automatically sum or collect all error codes.

### Exercise B — Reading `$?` After How Many Commands?

```sh
false
printf 'Tried step A\n'
code=$?
printf 'code=%s\n' "$code"
```

**Question:** What is `code` usually equal to? **Answer:** **`0`**, because we saved `printf`'s code, not `false`'s. Fix by moving `code=$?` directly after `false`.

### Exercise C — Default Pipeline and `pipefail`

```sh
false | true | true
printf 'Default status: %s\n' "$?"
```

**Answer:** Usually **0**. Switch to Bash and enable:

```bash
(
    set -o pipefail
    false | true | true
    printf 'Status with pipefail: %s\n' "$?"
)
```

**Answer:** **1**, because the first element failed. Pure POSIX sh does not have `pipefail` by default.

### Exercise D — Checking `PIPESTATUS` Before It Is Overwritten

In Bash:

```bash
false | true | false
codes=( "${PIPESTATUS[@]}" )
printf '<%s>\n' "${codes[@]}"
```

**Answer:** Prints three lines `<1>`, `<0>`, `<1>`. If you run a logging `printf` **before** copying `PIPESTATUS`, the array may already have been replaced with `printf`'s status.

### Exercise E — Command Substitution Status

Run in POSIX sh/Bash:

```sh
value=$(false)
code_a=$?

printf '<%s>\n' "$(false)"
code_b=$?

printf 'A=%s B=%s\n' "$code_a" "$code_b"
```

**Answer:** `A=1 B=0` in normal environments. Assignment A contains only the command substitution, so it receives `false`'s code. Line B is a `printf` command taking command substitution as an **argument**, and line B's status is `printf`'s code.

### Exercise F — Did the Background Job Succeed?

```sh
( exit 4 ) &
pid=$!
wait "$pid"
code=$?
printf 'Background job returned %s\n' "$code"
```

**Answer:** Typical code is **4**. If you read `$?` right after `&` without `wait`, you only get the asynchronous list's launch status, **not** the job's exit result.

### Exercise G — PowerShell: Numeric Code or Boolean?

Run in PowerShell on Windows:

```powershell
& cmd.exe /d /c 'exit /b 5'
$status = $?
$code = $LASTEXITCODE

"status=$status; code=$code"
```

**Answer:** `status=False`, `code=5` under normal conditions. PowerShell's `$?` is a **Boolean**, whereas `$LASTEXITCODE` is the **numeric** exit code of a native program. Use two consecutive assignments like above, with the `$status` assignment first.

### Exercise H — CMD: Error Level Comparison Condition

Run in Command Prompt:

```bat
cmd.exe /d /c exit /b 3
if errorlevel 2 echo Muc loi it nhat la 2
if errorlevel 4 echo Muc loi it nhat la 4
```

**Answer:** In CMD, `if errorlevel N` is a **greater than or equal to N** comparison. If the status remains 3 across both checks, the first line is true and the second is false. This is neither POSIX sh/Bash nor PowerShell syntax.

### Exercise I — A Silent Bug in a Group and How to Fix It

You have this POSIX sh snippet:

```sh
{ command_a; command_b; printf 'Done\n'; } && printf 'Success\n'
```

**Problem:** If `command_a` fails, `command_b` and `printf` can still run, and finally the group has code 0. To proceed only when all dependent steps succeed, one approach is:

```sh
if command_a && command_b; then
    printf 'Success\n'
else
    printf 'Workflow did not complete\n' >&2
    exit 1
fi
```

`command_a` and `command_b` are illustrative names. In critical scripts, preserve the original error code if exact diagnostics or returning it to the calling system is required.

## 18. Checklist and Takeaways

When looking at a command, pipeline, or group, determine:

1. **Which command actually executed last?** Did `;`, `&&`, `||`, or an `if` branch skip a command?
2. **Whose code are you observing?** Does the pipeline default to the last code, or is `pipefail` enabled?
3. **Was the code saved immediately?** A new log or check command can change `$?` or `PIPESTATUS`.
4. **Is there a subshell, command substitution, function, or background process?** Execution scope and status return rules may differ from a simple command.
5. **What category is the non-zero code?** A "not found" result might be valid, whereas a read-permission error might not.
6. **Is a success status sufficient?** Also verify the output file, encoding, format, record count, or integrity.
7. **Which shell are you in?** POSIX sh's `$?` is a number; PowerShell's is a Boolean; CMD uses ERRORLEVEL. Do not reuse one shell's example verbatim across all shells.

**Conclusion:** Exit status in a shell is **control-flow information**, not an aggregated record of all past failures. A pipeline or command group can report success even if an earlier element failed. Proactively determine **which element decides the overall code**, save codes at the right moment, classify outcomes per the application, and check postconditions before declaring a workflow complete.

### Technical References

- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [GNU Bash Manual — Lists of Commands](https://www.gnu.org/software/bash/manual/html_node/Lists.html).
- [GNU Bash Manual — Compound Commands](https://www.gnu.org/software/bash/manual/html_node/Compound-Commands.html).
- [GNU Bash Manual — Special Parameters](https://www.gnu.org/software/bash/manual/html_node/Special-Parameters.html).
- [GNU Bash Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html).
- [POSIX Shell Command Language — Pipelines, Lists and Exit Status](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [Microsoft Learn — PowerShell Automatic Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables).
- [Microsoft Learn — PowerShell Pipeline Chain Operators](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipeline_chain_operators).
- [Microsoft Learn — CMD IF command and ERRORLEVEL](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if).
