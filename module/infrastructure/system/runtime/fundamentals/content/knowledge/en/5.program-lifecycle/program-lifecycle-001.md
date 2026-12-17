# Preparation, Startup, Operation, and Termination Phases

A program is not simply "run" and then "stopped." Before it can process work, it must be prepared and brought into an execution environment; during operation, it may compute, wait for data, spawn additional work, encounter errors, or be requested to stop; upon termination, related states and resources need to be handled through appropriate mechanisms.

Viewing that entire process as a **program lifecycle** helps explain why an application can start up yet not be ready to serve, why a process can still exist even when using no CPU, why closing a window does not guarantee all work stops immediately, and why an abrupt termination can leave data unwritten to storage.

This lesson belongs to the **Program Lifecycle** chapter of the **RUNTIME_FUNDAMENTALS** module. "Runtime" here refers to the runtime of **programs and software in general**, without tying to any specific programming language. The lesson uses common models on computers with operating systems while also pointing out other cases such as firmware, host-managed modules, and embedded systems.

## 1. What Is a Program Lifecycle?

A **program lifecycle** is the sequence of states and transitions a software unit goes through from the moment it is prepared for execution until it stops operating and related resources are reclaimed. Depending on the purpose of analysis, the start and end points may differ:

- When studying a **product lifecycle**, we also examine design, development, testing, release, and maintenance. This scope is broader than this lesson.
- When studying a **single execution**, we examine artifact/environment preparation, launch, initialization, work processing, and termination.
- When studying an **operating system process**, we examine when the process is created, scheduled, waiting, stopped, and reclaimed by the operating system; not every program has its own process.
- When studying a **task inside a host environment**, the task's lifecycle may start and end many times while the host process remains alive.

This distinction is very important. A web application built from an intermediate-code file can have a **host lifecycle**, a **module lifecycle**, and a **per-request lifecycle**. They are related, but they do not overlap identically.

In this lesson, four main phases are used as an explanatory model:

| Phase | Core Question | Expected Outcome |
| --- | --- | --- |
| **Preparation** | What needs to be ready for the code to execute? | Suitable artifacts, configuration, environment, and dependencies. |
| **Startup** | How does it go from not running to being able to accept work? | Code is loaded; execution context and initial resources are established. |
| **Operation** | How does the program execute, wait, and coordinate work? | Processes inputs, updates state, produces outputs, and maintains operating conditions. |
| **Termination** | Why does the program stop and what needs to be reclaimed? | Work stops, state/results are handled, and resources are released within the environment's capabilities. |

The phases are **not rigid boundaries**. For example, a service may only initialize a connection on the first request, load libraries while already running, or finish in-flight work after receiving a stop command.

## 2. Overview Diagram of State Transitions

```mermaid
flowchart TD
    A["Preparation: artifact, configuration, dependencies"] --> B["Launch request"]
    B --> C["Load and set up execution context"]
    C --> D["Program initialization"]
    D --> E{"Initialization succeeded?"}
    E -- "Yes" --> F["Ready / begin operation"]
    E -- "No" --> J["Handle startup failure"]
    F --> G["Execute or wait for work"]
    G --> G
    G --> H{"Stop request / completion / error?"}
    H -- "Not yet" --> G
    H -- "Yes" --> I["Stop accepting new work and clean up if possible"]
    J --> K["Termination"]
    I --> K
    G -. "Forcibly terminated" .-> K
    K --> L["Environment reclaims managed resources"]
```

The diagram shows **observable logical steps**, not an assertion that a process always moves sequentially through every box. A short computational program may not have a separate "ready" state. A program on an embedded device may launch from firmware without a general-purpose process or kernel; stopping might mean entering sleep mode or rebooting the device.

More importantly, the two branches **coordinated termination** and **forced termination** have different consequences: in the forced branch, the program is not guaranteed an opportunity to run its own cleanup code.

## 3. Preparation Phase: Conditions Before Execution Begins

### 3.1. Preparing Code or Artifacts

