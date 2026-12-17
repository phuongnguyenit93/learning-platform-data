# Reading Exit Codes Before Another Command Overwrites the Status

A script runs an important command, prints a debug message, and then checks `$?`. The result is often `0` even though the important command just failed. The cause is not that the shell "forgot the error": **`$?` always reflects the status of the most recently completed command or pipeline**. A logging command, `echo`, `printf`, a `[ ... ]` test, or a function call can also become that most recent command.

```bash
false                        # Returns code 1
printf 'Đang kiểm tra...\n'   # Returns code 0 if printing succeeds
printf 'Mã thoát: %s\n' "$?"  # Usually prints 0, NOT false's code
```

A single misplaced debug line is enough to turn a meaningful check into a wrong result. In deployment scripts, CI, or data-processing commands, this bug can cause false success reports, skipped recovery steps, or continued execution when output data is invalid.

In the **Exit Codes and Errors** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, this lesson focuses on the principle of **capturing and preserving exit codes at the right moment**. We practice on Bash/POSIX `sh`, examine the effects of pipelines, `&&`, `||`, `set -e`, and background processes, and compare them with **PowerShell** and **CMD**. This knowledge ties directly to mastering shells, parameters, PATH, stdout/stderr redirection, automation workflows, and safe process control.

## 1. Learning Objectives

After this lesson, you can:

- State what an exit code represents and **why it must be read immediately after the command being checked**.
- Use `status=$?` in Bash/POSIX `sh` to preserve the status before calling `printf`, `test`, `cd`, or other commands.
- Know why `if command; then ... else ... fi` is usually safer than checking `$?` late, and why `if ! command; then status=$?` easily captures the wrong code.
- Identify cases where functions, `local`, command substitution, or logging commands **mask error codes**.
- Understand pipeline exit codes in Bash, `PIPESTATUS`, `pipefail`, and when to copy the status array.
- Check background command results with `wait` and save the code immediately after `wait`.
- Distinguish `$?` and `$LASTEXITCODE` in PowerShell; `%ERRORLEVEL%` and `if errorlevel` in CMD.
- Design logging, cleanup, and error handling **without conflating exit codes, stderr, and business outcomes**.

## 2. Exit Codes Differ from stdout/stderr Output

A program can produce **three relatively independent outcomes**:

```text
                   Program
                  /   |   \
                 /    |    \
                v     v     v
             stdout  stderr  Exit status
             normal  error   number/status
             data    msgs    upon completion
```

On Unix systems, exit status conventions are typically:

| Status | Common Meaning | Important Reminder |
| --- | --- | --- |
| `0` | Command succeeded | Per the **command's own contract** |
| Non-zero | Any status other than success | May be an error, no data found, intentional abort, or business status |
| `1` | General error or "no results" depending on the tool | No single universal meaning across all CLIs |
| `126` | Shell found the command but could not execute it, by convention in many Unix shells | Not "always a permissions error" |
| `127` | Shell could not find the command, by convention in many Unix shells | Still depends on invocation context |
| `128 + N` | Bash commonly represents a process terminated by signal `N` this way | Do not assume this holds across all shells/platforms |

The exit code is provided **when the task finishes**; it does not substitute for stdout data, and stderr is **not required to contain only errors**. A program can write warnings to stderr yet return `0`; another program can print nothing yet return a non-zero code.

Example:

```bash
printf 'Dòng kết quả\n'                   # Usually 0
printf 'Cảnh báo mô phỏng\n' >&2           # Usually 0 if write succeeds
false                                     # 1
true                                      # 0
```

The script author's goal is to decide **which codes matter** and check the exact **command that produced that code**, rather than merely scanning logs for the string `ERROR`.

### 2.1. Exit Codes Have No Single Global Meaning Table

For example, `grep` commonly returns:

- `0`: at least one matching line;
- `1`: no matching lines;
- `2` or another status depending on implementation: an error during processing.

In a workflow checking for data existence, code `1` can be a **normal** branch; in a workflow requiring at least one match, it can be a **business failure**. Do not replace every non-zero code with the same "system broken" message.

## 3. `$?` in Bash/POSIX `sh` Holds Only the Most Recent Status

In Unix-style shells, `$?` is a **special parameter** expanded to the exit status of the most recently completed command/pipeline per shell rules.

```bash
false
printf 'Mã vừa đọc: %s\n' "$?"
```

When `printf` reads `"$?"` in this call, Bash **expands the value before running `printf`**, so you usually see `1`. However, **immediately afterward**, the current status becomes that of **`printf` itself**, usually `0`.

```bash
false
printf 'Lần đầu: %s\n' "$?"  # 1
printf 'Lần hai: %s\n' "$?"  # 0, because the prior printf succeeded
```

This is why *printing `$?` once* works for quick manual inspection, but is **not a way to keep an exit code for reuse**.

### 3.1. Standard Approach: Capture Immediately into a Variable

```bash
false
status=$?

printf 'Đang phân tích kết quả...\n'
printf 'Mã của false: %d\n' "$status"
```

Output:

