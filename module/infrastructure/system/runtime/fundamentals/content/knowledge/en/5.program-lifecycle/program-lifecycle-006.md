# The Main Loop and Conditions for Sustaining a Program

A program may start up successfully, yet it can only accomplish work while it keeps receiving inputs, updating state, managing resources, and knowing when to wait or terminate. The part organizing those recurring activities is commonly called the **main loop**. In event-driven software, it can appear as an **event loop**, a queue-polling loop, or a runtime's dispatch mechanism.

To understand the main loop, two questions must be answered: **what does the program do on each iteration?** and **what conditions allow the program to continue operating properly?** This lesson belongs to the **Program Lifecycle** chapter of **RUNTIME_FUNDAMENTALS**. Runtime in this lesson refers to the runtime of programs and software in general, not tied to any single programming language.

## 1. What Is the Main Loop?

The **main loop** is the mechanism organizing repeated coordination and processing steps while a program still has work to serve. One iteration may include:

1. Checking control state: is there a request to stop, cancel, or switch modes?
2. Receiving an event, request, task, or piece of data to process.
3. Validating inputs and execution preconditions.
4. Executing work and updating state.
5. Recording results, releasing temporary resources, and signaling related components.
6. Deciding whether to continue processing, wait for more work, transition to another phase, or terminate.

In a simple program, this loop may be an explicit loop statement in code. In complex software, the runtime, libraries, or host program may coordinate it via schedulers, callbacks, event queues, I/O dispatchers, or multiple execution threads. Hence, **the main loop is a coordination role in the lifecycle**, not necessarily a single loop statement.

Generalized example:

```text
Initialize program
    |
    v
While no termination condition:
    check control requests
    receive work or wait for event
    validate work
    process and update state
    publish result / release temporary resources
Controlled termination
```

The main loop does not invent business goals itself. It maintains the coordination rhythm so program logic has opportunities to perform work when conditions fit.

## 2. Where Does the Main Loop Fit in the Program Lifecycle?

A typical lifecycle can be divided into stages:

| Stage | Key Activities | Common Transition Conditions |
| --- | --- | --- |
| **Create and load** | System creates execution context, loads code and required components | Ready to begin initialization |
| **Initialize** | Read config, build data structures, open resources, connect dependencies | Mandatory components ready |
| **Ready** | Advertise capacity to accept work | Permitted by orchestrator or user to operate |
| **Active** | Repeatedly accept work, process, wait, update state | Stop request, completion, critical error, or mode-switch condition |
| **Stop accepting / draining** | Stop accepting new work; complete or cancel in-flight work per policy | Running work finished or deadline expired |
| **Cleanup and terminate** | Close resources, save needed state, report final result | Program-owned resources handled |

This is a general model. A run-once program that exits may not have an extended "ready" stage. A background service may stay active for days. A scheduled job may terminate after each run and be restarted by an external scheduler on the next cycle.

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Initializing
    Initializing --> Ready: Mandatory components ready
    Initializing --> Stopping: Initialization failed
    Ready --> Running: Begin accepting work
    Running --> Running: Accept and process next iteration
    Running --> Draining: Stop request / completion
    Draining --> Stopping: Completed or deadline expired
    Stopping --> Terminated: Cleanup complete
    Terminated --> [*]
