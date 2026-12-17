# Designing Cleanup When a Script Is Interrupted

## 1. Practice context

An automation script may create a temporary directory, write intermediate files, spawn child processes, and then publish results. On a normal run, every step completes; when the user presses `Ctrl+C`, the system sends `SIGTERM`, a process reports an error, or a wait times out, **the script must still try to release resources it owns**.

The lesson **“Designing Cleanup When a Script Is Interrupted”** belongs to the **Hands-On Exercises** chapter, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Its goal is applying knowledge of shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, and process control. We will implement a testable cleanup workflow in **Bash**, compare the **PowerShell** approach, and design a test matrix and recovery procedure for forced termination.

What must be proved is not “the handler printed a cleanup line,” but that **the exit code reflects the true cause, owned children are no longer running unexpectedly, temporary resources are neither orphaned nor mistakenly deleted, and incomplete outputs are never published**.

## 2. Measurable learning outcomes

After this lesson, learners can:

1. Inventory resources owned by a run: files, directories, processes, handles, locks, and staging outputs.
2. Describe the boundary between **cancellation requested**, **process actually stopped**, and **cleanup completed**.
3. Create a fresh temporary workspace with `mktemp -d` when a suitable utility is available.
4. Write Bash `trap EXIT`, `trap INT`, and `trap TERM` without masking the primary exit code.
5. Signal only processes spawned by the test itself; `wait` on the exact owned PID.
6. Verify cleanup across success, application failure, TERM, Ctrl+C, and timeout.
7. Distinguish scenarios where `SIGKILL`/process crash prevents traps from running.
8. Use `try/finally`, `Dispose`, `Wait-Job`, and `Stop-Job` in PowerShell strictly within ownership bounds.
9. Understand why a timeout bounding **wait duration** does not automatically stop a child.
10. Design checklists, minimal event logging, and reproducible PASS/FAIL criteria.

## 3. Scope and safety rules

**Run exercises only in an authorized practice environment.** Actual operational snippets create only private temp files/directories or a test `sleep`/job spawned by themselves, requiring no admin privileges.

- Never use `sudo`, `Run as administrator`, or alter system ACLs.
- Never signal PIDs not created by the exercise itself; never use `killall`, `pkill -f`, or `Stop-Process -Name` on broad names.
- Never delete `/tmp`, `$TMPDIR`, `$env:TEMP`, or any shared directory.
- Never run `rm -rf` on user-supplied or unverified paths.
- Never practice force-killing your active terminal, CI runner, services, or production containers.
- Use **dummy data**; never enable shell xtrace or transcripts for scripts containing secrets.
- Never assume Unix Bash and Windows PowerShell handle signals, child processes, or permissions identically.

Blocks annotated “pseudocode” **are not runnable programs**. Force-kill/crash scenarios are analyzed on paper or tested inside an isolated supervised sandbox, never risking your working machine.

## 4. Preparing the practice environment

The Bash track requires Bash and utilities `mktemp`, `rm`, `rmdir`, `sleep`, and `kill` per target system semantics. Examples focus on Linux/Unix where `mktemp -d` supports templates like `NAME.XXXXXXXX`. On macOS, BSD, or BusyBox, verify `mktemp` syntax before running; do not assume every implementation accepts identical flags.

The PowerShell track requires Windows PowerShell 5.1 or PowerShell 7+ with `Start-Job`/`Wait-Job`/`Stop-Job` when practicing jobs, plus matching .NET APIs. `Start-Job` may be unavailable in restricted hosts; if missing, record “SKIPPED: host unsupported” rather than weakening machine policy.

No network, databases, cloud credentials, or persistent shell profile edits are required. Bash and PowerShell tracks can be completed independently; each uses **its own dedicated test resources**.

## 5. Lab architecture

```mermaid
flowchart TD
    A["Test harness / terminal"] --> B["Running script"]
    B --> C["Private temp workspace"]
    B --> D["Test child if any"]
    B --> E["EXIT/TERM/INT handler"]
    D --> E
    E --> F["Stop/reap child"]
    F --> G["Delete job-created files"]
    G --> H["Remove empty workspace"]
    H --> I["Report exit reason + cleanup"]
    A --> J["Independent observer"]
    J --> K["Verify exit code, path, and child"]
```

This is a **responsibility-based** architecture, not a trace of a single `SIGINT`. Terminal, shell, child processes, and runners can receive different signals depending on foreground process group, wrappers, and host.

## 6. Defining PASS criteria before writing code

| Case | Trigger | Primary outcome | Postcondition |
|---|---|---|---|
| S1 | Script finishes | Exit 0 | Run workspace absent |
| F1 | Script intentionally errors | Nonzero per contract | Run workspace absent |
| C1 | TERM sent to lab Bash parent | Defined cancel status | Lab-created child stopped, workspace cleaned when trap runs |
| C2 | Ctrl+C from terminal | May differ from C1 due to process group | No unrelated child or external resource touched |
| T1 | Supervisor timeout | Dedicated timeout status | Child stopped/reaped per policy |
| K1 | Parent killed/crashed | Handler may not run | External observer detects residual resources |
| P1 | Interrupted after commit | Committed output preserved | Only unowned/staging remnants removed |
| X1 | Cleanup itself fails | No false success | Primary error distinguished from cleanup error |

A test lacking **observable postconditions** easily mistakes a log line “cleanup requested” for success.

## 7. Which resources actually belong to the run?

Suppose the job creates:

```text
temp root (shared, NOT owned by the job)
    └── cleanup-lab.<random>   ← directory owned by this exact run
           ├── input.txt      ← file owned by this run
           └── output.part    ← unpublished file

child process PID = value returned directly at spawn
published output = not created in the basic exercise
```

**Only** the two created files and the newly created directory are in cleanup scope. The temp root belongs to the OS/runner and must never be deleted. A child PID is trustworthy only when captured directly from the spawn call and tracked over that lifecycle; never parse a PID from an arbitrary string.

If a real project creates published output, ownership transfers to the publisher after the commit point; **it is no longer a temporary file free to be deleted unconditionally**.

## 8. Soft interruption, timeout, and forced termination are distinct branches

| Trigger | Typical Unix mechanism | Can in-process cleanup run? |
|---|---|---|
| Normal command error | `exit N`/`set -e` where applicable | Yes, if handler registered and shell exits normally |
| User interrupt | `SIGINT`, typically to foreground process group | Possibly, depending on signal delivery |
| Runner stop request | `SIGTERM` or stop API | Possibly |
| Deadline expires, supervisor only stops waiting | No signal sent to worker | **Does not auto-trigger** cleanup |
| Force-kill | `SIGKILL` | No |
| Crash / power loss | Process stops executing | No |

Never design around “catching all signals.” `SIGKILL` and `SIGSTOP` cannot be caught/trapped. On Windows, console close events, `Stop-Process`, and Windows Job Objects have their own contracts; do not apply POSIX codes 130/143 mechanically.

## 9. Two engineering principles of this lesson

**First: register cleanup immediately after creating the first resource.** If you create a directory, run several commands, and only then register a trap, a failure in between leaves the directory orphaned.

**Second: cleanup must respect ownership boundaries and dependency order.** Here, stop/wait the child before deleting `output.part`; close handles before deleting open files on Windows. If an unknown file appears inside the workspace, fail cleanup instead of blindly running recursive deletion.

Quote every path in case of spaces; pass `--` to supporting commands so filenames starting with a hyphen are not parsed as options.

## 10. Primary exit code and cleanup status

Capture the **original error code** at the very top of the handler, before any logging or cleanup command overwrites `$?`. For a nonzero main error, never turn it into `0` simply because deleting temp files succeeded.

One clean policy:

```text
main_status = 0; cleanup ok    → return 0
main_status = N; cleanup ok    → return N
main_status = 0; cleanup fail  → return 70 (lab-internal code)
main_status = N; cleanup fail  → return N, record cleanup_warning separately
```

Code `70` here is **only an exercise convention**, not a universal cleanup code across all shells/tools. In products, align error contracts with your scheduler.

## 11. Sketching the state machine

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RUNNING: ready
    RUNNING --> FAILED: command error
    RUNNING --> CANCEL_REQUESTED: INT/TERM
    RUNNING --> SUCCEEDED: work finished
    RUNNING --> TIMED_OUT: supervisor deadline
    FAILED --> CLEANING
    CANCEL_REQUESTED --> CLEANING
    SUCCEEDED --> CLEANING
    TIMED_OUT --> CLEANING
    CLEANING --> EXITED: resources closed
    CLEANING --> RECOVERY_NEEDED: cleanup incomplete
    RUNNING --> RECOVERY_NEEDED: force kill/crash
    EXITED --> [*]
    RECOVERY_NEEDED --> [*]
