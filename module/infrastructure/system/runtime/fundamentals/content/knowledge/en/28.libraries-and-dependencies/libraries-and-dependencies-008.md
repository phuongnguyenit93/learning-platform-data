# Initializing and Shutting Down Libraries in Dependency Order

## 1. Why do initialization and shutdown order matter?

A program typically uses many libraries simultaneously: logging, configuration, caching, networking, databases, plugins, or platform components. These libraries are not completely independent. Library A may need logger B to record errors; B may need configuration C; C may need filesystem or allocator D.

If A initializes before B is ready, A might invoke a service that does not yet exist. If B shuts down while A is still using B, the program can crash, deadlock, or access freed resources. Therefore, library lifecycles must obey dependency relationships:

- **Initialization:** the service-providing component is initialized before the component that consumes it.
- **Shutdown:** the consuming component is stopped before the service-providing component.

This rule looks simple, yet must also account for transitive dependencies, partial initialization failures, multiple callers requesting init, concurrent shutdown, asynchronous callbacks, and dynamically loaded/unloaded plugins.

This lesson belongs to the **Libraries and Dependencies** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independently of Programming Languages**. Runtime here denotes the runtime of programs and software in general, not belonging to a single programming language. The principles apply to static libraries, dynamic libraries, plugins, internal services, runtimes, processes, and embedded systems; concrete loader mechanisms or APIs depend on the platform.

After this lesson, you will be able to:

- Model dependency relationships across libraries as a graph.
- Determine valid initialization order using topological ordering.
- Shut down components in reverse initialization order.
- Handle transitive dependencies, optional dependencies, and dependency cycles.
- Design stateful init/shutdown and partial-failure handling.
- Manage multiple init requests via reference counting or ownership scopes.
- Avoid races, deadlocks, and reentrancy during init/shutdown.
- Manage lifecycles of plugins and dynamically loaded libraries.
- Wait for callbacks, workers, and asynchronous resources to finish before unloading.

## 2. Dependency relationships between libraries

Suppose library A needs to call B's API. We say **A depends on B**. B is A's dependency; A is B's dependent/consumer.

Examples:

- An HTTP client depends on a TLS provider for secure connections.
- A database adapter depends on a connection pool.
- A connection pool depends on a network runtime.
- All of these may depend on logging and configuration.

When drawing a graph, agree on edge direction. In this lesson, an edge A → B means **A depends on B**. Thus, B must be ready before A.

~~~mermaid
flowchart TD
    A["HTTP client"]
    B["TLS provider"]
    C["Network runtime"]
    D["Logging"]
    E["Configuration"]
    A --> B
    B --> C
    A --> D
    B --> D
    C --> E
    D --> E
~~~

The graph reveals both direct and transitive dependencies. The HTTP client does not call configuration directly in this example, yet still depends transitively on configuration through the network runtime and other components.

## 3. Dependency graphs are typically DAGs

A **directed acyclic graph (DAG)** is a directed graph containing no cycles. When a dependency graph is a DAG, nodes can be arranged in a linear order such that every dependency is processed before its dependents.

Under the convention where A → B means A requires B, initialization proceeds from nodes with no uninitialized dependencies at the tail of edges toward consumers. In other words, B initializes before A.

Example:

~~~text
Application -> HTTP client
HTTP client -> TLS provider
TLS provider -> Network runtime
Network runtime -> Configuration
~~~

A valid initialization order:

~~~text
Configuration
Network runtime
TLS provider
HTTP client
Application
~~~

Independent nodes with no dependencies between them can be initialized in any permitted order, or concurrently if their initialization routines are thread-safe and have no hidden dependencies.

## 4. Topological ordering

**Topological ordering** is a linear ordering of nodes in a DAG ensuring every dependency appears before its dependents. It can be computed using Kahn's algorithm or DFS.

With A → B meaning A depends on B, the algorithm tracks how many uninitialized dependencies each node still has:

1. Find nodes with zero uninitialized dependencies.
2. Initialize those nodes.
3. Mark them ready and update their dependents.
4. Repeat until all nodes are processed.
5. If unprocessed nodes remain, the graph contains a cycle or unresolved dependency.