```

Not every program explicitly models all of the states above. What matters is distinguishing **initializing**, **eligible to serve**, **processing**, **stopping**, and **terminated**. These prevent equating any "process still exists" state with "program operating normally."

## 3. What Conditions Must One Processing Iteration Maintain?

### 3.1. Having Work or a Valid Wait Condition

The loop must know when there is work to do and when to wait. Work can come from:

- Users or devices sending requests.
- Data read from files, networks, or input streams.
- Internal work queues or message queues.
- Timers generating time-driven tasks.
- Another component signaling that state changed.

When there is no work, the program can:

- Wait for an event or notification from the OS/runtime.
- Sleep for an interval and check again.
- Wait until the next scheduled execution time.
- Exit if it is a bounded processing program and input is exhausted.

**Having no work to process does not mean the program is broken.** A service waiting for requests can be completely healthy. The issue lies in whether waiting uses the right mechanism: waiting indefinitely without reacting to stop requests, or checking too frequently and wasting CPU, can both be design flaws.

### 3.2. Consistent State

Each iteration may read or mutate state in memory, databases, files, or external services. The program must determine:

- Which state is the authoritative source of truth.
- When a change is considered complete.
- What happens if an error occurs mid-way.
- Whether a job can be retried, and whether retrying causes duplicate side effects.
- Which parts of state must be protected when multiple tasks access them concurrently.

For example, when processing an order, deducting inventory and recording the order must follow a consistency rule. If the loop marks a request "complete" before persisting data successfully, the program can report false results. Commit boundaries, compensation mechanisms, or recovery methods must be defined according to the storage system.

### 3.3. Sufficient Resources and Access Permissions

An iteration can only progress if the execution environment meets requirements. Conditions may include:

- Memory remains within limits; queues and buffers do not grow unboundedly.
- CPU has execution time; tasks are not starved for long periods.
- Required files, sockets, devices, and handles are accessible.
- User permissions and protection policies allow the operation.
- Dependent services can respond, or fallback handling exists when temporarily unavailable.
- Timeouts, throughput, and queue capacity suit actual load.

Not every condition must hold at all times. A network connection can drop temporarily as long as the program knows how to wait, retry, or report errors per contract. It is crucial to distinguish **conditions mandatory to continue**, **recoverable conditions**, and **conditions requiring the program to stop**.

### 3.4. A Path to Progress and an Exit Point

A long-lived program needs mechanisms for work to advance and to stop when required. If each iteration repeats without processing anything, waiting properly, or changing state, the program may be **busy-spinning uselessly** or stuck.

The processing loop should have:

- Rules determining whether an iteration finished or should continue.
- Timeouts or retry caps for operations that can fail.
- Cancellation or stop mechanisms for tasks no longer needed.
- Checkpoints for stop requests where the program can respond safely.
- Resource-release procedures when a branch succeeds, fails, or is cancelled.

## 4. Common Main-Loop Patterns

### 4.1. Polling — Periodic Checking

The loop actively checks input status each iteration:

```text
loop:
    check sensor or data source
    if data present:
        process data
    if none:
        wait briefly or do other work
```

Polling is simple and fits when checks are cheap, intervals are clear, or hardware lacks notification mechanisms. However, overly frequent polling wastes CPU and power; overly sparse polling increases event-detection latency.

### 4.2. Blocking Wait — Waiting Until Work Arrives

Instead of constantly asking "is there data yet?", the program calls a wait mechanism. The OS/runtime can put the thread into a waiting state and wake it when an event arrives or a timeout expires.

This model saves CPU while idle. Still, a timeout or dedicated wake-up mechanism is needed if the program must respond to stop requests, config reloads, or health checks.

### 4.3. Event Loop

An **event loop** pulls events from a source or queue, dispatches them to matching handlers, and moves on to the next event. Each turn is typically brief; long tasks are split up or offloaded to other workers so the event loop keeps handling subsequent events.

```mermaid
flowchart TD
    A["Initialize event loop"] --> B["Wait / fetch event"]
    B --> C{"Stop requested?"}
    C -->|Yes| G["Stop accepting new events"]
    C -->|No| D["Classify event"]
    D --> E["Invoke matching handler"]
    E --> F["Update state and emit result"]
    F --> B
    G --> H["Process remaining / cancel per policy"]
    H --> I["Clean up and terminate"]