Before running, a program must be in a form the environment understands. Depending on the execution model, this may be:

1. **Native machine code** generated for a specific instruction set and ABI.
2. **Source code** accepted by a suitable interpreter or host environment.
3. **Intermediate code/bytecode** executed by a virtual machine or supporting host, potentially via interpretation or JIT.
4. **Firmware image** loaded/located by a bootloader or a startup mechanism on an embedded device.

Compilation, linking, packaging, or artifact signing steps typically occur **before a run**, though not necessarily before every run in the same way. For instance, a JIT environment can generate machine code during operation.

**Having an artifact does not mean it is runnable**: version mismatch, machine code for a different ISA, missing libraries, misconfiguration, or insufficient permissions can still block execution.

### 3.2. Preparing the Environment and Dependencies

Conditions that usually must be considered:

| Preparation Component | What to Verify | Possible Errors |
| --- | --- | --- |
| CPU/ISA or execution host | Is the code or module supported? | Unrecognized code, invalid instruction error. |
| Operating system, loader, ABI | Can the artifact be loaded and dependencies resolved? | Cannot execute file, incompatible library. |
| Configuration, arguments, environment variables | Are paths, ports, addresses, and options valid? | Runs but behaves incorrectly or fails to connect. |
| Permissions and resources | Are read/write file permissions, port binding, and device access granted? | Access denied. |
| External data and services | Are required resources available when needed? | Missing data, timeout, connection failure. |
| Memory, CPU, quota | Are sufficient resources available within allowed limits? | Initialization failure or errors under increased load. |

Not every program needs every component. A tool that adds two numbers may not need networking; sensor-control firmware may not have a filesystem; a sandboxed module may only be allowed to access host-provided APIs.

### 3.3. What Is Prepared Upfront vs. What Can Be Deferred

Not every dependency must be checked or set up before running. A service may **eagerly initialize** critical resources at startup, while **lazily initializing** rarely used features when the first request arrives.

The two approaches create trade-offs:

- **Upfront preparation:** detects dependency errors before accepting work; can increase startup time and early memory usage.
- **On-demand preparation:** reduces unnecessary initialization work; initialization errors and overhead can appear while the application is already serving.

Therefore, in incident diagnosis, the question is not only "has the program started running?" but also "are the required features truly ready?".

## 4. Startup Phase: From Launch Request to Operation

### 4.1. Who Triggers the Program?

A run may be triggered by a user, shell, process manager, scheduler, event-receiving system, another program, bootloader, or host environment. The trigger source affects **input arguments**, **permissions**, **working directory**, **configuration**, and **how the program receives stop requests**.

On a general-purpose operating system, the launch mechanism typically includes:

1. **Receiving a request to create a process or load a module.**
2. **Checking permissions and format**, identifying the component to execute.
3. **Creating an appropriate execution context**: process, address space, initial thread, or host-managed context.
4. **Loading/mapping code and data**, preparing the stack, arguments, necessary resources, and libraries if any.
5. **Transferring control to the entry code**, potentially via startup code/runtime system and then into the program's main logic.

This sequence is conceptual. Not every operating system creates processes or loads modules with the same API; in some cases, the loader, dynamic linker, runtime, and host all participate. On bare-metal, the CPU and firmware may boot directly from a fixed address without creating a process in the general-purpose OS sense.

### 4.2. What Does Initialization Code Do?

Initialization may include:

- Setting up initial state, data structures, and memory regions.
- Reading configuration, arguments, and validly provisioned access keys/settings.
- Preparing libraries, modules, allocators, or runtime services if present.
- Setting up signal/event handlers or error-handling mechanisms.
- Opening files, creating sockets, connecting to databases, and spawning background threads/tasks when needed.
- Checking required dependencies; verifying conditions to accept work.

These actions depend on architecture. **A garbage collector, JIT, event loop, and general-purpose operating system are not mandatory components** of every program.

### 4.3. "Launched" Does Not Mean "Ready"

Consider four distinct milestones:

| Milestone | What Can Be Asserted | What Cannot Yet Be Inferred |
| --- | --- | --- |
| Launch requested | A user or system requested execution. | Whether a process exists yet. |
| Process/host created | An execution context exists or will execute. | That the application has loaded all dependencies. |
| Application code started | Initialization logic has run or is running. | That the service can successfully accept requests. |
| Application reports **ready** | By defined criteria, the application can accept work. | That all secondary features and first accesses are warmed up. |

For services, **liveness** and **readiness** also differ. A process may be alive yet not ready to handle requests. A "still running" health check does not prove critical dependencies are healthy. Ready criteria must match the work the system intends to assign.

### 4.4. How Should Startup Time Be Measured?

To compare two startups, clearly specify:

```text
T0: Launch requested
T1: Execution context created / code begins running
T2: Initialization reaches defined ready state
T3: First task completed

T_ready        = T2 - T0
T_first_result = T3 - T0
```

For a run-once CLI tool, **time to first result** may matter more than the ready milestone. For a service needing fast scale-out, time to become ready to serve can be critical. One must distinguish cold runs, warm-cache runs, and cases where a host already exists.

## 5. Operation Phase: Executing, Waiting, and Handling Events

Once operating, a program can alternate among several kinds of work:

| Activity Type | Example | Related Resources or Mechanisms |
| --- | --- | --- |
| **Computation** | Sorting arrays, arithmetic calculations, data processing. | CPU, registers, cache, memory. |
| **Reading/writing data** | Reading files, writing results, sending network responses. | Libraries, I/O, kernel/host APIs, devices, or external services. |
| **Waiting** | Waiting on sockets, locks, signals, data, or timers. | Scheduler, event loop, synchronization mechanisms, or interrupt handling. |
| **Spawning work** | Creating threads/tasks, sending requests to other services. | Appropriate OS or runtime/task scheduler. |
| **Updating state** | Writing to cache, incrementing counters, modifying session data. | Memory, storage, synchronization mechanisms if applicable. |
| **Error handling** | Retrying I/O, reporting user errors, skipping corrupted data. | Application logic and environment error-reporting mechanisms. |

A program **is still operating even when not continuously using the CPU**. When it waits for network data, the kernel or runtime can let other work use the processor; the program still retains its context and associated resources.

### 5.1. Processes, Threads, and Tasks Are Nested Lifecycles

In an environment with processes:

- A **process** is typically an OS-level resource isolation context with an address space, permissions, and open resources.
- A **thread** is an execution flow within a process, with its own CPU state/stack and usually sharing the process's resources.
- A **task/coroutine** is a unit of work scheduled by the application or runtime; a task does not necessarily correspond one-to-one with an OS thread.

Creating a thread does not necessarily create a new process. Finishing a task does not necessarily end the application. Conversely, when an entire process is terminated, tasks inside it usually cannot continue unless the system has handed them off to an independent context.

A module running in a browser or another host may have a **module lifecycle** that does not coincide with the **host process lifecycle**: unloading the module does not necessarily stop the host.

### 5.2. Running, Waiting, and Suspended States

In an OS model with a scheduler, a thread or task can go through generalized states:

```mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Running: Scheduled
    Running --> Ready: Time slice expired / yields CPU
    Running --> Waiting: Waiting for I/O / condition
    Waiting --> Ready: Result available / woken up
    Running --> Terminated: Completed or stopped
    Ready --> Terminated: Cancelled
    Waiting --> Terminated: Cancelled
    Terminated --> [*]
```

This is a **simplified execution state** diagram, mainly used to visualize scheduling; actual state names vary across operating systems/runtimes. "Ready" in this diagram means **eligible to be scheduled on a CPU**, which differs from "application ready to accept requests" in the previous section.

If one thread is in the *waiting* state, it does not mean the entire program has paused: other threads/tasks can continue. If the application needs to respond after an event, wake-up and scheduling mechanisms determine when the work runs next.

### 5.3. Work Can Be Iterative, Concurrent, or Parallel

