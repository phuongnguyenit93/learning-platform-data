# Preserving Exit Codes After Cleanup Operations

> **Chapter:** Signals and Cleanup
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, testable automation.

A data-processing script fails with exit code `7`. Before terminating, it deletes temporary files, closes connections, writes logs, and prints `Cleanup completed`. The CI system then reports **success**. The cause is not that CI misread the result: the script **accidentally returned the exit code `0` of the cleanup or logging command**, instead of the main task's code `7`.

This is a classic shell-scripting bug. On POSIX `sh` and Bash, `$?` always reflects the status of the most recently completed command/construct per shell rules; every subsequent command can overwrite it. In PowerShell, `$LASTEXITCODE` for native programs and the Boolean `$?` serve different roles. In CMD/batch, `%ERRORLEVEL%` must be saved at the right moment and is also affected by variable expansion inside `(...)` blocks.

The goal of this lesson: **clean up on both success and failure, yet preserve the truth about the main task's outcome**. We will build intentional patterns for `trap EXIT`, `INT`/`TERM` signals, multiple background processes, `set -e`, pipelines, PowerShell `try/finally`, and CMD `exit /b`, while separating policy when **cleanup itself also fails**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a cleanup command can mask the **exit code of the preceding task**.
2. Save `$?` into a variable **immediately after the main work**, before `echo`, `printf`, `rm`, or another `wait`.
3. Return the exact saved code using `exit "$status"` or `return "$status"` depending on context.
4. Use `trap ... 0`/`trap ... EXIT` to clean up on shell termination and understand trap limits.
5. Write an exit handler that saves status **first**, limits reentrancy, and cleans up with checks.
6. Distinguish **work error code**, **cleanup error code**, **signal code**, and overall status policy.
7. Handle `set -e`, `if`, `!`, pipelines, `pipefail`, and `PIPESTATUS` without losing the original code.
8. Collect the exit code of each background job via `wait "$pid"` before concluding success.
9. Avoid cleanup mistakenly deleting resources when path variables are empty, wrong, or supplied by untrusted sources.
10. Explain the limits of traps regarding `SIGKILL`, power loss, crashes, and `exec`.
11. Preserve native command status across `finally` in PowerShell and use `$LASTEXITCODE` properly.
12. Preserve `ERRORLEVEL` across `call`, `setlocal`, `endlocal`, and `exit /b` in CMD.
13. Test success, failure, cleanup-failure, and signal/cancellation branches in an isolated environment.

## 2. Why Can Cleanup Turn a Failure into a Success?

POSIX shell example:

```sh
#!/bin/sh

sh -c 'exit 7'
printf 'Finished cleaning up\n'
```

The command `sh -c 'exit 7'` returns `7`. Afterward `printf` normally returns `0`. If the script ends right after `printf` without an explicit `exit`, the final exit code is usually **`0`**, because that is the status of the last command.

```mermaid
flowchart TD
    A["Main work"] --> B["status = 7"]
    B --> C["printf / rm / cleanup"]
    C --> D["new status = 0"]
    D --> E["Script exits implicitly with 0"]
    E --> F["CI falsely reports PASS"]
```

Minimal fix:

```sh
#!/bin/sh

sh -c 'exit 7'
work_rc=$?

printf 'Finished cleaning up\n'
exit "$work_rc"
```

Now the script returns `7` even though `printf` returned `0`.

**Foundational rule:** Before executing any command that can alter status, **capture the status you want to keep**. Once cleanup finishes, **return that exact captured status** instead of reading `$?` too late.

## 3. Distinguishing Four Kinds of Status

| Type | Example | How Should It Be Reported to the Caller? |
| --- | --- | --- |
| **Work status** | Report-export tool returns `7`. | Usually the primary result that must be preserved. |
| **Cleanup status** | Temp file deletion fails, returning `1`. | Recorded separately; policy decides whether it alters overall status. |
| **Cancellation/signal status** | Received SIGINT or SIGTERM. | Per CLI contract, usually nonzero; never arbitrarily turn into `0`. |
| **Infrastructure status** | Unable to create temp directory or fork. | Must never report success, even before starting main work. |

Not every program uses `0`/nonzero with the same business meaning. A `grep` command finding no match may return `1` without being an infrastructure failure; a copy tool may have its own code table. **The cleanup layer should not decide on its own "what constitutes a business error"**: it should receive the code classified by the orchestrating task.

## 4. `$?` Is an Instant Snapshot, Not a History Log

In POSIX `sh` and Bash:

```sh
sh -c 'exit 7'
printf 'First: %s\n' "$?"

printf 'Some log line\n'
printf 'After logging: %s\n' "$?"
```

When the shell expands `"$?"` for the first `printf`, it reads the status of `sh -c`. Once `printf` completes, `$?` can become `0`. The last `printf` sees the status of the most recent log command, not the original task.

### Recommended Pattern

```sh
run_work
work_rc=$?

log_result "$work_rc"
cleanup_resources
exit "$work_rc"
```

`run_work`, `log_result`, and `cleanup_resources` are illustrative function names, not builtins. The key is that **`work_rc=$?` sits right after `run_work`**.

### Pattern to Avoid

```sh
run_work
cleanup_resources
work_rc=$?
exit "$work_rc"
```

Here `work_rc` reflects **cleanup**, not the work.

## 5. Capturing Status Inside `if` for Scripts Using `set -e`

If a script has `set -e` enabled, a standalone command returning nonzero can make the shell exit **before it reaches `rc=$?`**. To handle errors intentionally, use a conditional construct:

```sh
#!/bin/sh

set -e

if sh -c 'exit 7'; then
    work_rc=0
else
    work_rc=$?
fi

printf 'Cleanup is running\n'
exit "$work_rc"
```

`if` is a shell context that permits the condition command to return failure in order to select a branch. Hence, the script can handle code `7` instead of exiting unexpectedly.

**Do not treat `set -e` as a complete error-handling system.** It has many exceptions in `if`, `while`, `until`, `&&`, `||`, `!`, pipelines, and functions; shells also differ. When exit codes govern data safety, manage status explicitly.

## 6. Do Not Use `if ! command` and Read `$?` as the Original Code

Look at this pattern:

```sh
if ! sh -c 'exit 7'; then
    rc=$?
    printf 'Status after ! = %s\n' "$rc"
fi
```

The `!` operator **inverts success/failure**. Inside the `then` branch, `$?` reflects the status **after negation**, typically `0`, no longer the child process's code `7`.

Correct pattern:

```sh
if sh -c 'exit 7'; then
    rc=0
else
    rc=$?
fi

printf 'Original status=%s\n' "$rc"
```

For commands with multiple distinct nonzero codes, preserving the exact number is especially important. **Do not catch errors by negating and hoping `$?` still holds the original code.**

## 7. Task Succeeded Yet Cleanup Failed: Choose the Policy Up Front

There are at least three reasonable policies:

| Policy | Work `0`, Cleanup `9` | Work `7`, Cleanup `9` |
| --- | --- | --- |
| **Always preserve work status** | Return `0`, log cleanup warning. | Return `7`, log cleanup warning. |
| **Cleanup failure fails job if work succeeded** | Return a defined cleanup error code, e.g., `9`. | Still return `7` to preserve the primary cause. |
| **Return normalized aggregate code** | Return `1` if any mandatory step failed. | Return `1`; log work=`7`, cleanup=`9` separately. |

No single policy fits every case:

- If cleanup only deletes obsolete temp logs, you may **prioritize work status** and emit a warning.
- If cleanup releases a **mandatory lock** or confirms data was flushed, its failure may mean the overall outcome **can no longer be considered a success**.
- If CI only cares about pass/fail, you can return a normalized status while still keeping detailed logs for investigation.

**This lesson adopts "preserve work exit code" as the default policy**, then shows how to extend it when cleanup is genuinely part of the business transaction.

## 8. Trap-Free Pattern: Save Work Status, Then Clean Up

Simplest and easiest to audit:

```sh
#!/bin/sh

if sh -c 'exit 7'; then
    work_rc=0
else
    work_rc=$?
fi

printf 'Begin cleanup\n' >&2

if sh -c 'exit 0'; then
    cleanup_rc=0
else
    cleanup_rc=$?
fi

printf 'Work=%s Cleanup=%s\n' "$work_rc" "$cleanup_rc" >&2
exit "$work_rc"
```

This example **modifies no files**: the child only returns a simulated code. The script returns `7` while logging `cleanup=0`.

Advantage: clear status and control flow. Disadvantage: if there are multiple early `exit` branches or the shell receives a signal before the cleanup block, resources may go uncleaned. That is when you need an **exit trap**.

## 9. `trap`: Registering Handling at Shell Exit Time

In POSIX shells, you can use:

```sh
trap 'printf "Leaving script\n" >&2' 0
```

Condition `0` is the **exit condition** of `trap`: the action runs when the shell terminates in ways where exit traps apply. In Bash, people commonly use the readable name:

```bash
trap 'printf "Leaving script\n" >&2' EXIT
```

`EXIT` is widespread in Bash and many other shells; for **POSIX `sh`** examples, numeric condition `0` clearly expresses portability.

### Typical Trigger Points

- The script reaches the end and terminates normally.
- The script calls `exit`.
- Certain shell terminations caused by shell errors or `set -e`, depending on context.
- After a signal handler executes `exit`, if an exit trap is registered.

### Not an Absolute Cleanup Guarantee

Exit traps **do not run** when the process receives `SIGKILL`, loses power, suffers a kernel crash, or is terminated without being able to run shell handlers. `SIGTERM`/`SIGINT` must also be handled intentionally if you want to adjust status and ensure cleanup in contexts the shell can handle.

## 10. Does an Exit Trap Change Status on Its Own?

Per POSIX `trap` behavior, `$?` upon entering the action reflects the status **before the trap ran**, and after the action the shell's exit status follows standard preservation rules. In Bash, a simple exit trap:

```bash
trap 'printf "Cleaning\n" >&2' EXIT
```

**does not necessarily turn the script's exit code into `0` merely because `printf` succeeded**. Therefore, you should not claim that **every** simple exit trap masks errors.

However, the following situations easily lose the code:

1. The script **calls cleanup manually before exiting**, then ends implicitly with cleanup's status.
2. The handler executes **`exit` without passing the original code**, or calls `exit 0`.
3. Cleanup runs a failing command under `set -e` and flow never reaches the intended status-return line.
4. The handler misreads `$?` after running another command.
5. A signal is turned into a success code by a buggy handler.

Hence, when the requirement is "exit codes must be accurate and auditable," the best pattern is **capturing status immediately upon entering the exit handler and calling `exit "$saved_rc"` explicitly**.

## 11. POSIX Exit Handler: Capture Entry Code, Clean Up, and Return It

Basic pattern, touching no real files:

```sh
#!/bin/sh

cleanup() {
    printf 'Cleanup step\n' >&2
    return 0
}

on_exit() {
    saved_rc=$?

    # Prevent the EXIT handler from invoking itself during cleanup.
    trap - 0

    if cleanup; then
        :
    else
        cleanup_rc=$?
        printf 'Cleanup failed: %s\n' "$cleanup_rc" >&2
    fi

    exit "$saved_rc"
}

trap 'on_exit' 0

# Simulated failing work.
sh -c 'exit 7'
exit "$?"
```

Expected exit code: **`7`**.

### Key Points

- `saved_rc=$?` is the **very first statement** in `on_exit`.
- `trap - 0` resets exit trap handling to default, helping prevent reentrancy in tricky edge cases.
- `if cleanup; then ... else ... fi` allows **recording cleanup errors** without altering `saved_rc`.
- `exit "$saved_rc"` is the final result sent to the caller.

This pattern embodies the **preserve work status** policy. If cleanup fails and business rules require failing the job even when work succeeded, recompute status per documented rules; never silently overwrite the code.

## 12. Why Is Saving `$?` First Inside the Trap Mandatory?

Compare two actions:

```sh
# Wrong relative to preserving work status:
trap 'printf "Cleaning\n" >&2; rc=$?; exit "$rc"' 0
```

Here `rc` is assigned **after `printf`**, so it can become `0` even if the prior work failed.

```sh
# Right direction:
trap 'rc=$?; printf "Cleaning\n" >&2; exit "$rc"' 0
```

Here `rc` is saved before any other command. For sizable scripts, placing the logic in an `on_exit` function is easier to test and less prone to quoting mistakes.

### Watch Out for Command Substitution and Subshells

If you save status outside a trap yet use a `$(...)` chain containing multiple uncontrolled commands, the status you observe afterward may be that of the **last command in the substitution**, not the command you wanted to keep. Define clear boundaries for each task.

## 13. `trap - 0` and Handler Reentrancy Risk

In POSIX shells:

```sh
trap - 0
```

restores the default action for the exit condition. Equivalent named form in supporting shells:

```bash
trap - EXIT
```

Resetting inside the exit handler avoids situations where calling `exit` in cleanup or another event re-triggers the handler unexpectedly. In typical shells, exit traps do not necessarily loop every time `exit` is used inside a handler; resetting still makes the **run-once intent** explicit.

Another guard can be a `cleanup_started` flag, though a flag alone does not replace protection against asynchronous signals. For scripts with multiple signals or child processes, design lifecycle and reentrancy separately.

### Do Not Unconditionally Reset All Signal Traps

Resetting `INT`/`TERM` too early during cleanup can let a second signal terminate the handler mid-way through deleting files or releasing resources. Conversely, ignoring signals indefinitely can hang a job. Define a cancellation and deadline policy rather than one universal recipe.

## 14. What Does `return` in a Cleanup Function Mean?

In POSIX `sh`, `return N` returns from a function or sourced script per shell rules, whereas `exit N` terminates the current shell/script.

```sh
cleanup() {
    printf 'Cleanup attempted\n' >&2
    return 9
}

if cleanup; then
    cleanup_rc=0
else
    cleanup_rc=$?
fi

printf 'Cleanup status=%s\n' "$cleanup_rc"
```

`cleanup` can return `9` while **the calling script keeps running**.

