# Initializing Allocators, Schedulers, and Required Runtime Services

When a program starts running, creating the process and loading code are only the first steps. Before the application can process work, the execution environment usually must prepare foundational components: where memory is allocated and managed, the mechanism for scheduling work, clocks and timers, error handling, I/O, synchronization, configuration, and services that other components depend on.

That preparation process is commonly called **runtime initialization** (or **runtime bootstrap**). It establishes the initial state so the rest of the program can operate under consistent rules. A failure during this phase can cause the program to stop before reaching business logic, hang, consume resources improperly, or report readiness too early.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding Runtime Independently of Programming Languages**. Runtime in this lesson is the runtime of **programs and software in general**, not tied to a specific language. Examples describe responsibilities and architectural sequences that can appear in native applications, virtual machines executing intermediate code, embedded engines, background services, browsers, or embedded systems.

## 1. What Is Runtime Bootstrap?

**Bootstrap** is the process of bringing a system from a minimal initial state to a state sufficiently ready to execute work. At the program level, runtime bootstrap may include:

- Establishing the process or runtime instance state.
- Setting up allocators and foundational memory regions.
- Preparing threading, synchronization, and task scheduler mechanisms.
- Initializing background services such as clocks, timers, I/O, error handling, logging, and module management.
- Loading configuration and registering required components.
- Checking mandatory dependencies and publishing readiness status.

Not every runtime has all of the components above. A small program may only need an allocator and a few system services; a large engine may have its own heap, task scheduler, event loop, module manager, GC, code cache, and many other services. A bare-metal program may have to set up almost the entire infrastructure that a multitasking operating system normally provides.

**Runtime initialization is not synonymous with the entire computer boot process.** Firmware and bootloaders prepare the machine; the OS initializes the kernel and system services; the loader creates the process environment; the runtime then sets up the services that the program or its engine needs. Layers coordinate, but they have distinct scopes.

~~~mermaid
flowchart TD
    H["Hardware and firmware"] --> O["Operating system / host environment"]
    O --> P["Create process and load program"]
    P --> R["Runtime bootstrap"]
    R --> M["Memory and allocators"]
    R --> S["Threads, synchronization, and scheduler"]
    R --> V["Timers, I/O, errors, logging, modules..."]
    M --> A["Application initialization"]
    S --> A
    V --> A
    A --> READY["Eligible to accept work"]
~~~

The diagram shows the layers of responsibility conceptually. In some designs, the runtime is linked into the application; in other designs, the host initializes the engine as a library or service. There does not necessarily exist a separate process named "runtime."

## 2. Why Must Initialization Follow an Order?

Runtime services often **depend on one another**. A scheduler needs to allocate structures for queues; a logger may need buffers; timers need a clock; asynchronous I/O may need a scheduler to wake tasks; a module manager may need an allocator and error handling.

If initialized in the wrong order, a service may call a component that is not ready yet. For example:

- The scheduler spawns worker threads before thread-local allocators or synchronization structures are set up.
- Logging allocates a dynamic object before the allocator is operational.
- Timers register callbacks into an event loop that has not been created yet.
- The module manager loads a component that calls a host API not yet registered.
- A service reports ready while mandatory dependencies are still initializing.

Therefore, a runtime typically builds a **dependency graph** rather than calling initialization functions in an arbitrary order.

~~~mermaid
flowchart TD
    C["Minimal config / baseline state"]
    M["Allocator and memory regions"]
    E["Error handling and minimal logging"]
    T["Thread and synchronization primitives"]
    S["Scheduler / event loop"]
    K["Clock and timers"]
    I["I/O service"]
    L["Loader / module registry"]
    A["Application initialization"]
    C --> M
    C --> E
    M --> T
    E --> T
    T --> S
    M --> S
    C --> K
    S --> K
    S --> I
    K --> I
    M --> L
    E --> L
    I --> A
    K --> A
    L --> A
~~~

This is an **illustrative graph**, not a fixed order. For instance, a single-threaded event loop may be initialized before the timer service; a minimal logger may operate using static buffers before the allocator; a runtime may use the OS scheduler instead of its own scheduler. The design must clearly state which dependencies are mandatory and which can be lazily initialized.

