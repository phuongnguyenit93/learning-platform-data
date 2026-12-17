# `break`, `continue`, and Termination Conditions

> **Chapter:** Conditions and Loops
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing script authoring, process control, `PATH` configuration, and distinguishing Bash from PowerShell for safe, testable automation.

When writing shell scripts, loops help process lists of files, read data line by line, retry a task, or wait for a condition to occur. However, a reliable loop requires more than `for`, `while`, or `until` syntax: it must have **clear termination conditions**, know when to **skip an iteration** with `continue`, when to **exit the loop** with `break`, and when an error is severe enough to **terminate a function or script**.

Confusing these actions easily causes subtle bugs. A `continue` placed before a counter-update statement can cause `while` to run forever. A `break` inside nested loops may only exit the inner loop, leaving the rest of the script to keep processing invalid data. A `while read` pipeline may execute in a subshell, leaving an outer counter unchanged. In PowerShell, `break` and `continue` have similar syntax to Bash yet operate on different control mechanisms and objects; in CMD, `for` loops **lack both keywords** in the same way.

This lesson focuses on POSIX `sh` and Bash, then compares PowerShell/CMD, with testable examples, EOF-handling patterns, iteration caps, retries, and exercises with answers.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish terminating **one iteration**, **a loop**, **a function**, and **the entire script**.
2. Use `break` to exit the innermost loop and `continue` to advance to the next iteration.
3. Predict the effect of `break n` and `continue n` in nested POSIX shell loops.
4. Understand termination conditions of `for`, `while`, `until`, and Bash-specific `for ((...))` loops.
5. Avoid infinite loops caused by failing to update condition variables or repeatedly receiving the same data.
6. Distinguish **normal EOF**, **zero records**, **read errors**, **timeouts**, and **cancellation signals**.
7. Read line by line with `IFS= read -r`, handle final lines lacking a newline, and preserve whitespace.
8. Handle loops with pipes, file descriptors, and subshells without losing state.
9. Combine `if`, `case`, `break`, `continue`, `return`, `exit`, and exit codes according to contract.
10. Design retry loops with iteration limits, intervals, and observable error handling.
11. Write equivalent loops using PowerShell `while`, `foreach`, and `for`.
12. Know when `break`/`continue` must be simulated with conditions or `goto` in CMD/batch.

## 2. Four Ways to Alter Control Flow

| Construct | Primary effect | Where execution resumes |
| --- | --- | --- |
| `continue` | Skips the remainder of the **current iteration**. | Next iteration or re-evaluation of the loop condition. |
| `break` | Exits the **targeted loop**. | Statement immediately after the loop. |
| `return N` | Exits the **function** with status `N`. | Call site of the function (sourced scripts have their own rules). |
| `exit N` | Exits the **current shell/script** with status `N`. | Parent process receives the exit code. |

Example illustrating the differences:

```sh
#!/bin/sh

for item in alpha skip stop omega; do
    case $item in
        skip)
            printf 'Skipping %s\n' "$item"
            continue
            ;;
        stop)
            printf 'Stopping loop at %s\n' "$item"
            break
            ;;
    esac
    printf 'Processing %s\n' "$item"
done

printf 'After loop\n'
```

Output:

```text
Processing alpha
Skipping skip
Stopping loop at stop
After loop
```

`omega` is not processed because `break` exited the loop. Yet `After loop` still runs: `break` **does not terminate the script**.

### Decision Flowchart

```mermaid
flowchart TD
    A["Start an iteration"] --> B{"Should this data be skipped?"}
    B -->|Yes| C["continue: advance to next iteration"]
    B -->|No| D{"Stop condition reached?"}
    D -->|Yes| E["break: exit loop"]
    D -->|No| F{"Unrecoverable error?"}
    F -->|Yes| G["return / exit with error code"]
    F -->|No| H["Process data"]
    H --> I["Update state"]
    I --> A
    C --> A
    E --> J["Code after loop"]
```

This diagram is a conceptual model; in `while` or `until`, after `continue` the shell must also **re-evaluate the loop condition** rather than jumping unconditionally into the body.

## 3. `break` in POSIX sh and Bash

`break` is a shell builtin used inside `for`, `while`, or `until` to leave a loop. No labels or parentheses are needed:

```sh
for number in 1 2 3 4 5; do
    if [ "$number" -eq 4 ]; then
        break
    fi

    printf 'Number=%s\n' "$number"
done

printf 'Loop finished\n'
```

Output:

```text
Number=1
Number=2
Number=3
Loop finished
```

When `number=4`, the `if` branch calls `break`. The shell skips all remaining statements in the loop body, **does not iterate `5`**, and runs `Loop finished`.

### When Should You Use `break`?

- The first target has been found and remaining items do not need checking.
- An **intentional stop** record is encountered, such as `STOP`.
- The desired number of results has been collected.
- A long scan must be aborted once a safety limit is reached.
- A task can stop at the loop level, yet the script still needs summary or cleanup steps afterward.

Do not use `break` to express "the script must fail" if steps outside the loop would continue and cause side effects. When an entire task must abort, choose `return N`/`exit N` appropriately and preserve the error code.

## 4. `continue` in POSIX sh and Bash

`continue` stops **the rest of the current iteration**, returning control to the mechanism that selects the next iteration:

```sh
for number in 1 2 3 4 5; do
    if [ "$number" -eq 3 ]; then
        continue
    fi

    printf 'Number=%s\n' "$number"
done
```

Output:

```text
Number=1
Number=2
Number=4
Number=5
```

Unlike `break`, `continue` **does not stop the entire loop** while valid iterations remain.

### Using with Data to Skip

```sh
for status in INFO SKIP WARN ERROR; do
    if [ "$status" = SKIP ]; then
        printf 'Ignored a record\n' >&2
        continue
    fi

    printf 'Processed status: %s\n' "$status"
done
```

`continue` avoids deeply nested `if` branches around the main processing logic. However, ensure all required state updates occur **before** `continue`, especially in `while` loops that manage counters manually.

## 5. `break` vs. `continue`: Per-Iteration View

Given the list `A B C D E`:

| Action at `C` | Processed result | Work after loop |
| --- | --- | --- |
| No control statement | `A B C D E` | Runs normally. |
| `continue` before processing `C` | `A B D E` | Runs normally. |
| `break` before processing `C` | `A B` | Runs immediately after loop. |
| `exit 5` before processing `C` | `A B` | Current script/shell exits with code `5`. |
| `return 5` inside a function wrapping the loop | `A B` | Function returns code `5` to caller. |

Looking only at stdout, `break` and `exit` can emit the same number of processed lines, yet their **control flow and exit codes are completely different**. Callers must rely on exit status and contract rather than inferring outcome from printed text volume.

## 6. `for`: Ends When the List Is Exhausted

POSIX syntax:

```sh
for item in alpha beta gamma; do
    printf '<%s>\n' "$item"
done
```

The loop finishes normally after exhausting the items. If the list is empty, the loop body **runs zero times**.

Characteristics:

1. Values in `for ... in ...` are prepared according to shell expansion rules.
2. Each iteration assigns one value to the loop variable.
3. `continue` moves to the next item.
4. `break` ends list iteration early.

### Iterating Script Arguments

```sh
for argument in "$@"; do
    [ -n "$argument" ] || continue
    printf 'Argument: <%s>\n' "$argument"
done
```

`"$@"` preserves each parameter as a separate value, even when containing spaces. **Do not** write `for argument in $*` when the goal is preserving boundaries.

### Iterating Files with a Glob

```sh
for file in "./logs/"*.log; do
    [ -e "$file" ] || continue

    printf 'File: %s\n' "$file"
done
```

In many POSIX shells, if a glob matches no files, the pattern remains literal; `[ -e "$file" ] || continue` skips that case. It also skips broken symlinks; if broken symlinks must be handled, add an explicit check.

## 7. `while`: Evaluates the Condition Before Every Iteration

POSIX syntax:

```sh
while condition_command; do
    # Work.
done
```

The shell executes `condition_command`. When the condition's status is `0`, the loop body runs; when the condition returns non-zero, the loop terminates.

Example:

```sh
count=0

while [ "$count" -lt 4 ]; do
    printf 'Count=%s\n' "$count"
    count=$((count + 1))
done

printf 'Final count=%s\n' "$count"
```

Output:

```text
Count=0
Count=1
Count=2
Count=3
Final count=4
```

The condition `[ "$count" -lt 4 ]` is evaluated **before each iteration**. The assignment `count=$((count + 1))` advances the variable toward the stopping condition.

### Where Does `continue` in `while` Go?

After `continue`, the shell goes back to evaluate the `while` **condition**; it does not blindly re-enter the loop body without checking.

```sh
count=0

while [ "$count" -lt 5 ]; do
    count=$((count + 1))

    if [ "$count" -eq 3 ]; then
        continue
    fi

    printf '%s\n' "$count"
done
```

Output is `1`, `2`, `4`, `5`. The counter is incremented **before** the `continue` branch, so the loop still progresses toward termination.

## 8. Infinite Loop Trap: `continue` Before Advancing State

Consider the following snippet:

```sh
count=0

while [ "$count" -lt 5 ]; do
    if [ "$count" -eq 2 ]; then
        continue
    fi

    count=$((count + 1))
done
```

When `count=2`, `continue` skips the `count` increment. The condition `2 < 5` stays true forever, and the script can run endlessly.

**Do not run this faulty snippet to test.** This is a logic-bug analysis example, not practice code.

### First Fix: Update Upfront

```sh
count=0

while [ "$count" -lt 5 ]; do
    count=$((count + 1))

    if [ "$count" -eq 2 ]; then
        continue
    fi

    printf 'Processed %s\n' "$count"
done
```

### Second Fix: Ensure Updates on Every Branch

If the update sits at the end of the body, every `continue` branch must update state before jumping. That is easy to miss as code evolves; updating progress at the top of each iteration—or using `for` when the iteration set is known—is usually safer.

### Design Lesson

For every `while` loop, answer clearly:

- **Which variable/state** governs the condition?
- **Which operation** guarantees that state progresses?
- How do `continue`, `break`, error, or `return` branches affect progress?
- If the data source stops changing or a child process hangs, does the loop have an **iteration cap or timeout**?

## 9. `until`: Repeat Until a Condition Succeeds

`until` is POSIX syntax, similar to `while` with inverted interpretation of condition status:

```sh
attempt=0

until [ "$attempt" -ge 3 ]; do
    attempt=$((attempt + 1))
    printf 'Attempt=%s\n' "$attempt"
done
```

Output:

```text
Attempt=1
Attempt=2
Attempt=3
```

`until` runs its body while the condition returns **non-zero**, and exits when the condition succeeds (`0`).

### Comparing `while` and `until`

| Form | When does it keep looping? | Stopping condition |
| --- | --- | --- |
| `while test; do ...; done` | While `test` returns `0`. | When `test` returns non-zero. |
| `until test; do ...; done` | While `test` returns non-zero. | When `test` returns `0`. |

In the shell, `0` is **success status**, not the Boolean "false". Thus `until` reads as "loop **until the condition is achieved**".

`continue` inside `until` also re-checks the termination condition; `break` still exits the loop immediately.

## 10. `while :` and Intentional Loops

`:` is a POSIX command that "does nothing" and normally returns success status. Therefore:

```sh
while :; do
    # Must have a reachable exit path.
    break
done
```

is an infinite loop **in terms of its condition**, yet `break` stops it right away.

A testable example:

```sh
attempt=0
limit=4

while :; do
    attempt=$((attempt + 1))
    printf 'Attempt %s\n' "$attempt"

    if [ "$attempt" -ge "$limit" ]; then
        printf 'Reached iteration limit\n' >&2
        break
    fi
done
```

This prints four attempts and then terminates.

### Never Use Unbounded Polling in Automation

This pattern:

```sh
# Do not use verbatim without a stopping policy:
# while :; do
#     check_condition
# done
```

can burn CPU continuously or overload external systems. For retries and polling, include at least one of these mechanisms:

- Iteration cap.
- Time limit (deadline/timeout).
- Pause interval between attempts.
- Exit path on cancellation signal or job stop.
- Exit path on unrecoverable errors.

## 11. `break` Inside a `case` Inside a Loop

`case` selects branches by value, **not a loop**. Therefore `break` inside `case` belongs to the **innermost enclosing loop**.

```sh
for token in READY COMMENT STOP AFTER; do
    case $token in
        COMMENT)
            continue
            ;;
        STOP)
            break
            ;;
        *)
            printf 'Token=%s\n' "$token"
            ;;
    esac
done

printf 'Finished scanning\n'
```

Output:

```text
Token=READY
Finished scanning
```

Here:

- `continue` in the `COMMENT` branch skips that iteration of `for`.
- `break` in the `STOP` branch exits the `for` loop, **not merely `case`**.
- `;;` ends a `case` branch; it is not like `break`.

Use this pattern when reading control markers like `SKIP`, `STOP`, or `END`, while carefully distinguishing control commands from ordinary data.

## 12. Nested Loops: `break` Exits Only One Level

Example with two loops:

```sh
for region in north south; do
    for server in a b c; do
        if [ "$server" = b ]; then
            break
        fi

        printf '%s/%s\n' "$region" "$server"
    done

    printf 'Finished region=%s\n' "$region"
done
```

Output:

```text
north/a
Finished region=north
south/a
Finished region=south
```

`break` exits only the innermost `for server ...` loop. The outer `region` loop still proceeds to `south`.

### Control-Flow Structure

```mermaid
flowchart TD
    O["Outer loop: region"] --> I["Inner loop: server"]
    I --> C{"server == b?"}
    C -->|No| P["Process server"]
    P --> I
    C -->|Yes: break| A["After inner loop"]
    A --> N["Continue outer loop"]
    N --> O
```

If you want to stop **both loops**, specify the appropriate level or redesign with a flag or `return`.

## 13. `break n`: Exiting Multiple Loop Levels

POSIX shell and Bash support a positive integer argument for `break`:

```sh
break 2
```

Meaning: exit **two enclosing loops** at the command's location.

```sh
for region in north south; do
    for server in a b c; do
        if [ "$region" = north ] && [ "$server" = b ]; then
            printf 'Critical condition found\n' >&2
            break 2
        fi

        printf '%s/%s\n' "$region" "$server"
    done

    printf 'Completed region=%s\n' "$region"
done

printf 'After both loops\n'
```

Output:

```text
north/a
Critical condition found
After both loops
```

`Completed region=north` does not run because `break 2` exited both inner and outer loops.

### Limitations of `break n`

- `n` must be a positive integer valid for the context.
- It only targets **enclosing** loops per shell rules; it cannot jump arbitrarily elsewhere in a script.
- Do not pass an `n` larger than the actual nesting depth and rely on shell-specific behavior.
- When logic is deeply nested, `break 3` or `break 4` harms maintainability; extracting a function and using `return` is often clearer.

## 14. `continue n`: Skipping Remainders and Advancing an Outer Level

`continue 2` inside two nested loops transfers control to the **next iteration of the second-outer loop**, skipping the rest of the inner loop and the rest of the outer loop's current body.

```sh
for batch in A B; do
    printf 'Start batch %s\n' "$batch"

    for item in 1 2 3; do
        if [ "$item" -eq 2 ]; then
            printf 'Skip remaining batch %s\n' "$batch"
            continue 2
        fi

        printf 'Item %s/%s\n' "$batch" "$item"
    done

    printf 'End of batch %s\n' "$batch"
done

printf 'All batches considered\n'
```

Output:

```text
Start batch A
Item A/1
Skip remaining batch A
Start batch B
Item B/1
Skip remaining batch B
All batches considered
```

There is no `Item A/3`, `Item B/3`, or `End of batch ...` because `continue 2` targets the next iteration of the **outer** loop.

### Maintainability Note

When reading `continue 2`, another engineer must count enclosing loops. If loop nesting is refactored, the command's target can silently change. For long business logic, a `process_batch()` function returning an explicit status is often clearer.

## 15. Alternative Pattern: Using a Flag Instead of `break 2`

You do not always need `break n`. A flag variable can state the intent clearly:

```sh
stop_all=0

for region in north south; do
    for server in a b c; do
        if [ "$region" = north ] && [ "$server" = b ]; then
            stop_all=1
            break
        fi

        printf '%s/%s\n' "$region" "$server"
    done

    if [ "$stop_all" -eq 1 ]; then
        break
    fi
done
```

Advantage: the name `stop_all` expresses business intent and makes it easy to add logging or cleanup between levels. Trade-off: an extra state variable and checks placed correctly.

### When to Extract a Function?

If multiple large processing loops share a stopping condition, extracting a function with explicit `return` codes usually simplifies control flow:

```sh
scan_region() {
    region=$1

    for server in a b c; do
        if [ "$server" = b ]; then
            return 1
        fi
        printf '%s/%s\n' "$region" "$server"
    done

    return 0
}
```

However, **code `1` must be defined by the function's contract** (e.g., "blocking condition encountered"), not automatically assumed to be an I/O or system error.

## 16. `break` and `continue` Do Not Replace `exit`/`return`

Consider this scenario: a scan loop finds an unreadable config file.

```sh
for file in "$@"; do
    if [ ! -r "$file" ]; then
        printf 'Cannot read: %s\n' "$file" >&2
        break
    fi

    printf 'Checking: %s\n' "$file"
done

printf 'After scanning\n'
```

`break` exits the loop, yet the script continues to `After scanning` and can exit with status `0` if that last command succeeds. If failing to read a file **must fail the script**, be explicit:

```sh
for file in "$@"; do
    if [ ! -r "$file" ]; then
        printf 'Cannot read: %s\n' "$file" >&2
        exit 3
    fi

    printf 'Checking: %s\n' "$file"
done
```

Inside a reusable function, replace `exit 3` with `return 3` if the caller should decide what comes next. In a script **sourced** into an interactive shell, `exit` can close the user's shell: verify execution context before choosing.

**Summary:** `break` expresses **loop control flow**; `return` and `exit` express the **result contract for the caller**.

## 17. `while read`: Loops Terminated by EOF

A common case is reading a file line by line:

```sh
while IFS= read -r line; do
    printf 'Line=<%s>\n' "$line"
done < 'input.txt'
```

- `IFS=` prevents `read` from stripping leading/trailing whitespace via field splitting.
- `read -r` keeps literal backslashes.
- `< 'input.txt'` attaches the file to stdin for the **entire loop**.
- `read` returns `0` when reading a line per its rules; upon hitting EOF before a line terminator, its status can be non-zero.

### Final Line Without a Newline

A text file may end with `last line` lacking a newline character. With bare `while read`, the last line may not be processed depending on conditions.

Common pattern:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Line=<%s>\n' "$line"
done < 'input.txt'
```

`[ -n "$line" ]` processes remaining data when `read` returns non-zero because the last line lacks a newline. This technique is for **line-oriented text**, not a complete detector distinguishing every I/O error from EOF.

### EOF Is Normal Completion, Not Automatically an Application Error

`read` returning non-zero at EOF is normal so `while` can stop. Do not enable a blanket "exit immediately on any non-zero" policy without understanding loop conditions.

## 18. Combining `read`, `case`, `continue`, and `break`

Suppose input has blank lines, comment lines, and a `STOP` token. Goal:

- Blank/comment lines: skip with `continue`.
- `STOP` line: stop reading with `break`.
- Remaining lines: process.

```sh
while IFS= read -r line || [ -n "$line" ]; do
    case $line in
        '')
            continue
            ;;
        \#*)
            continue
            ;;
        STOP)
            break
            ;;
    esac

    printf 'DATA: <%s>\n' "$line"
done <<'EOF'
# header comment
alpha

beta
STOP
gamma
EOF
```

Output:

```text
DATA: <alpha>
DATA: <beta>
```

Here `\#*` is a shell `case` pattern matching strings starting with `#`. Data is supplied via a here-document with a quoted delimiter so the shell does not expand its content.

**Business consideration:** If real data can legitimately contain a line `STOP` as a value, do not use that bare token as control flow. Use an explicit schema or escaping mechanism for control markers.

## 19. Reading Files in a Pipeline Can Lose Loop Variables

Common pattern:

```sh
count=0

printf 'one\ntwo\n' |
while IFS= read -r line; do
    count=$((count + 1))
done

printf 'Count outside=%s\n' "$count"
```

In many POSIX shells and Bash under standard settings, the `while` loop belongs to a pipeline **subshell**. Thus `count` is updated **in another process**; outside, you may still see `0`.

Do not design portable scripts assuming variables assigned inside a `while` loop after a pipe will persist in the caller shell. Some shells have optimizations/modes for the last pipeline stage, yet that is **not a safe universal assumption**.

### Use Input Redirection for the Loop

```sh
count=0

while IFS= read -r line || [ -n "$line" ]; do
    count=$((count + 1))
done < 'input.txt'

printf 'Count=%s\n' "$count"
```

