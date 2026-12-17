# Global State and Resources Held by Libraries

## Learning objectives

Within the **Libraries and Dependencies** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independently of Programming Languages**, this lesson helps you:

1. Distinguish process-wide global state, internal state of a library instance, per-thread state, and per-object/instance state.
2. Recognize the types of data and resources a library may retain implicitly after an API call.
3. Understand the lifecycle of initializing, using, closing, and releasing resources managed by a library.
4. Distinguish caller-owned, library-owned, borrowed, and shared resources.
5. Identify risks around thread safety, lazy initialization, callbacks, caches, background workers, and concurrent shutdown.
6. Understand why a library loaded multiple times or present in multiple copies can create separate state regions.
7. Design APIs with clear ownership, lifetimes, and cleanup rules.
8. Diagnose resource leaks, use-after-free, deadlocks, and errors that appear only on unload or process exit.

> **Scope:** Runtime in this module refers to the execution environment of **programs and software in general**, not belonging to a single programming language. Libraries may be statically linked, dynamically loaded, embedded in a runtime, or executed inside a process/service. Examples of file handles, sockets, threads, caches, callbacks, and allocators apply conceptually; concrete APIs depend on the operating system, loader, and library.

## 1. Libraries can retain state after a function returns

A library call may look very simple on the surface:

~~~text
result = library_process(input)
~~~

Yet internally, the library may:

- Store configuration in internal variables.
- Keep a cache for subsequent calls to reuse.
- Create a connection pool or hold open sockets.
- Start worker threads.
- Register callbacks with the operating system or runtime.
- Create timers, event subscriptions, or file watchers.
- Retain buffers, memory pools, or shared objects.
- Store authentication state, sessions, or tokens.
- Register handlers for signals, logging, or telemetry.

These items can persist after `library_process` returns. Calling a function to completion does not mean the library has finished using resources.

**Global state** is data or state accessed across multiple calls or components via a shared scope, rather than belonging solely to one invocation. **Library-held resources** are resources that the library created, took management ownership of, or registered for use, and must continue tracking throughout its lifecycle.

The two concepts frequently go together: global state often holds handles, pointers, reference counts, or metadata about resources the library is holding.

## 2. "Global" is global within what scope?

The word "global" easily misleads people into thinking only one copy of state exists across the entire machine. In reality, the scope depends on how the program is structured and loaded:

| Scope | Meaning | Example |
| --- | --- | --- |
| **Object/instance state** | Belongs to a specific created object or context | A client object with its own config and connections |
| **Thread-local state** | Each thread has its own copy of state | Per-thread error context or scratch buffer |
| **Library-instance state** | Belongs to one library instance inside a process/loader namespace | Internal cache or registry of a shared library |
| **Process-wide state** | Shared across a single process | A singleton registry accessed by multiple modules |
| **System/service-wide state** | Shared across multiple processes via a service or system resource | Daemon, database, or shared memory |

A global variable in a library is typically global only within the loaded instance/module scope, not automatically shared across every process.

Each process normally has its own address space. Two processes loading the same shared library typically have two separate copies of data state, even if code pages are physically shared by the operating system.

## 3. Global, static, and singleton state

A library may store state using:

- Global variables.
- File- or module-scoped static variables.
- A singleton initialized on first API invocation.
- Internal registries or managers.
- A single implicit context object created by the library.
- Thread-local storage.

Conceptual example:

~~~text
library:
    global_config
    global_cache
    global_connection_pool

initialize(config):
    global_config = config
    create_pool(global_connection_pool)

process(request):
    use(global_config, global_cache, global_connection_pool)
~~~

Callers may not see these variables in the API, yet they influence results and behavior across calls.

### A singleton is not always a single instance

A singleton usually means one instance within a defined scope. That scope may be:

- One process.
- One module or shared-library instance.
- One loader namespace.
- One runtime container.
- One application context.

If the same library is statically linked into two separate modules, each module may hold its own copy of global state. If the loader permits loading the same library into independent namespaces, each namespace may also maintain separate state.

Therefore, never assume a library singleton is process-wide unless the deployment mechanism guarantees it.