```

`TIMED_OUT` and `RECOVERY_NEEDED` in the diagram represent **orchestrator-level logic**: a killed process cannot update its own state, so an external observer must infer it. Never treat a Mermaid diagram as automatic runtime implementation of those events.

## 12. Choosing checkable logging without leaking data

Log only **allowlisted fields**:

```text
EVENT mode=hold
EVENT ready
EVENT signal=TERM
EVENT cleanup_started
EVENT child_reaped
EVENT cleanup_status=ok
```

In the lab, `mode` comes from the allowlist `success/fail/hold`, holding no tokens or arbitrary user paths. To confirm the file truly vanished, the observer may need the lab-created path; if logged, keep the log inside the practice environment and never publish it as a public artifact.

**Never enable `set -x` in scripts carrying real secrets.** Post-expansion traces can leak tokens even when the source wrote `"$TOKEN"`.

## 13. Exercise 1 — save as a standalone Bash script

In an **exercise directory you own**, create `cleanup_lab.sh` with the code from the next section and run it with Bash:

```bash
bash ./cleanup_lab.sh success
```

No need to change your default shell or run `chmod +x`: calling `bash` directly makes the interpreter explicit. If Bash is unavailable, use the PowerShell track later; never run Bash syntax under `sh`/CMD.

The commands create only fresh temp directories owned by the script itself. **Do not copy cleanup samples into production projects** without adapting resource names, timeout policies, and stop protocols to the target environment.

## 14. Complete sample: Bash cleanup by ownership and status

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

mode="${1:-success}"
case "$mode" in
    success|fail|hold) ;;
    *) printf 'usage: %s {success|fail|hold}\n' "$0" >&2; exit 64 ;;
esac

temp_root="${TMPDIR:-/tmp}"
if [[ "$temp_root" != /* || ! -d "$temp_root" ||
      ! -w "$temp_root" || ! -x "$temp_root" ]]; then
    printf 'ERROR: unsuitable absolute temp root\n' >&2
    exit 73
fi

workdir="$(mktemp -d "${temp_root%/}/cleanup-lab.XXXXXXXX")" || exit 73
child_pid=''

cleanup() {
    local original=$?
    local cleanup_error=0
    trap - EXIT
    trap '' INT TERM
    printf 'EVENT cleanup_started\n' >&2

    if [[ -n "$child_pid" ]]; then
        kill -TERM "$child_pid" 2>/dev/null || :
        if wait "$child_pid"; then :; else :; fi
        child_pid=''
        printf 'EVENT child_reaped\n' >&2
    fi

    if ! rm -f -- "$workdir/input.txt" "$workdir/output.part"; then
        cleanup_error=1
    fi
    if ! rmdir -- "$workdir"; then
        cleanup_error=1
    fi

    if (( cleanup_error == 0 )); then
        printf 'EVENT cleanup_status=ok\n' >&2
    else
        printf 'EVENT cleanup_status=failed\n' >&2
        if (( original == 0 )); then original=70; fi
    fi
    exit "$original"
}

trap cleanup EXIT
trap 'printf "EVENT signal=INT\n" >&2; exit 130' INT
trap 'printf "EVENT signal=TERM\n" >&2; exit 143' TERM

printf 'EVENT mode=%s\n' "$mode" >&2
printf 'EVENT workspace=%s\n' "$workdir" >&2

printf 'only fake content\n' > "$workdir/input.txt"

case "$mode" in
    success)
        printf 'validated result\n' > "$workdir/output.part"
        ;;
    fail)
        printf 'EVENT injected_failure\n' >&2
        exit 23
        ;;
    hold)
        sleep 20 &
        child_pid=$!
        printf 'EVENT ready\n' >&2
        wait "$child_pid"
        child_pid=''
        printf 'validated result\n' > "$workdir/output.part"
        ;;
esac

printf 'EVENT operation_completed\n' >&2
```

**Intentional limits of this sample:** the only child is `sleep`, which cooperates with TERM; `wait` in cleanup has no separate grace timeout. Do not treat this as a full supervisor for children that ignore TERM, daemonize, or spawn grandchildren. For full process trees and bounded waits, use a supporting runtime/supervisor and dedicated tests.

## 15. Why use `set -euo pipefail` while still checking errors manually?

Bash can abort on command failures under `set -e` in applicable contexts, yet `errexit` has **exceptions** inside `if`, `&&`/`||` chains, pipelines, and function calls. `set -u` catches some unset variables; `pipefail` changes pipeline return status.

Inside cleanup, the script checks fallible commands via:

```bash
if ! rmdir -- "$workdir"; then
    cleanup_error=1
fi
```

The script **does not** use `rc=$?` after `!` to capture the inverted command's original code. Cleanup only needs a Boolean failure flag; the primary task's error code was captured upon entering the handler.

Never expect `set -e` to replace an error-reporting, rollback, or child-cancellation strategy.

## 16. Explaining resource creation and trap registration timing

Read these four consecutive lines:

```bash
workdir="$(mktemp -d "${temp_root%/}/cleanup-lab.XXXXXXXX")" || exit 73
child_pid=''
trap cleanup EXIT
trap 'printf "EVENT signal=TERM\n" >&2; exit 143' TERM
```

`mktemp -d` atomically creates a new directory with a unique name, typically with restricted permissions per the utility and umask. `workdir` stores **the exact granted path**, never a guessed name. If creation fails, the script exits 73 and **never** registers a bogus cleanup for a nonexistent resource.

Right after success, the script initializes owner state and traps. The tiny window between directory creation and trap registration is kept short, yet **cannot be completely eliminated** in shell code if killed at that exact instant; real systems still need external orphan recovery.

Double quotes around paths prevent Bash from splitting paths containing spaces into multiple arguments; quoting **does not verify directory permissions**, which is why the script checks the temp root and relies on `mktemp`.

## 17. Exercise 2 — run the success branch and read the event log

Run:

```bash
bash ./cleanup_lab.sh success
printf 'exit_code=%s\n' "$?"
```

Logical expected output (random path suffix differs):

```text
EVENT mode=success
EVENT workspace=/tmp/cleanup-lab.<unique>
EVENT operation_completed
EVENT cleanup_started
EVENT cleanup_status=ok
exit_code=0
```

Because the script logs events to stderr, when a terminal merges stdout/stderr, display ordering can vary depending on command/collector buffering. Never assert a hardcoded directory name.

**Postcondition check:** the `EVENT workspace=...` path from that run must no longer exist after completion; if it remains, never mark the test PASS merely because `exit_code=0`.

## 18. Exercise 3 — primary failure branch while cleanup still runs

Run:

```bash
bash ./cleanup_lab.sh fail
rc=$?
printf 'observed_main_status=%s\n' "$rc"
```

Expected:

```text
EVENT mode=fail
EVENT injected_failure
EVENT cleanup_started
EVENT cleanup_status=ok
observed_main_status=23
```

`EVENT workspace=...` also appears without needing a fixed path in tests. `exit 23` is an **intentionally injected lab error**, not a system error.

If a modified script mistakenly returns `0` because cleanup ran `exit 0`, this test catches it. Status `70` indicates cleanup failed per lab policy, signaling a resource ownership/permission issue to investigate before passing.

## 19. Exercise 4 — verify nothing outside the workspace is deleted

The sample script runs only:

```bash
rm -f -- "$workdir/input.txt" "$workdir/output.part"
rmdir -- "$workdir"
```

It **never** runs:

```bash
# DO NOT RUN: deletes temp root or uncontrolled globs
# rm -rf "$TMPDIR"
# rm -rf /tmp/cleanup-lab.*
```

Answer in writing: if `workdir` is `/tmp/cleanup-lab.ABC12345` and `/tmp` also holds `other-job.txt`, does cleanup touch `other-job.txt`? **No**, because deletion paths stay strictly inside the created directory.

If an unlisted foreign file appears inside `workdir`, `rmdir` fails and reports a cleanup error rather than deleting unknown files.

## 20. Analyzing the TERM handler

```bash
trap 'printf "EVENT signal=TERM\n" >&2; exit 143' TERM
trap cleanup EXIT
```

When the shell **actually executes the TERM trap**, the handler logs the event and calls `exit 143`; that triggers the `EXIT` handler to run cleanup while keeping the cancellation reason. This is a **convention in the sample script**, not a mandatory standard across every scheduler or OS.

TERM can arrive while Bash waits on a foreground child, delaying trap execution. In `hold` mode, the script backgrounds `sleep` and calls `wait`, making cancellation easy to test from a harness. **Do not assume sending TERM to the parent behaves identically to interactive Ctrl+C in a terminal foreground.**

## 21. Managing the direct child in `hold` mode

```bash
sleep 20 &
child_pid=$!
printf 'EVENT ready\n' >&2
wait "$child_pid"
child_pid=''
```