## 3. General Initialization Phases

A useful breakdown divides bootstrap into phases:

| Phase | Goal | Examples |
| --- | --- | --- |
| **0. Minimal state** | Able to perform some operations independent of dynamic services. | Entry point, static data, initial memory region, minimal error reporting. |
| **1. Memory foundation** | Allow components to allocate and manage memory regions per conventions. | Allocator, heap, arena, metadata, memory limits. |
| **2. Execution primitives** | Provide foundations for threads, locks, events, and synchronization. | Thread abstraction, mutexes, condition/events, atomics. |
| **3. Scheduling** | Allow queuing work and executing per policy. | Scheduler, worker pool, event loop, task queue. |
| **4. Runtime services** | Enable utilities needed by the engine and application. | Clock, timers, I/O, full logging, loader, signal/error services. |
| **5. Application and dependencies** | Set up configuration, modules, connections, and business state. | Reading config, creating components, data connections, optional preloading. |
| **6. Readiness** | Confirm the instance meets conditions to accept work. | Health/readiness checks, opening ports, registering with orchestrator. |

Not every runtime needs to pass sequentially through all seven phases. Some services can initialize in parallel once their dependencies are ready. Some are created lazily on first use. This table helps identify **preconditions and postconditions**, not enforce a single implementation.

## 4. Minimal State Before the Allocator Is Ready

A common question is: **if the allocator needs memory to initialize itself, where does it get its initial memory?**

The runtime typically needs an initial memory region or a lower-level allocation mechanism. That source can be:

- A static data region reserved inside the executable or image.
- The process stack and initial data set up by the loader.
- A memory region granted by the OS via system mechanisms.
- A memory region supplied by the host for an embedded engine.
- A fixed RAM region or firmware-provided region in an embedded system.

From this baseline memory, the allocator can build metadata, free lists, arenas, or other management structures. Therefore, **an allocator does not have to self-allocate everything from the very first byte**. A minimal bootstrap allocator can allocate monotonically, limit functionality, or strictly use reserved regions until the full allocator is initialized.

### 4.1. Bootstrap Allocator and Full Allocator

~~~mermaid
flowchart TD
    B["Initial memory region<br/>static / stack / host / OS"]
    BA["Minimal bootstrap allocator"]
    META["Create metadata and heap structures"]
    FA["Full allocator"]
    S["Other runtime services"]
    B --> BA --> META --> FA --> S
~~~

Some runtimes do not need two separate allocators; they can initialize the main allocator directly from the provided memory region. The bootstrap allocator concept helps explain the **circular dependency problem** when initialization itself requires memory.

Rules that must be defined:

- What size and access permissions does the initial memory region have?
- Which components are permitted to use it?
- Is freeing individual blocks permitted, or only allocating until the region is exhausted?
- When transitioning to the main allocator, do blocks already allocated remain valid?
- Do data or metadata need to be migrated between the two mechanisms?
- If the full allocator cannot be initialized, how does the runtime report the error and stop?

A dangerous design flaw is allowing an object allocated from the bootstrap allocator to be freed by an incompatible main allocator, or letting two allocators manage the same memory region without clear ownership conventions.

## 5. Initializing the Memory Allocator

A **memory allocator** is the component that manages requesting, partitioning, reusing, and freeing memory for a program or runtime. It typically provides an interface for other components to request memory regions of suitable size and alignment.

An allocator may manage:

- **Heap:** memory region serving objects whose lifetimes are not tied to a single function call.
- **Arena/region:** memory region allocated in groups where the entire region can be reclaimed at once.
- **Pool:** a group of blocks with predetermined sizes or traits, enabling reuse.
- **Thread-local cache:** per-thread regions or caches to reduce contention.
- **Metadata:** structures tracking used blocks, free blocks, sizes, alignment, and state.
- **Limits and statistics:** allocated memory volume, quotas, high-water marks, and error info.

### 5.1. What the Allocator Must Do During Initialization

A possible sequence:

1. Obtain baseline memory from the OS, host, or runtime configuration.
2. Validate size, alignment, address range, and limits.
3. Set up minimal metadata to partition and track regions.
4. Create heaps, arenas, or pools per policy.
5. Prepare locks or synchronization mechanisms if the allocator is shared across multiple threads.
6. Initialize per-thread caches if supported by the architecture; this step may need to wait for the thread subsystem.
7. Register the allocator in the runtime service registry for other components to use.
8. Publish readiness status and initial metrics.

Not every allocator has every step. A single-threaded allocator may not need locks; an allocator using static regions may not require OS calls; a GC-based runtime may manage its heap differently from a general-purpose allocator.

### 5.2. Alignment, Size, and Ownership

The allocator must respect the **alignment** required by objects or hardware. Returning insufficiently aligned memory can make certain operations incorrect, slow, or fault on specific platforms. Allocation sizes must also be checked for integer overflow when adding metadata, padding, and payload size.

Ownership is a crucial question: **who is responsible for freeing memory and via which mechanism?** A runtime may use explicit allocate/free conventions, reference counting, garbage collection, region lifetimes, or a combination. Regardless of mechanism, the bootstrap phase must ensure the allocator and lifetime-management services do not conflict.

### 5.3. Shared Allocators vs. Thread-Local Allocators

A shared allocator may require locks for safe multi-threaded access, but locks cause contention under heavy load. Some designs use per-thread caches or pools, then coalesce or return regions to the shared heap. In that case, the allocator must coordinate with the thread lifecycle: creating caches for new threads, handling thread exit, and not freeing regions still used by other threads.

### 5.4. When Allocator Initialization Fails

Causes can include insufficient memory regions, quota limits, invalid size/alignment, inability to create metadata, or allocation rejection by the OS/host. The runtime needs a minimal error-reporting path that does not depend on the failing allocator itself, such as fixed error codes, static buffers, or host logging.

**Do not continue initializing the scheduler and services that allocate many objects if an essential allocator is not operational.** Depending on the product, the runtime may halt completely, run in a restricted mode, or perform bounded retries.

## 6. Initializing Thread and Synchronization Primitives

Before a multithreaded scheduler operates, the runtime needs to know how to create or use foundational execution units. The operating system typically provides **OS threads** and synchronization primitives; the runtime can wrap them in its own API or use a different model.

Common components:

- **Thread abstraction:** how to create, name, monitor, and terminate threads.
- **Mutex/lock:** protecting shared state.
- **Condition variable/event/semaphore:** allowing waiting on a condition or signal.
- **Atomic operations:** updating state concurrently under appropriate memory ordering rules.
- **Thread-local storage:** per-thread private state, such as allocator caches or diagnostic info.
- **Thread registration:** registering threads with the runtime, profiler, GC, or scheduler if needed.

Not every runtime spawns OS threads itself. A single-threaded event loop may use the current host thread. An embedded engine may receive an executor from the host application. A bare-metal runtime may use interrupts or a schedule controlled by the firmware itself.

### 6.1. Determine Who Owns the Threads

When a runtime is embedded inside a host, the host might spawn threads and call into the engine. If the runtime spawns threads without knowing the host lifecycle, they may keep running after the host requests shutdown. Therefore, define:

- Who spawns the threads?
- Who has the authority to stop and join threads?
- How many threads is the scheduler permitted to use?
- Which threads are attached to allocator caches or runtime state?
- Are any callbacks invoked on host threads where blocking is forbidden?
- During shutdown, who guarantees threads no longer access memory regions about to be freed?

### 6.2. Synchronization Initialization Order

Synchronization primitives must typically be ready before creating multiple workers. If the scheduler uses mutexes or conditions to manage queues, these primitives must be verified beforehand. If the allocator requires locks, the ordering between the allocator and synchronization must be resolved using minimal baseline mechanisms or a lock-free allocator during the early phase.

**Do not assume every thread API can be used right from the entry point.** The runtime must specify which APIs are legal during bootstrap and which are valid only after the thread subsystem completes.

## 7. Initializing the Scheduler

The **scheduler** decides which work executes, when it is dispatched for execution, and under which policy. The term "scheduler" can refer to several different layers:

1. **OS scheduler:** the operating system's scheduler, dividing CPU time among system threads.
2. **Runtime task scheduler:** the runtime's scheduler, managing tasks, jobs, coroutines, or lightweight work atop one or more OS threads.
3. **Event loop:** mechanism receiving and dispatching events/callbacks, operating on a single thread or across multiple threads.
4. **Application scheduler:** application-specific logic deciding business ordering or work distribution.

These layers can coexist. A runtime task scheduler does not replace the OS scheduler: ultimately OS threads still must be scheduled onto CPUs by the OS. A runtime can also use the OS scheduler directly without a separate task scheduler.

### 7.1. Structures to Prepare

A scheduler may need:

- Work queues (global queues or worker-local queues).
- Task metadata, states, and priorities.
- Worker threads or host-provided executors.
- Mechanisms to wake workers when new work arrives.
- Timers or timer queues for delayed tasks.
- Policies for concurrency limits, backpressure, and fairness.
- Mechanisms for task cancellation, timeouts, and error handling.
- Statistics on queued, running, and completed tasks.

### 7.2. Scheduler Initialization Sequence

A safe sequence is typically:

1. Verify required allocator and synchronization primitives are ready.
2. Create queue structures and scheduler state.
3. Configure worker count policies, limits, and priorities.
4. Create worker threads or bind the host executor.
5. Initialize wake-up mechanisms, timers, and shutdown handling if they belong to the scheduler.
6. Verify workers are registered and capable of receiving signals.
7. Only then allow accepting normal tasks or publish the scheduler as ready.

Some designs spawn workers early but keep them waiting until all dependent services are ready. This prevents workers from executing tasks prematurely while the runtime is still initializing.

### 7.3. Do Not Start Work Prematurely

Suppose the scheduler starts running immediately upon creating workers. A module initialization task might be picked up before the module registry or host APIs finish registering. The result is hard-to-reproduce dependency failures because thread timing varies per run.

An architectural solution can be a **bootstrap barrier** or explicit scheduler states: **CREATED**, **INITIALIZING**, **READY**, **STOPPING**, **STOPPED**. Only tasks permitted during the bootstrap phase can run before the READY state. These states are examples; names and counts depend on the design.

## 8. How Do the Scheduler and Allocator Depend on Each Other?

These two components often form a bidirectional dependency:

- The allocator needs the thread subsystem to create per-thread caches or handle concurrency.
- The scheduler needs the allocator to create queues, tasks, worker metadata, and auxiliary stacks.
- When a worker starts running, it may need a thread-local allocator.
- When a worker exits, the scheduler must ensure related tasks and memory regions are reclaimed properly.

To break the dependency cycle, several strategies can be used:

| Strategy | How it works | Trade-offs |
| --- | --- | --- |
| **Bootstrap allocator** | Use a minimal region to build initial structures, then enable the full allocator. | Requires managing transition and lifetimes clearly. |
| **Scheduler-independent allocator** | Baseline allocator operates via simple mechanisms or OS locks. | May not be optimal for concurrent load. |
| **Single-threaded bootstrap scheduler** | Initialize services sequentially on the current thread, enable worker pool afterward. | Early phase does not utilize parallelism. |
| **Host-provided executor** | Runtime uses scheduler/allocator supplied by the host. | Must agree clearly on ownership, thread safety, and shutdown. |
| **Controlled lazy initialization** | Create extra caches or workers only once components meet requirements. | Must handle cost and errors on first use. |

No single strategy fits every runtime. What matters is drawing the **actual dependency graph**, finding cycles, identifying minimal primitives, and specifying the transition point from bootstrap to full operation.

## 9. Commonly Initialized Runtime Services

Allocators and schedulers are critical foundations, but a runtime may also need other services.