```text
Đang phân tích kết quả...
Mã của false: 1
```

The assignment `status=$?` reads the value `1` **before the assignment itself completes**. After the assignment, `$?` usually becomes `0` because the assignment succeeded, yet **`$status` remains `1`**. From here on, use the saved variable; do not query `$?` again to infer the original command's status.

Practical rule:

```text
COMMAND TO CHECK
status=$?                 # Immediately, with no intervening commands
OTHER OPERATIONS          # log, printf, test, cleanup...
evaluate "$status"        # Saved code, unchanged by other commands
```

### 3.2. Seemingly Harmless Commands Still Change `$?`

```bash
false
pwd                   # May succeed, returning 0
status=$?             # Status of pwd, no longer false's code
```

Similarly, all of these operations can become the **most recent command**:

```bash
printf 'debug\n'
echo 'debug'
test -f some-file
[ -d some-dir ]
cd /some/where
my_function
```

What matters is not whether the command is "big" or "small," but **whether it produces a new execution status**.

## 4. Read the Status Before Logging or Running Cleanup

A classic bug:

```bash
run_step
printf 'Đã chạy run_step\n'
if [ "$?" -ne 0 ]; then
  printf 'run_step thất bại\n' >&2
fi
```

This is a **buggy example**: `if` is checking `printf`'s code, not `run_step`'s.

Fix it by capturing the code immediately:

```bash
run_step
status=$?
printf 'run_step đã kết thúc với mã %s\n' "$status"

if [ "$status" -ne 0 ]; then
  printf 'Cần xử lý lỗi của run_step\n' >&2
fi
```

`run_step` is an illustrative command name. If a real command fails, **do not immediately invoke** another operation that can alter the status before assigning `status=$?`.

### 4.1. Cleanup Is Also a Command with Its Own Code

Suppose after a failed step, the script must delete temporary resources or close connections. Cleanup **can fail**, so there are two codes to care about:

1. **Main operation's code** — determines the job outcome.
2. **Cleanup's code** — determines whether cleanup completed.

```bash
false                         # Simulate main task failing
task_status=$?

printf 'Đang dọn dẹp...\n'
true                          # Simulate cleanup succeeding
cleanup_status=$?

printf 'Tác vụ=%s, dọn dẹp=%s\n' "$task_status" "$cleanup_status"
```

If you only check `$?` after cleanup, you miss the original failure. Conversely, if cleanup genuinely fails, you should not silently mask the cleanup failure. **Save and report each status**, then use a policy to determine the final code appropriate for the business requirement.

## 5. `if command`: Checking Without Reading `$?` Late

In POSIX `sh` and Bash, the command to test is placed **directly in the `if` condition**:

```sh
if some_command; then
  printf 'Thao tác chính thành công\n'
else
  status=$?
  printf 'Thao tác chính thất bại: mã %s\n' "$status" >&2
fi
```

Advantages:

- No debug command is inserted between `some_command` and the check.
- The `then` branch runs only when the status is **success** per shell convention (code `0`).
- Inside the `else` branch, `$?` **is still the status of the failed condition**, provided the first statement is `status=$?`.
- Interacts much better with `set -e` than running a potentially failing command standalone and handling it afterward.

Self-contained runnable example:

```bash
if false; then
  printf 'Không chạy nhánh này\n'
else
  status=$?
  printf 'Nhận được mã: %s\n' "$status"
fi
```

Output: `Nhận được mã: 1`.

### 5.1. Mistake with the Negation Operator `!`

**Do not use this pattern if you want to keep the original code:**

```bash
if ! false; then
  status=$?
  printf 'Mã đã lưu: %s\n' "$status"
fi
```

The output is usually **`0`**, because `!` **inverted the status**: `false` failed, so `! false` succeeded. Inside the `then` branch, `$?` reflects the **post-negation** result, not `false`'s code `1`.

Correct approach when you need the **original code**:

```bash
if false; then
  :
else
  status=$?
  printf 'Mã ban đầu: %s\n' "$status"
fi
```

`:` is the "do nothing" builtin with a success status. If you only need to ask "did the command fail?" without **needing the numeric code**, then `if ! command; then ... fi` remains a valid, concise expression.

### 5.2. Using `case` to Branch by Code

```bash
if grep -F -q 'ERROR' /dev/null; then
  status=0
else
  status=$?
fi

case "$status" in
  0) printf 'Có kết quả\n' ;;
  1) printf 'Không có dòng khớp\n' ;;
  *) printf 'Có lỗi grep (mã %s)\n' "$status" >&2 ;;
esac
```

The example uses `/dev/null` on Unix, so `grep` usually returns `1` because there is **no data**. `case` separates data states from actual errors. In an environment without `/dev/null` or `grep`, substitute the corresponding source and tool.

## 6. `&&`, `||`, and `;` Also Change the Current Status

In Bash/POSIX `sh`:

| Syntax | Execution Rule | Status Upon Completion |
| --- | --- | --- |
| `A ; B` | Run A then B regardless of A's result | Usually B's status |
| `A && B` | Run B only if A succeeds | Status of the AND list based on the command actually run |
| `A || B` | Run B only if A fails | Status of the OR list based on the command actually run |
| `A \| B` | Run pipeline | According to the shell's pipeline status rule |

Examples:

```bash
false; true
printf 'Mã của danh sách: %s\n' "$?"       # 0

false || printf 'fallback\n'
printf 'Mã sau fallback: %s\n' "$?"       # Usually 0
```

The `0` result of `false || printf 'fallback\n'` **does not prove** `false` succeeded; it indicates that the fallback ran and succeeded.

### 6.1. `|| true` Can Mask Real Errors

```bash
some_command || true
status=$?
```

If `some_command` errors out, `true` still returns `0`, so `status` is usually `0`. This is sometimes used intentionally to **ignore an unimportant status**, but it is unsuitable when you need to preserve error codes for diagnostics.

If you need to run a fallback **and** still know the original error:

```bash
some_command || {
  status=$?
  printf 'Lệnh gốc thất bại: %s\n' "$status" >&2
  # Recovery steps here...
}
```

The `status=$?` assignment is the **first statement** in the recovery block. In POSIX shell, `{ ...; }` groups commands within the same shell context unless something else creates a subshell.

## 7. Shell Functions Return the Last Command's Status Without `return`

In Bash/POSIX `sh`, a shell function does not automatically remember "a command inside the body failed earlier." Without an explicit `return`, the function's status is usually that of the **last command executed**.

```bash
broken_step() {
  false
  printf 'Đang in debug sau lỗi\n'
}

broken_step
status=$?
printf 'Mã hàm: %s\n' "$status"            # Usually 0
```

`false` failed, yet the final `printf` line returned `0`, so **the caller sees the function as succeeding**.

### 7.1. Preserving Error Codes Inside a Function

```bash
safe_step() {
  false
  status=$?

  if [ "$status" -ne 0 ]; then
    printf 'safe_step gặp lỗi: %s\n' "$status" >&2
  fi

  return "$status"
}

if safe_step; then
  printf 'Hàm thành công\n'
else
  status=$?
  printf 'Người gọi nhận lỗi: %s\n' "$status"
fi
```

`return "$status"` ensures the function call reflects the chosen outcome, **not the debug `printf`'s result**. In this simple example using `false`, the returned code is `1`.

**Variable scope:** the example above uses `status` to illustrate POSIX; in a real Bash function, declare local variables **before** the command to check:

```bash
safe_bash_step() {
  local status

  false
  status=$?
  printf 'Mã trong hàm: %s\n' "$status" >&2
  return "$status"
}
```

`local` is a Bash feature (and present in some other shells), **not required by POSIX `sh`**.

### 7.2. Avoid `local result=$(command)` When Capturing Status

In Bash, `local` is a **builtin**. Example to avoid:

```bash
example_bad_local() {
  local output=$(false)
  printf 'Mã lúc này: %s\n' "$?"   # Usually 0 from local
}
```

Here, `false` inside the command substitution fails, yet **`local` can return `0`**, masking the command substitution's error code. Expanding `$(...)` happens while preparing arguments, but the final exit status reflects the `local` builtin.

Separate declaration and assignment:

```bash
example_good_local() {
  local output
  local status

  output=$(false)
  status=$?
  printf 'Mã command substitution: %s\n' "$status"
  return "$status"
}
```

Note that `$(...)` runs in a command substitution execution environment; its status depends on the last command inside. **Do not assume every subcommand inside a command substitution is reflected**, especially with multiple commands or varying `set -e` modes.

## 8. Command Substitution: Assigning Output and Capturing Status Together

A common data-handling pattern is:

```bash
output=$(some_command)
status=$?
```

If this is a **pure assignment without a command name** and the command substitution is the relevant last execution, Bash/POSIX `sh` usually uses the command substitution's status as the assignment's status. Thus `status=$?` immediately after the assignment can capture `some_command`'s exit code.

Self-contained runnable example:

```bash
output=$(false)
status=$?
printf 'output=<%s>; status=%s\n' "$output" "$status"
```

Output:

```text
output=<>; status=1
```

**But do not write it like this:**

```bash
output=$(false)
printf 'Đã thu output\n'
status=$?                         # Status of printf
```

### 8.1. A Command Substitution with Multiple Commands

```bash
output=$(
  false
  printf 'fallback\n'
)
status=$?
```

`status` is usually `0` because the final `printf` succeeded, **not the code of the earlier `false`**. To make an inner failure affect the outside, check and `exit`/`return` explicitly per policy:

```bash
output=$(
  if false; then
    printf 'không đến đây\n'
  else
    code=$?
    printf 'Lỗi bên trong: %s\n' "$code" >&2
    exit "$code"
  fi
)
status=$?
```

In this example, the command substitution returns `1` because the error branch calls `exit 1`. Stdout is empty; stderr from the error branch can still appear on the terminal.

## 9. Pipelines: `$?` Does Not Automatically Reveal Every Component Command

In Bash, when **`pipefail` is disabled**, the pipeline exit code is normally the code of the **last command**:

```bash
false | true
status=$?
printf 'Mã pipeline: %s\n' "$status"     # Usually 0
```

Code `0` here **does not mean `false` succeeded**; it is merely the overall pipeline status under default rules.

If you want the code of **each stage**, Bash provides the **special array** `PIPESTATUS`:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )           # Must capture immediately
printf 'Lệnh trái=%s, lệnh phải=%s\n' "${codes[0]}" "${codes[1]}"
```

Output:

```text
Lệnh trái=1, lệnh phải=0
```

**Important pitfall:** an assignment or `printf` after the pipeline is itself a **new command**, which can overwrite `PIPESTATUS`. Do not write:

```bash
false | true
printf 'Đã chạy pipeline\n'
codes=( "${PIPESTATUS[@]}" )           # Too late
```

The right pattern is to **copy the entire array as soon as the pipeline finishes**, then print logs or inspect the codes.

### 9.1. `pipefail` Changes the Overall Pipeline Code

```bash
(
  set -o pipefail
  false | true
  status=$?
  printf 'Mã với pipefail: %s\n' "$status"
)
```

Typically prints `1`. When `pipefail` is enabled, Bash selects the non-zero code of the **rightmost failing command**, or `0` if every stage succeeds. `pipefail` is a feature of Bash and some other shells, **not required by POSIX `sh`**.

If you want **both per-stage statuses and a custom error policy**, capture `PIPESTATUS` and compute according to your contract instead of looking only at `$?`:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )

if (( codes[0] != 0 )); then
  printf 'Stage đầu lỗi: %s\n' "${codes[0]}" >&2
fi
if (( codes[1] != 0 )); then
  printf 'Stage cuối lỗi: %s\n' "${codes[1]}" >&2
fi
```

### 9.2. Do Not Ignore Early Consumer Termination

In `producer | head -n 1`, `head` only needs one line and may **close the read end**. On Unix, a producer continuing to write can receive `SIGPIPE`/`EPIPE`; Bash/Linux often represents `SIGPIPE` as code `141` when a process is terminated by signal 13.

Such a pipeline may have **already achieved its business goal** even though `pipefail` returns non-zero. Yet you must not conclude that all broken-pipe errors are benign: a consumer can also close early **due to a real error**. Inspect **each status and the data objective**.

## 10. `set -e` Does Not Replace Saving Exit Codes

In Bash, `set -e` (*errexit*) is meant to make the shell exit in certain command-failure situations. However, its behavior has **many contextual exceptions**: `if` conditions, `while` conditions, `&&`/`||` lists, pipeline elements, functions, and subshells.

```bash
# Run in a subshell so the main terminal is unaffected
(
  set -e
  false
  printf 'Dòng này thường không được chạy\n'
)
```

If `false` terminates the subshell, you **have no opportunity** to run `status=$?` right after `false` **inside** the subshell. That is why a script must decide upfront **which commands are allowed to fail and must be handled**, instead of hoping `set -e` covers everything.

Suitable pattern in a script with `set -e`:

```bash
(
  set -e

  if false; then
    printf 'Thành công\n'
  else
    status=$?
    printf 'Lỗi đã được xử lý: %s\n' "$status" >&2
  fi

  printf 'Script vẫn tiếp tục theo chính sách đã chọn\n'
)
```

Putting the command inside an `if` condition allows **deliberate status handling**. Avoid treating `set -e` as a guarantee that "any non-zero code will definitely exit the script"; shell syntax and versions can create exceptions.

### 10.1. `set -e` Combined with `pipefail`

If both are enabled:

```bash
set -e
set -o pipefail
```

a failure in a middle pipeline stage **can cause the pipeline to return non-zero**, thereby causing the script to exit in contexts governed by `errexit`. However, some commands like `grep -q` return `1` when no data is found—not necessarily a system error.

When you want to handle "no results" separately, use `if`, `case`, or a specific checking branch instead of simply silencing all error checks with `|| true`.

## 11. Traps: Capture Status Before Printing and Cleaning Up

In Bash, you can register a `trap` for when a script is about to exit or encounters certain errors. Upon entering the handler, **save the original status as early as possible**.

Example `EXIT` trap, run only in a subshell:

```bash
(
  on_exit() {
    local original_status=$1
    if (( original_status != 0 )); then
      printf 'Kết thúc với mã %s\n' "$original_status" >&2
    fi
  }

  trap 'on_exit "$?"' EXIT

  exit 7
)
```

The trap receives code `7` by expanding `$?` **as soon as the trap executes**, before calling logging commands inside the function. If you put a `printf` **before** reading `$?` in the trap, the code can become `printf`'s status.

**Note:** Bash's `ERR` trap has complex trigger rules and exceptions tied to `errexit`, function, and pipeline contexts; it is neither a `try/catch`-like mechanism catching all errors nor a mandatory POSIX `sh` feature. When you need to catch the code of a specific command, `if command; then ... else status=$?; ... fi` is usually clearer.

### 11.1. Logging Errors and the Entire Script's Exit Code