Do not write a reusable cleanup function that calls `exit` in multiple branches if you want the exit handler or caller to decide the final status. A cleanup function should **return an error**, letting the caller/trap decide **whether to alter the overall code**.

### A Common Pitfall

If the end of a function is:

```sh
cleanup() {
    rm -f "$file"
    printf 'Done\n'
}
```

the function's status is usually that of `printf`, not automatically preserving `rm`'s error status. If deleting the file is mandatory, check it and `return` explicitly:

```sh
cleanup() {
    if rm -f "$file"; then
        printf 'Cleanup succeeded\n' >&2
        return 0
    else
        rc=$?
        printf 'Cleanup failed: %s\n' "$rc" >&2
        return "$rc"
    fi
}
```

The `file` variable here must be computed and verified beforehand; **never** run `rm` directly on an uncontrolled path.

## 15. Cleanup Example with a Temp File Without Arbitrary Deletion

On many Unix-like systems with the `mktemp` utility, you can create a private temp file:

```sh
#!/bin/sh

tmp_file=

cleanup() {
    if [ -n "$tmp_file" ]; then
        if rm -f "$tmp_file"; then
            printf 'Temporary file removed\n' >&2
        else
            rc=$?
            printf 'Cannot remove temp file, code=%s\n' "$rc" >&2
            return "$rc"
        fi
    fi
    return 0
}

on_exit() {
    saved_rc=$?
    trap - 0

    if cleanup; then
        :
    else
        cleanup_rc=$?
        printf 'Cleanup warning: %s\n' "$cleanup_rc" >&2
    fi

    exit "$saved_rc"
}
trap 'on_exit' 0

tmp_file=$(mktemp "${TMPDIR:-/tmp}/lesson-cleanup.XXXXXXXX") || exit 3
printf '%s\n' 'Temporary demo data' > "$tmp_file" || exit 4

# Simulate processing error to verify exit trap still deletes the temp file.
sh -c 'exit 7'
exit "$?"
```

### Safety Conditions of the Example

- `mktemp` is a common utility on GNU/BSD, **not a uniformly guaranteed POSIX standard interface**. Check support before deploying.
- The file is created in a directory chosen from `TMPDIR` or `/tmp`; `TMPDIR`'s value must be trusted in the environment.
- `tmp_file` defaults to empty. If creating the file fails, cleanup will not delete an arbitrary path.
- `rm -f` is called strictly for **one created file path**, never `rm -rf`, never deleting an arbitrary directory.
- If the file could be swapped via a symlink between steps, assess risks and directory permissions; shell string checks are not race locks.
- The pattern demonstrates preserving work status. If deleting the temp file is mandatory due to sensitive data, the cleanup-failure handling policy must be stricter.

**Do not use `trap 'rm -rf "$DIR"' EXIT` as a generic pattern** when `DIR` could be empty, point out of scope, be a symlink, or be influenced by user data.

## 16. Explicit `exit` vs. Natural Fall-Through

There are two common exit paths:

```sh
do_work
work_rc=$?
cleanup
exit "$work_rc"
```

and:

```sh
trap 'on_exit' 0
do_work
exit "$?"
```

The second form creates a single shared cleanup point: `exit "$?"` passes the work status into the exit trap, and the handler preserves it.

### What If Code Simply "Falls Off the End of the File"?

In POSIX shells, the script's exit status is usually the status of the last executed command, yet multi-branch control flow can make that hard to predict. For scripts with an explicit contract for CI, ending with:

```sh
exit "$work_rc"
```

prevents readers from having to deduce status from a log command, an `if` branch, or a final function.

### What If the Script Is Sourced?

Calling `exit` inside a **sourced** file can terminate the **caller's shell**, because sourcing runs in the current shell. A shell library meant to be loaded via `. file.sh` must not register exit traps or call `exit` arbitrarily; the caller should manage lifecycle, or functions should use `return` when appropriate.

## 17. Handling INT and TERM Signals While Preserving Cancellation Results

A shell script may be asked to stop when the user presses Ctrl+C or an orchestrator sends a termination signal. On Unix-like systems:

- `SIGINT` usually relates to an interrupt action.
- `SIGTERM` is a termination request handleable by a handler.
- `SIGKILL` **cannot be caught or ignored**.

A common CLI policy uses code `130` for INT cancellation and `143` for TERM, based on the `128 + signal number` convention in many Unix/Bash environments. **This is a common convention, not a guarantee of identical signal numbers across all platforms.** In the demo script below, we **explicitly choose** those codes.

```sh
#!/bin/sh

cleanup() {
    printf 'Cleanup from exit handler\n' >&2
    return 0
}

on_exit() {
    saved_rc=$?
    trap - 0
    if cleanup; then
        :
    else
        printf 'Cleanup also failed\n' >&2
    fi
    exit "$saved_rc"
}

trap 'on_exit' 0
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'Demo running; complete normally\n'
exit 0
```

If the shell genuinely receives and handles INT/TERM via its trap, `exit 130`/`exit 143` triggers the shared cleanup path through trap `0`. Real foreground or background jobs may receive signals differently from the shell; **do not assume every Ctrl+C goes through the exact same branch and code** without testing on the target OS/shell.

## 18. Signals Do Not Guarantee Cleanup Completes

`trap` is not a transaction. In the following cases, cleanup may not run or may not finish:

- Process receives `SIGKILL`.
- Power loss or kernel crash.
- System forces termination after a deadline.
- Shell process suffers a fatal error.
- Inside the handler, a cleanup command hangs or receives another signal.
- External resources (network shares, servers) become unreachable.

Therefore, to keep resources safe long-term, add:

1. Temp directories with unique names and proper permissions.
2. Lease/TTL mechanisms for remote resources.
3. Subsequent job runs able to **detect incomplete states**.
4. Cleanup that can be re-run (*idempotent*) if interrupted mid-way.
5. Operational procedures to inspect and clean unreleased resources.
6. Deadlines and monitoring when cleanup hangs.

**Preserving the exit code is part of correctness, not a replacement for failure recovery.**

## 19. Why Should Cleanup Be Idempotent?

An *idempotent* operation can be invoked again without causing unwanted changes after the first successful call. For example, deleting a **properly scoped temp file** with `rm -f "$tmp_file"` can be suitable because once the file is gone, another call normally still succeeds.

However, the following cleanups are **not naturally idempotent**:

- Refunding an account via a transaction lacking an idempotency key.
- Sending multiple "job failed" emails.
- Calling an order-cancellation API whose backend treats each call differently.
- Appending a new billable business log record.

If cleanup has external side effects, you must have a **re-invocation contract**, retry handling, and separate state preservation. Do not toss arbitrary operations into `trap` assuming no testing is needed.

## 20. Canceling Background Jobs: `exit` Does Not Ensure All Children Finished

Example:

```sh
sleep 5 &
child_pid=$!

printf 'Started child %s\n' "$child_pid"

# Script may exit before the child finishes.
```

The shell can leave children running depending on process management and environment. **`break`ing out of a loop** or calling `exit` from an orchestration script does not terminate all children.

If temporary resources are actively used by children, cleaning them too early can corrupt the job mid-run. A strategy must:

- Track PIDs **created by the script itself**.
- Stop accepting new work during shutdown.
- Wait for children to finish, or request cancellation per policy.
- Delete resources only after confirming children no longer need them.
- Preserve **job failure codes and child statuses** per contract.

Do not use `kill -9` on guessed PIDs or unverified process groups; you could terminate the wrong process.

## 21. `wait "$pid"` Also Changes `$?`

With background jobs:

```sh
sh -c 'exit 7' &
first=$!

sh -c 'exit 0' &
second=$!

if wait "$first"; then
    first_rc=0
else
    first_rc=$?
fi

if wait "$second"; then
    second_rc=0
else
    second_rc=$?
fi

printf 'First=%s Second=%s\n' "$first_rc" "$second_rc"
```

Now you have two separate statuses. Never read `$?` at the end and conclude "all children succeeded," because the last command might be `printf` or the `wait` of the succeeding child.

### Error Collection Rules

- Save `$!` right after `&`.
- Wait on each PID inside the shell owning the job.
- Collect codes via `if wait ...; then ... else rc=$?; fi`.
- Aggregate per policy: first failure, last failure, or normalized status.
- When starting cleanup, ensure managed children have been handled or cancelled/awaited per policy.

`wait` with no arguments can wait for children, yet does not yield a useful per-child error list; for strict accuracy, save PIDs.

## 22. Cleanup After Multiple Jobs: Keep the First Error

A simple POSIX pattern without creating files:

```sh
#!/bin/sh

overall=0

sh -c 'exit 7' &
pid_a=$!

sh -c 'exit 0' &
pid_b=$!

sh -c 'exit 9' &
pid_c=$!

for pid in "$pid_a" "$pid_b" "$pid_c"; do
    if wait "$pid"; then
        :
    else
        rc=$?
        if [ "$overall" -eq 0 ]; then
            overall=$rc
        fi
        printf 'Child %s failed with %s\n' "$pid" "$rc" >&2
    fi
done

printf 'Cleanup after all children\n' >&2
exit "$overall"
```

In the `wait` order above, the script returns `7`. This is the **first collected error**, not necessarily the child that **actually exited with an error first**.

If per-job reporting is needed, store `(job_id, pid, status)` in an appropriate structure or write a safe report and then return an aggregate code. Never let a later successful child's `wait` mask an earlier child's failure.

## 23. `set -e` and Cleanup: The Issue Goes Beyond Traps

A script may use:

```sh
set -e
do_work
cleanup
```

If `do_work` returns nonzero in an active `errexit` context, the shell can **exit immediately** and skip normal `cleanup`. If cleanup runs via an exit trap, it still faces status and handler-error concerns that must be managed.

Safer pattern when processing must continue:

```sh
if do_work; then
    work_rc=0
else
    work_rc=$?
fi

if cleanup; then
    cleanup_rc=0
else
    cleanup_rc=$?
fi

exit "$work_rc"
```

When using `set -e`, placing commands permitted to fail inside **explicit conditional branches** prevents the script from skipping cleanup over an expected status.

### Do Not "Disable Error Checking" Recklessly with `|| true`

```sh
do_work || true
```

makes the command list normally return success. Without saving status first, failure info is lost. Only use this when you **genuinely decide to ignore that failure** and have an explicit contract.

## 24. Bash's `trap ERR` Does Not Replace Exit Traps

Bash supports the `ERR` trap:

```bash
trap 'printf "An error was detected\n" >&2' ERR
```

However, `ERR` trap triggering depends on `errexit` context rules, including exceptions in `if`, `while`, `&&`, `||`, `!`, and other constructs. Inheritance of ERR traps into functions, command substitutions, and subshells has its own rules involving options like `errtrace`/`set -E`.

**Never assume an `ERR` trap runs for every nonzero status in every situation.**

Sensible division of roles:

- **`ERR`** (Bash-only): observe/diagnose errors occurring in eligible contexts.
- **`EXIT`/`0`**: perform cleanup along shell exit paths.
- **`work_rc`/`saved_rc` variables**: hold the true result of the work.
- **`INT`, `TERM`**: cancellation policy, if the script needs one.

To log file and line on error, Bash provides `BASH_SOURCE` and `LINENO`, though those are Bash features—not portable POSIX `sh`—and do not automatically solve every stack frame across functions/subshells.

## 25. Pipelines: The Final Status Can Mask a Producer Error

In POSIX shells:

```sh
sh -c 'exit 7' | cat
printf 'Pipeline status=%s\n' "$?"
```

Under standard pipeline rules, the pipeline's status can be that of the **last** command—here `cat`, which may be `0`. Cleanup can preserve **that pipeline status faithfully**, yet the pipeline status itself failed to reflect the producer's failure.

These are two separate layers:

1. **Determine the work status to preserve.**
2. **Keep that status across cleanup.**

An exit trap cannot magically recover code `7` if the script never captured it from the pipeline.

### Bash `pipefail`

Bash provides:

```bash
set -o pipefail

sh -c 'exit 7' | cat
pipeline_rc=$?

printf 'Pipeline status=%s\n' "$pipeline_rc"
```

With `pipefail`, pipeline status reflects the rightmost failing command, or `0` if every command succeeds. **Not every POSIX `sh` supports `pipefail`.** Some shells offer similar features, yet you must check the target runtime.

## 26. `PIPESTATUS`: Capture the Status Array Immediately After a Pipeline in Bash

Bash maintains the special `PIPESTATUS` array holding the statuses of component commands in the most recently completed pipeline.

```bash
#!/usr/bin/env bash

sh -c 'exit 7' | cat
statuses=("${PIPESTATUS[@]}")

printf 'Producer status=%s\n' "${statuses[0]}"
printf 'Consumer status=%s\n' "${statuses[1]}"
```

The key is that:

```bash
statuses=("${PIPESTATUS[@]}")
```

must execute **immediately after the pipeline**. Running even an `echo` or another statement before capturing it can overwrite `PIPESTATUS`.

Afterward, you can determine the job's primary code:

```bash
overall=0

for rc in "${statuses[@]}"; do
    if ((rc != 0)) && ((overall == 0)); then
        overall=$rc
    fi
done

printf 'Cleanup follows\n' >&2
exit "$overall"
```

**Warning:** Bash arrays are not portable to `/bin/sh`. If a tool relies on complex pipelines, explicitly target Bash or use another mechanism to collect per-stage status.

## 27. Command Substitution Also Needs Status Checking

A familiar pattern:

```sh
result=$(run_work)
work_rc=$?
```

In many ordinary cases, the status of an assignment containing command substitution is that of the last substitution in the assignment. However, if you add another command inside the substitution:

```sh
result=$(
    run_work
    printf 'Extra output\n'
)
work_rc=$?
```

`work_rc` may reflect `printf`, not `run_work`.

To preserve failures, separate data and control flow:

```sh
if result=$(run_work); then
    work_rc=0
else
    work_rc=$?
fi
```

`run_work` must have a clear output contract. If output can contain trailing newlines or arbitrary bytes, define the format carefully; command substitution strips trailing newlines and is not a general binary channel.

## 28. Logging in Cleanup: Do Not Let Logs Mask the Original Code

