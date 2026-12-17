# Limiting Concurrent Processes

> **Chapter:** Processes and Jobs
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment via the shell, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice scripting, process control, configuring PATH, and distinguishing Bash from PowerShell for safe, testable automation.

A script needs to process 200 log files or invoke a validation tool across hundreds of directories. Running sequentially can be slow because each program must finish before the next starts. Yet appending `&` to **every** command can spawn hundreds of processes simultaneously, exhausting RAM, file descriptors, service connections, or account process limits. Sometimes the machine stays up while output files get overwritten; sometimes CI reports success before background tasks even finish.

The solution is to **limit the number of concurrent tasks**: allow at most $N$ active jobs at a time, queue remaining items until a slot frees up, collect all **exit codes**, and clean up safely. This is script-level orchestration, distinct from OS-enforced total PID limits or physical CPU core counts.

This lesson builds from POSIX `sh` and Bash with `&`, `$!`, and `wait`, then extends to `wait -n`, `xargs -P`, GNU Parallel, PowerShell 7, and Windows orchestration tools. All main hands-on examples use simulated jobs with `sleep` and `printf`, without making network calls, deleting files, or launching heavy workloads.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **process**, **shell job**, **thread**, **runspace**, and **logical task**.
2. Explain why a concurrency limit is needed even on machines with many CPUs.
3. Launch background commands with `&`, capture PIDs with `$!`, and wait accurately with `wait "$pid"`.
4. Understand why `wait` without arguments cannot replace per-job status checks.
5. Build a **portable concurrency limiter in POSIX sh** without Bash arrays or `wait -n`.
6. Recognize the **head-of-line blocking** effect in launch-order wait queues.
7. Use Bash's `wait -n` when appropriate, understanding version limits and failure-code collection.
8. Distinguish `xargs -P`, GNU Parallel, and manual shell job management.
9. Explain PowerShell 7's `ForEach-Object -Parallel -ThrottleLimit` and how it differs from `Start-Job`.
10. Distinguish concurrency limits, rate limits, CPU quotas, memory limits, and PID limits.
11. Handle launch failures, exit codes, signals, logs, and cleanup without orphaning jobs.
12. Test scripts with limit `1`, limits smaller than total jobs, failing jobs, and out-of-order completions.

## 2. The Problem: Sequential, Unbounded, and Bounded

Suppose there are eight independent tasks, each taking roughly one second of I/O wait.

**Sequential execution:**

```sh
for item in 1 2 3 4 5 6 7 8; do
    printf 'Start item %s\n' "$item"
    sleep 1
done
```

`sleep` merely simulates waiting; real tasks might read logs, fetch data, or invoke a validated utility. Each iteration waits for the previous one to finish before starting.

**Unbounded background execution:**

```sh
for item in 1 2 3 4 5 6 7 8; do
    (
        printf 'Start item %s\n' "$item"
        sleep 1
    ) &
done

wait
```

All eight job groups can launch almost simultaneously. For eight simulated jobs, this is usually harmless; for 80,000 real jobs, it can trigger an outage. Furthermore, bare `wait` at the end **does not guarantee the final exit code represents every failed child**.

**Bounded execution:** Launch at most, say, three jobs. Once the orchestrator observes one job finish, it permits the next job to launch. Desired outcomes:

- Never more than three jobs actively started by the orchestrator at once.
- Every job is waited on or canceled under an explicit policy.
- One job's failure is never masked by a succeeding `printf` command.
- Scheduling order does not silently corrupt business data.

## 3. Distinguishing Process, Job, and Concurrency Slot

A **process** is an OS-managed execution entity with an identifier such as a PID on many systems. A **shell job** is the unit tracked by a shell for foreground/background execution; a job can contain **multiple processes** if it is a pipeline. **Threads** live inside a process; one tool may use many threads while counting as just one shell job. A **logical task** is an application unit of work that may involve multiple processes, threads, or network requests.

| Unit | Example | What a Semaphore/Job Limiter Normally Controls |
| --- | --- | --- |
| **Shell job** | `process_one "$file" &` | Number of jobs the script allows to start. |
| **OS process** | `gzip`, `sort`, `curl` | May exceed shell job count because a job can spawn child programs. |
| **Thread** | An extraction tool spawning eight worker threads. | Not automatically capped by a shell job limit. |
| **PowerShell runspace** | One `ForEach-Object -Parallel` iteration. | Concurrent runspaces/scriptblocks per `ThrottleLimit`. |
| **Service request** | One job firing five parallel HTTP requests. | Need not equal the number of running jobs. |

**Contract precision matters:** "This script runs at most 4 concurrent jobs" does not mean "the system has at most 4 PIDs" or "at most 4 HTTP requests." Any reasoning about CPU, RAM, and subprocesses must account for what each job executes internally.

## 4. Why Not Pick the Largest Possible N?

Concurrency limits are a balancing trade-off:

- **CPU-bound:** Too large an N causes core contention, context-switching overhead, and higher RAM usage.
- **I/O-bound:** Moderate N can hide disk/network latency and reduce total wall time.
- **Memory limits:** Each job might spike to hundreds of MB, making N=20 impossible on small hosts.
- **OS resources:** Processes, file descriptors, sockets, and handles all have finite limits.
- **External services:** Databases, APIs, or shared servers may reject connections or throttle traffic.
- **Cost and data safety:** Concurrent jobs might write to the same file, table, or storage object.

For instance, if each job peaks around 300 MiB of RAM, eight jobs can require roughly 2,400 MiB **for that memory alone**. This is a rough planning estimate, not a precise guarantee; OS memory, buffers, and child processes also consume RAM.

A reasonable starting value for labs is **2 or 3**, followed by empirical measurement on real workloads. There is no single magic number valid for every system.

## 5. Visualizing a Three-Slot Limiter

```mermaid
flowchart LR
    Q["Queue: T4, T5, T6, ..."]
    S["Orchestrator: max 3 slots"]
    A["Slot 1: T1"]
    B["Slot 2: T2"]
    C["Slot 3: T3"]
    W["Wait for completion and collect status"]
    N["Dispatch next task"]

    Q --> S
    S --> A
    S --> B
    S --> C
    A --> W
    B --> W
    C --> W
    W --> N --> S
```

Core components:

1. **Finite input or controlled queue.**
2. **Validated limit N** greater than 0.
3. **Active-job tracker.**
4. **Completion mechanism** (`wait`, job status, event/callback).
5. **Error policy:** continue collecting results, stop admitting new work, or cancel.
6. **Isolated outputs and logs** so jobs never overwrite one another.

Whenever a slot frees up, the orchestrator may launch a new job. A sound design preserves the invariant: **the number of launched jobs not yet recorded as finished never exceeds N**.

## 6. `&`: Launching Asynchronously in POSIX sh/Bash

Placing `&` after a command list tells the shell not to wait for completion before continuing:

```sh
sh -c 'sleep 1; printf "Child completed\n"' &
pid=$!

printf 'Background PID: %s\n' "$pid"
```

Immediately after `&`, `$!` holds the PID of the most recent asynchronous job in shell context. **Save it immediately** because another background command will overwrite `$!`.

Pattern for launching multiple jobs:

```sh
sleep 2 &
pid_a=$!

sleep 1 &
pid_b=$!

printf 'Started jobs: %s, %s\n' "$pid_a" "$pid_b"
```

### Key Points to Remember

- `&` does not turn the inner program into "single-threaded only."
- A backgrounded command can still spawn multiple child processes.
- A background launch may be reported by the shell as launched successfully **even if the task itself fails later**.
- `$!` does not hold an exit code; it holds a **PID/process identifier** for waiting or job management.
- If pipelines are used, how jobs/PIDs are tracked depends on the shell and pipeline structure.
- `&` does not make output safe when multiple jobs print or write to the same destination.

