# Relationship Between Process, Task, and Runtime Service Lifecycles

## Learning Objectives

In the **Program Lifecycle** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language**, this lesson helps you:

1. Distinguish **processes**, **tasks**, and **runtime services** by responsibility, state, and lifetime scope.
2. Explain why one process can serve many tasks; why one task may need multiple supporting components; and why a service can live longer or shorter than a process using it.
3. Read lifecycle diagrams to identify the order of startup, work intake, waiting, cancellation, stopping, and resource reclamation.
4. Distinguish **task completion**, **process exit**, **service stopping availability**, and **service restarted by a supervisor**.
5. Design or diagnose a controlled shutdown sequence without assuming every environment has an operating system, threads, virtual machine, or garbage collector.

> **Scope:** "Runtime" in this lesson is the execution environment **of programs and software in general**, not a runtime dedicated to a single language. Diagrams use common OS models as examples. In firmware, embedded systems, interpreters, VM environments, or distributed systems, roles may be merged, split, or implemented differently.

## 1. Three Entities, Three Different Questions

Consider an application receiving requests, processing data, and writing results. We can ask:

- **Process:** Which execution context holds the program's code, state, and resources?
- **Task:** Which unit of work is running, waiting, completed, or needing cancellation?
- **Runtime service:** Which component provides capabilities needed for execution—such as task scheduling, memory allocation, I/O, or logging?

These three concepts are closely related yet **not identical**:

| Concept | Primary Unit | Who Usually Manages It? | Common Lifecycle Milestones |
| --- | --- | --- | --- |
| **Process** | Execution context with OS-managed address space and resources | Operating system; supervisor may request creation, stop, and restart | Created/loaded → ready/running → exited → OS reclaims owned resources |
| **Task** | A unit of work or scheduling; may be an OS thread, coroutine, queued job, or request handling pass | Kernel, runtime scheduler, application, or job system | Created → scheduled → running/waiting → completed, failed, or cancelled |
| **Runtime service** | Capability supporting execution, delivered via library, in-process component, or external service | Runtime/application, OS, host, or service manager | Initialized → ready → serving → stop accepting → close resources or restarted |

Here **"runtime service" is a functional role**, not always a background daemon named "service." An in-process memory allocator is a supporting component; a storage service on another machine can also be a runtime dependency. An OS can provide a scheduler or filesystem used by the app without directly "owning" the app's task logic.

**Note on the term "task":** different OSes and frameworks use different names. In one document, a task may mean a kernel thread; another uses task for async work or a queued job. You must identify **who creates, who schedules, and who confirms completion** before inferring a task's state.

## 2. Process Lifecycle: Resource and Execution Boundary

In OSes with a process concept, a process usually contains or references an address space, access permissions, open-resource tables, and one or more execution threads depending on the platform. **One process does not mean one task.** It can serve many sequential or concurrent jobs.

The diagram below is a **conceptual state model**:

```mermaid
stateDiagram-v2
    [*] --> Created: program launch requested
    Created --> Ready: prepare context / load
    Ready --> Running: granted CPU time
    Running --> Ready: CPU turn expired
    Running --> Waiting: waiting on I/O / event
    Waiting --> Ready: wait condition satisfied
    Running --> Stopping: stop request / error / completion
    Waiting --> Stopping: stopped or terminated
    Ready --> Stopping: terminated
    Stopping --> Exited: process-scoped cleanup finished
    Exited --> [*]
```

Do not interpret this diagram as a standard state machine for every OS. In practice, **CPU scheduling usually applies to threads**, whereas the process is the resource boundary; *running/waiting/ready* above reflect a generalized view. Some systems have suspended, stopped, zombie, or other states. For example, on Unix-like systems, an exited process may leave a small record awaiting its parent to collect status (*reap*); that **does not mean its code is still running**.

### Key Milestones

1. **Creation and preparation:** OS or host establishes context, permissions, memory, and starting point; loader may load/map the program. These need not finish in one step.
2. **Execution:** code runs on CPU or via engine; threads/tasks take turns using process resources.
3. **Waiting:** the process may not do useful work because threads wait on I/O, locks, timers, or events; "alive" does not always mean "consuming CPU."
4. **Exit:** happens when the program finishes per design, hits a fatal fault, or an authorized agent terminates it.
5. **Reclamation:** OS normally reclaims address space and process-bound resources; however, external effects like sent data, transactions, or delegated work **are not automatically rolled back**.