Even a logging function can fail when the disk is full or stderr is closed. Therefore:

```sh
saved_rc=$?

printf 'Task finished with code=%s\n' "$saved_rc" >&2
exit "$saved_rc"
```

has the right order: **capture first, log second, return saved code**.

If you define:

```sh
log_failure() {
    printf 'Error: %s\n' "$1" >&2
}
```

do not write:

```sh
run_work
log_failure "$?"
exit "$?"
```

At the `exit` line, `$?` has become the status of `log_failure`, not `run_work`.

### Separate Logs from Data stdout

If a CLI emits JSON/CSV on stdout, send cleanup lines to stderr:

```sh
printf 'Cleaning resources\n' >&2
```

That lets users redirect stdout for data and stderr for diagnostics. Yet **messages on stderr do not imply status must be nonzero**; pass/fail is governed by the exit code per contract.

## 29. Policy: Should a Cleanup Error Override Status?

When cleanup is mandatory, you can apply the rule:

> Keep the work status if work already failed; if work succeeded yet cleanup failed, return a standardized cleanup error code.

POSIX shell example:

```sh
if sh -c 'exit 0'; then
    work_rc=0
else
    work_rc=$?
fi

if sh -c 'exit 9'; then
    cleanup_rc=0
else
    cleanup_rc=$?
fi

final_rc=$work_rc

if [ "$final_rc" -eq 0 ] && [ "$cleanup_rc" -ne 0 ]; then
    final_rc=4
fi

printf 'Work=%s Cleanup=%s Final=%s\n' \
    "$work_rc" "$cleanup_rc" "$final_rc" >&2

exit "$final_rc"
```

Result: work=`0`, cleanup=`9`, final=`4`. Code `4` is **chosen as the application's cleanup error code**, not set automatically by the OS.

This is a **different policy** from always preserving work status. Document it explicitly in CLI/CI docs. If strict preservation of work status is required, omit that override branch.

## 30. Secret Data Sources and Temp File Permissions

Cleanup often handles temp files holding inputs, tokens, or intermediate results. Deletion is only truly safe when **target and ownership** are known:

- Avoid fixed names in `/tmp` that could be pre-claimed.
- Prefer utilities creating unique files/directories with tight permissions.
- Never write passwords/tokens into cleanup logs.
- Never let arbitrary user-supplied paths reach `rm -rf`.
- Avoid privileged scripts deleting resources inside directories writable by others.
- When handling sensitive data, ordinary `rm` does not guarantee secure erasure of all copies on storage/backups.
- For remote resources, apply separate revoke/TTL policies; deleting a local file does not revoke used credentials.

**Keeping exit codes accurate is essential for spotting cleanup failures**, yet by itself does not prove sensitive data was thoroughly eradicated.

## 31. Phased Cleanup and Ordering Rules

In a real pipeline, cleanup might involve:

1. Stopping acceptance of new work.
2. Waiting for or cancelling active workers.
3. Flushing/closing data streams.
4. Releasing locks.
5. Deleting owned temporary files.
6. Writing summary/logs.

Steps cannot be executed in arbitrary order. For example, deleting a temp input file **before** a worker using it finishes can break the worker. Conversely, waiting forever on a hung worker prevents cleanup from finishing; enforce deadlines/cancellation policies if required.

### Per-Phase Status

When auditing is needed:

```text
work_rc=7
workers_rc=0
flush_rc=0
unlock_rc=9
temp_rc=0
final_rc=7
```

This is an illustrative record. `final_rc` remains `7` under the preserve-work-status policy, while logs point out `unlock=9` needing operational follow-up.

A **single status** cannot encode everything across multiple phases. Use exit codes for concise signaling and logs/reports for context.

## 32. PowerShell: `$?` Differs from `$LASTEXITCODE`

In PowerShell:

- `$?` is a **Boolean** indicating whether the most recent command/statement succeeded per PowerShell rules.
- `$LASTEXITCODE` usually holds the **numeric exit code of the most recent native program** or certain script invocations.
- A cmdlet succeeding after a native call can set `$?` to `$true` without making `$LASTEXITCODE` represent that cmdlet.
- `return` from a function emits output/control, not a native exit code like `exit N`.

Windows example:

```powershell
& $env:ComSpec /d /c 'exit /b 7'

$workCode = $LASTEXITCODE

Write-Output "Cleanup log"
exit $workCode
```

Here `$env:ComSpec` usually points to `cmd.exe` on Windows. Saving `$LASTEXITCODE` right after the native command preserves `7` before calling other cmdlets.

### Do Not Use `$?` as a Numeric Code

```powershell
& $env:ComSpec /d /c 'exit /b 7'
$ok = $?
$code = $LASTEXITCODE
```

`$ok` is a Boolean result, while `$code` is `7` in the example. When preserving the original native code, use `$code` rather than converting a Boolean to `0/1` unless deliberately contracted.

## 33. PowerShell `try/finally`: Cleanup Without Needing `trap EXIT`

PowerShell has the construct:

```powershell
try {
    # Work
}
finally {
    # Cleanup
}
```

`finally` ensures cleanup logic runs when leaving `try` along normal and exception paths managed by the runtime, **not an absolute guarantee against process kills or crashes**.

### Preserving Native Exit Codes Across `finally`

Windows example, modifying no files:

```powershell
$workCode = 1

try {
    & $env:ComSpec /d /c 'exit /b 7'
    $workCode = $LASTEXITCODE
}
finally {
    Write-Information 'Cleanup completed' -InformationAction Continue
}

exit $workCode
```

If the native command returns `7`, `$workCode` holds that value. Commands inside `finally` are not taken as replacement native codes.

**Note:** If the native invocation throws a terminating error or `finally` throws an exception, execution may not reach `exit $workCode`. For strict status preservation, handle cleanup exceptions in a controlled way and establish a single clear exit path.

## 34. PowerShell: Cleanup Can Also Fail

A simple pattern separating work code and cleanup exceptions:

```powershell
$workCode = 1
$cleanupFailed = $false

try {
    & $env:ComSpec /d /c 'exit /b 7'
    $workCode = $LASTEXITCODE
}
finally {
    try {
        Write-Verbose 'Cleanup step' -Verbose

        # Demo: throw a simulated error instead of real file operations.
        throw 'Simulated cleanup failure'
    }
    catch {
        $cleanupFailed = $true
        Write-Warning "Cleanup failed: $($_.Exception.Message)"
    }
}

Write-Output "WorkCode=$workCode CleanupFailed=$cleanupFailed"
exit $workCode
```

Even when cleanup fails, the script still exits with `7` per the **preserve work status** policy.

If the work returned `0` yet mandatory cleanup failed, you can compute:

```powershell
$finalCode = $workCode

if ($finalCode -eq 0 -and $cleanupFailed) {
    $finalCode = 4
}

exit $finalCode
```

This is an intentional contract change. Never call `exit 0` inside `finally` to "make sure the job ends quietly," as it can hide main-task failures.

## 35. PowerShell: Terminating Errors, Non-Terminating Errors, and Native Codes

