# Limits of GC Regarding Logical Leaks and Non-Memory Resources

Garbage Collection (GC) helps a runtime reclaim memory of objects no longer considered accessible under its management model. However, **no longer needed by business logic** and **no longer reachable from GC's perspective** are two different things. An object may have lost all practical value yet still be retained by a cache, callback, queue, or global reference. Conversely, a wrapper object may be reclaimed by GC while the socket, file handle, transaction, or device resource it represents still needs closing under a separate protocol.

This lesson belongs to the **Garbage Collection** chapter of **RUNTIME_FUNDAMENTALS**: understanding program and software runtimes in general, not tied to a single programming language. The focus is GC's limits when handling logical leaks and resources residing outside collector-managed memory, along with appropriate lifecycle designs and verification practices.

## Learning Objectives

After this lesson, learners can:

1. Explain how GC determines reclaimable objects based on reachability.
2. Distinguish unreachable objects, reachable yet no longer useful objects, and off-heap resources.
3. Identify logical memory leaks caused by caches, listeners, callbacks, queues, tasks, or registries holding references.
4. Explain why GC does not guarantee closing files, sockets, transactions, locks, threads, or device resources on time.
5. Evaluate limitations of finalizers, cleaners, and weak references.
6. Design deterministic cleanup using ownership, scopes, close/dispose, cancellation, and shutdown.
7. Measure heap retention and off-heap resource usage to locate leak causes.
8. Build lifecycle tests covering success, error, cancellation, and component shutdown paths.

## 1. What Does GC Reclaim?

GC is an automatic memory management mechanism. In the common tracing GC model, the collector starts from a set of **roots** (*GC roots*) and follows references to identify objects remaining reachable. Objects unreachable from roots under collector rules can be reclaimed.

GC roots may include:
- References held on thread stacks or in registers.
- Global variables and runtime data areas treated as roots.
- Runtime-managed handles or reference tables.
- Objects pinned, registered, or retained by runtime subsystems.
- Other environment-specific roots per execution model.

The actual root set depends on the runtime and collector. Not all memory in a process belongs to the GC-managed heap; native allocations, mappings, device buffers, and OS resources can lie outside that scope.

### 1.1. Reachability Is Not Business Utility

Suppose a request finishes yet a global registry still holds a reference to the request object. To GC, the object remains reachable and cannot be reclaimed. To business logic, the request is over and the data is no longer needed.

This is the core distinction:

| State | GC Sees | Business Need | Outcome |
| --- | --- | --- | --- |
| Object still in use | Reachable | Still needed | Must keep. |
| Object finished work, no references left | Unreachable | No longer needed | Can be reclaimed when the collector runs. |
| Object finished work yet still referenced | Reachable | No longer needed | GC keeps retaining it; potential logical leak. |
| Wrapper unreachable yet external resource unclosed | Wrapper can be reclaimed | Resource may still need cleanup | GC does not replace deterministic close/release. |

GC cannot deduce that an object is "no longer useful" just because the application finished a business step. For an object to become unreachable, the program must drop retaining references or change ownership structures.

### 1.2. Reference Graph and GC Roots

```mermaid
flowchart TD
    R["GC roots"] --> G["Global registry"]
    G --> A["Request A object"]
    A --> B["Data buffer"]
    R --> C["Active thread"]
    C --> D["Request B object"]
    D --> E["In-progress state"]
    A -.->|"work done yet still referenced"| L["Logical retention"]
```

The diagram illustrates an object no longer needed in business logic yet still reachable through a registry. GC must treat it as live because the reference still exists.

### 1.3. Unreachable Cycles and Algorithm Limits

A reference cycle does not necessarily cause a memory leak in every GC. Tracing collectors can reclaim an entire group of cyclically referencing objects if none of them remains reachable from GC roots. A pure reference-counting mechanism may fail to reclaim cycles if objects maintain each other's counts; some runtimes add a cycle detector or another mechanism.

Therefore, do not equate "has a reference cycle" with "GC definitely cannot reclaim it." Know which collector model is in use. In any case, a cycle can still be retained if an external root path points into it.

