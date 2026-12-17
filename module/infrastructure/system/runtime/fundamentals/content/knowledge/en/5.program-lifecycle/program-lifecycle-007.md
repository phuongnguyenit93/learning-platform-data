# Pausing, Resuming, and State Changes During Execution

An active program does not mean the CPU is continuously executing that program's instructions. It may be waiting for network data, waiting on a lock to be released, temporarily preempted off the CPU by the scheduler, asked by the user to pause work, or suspended by a debugger at a breakpoint. Afterward, the program can resume unfinished work, receive an error, or terminate. These situations all relate to **states in the execution lifecycle**, yet they differ in cause, how state is preserved, ability to continue, and safety guarantees.

This lesson belongs to the **Program Lifecycle** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language**. Within this scope, *runtime* refers to mechanisms supporting **programs and software in general during execution**, not the runtime of any specific language. Because pause mechanisms can live in the OS, application runtime, program itself, or VM/container infrastructure, this lesson always specifies **which layer controls which state**.

After this lesson, you will be able to:

- Distinguish **running**, **ready to run**, **waiting**, **suspended**, **business-level paused**, and **terminated**.
- Explain why a live process may consume no CPU.
- Describe what state is kept during short-term pauses and what can change while the program is not executing.
- Design a **pause/resume** flow with safe points that avoids losing work or holding resources indefinitely.
- Distinguish **resuming a process**, **restoring from checkpoint/snapshot**, and **restarting**.
- Analyze incidents involving timeouts, locks, partial tasks, or post-resume state.

## 1. What Is a Program's State?

During execution, **state** is the collection of information indicating where the program is, what it has processed, and what it can do next. Depending on perspective, state includes:

- **Control state:** current execution location, thread context, function-call data, continuation point.
- **Memory state:** local data, heap, buffers, objects, task-management structures.
- **Resource state:** files, sockets, connections, locks, OS handles, timers.
- **Work state:** which items are processed, which remain, intermediate results, open transactions.
- **Out-of-process state:** database records, sent messages, written files, external services that already responded.

No single layer holds all of this state. The **kernel** manages much of the state tied to processes/threads and system resources; the **application runtime** may manage tasks, memory, scheduling, or waiting mechanisms; **application code** manages business state; while storage systems and external services own out-of-process state.

Example of a program sending a report over the network:

```text
Work state:    report generated; unknown whether recipient saved it
Code state:    waiting for result of send operation
Memory state:  buffer holds partial data
OS state:      socket still open; thread may be waiting on I/O
Peer state:    may have already received data even though sender has not seen a reply
```

Merely saying "the program is stopped" does not answer whether those states still exist and remain valid.

### 1.1. Distinguishing the Tracked Unit

| Unit | Simple Meaning | Who Typically Manages State? |
|---|---|---|
| **Process** | A running program instance with its own address space and process resources | Operating system, in coordination with libraries/runtime |
| **Execution thread** | A stream of execution scheduled by the OS or another mechanism | Operating system and/or runtime depending on thread type |
| **Application task/job** | A unit of work such as handling one request or one file | Runtime or application logic |
| **Application session** | Tracked interaction context | Application and storage services |
| **Virtual machine/container** | Infrastructure environment running processes | Hypervisor, OS, and container/VM management tools |

One process can have many threads; one thread can process many tasks over time; one task may resume on a different thread depending on the runtime. Hence, **process still running** does not mean **every task inside is making progress**.

## 2. Different Meanings of "Pause"

In practice, the word *pause* is used for very different behaviors:

| Situation | What Pauses? | Cause | Condition to Continue |
|---|---|---|---|
| **Preemption** | Thread stops executing on CPU | Scheduler picks other work | Scheduler grants CPU again |
| **Waiting for I/O or event** (*waiting/blocked*) | Thread/task cannot advance yet | Waiting on data, timer, lock, or notification | Event finishes or returns error/cancellation |
| **App-level work pause** | Progress of selected work | User or control service requests pause | Resume requested and job conditions allow |
| **Paused at debugger point** | One or more threads per debugger settings | Breakpoint, single-step, caught fault | Debugger lets execution continue |
| **OS-level suspension** | One or more threads/processes barred from executing | Admin command or OS mechanism | Action allowing execution to resume |
| **Runtime-managed pause** | Some or all managed threads/tasks | E.g., memory-management coordination, internal sync | Runtime finishes work and resumes |
| **VM suspend or container freeze** | Group of processes / infrastructure environment | Virtualization or container control tool | Infrastructure restores/resumes per supported mechanism |