In **bare-metal / firmware**, there may be no process ID, process boundary, or OS reclamation mechanism. An execution lifecycle still exists—from reset/boot to processing loop, power-saving sleep, or reboot—and must be described using the real entities of that environment.

## 3. Task Lifecycle: Boundary of a Unit of Work

A task may be:

- **OS thread:** unit scheduled onto CPU by the kernel; multiple threads can share one process's resources.
- **Async task/coroutine:** work unit managed by a runtime dispatcher or event loop; many tasks may share one thread or use a thread pool.
- **Queued job:** message describing work to do; a worker picks up and executes it. The job may persist in storage even after the worker process exits.
- **Single request pass:** logical steps from receiving a request to responding; may span multiple threads, coroutines, or services.

A common business-level state model:

```mermaid
flowchart TD
    N["Create / intake work"] --> Q["Waiting to be scheduled or claimed"]
    Q --> R["Executing"]
    R --> W["Waiting for resource, event, or I/O"]
    W --> Q
    R --> S{"Outcome?"}
    S -->|Success| C["Completed"]
    S -->|Error| F["Failed"]
    R --> X["Cancel requested"]
    W --> X
    X --> Y{"Stopped and cleaned up?"}
    Y -->|Yes| Z["Cancelled"]
    Y -->|No| R
```

**Cancellation is usually a request or protocol**, not a guarantee a task stops instantly. A task may need to reach a cancellation checkpoint, wake a blocking wait, handle partial state, and run cleanup. Cancelling a task also does not automatically stop work it already sent to another service.

The diagram shows only some possible steps. Many runtimes distinguish failed completion from cancelled completion as separate outcomes; some jobs may be **retried**, returned to the queue, or moved to a dead-letter store. Never apply the same state set to every system without reading the actual scheduler or queue contract.

### Note: "Waiting" Differs from "Dead"

A task waiting on I/O may use negligible CPU while still **occupying** a slot, state memory, a connection, or a resource limit. A process can remain active while most tasks wait. Conversely, a task reporting completion does not mean all written data is durable on disk or all external systems applied the result.

## 4. Runtime Service Lifecycle: Supporting Capabilities Can Live Anywhere

Runtime services provide capabilities supporting program execution. Some are linked directly into the app; some are supplied by the host or OS; others live in independent processes/machines.

| Example Service/Capability | Possible Deployment Location | Common Responsibilities | Lifecycle May Bind To |
| --- | --- | --- | --- |
| **Memory allocator** | In-process library, runtime component | Allocate and reclaim memory per rules | Process, runtime instance |
| **Async task scheduler** | In-process event loop or worker pool | Accept, schedule, wake tasks | Runtime instance; may stop before process exits |
| **Memory collector (GC), if any** | Runtime component, sometimes with helper threads | Reclaim managed memory | Runtime instance and managed regions |
| **Logging/telemetry** | Library, agent process, or remote service | Collect and ship events | Request, process, or independent service |
| **I/O, DNS, filesystem** | Library, kernel, host component, network service | Provide interfaces to interact with environment | OS/host and external dependencies |
| **Job queue / message broker** | Independent component with durable state | Persist, distribute, ack/reclaim work | May persist across many worker runs |

**Not every runtime has GC, JIT, VM, event loop, or thread pool.** A small native app can call platform APIs directly; an embedded device can run steps in a loop; an engine can combine multiple roles into one component. Calling a service "runtime" only says the program relies on it **at run time**, not that it must have its own process.

For a service with its own startup sequence, its lifecycle typically has milestones:

```mermaid
flowchart LR
    A["Uninitialized"] --> B["Initialize config and resources"]
    B --> C["Ready to serve"]
    C --> D["Serving requests"]
    D --> C
    C --> E["Stop accepting new work"]
    D --> E
    E --> F["Wait / cancel remaining work"]
    F --> G["Close resources"]
    G --> H["Stopped"]
    B --> I["Init failed"]
    D --> I
```

Here **ready** differs from **alive**: a freshly started process may not have opened its port or loaded data yet. Conversely, a still-running process may no longer be able to serve requests. A supervised system can use these signals to route traffic or restart the service.

## 5. Relationships: No One-to-One Mapping

The diagram below separates three dimensions: **existence boundary**, **work unit**, and **functional dependency**.