## 4. Per-instance state and explicit-context APIs

Instead of keeping everything in global state, a library can create an explicit context per client or session:

~~~text
context = library_create(config)

result_a = library_process(context, input_a)
result_b = library_process(context, input_b)

library_destroy(context)
~~~

A context may contain:

- Dedicated configuration.
- Dedicated cache.
- Dedicated connection pool.
- Counters and error state.
- Resources requiring deallocation.

Advantages:

- Callers know which instance is in use.
- Multiple independent configurations or tenants can be created.
- Lifecycle is easier to manage.
- Shutdown can be controlled per context.
- Fewer conflicts across independent usages.

The trade-off is that callers must manage the handle/context and must not use it after destruction.

### When does global state still make sense?

Global state may be appropriate for truly shared data such as:

- Immutable lookup tables.
- Post-initialization read-only metadata.
- A well-designed process-wide registry.
- A bounded shared cache with an explicit synchronization policy.

What matters is that scope, ownership, synchronization, and lifecycle are defined rather than left implicit.

## 5. Types of resources libraries commonly hold

| Resource type | Examples | Management responsibilities |
| --- | --- | --- |
| **Memory** | Buffers, objects, arenas, caches | Allocation, ownership, lifetime, deallocation |
| **File/resource handle** | File descriptors, file handles, device handles | Closing exactly once, error handling, permissions |
| **Network** | Sockets, connection pools, TLS sessions | Timeouts, closing connections, evicting broken connections |
| **Thread/task** | Workers, schedulers, background tasks | Stopping, cancelling, joining, or awaiting completion |
| **Timer** | Periodic timers, delayed callbacks | Cancelling timers and handling pending callbacks |
| **Registration** | Signal handlers, event subscriptions, file watchers | Unregistering before freeing callback state |
| **GPU/device** | Contexts, buffers, command queues | Synchronizing completion and releasing in order |
| **External session** | Database transactions, remote sessions, leases | Committing/rolling back, releasing, expiring, or renewing |
| **Global hook** | Logging hooks, allocator hooks, error handlers | Restoring previous configuration and avoiding conflicts |

Not every resource is released by a simple close call. Some require stopping active work, awaiting task completion, unregistering, flushing, rolling back, or sending messages to an external service.

## 6. Ownership: who is responsible for releasing?

A sound API contract must answer:

1. Who creates the resource?
2. Who owns the resource after the function returns?
3. Who is allowed to use or mutate it?
4. Who must close or free it?
5. When does the resource become invalid?
6. What happens if an operation fails midway?

Common models:

| Model | Meaning | Responsibility |
| --- | --- | --- |
| **Library-owned** | Library creates and retains the resource internally | Library closes/frees via shutdown or destroy |
| **Caller-owned** | Caller allocates and manages the resource | Caller maintains lifetime; library uses only per contract |
| **Ownership transfer** | One side transfers ownership to the other | Receiver assumes responsibility after transfer |
| **Borrowed/reference** | Library borrows the resource for a bounded time | Owner must keep the resource alive long enough |
| **Shared ownership** | Multiple parties share usage/lifetime rights | Requires reference counts, leases, or sharing protocol |

### Example: library accepting a buffer

~~~text
library_send(buffer, length)
~~~

This signature alone does not tell whether the library:

- Copies the data before returning.
- Borrows the buffer only for the duration of the call.
- Retains the pointer and reads asynchronously after returning.
- Takes ownership of the buffer and frees it itself.

This distinction is critical. If the library keeps the pointer for async sending, the caller must not mutate or free the buffer before completion. The API must clearly specify lifetime or provide a callback/future signaling when the buffer is no longer in use.

## 7. Lifecycle of library-held resources

A general lifecycle:

~~~mermaid
flowchart TD
    A["Uninitialized"] --> B["Initialize"]
    B --> C["State and resources created"]
    C --> D["Used via API"]
    D --> E["Stop accepting new work"]
    E --> F["Cancel / drain / await completion"]
    F --> G["Close and release resources"]
    G --> H["Shut down"]
~~~