These rows are **not synonyms**. A program waiting on I/O was not necessarily paused by the user; an app that received a "pause download" request may still use CPU to update its UI or send control signals.

In this lesson, **application-level stop/pause** refers to a **logical decision to halt progress on a job**. **Forced suspension** refers to an external layer preventing threads/processes from executing, possibly without letting the app pick a safe moment.

## 3. Basic Thread/Process States

A common conceptual model for an **OS-scheduled unit** includes:

- **New/Created:** being created and having required structures prepared.
- **Ready/Runnable:** eligible to run, waiting for its turn on a CPU.
- **Running:** actively executing on a CPU at the time of observation.
- **Waiting/Blocked:** unable to continue until a condition or event is satisfied.
- **Terminated/Exited:** completed or terminated, no longer executing as before.

Some operating systems also describe **Suspended/Stopped** or specialized states. There is no **single mandatory state diagram** across all operating systems, thread types, or runtimes. The names below illustrate principles rather than replacing platform documentation.

```mermaid
flowchart TD
    N["New / Created"] --> R["Ready / Runnable"]
    R -- "Granted CPU" --> X["Running"]
    X -- "Time slice expired / preempted" --> R
    X -- "Needs I/O, lock, or event" --> W["Waiting / Blocked"]
    W -- "Event completed or result arrived" --> R
    X -- "Completed / terminated" --> T["Terminated"]
    R -. "May be suspended depending on OS" .-> S["Suspended / Stopped"]
    W -. "May be suspended depending on OS" .-> S
    S -. "Allowed to resume" .-> R
```

The return arrow from **Suspended** is simplified: when resumed, a thread previously waiting on an event may **still need to wait** rather than immediately becoming runnable. Suspended state and condition-waiting state may be represented by separate OS metadata.

### 3.1. Ready Differs from Running

Suppose a machine has one logical CPU shared by multiple threads. Thread A is granted the CPU and is running. Thread B is eligible to run yet has no turn: B is **ready**, not **blocked**.

Even on multi-CPU machines, there can be more ready threads than execution slots at a given moment. A thread using little CPU might be **not getting scheduled**, or might be **waiting**. Those two causes require different diagnostics.

### 3.2. Waiting Differs from Suspended

A thread calling a wait-for-data operation enters **waiting**: it has no data to process yet; when results arrive, the thread can be woken and placed into the runnable queue.

By contrast, a thread **suspended** by an external control command may already have data ready, yet be barred from executing. Data arrival alone is **not enough** for it to run again until suspension is lifted.

### 3.3. Halting Progress Does Not Always Halt CPU Usage

A program can wait in two ways:

```text
Approach A: while no data yet, keep checking continuously
    → can burn CPU (busy waiting / spinning)

Approach B: register wait condition, yield execution
    → CPU can serve other work until signaled
```

Both feel like "waiting," yet cost and scheduling behavior differ. Whenever possible, use proper wait mechanisms provided by the OS or runtime.

## 4. Why Can a Program Pause and Then Continue?

### 4.1. Saving and Restoring Execution Context

When the OS switches the CPU from thread A to thread B, it must preserve enough state for thread A to resume at the exact spot later. This information is commonly called the **execution context**.

Depending on CPU and OS, context may involve:

- Next instruction pointer, CPU registers, and status flags.
- Stack pointer and call-frame state.
- Process/thread identity, address space, and scheduling metadata.
- Extended CPU state or special handling info that must be preserved.

```mermaid
sequenceDiagram
    participant A as Thread A
    participant K as Kernel / scheduler
    participant B as Thread B
    A->>K: Preempted or yields CPU
    K->>K: Save A's context
    K->>B: Restore B's context
    Note over A,B: A does not run during this interval
    B->>K: Preempted or yields CPU
    K->>K: Pick A when eligible
    K->>A: Restore A's context; continue
```

This is a simplified model. The scheduler does not have to pick A immediately after B. Context switching also does not mean the OS copies the entire **heap** or all process RAM on every CPU switch. Program memory stays in its address space; the kernel only saves state needed to switch execution.