```mermaid
flowchart TB
    X["Supervisor / host if present"]
    subgraph P["Application Process P"]
        A["App initialization"]
        R["Runtime / support libraries"]
        T1["Task 1: handle request"]
        T2["Task 2: async logging"]
        T3["Task 3: periodic work"]
        A --> R
        R -. "schedule / supply resources" .-> T1
        R -. "schedule / supply resources" .-> T2
        R -. "schedule / supply resources" .-> T3
    end
    subgraph S["Services / systems outside Process P"]
        Q["Job queue"]
        N["Network / storage service"]
    end
    X -->|"creates, monitors, may restart"| P
    T1 -->|"calls"| N
    T2 -->|"writes"| N
    T3 -->|"claims / acks job"| Q
```

Reading the diagram:

- One process P can contain **many tasks** with varying lifetimes.
- One runtime instance in P can support many tasks; once the runtime instance closes, tasks using it may no longer progress properly.
- A task can call **services outside P**. That service can keep living after P exits.
- A supervisor can **create a new process P**, yet cannot resurrect the old process's memory and stack.

These relationships are not necessarily a simple tree. A job can be started by worker A, persisted in durable storage, and continued by worker B after A crashes. One process can host multiple runtime instances; one runtime instance can use multiple OS threads; one external service can serve hundreds of processes.

### Lifetime Matrix

| Event | Process | Task Inside Process | In-Process Runtime Service | Out-of-Process Service |
| --- | --- | --- | --- | --- |
| **A task finishes** | Usually keeps running | That task ends; other tasks can continue | Usually stays ready | May be unchanged |
| **A task is cancelled** | May keep running | Stops once cancellation protocol takes effect; cleanup needed | May assist cancellation and state cleanup | Outbound work already sent may keep running |
| **App performs controlled shutdown** | Proceeds to exit | Stop accepting new work; wait or cancel remaining work | Closed in dependency order | May keep running |
| **Process terminated abruptly** | Terminates, OS reclaims process resources | Work inside loses execution context | Callbacks/finalizers not guaranteed to run | May keep running or retain stale state |
| **Supervisor restarts** | New process, new context | May spawn new tasks or reclaim persisted jobs | Re-initialized under new instance | Usually independent; needs state-sync mechanisms |
| **External service disconnects** | May stay alive | May error, wait, retry, or degrade | May need to handle lost dependency | External component paused/restarting |

The words "usually" and "may" in the table are deliberate: **the system contract** governs exact timing and behavior.

## 6. Illustrative Timeline: Application Receiving and Processing a Request

Suppose a service runs on an OS with a request-serving process and a runtime library managing async tasks:

```mermaid
sequenceDiagram
    participant H as Host / supervisor
    participant P as Process P
    participant R as Runtime / library
    participant T as Request-handling task
    participant E as External service
    H->>P: Create process
    P->>R: Initialize support components
    R-->>P: Ready
    P-->>H: Report ready for requests
    H->>P: Forward new request
    P->>R: Create / schedule task
    R->>T: Begin execution
    T->>E: Send I/O operation
    E-->>T: Return result
    T-->>R: Completed / failed
    R-->>P: Report result to handler flow
    H->>P: Request shutdown
    P->>P: Stop accepting new requests
    P->>R: Wait or cancel remaining tasks
    R-->>P: Scoped tasks cleaned up
    P->>R: Close support components
    P-->>H: Exit / return exit code
```

This is the **desired sequence** of a controlled application, not a guarantee that always happens. Device faults, kernel faults, uncatchable stop signals, power loss, or forced kills can skip steps.

**Key takeaway:** tasks are created after the process exists, and can finish before the process. Runtime services supporting tasks must be ready when tasks need them. Waiting for tasks before closing the runtime prevents tasks from using already-freed components.

## 7. Startup, Readiness, and Dependency Shutdown Order

One way to determine ordering is from the **dependency graph**, not service name order:

```mermaid
flowchart LR
    C["Config / base resources"] --> R["Runtime scheduler / I/O"]
    R --> W["Processing workers"]
    W --> A["Report ready / accept work"]
```

During **startup**, base components typically prepare before components depending on them are used. During **shutdown**, reverse order typically applies:

1. **Stop accepting new work:** deregister from traffic routing or close intake endpoints appropriately.
2. **Manage active work:** allow finishing within a bounded time, hand off, or request cancellation per app rules.
3. **Confirm processed work:** acknowledge to queues, flush data, or commit per actual contract; distinguish "received" from "processed."
4. **Close dependent components:** workers, task schedulers, connection pools, loggers, and other resources in safe release order.
5. **Exit process:** return status to orchestrator. If shutdown times out, host may force-terminate.

