# Distinguishing Normal Termination, Failure, and External Termination

## 1. In What Ways Does a Program End?

A program does not merely have "running" or "closed" states. When an execution lifecycle reaches its end, one must know whether **the program finished its intended work, stopped itself due to an error, or was told to stop by an external component**. The three situations can leave very different traces, data states, and cleanup completeness.

This lesson belongs to the **Program Lifecycle** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language**. Within this module's scope, runtime refers to mechanisms supporting the execution of programs and software in general, not tied to any specific programming language. The runtime may initialize running state, coordinate work, propagate errors, and run part of the termination sequence; the OS, firmware, supervisor, or hardware also participates in lifecycle management depending on the environment.

Three outcomes to distinguish:

- **Normal termination:** the program completes its workflow or proactively exits along a designed path.
- **Failure termination (failure/crash):** the program cannot continue as intended due to errors in processing, data, resources, or execution state.
- **External termination:** an agent outside the program's normal control flow requests or forces it to stop—such as an operator, parent process, supervisor, operating system, or power loss.

These three labels describe **causes and termination mechanisms**, and are not always mutually exclusive categories. For example, a program hits a fatal error causing the OS to kill the process; the cause is an internal failure, while the termination mechanism is executed externally. Both angles should be recorded when analyzing incidents.

After this lesson, learners can read termination status and traces, distinguish graceful stop requests from forced termination, explain which cleanup can be guaranteed, and design software resilient to errors or mid-run interruption.

## 2. Concepts to Separate

| Concept | Meaning |
| --- | --- |
| **Program** | Software/code prepared to perform a function. It may not be running yet. |
| **Process** | An entity managed by the OS when a program runs in a process-based model. |
| **Thread** | An execution flow inside a process; a process may have one or more threads. |
| **Runtime** | Mechanisms supporting execution and software lifecycle management per the environment's model. |
| **Termination request** | Notification or request for a component to stop gracefully. Receiving a request does not mean it has already terminated. |
| **Termination** | The execution entity ceases to operate; resources under its management are handled per platform mechanisms. |
| **Exit status/code** | Outcome information returned by the program or environment upon termination, if supported by the model. |
| **Termination reason** | Cause or agent leading to the outcome: completion, error, stop request, resource exhaustion, power loss... |

**Terminating one thread does not necessarily terminate the whole process.** A worker can stop after finishing a task while other threads continue. Conversely, when a process is killed, threads inside that process usually cannot continue executing either. On bare-metal embedded systems, there may be no separate process concept as on multitasking computers; firmware may run continuously until reset or power loss.

Thus, when saying "the program stopped," clarify **whether you mean a function/task, thread, process, service, or the entire device**.

## 3. General Lifecycle from Launch to Termination

A process or execution component typically goes through stages: created, initialized, active, receiving stop request (if any), cleanup, and termination. Failures or forced kills can bypass some stages.

~~~mermaid
stateDiagram-v2
    [*] --> Created: create execution entity
    Created --> Initializing: begin initialization
    Initializing --> Running: ready to operate
    Initializing --> Failed: initialization error
    Running --> ShutdownRequested: stop requested
    ShutdownRequested --> CleaningUp: graceful stop accepted
    CleaningUp --> Terminated: cleanup completed
    Running --> CleaningUp: normal completion
    Running --> Failed: fatal error
    Initializing --> ExternallyStopped: stopped externally
    Running --> ExternallyStopped: forcibly stopped
    ShutdownRequested --> ExternallyStopped: graceful stop deadline expired
    Failed --> Terminated: record result and reclaim
    ExternallyStopped --> Terminated: platform reclaims entity
    Terminated --> [*]
~~~

The diagram depicts conceptual states. A specific platform may not expose all states or may use different names. **Created, Initializing, Running** describe startup and operation; **CleaningUp** is the window for wrapping up termination; **Terminated** is the final state.