| Service | Role | Possible dependencies |
| --- | --- | --- |
| **Clock / time source** | Obtain current wall time or monotonic time to measure intervals. | OS, host, or hardware counters. |
| **Timer service** | Wake tasks at a specific timestamp or after a delay. | Clock, scheduler/event loop. |
| **I/O service** | Manage file, network, device, and asynchronous I/O operations. | OS APIs, scheduler, buffer allocator. |
| **Logging / diagnostics** | Record events, errors, traces, and metrics. | Buffers, clock, sinks, or host logger. |
| **Error / exception handling** | Standardize error reporting, unwinding, or propagating errors across boundaries. | Metadata, stack/frames, platform mechanisms. |
| **Module / loader service** | Load modules, resolve dependencies, manage symbols or plugins. | Allocator, filesystem/host APIs, error service. |
| **Configuration service** | Provide effective configuration, environment variables, and feature flags. | Config sources, parsers, security. |
| **Signal / event service** | Receive signals and events from host/OS and dispatch to appropriate components. | Threads, event loop, OS callbacks. |
| **Metrics / profiler** | Track CPU, memory, tasks, latency, and runtime activity. | Clock, buffers, sampling, and observability permissions. |
| **Security / capability service** | Manage permissions, sandboxes, and capabilities granted by the host. | Host policy, OS security, module loader. |

These services do not necessarily turn on simultaneously. An embedded runtime may receive a logger, clock, or I/O service from the host. A small native program may call OS APIs directly. A runtime may lack exception unwinding or a built-in profiler.

### 9.1. Clocks and Timers Are Not the Same Thing

A clock supplies time references; a timer service uses the clock to manage events triggered after a duration or at a timestamp. During initialization, distinguish:

- **Wall-clock time:** calendar time, which can be adjusted.
- **Monotonic clock:** time moving strictly in one direction for measuring durations/timeouts; should not be assumed to align with calendar time.
- **Timer resolution:** granularity and precision the platform can provide.
- **Timer dispatch:** how timer events are delivered to callbacks/tasks.

If timeouts are calculated using wall-clock time, they can be disrupted when the system clock changes. Runtimes should use the time source appropriate for each purpose and document limitations.

### 9.2. Logging and Error Handling in Early Stages

A failure in the allocator or scheduler can occur before the full logger is ready. Thus, runtimes usually need a **minimal error-reporting path**: fixed error codes, static buffers, writing to the host, or a safe-stop mechanism.

Once full logging and diagnostics are initialized, richer detail can be recorded. Never let bootstrap errors go silent just because the logger is not up yet. Also avoid having the logger call back into a failing allocator/scheduler, creating loops or deadlocks.

## 10. Initializing Services by Dependency Graph

Each service should specify at least four things:

1. **Preconditions:** what must be ready before calling the initializer?
2. **Initialization action:** which resources does the initializer create, register, or verify?
3. **Postconditions:** upon success, what does the component guarantee?
4. **Failure/cleanup:** if it fails midway, which resources must be reclaimed and which state published?

Examples:

| Service | Preconditions | Postconditions on success |
| --- | --- | --- |
| Allocator | Valid baseline memory region; minimal error path. | Can allocate/free according to the defined contract. |
| Thread primitives | Allocator or baseline metadata region; host thread API available. | Required mutexes/events/TLS are usable. |
| Scheduler | Allocator, thread primitives, policy. | Can accept and dispatch tasks per published state. |
| Timer | Clock, scheduler or event loop. | Can register and dispatch timers. |
| I/O service | OS/host I/O API, buffers, executor. | Can perform declared I/O types. |
| Module loader | Allocator, error handling, module policy. | Can load/resolve modules per contract. |
| Application services | Mandatory runtime services. | Business logic can start per application conditions. |

A registry can record each service's status, but the registry itself must be initialized using a simple baseline mechanism. Do not build a dependency management system so complex that it requires the entire unready runtime to function.

## 11. Sequential, Parallel, and Lazy Initialization

### 11.1. Sequential Initialization

Services are initialized in a defined order. This is easy to understand, easy to debug, and well-suited for tightly coupled components. Conversely, startup can take longer if multiple independent services could initialize concurrently.

### 11.2. Parallel Initialization

When the dependency graph shows two services do not depend on each other, the runtime can initialize them concurrently. For example, reading certain configs and preparing clock sources can proceed in parallel if they do not share unguarded state.

Must handle:

- One initializer failing while another is still running.
- Whether shared resources need synchronization.
- Ordering of publishing the READY state.
- Canceling and reclaiming already-succeeded services if overall bootstrap fails.
- Whether logs and traces contain enough info to reconstruct actual execution order.

### 11.3. Lazy Initialization