## 7. `wait "$pid"`: Getting the True Outcome of a Background Job

When running:

```sh
sh -c 'exit 7' &
pid=$!

wait "$pid"
code=$?

printf 'Child status: %s\n' "$code"
```

the result is typically `Child status: 7`. `wait` waits for the specified job/process per shell semantics and returns its status.

### Never Confuse PID With Exit Code

| Value | Meaning |
| --- | --- |
| `$!` | PID of the newly created background task. |
| `wait "$pid"` | Synchronizes on completion of the specified job. |
| `$?` right after `wait` | Exit status of `wait`, typically reflecting that job's outcome. |
| `code=$?` | Saves status so subsequent log commands do not overwrite it. |

If `wait "$pid"` receives a PID not in the current shell's waitable job list, it can return an error code of its own. Never grab a PID from `ps` or a stale file assuming any shell can `wait` on it.

### `wait` Without Arguments Is Not a Collective Error Collector

```sh
sh -c 'exit 7' &
sh -c 'exit 0' &

wait
printf 'wait returned %s\n' "$?"
```

In POSIX shells, `wait` **without arguments** waits for all known asynchronous jobs and normally **returns `0` on normal wait completion**, without aggregating individual non-zero codes. To know which job failed, **save each PID and call `wait "$pid"` individually**.

## 8. An Unbounded Script Is Not Safe Enough

The snippet below shows an orchestration bug:

```sh
for item in 1 2 3 4 5 6 7 8; do
    process_item "$item" &
done

printf 'All items completed\n'
```

There are at least two problems:

1. The completion message can print while jobs are still active.
2. There is no cap on launched jobs, nor any step collecting each job's status.

Adding a single `wait` at the end still leaves the **concurrency limit** unsolved, and child failures can still go misinterpreted.

**Never test loops with thousands of real jobs** on a shared machine. When practicing, use a handful of jobs with `sleep` and `printf` as in the examples below.

## 9. Simplest Approach: Processing in Batches (*Batch Waves*)

Idea: launch at most N jobs, wait for **that entire wave** to complete, then launch the next wave.

POSIX `sh` example with three jobs per batch:

```sh
#!/bin/sh

run_demo() {
    item=$1
    printf 'Start %s\n' "$item"
    sleep 1
    printf 'Done %s\n' "$item"
}

set --                       # List of PIDs in the current batch.
batch_count=0
limit=3
overall=0

for item in 1 2 3 4 5 6 7; do
    run_demo "$item" &
    set -- "$@" "$!"
    batch_count=$((batch_count + 1))

    if [ "$batch_count" -ge "$limit" ]; then
        for pid in "$@"; do
            if wait "$pid"; then
                :
            else
                rc=$?
                [ "$overall" -ne 0 ] || overall=$rc
            fi
        done

        set --
        batch_count=0
    fi
done

# Wait for the final partial wave that may have fewer than limit jobs.
for pid in "$@"; do
    if wait "$pid"; then
        :
    else
        rc=$?
        [ "$overall" -ne 0 ] || overall=$rc
    fi
done

exit "$overall"
```

### Why Is This Script Portable?

- Uses POSIX shell `for`, `&`, `$!`, `wait`, `set --`, `"$@"`, and `$((...))` arithmetic.
- Needs neither Bash arrays nor `wait -n`.
- PIDs are stored as positional parameters of the **example script**, avoiding word-splitting on spaces.
- Every job is `wait`ed **exactly once** on the normal path.
- Non-zero statuses are captured in the `else` branch of `if wait`.

**Note:** `set --` replaces the current shell's positional parameters `$1`, `$2`, etc. This example intentionally omits CLI arguments; when adapting into a script taking arguments, **save or parse initial parameters before using `set --`**, or track PIDs inside an isolated function/subshell.

## 10. Downside of Batching: Waiting on the Slowest Job

Suppose `limit=3` with job durations:

| Job in Batch | Hypothetical Duration |
| --- | ---: |
| A | 5 seconds |
| B | 1 second |
| C | 1 second |

With batching, job D cannot start until **A, B, and C have all finished**. Two slots sit idle after one second without pulling new work.

Still, batching has notable advantages:

- Simple to implement and test.
- Correctness of the concurrency bound is obvious.
- Needs no mechanism to discover whichever job finished first.
- Fits small task counts, uniform runtimes, or when barrier synchronization per wave is desired.

When task durations vary widely, a **sliding window** or **dynamic worker pool** utilizes capacity better.

## 11. Sliding Window in POSIX sh: Wait on the Oldest PID

You can maintain up to N tracked PIDs. Each time N is reached, wait on the **oldest PID**, drop it from the list, and launch the next job.

```sh
#!/bin/sh

limit=3
overall=0
set --

run_demo() {
    item=$1
    printf 'Start item=%s\n' "$item"
    sleep 1 || return 9
    printf 'Done item=%s\n' "$item"
    return 0
}

for item in 1 2 3 4 5 6 7 8; do
    run_demo "$item" &
    set -- "$@" "$!"

    if [ "$#" -ge "$limit" ]; then
        oldest=$1
        shift

        if wait "$oldest"; then
            :
        else
            rc=$?
            [ "$overall" -ne 0 ] || overall=$rc
        fi
    fi
done

for pid in "$@"; do
    if wait "$pid"; then
        :
    else
        rc=$?
        [ "$overall" -ne 0 ] || overall=$rc
    fi
done

exit "$overall"
```

### Limiter Invariants

- After each `set -- "$@" "$!"`, the PID list may reach `limit`.
- Before the loop launches another job, if N is reached, the script **waits on and removes one PID from the list**.
- Consequently, the count of "launched but not yet reaped" jobs never exceeds N.
- A faster job may already have finished while remaining in the list until it reaches the front to be `wait`ed and removed. That **lowers throughput**, without ever exceeding the limit.

### Still Not an Optimal Dynamic Worker Pool

If the first job is very slow while later jobs finish fast, the script still waits on the first PID before reusing that slot. That is **head-of-line blocking**. To refill a slot the instant **any** job finishes requires `wait -n`, a FIFO/semaphore, or a carefully designed worker pool/event loop.

Even though suboptimal, FIFO PID sliding windows are a valuable step forward because they work in plain POSIX shell and collect every child's status.

## 12. Complete Script: Bounding Concurrency and Propagating Errors

The following example is the **core hands-on lab**. It accepts concurrency levels `1`, `2`, `3`, or `4`; runs eight simulated jobs where job `5` **intentionally returns code `5`** to verify failures are not masked. It accesses no network, creates no files, and deletes no data.

Save as `bounded-demo.sh`:

```sh
#!/bin/sh

# Demo accepts a small fixed set of values to avoid typos,
# zero limits, oversized values, and leading-zero parsing quirks.
if [ "$#" -ne 1 ]; then
    printf 'Usage: sh %s MAX_JOBS (1..4)\n' "$0" >&2
    exit 2
fi

case $1 in
    1|2|3|4)
        limit=$1
        ;;
    *)
        printf 'MAX_JOBS must be 1, 2, 3 or 4\n' >&2
        exit 2
        ;;
esac

run_demo() {
    job_id=$1
    printf '[%s] START\n' "$job_id"

    case $job_id in
        2|6)
            sleep 2 || return 9
            ;;
        *)
            sleep 1 || return 9
            ;;
    esac

    if [ "$job_id" -eq 5 ]; then
        printf '[%s] DEMO FAILURE\n' "$job_id" >&2
        return 5
    fi

    printf '[%s] DONE\n' "$job_id"
    return 0
}

overall=0
set --

for job_id in 1 2 3 4 5 6 7 8; do
    run_demo "$job_id" &
    child_pid=$!
    set -- "$@" "$child_pid"

    if [ "$#" -ge "$limit" ]; then
        oldest_pid=$1
        shift

        if wait "$oldest_pid"; then
            :
        else
            rc=$?
            printf 'Child PID %s returned %s\n' \
                "$oldest_pid" "$rc" >&2
            if [ "$overall" -eq 0 ]; then
                overall=$rc
            fi
        fi
    fi
done

# Collect statuses of remaining jobs.
for child_pid in "$@"; do
    if wait "$child_pid"; then
        :
    else
        rc=$?
        printf 'Child PID %s returned %s\n' \
            "$child_pid" "$rc" >&2
        if [ "$overall" -eq 0 ]; then
            overall=$rc
        fi
    fi
done

printf 'All scheduled jobs accounted for; result=%s\n' \
    "$overall" >&2

exit "$overall"
```