This normally keeps the loop in the current shell, letting you use `count` afterward.

### Bash Has Process Substitution, Not POSIX

In Bash, you may encounter:

```bash
while IFS= read -r line; do
    printf '%s\n' "$line"
done < <(some_command)
```

This is Bash **process substitution**, not syntax guaranteed to run under `/bin/sh`. It feeds data without putting `while` after a pipe, yet you must still check the producer's status when critical: the loop does not automatically capture errors from the data-generating command.

## 20. A Command in the Loop Body Can Accidentally Consume stdin

In the loop:

```sh
while IFS= read -r line; do
    some_command
done < 'input.txt'
```

`some_command` can **read from the same stdin** as `read`. It can then consume one or more subsequent lines, causing the loop to skip data.

For instance, an interactive program or `cat` without a path argument can read to EOF from the loop's stdin.

### Solution: Dedicate a Separate FD for the Read Loop

```sh
while IFS= read -r line <&3 || [ -n "$line" ]; do
    printf 'Line=<%s>\n' "$line"

    # Commands in the body do not use FD 3 by default,
    # unless they intentionally read from this descriptor.
done 3< 'input.txt'
```

Here:

1. The shell opens the file for reading on FD `3` for the entire loop.
2. Each `read` uses `<&3` to fetch data from FD `3`.
3. Default stdin of other commands in the body is not occupied by that file.
4. When the loop redirection goes out of scope, the temporary descriptor is closed/restored per context.

FD `3` is an example; in larger scripts, manage descriptor numbers to avoid colliding with channels already in use.

## 21. Reading Input Line by Line: Data Limitations

`read` and `while read` fit **line-oriented text**, not every file type.

| Case | What to watch out for |
| --- | --- |
| Final line lacking newline | Use an extra condition to preserve the trailing data. |
| Blank line | `read` succeeds with `line=""` if there is a newline. |
| Data with backslashes | Use `read -r` to avoid escape interpretation. |
| Leading/trailing spaces | Use `IFS= read -r`. |
| Filenames containing newlines | Do not assume every line is a complete filename. |
| NUL/binary data | POSIX shell strings are not an arbitrary byte transport channel. |
| Mid-file read error | `read` status vs. EOF can be hard to distinguish; robust requirements need proper readers and outer checks. |
| Encoding/CRLF | May require controlled normalization; never strip bytes blindly before understanding format. |

Do not use `for word in $(cat file)` to iterate lines: command substitution and word splitting drop newlines, split on spaces, and trigger globbing. When reading text line by line accurately, `while IFS= read -r` is a far better starting point.

## 22. Limiting Processed Iterations to Prevent Runaway Loops

Even when the source is a file, consider capping record counts in large tasks or when reading unbounded streams.

Example processing at most five lines:

```sh
limit=5
seen=0

while IFS= read -r line || [ -n "$line" ]; do
    if [ "$seen" -ge "$limit" ]; then
        printf 'Reached limit=%s\n' "$limit" >&2
        break
    fi

    seen=$((seen + 1))
    printf 'Line %s: %s\n' "$seen" "$line"
done < 'input.txt'
```

If input is longer, `break` stops early and skips remaining lines. Notice this loop **may have already read one extra line** before detecting the limit because the check is inside the body; if reading from the stream has side effects, adjust the structure accordingly.

### Iteration Cap Is Not a Timeout

The limit `5` caps **how many records were read**, yet does not bound total elapsed time. If a `read` call or processing command hangs, the loop can exceed runtime limits even without hitting the count cap. Add a timeout or external orchestration when deadlines are mandatory.

## 23. Bounded Retries: Avoiding Infinite Loops When a Service Fails

A real script often retries operations that can fail transiently. Basic pattern:

```sh
#!/bin/sh

max_attempts=4
attempt=0
success=0

while [ "$attempt" -lt "$max_attempts" ]; do
    attempt=$((attempt + 1))

    # DEMO: simulates success on attempt 3, no network calls.
    if [ "$attempt" -eq 3 ]; then
        success=1
        printf 'Success at attempt=%s\n' "$attempt"
        break
    fi

    printf 'Attempt %s failed; retrying\n' "$attempt" >&2

    if [ "$attempt" -lt "$max_attempts" ]; then
        sleep 1
    fi
done

if [ "$success" -eq 1 ]; then
    exit 0
fi

printf 'All attempts failed\n' >&2
exit 4
```

Typical output:

```text
Attempt 1 failed; retrying
Attempt 2 failed; retrying
Success at attempt=3
```

In this example:

- `attempt` increments before trying, avoiding branches that forget to update it.
- `max_attempts` bounds the loop.
- `sleep 1` throttles retry rate if attempts remain; real scripts can use backoff.
- `break` exits retries upon success.
- The script returns `0` on success, `4` if all allotted attempts fail.

### Do Not Retry Every Error the Same Way

Authentication errors, bad arguments, or missing permissions normally cannot be fixed by retrying repeatedly. Retry only errors confirmed by **tool documentation or business logic** as transient. For write tasks, also verify whether the operation is **idempotent**: retrying can create duplicate records or double-charge if the prior attempt partially executed.

## 24. Backoff and Timeout: Two Independent Bounds

A retry loop can have:

- **Maximum attempts**: upper bound on tries.
- **Backoff**: wait duration between tries.
- **Deadline**: wall-clock point when everything must stop.
- **Per-attempt timeout**: time limit on each operation.
- **Cancellation**: ability to stop cleanly.

Example of simple attempt-based backoff:

```sh
attempt=1

while [ "$attempt" -le 4 ]; do
    delay=$attempt
    printf 'Attempt=%s, next delay=%s seconds\n' "$attempt" "$delay"

    # Illustrative; performs no real network request.
    if [ "$attempt" -eq 4 ]; then
        break
    fi

    sleep "$delay"
    attempt=$((attempt + 1))
done
```

In high-load systems, exponential backoff with jitter reduces thundering herds; still, avoid unbounded values or waits exceeding operational bounds. A `sleep` is not a timeout for a command that might hang, nor is it an immediate response to cancellation signals.

### Cross-Platform Timeouts

Some Unix systems provide a `timeout` utility, yet it is **not a mandatory POSIX utility**. Across Bash, PowerShell, CMD, or CI runners, configuring timeouts differs. Choose platform-appropriate mechanisms rather than assuming `timeout` shares identical syntax on Linux and Windows.

## 25. Termination Conditions Based on Command Status

Because shell commands return exit codes, they can drive `while` directly or be checked inside it:

```sh
attempt=0

while [ "$attempt" -lt 3 ]; do
    attempt=$((attempt + 1))

    if sh -c 'exit 0'; then
        printf 'Check succeeded\n'
        break
    fi

    printf 'Check failed\n' >&2
done
```

In this example, `sh -c 'exit 0'` is a child process simulating success. In practice, replace it with the real check command while distinguishing its error codes.

### Be Careful with `grep`

`grep` returns:

- `0`: pattern found.
- `1`: pattern not found.
- Greater than `1`: usually an error.