`$!` holds the PID of the most recently backgrounded job/process per Bash semantics. `wait` waits on the direct child with **no default timeout**. When TERM triggers the trap and exits, `cleanup` uses the saved `child_pid` to send TERM to the child and `wait` for it.

Lab assumptions: `sleep` cooperates with TERM, spawns no grandchildren, and uses no complex IPC. If a child ignores TERM, `wait` in cleanup blocks indefinitely; production requires a **bounded grace deadline and targeted force-stop** managed by a supervisor.

Never treat `kill -0` as proof that an arbitrary PID belongs to a job: `kill -0` checks only existence/signal permissions and suffers from PID reuse. Always record the PID straight from the spawn call.

## 22. Exercise 5 — send TERM from a parent Bash to the lab child only

In the directory containing `cleanup_lab.sh`:

```bash
bash ./cleanup_lab.sh hold &
lab_pid=$!

# Give the test parent a moment to initialize; the next section uses READY sync.
sleep 1
kill -TERM "$lab_pid"
if wait "$lab_pid"; then
    observed=0
else
    observed=$?
fi
printf 'observed_exit=%s\n' "$observed"
```

If the script registered handlers before TERM arrived and had not finished yet, expect `observed_exit=143` along with `EVENT signal=TERM`, `EVENT child_reaped`, and `cleanup_status=ok`.

This is a **simple** test that has a startup race on heavily loaded machines; do not treat a race right at startup as a cleanup bug. Synchronizing on `EVENT ready`, adding timeouts, and writing a log-owning harness come next.

**Only send TERM to the saved `$lab_pid`**; never pass someone else's PID to `kill`.

## 23. Why not use `kill -9` to test successful cleanup?

`SIGKILL` cannot be caught, blocked, or handled by a Bash trap. Force-killing the parent and expecting `EVENT cleanup_status=ok` tests the **wrong contract**.

```text
TERM test:  stop requested → handler can run → observe in-process cleanup
KILL test:  parent force-stopped → handler never runs → external observer/reaper checks leftovers
```

If a crash-recovery lesson requires real `SIGKILL` testing, use an **external harness owning the test process/workspace**, tightly scoped with postcondition cleanup. In this basic lab, analyze KILL on paper to avoid killing unrelated work.

## 24. Ctrl+C differs from parent-sent TERM

When a script runs directly in a terminal, `Ctrl+C` typically sends `SIGINT` to the foreground process group, not a targeted `kill -TERM PID`. If the child runs in the foreground, both parent and child can receive it; with background children and job control off, certain signals are ignored per shell semantics.

Always document the trigger used in tests:

| Test trigger | Target | What it can prove |
|---|---|---|
| `kill -TERM "$lab_pid"` | Newly spawned lab parent script | Parent TERM trap and cleanup per lab mode |
| Pressing `Ctrl+C` | Terminal's foreground process group | Interactive signal propagation/cancellation |
| CI cancel button | Runner/job wrapper | CI runner behavior, often with its own grace/kill |
| Force kill | Target process | In-process cleanup cannot be relied upon |

Only press `Ctrl+C` when the lab script is running in the foreground of a test terminal with no other work running there. Never hardcode a single exit code as “always required” across all shells/terminals on user interrupt.

## 25. Exercise 6 — write a harness synchronized with READY

A test using `sleep 1` before TERM can race on slow machines before traps are registered. Waiting for `EVENT ready` after child startup ensures the script reached the checkpoint.

Create `verify_cleanup.sh` in your **exercise directory** (never at a fixed path in `/tmp`). It controls **only the single Bash process it spawns**:

```bash
#!/usr/bin/env bash
set -uo pipefail
umask 077

test_root="$(mktemp -d "${TMPDIR:-/tmp}/verify-lab.XXXXXXXX")" || exit 2
owned_pid=''

finish() {
    local rc=$?
    trap - EXIT
    trap '' INT TERM
    if [[ -n "$owned_pid" ]]; then
        kill -TERM "$owned_pid" 2>/dev/null || :
        wait "$owned_pid" 2>/dev/null || :
    fi
    rm -f -- "$test_root/run.log" || :
    rmdir -- "$test_root" || :
    exit "$rc"
}
trap finish EXIT

bash ./cleanup_lab.sh hold > "$test_root/run.log" 2>&1 &
owned_pid=$!

ready=0
for ((i = 0; i < 80; i++)); do
    if grep -Fxq 'EVENT ready' "$test_root/run.log"; then
        ready=1
        break
    fi
    if ! kill -0 "$owned_pid" 2>/dev/null; then
        break
    fi
    sleep 0.1
done

if (( ready == 0 )); then
    printf 'FAIL: child did not report READY\n' >&2
    exit 1
fi

printf 'HARNESS: READY observed, requesting TERM\n'
if ! kill -TERM "$owned_pid"; then
    printf 'FAIL: unable to send TERM to owned process\n' >&2
    exit 1
fi

if wait "$owned_pid"; then
    observed=0
else
    observed=$?
fi
owned_pid=''

workspace=''
while IFS= read -r line; do
    case "$line" in
        'EVENT workspace='*) workspace="${line#EVENT workspace=}" ;;
    esac
done < "$test_root/run.log"

if (( observed != 143 )) ||
   ! grep -Fxq 'EVENT cleanup_status=ok' "$test_root/run.log" ||
   [[ -z "$workspace" || -e "$workspace" ]]; then
    printf 'FAIL: status/cleanup/postcondition mismatch\n' >&2
    cat -- "$test_root/run.log" >&2
    exit 1
fi

printf 'PASS: TERM exit=143, workspace absent\n'
```

**Prerequisites:** `grep`, `cat`, `mktemp`, `rm`, `rmdir`, and `sleep` are available on the test machine with compatible semantics. `run.log` sits in a harness-private directory. No `sudo`, no killing by process name, and no project files touched outside the two learner-created scripts.

## 26. Why must the harness store PID and path separately?

`owned_pid` comes from `$!` right after launching `bash ./cleanup_lab.sh hold`. It is never searched by the name `bash` because many other Bash processes may run on the host.

`workspace` is the path **created by the child script** and emitted in controlled dummy logs. The harness reads the log solely to verify the path **no longer exists**, never passing that parsed path to a recursive delete command.

There are two ownership layers:

| Layer | Resources | Cleanup owner |
|---|---|---|
| Script under test | `cleanup-lab.XXXXXXXX`, child `sleep` | `cleanup_lab.sh` |
| Harness | `verify-lab.XXXXXXXX`, `run.log`, script PID | `verify_cleanup.sh` |

If the script under test fails to clean up, the harness **simply reports FAIL** rather than deleting an arbitrary path parsed from logs; orphan recovery belongs to an authorized recovery policy. Separating **observation** from **deletion authority** is an essential safety boundary.

## 27. Explaining limits of READY polling

While `READY` reduces races, this harness does not cover every concurrency case:

- `grep` checks the lab-generated log; accept only fixed event markers, never feeding untrusted user data into parsers.
- `sleep 0.1` sets polling cadence; real elapsed time depends on scheduling.
- At most 80 iterations bound the wait; if READY never appears, report FAIL.
- `kill -0` checks only a harness-owned PID **over a short lifetime**, never as a general identity proof.
- After sending TERM, `wait` in the harness lacks an **outer timeout**; the lab script cooperates with TERM per assumptions.

When adapting to processes that might ignore TERM or spawn grandchildren, use an external supervisor/job-runner deadline and OS-appropriate recovery; never treat this code as a production process-tree manager.

## 28. Exercise 7 — run the harness and read PASS conditions

Run:

```bash
bash ./verify_cleanup.sh
printf 'harness_exit=%s\n' "$?"
```

Valid run output typically shows:

```text
HARNESS: READY observed, requesting TERM
PASS: TERM exit=143, workspace absent
harness_exit=0
```

On FAIL, it prints the log of the **dummy-data lab script**, containing no credentials. Never take that as license to dump real job logs, which in production may contain secrets, internal paths, or customer data.

**Three key assertions:** status 143, cleanup completion event, and absent workspace path. Stricter systems also verify child `sleep` was reaped, total deadline held, and no uncommitted output exists. Here `child_reaped` confirms the code path ran, yet **does not replace** external process inspection in adversarial environments.

## 29. Exercise 8 — intentionally alter one line and predict test failure

In a **copy of the lab**, try altering the handler:

```bash
# BROKEN SAMPLE, for analysis only:
# cleanup() {
#   exit 0
# }
```

If the script receives TERM and cleanup forces `exit 0`, the harness sees `observed != 143` and reports FAIL. If the handler skips `rmdir` while printing `cleanup_status=ok`, the harness detects **the workspace still exists**.

