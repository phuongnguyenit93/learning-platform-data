# `while` and `until` Loops

When writing shell scripts, many tasks do not have a fixed iteration count upfront: reading a file line by line, waiting for a service to become ready, iterating over remaining backlog items, or retrying a step that may fail transiently. The **`while`** and **`until`** constructs describe such workflows. They share nearly identical syntax yet have **opposite stopping-condition polarity**; more importantly, in Bash and POSIX shells, their condition is the **exit status of a command or command list**, not necessarily a Boolean value as in many other languages.

This lesson belongs to the **Conditions and Loops** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to master the syntax and mechanics of `while`/`until`, controlling loops and exit codes, safely reading stdin/files/pipes, handling paths and quoting, bounding retries to avoid infinite loops, and understanding differences among Bash, PowerShell, and Windows CMD for task automation.

## 1. Quick Comparison of `while` and `until`

- **`while condition; do ...; done`**: loops **while the condition succeeds** (status `0`).
- **`until condition; do ...; done`**: loops **while the condition has not yet succeeded** (**non-zero** status).
- Both **evaluate the condition before every iteration**, including before the first iteration. Thus the loop body can run **zero times**.
- `condition` can be a command, `test` builtin, function, or **command list**, not merely an arithmetic expression.
- `do` starts the body, and `done` ends the loop.

```mermaid
flowchart TD
    A["Start"] --> B["Run condition and receive exit status"]
    B --> C{"while: status = 0?<br/>until: status != 0?"}
    C -->|"Yes"| D["Run loop body"]
    D --> B
    C -->|"No"| E["End loop"]
```

| Question | `while` | `until` |
| --- | --- | --- |
| When does the body run? | When condition status equals `0`. | When condition status is non-zero. |
| When does it stop? | When condition returns non-zero. | When condition returns `0`. |
| When is it most natural? | "While data remains / condition still holds". | "Keep trying until desired state is reached". |
| Can the body run `0` times? | Yes. | Yes. |
| Bash or POSIX syntax? | Available in Bash and POSIX shell. | Available in Bash and POSIX shell. |

**Remember the shell rule:** `0` means **success/true** in conditional contexts. Non-zero means **unsuccessful/false**, though by itself it does not tell you whether the condition was simply "not yet met" or "the program hit a fatal error".

## 2. Standard Shell Syntax

Multi-line syntax:

```bash
while command_or_test; do
  # Commands to repeat
  :
done
```

Syntax for `until`:

```bash
until command_or_test; do
  # Commands to repeat
  :
done
```

`:` is a shell builtin that returns success status, often used as a no-op body in examples. When written on one line, separate components with `;` or newlines:

```bash
while test 1 -eq 0; do printf 'never\n'; done
until test 1 -eq 1; do printf 'never\n'; done
```

In both examples, the stopping condition triggers before the first iteration, so no `never` line is printed.

### 2.1. The Condition Can Be an Entire Command List

Example:

```bash
while
  printf 'Check...\n'
  test -f './ready.flag'
do
  printf 'File ready.flag exists\n'
  break
done
```

A command list in the condition slot uses the **status of the last command in the list** to decide whether to enter the body. `printf` succeeding does not make the condition succeed if the following `test -f` fails. Note that `ready.flag` in the example is an illustrative path only; no file needs to be created.

**Do not write `while $flag`** thinking the shell will interpret the string `"true"` or `"false"` as a Boolean. In Bash, the expanded string can be treated as **the name of a program** to execute. If you only want to compare data, use `test`, `[ ... ]`, `[[ ... ]]`, or an appropriate arithmetic comparison.

## 3. `while` Loops with a Bounded Counter

Start with an example that does not read or write files:

```bash
count=1

while (( count <= 5 )); do
  printf 'Turn %s\n' "$count"
  count=$((count + 1))
done

printf 'Finished with count=%s\n' "$count"
```

Output:

```text
Turn 1
Turn 2
Turn 3
Turn 4
Turn 5
Finished with count=6
```

Sequence breakdown:

1. Assign `count=1`.
2. `(( count <= 5 ))` returns success because the arithmetic condition is true.
3. Run the body, print the value, and increment `count` by one.
4. Return to check the condition **before the next iteration**.
5. When `count=6`, the comparison is false and the loop terminates.

`(( ... ))` and `$(( ... ))` **differ**:

- `(( expression ))` is a **Bash arithmetic command**, returning status `0` if the expression value is non-zero, and `1` otherwise.
- `$(( expression ))` is **arithmetic expansion**, producing a value to assign or pass as data.

Therefore `count=$((count + 1))` is an easy-to-control counter increment pattern.

### 3.1. POSIX `sh`-Compatible Syntax

POSIX `sh` does not have Bash's `(( ... ))` command syntax, yet it has `test`/`[ ... ]` and arithmetic expansion `$(( ... ))`:

```sh
count=1

while [ "$count" -le 5 ]; do
  printf 'Turn %s\n' "$count"
  count=$((count + 1))
done
```