~~~mermaid
flowchart TD
    A["Read dependency graph"]
    B["Find libraries with no uninitialized dependencies"]
    C{"Any node ready?"}
    D["Initialize node"]
    E["Mark ready, update dependents"]
    F{"All processed?"}
    G["Initialization order complete"]
    H["Cycle or failed dependency detected"]
    A --> B --> C
    C -->|"Yes"| D --> E --> F
    F -->|"No"| B
    F -->|"Yes"| G
    C -->|"No"| H
~~~

If edges are drawn from dependency → dependent, the algorithm reads in-degrees directly. What matters is not arrow direction, but applying the ordering rule consistently.

## 5. Initializing dependencies first

When initializing a library, all of its required dependencies must reach a ready state per contract. A lifecycle coordinator might perform:

~~~text
initialize(module):
    for dependency in module.dependencies:
        initialize(dependency)

    if module.state == Ready:
        return success

    result = module.init()
    if result == success:
        module.state = Ready
        return success

    return failure
~~~

This is illustrative pseudocode. Real implementations must handle concurrent callers, cycle detection, partial failures, reference counting, and cases where a dependency was already initialized by another owner.

### 5.1. Direct and transitive dependencies

If A depends on B and B depends on C, A needs C ready even though A never calls C's API directly. This is a transitive dependency.

If only direct dependencies are declared without tracking transitive dependencies, the system might accidentally shut down C while A still uses B and B still relies on C.

A dependency manager should manage the full closure of the dependency graph rather than letting individual libraries guess the state of underlying libraries.

## 6. Shutting down in reverse order

If A depends on B, A must stop using B before B shuts down. Hence, shutdown order is typically the reverse of initialization order.

Example:

| Order | Initialization | Shutdown |
| ---: | --- | --- |
| 1 | Configuration | Application |
| 2 | Network runtime | HTTP client |
| 3 | TLS provider | TLS provider |
| 4 | HTTP client | Network runtime |
| 5 | Application | Configuration |

These two columns match execution order: initialization goes top to bottom; shutdown goes in reverse from bottom to top.

~~~mermaid
flowchart TD
    A["Application"]
    B["HTTP client"]
    C["TLS provider"]
    D["Network runtime"]
    E["Configuration"]
    A --> B --> C --> D --> E
    style A fill:#dbeafe,stroke:#2563eb,color:#111827
    style E fill:#dcfce7,stroke:#16a34a,color:#111827
~~~

The diagram shows the dependency chain where A needs B, B needs C, C needs D, and D needs E. During init, proceed from E up to A; during shutdown, proceed from A down to E.

### 6.1. Never shut down a dependency while consumers remain alive

If the HTTP client can still issue requests or the TLS provider still has active callbacks, the network runtime cannot be released safely yet. Consumer shutdown must stop accepting new work, finish/cancel active work, and verify no dependency accesses remain.

Only then may the dependency shut down.

## 7. Reverse order is not simply reversing an arbitrary list

Reverse order holds only if the initial list was a valid topological ordering and all lifetime relationships were modeled. If a hidden dependency was omitted, reversing the list will not protect it.

For instance, A calls callbacks registered with B, yet dependency metadata omits that relationship. The system might shut down B before A while A still holds B's callback context or handle.

Therefore, the dependency graph must capture:

- Directly called APIs.
- Callbacks and event subscriptions.
- Workers or tasks spawned by dependencies.
- Allocators, logging, schedulers, or event loops used during cleanup.
- Resources a module keeps referencing after init returns.

## 8. Lifecycle states of a library

Do not represent an entire lifecycle with a single `initialized` boolean. A clearer model:

- **Uninitialized:** init has not started.
- **Initializing:** init is currently in progress.
- **Ready:** init succeeded and requests can be served.
- **Failed:** init failed.
- **Stopping:** rejecting new requests and cleaning up.
- **Stopped:** shut down and no longer active.

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Initializing: init
    Initializing --> Ready: success
    Initializing --> Failed: failure
    Ready --> Stopping: shutdown
    Failed --> Stopping: cleanup partial state
    Stopping --> Stopped: cleanup complete
    Stopped --> [*]
~~~

