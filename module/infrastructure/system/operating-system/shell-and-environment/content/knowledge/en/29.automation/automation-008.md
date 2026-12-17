# Job Locking and Preventing Overlapping Runs

A report-aggregation task is scheduled to run every five minutes. Run 1 takes eight minutes due to a slow API; at minute five, the scheduler starts Run 2. Both read the same batch of orders, write the CSV file, send notifications, and update the database. Their process names differ and the code looks valid, yet the result may be an overwritten report, double-processed orders, or a transaction observing inconsistent state.

**Scheduling** decides when a run request is generated; **job locking** decides whether multiple runs may enter a contended critical section simultaneously. Lengthening the interval or adding `sleep` does not solve the problem because jobs can hang, machines can pause, retries can arrive late, or multiple hosts can trigger the same job.

This lesson belongs to the **Automation** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Knowledge of the shell, paths, quoting, environment variables, pipelines, exit codes, and process management will be applied to understand `flock`, Python `fcntl`, atomic `mkdir`, Windows named mutexes, cron, Task Scheduler, systemd, Kubernetes CronJobs, and distributed locking options. The goal is picking the right **lock scope, busy policy, ownership lifecycle, and recovery plan** without losing data.

> **Safety boundary:** examples create resources strictly inside learner-owned test directories or hold a demo mutex briefly. Never alter real system cron/Task Scheduler configs, never kill unverified processes, never delete lock files held by active processes, and never connect to production Redis/databases for practice.

## 1. What Is Overlap?

**Overlap** is the state where two or more execution runs belonging to **the same concurrency-excluding work scope** are active simultaneously.

```mermaid
gantt
    title 5-minute schedule, 8-minute job duration
    dateFormat HH:mm
    axisFormat %H:%M
    section Runs
    Run A :a, 08:00, 8m
    Run B :b, 08:05, 8m
    Run C :c, 08:10, 8m
```

At 08:05, B starts while A is still running. That may be completely valid if the two runs are independent; it becomes dangerous when they touch a shared resource that does not tolerate concurrent access.

### 1.1. Scope Locks by Resource or Business Key

| Task | Lock Scope to Consider | Why |
| --- | --- | --- |
| Rotating a shared log file | Per file/log stream | Two writers/rotators could contend on the same filename. |
| Syncing a customer | Per `tenant_id` | Other tenants can still sync in parallel if independent. |
| Sending invoice per order | Per `order_id` and business state | Must avoid sending the same invoice twice. |
| Schema migration | Per database/schema | Prevent two migrations altering structure together. |
| Purging data in one shard | Per `shard_id` | Avoid locking the whole system unnecessarily. |
| Exporting a periodic report | Per report type and reporting period | Prevent overwriting artifacts for the same period. |

An overly coarse lock creates bottlenecks; an overly narrow lock fails to protect shared resources. Never name a lock after a PID or a fresh UUID per run: if every run picks a **different lock**, they never mutually exclude each other.

### 1.2. Lock Scope Must Cover All Launchers

The same script may be invoked by cron, a terminal, systemd, CI, an API, or containers. A local mechanism prevents overlap **only among processes sharing that exact mechanism**.

```text
Single process           → thread/task synchronization
Multiple procs, one host → OS file lock / named mutex / supervisor
Multiple hosts           → database / distributed coordination
Shared business resource → add transactions, idempotency, or fencing
```

**Identical file path strings on two different machines do not prove they lock the same underlying object.**

## 2. Locks Differ From Marker Files, PID Files, and "Running" Flags

Several concepts look similar yet are not interchangeable:

| Term | Meaning | Self-Enforces Single Owner? |
| --- | --- | --- |
| **Lock primitive** | Atomic acquire/release operation per specific protocol. | Yes, within the limits of the primitive and backend. |
| **Lock file** | A pathname opened by multiple processes to lock. | No, if processes only check file existence. |
| **PID file** | File recording a PID for observation/coordination. | No. |
| **Marker file** | Indicator of started, running, or completed state. | No, unless backed by proper atomic acquire/recovery. |
| **Advisory lock** | Cooperating processes voluntarily obey the lock. | Only across cooperating code paths. |
| **Lease** | Time-bounded ownership that can be renewed. | Conditionally; old owner may still run after expiry. |
| **Idempotency key** | Identifies the same business action to avoid duplicate effects. | Does not by itself prevent two workers running together. |

### 2.1. The `if not exists` Then `touch` Trap

```bash
# DO NOT USE FOR LOCKING
if [ ! -e "$lock_file" ]; then
  touch "$lock_file"
  run_job
fi
```

Both processes can evaluate `! -e` as true before either calls `touch`. This is **time-of-check to time-of-use (TOCTOU)**.

```mermaid
sequenceDiagram
    participant A as Process A
    participant B as Process B
    participant FS as Filesystem
    A->>FS: does lock file exist?
    FS-->>A: No
    B->>FS: does lock file exist?
    FS-->>B: No
    A->>FS: touch
    B->>FS: touch
    Note over A,B: Both proceed
```

Waiting 100 ms and re-checking changes race probability without turning two separate operations into one atomic operation.

### 2.2. Never Use PID Files to Infer the Owner Is Alive

PIDs can be **reused**. `kill -0 "$pid"` on POSIX does not prove that PID still belongs to the old job: it may belong to an unrelated process, and errors from `kill -0` can also reflect permission limits.

**Never automatically `kill` a PID read from an old lock file to "unlock".** To manage a process, verify ownership via handles/lifecycles owned by the supervisor itself.

## 3. Four Policies When a Lock Is Busy

| Policy | When Lock Is Held | Suitable When |
| --- | --- | --- |
| **Skip / try-lock** | Drop the new run, log busy state. | Polling or refreshing latest snapshot where skipping a trigger is safe. |
| **Wait / serialize** | Wait for ownership, then run. | Every trigger must run and backlog stays bounded. |
| **Queue / coalesce** | Enqueue request or merge identical triggers. | Durability, retries, and load smoothing needed. |
| **Replace** | Request canceling previous run before running new one. | Safe cancellation and rollback exist. |

**A lock is only a mechanism**; business requirements must choose the policy for handling subsequent triggers.

### 3.1. Should Skip Report an Error?

You can define codes:

```text
0   Job completed
75  Busy; deliberately skipped (project-specific)
1   Job failed
```