Because `[` is a command, **spaces are required** after `[` and before `]`. `-le` is the integer comparison operator (*less than or equal*). In simple shell contexts, quoting `"$count"` keeps a single argument after variable expansion.

Do not copy `[[ ... ]]`, Bash arrays, `read -d`, or `(( ... ))` verbatim into a script declaring `#!/bin/sh` without verifying the target shell.

### 3.2. String Conditions and Numeric Conditions Are Not the Same

In Bash:

```bash
value='10'

if [[ $value == 10 ]]; then
  printf 'Equals string "10"\n'
fi

if [[ $value =~ ^[0-9]+$ ]] && (( value > 5 )); then
  printf 'Is a digit string and numerically greater than 5\n'
fi
```

`[[ $value == 10 ]]` is a string comparison; `(( value > 5 ))` is an arithmetic comparison. For user input, **validate numeric format before passing to arithmetic**, because invalid syntax or overly large numbers can cause errors or misinterpretation. A string containing `*` in data should also not be treated as an unintended glob pattern.

## 4. `until`: Work Until a Condition Succeeds

`until` is especially suited to express: **"keep taking the next step while the goal is not yet achieved"**.

Example simulating a job becoming ready after three turns, without network or files:

```bash
attempt=0

ready() {
  (( attempt >= 3 ))
}

until ready; do
  attempt=$((attempt + 1))
  printf 'Not ready yet: attempt %s\n' "$attempt"
done

printf 'Ready after %s attempts\n' "$attempt"
```

On the first checks, `ready` returns `1` (not yet reached), so the **`until` body runs**. When `attempt=3`, the function returns `0`, and `until` stops.

An equivalent way with `while`:

```bash
attempt=0

while ! (( attempt >= 3 )); do
  attempt=$((attempt + 1))
done
```

Equivalence here refers to the **body-entry condition**, not a rule that authors should replace every `until` with `while ! ...`. Pick the construct that states intent most clearly.

### 4.1. `until` Does Not Automatically Cap Attempt Count

The following snippet risks running forever:

```bash
# DO NOT RUN when you do not know whether the condition can ever succeed
until some_service_is_ready; do
  sleep 1
done
```

If the command name does not exist or the service never becomes ready, the condition can return non-zero indefinitely. The loop continues forever, wasting time and resources.

When retrying a real task, set an **iteration limit or deadline**, along with an error-classification policy before retrying. For demanding requirements, also add a timeout to the **check command itself**: an outer loop deadline does not interrupt a hung call if that call has no timeout of its own.

## 5. Crucial Difference: Non-Success Status May Be an Error

With `until command`, any non-zero code causes the body to run. Yet for the target program, not every code means "not ready yet, safe to retry".

For instance, a connectivity check command might return:

- `0`: ready.
- `1`: not ready yet, can retry.
- `2`: invalid configuration; retrying is pointless.
- `127`: shell could not find the command.

These codes are an **illustrative contract** for `check_ready`, not a universal rule for every tool. If you merely write `until check_ready; do sleep 1; done`, a configuration error or missing command can also lead to an infinite loop.

### 5.1. `until` Example with Exit Code Classification and Maximum Attempts

Bash template:

```bash
#!/usr/bin/env bash

max_attempts=5
attempt=1

until check_ready; do
  status=$?

  case $status in
    1)
      printf 'Not ready yet (attempt %s/%s)\n' \
        "$attempt" "$max_attempts" >&2
      ;;
    *)
      printf 'Non-retryable error: %s\n' "$status" >&2
      exit "$status"
      ;;
  esac

  if (( attempt >= max_attempts )); then
    printf 'Exhausted retry attempts\n' >&2
    exit 1
  fi

  sleep 1
  attempt=$((attempt + 1))
done

printf 'Check ready succeeded\n'
```

**`check_ready` is a placeholder name**; replace it with a real program/function adhering to the described status contract. Do not run the example verbatim without defining `check_ready`: in Bash, a missing command may return `127` and enter the non-retryable error branch.

Note there may be `max_attempts` checks, yet only `max_attempts - 1` wait intervals before the loop stops or succeeds; do not sleep again after the final attempt is spent. Whether `sleep 1` itself succeeds should also be considered in strict jobs; never assume every auxiliary command is infallible.

### 5.2. `!` Inverts Status and Can Discard the Original Code

In Bash:

```bash
if ! check_ready; then
  printf 'Status was inverted: %s\n' "$?"
fi
```

In this branch, `$?` is the status **after `!` inverted the result**, typically `0`, rather than the original error code of `check_ready`.

`until check_ready; do status=$?; ...; done` is convenient when you want to capture the **original status of the failed check** right at the start of the body. Another option is `if check_ready; then ... else status=$?; ... fi` for explicit control.

## 6. Reading Files Line by Line with `while read`

A typical need: process lines of a log file sequentially without loading the entire file into memory.

```bash
input_file='./events.log'

while IFS= read -r line; do
  printf 'Line: [%s]\n' "$line"
done < "$input_file"
```

Key elements:

- `done < "$input_file"` opens the file as **stdin for the entire loop**.
- `IFS=` prevents `read` from stripping leading/trailing whitespace via field-splitting rules.
- `read -r` preserves backslashes instead of treating them as escapes.
- `line` is the Bash variable holding the line just read, excluding the trailing newline.
- `"$line"` keeps the entire value as **one argument**, even if it contains spaces or `*`.

The example assumes `events.log` exists and is readable. Do not use `for line in $(cat "$input_file")`: command substitution and word splitting will corrupt spaces, tabs, and line boundaries.

### 6.1. EOF Is an *Expected* Non-Zero Status

`read` returns `0` when it reads a complete line up to the delimiter; upon reaching **EOF**, it returns a non-zero status. Inside a `while` condition, this is the normal stopping mechanism, **not an error that makes `set -e` immediately abort the script**.

Input may or may not end with a newline. If the last line **lacks a newline**, `read` can populate `line` while returning false. Common pattern to still process that data:

```bash
while IFS= read -r line || [[ -n $line ]]; do
  printf 'Line: [%s]\n' "$line"
done < "$input_file"
```

The condition after `||` checks whether remaining data was placed into `line`. This pattern is for **line-based text**, not a parser that distinguishes every read error: an I/O error may not be clearly distinguished from EOF.

### 6.2. CRLF Files and Data Containing NUL

For Windows text files using CRLF (`\r\n`), Bash `read -r` usually strips the LF delimiter but **leaves `\r`** at the end of the variable. If data is defined as CRLF text, you may normalize intentionally; however, **do not silently strip `\r`** when that character might be valid data.

For NUL-delimited record streams, line-based `read` is the wrong protocol. Bash provides:

```bash
printf 'A\0B\0' |
  while IFS= read -r -d '' item; do
    printf 'Record=[%s]\n' "$item"
  done
```

In Bash, `-d ''` makes `read` use **NUL** as the record terminator. The Bash variable holds **each record without internal NULs**; it cannot hold a string containing embedded NUL bytes. The `-d` option is Bash-specific, not a feature of every POSIX `sh`.

### 6.3. Do Not Mix stderr into the Data Stream

If a producer emits text or NUL records to the loop's stdin, **do not casually use `2>&1`** to mix error messages into data; the loop may process error lines as normal records.

```bash
# Use when reading stdout data; keep stderr separate
producer |
  while IFS= read -r line; do
    printf 'Data: [%s]\n' "$line"
  done
```

`producer` is a placeholder name. If you want to save error logs, redirect stderr to a separate channel/file. In CI, always separate **data**, **diagnostics**, and **exit codes**.

## 7. File Descriptors and Variable Scope: Why Is `count` Unchanged After a Pipe?

In Bash, pipeline components typically execute in a subshell environment. Consequently, variables updated **inside a loop receiving data from a pipe** may not propagate back to the calling Bash shell.

```bash
count=0

printf 'A\nB\nC\n' |
  while IFS= read -r item; do
    count=$((count + 1))
  done

printf 'Count outside: %s\n' "$count"
```

In Bash under standard pipeline configuration, the outer result is `0`, **not `3`**. Three iterations ran, yet `count` was incremented in the environment of the pipeline loop stage.

There are Bash configuration exceptions such as `lastpipe` under suitable job control settings; therefore **never design portable scripts relying on variables inside a pipeline "happening" to persist**.

### 7.1. Redirect Directly from a File to Keep Variables

```bash
count=0

while IFS= read -r item; do
  count=$((count + 1))
done < "$input_file"

printf 'Count: %s\n' "$count"
```

The `while` loop is not a pipe consumer, so it runs in the normal current shell environment of the script; `count` is updated and stays available afterward.

### 7.2. Bash Process Substitution: Keeps Variables, Requires Source Error Handling

If data comes from a producer:

```bash
count=0

while IFS= read -r item; do
  count=$((count + 1))
done < <(printf 'A\nB\nC\n')

printf 'Count: %s\n' "$count"
```

`<(...)` is **Bash process substitution**. The loop runs in the calling Bash shell, so `count` becomes `3`. However, **the producer's status inside process substitution does not automatically become the loop's status**. When the producer can fail, you need a separate way to collect its status or a different design.

Do not conclude that all data was generated cleanly just because the loop finished and `count` is positive.

### 7.3. Watch Out for Pipeline Exit Status

Bash by default returns the status of the **last command in a pipeline**. If you write:

```bash
find . -type f -print |
  while IFS= read -r line; do
    printf '%s\n' "$line"
  done
```

`find` can report a directory-traversal error while the trailing loop still succeeds, **masking the source error**.

In Bash, you can consider:

```bash
(
  set -o pipefail

  if find . -type f -print |
     while IFS= read -r line; do
       printf '%s\n' "$line"
     done
  then
    printf 'Pipeline completed\n'
  else
    status=$?
    printf 'Pipeline failed: %s\n' "$status" >&2
  fi
)
```