### 4.2. Waiting on Events Also Needs a Continuation Mechanism

For example, a program requests reading data from a device. If the result is not ready:

1. The execution component records that the thread/task is waiting on a condition.
2. The kernel or runtime lets other work run, if the model permits.
3. When I/O finishes or errors, a notification mechanism marks the work eligible to advance.
4. The work is scheduled and continues at the right spot, then **checks the result**.

The last part is vital: being woken up **does not guarantee the operation succeeded**. It may have finished with an error, been cancelled, timed out, or require re-checking the condition because a wake-up signal does not mean the condition still holds.

### 4.3. Distinguishing Wall-Clock Time from CPU Time

A task may run on the CPU for 50 milliseconds, wait on the network for 3 seconds, then run another 20 milliseconds. Then:

- **CPU time** spent on the work is roughly 70 milliseconds.
- **Elapsed/wall-clock time** exceeds 3 seconds.

Numbers are illustrative only. If the system suspends a process for a long duration, external timers and other services' deadlines **keep advancing** even while application threads use zero CPU.

## 5. Pausing Inside an Application Runtime

Beyond OS thread scheduling, an application runtime may manage smaller work units: tasks, coroutines, fibers, continuations, or event loops. Specific organization depends on the runtime model and is not mandatory in every language or platform.

### 5.1. Cooperative Yielding

In **cooperative scheduling**, a task voluntarily yields at system-designed points: waiting on I/O, waiting on an event, yielding its turn, or awaiting another task's result.

```text
Task A: run part 1 → [wait for network result] ... → run part 2
                              |
                              v
               Runtime lets Task B execute
```

The runtime can save **logical continuation state**, such as the next resumption point and live task data. This saving differs from how the kernel saves registers during thread switches. An async task can pause without pausing the OS thread serving the runtime.

### 5.2. Async Waiting Does Not Automatically Mean "App Is Paused"

A task waiting on a network reply may be in a waiting state, yet **the event loop and other tasks keep running**. If a user clicks "Pause," the app needs an **explicit policy** deciding which tasks must not start or advance.

Conversely, if a CPU task runs too long without yielding in a cooperative model, it can starve other tasks from progressing. Proper yield points or work chunking are needed.

### 5.3. Internal Runtime Pauses

Some execution environments may require managed threads to **pause at safe points** for internal work such as garbage collection or runtime-structure updates. Some environments coordinate this way, others run concurrently or across multiple phases.

Such pauses are usually **not user-requested pauses**, and their occurrence does not mean the app permanently stopped. Nor should one assume every runtime has a "stop-the-world" mechanism.

## 6. Application-Level Pausing Is a Business Contract

Consider an app processing 10,000 files. The user clicks **Pause** after 2,000 files are done. "Pause succeeded" can be defined in several ways:

- Do not start new files, but let currently processing files finish.
- Stop at boundaries between data chunks of the current file.
- Attempt to cancel running operations and save intermediate state for later.
- Only stop updating the progress UI while background tasks continue.

These choices have **different behaviors**, so the app must choose and clearly publish its contract. Typically, an easy-to-design option is **cooperative pause at a safe point**.

### 6.1. State Machine for a Pausable/Resumable Job

An application model may include:

| State | Meaning | Common Valid Actions |
|---|---|---|
| **PENDING** | Job recorded but not started | Start, Cancel |
| **RUNNING** | Job permitted to make progress | RequestPause, Cancel, Fail, Complete |
| **PAUSING** | Pause command received, still wrapping up to reach safe point | Confirm paused or report unable to stop |
| **PAUSED** | Job progress halted per contract, resumable | Resume, Cancel |
| **RESUMING** | Verifying conditions and preparing to continue | Transition to RUNNING or report error |
| **COMPLETED** | Finished per success criteria | Usually not Resumed |
| **CANCELLED / FAILED** | Cancelled or failed | May require a new run or separate retry mechanism |

This is a **suggested state machine**, not a universal standard for every app. A system may need STOPPING, RETRYING, RECOVERING, or other custom states.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: Start
    RUNNING --> PAUSING: RequestPause
    PAUSING --> PAUSED: AllWorkersSafe
    PAUSING --> FAILED: PauseError
    PAUSED --> RESUMING: Resume
    RESUMING --> RUNNING: ReadyToContinue
    RESUMING --> FAILED: ResumeError
    RUNNING --> COMPLETED: Done
    RUNNING --> FAILED: Error
    RUNNING --> CANCELLED: Cancel
    PAUSED --> CANCELLED: Cancel
    PENDING --> CANCELLED: Cancel
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