## 2. Logical Leaks in GC-Managed Memory

A **logical memory leak** occurs when a program retains an object or group of objects longer than genuinely needed. The object stays reachable so GC cannot reclaim it, even though the application no longer needs it.

Unlike explicit-allocation bugs from forgetting `free`, logical leaks can happen in runtimes with fully automatic GC. "Using GC" does not remove the responsibility of managing references.

### 2.1. Unbounded Caches

Caches hold references to accelerate access. Without size limits, expiration policies, or eviction, entry counts can grow with request volume or unique keys.

Example:

```text
global_cache[key] = result

// If keys keep changing and there is no eviction,
// old results remain reachable through global_cache.
```

The issue is not that a cache keeps data; that is its purpose. The issue is lacking bounded sizing and appropriate lifecycle policies.

Mitigations:
- Bound entry count or total bytes.
- Use eviction like LRU/LFU or policies matching access patterns.
- Configure TTLs if data has an expiration window.
- Distinguish process-level, session-level, and request-level caches.
- Avoid caching large objects when only a small subset of data is needed.
- Measure hit rates alongside retained size to evaluate benefit vs. cost.

TTL does not necessarily free entries right on time if expiration sweeps run periodically or only on access. Understand how the cache executes expiration.

### 2.2. Unremoved Listeners and Callbacks

A component registers a callback with an event bus, timer, or event loop. The registry holds the callback; the callback captures a closure/context; the context retains an entire object graph of a request or component.

```mermaid
flowchart LR
    R["Event registry"] --> C["Callback"]
    C --> X["Closure / context"]
    X --> D["Completed request object"]
    D --> B["Large buffers and data"]
```

If the component ends without unregistering the callback, the entire downstream graph stays reachable. This is a common form of logical leak in event-driven applications.

Required practices:
- Store registration tokens/IDs so unregistration is possible.
- Detach listeners when the owner finishes.
- Cancel timers and subscriptions.
- Wait for in-flight callbacks to complete before reclaiming context.
- Avoid capturing the full request if the callback needs only a small ID.
- Establish clear ownership rules between publishers and subscribers.

### 2.3. Queues Retaining Old Tasks

An unbounded queue can hold tasks, payloads, and closures longer than expected. Even when workers fall behind, tasks remain reachable from the queue.

Symptoms:
- Queue depth rises continuously.
- Oldest task age increases.
- Memory grows proportionally with queued tasks.
- Processing latency climbs even at constant arrival rates.

Mitigations:
- Bound queues and apply backpressure.
- Reject or defer work when full.
- Set deadlines and drop expired tasks per contract.
- Cancel invalid tasks.
- Avoid retaining large payloads when storing an ID or datastore reference suffices.
- Monitor wait times and payload sizes.

### 2.4. Global Registries and Collections

A registry used to look up components, sessions, objects, or callbacks can become a root retaining objects indefinitely if entry cleanup is forgotten.

Examples:
- Session tables failing to purge expired sessions.
- Plugin registries holding class metadata of unloaded plugins.
- Maps retaining every request ever processed.
- Debug collections holding objects after profiling ends.
- Listener lists accumulating across repeated re-initializations.

Define who can add/remove entries, expiration conditions, behavior when owners fail, and synchronization rules under concurrent access.

### 2.5. Thread-Local Storage and Per-Thread State

TLS or thread-local caches can retain large objects for as long as the thread exists. When a thread pool reuses long-lived workers, per-thread state can survive across many requests.

This is not always a bug: keeping reusable buffers can cut allocations. However, capacity must be bounded, sensitive state reset between requests, and data released when workers leave the pool or the pool shuts down.

### 2.6. Closures and Hidden References

A callback or task can capture variables from its enclosing creation environment. Even if callback code only uses one small value, the closure may capture an entire request, response, session, or large buffer.

When investigating, look beyond direct variables and trace the reference graph:
- Where is the callback stored?
- What does the closure capture?
- Are variables retained solely for debugging or retries?
- Do completed tasks remain inside a history list?
- Do exceptions or stack traces retain large contexts?