`75` is an **illustrative convention**, not a universal scheduler standard. If CI treats every nonzero code as failure, configure classification. If monitoring checks only `0`, never return fake success when every trigger is skipped all day long.

### 3.2. Waiting Does Not Suit Every Schedule

A 5-minute job triggered every minute can pile up **dozens of waiting processes**, even though none overlap inside the lock. Enforce wait timeouts, waiter caps, backlog bounds, and dead-letter/retry policies.

### 3.3. Replace Can Corrupt Data

Terminating a prior run mid-write, mid-API-call, or mid-transaction can leave partial state. Require cooperative cancellation, checkpoints, properly scoped ownership, and idempotency; never default to force kills.

## 4. Design Invariants to Write Into the Contract

1. **Exclusivity:** at any valid point, at most one owner enters the critical section per resource key.
2. **Ownership:** only the real owner may renew/release the lock.
3. **Progress:** after crashes, the system has a recovery path so subsequent jobs can proceed.
4. **Scope:** all mutually excluding launchers share **the same key and authority**.
5. **Timeout:** never wait infinitely if the scheduler/CI enforces deadlines.
6. **Crash safety:** never assume `finally` or `trap EXIT` always executes.
7. **No stale effects:** an old owner must not perform side effects after ownership transferred, if the invariant requires it.
8. **Observability:** distinguish started, acquired, busy, waiting, failed, and released.
9. **Idempotency:** retrying after a worker crash does not duplicate forbidden side effects.
10. **Least privilege:** the lock object cannot be altered or hijacked by unauthorized parties.

A single primitive usually solves **only part** of this list; for instance, host-local `flock` does not protect a database shared across three hosts.

## 5. Lock Mechanism Selection Table

| Solution | Typical Scope | Strengths | Limitations |
| --- | --- | --- | --- |
| `flock` file descriptor | Processes sharing a lock object on compatible OS/filesystem. | Kernel manages release; supports try/wait. | Advisory, FD lifetime, pathname/inode, FS backend dependent. |
| Atomic `mkdir` | Processes sharing a path with atomic create. | Minimal, no external lock binary needed. | Stale directory after crash; error classification/recovery harder. |
| Exclusive file creation | Backends supporting atomic create-if-absent. | Creates exclusive marker. | Does not auto-clean on crash; complex owner validation. |
| Windows named mutex | Processes in matching Windows namespace/host per DACL. | Kernel-synchronized, reports abandoned. | Single-host only; thread-owned. |
| Task Scheduler option | Single task managed by the same Windows scheduler. | Blocks parallel instances of that task. | Other launchers can still invoke the script. |
| systemd unit/timer | One unit inside one systemd manager. | Lifecycle/state and cgroup management. | Does not lock shared resources across units/hosts. |
| Kubernetes CronJob policy | Jobs owned by the same CronJob. | Controller-integrated. | Not a global lock across all Pods/CronJobs. |
| DB advisory/row lock | Multiple workers sharing a DB. | Shared coordination and transaction semantics. | Session/connection lifecycle; must guard stale effects. |
| Redis lease `SET NX PX` | Workers sharing a lock service. | Atomic try-acquire + TTL on suitable backend. | Expiry, renewal, partitions, fencing. |
| Durable queue | Tasks needing buffered triggers and backpressure. | Retries, controlled consumer count. | Queues alone do not guarantee exactly-once side effects. |

## 6. Linux `flock`: Locking via Open File Object

Many Linux systems provide util-linux `flock`. Pattern:

```bash
exec 9>>"$lock_file"
flock -n 9
```

- `exec 9>>` opens the file in append mode and attaches its descriptor to FD 9 in the current shell.
- `flock -n 9` attempts a non-blocking **exclusive advisory lock**.
- Cooperating processes must open **the same file object** and follow a compatible protocol.
- Once the final descriptor/duplicate holding the lock closes, the OS releases the lock per its semantics.
- **The `.lock` file normally stays on disk after unlock**; its presence does not mean busy.

Do not confuse this with a marker file created and deleted to represent state.

### 6.1. Advisory Locks Do Not Block Uncooperative Programs

Another process opening the data file without participating in the lock **can still write**, depending on the OS. Locks do not replace ACLs and do not protect `report.csv` if another producer ignores `report.lock`.

### 6.2. Options to Know

For util-linux `flock` on Linux:

| Option | Meaning |
| --- | --- |
| `-n` / `--nonblock` | Do not wait; fail immediately if held. |
| `-w N` / `--timeout N` | Wait up to a defined timeout. |
| `-E CODE` | Custom exit code for lock conflict in non-blocking/timeout mode. |
| `-s` | Shared/read lock; **unsuitable** for exclusive jobs. |
| `-x` | Exclusive lock (typically default). |
| `-c` | Executes command string through shell per tool semantics; avoid interpolating untrusted data. |

Options, implementations, and filesystem support **vary across OSes**. macOS does not guarantee util-linux `flock` or these exact flags.

## 7. Bash Demo: Preventing Two Processes From Running Together

Example for **Bash on Linux with util-linux `flock`**. Creates a demo directory under `$HOME`, locks a stable file, and runs `sleep 2` to simulate a critical section.

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

lock_dir="$HOME/.local/state/automation-lock-demo"
mkdir -p -- "$lock_dir"

# Directory must be owned by this account and not a symlink.
if [[ ! -O "$lock_dir" || -L "$lock_dir" ]]; then
  printf 'Untrusted lock directory\n' >&2
  exit 73
fi

if ! command -v flock >/dev/null 2>&1; then
  printf 'flock is unavailable\n' >&2
  exit 69
fi

lock_file="$lock_dir/report.lock"
exec 9>>"$lock_file"

# -E 75 is a util-linux option distinguishing lock conflict.
if flock -n -E 75 9; then
  printf 'Lock acquired\n'
else
  rc=$?
  if (( rc == 75 )); then
    printf 'Busy; skip this run\n' >&2
    exit 75
  fi
  printf 'Lock acquisition error: %d\n' "$rc" >&2
  exit "$rc"
fi

sleep 2
printf 'Demo completed\n'