If a script must **return the exact original error code** after printing logs:

```bash
#!/usr/bin/env bash

if false; then
  exit 0
else
  status=$?
  printf 'Thao tác thất bại với mã %s\n' "$status" >&2
  exit "$status"
fi
```

The call `exit "$status"` uses the **saved variable**, independent of `printf`'s status. Do not accidentally run `exit $?` right after a log statement because it might return `0`.

## 12. Background Commands: `wait` Then Capture the Code Immediately

A background program may **not have finished yet** when the shell moves on:

```bash
( sleep 0.1; exit 7 ) &
pid=$!
```

`$!` usually holds the PID of the most recent background job per shell rules. **The status of launching in the background** is not the final completion code of the background work. To learn how that job finished, use `wait`:

```bash
(
  ( sleep 0.1; exit 7 ) &
  pid=$!

  if wait "$pid"; then
    printf 'Tiến trình nền thành công\n'
  else
    status=$?
    printf 'Tiến trình nền trả %s\n' "$status"
  fi
)
```

`wait "$pid"` waits for the specific job and returns its status per shell rules. In the `else` branch, the **very first** statement is `status=$?`, because logging can also change the status.

If the process terminates due to a signal, the code may be encoded according to shell-specific rules; do not infer that a number always carries the same meaning across all platforms.

### 12.1. Multiple Background Jobs: Keep Each Result Separately

When there are multiple PIDs, `wait` for the **exact PID** and save the status for each job. Do not run a generic `wait` and guess the code of a particular job if the script protocol requires reporting each task's failure individually.

Calling `wait` multiple times, waiting on a PID no longer tracked as a shell job, or job-control operations can alter status details; design a single place responsible for waiting and reporting results.

## 13. PowerShell: `$?` Differs from `$LASTEXITCODE`

In PowerShell, two automatic variables answer **two different questions**:

| Variable | Primary Meaning | When Does It Change? |
| --- | --- | --- |
| **`$?`** | Success/failure status of the **most recent PowerShell command or pipeline** as a Boolean | When an executed command/expression updates status |
| **`$LASTEXITCODE`** | Numeric exit code of the **most recent native program** (and applicable script invocations) | When a native program finishes or a script sets an exit code |

Do not swap these two variables. A succeeding cmdlet can set `$? = $true`, yet it **does not necessarily update `$LASTEXITCODE`**; `$LASTEXITCODE` may still hold the code of a native program invoked **earlier**.

### 13.1. Capturing the Native Code Immediately After the Program Exits

Example on **Windows PowerShell** with `cmd.exe`:

```powershell
& cmd.exe /d /c "exit /b 7"
$nativeStatus = $LASTEXITCODE

Write-Output "Mã native đã lưu: $nativeStatus"
```

Expected result is `7`. It does not depend on whether `Write-Output` succeeds; `$nativeStatus` has already preserved the code of the native program that just ran.

If you need to check Boolean success right after a native command too:

```powershell
& cmd.exe /d /c "exit /b 7"
$commandSucceeded = $?
$nativeStatus = $LASTEXITCODE

Write-Output "Thành công? $commandSucceeded; mã native=$nativeStatus"
```

The assignment `$commandSucceeded = $?` runs **before** the next assignment, so it captures the Boolean right when the native command finishes. Afterward, the native code can still be read from `$LASTEXITCODE`; unlike `$?`, ordinary cmdlets do not automatically overwrite it.

**Do not mistake a non-empty `$LASTEXITCODE` for evidence of the command that just ran.** If the command that just ran was `Get-Item`, `Write-Output`, or a PowerShell function that does not call a native program, that code may be a **stale** result.

### 13.2. For Cmdlets, Use `try/catch` and `-ErrorAction Stop` When Needed

```powershell
try {
    Get-Item -LiteralPath './file-khong-ton-tai.txt' -ErrorAction Stop |
        Out-Null

    'Đã đọc được file'
}
catch {
    "Không đọc được file: $($_.Exception.Message)"
}
```

`try/catch` handles **terminating errors**; many cmdlet errors can be **non-terminating** unless `-ErrorAction Stop` or an equivalent mechanism is used. In these situations, checking only `$LASTEXITCODE` is wrong because PowerShell cmdlets do not necessarily have a native exit code.

### 13.3. A New Command Can Also Change `$?`

```powershell
Get-Item -LiteralPath './file-khong-ton-tai.txt' -ErrorAction SilentlyContinue
$wasSuccessful = $?

Write-Output "Lệnh Get-Item thành công? $wasSuccessful"
```

`$wasSuccessful` holds the Boolean right after `Get-Item`. If you insert `Write-Output`, `Test-Path`, or another command **before the assignment line**, `$?` can reflect the new command.

**Version differences to verify:** Windows PowerShell 5.1 and PowerShell 7+ have differences in how expressions inside `(...)`, `$()`, or `@()` affect `$?`, as well as how native errors are propagated and handled. When you need the exact numeric code of an `.exe`, prefer **`$LASTEXITCODE` captured right after the native call** and test on the actual version.