Importantly, **stop requested differs from terminated**. During shutdown, the program can stop taking new work, finish active work, save state, and release resources. If an external actor cannot wait any longer, it may escalate to forced termination.

## 4. Normal Termination: Completing Along the Intended Path

### 4.1. When Is It Considered Normal?

Normal termination typically occurs when:

- The program completes its primary task and has no remaining work keeping the process alive.
- The user chooses to exit and the program handles the valid exit request.
- A service is asked to shut down gracefully and finishes its shutdown sequence.
- A standalone task completes, returns results to the caller, and exits.

For instance, a file-conversion tool reads input, validates data, writes the output file, confirms write completion, and returns a success exit code. A server service may not exit after each request; it keeps taking requests until a shutdown directive arrives.

### 4.2. Graceful Shutdown Procedure

A controlled termination sequence typically includes:

1. **Stop accepting new work:** stop taking new requests or tasks if shutting down a service.
2. **Handle in-flight work:** finish, persist resumable state, or reject/cancel per policy.
3. **Close resources:** finish writing data, close files, connections, sessions, or device resources.
4. **Record outcomes:** save necessary logs, completion state, and exit code if supported.
5. **Return control:** end the main thread/task so the runtime and platform complete reclamation.

~~~mermaid
flowchart TD
    A["Work finished or exit requested"]
    B["Stop accepting new work"]
    C["Complete / save / cancel running work per policy"]
    D["Close resources and record state"]
    E["Return exit status"]
    F["Runtime / OS reclaims remaining resources"]
    A --> B --> C --> D --> E --> F
~~~

Not every program needs every step. A small tool may have no queue or service to close; a transactional system may require a much more complex shutdown sequence.

### 4.3. Exit Codes and What Success Means

In many process environments, a program returns an **exit code/status** to the caller or supervisor. A common convention is `0` indicating success and non-zero indicating some form of failure. However, exact meanings depend on the application and platform; some systems also distinguish signal terminations, exceptions, or custom status codes.

An exit code is only **one outcome signal**, not complete proof that all data was durably persisted or all side effects finished. A program might return success after merely placing work onto a queue while background work has not finished yet. The program's contract must specify whether "success" means request accepted, processing completed, or durably stored.

## 5. Failure Termination: Program Cannot Continue Properly

### 5.1. Common Sources of Failure

Failures can originate across multiple layers:

| Source | Examples | Observable Signs |
| --- | --- | --- |
| **Application logic** | Invalid data, unprocessable business state, unmet mandatory condition. | Error response, business logs, application status codes. |
| **Execution fault** | Invalid memory access, protection violation, fatal runtime error, failed assertion. | Exception/fault, stack trace, system error code, or crash dump if present. |
| **Resources** | Memory allocation failure, exhausted system resources, exceeded quota. | Allocation error, out-of-resource notice, process killed by system. |
| **External dependencies** | Data service unavailable, I/O device failure, invalid config or certificate. | Timeouts, connection errors, device errors, failed replies. |
| **Infrastructure/device** | Kernel or driver fatal fault, hardware error, firmware detects unrecoverable state. | System events, reset, device logs, or diagnostic traces. |

Not every error must terminate the program. An app can catch a per-request error, return a failure message, and keep serving other requests. Only when an error makes safe continuation impossible or policy mandates stopping does the execution entity terminate.

### 5.2. Handled Errors vs. Unrecoverable Errors

Distinguish:

- **Handled local error:** one operation fails, yet the program switches to a fallback, retries boundedly, or returns an error to the caller.
- **Task error:** one task fails, yet the process/worker or service can continue processing other tasks.
- **Fatal process error:** execution state is no longer trustworthy, or an unhandled fault leads the runtime/OS to kill the process.
- **System/device fault:** impact exceeds one process, such as kernel panic, device reset, or power loss.

For example, if one input file is invalid, a converter tool can report an error for that file and continue with the next. If critical process memory is corrupted, continuing can corrupt data or pose hazards; the platform may terminate the process.