`pipefail` makes the combined status reflect a failure in an earlier component, though it does not tell you **each individual code** if multiple components fail. To keep individual codes, Bash has `PIPESTATUS`, which must be copied immediately after the pipeline. On POSIX `sh`, never assume `pipefail` or `PIPESTATUS` exists.

For **lists of filenames** that might contain newlines, `find -print`/line-based `read` is the wrong choice. Use `find -print0` paired with `read -d ''`, `xargs -0`, or `find -exec`, depending on the shell and supported tools.

## 8. `break`, `continue`, and Nested Loops

Two important builtins:

- **`break`**: terminates the current loop before its natural stopping condition.
- **`continue`**: skips the rest of the body for this iteration and returns to the condition check before the next iteration.

Bounded example:

```bash
number=0

while (( number < 8 )); do
  number=$((number + 1))

  if (( number == 3 )); then
    continue
  fi

  if (( number == 6 )); then
    break
  fi

  printf 'Value=%s\n' "$number"
done
```

Output: `1`, `2`, `4`, `5`. At `3`, `continue` skips printing; at `6`, `break` ends immediately.

**Danger sign:** if the counter increment is placed **after** a `continue` statement, iterations hitting the `continue` branch may never advance the counter and loop forever. Ensure variables governing the stopping condition are updated on every necessary branch.

### 8.1. `break 2` and `continue 2`

Bash and many POSIX-style shells support a nesting-level argument for `break`/`continue`; details when exceeding the actual loop nesting count depend on the shell.

```bash
for group in A B; do
  index=1

  while (( index <= 4 )); do
    if [[ $group == B && $index -eq 2 ]]; then
      break 2
    fi

    printf '%s-%s\n' "$group" "$index"
    index=$((index + 1))
  done
done
```

`break 2` terminates **both the inner `while` loop and the outer `for` loop**. With `continue 2`, control jumps to the next iteration of the outer loop instead of merely restarting the current `while`.

Do not use `break 2` in complex code where readers cannot clearly see two loop levels. For multi-branch logic, a function returning an explicit status is often easier to maintain.

## 9. `while true`, `until false`, and Long-Running Loops

Both patterns below create infinite loops unless there is a `break`, `return`, `exit`, signal, or other exit condition in the body:

```bash
while true; do
  # Repeated work
  break
done

until false; do
  # Repeated work
  break
done
```

In Bash/POSIX shell, `true` returns `0` and `false` returns non-zero. Thus both `while true` and `until false` enter the body every time. The statements above `break` immediately so the examples do not loop forever.

### 9.1. Service Loops Need Exit Conditions and Signal Handling

A long-running worker should define:

1. **Completion condition**: out of data, enough attempts, stop request received, or deadline.
2. **Idle interval when no work exists**: avoid busy loops burning CPU.
3. **Timeout for inner operations**: an outer deadline does not protect against a child command hanging forever.
4. **Closing file descriptors/connections**: resources opened per iteration must be released promptly.
5. **Error policy**: transient errors can retry, configuration errors must exit, business errors may be logged for later handling.
6. **Final outcome**: return an appropriate exit code for CI, service manager, or calling script.

Example of polling with a **loop cap**, without calling external services:

```bash
attempt=0
max_attempts=4

while (( attempt < max_attempts )); do
  attempt=$((attempt + 1))
  printf 'Polling turn %s/%s\n' "$attempt" "$max_attempts"

  if (( attempt == 3 )); then
    printf 'Simulated condition reached\n'
    break
  fi
done

if (( attempt >= max_attempts )); then
  printf 'No success after attempts\n' >&2
fi
```

When a real application polls over a network, cap total time, connection timeouts, and request rates so you do not overload the service.

### 9.2. `sleep` and Task Cancellation

```bash
while condition; do
  work
  sleep 1
done
```

This is a structural template only, **not directly runnable code** while `condition`/`work` are undefined. `sleep` throttles loop frequency; it does **not** solve a hung `work` call that never returns. Furthermore, scripts receiving `SIGINT`/`SIGTERM` may need cleanup before exiting, yet a `trap` cannot run on `SIGKILL`.

Do not include sensitive data in debug messages of a long-running loop; repeated logs can accidentally leak secret tokens/paths and quickly fill disk space.

## 10. `set -e` Does Not Replace Error Handling Inside Loops

In Bash, `set -e` (*errexit*) has **context-dependent exceptions**. Commands used as conditions for `while`/`until` **do not cause the shell to exit immediately on a non-zero status**. Without this exception, `while read` could not stop naturally at EOF and `until` could not use non-zero to mean "not yet achieved".

Example:

```bash
bash -c '
  set -e
  attempt=0

  until (( attempt >= 2 )); do
    attempt=$((attempt + 1))
    printf "Attempt=%s\n" "$attempt"
  done

  printf "Finished\n"
'
```

On the first two checks, the arithmetic condition returns `1`, yet the loop runs validly. This is not `set -e` failing; conditions are **intentionally exempted**.

### 10.1. A Failing Command in the Loop Body Can Exit the Script

```bash
bash -c '
  set -e
  count=0

  while (( count < 2 )); do
    count=$((count + 1))
    false
    printf "Unreachable\n"
  done
'
```

