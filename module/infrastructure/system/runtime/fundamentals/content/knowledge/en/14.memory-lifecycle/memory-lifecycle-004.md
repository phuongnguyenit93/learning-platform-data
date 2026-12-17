# Scope-Based, Region-Based, and Component-Lifecycle-Based Reclamation

Memory allocation is only half of memory management. When a value, memory region, or resource is no longer needed, the runtime must know **when it can be reclaimed**, **who has authority to decide**, and **how to guarantee no party is still using it**. A function may end while its data still needs to be retained; a request may complete while a service's cache must remain alive; a plugin may receive an unload request yet be unable to free its code because callbacks or tasks are still running.

This lesson belongs to the **Memory Lifecycle** chapter of **RUNTIME_FUNDAMENTALS**: understanding program and software runtimes in general, independent of a specific programming language. This lesson focuses on three reclamation boundaries: **scope-based**, **region-based**, and **component-lifecycle-based**. These are ways of organizing lifetimes and reclamation responsibilities; they can be combined within the same system.

## Learning Objectives

After this lesson, learners can:

1. Distinguish when a variable name goes out of scope from when memory or a resource is actually reclaimed.
2. Explain reclamation by call scope, ownership scope, and deterministic cleanup points.
3. Describe how arenas/regions group multiple objects by phase and reclaim them together.
4. Identify which resources belong to the lifecycle of a request, session, plugin, worker, or service.
5. Design initialization and cleanup ordering based on dependencies among resources.
6. Handle cases where objects escape scope, async tasks are still running, or components are stopped while busy.
7. Distinguish memory reclamation from closing system resources and undoing external side effects.
8. Select appropriate reclamation models and build tests for success, error, cancellation, and shutdown paths.

## 1. What Is Reclamation?

**Reclamation** is the process of marking a memory region or resource as no longer actively used by an entity so that it can be reused or freed according to the environment's mechanisms.

Several actions commonly lumped together under "freeing" must be distinguished:

- **End of lifetime:** the object is no longer valid to access per contract.
- **Memory reclamation:** the allocator or runtime can reuse the region containing the object.
- **Returning memory to the system:** the allocator or runtime returns managed pages/regions back to the OS or host; this may occur later.
- **Closing resources:** ending the use of sockets, files, locks, devices, callback registrations, or handles.
- **Undoing side effects:** reversing a change sent to an external service or system, if the protocol supports it.

These actions do not necessarily occur simultaneously. An object may reach end of lifetime while the allocator keeps the block for reuse. A descriptor may be closed while the file still exists. A process may terminate while a request it sent to a remote service is still being processed.

### 1.1. Three Ways to Define Reclamation Boundaries

| Model | Primary Boundary | Example |
| --- | --- | --- |
| **Scope-based** | When a call scope or ownership scope ends. | Temporary buffer used only during one operation. |
| **Region-based** | When a phase or work group ends. | All intermediate nodes of a document parse. |
| **Component-lifecycle-based** | When a component transitions to a state no longer needing the resource. | Closing a connection pool when a service stops, or unloading a plugin after stopping callbacks. |

The three models can be nested. A service running for days may create a region for each request; inside the request are smaller scopes for individual calls. When the request ends, the region is reclaimed; when a call ends, frame-local temporary data is reclaimed; when the service stops, service-level pools and resources are closed.

## 2. Scope, Lifetime, and Ownership

### 2.1. Access Scope Does Not Equal Lifetime

**Scope** describes where a name or reference can be used according to model rules. **Lifetime** describes the interval during which data or an object exists validly. **Ownership** describes the party responsible for lifecycle management or reclamation decisions per contract.

For example, a function creates an object and returns ownership to the caller. The local name holding the object exists only within the function's scope, yet the object can continue living after the function returns because the caller received ownership.

Conversely, a reference may still be stored in a variable while the target object has already been reclaimed. In that case, the reference still exists representationally but is no longer safe to use.