Three common organizational patterns:

**Sequential execution:** executes step by step, moving to the next step only after the previous finishes. Suitable for small tasks or chains of work with direct dependencies.

**Concurrent processing:** multiple pieces of work coexist and make progress interleaved, such as thousands of connections waiting for data. Concurrency mechanisms can include threads, event loops, or asynchronous tasks.

**Parallel processing:** multiple parts of work genuinely execute at the same time on different processors or compute resources. Having concurrency does not guarantee having parallelism.

A service typically runs a loop accepting requests and dispatching work, whereas a command-line tool may finish processing all data and exit on its own. One model should not be applied to every program.

## 6. Events That Can Alter the Lifecycle While Running

The lifecycle does not depend solely on sequential instructions in code. State can change due to external factors:

| Event | Possible Impact | Appropriate Response Depending on Application |
| --- | --- | --- |
| New data arrives | Transitions from waiting to processing. | Accept, validate, and update state. |
| Dependency connection lost | Some features temporarily stop working. | Timeout, bounded retry, report error, or lower readiness. |
| Out of resources / quota exceeded | Allocation or operation fails. | Shed load, handle error, or stop if unrecoverable. |
| Stop request from user/system | Begins shutdown sequence. | Stop accepting new work and perform controlled cleanup if given the chance. |
| Unhandled error | May terminate a task or the entire process. | Record error as far as possible; let supervisor decide on restart. |
| Device power loss/reboot | Loses ability to continue execution in current memory. | Recover from durable data on next run if designed to do so. |
| Host reclaims module/task | Managed unit stops while host may keep running. | Release resources within controllable scope. |

**Timeout** is an important example: exceeding a wait limit does not necessarily prove the operation on the other side failed. In distributed systems, an operation may have completed while the response was lost. Therefore, retry mechanisms should consider **idempotency** and the possibility of causing side effects twice.

## 7. Termination Phase: Coordinated Stop vs. Abrupt Stop

A program may terminate because its work is done, a user requested exit, an administrator deployed a new version, the system needed to reclaim resources, or a critical error occurred. Two termination categories must be distinguished.

### 7.1. Normal or Coordinated Termination

When given a chance to terminate proactively, an application can usually:

1. **Stop accepting new work.**
2. **Signal a stopping state**, such as lowering the service's readiness.
3. **Complete or cleanly cancel remaining work**, possibly setting a deadline to avoid waiting forever.
4. **Persist or confirm state that must be saved**, finish transactions, or flush data as required.
5. **Close owned resources** such as files, sockets, connections, or handles; stop background threads/tasks where possible.
6. **Return exit result/status** to the launcher or manager, then yield control back to the environment.

This is a **practice pattern**, not a mandatory sequence. A tool with no open resources can exit almost immediately. A transactional system may need to roll back instead of commit. A service may allow critical work to finish within a time limit while non-essential requests are cancelled.

### 7.2. Forced Termination or Failure

If a program is forcibly killed, crashes severely, loses power, or the machine resets, cleanup code **may not run**. Operating systems usually have mechanisms to reclaim OS-managed resources of a terminated process, but that **does not mean**:

- All user data has been durably written.
- All network messages reached their recipients.
- Distributed transactions completed.
- External resources were automatically released according to business logic.
- Third-party service state was rolled back.

Therefore, correctness on termination must be designed **even for cases without a chance to run cleanup**. Techniques can include transactions, durable writes, checkpoints, lease-expiration detection, idempotent operations, and recovery on the next startup.

### 7.3. Exit Codes, Exceptions, and Signals Are Not the Same Thing

| Mechanism | General Meaning | Limits to Remember |
| --- | --- | --- |
| **Exit status / exit code** | Termination status reported by the program or environment to the caller. | Specific code meanings depend on system/application conventions. |
| **Exception / unhandled error** | An error not handled in scope that can stop a task or program. | Not every error causes the process to terminate. |
| **Signal / control notification** | Some operating systems provide a mechanism to send events/requests to a process. | Not every signal can be caught or handled; exact behavior depends on the OS. |
| **Forced termination** | An external agent ends execution without the program completing its stop sequence. | Cleanup hooks are not guaranteed to run. |
| **Host cancellation** | A host environment cancels a task or module. | Cancellation and cleanup rules depend on the host contract. |