Phases require clear rules:

- **Initialize:** allocate memory, read config, open handles, spawn workers.
- **Active:** accept requests, use caches and resources.
- **Quiescing:** stop accepting new work while allowing in-flight work to finish.
- **Draining:** process or cancel pending work items.
- **Shutdown:** close sockets, unregister callbacks, stop threads, and free state.
- **Destroyed:** context/module must no longer be accessed.

Do not lump everything into an unordered cleanup function. One resource may depend on another; for example, a worker needs the event queue to exit, a callback needs the object context to check state, and connections must close before the pool is freed.

## 8. One-time initialization and lazy initialization

A library can initialize global state:

- When the process loads the module.
- When the runtime invokes an initializer.
- When the caller explicitly calls an initialize function.
- On the first call to an API (lazy initialization).
- When creating the first context or object.

### Lazy initialization races

If two threads call an API for the first time concurrently, both may see uninitialized state and both allocate resources:

~~~text
Thread A: sees initialized = false
Thread B: sees initialized = false
Thread A: creates global pool
Thread B: creates global pool
~~~

The result can be leaks, overwritten handles, or two pools running simultaneously.

A proper thread-safe/one-time initialization mechanism is required. Never rely on a plain boolean if multiple threads can access concurrently.

### Initialization failure

Initialization can fail partway through:

1. Cache allocation succeeds.
2. Socket opens successfully.
3. Worker creation fails.

The library must free previously created resources and leave state consistent. Never let callers believe the library is ready when only part of its resources were created.

## 9. Thread safety of global state

If multiple threads call the same library, they may read/write global state or share resources concurrently.

Risks:

- Data races on unsynchronized variable updates.
- Overwritten caches or lost updates.
- Corrupted reference counts.
- Two threads closing the same handle.
- Concurrent connection usage violating contract.
- Shutdown occurring while another thread is inside an API call.

Common strategies:

| Strategy | How it works | Trade-offs |
| --- | --- | --- |
| **Immutable after init** | Read-only once initialized | Easy to share; config changes require new snapshots/versions |
| **Mutex/lock** | Protects shared state regions | Simple, yet introduces contention and deadlock risk |
| **Atomic state** | Atomic operations for suitable flags/counters | Cannot replace locks for multi-field invariants |
| **Thread-local state** | Each thread owns separate state | Reduces contention, yet raises memory and cleanup complexity |
| **Per-context state** | Each caller/instance owns separate state | Better isolation, yet requires context management |
| **Single-owner thread** | One dedicated thread mutates state; others send messages | Avoids direct sharing, yet needs queues and backpressure |

Library documentation should clearly state which APIs are thread-safe, which require serialization, and whether concurrent calls on the same context are permitted.

## 10. Reentrancy and callbacks into the library

A library may invoke callbacks registered by the caller. That callback may call back into the library:

~~~text
library_operation():
    lock(global_state)
    update_state()
    invoke_user_callback()
    unlock(global_state)
~~~

If the callback invokes another API needing the same lock, the program can deadlock. Even with a recursive lock, state may still be observed in a half-updated state.

Guidelines:

- Avoid invoking arbitrary callbacks while holding internal locks whenever possible.
- Finish updating invariants before dispatching callbacks.
- Snapshot data to pass outward, then release the lock before calling the callback.
- Specify whether callbacks run synchronously or asynchronously.
- Specify whether callbacks may call back into the API, destroy the context, or unload the module.
- Manage the lifetimes of callbacks and user data.

**Thread-safe** and **reentrant** are not synonymous. A function can be safe under concurrent calls from two threads yet unsafe when re-entered within the same call chain.

## 11. Global caches and registries

Libraries frequently maintain caches to cut access costs or registries to look up objects:

- DNS or metadata caches.
- Parse/compilation result caches.
- Token or credential caches.
- Plugin and handler registries.
- Handle-to-object mapping tables.
- Connection or session caches.

A global cache needs:

- Capacity bounds or an eviction policy.
- Invalidation rules when source data changes.
- TTLs or versions if entries can go stale.
- Synchronization when multiple threads update entries.
- Policies when a cached entry is currently in use.
- Cleanup mechanisms at shutdown.