The point is seeing why tests must verify **both return status and real filesystem state**, not just a log string emitted by the same script. Never “make a test PASS” by manually deleting the workspace before the harness checks: that hides bugs and breaks ownership.

## 30. When the child script fails right before READY

Suppose `mktemp -d` fails because the temp root is unwritable. The child script never prints `READY`. The harness will:

1. Inspect the log and find no marker.
2. Potentially observe the PID is no longer running.
3. Report FAIL because the TERM case precondition was unmet.
4. Clean up the **harness's own log directory** in its EXIT handler.

It does not send TERM to a random PID just because the command ended early. When startup failures happen, add a **dedicated test case** for startup failure rather than misclassifying it as TERM cleanup failure.

Separating failure modes avoids mixing dependency/environment errors with interruption-handling bugs.

## 31. Exercise 9 — test timeout using GNU `timeout`

If the environment provides **GNU coreutils `timeout`**, try:

```bash
timeout --signal=TERM --kill-after=2s 1s bash ./cleanup_lab.sh hold
rc=$?
printf 'wrapper_exit=%s\n' "$rc"
```

In GNU `timeout`'s default mode, **`124`** typically signals wrapper deadline expiration; other codes represent wrapper errors, child exits, or KILL, and `--preserve-status` alters the result.

This test expects child `sleep` to stop via cleanup; do not assume BSD/macOS/BusyBox share identical `timeout` options. Tests must verify **tool implementation/version and postconditions**, not `rc=124` alone.

Importantly, sending TERM to a wrapper/process group can differ from sending TERM directly to the Bash parent. GNU `timeout` has its own process-group/foreground semantics; test both if your deployment uses both.

## 32. Waiting timing out does not mean the child stopped

An API can return “timeout” merely because **it stopped waiting**:

```text
T0: start child
T1: wait_for_child(timeout=1 second)
T2: wait returns TIMEOUT
T3: child continues writing a file
T4: caller starts new attempt
```

If staging is deleted at T2 before stopping the child, the child can keep writing to an open file or produce extra output afterward. On POSIX, `unlink` removes the directory entry while open descriptors keep the inode alive; on Windows, sharing rules can block deletion outright.

Sound design separates: **request stop → bounded wait → optional force-stop owned child → confirm/reap → cleanup resources**. In the Bash lab, `sleep` cooperates with TERM; never assume every application behaves the same.

## 33. Exercise 10 — fill out the “stopped” vs “cleaned” table

Fill in outcomes for these observed states:

| Event observed | Child definitely stopped? | Workspace definitely deleted? |
|---|---|---|
| `kill -TERM "$pid"` returned 0 | Not yet | Not yet |
| `Wait-Job -Timeout` returned `$null` | Not yet | Not yet |
| `EVENT cleanup_started` | Not yet | Not yet |
| `wait "$child_pid"` completed | Corresponding direct child exited | Not yet |
| `rmdir "$workdir"` succeeded | Says nothing about process | That directory was deleted |
| Process was KILLed | Parent died | No |
| `finally` exists in source | No | No |
| Observer confirms child gone + workspace absent | Within observed scope | Within observed scope |

Answers appear in columns two and three. Note “child gone” must rely on an appropriate identity/handle, not a reusable PID number alone.

## 34. Exercise 11 — simulate cleanup failures via fake resources without breaking permissions

Never run `chmod 000` on shared directories or corrupt ACLs just to induce cleanup failure. Simulate it in a unit test:

```text
FakeFile:
  close()   → success
  remove()  → PermissionDenied

FakeProcess:
  request_stop() → success
  wait()         → exited

Expected:
  main_status=0
  cleanup_status=failed
  final_status=70
  residual_resource_recorded=true
```

This is pseudocode and an expected contract. When `main_status` is nonzero, `final_status` keeps the primary failure reason and logs the cleanup error separately. The goal is testing **error propagation** without altering out-of-scope filesystem permissions.

## 35. Exercise 12 — two concurrent runs need two separate workspaces

Launch two runs in `success` mode from the same harness/terminal:

```bash
bash ./cleanup_lab.sh success &
first=$!
bash ./cleanup_lab.sh success &
second=$!

wait "$first"
first_rc=$?
wait "$second"
second_rc=$?
printf 'first=%s second=%s\n' "$first_rc" "$second_rc"
```

Assuming `set -e` is not aborting the check block, both codes are normally 0. The `EVENT workspace=...` lines must show **two distinct directory names**. Because each process allocates an exclusive directory via `mktemp -d`, identically named `input.txt` files inside never collide.

Concurrency testing must also check **both workspaces vanished**, not only return codes. To prove collisions cannot occur under all scenarios, rely on `mktemp` and target filesystem contracts; a handful of passing runs is not mathematical proof.

## 36. Exercise 13 — paths with spaces and quoting

If your test environment places `TMPDIR` inside a **separately authorized directory** whose name contains spaces, the script still uses:

```bash
workdir="$(mktemp -d "${temp_root%/}/cleanup-lab.XXXXXXXX")"
rm -f -- "$workdir/input.txt" "$workdir/output.part"
rmdir -- "$workdir"
```

These are **illustrative excerpts from the script**, lacking `temp_root` if run standalone without definitions. Quotes keep the entire path as one argument. Avoid unquoted `rm -f $workdir/input.txt`, as word splitting/globbing can split one path into multiple arguments.

Never set `TMPDIR` inside a system-wide profile just for testing; scope it to **a single lab session** pointing only to a directory you own.

## 37. Bash summary before switching platforms

Three behaviors were verified: (1) on normal success/failure, the `EXIT` trap cleans only the owned files/directory and preserves primary status; (2) when TERM reaches the lab Bash parent, the handler exits 143 and `EXIT` stops/reaps `sleep`; (3) after force-kill/crash, traps are not guaranteed and require an external observer/reaper.

The sample **does not prove** that a child ignoring TERM or spawning grandchildren will stop on time. That belongs to a supervisor or runtime with bounded grace timeouts.

## 38. PowerShell: use `try/finally` and job objects rather than literally translating Bash traps

| Bash/Unix | PowerShell/.NET | Limitation |
|---|---|---|
| `trap cleanup EXIT` | `try/finally` | Not guaranteed after force-kill |
| `mktemp` file/dir | `[IO.Path]::GetTempFileName()` creates file | Still needs ACL/temp-root policy |
| `command &`/`$!` | `Start-Job` or `Start-Process -PassThru` | Jobs differ from native processes |
| `wait PID` | `Wait-Job`, `Wait-Process`, `WaitForExit` | Waiting does not auto-kill |
| `kill -TERM PID` | `Stop-Job`/`Stop-Process`/app stop protocol | No uniform cross-platform signal |
| Numeric `$?` | Boolean `$?`, native `$LASTEXITCODE` | Status semantics differ |

The PowerShell track uses a **background job created by the snippet itself**, avoiding `Stop-Process -Name` and never terminating unrelated processes.

## 39. Exercise 14 — prepare the standalone PowerShell script

In the exercise directory, save the next section's code as `cleanup_lab.ps1`. Run it in a PowerShell session permitted to execute scripts:

```powershell
& ./cleanup_lab.ps1 -Mode success
```

Or via **one** launcher matching your environment, if available:

```text
pwsh -NoProfile -File ./cleanup_lab.ps1 -Mode success
powershell.exe -NoProfile -File .\cleanup_lab.ps1 -Mode success
```

Those two lines are alternatives, not meant to run together. Never weaken organizational execution policy, never require admin rights, and never use real credentials.

## 40. Complete sample: PowerShell temp-file and PowerShell-job cleanup