The crucial distinction is **PAUSING is not yet PAUSED**. If there are 8 subtasks, a pause command just arrived, and 3 subtasks are still writing files, the system must not report "fully stopped" if the contract requires every subtask to reach a safe point.

### 6.2. Two Concepts to Separate: Request vs. Confirmation

A control API should distinguish:

- **Stop/pause requested:** recorded the intent to pause and will restrict starting new work.
- **Paused:** the conditions of the PAUSED state are actually met.

If a job has multiple workers, "paused" may only be announced once **every involved worker** has confirmed reaching a safe point. A worker counter or synchronization event can enforce that contract. Define what happens if a worker fails to respond or an I/O operation hangs.

## 7. Designing Safe Points and Resuming in the Right Spot

### 7.1. Safe Points in Chunked Work

A **safe point** is a position where work can pause without breaking committed invariants. For example, when processing records one by one, you can choose to stop **after the current record is fully persisted** and before claiming the next record.

```text
Receive pause request
        |
        v
Prevent starting new work items
        |
        v
Wait for running items to reach safe point
        |
        v
Save resumption position and confirm PAUSED
        |
        | resume command
        v
Re-check conditions, resources, deadlines
        |
        v
Continue unfinished work
```

A safe point is **not necessarily** a spot where the OS can save full CPU state. It is primarily a boundary defined by **application logic** ensuring data and resources are in an acceptable state.

### 7.2. Language-Neutral Pseudocode

The pseudocode below illustrates pausing unit-by-unit work. It describes a **behavioral contract**, not an existing cross-platform API:

```text
state = RUNNING
next_index = 0

worker():
    loop:
        lock(state_guard):
            while state != RUNNING:
                if state == CANCELLED or state == FAILED or state == COMPLETED:
                    return
                if state == PAUSING:
                    acknowledge_safe_point_once_for_current_pause_request()
                wait_for_state_change_releasing_lock_atomically()

            if next_index == total_items:
                maybe_mark_completed_when_all_workers_done()
                return

            item_index = claim_next_item_atomically()

        process_item_to_safe_boundary(item_index)
        record_completed_item(item_index)

request_pause():
    lock(state_guard):
        if state != RUNNING:
            return invalid_transition
        state = PAUSING
        prevent_new_work_claims()
        notify_workers()

    await_safe_point_acknowledgements()
    lock(state_guard):
        if still_valid_to_pause_and_all_workers_safe():
            state = PAUSED

request_resume():
    lock(state_guard):
        if state != PAUSED:
            return invalid_transition
        state = RESUMING

    validate_dependencies_and_timeouts()
    lock(state_guard):
        if can_continue():
            state = RUNNING
            notify_all_waiting_workers()
        else:
            state = FAILED
            notify_all_waiting_workers()
```

In real implementations, ensure marking, checking, and state transitions are **properly synchronized**, and workers cannot claim new items while transitioning to PAUSING. The pseudocode omits full tracking of busy workers, errors raised during PAUSING, or cleanup rules on cancellation.

### 7.3. Why Wait and Signal Properly?

Suppose a worker checks "can I run?", sees **PAUSED**, yet before it registers its wait, another thread switches state to **RUNNING** and sends a notification. If the worker then sleeps without re-checking the condition under a proper synchronization protocol, it can **miss the wake-up signal** (*lost wake-up*) and wait forever.

The conceptual solution is checking the condition and entering sleep using an **atomic coordination mechanism with a lock or suitable synchronization primitive**, and always re-checking the condition after waking. Never rely on an unsynchronized flag check followed by sleep.

Do not hold an **exclusive lock** throughout the entire PAUSED period if that lock blocks the control thread from changing state back to RUNNING. That could block the Resume command itself.

### 7.4. Work May Not Stop Immediately

A device write may be waiting on the system; an in-flight network request cannot always be aborted instantly; a heavy computation loop may go long stretches without checking pause flags. Thus the app contract must specify:

- **Acceptable latency** from request to pause confirmation.
- **Smallest stoppable unit**: per record, per batch, per file, or after each transaction.
- **Policy when safe point is not reached:** report error, continue bounded wait, or run a dedicated cancellation procedure.
- **When state is persisted:** before or after which operation, so resuming does not misprocess completed work.

## 8. What Is Retained During a Pause?

Outcomes depend on pause type. For a live process, memory and certain handles may remain; however, **the outside world does not pause with the process**.

| Component | When Simply Preempted / Live Process Suspended | When Cooperatively Paused at App Layer |
|---|---|---|
| **Execution location** | OS saves enough context for thread to run again | App/runtime manages work milestone and state needed to continue |
| **Heap and RAM data** | Usually remains while process is not terminated | Usually remains; may proactively trim buffers |
| **Synchronization locks** | Locks held by thread may stay held even while not running | Can pick safe point after releasing locks |
| **Files/sockets/handles** | May stay open; external resources or peers may change state | App decides whether to keep or close per contract |
| **In-flight I/O operations** | May keep progressing in kernel or externally depending on op/platform | Can wait to finish, cancel, or leave running per design |
| **Timeouts, deadlines, leases** | Can expire while process is not running | Must decide how to check, adjust, or re-acquire |
| **Durable state** | Not automatically updated just because process stopped | Can write checkpoints or intermediate results if designed |

**Resumability does not depend solely on intact memory.** A network peer may have closed the connection; a distributed lock may have expired; a file on external storage may have been modified; a message may have been processed by another system. On resume, the app must re-verify critical assumptions.

### 8.1. "Context Saved" Is Not "Durably Backed Up"

When the kernel switches thread contexts, data is kept in the **live operating state of the system**. If power is lost or the process is killed and memory reclaimed, resuming from the old instruction pointer cannot be assumed.

By contrast, a **durable checkpoint** is state data written where it can be read back after the old process disappears. Designing checkpoints requires specifying what is written, how it is written consistently, and how dependencies are restored.

## 9. Pause, Cancel, Stop, Resume, Restart, and Restore

These operations are often lumped under "stop," yet serve distinct purposes:

| Operation | Purpose | Can Resume Exact Old Context? |
|---|---|---|
| **Pause** | Temporarily halt progress under a defined contract | Possibly, if required state and conditions are retained |
| **Resume** | Allow progress to continue from retained state | Depends on prior state, deadlines, and valid resources |
| **Cancel** | Terminate a job and clean up per policy | Usually does not continue the same run; may create a new attempt |
| **Stop/Terminate** | End a process, service, or job | Does not by default retain execution context to resume |
| **Restart** | Start a fresh run from scratch or saved data | Not the same as continuing an intact live process |
| **Restore from checkpoint** | Recreate work from saved state data | Can resume remaining work if checkpoint/data suffice and remain compatible |
| **Restore VM snapshot** | Restore VM state per snapshot capabilities | Can restore much infrastructure state, yet consistency with external systems is not auto-guaranteed |

### 9.1. Resuming After Pause vs. Restarting Are Two Different Mechanisms

An app paused in RAM can continue using existing variables, threads, and structures. Once the process terminates, that RAM is no longer a recovery contract. To continue after a machine reboot, the app must persist **progress milestones and needed data to durable storage**, then rebuild suitable resources.

For example, a service reading a large file might store:

```text
job_id: JOB-1042
input_version: version-17
next_chunk: 125
completed_chunks: 0..124
output_location: storage/report-1042.tmp
checkpoint_version: 2
```

This is a conceptual data example only. On recovery, the app must verify matching input version, written contents, permissions, and ensure prior work is not unintentionally duplicated.

### 9.2. Consistent Checkpoints

Writing "processed 125 chunks" to durable storage is insufficient if chunk 125's result **was not actually persisted durably**. Conversely, if output was sent yet the checkpoint was not updated, rerunning from the old milestone can cause **duplicate processing**.

To mitigate this, systems typically need one or a combination of mechanisms:

- Write checkpoints **after confirmed completion** under the storage contract.
- Attach **job IDs / operation IDs** to detect duplicate processing.
- Design operations to be **idempotent**: repeating them does not corrupt results further.
- Use transactions or consistent commit protocols where supported.
- Validate data versions and handle cases where out-of-process state changed.

