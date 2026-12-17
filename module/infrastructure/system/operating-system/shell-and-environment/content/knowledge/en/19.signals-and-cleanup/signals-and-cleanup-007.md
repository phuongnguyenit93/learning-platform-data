# Cancelling an Entire Job Group Instead of Just One Process

A Bash script runs a `build` program, and `build` in turn starts a compiler, a test runner, a logger, or other child processes. When you want to cancel the job, you send `SIGTERM` to `build`'s PID. The `build` process may exit, yet the other processes keep running, writing files, holding pipes open, or consuming CPU. Conversely, if you send a signal to **an unverified process group**, you may accidentally terminate the controlling shell or unrelated jobs.

This lesson belongs to the **Signals and Cleanup** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. We will distinguish **PID, process tree, process group (PGID), and session (SID)**, understand how Bash/Unix sends signals to **an entire group** rather than just **a single PID**, design cleanup with explicit ownership and timeouts, collect exit codes with `wait`, and compare with PowerShell, Windows CMD, and CI/container job management. The goal is safe, testable automation, not turning job cancellation into an uncontrolled `kill` command.

> **First safety rule:** never send signals to an arbitrary PGID, the current shell's PGID, or a PID/PGID taken from an unverified stale file. Examples below that send signals to a **group** are conditional syntax, **not commands to copy and run directly on a system with important active tasks**.

## 1. Why Does `kill PID` Sometimes Fail to Cancel an Entire Job?

One "logical" task can be carried out by **multiple processes**:

```mermaid
flowchart TD
    S["Orchestrator Bash"] --> B["build.sh (PID A)"]
    B --> C["compiler (PID B)"]
    B --> T["test runner (PID C)"]
    T --> W["worker (PID D)"]
    B --> L["logger (PID E)"]
```

If you only send a signal to `PID A`, what happens to `B`, `C`, `D`, and `E`?

- Some programs **actively forward signals** and wait for their children to finish.
- Some programs do not forward signals; children can **keep running** after the parent dies.
- Some children install their own handlers, ignore `SIGTERM`, or moved to a different session/process group.
- A pipeline can have **multiple peer processes** created by the shell; killing one component does not mean killing the whole pipeline.
- When the pipe reader exits, the writer may receive `SIGPIPE`/`EPIPE`, yet not every program will stop immediately.

Therefore, determine the **boundaries of the entire job** before deciding how to cancel it. On Unix-like systems, a process group is often an appropriate mechanism, yet it **does not coincide completely with a process tree**.

### 1.1. `kill` Sends a Signal, Not Necessarily "Instant Death"

In Bash/Linux, `kill` is a command to send a **signal**. Example:

```bash
# Syntax illustration only; pid must be a process you own and verified
kill -TERM "$pid"
```

`SIGTERM` is a termination request that a process can handle, block temporarily, or ignore depending on application logic. A successful signal-sending command **does not prove** the process closed files, flushed data, stopped children, or exited.

A task paused by `SIGSTOP`/`SIGTSTP` may need `SIGCONT` to proceed with handling signals/cleanup. When forcefully terminated with `SIGKILL`, the application cannot run traps or handlers to clean up resources; partial data may still remain.

### 1.2. When Is Signaling a Group Unnecessary?

If a program is a **single process**, spawns no other workers, and you directly hold ownership, `kill -TERM "$pid"` combined with waiting for the result can suffice. If the program exposes an explicit stop API or runs under a service manager, use the manager's **stop API** rather than manually signaling an OS group.

**Never choose "kill the whole group" merely because it looks stronger.** A wrong group has a wider blast radius than a wrong PID.

## 2. Distinguishing PID, PPID, PGID, SID, and Shell Jobs

| Identifier | Description | Role in Job Cancellation |
| --- | --- | --- |
| **PID** | ID of a single process at a point in time. | Signals sent to a PID affect that corresponding process. |
| **PPID** | PID of the parent process at observation time. | Helps visualize parent/child links; **does not itself provide tree-wide signal scope**. |
| **PGID** | Process group ID, comprising one or more processes. | On POSIX, signals can target **all members of a process group** via negative IDs. |
| **SID** | ID of a session, which can contain multiple process groups. | Helps understand controlling terminals/sessions; **`kill -TERM SID` does not cancel the whole session**. |
| **Job ID** | E.g., `%1`, assigned by interactive Bash to a job. | Used with `jobs`, `fg`, `bg`, and certain shell `kill` forms; not a system-wide PGID. |
| **Cgroup** (Linux) | Resource/process group managed by the kernel and manager. | Often better suited for managing whole trees/jobs even if processes change PGID, per platform policy. |

A **process tree** and a **process group** are not synonymous:

- One process group can contain multiple processes created by the shell as a pipeline.
- Children normally inherit their parent's PGID at creation, unless the program/shell changes the group.
- A child or grandchild can call `setsid()`/`setpgid()` when permitted to **leave the original process group**.
- When a parent dies, children can be **reparented**; PPID changes while PGID may remain unchanged.
- One session can contain **multiple process groups**, so PGID and SID are not interchangeable.

```mermaid
flowchart LR
    S["Session SID=500"] --> G1["PGID=500<br/>shell / orchestrator"]
    S --> G2["PGID=620<br/>pipeline A"]
    S --> G3["PGID=710<br/>job B"]
    G2 --> P1["PID 620"]
    G2 --> P2["PID 621"]
    G3 --> P3["PID 710"]
    G3 --> P4["PID 711"]
```