```powershell
param(
    [ValidateSet('success','fail','hold')]
    [string] $Mode = 'success'
)

$ErrorActionPreference = 'Stop'
$ownedFile = $null
$ownedJob = $null
$mainCode = 0
$cleanupFailed = $false

try {
    $ownedFile = [System.IO.Path]::GetTempFileName()
    Write-Output "EVENT mode=$Mode"
    Write-Output "EVENT file=$ownedFile"

    switch ($Mode) {
        'success' {
            Set-Content -LiteralPath $ownedFile -Value 'fake test data' -ErrorAction Stop
            Write-Output 'EVENT operation_completed'
        }
        'fail' {
            throw 'injected application error'
        }
        'hold' {
            $ownedJob = Start-Job -ScriptBlock {
                Start-Sleep -Seconds 20
                'finished'
            }
            Write-Output 'EVENT ready'
            $done = Wait-Job -Job $ownedJob -Timeout 1
            if ($null -eq $done) {
                Write-Output 'EVENT wait_timed_out'
                $mainCode = 124
            }
        }
    }
}
catch {
    if ($mainCode -eq 0) { $mainCode = 23 }
    Write-Output 'EVENT main_failed'
}
finally {
    Write-Output 'EVENT cleanup_started'

    if ($null -ne $ownedJob) {
        try {
            if ($ownedJob.State -in @('Running','NotStarted','Stopping')) {
                Stop-Job -Job $ownedJob -ErrorAction Stop
            }
            Remove-Job -Job $ownedJob -Force -ErrorAction Stop
            Write-Output 'EVENT job_removed'
        }
        catch {
            $cleanupFailed = $true
            Write-Warning 'Could not stop/remove owned lab job'
        }
    }

    if ($null -ne $ownedFile) {
        try {
            Remove-Item -LiteralPath $ownedFile -Force -ErrorAction Stop
            Write-Output 'EVENT file_removed'
        }
        catch {
            $cleanupFailed = $true
            Write-Warning 'Could not delete lab temporary file'
        }
    }

    if ($cleanupFailed) {
        Write-Output 'EVENT cleanup_status=failed'
        if ($mainCode -eq 0) { $mainCode = 70 }
    }
    else {
        Write-Output 'EVENT cleanup_status=ok'
    }
}

Write-Output "EVENT final_code=$mainCode"
exit $mainCode
```

This is a **PowerShell job lifecycle lab**; it does not directly send TERM/KILL to arbitrary native processes and does not guarantee every grandchild spawned inside a job stops. `124` is a **lesson-internal convention** for wait timeout, not because `Wait-Job` emits GNU `timeout`'s code natively.

## 41. Why is `try/catch/finally` structured this way?

`try` wraps fallible operations (file creation, writing, job spawn/wait). `catch` classifies primary failure as code `23` unless already set by wait timeout. `finally` cleans strictly **`$ownedJob` and `$ownedFile`** created by this run, continuing file cleanup even if stopping/removing the job errors.

`Remove-Item -LiteralPath` avoids wildcard expansion on filenames; `-ErrorAction Stop` ensures cmdlet errors enter `catch`. After `finally`, the script exits with a code accounting for cleanup status. Note `finally` is not guaranteed after host/process force-kill; on Windows, file deletion fails if another handle stays open.

## 42. Exercise 15 — PowerShell success

```powershell
& ./cleanup_lab.ps1 -Mode success
Write-Output "observed_exit=$LASTEXITCODE"
```

Expected (excluding the random path line):

```text
EVENT mode=success
EVENT operation_completed
EVENT cleanup_started
EVENT file_removed
EVENT cleanup_status=ok
EVENT final_code=0
observed_exit=0
```

**Postcondition check:** the path from `EVENT file=...` must no longer exist. For strict automation, pass paths/IDs through a reliable test channel instead of loosely parsing arbitrary logs.

## 43. Exercise 16 — PowerShell primary failure

```powershell
& ./cleanup_lab.ps1 -Mode fail
Write-Output "observed_exit=$LASTEXITCODE"
```

Expected:

```text
EVENT main_failed
EVENT cleanup_started
EVENT file_removed
EVENT cleanup_status=ok
EVENT final_code=23
observed_exit=23
```

`throw` in the fail branch is an **intentional terminating error**, unlike non-terminating cmdlet errors. With native CLIs, inspect `$LASTEXITCODE` immediately after invocation per tool contract; PowerShell `$?` is a Boolean, not a Unix exit code.

## 44. Exercise 17 — `Wait-Job -Timeout` does not auto-stop the job

```powershell
& ./cleanup_lab.ps1 -Mode hold
Write-Output "observed_exit=$LASTEXITCODE"
```

Expected while `Start-Sleep -Seconds 20` is still unfinished after 1 second:

```text
EVENT ready
EVENT wait_timed_out
EVENT cleanup_started
EVENT job_removed
EVENT file_removed
EVENT cleanup_status=ok
EVENT final_code=124
observed_exit=124
```

It is the code in `finally` calling `Stop-Job` on `$ownedJob` and `Remove-Job`, because `Wait-Job -Timeout 1` only bounds the wait. If the job finishes early for unexpected reasons, record that separately instead of claiming cleanup always causes a timeout.

## 45. Do not over-broadly clean up in PowerShell

```powershell
# DO NOT run on a working session or shared host:
# Get-Job | Stop-Job
# Get-Process powershell | Stop-Process
# Remove-Item -Path "$env:TEMP\*" -Recurse -Force
```

These commands can stop jobs/processes or delete files **not owned by the exercise**. The lab touches only objects created by its own code: `$ownedJob` and `$ownedFile`.

Even inside a shared-ACL temp root, delete only the exact path the job owns. In environments where an adversary could swap paths between open and delete, use a private root and handle/ACL-based safety; the sample script is not a full multi-user hardening solution.

## 46. `GetTempFileName()` differs from `GetRandomFileName()`

```powershell
$root = [IO.Path]::GetTempPath()
$candidate = [IO.Path]::GetRandomFileName()
Write-Output "Temp root: $root"
Write-Output "Candidate only: $candidate"
```

`GetTempPath` locates the root. `GetRandomFileName` **only returns a candidate name** without creating a file. Running `Test-Path` followed by `Set-Content` creates a TOCTOU race. By contrast, `GetTempFileName` creates an **actual new file** via the runtime API.

To defend against adversarial races, use exclusive creation such as `FileMode.CreateNew` with a private ACL rather than merely picking a random string.

## 47. PowerShell jobs differ from native processes

`Stop-Job` manages the job object created by `Start-Job`. If the job runs a native program that spawns descendants, you cannot assume `Stop-Job` stops **every descendant**.

For native processes, use the process object from `Start-Process -PassThru`/`System.Diagnostics.Process`; `WaitForExit(milliseconds)` only **bounds waiting**, without killing; `Stop-Process` can terminate abruptly rather than gracefully. On Windows, Job Objects and console control events follow a different model than Unix process groups.

This exercise deliberately tests **job lifecycle**, rather than claiming equivalence to Bash `SIGTERM` on a direct child.

## 48. Why is Ctrl+C in PowerShell a separate case?

In a PowerShell host, Ctrl+C requests pipeline cancellation. The order of `finally`, active jobs, exit status, and forwarding to native children depends on host/runtime and launch mode.

Never copy `trap 'exit 130' INT` into Windows PowerShell assuming identical behavior. To measure real Ctrl+C behavior, spawn a **separate PowerShell process in an isolated test environment**, use an authorized supervisor, and observe resources externally. Never force-stop your working terminal or live services for an exercise.

## 49. Extension 1 — interruption before and after workspace creation

In the Bash sample, a signal can arrive at:

```text
A: before mktemp -d
B: after mktemp -d succeeds, before trap EXIT
C: after trap, before input.txt
D: while child sleep is running
E: after output.part is written
```

Point A leaves no temporary resources. Point B has a **tiny yet real race window**: if killed at that instant, the shell runs no trap. Points C–E can clean up if the shell remains alive and handles the signal. Exercise: for each point, tabulate **leftover resources, expected events, observer, and whether a reaper is needed**.

Never inject signals into your working terminal's PID; when precise injection is required, use handshakes/barriers and a supervisor inside an isolated lab.

## 50. Extension 2 — idempotent cleanup requires ownership checks

Running a cleanup routine twice must never delete published output, signal a reused PID, or touch another attempt's files. The Bash sample runs `rm -f` on two known filenames, yet a second `rmdir` fails because the directory is already gone; hence the whole handler is **not idempotent by return-code contract**.

Maintain a state registry (`created/opened/closed/removed/unknown`). Retry an operation only with solid evidence the target still belongs to the job, never relying on `Test-Path` or `kill -0` alone to verify ownership.

## 51. Extension 3 — cleanup failure must not hide the primary error

Simulate:

```text
main_status=23
remove input.txt=success
remove output.part=permission_denied
rmdir workspace=failed

expected:
  final_code=23
  cleanup_status=failed
  residual_resource_recorded=true
```

When `main_status` is `0`, lab policy uses `70` on cleanup failure. When the primary failure is nonzero, preserve the original cause code and log cleanup failure separately. Even if one cleanup step fails, **independent and still-safe steps** should still be attempted; never elevate privileges or wipe the temp root.

This is a simulation only—never run `chmod 000` on someone else's directory.

## 52. Extension 4 — child uncooperative with TERM

`sleep` in the demo accepts TERM. Real applications can ignore TERM or hang. In that situation, the sample script's `wait` inside cleanup **blocks forever**.

A production supervisor needs:

```text
cancel requested
  → stop accepting new work
  → request graceful stop of owned child
  → wait with bounded grace
  → optionally force-stop exact owned process/tree
  → confirm/reap
  → close handles, release locks
  → remove temporary artifacts
```

**Do not** swap `sleep` for an untrusted service and test directly against the current harness; use a process API with timeouts/cancellation and an explicit escalation policy.