## 3. GC Does Not Manage All Process Memory

A process can use both GC-managed memory and off-heap memory. Runtimes often interact with native libraries, drivers, the OS, or devices; those components may allocate resources using separate mechanisms.

Examples:
- Native memory allocated by external libraries or allocators.
- Direct/off-heap buffers.
- Memory-mapped files.
- GPU buffers and accelerator resources.
- Shared memory regions.
- Network stack or I/O library buffers.
- Memory allocated by drivers or device subsystems.

A small wrapper object in the heap can represent a large native region. A heap snapshot may show few objects while the process consumes substantial off-heap memory.

### 3.1. Heap Usage and Process Memory Are Not the Same

| Metric | Reflects | May Miss |
| --- | --- | --- |
| Managed heap used | Objects inside the GC-managed heap currently counted as used. | Native allocations, device memory, some mappings. |
| Heap committed/reserved | Heap regions reserved or committed by the runtime. | Does not directly show live payload size. |
| RSS / resident memory | Pages currently resident in RAM per OS accounting. | May include shared pages and non-heap memory. |
| Native/off-heap bytes | Memory outside the heap tracked by tooling or runtime. | May not cover every library/driver. |
| GPU/device memory | On-device memory reported by device tools. | Not necessarily shown in process heap metrics. |
| Handle/descriptor count | Number of open OS resource references. | Does not measure bytes directly, yet indicates resource retention. |

If the heap is stable while RSS grows, investigate native memory, mappings, allocator retention, thread stacks, device buffers, or external libraries. Do not assume rising RSS means GC has stopped working.

### 3.2. Native Wrappers and Underlying Resources

A wrapper might look like:

```text
Managed object: ImageHandle
    native_pointer -> native image buffer
    width
    height
```

GC can reclaim the wrapper when unreachable. However, the native buffer is freed only if:
- An explicit release/close operation runs.
- The runtime has a designed and executed cleanup mechanism.
- The underlying library has another ownership rule ensuring reclamation.

If the wrapper is reclaimed while the native allocation remains, the process can leak off-heap memory. If the wrapper is GC'd and a finalizer closes the native handle later, closing timing remains imprecise.

## 4. Off-Heap Resources Need Separate Cleanup

GC primarily solves object memory lifetimes within the collector's scope. Many resources have finite counts, external state, or timely closing requirements.

| Resource | Why GC Is Not Enough | Cleanup Typically Needed |
| --- | --- | --- |
| File handle | OS limits handle counts; files may hold locks or unflushed buffers. | Close, flush as required. |
| Socket | Holds connections, ports, kernel buffers, and protocol state. | Shutdown/close per protocol. |
| Database connection | Holds pool slots, sessions, and transactions. | Return to pool or close; commit/rollback transactions. |
| Transaction | May hold database locks and snapshots. | Explicit commit or rollback. |
| Lock/semaphore | Can block other threads or deadlock the system. | Unlock/release per ownership. |
| Thread/task | Holds stacks, scheduler state, and references. | Request stop/cancel, join/await, dispose per runtime. |
| Timer | Can keep firing callbacks. | Cancel and unregister. |
| Event subscription | Registry keeps retaining callbacks and subscribers. | Unsubscribe, wait for running callbacks if needed. |
| GPU/device buffer | Driver or device resource; commands may still be in flight. | Synchronize/fence before release. |
| Memory mapping | Underlying mappings and handles have separate lifetimes. | Unmap and close associated handles. |
| Process/child handle | May retain observation state or kernel objects. | Wait/join/close per API. |

Some wrappers provide finalizers/cleaners as a safeguard to avoid leaks when callers forget cleanup. However, never rely on that mechanism as the sole contract for resources needing prompt release.

### 4.1. Files and Descriptors

If an application opens a file per request without closing it, descriptor counts can climb to process or OS limits. GC can reclaim the file-representing object, yet does not guarantee the descriptor closes promptly.