# Do not delete report.lock: FD closes when the shell exits.
```

### 7.1. Limitations of the Demo

- `umask 077` restricts permissions on **newly created files**, without fixing ACLs/modes of pre-existing directories.
- Verify parent directories and `lock_dir` mode/ACLs before running privileged jobs.
- If a child process inherits FD 9 and outlives the script, the lock remains held longer than the script.
- Never delete the lock file on unlock.
- Never turn this into an email/payment job without idempotency and recovery.

### 7.2. How to Observe Yourself

Run the same script in two terminals under the same account and filesystem. Run B must contend while Run A sleeps; B will report busy. Once A exits, the next run acquires the lock. No other processes need to be killed to test.

## 8. Why Deleting a Lock File Can Break Mutual Exclusion

Suppose A opened `report.lock` and locked **inode X**. Someone else unlinks the pathname and creates a new file **inode Y**:

```text
A -> FD on inode X, still holding lock X
B -> unlinks report.lock, creates inode Y
C -> opens report.lock, acquires lock Y
```

**A and C simultaneously hold two different locks** despite sharing the same path string. Stable lock files therefore follow strict rules:

- Never `rm`, rotate, rename, or replace the pathname while anyone may use it.
- Use one canonical lock path, never depending on an accidental CWD.
- Never move the lock file path across deployments without coordinated migration.
- Ensure the lock directory is not writable by untrusted users.

An existing `.lock` file left from yesterday **is not a stale lock** under `flock` if no descriptor currently holds it.

## 9. FD Inheritance, Child Jobs, and Lock Lifetime

A Bash script might do:

```text
acquire lock -> spawn background worker -> exit
```

Two failure modes:

1. If the background worker **does not inherit** the lock FD, the shell exiting releases the lock **before the real work finishes**.
2. If the worker **does inherit** the FD, the lock persists past the shell's lifetime, making the scheduler think the shell job is still active after the shell died.

Right choice: identify the **owner responsible for the entire job**, manage descendant lifecycles, and release the lock only once all protected side effects finish. Flags like `flock --close` or `--no-fork` have specific semantics; never enable them blindly.

### 9.1. Command Mode Does Not Replace Proper Quoting

Example illustrating trusted files/commands only:

```bash
# flock -n -E 75 /trusted/locks/report.lock /trusted/bin/report --input "a b.csv"
```

Direct command mode passes executable and arguments; switching to `-c '...'` and splicing user-provided filenames creates a **shell parsing boundary** and injection risk. Having a lock does not make a command safe.

## 10. Python `fcntl.flock`: Locking Inside a Program

On POSIX with the `fcntl` module, a Python program can hold a lock across a code block. This example expects `DEMO_LOCK_FILE` from the environment pointing to a stable path **inside a private, trusted directory**.

```python
import errno
import fcntl
import os
import sys

lock_path = os.environ["DEMO_LOCK_FILE"]

with open(lock_path, "a+b") as stream:
    try:
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        if exc.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
            print("Job already running", file=sys.stderr)
            raise SystemExit(75)
        raise

    try:
        print("Lock acquired")
        # Protected side effects would go here.
        print("Demo completed")
    finally:
        fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
```

### 10.1. Prerequisites

- Independent Python processes must open **the exact same file object**.
- All writers must cooperate per protocol.
- Directory and file permissions must allow opening; never trust paths from unprivileged users.
- `finally` runs only on normal/handled exception paths; SIGKILL skips Python cleanup.
- The OS normally releases kernel locks when the process/FD terminates; **this `fcntl` API does not apply on Windows**.

### 10.2. How Do `threading.Lock` and `multiprocessing.Lock` Differ?

- `threading.Lock` synchronizes threads within **one Python process**.
- `multiprocessing.Lock` synchronizes processes explicitly designed to share **the same lock object**.
- Two independent Python scripts invoked by cron **will not automatically share** a `multiprocessing.Lock`.

To lock across independent Unix processes by name, use file locks, supervisors, or an appropriate locking service.

## 11. Atomic `mkdir`: Atomic Name Creation Instead of Check-First

On filesystems with atomic directory creation semantics, two processes calling:

```bash
mkdir -- "$lock_dir"
```

on the same pathname allow only one process to **create the new directory** successfully. This differs from running `test -d` before `mkdir`.

Bash example for a test directory under `$HOME`:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

base="$HOME/.local/state/automation-demo"
mkdir -p -- "$base"

# Require base owned by this user, with modes/ACLs barring untrusted writes.
lock_dir="$base/job.lockdir"

if mkdir -- "$lock_dir" 2>/dev/null; then
  printf 'Lock directory created\n'
else
  printf 'Exists OR another mkdir failure\n' >&2
  exit 75
fi

cleanup() {
  # Only rmdir an EMPTY directory created by this example.
  rmdir -- "$lock_dir" 2>/dev/null || :
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

sleep 2
printf 'Demo completed\n'
```

### 11.1. Strengths and Weaknesses

- `mkdir` is atomic on compatible local filesystems.
- Needs no external `flock` binary beyond core shell tools.
- **After SIGKILL/power loss**, `trap` does not run: the lock directory remains.
- `rmdir` is safer than `rm -rf` because it removes only empty directories, yet you must still ensure the pathname wasn't swapped by an attacker.
- The simple snippet collapses all `mkdir` failures into one message; production code must separate `EEXIST` from permissions, read-only, disk full, and I/O errors.

### 11.2. Never Delete a "Stale" Lock Just Because "It's Over 5 Minutes Old"

A valid job may run for 20 minutes. If another script deletes `job.lockdir` after 5 minutes and recreates it, two owners run concurrently.

If choosing atomic directory/file markers, design verifiable **ownership and recovery** rather than blindly deleting another process's directory. On a single host, kernel file locks reduce stale-marker headaches.

### 11.3. Network Filesystems

NFS/SMB and client caching alter atomicity/visibility/lock assumptions compared to local filesystems. Never claim "`mkdir` is a distributed lock" without verifying the backend and testing real network failures.

## 12. Exclusive File Creation and PID Markers

Some APIs support atomic **create-if-absent**:

- POSIX `O_CREAT | O_EXCL` on supporting OSes/filesystems.
- Python `open(path, "x")`.
- Windows `CREATE_NEW` or matching APIs.

Atomic creation improves on `if not exists: create`, yet remains a **marker**: it can be left behind after crashes, have its pathname swapped, or require a safe release protocol.

### 12.1. PID Files Are Metadata, Not Authority

A file containing:

```text
pid=12345
started_at=...
host=...
```

aids operations, yet does not prove the owner is still alive. PID reuse, reparented processes, namespaces, signal permission boundaries, and owner crashes make "PID checking" unreliable as a lock primitive.