## 53. Extension 5 — reaping the direct child does not prove the whole tree exited

```text
Bash parent
  └── child A
        ├── worker B
        └── detached helper C
```

`wait "$child_pid"` tracks only the direct child per shell semantics, not automatically stopping B and C when A exits. In real systems, evaluate process groups/sessions, cgroups, Windows Job Objects, or tree-aware supervisors. A descendant can detach or be reparented to init/service manager.

**Exercise:** explain why `EVENT child_reaped` in the script proves only that `wait` completed for the known direct child, not that all descendants terminated.

## 54. Extension 6 — Ctrl+C must be tested independently from TERM

In a practice terminal, run `bash ./cleanup_lab.sh hold` in the foreground and press Ctrl+C **after `EVENT ready`**, only when no other work shares that terminal. Record the event stream, exit status, and resource state.

Differences arise because the terminal sends SIGINT to the foreground process group; background `sleep` has different signal dispositions in non-interactive Bash; Bash can defer traps while inside `wait`; and CI runners may not send INT on cancel.

Never infer from `kill -TERM "$lab_pid"` that Ctrl+C always produces status 143. Windows console/PowerShell has its own stop model as well.

## 55. Extension 7 — never register a trap to delete an unallocated path

```bash
# DANGEROUS PATTERN — DO NOT RUN:
# trap 'rm -rf "$WORKDIR"' EXIT
# WORKDIR="$(tool_might_fail)"
```

If setup fails, `WORKDIR` can be empty, malformed, or point somewhere unowned by the job. The sample script registers its handler only after `mktemp -d` succeeds. With multiple resources, use an **ownership registry**: append objects/paths/handles only after creation APIs succeed, and tear down in dependency order.

**Exercise:** order `create → register → use → request stop → wait/reap → close → unlink → release` and explain why registering as close as possible to creation matters.

## 56. Extension 8 — a lock file is not by itself a locking protocol

`touch job.lock` or creating a fixed filename does not prove a process owns a lock. If the job crashes, a marker file remains; if retried, the old PID may have been reused.

Appropriate solutions depend on the problem: `flock` on open handles where supported, Windows file-sharing/Mutexes, atomic creation with explicit leases, or a distributed lock backend across hosts. **Never delete an arbitrary lock file solely by matching a PID**; verify generation/owner/lease first.

This lab creates no locks, so expected cleanup must never gain permission to delete unrelated workspace locks.

## 57. Extension 9 — interruption before and after atomic publish

A real workflow separates:

```text
input.txt      → staging workspace only
output.part    → partial result, discard on cancel before commit
report.json    → validated, published output owned by publisher
```

| Interruption point | Required outcome |
|---|---|
| Before validation | Do not publish partial output |
| During validation | Do not publish unvalidated output |
| Before commit | Staging may be discarded |
| After successful commit | Final output preserved; cleanup deletes staging only |

Exercise: design **two interruption cases straddling the commit point** and state who owns the final file after publish. Never test `mv` or `Move-Item` on production documents; use private fixtures and verify rename/replace semantics for integration tests.

## 58. Extension 10 — recovery when parent is KILLed

After `SIGKILL`, power loss, kernel crash, or container force-stop, in-process handlers never execute. An authorized observer/reaper must:

1. Identify the job ID and generation/attempt ID from the orchestrator.
2. Verify the job genuinely terminated, never relying on a lone PID due to PID reuse.
3. Verify workspace root and ownership through a trusted mechanism.
4. Respect any grace/retention policy in case children still hold resources.
5. Delete only entries inside the authorized namespace.
6. Record residual status/cleanup outcomes for operator inspection.

```bash
# DANGEROUS — DO NOT use as a reaper:
# rm -rf /tmp/cleanup-lab.*
```

That command could wipe the workspace of a still-running attempt. On paper, diagram **the event sequence and ownership** rather than running a sweeping delete.

## 59. Extension 11 — retries after timeout and orphans

Suppose attempt 1 created staging and was killed before finishing cleanup. Attempt 2 allocates a **fresh workspace**, reads clean input, and publishes valid output. A reaper cleans attempt 1's leftovers after verifying lease/ownership.

Write rules ensuring:

- Never reuse a directory merely because the `job-name` looks identical to the previous run.
- Never promote leftover `output.part` as final output.
- Never overwrite a valid final report unless policy explicitly allows it.
- If commit succeeded just before timeout, retries must be idempotent by generation/request ID.
- Never let a reaper delete final outputs owned by the publisher.

This is a paper simulation creating no files.

## 60. Extension 12 — never enable secret-exposing traces while investigating

Bash `set -x` prints commands **after variable expansion**. PowerShell `Start-Transcript`/`Trace-Command` and native stderr can likewise capture credentials or URLs. Never print `env`, full configs, or token-bearing arguments just to check whether cleanup ran.

Appropriate structured logs look like:

```text
event=cancel_requested reason=deadline
event=child_stop_requested
event=child_exited exit_reason=terminated
event=cleanup_finished cleanup_status=ok
```

These lines represent a **dummy schema**. Use dummy data in labs, control log access/retention, and never treat masking as permission to log raw secrets.

## 61. Extension 13 — sourcing a script differs from running it as a standalone process

`bash ./cleanup_lab.sh` runs in a separate Bash process. If you run:

```bash
# DO NOT source the lab script into your working terminal:
# source ./cleanup_lab.sh
```

`set -euo pipefail`, traps, and `exit` inside the script affect the **caller's shell**. This lesson intentionally implements an executable standalone script.

Writing a reusable Bash library requires functions with explicit contracts, avoiding arbitrary `exit`, preserving existing traps, and leaving caller shell state intact. Never paste a full-lifecycle standalone script straight into a sourced production library.

## 62. Extension 14 — paths with spaces do not alter ownership

Bash:

```bash
# Excerpt only, do not run standalone without defining variables:
# printf '%s\n' "$workdir"
# rm -f -- "$workdir/input.txt"
```

PowerShell:

```powershell
# Excerpt:
# Remove-Item -LiteralPath $ownedFile -Force -ErrorAction Stop
```

Proper quoting is necessary to keep a path as **one argument**, yet does not guarantee the file actually belongs to the job or wasn't redirected via symlinks/reparse points. Enforcing ownership and root permissions is separate from shell syntax.

## 63. Exercise 18 — design a version supporting real child timeouts

Translate the Bash demo into an **interface diagram**, without needing process-group stop commands:

```text
start_child(args) -> OwnedProcessHandle
wait(handle, operation_deadline) -> EXITED | TIMEOUT | ERROR
request_graceful_stop(handle) -> REQUEST_SENT | UNSUPPORTED
wait(handle, grace_deadline) -> EXITED | TIMEOUT
force_stop(handle) -> ONLY if authorized and still owned
reap(handle) -> RELEASED
cleanup(files, locks) -> COMPLETE | RESIDUAL
```

State which APIs you would choose for: (a) Bash/Unix with a supervisor, (b) Python `subprocess.Popen`, (c) PowerShell `System.Diagnostics.Process`, (d) CI/container runtimes.

**Suggested answer:** `wait` normally only waits without killing; `Popen.communicate(timeout)` requires the caller to stop/reap; `Process.WaitForExit(ms)` only bounds waiting; CI/containers should use OS-appropriate orchestration controls. Stopping an entire tree is separate from stopping a direct child.

## 64. Exercise 19 — unit-test state ordering without sending real signals

Simulate:

```text
FakeChild:
  running=true
  stop_requested=false
  request_stop() sets stop_requested=true
  wait() returns EXITED

FakeWorkspace:
  created=true
  remove_known_files() succeeds
  remove_empty_dir() succeeds

Expected calls:
  request_stop → wait → remove_known_files → remove_empty_dir
Expected final state:
  child_exited=true; workspace_absent=true
```

This is pseudocode. Testing call ordering and fake timeouts in unit tests does not replace **OS integration tests**: keep a separate test verifying real signal delivery on the target runtime and an external observer test for KILL/crash.

## 65. Exercise 20 — responsibility matrix across CI, containers, and services

| Environment | Who requests stop? | Who cleans up after process is killed? |
|---|---|---|
| Interactive shell | Terminal/user | User or process/test harness |
| CI runner | Scheduler/job runner | Runner teardown + reaper/artifact policy |
| Docker container | Container runtime/PID 1 path | Runtime/volume lifecycle + app operator |
| Kubernetes Pod | Kubelet/orchestrator with grace | Controller/operator/recovery service |
| systemd service | systemd per unit config | Service manager and cleanup job |
| Windows Task Scheduler | Task scheduler per settings | Host supervisor/maintenance policy |