Consequences:
- Opening new files fails.
- Temporary files persist longer than intended.
- File locks or state remain held.
- Written data may remain unflushed.

### 4.2. Sockets and Network Connections

Sockets are OS resources with protocol state. When no longer needed, close them per API and protocol. Merely dropping a wrapper reference does not guarantee:
- The connection closes on time.
- Final bytes have been transmitted.
- The peer receives close notification.
- The connection pool reclaims the slot.
- Tasks writing to the socket have stopped.

### 4.3. Database Connections and Transactions

A connection may be borrowed from a pool and need returning. A transaction needs committing or rolling back; having a wrapper GC'd cannot decide for the application whether a transaction should commit or roll back.

If a request finishes while keeping a connection, the pool can exhaust. If a transaction never ends, the database may hold locks or snapshots longer than expected.

### 4.4. Threads, Tasks, and Timers

A running thread can hold a stack and references to many objects. GC cannot arbitrarily kill an active thread just because an object is no longer desired by the application. A stop signal and join/await protocol are needed.

Timers or scheduled tasks can retain callbacks and contexts. Unless canceled, they continue holding object graphs and scheduling future work.

### 4.5. GPUs and Asynchronous Resources

A GPU command can keep reading a buffer after the CPU submits the command. Freeing the buffer as soon as its wrapper loses references can cause faults if the device has not finished accessing it. Fences, events, or synchronization per device API are needed before release.

## 5. Finalizers, Cleaners, and Limits of Automatic Cleanup

Some runtimes provide finalizers, cleaners, or callbacks invoked when an object is about to be reclaimed or when the runtime detects the wrapper is no longer held. These can act as fallbacks, yet carry serious limitations.

### 5.1. Non-Deterministic Timing

GC runs when the runtime deems fit under memory pressure and collector policies. An object becoming unreachable today may remain unprocessed right away. Hence, finalizers/cleaners may run late or fail to run in some process-exit scenarios.

Do not rely on finalizers to:
- Return connections to a pool right when a request ends.
- Release locks needed for other threads to proceed.
- Commit/rollback transactions on schedule.
- Flush critical data.
- Close sockets by a deadline.
- Free GPU resources right after the final command.

### 5.2. Finalization Can Extend Object Lifetimes

Some finalization models enqueue objects for processing before reclaiming their memory. That can lengthen object retention and increase memory pressure. If finalizers are slow or blocked, the finalization queue can back up.

Some runtimes even allow resurrecting references inside finalizers or have complex finalization orderings. Never build business logic depending on finalizer order or timing.

### 5.3. Errors Inside Finalizers

Finalizers usually run in a special context, potentially restricted in threads, ordering, exception handling, or API calls. If a finalizer blocks for long, performs I/O, or waits on locks, it can stall cleanup of other objects.

A finalizer may also lack context to know whether the resource was already closed by explicit cleanup. Wrappers need closed-state flags and proper synchronization if supporting both explicit close and fallback cleanup.

### 5.4. Finalizers Should Only Be a Fallback Layer

A better pattern:
1. The owner calls close/dispose explicitly upon completion.
2. Cleanup marks the wrapper closed to prevent dangerous duplicate operations.
3. Finalizers/cleaners, if provided by the runtime, handle only cases missed by callers.
4. Underlying resources are released with proper APIs and state is observable.
5. Tests verify the explicit cleanup path without depending on GC execution.

Not every runtime has finalizers or cleaners. This is an implementation choice, not a universal requirement of GC.

## 6. Weak References and Intentional Reference Retention

A **weak reference** lets code reference an object without necessarily keeping it alive under GC rules. It is useful for caches or secondary regenerable metadata.

### 6.1. Weak References Are Not Resource Cleanup

Weak references can keep a cache from acting as a strong root retaining objects indefinitely. Yet when an object is reclaimed, the weak reference only indicates the object is no longer available; it does not close sockets, cancel tasks, or unregister callbacks.

### 6.2. Weak Caches vs. Strong Caches