On POSIX systems, for example, a request like `SIGTERM` is commonly used to give a process an opportunity to handle stopping, whereas `SIGKILL` cannot be caught by the process to run cleanup. This is a **concrete example from one OS family**, not a standard applicable to every runtime environment.

### 7.4. Resource Reclamation Does Not Erase All Traces

After a process terminates, the kernel can reclaim its address space, handles, and other process resources. However, written files, database records, sent messages, and logs can still persist. On some operating systems, a terminated process may even retain a small status record until the parent process or manager collects its exit status.

Saying "the application exited" should be understood as **the execution context under consideration has ended**, not that all out-of-process resources also vanished.

## 8. Walkthrough Example A: Command-Line Tool Processing a File

Suppose a tool takes a path, reads data, computes a sum, and prints a report. Language-neutral pseudocode:

```text
function main(arguments):
    input_path = parse_input_path(arguments)
    input_handle = open_for_read(input_path)

    try:
        total = 0
        while has_next_record(input_handle):
            record = read_next_record(input_handle)
            total = total + value_of(record)

        print("Total:", total)
        return SUCCESS
    on recoverable_input_error as error:
        report_error(error)
        return INPUT_ERROR
    finally:
        close_if_open(input_handle)
```

The names `try`, `finally`, and function names in the pseudocode only express the **concept of structured resource handling**, without requiring a specific language syntax. Closing the handle only runs if the program still has an opportunity to execute the cleanup block.

Lifecycle analysis:

| Phase | Activity | Outcome or Event |
| --- | --- | --- |
| Preparation | Suitable artifact and input data exist; read permission is granted. | Eligible to attempt execution. |
| Startup | System creates context, loads code, program receives arguments. | Enters `main`. |
| Operation | Opens file, reads each record, updates total, prints result. | May alternate between CPU and I/O waits. |
| Normal termination | Closes handle and returns success status. | Caller knows the work completed. |
| Error termination | Cannot open file or data is corrupted. | Reports error, tries to close opened resources, returns error status if possible. |

**Runtime errors** can appear both during initialization and during processing: missing file, lost read permission, insufficient memory, or malformed data. Successful compilation does not prove these conditions hold at runtime.

If the tool is terminated right before writing the report, one should not assume the report was completely saved. Tools requiring durable output can use temporary files, appropriate flushing, and file-replacement operations according to the guarantees of the filesystem in use.

## 9. Walkthrough Example B: Service Continuously Receiving Requests

A service differs because the termination point is not known in advance after handling a request:

```text
function service_main(config):
    resources = initialize_required_resources(config)
    listener = open_listener(config.endpoint)
    mark_ready()

    while not shutdown_requested():
        request = wait_for_next_request(listener)
        if request exists:
            dispatch_or_handle(request)

    mark_not_ready()
    stop_accepting_new_requests(listener)
    finish_or_cancel_inflight_work_with_deadline()
    flush_and_close_owned_resources(resources)
    return STOPPED
```

This is a logical model. In real implementations, a stop request may be delivered via signal, host callback, control API, or environment event; `wait_for_next_request` may need a wait-interruption mechanism so the service stops promptly. If initializing `listener` fails after other resources were opened, the startup-failure branch must also handle the resources already created.

### 9.1. Sequence Diagram for Coordinated Stop

```mermaid
sequenceDiagram
    participant M as Service Manager
    participant S as Service
    participant C as Client
    participant R as Dependent Resource
    M->>S: Launch request
    S->>R: Initialize required resources
    R-->>S: Ready
    S-->>M: Report ready
    C->>S: Send request
    S-->>C: Return result
    M->>S: Stop request
    S-->>M: Report no longer ready
    Note over S: Stop accepting new work, handle remaining work within limit
    S->>R: Finalize / close resources
    S-->>M: Termination status
```