### 5.3. Failure Termination Traces

When available, the system records:

- Error type and diagnostic message.
- Origin location: component, thread, task, or processing step.
- Exit code, exception, signal, or platform error code.
- Stack trace, dump, or memory state if configured.
- Correlation ID linking the error to the originating request/task.

These traces aid root-cause analysis, yet not every platform generates dumps or retains full logs. Severe faults can prevent log buffers from flushing to storage; hence **never rely solely on a single final message to deduce the entire sequence**.

## 6. External Termination: Someone or Something Demands a Stop

### 6.1. Agents That Can Request Termination

An execution entity may be stopped by:

- User closing the app or selecting quit.
- Parent process or management tool terminating a child process.
- Service supervisor requesting stop to upgrade or replace a version.
- Administrator killing the process.
- OS terminating the process for exceeding resource limits, policies, or system conditions.
- Orchestration platform reclaiming the runtime environment or VM/container.
- Watchdog, firmware, or hardware triggering reset.
- Power loss, power cut, or abrupt device disconnect.

Not all agents stop programs the same way. Some send a **handleable shutdown request**, some send termination signals, some invoke forced kills, and power loss leaves software zero chance to execute any cleanup code.

### 6.2. Graceful Stop vs. Forced Stop

| Stop Method | Expected Behavior | Cleanup Guarantee |
| --- | --- | --- |
| **Graceful shutdown request** | Program receives notice, stops taking new work, handles active work, and closes resources within timeout. | Gets a chance to run cleanup, yet can still fail or time out. |
| **Forced termination** | Platform halts the execution entity without waiting for it to finish its sequence. | No guarantee app/runtime handlers, callbacks, or cleanup steps run. |
| **Power loss / hardware reset** | CPU stops executing or reboots per device mechanics. | No guarantee app code saves state or closes resources. |

A common scenario:

~~~mermaid
sequenceDiagram
    participant M as Manager / operator
    participant P as Program
    participant O as OS / platform
    M->>P: Request graceful shutdown
    P->>P: Stop accepting new work
    P->>P: Finish or save in-flight work
    P->>O: Return termination status
    O-->>M: Confirm entity terminated
    Note over M,O: If timeout expires, manager may issue forced kill
~~~

The diagram shows a successful graceful shutdown. If the program does not respond, the manager may escalate to forced termination per policy. **Never assume a stop request is always received by the program**, especially if the process is hung, memory-corrupted, or starved of CPU.

### 6.3. Stopped Externally Does Not Mean Internal Bug

A healthy program may be closed by user request; that is not necessarily an error. Conversely, the OS may kill a process for violating resource limits even though application code never explicitly called exit. An external agent may be the **mechanism executing the stop**, while the root cause is an internal bug or overload.

When reporting, record separately:

1. **Agent/mechanism:** who sent the request or which mechanism executed termination?
2. **Reason:** completion, user request, upgrade, resource exhaustion, hang, fatal error, or power loss?
3. **Method:** graceful, forced, crash, reset, or power loss?
4. **Outcome:** exit status, signal, error code, final state, or missing data due to abrupt stop.

## 7. Resource Cleanup: What Is Guaranteed?

This is a critical practical distinction. On normal termination, the program gets to close resources in proper order. On failure or forced stop, part of cleanup may never execute.

| Resource/State Type | Controlled Normal Termination | Failure or Forced Termination |
| --- | --- | --- |
| **Process-private memory** | Runtime/OS can free when entity exits. | OS typically reclaims process memory pages on cleanup; app code does not need to free individual pages manually. |
| **OS handles/descriptors** | Program can close explicitly to signal completion and handle errors. | OS typically reclaims process handles/descriptors, yet app-level close logic is not guaranteed to run. |
| **Write buffers** | Can flush and verify per API before exit. | Buffered data may be lost; calling write does not guarantee durable storage. |
| **Locks or leases** | Can release orderly. | OS-scoped locks may be reclaimed; external logic locks/leases may persist until timeout or separate cleanup. |
| **Remote transactions/data** | Can commit/roll back per protocol. | Process exit does not undo changes already sent to another system. |
| **Device resources** | Can send stop/safe-state commands to device. | Device may remain in prior state absent an independent watchdog or safety mechanism. |
| **Final logs and reports** | Chance to flush/write termination status. | Final logs may be missing or partially written. |