| Concept | Question to Answer |
| --- | --- |
| Scope | Where is the name or reference permitted to be used? |
| Lifetime | During what interval is the object valid? |
| Ownership | Who is responsible for ending the lifetime? |
| Borrow / lease | Who may use it temporarily and under what conditions? |
| Reachability | Does the runtime still have a reference path from tracked roots to the object? |
| Reclamation | When can the memory/resource be reused or closed? |

### 2.2. Call-Scope Reclamation

In common call-stack models, a call's frame is reclaimed when the function returns. Variables and temporary data bound to the frame typically end their lifetimes at that point.

```mermaid
flowchart TD
    A["Begin call scope"] --> B["Create temporary state"]
    B --> C["Perform work"]
    C --> D{"Exit scope?"}
    D -->|Normal return| E["Cleanup per contract"]
    D -->|Error / exception| E
    E --> G["Reclaim scope-bound data"]
    G --> H["Caller continues"]
```

This diagram is a logical model. Some resources must be explicitly closed before the frame is reclaimed; do not assume changing the stack pointer automatically closes sockets, flushes data, or frees all off-memory resources.

### 2.3. Deterministic Scope-Based Cleanup

A **scope guard**, cleanup handler, or equivalent mechanism binds a cleanup action to scope-exit points. The goal is to guarantee cleanup executes along exit paths supported by the contract, including normal returns and handleable errors.

Pseudocode example:

```text
function process_one_item(item):
    resource = acquire_resource()
    register_cleanup(resource)

    result = perform_work(resource, item)
    return result
    // cleanup runs on scope exit per runtime contract
```

Actual mechanisms may be destructors, `finally` blocks, `defer`, cleanup handlers, or resource management APIs. These are different implementations of the same goal; not all runtimes provide identical guarantees upon forced termination or power loss.

### 2.4. Cleanup Order Usually Reverses Acquisition Order

If resource B depends on A, A must normally be created first and then B; during cleanup, B must be ended before closing A.

Example:
1. Open connection.
2. Create transaction on the connection.
3. Execute query.
4. End transaction.
5. Close connection if the connection's ownership scope also ends.

This is the **last acquired, first released** rule in nested ownership structures. It prevents closing a foundational resource while a dependent resource is still using it.

Not every system can clean up purely in simple reverse order. Some components need to stop tasks, wait for quiescence, flush data, or send signals before closing foundational resources.

## 3. Ownership-Scope Reclamation

A scope can be larger than a single function call. An ownership scope is a boundary within which a subject is responsible for a specific set of resources.

Examples:
- A request owns buffers, parser state, and transactions.
- A user session owns tokens, subscriptions, and session cache.
- A worker owns local queues and processing buffers.
- A task owns temporary files throughout execution.

### 3.1. One Owner, Multiple Borrowers

An easy-to-analyze design has one owner creating and reclaiming resources; other components only borrow within a guaranteed timeframe.

```mermaid
flowchart TB
    O["Scope owner"] --> R["Create resource R"]
    O --> B1["Lend to component A"]
    O --> B2["Lend to component B"]
    B1 --> U1["Use within term"]
    B2 --> U2["Use within term"]
    U1 --> D["Return borrow / complete"]
    U2 --> D
    D --> C["Owner confirms no borrowers remain"]
    C --> X["Reclaim R"]
```

The owner may reclaim only when all borrowers have finished or the contract allows safely canceling them. If the owner closes a resource while a borrower is still using it, use-after-release, I/O errors, or race conditions can happen.

### 3.2. Time-Bounded Borrow or Lease

A **lease** is permission to use a resource for a period or until an expiration timestamp. Leases are useful when the owner cannot hold direct references to every resource user, such as distributed resources or service-issued resources.

When a lease expires, the resource issuer can reclaim usage rights. Note, however:
- The user may still be executing an operation.
- Clocks and timeouts are not strictly synchronized across machines.
- Cases where a lease expires while work has not stopped must be handled.
- Fencing tokens or generation numbers may be needed to prevent an old owner from continuing to write after authority has shifted.

A lease is a contract distributing usage rights, not proof that all client-side activity has automatically stopped.