Numbers in the diagram are illustrative only. Process groups do not restrict filesystem/network effects and do not create a security sandbox.

### 2.1. A Bash Job Is Often a Pipeline, Not a Single PID

In interactive Bash **with job control**, a pipeline such as:

```bash
sleep 5 | cat > /dev/null &
```

can be managed by the shell as **one job** containing two processes, typically placed in **one process group**. `$!` for a background pipeline normally points to the PID of the **last element** per Bash rules; it is not a list of all members and does not necessarily equal the PGID.

**Do not treat `$!` as if it were always the PGID for every pipeline.** Look up the PGID if needed, and only use it when grouping has been explicitly designed.

## 3. Signal Targets: Positive PID vs. Negative PGID

On Unix-like/POSIX systems, the ID argument to `kill` has critical semantics:

| Addressing Form | Typical Scope | Risk to Avoid |
| --- | --- | --- |
| Positive PID, e.g., `1234` | One process with that PID. | Other children may keep running; PID can be reused. |
| Negative value `-PGID`, e.g., `-620` | **Every process in group PGID 620** when kernel handles signal. | Can signal the **shell itself** or unrelated processes if the group is wrong. |
| `0` (special) | Current process group per OS semantics. | Easily hits the caller itself and group peers; **never use as a general job-cancel command**. |
| `-1` (special) | Very wide set of processes per system rules and permissions. | **Extremely dangerous; strictly never use for experiments**. |

With the Bash `kill` builtin, syntax to send `SIGTERM` to a **verified** PGID:

```bash
# REFERENCE SYNTAX; DO NOT RUN WITH AN UNVERIFIED PGID
kill -TERM -- "-$pgid"
```

Here:

- `-TERM` selects the `SIGTERM` signal.
- `--` ends option parsing (for Bash and supporting utilities), so a negative ID is not misinterpreted as an option.
- `-"$pgid"` forms a **negative argument**; the `pgid` variable must be a valid positive integer **greater than `1`**. If `pgid=1`, the argument becomes `-1`, which has a dangerously broad special meaning in `kill`, not a normal job group.
- The kernel sends the signal to **current members of the process group**; it does not send it to processes that moved to another group.
- Successfully sending the signal does not mean every member stopped; monitoring and a wait policy are still required.

**Especially never substitute** `kill -TERM -- 0` or a PGID matching the orchestrating shell's group. If the shell sits in the target group, it can signal itself, disrupting traps and exit-status collection.

### 3.1. Negative PGID Differs from Listing Multiple PIDs

When passing:

```bash
kill -TERM "$pid_a" "$pid_b"
```

you target **two specific processes**. With:

```bash
kill -TERM -- "-$pgid"
```

you target **every current process** in the group; the count may be more or fewer than two, and does not depend solely on parent–child links. `kill` does not wait for the result and does not ensure a killed process stops children that left the group.

### 3.2. Mind Variants of the `kill` Utility

Bash has a `kill` builtin, yet systems also have an external `/bin/kill` binary. Display syntax and extended features can differ among Bash, GNU, BSD, and POSIX environments. `--` is explicit in **Bash** for negative IDs; on other systems, consult documentation/`help kill` before operating.

Lookup-only example:

```bash
type -a kill
help kill
```

Do not treat a tool accepting the syntax as proof that the input PGID is a valid target.

## 4. Inspect the Right Group Before Cancelling

On many Unix-like systems with `ps`, these columns help distinguish processes and groups:

```bash
# Observation example; use only with a PID belonging to a job you track
ps -o pid,ppid,pgid,sid,stat,command -p "$pid"
```

Columns:

- `PID`: the process being observed.
- `PPID`: direct parent at sampling time.
- `PGID`: the group the process currently belongs to.
- `SID`: associated session.
- `STAT`: execution state (may include running, sleeping, stopped, zombie).
- `COMMAND`: diagnostic command/process info, **not tamper-proof identity**.

`ps` has differences across Linux, BSD/macOS, and minimal builds. If a field is unsupported, check host documentation. **Never guess PGID from PID, PPID, or command name.**

### 4.1. Safely Fetching PGID and Validating Syntax in Bash

The following snippet **only prints** diagnostic info; it sends no signals:

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
  printf 'Usage: %s <owned-child-pid>\n' "$0" >&2
  exit 2
fi

target_pid=$1

if [[ ! $target_pid =~ ^[1-9][0-9]*$ ]]; then
  printf 'Invalid PID\n' >&2
  exit 2
fi

owner_pid=$BASHPID

if ! target_pgid=$(ps -o pgid= -p "$target_pid"); then
  printf 'Cannot inspect target process\n' >&2
  exit 2
fi

if ! owner_pgid=$(ps -o pgid= -p "$owner_pid"); then
  printf 'Cannot inspect caller process\n' >&2
  exit 2
fi