| Strong Cache | Weak-Reference Cache |
| --- | --- |
| Keeps objects alive until eviction or deletion. | Does not necessarily keep objects alive; GC may reclaim when no other strong references remain. |
| Predictable retention through explicit policies. | Cache item lifespan depends on GC. |
| Fits when the cache must guarantee data availability. | Fits regenerable data intended for reuse only if still alive. |
| Requires size bounds and eviction. | Still requires managing keys, metadata, and map sizing. |

Weak-key maps or ephemeron-like structures can avoid certain key/value retention cycles, yet semantics depend on the runtime. Do not assume an arbitrary weak map automatically resolves every reference graph.

### 6.3. When Are Weak References Useful?

- Caching objects that can be regenerated.
- Auxiliary metadata that should not extend the primary object's lifetime.
- Registries observing objects without owning them.
- Auxiliary links in graphs or instrumentation tools.

Do not substitute weak references for ownership when the application must guarantee a resource survives until work finishes. If an object can vanish at any time, callers must check and handle invalid references.

## 7. Designing Deterministic Cleanup

To manage off-heap resources and prevent logical leaks, define owners and cleanup milestones as soon as resources are created.

### 7.1. Clear Ownership

Every resource should have:
- An owner that creates or receives management responsibility.
- A list of borrowers or sharing rules.
- Usage start and end boundaries.
- Specific cleanup actions.
- Rules for errors, cancellation, or shutdown.
- Ownership transfer rules if needed.

| Question | Example Answer |
| --- | --- |
| Who creates it? | The request handler borrows a connection from the pool. |
| Who owns it? | The request scope owns the connection lease. |
| Who may use it? | Persistence steps within the request. |
| When is it done? | When the transaction finishes and queries end. |
| Who cleans up? | The request handler returns the connection to the pool on every exit path. |
| What if the request cancels? | Stop queries via API, roll back if needed, then return the connection. |

### 7.2. Scope-Based Cleanup

Patterns like RAII, context managers, `try/finally`, `defer`, or cleanup guards bind closing actions to scope boundaries. Names and syntax differ, yet the shared goal is cleanup across both normal exit and recoverable error paths.

```text
resource = acquire()

try:
    perform_work(resource)
finally:
    close(resource)
```

This is pseudocode. In environments offering scoped resource management, use runtime/API-supported constructs rather than hand-rolling error-prone cleanup logic.

### 7.3. Idempotent Close

A close operation can be designed so a second call does not corrupt state, provided the contract allows it. A wrapper may maintain Open/Closing/Closed states and synchronize so only one caller performs the actual release.

This helps when multiple error paths lead to cleanup. However, never blindly assume every close or release API is safe to call repeatedly.

### 7.4. Dependency-Ordered Cleanup

If B depends on A, terminate B before closing A.

Example:
1. Stop accepting new requests.
2. Wait for in-flight requests.
3. Stop workers using the connection pool.
4. Close the connection pool.
5. Detach registries and free metadata.
6. Shut down the component.

For asynchronous resources, wait for devices, callbacks, or workers to confirm stoppage before freeing memory they still reference.

## 8. Bounding Caches, Queues, and Registries

One way to prevent logical leaks is bounding structures capable of growing over time.

### 8.1. Caches

- Set max entries or max bytes.
- Configure clear eviction and TTL.
- Delete keys tied to session/tenant lifecycles.
- Monitor item age and size.
- Avoid retaining whole request objects if only a small result is needed.

### 8.2. Queues and Task Schedulers

- Set capacity limits.
- Apply backpressure.
- Enforce deadlines and cancellation.
- Purge completed tasks from history unless needed.
- Ensure exceptions/results do not retain large contexts long-term.
- Stop accepting new tasks when components enter draining.

### 8.3. Registries and Listeners

- Return subscription tokens upon registration.
- Tie subscriptions to owner scopes.
- Unregister when owners terminate.
- Check listener counts per component.
- Wait for running callbacks to finish before reclaiming contexts.

### 8.4. Sessions and Tenants