A service is created upon first use instead of during bootstrap. This lowers startup cost and avoids creating unused components. However, the first request may bear creation overhead; additionally, multiple threads requesting it simultaneously for the first time can cause duplicate creation or race conditions without synchronization.

Lazy initialization is suitable when a service is not mandatory for readiness and can be created safely, with bounds and clear error handling. Do not use lazy init for essential resources if deferred creation makes system state unpredictable.

## 12. State Lifecycle of a Runtime Service

A service can follow a state lifecycle like this:

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Initializing: start bootstrap
    Initializing --> Ready: postconditions met
    Initializing --> Failed: initialization error
    Failed --> Initializing: controlled retry
    Failed --> Stopped: give up
    Ready --> Stopping: shutdown requested
    Stopping --> Stopped: stopped and reclaimed
    Stopped --> [*]
~~~

This is an illustrative state model. Some runtimes do not retry; some support reinitialization; some services have DEGRADED or PARTIAL states. What matters is **never publishing READY before postconditions are satisfied**, and preventing other components from using a service already in STOPPING.

If retries exist, specify which errors are retryable, wait intervals, maximum attempts, and conditions ensuring resources were reclaimed before retrying. Infinite retries during bootstrap can leave a process alive without ever serving traffic.

## 13. Handling Failures and Rollback During Incomplete Bootstrap

Initialization does not always succeed completely. For instance, the allocator and scheduler initialized, yet the timer service failed to register with the host. The runtime must know how to handle already-created resources.

A common strategy is **recording each succeeded step** and tearing down in reverse dependency order:

~~~mermaid
flowchart TD
    A["Initialize allocator"] --> B["Initialize synchronization"]
    B --> C["Initialize scheduler"]
    C --> D["Initialize timers"]
    D --> E["Initialize I/O"]
    E --> F["Bootstrap complete"]
    D -.->|"If failed"| X["Mark bootstrap FAILED"]
    E -.->|"If failed"| X
    X --> R1["Stop I/O and timers if created"]
    R1 --> R2["Stop scheduler and join workers"]
    R2 --> R3["Reclaim synchronization primitives"]
    R3 --> R4["Free runtime memory regions"]
    R4 --> Z["Report error via minimal path"]
~~~

The diagram illustrates the reverse-cleanup principle. Actual ordering must follow usage relationships: **do not free the allocator while workers can still allocate**, do not destroy mutexes while threads are waiting, and do not close the logger before cleanup steps needing logging have completed.

### 13.1. Distinguishing Rollback from Normal Shutdown

- **Bootstrap rollback:** tears down resources created during an incomplete initialization attempt, returning the runtime to a failed or retryable state.
- **Normal shutdown:** stops accepting new work, drains or cancels tasks per policy, stops workers, flushes data, and frees resources in order.
- **Crash/force termination:** application-level cleanup may not run; the OS usually reclaims process resources but does not guarantee external side effects are undone.

A well-designed runtime clearly specifies which services have idempotent cleanup, which tear down only once, and who owns host-supplied resources.

## 14. A Bootstrap Example in Pseudocode

The snippet below describes the **orchestration concept**, not belonging to a specific programming language and not an actual API:

~~~text
function bootstrap_runtime(host):
    state = create_minimal_bootstrap_state()

    if not initialize_minimal_error_path(state, host):
        return FATAL_BOOTSTRAP_ERROR

    if not initialize_allocator(state, host.memory_provider):
        report_minimal_error("allocator initialization failed")
        return FATAL_BOOTSTRAP_ERROR
    state.mark_ready("allocator")

    if not initialize_thread_primitives(state, host.thread_provider):
        goto rollback
    state.mark_ready("thread_primitives")

    if not initialize_scheduler(state, host.executor):
        goto rollback
    state.mark_ready("scheduler")

    if not initialize_clock_and_timers(state, host.clock):
        goto rollback
    state.mark_ready("timers")

    if not initialize_io_services(state, host.io_provider):
        goto rollback
    state.mark_ready("io")

    if not initialize_module_services(state, host.module_policy):
        goto rollback
    state.mark_ready("modules")

    if not validate_runtime_postconditions(state):
        goto rollback

    state.publish_runtime_ready()
    return SUCCESS