### Caches can keep resources alive longer than expected

A cache entry may hold references to objects, file handles, connections, or plugins. Even after the caller drops the original object, the cache retains a reference so the resource is never freed.

This may be intentional, yet requires proper eviction and cleanup. Otherwise, the cache becomes a source of resource leaks.

## 12. Pools and reusable resources

Libraries may manage:

- Connection pools.
- Thread pools.
- Buffer pools.
- Object pools.
- Handle pools.

Pools avoid repeated creation/destruction costs and bound active resource counts. Yet pools also carry their own lifecycle and global state:

- Maximum capacity.
- Idle count.
- Borrowed resource count.
- Wait queues for acquisition.
- Acquisition timeouts.
- Policies for evicting broken resources.
- Shutdown closing policies.

If callers forget to release resources back to the pool, the pool can exhaust even while resources remain alive. If a resource is returned prematurely while an async operation still uses it, data corruption can occur.

## 13. Threads and background workers created by libraries

Some libraries spawn worker threads hidden from callers. Workers may:

- Send telemetry or logs.
- Maintain connections.
- Dispatch callbacks.
- Run periodic cleanup.
- Refresh caches or tokens.
- Receive device completions.

Thread resources go beyond stacks and CPU. Workers may hold queues, locks, sockets, timers, and references to other objects.

### Shutting down workers properly

A common sequence:

1. Transition library state to stopping.
2. Reject new work or stop enqueueing.
3. Send a stop signal to workers.
4. Wake workers if waiting on a queue.
5. Drain or cancel work items per policy.
6. Join/await worker exit.
7. Free queues, locks, buffers, and state accessed by workers.

Never free queues or global state before workers exit. While a worker still runs, it may access freed memory.

## 14. Timers, event registrations, and callback lifetimes

A library may register timers, signal handlers, file watchers, event subscriptions, or callbacks with another runtime.

Registration creates a long-lived relationship:

~~~text
register(callback, user_data)
...
unregister(callback)
~~~

Unregistering does not always guarantee that an active callback has finished. The callback might already be queued or currently executing.

Before freeing user data or an object context, know:

- Is any callback currently running?
- Are any callbacks pending in a queue?
- Does unregister wait for completion?
- Is a barrier, join, or completion acknowledgment needed?
- Can a callback re-register itself during shutdown?

A well-designed API states clearly whether cancel/unregister is best-effort or guarantees no new callbacks start after it returns.

## 15. Memory management across library boundaries

A classic bug is allocating on one side and freeing with a different allocator:

~~~text
Library A: allocate object
Application B: free object
~~~

This can be unsafe if both sides use different allocators, heaps, runtimes, or debug rules.

Safer options:

- The allocating component provides a matching destroy/free function.
- The caller supplies the buffer and retains ownership per contract.
- Both sides share the exact same allocator under a documented rule.
- Use opaque handles and create/destroy APIs.
- Return data via caller-provided buffers or query-size-then-fill when suitable.

Ownership boundaries apply beyond memory allocators. File handles, sockets, GPU resources, and runtime objects must likewise be closed/freed via APIs matching the owning component.

## 16. Multiple copies of the same library

A process can accidentally contain multiple state instances of the same library:

- One dependency statically linked into the executable and another statically linked into a plugin.
- Two modules packaging two different versions of the same library.
- Loader loading the same shared library into independent namespaces.
- One process hosting multiple runtime instances or separate plugin hosts.

When this happens, there may exist:

- Two global caches not sharing data.
- Two singletons each believing it is the sole instance.
- Two logging/allocator/registry setups.
- Two copies of TLS or thread-local state.
- Two sets of background workers.

### Why does this matter?

Suppose module A registers a plugin into library copy A's registry, while module B queries library copy B's registry. Both call identically named functions yet cannot see each other's state.

Or an object is allocated by library copy A's allocator and freed by library copy B's allocator. This can corrupt heaps or trigger hard-to-reproduce crashes.

When designing plugins and dependency graphs, verify whether the library is shared as one instance or duplicated per module.