Some modules allow retrying init after Failed or reinitializing after Stopped; others permit only one initialization per process lifetime. That rule must be documented explicitly.

## 9. Init must handle partial failure

An init function may execute multiple steps:

1. Allocate context.
2. Read configuration.
3. Create worker threads.
4. Open sockets or files.
5. Register callbacks.
6. Publish service as ready.

If step 5 fails, steps 1–4 have already created resources. You must not simply return an error and leak them.

~~~text
init_module():
    allocate context
    load configuration
    create worker
    open resource
    register callback

    if any step fails:
        unregister callback if registered
        close resource if opened
        stop/join worker if created
        free configuration/context
        return error

    state = Ready
    return success
~~~

Cleanup of partially initialized resources generally runs in reverse order of the init steps, since later steps may depend on resources from earlier steps.

### 9.1. Publish Ready only after all preconditions succeed

Do not set state to Ready early and then keep opening sockets or registering callbacks. Another thread could observe Ready and call APIs before setup finishes.

Perform initialization in a private/intermediate state, then publish Ready with proper synchronization. Callers waiting on init must observe all initialized state and data.

## 10. Failed init: roll back or retain error state?

Two common policies:

- **Rollback:** clean up all created resources and return to Uninitialized/Failed so retries are possible.
- **Sticky failure:** keep state Failed along with the root error; subsequent init calls return that error or require restarting the process.

Rollback fits when every step can be safely undone. Sticky failure fits when init causes irreversible side effects or the module cannot guarantee clean reinitialization after failure.

If a dependency was already initialized by another owner, the failing module must not shut down that dependency just because its own init failed. Release only the reference/ownership it acquired itself.

## 11. Shutdown must be multi-phase

Shutdown should not simply call a single destructor while traffic is still arriving. A typical sequence:

1. **Quiesce:** transition the module to stop accepting new work.
2. **Drain:** wait for in-flight work to finish within allowed limits.
3. **Cancel:** request cancellation of remaining tasks/timers/I/O per policy.
4. **Unregister:** detach callbacks, event subscriptions, and notification sources.
5. **Release:** close handles, free buffers, workers, and contexts.
6. **Publish stopped:** transition to Stopped state.

~~~mermaid
flowchart TD
    A["Ready"]
    B["Quiesce: stop accepting new work"]
    C["Drain / wait in-flight work"]
    D["Cancel remaining work"]
    E["Unregister callbacks and events"]
    F["Release resources"]
    G["Stopped"]
    A --> B --> C --> D --> E --> F --> G
~~~

Not every module needs every phase. However, if a module has active requests, callbacks, timers, or workers, explicit rules are required so resources are never freed while still in use.

## 12. Shutting down in dependency order

Suppose an application has this dependency graph:

~~~text
Application -> HTTP client -> TLS provider -> Network runtime
Application -> Logger
Logger -> Configuration
~~~

A valid initialization order could be:

~~~text
Configuration
Network runtime
Logger
TLS provider
HTTP client
Application
~~~

Shutdown must ensure:

- Application stops before the libraries it calls.
- HTTP client stops before TLS provider and network runtime.
- TLS provider stops before network runtime.
- Logger stops after modules that still need logging during cleanup.
- Configuration stops only after all consumers have finished.

If Logger and TLS provider are independent once Configuration is ready, their relative order may vary. What matters is respecting every dependency edge.

## 13. Optional and required dependencies

Not all dependencies are mandatory:

- **Required dependency:** without it, the module cannot operate properly; init must fail.
- **Optional dependency:** the module can run with degraded functionality or omit that feature.
- **Runtime-discovered dependency:** known only when loading plugins or reading configuration.
- **Platform dependency:** exists only on a specific platform or configuration.

Optional dependencies need clear fallbacks. For example, a metrics module might not be installed; the application keeps running without exporting metrics. Never silently ignore a dependency actually required for correctness.

The dependency manager must also know which edges are optional so topological ordering and failure propagation do not treat all failures identically.

## 14. Dependency cycles

A cycle occurs when A depends on B, B depends on C, and C depends back on A. No topological ordering can satisfy all dependencies simultaneously.

~~~mermaid
flowchart LR
    A["Library A"]
    B["Library B"]
    C["Library C"]
    A --> B
    B --> C
    C --> A