rollback:
    state.prevent_new_tasks()
    state.stop_io_and_timers_if_ready()
    state.stop_scheduler_and_join_workers()
    state.destroy_thread_primitives_if_ready()
    state.destroy_allocator_if_ready()
    report_minimal_error("runtime bootstrap failed")
    return FAILURE
~~~

In real implementations, the `rollback` label is merely control-flow notation. Cleanup stacks, scope guards, transaction-like initializers, or other mechanisms may be used. The key point is that each initializer must know **which resources were created** to clean up the right parts even when errors strike midway.

The example above also assumes timers depend on the scheduler, and I/O depends on the scheduler and allocator. Another runtime might lack those dependencies or use host services instead.

## 15. Runtime Initialization Across Environment Types

| Context | Runtime components possibly self-initialized | Components possibly provided by host/OS |
| --- | --- | --- |
| **Typical native application** | Allocator, logging, libraries, thread pool, timers, or custom services. | Process, virtual memory, OS threads, file/network APIs. |
| **Bytecode-executing VM** | VM heap, interpreter/JIT, call frames, GC, module registry, task scheduler. | Host process, memory, threads, OS file/network, and clock. |
| **Embedded engine in host app** | VM state, internal allocator, module registry, and task coordination if configured. | Allocator, executor, logger, clock, or I/O passed in by host. |
| **Browser / sandboxed environment** | Execution engine, heap, task/event scheduling, module state. | Host APIs, sandbox, browser/OS processes and services. |
| **Server service** | Worker pools, connection pools, caches, timers, metrics, module services. | Process/container runtime, OS, network stack, storage, and external services. |
| **Embedded/bare-metal system** | Static heap/pools, scheduler, timers, driver services, error path. | Firmware, bootloader, and partial hardware initialization. |

**A host-supplied component can still be registered and validated by the runtime during bootstrap.** For example, the host passes an already-running executor; the runtime must verify the executor satisfies the contract and register callbacks, rather than necessarily creating a new scheduler.

## 16. Common Design Flaws

### 16.1. Circular Initialization

A needs B to initialize, and B calls A before A is READY. Outcomes can include deadlocks, reading incomplete state, or recursive initializer calls. Analyze the dependency graph, split minimal interfaces, or use two phases: construct structures first, activate later.

### 16.2. Using an Unready Allocator

A logger or error handler dynamically allocates while the allocator is not yet operational, preventing the error from being reported. Provide a minimal error path and clearly restrict which APIs may be called in early stages.

### 16.3. Workers Running Before Runtime READY

The scheduler accepts tasks too early, and workers access uninitialized services or unpublished configuration. Use a bootstrap barrier, keep queues non-dispatching, or separate bootstrap tasks from normal tasks.

### 16.4. Concurrent Initialization Without Synchronization

Two threads initialize the same singleton/service concurrently, creating duplicate resources or overwriting state. Use a state machine, synchronization primitives, and clear thread-safety rules.

### 16.5. Incorrect Cleanup Order

The allocator is destroyed before workers, the logger is closed while cleanup still needs to log, or timers are freed while callbacks remain queued. Clean up in reverse dependency order, drain callbacks, and join workers before tearing down foundations.

### 16.6. Publishing Readiness Prematurely

Health checks verify only that the process exists, while the scheduler cannot dispatch yet or essential I/O is not operational. Readiness must rely on actual service postconditions, not merely a startup flag.

### 16.7. Infinite Retries or Unclassified Errors

Permanent configuration errors cause the runtime to retry endlessly, or transient errors are treated as fatal. Distinguish retryable, configuration, resource, and internal errors; enforce limits, backoff, and clear observability.

## 17. Observing and Diagnosing Bootstrap

When startup is slow, hangs, or fails, record milestones for each service rather than just logging "runtime starting."

A minimal event log might include:

~~~text
timestamp | component | event | duration | result | dependency
t0        | runtime   | bootstrap_started | -      | -       | -
t1        | allocator | initialize        | 12 ms  | ready   | memory_provider
t2        | threads   | initialize        | 3 ms   | ready   | allocator
t3        | scheduler | initialize        | 28 ms  | ready   | threads
t4        | timers    | initialize        | 2 ms   | ready   | clock,scheduler
t5        | io        | initialize        | 41 ms  | ready   | scheduler
t6        | runtime   | bootstrap_ready   | total  | success | all_required
~~~