Never kill a PID read from a marker to steal a lock. To manage processes, hold handles from spawn time or use supervisors/Job Objects/cgroups.

## 13. Stale Locks and Crash Recovery

| Mechanism | What Happens on Owner Crash? | Warning |
| --- | --- | --- |
| Kernel `flock` | Lock typically auto-releases once no FD remains. | Descendant FDs may remain open; leaving pathname on disk is normal. |
| Windows named mutex | Owner thread may leave mutex abandoned. | Protected data may be half-written, even though waiter gets ownership. |
| Atomic directory/file marker | Path remains on disk. | Needs recovery protocol; avoid deleting live owners. |
| DB session lock | Normally releases when connection/session closes per DB. | Failovers/partitions and connection pooling affect timing. |
| DB transaction lock | Releases when transaction ends. | Transaction may be shorter than job or held too long. |
| TTL lease | Expires when unrenewed per backend. | Old owner may still be writing data. |

### 13.1. Questions Before Allowing a Retry

1. Is the previous owner still executing side effects?
2. Has it lost lock ownership without being stopped or fenced?
3. Are output files half-written?
4. Did the job already send an email/API request before crashing?
5. Could retrying create duplicate billing/notifications?
6. If two operators perform recovery concurrently, what ensures only one wins?

If safety cannot be verified, report a state requiring investigation rather than running a **force unlock**.

## 14. Windows Named Mutex: Cross-Process Locking Where Appropriate

Windows provides kernel-managed **named mutexes**. Processes using the same name within matching namespaces/sessions and permissions can contend for ownership.

Mutexes have **thread ownership**: the acquiring thread must release per API rules.

### 14.1. PowerShell/.NET Example on Windows

Runs on Windows PowerShell 5.1 or PowerShell 7 on Windows; holds the lock for ~2 seconds:

```powershell
$name = 'Local\AutomationDemo_OneInstance'
$mutex = [System.Threading.Mutex]::new($false, $name)
$owns = $false

try {
    try {
        $owns = $mutex.WaitOne(0)
    }
    catch [System.Threading.AbandonedMutexException] {
        # This thread may have been granted ownership.
        $owns = $true
        Write-Warning 'Abandoned mutex: verify protected state'
        return
    }

    if (-not $owns) {
        Write-Output 'Busy: skipping this run'
        return
    }

    Write-Output 'Mutex acquired'
    Start-Sleep -Seconds 2
    Write-Output 'Demo completed'
}
finally {
    if ($owns) {
        $mutex.ReleaseMutex()
    }
    $mutex.Dispose()
}
```

### 14.2. `createdNew` Differs From `acquired`

Some constructors report whether a named mutex **was newly created or already existed**; that does not mean the current thread **owns the mutex**. `WaitOne(0)` is the actual acquisition check here.

### 14.3. Abandoned Mutexes Can Imply Inconsistent Data

When an owning thread dies without releasing, a waiter can receive `AbandonedMutexException` **while also receiving ownership**. That does not prove the previous owner's protected transaction/file completed.

This example chooses **not to run the job** and requests state inspection. Production needs a recovery protocol and policy-driven failure reporting rather than swallowing the exception and proceeding.

### 14.4. `Local\` vs. `Global\`

- `Local\` is normally a namespace scoped to a user session.
- `Global\` can span broader sessions on the same host, subject to Windows object namespaces and security descriptors.
- Windows Services, Scheduled Tasks, and desktop users may reside in different sessions.
- Names and DACLs must be controlled to prevent collisions or hijacking by untrusted users.

A named mutex **is not a distributed lock**: two Windows servers have two distinct kernel namespaces.

## 15. Windows Task Scheduler: Anti-Parallel Instance Settings

Task Scheduler provides options when an instance is already running and a new trigger fires, commonly:

- Do not start a new instance.
- Run a new instance in parallel.
- Queue a new instance.
- Stop the existing instance.

Exact labels and UI vary by Windows version.

### 15.1. Applies Only Within That Task

The "Do not start a new instance" setting helps when **one single task** triggers the script. It does not prevent:

- An operator running the script manually.
- Another task invoking the script.
- A service or API running the same executable.
- Another machine running its own schedule.

When sharing a common resource, every launcher must coordinate through the same lock/DB invariant.

### 15.2. Queue or Skip?

If business logic needs only the latest snapshot, skipping/coalescing triggers beats queuing 200 identical runs. If no task may be dropped, use a durable queue and retry logic rather than merely "waiting on a lock inside each process".

## 16. CMD and Batch: Do Not Cobble `if exist` Into a Lock

CMD has no built-in POSIX `flock` across Windows installs. This pattern is **unsafe**:

```bat
rem DO NOT RUN as a locking mechanism
rem if not exist "C:\Locks\job.lock" (
rem     echo running > "C:\Locks\job.lock"
rem     call "C:\Trusted\job.cmd"
rem )
```

Those are two non-atomic steps. On local NTFS you could build atomic directory creation, yet stale markers, ACLs, parser quirks, and cleanup still remain.

For scheduled `.cmd` files, prefer Task Scheduler settings; if multiple launchers exist, use a **named mutex** helper or a trustworthy coordinator. Never automatically `taskkill` a PID recorded in an old marker.

## 17. Cron: Schedules Do Not Prevent Overlap Automatically

Cron can spawn new processes on schedule while an earlier process is still running, depending on implementation and config. Five-minute schedule example:

```cron
*/5 * * * * /trusted/bin/report
```

You can combine util-linux `flock` on hosts where available:

```cron
*/5 * * * * /usr/bin/flock -n -E 75 /trusted/locks/report.lock /trusted/bin/report
```

**This is an illustrative configuration**, not asserting those paths exist. The lock directory must be provisioned with proper permissions, absolute paths, and policy-driven exit-code handling.

### 17.1. Cron Environment Differs From Terminal

- `PATH` is usually different.
- `HOME`, `SHELL`, `TZ`, locale, and working directory may differ.
- The cron user may lack permissions on files/directories.
- stdout/stderr may go to mail/logs per config.
- `%` in the cron command field has special meaning in several implementations.

Do not assume `flock` is broken just because cron reports `command not found`: check the executable path and actual running account.

### 17.2. Busy States Must Be Observable

If 20 consecutive triggers skip because an owner hung, a scheduler logging only "triggered" hides the outage. Record **busy-skipped**, lock hold duration, and alert when consecutive skips exceed a threshold.

## 18. systemd: Unit Lifecycle Is Not a System-Wide Lock

On Linux using systemd, a timer activates a service unit. Within **the same unit**, the manager tracks active/lifecycle state so triggers while the unit is active do not behave like cron spawning independent processes each time.

Overlap can still occur if:

- Two distinct units invoke the same script.
- Template instances `job@a` and `job@b` touch the same data.
- Someone runs the script manually outside systemd.
- Two hosts run units with the same name.
- The job spawns background processes outside the expected managed lifecycle.

**A systemd service unit does not create a distributed lock for a multi-host database.** When data is shared, locks/transactions must live at the right authority.

## 19. Kubernetes CronJob and `concurrencyPolicy`

Kubernetes CronJobs enforce a policy over Jobs created by **that specific CronJob**:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: demo-report
spec:
  schedule: "*/5 * * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: worker
              image: example.invalid/report:placeholder
```