~~~

A cycle usually signals overly tight coupling or unseparated responsibilities. Do not try to work around it by calling init mutually and hoping a module is "ready enough."

### 14.1. How to break cycles

- Extract shared interfaces/protocols into a third module.
- Turn one dependency into a callback or dependency injection wired after init.
- Split init into two phases: allocate/register first, activate second.
- Invert the dependency using a consumer-owned interface.
- Merge modules that truly share one lifecycle into a single component.

Two-phase initialization is suitable only when the intermediate state is well-defined and requests are barred from using the module until activation completes.

## 15. Lazy initialization

Lazy initialization defers init until the component is first used. It cuts startup overhead and avoids creating unused dependencies.

However, lazy init must still obey dependency order. When A is invoked for the first time and requires B, the system must ensure B is Ready before A performs work needing B.

### 15.1. Concurrent first use

If multiple threads invoke A simultaneously for the first time, only one thread should run init; the rest wait for the outcome or receive the same error. Otherwise, the module might spawn two pools, two workers, or two unintended singleton connections.

Transitioning from Uninitialized to Initializing must be synchronized. Never use a non-atomic boolean or separate check-then-set in multithreaded code.

### 15.2. Lazy init and errors

If init fails, define whether subsequent calls retry or retain a sticky failure. Automatic retries may suit transient errors, yet can create tight load loops if the dependency is broken. Use backoff, retry caps, or fail-fast policies as appropriate.

## 16. Idempotency of init and shutdown

An init API may be called multiple times because multiple components depend on the same library. Define:

- Does init run once or increment a reference count on every call?
- Does a second init while Ready return success, bump refcount, or return an error?
- Does one shutdown decrement refcount or terminate immediately?
- Is shutdown while Uninitialized a no-op or an error?
- Does init during Stopping wait, fail, or start a new generation?

**Idempotent init** generally means repeated calls do not allocate extra resources or corrupt state. However, do not equate idempotency with reference counting; they are two distinct contracts.

An idempotent shutdown can permit repeated calls without double-freeing. Yet if an API uses refcounts, every release must still pair with an acquire; extra shutdown calls can underflow counts or stop a module other consumers still rely on.

## 17. Reference counting for shared dependencies

A single dependency may be used by multiple consumers. When both A and B need C:

1. A acquires C.
2. B acquires C.
3. C initializes once when its reference count rises from 0 to 1.
4. A releases C; count remains 1 so C stays Ready.
5. B releases C; count hits 0 so C shuts down.

~~~mermaid
flowchart TD
    A["A acquires C"]
    B["B acquires C"]
    C["C initialized<br/>refcount = 2"]
    D["A releases C<br/>refcount = 1"]
    E["B releases C<br/>refcount = 0"]
    F["Shutdown C"]
    A --> B --> C --> D --> E --> F
~~~

This is a conceptual model. Reference counts must be updated atomically/synchronized; concurrent acquire/release must neither initialize twice nor shut down prematurely.

### 17.1. Who increments and decrements references?

Each consumer should release only the reference it acquired. Never let one module decrement another module's reference or invoke global shutdown ignoring ownership.

A handle/scope can represent a dependency lease. When the consumer finishes, it releases the lease; the dependency manager determines when refcount reaches 0 and actually shuts down.

## 18. Dependency scope and process lifetime

Not every library needs per-request init/shutdown. Lifetimes can be partitioned:

- **Process lifetime:** core loggers, allocators, or runtime cores living until process exit.
- **Application scope:** services active for the application's lifespan.
- **Session/request scope:** short-lived transactions, contexts, or resources.
- **Plugin scope:** libraries alive only while a plugin is loaded.
- **Task scope:** resources bound to a task group and released when the scope closes.

Dependencies outliving consumers are usually easy to manage. If a consumer outlives its dependency, it risks accessing terminated resources.

A process-lifetime module might omit explicit shutdown if the OS reclaims all resources on exit. Yet if it owns threads, files, sockets, or critical data flushes, orderly shutdown remains necessary.

## 19. Dynamic libraries and loader dependencies