- Set TTLs and cap active session counts.
- Clear state on logout/expiration.
- Reclaim subscriptions, timers, and buffers tied to sessions.
- Prevent global caches from keeping entire graphs of closed sessions.
- Define cleanup procedures for abandoned sessions.

## 9. Diagnosing Logical Leaks and Resource Leaks

When observing rising memory or resource usage, identify the resource type before picking tools.

### 9.1. Classifying Symptoms

| Symptom | Investigation Direction |
| --- | --- |
| Managed heap live bytes grow across comparable cycles | Heap retention, caches, registries, queues, closures, task history. |
| Heap stable while RSS rises | Native/off-heap memory, mappings, thread stacks, allocator retention, drivers. |
| File descriptor count rises | File open/close paths, exception paths, handle inheritance. |
| Socket/connection count rises | Connection pools, close/shutdown, timeouts, tasks still holding connections. |
| Database pool exhausted | Unreturned connection leases, unfinished transactions, hung queries. |
| Listener/timer count rises | Repeated registration, missing unregister/cancel. |
| Thread/task count rises | Unterminated workers, retained tasks, shutdown missing join/await. |
| GPU memory rises | Unreleased buffers/device objects, unsynchronized async commands. |

### 9.2. Heap Snapshots and Retention Paths

A heap snapshot reveals objects existing at a point in time. To find logical leaks, examine:
- Which objects show rising counts or retained sizes?
- Which GC roots retain those objects?
- Which cache, registry, callback, or queue sits along the reference path?
- Do objects belong to requests/sessions/components that already finished?
- Where can objects be removed from collections or unregistered?

**Retained size** estimates memory that would be freed if an object or dominator were removed, according to the heap analyzer model. It is more informative than viewing only the shallow size of a tiny object pinning a large graph.

### 9.3. Dominator Trees and Retention Graphs

A dominator is a node in the reference graph through which all paths from GC roots to a group of objects must pass. If a registry retains a large list, the registry or dominating node is often a good starting point for investigation.

```mermaid
flowchart TD
    R["GC root"] --> G["Global registry"]
    G --> A["Old request list"]
    A --> B["Request context"]
    B --> C["Large payload"]
    B --> D["Callback"]
    D --> E["Another buffer"]
```

Severing a single reference at the right point can render the whole graph unreachable. Before severing, verify no valid borrower or task still needs the data.

### 9.4. Measuring Across Comparable Load Cycles

A single measurement cannot prove a leak. Suggested procedure:
1. Record baseline when the service is steady.
2. Execute a defined batch of requests.
3. Wait for requests and tasks to finish.
4. Run cleanup/shutdown for the test scope.
5. Measure live heap, RSS, and off-heap resources.
6. Repeat multiple cycles with identical load.
7. Compare trends and identify which resource type grows.

GC can be requested in test environments to aid analysis, yet forced GC calls should not be treated as representative production measurements. Collectors may not run immediately or reclaim every resource type.

## 10. Synthesis Example: Service Retaining Requests and Connections

Suppose a service processes requests. Each request:
- Creates a context and buffer.
- Registers a progress-tracking callback.
- Borrows a connection from a pool.
- Submits a background task.
- Returns a response.

There are two independent bugs:

**Bug A — logical leak:** the callback remains registered in a global event registry; its closure retains the request context and buffer. The request completed, yet the graph stays reachable.

**Bug B — resource leak:** the connection is not returned to the pool on exception paths. The heap wrapper may or may not remain, yet the pool loses an available connection.

```mermaid
flowchart TB
    S["Service"] --> ER["Event registry"]
    ER --> CB["Callback"]
    CB --> RC["Completed request context"]
    RC --> BUF["Large buffer"]
    S --> CP["Connection pool"]
    CP --> C1["Leased connection still held"]
    H["Request handler error"] --> X["Skips connection cleanup"]
```

### 10.1. Fixing Bug A

- Store the subscription token when registering the callback.
- Unregister the callback when the request finishes.
- If a callback is running, wait for completion or use a cancellation protocol.
- Capture only IDs or small data instead of the entire request context when possible.
- Verify the registry retains no entries for completed requests.