If the logger closes **before** active tasks finish logging, log entries can be lost. If the connection pool closes while tasks are still sending data, tasks can fail. Conversely, if new work intake is not stopped first, incoming tasks can keep growing so shutdown never ends.

### Liveness, Readiness, and Startup Timing

| Attribute | Question | Examples |
| --- | --- | --- |
| **Process alive** | Does the process still exist per OS/host? | Process still has a PID |
| **Liveness / operational health** | Can the component still progress or does it need intervention? | Event loop not completely wedged |
| **Readiness / able to take work** | Should **new work** be routed right now? | Config loaded, needed connections ready, capacity available |
| **Task completion** | Has a specific job met completion criteria? | A request got a response or a job was acknowledged |

These signals cannot substitute for one another. An **alive** process can still be **not ready** while loading data, overloaded, or draining. A task can fail while the service stays *live* and *ready* for other tasks. Even an HTTP "ok" on a health endpoint is only useful if **it checks the right conditions** the system actually needs.

## 8. Three Deployment Models Showing Distinct Relationships

### Case A — Run-Once Program (Batch/CLI)

A program starts to read a file, compute, and output results:

```text
Host creates process
  -> load program / minimal support init
  -> run one or more processing steps
  -> complete work / report error
  -> release resources / process exits
```

A logical task may span nearly the entire process lifetime; yet that is a **design choice**, not a definition. A CLI can still use multiple threads or tasks. When the process exits, the host may receive an exit code; the exit code **does not itself prove** data was durably persisted or external systems finished sent operations.

### Case B — Long-Lived Multi-Request Service

A server lives for hours or days; each request is handled by one or more tasks. The runtime scheduler, connection pool, and logger span across many requests:

```text
Process P: |------------------------------ alive ------------------------------|
Runtime R:   |------------------------ ready -------------------------|
Task A:            |---- run ----|
Task B:               |--- I/O wait ------- run ---|
Task C:                          |--- run ---|
Shutdown:                                            stop intake -> drain -> close
```

**Do not initialize and tear down the entire runtime per request** if the runtime is designed to be shared per process; nor keep per-request resources alive forever after the task completes. Scoping ownership and lifetimes prevents leaks and prevents using closed resources.

### Case C — Worker Processing Jobs from a Queue

A queue stores jobs and worker processes pull jobs to process:

```text
Durable queue:    job J waiting -> leased to worker -> acked complete
Worker process 1:       claim J -> process -> crash -> exit
Worker process 2:                               reclaim J -> finish -> ack
```

For reclamation to happen, the queue must provide a **redelivery contract**, such as visibility timeouts or leases; not every queue guarantees this. Processing may be repeated. Where fit, use **idempotency keys**, durable processing state, or transactional mechanisms to prevent unintended effects.

A **persisted job still existing** does not mean the task inside the old process is still alive. If the old worker wrote partial results to another system before crashing, the new worker must account for those results; OS reclamation of process resources does not automatically undo all side effects.

### Case D — Firmware Without OS Processes

An embedded device may run a control loop or RTOS with tasks without processes in the common OS sense:

```text
Reset / boot
  -> configure memory and devices
  -> control loop / tasks
  -> service interrupts, timers, I/O
  -> sleep mode / reboot / power off
```

Here **program and task lifecycles** still exist without inventing an imaginary process entity. "Runtime service" can be firmware libraries, allocators, interrupt handlers, an RTOS scheduler, or just helper functions. Diagrams must match actual mechanisms.

## 9. Errors Commonly Stemming from Lifetime Boundaries

| Symptom | Suspect Boundary | How to Verify |
| --- | --- | --- |
| App reports exited yet work continues externally | Task delegated to separate service; job still in queue | Trace job/request ID, ack status, external service logs |
| Shutdown hangs | Task waits indefinitely, ignores cancellation, lock or I/O lacks deadline | Trace live tasks, timeouts, thread/stack state, awaited dependencies |
| Logs lost near shutdown | Logger closed before tasks or buffers unflushed | Component close timeline, unwritten log count, flush rules |
| Process alive yet unable to serve | Runtime scheduler wedged, pool exhausted, dependency unready | Readiness, task/queue depth, worker count, and wait times |
| Single task failure kills whole service | Error-propagation policy, supervisor, unhandled fault | Inspect earliest error and exception/failure handling rules |
| Worker restarts and double-processes job | Job redelivery; ack occurred after side effect | Per-job-ID logs, ack/retry policy, idempotency capability |
| New process lacks old state | State lived only in old process RAM | Identify durable data sources, snapshots, restore steps |
| Memory grows after each task | Task state retained in runtime/cache/pool | Completed tasks still referenced, queue size, allocator metrics |