### 3.3. When Data Escapes Scope

An object created in a short scope that needs to be used longer must be moved to a region or owner with a sufficiently long lifetime. Options include:
- Transferring ownership to the caller.
- Copying data into a longer-lived region.
- Allocating the object inside a higher-level region.
- Incrementing a reference count or registering the object with a managing owner.
- Converting data into a message or persistent storage format.

Do not retain a reference to a region that will be reclaimed when scope ends without a mechanism extending its lifetime.

## 4. Region-Based Reclamation: Arenas and Regions

A **region** is an area managing multiple objects under the same scope or phase. Objects allocated within a region are usually reclaimed together when the region closes or resets. **Arena** is often used to refer to an allocation region with similar management policies; naming and API details vary across systems.

### 4.1. When to Use Regions?

Regions fit well when multiple objects share the same termination milestone:
- Intermediate nodes of a single parse.
- Temporary data for a request.
- Computation state of a batch.
- Objects during a compilation or analysis pass.
- Buffers used during an image processing frame.
- Scratch data of a transaction or pipeline.

Instead of freeing objects one by one, the application closes the entire region when the phase completes. This can reduce management overhead and simplify ownership.

### 4.2. Region-Based Allocation and Reclamation Model

```mermaid
flowchart TD
    A["Create region for phase"] --> B["Allocate object A"]
    B --> C["Allocate object B"]
    C --> D["Allocate object C"]
    D --> E["Operations using A, B, C"]
    E --> F["Phase ends"]
    F --> G["Confirm no users remain"]
    G --> H["Reset / reclaim entire region"]
    H --> I["Region is reused"]
```

In a simple bump allocator, allocation may simply advance a pointer to the next position; resetting moves the pointer back to the start of the region. A more complex region may manage multiple blocks or chunks and release all of them upon closing.

### 4.3. Advantages

- **Bulk reclamation:** no need to free objects individually.
- **Low overhead:** allocation can be very simple when using a bump pointer.
- **Clear lifetime:** data from the same phase shares the same termination point.
- **Fewer per-object free bugs:** avoids forgetting to release individual items if all objects truly share a lifetime.
- **Well-suited for temporary data:** fits parsers, compilers, request processing, and batches.

### 4.4. Limitations

- **One long-lived object holds the entire region:** if a reference escapes outward, the region cannot be safely reset.
- **Coarse-grained reclamation:** inconvenient to free a single object mid-phase.
- **Peak capacity:** the region typically retains all allocations until the phase completes.
- **Borrowers must be controlled:** all threads/tasks using the region must finish before reset.
- **Off-memory resource cleanup:** resetting a region does not automatically close sockets, files, or transactions unless the region has explicit destructor/cleanup hooks.

### 4.5. Rule Against References Escaping the Region

If an object in a region is placed into a service-level cache, passed to a background task, or returned to a longer-lived caller, the region cannot be reclaimed immediately. Data must be moved/copied or region ownership transferred to a longer lifetime.

```text
request_region = create_region()

parsed = parse_document(input, request_region)
response = build_response(parsed, request_region)

send_response(response)

// Reset only after no tasks are still using data inside the region
close_region(request_region)
```

This is illustrative pseudocode. If `send_response` is asynchronous and only holds a reference to `response`, calling `close_region` right after the call can corrupt the response. You must know whether the sending API copies immediately, retains a reference, or completes later.

## 5. Nested Lifetime Tiers

A system can organize multiple tiers of lifetimes:

```mermaid
flowchart TB
    S["Service lifetime"]
    S --> P["Session / tenant lifetime"]
    P --> R["Request / job region"]
    R --> C["Call scope"]
    C --> T["Temporary allocation"]
    R --> O["Objects living within request"]
    P --> PC["Session cache / subscription"]
    S --> SC["Service-level pool / registry"]
```

Examples:
- A connection pool lives per service.
- A session cache lives per session.
- A parse arena lives per request.
- A validation function's frame lives per call scope.
- Temporary variables in a calculation live only for a single operation.