```

An event loop does not imply only one thread exists in the entire software. An application can have one event loop coordinating I/O, multiple workers running compute tasks, and auxiliary processes. Nor do all callbacks automatically run in parallel: execution order depends on the runtime and dispatch mechanism.

### 4.4. Worker Loop — Pulling Jobs from a Queue

A worker typically pulls one job, executes it, records the outcome, and returns to the queue. Multiple workers can pull concurrently to boost throughput. Worker count, queue depth, and job ownership must be controlled to prevent overload or duplicate processing.

### 4.5. Batch Loop — Processing a Finite Dataset

A program can read record by record or batch by batch, processing until input ends. Natural termination conditions are EOF, end of data pages, or an empty worklist. Distinguish "out of data" from "data source temporarily has no new items"; the two cases can demand different behavior.

### 4.6. Control Loop — Periodic Control Cycle

In control systems, each iteration samples current state, compares against a target, computes an action, and issues control commands. Correctness can depend on deadlines and cycle times, not just the final value. If one iteration takes too long, the system can miss control windows even though the program is still running.

## 5. What Keeps a Program Operating?

Sustaining conditions can be grouped into five layers:

| Condition Layer | Questions to Answer | Examples |
| --- | --- | --- |
| **Execution** | Is something still getting scheduled and executed? | Process/thread alive, workers not hung |
| **Input and dispatch** | Does the program accept or wait for work properly? | Sockets, queues, timers, device events |
| **State and data** | Are changes consistent and recoverable? | Commits, checkpoints, state persistence, deduplication |
| **Resources and permissions** | Are resources sufficient and operations permitted? | Memory, file handles, connections, quotas, access rights |
| **Operations and control** | Are failures, overload, stops, and restarts detected? | Timeouts, logs, health checks, supervisor, shutdown |

### 5.1. Process Alive Does Not Mean Program Making Progress

A process can still exist yet be:

- Stuck in a loop producing no useful work (*livelock*).
- Waiting on locks that cannot be granted (*deadlock*).
- Continually prioritizing new work while older work never runs (*starvation*).
- Waiting indefinitely on an external dependency.
- Accepting work faster than processing it, growing queues without bound.

Hence, distinguish:

- **Process liveness:** the execution entity has not terminated.
- **Functional liveness:** the system remains able to service valid work.
- **Progress:** work is advancing toward completion.
- **Readiness:** the program currently satisfies conditions to accept the work it claims to serve.

A "process exists" check reflects only a tiny fraction of application health.

### 5.2. Avoid Busy-Waiting Loops

A loop like this can burn CPU continuously when conditions do not change:

```text
loop forever:
    if no event yet:
        check again immediately
```

This is **busy waiting**. In rare specialized cases, spinning may be considered to cut latency, but it must be measured and bounded. For most applications, use event waiting, bounded sleep, or wait primitives provided by the OS/runtime.

When polling, intervals can be adjusted or backed off on repeated failures. Backoff needs an upper cap and optional jitter so many components do not retry in lockstep. Waiting must still stay responsive to stop commands or critical control signals.

### 5.3. Controlling Queues and Backpressure

If arrival rate `λ` exceeds average processing rate `μ` for sustained periods, pending work tends to accumulate. Unbounded queues can exhaust memory even when every individual job is valid.

Common mechanisms:

- Bounding queue size or number of in-flight jobs.
- Rejecting, delaying, or throttling intake under overload.
- Applying **backpressure** to signal overload back to senders.
- Prioritizing, classifying, or shedding work under published policies.
- Tracking queue item age, not only item count.

Not every system can reject inputs. For example, a continuous data-logging device may need ring buffers or intermediate storage. In that case, capacity limits and behavior when limits are reached must be defined.

## 6. Stop Requests, Cancellation, and Controlled Termination

A long-running program cannot have only a "run forever" path. It needs a termination mechanism:

1. Receive stop request from user, OS, supervisor, or management component.
2. Transition state to **stop accepting new work**.
3. Decide on in-flight work: wait to complete, cancel safely, or save state to resume later.
4. Close connections, files, handles, timers, and program-owned resources.
5. Persist final state or checkpoints if needed.
6. Return exit code/result and notify the managing component.

This is commonly called **graceful shutdown**. If stopping is bounded by a deadline, the program needs defined behavior when the deadline expires: cancel remaining work, record unfinished items, or let the supervisor take stronger action.

**Cancellation** also needs end-to-end design. Cancelling one request does not mean terminating the entire process. A worker can drop one task and return to the queue; a service can cancel pending requests while keeping serving new ones if policy permits.

General pseudocode example:

```text
initialize required resources
state = READY

while state == RUNNING:
    if stop_requested:
        state = DRAINING
        stop_accepting_new_work
        break loop

    work = wait_for_work(timeout)

    if timeout:
        check timers and control requests
        continue

    if work invalid:
        log error and handle per policy
        continue

    try:
        result = process(work)
        publish(result)
    if recoverable error:
        log and bounded retry / send to dead-letter queue
    if critical error:
        state = DRAINING