A symptom cannot be attributed solely based on "process running" or "task finished." Record **the entity**, **timestamps**, **termination protocol**, and **where resources or state remain held**.

### Graceful Termination vs. Forced Termination

**Controlled termination (graceful shutdown)** gives an opportunity to reject new work, wait on existing work, save state, and close resources. Success depends on the app handling signals, timeouts, and dependency responsiveness.

**Forced termination** can cut off the process without running application cleanup logic. The OS normally reclaims process-scoped resources, yet **makes no promise** to run destructors, `finally`/finalizers, flush user buffers, or finish external transactions. For power loss or kernel crashes, recovery scope differs even further.

## 10. How to Design Lifecycles and Controlled Shutdown

### Ownership Assignment Table

Before writing code or configuring systems, answer:

| Component | Who Creates? | Who Uses? | When Should It Stop? | Who Cleans Up? |
| --- | --- | --- | --- | --- |
| Runtime scheduler / event loop | Entry point or host | Many tasks | After no tasks need execution | Runtime instance owner |
| Per-request connection | Handler/task or library | Specific task/request | When task completes/cancels or expires | Handler or connection manager |
| Shared pool | Service init | Many tasks | After tasks using pool stop | Service owner |
| Queued job | Producer | Worker (possibly another process) | Per ack/TTL/queue policy | Queue system and processing logic |
| External service | Host/separate manager | Many processes | Per the service's own policy | External service owner |

A practical rule is that **a dependency's lifetime must cover every moment an object uses it**. If task A is still sending via pool B, closing B early fails A. If a job will be picked up by another worker, necessary state must live outside the old worker's RAM.

### Shutdown Pseudocode

The following only illustrates sequence, not syntax of any specific language:

```text
on_stop_requested:
    mark_ready = false
    stop_accepting_new_work()

    deadline = current_time() + max_drain_duration
    wait_for_running_tasks_until(deadline)

    for_each_unfinished_task:
        request_cancel(task)

    wait_for_cancel_acks_within_allowed_time()
    save_necessary_state()
    close_pools_and_resources_in_dependency_order()
    flush_logs_if_supported()
    close_runtime()
    report_exit_status()
```

Step order may change when real requirements differ: for example, persisting state **before** acking a job, or keeping the logger open until after pool shutdown to record errors. The deadline must also leave enough time for orchestration to stop routing new requests; some protocols require an independent handoff window.

### What to Measure

- **Process lifecycle:** startup time, exit code, termination reason, restart count.
- **Task lifecycle:** tasks running/waiting/completed/failed/cancelled, queue wait time, deadlines, uncleaned tasks.
- **Runtime service:** time to ready, queue length, connection counts, event loop/worker pool/GC state if present, close duration.
- **External dependencies:** timeouts, error rates, acked jobs, redeliveries, persisted side effects.
- **Shutdown:** time intake stopped, drained tasks, cancelled tasks, actual duration, and process exit timestamp.

Attach **process, runtime instance, task/job, and request identifiers** to evidence when possible. A service name alone cannot distinguish an old process from a restarted one; an in-RAM task ID may not match a durable job ID.

## 11. Method for Analyzing a Lifecycle Incident

Suppose we observe "the service stopped responding while the process still exists." Instead of jumping to conclusions, walk through these questions:

1. **Which entity is alive?** OS process, runtime instance, worker thread, task, or external service?
2. **Which entity is ready?** Request endpoint, scheduler, connection pool, or data source?
3. **What state is the work in?** Queued, running, blocked, retrying, cancelling, completed, or failed?
4. **Which boundary just changed?** Shutdown requested, external dependency disconnected, runtime closed, resource limit hit?
5. **Who owns cleanup?** Task, pool owner, process, supervisor, or another service?
6. **Is there evidence for the cause?** Timeline, traces, root error code, queue depth, thread states, restart/ack policy.

A timeline helps differentiate:

```text
T0  Process P created successfully
T1  Runtime R reports ready
T2  Task A receives request; Task B awaits connection
T3  Connection pool exhausted, new tasks queue up
T4  Process P still alive, readiness turns false
T5  Host requests shutdown
T6  Task A finishes; Task B exceeds deadline and cancel requested
T7  Pool closes; Runtime R closes; P exits
T8  Supervisor may create Process P2 with fresh RAM state
```