If you want to stop when a pattern is found:

```sh
if grep -F -e 'READY' 'status.log' > /dev/null; then
    printf 'Ready\n'
else
    code=$?
    case $code in
        1)
            printf 'Not ready yet\n'
            ;;
        *)
            printf 'Failed to read status, code=%s\n' "$code" >&2
            exit 3
            ;;
    esac
fi
```

`status.log` in this example must exist when practicing. Never turn status `2` from an I/O error into "not ready yet" and keep retrying: that masks errors.

## 26. `set -e` Does Not Replace Intentional Stopping Conditions

Some Bash scripts use:

```bash
set -e
```

hoping "any failing command stops immediately". Yet `errexit` has many context-dependent exceptions, including conditions of `if`, `while`, `until`, `&&`/`||` list components, `!` negation, some pipelines, and functions.

Example:

```sh
#!/bin/sh

set -e

attempt=0

while [ "$attempt" -lt 3 ]; do
    attempt=$((attempt + 1))
done

printf 'Completed\n'
```

Here `[ "$attempt" -lt 3 ]` finally returns `1` so the loop stops; the shell **does not treat a false loop condition as a reason to terminate the script**.

### Commands Permitted to Fail

```sh
if grep -F 'READY' 'status.log' > /dev/null; then
    printf 'Found marker\n'
else
    printf 'Marker absent or command failed\n'
fi
```

This handles status intentionally, though the `else` branch as written still **merges I/O errors with non-matches**; when important, save `$?` and classify.

`set -e` does not provide contracts for retries, timeouts, iteration counts, or error classification. For safe loops, those conditions must be written explicitly.

## 27. Bash `((...))` and Unexpected Exits Under `set -e`

In Bash, `((expression))` is an **arithmetic command**. It returns status `0` when the expression evaluates to non-zero, and `1` when it evaluates to `0`.

Surprising example:

```bash
#!/usr/bin/env bash
set -e

count=0
((count++))

printf 'Count=%s\n' "$count"
```

`((count++))` increments the variable, yet the **value of the postfix expression** is the old value `0`, so the command returns status `1`; under `set -e`, the script can abort before `printf`.

Form that works in POSIX sh as well:

```sh
count=0
count=$((count + 1))
printf 'Count=%s\n' "$count"
```

Here `$((...))` is **arithmetic expansion** yielding a numeric value for assignment, not an arithmetic command returning a truth-value exit status.

### Bash Arithmetic `for`

Bash supports:

```bash
for ((i = 0; i < 5; i++)); do
    if ((i == 2)); then
        continue
    fi
    printf '%s\n' "$i"
done
```

This is **not POSIX `/bin/sh` syntax**. In Bash's arithmetic `for`, `continue` transfers control to the loop's update expression before the next iteration check. Unlike a `while` loop that updates variables inside the body, you do not have to duplicate `i++` across branches.

## 28. A Loop's Exit Status Does Not Describe Every Event Inside It

In POSIX shells, the overall status of a `while`/`until` or `for` loop depends on the last commands executed per shell rules, or can be `0` when the body did not run. Therefore, **do not treat the loop's exit status as a log of every command inside it**.

Example:

```sh
for item in one two; do
    if [ "$item" = two ]; then
        break
    fi
    printf '%s\n' "$item"
done

printf 'Status after loop=%s\n' "$?"
```

The status line does not prove the loop processed every item. `break` normally returns success in valid contexts, so an earlier error can be hidden by later successful operations.

### If Application Errors Must Be Reported, Keep an Explicit Flag or Code

```sh
failed=0

for item in one two three; do
    if [ "$item" = two ]; then
        failed=1
        break
    fi
done

if [ "$failed" -ne 0 ]; then
    printf 'Validation failed\n' >&2
    exit 4
fi
```

Name and define `failed` according to business semantics rather than relying on the loop construct's exit status.

## 29. Loops Inside Functions: `return` Expresses the Contract Better

A function can scan until a condition is met and return a code to its caller:

```sh
find_target() {
    for item in "$@"; do
        if [ "$item" = target ]; then
            printf 'Found target\n'
            return 0
        fi
    done

    return 1
}

if find_target alpha target omega; then
    printf 'Caller: target exists\n'
else
    printf 'Caller: target absent\n'
fi
```

Here:

- `return 0`: target found.
- `return 1`: target absent per function contract.
- The function does not call `exit`, giving the calling script a chance to handle the result.

### Do Not Let a Function Arbitrarily `break` a Caller's Loop

In some shells/contexts, `break` or `continue` inside a function called from an outer loop has shell- and scope-dependent behavior. For readable and portable code, use **`return` inside functions** and let the caller decide `break`/`continue` in its own loop.

## 30. Cleanup and Loop Cancellation

A long-running processing loop can be stopped by:

- `break` on a business condition.
- `return`/`exit` due to an error.
- Signals such as `SIGINT` when the user presses Ctrl+C.
- `SIGTERM` from an orchestrator.
- Timeouts or external process termination.

These mechanisms are **not uniform**. `break` does not send signals or run cleanup automatically; `exit` can trigger traps depending on design; signals can terminate the process immediately or pass through a handler.

### Status-Preserving Cleanup Pattern in Bash

```bash
#!/usr/bin/env bash

work() {
    local attempt=0

    while ((attempt < 3)); do
        attempt=$((attempt + 1))

        if ((attempt == 2)); then
            return 4
        fi
    done

    return 0
}

if work; then
    result=0
else
    result=$?
fi

printf 'Cleanup of demo resources\n' >&2
exit "$result"
```

The example creates no real files. It separates **the task's exit code** from the status of the cleanup message command. In production scripts with `trap`, ensure cleanup does not accidentally **overwrite the original error code**, delete the wrong workspace, or leak secrets in logs.

### Do Not Rely on `break` to Handle Ctrl+C

Signals and loops follow OS/shell-specific rules. When controlled cancellation is required, design signal handlers, runtime bounds, and cleanup resources; do not assume Ctrl+C always yields the same exit code or behavior on Windows and Unix.

## 31. PowerShell: `break` and `continue` in Language Loops

PowerShell has `for`, `foreach`, `while`, `do { } while (...)`, and `do { } until (...)`. In these constructs, `break` and `continue` behave closely to shell loops:

```powershell
foreach ($number in 1..5) {
    if ($number -eq 3) {
        continue
    }

    if ($number -eq 5) {
        break
    }

    Write-Output "Number=$number"
}

Write-Output 'After loop'
```

Output:

```text
Number=1
Number=2
Number=4
After loop
```

PowerShell uses Boolean conditions rather than directly interpreting command exit codes like POSIX `while command`.

### PowerShell `while`

```powershell
$count = 0

while ($count -lt 5) {
    $count++

    if ($count -eq 3) {
        continue
    }

    Write-Output "Count=$count"
}
```

Just like Bash `while`, increment the variable **before** `continue` to ensure progress.

### PowerShell `for` Construct

```powershell
for ($i = 0; $i -lt 5; $i++) {
    if ($i -eq 2) {
        continue
    }

    Write-Output $i
}
```