## 17. Unloading libraries and release ordering

Dynamic loading allows loading and unloading modules at runtime. However, unloading is safe only when no code or data of the module remains in use.

Before unloading, typically:

1. Stop accepting new calls.
2. Mark the context/module as shutting down.
3. Cancel or unregister callbacks and timers.
4. Stop background workers and await completion.
5. Complete or cancel I/O using library buffers.
6. Release objects, handles, and caches.
7. Confirm no function pointers or callbacks still point into the module's code.
8. Only then instruct the loader to unload the module.

~~~mermaid
flowchart TD
    A["Module active"] --> B["Stop accepting new API calls"]
    B --> C["Unregister callbacks / timers"]
    C --> D["Stop and join workers"]
    D --> E["Drain or cancel I/O"]
    E --> F["Release objects and resources"]
    F --> G["Confirm no remaining code references"]
    G --> H["Unload module"]
~~~

If unloaded while a thread is still executing library code, instruction addresses may become unmapped. If callbacks remain pending, they may jump into unloaded code.

### Finalizers do not replace controlled shutdown

Some runtimes support destructors, finalizers, or module unload hooks. Invocation ordering may not match dependencies across libraries, workers, or callbacks. Never rely solely on finalizers to release critical resources without an explicit shutdown contract.

## 18. Process exit does not replace business cleanup

When a process terminates, the OS typically reclaims many process-bound resources like address space, file descriptors, or socket handles. Yet process exit should not be treated as normal cleanup:

- Remote servers may still be processing received requests.
- Transactions may need rollback or status resolution.
- User-space buffers may still contain unflushed data.
- Devices may still be executing commands.
- External services may hold leases/sessions until timeout.
- Logs or telemetry may remain unsent.
- Shared memory or system-wide resources may have independent lifetimes.

Explicit cleanup lets the application finalize state, release resources in proper order, and avoid leaving external systems waiting on timeouts.

## 19. Fork, process creation, and global state

On some operating systems, spawning a child process via `fork` duplicates parent memory state via copy-on-write. That does not mean threads, locks, and background workers are duplicated into a valid state inside the child process.

If a library holds global mutexes, worker threads, or connection pools, the child process can inherit a locked mutex held by a thread that does not exist in the child. Calling the library between `fork` and `exec` can be hazardous unless the library explicitly supports it.

Rules to check:

- OS APIs for fork/process creation.
- Whether the library supports fork-safety.
- Whether connections and locks must be closed/reinitialized in the child.
- Whether workers should be created or libraries loaded only after the child process starts.

This is platform-specific; never assume all process-creation mechanisms copy or inherit resources identically.

## 20. Global configuration and cross-caller interference

A global configuration function can affect all callers sharing the same library instance:

~~~text
library_set_timeout(500 ms)
library_set_log_level(DEBUG)
~~~

If one component alters the timeout or log level, another component can be affected even without calling the configuration function.

Risks:

- Two tenants needing different settings.
- One request enabling debug mode and flooding logs for the entire process.
- One module swapping a global allocator hook or callback.
- Parallel tests leaking configuration state across tests.

If configuration must vary per caller, place it in a context/instance instead of mutable global state. If global configuration is unavoidable, establish clear update, synchronization, and effective-time rules.

## 21. Common bugs when managing library resources

| Bug | Cause | Potential consequence |
| --- | --- | --- |
| Resource leak | Failing to close handles or release objects | Exhausted file descriptors, sockets, memory, or pools |
| Double close/free | Both sides think they own the resource | Wrong handle closed or heap corruption |
| Use-after-free | Callbacks/workers access freed data | Crash or corrupted data |
| Init race | Multiple threads initialize global state simultaneously | Duplicate creation or inconsistent state |
| Shutdown race | Destroying while API calls are active | Deadlock, crash, or resource leak |
| Hidden background thread | Caller unaware library spawned workers | Process hangs on exit, holds resources too long |
| Callback after unload | Unregister does not await callback completion | Jumping into unloaded code |
| Cache pinning references | Broken eviction/cleanup | Objects or resources never freed |
| Cross-allocator free | Allocating and freeing in different allocators | Heap corruption or crash |
| Duplicate library instance | Multiple copies of state coexist | Inconsistent registries/caches/configs |
| Global config leakage | One caller mutates shared state | Unexpected impact on other components |
| Fork-unsafe state | Invalidly inherited locks/workers | Deadlock in child process |