A dynamic loader manages dependencies at the binary level: finding shared libraries, loading modules, resolving symbols, and enforcing loader reference rules. However, the loader does not automatically understand business dependencies or runtime resources initialized after loading.

Distinguish:

- **Load/unload:** mapping or unmapping a binary module in the process.
- **Initialize/shutdown:** creating or freeing the module's runtime state.
- **Dependency resolution:** locating modules/symbols a binary requires.
- **Service dependencies:** runtime usage relationships across components.

A library may already be loaded yet uninitialized via its API. Conversely, a module may be logically shut down yet kept mapped by the loader because another module references its symbols.

## 20. Plugin loading and unloading

Plugins often carry their own dependencies and can be loaded/unloaded while the host keeps running. The host must:

1. Identify the plugin's dependencies.
2. Load required binaries.
3. Resolve symbols and verify ABI/version.
4. Initialize dependencies in order.
5. Initialize the plugin.
6. Publish the plugin as ready for requests.

When unloading:

1. Stop dispatching new requests to the plugin.
2. Unregister callbacks, routes, and event subscriptions.
3. Wait for running requests, callbacks, and workers to complete.
4. Shut down the plugin.
5. Shut down dependencies only if no other consumers remain.
6. Unload the binary after no code pointers or module objects remain in use.

### 20.1. Never unload while code pointers remain

Callback function pointers, vtables, destructors, or return addresses can point into plugin code. Unloading the binary while those references exist can cause subsequent calls to jump into unmapped memory.

Plugin unloading therefore requires a quiescence barrier: guaranteeing no thread is executing plugin code and no new callbacks can start.

## 21. Automatic library constructors/destructors

Some platforms and toolchains support constructors/destructors when shared libraries load/unload, or static object initialization before/after the entry point. While convenient for simple setup, this carries risks:

- Ordering across independent libraries may not match application expectations.
- Init may run before application logging/configuration is ready.
- Constructors may execute while the loader holds internal locks.
- Nested load/unload calls or complex I/O can deadlock.
- Init errors are hard to propagate back to callers via clear APIs.

For critical resources or error-reporting needs, explicit init/shutdown APIs offer tighter control. Keep automatic constructors minimal, free of heavy side effects, and compliant with platform limits.

## 22. Concurrency and reentrancy during init/shutdown

Init/shutdown may be invoked concurrently by multiple threads. Clarify:

- Can multiple threads call init simultaneously?
- Does a second caller wait for an active init or receive an InProgress status?
- Can shutdown run during init?
- Can callbacks during init call back into the same module's API?
- Can a dependency call back into a consumer before the consumer is Ready?

### 22.1. Reentrancy

An init routine may register a callback with a dependency, and the dependency invokes the callback synchronously during registration. That callback then calls an API of the module currently in Initializing. If the module is unready or holds an init lock, state corruption or deadlock can occur.

Resolve this by documenting whether callbacks fire synchronously during registration or only afterward; avoiding external calls while holding internal locks; and never publishing Ready before invariants hold.

### 22.2. Do not hold locks arbitrarily while awaiting dependencies

If module A holds lock A and calls init B, while B callbacks into A needing lock A, deadlock occurs. Dependency graphs do not prevent deadlocks caused by lock ordering or reentrancy.

Use state machines and conditions/events so callers wait without holding locks needed to advance init, and enforce cross-module lock ordering rules.

## 23. Asynchronous shutdown and quiescence

A library may own:

- Worker threads.
- Periodic timers.
- Pending socket I/O.
- Enqueued callbacks.
- Tasks or coroutines.
- Event-bus subscriptions.

Shutdown must await or cancel these activities before freeing contexts. Returning immediately from a shutdown call does not imply all workers have stopped.

An API may offer:

- Synchronous shutdown: blocks until cleanup completes.
- Asynchronous shutdown: returns a future/handle signaling completion.
- Split begin-stop and join: separates stop signaling from waiting for exit.
- Deadline shutdown: waits up to a limit before applying fallback policy.

Contracts must specify when a module counts as Stopped and when callers may safely free objects relying on it.

## 24. Failure propagation across dependencies

If dependency B fails init, dependent A cannot transition to Ready if A requires B. Errors must propagate up the dependency chain with full context:

~~~text
Application init failed
  because HTTP client init failed
    because TLS provider init failed
      because configuration was invalid
~~~

Error chains should preserve the root cause and append failing module/operation context. Avoid returning generic "initialization failed" messages that strip diagnostic clues.

If an optional dependency fails, the module may continue in degraded mode if its contract permits. Expose which capabilities are unavailable so callers do not assume full functionality.

## 25. Retrying init and recovery

Retrying is safe only if the module can return to a clean state after the previous failure. Before retrying, verify:

- Were partially created resources cleaned up?
- Are old workers/callbacks still running?
- Which dependencies are Ready and who holds references?
- Is the failure transient or a config/ABI incompatibility?
- Are backoff and retry caps needed?
- Is there a generation/version tag so stale callbacks cannot affect the new init?

Never retry in a tight infinite loop when the error is missing configuration or an incompatible dependency binary. Fix those root causes first.

## 26. Best practices for dependency lifecycles

1. Declare direct and transitive dependencies explicitly.
2. Use DAGs and topological ordering to initialize dependencies before consumers.
3. Shut down in reverse order and only after consumers are quiescent.
4. Detect cycles before executing init.
5. Distinguish required, optional, and platform-specific dependencies.
6. Use a state machine instead of a single `initialized` boolean.
7. Publish Ready only after init completes.
8. Clean up partial state in reverse order on init failure.
9. Define idempotency and reference counting clearly.
10. Synchronize concurrent init/shutdown and prevent reentrant deadlocks.
11. Wait for callbacks, workers, and I/O to finish before releasing dependencies.
12. Never unload plugins while code pointers or objects still reference the module.
13. Preserve error chains to pinpoint the root failing dependency.
14. Use explicit lifecycle APIs for critical resources.

## 27. Example of a minimal dependency manager

A dependency manager can track state and reference counts:

~~~text
acquire(module):
    lock lifecycle

    if module.state == Ready:
        module.refcount += 1
        unlock
        return handle

    if module.state == Initializing:
        wait until state changes
        retry acquire

    if module.state == Stopping:
        wait until Stopped
        retry or return error per policy

    module.state = Initializing
    unlock lifecycle

    for dep in topological_dependencies(module):
        acquire(dep)

    result = module.init()

    lock lifecycle
    if result == success:
        module.state = Ready
        module.refcount = 1
    else:
        module.state = Failed
    notify waiters
    unlock lifecycle

    if failure:
        release acquired dependencies in reverse order
        return error

    return handle
~~~

This is only an outline. A real implementation must address cycle detection, lock granularity, cancellation while waiting, exceptions, rollback, retry policies, and races between acquire and release.

Release can follow this pattern:

~~~text
release(module):
    lock lifecycle
    decrement module.refcount

    if refcount > 0:
        unlock
        return

    module.state = Stopping
    unlock lifecycle

    module.quiesce()
    module.drain_or_cancel_work()
    module.shutdown()
    release dependencies in reverse order

    lock lifecycle
    module.state = Stopped
    notify waiters
    unlock lifecycle
~~~

Do not hold the lifecycle lock while invoking external callbacks or waiting on workers if those activities might call back into the dependency manager.

## 28. Diagnosing init/shutdown ordering bugs

When an application crashes at startup/shutdown or plugin unload, check:

| Question | What to verify |
| --- | --- |
| Is the dependency graph complete? | Were callbacks, allocators, schedulers, or event buses omitted? |
| How is edge direction interpreted? | Does A → B mean A needs B or B needs A? |
| Is init order topological? | Are dependencies Ready before consumers? |
| Is shutdown order validly reversed? | Did consumers stop before dependencies? |
| Are there cycles? | Which modules initialize each other? |
| At which step did init fail? | Were partially created resources cleaned up? |
| Is state published safely? | Can another thread see Ready too early? |
| Are refcounts accurate? | Are there missing or extra acquire/release calls? |
| Are callbacks/workers still running? | Was quiescence reached before destroy/unload? |
| Do loader and runtime lifecycles differ? | Loaded binary does not imply Ready service. |

### 28.1. Common symptoms