The diagram only describes the **desired path**. The manager may enforce a shutdown timeout and forcibly terminate if the service fails to exit. Clients may disconnect; dependent services may stop responding; some work may have to be cancelled or re-queued.

### 9.2. Readiness, Liveness, and Restart

For long-running services, distinguish:

**Liveness:** whether the component is still operating according to monitoring criteria; failure may cause the manager to consider a restart.

**Readiness:** whether the component can currently accept new work as expected; failure may cause the system to temporarily stop routing new requests to it.

**Startup / initialization health:** whether initialization is making progress within expected bounds; it can be evaluated separately to avoid treating a starting application as broken.

**Restart policy:** when this execution terminates, the manager may create a new execution. Restarting **does not mean the same old process resumes from where it stopped**: state kept only in RAM is typically lost unless saved or recovered through another mechanism.

In particular, if a service repeatedly crashes during initialization, automatic restarts will not fix configuration or dependency errors. Retry policies usually need backoff and appropriate limits to avoid a continuous crash-restart loop wasting resources.

## 10. Lifecycle in Environments Without a Dedicated Process

### 10.1. Modules Running Inside a Host

A module in a browser, language virtual machine, or plugin host may go through:

1. The host exists and accepts the module.
2. The module is loaded, verified, initialized, and granted permissions/APIs.
3. The module handles events/tasks according to host mechanisms.
4. The host requests unloading or destroying the module; module-scoped resources are handled.

**The host can still stay alive** after a module terminates. Each execution request inside the host can have an even shorter lifecycle. Stopping a module should not be equated with stopping the entire process.

### 10.2. Firmware and Bare-Metal

In embedded systems without a general-purpose OS, a bootloader or hardware may transfer control to firmware. The program sets up necessary state itself, interacts with interrupts, sensors, and peripherals, and often runs a long-lived control loop.

The lifecycle can be:

```text
Reset / power-on
    -> Initialize hardware and memory regions
    -> Initialize application logic
    -> Processing loop / sleep mode / interrupt handling
    -> Reset, power-mode transition, or device power-off
```

One cannot assume a desktop-style loader, process ID, exit code, or kernel cleanup. Instead, one must consult device and firmware documentation and specific safety/resilience requirements.

### 10.3. Event-Driven or Batch Tasks

An event-driven platform may create many executions of the same logic, each handling one event and completing. The host environment may keep initialized state reusable across invocations, or create it fresh from scratch. Thus one must distinguish:

- **Environment/host lifecycle:** can span many invocations.
- **Single invocation lifecycle:** from receiving the event until response, error, or timeout.
- **Data lifecycle:** inputs, outputs, and side effects can outlive both.

When an invocation times out or is retried, one must consider whether the previous run already produced side effects. One cannot assume terminating an invocation automatically rolls back all changes outside the process.

## 11. Relationship Between Lifecycle and Resources

A resource may be tied to the entire process, a thread, a request, or another service. **Who creates the resource, who owns it, and who is responsible for closing it** are three critical questions.

| Resource | Where It May Be Created | When to Close or Reclaim | What May Persist After Program Stops |
| --- | --- | --- | --- |
| In-process memory | Startup or during processing | When no longer used or when process ends. | Data written elsewhere, not the process's RAM region. |
| File handle | Initialization or specific task | When no longer reading/writing; on process death the OS usually reclaims handles. | File contents written and persisted to storage. |
| Network connection | Startup or on demand | When work finishes or at shutdown. | Peer-side state, messages already received. |
| Background thread/task | Startup or when work arrives | When work ends, cancelled, or at shutdown. | Work handed off to an independent system may still continue. |
| Transaction | When beginning data changes | Commit or roll back per transaction mechanism. | Committed results or data needing recovery per storage system. |
| Temp files, external locks, leases | In any phase | Per resource policy; may need garbage collection/expiration mechanisms. | Files, leases, or out-of-process state depending on design. |