### 10.2. Fixing Bug B

- Wrap the connection lease in a scoped cleanup construct.
- Use `finally`/cleanup guards or equivalents to return the connection on both success and error paths.
- Roll back transactions if required by state.
- For asynchronous queries, wait for queries to stop or finish before returning the connection.
- Monitor active/idle/leased connections and overdue lease counts.

### 10.3. Expected Observations

After multiple comparable load cycles:
- Registered callback counts do not grow unboundedly.
- Completed request contexts disappear from retention paths.
- Leased connections return to baseline.
- Pool does not exhaust when traffic drops.
- Live heap size and RSS stabilize in line with expected cache/allocator behavior.

Not every metric must snap back to the exact initial baseline immediately; allocators may keep free space and valid caches may hold bounded entries. Evaluate trends against designed policies.

## 11. GC, Finalizers, and Process Termination

GC is not a mechanism guaranteeing all cleanup occurs before a process terminates.

- The process may be killed before the collector processes unreachable objects.
- Finalizers/cleaners may fail to run or fail to complete.
- Kernel-owned OS resources may be reclaimed on process exit, yet external side effects do not automatically undo themselves.
- Remote services may keep processing already-received requests.
- Written files may persist; transactions may have committed.
- Devices may have running commands or persistent state.

Resources requiring durability or safe transactions must have dedicated protocols: commit/rollback, idempotency keys, leases, timeouts, recovery logs, or equivalents. GC cannot replace those contracts.

## 12. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "With GC, memory leaks are impossible." | Reachable yet no longer useful objects stay retained; that is a logical leak. |
| "GC automatically knows when an object is unused." | GC checks only reachability under its model, not business intent. |
| "GC cannot reclaim reference cycles." | Tracing GC can reclaim unreachable cycles; pure reference counting may need cycle handling. |
| "A stable heap means the process isn't leaking." | Native memory, handles, sockets, thread stacks, and device memory can grow outside the heap. |
| "When GC reclaims a wrapper, its socket closes right away." | Wrappers and underlying resources have distinct lifetimes; close per contract. |
| "Finalizers run the instant an object is unreachable." | Timing is non-deterministic; finalization can be delayed or skipped on process exit. |
| "Weak references solve resource leaks." | Weak references avoid keeping objects alive, yet do not close OS resources. |
| "Running GC more often fixes logical leaks." | As long as objects remain reachable, GC must keep them; remove unneeded references. |
| "Forcing GC cleans up resources." | GC does not replace explicit cleanup and does not guarantee off-heap reclamation. |
| "Closing the wrapper is always enough." | Verify the API releases native handles, unregisters callbacks, and stops dependent tasks. |
| "Rising RSS proves a heap leak." | RSS also reflects native allocations, mappings, stacks, shared pages, and allocator reserves. |
| "Once a request sends its response, all request resources are done." | Background tasks, callbacks, queries, or I/O may still run and hold data. |

## 13. Design and Operations Checklist

### 13.1. For GC-Managed Objects

- Does every cache have capacity limits and eviction policies?
- Do registries/listeners have unregister tokens and clear owners?
- Do queues enforce capacity, backpressure, and deadlines?
- Are completed tasks removed from schedulers/history?
- Do closures capture contexts or large buffers unnecessarily?
- Are TLS/thread-local caches reset or bounded when workers are reused?
- Are there unexpected root paths into object graphs?

### 13.2. For Off-Heap Resources

- Does every file/socket/connection/device buffer have an owner?
- Is there deterministic close/release on every exit path?
- Are transactions explicitly committed or rolled back?
- Are tasks/callbacks canceled and awaited/joined at shutdown?
- Do we wait for GPU/device or async I/O completion before release?
- Are native allocations measured and paired with release APIs?
- Are finalizers strictly fallbacks rather than primary mechanisms?

### 13.3. For Diagnostics