The image is a placeholder, **not a deployable manifest**.

Options:

- **Allow:** permits scheduled runs to overlap.
- **Forbid:** skips new scheduled runs while an earlier Job of the same CronJob remains active per controller policy.
- **Replace:** replaces the old Job with a new Job per system rules; consider side effects carefully.

### 19.1. Not a Lock Across All Pods

`Forbid` does not stop a **different** CronJob, a manually launched Pod, or another service from mutating the same database. Controllers also involve missed-schedule rules, retries/delays, and edge states. Jobs still require business-layer idempotency.

### 19.2. `/tmp/job.lock` Across Two Pods

Two Pods normally have separate filesystems even when both see `/tmp/job.lock`. Use file locks only when both truly mount **a backend supporting proper locking semantics**, never based on matching path strings.

## 20. Distributed Leases: Tokens, TTLs, and Renewals

Across multiple workers on multiple machines, a lock service can issue a **lease**:

```text
key        = report:daily:2026-12-04
owner      = random-run-token
expires_at = backend-defined expiry
```

Typical flow:

1. Worker A attempts atomic acquire.
2. Authority returns acquired or busy.
3. A works while authorized and renews before deadline per protocol.
4. A releases **only if the stored token still equals A's token**.
5. If A loses ownership, A stops executing exclusivity-dependent side effects.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lock service
    participant B as Worker B
    A->>L: acquire job:key token A + TTL
    L-->>A: acquired
    B->>L: acquire job:key
    L-->>B: busy
    A->>L: renew if owner == A
    L-->>A: renewed
    A->>L: release if owner == A
    L-->>A: released
    B->>L: acquire token B
    L-->>B: acquired
```

### 20.1. Why Release Conditionally by Token?

A acquires a lease with token A, then stalls. Lease A expires, and B acquires a new lease with token B. If A wakes up and runs an unconditional `DEL key`, A **deletes B's valid lock**.

You must use **atomic compare-and-delete**. Separate `GET` then `DEL` calls still leave a race between check and delete.

### 20.2. TTL Does Not Stop a Live Old Owner

A can pause for 60 seconds while the lease TTL is 30 seconds. B acquires the lease at second 31. When A resumes at second 60, **both processes are still executing application code**.

A lease tells you who **the authority recognizes as owner**, without instantly freezing the old owner's CPU or blocking its outgoing network requests.

## 21. Redis `SET NX PX`: An Example, Not an Absolute Guarantee

On an eligible Redis authority, a common expression is:

```text
SET report:daily random-owner-token NX PX 30000
```

- `NX`: set only if key does not exist.
- `PX`: TTL in milliseconds.
- Token must uniquely identify each lock attempt.
- Not acquired → follow busy policy.

This is a conceptual example—do not target a real backend. Semantics in Redis deployments with failover/replication, partitions, and edge cases **do not universally guarantee exactly-once or strong distributed mutual exclusion for all topologies**.

### 21.1. Lua Compare-and-Delete

```lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Logic executes server-side to check the token and delete **in one atomic operation**. Renewing TTL must also compare the token atomically.

### 21.2. Retrying After Network Errors

If an acquire request succeeded yet the response dropped, the client cannot simply send another request assuming the prior one failed. Use owner tokens, recovery queries, and clear semantics.

Never let workers fire thousands of synchronized retries; enforce rate limits, backoff with jitter, and deadlines.

## 22. Fencing Tokens: Blocking Writes From Expired Owners

A **fencing token** is a **monotonically increasing** value issued by a trusted coordinator upon each new ownership grant. Example:

```text
A: fence = 101
B: fence = 102
```

Downstream storage sees token 102 first, and rejects any subsequent side effect carrying token 101.

```mermaid
sequenceDiagram
    participant A as Worker A fence 101
    participant B as Worker B fence 102
    participant DB as Storage
    B->>DB: write with fence 102
    DB-->>B: accepted
    A->>DB: write with fence 101
    DB-->>A: rejected: stale owner
```

### 22.1. Owner Tokens and Fencing Tokens Differ

- **Random owner token**: proves who may renew/release the current lease.
- **Monotonic fencing token**: enables downstream resources to identify stale owners and reject late writes.

A random UUID has no ordering and therefore **cannot serve as a fencing token**.

### 22.2. The Target Resource Must Actually Enforce It

A worker checking `GET lock` and writing to a DB one second later still has a race: the lease can expire right after `GET`. Fencing checks must live inside **the atomic write operation itself** or downstream transaction/CAS.

An email or payment API may not support fencing. In those cases, add **idempotency keys and reconciliation** per the API contract rather than merely bumping TTL.

## 23. Database Advisory Locks: Sessions, Transactions, and Pools

PostgreSQL is one example of a database offering advisory locks. Syntax is illustrative only; **never test on production databases**:

```sql
SELECT pg_try_advisory_lock(123456);
```

**Session-level** locks bind to the DB session/connection; hold that session throughout the protected section. Release only if actually acquired and on the exact same session:

```sql
SELECT pg_advisory_unlock(123456);
```

### 23.1. Connection Pools Can Break Ownership Lifecycles

If A acquires an advisory lock on connection 1, returns connection 1 to a pool, and continues working, another request can borrow connection 1. The lock stays tied to the old session; app logic loses track of ownership or leaks locks.

**Never assume independent SQL queries keep the same session** behind a connection pool.

### 23.2. Transaction-Level Differs From Session-Level

```sql
SELECT pg_try_advisory_xact_lock(123456);
```