### 5.1. Lifetime Relationship Rule

A reference from a short-lifetime region to a long-lifetime object is generally safe as long as the longer object stays alive. Conversely, if a long-lived object holds a reference to a short-lived object, the short-lived object may be accessed after reclamation.

The principle can be stated as:

**The lifetime of a referenced object must span the entire time the reference can be used.**

This is an analysis principle, not an automatic mechanism. One runtime may partially verify it via a borrow checker, region types, handle generations, or ownership rules; another runtime leaves this responsibility to design and testing.

### 5.2. Tiered Lifetime Model

| Tier | Example Resources | Termination Point | Who Coordinates? |
| --- | --- | --- | --- |
| Process | Static data regions, handle tables, main heap | Process termination | OS/host and runtime |
| Component/service | Pools, caches, listeners, registries | Service stop/unload | Component manager |
| Session | Session state, subscriptions, temporary tokens | Session expiration/close | Session manager |
| Request/job | Parse regions, buffers, transactions | Request completion/cancellation | Request/job handler |
| Call scope | Frames, temporary variables, lock guards | Function return/exit | Runtime and cleanup mechanisms |
| Operation | Very short-lived temporary buffers | Operation end | Executing component |

Not every system needs every tier. Add a tier only when it clarifies ownership, bounds resources, or structures shutdown behavior.

## 6. Component-Lifecycle-Based Reclamation

A **component** can be a service, plugin, module, worker, session manager, subsystem, or runtime unit initialized and stopped under contract. It can own resources that outlive any single request or call.

Examples of component-level resources:
- Thread pools or task schedulers.
- Connection pools.
- Caches, registries, or configuration tables.
- Socket listeners and endpoints.
- File watchers or subscriptions.
- Timers, callbacks, and event handlers.
- Memory regions shared across requests.
- Buffers or device resources.

### 6.1. Component Lifecycle

A typical lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Initializing
    Initializing --> Active: init succeeded
    Initializing --> Failed: init failed
    Active --> Draining: stop requested
    Draining --> Cleaning: work stopped
    Cleaning --> Stopped: resources cleaned up
    Draining --> ForcedStop: deadline expired
    Failed --> Cleaning: roll back created parts
    ForcedStop --> Stopped: system reclaims remainder
    Stopped --> [*]
```

These states are a design model. A platform may use different names or omit explicit representations for individual states. What matters is not invoking cleanup while the component is still accepting work or active borrowers remain.

### 6.2. Partial Initialization and Rollback

If component initialization involves multiple steps and fails partway through, already-created resources must be cleaned up in dependency order.

Example:
1. Create thread pool.
2. Open connection pool.
3. Register listener.
4. Load configuration plugin.
5. Final step fails.

The component must roll back what was created: stop the listener if registered, close the connection pool, shut down the thread pool, and free metadata regions. Do not merely set the state to `Failed` and abandon created resources.

One implementation pattern is recording each succeeded initialization step with its matching cleanup. Cleanup must handle cases where a step was never created or was already cleaned up, if the contract allows repeated calls.

### 6.3. Controlled Shutdown

A long-lived component typically needs a sequence:
1. Transition to `Draining`.
2. Stop accepting new work or deregister from service discovery.
3. Cancel or wait for in-flight tasks according to policy.
4. Wait for borrowers, callbacks, and threads using resources to finish.
5. Flush or commit data that must be preserved.
6. Close listeners, connections, files, timers, and subscriptions.
7. Reclaim component caches/regions and metadata.
8. Publish `Stopped`.

Exact ordering depends on dependencies. For example, stop accepting requests before closing pools; wait for workers to stop using the pool before closing it; unregister callbacks from the event loop before freeing callback objects.

### 6.4. Forced Stop

When a deadline expires or a process is forcibly terminated, application cleanup may not run completely. The OS usually reclaims some resources tied to the process, yet it does not automatically roll back external transactions or close every resource managed by another service.

Component design should specify:
- Which persistent state must be written beforehand.
- How incomplete work is detected and recovered.
- Which resources carry leases/timeouts to expire automatically.
- Whether retried tasks are idempotent/safe.
- Who is responsible for cleaning up leftover state after the component stops running.

## 7. Asynchronous Tasks and Safe Reclamation

A major difficulty arises when an operation starts inside one scope yet finishes after that scope has ended. For example, a request creates a buffer and submits a background task; the handler returns and the region resets while the worker is still reading the buffer.

### 7.1. Never Reclaim Before the Task Finishes

```mermaid
sequenceDiagram
    participant R as Request scope
    participant Q as Task queue
    participant W as Worker
    R->>Q: Submit task with buffer reference
    R-->>R: Handler finishes
    Note over R: Region about to be reclaimed
    Q->>W: Worker picks up task
    W->>W: Read buffer
    Note over W: If region already reset, reference is invalid