Run:

```sh
sh './bounded-demo.sh' 3
result=$?
printf 'Script exit status: %s\n' "$result"
```

### What to Observe

- At most three jobs started by the script run before waiting to free a slot.
- `START` and `DONE` lines can **interleave out of item order**.
- Job `5` returns code `5`; all remaining jobs still have their statuses collected under this example's **continue-on-error** policy.
- The final line prints `result=5` and the caller receives exit status `5`, not `0`.
- There is no bare `wait` without arguments trying to "summarize errors" ambiguously.

### Why Restrict `MAX_JOBS` to 1..4?

The example deliberately restricts the input domain. A general-purpose implementation must also handle leading zeros, overly large numbers, negative numbers, arithmetic errors, and resource-based maximums. Validating against a small set makes the example easy to audit rather than pretending to be a production scheduler library.

## 13. Status Design: First Error, Last Error, or Aggregated Result?

With multiple children, you must decide **which status to return**:

| Policy | Expression | Trade-offs |
| --- | --- | --- |
| **Keep first non-zero collected** | `if overall = 0 then overall = rc` | Simple, returns non-zero on failure; code is not guaranteed to be the earliest failure in wall time. |
| **Keep last non-zero** | Overwrite `overall = rc` on each error | Loses info about earlier failures. |
| **Count failures, return normalized code** | `exit 1` on any failure, `exit 0` otherwise | Consistent for CI, though individual child codes must be logged. |
| **Write detailed report** | Record ID, PID, status, duration to structured data | Richer yet more complex; requires safe concurrent writes. |
| **Fail-fast** | On failure, stop admitting new jobs and optionally cancel running ones | Reduces wasted work, though cleanup/cancellation is complex. |

In `bounded-demo.sh`, `overall` is the **first error code in `wait` order**, not necessarily the first job chronologically to fail. That is a transparent convention; another system might emit a report and exit `1`.

**Never assume a job returning `1` is always a system failure.** For instance, `grep` returns `1` when no pattern matches; in a "no errors in logs" check, that may mean **success**. Workers should translate tool codes into task-level status contracts before passing them up to a scheduler.

## 14. Why Use `if wait ...; then ... else ... fi`?

Some scripts enable `set -e` (*errexit*) and write:

```sh
wait "$pid"
rc=$?
```

If the child returns non-zero, the shell can **exit immediately at `wait`** under `set -e`, skipping status collection for all remaining children.

Clearer form:

```sh
if wait "$pid"; then
    rc=0
else
    rc=$?
fi
```

`wait` is evaluated as the `if` condition, allowing **explicit error handling**. Meanwhile, `rc=$?` inside `else` captures the exact code of the failed `wait`.

### Do Not Negate When Capturing the Original Code

Error-prone pattern:

```sh
if ! wait "$pid"; then
    rc=$?
fi
```

Inside the `then` branch, `$?` is typically the status **after the `!` negation**, not the child's original error code. When you need the numeric code, use the `else` branch shown above.

**Note on `set -e`:** It has many exceptions and cross-shell subtleties. An orchestrator should handle status explicitly rather than treating `set -e` as a guarantee that all jobs are properly managed.

## 15. `wait` and Job Launch Failures

A command can fail **after** being launched in the background:

```sh
sh -c 'printf "child failed\n" >&2; exit 7' &
pid=$!

# This line may run before or after the child prints its diagnostic.
printf 'Launched child %s\n' "$pid"

if wait "$pid"; then
    printf 'Child succeeded\n'
else
    rc=$?
    printf 'Child failed with code=%s\n' "$rc" >&2
fi
```

`&` does not itself verify child logic succeeded. Capturing `$!` and calling `wait "$pid"` are both indispensable.

### When Process Creation Is Rejected Immediately

If the machine exhausts resources or the shell cannot fork/spawn a job, failure happens at process creation. Production orchestrators must verify launch capability, detect spawn errors, and never mark a job as having run successfully merely from a "scheduled" log entry.

For large workloads, resources for the **scheduler itself** and its queue must also be bounded; holding millions of task names in RAM can exhaust memory before any job runs.

## 16. `jobs`, `jobs -p`, and Differences From a Self-Managed PID List

In Bash and many interactive shells, `jobs` lists jobs belonging to the **current shell**:

```bash
sleep 2 &
sleep 3 &

jobs
jobs -p
```

Key points to remember:

- `jobs` is **not a list of all OS processes**.
- A job can be a pipeline, not just a single PID.
- In non-interactive shells, job control and status formatting may differ.
- Completed jobs may stay in or be removed from the job table per shell rules.
- `jobs -p` does not reap and preserve statuses for deciding application exit codes.
- Using line counts of `jobs` output as a semaphore **can introduce races or shell-dependent behavior** unless tightly controlled.

Therefore, for portable scripts needing reliable statuses, **storing PIDs directly at launch** is clearer than counting `jobs` lines to infer free slots.

### `ps` Is Not a Limiter Either

`ps` is a point-in-time process snapshot tool. You cannot build a robust limiter with:

```sh
# Do not treat this as a slot lock:
# while [ "$(ps ... | wc -l)" -ge 4 ]; do sleep 1; done
```

Between `ps` returning and launching the next job, other processes can appear or exit. An orchestrator should **own and track the exact jobs it created**.

## 17. Bash `wait -n`: Wait for Any Job to Complete

Bash **4.3+** provides the `wait -n` builtin to wait for **one** eligible job to finish. This is an important primitive for sliding windows that refill slots as soon as any job finishes, without waiting on the oldest PID.

Bash example:

```bash
#!/usr/bin/env bash

sleep 2 &
first=$!

sleep 1 &
second=$!

if wait -n "$first" "$second"; then
    printf 'One child finished successfully\n'
else
    rc=$?
    printf 'One child returned status %s\n' "$rc" >&2
fi
```

**Do not copy this example and conclude both statuses were collected.** It collected the result of only **one** job. The remaining job still must be waited on; additionally, if a job finished **before `wait -n` was called**, Bash may have rules restricting eligible candidates depending on version and arguments.

### Strength

A scheduler can free a slot early when job B finishes even while job A keeps running, boosting throughput for workloads with uneven durations.

### Additional Details You Must Handle

- How many jobs are still running?
- Which exact job finished, so you can remove it from the active set?
- What was that job's exit status?
- If `wait -n` returns an error status, did a child fail or were there no waitable jobs?
- Can results of jobs that finished **before waiting** still be retrieved afterward?
- On cancellation signals, which jobs remain to clean up?
- Are outputs correlated back to task IDs?

Hence, `wait -n` is **a primitive**, not a full worker pool.

## 18. Bash `wait -p`: Identifying Which Job Was Waited On

In **Bash 5.1+**, `wait` supports `-p varname` to store the job/PID identifier completed by `wait -n`. Minimal example:

```bash
#!/usr/bin/env bash

sleep 2 &
first=$!

sleep 1 &
second=$!

finished_pid=

if wait -n -p finished_pid "$first" "$second"; then
    rc=0
else
    rc=$?
fi

printf 'Selected PID: <%s>, status=%s\n' \
    "${finished_pid-}" "$rc"

if [[ -n ${finished_pid-} ]]; then
    if [[ "$finished_pid" == "$first" ]]; then
        remaining=$second
    else
        remaining=$first
    fi

    if wait "$remaining"; then
        printf 'Remaining job succeeded\n'
    else
        printf 'Remaining job failed: %s\n' "$?" >&2
    fi
fi
```

This example uses Bash-specific features and **will not run under POSIX `/bin/sh`**.

**Limitation:** If `wait -n` fails to select an eligible job, `finished_pid` may remain unset. Never assume every `rc=127` comes from the same source: a child can also exit with a matching special code. In a real scheduler, cross-check against the **tracked PID set**, job state, and Bash behavior in the deployment environment.

### Checking Bash Version

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
```

Use `-p`-dependent code only when the runtime is confirmed to be a supporting Bash version. Never assume Bash features solely because you are on a Linux terminal.

## 19. When to Choose Batch, FIFO PIDs, or `wait -n`?

| Technique | Enforces Limit N? | Collects Per-Job Status? | Trade-off |
| --- | --- | --- | --- |
| **Batches** with `wait PID` | Yes. | Yes, if PIDs are saved. | Waits for the slowest job in the batch. |
| **FIFO sliding window** with `wait PID` | Yes. | Yes. | Head-of-line blocking when the front PID is slow. |
| **Dynamic pool** with Bash `wait -n` | Yes, if job set is managed accurately. | Possible, with extra logic to identify job/status. | Complex and Bash/version-dependent. |
| **GNU `xargs -P N`** | Yes, for invocations spawned by xargs. | xargs summarizes into its own status. | Does not always return each item's original code. |
| **GNU Parallel `-j N`** | Yes, for Parallel's jobs. | Has built-in result/log mechanisms when configured. | Depends on utility availability and flags. |
| **PowerShell `ForEach-Object -Parallel`** | Yes, for scriptblock runspaces. | Data/errors via PowerShell pipeline. | Runspaces do not necessarily equal native process count. |

**Guidance:** For up to a few dozen small tasks needing POSIX portability, FIFO PIDs or batches usually suffice. For large counts and line/record streams, `xargs -P` or a dedicated worker pool can be simpler than writing a custom shell scheduler with cancellation and retries.

## 20. GNU `xargs -P`: Bounding Command Invocations

GNU `xargs` supports `-P max-procs` to run multiple command invocations concurrently up to the specified cap:

```sh
printf '%s\0' alpha beta gamma delta epsilon |
    xargs -0 -r -n 1 -P 3 sh -c '
        item=$1
        printf "START %s\n" "$item"
        sleep 1
        printf "DONE %s\n" "$item"
    ' sh
```

Meaning:

- `printf '%s\0'` emits items separated by NUL bytes.
- `-0` reads NUL-delimited items, safely preserving spaces and newlines in names/values.
- `-r` skips running the command on empty input (**GNU extension**).
- `-n 1` passes one item per invocation.
- `-P 3` allows up to three concurrent invocations.
- `sh -c '...' sh`: the trailing `sh` becomes `$0` of the child shell; the item is passed as `$1`.
- `"$item"` keeps the value as a single argument rather than concatenating into evaluated shell code.

`-P`, `-0`, and `-r` **are not uniform mandatory POSIX `xargs` interfaces**; BSD/macOS versions can differ in flags or behavior. Label this pattern as **GNU xargs** and verify on the target version.

### Never Use `-P 0` When Your Goal Is Limiting

In GNU xargs, `-P 0` means run **as many processes as possible**, not "run zero." To protect resources, always pass a positive, validated finite N.

## 21. `xargs -P` and Aggregated Error Status

`xargs` typically returns **its own exit code**, not necessarily matching an individual invocation's code. In GNU `xargs`, status codes include:

| GNU xargs Code | Typical Meaning |
| --- | --- |
| `0` | Invocations processed successfully. |
| `123` | One or more invocations exited in the `1`–`125` range. |
| `124` | An invocation exited `255`; GNU xargs may stop dispatching further work. |
| `125` | An invocation was terminated by a signal. |
| `126` | Command could not be executed. |
| `127` | Command was not found. |
| `1` | Other xargs error. |

This table reflects **GNU xargs conventions**, not a universal contract across every shell or `xargs` implementation.

If a worker returns `5`, do not assume `xargs -P` will return `5`; it commonly returns an aggregate code like `123`. To know which item failed, workers should **log with a task ID**, write isolated per-item results, or use a tool with dedicated reporting.

### Beware the Producer Pipeline

Example:

```sh
find "$root" -type f -name '*.log' -print0 |
    xargs -0 -r -n 1 -P 3 ...
```

Even if `xargs` succeeds, `find` could fail (for instance, an unreadable directory branch). Default pipeline status in many shells is the **last** command's status, masking `find` errors. In Bash, use `set -o pipefail` where appropriate, or separate input enumeration and check its status before dispatching.

Do not focus solely on worker count: **whether the input list itself is complete and valid** is part of the contract.

## 22. Special Filenames and Untrusted Data

When parallelizing over filename lists, account for:

- Names containing spaces, tabs, or newlines.
- Names starting with `-`.
- Empty input.
- A file deleted while waiting for a slot.
- A file modified by another process.
- Two items resolving to the same file via symlinks.
- Workers writing to the same output path.
- Filenames originating from untrusted sources.

For Unix filenames, **NUL delimiters** (when supported by pipeline and tools) are generally safer than newline splitting. GNU example:

```sh
find "$root" -type f -name '*.log' -print0 |
    xargs -0 -r -n 1 -P 3 sh -c '
        file=$1
        printf "Candidate file: %s\n" "$file"
    ' sh