# ps often pads columns with whitespace.
target_pgid=${target_pgid//[[:space:]]/}
owner_pgid=${owner_pgid//[[:space:]]/}

if [[ ! $target_pgid =~ ^[1-9][0-9]*$ ||
      ! $owner_pgid =~ ^[1-9][0-9]*$ ]]; then
  printf 'Invalid PGID from ps\n' >&2
  exit 2
fi

printf 'Target PID=%s PGID=%s\n' "$target_pid" "$target_pgid"
printf 'Caller PID=%s PGID=%s\n' "$owner_pid" "$owner_pgid"

if [[ $target_pgid == "$owner_pgid" ]]; then
  printf 'UNSAFE: target shares the caller process group\n' >&2
  exit 2
fi

printf 'PGIDs differ; this is NOT yet authorization to kill.\n'
```

The condition `PGIDs differ` is **necessary but not sufficient**. This script has not verified:

- That the PID still belongs to the job you created rather than an OS-reused PID.
- That the group contains only processes belonging to the job you are authorized to manage.
- That the group retains the same membership as at check time.
- That children have not spawned processes in a different group.
- That policy authorizes you to affect every member.

**Do not mechanically append a group-kill command to the end of this observation example.** In production apps, let process/supervisor APIs manage the group from creation time to avoid check-then-signal races over mutable PIDs (TOCTOU).

### 4.2. Why Is `pgrep -P` Not Equivalent to Cancelling the Whole Group?

On systems with `pgrep -P`, it can find **direct children** of a PPID, yet cannot guarantee catching all grandchildren, reparented processes, or parallel siblings in the same process group. Searches based on **process name** like `pkill -f pattern` are even riskier if the pattern is too broad or matches unrelated processes.

**Do not cancel by command name alone** when you can cancel via a handle/group belonging to a job you manage.

## 5. Establish Job Boundaries Before Trying to Cancel a Group

Prerequisites for signaling a group in a controllable way:

1. **The group is intentionally created and owned** for one specific job.
2. **The orchestrating shell/manager sits outside the group** about to be cancelled.
3. Every process needing cancellation **is still actually in the group**, or another mechanism manages detached groups.
4. There is a way to **track when the group finishes**, collect status, log, and clean up resources.
5. Policies exist for processes refusing soft stop and for PID/PGID reuse risks.

### 5.1. Bash Job Control Creates Groups for Pipelines

In **interactive Bash with job control**, the shell typically puts each foreground/background pipeline into a **separate process group** so the terminal can send signals and manage `fg`/`bg`.

Non-destructive illustrative example:

```bash
sleep 15 | cat > /dev/null &
jobs -l
```

Bash may display the job and component PIDs. `jobs -l` inspects the **current shell's** job table; it does not show group IDs across all versions. Use `ps -o pgid= -p PID` to inspect the real PGID.

In **non-interactive** Bash, job control is usually **off**. A background job may **share its PGID with the calling shell**, making it especially dangerous to grab the child's PGID and signal the whole group. Never assume `&` always creates a new group.

### 5.2. `set -m` Is Not a Portable Solution for Every Script

Bash has monitor mode:

```bash
set -m
```

When enabling job control in supported Bash contexts, the shell can organize process groups for jobs. However:

- It alters job-control behavior of the running shell.
- Terminal/TTY state, non-interactive Bash invocation, and platform variants can affect it.
- It does not prevent grandchildren from leaving the group.
- POSIX `sh` and other shells have different details.

Do not enable `set -m` inside a sourced library merely to obtain a separate PGID; it can alter the caller's shell configuration. For workflows needing strict control, **creating a dedicated group/session via process management APIs or a supporting manager** is more reliable.

### 5.3. `setsid` Can Create a New Session on Supporting Systems

On many Linux systems with the `setsid` utility (e.g., util-linux), you can launch a command in a **new session**, detaching from the controlling terminal per Unix semantics:

```bash
# Conceptual illustration; do not automatically send group kill.
setsid bash -c 'sleep 5 & wait' < /dev/null > /dev/null 2>&1 &
launcher_pid=$!
printf 'Launcher PID: %s\n' "$launcher_pid"
```

This is a finite example. **Do not assert `launcher_pid` always equals the final PGID**: some `setsid` implementations may **fork additionally** depending on how they are invoked and the current process group. `wait "$launcher_pid"` may then only collect the launcher/wrapper's status, not every child inside the new session.

To genuinely manage a group, use an API/manager returning a reliable **group/process handle** with corresponding wait/stop mechanisms. `setsid` **does not** supervise, restart, or clean up grandchildren that detached from the group.

### 5.4. Do Not Treat SID as a Process Tree

One session can contain multiple process groups. Creating a new session **does not mean** `kill -TERM -- "-$sid"` signals **every process in the session**: a negative ID in `kill` is interpreted as a **PGID**, not a SID.

To manage an entire session/cgroup/job, use an appropriate API or supervisor; never swap SID for PGID merely because they might match right at launch.

## 6. Proper Cancellation Flow: Gentle Stop, Wait, Then Escalate

A reliable stop policy usually has three phases:

```mermaid
flowchart TD
    A["Job cancel requested"] --> B["Verify ownership and scope"]
    B --> C["Send SIGTERM to exact process/group"]
    C --> D["Wait within allowed deadline"]
    D --> E{"Any processes still active?"}
    E -->|"No"| F["Collect status, log, clean resources"]
    E -->|"Yes"| G["Check reason; if authorized, send SIGKILL"]
    G --> H["Collect remaining state, report forced cancellation"]
```

### 6.1. `SIGTERM` Allows Intentional Cleanup

An application receiving TERM can stop taking new work, finish in-flight records, flush logs, close FDs, and stop workers. Handlers must match the language/runtime and **must not be assumed to always be received**, especially if the process is hung or terminated by the manager via another path.

A process may ignore TERM or exit while leaving grandchildren behind. Hence, after sending TERM, **monitor the entire job**, not just the leader PID.

### 6.2. Stopped Processes May Need `SIGCONT`

If a process was paused via `SIGSTOP`/`SIGTSTP`, it may not yet execute its handler to process a TERM request. In a workflow with a verified group, you may need to send `SIGCONT` per policy so paused members get a chance to finish terminating.

Illustrative syntax on a controlled group scope:

```bash
# DO NOT RUN unless pgid is verified and the group belongs to your private job.
kill -TERM -- "-$pgid"
kill -CONT -- "-$pgid"
```

Not every runtime reacts identically. A program paused by a debugger or another policy must be handled by its owner; never arbitrarily `CONT` someone else's group.

### 6.3. `SIGKILL` Is the Last Resort

```bash
# ILLUSTRATION ONLY AFTER timeout and authorization are confirmed.
kill -KILL -- "-$pgid"
```

The kernel forcefully terminates whichever processes the signal can affect; processes get no chance to run `trap`, handlers, or language `finally` blocks. There is no automatic rollback of files, databases, network requests, or logs.

**Do not send `SIGKILL` immediately just for a fast stop** if the system holds important data or transactions needing completion. In CI/services, managers typically apply a soft deadline before forcing per auditable configuration.

### 6.4. How Do You Wait?

Bash `wait "$pid"` waits on **a child the shell knows about**; it does not wait on every process merely because they share a PGID. After the leader dies, grandchildren can stay alive even after `wait "$leader"` returned.

Therefore, after cancelling a group, use an appropriate **scope-tracking mechanism**: manager/cgroup, process handles, worker protocols, or checking active members while accounting for races. `kill -0` or a single `ps` call is only an **instant snapshot**, not proof all members finished or data is intact.

## 7. Bash Cleanup Design When Owning Only a Few Direct Children

For a small script creating **two direct children** without requiring a complex process tree, the transparent approach is saving **each PID** and collecting status per child. This **does not replace group cancellation**, yet avoids signaling an unverified group.

Example using only `sleep` and touching no files:

```bash
#!/usr/bin/env bash

set -u

remaining_pids=()

cleanup() {
  local original_status=$?
  local child

  trap - EXIT INT TERM HUP

  for child in "${remaining_pids[@]}"; do
    kill -TERM "$child" 2>/dev/null || :
  done

  for child in "${remaining_pids[@]}"; do
    wait "$child" 2>/dev/null || :
  done

  return "$original_status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

sleep 2 < /dev/null &
pid_a=$!
remaining_pids+=("$pid_a")

sleep 3 < /dev/null &
pid_b=$!
remaining_pids+=("$pid_b")

if wait "$pid_a"; then
  status_a=0
else
  status_a=$?
fi

remaining_pids=("$pid_b")

if wait "$pid_b"; then
  status_b=0
else
  status_b=$?
fi

remaining_pids=()

printf 'Results: A=%s B=%s\n' "$status_a" "$status_b"

if (( status_a != 0 || status_b != 0 )); then
  exit 1
fi
```

This example is for **learning ownership and cleanup**, not a full process manager:

1. Each child is created by the script and its PID is saved immediately after `&`.
2. `remaining_pids` retains only children whose status the owner **has not yet collected**, reducing the risk of cleanup signaling an already-reaped/reused PID.
3. `wait` each PID to obtain each child's code; `wait` without arguments is unsuitable for detailed per-child reporting.
4. `trap EXIT` invokes cleanup when Bash exits along normal paths. `INT`/`TERM`/`HUP` handlers select an exit code and pass through `EXIT`.
5. Traps are cleared inside cleanup to prevent re-entrant signal handling from the same shell.
6. `kill -TERM` is not a wait command. With `sleep`, children usually terminate; in real apps, however, a child **can ignore TERM and make `wait` hang**.
7. This example manages only **direct PIDs**. If each child spawns extra workers and detaches from the group, those workers can outlive the direct PIDs.

**When you genuinely need to stop an entire tree or group, use a launcher that creates a dedicated group and a controlled group-cancellation API**, rather than blindly appending `kill -- -PGID` to the cleanup above.

### 7.1. Why Are Traps Only One Part of the Strategy?

- `SIGKILL` cannot be caught, blocked, or handled by traps.
- Power loss, host crash, or forced container termination can prevent cleanup from running.
- An `EXIT` trap does not itself guarantee children died; it only runs the commands you wrote.
- A trap trying to `wait` forever can keep a job from ever exiting if a child ignores TERM.
- Traps can alter status if `$?` is not saved early or error-reporting policy is unclear.
- Inside a `source`d Bash library, setting a global `trap EXIT` can **overwrite the caller's trap**; never do that outside an explicit contract.

Final lifecycle guarantees typically must come from an **owner capable of surviving independently of the calling shell**.

## 8. Controlled Process Group Cancellation: A Design Pattern, Not a "Blind" Command

A manager needing to cancel a process group can follow this contract:

```text
1. Create the job in a dedicated process group; record job/group identity.
2. Verify the group does NOT contain the manager/caller process.
3. Verify the member list belongs to the cancellable job.
4. On cancel command:
   - Send SIGTERM to the owned group.
   - Optionally send SIGCONT to stopped members per policy.
   - Monitor active members for a bounded duration.
   - If members remain and policy permits, escalate SIGKILL to the exact group.
5. Collect status of children with which the manager has a wait relationship.
6. Record cancel outcome; clean FDs/temp/logs per ownership.
```

At the signaling step, the reference Bash syntax remains:

```bash
# Only when pgid is the identity of a DEDICATED GROUP created and verified by the manager.
kill -TERM -- "-$pgid"
```

However, **verifying via `ps` and then signaling occur at two different moments**: the group or leader may exit and the ID may be reused. When misdirected cancellation is unacceptable, prefer process handles/APIs or cgroup/job ownership rather than scripting `ps` + `kill`.

### 8.1. Four Minimum Conditions Before Group-Kill

Never run a group-kill operation without proving:

- `pgid` is a **positive integer greater than `1`**, non-empty, and not an option string. If `pgid=1`, the negative argument becomes **`-1`**, a special value with massive blast radius; reject it immediately.
- `pgid` **differs** from the orchestrating shell/process manager's PGID.
- The group was genuinely **created specifically** for the job and holds no processes outside authorized stop scope.
- There is a **status inspection/collection mechanism** and a policy for children leaving the group or timing out.

**Checking only that PGID differs from caller is insufficient.** If you received a PGID from a user or stale log, that group may belong to a completely unrelated service.

### 8.2. Why Separate "Control" from "Workload"?

If the managing process sits in the same group it sends TERM to, it may TERM itself, losing its chance to send KILL after timeout or collect logs. Designs typically place the **manager in a different group/session** from managed workers, or let the platform/OS manage group termination via a handle.

Never put `kill -TERM -- 0` in a Bash script trap to "sweep up children": `0` usually means the **current group**, which can include the script itself, the calling shell, and unrelated jobs.

## 9. Group Cancellation Can Still Miss Grandchildren

Consider:

```mermaid
flowchart TD
    M["Manager in PGID 300"] --> P["Job leader in PGID 500"]
    P --> C["Worker A in PGID 500"]
    P --> D["Worker B calls setsid/setpgid"]
    D --> E["Worker B moves to PGID 700"]
    P --> F["Logger in PGID 500"]
```

Sending TERM to PGID 500 can affect leader, A, and logger. **Worker B in PGID 700 is no longer a member of group 500**; signaling the original group does not touch it.

Other cases:

- A worker spawns another child **after you captured the PID list**.
- Parent dies and child is reparented; operations relying on old PPID miss the child.
- A process actively switches group/session within allowed permissions.
- Processes inside namespaces/containers have a different PID view than the host.
- On Windows, process trees and Job Objects do not follow POSIX negative-PGID signaling.

To ensure stopping the entire workload, consider **whole-resource-group** management with stronger boundaries than a single process group, such as a manager-owned cgroup.

## 10. Process Groups vs. Linux Cgroups and Containers

On Linux, **cgroups** provide a process-grouping mechanism for resource and lifecycle management per OS policy. A process can change PGID while remaining inside the manager-controlled cgroup, subject to policies and permissions.

| Mechanism | Primary Boundary | Suitable When |
| --- | --- | --- |
| POSIX process group | Signals and job control by PGID. | Pipelines/jobs in shell where children do not detach groups. |
| POSIX session | Groups process groups and controlling terminal. | Detaching terminal ties, managing sessions. |
| Linux cgroup | Kernel-managed process/resource grouping. | Manager must control workload/process tree even if PGID changes. |
| `systemd` unit/scope | Operational mechanism on systemd hosts, usually cgroup-backed. | Need start/stop, timeouts, logs, restarts, or kill policies. |
| Container runtime/orchestrator | Workload/container/pod lifecycle per platform policy. | CI, containerized services, or multi-worker deployments. |

**Do not use `kill -TERM -- -PGID` to replace the stop command of a service managed by systemd or an orchestrator.** You may kill only part of the service, trigger automatic manager restarts, or bypass cleanup policies. Use the owner's API—such as authorized unit/job control commands—so all processes and resources are handled per policy.

### 10.1. Cgroups Do Not Mean Identical Capabilities Across All Systems

Linux, BSD/macOS, Windows, container runtimes, and distros expose different APIs. Cgroup v2 has features such as kernel-level cgroup process termination, yet **do not assume** you have control permissions or the corresponding filesystem mount. Educational examples should avoid asking readers to modify live system cgroups.

### 10.2. PID 1 in a Container Must Manage Signals and Reaping

A container may run a shell or app as PID 1 in its namespace. If PID 1 fails to forward signals properly or fails to reap children, stopping the container can leave temporary **zombies** or prevent app cleanup from running as intended.

Some runtimes send TERM to PID 1 and wait a grace period before sending KILL. Ensure the main process forwards stop requests to workers, waits on child processes, and returns an appropriate exit code. A *tiny init* or proper supervisor can help handle reaping/signals, depending on architecture.

Do not treat `docker stop`/`kubectl delete` or similar operations as merely signaling an arbitrary PID: the platform applies its own cancellation and resource-reclamation policy.

## 11. Pipelines, File Descriptors, and Unclean Stops

In shells, a pipeline typically links multiple processes via pipes:

```bash
producer | transform | consumer
```

Command names are placeholders. If you stop only `consumer`, `transform` or `producer` may continue, block on writes, or receive `SIGPIPE` when the read end closes.

### 11.1. Keeping the Pipe Write End Open Makes the Reader Wait for EOF

A child or grandchild can inherit the **write end** of a pipe. When the parent exits, the reader still does not see EOF if another process keeps the write end open. Killing one PID does not ensure every duplicate file descriptor closes.

Clarify **who opens/closes descriptors**, who owns the pipeline, and whether background processes inherit stdin/stdout/stderr from the terminal.

### 11.2. Mid-Way Stops Can Leave Files in an Incomplete State

Suppose `producer` writes straight to the output file and receives TERM/KILL. The file may contain partial data despite existing. A safer design normally:

1. Writes to a temp file **on the same filesystem** when atomic rename is needed via the appropriate mechanism.
2. Verifies both producer and consumer completed successfully.
3. Validates format, size, or checksum per contract.
4. Promotes the temp file to the official artifact only after validation.
5. On cancellation, marks the artifact incomplete and cleans up per owner.

**Atomic `rename` does not automatically guarantee data durability after power loss**; if durability is required, perform OS- and format-appropriate flush/sync steps.

### 11.3. `pipefail` Exposes Errors, Yet Does Not Stop the Group

Bash:

```bash
(
  set -o pipefail

  if false | cat; then
    printf 'Pipeline succeeded\n'
  else
    status=$?
    printf 'Pipeline failed: %s\n' "$status" >&2
  fi
)
```

`pipefail` changes how pipeline status is calculated: a nonzero status from producer is not masked by `0` from the last command. It does **not** automatically send TERM to the rest of the pipeline when one step fails. Stopping remaining stages requires separate signal/lifecycle orchestration.

## 12. `wait`, Reaping, and Status After Signals

For direct children:

```bash
bash -c 'exit 7' &
pid=$!

if wait "$pid"; then
  status=0
else
  status=$?
fi

printf 'Child status=%s\n' "$status"
```

Bash collects the child's exit status with `wait`. A nonzero code can indicate either a business failure or termination by signal.

### 12.1. Signals and Exit Codes

Bash usually reports a status **greater than 128** when a process terminates via signal; `128 + signal number` is commonly used to guess, yet is **insufficient proof** of cause: a program can explicitly exit with that same number.

Do not conclude "status 143 is definitely SIGTERM" while ignoring logs, process events, and manager data when accurate diagnosis is required.

### 12.2. `wait` on an Arbitrary PID Does Not Act as a System Monitor

A newly opened shell cannot call `wait "$pid"` to fetch the exit status of a process **not among its waitable children** just by knowing the PID. Status of unmanaged processes may already be lost or exist only in a manager system.

`disown`ed jobs, exited launchers, or reparented processes even more clearly need a different result channel. For critical work, keep the owner alive long enough to collect status or hand off via a manager API.

### 12.3. Zombies Are Not Still-Running Workers

- **Zombie:** process exited, yet status is unreaped; no longer executes work.
- **Stopped:** process still exists yet is paused; may need CONT.
- **Orphan:** parent exited before child; child may keep running and be reparented.
- **Running/sleeping:** process is active or waiting, yet does not prove business progress.

Seeing a PID in `ps` gives very limited information; confirming a clean job stop requires combining process state, status, and output results.

## 13. PowerShell on Windows: No POSIX-Style Negative PGID

PowerShell on Windows has **processes**, **background jobs**, and **process trees**, yet has no direct equivalent to Bash's `kill -TERM -- -PGID`.

### 13.1. `Stop-Process` Primarily Targets Specific Processes

Syntax example:

```powershell
# Example; use only with PIDs of processes you are authorized to manage.
Stop-Process -Id $pidToStop
```

`Stop-Process` targets the specified process. It **does not by default** stop all descendants. To shut down an application and its children, understand how the app spawns processes, active permissions, and process-tree/job management mechanisms.

Do not run `Get-Process | Stop-Process` to "clean up" without clear scope: it easily hits unrelated processes.

### 13.2. PowerShell Jobs

With a finite PowerShell job:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 10
}

Stop-Job -Job $job
$job | Wait-Job | Out-Null

"Job state: $($job.State)"
Remove-Job -Job $job
```

- `Start-Job` creates a job tracked by the PowerShell session; typically runs in another PowerShell process.
- `Stop-Job` requests stopping the **job object** per PowerShell mechanics.
- `Wait-Job` waits for state per the job API.
- `Remove-Job` cleans up the job record.

**Do not assume `Stop-Job` always stops every native executable the job launched and detached from.** If the job creates a process tree or invokes an external manager, use a cancellation mechanism suited to the entity actually owning those processes.

### 13.3. `.Kill(entireProcessTree)` Depends on Specific .NET Versions

On PowerShell 7+ and supporting .NET platforms, `System.Diagnostics.Process` provides `Kill(bool entireProcessTree)` to request terminating the process and its descendants via .NET mechanics. However:

- Windows PowerShell 5.1 on legacy .NET Framework generally **lacks the `Kill(true)` overload**.
- Descendants may have broken parent/child links or exited while enumerating; understand API limits.
- Forcefully killing a tree **does not run cleanup** in target processes like soft shutdown does.
- A process-tree kill API is not equivalent to a **Windows Job Object** or manager owning the whole workload.

Hence, never invoke a tree-kill API on unmanaged processes or on PIDs taken from stale state.

### 13.4. Windows Job Objects Are Better Suited for Ownership

Windows provides **Job Objects** to group processes and enforce resource/lifecycle policies via OS APIs. A manager can configure terminating processes in the job per policy, e.g., kill-on-job-close bounds in appropriate scenarios.

This is a **kernel object with ownership**, not Bash's job ID `%1` and not a session-level PowerShell `Start-Job`. If a real system must guarantee zero leftover children after the launcher dies, a supervisor using Job Objects or Windows Services/Task Scheduler is more suitable than manually chasing PIDs.

## 14. Windows CMD: `taskkill /T` Is Not Fully Equivalent to Group Signals

In CMD on Windows:

```bat
rem ILLUSTRATION, DO NOT RUN unless PID is verified
taskkill /PID 12345 /T
```

The `/T` option asks the tool to terminate the specified process **and child processes it identifies per tool mechanics**. `/F` usually requests **forced termination** rather than just sending an appropriate close request.

```bat
rem WARNING: /F is forceful, may lose cleanup/data
taskkill /F /T /PID 12345
```

**Differences from Unix process groups:**

- `/T` relies on **process-tree relationships** as discovered by the tool, not a negative PGID.
- A child that detached from the tree or was reparented might not be found as expected.
- There is no guarantee every member of a "logical job" sits under one PID's tree.
- With `/F`, apps can lose the chance to close resources or finish writes.
- PIDs can be reused; verify the job/process before acting.

Some Windows environments manage process trees better via **Task Scheduler, Service Control Manager, Windows Job Objects**, or application APIs. Avoid running `taskkill /T` with a PID scraped from untrusted output.

## 15. When to Use a Process Manager Instead of Shell Traps?

| Problem | Preferred Approach | Why |
| --- | --- | --- |
| One or a few direct children in a finite Bash script. | Save `$!`, `wait`, and clean up created PIDs. | Simple, clear ownership, per-child status. |
| Interactive Bash pipeline with job control. | Use job/process-group mechanisms after verifying group. | Pipeline usually shares PGID; avoid killing shell. |
| Worker can spawn detached-group grandchildren. | Supervisor/cgroup/process-handle with clear boundaries. | PGID alone can miss detached processes. |
| Long-lived service on Linux with systemd. | Stop/restart unit per authorized policy. | Manager handles groups/cgroups and stop timeouts. |
| Multi-process container. | Container/orchestrator lifecycle stop; PID 1 forwards signals. | Avoids killing one PID while leaving workers alive. |
| Windows native process tree. | Manager/Job Object or controlled tree-kill API. | No Unix negative PGID; needs Windows mechanisms. |
| CI needing user cancellation. | Runner/job-manager API, owned subprocess group. | Runner cancels steps, bounds time, cleans resources. |
| Job needing to finish after terminal logout. | Scheduler/queue/service manager rather than unowned background shell. | Provides logging, status, permissions, and retries. |

Running `nohup command &` can make an app ignore the terminal session's `SIGHUP`, yet it **does not** guarantee handling other signals, detached child processes, or runner/container stop policies. **Cancelling an entire job group** and **keeping a job alive across sessions** are two distinct problems requiring separate lifecycle designs.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `kill "$pid"` then claiming "whole job stopped." | Grandchildren or other pipeline stages keep running. | Define job/group boundaries; collect status of key parts. |
| Treating pipeline leader PID as the whole job. | One PID does not represent all members. | Inspect PGID/process group and manager contract. |
| Grabbing PGID from `ps` without checking caller's group. | Can kill the orchestrating shell itself. | Create a dedicated group and verify ownership. |
| `kill -TERM -- 0` to "kill children." | Can signal the entire current group, including caller. | Never use special IDs as shortcuts. |
| `kill -KILL` immediately. | No cleanup; data left incomplete. | TERM, grace period, verify, then escalate per policy. |
| Waiting on leader and assuming grandchildren stopped. | Detached-group workers may stay alive. | Manager tracks entire workload. |
| Using `pgrep`/`pkill` with overly broad names. | Hits unrelated processes. | Manage via handles/groups of created jobs. |
| `trap EXIT` without cancelling/waiting on children. | Children keep running or temp files deleted too early. | Owned cleanup with stop–wait–remove order. |
| `wait` with no args then claiming "all children succeeded." | Loses per-child status detail. | Save PIDs and `wait` individually. |
| Using `kill -0` to verify job health. | Process exists yet is hung/zombie/stopped. | Combine real state with business health checks. |
| Deleting temp files while process still writes. | Lost output or broken worker. | Wait/cancel completely before cleaning files per contract. |
| Sharing one log across jobs without synchronization. | Interleaved logs, hard to trace, data leaks. | Separate logs with tight permissions and retention. |
| Treating PowerShell `Stop-Process` as group kill. | Native descendants keep running. | Use tree/job APIs or Windows supervisor. |
| Treating CMD `taskkill /T` as Unix PGID. | Trees and groups do not coincide. | Understand each platform's boundaries. |

## 17. Diagnostic Procedure When Cancelling a Job Leaves Processes Behind

1. **Ask who owns the job?** Bash script, service manager, container runtime, Task Scheduler, or runner?
2. **Identify the logical target:** do you need to stop one process, a pipeline, a whole tree, or a whole workload?
3. **List surviving processes:** PID, PPID, PGID, SID, state, and related processes; never search by name alone.
4. **Check the caller's group:** does the manager's PGID overlap the target?
5. **Check group detachment:** did a worker call `setsid()`/`setpgid()`, daemonize, or spawn detached processes?
6. **Trace signals:** who received TERM, did it arrive, and are there handlers/cleanup logs?
7. **Check stopped states:** does any member need CONT per policy?
8. **Inspect FDs and pipes:** is any child holding a write end or log file open, blocking pipe EOF?
9. **Check child statuses:** did you `wait` on exact PIDs and save `$?` promptly?
10. **Check timeouts:** is there an approved wait duration and escalation policy?
11. **Check for identity changes:** PID reuse, group reuse, or reparenting between two observations.
12. **Assess partial output:** was the job cancelled mid-write to a file or transaction?
13. **If a manager owns the lifecycle:** use the manager's stop/log/status API instead of out-of-band `kill`.

## 18. Practice Exercises

### Exercise A — PID and PGID Differ

Suppose a job has processes `A` (PID 620), `B` (PID 621), and `C` (PID 622), all in PGID 620. Answer:

- Semantically, who does `kill -TERM 620` target?
- Semantically, what scope does `kill -TERM -- -620` target?
- If `C` moved to PGID 700, does the second command still affect C?
- Why can you never take these illustrative numbers and run them as live commands?

### Exercise B — Process Tree vs. Process Group

A parent has two children; one child spawns a grandchild and calls `setsid()` per platform rules. Draw the **PPID tree** and **PGID membership**, then explain why cancelling one PGID can miss this grandchild.

### Exercise C — Checking Groups Without Sending Signals

Using a test process you created yourself, run the **PID/PGID print-only** script from section 4.1. Explain why `target_pgid != owner_pgid` is still insufficient to authorize sending TERM to the entire group. If both PGIDs are equal, what is the safe action?

### Exercise D — Order of TERM, CONT, and KILL

A process group has several running members and one `Stopped` member. Describe the soft-stop policy, wait time, decision on whether to send `SIGCONT`, and final condition allowing `SIGKILL`. Why can `SIGKILL` not be handled by an application handler to clean up?

### Exercise E — `wait` Does Not Wait for Every Group Member

In Bash, a script spawns a leader process, which spawns grandchildren. `wait "$leader"` returns status `0`, yet a grandchild keeps running. Is this necessarily a bug in `wait`? Explain `wait`'s scope and how a manager can track the full workload.

### Exercise F — Cleanup Traps and Ownership

Read the `remaining_pids` example in section 7. Identify where `$!` is saved, where status is collected, and where waited PIDs are removed from the list. If a child ignores TERM, why can `wait` inside cleanup hang and why do production scripts need a timeout mechanism?

### Exercise G — Pipelines and File Descriptors

Suppose `producer | transform | consumer`, where `transform` spawns an extra child holding the pipe's write end. If you kill only `consumer`'s PID, what can happen to the remaining two processes and EOF? Why must group cancellation coordinate with FD management and pipeline exit codes?

### Exercise H — Do Not Use `kill -TERM -- 0`

Someone proposes putting `kill -TERM -- 0` inside a Bash trap to "clean up all child processes." Explain what ID `0` means under signal-sending semantics and why it can terminate the script itself or unrelated processes. Propose an ownership-based alternative.

### Exercise I — Linux Managers and Containers

A service has workers that detach their own PGID. Why is signaling the leader's PGID insufficient? When the service is managed by systemd/a container runtime, whose API should perform the stop? What are the roles of PID 1 and cgroups in signal forwarding/reaping?

### Exercise J — PowerShell and Windows

Compare three approaches:

- `Stop-Process -Id ...`
- `.Kill($true)` on supporting .NET versions and an owned process object
- `taskkill /T /PID ...`

Which targets a single process, which attempts to terminate a tree, and how do **Windows Job Objects** differ from those? Why can you not translate `kill -- -PGID` to CMD by sticking a `-` in front of a PID?

### Exercise K — Cancellable CI Design

A CI job runs two test groups, each with multiple workers, separate logs, and temporary outputs. A user clicks "Cancel" while a worker is writing a file. Design:

1. Who is the owner creating and managing each group?
2. Which signal/stop API is sent first, and what is the policy wait duration?
3. How do you know processes **genuinely** stopped, not merely that the leader vanished?
4. Where are error/cancellation codes and logs stored?
5. Who cleans temp outputs without deleting files still actively being written?
6. When workers leave the group, which manager/cgroup/process handle substitutes?

Prioritize **data safety and accurately scoped cancellation**, not fast termination at any cost.

**Expected outcome:** learners distinguish **cancelling one PID** from **cancelling a process group/entire workload**, never confuse PGID with PID/SID/process trees, know Bash syntax for signaling a group **after verifying ownership**, structure time-bounded stop–wait–cleanup without self-terminating the shell, and recognize the limits of POSIX process groups compared to Linux cgroups, PowerShell process trees, Windows Job Objects, and CMD `taskkill /T`.