### 7.1. OS Resource Reclamation Does Not Equal Business Cleanup

When a process ends, the OS normally reclaims resources **it manages and binds to the process**, such as private memory, handles, or sockets. That does not handle resources in external systems.

For example, an app sends an order-creation request to a remote service. The service saves the order, yet the app is killed before receiving the reply. The app process exiting does not delete the saved order. If the app restarts and resends the request, the system needs duplicate detection or state querying before acting again.

### 7.2. Not Every Cleanup Routine Runs

Mechanisms like `finally`, destructors, finalizers, exit callbacks, or shutdown hooks help on normal paths or errors still within runtime control. However, **never treat them as guaranteed during forced kills, fatal crashes, resets, or power loss**.

Safe design requires recovering from interrupted states: atomic writes where needed, transactions, checkpoints, lease-expiration detection, and checking actual state upon restart.

## 8. Exit Codes, Signals, and Termination Traces

### 8.1. Exit Codes Do Not Tell the Whole Story

In process environments, exit status is usually a small value returned when a program ends. Callers or supervisors use it to decide whether to record success, retry, or alert. Still:

- A non-zero code can represent bad input, operational failure, stop requests, or various app states.
- Some systems distinguish a process returning its own exit code from being terminated by a signal or exception.
- A manager may map many different causes to the same coarse status.
- On power loss or reset, no exit status may exist to read.

Therefore, combine exit codes with logs, supervisor records, OS events, task states, and durable storage.

### 8.2. Termination Signals or Notifications

Some OSes provide **signals** or control messages telling a process to stop, reload config, or handle system events. Some signals can be caught and handled by the program; others cannot be caught that way or terminate the process immediately. Names, semantics, and behavior depend on the OS.

Never elevate a specific signal name or exit code into a universal rule across all platforms. Consult documentation for the specific OS and supervision tools in use.

### 8.3. Evidence to Collect

A useful termination report should include:

| Field | Question Answered |
| --- | --- |
| Entity and version | Which program/process/task ended? |
| Timestamps | When did it start, receive stop request, and terminate? |
| Agent | User, parent process, OS, supervisor, watchdog, or power? |
| Reason | Completion, error, resource exhaustion, upgrade, timeout, or unknown? |
| Method | Graceful, forced, crash, reset, or power loss? |
| Exit status/reason | Any exit code, signal, error code, or final state? |
| In-flight work | Any running tasks, unconfirmed transactions, or unflushed data? |
| Traces | Logs, stack traces, crash dumps, OS events, device state. |

If evidence is insufficient, record **"cause undetermined"** rather than guessing solely from the process disappearing.

## 9. Services and Supervisors: One Exit Can Trigger a Restart

A program running as a service may be managed by a supervisor, service manager, or orchestrator. The manager can watch the process, detect exit, and decide whether to restart, hold an error state, or shift traffic to another instance.

~~~mermaid
flowchart TD
    A["Supervisor launches service"]
    B["Service running"]
    C{"Service exited"}
    D["Record exit status / reason"]
    E{"Recovery policy"}
    F["Restart"]
    G["Hold error state / await intervention"]
    H["Mark intentional completion"]
    A --> B --> C --> D --> E
    E -->|"Recoverable failure"| F --> B
    E -->|"Retry limit exceeded"| G
    E -->|"Planned stop"| H
~~~