```

This example only **prints names** without modifying files. In real workers, pass paths as arguments, quote `"$file"`, and use `--` for supporting utilities so a filename starting with `-` is not parsed as an option. Never use `eval` to construct commands from filenames.

## 23. GNU Parallel: When Richer Orchestration Is Needed

**GNU Parallel** is a separate utility, not installed by default on every Linux/macOS/Windows setup. It dispatches commands over inputs, limits jobs via `--jobs`/`-j`, and offers rich output grouping, retries, resource control, and logging.

Illustrative example when **GNU Parallel is installed**:

```sh
parallel --jobs 3 echo ::: alpha beta gamma delta
```

The `:::` syntax supplies item lists in GNU Parallel. This is not a POSIX `sh` builtin. Before using in production:

1. Verify the installed binary is actually **GNU Parallel**, not another tool sharing the name.
2. Read its quoting rules and placeholder expansion behavior.
3. Choose a finite positive N; avoid flags permitting unbounded resource consumption.
4. Configure appropriate output grouping/ordering and exit status modes.
5. For per-item reporting, use Parallel's logging facilities instead of relying solely on an aggregate exit code.

An advantage of specialized tools is avoiding writing scheduler plumbing yourself. A trade-off is **tool and version dependencies** that must be managed in CI.

## 24. Concurrency Limit Is Not Rate Limit

Two easily confused concepts:

| Goal | Example | Common Mechanism |
| --- | --- | --- |
| **Concurrency limit** | At most 3 requests in flight at once. | Worker pool, semaphore, `-P 3`, `-ThrottleLimit 3`. |
| **Rate limit** | At most 10 requests **per second**. | Token bucket, leaky bucket, or time-based pacer. |
| **Total cap** | Process only 100 items in one job. | Counter, list slicing/work cap. |
| **Timeout** | No single item runs longer than 30 seconds. | Deadline and expiration termination/rejection. |

With `N=3`, if each job finishes in 10 ms, a scheduler can fire hundreds of invocations per second. Therefore, **bounding concurrent jobs does not automatically satisfy an API's rate limit**.

If a service enforces time-window quotas, combine both a **semaphore** and a **rate limiter**. If each job fires multiple parallel requests internally, bound internal requests or enforce a shared quota.

## 25. Choosing N Based on CPU, RAM, and External Resources

An approximate planning formula:

\[
N_{\text{memory}} \approx
\left\lfloor \frac{M_{\text{available for jobs}}}
{M_{\text{peak per job}}} \right\rfloor
\]

provided `M_peak per job` is measured representatively. Also factor in:

- Actual available CPU, including container/VM quotas.
- Storage I/O and system connection limits.
- Concurrency caps of external apps or services.
- File descriptor/handle limits.
- Per-process startup overhead.
- Other jobs sharing the same host.
- Scheduler and logging overhead.

**Never blindly set N equal to CPU core count.** For I/O-bound tasks, N can exceed core count; for tools that already spawn multiple threads internally, N should be significantly lower.

### Reference Inspection Commands

On Linux systems with GNU coreutils:

```sh
nproc
```

On macOS:

```sh
sysctl -n hw.ncpu
```

In PowerShell:

```powershell
[Environment]::ProcessorCount
```

These commands report CPU-related counts but **do not replace measuring memory, actual quotas, and throughput**. Inside containers, visible CPU counts or resource allowances can differ from the host.

## 26. Script Job Limits Differ From OS PID Limits

Mechanisms like **RLIMIT_NPROC**, `ulimit -u`, cgroups `pids.max`, `systemd TasksMax`, or container PID limits enforce protections at the OS/infrastructure layer.

For example, in Bash/Linux environments supporting it:

```sh
ulimit -u
```

reports a limit related to user processes/threads per OS rules. Depending on kernel, privileges, cgroups, and shell, exact semantics vary. It **does not** mean "this script may run at most three jobs" and does not queue excess work.

| Mechanism | What Does It Limit? |
| --- | --- |
| Custom script limiter `limit=3` | Jobs **this script itself** allows to run concurrently. |
| `xargs -P 3` | Concurrent invocations managed by **xargs**. |
| PowerShell `-ThrottleLimit 3` | Concurrent scriptblocks/runspaces managed by the pipeline. |
| RLIMIT_NPROC / `ulimit -u` | User-level process/thread constraints in the environment. |
| cgroup `pids.max` | Tasks/PIDs inside the cgroup, not an application queue. |
| systemd `TasksMax` | Tasks permitted within that system unit's scope. |

**Danger:** Hitting an infrastructure limit causes new fork/spawn calls to fail. It does not neatly queue overflow tasks. Combine **application-level limiters** with **OS-level safety caps** where needed.

## 27. `ulimit` Does Not Prevent Output File Contention

Suppose three jobs run together:

```sh
# Pattern with file collision risk; do not use for real jobs.
# process_item "$item" > report.txt &
```

Whether N=3 or even N=1 in some patterns, if multiple processes or writes target the same path, contents can be **overwritten**, truncated, or scrambled.

Better strategies:

- Have each job write to its own file named explicitly from a validated task ID.
- Let only a single aggregation step create the final output file.
- Use temporary files and atomic replacement if atomicity is required.
- If a resource must be shared, use a **lock** or transactional API.
- Never rely on `>>` assuming multi-line writes from different processes are atomic.

**A concurrency semaphore N does not guarantee data consistency.** Resources requiring exclusive access need explicit locking, effectively N=1 around the critical section rather than forcing N=1 for the entire workflow.

## 28. `flock`: Resource Locking and Limiting Are Separate Concerns

On Unix-like systems with `flock`, file locks can prevent two processes from modifying the same resource concurrently. However:

- `flock` is **not a mandatory POSIX utility**.
- Locks work only when all participating tasks **cooperate and honor the lock**.
- Locking one file does not limit worker concurrency **in unlocked steps**.
- Lock files, directory permissions, or network filesystems may require special policies.
- Never place lock files in untrusted writable directories without evaluating symlink/permission risks.

Conceptual illustration:

```text
Limiter allows up to 4 active jobs.
          |
          +-- Jobs process independent data in parallel.
          |
          +-- When writing to a shared summary file:
                only one job holds the lock at a time.
```

If all processing must be serialized for correctness, running N=1 is usually simpler than spawning many workers only to serialize them all behind a lock.

## 29. PowerShell 7: `ForEach-Object -Parallel`

PowerShell **7+** supports `-Parallel` on `ForEach-Object` to execute scriptblocks across multiple **runspaces**. Concurrency can be capped with `-ThrottleLimit`:

```powershell
1..8 | ForEach-Object -Parallel {
    $item = $_

    Write-Output "START $item"
    Start-Sleep -Seconds 1
    Write-Output "DONE $item"
} -ThrottleLimit 3
```

Meaning:

- `1..8` provides eight input items.
- Each item is processed by a parallel scriptblock.
- `-ThrottleLimit 3` bounds parallel operations in that pipeline.
- Output from multiple runspaces can **interleave and arrive out of input order**.
- This is **runspace concurrency**, not eight separate child PowerShell processes by default.

### Runspaces Differ From Processes

`ForEach-Object -Parallel` typically uses runspaces within the current PowerShell process, pooled per version. Traditional `Start-Job` typically spawns child PowerShell processes. If a parallel scriptblock invokes a native tool, each invocation can spawn **another process**, so total PIDs can exceed `ThrottleLimit`.

Do not equate runspace count directly with CPU cores, RAM, OS processes, or outbound network requests.

## 30. PowerShell: Passing Data Into `-Parallel` Safely

When a scriptblock runs in another runspace, the caller's local variables **are not automatically shared as in a normal function scope**. PowerShell provides `$using:` to pass needed values into parallel scriptblocks:

```powershell
$prefix = 'LAB'

1..5 | ForEach-Object -Parallel {
    $item = $_
    $label = $using:prefix

    [pscustomobject]@{
        Item  = $item
        Label = "$label-$item"
    }
} -ThrottleLimit 2
```

Results are objects with `Item` and `Label` properties. Output order may differ from input order.

### Beware Shared Mutable State

A mutable object accessed across multiple runspaces can suffer race conditions if workers modify it concurrently. `$using:` does not automatically make collections thread-safe.

Design workers to take immutable inputs and emit individual result objects; that pattern is far easier to test. If a shared counter must be updated, use synchronized data structures or aggregate **after parallel work finishes**.

### `-ThrottleLimit` Does Not Handle Retries

If an item fails, the orchestrator cannot assume it is safe to retry. Retries must follow business error policy, retryable conditions, and task idempotency.

## 31. PowerShell: Errors in `ForEach-Object -Parallel`

When a worker throws an exception or emits an error record, clarify **how the calling pipeline handles errors**. Never assume red error text on the terminal automatically makes the parent script exit with a non-zero native code.

Pattern returning **explicitly status-tagged results**:

```powershell
$results = 1..6 | ForEach-Object -Parallel {
    $item = $_

    try {
        if ($item -eq 4) {
            throw 'Deliberate demo error'
        }

        [pscustomobject]@{
            Item    = $item
            Success = $true
            Message = 'Completed'
        }
    }
    catch {
        [pscustomobject]@{
            Item    = $item
            Success = $false
            Message = $_.Exception.Message
        }
    }
} -ThrottleLimit 3

$failed = @($results | Where-Object { -not $_.Success })

if ($failed.Count -gt 0) {
    $failed | Format-Table
    throw "Parallel processing failed for $($failed.Count) item(s)"
}
```

This pattern handles **errors caught by the worker and converted into result objects**. It does not guarantee infrastructure failures or pipeline cancellations are caught this way; errors outside `try` and orchestrator failures must still be handled by the caller.

**Separate data and errors:** Use `Write-Output`/objects for results, and `Write-Error` or `throw` for diagnostics/errors per contract. Never classify success merely by whether an item printed a line of text.

## 32. Windows PowerShell 5.1: `Start-Job` and Bounded Waiting

Windows PowerShell 5.1 lacks PowerShell 7's `ForEach-Object -Parallel`. You can use `Start-Job`, `Get-Job`, `Wait-Job`, `Receive-Job`, and `Remove-Job` to manage **background jobs**.

Small example capping at most three running jobs in a created set:

```powershell
$maxJobs = 3
$jobs = @()