## 22. Designing APIs for clear ownership

An easy-to-use library should document:

- Initialization functions and preconditions.
- Create/destroy functions for contexts or objects.
- Whether resources are caller-allocated or library-allocated.
- Which party is responsible for closing/freeing.
- Lifetime guarantees for borrowed data.
- Which APIs are thread-safe and reentrant.
- Whether hidden background threads or callbacks exist.
- Whether shutdown waits for workers/callbacks/I/O to finish.
- Conditions under which the module can be safely unloaded.
- Error handling during partial initialization or destruction.

### Prefer explicit contexts when multiple instances exist

~~~text
ctx = library_create(config)

library_set_option(ctx, option)
library_execute(ctx, request)

library_shutdown(ctx)
library_destroy(ctx)
~~~

Separating `shutdown` from `destroy` can be useful:

- `shutdown` stops work and releases external resources.
- `destroy` frees context memory once no references remain.

Not every library requires two separate functions, yet semantics must be explicit.

### Idempotent cleanup

Cleanup may be called across multiple error paths. Designing destroy/shutdown with explicit states and safe repeat handling reduces double-cleanup bugs. However, idempotent cleanup does not permit using a context after destroy; callers must still obey lifetime rules.

## 23. Observation and diagnostics

To know what a library is holding, expose metrics and diagnostic tools:

| Metric | Meaning |
| --- | --- |
| **Live object/context count** | Number of active contexts or objects |
| **Open handle count** | Open file/socket/device handles |
| **Pool in-use / idle / pending** | Pool resource utilization |
| **Worker thread count** | Threads managed by the library |
| **Pending callback/timer count** | Registered work not yet completed |
| **Cache size / eviction count** | Cache size and eviction activity |
| **Allocation/free count** | Balance between allocations and frees |
| **Shutdown duration** | Time to stop and drain resources |
| **Unload failure / busy reference** | Module still referenced or unable to unload |

### Investigation workflow

1. Identify the library instance and state scope.
2. Read the API's ownership/lifetime contract.
3. List all resources created or registered by the library.
4. Compare resource counts before and after each create/use/destroy cycle.
5. Check whether workers, callbacks, or timers remain running after shutdown.
6. Verify every error path performs matching cleanup.
7. Check whether multiple threads call init/use/shutdown concurrently.
8. Check whether multiple copies of the library or different allocators exist in the process.
9. Use platform-appropriate profilers, leak detectors, handle inspectors, or loader diagnostics.

A resource count that does not drop immediately is not always a leak: caches or pools may intentionally retain resources. Compare against policies and post-shutdown state.

## 24. Practical examples

### Example A — HTTP library retaining a connection pool

A caller creates an HTTP client. The library opens sockets, stores a connection pool, and may run a worker managing keep-alives. Subsequent requests reuse connections.

When the application stops, it must call `shutdown`/`close` on the client to stop new requests, close connections, and stop the worker. Merely dropping the reference to the client may not immediately close sockets if the library uses a cache or shared state.

### Example B — Logging library with global state

One module sets the log level to DEBUG. If the log level is global within the library instance, other modules sharing that instance may also emit DEBUG logs. Using per-component loggers/contexts enables isolated configuration and prevents cross-talk.

### Example C — Callback accessing user data

A caller registers a callback with a pointer to an object. When the callback is queued asynchronously, the caller destroys the object before the callback executes. The callback reads an expired pointer and causes a use-after-free.

The caller must unregister and await callback completion, or transfer ownership/hold a reference until no callbacks remain pending.

### Example D — Two library copies in a plugin host

An executable statically links version A of a library; a plugin packages version B. Each copy maintains its own registry and allocator. The host allocates an object with copy A, while the plugin frees it with copy B, causing a crash.