In this `for`, the loop construct handles the update expression between iterations, so `continue` does not permanently skip incrementing `$i`.

## 32. PowerShell: Labeled Loops and Exiting Multiple Levels

PowerShell supports **loop labels** in certain control structures:

```powershell
:outer foreach ($region in @('north', 'south')) {
    foreach ($server in @('a', 'b', 'c')) {
        if ($region -eq 'north' -and $server -eq 'b') {
            break outer
        }

        Write-Output "$region/$server"
    }
}

Write-Output 'After loops'
```

Output:

```text
north/a
After loops
```

Unlike POSIX shell's `break 2`, PowerShell can target a **declared label** instead of counting loop depth.

### Caution Inside Script Blocks / Pipelines

`ForEach-Object` is a cmdlet processing objects through the PowerShell pipeline, **not fully equivalent** to the `foreach (...) { ... }` language statement. `break`/`continue` behavior inside a script block, `switch`, or when invoked via a cmdlet can affect a broader control scope than expected.

If the goal is exiting a **predictable loop**, prefer language-level `foreach`/`for`/`while` or choose appropriate object-filtering mechanisms; do not mechanically convert `foreach (...)` into `ForEach-Object { ... }` assuming every `break` acts identically.

## 33. PowerShell: `return`, `exit`, and Native Error Codes

PowerShell has `return` to end execution of the enclosing function/script block per context, and `exit N` to exit a script/process depending on invocation. Do not use `break` to report a native program's error code.

```powershell
& some-native-tool --check

$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Native tool failed with exit code $code"
}
```

`some-native-tool` is a placeholder, not installed by default. `$LASTEXITCODE` is the **numeric code** of the native command; `$?` in PowerShell is a Boolean indicating success of the most recent command/statement per PowerShell rules.

### Retry Loop with a Native Command

```powershell
$maxAttempts = 4
$success = $false

for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
    # DEMO: no real service call.
    if ($attempt -eq 3) {
        $success = $true
        break
    }

    if ($attempt -lt $maxAttempts) {
        Start-Sleep -Seconds 1
    }
}

if (-not $success) {
    throw 'Retry attempts exhausted'
}
```

`Start-Sleep` is a PowerShell cmdlet, distinct from a `sleep` command that may exist on Unix; do not rely on aliases in cross-platform scripts if you want the invoked command to be unambiguous.

## 34. CMD/Batch Does Not Have `break`/`continue` Like Bash

CMD has `for` loops, for example in a `.cmd` file:

```bat
@echo off

for /L %%I in (1,1,5) do (
    echo Number=%%I
)
```

`/L` iterates numbers from `1` to `5` with step `1`. Inside a **batch file**, the loop variable is written `%%I`; at an interactive CMD prompt, `%I` is normally used.

CMD **does not provide** `break` and `continue` as standalone loop keywords equivalent to Bash or PowerShell. Intent can be simulated using `if`, `goto`, or factoring logic into subroutines.

### Skipping an Iteration with a Condition

```bat
@echo off

for /L %%I in (1,1,5) do (
    if not %%I EQU 3 (
        echo Process %%I
    )
)
```

This is a "continue" style achieved by **skipping the processing body** when the value is `3`.

### Exiting the Whole Loop with `goto`

```bat
@echo off

for /L %%I in (1,1,5) do (
    if %%I GEQ 4 goto :afterLoop
    echo Process %%I
)

:afterLoop
echo After loop
```

In a batch file, `goto :afterLoop` jumps out of the `for` block to a label after the loop. However, `goto` can make control flow hard to follow and is unsuitable for simulating `continue` by jumping back into the middle of a parenthesized block. For complex loops, consider PowerShell or a scripting language with proper loop controls.

### Variables Inside CMD Blocks

`%VAR%` can be expanded when CMD parses **the entire `(...)` block**, causing counters modified inside the block to read as stale values. `!VAR!` with delayed expansion solves some cases, yet carries risks for data containing `!`. That is a major difference from `$count` in Bash and PowerShell.

## 35. Quick Comparison: POSIX, Bash, PowerShell, and CMD

| Goal | POSIX sh | Bash | PowerShell | CMD/batch |
| --- | --- | --- | --- | --- |
| Iterate list | `for x in ...; do ...; done` | Same; has arrays. | `foreach ($x in ...) { ... }` | `for %%X in (...) do (...)` |
| Conditional loop | `while cmd; do ...; done` | Same. | `while ($condition) { ... }` | Usually combines labels and `goto`, or `for /L`. |
| Loop until condition true | `until cmd; do ...; done` | Same. | `do { ... } until ($condition)` | No equivalent builtin `until`. |
| Skip current iteration | `continue` | `continue`, `continue n`. | `continue`, with label in supported loops. | Use `if` branch to skip processing. |
| Exit one loop | `break` | `break`. | `break`. | Can `goto` past the loop. |
| Exit multiple loops | `break n` | `break n`. | `break label` (where supported). | Design explicit labels/subroutines. |
| Exit function | `return N` | `return N` | `return`, `throw` as needed. | `exit /b N` in subroutine/batch context. |
| Exit script | `exit N` | `exit N` | `exit N` | `exit /b N` for batch. |
| Read native exit code | `$?` | `$?`, `PIPESTATUS` for pipelines. | `$LASTEXITCODE` | `%ERRORLEVEL%`/`if errorlevel`. |

**Do not merely copy syntax shapes.** POSIX `while command` relies on exit status; PowerShell `while ($condition)` relies on a Boolean expression; CMD has its own variable expansion and control mechanics.

## 36. Major Practice Lab: Safe Log Scanner with `continue` and `break`

Build a POSIX `sh` script named `scan-log.sh` accepting a **log file path** and a **maximum line limit**. Contract:

- Blank lines or lines starting with `#`: skip with `continue`.
- Line equal to `STOP`: end scanning with `break`.
- Line containing literal string `ERROR`: increment error counter.
- When exceeding the maximum line count: stop with a dedicated status.
- Do not delete, overwrite, or modify source data.

### Exit Codes Defined by the Script

| Code | Meaning |
| --- | --- |
| `0` | Scan finished normally; no `ERROR` lines detected. |
| `1` | Scan finished normally; at least one `ERROR` line found. |
| `2` | Wrong argument count or invalid limit. |
| `3` | No valid/readable input file at check step. |
| `4` | Line limit reached before EOF or `STOP` marker. |

Script code:

```sh
#!/bin/sh

if [ "$#" -ne 2 ]; then
    printf 'Usage: sh %s FILE MAX_LINES\n' "$0" >&2
    exit 2
fi

file=$1
max_lines=$2

# MAX_LINES must be a positive decimal integer per the demo contract.
case $max_lines in
    ''|*[!0123456789]*)
        printf 'MAX_LINES must contain digits only\n' >&2
        exit 2
        ;;
esac

if [ "$max_lines" -eq 0 ]; then
    printf 'MAX_LINES must be greater than zero\n' >&2
    exit 2
fi

if [ ! -f "$file" ] || [ ! -r "$file" ]; then
    printf 'Cannot read input file: %s\n' "$file" >&2
    exit 3
fi

seen=0
skipped=0
errors=0
stopped=0
truncated=0

while IFS= read -r line || [ -n "$line" ]; do
    seen=$((seen + 1))

    # Avoid processing past limit; this read already fetched the extra line.
    if [ "$seen" -gt "$max_lines" ]; then
        truncated=1
        break
    fi

    case $line in
        ''|\#*)
            skipped=$((skipped + 1))
            continue
            ;;
        STOP)
            stopped=1
            break
            ;;
    esac

    case $line in
        *ERROR*)
            errors=$((errors + 1))
            ;;
    esac
done < "$file"

printf 'Read=%s Skipped=%s Errors=%s Stopped=%s Truncated=%s\n' \
    "$seen" "$skipped" "$errors" "$stopped" "$truncated"

if [ "$truncated" -eq 1 ]; then
    printf 'Line safety limit was reached\n' >&2
    exit 4
fi

if [ "$errors" -gt 0 ]; then
    printf 'Found ERROR records\n' >&2
    exit 1
fi

exit 0
```

### Key Points

1. `max_lines` is validated before being used in numeric comparisons.
2. `seen` increments **before** `continue` branches, so progress is never forgotten.
3. Comment/blank lines do not enter the classification logic.
4. `STOP` uses `break` to exit the loop while letting the script run its summary section.
5. The line limit creates an exit path independent of data.
6. `errors` and `truncated` are **business state**, not derived from the ambiguous status of `break`.
7. Input paths are quoted; the script writes no new files.
8. Every exit code is defined purposefully rather than returning the loop's final status verbatim.

**Technical limitation:** `read` returns non-zero at EOF and potentially on certain read errors. This pattern suits **small, trusted text files**; it does not definitively distinguish mid-stream I/O errors from EOF, does not validate encoding, and arithmetic limits depend on the shell's integer range. If processing untrusted data, very large files, or requiring strict I/O integrity, use a proper reader and additional bounds validation.

## 37. Creating Practice Data Without Touching Existing Files

Run in a writable test directory. This snippet intentionally **refuses to write into an already existing directory**:

```sh
lab='./loop-control-lab'

if ! mkdir "$lab"; then
    printf 'Cannot create a new lab directory: %s\n' "$lab" >&2
    exit 1
fi

cat > "$lab/events.log" <<'EOF'
# test data
INFO startup
ERROR connection failed

WARN retry
ERROR timeout
STOP
ERROR never processed
EOF

printf 'Created %s\n' "$lab/events.log"
```

After saving `scan-log.sh` from the previous section to a path you control, run:

```sh
sh './scan-log.sh' './loop-control-lab/events.log' 10
code=$?

printf 'Exit=%s\n' "$code"
```

Because two `ERROR` lines appear before `STOP`, expected output:

```text
Read=7 Skipped=2 Errors=2 Stopped=1 Truncated=0
Exit=1
```

If you lower the limit to `3`:

```sh
sh './scan-log.sh' './loop-control-lab/events.log' 3
printf 'Exit=%s\n' "$?"
```

The loop reads the fourth line, detects the limit was exceeded, and executes `break`. Per the sample contract, exit status is `4`, while `seen` may be `4` because the extra line was **read** though not processed.

**Note:** The sample does not auto-delete the directory so you can inspect the result. Before removing test data, verify the exact path; never run recursive delete commands on unchecked variables.

## 38. Contract Refinement: Stopping on STOP or EOF?

An important business question: **must `STOP` appear or is it optional?**

- If `STOP` is only an optional marker, reaching EOF without `STOP` can still count as success.
- If `STOP` is a mandatory part of the protocol, reaching EOF before `STOP` requires a dedicated error status.
- If input is an infinite stream, waiting for EOF is impossible; a marker, limit, timeout, or cancel mechanism is mandatory.
- If `STOP` can appear in normal data, escaping or a structured schema is required.

Additional check after the loop if the marker is mandatory:

```sh
if [ "$truncated" -eq 1 ]; then
    exit 4
fi

if [ "$stopped" -ne 1 ]; then
    printf 'Missing required STOP marker\n' >&2
    exit 5
fi
```

This is a **contract change** relative to the sample script; add it only when the problem requires it. There is no "universal truth" to `break`: it is solely a control mechanism, whereas **what counts as valid completion** is defined by the application.

## 39. Testing Stop and Skip Branches

A reliable loop needs tests for:

| Case | Expectation |
| --- | --- |
| Empty list in `for`. | Body does not run; code after loop still runs. |
| `while` condition false initially. | Zero iterations executed. |
| `until` condition true initially. | Zero iterations executed. |
| `continue` on first iteration. | That iteration is skipped; loop moves to next iteration. |
| `break` on first iteration. | Subsequent iterations are not processed. |
| `break` in doubly nested loop. | Exits inner loop only. |
| `break 2` in doubly nested loop. | Exits both loops. |
| `continue 2` in doubly nested loop. | Jumps to next iteration of outer loop. |
| Final line lacking newline. | Handled per `read ... \|\| [ -n "$line" ]` pattern. |
| Blank lines and comments. | Skipped if contract requires. |
| `STOP` marker absent. | Matches optional/mandatory contract. |
| Iteration limit exceeded. | Stops with explicit status. |
| Probe command fails transiently. | Bounded retries, never infinite. |
| Unrecoverable input error. | No blind retry; returns error status. |
| Loop inside pipeline. | Do not rely on subshell-updated variables if needed outside. |

In automation, tests should verify not only **stdout content**, but also exit codes, stderr, attempt counts, skipped data, and stopping conditions.

## 40. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `break` to signal error and continuing after the loop. | Script can exit with false success. | Record error flag then `return`/`exit` per contract. |
| Placing `continue` before counter update in `while`. | Loop can run forever. | Update state before `continue`. |
| Assuming `break` in nested loops exits both. | Outer loop keeps running. | Use `break 2`, a flag, or a function. |
| Using `continue 2` without understanding nesting depth. | Skips remainder of outer loop. | Trace nesting levels and test each branch. |
| Treating `case` as a loop. | Misunderstands `break` inside `case`. | `break` affects the enclosing loop. |
| Using `for x in $*` with arguments containing spaces. | One argument splits into multiple items. | Use `for x in "$@"`. |
| Using `while read line` for data needing backslashes/spaces preserved. | Data is altered. | `IFS= read -r line`. |
| Forgetting final line without newline. | Last record lost. | Use `read ... \|\| [ -n "$line" ]`. |
| Putting `while` after a pipe and expecting outer `count` variable. | Variable may be updated in a subshell. | Use input redirection or design an output channel. |
| Command in body reads the same stdin. | Loop loses data lines. | Use a separate FD for `read`, e.g. FD 3. |
| Retries without max attempts or timeout. | Job hangs, increases CPU/network load. | Add limits and backoff; handle cancellation. |
| Retrying auth or syntax errors. | Cannot self-recover, can worsen risk. | Classify error codes before retrying. |
| Believing `set -e` handles all loop errors. | Can miss exempted contexts. | Use `if`, save status, and branch explicitly. |
| Using `((i++))` with `set -e` in Bash. | Status `1` when old value is `0`; script exits. | Use `i=$((i + 1))` or explicit handling. |
| Treating `read` EOF as an application error. | Reports failure after normal read completion. | Distinguish end-of-data from actual errors. |
| Copying Bash `break`/`continue` to CMD. | CMD does not understand them as Bash loops. | Use `if`/`goto` or PowerShell. |
| Using `break` in `ForEach-Object` like PowerShell `foreach`. | Control scope may differ from expectations. | Use language loop statements for predictable `break`. |