foreach ($item in 1..8) {
    # Inspect only jobs still in the Running state.
    while (@($jobs | Where-Object { $_.State -eq 'Running' }).Count -ge $maxJobs) {
        $running = @($jobs | Where-Object { $_.State -eq 'Running' })

        # Wait-Job -Any is called only on the currently Running set;
        # avoids repeatedly matching an old Completed job.
        $null = $running | Wait-Job -Any
    }

    $jobs += Start-Job -ScriptBlock {
        param($jobId)

        Start-Sleep -Seconds 1
        "Completed job $jobId"
    } -ArgumentList $item
}

$jobs | Wait-Job | Out-Null

$jobs | Receive-Job
$jobs | Select-Object Id, State

$jobs | Remove-Job
```

### Explanation

- `Start-Job` in traditional PowerShell typically spawns a **separate PowerShell process**, heavier than a runspace.
- `Where-Object State -eq Running` identifies jobs not yet completed at observation time.
- `Wait-Job -Any` waits for at least one job in the **running** subset passed to it.
- Once all jobs have been launched, `Wait-Job` waits for the remaining jobs.
- `Receive-Job` collects output; `State` identifies `Failed`, `Stopped`, or other outcomes.

### Never Infer From `State` That All Native Error Codes Were Checked

A job can become `Completed` even if it ran a native command returning non-zero that the scriptblock neglected to check. Write job logic to inspect `$LASTEXITCODE` after native commands and throw or return explicit status objects per contract.

In real scripts, place `Remove-Job` in a proper cleanup path such as `try/finally` so jobs do not leak in the session on mid-run errors. If `Start-Job` fails, handle the failure rather than appending null entries to the list.

## 33. PowerShell: `Start-Process` When Managing Native Processes

When you need to run a **native program** with an explicit PID, process object, and exit code, PowerShell offers `Start-Process`:

```powershell
$process = Start-Process `
    -FilePath 'C:\Windows\System32\cmd.exe' `
    -ArgumentList '/d', '/c', 'exit /b 7' `
    -PassThru `
    -Wait

Write-Output "Native exit code: $($process.ExitCode)"
```

This snippet targets Windows, assuming `cmd.exe` at that system path. It spawns **one process**, waits for completion, and reads `ExitCode`.

A process pool built with `Start-Process -PassThru` can track a list of objects and wait for some to exit before launching more. Yet it must handle:

- Processes exiting before the scheduler checks `HasExited`.
- Per-process exit codes (not just PowerShell job state).
- Separate stdout/stderr files or streams to avoid pipe deadlocks.
- Windows command-line argument passing, especially quotes and special characters.
- Lifecycle when the user cancels the script or the parent exits.

Do not build a complex Windows process pool just to replace `ForEach-Object -Parallel` when the task only processes PowerShell objects.

## 34. CMD/Batch: Concurrency Limiting Has Severe Limitations

In CMD:

```cmd
start "" /b cmd /c "echo demo"
```

`start` can launch a command without waiting for completion. However, CMD/batch **has no clean built-in worker-pool mechanism** equivalent to `ForEach-Object -Parallel -ThrottleLimit` or `xargs -P`.

Never fire a burst of `start /b` commands and then:

- Count `tasklist` lines as a sole semaphore.
- Guess which processes are children of the batch script.
- Use `timeout`/`ping` to "hope jobs finished."
- Check `%ERRORLEVEL%` of `start` and mistake it for the spawned task's exit code.

`start /wait` can wait for **one** program to finish, which gives no parallelism if run sequentially. For accurate orchestration on Windows, **PowerShell** or a job scheduler with explicit status APIs is far more suitable.

## 35. Concurrent Output and Processing Order

When multiple jobs print to the same stdout:

```sh
for item in A B C; do
    (
        printf 'BEGIN %s\n' "$item"
        sleep 1
        printf 'END %s\n' "$item"
    ) &
done

wait
```

line ordering across jobs **is not guaranteed**. You cannot conclude C ran after B simply because C's log appeared later.

### Two Output Strategies

**A. Streaming:** Print logs as jobs run. Useful for real-time visibility, though lines may interleave.

**B. Buffered/collected:** Each job writes its own isolated result, and the scheduler aggregates after completion. Useful when input order or structured machine-readable output is required.

In strategy B, derive output filenames from validated task IDs, enforce directory permissions, and manage cleanup. Never share a single fixed filename across workers.

### Useful Metadata in Logs

When troubleshooting multi-job systems, each log line should include at least **task ID**, **status**, and where useful **PID/timestamp**. PIDs are meaningful only while running; they can be reused, so never treat a PID as a unique key across long history.

## 36. Canceling Work: `break` Alone Is Not Enough

Suppose a scheduler sees one job fail and wants to stop early:

```sh
if wait "$pid"; then
    :
else
    rc=$?
    break
fi
```

`break` exits only the **orchestrating shell's loop**. It **does not cancel** already-launched background jobs still running. If the script exits immediately, child jobs may keep running for a time or become orphans depending on environment.

### Policies That Must Be Stated Explicitly

| Policy | Meaning |
| --- | --- |
| **Continue on error** | Do not cancel; finish scheduled jobs, collect errors, and return aggregate status. |
| **Stop scheduling** | Stop dispatching new jobs upon error, while waiting for running jobs to finish. |
| **Cancel running jobs** | Actively send stop signals to managed jobs and wait for cleanup. |
| **Deadline exceeded** | Stop admitting new work on timeout and apply remainder-handling policy. |

Terminating processes is **more dangerous** than launching them. Never run:

```sh
# Never run indiscriminate kill commands across system PIDs.
# kill -9 ...
```

against PIDs not owned by the script or an unverified process group. `SIGTERM` allows cleanup; `SIGKILL` forces termination without allowing cleanup. Processes can also spawn descendants that `kill "$pid"` alone will not stop.

In production, design **PID storage, permissions, process groups, signals, timeouts, `wait`, and logging** so unrelated processes are never impacted.

## 37. Traps and Cleanup: Avoiding Abandoned Children

In shells, `trap` registers signal or exit cleanup handlers. However, overly simplistic traps frequently suffer from:

- PIDs that already exited and were reassigned to other processes.
- Child jobs spawning grandchildren that are not stopped along with them.
- Re-entrant handler calls while cleanup is already running.
- `wait` interrupted by signals.
- Log/cleanup statements overwriting the main task's exit status.
- Background jobs still accessing temp files deleted too early.

A **safe set of principles**:

1. The scheduler records and touches only PIDs **it created itself**.
2. On cancellation, **stop admitting new jobs** first.
3. Request cancellation per documented policy.
4. Wait for jobs to handle cancellation or apply a deadline.
5. Collect whatever statuses/diagnostics remain available.
6. Clean up resources created by the **current run**.
7. Return the intended error code, not the status of a trailing `echo`.

No single `trap 'kill ...' EXIT` template fits every shell, pipeline, and process tree. The core lab intentionally **does not send signals automatically**; it waits for all jobs before exiting to avoid leaving orphans.

## 38. Zombie Processes and Parent Responsibility

On Unix-like systems, when a child exits before its parent **reaps its status**, the child can linger as a *zombie*, holding a process table entry until reaped via `wait` or an equivalent mechanism.

A script spawning many background processes without properly waiting on them can cause process-lifecycle problems even when active job count looks small.

### Reaping Status by PID

```sh
sleep 1 &
pid=$!