**Automatic restarting** does not turn the previous exit into a normal termination. If a service repeatedly crashes and restarts, that may be a crash loop. Supervisors must rate-limit retries, record history, and potentially apply increasing backoff intervals to avoid adding load.

When deploying a new version, orchestrators often ask the old version to stop gracefully, wait up to a deadline, then force-kill if needed. A highly available system may run old and new versions side by side during transition. This imposes requirements on data compatibility, shared state, and handling in-flight requests.

## 10. Lifecycle in Embedded and Device Environments

Not all software runs as processes on a multitasking OS. Embedded device firmware can run continuously, be interrupt-driven, run under an RTOS, or reboot with the device.

| Situation | Possible Termination Behavior | Notes |
| --- | --- | --- |
| **App on OS-equipped device** | Process exits, faults, or is stopped by OS/supervisor. | May have exit status and system logs like general computers. |
| **Task on RTOS** | A task completes, deletes itself, or is stopped by scheduler/firmware per platform API. | One task ending does not necessarily stop all firmware. |
| **Bare-metal firmware** | Main loop halts, enters safe state, resets, or watchdog reboots device. | May lack processes/exit codes; hardware state requires separate consideration. |
| **Power loss** | CPU stops executing; on power return, device boots via reset/boot mechanism. | Cleanup code does not run; unsaved data may be lost or corrupted unless storage resists power loss. |

### 10.1. Watchdogs and Safe States

A watchdog monitors system progress or liveness heartbeats. If the program stops responding per configured rules, the watchdog can trigger a reset or recovery action. This acts outside the application's normal control flow.

In control devices, resetting alone may not be safe enough. Design must specify what actuators do when firmware stops: cut power, hold last state, move to a safe value, or defer to an independent controller. This decision depends on specific hardware and product safety requirements.

### 10.2. Rebooting Is Not Data Recovery

After reset, the program restarts, yet RAM data is gone. To resume work, the device must persist critical state to suitable storage, check integrity at boot, and run a recovery routine. Writes to flash or non-volatile memory can still be interrupted mid-way; atomic records, versioning, or recovery mechanisms are needed.

## 11. Designing Software That Can Stop and Restart Safely

Not every error or external stop can be prevented. The practical goal is **minimizing loss and bringing the system back to a consistent state after the execution entity ends**.

### 11.1. Designing the Shutdown Flow

- Provide a clear point for receiving stop requests.
- Stop taking new work before closing resources.
- Define policy for active work: finish, checkpoint, requeue, or cancel.
- Set a shutdown deadline so the supervisor does not wait indefinitely.
- Close resources in dependency order; record termination status when possible.
- Allow shutdown to be triggered multiple times without corrupting state (idempotent shutdown to an appropriate degree).

### 11.2. Designing Recoverability

- Persist critical data using transactions or atomic operations where supported.
- Use checkpoints or journals to identify how far work progressed.
- Attach request identifiers to prevent duplicate side effects on retry.
- Implement timeouts and detection for abandoned tasks/leases.
- On restart, inspect actual state instead of assuming the previous run exited cleanly.
- Write logs durably if records must survive crashes.

### 11.3. Example: Writing a Report

A program generating a large report could write directly to the destination file. If stopped mid-write, the final file might contain only partial content. A more interruption-tolerant design writes to a temporary file, verifies completion, and replaces the destination name using an appropriate filesystem operation. This reduces the risk of users seeing incomplete final files; ultimate guarantees depend on the storage system's atomicity and durability.

For remote services, instead of holding results only in RAM, the program can save task status and results to durable storage before reporting completion. On restart, it can resume or confirm the task finished. Design must pinpoint the commit point to prevent duplicate processing.

## 12. Distinguishing Cases Through Examples