- **Startup crash:** consumer invokes an unready dependency or constructors ran out of order.
- **Shutdown crash:** dependency freed before consumer.
- **Init runs twice:** concurrent first use unsynchronized or unclear singleton/refcount semantics.
- **Leak after init failure:** rollback missed workers, callbacks, handles, or dependency references.
- **Shutdown hang:** callbacks/workers fail to exit or lock ordering deadlocks.
- **Plugin unload crash:** function pointers, vtables, callbacks, or threads still active in the module.
- **Module never shuts down:** leaked reference counts or unreleased dependency leases.
- **Retries worsen state:** prior failed init did not clean up or reach quiescence before next attempt.

## 29. Common misconceptions

**“Whichever library loads first must initialize first.”** False. Binary load order and service initialization order are separate; init must follow actual dependencies.

**“Simply reversing the init list always produces valid shutdown.”** True only if the init list is a complete topological ordering with no missing dependency edges.

**“If init fails, nothing needs cleanup.”** False. Several resources may have been created prior to the failing step.

**“Calling shutdown once means the dependency has stopped.”** False if other consumers or references remain active.

**“Reference counts replace state machines.”** False. Refcounts track owner counts; state machines govern init/ready/stopping transitions.

**“Optional dependencies can be skipped silently.”** False. Callers need to know which capabilities are degraded.

**“Loader unload automatically stops plugin workers and callbacks.”** False. Host/plugin must quiesce activity before unloading code.

**“Synchronous shutdown is always safe while holding a mutex.”** False. Awaited callbacks or workers might need that exact mutex.

**“An acyclic dependency graph cannot deadlock.”** False. Lock ordering, callback reentrancy, and concurrent waits can still deadlock.

**“Idempotent init means shutdown can be called arbitrarily.”** False. Idempotency and reference counting have distinct semantics; extra releases can still be bugs.

## 30. Self-check scenarios

**Scenario A — Dependency order.** A depends on B, and B depends on C. What is a valid init order? **C, then B, then A.**

**Scenario B — Shutdown.** With the same graph, what is the shutdown order? **A, then B, then C**, after each consumer stops using its dependency.

**Scenario C — Transitive dependency.** A calls only B; B uses C. Must C stay alive while A operates? **Yes**, because A depends transitively on C through B.

**Scenario D — Partial init.** A module opens a file successfully yet fails callback registration. What must it do? **Unregister anything already registered (if applicable), close the file, free already-created resources in reverse order, and return an error.**

**Scenario E — Shared dependency.** Both A and B acquire C. A releases first. Should C shut down immediately? **No**, while B retains a reference; C shuts down only when the final ownership/reference is released.

**Scenario F — Cycle.** A needs B, and B needs A. Does a topological ordering exist? **No.** Break the cycle using interfaces, dependency injection, or two-phase initialization with an explicit contract.

**Scenario G — Concurrent init.** Two threads call singleton init simultaneously for the first time. What must be guaranteed? **Only one init executes; the other thread waits or receives the same outcome/error.**

**Scenario H — Plugin unload.** A plugin unregistered its callbacks, yet one callback is still running. Can the binary unload immediately? **No.** Wait for the callback and all threads executing plugin code to reach quiescence.

**Scenario I — Shutdown deadlock.** The host holds a lock and calls shutdown-and-wait; the worker needs that lock to finish. What happens? **Deadlock.** Release the lock before awaiting the worker.

**Scenario J — Retry.** Init failed, yet an old worker is still running. Should init retry immediately? **No.** Stop/clean up and reach a safe state before creating a new generation.

## 31. Key takeaways

If A depends on B, **B must be ready before A and A must stop before B**. Acyclic DAG dependency graphs permit computing init order via topological sorting; shutdown proceeds in reverse order. Transitive dependencies, callbacks, workers, allocators, and event subscriptions are all part of lifetime relationships, not merely direct API calls.

Use a state machine to distinguish Uninitialized, Initializing, Ready, Failed, Stopping, and Stopped; publish Ready only after init completes. On init failure, clean up partially created state in reverse order. On shutdown, stop new work, drain/cancel active work, await callback and worker quiescence, and only then release dependencies or unload modules. Reference counts, cycle detection, concurrency control, and failure propagation must be explicitly defined so library lifecycles remain safe across all runtimes and platforms.