- Monitor live heap size and retained size.
- Monitor RSS and native/off-heap usage.
- Monitor descriptor, socket, connection, thread, timer, and listener counts.
- Compare snapshots across equivalent workloads.
- Trace retention paths from GC roots.
- Verify resource counts after cleanup and shutdown.
- Test mid-flight errors, cancellation, and forced stops.

## 14. Self-Check Exercises

### Exercise 1. Reachable Yet No Longer Needed

A request has returned its response. A global map still keeps the request context for debugging without a deletion step.

- Why doesn't GC reclaim the context?
- Which reference path should be checked?
- What debug info could be kept instead of the whole context?

**Hint:** The global map is a root or reachable from a root. Remove entries on expiration; store only IDs, timestamps, or small log records if the object graph is unnecessary.

### Exercise 2. Stable Heap, Rising RSS

A service has a stable managed heap yet RSS climbs after every image-processing run.

- Which off-heap regions might be growing?
- Which tools/metrics should be observed?
- Why won't requesting GC necessarily lower RSS?

**Hint:** Native image buffers, direct buffers, mappings, thread stacks, or allocator retention. Track native allocations/device usage and wrapper releases. Allocators may retain pages for reuse.

### Exercise 3. Leaked File Handles

An application opens a file on every request and descriptor counts steadily rise.

- Does GC guarantee closing files promptly?
- Which lifetime should cleanup be tied to?
- Which error paths need testing?

**Hint:** Use scope/request ownership with explicit close on every exit path; test parse errors, timeouts, cancellation, and exceptions after opening the file.

### Exercise 4. Listener Retaining Closure

A component registers a callback with an event bus. After the component stops, a heap snapshot still shows the component and its cache alive.

- Which registry might hold the callback?
- What might the closure capture?
- What steps does a safe unload require?

**Hint:** Unregister subscriptions, cancel timers, wait for running callbacks to finish, then release context. Inspect retention paths from the registry to the component.

### Exercise 5. Exhausted Connection Pool

Failed requests occasionally prevent connections from returning to the pool.

- Is this a logical leak, a resource leak, or both?
- How must in-flight transactions and queries be handled?
- Can waiting for GC solve it?

**Hint:** A connection lease/resource leak; wrappers may or may not also be retained. Stop queries per API, commit/roll back per state, then return connections via deterministic cleanup.

### Exercise 6. Finalizers Falling Behind

A program creates many native wrappers and relies on finalizers to release native buffers. Under heavy load, native memory surges.

- Why can finalizers lag behind?
- How should ownership and cleanup change?
- What role remains for finalizers?

**Hint:** Finalization is non-deterministic and can back up. Call explicit release when the owner finishes; keep finalizers strictly as a fallback if callers miss cleanup, where supported by the runtime.

### Exercise 7. Background Task Holding Request Region

A handler enqueues a task referencing a buffer inside a request region and then ends the request.

- Why doesn't the queue automatically extend lifetime?
- What strategies ensure safety?
- When may the region be reset?

**Hint:** Queues only hold references; the region may already have reset. Await the task, copy data, or transfer ownership to the task. Reset only when no borrowers remain.

## Key Takeaways

- GC reclaims objects based on reachability, not whether they remain useful to business logic.
- **Logical memory leaks** occur when caches, registries, callbacks, queues, tasks, or closures retain objects longer than needed.
- Tracing GC can reclaim unreachable cycles; cycles do not automatically mean leaks.
- GC-managed heap is only part of process memory; native/off-heap, mappings, and device memory require separate monitoring.
- Files, sockets, database connections, transactions, locks, threads, timers, subscriptions, and GPU buffers require cleanup under dedicated contracts.
- Finalizers/cleaners have non-deterministic timing and should serve only as fallbacks when supported by the runtime.
- Weak references can avoid keeping objects alive yet do not replace ownership or closing resources.
- Deterministic cleanup needs owners, scopes, dependency order, cancellation, and confirmation that tasks/borrowers have stopped.
- Diagnostics must combine heap snapshots, retention paths, RSS, native memory, and OS resource counts.
- These principles apply to **program and software runtimes in general**, independent of any specific programming language.