finish or cancel in-flight work per deadline
close resources
save final state if needed
state = TERMINATED
```

This pseudocode illustrates the idea. In real systems, error catching, task cancellation, multithreading, and data guarantees must be implemented according to specific contracts. Never catch and silently ignore all errors, as doing so can hide broken state.

## 7. Walkthrough Example: Order Intake and Processing Service

Suppose a software system includes an order intake service. The service must run continuously, accept network requests, validate data, persist orders, and return responses.

### 7.1. Startup and Entering the Processing Loop

- System creates the process or execution context.
- Program reads configuration, determines listening address/port, and connects to the storage service.
- Program checks mandatory components.
- Once ready, it registers serving capability with the orchestrator or opens the listening port.
- The processing loop begins waiting for network events or queued jobs.

If the mandatory database is unavailable, the program must decide whether to perform bounded retries, stay unready, or exit for the supervisor to restart it. Do not report "ready" before minimum conditions to process orders are met.

### 7.2. One Order-Processing Iteration

| Step | Activity | Conditions to Maintain |
| --- | --- | --- |
| 1. Receive | Receive request from network or queue | Complete input, size limits, and timeouts |
| 2. Validate | Check identity, permissions, and data | Untrusted inputs; reject invalid data |
| 3. Business checks | Check inventory, pricing, and order rules | Dependency data fresh enough and error handling present |
| 4. Persist | Save order and update related state | Commit boundary, consistency, duplicate protection |
| 5. Respond | Return result to sender | Distinguish committed result from dropped connection |
| 6. Finalize | Write logs/metrics and release temp resources | Do not hold handles, buffers, or locks too long |

After this iteration, the loop returns to waiting for new work. If there are no orders, the service can remain in normal operating state.

### 7.3. When Problems Occur

- **Slow database:** if each worker holds connections and memory while waiting too long, busy worker count can climb. Timeouts, concurrency caps, and backoff retry policies are needed.
- **Orders arriving faster than processing:** queues grow. Capacity limits, backpressure, or controlled rejection are needed.
- **A request is resent:** an identifier or appropriate idempotency mechanism is needed to prevent creating two orders.
- **Stop requested:** stop taking new orders, complete or cancel running work within deadline, then release connections.
- **Process alive yet unresponsive:** inspect deadlocks, exhausted workers, queues, dependencies, and scheduling; looking only at the PID is insufficient.

### 7.4. Operation Flowchart

```mermaid
flowchart TD
    A["Initialize config and resources"] --> B{"Mandatory conditions ready?"}
    B -->|No| C["Report unready / bounded retry"]
    C --> B
    B -->|Yes| D["Register ready"]
    D --> E["Wait for request / event"]
    E --> F{"Stop requested?"}
    F -->|Yes| G["Stop accepting new work"]
    F -->|No| H["Validate and process order"]
    H --> I["Commit / respond / release resources"]
    I --> E
    G --> J["Drain or cancel in-flight work"]
    J --> K["Close resources and terminate"]