Therefore, "can we resume?" is often secondary to a deeper question: **resume from where, with what data, and what repetitions are permitted?**

## 10. What Risks Can Forced Suspension Cause?

Unlike cooperative pausing, suspending a thread/process externally can occur where the app has not cleaned up or reached a safe point.

### 10.1. Holding Locks and Causing Deadlock

Example:

```text
Thread A: acquire lock L → [modifying data] → will release lock L
                             ^
                             | suspended here

Thread B: needs lock L → waits for A to release lock
```

If only A is suspended while B waits on the lock A holds, B cannot advance. If the thread authorized to Resume A happens to wait on B or depend on that very lock, the system risks **deadlock**.

Even if an entire process is suspended, other processes or external services may still wait on an inter-process lock, connection, or lease owned by the suspended process. External suspension suits **short-term inspection or specialized control**, not as a default substitute for business-safe application pausing.

### 10.2. Half-Written Data

An app may be suspended after writing part of its data but before finishing a transaction or flushing. On Resume, results may still turn out fine **if related conditions remain valid**; however, another system might have observed partial data, expired a request, or altered state.

An app wanting to announce "safely paused" should define boundaries where data satisfies required consistency rather than halting a thread mid-operation arbitrarily.

### 10.3. Impact on Other Components

Suspending the application does not suspend the entire world. Meanwhile:

- Network peers may close sessions due to timeouts.
- Load balancers may mark the service unresponsive.
- Distributed locks/leases may expire.
- Scheduled tasks in other processes continue running.
- Queued messages may be redelivered under ack/timeout policies.
- System clocks and infrastructure quotas keep advancing per their own rules.

A Resume command only **lets code run again**; it does not resurrect closed network sessions or restore expired distributed lock ownership.

## 11. Time and Deadlines While a Program Pauses

Distinguish concepts that directly affect outcomes after resuming:

| Concept | Used For | Risk During Long Pause |
|---|---|---|
| **Elapsed time** | Measuring real wall-clock time passed | External view of job duration keeps rising |
| **CPU time** | Measuring CPU time spent executing | May barely rise while thread is not scheduled |
| **Timeout** | Wait-time limit for an operation | May expire while program is paused |
| **Deadline** | Latest time work is still accepted | After resume, results may already be overdue |
| **Lease/TTL** | Temporary ownership or lifetime of state/resource | Ownership may be revoked or granted elsewhere |
| **Timer** | Triggering action after an interval/at a timestamp | May come due; post-resume event delivery depends on runtime/OS |

### 11.1. Deadline Example

Suppose a program receives a **30-second** lease to process a job. After 10 seconds, the process is suspended for 40 seconds and then resumed. If the lease counts real time:

- Total elapsed time since acquisition has exceeded 30 seconds.
- The coordinator may have revoked the lease and handed the job to another process.
- The newly resumed program **must not assume it still owns processing rights**.

This is a common source of hard-to-reproduce bugs: code in RAM remains intact, yet **the contract with external systems changed**.

### 11.2. Which Clock Is Suitable?

Measuring durations and setting timeouts usually needs a time source unaffected by civil calendar adjustments, as supported by the platform. However, **monotonic clocks**, wall-clock time, CPU counters, and how time advances during machine sleep or VM suspension **are not identical across all operating systems**.

In cross-platform apps, use time APIs for their intended purpose, understand OS/runtime contracts, and test pause, sleep, system-clock shift, or VM state-change scenarios when relevant.

## 12. Pause Layers in OS, Containers, and Virtual Machines

### 12.1. OS Process Suspension

Some OSes support pausing processes/threads for administration or debugging. On many Unix-like systems, mechanisms like **SIGSTOP** and **SIGCONT** allow stopping/continuing processes per platform rules. Other platforms provide their own APIs or control models.

These examples **are not universal commands for all software**. When stopped, the process does not automatically execute app cleanup code to confirm "I reached a safe point." To pause a service with active transactions, consider application-layer coordination or service-management protocols.

### 12.2. Container "Paused" at Infrastructure Layer

Some container tools support freezing process groups using kernel mechanisms. Processes stop being scheduled, yet **the host kernel and external services keep running**. Resources, connections, or timers can be impacted if frozen long.