```

To be safe, choose one of these strategies:
- Wait for the task to finish before closing the scope/region.
- Copy needed data into a region owned by the task.
- Transfer ownership of the region or subset of data.
- Use a lease/refcount so the owner knows when no borrowers remain.
- Cancel the task and wait for cancellation confirmation before reclaiming.

Simply placing a reference into a queue does not extend the data's lifetime.

### 7.2. Cancellation Does Not Mean Already Stopped

A cancellation request may be only a signal. The task might:
- Have not received the signal yet.
- Be in a section that does not check cancellation.
- Have already sent external side effects.
- Currently be cleaning up.
- Not be safely cancelable at the current moment.

Therefore, distinguish **cancel requested** from **cancel completed**. Only once the task has stopped or handed off resource usage per contract may its data be reclaimed.

### 7.3. Borrow Count and Quiescence

An owner can track borrower counts or wait for a quiescent state (no active accesses remaining). Only when borrower count hits 0 or all readers have exited the region may the resource be reclaimed.

In high-performance concurrent structures, techniques like epoch-based reclamation, hazard pointers, or read-copy-update (RCU) are used to defer reclamation until no reader can possibly hold an old reference.

These techniques are more than allocators. They solve the question of **when it is certain no thread is using the old version anymore**. They demand strict protocol adherence; do not invent a homemade equivalent using an unsynchronized simple counter.

## 8. Memory Reclamation and Closing System Resources

Not everything needing cleanup is a memory region.

| Resource | Typical Closing Action | What Must Be Confirmed |
| --- | --- | --- |
| Heap/region memory | Release, reset, or let GC reclaim. | No valid references or borrowers remain. |
| File handle | Close. | No active operations; required writes flushed. |
| Socket | Close/shutdown per protocol. | No workers reading/writing, or half-close handled properly. |
| Transaction | Commit or rollback. | Outcome state determined. |
| Lock | Unlock or destroy sync object after no waiters remain. | No threads waiting on or holding lock. |
| Timer/callback | Cancel and unregister. | Event loop no longer invokes callback after context reclamation. |
| Thread/task | Request stop/cancel, join or await. | Task has actually terminated or no longer accesses resources. |
| GPU/device buffer | Wait for fence/synchronize then release. | Device has completed asynchronous access. |
| Subscription | Unsubscribe and handle in-flight events. | No callbacks currently running or referencing subscriber. |

A GC can reclaim a wrapper object containing a socket without guaranteeing the socket closes on time. Conversely, closing a socket does not automatically free every heap object referencing the wrapper. Separate memory-object lifecycles from system-resource lifecycles.

## 9. Reclamation Strategies and When to Use Them

| Strategy | Reclamation Boundary | Strengths | Limitations |
| --- | --- | --- | --- |
| Scope cleanup | On leaving ownership scope. | Deterministic and easy to inspect. | Difficult if data escapes scope or async tasks still use it. |
| Explicit ownership transfer | When new owner ends lifetime. | Clear ownership. | Requires accurate handoff protocol. |
| Arena/region reset | When phase ends. | Bulk reclamation, minimal per-object work. | Unsuitable for objects needing to outlive the phase. |
| Reference counting | When last reference disappears. | Can reclaim relatively promptly. | Cycles, contention, and update timing. |
| Garbage collection | When object is no longer reachable under collector model. | Reduces explicit memory cleanup. | Non-deterministic timing; does not close all off-heap resources. |
| Component shutdown | When component finishes stop sequence. | Groups resources by service/plugin/session. | Requires drain, cancel, and handling active tasks. |
| Epoch/hazard/RCU | When no reader can use old version. | Fits read-heavy concurrent structures. | Hard to implement; requires tracking readers/quiescence. |

A system can combine strategies: scope cleanup closes transactions; request arenas reclaim temporary data; GC reclaims remaining objects; component shutdown closes connection pools; the OS reclaims process regions when the process terminates.

## 10. Integrated Example: Handling a Request in a Service

Suppose a service receives a request, parses content, calls dependent services, and builds a response. We partition lifetimes:

- **Service lifetime:** listener, thread pool, connection pool, config cache.
- **Request lifetime:** region containing parse tree, intermediate data, and temporary metadata.
- **Call scope:** temporary buffers and lock guards within each step.
- **Async task lifetime:** copied data or ownership transferred to worker.
- **External resource lifetime:** transactions and sockets committed/closed per protocol.

### 10.1. Lifetime Diagram

```mermaid
flowchart TB
    S["Service starts"] --> SP["Create pools, listener, cache"]
    SP --> R["Receive request"]
    R --> RG["Create request region"]
    RG --> C["Temporary call scopes"]
    C --> P["Parse and process"]
    P --> A["Async task if needed"]
    A --> W["Worker uses transferred/copied data"]
    W --> X["Task finishes"]
    X --> RESP["Build and send response"]
    RESP --> END["Request ends"]
    END --> FREE["Close transaction, reclaim request region"]
    FREE --> R
    SP --> STOP["Service shutdown"]
    STOP --> DRAIN["Drain requests and tasks"]
    DRAIN --> CLEAN["Close pool/listener/cache"]
    CLEAN --> DONE["Service stopped"]