if wait "$pid"; then
    printf 'Child reaped successfully\n'
else
    printf 'Child failed: %s\n' "$?" >&2
fi
```

For simple scripts, `wait "$pid"` both synchronizes completion and reaps status. In systems with pipelines, subprocess managers, or signal handlers, reaping can be more involved.

**Counting only `Running` processes is not enough:** a finished job still has state that the scheduler must record, and its failure must be reported.

## 39. Concurrency Limits With Batch Jobs and CI/CD

In CI/CD, there are at least two layers of parallelism:

1. **Cross-job parallelism in the CI system:** runners executing multiple jobs across machines/containers.
2. **Intra-job parallelism:** scripts running `xargs -P`, PowerShell parallel, or background shell processes.

If a runner runs four jobs on the same host and each job spawns eight workers, total resource contention can far exceed expectations. A **local limit N** has no visibility into other concurrently executing jobs.

For example, in GitHub Actions, `strategy.max-parallel` caps concurrent **matrix jobs** for that strategy; it **does not limit the number of processes** spawned inside each job's script. Other CI platforms have their own models and syntax.

### Coordination Principles

- State N explicitly at each layer: CI job parallelism, workers per job, threads per worker.
- Budget RAM/CPU for worst-case simultaneous execution.
- On shared hosts, choose conservative limits based on real available resources.
- Log counts of scheduled, completed, and failed jobs.
- Never treat "green pipeline" as proof all children succeeded unless the script checks every child's status.
- Key artifacts by task ID or use controlled aggregation.

## 40. When Do You Need a Dedicated Queue?

Shell worker pools fit finite, independent, short-to-medium tasks. When requirements grow complex, consider a dedicated job queue or system scheduler.

Warning signs:

- Hundreds of thousands or millions of tasks needing durable persistence.
- Jobs taking hours or needing resumption after server restarts.
- Error-specific retries, backoff, jitter, and dead-letter queues.
- Distribution across multiple machines.
- Per-tenant or per-user quotas.
- Deadline-based cancellation and near-real-time status visibility.
- Exactly-once processing or carefully engineered idempotency.
- Reporting, auditing, and isolated access permissions.

**A shell script using `&` and `wait` does not turn into a distributed job queue.** Switch to proper tooling once needs exceed single-shell orchestration.

## 41. Testing Limit N With Simple Cases

You do not need heavy workloads to test a limiter. With `bounded-demo.sh`:

```sh
sh './bounded-demo.sh' 1
printf 'Status N=1: %s\n' "$?"

sh './bounded-demo.sh' 2
printf 'Status N=2: %s\n' "$?"

sh './bounded-demo.sh' 4
printf 'Status N=4: %s\n' "$?"
```

General expectations:

- Each run processes all eight scheduled jobs.
- Active slots never exceed `1`, `2`, or `4` per scheduler logic.
- Job `5` intentionally fails, so the caller receives status `5`.
- `START`/`DONE` ordering varies by OS and scheduling.
- Total wall time fluctuates with host load, so avoid overly tight wall-clock assertions in tests.

### Testing Invalid Arguments

```sh
sh './bounded-demo.sh' 0
printf 'Invalid limit status: %s\n' "$?"
```

Per the example's contract, exit code must be `2` because `0` is an invalid limit.

### Should You Measure Process Counts With `ps`?

`ps` helps with **observation**, yet is insufficient as sole proof of the concurrency invariant. For thorough tests, instrument the scheduler to log `launch`/`reap` events and verify logical slot counts; measuring OS-level processes/threads requires appropriate tools and accounting for multi-process children.

## 42. Testing Concurrent Errors and Ensuring No Jobs Are Abandoned

When testing an orchestrator, specifically verify:

| Scenario | What Must Be Verified |
| --- | --- |
| N = 1 | Behaves nearly sequentially with no deadlock. |
| Fewer tasks than N | Runs only actual tasks; creates no dummy jobs. |
| Task count not divisible by N | Trailing remainder PIDs are `wait`ed at the end. |
| One job returns non-zero | Scheduler does not report false success. |
| Multiple jobs return non-zero | Every job's status is collected; aggregation policy is clear. |
| Very fast job completion | Status is not lost before registering `wait`. |
| Job slower than later jobs | Never exceeds N; head-of-line blocking understood. |
| `wait` interrupted by signal | Cancellation/cleanup policy applies. |
| Worker spawns subprocesses | Distinguish job limit from actual total PIDs. |
| Concurrent output from multiple jobs | No corrupted parsing from interleaved lines. |
| N=0, negative, or non-numeric string | Rejected instead of running unbounded. |
| Running inside CI/container | Real resource caps and policies verified. |

Do not count `DONE` lines alone. A job can print `DONE` and still exit non-zero, or exit `0` while failing business validation if tests never inspect output data.

## 43. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `command &` in a loop without limits. | Can spawn too many jobs, exhausting RAM/PIDs. | Enforce positive, finite limiter N. |
| Not saving `$!` immediately. | Lose the job PID needed for tracking. | Save `pid=$!` right after every launch. |
| Calling only `wait` without args. | Cannot tell which child failed. | Wait on each PID and record status. |
| Calling `wait PID` without checking status. | CI reports false success. | `if wait "$pid"; then ... else rc=$?; fi`. |
| Capturing `$?` after a `printf`. | Overwrites the critical command's status. | Save immediately after `wait`/native call. |
| `set -e` aborts script on failing `wait`. | Remaining jobs are never reaped. | Place `wait` inside an `if` condition. |
| Every worker writes to `report.txt`. | Overwrites or scrambles data. | Isolate per-job outputs and aggregate. |
| Counting `jobs -p` or `ps` as sole semaphore. | Fragile due to job table/snapshots and races. | Track PIDs created by the scheduler itself. |
| Waiting on oldest PID expecting full slot utilization. | Head-of-line blocking. | Accept trade-off or use dynamic worker pool. |
| Treating `wait -n` as collecting all statuses. | Loses statuses of unwaited jobs. | Maintain PID set and track each completion. |
| Using `wait -p` on old Bash. | Shell rejects unsupported option. | Check Bash version; fall back to POSIX FIFO/batch. |
| Passing `xargs -P 0` to "run none." | GNU xargs spawns unbounded jobs. | Pass a positive finite N. |
| Assuming `xargs` returns worker code `5`. | Actually returns aggregate code like `123`. | Follow GNU xargs contract; log task IDs. |
| Assuming `-ThrottleLimit` caps machine-wide PIDs. | Workers can spawn multiple processes/threads. | Know the limit applies to runspaces/scriptblocks. |
| Assuming `Start-Job Completed` means native calls passed. | Native failures can be masked. | Check `$LASTEXITCODE` inside the job. |
| Using concurrency limit to meet a 10 req/s API limit. | Can still exceed rate limit. | Combine a rate limiter with the concurrency limiter. |
| Only `break`ing out of scheduler loop on error. | Background jobs keep running. | Define stop-scheduling, drain, or cancel policy. |
| Calling `kill` on PIDs not owned by scheduler. | Can terminate unrelated processes. | Manage only self-created PIDs under explicit lifecycle rules. |
| Believing N=CPU cores is always optimal. | Can under- or over-subscribe concurrency. | Measure CPU/RAM/I/O and service quotas. |

## 44. Self-Check Exercises

### Exercise 1 — Why Limit N?

**Question:** A script processes 10,000 files by launching every command with `&`. Name two major risks.

**Answer:** It can exhaust RAM/PIDs/file descriptors or service quotas, causing launch failures; additionally, jobs may overwrite one another's outputs and completion statuses go uncollected if the script fails to track PIDs.

### Exercise 2 — `$!` and `$?`

**Question:** Is `$!` right after `sleep 1 &` the exit code of `sleep`?

**Answer:** No. `$!` is the PID of the most recent asynchronous job in context. Exit status is obtained by waiting with `wait "$pid"` and reading `$?`.

### Exercise 3 — Capturing Status Correctly

**Question:** Write a shell snippet that captures the exit code of `sh -c 'exit 7'` run in the background.

**Answer:**

```sh
sh -c 'exit 7' &
pid=$!