Container pause differs from sending a **business command** to an app to pause at a safe point. Nor does it automatically write a durable checkpoint to recreate the container after host power loss.

### 12.3. VM Suspend and Snapshots

At the virtualization layer, a hypervisor may support **suspending a VM**, and some systems allow saving VM state to resume later. Ability to save RAM, virtual CPU state, virtual devices, or disk contents depends on mode and product.

A **disk snapshot** records only supported storage state; it does not implicitly capture full CPU, RAM, and connection state. A **memory snapshot** can resume near a prior point, yet database consistency, in-flight I/O, and external systems must still be evaluated.

A VM restored from an old snapshot does not rewind wall-clock time, already-sent messages, external service states, or external storage data back to the same moment.

### 12.4. Comparing by Goal

| Goal | Mechanism to Consider | Key Limitations |
|---|---|---|
| Pause a thread for debugger inspection | Debugger/OS suspend | May hold locks, alter timing, and affect other threads |
| Halt job processing then Resume | App-layer cooperative pause | Requires safe points and saved progress milestones |
| Pause container process group | Container platform pause/freeze | Does not pause external peers; creates no durable checkpoint |
| Suspend entire VM | Hypervisor suspend | Device, network, time, and recovery depend on product |
| Recover after lost process/machine | Durable checkpoint or saved state | Must handle compatibility and consistency with external systems |

Avoid choosing a mechanism just because it shares the name "pause" when the real expectation is **preserving business progress safely** or **recovering from crashes**.

## 13. Observing and Diagnosing Runtime State

When a service "freezes," do not jump to assuming deadlock or runtime bugs. Observe **state at the right layer**.

| Symptom | Possibilities to Separate | Investigation Direction |
|---|---|---|
| Low CPU, no new output | Waiting on I/O, waiting on lock, app PAUSED, idle, suspended | Thread states, state-transition logs, work queues, I/O |
| High CPU, no new output | Busy-wait loop, heavy compute, error loop, contention | Per-thread/task CPU, instruction location, completed work rate |
| Pause slow to confirm | Worker not at safe point, hung I/O, missing signal, failed worker | Confirmed worker count, in-flight operations, timeouts |
| Resume fails to continue | Wait condition unmet, lost wake-up, invalid state, lock unreleased | State transition logs, sync waits, lock owner |
| Lost connection after resume | Timeout, peer closed, expired lease, network changed | Socket state, deadlines, re-verify session/lease |
| Duplicate work after resume | Inconsistent checkpoint vs. result, job redelivered | Operation IDs, result commit logs, idempotency mechanisms |
| One suspended thread stalls whole process | Thread holds lock or resource needed by others | Lock ownership chains, dependencies between threads and Resume controller |

### 13.1. Published State Must Reflect Reality

An admin dashboard showing "Paused" as soon as **a request is received** misleads operators if workers are still running. Separate two fields:

- **Desired state:** user requested PAUSED.
- **Actual state:** RUNNING, PAUSING, or PAUSED as confirmed by participating components.

In distributed systems, desired and actual states can diverge temporarily; never assume toggling one field halts all workers instantaneously.

### 13.2. Useful Metrics

Depending on architecture, track:

- Count of jobs RUNNING, PAUSING, PAUSED and time spent in each state.
- Duration from Pause request to confirmation.
- Workers busy, at safe point, unresponsive.
- Transactions/I/O/handles still open while job state is PAUSED.
- Resume failures due to expired timeouts, leases, or invalid dependencies.
- Durably committed progress vs. RAM-only progress.

Metrics help form hypotheses, yet must be interpreted alongside the runtime, OS, and application contracts.

## 14. Illustrative Scenario: Pausing a Data-Processing Job

Suppose a service has four workers; each pulls a data chunk, transforms it, and writes results to storage. An administrator wants to pause to update configuration.

### 14.1. How Stopping Wrongly Causes Errors

The administrator forcibly suspends the entire process just as a worker acquires a lock and is mid-write. An external service awaits the write result; after a while, the processing lease expires. Upon resume, the worker keeps its RAM state while job ownership now belongs elsewhere. Without checks, both may write the same result.

The weakness is not CPU context saving itself; the issue lies in **out-of-process state consistency** and **job ownership**.

### 14.2. Coordinated Stopping

A suitable protocol may be:

1. Set desired state to **PAUSING** and stop dispatching new items.
2. Let workers finish claimed units or reach a defined safe pause boundary.
3. Record completed results and resumption point per storage contract; release or handle leases, locks, and connections as designed.
4. Confirm **PAUSED** only when all committed conditions hold.
5. Update configuration within allowed scope and record the new config version.
6. On Resume, verify data version, ownership, config, and resources; restart unfinished items or continue from the exact milestone.

```mermaid
flowchart TD
    A["RUNNING: claiming and processing chunks"] --> B["Receive PAUSE request"]
    B --> C["PAUSING: stop dispatching new work"]
    C --> D{"All workers at safe point?"}
    D -- "Not yet" --> E["Monitor / bounded wait"]
    E --> D
    D -- "Yes" --> F["Persist milestone / confirm consistent state"]
    F --> G["PAUSED"]
    G --> H["RESUME request"]
    H --> I{"Data, lease, resources still valid?"}
    I -- "Yes" --> J["RUNNING: continue remaining work"]
    I -- "No" --> K["Controlled recovery / retry or report error"]
```

**Note:** the wait loop in the diagram must have an expiration and error-handling policy, not an infinite loop. The system must also handle a worker failing or cancelling before sending confirmation.

### 14.3. Comprehension Questions

**Question 1.** A job is in PAUSED state yet keeps network connections open. Is that abnormal?

Not necessarily. A Pause contract may permit keeping connections, though timeouts, occupied resources, and post-Resume usability must be considered.

**Question 2.** A task is waiting on an async I/O call. Can we say the entire application paused?

No. The runtime can keep serving other tasks while this task waits for its result.

**Question 3.** A process stops for 2 minutes and resumes at the exact old instruction pointer. Are access tokens or leases guaranteed still valid?

No. External permissions and deadlines may have changed; verify or renew per system contract.

**Question 4.** A program terminates and starts fresh, using a checkpoint saved on disk. Is this Resuming an old process?

No. This is **recovering/restarting work from saved state**, distinct from continuing a live process context.

**Question 5.** Why avoid holding the control lock throughout PAUSED?

Because the thread or task needing to flip state back to RUNNING may have to acquire that same lock, causing deadlock or preventing workers from waking.

## 15. Misconceptions to Avoid

| Misconception | More Accurate Understanding |
|---|---|
| "App uses no CPU means it is paused." | It may be waiting on I/O, waiting on locks, idle, or waiting to be scheduled. |
| "Ready means running." | Ready means eligible to run; Running means currently executing on CPU at observation time. |
| "Being preempted means an error occurred." | Preemption is normal OS scheduler behavior. |
| "Async pause stops the whole process." | One task can yield while other tasks keep advancing. |
| "Pause command received means all workers stopped." | Distinguish PAUSING requested from PAUSED confirmed per contract. |
| "Suspending a process auto-cleans and closes resources." | Forced suspension does not automatically run application cleanup logic. |
| "Resume continues with everything outside intact." | Timeouts, leases, connections, and peer service states can change. |
| "Kernel saving context means power-loss backup exists." | Context switching differs from durable checkpointing. |
| "VM suspend, container pause, and app pause are identical." | They operate at different control layers with different states and risks. |
| "Having checkpoints prevents duplicate processing." | Checkpoints must align with committed results, plus idempotency/transactions where needed. |

## 16. Summary and Application

When hearing "the program is paused," first ask **which unit stopped**: thread, task, process, container, or VM? Next ask **who controls it**: OS scheduler, runtime, app code, or infrastructure? Finally identify **conditions to continue** and whether retained state remains valid in the external world.

Common mechanisms fall into three groups:

1. **Temporary execution halt:** thread loses CPU turn, is suspended, or waits on a condition; the system saves enough suitable context to run it again.
2. **Intentional progress pause:** app coordinates workers at safe points, confirms PAUSED, and resumes via a designed state machine.
3. **Recovery after old run ends:** checkpoints, snapshots, or durable state rebuild operations, yet must resolve consistency with external resources and systems.

In **RUNTIME_FUNDAMENTALS**, the core takeaway is: **pausing execution does not pause all changes in the system**. A reliable lifecycle design requires clearly understanding **what state is kept, what state can expire, who may mutate state, and what must be re-verified before continuing**. These principles apply to programs and software in general, independent of programming language.