`false` is a simple command in the **body**, not in the controlling condition. The child Bash typically exits before `printf`.

However, if an entire function containing a loop is called inside `if`, `&&`, or an **`errexit`-exempt context**, failing commands inside the function might **not abort** the way they do when the function is called standalone. Therefore, at steps that must succeed, check the code immediately with `if command; then ... else status=$?; ... fi`.

### 10.2. Pitfall with `((counter++))`

In Bash, the arithmetic command `(( expression ))` returns status `1` if the **expression value is `0`**, even when no math error occurred.

```bash
bash -c '
  set -e
  counter=0

  while (( counter < 3 )); do
    ((counter++))
    printf "Counter=%s\n" "$counter"
  done
'
```

On the first iteration, `((counter++))` increments `counter` from `0` to `1`, yet **the expression's value is the old `0`**, so the command status is `1`. When placed in a loop body under `set -e`, it can exit the script unexpectedly.

More predictable increment style:

```bash
counter=$((counter + 1))
```

If you intentionally use `(( ... ))` as a `while`/`if` condition, status `1` is the **semantically right** Boolean signal. If the intent is merely updating a variable, avoid depending on the exit status of postfix increment.

### 10.3. `while` Does Not Automatically Reflect Every Body Error

Bash/POSIX shell defines the exit status of a `while`/`until` loop as typically the **status of the last command executed in the body during the final executed iteration**, or `0` if the body never executed. The final condition failing to terminate `while` **does not automatically make the whole loop return non-zero**.

```bash
while false; do
  printf 'Never\n'
done

printf 'Loop status: %s\n' "$?"
```

`while` did not execute its body, so the loop status is `0` in normal cases. **Do not rely on `$?` after the whole loop to verify that every check or read succeeded**.

If each iteration runs a program that can fail, handle the status immediately on that iteration, accumulate errors separately, or stop with a specific code per contract.

## 11. Using `while`/`until` for Safe Retries

An operation failing does not mean it is safe to retry: re-running a data-write, payment, order, or deployment command can create **duplicate side effects**. Distinguish:

- **Retrying a status check** (*polling*): usually low-impact if the check API is read-only.
- **Retrying an action** (*retry*): requires knowing whether the action is *idempotent* or protected by locking/idempotency keys.
- **Do not retry permanent errors**: bad arguments, missing permissions, missing executable, or invalid configuration.
- **Rate limiting**: backoff, timeouts, and maximum attempt caps let systems recover without overloading them.

### 11.1. Retry Pattern with Clearer Error Codes Than Bare `until`

This is an **architectural template**, where `probe_service` is a hypothetical program returning `0` (ready), `1` (not ready yet), and other codes (non-retryable errors):

```bash
attempt=1
max_attempts=4
succeeded=false

while (( attempt <= max_attempts )); do
  if probe_service; then
    succeeded=true
    break
  else
    status=$?
    if (( status != 1 )); then
      printf 'Probe error: %s\n' "$status" >&2
      exit "$status"
    fi
  fi

  if (( attempt == max_attempts )); then
    break
  fi

  sleep 1
  attempt=$((attempt + 1))
done

if [[ $succeeded != true ]]; then
  printf 'Service not ready after %s attempts\n' "$max_attempts" >&2
  exit 1
fi

printf 'Service ready\n'
```

Note that `probe_service` is not a builtin. For real use, replace it with a verified command and inspect its **exit code contract**. The key point is that every attempt must distinguish **retryable not-ready** from **fatal error requiring immediate stop**.

### 11.2. Deadlines and Wall-Clock Time

Attempt counts do not equal maximum elapsed time. A single check can take many seconds or hang. To enforce real time bounds:

1. Apply a timeout **per individual call** using the program's tool/API.
2. Track the **deadline** of the overall workflow using a suitable clock.
3. Stop issuing new requests after the deadline.
4. If child processes were launched, manage stopping/reaping resources with appropriate permissions and OS mechanisms.

Do not rely on `date` or simple timestamp string comparisons as exact proof across systems when system clocks can jump; for strict timeouts, monotonic clock APIs and process-management tools are usually more suitable.

## 12. Practical File-Processing Loop: Counting Error Lines

Complete Bash script example that **only reads a text file** and counts lines starting with `ERROR:`. To demonstrate input validation, the script checks argument count and readability before running. The file can still change between checking and opening, so do not treat these checks as a sandbox.

```bash
#!/usr/bin/env bash

usage() {
  printf 'Usage: %s <log-file>\n' "$0" >&2
}

if (( $# != 1 )); then
  usage
  exit 2
fi

log_file=$1

if [[ ! -f $log_file || ! -r $log_file ]]; then
  printf 'Not a readable regular file: %s\n' "$log_file" >&2
  exit 2
fi

line_count=0
error_count=0

if ! exec {log_fd}< "$log_file"; then
  printf 'Cannot open log: %s\n' "$log_file" >&2
  exit 2
fi

while IFS= read -r -u "$log_fd" line || [[ -n $line ]]; do
  line_count=$((line_count + 1))

  case $line in
    ERROR:*)
      error_count=$((error_count + 1))
      ;;
  esac
done

exec {log_fd}<&-

printf 'Lines=%s Errors=%s\n' "$line_count" "$error_count"
```