| Scenario | Primary Classification | Why? |
| --- | --- | --- |
| Tool processes all files, writes output, and returns success status. | Normal termination. | Intended work completed and program exited proactively along a valid path. |
| App hits fatal memory-access fault and is stopped. | Failure termination. | Execution state cannot continue properly; OS/runtime may carry out termination. |
| User chooses quit, app saves data and closes. | Normal termination by external request. | Request came from user, yet program completed its graceful stop sequence. |
| Administrator kills a hung process. | External termination. | Process did not complete requested shutdown before being stopped. |
| OS kills process for exceeding memory limit. | Terminated by OS; resource-related cause. | Must record both executing agent and root cause. |
| Device loses power abruptly while writing data. | Stopped by power/hardware event. | No guaranteed opportunity for app to run cleanup code. |
| Service proactively returns an error for one request yet keeps serving others. | Task/request error, not process termination. | One failed job does not equal whole-program termination. |
| Worker finishes task and exits while other workers keep running. | Task/worker termination. | Termination scope is narrower than the process or whole service. |

## 13. Diagnosing When a Program Disappears or Self-Restarts

When a process is no longer present, do not assume a crash immediately. Check sequentially:

1. **Was a stop request recorded?** Did a user, deployment tool, or supervisor request shutdown?
2. **Did the program manage to run cleanup?** Are there logs like "shutdown started," "shutdown complete," or equivalent status?
3. **Is there an exit result?** What did exit status, signal, exception, error code, or system logs record?
4. **Are there signs of resource exhaustion?** Memory, quota, CPU limits, storage space, or device resources.
5. **Is there unfinished work/transactions?** Queues, transactions, temp files, device states, or remote data.
6. **Who restarted it?** Supervisor, OS, watchdog, or operator? Does retry policy have bounds?

A chronological event table helps piece traces together:

~~~text
10:00:00  Process started
10:02:14  Graceful stop request received
10:02:14  Stopped accepting new work
10:02:16  2 tasks still processing
10:02:20  One task finished, one task timed out
10:02:24  Manager issued forced termination
10:02:24  Process terminated; no cleanup-complete log
10:02:28  Supervisor launched new version
~~~

This is illustrative data. In real incidents, use actual timestamps and logs; absence of a "cleanup complete" line is only a clue, not standalone proof of the exact cause.

## 14. Self-Check Scenarios

**Scenario A — Quit Request.** User clicks close, app saves document, closes connections, and exits cleanly. Is this forced termination because the stop actor was external? **No.** The request source is external, yet the program executed graceful shutdown and terminated cleanly.

**Scenario B — Supervisor Timeout.** A service receives a shutdown request yet does not respond; supervisor force-kills it. Can we assume all cleanup callbacks ran? **No.** Forced termination does not guarantee the program had a chance to run cleanup steps.

**Scenario C — One Request Fails.** An API returns an error for invalid input while the process keeps serving other requests. Did the program terminate due to failure? **No.** The request/task failed; the program entity keeps running.

**Scenario D — Exit Code 0.** A process returns code `0` after placing a job into a queue. Has the background job finished? **Cannot be concluded.** Code `0` may only represent successful intake per the program's contract.

**Scenario E — OS Kills Due to Out-of-Memory.** Is this an app error or external stop? **Both dimensions must be recorded.** Termination was executed by the OS; the cause may relate to app memory usage, environment limits, or system-wide memory pressure.

**Scenario F — Power Loss.** Firmware is writing data when the device loses power. Can we expect the exit function to run and close the file? **No.** Power loss gives application code no chance to run; data must be protected by interruption-tolerant storage design.

## 15. Key Takeaways

**Normal termination** means the execution entity reached its end along a designed path. **Failure termination** occurs when an error prevents proper continuation or policy demands stopping. **External termination** describes an external actor or mechanism requesting/forcing the entity to stop. A single incident can involve both a failure cause and an OS termination mechanism.

Always separate **stop request, cleanup window, actual termination time, exit status, and root cause**. Reclaiming OS-managed resources does not mean business data or remote side effects were undone. A robust runtime or application must handle both normal termination and unexpected interruption so that upon restart, state can be determined and recovered safely.