This lock binds to the **transaction**, auto-releasing when the transaction ends. If the transaction commits after 100 ms while the job runs 10 minutes, the lock stops protecting the remaining work.

Conversely, holding a transaction open for 10 minutes causes operational problems with locks, snapshots, contention, and bloat. Choose scope to match the contract.

### 23.3. Row Locks, Unique Constraints, and Transactions

When the source of truth lives in a database, a **unique constraint** or **conditional update** often enforces invariants better than a job-wide lock.

For example, transitioning an order `pending -> processed` once inside a DB transaction. Still, a DB constraint does not stop **two external HTTP calls fired before the transaction**. Place side effects and idempotency carefully.

## 24. Idempotency: Preventing Duplicate Effects Even Without Overlap

Suppose A holds a lock, sends an email successfully, and crashes before recording completion. An hour later B acquires a fresh lock and sends the email again. **There was no overlap**, yet a duplicate email went out.

Locks solve *concurrency*; idempotency solves *repetition*.

### 24.1. Business Identifiers

Example key:

```text
report-mail:<customer-id>:<report-date>
```

When retrying the same action, reuse **the exact same idempotency key** instead of generating a fresh random key. Distinguish "retrying the same action" from "a user intentionally requesting a resend".

### 24.2. Complementary Tools

- Unique constraints / conditional updates.
- Transactional outbox for safely retryable side effects.
- Key-based message deduplication.
- Provider API idempotency keys where supported.
- Post-crash state reconciliation.
- Fencing tokens if downstream supports them.

Never call a script using `flock` "exactly-once processing" if business logic performs side effects outside the lock's control.

## 25. Granularity and Canonical Lock Naming

Two tasks targeting the same resource must compute **the exact same key**. Variants:

```text
report:2026-12-04
REPORT:2026-12-04
report:2026/12/04
```

are three distinct strings in many backends, even if authors think they mean one report.

Specify explicitly:

- `tenant_id`, resource ID, date/timezone.
- Case folding/Unicode normalization where needed.
- Test/prod environments and namespaces.
- If the key becomes a file path, forbid raw user input with `..`, slashes, or metacharacters.
- Keep sensitive data out of key names logged to metrics/logs.
- Share one common library or contract so all workers compute identical keys.

### 25.1. Overly Broad Locks

`sync-all` blocks every customer, letting one slow tenant stall the entire system. When data is independent, key per tenant and coordinate shared resources separately.

### 25.2. Overly Narrow Locks

Two jobs lock `sync:customer-A` and `sync:customer-B`, yet both append to a shared `global.csv`. Because they don't contend on the same key, they still overwrite each other. Key locks by **the actual resource requiring exclusion**.

## 26. Deadlocks, Starvation, and Lock Ordering

Two workers needing two locks X and Y:

```mermaid
flowchart LR
    A["Worker A: holds X, waits for Y"] --> B["Worker B: holds Y, waits for X"]
    B --> A
```

Neither can progress without timeouts, rollbacks, or cycle-breaking protocols.

### 26.1. Preventing Deadlocks

- Enforce a **global lock ordering**: e.g., sort keys by canonical ID.
- Keep critical sections as small as possible while covering side effects.
- Use timeouts instead of waiting forever.
- If acquiring the second lock fails, release the first and retry cleanly.
- Never acquire a mutex and call a routine that tries to acquire **the same non-reentrant mutex**.

### 26.2. Starvation and Fairness

Not all mutexes/file locks guarantee FIFO fairness. One waiter can starve indefinitely while other processes keep grabbing the lock.

For workloads requiring strict ordering, a durable queue suits better than "each trigger spawns a process contending on a lock".

### 26.3. Backoff With Jitter

If 50 workers retry every exact 1 second, they slam the lock in lockstep. Backoff with jitter plus retry/deadline limits reduces load. When only the latest snapshot matters, **skip/coalesce** beats retrying.

## 27. Lock Lifetime and the Process Tree

A job can spawn children:

```text
parent script (holds lock)
  ├─ converter
  └─ uploader (background)
```

If the parent releases the lock before `uploader` finishes, the next run can collide on files/uploads. If a child inherits the lock descriptor and hangs, the lock lingers unexpectedly.

Decide explicitly:

1. Who holds ownership for the **entire job**?
2. Must the parent wait for direct children and grandchildren?
3. On cancel, does graceful shutdown reach the entire process group/Job Object/cgroup?
4. When is the artifact considered committed?
5. At release time, can any process still emit side effects?

**`wait` on direct children does not automatically wait for the whole process tree.** Multi-process jobs need proper supervisors/protocols.

## 28. Time: TTLs, Heartbeats, and Clocks

Distinct timestamps/durations:

- `acquire_time`: when ownership started.
- `wait_duration`: time spent contending.
- `hold_duration`: acquire to release.
- `job_duration`: total run including unlocked phases.
- `lease_ttl`: backend-managed lease duration.
- `heartbeat_period`: renewal/liveness interval.
- `request_deadline`: when the caller stops waiting.

### 28.1. Never Use Arbitrary Wall Clocks to Expire Locks

Wall clocks jump due to NTP, timezones, DST, or admin edits. Measure in-process durations with monotonic clocks where supported; distributed leases must rely on backend authority and protocols rather than comparing worker A's clock against worker B's clock.

### 28.2. Too-Short and Too-Long TTLs Both Hurt

TTL too short: a paused worker loses ownership while still writing.

TTL too long: a crashed owner blocks the next job excessively long.

There is no universal "30-second standard" TTL across systems. Measure runtime distributions, GC pauses, network jitter, recovery objectives, and fencing/idempotency guarantees.

## 29. Securing Lock Paths and Authorities

A lock key can also be an attack vector:

- **Symlink/hardlink attacks:** a privileged script opens a lock file inside a world-writable directory.
- **Path traversal:** user input spliced straight into pathnames.
- **Denial of service:** an untrusted user holds a lock forever or creates markers forcing jobs to skip.
- **Untrusted Redis key access:** arbitrary clients permitted to delete another job's keys.
- **Namespace collisions:** two different apps pick the same lock name.
- **Information disclosure:** lock keys/logs expose emails, sensitive IDs, or internal paths.

### 29.1. Least-Privilege Rules