### 13.4. A Boolean Return Value from a Command Is Not the Success Status

```powershell
$exists = Test-Path -LiteralPath './file-khong-ton-tai.txt'
$succeeded = $?
```

If the file does not exist, `$exists` may be **`False`** while `$succeeded` is still **`True`**: `Test-Path` ran successfully and answered the question "does it exist?". Do not treat a returned Boolean `False` data value as a cmdlet execution error.

## 14. CMD on Windows: `%ERRORLEVEL%` and Variable Expansion Timing

In Command Prompt (`cmd.exe`), command exit/status codes are typically observed via **`ERRORLEVEL`**. A common pattern in `.bat` or `.cmd` files:

```bat
@echo off
cmd /d /c exit /b 7
set "saved=%ERRORLEVEL%"
echo Ma thoat da luu: %saved%
```

`cmd /d /c exit /b 7` simulates a program terminating with code `7`. The line `set "saved=%ERRORLEVEL%"` is placed **immediately after the command to check**, before other commands can change the status. Once saved, `echo` can print the result without losing the value in `saved`.

### 14.1. `if errorlevel N` Is a Threshold Comparison, Not Equality

```bat
if errorlevel 1 echo Trang thai it nhat la 1
```

In CMD, `if errorlevel 1` usually means **status greater than or equal to 1**, not strictly equal to 1. If the status is `7`, the condition is still true.

Therefore, do not use `if errorlevel 1` to assert **"code is strictly equal to 1."** When distinguishing codes, use an appropriate comparison against the saved value and verify the return-code rules of the actual Windows program.

### 14.2. The `%ERRORLEVEL%` Pitfall Inside `(...)` Blocks

CMD typically expands `%VAR%` **when parsing an entire parenthesized block**, before running the statements inside one by one.

```bat
@echo off
(
    cmd /d /c exit /b 7
    echo Co the la gia tri cu: %ERRORLEVEL%
)
```

The `echo` line may display **the status that existed before the block ran**, not status `7` from the command above. This is not a bug specific to `ERRORLEVEL`; it is CMD's variable expansion mechanism.

In batch files, when you need an updated value inside a block, you can use **delayed expansion**:

```bat
@echo off
setlocal EnableDelayedExpansion
(
    cmd /d /c exit /b 7
    set "saved=!ERRORLEVEL!"
    echo Ma vua luu: !saved!
)
endlocal
```

`!ERRORLEVEL!` is expanded at command execution time, allowing you to capture newer statuses inside the block. **Note:** delayed expansion can mangle data containing `!` characters if you process arbitrary user strings; do not enable it unconditionally when the task requires preserving literal data verbatim.

### 14.3. Environments Containing a Variable Named `ERRORLEVEL`

In CMD, `%ERRORLEVEL%` expansion has special dynamic behavior when no environment variable of the same name exists, but **an actual environment variable named `ERRORLEVEL` can shadow** the expected dynamic value. When debugging, check both environment variables and command status; do not assume every `%ERRORLEVEL%` reference reflects the latest result.

`ERRORLEVEL` in CMD and `$LASTEXITCODE` in PowerShell are not the same variable; each shell manages status with its own mechanism.

## 15. Comparison Table: Bash, PowerShell, and CMD

| Task | Bash / POSIX `sh` | PowerShell | CMD |
| --- | --- | --- | --- |
| Most recent status | `$?` (numeric) | `$?` (Boolean) | `ERRORLEVEL` (numeric/status) |
| Native code to preserve | `status=$?` right after command | `$nativeStatus = $LASTEXITCODE` right after native command | `set "saved=%ERRORLEVEL%"` right after command, outside blocks |
| Check success | `if command; then ...` | `try/catch` for terminating errors; `$?` if needed | `if errorlevel ...` using threshold rules |
| Multi-stage pipeline | `PIPESTATUS` in Bash only; `pipefail` shell-dependent | Object/native pipelines have separate mechanisms; no Bash `PIPESTATUS` | No Bash `PIPESTATUS` array |
| Subsequent command/log | Can change `$?` | Can change `$?`; does not necessarily change `$LASTEXITCODE` | Can change status; `%VAR%` may expand early inside blocks |
| Propagate code on script exit | `exit "$status"` | `exit $nativeStatus` when policy requires | `exit /b %saved%` in batch when appropriate |

**General rule:** identify the **status of the right command**, in the **right shell**, and **save it immediately into a separate variable**. Only after saving should you log, measure timing, manipulate temporary files, or make decisions.

## 16. Bash Script Pattern: Preserving Original Errors and Reporting Clearly

The following example intentionally produces an error **without modifying files**. It uses functions to illustrate preserving both the exit code and the cleanup code.