In PowerShell, not every error throws a terminating exception. Some cmdlets emit a **non-terminating error** and continue. Thus `catch` does not automatically catch all errors unless the command is configured to convert them into terminating errors.

Example when cleaning up a real file:

```powershell
try {
    Remove-Item -LiteralPath $tempFile -ErrorAction Stop
    $cleanupCode = 0
}
catch {
    $cleanupCode = 1
    Write-Warning "Cannot remove temporary file: $($_.Exception.Message)"
}
```

`-ErrorAction Stop` tells many cmdlet errors to become terminating errors for `catch` to handle. `tempFile` must be a script-created, validated path, not arbitrary input.

### Mind Version-Specific Native Error Behavior

PowerShell 7 introduces advanced options/behaviors regarding native-command error handling and `$PSNativeCommandUseErrorActionPreference` in supporting versions. When writing scripts targeting both PowerShell 5.1 and 7, never assume every native nonzero exit emits a terminating exception like a cmdlet.

**Stable pattern:** Invoke the native command, save `$LASTEXITCODE` immediately, classify codes per tool documentation; use `try/catch` for launch/cmdlet errors rather than guessing from logs.

## 36. PowerShell `exit` Inside `try`/`finally`: Be Careful

Construct:

```powershell
try {
    # Work
    exit 7
}
finally {
    # Cleanup
}
```

is handled by PowerShell with its `finally` mechanics, yet becomes harder to control if cleanup also has `exit` branches or throws errors. For automation scripts needing clear status, **prefer one final `exit` point** after work and cleanup are handled, unless you have thoroughly tested your specific runtime's semantics.

An easily auditable pattern:

```powershell
$workCode = 1

try {
    # Run work and assign a numeric status.
    $workCode = 7
}
finally {
    try {
        Write-Verbose 'Cleaning up' -Verbose
    }
    catch {
        Write-Warning $_.Exception.Message
    }
}

exit $workCode
```

If you need to catch errors from `try` and still reach `exit`, add a `catch` block to translate exceptions into a contracted `workCode`; never swallow errors and return `0`.

## 37. CMD/Batch: `%ERRORLEVEL%` Must Be Saved Before Cleanup

In CMD, a program can return a code into `ERRORLEVEL`. Batch pattern:

```bat
@echo off

cmd /d /c exit /b 7
set "work_rc=%ERRORLEVEL%"

echo Cleanup completed
exit /b %work_rc%
```

`set "work_rc=%ERRORLEVEL%"` captures status right after the child CMD. `exit /b %work_rc%` returns the saved code to the caller without intentionally closing the interactive Command Prompt.

### Why Not Do the Reverse?

```bat
cmd /d /c exit /b 7
echo Cleanup completed
exit /b %ERRORLEVEL%
```

The last line relies on status **after cleanup**, not a captured code. Some builtins may not alter `ERRORLEVEL` in every case, yet relying on that detail is fragile. Saving the code immediately makes the contract clear.

## 38. CMD: `setlocal`, `endlocal`, and Preserving Codes

`setlocal` scopes variables in batch files, yet **can also alter `ERRORLEVEL`** when called with certain options. Therefore, enable `setlocal` at the start of the script before main work, and capture status after the work.

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

cmd /d /c exit /b 7
set "work_rc=%ERRORLEVEL%"

call :cleanup
set "cleanup_rc=%ERRORLEVEL%"

echo Work=%work_rc% Cleanup=%cleanup_rc%
endlocal & exit /b %work_rc%

:cleanup
echo Cleanup step
exit /b 0
```

Here:

1. `setlocal` runs **before** the work.
2. `work_rc` is saved right after the child CMD.
3. `call :cleanup` executes the subroutine and returns.
4. `cleanup_rc` is saved separately.
5. `endlocal & exit /b %work_rc%` expands `%work_rc%` **before `endlocal` discards local variables**, then returns code `7`.

**Never put `exit /b 0` inside a cleanup branch if you expect the batch's final status to always reflect the main task.** Each subroutine has its own code; the main script chooses what status to return externally.

## 39. CMD: Parse-Time Pitfall Inside `(...)` Blocks

In CMD, `%VAR%` is usually expanded when the parser reads **the entire parenthesized block**, before commands inside run. Error-prone example:

```bat
@echo off

(
    cmd /d /c exit /b 7
    set "work_rc=%ERRORLEVEL%"
    echo Captured=%work_rc%
)
```

Due to early expansion, `%ERRORLEVEL%` and `%work_rc%` may hold **stale values**.

Two ways to handle it:

1. **Capture status outside the block**, as in the previous patterns.
2. Enable delayed expansion at the top of the batch and use `!ERRORLEVEL!`/`!work_rc!` inside the block.

Example:

```bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

(
    cmd /d /c exit /b 7
    set "work_rc=!ERRORLEVEL!"
    echo Work status=!work_rc!
)

endlocal & exit /b %work_rc%
```

Delayed expansion can cause issues with data containing `!` characters. Enable it only when you understand the data and syntax; never blindly enable delayed expansion on arbitrary filenames or input strings.

## 40. Quick Comparison: POSIX sh, Bash, PowerShell, and CMD

| Goal | POSIX sh | Bash | PowerShell | CMD/Batch |
| --- | --- | --- | --- | --- |
| Read status of just-run task | `$?` | `$?` | `$LASTEXITCODE` for native; Boolean `$?` | `%ERRORLEVEL%` in proper context |
| Save code | `rc=$?` | `rc=$?` | `$rc = $LASTEXITCODE` | `set "rc=%ERRORLEVEL%"` |
| Clean up on shell exit | `trap '...' 0` | `trap '...' EXIT` | `try/finally` for execution block | Subroutine/common exit path |
| Exit keeping code | `exit "$rc"` | `exit "$rc"` | `exit $rc` | `exit /b %rc%` |
| Collect background status | `wait "$pid"` | `wait "$pid"`, extensions | `Wait-Job`/process `ExitCode` per mechanism | Limited; prefer another manager tool |
| Earlier pipeline stage failed | Collect separately by design | `pipefail`, `PIPESTATUS` | Object/native pipelines have distinct rules | CMD pipelines can mask earlier status |
| Cancellation signals | `trap INT TERM`, with limits | `trap`, `ERR`, `EXIT` | Distinct event/process cancellation | Ctrl+C, `taskkill`, distinct Windows mechanics |

**Do not copy one shell's examples verbatim to another shell.** Syntax and error models differ even when the goal "preserve status after cleanup" is the same.

## 41. CI/CD: The Final Status Is the Contract with the Runner

Most runners orchestrate jobs based on the **exit code of the main process** launched by the step. Therefore:

- Main tool fails, cleanup succeeds, script returns `0` → CI may report a **false pass**.
- Main tool succeeds, cleanup warns, script returns `9` → CI may report **fail**, even if business rules treat the cleanup warning as non-fatal.
- Script cancelled, handler returns `0` → CI may record "succeeded" instead of "cancelled/failed."
- Background worker fails yet is not `wait`ed on → runner remains unaware of that failure.
- Pipeline has succeeding consumer yet failing producer → pipeline status masks failure before cleanup.

### Sample Status Contract for a Step

```text
0 = completed work and mandatory conditions
2 = invalid arguments
3 = failed to prepare environment/resources
4 = mandatory cleanup failed after work succeeded
7 = primary processing failure per contract
130 = user cancelled with INT, if script adopts this convention
143 = received TERM, if script adopts this convention
```

This is an **application-defined contract example**, not a universal table across all programs. Before standardizing, distinguish which codes belong to child tools and which belong to the wrapper script.

## 42. Complete Test: Simulated Cleanup Without Touching Files

This is the safest practice exercise: cleanup only logs and returns a simulated status.

Save as `preserve-status.sh`:

```sh
#!/bin/sh