1. Lock directories must be managed by the service account/admin with verified parent permissions.
2. Never use `chmod 777` to fix lock-open errors.
3. Never unlock by deleting a live pathname.
4. Never use client-supplied names/PIDs to terminate lock-holding processes.
5. Token renewals/releases must authenticate against the active owner.
6. Avoid logging secrets or raw environments.
7. Audit manual overrides and recovery actions.
8. For privileged operations, prefer safe file-open APIs (`dirfd`, `O_NOFOLLOW`, permission checks) over shell strings manipulating `/tmp`.

## 30. Exit Codes and Contention Observability

Locks must not mask other failures:

| State | Meaning | Handling |
| --- | --- | --- |
| `acquired` | Obtained exclusive right | Proceed into critical section. |
| `busy_skipped` | Held by another owner | Log skip per policy; do not mark completed. |
| `wait_timeout` | Could not acquire before deadline | Retry/queue/escalate per business rules. |
| `lock_io_error` | FS/DB/service/permission failure | Report infra failure; **never run unlocked**. |
| `job_failed` | Acquired lock, business logic failed | Mark failed, cleanup/rollback. |
| `lease_lost` | No longer recognized as owner by authority | Halt side effects and recover. |
| `abandoned` | Prior owner terminated abnormally | Inspect data state before re-running. |

### 30.1. Illustrative Log

```json
{
  "job": "daily-report",
  "run_id": "run-a6c3",
  "lock_key": "daily-report:2026-12-04",
  "decision": "busy_skipped",
  "wait_ms": 0,
  "exit_code": 75
}
```

Never log ownership tokens/credentials or customer data unnecessarily.

### 30.2. Useful Metrics

- Acquire success/failed/busy counts.
- Wait time and hold duration.
- Consecutive skip count.
- Owner and overdue job metadata (redacted).
- Renewal failures/expired leases.
- Abandoned mutexes/stale markers.
- Queue depth, retry count, dead-letter count.
- Duplicate side effects, fencing rejections, partial writes.

If every run skips because an owner hung, the system stops updating while still "triggering on schedule". Alert on **age of last successful result** and **busy ratio**, not merely cron trigger count.

## 31. Testing at the Exact Target Scope

### 31.1. Two Processes on One Host

1. A acquires the demo lock and holds it for ~2 seconds.
2. B tries to acquire while A still holds it.
3. B must skip or wait per policy; **never enter the protected section**.
4. Once A releases, C acquires cleanly.
5. Repeat multiple times to expose races.

### 31.2. Mandatory Failure Scenarios

| Case | What to Verify |
| --- | --- |
| Two workers contend | Only one enters the exclusive region. |
| Worker A exits normally | Lock releases properly per lifecycle. |
| Worker A crashes | File lock/mutex recovers; markers follow recovery protocol. |
| Busy vs. permission error | Never conflate the two states. |
| Lock pathname replaced | Detect split-lock; never delete blindly. |
| Descendant holds FD | Does not release too early or hold past job end. |
| Lease TTL expires while A pauses | Fencing/idempotency blocks stale effects. |
| Flaky network | Renew/release/tokens and failure policy hold. |
| Scheduler/container restart | Resumes/recovers without duplicate side effects. |
| Two keys requested in opposite order | No infinite deadlock. |

**Never simulate crashes by killing real system PIDs.** Use short-lived test processes owned strictly by the test harness.

### 31.3. Multi-Host Tests Must Use the Real Backend

Two processes on local ext4 prove nothing about `flock` on NFS or distributed lock services. If production uses Kubernetes, NFS, Redis, or database clusters, integration tests must cover that exact topology and permitted failover/partition scenarios.

## 32. Case Study: Lock File Remains After Restart

An operator spots `job.lock` on disk and wants to delete it.

- If the protocol uses **`flock`**, a remaining file is **completely normal**. The kernel already released the lock if no FD holds it.
- If the protocol uses **`mkdir`**, a remaining directory might be stale **or an active owner might still be running**.
- If the protocol uses **exclusive-create markers**, the file needs a recovery protocol.
- If the protocol uses **Windows named mutexes**, a same-named file on disk is not the mutex.

**Know the primitive and authority before acting.** Under `flock`, deleting a file in use lets two job runs lock two different inodes concurrently.

## 33. Case Study: Cron Uses `flock` Yet Still Overlaps

Investigate in order:

1. Are there multiple lock paths due to `HOME`, `cwd`, chroot, symlinks, or env variables?
2. Is another launcher **bypassing** the lock protocol?
3. Was the lock file deleted/recreated/rotated?
4. Are processes running on **different hosts or mounts**?
5. Does the filesystem support the expected lock semantics?
6. Did the script release the lock before background work finished?
7. Did a descendant inherit the FD and hold it unexpectedly?
8. Did the script ignore a `flock` failure and continue anyway?
9. Did someone use a shared lock instead of an exclusive lock?
10. Is the lock key narrower than the real shared resource?

Never patch with `sleep`, `rm job.lock`, or `chmod -R 777`. First prove whether two workers contend on **the exact same object/authority**.

## 34. Case Study: Lease Expires and Two Workers Write Together

Example:

```text
T0  A acquires lease, fence 101
T10 A sends request to external API
T15 A pauses
T30 lease expires
T31 B acquires new lease, fence 102
T35 B writes database
T60 A wakes up and completes request
```

At T60, the lock service stayed consistent regarding **current ownership**, yet A still caused a stale side effect. Fixes require more than increasing TTL:

- Downstream enforces fencing tokens inside write operations.
- Idempotency keys on external APIs where supported.
- Workers check/cancel on lease loss and fail closed when uncertain.
- Reconcile uncertain results before retrying.
- Monitor owner transitions and stale-write rejections.

## 35. Implementation Checklist

- [ ] Distinguished real overlap from legitimate parallelism.
- [ ] Scoped locks by exact resource/business key.
- [ ] All launchers share the same key and authority?
- [ ] Chose try-lock, wait, queue, coalesce, or replace?
- [ ] Busy state has its own status/exit code?
- [ ] Avoided `if not exists` then `touch`?
- [ ] Avoided treating PID files as locks?
- [ ] Lock path/name stable without inode replacement?
- [ ] Lock directory properly owned, unwritable by untrusted users?
- [ ] Avoided deleting `flock` lock files on release?
- [ ] FD/handle lifetime spans all side effects?
- [ ] Background children properly managed?
- [ ] Enforced timeouts, backlog limits, and retry policies?
- [ ] Built crash/restart/stale recovery?
- [ ] Distinguished infrastructure errors from lock busy?
- [ ] Multi-host backend matches real topology and semantics?
- [ ] Distributed owner tokens and atomic compare-release?
- [ ] Fencing or idempotency in place for lease expiry?
- [ ] DB invariants protected by transactions/unique constraints?
- [ ] Consistent key namespaces and timezones?
- [ ] Global lock ordering when multiple locks are needed?
- [ ] Least-privilege and security audit performed?
- [ ] Metrics/alerts for contention and overdue jobs?
- [ ] Regression tests for concurrency, crashes, partitions, and retries?
- [ ] Rollback/recovery for half-finished side effects?