```bash
#!/usr/bin/env bash

run_task() {
  # Illustrate a failing task.
  return 7
}

cleanup_task() {
  # Illustrate a succeeding cleanup.
  return 0
}

main() {
  local task_status=0
  local cleanup_status=0

  if run_task; then
    printf 'Tác vụ thành công\n'
  else
    task_status=$?
    printf 'Tác vụ thất bại, mã %d\n' "$task_status" >&2
  fi

  if cleanup_task; then
    printf 'Cleanup thành công\n'
  else
    cleanup_status=$?
    printf 'Cleanup lỗi, mã %d\n' "$cleanup_status" >&2
  fi

  # Policy of this example: prioritize returning the main task's failure.
  if (( task_status != 0 )); then
    return "$task_status"
  fi
  return "$cleanup_status"
}

if main; then
  printf 'Kết thúc thành công\n'
  exit 0
else
  final_status=$?
  printf 'Script trả mã %d\n' "$final_status" >&2
  exit "$final_status"
fi
```

Expected output:

```text
Tác vụ thất bại, mã 7
Cleanup thành công
Script trả mã 7
```

Error lines are sent to **stderr**, so display order when combining stdout/stderr may depend on the terminal or log collector. The script's final status remains `7` because `main` and the `else` branch **return the saved code**.

**The "prioritize main task error" policy is just one example.** If cleanup also fails and affects system safety, report both errors, potentially selecting a composite code or classifying them separately per the CI/service contract. The goal is **never letting a succeeding `printf` accidentally erase the meaning of the primary error**.

## 17. Common Mistakes When Diagnosing Exit Codes

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `false` failed yet `$?` prints `0` | `printf`, `echo`, or another succeeding command intervened | Assign `status=$?` right after `false` |
| First print of `$?` is `1`, second is `0` | First print command updated status | Save code into a variable, then print multiple times |
| `if ! command; then status=$?` saves `0` | `!` inverted the status | Use `if command; then ... else status=$?; fi` |
| Function has failing command yet returns `0` | Last command in function was a succeeding log | Save code and `return "$status"` |
| `local output=$(cmd)` loses error | `local` builtin's code masked substitution's code | Declare `local output` first, assign and capture `$?` separately |
| `$(...)` failed inside yet outside sees `0` | Last command in substitution succeeded | Check error and `exit` explicitly inside |
| Pipeline early stage fails yet `$? = 0` | Bash took last stage's status | Capture `PIPESTATUS` or enable `pipefail` appropriately |
| `PIPESTATUS` array only has one `0` value | Another command ran before capturing | Copy immediately: `codes=( "${PIPESTATUS[@]}" )` |
| `set -e` stops script before logging | Failing command was in `errexit`-governed context | Put command in an `if` condition with status handling |
| `|| true` turns CI green | Failure was intentionally replaced with success code | Ignore only well-defined cases; report other failures |
| Background job has unclear exit code | Checked launch status only | `wait "$pid"` then capture status |
| PowerShell `$LASTEXITCODE` still holds old code | Last command was a cmdlet, not a native executable | Use `$?`/`try-catch` depending on command type |
| PowerShell `$?` changed after logging | Logging command became the most recent command | Capture `$wasSuccessful = $?` immediately |
| CMD `%ERRORLEVEL%` inside `(...)` is stale | `%...%` expanded when block was parsed | Use delayed expansion in the right context |
| `if errorlevel 1` mistaken for exact equality 1 | CMD compares **greater than or equal to** | Check saved code directly if needed |
| Message on stderr yet code `0` | Tool treats it as a warning | Read CLI contract; do not infer from stderr alone |
| No stdout yet non-zero code | Command can fail without printing data | Check code and stderr independently |

### 17.1. Six-Step Debugging Process

1. **Identify the exact command** being checked: builtin, function, pipeline, native command, or cmdlet.
2. **Capture the status immediately**: `$?` in Bash, `PIPESTATUS` after a Bash pipeline, `$LASTEXITCODE` after native PowerShell, `ERRORLEVEL` in CMD.
3. **Log the command name and timestamp** along with the saved code, without logging secrets in arguments or environment.
4. **Distinguish business states from execution errors**: "not found" is sometimes a valid result.
5. **Inspect stdout, stderr, output data**, and execution conditions; do not use exit code as the sole signal.
6. **Return the contracted code** after cleanup/logging, and test at least one success case, one expected failure, and one unexpected failure.

## 18. Practice Exercises and Solutions

### Exercise 1 — Which Command Produced the Printed Code?

```bash
false
echo 'debug'
printf 'rc=%s\n' "$?"
```

**Question:** Does the last line usually print `rc=0` or `rc=1`?

**Answer:** Usually `rc=0`, because `echo` just succeeded. To print `false`'s code, do `status=$?` immediately before `echo`.

### Exercise 2 — Saving Properly and Reusing Multiple Times

```bash
false
status=$?
printf 'Lần 1: %s\n' "$status"
printf 'Lần 2: %s\n' "$status"
```

**Answer:** Both prints output `1` because `status` preserved the value. Meanwhile, `$?` is updated after each `printf` command.

### Exercise 3 — Negation Loses the Original Code

```bash
if ! false; then
  status=$?
  printf '%s\n' "$status"
fi
```

**Answer:** Usually prints `0` because `! false` succeeded. Use the `else` branch of `if false; then ... else status=$?; fi` to capture code `1`.