if [ "$#" -ne 2 ]; then
    printf 'Usage: sh %s WORK_RC CLEANUP_RC\n' "$0" >&2
    exit 2
fi

case $1 in
    0|7) work_choice=$1 ;;
    *) printf 'WORK_RC must be 0 or 7\n' >&2; exit 2 ;;
esac

case $2 in
    0|9) cleanup_choice=$2 ;;
    *) printf 'CLEANUP_RC must be 0 or 9\n' >&2; exit 2 ;;
esac

cleanup() {
    printf 'Cleanup simulated, desired code=%s\n' "$cleanup_choice" >&2
    return "$cleanup_choice"
}

on_exit() {
    original=$?
    trap - 0

    if cleanup; then
        cleanup_rc=0
    else
        cleanup_rc=$?
    fi

    printf 'Original=%s Cleanup=%s\n' \
        "$original" "$cleanup_rc" >&2

    exit "$original"
}

trap 'on_exit' 0

# A child process that only returns a code without touching the filesystem.
sh -c 'exit "$1"' sh "$work_choice"
exit "$?"
```

### Run Four Cases

```sh
sh './preserve-status.sh' 0 0
printf 'Observed=%s\n' "$?"

sh './preserve-status.sh' 7 0
printf 'Observed=%s\n' "$?"

sh './preserve-status.sh' 0 9
printf 'Observed=%s\n' "$?"

sh './preserve-status.sh' 7 9
printf 'Observed=%s\n' "$?"
```

Expected:

| Work choice | Cleanup choice | Script exit code |
| ---: | ---: | ---: |
| `0` | `0` | `0` |
| `7` | `0` | `7` |
| `0` | `9` | `0` under **always preserve work status** policy |
| `7` | `9` | `7` |

This script verifies the **code-preservation policy** without creating/deleting files, sending signals, or risking resources.

## 43. Try Changing the Policy: Mandatory Cleanup

If the requirement says cleanup must not fail when work succeeded, replace only the status computation in `on_exit()` of the exercise:

```sh
final_rc=$original

if [ "$final_rc" -eq 0 ] && [ "$cleanup_rc" -ne 0 ]; then
    final_rc=4
fi

exit "$final_rc"
```

Expected table then becomes:

| Work | Cleanup | Final |
| ---: | ---: | ---: |
| `0` | `0` | `0` |
| `7` | `0` | `7` |
| `0` | `9` | `4` |
| `7` | `9` | `7` |

When both fail (`work=7` and `cleanup=9`), the final status remains `7`, while `cleanup=9` appears in the logs. If another reporting style is needed, **design the contract up front**, never letting the last-executed command silently dictate the status.

## 44. Testing Signals and Cancellation Without Affecting Other Processes

Signal experiments should run strictly inside a **private lab shell/process**, using only the lab task's own PID. Never send signals to PIDs picked ambiguously from a process list.

A simple Bash/POSIX example runnable in a test terminal:

```sh
#!/bin/sh

on_exit() {
    rc=$?
    trap - 0
    printf 'Exiting with status %s\n' "$rc" >&2
    exit "$rc"
}