This is hypothetical data. Real logs should use an appropriate clock to measure duration; avoid relying on wall-clock time that can be adjusted. Each event should carry a runtime/instance identifier to correlate with traces and metrics.

### 17.1. Recommended Metrics

- Total bootstrap duration and duration of each initializer.
- Count and capacity of bootstrap/heap/pool memory regions.
- Workers created, active workers, and thread creation errors.
- Tasks queued before/after scheduler READY.
- Timers, callbacks, and I/O requests registered.
- Retry counts, dependency errors, and wait times.
- Timestamps for initialized, ready, and start of accepting work.
- Cleanup status if bootstrap fails.

### 17.2. Quick Diagnostic Table

| Symptom | First place to check | Possibilities to consider |
| --- | --- | --- |
| Stops immediately after process start | Bootstrap log, minimal error path | Entry point, configuration, allocator, or first baseline service. |
| Hangs during scheduler initialization | Dependency graph, lock/thread traces | Deadlock, unregistered workers, allocator lock, or host executor. |
| Allocation error when creating workers | Allocator metrics, thread stack/metadata | Quota shortage, alignment, stack size, or dependency cycle. |
| Workers run but tasks make no progress | Queues, wake-ups, scheduler state | Scheduler not dispatching, timer/event not waking, tasks blocked. |
| Timers register but never fire | Clock source, timer queue, event loop | Wrong clock, scheduler unready, stuck callback. |
| I/O initializes slowly | Network/filesystem traces, dependency health | DNS, TLS, permissions, downstream connection, or retries. |
| Runtime reports ready yet first request fails | Readiness contract and app initialization | Missing business service or unhandled lazy init. |
| Shutdown hangs | Task/worker state, callbacks, and resource ownership | Waiting on workers, pending callbacks, locks, or unclosed resources. |

## 18. Safety Guarantees During Bootstrap

Bootstrap runs while the system is still incomplete, making protective rules even more critical:

- **Limit permissions:** request only necessary OS/host privileges; do not grant broad privileges merely for initialization convenience.
- **Validate inputs:** verify memory region sizes, configuration, worker counts, queue limits, and timer parameters before use.
- **Do not expose incomplete state:** services not yet READY must not be published as usable.
- **Keep ownership explicit:** specify who owns threads, buffers, handles, callbacks, and modules.
- **Restrict side effects:** bootstrap should not send notifications, execute transactions, or write unexpected real business data.
- **Maintain an independent error path:** allocator/logger failures must not strip the runtime of all ability to report root causes.
- **Bound retries and resources:** avoid loops consuming infinite CPU/RAM when dependencies are unavailable.
- **Protect shutdown ordering:** do not free foundational layers while tasks may still use them.

For runtimes executing untrusted code, define sandboxes/capabilities before allowing that code to execute. Initializing a VM does not automatically ensure the program is safely isolated; final access rights also depend on the host and OS.

## 19. Takeaways

**Runtime bootstrap** transitions a program from an initial state to a state with sufficient foundation for execution. The allocator provides memory management; thread and synchronization primitives establish the base for concurrent execution; the scheduler coordinates tasks; services like clocks, timers, I/O, logging, loaders, and error handling support runtime and application operations.

Three principles to keep:

1. **Initialize by dependencies:** each service must declare preconditions, postconditions, errors, and cleanup; avoid dependency cycles and premature READY publication.
2. **Distinguish responsibilities:** the OS scheduler schedules system threads; the runtime scheduler orchestrates runtime-level tasks; the allocator manages its memory regions; other services may be host-supplied.
3. **Design the failure path too:** bootstrap can stop midway, so know how to stop workers, cancel timers, reclaim resources, and report errors in a safe order.

These principles apply to the runtime of programs and software in general, independent of programming language. Understanding how allocators, schedulers, and baseline services are created explains why programs need startup time, why a service may be unready even when its process exists, and how to diagnose failures occurring before application logic begins.