This is a **hypothetical scenario**. If logs show only T0 and T4, that is insufficient to conclude pool exhaustion; inspect tasks and connection counts around T2–T3. If a restart happens at T8, do not mistake P2's tasks for P's old tasks unless recreated from durable state.

## 12. Misconceptions to Avoid

| Claim | Accurate Interpretation |
| --- | --- |
| "One program has only one process and one task." | A program can use multiple processes, multiple threads/tasks, or no OS process as in bare metal. |
| "Tasks and threads are the same thing." | Depending on the system, a task may be an OS thread, coroutine, job, or other logical unit. |
| "Process alive means service ready." | The process may be initializing, busy, wedged, or draining intake. |
| "When one task finishes, the process exits." | A process can handle many tasks and remain alive after one task ends. |
| "Process exits means all delegated jobs disappear." | Durable jobs or actions in external systems can remain and continue executing. |
| "Requesting task cancellation means the task stopped." | Cancellation usually needs cooperative mechanisms, checkpoints, and cleanup; it can fail or lag. |
| "Graceful shutdown always runs when a process stops." | Forced kills, crashes, or power loss can skip all cleanup. |
| "Restarting a process resumes the exact prior state." | A new process has fresh memory; recovery requires saving and reloading state. |
| "A runtime service is always a standalone daemon." | It can be a library, engine, thread, OS API, or external service. |
| "Having a runtime guarantees GC, VM, or JIT." | Those are optional architectural choices, not definitions of every program's lifecycle. |
| "Shutdown finished means all side effects rolled back." | Out-of-process effects need explicit confirmation, rollback, or compensation rules. |

## 13. Self-Check Exercises

**Question 1.** A server has process P, 50 request-handling tasks, and a shared connection pool. One task completes. Which components must terminate with the task?

**Suggested answer:** Not necessarily the process or pool. Only task-scoped resources should be released per its rules; the process, pool, and other tasks can continue.

**Question 2.** A worker pulls a job from a queue, sends an email, and crashes before acknowledging completion. A new worker reclaims the same job. What is the risk?

**Suggested answer:** Sending the email may repeat. Analyze redelivery and job-ack mechanics, idempotency/deduplication, or appropriate side-effect management; process restart alone cannot guarantee once-only sending.

**Question 3.** A task waiting on the network receives a cancellation signal. Why can we not conclude it stopped immediately?

**Suggested answer:** The task must have a mechanism to receive cancellation and break out of waiting; cleanup or already-sent external actions may remain. Exact cancellation completion depends on runtime, I/O API, and task contract.

**Question 4.** A process stays active yet its health endpoint reports not ready. Is that a contradiction?

**Suggested answer:** No. Process alive only states the OS entity still exists; readiness indicates whether new work should be routed in. The service may be warming up, missing a dependency, overloaded, or shutting down.

**Question 5.** Why stop accepting new requests before waiting on old tasks during shutdown?

**Suggested answer:** If new tasks keep arriving, the work to wait on may never shrink, leaving shutdown with no endpoint. Bounded drain times and policies for unfinished tasks are usually required.

**Question 6.** A device without an OS runs a control loop after reset. Can an OS process lifecycle be applied verbatim to this device?

**Suggested answer:** No. Describe real states like boot, loop execution, interrupt handling, sleep, and reboot; do not invent processes/PIDs if the environment lacks them.

**Question 7.** A supervisor restarts process P after an error. What determines whether the in-flight job resumes?

**Suggested answer:** Whether the job was durably persisted, lease/ack/retry mechanics, recovery logic, and already-executed effects. The supervisor only creates a new process; it does not restore P's stack or memory.

**Question 8.** A program closes its logger before closing the runtime scheduler, then loses logs from still-running tasks. Where might the mistake lie?

**Suggested answer:** Dependency shutdown order: tasks still depended on the logger after the logger ended its lifecycle. Wait/cancel related tasks and flush/close the logger at the appropriate time per system contract.

## 14. Key Takeaways

A **process** is the context and resource boundary of a program when the platform has processes; a **task** is a unit of work with a lifecycle of running, waiting, completing, failing, or cancelling; a **runtime service** provides capabilities for them to operate, whether in-process or standalone. These lifecycles **relate without matching one-to-one**: tasks can end before the process, a service can serve many tasks, and jobs or side effects can outlive a worker exit.

To start up and shut down safely, clarify **who creates, who uses, who owns, who cleans up, and who can restart** each component. Never infer whole-system state from a single signal like "process alive," "task done," or "service running." Always cross-check execution contracts and evidence at real lifetime boundaries.