### Exercise 4 — A Function Reporting False Success

```bash
task() {
  false
  printf 'Đã chạy\n'
}

task
printf '%s\n' "$?"
```

**Answer:** Usually prints `0` because the function returns the status of the final `printf` command. Save `false`'s code and `return "$status"` if policy requires reporting the original error.

### Exercise 5 — Command Substitution Masking Failure

```bash
result=$(false; printf 'fallback\n')
status=$?
```

**Question:** Why is `status` usually `0`?

**Answer:** Command substitution ends with a succeeding `printf`. To propagate inner failures outside, handle the error and return an explicit code right inside the substitution.

### Exercise 6 — `local` and Command Substitution

```bash
check() {
  local value=$(false)
  printf 'status=%s\n' "$?"
}
```

**Answer:** Usually prints `status=0` because the `local` builtin succeeded. Split into `local value; value=$(false); status=$?` and check the `status` variable.

### Exercise 7 — Pipelines and `PIPESTATUS`

```bash
false | true | true
codes=( "${PIPESTATUS[@]}" )
printf '%s\n' "${codes[*]}"
```

**Answer:** Usually `1 0 0`. If you insert `echo debug` before assigning `codes`, the result no longer holds the three statuses of the original pipeline.

### Exercise 8 — What Does Adding `pipefail` Do?

```bash
(
  set -o pipefail
  false | true
  status=$?
  printf '%s\n' "$status"
)
```

**Answer:** Usually prints `1`. Without `pipefail`, the pipeline usually returns `0` from the final `true`.

### Exercise 9 — Background Commands and `wait`

```bash
(
  ( sleep 0.1; exit 7 ) &
  pid=$!
  wait "$pid"
  status=$?
  printf 'Mã=%s\n' "$status"
)
```

**Answer:** Usually prints `Mã=7`. Status must be captured **after `wait`**, not just after launching the background command.

### Exercise 10 — PowerShell: Capturing Native Codes

```powershell
& cmd.exe /d /c "exit /b 5"
$saved = $LASTEXITCODE
Write-Output "Mã=$saved"
```

**Answer:** On Windows with `cmd.exe`, typically prints `Mã=5`. `$saved` preserves the code even when subsequent print commands have their own PowerShell status.

### Exercise 11 — Boolean Data vs. Cmdlet Errors

```powershell
$exists = Test-Path -LiteralPath './chua-co-file.txt'
$ok = $?
```

**Answer:** A missing file makes `$exists = False` yet `$ok = True`, because the cmdlet succeeded in checking. The returned Boolean is **data**, not an exit code.

### Exercise 12 — CMD: Codes Inside a Block

```bat
@echo off
(
    cmd /d /c exit /b 7
    echo %ERRORLEVEL%
)
```

**Question:** Why might this not print `7`?

**Answer:** `%ERRORLEVEL%` inside a block is typically expanded **when parsing the entire block**, before `cmd /d /c exit /b 7` runs. In batch scripts, use `setlocal EnableDelayedExpansion`, read `!ERRORLEVEL!` at execution time, and watch out for data containing `!`.

### Exercise 13 — Is `grep` Not Matching a System Error?

```bash
printf '%s\n' 'INFO api ready' | grep -F 'ERROR'
status=$?
```

**Answer:** Usually `status=1` means "no matching lines," **not an I/O error**. The script must decide whether that is acceptable rather than always converting it to a system alert.

### Exercise 14 — Does Cleanup Mask the Primary Error?

```bash
false
printf 'dọn dẹp xong\n'
exit $?
```

**Answer:** The script usually exits with `0` because `printf` succeeded; `false`'s error was masked. Fix with `false; original=$?; printf 'dọn dẹp xong\n'; exit "$original"` in this illustrative scenario, and manage cleanup errors separately when cleanup is a real operation.

## 19. Takeaways

- **`$?` in Bash/POSIX `sh` is the most recent status**, not an error history. `printf`, `echo`, `test`, assignments, or new function calls can alter the status; **save `status=$?` immediately**.
- **`if command; then ... else status=$?; fi`** handles errors at the right time; using `!` inverts the status so you cannot read the original code via `$?` inside the `then` branch.
- **Functions and command substitution** usually reflect the last command's status; avoid `local result=$(command)` when you need to preserve the command substitution's code. Explicitly `return`/`exit` the saved code.
- **Bash pipelines:** `$?` defaults to the last command; copy **`PIPESTATUS` immediately after the pipeline**, or use `pipefail` when error policy requires it. Do not insert debug commands before reading.
- **`set -e`, traps, cleanup, and `wait`** do not replace explicit status management; distinguish task failures, cleanup failures, and background process statuses.
- **PowerShell:** capture `$LASTEXITCODE` after native commands; `$?` is the Boolean status of the most recent PowerShell command. **CMD:** capture `ERRORLEVEL` promptly and remember `%...%` can expand early inside `(...)` blocks.
- Exit codes, stdout/stderr, and business outcomes are **distinct signals**. Test success, no-data, and real-failure branches to avoid false positives in scripts and CI.