trap 'on_exit' 0
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'Press Ctrl+C if the shell and terminal support it\n'
sleep 10
```

When pressing Ctrl+C, the shell and foreground program may both receive the signal per job-control/terminal semantics. **Do not claim every shell runs traps and returns 130 identically in all contexts.** For automated tests, use a dedicated harness that creates a proper process group and collects status per target OS.

If Ctrl+C or TERM fails to trigger the handler as expected, inspect parent/child relationships, process groups, and the environment instead of "fixing" code by catching every signal and calling `exit 0`.

## 45. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading `$?` after cleanup `printf`. | Work code lost. | Save `work_rc=$?` right after work. |
| Argumentless `exit` after cleanup. | May return cleanup/last command's status. | `exit "$work_rc"`. |
| Saving status **after** trap prints logs. | Handler sees log command's status. | `saved_rc=$?` as very first statement. |
| Assuming every exit trap resets status to `0`. | Misunderstands trap semantics. | Separate natural traps from buggy `exit` calls. |
| Using `if ! work; then rc=$?`. | Collects inverted status. | Use `if work; then ... else rc=$?`. |
| Enabling `set -e` then `work; rc=$?`. | Can exit before capturing. | Put work inside `if` and handle explicitly. |
| `trap ERR` replacing cleanup. | Misses contexts where ERR does not trigger. | Use exit trap for cleanup and explicit status. |
| Cleanup fails yet script always returns `0`. | Masks mandatory errors. | Document policy; optionally return cleanup code when work=0. |
| Cleanup deletes resources while child still uses them. | Worker fails, data lost. | Wait/cancel children properly before deleting. |
| `kill` on unowned PID. | Can terminate wrong process. | Manage only script-created PIDs with clear signal policy. |
| Using `rm -rf "$dir"` with empty/wrong variable. | Risk of deleting out-of-scope data. | Private temp, validate paths/perms, avoid blind recursion. |
| `wait` on children then reading `$?` once at end. | Loses earlier child's failure. | Collect status for each PID. |
| Pipeline without `pipefail` assumed to succeed everywhere. | Producer error masked. | Collect status per shell/tool. |
| Reading `PIPESTATUS` after calling `echo`. | Status array overwritten. | Copy immediately after pipeline. |
| PowerShell treating `$?` as numeric exit code. | Confuses Boolean with native code. | Save `$LASTEXITCODE` right after native command. |
| PowerShell `finally` throws unexpected error. | Never reaches intended `exit`. | Catch cleanup errors and report separately. |
| CMD `setlocal` after work before saving ERRORLEVEL. | Original status lost. | `setlocal` at top, capture `work_rc` immediately. |
| CMD `%ERRORLEVEL%` inside a pre-parsed block. | Reads stale value. | Capture outside block or use controlled delayed expansion. |
| CI only greps stdout for "Done". | False success signal. | Rely on exit status and explicit contract. |

## 46. Self-Check Exercises

### Exercise 1 — Identify the Code-Masking Bug

```sh
sh -c 'exit 7'
printf 'Cleanup\n'
```

**Question:** Why can this script terminate with `0`?

**Answer:** The default exit status is usually that of the final `printf`, not the child process that returned `7`.

### Exercise 2 — Minimal Fix

**Question:** Rewrite the example above so it still prints the cleanup notice yet returns `7`.

**Answer:**

```sh
sh -c 'exit 7'
rc=$?
printf 'Cleanup\n'
exit "$rc"
```

### Exercise 3 — Statement Order Inside an Exit Trap

**Question:** Why, in `trap '...' 0`, must you save `saved_rc=$?` before `echo`, `rm`, or `wait` commands?

**Answer:** Because those commands can alter `$?`. If captured afterward, you may get cleanup's code instead of the pre-trap code.

### Exercise 4 — `if ! work`

**Question:** When `work` returns `7`, why is `$?` inside the `then` branch of `if ! work; then ...` normally `0`?

**Answer:** The `!` operator inverts the status before `if` evaluates the condition. Use `if work; then rc=0; else rc=$?; fi` to keep the original number.

### Exercise 5 — `set -e`

**Question:** Why does `set -e; work; rc=$?` fail to guarantee the assignment runs?

**Answer:** `work` can return nonzero in an active `errexit` context, causing the shell to exit immediately. Place it inside `if` to handle status intentionally.

### Exercise 6 — Cleanup Failure

**Question:** Under the "always preserve work status" policy, what is the final result when work=`0`, cleanup=`9`?

**Answer:** `0`, yet you must log the cleanup error so operations see the incident. If cleanup is mandatory, publish a different policy.

### Exercise 7 — Mandatory Cleanup

**Question:** Under the policy "if work failed keep work code; if work succeeded yet cleanup failed return `4`," what are the results for `(7,9)` and `(0,9)`?

**Answer:** `(7,9)` returns `7`; `(0,9)` returns `4`.

### Exercise 8 — `trap 0`

**Question:** What is the purpose of `trap 'on_exit' 0` in POSIX shells?

**Answer:** Runs an exit handler when the shell terminates under conditions where the exit condition applies, commonly used for final cleanup.

### Exercise 9 — `SIGKILL`

**Question:** Can you guarantee `trap EXIT` runs when a process receives `SIGKILL`?

**Answer:** No. `SIGKILL` cannot be caught; cleanup is also not guaranteed on power loss or crashes.

### Exercise 10 — Child Status

**Question:** Two background children return `7` and `0` respectively. Why is `wait` with no arguments insufficient to tell which child failed?

**Answer:** It does not return an individual list of each child's code. Save each `$!`, call `wait "$pid"`, and capture status for each PID.

### Exercise 11 — `PIPESTATUS`

**Question:** In Bash, when must `"${PIPESTATUS[@]}"` be copied?

**Answer:** **Immediately after the pipeline** being inspected, before any other command can alter the status array.

### Exercise 12 — PowerShell Native Command

**Question:** When `cmd.exe` returns `7`, which PowerShell variable should be captured to preserve the exact number `7`?

**Answer:** `$LASTEXITCODE`, immediately after the native call. `$?` is Boolean.

### Exercise 13 — PowerShell `finally`

**Question:** If a cmdlet inside `finally` throws an unexpected terminating error, will the subsequent `exit $workCode` always run?

**Answer:** Not guaranteed. Handle cleanup exceptions (`try/catch` internally or another error policy) so the status-return path remains clear.

### Exercise 14 — CMD and `endlocal`

**Question:** Why use `endlocal & exit /b %work_rc%` after saving the code inside a `setlocal` scope?

**Answer:** `%work_rc%` is expanded before `endlocal` discards local variables, then `exit /b` returns the saved code to the caller.

### Exercise 15 — CMD `(...)` Blocks

**Question:** Why can `%ERRORLEVEL%` inside the same block as the just-run program hold a stale value?

**Answer:** CMD normally expands `%VAR%` when parsing the entire block. Capture outside the block or use controlled delayed expansion.

### Exercise 16 — Cleanup and Path Safety

**Question:** Why is `trap 'rm -rf "$dir"' EXIT` dangerous if `dir` could come from user input?

**Answer:** The path may be empty, wrong, point out of scope, or be altered via symlinks; recursive deletion can destroy data. Manage only script-created resources and verify exact targets.

### Exercise 17 — Sourced Scripts

**Question:** What can a library file calling `exit "$rc"` inside cleanup cause if a user runs `. ./library.sh`?

**Answer:** It can terminate the caller's shell because sourcing executes in the current shell. Libraries should return errors via functions/`return` per contract, never arbitrarily calling `exit`.

### Exercise 18 — Logs and Status

**Question:** Why does a `Cleanup completed` line not prove the job succeeded?

**Answer:** Logs are data on stdout/stderr, not an exit code. Work may have failed earlier; inspect the contracted exit code.

## 47. Pre-CI/CD Checklist

- [ ] Identified the **main work code** that must be preserved?
- [ ] Saved `$?`/`$LASTEXITCODE`/`%ERRORLEVEL%` **immediately after** the task?
- [ ] Confirmed no logging, cleanup, or condition checks run before saving status?
- [ ] If using `trap`, captured status **first inside the handler**?
- [ ] Does the exit handler have one explicit exit-code return `exit "$saved_rc"`?
- [ ] Assessed risk of handler reentrancy or signal interruption mid-way?
- [ ] Defined the policy when cleanup itself fails?
- [ ] Confirmed whether cleanup is mandatory for business success criteria?
- [ ] Checked cleanup errors without accidentally overwriting work code?
- [ ] Awaited/collected status for all children/background jobs before deleting resources?
- [ ] On cancellation, stopped accepting work and managed children per clear policy?
- [ ] Accounted for `SIGKILL`, crashes, deadlines, and traps not running?
- [ ] Secured temp file paths, permissions, and avoided reckless `rm -rf`?
- [ ] Distinguished pipeline/producer failures from the last command's status?
- [ ] If using Bash `PIPESTATUS`, copied immediately after the pipeline?
- [ ] If using `set -e`, placed commands permitted to fail inside `if`?
- [ ] If using PowerShell, distinguished `$LASTEXITCODE` and `$?`?
- [ ] If using CMD, accounted for `setlocal`, `endlocal`, and `%ERRORLEVEL%` in blocks?
- [ ] Tested work=0/7 and cleanup=0/9 in an isolated harness?
- [ ] Verified the actual code received by the CI runner, not just log text?

## 48. Summary

**The core principle is: capture the main work's exit code before cleaning up, run cleanup intentionally, and then return the captured code.** In POSIX `sh`/Bash, that is typically `work_rc=$?` right after the work, or `saved_rc=$?` at the top of an exit trap, ending with `exit "$saved_rc"` so logging/file deletion cannot alter the outcome.

Exit traps (`trap ... 0` or `trap ... EXIT`) consolidate cleanup in one place, yet are neither transactions nor guarantees against `SIGKILL`, power loss, I/O errors, or every cancellation mode. If cleanup also fails, **record that error separately and document your policy**: keep work status, or switch to a cleanup error code only when work itself succeeded.

When a script runs pipelines or background jobs, **collect the true work status first**, via `pipefail`/`PIPESTATUS` or `wait "$pid"` as appropriate. In PowerShell, save the native command's `$LASTEXITCODE` before `finally`; in CMD, save `%ERRORLEVEL%` before `call :cleanup` and return via `endlocal & exit /b %work_rc%`.

A reliable script not only cleans up resources tidily, it also **never distorts the failure/success signal that parent programs and CI/CD rely on to make decisions**.