```

## 8. Monitoring: Knowing Whether the Program Is Alive, Ready, or Making Progress

To sustain a program, multiple signals must be observed:

| Signal | What Does It Answer? | Examples |
| --- | --- | --- |
| **Liveness check** | Is the program still able to keep running or does it need restarting? | Coordination loop still responds; process not hung |
| **Readiness check** | What types of work can it accept right now? | Valid config, mandatory dependencies ready, capacity available |
| **Progress metric** | Is work actually completing over time? | Completed request count, oldest pending item age, checkpoint timestamp |
| **Resource metric** | Is the program nearing resource limits? | Memory, CPU, handle count, connection count, queue size |
| **Error signal** | Are errors rising or repeating in a pattern? | Timeout rate, dependency errors, retry count, dead-lettered items |

**Liveness and readiness are not the same.** A service can be alive yet unready while initializing or draining. A service can be ready to take work while an optional dependency is failing. Clearly define each check's conditions so the orchestrator does not endlessly restart an app that is merely busy.

Useful loop metrics include:

- Iterations executed or events received over an interval.
- Jobs completed, failed, retried, and cancelled.
- Queue wait time and processing duration.
- Time since last forward progress.
- Busy/idle worker count, queue depth, and overdue tasks.
- Shutdown duration and tasks remaining when deadline hits.

Logs should include enough context to link steps of the same job, while avoiding sensitive data or unnecessary full input dumps.

## 9. Common Design Mistakes

| Mistake | Why It Happens | Mitigation |
| --- | --- | --- |
| **Busy loop** | Re-checking immediately when no work exists | Event waiting, sleep/backoff, or scheduler primitives |
| **Deadlock** | Tasks wait on each other or acquire locks out of order | Enforce lock ordering, timeouts, shrink lock scope |
| **Livelock** | Tasks react continuously without finishing work | Limit retries, add backoff/jitter, verify progress conditions |
| **Starvation** | One class of work is perpetually deprioritized | Fair queuing, aging, or resource partitioning |
| **Queue growth** | Intake outpaces processing without bounds | Backpressure, concurrency limits, and overload policy |
| **Retry storm** | Many components retry simultaneously on dependency failure | Backoff with jitter, retry caps, and circuit breakers where fit |
| **Resource leak** | Resources not released on error/cancel paths | Unified lifecycle management, cleanup on all exit paths |
| **Incomplete shutdown** | Tasks wait indefinitely or ignore cancellation | Deadlines, timeouts, and clear drain procedures |
| **Premature readiness** | Checking only process existence or open port while ignoring mandatory dependencies | Define readiness by actual serving capability |

Not every error should be solved by restarting the process. Restarting can recover some transient states, yet if the root cause is bad config, corrupted data, or unavailable dependencies, repeated restarts can worsen the incident. Record root causes and choose recovery actions by failure class.

## 10. Differences by Program Type

| Program Type | Common Processing Loop | Characteristic Sustaining Conditions |
| --- | --- | --- |
| **Finite CLI tool** | Read input, process, write output, exit | Valid input, sufficient resources, exits when data ends |
| **Server service** | Wait for connections/events, process requests, respond | Readiness, load limits, dependencies, drain capability |
| **Background worker** | Pull job from queue, process, acknowledge result | Task ownership, retries, duplicate prevention |
| **GUI application** | Receive user events, update state and display | UI loop stays responsive, unblocked by long tasks |
| **Device controller** | Sample signals, compute actions, update outputs periodically | Deadlines, timing determinism, safety on signal loss |
| **Scheduled job** | Wait for schedule, run one pass, record outcome | Policies for late schedules, overlap, misses, or failures |

On embedded or bare-metal systems, the main loop may run inside a firmware loop, woken by hardware interrupts or scheduled by an RTOS. A server-style OS process is not required for the concepts of a main loop and sustaining conditions to exist.

## 11. Self-Check

**Question 1.** A service receives no requests for 10 minutes while blocked waiting on a socket. Can we conclude the main loop is hung?

**Answer:** No. If waiting is the designed behavior and the service still responds to required control/monitoring requests, it may be operating normally.

**Question 2.** A process still has a PID, yet completed requests are not increasing and the queue keeps growing. Does this prove the program is healthy?

**Answer:** No. The process is alive, yet functional progress has stalled or cannot keep up with load. Inspect workers, dependencies, deadlocks, resources, and backpressure.

**Question 3.** Why should an event loop generally avoid executing long CPU-bound tasks directly?

**Answer:** Long tasks block dispatching other events, raising latency across the system. Split work up or offload to suitable workers while managing state and results.

**Question 4.** On receiving a graceful shutdown request, must a program immediately cancel all running jobs?

**Answer:** No. Policy may allow draining and completing in-flight work within a deadline, and only then cancelling remaining work or exiting as specified.

**Question 5.** A queue grows continuously even with zero individual processing errors. Which conditions should be examined?

**Answer:** Compare intake and processing rates, concurrency limits, wait times, backpressure, and queue bounds. Every job being valid does not guarantee the system can sustain total load.

**Question 6.** A bare-metal application has a loop reading sensors and driving motors. Does it need an event loop or an OS process to be called a main loop?

**Answer:** No. A firmware loop or interrupt/periodic control mechanism still fulfills the main coordination role.

**Remember:** The main loop sustains the rhythm **accept or wait for work → check conditions → process → update state → release resources → continue or terminate**. A well-sustained program needs forward progress, resource and error management, load limits, stop mechanisms, and monitoring signals separating **alive**, **ready**, and **actually completing work**.