Never assume every orchestration layer delivers `SIGTERM` straight to your Bash child. Docker PID 1, shell wrappers, Kubernetes `preStop`, and forced kills change cleanup timing; test in a **staging deployment**, never by killing production workloads.

## 66. Exercise 21 — self-score a test case

Evaluate each case against four criteria totaling 10 points:

| Criterion | Points | PASS description |
|---|---|---|
| Boundaries and ownership | 3 | Controls only test-owned children and files |
| Exit reason/status | 2 | Distinguishes success/failure/cancel/timeout |
| Postconditions | 3 | Child exited, workspace absent or residual recorded |
| Evidence and security | 2 | Verifiable events, no sensitive data printed |

A case scoring **FAIL on ownership** must not pass regardless of total score, because it risks deleting resources belonging to other processes. This rubric reviews design quality and does not replace executable assertions.

## 67. Diagnostic matrix when an interrupted script fails cleanup

| Observed symptom | Possible cause | What to verify |
|---|---|---|
| No `EVENT cleanup_started` seen | Trap unregistered, early crash, or KILL | Timeline/launcher and ownership |
| `SIGTERM` sent OK yet handler didn't run | Shell waiting on child or signal hit wrong target | PID/foreground group, shell behavior |
| `Ctrl+C` gives different status than TERM test | `SIGINT` differs from `TERM`, different process group | Test each trigger independently |
| `EXIT` trap didn't run after `SIGKILL` | Uncatchable signal | External observer/reaper |
| Status after failure is 0 | Cleanup/logging overwrote original code | Capture `$?` on handler entry |
| Status after TERM isn't 143 | Handler skipped, different OS/shell context | Check events and exit reason |
| Status 70 after success | Cleanup failed per lab policy | Check `cleanup_status` and leftovers |
| `rm -f` errors | Wrong path, permissions, or filesystem issue | Verify only job-owned paths |
| `rmdir` reports not empty | Unexpected file inside workspace | Never switch blindly to `rm -rf` |
| Directory remains despite cleanup-ok log | Log diverges from reality, race, or wrong path checked | Independent observer, exact run path |
| File unlinked yet disk remains full | POSIX child holds open descriptor | Stop/close/reap child first |
| Windows cannot delete temp file | Open handle/file sharing/ACL | Dispose handles, verify identity |
| Child `sleep` outlives script | Parent failed to stop/wait or wrong signal target | Track direct process |
| Child A exited yet helper C remains | Descendant outside direct `wait` | Supervisor tree/cgroup/job object |
| Handler hangs inside `wait` | Child ignores TERM or deadlocked | Grace deadline/escalation policy |
| Harness never sees `READY` | Startup failure, `mktemp` failed, bad script path | Read dummy log, classify startup |
| Harness times out before `READY` | Slow runner or stuck script | Poll cap, preflight, sufficient budget |
| TERM arrived before trap registered | Manual test startup race | Synchronize with `READY` |
| `grep` misses event | Log format mismatch, quotes/newline | Check exact marker, dummy data |
| Two runs pick same workspace name | Hardcoded name or wrong API | Exclusive temp creation |
| Two runs share filename `input.txt` safely | Each run has its own workspace | Verify parent path |
| Harness deletes script's files instead of observing | Broken ownership boundary | Separate both registries |
| `mktemp -d` missing | Runtime lacks utility | Pin dependency/alternate runtime |
| `mktemp` template rejected | GNU/BSD/BusyBox differences | Check target tool implementation |
| Temp root not absolute | Bad `TMPDIR` supplied by launcher | Validate root, never delete blindly |
| `kill -0` “sees” PID belonging to another process | PID reuse or namespace | Process handle/owner/generation |
| `kill -TERM -- -PGID` hits user's shell | Wrong process group targeted | Never run that command in the lab |
| PowerShell `Wait-Job -Timeout` returns null, job lives | Wait stopped without stopping job | Stop/Remove exact `$ownedJob` |
| `Stop-Job` stops job yet native child lives | Child tree unmanaged | Process handles/supervisor |
| `Remove-Job` reports not found | Already removed or host changed | Scope and state checks |
| PowerShell `finally` skipped after force-stop | Runtime terminated | External recovery |
| PowerShell fail branch skips `catch` | Non-terminating cmdlet error | `-ErrorAction Stop` per command |
| PowerShell `$?` is True while CLI exited nonzero | Different status model/timing | Capture `$LASTEXITCODE` immediately |
| `GetRandomFileName` treated as existing file | API only picks candidate name | Exclusive file creation |
| PowerShell `Remove-Item -Path` hits multiple files | Wildcard expansion | `-LiteralPath` and ownership |
| Timeout test marked PASS while child still runs | Only wrapper status asserted | Verify child state and resources |
| GNU `timeout` returns status other than 124 | `--preserve-status`/KILL/wrapper error | Tool version/options/exit contract |
| Ctrl+C in CI differs from terminal | Runner doesn't send terminal-style SIGINT | Host-level cancellation test |
| Docker PID 1 drops TERM forwarding | Shell wrapper/process topology | Exec form/supervisor and reaping |
| Kubernetes force-kills before cleanup finishes | Grace period too short, `preStop` | Orphan recovery |
| Flaky PASS/FAIL runs | `sleep` near threshold, scheduling jitter | Fake clock/barriers/test margins |
| Retry publishes partial output | Missing validation/commit gate | Publish only on success |
| Committed final output deleted by cleanup | Ownership not transferred at commit | Separate publisher and staging |
| Stale lock file after restart | Missing lease/generation/reaper | Recovery protocol |
| Reaper deletes active job's workspace | Relies on globs/stale PID | Ownership/lease proof |
| Logs expose token when `set -x` enabled | Bash traces expanded values | Test with dummy data/allowlist |
| Cleanup finishes yet process exit hangs | Child/FD still open or scheduler issue | Child registry, close pipes/streams |
| PowerShell launch blocked by execution policy | Host security policy | Respect policy, use authorized environment |

Helpful debugging order: verify **exact script/interpreter** → exact event trigger → handler registered/executed → direct child stopped/reaped → files/locks cleared → output committed → cleanup preserved exit code. Back every conclusion with a measurement, not a single log line.

## 68. Checklist before running the lab or applying ideas to production

1. **Choose either Bash or PowerShell clearly**; never mix syntaxes.
2. **Read safety rules** and touch only directories you own.
3. **Verify `mktemp` availability and template support** on that system.
4. **Never use `sudo`/admin** to “fix” a test.
5. **Never hardcode a temp filename inside a shared directory**.
6. **Create workspaces via atomic create-and-name APIs**, not check-then-touch.
7. **Distinguish temp root from per-run `workdir`**.
8. **Record ownership immediately upon creating a resource**.
9. **Register cleanup right after creation succeeds**.
10. **Never register a trap deleting an unverified path**.
11. **Capture primary exit status before cleanup/logging commands**.
12. **Never hardcode `exit 0` inside every handler**.
13. **Distinguish TERM/INT from KILL**.
14. **Never expect traps/`finally` to run after force-kill**.
15. **Signal only processes spawned by the exercise itself**.
16. **Never kill by broad process-name patterns**.
17. **Save PID/process handle right at spawn**, never search by name.
18. **Use `wait` only on owned children/jobs of matching type**.
19. **Remember `wait`/`Wait-Job -Timeout` does not auto-stop children/jobs**.
20. **Never extrapolate signal exit codes from one OS alone**.
21. **Use `READY` or barriers when injecting events at specific points**.
22. **Bound `READY` polling**, never poll forever.
23. **Set an outer timeout for uncooperative test processes**.
24. **Design bounded grace periods** for production children.
25. **Never force-stop before verifying ownership scope**.
26. **Stop/wait children before deleting files they still use**, per protocol.
27. **Close handles/streams before unlinking where the OS requires it**.
28. **Delete only known files created by the run**.
29. **Never wipe all of `TMPDIR`/`TEMP`**.
30. **Never run `rm -rf` on untrusted paths**.
31. **Never delete unknown files merely because `rmdir` failed**.
32. **Log cleanup warnings when residual resources remain**.
33. **Never let secondary cleanup errors hide the primary error**.
34. **Never mark PASS solely because `cleanup_started` printed**.
35. **Post-check that the directory truly no longer exists**.
36. **Inspect children from an external process when required**.
37. **Keep harness ownership separate from script-under-test ownership**.
38. **Never feed paths parsed from untrusted logs into delete commands**.
39. **Keep secrets out of `set -x`, transcripts, and native stderr**.
40. **Use dummy data for all cancellation tests**.
41. **Verify normal success and failure paths before testing TERM**.
42. **Test timeout wrappers separately from direct TERM**.
43. **Define how cancellation-requested differs from canceled**.
44. **Maintain an orphan cleanup policy for KILL/crashes**.
45. **Never assume a process is dead solely from a stale PID file**.
46. **Separate staging from final published output**.
47. **Define commit point, retries, and idempotency**.
48. **Verify differences across Windows/Unix/CI/container hosts**.
49. **Mark missing dependencies as SKIPPED**, never weaken machine policy.
50. **Confirm completion only when both exit reason and postconditions match**.