Notable details:

1. `"$log_file"` is always quoted when used as a path argument so names with spaces stay intact.
2. `exec {log_fd}< "$log_file"` asks Bash to **allocate a descriptor** for reading; it does not write or truncate the file. Close with `exec {log_fd}<&-` after reading.
3. `read -u "$log_fd"` is a **Bash feature**; POSIX `sh` lacks this syntax.
4. `line_count` and `error_count` are updated in the **main shell of the script**, not a pipeline subshell branch.
5. `read -r` + `IFS=` preserves whitespace and backslashes; `|| [[ -n $line ]]` handles a last line lacking a newline.
6. `case $line in ERROR:*)` is a **shell pattern**, not regex; it simply checks the line prefix.
7. `exec {log_fd}<&-` explicitly closes the FD; production code must also handle mid-stream I/O errors and data-completeness checks.
8. `-f` and `-r` are initial checks; they do not prevent file modifications or symlink races before/during reading.

This example is suited for learning syntax, **not an integrity-guaranteed log reader**. If you need reliable detection of mid-stream read errors, encoding handling, or very large files, use a suitable programming language stream API and stronger input validation.

## 13. PowerShell: `while`, `do ... while`, and `do ... until`

PowerShell also has `while`, yet conditions are evaluated under **PowerShell's expression/value semantics**, not by default on command exit status like Bash.

### 13.1. `while` in PowerShell

```powershell
$count = 1

while ($count -le 5) {
    "Turn $count"
    $count++
}
```

The condition `$count -le 5` is a Boolean comparison; the body executes until the expression is false. PowerShell operators such as `-eq`, `-ne`, `-lt`, `-le`, `-gt`, `-ge`, `-and`, and `-or` differ from Bash string/integer test flags.

### 13.2. PowerShell Has `do ... until`, While Bash Has Pre-Checked `until`

```powershell
$count = 0

do {
    $count++
    "Turn $count"
} until ($count -ge 3)
```

PowerShell `do { ... } until (condition)` **runs the body first, checks afterward**, so **at least one iteration** always runs. Bash `until condition; do ...; done` **checks first**, so zero iterations may run.

Comparison table:

| Construct | When is the condition checked? | Condition to continue |
| --- | --- | --- |
| Bash `while condition; do ...; done` | **Before** the body. | Condition status is `0`. |
| Bash `until condition; do ...; done` | **Before** the body. | Condition status is non-zero. |
| PowerShell `while (expr) { ... }` | **Before** the body. | Expression evaluates to true. |
| PowerShell `do { ... } while (expr)` | **After** the body. | Expression evaluates to true. |
| PowerShell `do { ... } until (expr)` | **After** the body. | Expression evaluates to false. |

Therefore, when porting a script from Bash to PowerShell, do not mechanically swap in `until` while ignoring the difference in **when the condition is checked**.

### 13.3. Do Not Use `$LASTEXITCODE` as a Boolean Without Checking Its Meaning

PowerShell invoking a native program by path or call operator `&` sets **`$LASTEXITCODE`**. Value `0` usually means success, yet inside a PowerShell Boolean expression, integer `0` is treated as **false**.

Example:

```powershell
& cmd.exe /d /c 'exit /b 7'
$nativeCode = $LASTEXITCODE

if ($nativeCode -ne 0) {
    "Native command failed: $nativeCode"
}
```

The example targets Windows with `cmd.exe`. The condition **`$nativeCode -ne 0`** clarifies the error-check intent. Do not write `while ($LASTEXITCODE) { ... }` expecting it to mean "continue while native succeeds" like Bash `while command`.

Additionally, PowerShell cmdlets have **terminating** and **non-terminating errors**; not every failure sets `$LASTEXITCODE`. For cmdlets, use `try/catch`, `-ErrorAction Stop`, and check results/exceptions appropriately.

### 13.4. Reading Text Line by Line in PowerShell

PowerShell typically works with **object pipelines**, for example:

```powershell
Get-Content -LiteralPath '.\events.log' |
    ForEach-Object {
        "Line: [$_]"
    }
```

Here `ForEach-Object` processes each string emitted by `Get-Content`; there is no need to mimic Bash `while read` literally if the goal is simply iterating contents.

If you want to use `while` to read a file with a .NET API, manage stream lifetime cleanly:

```powershell
$reader = [System.IO.StreamReader]::new('.\events.log')

try {
    while ($null -ne ($line = $reader.ReadLine())) {
        "Line: [$line]"
    }
}
finally {
    $reader.Dispose()
}
```

`ReadLine()` returns `null` at EOF; an **empty line** is the string `''`, **not** EOF. That is why you check `$null -ne` instead of just `while ($line)`. The example path must exist and be readable; if opening fails, the constructor throws an exception. `try/finally` ensures `Dispose()` is called after successful initialization, even if processing throws a normal error.