## 41. Self-Check Exercises

### Exercise 1 — Core Distinction

**Question:** What scope do `continue`, `break`, `return`, and `exit` affect?

**Answer:** `continue` skips the rest of the iteration; `break` exits the loop; `return` exits a function with status; `exit` terminates the current shell/script.

### Exercise 2 — Predicting Output

```sh
for x in 1 2 3 4; do
    [ "$x" -eq 2 ] && continue
    [ "$x" -eq 4 ] && break
    printf '%s\n' "$x"
done
```

**Answer:** Prints `1` and `3`. Iteration `2` is skipped; at `4` the loop stops.

### Exercise 3 — Infinite Loop

```sh
n=0
while [ "$n" -lt 3 ]; do
    [ "$n" -eq 1 ] && continue
    n=$((n + 1))
done
```

**Question:** Why can this loop forever?

**Answer:** At `n=1`, `continue` always skips the increment statement; `1 < 3` stays true forever. Update the variable before the `continue` branch.

### Exercise 4 — `until`

**Question:** When does `until [ "$n" -ge 5 ]` continue?

**Answer:** When `[ "$n" -ge 5 ]` returns a non-zero status, i.e., `n` has not yet reached `5`, assuming `n` is a valid integer.

### Exercise 5 — `break` Inside `case`

**Question:** Does a `break` in a `case` branch inside `while` stop `case` or `while`?

**Answer:** It stops the nearest enclosing `while` loop; `case` has `;;` to end each branch.

### Exercise 6 — `break 2`

**Question:** Inside the inner loop of two nested loops, where does `break 2` transfer control?

**Answer:** The statement after **both loops**, without running the rest of the outer loop's current iteration body.

### Exercise 7 — `continue 2`

**Question:** How does `continue 2` work inside two nested `for` loops?

**Answer:** Skips the remainder of the relevant loops for the current iteration and jumps to the next iteration of the **outer loop**.

### Exercise 8 — Final Line Without Newline

**Question:** Write a `while read` pattern that keeps the final data even if the file does not end with a newline.

**Answer:**

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf '%s\n' "$line"
done < 'input.txt'
```

### Exercise 9 — Pipelines and Variables

**Question:** Why might `printf 'a\nb\n' | while read ...; do count=...; done` fail to update `count` outside?

**Answer:** The `while` loop may run in a pipeline subshell. Use file input redirection or an explicit result-passing mechanism.

### Exercise 10 — Retries

**Question:** A script retries on network errors. What minimum termination conditions are needed?

**Answer:** `break`/`return` on success; stop with an explicit status if attempts or deadline are exceeded; typically needs wait intervals and retryable error classification.

### Exercise 11 — PowerShell

**Question:** In PowerShell, do `break`/`continue` in `foreach (...) {}` have the same scope as placing them inside `ForEach-Object {}`?

**Answer:** Do not assume they are identical. `foreach` is a language statement, while `ForEach-Object` is a pipeline cmdlet whose script block has distinct control rules.

### Exercise 12 — CMD

**Question:** Does CMD batch have direct `continue` and `break` for `for /L`?

**Answer:** Not in Bash/PowerShell loop syntax. Use `if` conditions to skip an iteration's body or `goto` a label after the loop when stopping early.

### Exercise 13 — Errors with `break`

A loop encounters an unreadable file, calls `break`, then the script runs `printf 'Completed\n'` and exits `0`. **Question:** Is this appropriate when an unreadable file is a fatal error?

**Answer:** No. Use `return`/`exit` appropriately or save the error code and return it after cleanup; `break` only exits the loop.

### Exercise 14 — `while` Condition Returning Non-Zero

**Question:** A `while [ "$n" -lt 4 ]` stops when `n=4`. Is this automatically a program error because the condition returned status `1`?

**Answer:** No. A false status from a loop condition is the normal stopping mechanism, not proof of a business failure.

### Exercise 15 — Line Limits

**Question:** If a limit check is placed at the top of the `while read` **body**, why could one extra line already have been read before `break`?

**Answer:** The `read` condition already pulled the line from stdin to start the new iteration. To avoid consuming an extra line, design the limit check **before the next read step**.

### Exercise 16 — Reading via FD 3

**Question:** Why can `read -r line <&3` with `done 3< file` be useful?

**Answer:** It separates the loop's read channel from default stdin that other commands in the body might consume, while preserving read position in the same FD.

## 42. Pre-Deployment Checklist

- [ ] Does every loop have a **reachable** termination condition?
- [ ] Does any `continue` branch skip essential state updates?
- [ ] Does `break` exit the right loop, especially in nested loops?
- [ ] Are errors requiring `return`/`exit` distinguished from events needing only `break`?
- [ ] Do retry loops have max attempts, timeout/deadline, backoff, and cancellation policy?
- [ ] Are tool error codes classified per documentation rather than retrying every non-zero?
- [ ] Are normal EOF, no-match, empty input, and missing trailing newline handled?
- [ ] Does `while read` preserve whitespace/backslashes as required?
- [ ] Can any command inside the body consume the same stdin and drop data?
- [ ] Could a loop inside a pipeline execute in a subshell?
- [ ] Are exit codes captured and propagated properly when work fails?
- [ ] Do `set -e` or arithmetic commands alter status unexpectedly?
- [ ] Is cleanup handled without masking the main task's outcome?
- [ ] Is there any risk of overly rapid network polling or infinite loops when a service fails?
- [ ] Checked differences among POSIX sh, Bash, PowerShell, and CMD?
- [ ] Tested all exit paths: early stop, list exhaustion, limit hit, error, and cancellation?

## 43. Summary

**`continue` skips the rest of one iteration, `break` exits the loop, `return` exits a function, and `exit` terminates the current shell/script.** Those are four distinct mechanisms; never conflate them when designing automation.

In POSIX `sh` and Bash, pay special attention to `while`/`until` conditions, updating state **before `continue`**, the meaning of `break n` and `continue n` in nested loops, and pipeline/subshell effects when using `while read`. **Normal EOF does not equal an I/O error**, and `break` does not automatically report that a script failed.

A reliable loop has **clear stopping conditions**, iteration or time limits when needed, intentional error handling, clean stdout data, and proper exit codes for the caller. When switching to PowerShell or CMD, use that shell's own syntax and control model instead of copying mechanically from Bash.

Understanding `break`, `continue`, and termination conditions makes scripts **easier to test, free of infinite hangs, lossless on data, and safer in CI/CD or production environments**.