Closing resources early when no longer needed reduces the risk of exhausting handles, connections, and memory. Yet in the event of a crash or power loss, external resources not directly managed by the kernel may require **self-recovery mechanisms**.

## 12. Errors Can Occur in Every Phase

| Error Phase | Symptoms | Common Causes | Investigation Direction |
| --- | --- | --- | --- |
| Preparation | Incompatible artifact or missing dependencies. | Wrong ISA/ABI, missing packages, wrong build configuration. | Check artifact, libraries, and target environment. |
| Context creation/loading | Program fails to start. | Permissions, loader, executable format, quota. | Inspect launcher errors and system logs. |
| Initialization | Process exists but not ready. | Dependency connection failure, misconfiguration, blocked init. | Separate initialization steps and apply reasonable timeouts. |
| Operation | Wrong results, hangs, slowness, growing resource usage. | Logic bugs, deadlock, memory leak, I/O, external load. | Inspect thread/task states, logs, metrics, and profiles. |
| Coordinated stop | Takes too long to exit. | Unfinished work, waiting on I/O, task ignoring cancellation signal. | Check deadlines, cancellation mechanisms, and resource closing. |
| Abnormal stop | Crash or loss of unsaved data. | Unhandled error, forced termination, power loss. | Evaluate recoverability, transactions, logs, and checkpoints. |
| Restart | Repeated errors or lost state. | Dependency still failing, RAM-only data, overly aggressive retry loop. | Check durable data and restart/backoff policies. |

**The failure phase determines how to diagnose it.** For example, if a process has not yet been created, looking for a deadlock inside the application is usually not the first step. If a process is ready but the first request is slow, examine lazy initialization and first-load resources. If a service is forcibly stopped while processing a transaction, inspect storage state and recoverability rather than checking only the exit code.

### 12.1. A "Hung" Program Has Not Necessarily Stopped Running

A program may fail to return results because it is:

- Waiting on very slow I/O or I/O with no timeout.
- Waiting on a lock that another task never releases (deadlock).
- Busy in a CPU loop without making useful progress.
- Processing a long task without updating status.
- Alive in the main process while a required task has failed.

These situations require different measurements: CPU usage, I/O state, thread stacks, work queues, heartbeats, and timeouts. One should not conclude "dead" solely from an unresponsive UI.

### 12.2. Task Completion vs. Durable Write Completion

A write call may return once data enters a buffer without guaranteeing it resides on durable storage, depending on the API and system. Closing a handle does not automatically guarantee all external transactions have committed. Applications requiring high durability guarantees must choose mechanisms compatible with their **filesystem, database, protocol, and power-loss conditions**.

## 13. Observing Lifecycle Metrics in Operations

To observe and optimize a program, one can measure the following milestones/information:

| Metric | Question Answered | Notes |
| --- | --- | --- |
| **Time to start** | How long from request until code starts running? | Need to define the process/host creation milestone. |
| **Time to ready** | How long until it can accept work? | Ready criteria must reflect essential functionality. |
| **Time to first result** | When does the first task complete? | May include lazy init, I/O, and connection overhead. |
| **Uptime** | How long has the current execution existed? | Does not mean it is processing well. |
| **Throughput and latency** | What are processing speed and latency during operation? | Look at p50/p95/p99 and concurrent load. |
| **CPU/RAM/handles/connections** | Are resources growing or shrinking over time? | Steady growth may be valid caching or a leak needing investigation. |
| **Shutdown duration** | How long to stop after a stop request? | Need to know if in-flight work remains. |
| **Exit reason / restart count** | Why did the program stop or restart? | Distinguish voluntary exit, failure, and system termination. |

These numbers are more meaningful when tied to **lifecycle milestones** and a **specific environment**. For instance, measuring startup once when the host is already warm versus running on a cold machine can lead to wrong conclusions.

## 14. Designing a Resilient Lifecycle

A reliable program cannot handle only the success path; it needs clear behavior when initialization fails or it is stopped unexpectedly. Principles:

1. **Define genuine readiness conditions.** Report ready only after essential dependencies are ready per the service contract.
2. **Establish resource ownership.** Every critical connection, handle, or task needs a clear close/cancel point.
3. **Allow controlled task cancellation.** Long-running work should have a mechanism to receive stop requests or deadlines within the environment's technical capabilities.
4. **Avoid absolute reliance on exit hooks.** Crashes, power loss, and forced kills can bypass cleanup hooks.
5. **Persist necessary state to durable systems.** Data living only in RAM can be lost when the process lifecycle ends.
6. **Design bounded retries with clear side effects.** When work can rerun, handle the possibility of partial completion in the prior attempt.
7. **Observe state transitions.** Record start, ready, error, stop request, termination milestones, and reasons where possible.

These principles apply to CLIs, servers, workers, GUI apps, host modules, and firmware at appropriate implementation levels. Specific mechanisms — signals, callbacks, interrupts, transactions, watchdogs, or schedulers — depend on the platform.

## 15. Common Misconceptions to Avoid

**"Having a process means the application is ready."** No. The process may be loading libraries, initializing connections, or stuck in a preparation step.

**"Using zero CPU means the program is not running."** No. A process may still exist, waiting on I/O or events and ready to wake when work arrives.

**"One application corresponds to exactly one process."** No. An application may span multiple processes; modules may share a host process; firmware may have no process in the general-purpose OS sense.

**"Program termination means all related work has ended."** No. Jobs delegated to other systems, independent background tasks, or externally persisted changes can continue/remain.

**"Running cleanup on exit is enough to prevent data loss."** No. Crashes, forced termination, and power loss may deny the application a chance to clean up; durability and recovery mechanisms are needed.

**"Exiting with success status guarantees all external systems received the data."** No. Exit status reflects program conventions and checks; I/O durability guarantees must be verified separately.

**"Restarting immediately resumes unfinished work."** Not by default. A new run typically needs to recover from checkpoints, queues, or previously prepared durable data.

## 16. Self-Check Questions

**Scenario 1.** A service already has a process ID but cannot yet accept connections. What phase is it in and what should be checked?

It may be **initializing** or may have failed in an initialization step. Check loader/host status, configuration, sockets, dependencies, logs, and readiness criteria. A process ID only indicates a process exists; it does not prove the application is ready.

**Scenario 2.** A CLI tool takes 20 seconds to read a file while using very little CPU. Can we conclude the CPU is too weak?

Not yet. The program may be **waiting on I/O** from storage, network, or another system. Measure wait time, bandwidth, and resource status before judging the CPU.

**Scenario 3.** A service receives a stop request and immediately closes connections while requests are still in flight. What is the risk?

In-flight requests may be interrupted, return errors, or leave incomplete side effects. Coordinated shutdown typically requires stopping new work, completing or cancelling in-flight work within a deadline, and only then reclaiming related resources.

**Scenario 4.** A program opens an output file and loses power before finishing writing. Why can we not rely on the cleanup block?

Because **there is no guarantee cleanup code runs after power loss**. Appropriate durable writes, temporary files, transactions, or recovery mechanisms must be considered.

**Scenario 5.** A module is unloaded while the host application stays open. Has the program stopped?

One must clarify **which unit is being considered**. The module lifecycle has ended; the host lifecycle continues. Using the term "program" requires stating this context.

## Summary

The lifecycle of a single execution can be understood through four phases: **preparation → startup → operation → termination**. Preparation establishes the conditions for the program to run; startup loads code and creates initial state; operation covers both computation and waiting for data/events; termination handles stopping and reclaiming resources where possible.

Phase boundaries shift by execution model. A native program, a host module, a continuous service, and firmware can have very different lifecycle units. What must remain consistent is **identifying who manages the execution context, how readiness is measured, where work progresses, who owns resources, and what happens if the program cannot terminate cleanly**.

Understanding these points enables accurate analysis of startup failures, runtime incidents, performance issues, and post-termination recoverability.