## 36. Practice Exercises

### Exercise A — Scheduled Overlap

A job runs every five minutes and occasionally takes eight minutes. Draw a timeline for A/B/C. Under **skip**, which runs are skipped? Under **wait**, how should backlog be bounded?

### Exercise B — Choosing a Resource Key

A system syncs 100 independent tenants, yet all write into one shared summary report. Should you lock per tenant, per report, or two-tiered? Explain.

### Exercise C — Analyzing TOCTOU

Two processes run `if [ ! -e lock ]; then touch lock; fi`. Write an interleaving where both believe they hold the lock. Why doesn't sleeping and re-checking fix it?

### Exercise D — Lock File Persists

Why does `report.lock` stay on disk after Bash `flock` finishes even though the lock is released? Why does deleting it while A still holds the lock risk a split-lock?

### Exercise E — Bash `flock` and Code 75

Explain `exec 9>>`, `flock -n -E 75 9`, and why the FD must stay open until job completion. Why must not all `flock` errors be treated as busy?

### Exercise F — FD Held by Child

A parent holds `flock`, spawns a background process, and exits. Compare cases where the child inherits vs. does not inherit the FD. When does the job truly finish?

### Exercise G — Python `fcntl`

In POSIX Python, why use `LOCK_EX | LOCK_NB` and `try/finally`? Do `threading.Lock` and `multiprocessing.Lock` synchronize two independent cron jobs?

### Exercise H — Atomic `mkdir`

Two processes attempt to create the same lock directory pathname. Why does only one succeed on a compliant local filesystem? If the owner receives SIGKILL, why is `trap` insufficient and why shouldn't you run `rm -rf` immediately?

### Exercise I — Classifying Directory-Creation Failures

`mkdir` fails once because it already exists, and another time because the filesystem is read-only. Do both share the same business meaning? Design distinct log messages and exit codes.

### Exercise J — PID Reuse

A lock file records PID 12345, which has since been reassigned to another process. Why doesn't `kill -0 12345` confirm the old owner is alive? May you kill that PID to break the lock?

### Exercise K — Windows Mutex

Distinguish `createdNew` from `WaitOne(0)`. Why does `ReleaseMutex()` bind to the owning thread? What does `AbandonedMutexException` tell you about the protected data?

### Exercise L — `Local` and `Global`

A service in session 0 and a user desktop in another session both use `Local\Demo`. Will they definitely contend on the same mutex? If switching to `Global`, what security descriptors and collisions must you evaluate?

### Exercise M — Task Scheduler

Choose among Do not start new, Queue, Run parallel, and Stop existing for a job needing only the latest snapshot vs. a job processing every order. Why doesn't changing task settings block manual runs?

### Exercise N — Cron and PATH

A cron entry uses `flock` and gets command not found. Which variables/identity/paths should you check? If every trigger skips due to busy while the scheduler keeps firing, which metrics reveal the stuck job?

### Exercise O — systemd Units

Two differently named template units both write `daily.csv`. Why doesn't each unit's active state protect the shared file? Propose an appropriate resource lock.

### Exercise P — Kubernetes CronJob

CronJob A sets `concurrencyPolicy: Forbid`; CronJob B and a manual Pod still write to the same database. Is overlap prevented? Why are DB invariants or distributed coordination still needed?

### Exercise Q — Container Filesystems

Two Pods both open `/tmp/job.lock`. When is this the same lock, and when is it two distinct objects? If using shared NFS, what must be verified?

### Exercise R — Database Advisory Locks

Compare PostgreSQL session-level `pg_try_advisory_lock` and transaction-level `pg_try_advisory_xact_lock`. How can connection pooling and early commits break the protected region?

### Exercise S — Redis Compare-Release

A holds token A; lease expires; B acquires token B. Why is `DEL key` from A wrong? Why does separate `GET` then `DEL` still have a race?

### Exercise T — Fencing

A received fence 101, B received 102. Storage accepted a write from B. If A sends a late write, what must storage check to reject A? Why can't a UUID owner token replace a fencing token?

### Exercise U — TTL and Pauses

A worker pauses 45 seconds while its lease TTL is 30 seconds. Upon resuming, may the worker keep writing merely because the process is alive? What should it do if unable to renew due to network loss?

### Exercise V — Idempotency

A worker sends an email successfully then crashes before recording status. Next run gets a fresh lock yet could send the email twice. Design an idempotency key/reconciliation flow for this case.

### Exercise W — Deadlocks

A holds X waiting for Y; B holds Y waiting for X. Draw the wait-for graph and propose lock ordering, timeouts, and rollback. Why doesn't a fair mutex automatically cure this deadlock?

### Exercise X — Monitoring

A job has been skipping consecutively for 24 hours. Design metrics, logs, and alerts covering lock duration, busy count, last successful run, owner heartbeat, and business outcomes.

### Exercise Y — Cross-Platform Design

A system has Linux cron, Windows Task Scheduler, and multiple Pods all accessing a shared database. Design:

1. Shared resource key scope.
2. Host-local locking where useful.
3. DB invariants or distributed authority for shared side effects.
4. Skip/wait/queue policy.
5. Ownership tokens, renewal, release, fencing/idempotency.
6. Crash, network-partition, and stale-marker recovery.
7. ACL, secret, log, and alert checks.
8. Concurrency testing and rollback.

Explain why the three host-local mechanisms alone **cannot guarantee cluster-wide mutual exclusion**.

**Target outcomes:** learners can distinguish **real locks, lock files, PID files, and markers**; understand differences among kernel `flock`, atomic `mkdir`, Windows named mutexes, and scheduler/database coordination; grasp scope, ownership, crashes/lease expiry, tokens/fencing, and idempotency; and use Bash, Python, PowerShell/CMD, and cron/systemd/Kubernetes cleanly to span all side effects, report accurate errors, and prevent overlap without over-privileging or blindly deleting data.