## 14. Windows CMD: No Built-in `while`/`until` with Equivalent Syntax

`cmd.exe` does not have a `while`/`until` pair equivalent to Bash. For bounded loops, batch scripts usually use `for /L`; for dynamic conditional looping, **labels and `goto`** can be used, though premature variable expansion bugs are easy to hit.

### 14.1. Using `for /L` When Iteration Count Is Known

In a `.bat` or `.cmd` file:

```bat
@echo off
for /L %%I in (1,1,5) do echo Turn %%I
```

The `(1,1,5)` syntax is `(start, step, end)`. When typed directly at the CMD prompt, **`%I`** is typically used instead of **`%%I`** in batch files.

`for /L` is clear for bounded counters, yet it cannot directly replace a `while` loop waiting for an event that can arrive at any time.

### 14.2. Simulating `while` with Labels and `goto`

Batch example bounded to three turns:

```bat
@echo off
setlocal EnableDelayedExpansion

set /a count=1

:loop
if !count! GTR 3 goto done

echo Turn !count!
set /a count+=1
goto loop

:done
endlocal
```

- `if !count! GTR 3 goto done`: checks the stopping condition.
- `set /a count+=1`: increments the numeric variable.
- `goto loop`: repeats.
- `setlocal EnableDelayedExpansion`: enables reading the updated `!count!` value in loops/blocks where needed.

In CMD, `%VAR%` can be **expanded early** when the parser reads an entire parenthesized block, so you cannot copy Bash's increment pattern verbatim into batch. Also, delayed expansion can corrupt data containing `!`, so this example uses a **numeric counter only**—never apply it blindly to filenames or untrusted data.

### 14.3. Checking Exit Status in Batch

A native program can set `ERRORLEVEL`. In CMD:

```bat
some_program.exe
if errorlevel 1 (
    echo Program failed 1>&2
    exit /b 1
)
```

`some_program.exe` is a placeholder; do not run verbatim without a matching executable. `if errorlevel 1` means **exit code greater than or equal to 1**, not "strictly equal to 1". For granular classification, order conditions carefully and follow appropriate `%ERRORLEVEL%`/delayed-expansion rules.

CMD lacks an `until` mechanism that natively checks command exit codes like Bash; when complex polling is needed, PowerShell or a scripting language with clear process/timeout APIs is usually easier to maintain.

## 15. Real-World Pitfalls with `while`/`until`

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `while condition` when the condition returns `1` to continue | Loop never runs or stops early. | Remember shell **0=true**; use `until` when looping while not yet succeeded. |
| `until command` with no attempt cap | Runs forever when service can never become ready. | Cap attempts/deadline, add per-call timeout, classify errors. |
| Forgetting to increment counter before `continue` | One branch loops forever. | Update state variable on every relevant branch. |
| `((counter++))` under `set -e` | Unexpected exit on old value `0`. | Use `counter=$((counter+1))` for assignment. |
| `while read` without `IFS=`, `-r` | Loses leading/trailing spaces or misparses backslashes. | `while IFS= read -r line`. |
| Last line without newline | Final segment dropped. | `read ... \|\| [[ -n $line ]]` per text contract. |
| `producer \| while ...` when outer variable is needed | Variable updated in subshell does not return to caller. | Use input redirection or an explicit result-collection design. |
| `find -print` read line by line for pathnames | Names containing newlines split into multiple records. | Use NUL-delimited streams or `find -exec` when handling filenames. |
| Looking only at the loop's exit status | Misses producer I/O errors or inner step failures. | Use `pipefail`/`PIPESTATUS`/`if`/`wait` depending on structure. |
| Merging stderr into data | Error lines processed as data records. | Keep stderr separate; route to proper error log. |
| Treating PowerShell like Bash | Wrong stop condition and wrong Boolean type. | Compare explicitly with `-eq`, `-ne`; distinguish `do ... until`. |
| Misusing CMD `%VAR%` inside loop blocks | Reads stale value due to early expansion. | Manage delayed expansion carefully. |
| Not closing resources per iteration | Descriptor/handle leaks, file exhaustion, or deadlocks. | Use proper lifecycle cleanup/`Dispose`/`trap`. |

### 15.1. Pre-CI Loop Checklist

1. **Does the loop check the condition before or after the body?** Bash `while`/`until` checks before; PowerShell `do ...` checks after.
2. **Which status does the condition return when not yet met?** Distinguish expected non-ready codes from fatal errors.
3. **Are both iteration count and time bounded?** An inner command can hang even if the outer loop has a counter.
4. **Do all branches advance progress state?** Check `continue`, `break`, `return`, and error paths.
5. **Can input contain special filenames?** Quote variables and avoid splitting pathnames by newline.
6. **Does logic rely on variables updated inside a pipe?** Check Bash subshell rules.
7. **Could source or child-command status be lost?** Use explicit checks, `pipefail`, `PIPESTATUS`, and `wait` where appropriate.
8. **Are data and stderr kept separate?** Avoid leaking diagnostic text into record streams.
9. **Are non-idempotent actions retried?** Add idempotency keys or deduplication policies.
10. **Is logging sufficient without exposing secrets?** Record attempt, status, and cause; never dump secrets.
11. **Are streams/handles cleaned up?** Loop termination does not automatically close every manually opened resource.
12. **Tested on the exact target shell/runner?** Bash differs from POSIX `sh`, PowerShell, and CMD.