if wait "$pid"; then
    code=0
else
    code=$?
fi

printf 'code=%s\n' "$code"
```

### Exercise 4 — `wait` Without Parameters

**Question:** Why does `wait` without parameters after two jobs fail to tell you which job returned `7`?

**Answer:** It waits on jobs per shell rules without returning a per-child exit code list; in POSIX shells, `wait` with no parameters normally exits `0` upon completion. Store PIDs and wait on each job individually.

### Exercise 5 — Batching

**Question:** In batch waves with N=3, job A takes 8 seconds while B and C take 1 second. When does job D launch?

**Answer:** Only after A, B, and C have all finished, so it must wait for A. This is batching's head-of-line blocking.

### Exercise 6 — FIFO Sliding Window

**Question:** Why can the PID list contain already-finished jobs without violating limit N?

**Answer:** The orchestrator frees a slot only when reaping status and shifting the PID out. A finished-but-unreaped job still occupies a logical slot, reducing throughput rather than letting active launches exceed N.

### Exercise 7 — `wait -n`

**Question:** What is the main advantage of Bash `wait -n` over waiting on the oldest PID?

**Answer:** It detects whichever job finishes first and frees a slot sooner, avoiding blocking behind a slow head-of-line job. You still must manage the PID set and collect statuses accurately.

### Exercise 8 — Bash Version

**Question:** Can `wait -p` be used in a portable `/bin/sh` script?

**Answer:** No. It is a newer Bash feature, specifically Bash 5.1+ used with `wait -n`. POSIX `sh` specifies neither `wait -n` nor `-p`.

### Exercise 9 — `xargs -P`

**Question:** How do `-P 3` and `-P 0` differ in GNU xargs?

**Answer:** `-P 3` caps concurrent invocations at three; `-P 0` allows unbounded parallelism as managed by GNU xargs, so it is not safe for bounding resources.

### Exercise 10 — GNU xargs Status

**Question:** A worker invoked by GNU xargs returns `5`; should you assume `xargs` also returns `5`?

**Answer:** No. GNU xargs uses its own aggregate codes (commonly `123` if any invocation exited `1`–`125`). Check docs and log per-task status/IDs when root cause matters.

### Exercise 11 — API Quotas

**Question:** Does `N=2` concurrent jobs guarantee staying under 10 requests/s?

**Answer:** Not yet. Each job can fire rapid or parallel requests. A concurrency limit differs from a rate limit; enforce a separate time-based quota.

### Exercise 12 — PowerShell 7

**Question:** What does `ForEach-Object -Parallel -ThrottleLimit 3` limit?

**Answer:** The number of scriptblocks/runspaces executing concurrently in that PowerShell pipeline. It does not automatically limit total OS PIDs or threads spawned internally by tasks.

### Exercise 13 — PowerShell 5.1

**Question:** If an environment has only Windows PowerShell 5.1, can you use `ForEach-Object -Parallel` as in PowerShell 7?

**Answer:** No. You can use `Start-Job` and `Wait-Job` with a bounding loop, or another appropriate orchestrator, keeping in mind `Start-Job`'s process overhead.

### Exercise 14 — Fail-Fast

**Question:** A scheduler encounters a failing child, runs `break`, and exits. Are already-launched children guaranteed to be canceled?

**Answer:** No. `break` only exits the loop without stopping running jobs. Choose an explicit drain/cancel policy, manage PIDs, and clean up carefully.

### Exercise 15 — Data Synchronization

**Question:** If three workers write to the same file, does `limit=3` prevent file corruption?

**Answer:** No. A concurrency limit is not a lock. Use separate per-job outputs followed by aggregation, or explicit locking/transactions when needed.

### Exercise 16 — Infrastructure PID Limits

**Question:** Do `ulimit -u` or cgroup `pids.max` safely queue excess jobs?

**Answer:** No. They are resource protection caps; process creation calls simply fail upon hitting the threshold. The job scheduler still needs to throttle N and handle errors.

### Exercise 17 — Testing

**Question:** Which values should you test for a CLI limiter accepting N?

**Answer:** At least N=1, a valid small N, N larger than task count (if permitted), N=0, negative values, invalid strings, passing/failing tasks, and status collection on the final remainder wave.

### Exercise 18 — Orchestrator Exit Code

**Question:** One worker fails, yet the script's last command is a successful `printf 'Done\n'`. Might CI treat the job as passing?

**Answer:** Yes, if the script returns `0`. Always preserve failure state and `exit "$overall"` or return an agreed non-zero code per contract.

## 45. Pre-CI / Pre-Production Checklist

- [ ] Is the **bounded unit** clearly defined as shell job, native process, thread, or runspace?
- [ ] Is N a finite positive integer with an enforced maximum?
- [ ] Were CPU, RAM, I/O, PID/descriptor limits, and service quotas accounted for?
- [ ] Are PIDs/job IDs saved immediately upon launch?
- [ ] Is every child waited on / reaped or canceled per an explicit policy?
- [ ] Is `wait` error-handled explicitly rather than relying on a single trailing `wait`?
- [ ] If `set -e` is enabled, is cleanup/reaping protected against early abort on failing `wait`?
- [ ] Is the policy clear between continue-on-error, stop-scheduling, or fail-fast/cancel?
- [ ] Are per-item logs/statuses isolated and aggregated per CI contract?
- [ ] If using FIFO PIDs, is head-of-line blocking accepted or measured?
- [ ] If using Bash `wait -n`/`-p`, are Bash version and already-completed job handling verified?
- [ ] If using GNU xargs, are NUL inputs, `-P`, aggregate codes, and producer pipeline errors handled?
- [ ] If using PowerShell, are `ForEach-Object -Parallel`, `Start-Job`, and `Start-Process` clearly distinguished?
- [ ] Could concurrent outputs interleave or overwrite one another?
- [ ] Is there an explicit lock if multiple workers share a resource?
- [ ] Are concurrency limits kept distinct from rate limits and timeouts?
- [ ] Are Ctrl+C, job timeouts, and scheduler termination handled by policy?
- [ ] Tested with N=1, N=2, failing tasks, slow tasks, and task counts not divisible by N?
- [ ] Measured under real CI/container resource caps rather than only on a personal laptop?
- [ ] Free of broad deletions or signals hitting unowned processes?

## 46. Summary

**Limiting concurrent processes** orchestrates work to utilize system capacity without spawning an overwhelming number of simultaneous tasks. In POSIX `sh` and Bash, the foundation is **`&` to background, `$!` to capture the PID, and `wait "$pid"` to collect the outcome**. Launching many jobs without saving PIDs and waiting individually makes failures hard to trace and can cause CI to report false success.

For simple, portable scripts, **batch waves or a FIFO sliding window waiting on the oldest PID** are easy to audit, even though head-of-line blocking can trim throughput. Newer Bash supports `wait -n` to react as soon as any job finishes; GNU `xargs -P N` caps invocations; GNU Parallel adds richer orchestration. In PowerShell 7, **`ForEach-Object -Parallel -ThrottleLimit N`** bounds active runspaces; Windows PowerShell 5.1 can use **`Start-Job`/`Wait-Job`**.

Whichever technique you choose, specify **what unit N bounds**, manage **exit codes and cleanup**, prevent **data overwrites**, and keep concurrency separate from **rate limits, timeouts, and OS PID caps**. A solid limiter does not merely "run things faster"—it **keeps automation stable, observable, and safe when things fail**.