```

This diagram is safe only if the request does not reset the region before the task finishes, or if data used by the task was moved to a longer lifetime. If a task continues after the response, the task must own data independent of the request region.

### 10.2. Ownership Table

| Resource | Owner | Users | Reclamation Point |
| --- | --- | --- | --- |
| Listener socket | Service | Accept loop | After stopping new connections and accept loop stops. |
| Connection pool | Service | Request handlers | After requests currently using pool complete. |
| Request region | Request handler | Parser and sync processing steps | After all borrowers finish. |
| Call-scope buffer | Current function | Operations inside the call only | Upon leaving scope. |
| Background task payload | Task/worker after transfer | Worker | When task finishes or confirmed canceled. |
| Transaction | Request or persistence layer | Operations in transaction | Commit/rollback before ending request per contract. |
| Response buffer | Request or transport layer | Sender | After sender copies or confirms send complete. |

### 10.3. Potential Design Mistakes

- Resetting the request region as soon as the handler returns while a worker still holds a reference.
- Closing the connection pool before requests currently using connections finish.
- Unregistering a callback without waiting for an in-flight callback execution to finish.
- Canceling a task without waiting for stop confirmation and freeing its payload.
- Closing a socket before the sender flushes pending data.
- Cleaning up a transaction after reporting success even though commit was not confirmed.
- Holding a reference to a request object inside a service cache, keeping request data alive longer than intended.

These bugs are not simply "forgetting to free." They are mismatches between actual lifetimes and the lifetimes assumed by the architecture.

## 11. Error Handling and Partial Cleanup

Initialization or processing can fail mid-way. A solid reclamation process must know what was created, what had ownership transferred, and what was already closed.

### 11.1. Cleanup Must Match Acquisition Steps

| Acquire Step | Matching Cleanup / Rollback |
| --- | --- |
| Create region | Close/reset region after borrowers finish. |
| Open file | Close file; delete temp file if contract requires. |
| Open transaction | Commit or rollback based on known state. |
| Register callback | Unregister; wait for running callback if needed. |
| Create worker | Request stop/cancel and join/await. |
| Open socket | Shutdown/close per protocol. |
| Create GPU buffer | Wait until device no longer accesses then release. |

Not every cleanup always succeeds. If closing a resource fails, the system needs appropriate logging/telemetry and must decide whether to retry, flag for intervention, or proceed with stopping. Do not ignore critical cleanup failures and report a clean component stop.

### 11.2. Idempotent Cleanup

An **idempotent** cleanup operation can be called repeatedly without further corrupting state, per a defined contract. For example, closing a resource wrapper may set a `closed` state and ignore subsequent closes. This is useful when multiple error paths lead to cleanup.

However, not every close API allows multiple calls safely. Do not assume idempotence; if needed, build a stateful, synchronized wrapper ensuring only one path actually performs the close operation.

### 11.3. Never Clean Up While Tasks Use the Resource

A safe sequence is typically:
1. Block creating new borrowers.
2. Send stop signals to current borrowers.
3. Wait for confirmation that borrowers have stopped or migrated data.
4. Close underlying resources.
5. Reclaim memory holding metadata and management structures.

Reversing this order can cause tasks to use an already-closed resource or access a reclaimed object.

## 12. Observing and Testing the Reclamation Lifecycle

You cannot simply verify that a program exits and conclude all resources were cleaned up properly. Test across lifetime boundaries and execution paths.

### 12.1. Observable Metrics

- Live objects or bytes after each request/phase.
- Open region count and peak size.
- Active handles, sockets, files, and subscriptions.
- Tasks still running after owner starts shutdown.
- Drain duration and cleanup duration.
- Failed or retried cleanup counts.
- Remaining references/borrowers before reclamation.
- Allocator-retained memory versus live payload.

Metrics must be interpreted according to how the runtime measures them. For instance, an allocator retaining free blocks for reuse does not by itself prove objects are alive or leaking.

### 12.2. Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Normal scope exit | Cleanup executes and resource is no longer used afterward. |
| Error scope exit | Acquired resources are cleaned up in proper order. |
| Region reset | No references or tasks remain using objects in the region. |
| Object escapes region | Ownership is transferred/copied before the region closes. |
| Request canceled | Tasks and borrowers stop or transfer rights before reclamation. |
| Component shutdown while busy | Stops accepting new work; drain completes or times out per policy. |
| Plugin unload | Callbacks, threads, timers, and references to plugin code are handled. |
| Repeated cleanup calls | Behavior matches contract; no dangerous double close/release. |
| Cleanup failure | Error is observed and state does not falsely report success. |
| Process killed | External side effects and incomplete work are handled by recovery mechanisms. |

### 12.3. Testing Lifetimes with Generations or Poisoning

In test environments, generation numbers or marking reclaimed regions can detect stale references. For example, each region reset increments a generation; handles carrying an old generation are rejected on access.

Some debug allocators write patterns into freed blocks or place guard pages. These are bug-detection tools, not replacements for ownership. In real production systems, never rely on old data "still remaining intact" after release.

## 13. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Once scope ends, all referenced objects are reclaimed." | Only data whose lifetime is bound to that scope ends; objects can be ownership-transferred or live longer. |
| "Resetting a region is always safe when the function that created it returns." | Must ensure no borrowers or tasks hold references to the region. |
| "An arena reclaims memory and automatically closes all resources." | Arenas typically manage memory regions; files, sockets, transactions, and callbacks need separate cleanup unless explicit hooks exist. |
| "Canceling a task means the task has stopped." | Cancel request and cancel completion are two distinct milestones. |
| "GC solves all cleanup problems." | GC manages object reachability; system resources still need closing per protocol. |
| "When a process dies, all external side effects are rolled back." | Another service may have already received and processed the request before the process died. |
| "Once a component enters Stopping, it can free immediately." | Must drain, wait for borrowers/callbacks/tasks, and stop accepting new work first. |
| "Closing a resource once from any thread is safe." | Must identify the owner and prevent other threads from continuing use while closing. |
| "Cleanup only needs to run on the success path." | Mid-way errors, cancellations, and shutdowns also require cleanup/rollback. |
| "An allocator holding memory means the program is leaking." | Allocators may retain free blocks for reuse; distinguish live memory from reserved/committed memory. |

## 14. Self-Check Exercises

### Exercise 1. Scope and Lifetime

A function creates an object, passes a reference to the caller, and returns. The caller continues using the object.

- Why does the local variable's scope end yet the object can stay alive?
- Who must bear responsibility for reclamation?
- What happens if the function frees the object before returning?

**Hint:** Local name scope differs from object lifetime. Ownership must be transferred to the caller or another owner; if the function reclaims beforehand, the caller receives an invalid reference.

### Exercise 2. Request Region and Background Task

A request parses data inside a region and submits a background task holding a reference to the parse tree. The handler returns the response and resets the region immediately.

- What lifetime bug can occur?
- Name two safe design approaches.
- Why does simply enqueuing the task not extend lifetime?

**Hint:** The worker may read an already-reset region. Wait for the task before resetting, or copy/transfer data into a region owned by the task. The queue only holds the reference; it does not keep the memory region alive.

### Exercise 3. Connection Pool Shutdown

A service is stopping while requests are still using the connection pool.

- Why can closing the pool immediately cause errors?
- What should the shutdown order be?
- What condition proves the pool can be closed?

**Hint:** Stop accepting new requests, drain active requests, wait for borrowers to return connections, then close the pool. A reliable borrower count or quiescence signal is required.

### Exercise 4. Plugin Unload

A plugin registers a callback with an event loop and creates a timer. The manager requests unloading the plugin.

- Why is simply removing the module from the registry insufficient?
- In what order should callbacks and timers be handled?
- When can the plugin code be freed?

**Hint:** The event loop may still have a callback running or the timer may invoke plugin code later. Stop event generation, unregister/cancel, wait for running callbacks to finish, reclaim objects, and finally unload code.

### Exercise 5. Partial Cleanup

A component opens a file, creates a worker, and then registers a listener; the registration step fails.

- Which resources were already created?
- In what order should cleanup run?
- How do you avoid cleaning up a resource that was never created?

**Hint:** Clean up only the file and worker that were successfully acquired. Stop/join the worker first if the worker uses the file, then close the file. Track step states or use stateful wrappers.

### Exercise 6. GC and Socket

An object is no longer reachable yet holds an open socket.

- Why shouldn't you wait only for GC to close the socket on time?
- Which mechanism should manage the socket?
- Can a finalizer be used as the sole guarantee?

**Hint:** GC timing is non-deterministic and GC primarily manages object memory rather than guaranteeing timely system resource closing. Owners need explicit close/dispose or lifecycle cleanup. A finalizer must not be the sole guarantee for resources needing timely closing.

## Key Takeaways

- Reclamation means making memory or a resource no longer validly usable so it can be reused/closed per contract; it differs from returning RAM to the OS and undoing external side effects.
- **Scope, lifetime, and ownership** are three distinct concepts; a name leaving scope does not mean all related objects are reclaimed.
- Scope-based reclamation suits temporary resources of a call or owner; cleanup must cover supported return, error, and cancellation paths.
- **Arenas/regions** reclaim many objects sharing a phase; they may only be reset when no borrowers or tasks hold internal references.
- Component-lifecycle reclamation requires draining, stopping tasks, waiting for quiescence, closing resources, and freeing data in dependency order.
- Async tasks must own or borrow data under contract; a cancel request does not prove the task has stopped.
- GC can reclaim objects, yet does not replace closing sockets, files, transactions, timers, callbacks, or device resources.
- During cleanup, dependent resources usually must be freed before foundational resources; partial cleanup and repeated cleanup must have clear contracts.
- Tests must cover normal success, mid-way failures, region resets, cancellations, shutdown under load, and forced stops.
- These principles apply to **program and software runtimes in general**, not tied to any single programming language.