## 16. Practice Exercises

### Exercise A — Predicting a `while` Loop

Run in Bash:

```bash
value=2

while (( value < 6 )); do
  printf '%s\n' "$value"
  value=$((value + 2))
done

printf 'End: %s\n' "$value"
```

Predict the printed values, how many times the body runs, and the final value. Change `< 6` to `<= 6` to observe the difference.

### Exercise B — Rewriting `while` as `until`

Using the example:

```bash
number=0

while (( number < 3 )); do
  number=$((number + 1))
done
```

Rewrite it using `until` so that it has the same iteration count and final result. Why is `until (( number >= 3 ))` appropriate whereas `until (( number < 3 ))` is not?

### Exercise C — Checking Error Codes During Polling

Suppose `probe_service` returns `0` when ready, `1` when not ready yet, and `2` on invalid configuration. Write an `until` loop with at most four checks. On code `2`, **stop immediately**; on code `1`, wait and retry; on success, print a confirmation line. Why is `until probe_service; do sleep 1; done` insufficient for real systems?

### Exercise D — Reading Lines and a Final Line Without a Newline

Suppose a file has three lines and the third line does not end with a newline. Compare:

```bash
while IFS= read -r line; do
  printf '[%s]\n' "$line"
done < "$file"
```

with:

```bash
while IFS= read -r line || [[ -n $line ]]; do
  printf '[%s]\n' "$line"
done < "$file"
```

Explain why the second snippet processes the third line. If the data contains NUL bytes or the file has CRLF endings, what else must be considered?

### Exercise E — Variables Outside a Pipeline

```bash
count=0
printf 'a\nb\nc\n' |
  while IFS= read -r line; do
    count=$((count + 1))
  done

printf 'Count=%s\n' "$count"
```

Predict the result in Bash under standard pipeline settings. Convert the example to **input redirection** or **process substitution** to keep `count` in the caller. If using process substitution, are producer errors reported automatically?

### Exercise F — `break` and `continue`

```bash
n=0

while (( n < 7 )); do
  n=$((n + 1))

  if (( n == 2 )); then
    continue
  fi

  if (( n == 5 )); then
    break
  fi

  printf 'N=%s\n' "$n"
done
```

Predict the lines printed. If you move `n=$((n + 1))` to the end of the body **after** the `continue` statements, why can an infinite loop occur?

### Exercise G — `set -e` and Counter Increments

```bash
bash -c '
  set -e
  n=0

  while (( n < 3 )); do
    ((n++))
    printf "n=%s\n" "$n"
  done
'
```

Explain why the child Bash can stop on the very first iteration even though `n` incremented. Fix it with arithmetic assignment and distinguish the status of a `while` condition from the status of a command inside the body.

### Exercise H — PowerShell `while` and `do ... until`

Predict the execution counts:

```powershell
$count = 5
while ($count -lt 3) {
    'while body'
}

do {
    'do-until body'
} until ($count -ge 3)
```

Why does PowerShell `do ... until` run once while Bash `until (( count >= 3 )); do ...; done` may run zero times? If a native command returns `$LASTEXITCODE = 0`, which PowerShell condition checks success accurately?

### Exercise I — CMD and Delayed Expansion

In a batch file:

```bat
@echo off
setlocal EnableDelayedExpansion
set /a n=1

:loop
if !n! GTR 3 goto done
echo !n!
set /a n+=1
goto loop

:done
endlocal
```

Predict the output. Compare with `for /L %%I in (1,1,3) do echo %%I`. Why should delayed expansion not be used blindly on arbitrary filename data containing `!` without understanding the parser?

### Exercise J — Designing a Safe Log-Checking Worker

You need to accept a log file via argv and count lines starting with `ERROR:`, without dropping a final line lacking a newline. Design a Bash script that:

- Checks `$#`, path, and read permission before opening.
- Iterates with `while IFS= read -r line || [[ -n $line ]]`.
- Increments with `count=$((count + 1))`, avoiding postfix increment that trips `set -e`.
- Uses an explicit exit code when the file cannot be opened.
- Avoids `cat | while` when the count must remain in the calling shell.

Then explain limitations regarding I/O errors, symlinks, and files changing during processing. If the task is changed to iterating **pathnames**, why must NUL-delimited streams or proper path APIs be used instead of splitting on newlines?

**Expected outcome:** learners use `while`/`until` properly according to **command exit status**, distinguish stopping conditions from real errors, handle files/pipes with proper quoting, preserve variable state and exit codes when needed, cap retries and avoid infinite loops, and translate the concepts to PowerShell and CMD without confusing semantics.