The solution is unifying allocation/deallocation, using opaque handles with matching destroy functions, or sharing a single runtime/library instance by design.

### Example E — Worker thread surviving shutdown

A library spawns a worker waiting on a queue. The shutdown function frees the queue without sending a stop signal or joining the worker. The worker wakes up and accesses the freed queue.

Shutdown must mark stopping, wake the worker, wait for the worker to exit, and only then free the queue and state.

## 25. Practical guidelines

1. **Define global scope:** process, library instance, context, or thread.
2. **Prefer per-context state:** avoid global mutable state when callers need independent configs.
3. **Document ownership:** state who creates, holds, closes/frees, and when lifetimes end.
4. **Synchronize init:** guarantee one-time initialization and roll back on partial init failure.
5. **Order shutdown:** stop accepting work, cancel/drain, await workers/callbacks, then free.
6. **Specify thread safety and reentrancy:** never leave callers guessing.
7. **Manage callback lifetimes:** unregister does not implicitly mean callbacks have stopped.
8. **Bound caches and pools:** enforce limits, eviction, releases, and metrics.
9. **Never mix allocators:** free via the component or allocator specified by contract.
10. **Check for duplicate library instances:** especially with static linking, plugins, or multiple dependency versions.
11. **Never unload early:** ensure no threads, function pointers, callbacks, or objects still use module code/data.
12. **Do not rely on process exit for cleanup:** handle transactions, flushes, remote sessions, and devices per contract.
13. **Check fork-safety:** use libraries after `fork` only as documented by the platform.
14. **Measure real resources:** handles, threads, pools, caches, callbacks, and shutdown durations.

## 26. Self-check exercises

**Question 1.** Is a shared library's global state necessarily shared across all processes?

**Suggested answer:** No. Each process typically has its own address space; library global data is instantiated separately per process/instance, even if code pages are physically shared.

**Question 2.** Why might a singleton inside a library not be process-wide?

**Suggested answer:** The library may be statically linked into multiple copies or loaded across multiple namespaces/instances, each keeping its own global state.

**Question 3.** What problem arises when a function accepts a buffer pointer without documenting lifetime?

**Suggested answer:** The caller does not know whether the library copies, borrows, or retains the buffer asynchronously; it might free or overwrite the buffer prematurely.

**Question 4.** Why must lazy initialization be thread-safe?

**Suggested answer:** Multiple threads can simultaneously observe uninitialized state and allocate duplicate or overwritten resources.

**Question 5.** Is thread-safe synonymous with reentrant?

**Suggested answer:** No. Thread-safety covers concurrent access across threads; reentrancy covers nested re-entry while a prior call is still active.

**Question 6.** Why might unregistering a callback not allow immediate freeing of user data?

**Suggested answer:** The callback may already be pending or executing; you must know whether unregister awaits completion or requires a barrier/join.

**Question 7.** Why should an object not be freed by a different allocator than the one that created it?

**Suggested answer:** The two sides may use distinct heaps or allocator metadata; use the matching destroy function or a clear ownership contract.

**Question 8.** What must be ensured before unloading a plugin?

**Suggested answer:** No calls, workers, callbacks, function pointers, or objects still use module code/data; resources must be stopped and freed in order.

**Question 9.** Does process exit replace explicit library shutdown?

**Suggested answer:** No. The OS reclaims many process-local resources, yet transactions, unflushed data, devices, and remote services may require explicit cleanup or state resolution.

## 27. Key takeaways

A library may retain **global state** and resources long after an API call returns: caches, registries, connection pools, sockets, worker threads, timers, callbacks, buffers, or external sessions. "Global" always has a concrete scope such as process, library instance, context, or thread; multiple copies of the same library can hold separate state sets.

Good design makes **ownership, lifetime, thread safety, reentrancy, initialization, and shutdown** explicit. When shutting down a library, stop accepting new work, cancel or drain callbacks/I/O, wait for workers to finish, and only then free state and unload modules. **Never release resources merely because the caller dropped a reference or a function returned; confirm all consumers have finished according to the contract.**