## 69. Self-check questions

1. Why is testing only the script's success path insufficient?
2. Here, how does `temp_root` differ from `workdir`?
3. Why use a unique directory-creation API instead of a fixed `/tmp/job` name?
4. How does `mktemp -d` differ from `mktemp -u`?
5. What does `umask 077` typically enforce on newly created resources?
6. Why does quoting `"$workdir/input.txt"` not replace verifying ownership?
7. Why is `trap cleanup EXIT` registered immediately after creating the workspace?
8. Can the race window between `mktemp -d` and `trap` be eliminated completely in Bash?
9. What terminal action typically triggers `SIGINT`?
10. Can a shell catch and handle `SIGTERM`?
11. Can `SIGKILL` trigger a Bash `EXIT` trap?
12. Why does foreground `Ctrl+C` differ from sending TERM directly to the Bash parent?
13. Why is `trap 'exit 143' TERM` not a universal code across every OS?
14. In Bash cleanup, why capture `local original=$?` on the very first line?
15. When cleanup fails after main status 0, which final code does the exercise use?
16. When main fails with 23 and cleanup succeeds, what is the final code?
17. If main fails with 23 and cleanup also fails, what information must be preserved?
18. Why is `rm -f` on two known files safer in scope than `rm -rf "$TMPDIR"`?
19. What does `rmdir` failing with non-empty indicate?
20. What does `$!` return right after `sleep 20 &`?
21. Does `wait "$child_pid"` automatically send TERM if waiting too long?
22. Why does `kill -TERM "$child_pid"` succeeding not prove the child exited?
23. Can OS process PIDs be reused?
24. Why does `kill -0 PID` not prove ownership?
25. What role does `EVENT ready` play in the harness?
26. Why can a naive `sleep 1; kill -TERM ...` test be flaky?
27. Which two ownership registries does the harness maintain?
28. Which three postconditions does the harness assert on TERM?
29. Why does the harness avoid deleting a workspace parsed from logs when a test fails?
30. When does GNU `timeout` normally return 124?
31. Can `timeout --kill-after` be assumed available on every Unix?
32. Does a direct child exiting prove all its grandchildren exited?
33. Why does a child ignoring TERM hang the sample cleanup?
34. What role does `try/finally` play in PowerShell?
35. Is PowerShell `Stop-Job` identical to `Stop-Process`?
36. Does `Wait-Job -Timeout 1` automatically kill the job?
37. Why does the PowerShell lab use `$ownedJob` instead of `Get-Job | Stop-Job`?
38. How does `GetTempFileName()` differ from `GetRandomFileName()`?
39. What bug does PowerShell `Remove-Item -LiteralPath` prevent?
40. In PowerShell, is `$?` a numeric exit code like Bash?
41. When should PowerShell `$LASTEXITCODE` be checked?
42. In the PowerShell script, is code 124 a universal standard or a lesson convention?
43. When a runtime is force-killed, is `finally` guaranteed to run?
44. Do published output and unvalidated `output.part` share the same cleanup authority?
45. How can a “cancel right after commit” race corrupt data?
46. When a job is KILLed leaving a workspace behind, who handles recovery?
47. Why avoid cleaning orphans solely by glob prefix and PID?
48. How do fake clocks or barriers help interruption testing?
49. Why is logging `cleanup_started` insufficient to mark PASS?
50. Outline a safe TERM test flow from spawning a child through confirming cleanup.

## 70. Suggested answers and self-assessment criteria

- **1–5:** Failures/interruptions/timeouts can leave leftover resources; `temp_root` is shared while `workdir` belongs to the run; `mktemp -d` creates an actual directory while `-u` only picks a name; `umask 077` restricts initial resource permissions per POSIX semantics.
- **6–10:** Quotes preserve a path argument without proving ownership; registering traps right after creation shrinks the orphan gap; a small gap still exists under kill/crash; Ctrl+C typically sends SIGINT to the foreground process group; TERM can be caught depending on context.
- **11–15:** KILL cannot be trapped; Ctrl+C differs from TERM in signal target and process group; 143 is a lab convention; original status must be captured before logging/cleanup; when main is 0 and cleanup fails, the lab returns 70.
- **16–20:** Main error 23 stays 23; cleanup failures must log residual status; deleting two known paths limits blast radius whereas deleting temp root destroys others' data; `rmdir` failure points to unknown files/permissions; `$!` captures the recently backgrounded child PID/job.
- **21–25:** `wait` only waits, `kill` only sends a request without proving exit; PID reuse is real; `kill -0` does not prove ownership; READY acts as a barrier proving the script reached the checkpoint.
- **26–30:** Fixed delays race against startup; the harness owns logs/script PID while the script owns `sleep`/workspace; assert exit 143, `cleanup_status=ok`, workspace absent; never delete paths outside your registry; GNU `timeout` in default mode returns 124 on timeout.
- **31–35:** GNU flags are not universally portable; reaping a direct child does not guarantee descendants stopped; a child ignoring TERM blocks `wait`; `try/finally` cleans along normal/exception control flow; `Stop-Job` targets jobs while `Stop-Process` targets processes.
- **36–40:** `Wait-Job -Timeout` bounds waiting only; stop only owned jobs; `GetTempFileName` creates a real file while `GetRandomFileName` returns a candidate string; `LiteralPath` disables PowerShell wildcards; PowerShell `$?` is Boolean.
- **41–45:** Capture native exit via `$LASTEXITCODE` immediately after invocation; 124 in the PowerShell demo is lab-chosen; force-kill skips `finally`; staging and final output have distinct owners; post-commit cleanup can accidentally delete valid committed results.
- **46–50:** Authorized reapers must verify owner/lease/generation rather than blind globs/PIDs; fake clocks/barriers reduce flakiness and hit exact timing points; `cleanup_started` does not prove files/children are gone; test TERM only on owned children: wait READY, send TERM, wait, check exit/code/resources, then clean up harness workspace.

**Self-assessment:** reciting definitions is not enough in practice; for question 50, state at least **create with owner → sync READY → cancel exact PID → wait/reap → inspect workspace → confirm exit reason → clean harness**. Whenever a case cannot prove a postcondition, record “NOT VERIFIED” instead of marking PASS.

## 71. Practice result submission template

```text
LESSON: Designing Cleanup When a Script Is Interrupted
IMPLEMENTATION: Bash | PowerShell
RUNTIME_VERSION: <observed in environment>
CASE_ID: <S1/F1/C1/T1/...>
TRIGGER: <success/exit23/TERM/wait-timeout/other>
OWNED_PROCESS: <only lab-created child/job>
OWNED_WORKSPACE: <lab-generated identifier>
EXPECTED_MAIN_STATUS: <number or named reason>
OBSERVED_MAIN_STATUS: <number or named reason>
CHILD_POSTCONDITION: <exited | no-child | not-verified>
TEMP_POSTCONDITION: <removed | residual | not-verified>
CLEANUP_EVENT: <ok | failed | not-observed>
FINAL_OUTPUT_STATE: <none | validated-published>
SECURITY_CHECK: <no external kill/delete; dummy data only>
RESULT: <PASS | FAIL | SKIPPED | NOT VERIFIED>
NOTES: <short diagnosis; no secrets>
```

Fill out this form only with genuine observations. Never mark `PASS` from reading without running tests. Never include internal absolute paths or credential-bearing logs when sharing outside authorized groups.

## 72. Conclusion

**Cleanup on interruption is a problem of ownership, ordering, and postconditions**, not merely tacking on `trap` or `finally`. A script must track which files it created, which children are running, when staging may be deleted, who owns committed output, and how to preserve the real primary failure code if cleanup fails too.

In the Bash track, we combined `mktemp -d`, `trap EXIT/INT/TERM`, `wait`, and workspace-scoped deletion, then used a `READY`-synchronized harness to send TERM only to the child we spawned and verify both exit status and directory absence. The PowerShell track practiced `try/catch/finally`, `GetTempFileName`, `Start-Job`, `Wait-Job -Timeout`, `Stop-Job`, and `Remove-Job` within clear resource bounds.

**No in-process handler is guaranteed after force-kill or power loss.** Real systems therefore combine bounded grace periods, process-tree supervision for descendants, controlled orphan reapers, explicit publish contracts, and external postcondition testing. That puts every skill from module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**—shells, paths, quoting, environment, streams, exit codes, and processes—to work building automation that **cancels safely, protects unrelated resources, and proves its state**.
