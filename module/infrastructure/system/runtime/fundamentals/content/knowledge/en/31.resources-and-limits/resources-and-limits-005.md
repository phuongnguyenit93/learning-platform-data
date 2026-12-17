# Tracking Resource Ownership and Pairing Open with Close

## Learning Objectives

In the **Resources and Limits** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Languages**, this lesson enables you to:

1. Recognize runtime resources and understand why they must be lifecycle-managed.
2. Identify who creates, owns, borrows, shares, and must release a resource.
3. Pair acquire/open/create/register operations with their corresponding release/close/destroy/unregister operations.
4. Design cleanup paths for normal success, mid-operation errors, timeouts, and cancellation.
5. Understand why interdependent resources must usually be released in the reverse order of creation.
6. Prevent resource leaks, double close, use-after-close, stale handles, and releasing while asynchronous operations are still using the resource.
7. Distinguish directly owned resources from borrowed, shared, or pool-leased resources.
8. Monitor resource limits, diagnose resource exhaustion, and test balanced open/close behavior.

> **Scope:** Runtime in this module means the execution environment of **programs and software in general**, not belonging to a single programming language. Resources may be provided by the program, libraries, runtime, operating system, devices, or external services. Examples involving files, sockets, locks, timers, memory, GPUs, and sessions illustrate general principles; specific operations and semantics depend on the platform.

## 1. What Is a Resource?

During execution, a program uses many finite things or items with distinct lifecycles. These are collectively called **resources**.

Examples:

- Dynamically allocated memory.
- Files, directories, or file descriptors.
- Sockets and network connections.
- Locks, semaphores, and synchronization primitives.
- Threads, workers, tasks, or timers.
- GPU contexts, buffers, and command queues.
- Handles to devices or operating system objects.
- Transactions, sessions, leases, or subscriptions to external services.
- Connections, buffers, or objects borrowed from a pool.

A resource differs from ordinary data in that creating or holding it typically consumes an external limit, creates state in another system, or requires an explicit termination action.

For example, a string may simply be data in memory. An open file, however, occupies a handle and maintains access state in the operating system. A transaction may hold locks or snapshots in a database. A subscription may cause a service to continue sending events until unsubscribed.

## 2. Why Track Resource Lifecycles?

A resource typically passes through these stages:

1. Does not exist yet or has not been allocated.
2. Created, opened, or acquired.
3. Used.
4. Possibly transferred in ownership or shared.
5. Closed, released, unregistered, or destroyed.
6. No longer valid for use.

~~~mermaid
flowchart TD
    A["No resource yet"] --> B["Acquire / open / create"]
    B --> C["Owned or borrowed"]
    C --> D["In use"]
    D --> E["Release / close / destroy"]
    E --> F["Released"]
~~~

If a program fails to track lifecycles, issues can appear:

- **Resource leak:** a resource is not released when no longer needed.
- **Double release:** the same resource is closed or freed multiple times.
- **Use-after-close:** continuing to use a handle after it has been closed.
- **Use-after-free:** accessing a memory region after it has been freed.
- **Stale handle:** using an old handle after the system has reused that value for a different resource.
- **Premature release:** releasing while a thread, callback, or device is still using it.
- **Resource exhaustion:** resources held too long prevent the system from granting more.

Lifecycle management is not just calling a close function at the end of a program. You must know precisely who is responsible, when ownership begins, and what conditions permit termination.

## 3. Pairing Open Operations with Close Operations

Many APIs have matching creation/allocation and release pairs:

| On Start | On End | Resource |
| --- | --- | --- |
| open | close | File or resource handle |
| socket / connect | close / shutdown per protocol | Socket or connection |
| allocate | free / deallocate | Memory region |
| create | destroy | Object or context |
| lock / acquire lock | unlock | Lock |
| wait / acquire semaphore | post/release per contract | Semaphore permit |
| register / subscribe | unregister / unsubscribe | Callback or event subscription |
| start | stop / join | Worker or internal service |
| set_timer / schedule | cancel / destroy timer | Timer |
| begin transaction | commit or rollback | Transaction |
| acquire from pool | return / release to pool | Pool-borrowed resource |
| map | unmap | Mapped memory region |
| initialize device | shutdown/deinitialize | Device context |

API names vary, and not every pair is completely symmetric. For example, a socket may need shutdown to finish send/receive streams before close; a transaction must commit or roll back; a worker needs stop then join; a callback needs unregister and may need to wait for in-flight callbacks.

**Principle:** For every operation that creates a cleanup obligation, record the matching termination operation and the conditions under which it is permitted.

### Not Every Function Call Creates a Close Obligation

A function may return a borrowed pointer, shared handle, or reference to a resource owned by the caller. The caller must not close that resource merely because it received it.

Conversely, a function may return a newly created resource and transfer ownership to the caller. In that case, the caller must release it per contract.

Function names like get, find, or open are not enough to infer ownership. Read the API contract.

## 4. Ownership: Who Is Responsible?

**Ownership** defines the component responsible for ensuring a resource is used properly and released on time.

An ownership contract must answer:

- Who creates the resource?
- Who is the current owner?
- Who is permitted to use or mutate it?
- Who is permitted to close or release it?
- Can ownership be transferred?
- How long may the resource be borrowed?
- Do multiple owners jointly keep it alive?
- What happens if an operation fails?

Common models:

| Model | Meaning | Termination Responsibility |
| --- | --- | --- |
| **Owned** | Component owns the resource | Owner is responsible for releasing |
| **Borrowed** | Used temporarily only, not owned | Borrower does not release; owner must maintain lifetime |
| **Ownership transfer** | Ownership moves to another component | New owner is responsible |
| **Shared ownership** | Multiple parties share usage rights/lifetime | Sharing mechanism determines when release happens |
| **Pool lease** | Temporarily borrowed from a pool | Return to pool rather than destroying directly |
| **External ownership** | Resource managed by OS or another service | Send release/close per provider's protocol |

Unclear ownership is a common cause of double free, leaks, and use-after-close.

## 5. Creating Resources and Transferring Ownership

Suppose a library creates a file handle and returns it to the caller:

~~~text
handle = library_open(path)
~~~

At least two contracts are possible:

**Contract A — caller owns:**

~~~text
handle = library_open(path)
use(handle)
library_close(handle)
~~~

The caller is responsible for closing it exactly once after it is no longer used.

**Contract B — library owns:**

~~~text
client = library_create()
library_set_file(client, path)
use(client)
library_destroy(client)  // library closes file internally
~~~

Under Contract B, the caller must not close an internal handle for which the library does not grant ownership.

### Ownership Transfer

A transfer operation can revoke the caller's right to release:

~~~text
resource = create_resource()
send_to_manager(resource)  // transfer ownership

// Caller may no longer close resource.
manager_release(resource)
~~~

Transfers need a clear handoff point. If sending fails, it must be clear whether ownership stays with the caller or transferred. Good APIs never leave both sides thinking they are the owner.

## 6. Borrowed Resources and Lifetime

A borrowed resource is used temporarily without transferring ownership.

Example:

~~~text
file = open_file(path)
view = get_buffer_view(file)
process(view)
close_file(file)
~~~

If `view` depends on `file`, it may become invalid when `file` is closed. The caller must not retain `view` for later use unless the API guarantees the data was copied or has an independent lifetime.

### Borrowed Does Not Mean Safe Indefinitely

A borrowed pointer, handle, or reference is valid only for the duration specified by the API. That might be:

- Only while the function is executing.
- Until the next API call modifies the buffer.
- Until the owner closes the resource.
- Until the completion callback is invoked.
- Until the transaction ends.

If lifetime is undocumented, callers easily hold resources beyond their valid duration.

## 7. Shared Ownership

A resource may be used by multiple components simultaneously. Shared ownership requires rules determining when no one needs the resource anymore.

Common mechanisms:

- Reference counting.
- Shared handles with defined close semantics.
- Time-limited leases.
- Registries tracking subscribers.
- A central owner managing the resource while clients send requests.

### Reference Counting

With reference counting, each party holds a valid reference. When one party stops using it, it decrements the count. The resource is destroyed only when the count meets the termination condition per contract.

~~~text
create resource: ref_count = 1
share with B:    ref_count = 2
A releases:     ref_count = 1
B releases:     ref_count = 0
destroy resource
~~~

Reference counts must be updated safely across multiple threads. Additionally, reference cycles can prevent the count from ever reaching 0. Shared ownership also does not by itself prevent one thread from closing a resource while another thread uses it; lifetime and access still require coordination.

## 8. Opening Multiple Resources: Releasing in Reverse Order

If resource B depends on resource A, B must usually be released before A.

Example:

1. Open file.
2. Create parser using the file.
3. Create iterator using the parser.

Logical teardown order:

1. Destroy iterator.
2. Destroy parser.
3. Close file.

~~~mermaid
flowchart TD
    A["Open file"] --> B["Create parser using file"]
    B --> C["Create iterator using parser"]
    C --> D["Destroy iterator"]
    D --> E["Destroy parser"]
    E --> F["Close file"]
~~~

This is the **LIFO (last in, first out)** principle for nested dependent resources: release in the reverse order of creation.

Not every resource strictly requires LIFO. If two resources are independent, order may not matter. For complex dependency graphs, close in reverse topological order based on dependencies.

## 9. Cleanup When Initialization Fails Midway

An initialization function may create several resources and then fail on the final step:

~~~text
initialize_service():
    open log file
    create worker queue
    start worker
    open network socket  // fails
~~~

If the function returns an error without cleaning up already-created resources, each retry can leak file handles, queues, or workers.

### Track Each Successful Step

~~~text
initialize_service():
    log = open_log()
    if log failed:
        return error

    queue = create_queue()
    if queue failed:
        close(log)
        return error

    worker = start_worker(queue)
    if worker failed:
        destroy(queue)
        close(log)
        return error

    socket = open_socket()
    if socket failed:
        stop_and_join(worker)
        destroy(queue)
        close(log)
        return error

    return service(log, queue, worker, socket)
~~~

This is pseudocode. The key point is that each resource is cleaned up only if its corresponding creation step succeeded, and cleanup proceeds in dependency order.

### Initialization Must Leave a Consistent State

After failure, an object should be in a well-defined state, such as:

- Uninitialized.
- Partially initialized and cleaned up.
- Fully initialized.
- Shutting down.
- Destroyed.

Do not leave the caller with an object that looks ready while holding only a subset of resources.

## 10. Cleanup on Exceptions or Unexpected Errors

An operation can terminate along many paths:

- Normal success.
- Error return.
- Exception or fault.
- Timeout.
- Cancellation.
- Early return.
- Process/service shutdown.

If cleanup sits only at the end of the success path, error branches can leak resources.

Common mechanisms across environments:

- Structured cleanup or scope guards.
- try/finally or equivalent mechanisms.
- Context managers or resource scopes.
- Destructors/finalizers per runtime contract.
- Defer/cleanup stacks.
- Explicit close in a single cleanup block.

Names and semantics depend on the language. The general principle is binding the release obligation to the ownership scope so every valid exit path runs cleanup.

### Acquire-Use-Release Pattern

~~~text
resource = acquire()
try:
    use(resource)
finally:
    release(resource)
~~~

If `acquire` fails, there is no valid resource to release. If `use` fails, cleanup still runs. With multiple nested resources, register cleanup for each immediately after its acquire succeeds.

## 11. Close Can Fail

Not every release operation always succeeds.

Examples:

- Flushing or closing a file can report a data write error.
- Committing a transaction can fail.
- Shutting down a socket can hit a state or peer error.
- Unregistering a subscription can time out.
- A device may fail to complete a deinitialize command.

### Distinguishing Cleanup from Confirming Durability

Closing a handle does not necessarily mean data has been persisted durably as required by the application. For files, you may need flush/sync first or check close errors per API. For databases, committing and closing the connection are two distinct operations.

If cleanup fails:

- Record the error and the associated resource.
- Do not silently treat the business operation as succeeded.
- Preserve enough state to retry cleanup if the API permits.
- Do not blindly repeat release if the first call may already have freed the handle.
- You may need to mark the resource unusable or hand it to a recovery manager.

### Do Not Assume Close Is Always Idempotent

Some APIs allow closing multiple times or ignore already-closed handles; others report errors or cause dangerous behavior. With file descriptors, a handle value can be reused by the OS for a new resource. Closing an old value repeatedly can accidentally close a newly opened resource if the program does not manage state properly.

Ensure each ownership token has one clear release path and avoid closing the same handle from multiple owners.

## 12. Resource State and Handle Validity

A handle is usually just an identifier pointing to a resource, not the resource itself. A handle can be valid for a period and become stale after close/release.

A state model:

~~~text
UNINITIALIZED
    -> OPEN
    -> CLOSING
    -> CLOSED
~~~

Additional states may include FAILED, TRANSFERRED, or INVALID.

An API should specify:

- Can operations be called while CLOSING?
- Does close wait for running operations?
- Can a handle be reopened and reused?
- Can callers distinguish an old handle from a new handle?
- If close fails, what state remains?

### Stale Handles and Handle Reuse

Some systems use integers or small values as handles. Once an old resource closes, the same value may be reissued for a new resource. If stale code retains that value and uses it later, it can accidentally affect the new resource.

Safeguards can include:

- Clearing or invalidating handles after release.
- Wrapping handles in objects with state and ownership.
- Using generations/versions if the system manages handles itself.
- Synchronizing close with active operations.
- Not copying raw handles around without a contract.

## 13. Pool-Borrowed Resources

With a pool, callers typically do not open or destroy resources directly. They **acquire a lease** and return it:

~~~text
connection = pool.acquire()
try:
    use(connection)
finally:
    pool.release(connection)
~~~

Here, `release` typically means returning the connection to the pool, not closing the physical socket.

The pool manages:

- Maximum resource count.
- Idle and currently borrowed resources.
- Acquire wait queues.
- Acquire timeouts.
- Health checks and removal of broken resources.
- Idle timeouts and maximum lifetimes.
- Shutdown and closing all resources.

### Do Not Destroy Pool Resources

If a caller takes a connection from a pool and closes the socket itself, the pool may still believe the connection is usable. The next acquire could receive a broken connection.

Conversely, if the caller fails to release the lease, the pool can exhaust even though the connection is no longer used.

Always use the proper release/return operation per the pool's contract.

## 14. Asynchronous Resources Must Stay Alive Until Completion

An asynchronous I/O operation may keep using a buffer, socket, or request context after the initiating function returns.

Example:

~~~text
buffer = allocate()
start_async_write(socket, buffer, callback)

// Function returns, yet the write may not be complete.
~~~

Do not free the buffer or close the socket immediately after the call if the API requires them to live until completion.

A typical lifecycle:

1. Acquire resources.
2. Register the asynchronous operation.
3. Wait for completion, cancellation, or timeout per semantics.
4. Confirm the operation no longer accesses the resources.
5. Release buffers/handles/contexts.

### Cancellation Does Not Prove Stopping

Issuing a cancel request may merely ask the system to abort the operation. The completion callback can still arrive afterward reporting canceled, completed, or error.

Know what the API guarantees:

- Is cancel synchronous and does it wait for I/O to stop?
- Is cancel best-effort?
- Is the callback always invoked even after cancel?
- Does the buffer remain in use until the callback or until another completion event?

Release only when the contract confirms no consumer is still using the resource.

## 15. Concurrency: Multiple Threads Using One Resource

When multiple threads share a handle, closing the resource must be coordinated.

A dangerous race:

1. Thread A starts reading from a socket.
2. Thread B closes the socket.
3. Thread A continues using the handle.
4. Behavior depends on API/OS; it may error, hit invalid state, or interact with a reused handle.

Ways to coordinate:

- A single owner responsible for closing.
- Other threads using managed references/leases.
- Shutdown stopping new operations before close.
- Counting active operations and waiting for them to finish.
- Using locks or state machines to synchronize.
- Sending a close request to the owner thread instead of closing directly.

Do not solve everything with a coarse mutex wrapping all I/O. Long locks cause contention or deadlocks; choose an appropriate ownership and synchronization model.

## 16. Locks and Resources Must Be Released Even on Errors

A lock is a synchronization resource. After acquiring it successfully, every exit path must release the exact lock.

~~~text
lock(mutex)
try:
    update_shared_state()
finally:
    unlock(mutex)
~~~

If an error branch forgets to unlock, other threads may wait forever. Unlocking without owning or unlocking twice violates the synchronization primitive's contract.

### Locks Have Dependency Ordering

If code acquires multiple locks, establish a consistent order to reduce deadlocks. If A is always acquired before B, all code paths using both should follow that order; when releasing, typically release B before A.

Resource tracking for locks should record:

- Which thread owns it.
- Whether the lock is reentrant.
- Acquisition order.
- Lock hold duration.
- Cleanup paths on exceptions/cancellation.

## 17. Subscriptions, Callbacks, and Registrations

Registering a callback or subscription creates a termination obligation:

~~~text
token = subscribe(event_source, handler)
...
unsubscribe(token)
~~~

Without unsubscribing, the event source may keep holding a reference to the handler or user data, preventing objects from being freed or letting callbacks keep firing after the caller believes it stopped.

Some APIs return a registration token; store the token and pass the exact token when unregistering.

### Unregistering and In-Flight Callbacks

Unregistering may stop new events from being dispatched without necessarily waiting for callbacks already underway. Before releasing callback state:

- Check whether callbacks are currently running or pending.
- Wait for completion or use a barrier if supported by the API.
- Prevent callbacks from re-registering during shutdown.
- Ensure callbacks never access destroyed contexts.

## 18. Transactions and Sessions

Transactions and sessions are logical resources, even without a single physical handle.

A transaction typically must end with:

- Commit if changes should be persisted.
- Rollback if the operation failed or was canceled.

Do not simply close the connection and assume the transaction ended as intended. Follow the database or service contract.

Sessions, leases, and subscriptions may require:

- Explicit release.
- Periodic renewal.
- Expiration by TTL.
- Revocation on shutdown.

If a caller loses connectivity, server-side resources may persist until the server detects the disconnect or the lease expires. Recovery must account for remote state, not just in-process state.

## 19. Resource Limits and Resource Exhaustion

Resources typically have limits:

- Maximum file handles or sockets.
- Thread counts and stack memory limits.
- Heap size or container memory limits.
- Maximum connections in a pool.
- Requests or sessions accepted by a service.
- GPU memory capacity or device context counts.
- Timers, subscriptions, or queue items.

If a program opens resources faster than it closes them, the count of held resources climbs steadily:

~~~mermaid
flowchart TD
    A["Create/open resource"] --> B["Resource held"]
    B --> C{"Released on time?"}
    C -->|Yes| D["Return resource to system/pool"]
    C -->|No| E["Active resource count grows"]
    E --> F["Hit quota or limit"]
    F --> G["Acquire fails / latency rises / service degrades"]
~~~

### Why Raising Limits Is Not Always the Solution

Increasing quotas can delay failures yet does not fix leaks or broken lifecycles. If each request leaks one handle, the system will still exhaust resources eventually; it just takes longer.

Before raising a limit, check:

- Does resource count drop after requests complete?
- Does any error path skip cleanup?
- Are pooled resources held too long?
- Are any workers/callbacks never terminating?
- Does legitimate load exceed designed capacity?

## 20. Resource Budgets and Concurrency Limits

An application can proactively bound active resource usage:

- Semaphores limiting concurrent operations.
- Connection pools limiting connections.
- Worker pools limiting threads.
- Bounded queues limiting pending work.
- Memory budgets limiting buffers or caches.

Resource budgets prevent each request from spawning unbounded resources.

For example, if every request opens a new connection and thousands arrive concurrently, socket count can spike. Using a connection pool and concurrency limits keeps actual resource usage under control.

However, limits set too low can cause queueing and timeouts. Measure throughput, latency, utilization, and resource hold duration to pick suitable thresholds.

## 21. Close, Shutdown, Release, and Destroy Are Not Synonymous

Names may look similar yet carry distinct semantics:

| Operation | Typical Meaning |
| --- | --- |
| **close** | Close a handle or access channel |
| **shutdown** | Ask a component to stop operating or close half of a communication channel |
| **release** | Return usage rights or a resource to its owner/pool |
| **destroy** | Tear down an object/context and free internal state |
| **unregister** | Cancel a callback/subscription registration |
| **cancel** | Request stopping pending or running work |
| **join/wait completion** | Wait for a thread/task/callback to finish |
| **commit/rollback** | End a transaction with the desired outcome |

A lifecycle may require multiple steps:

~~~text
stop_accepting_new_work()
cancel_pending_operations()
wait_for_active_operations()
flush_or_commit_if_required()
close_handles()
destroy_context()
~~~

Do not replace all steps with a single `close` call if the contract requires separate shutdown, drain, join, or destroy steps.

## 22. Closing in Dependency Order

A system can form a dependency graph:

~~~text
Application context
    -> Worker pool
        -> Work queue
    -> Network client
        -> Connection pool
            -> Socket
    -> Callback registration
        -> User context
~~~

Before destroying the application context:

- Stop enqueueing new work.
- Stop and join workers.
- Close connections in the pool.
- Unregister callbacks and wait until no callbacks are running.
- Only then free the user context and shared state.

The general rule is releasing consumers before providers: components depending on a resource must stop before the resource they are using.

## 23. Documenting Ownership Structurally

A practical habit is maintaining a resource tracking table:

| Resource | Created/Acquired Where | Owner | Users | Terminated By | Release Condition |
| --- | --- | --- | --- | --- | --- |
| File handle | load_config | Config loader | Parser | close | Parsing finished |
| Socket | client_connect | Network client | I/O worker | shutdown + close | No more I/O |
| Buffer | allocate_request | Request context | Async writer | free | Completion confirmed |
| Subscription | subscribe_events | Event manager | Callback | unsubscribe + wait | No callback running |
| Pool connection | pool.acquire | Pool | Request scope | pool.release | Request no longer needs it |

This table helps when reviewing APIs or investigating leaks. In large systems, equivalent metadata can live in code, tracing, or a resource registry.

### Resource Ledger

A resource ledger is a list or observation mechanism for currently held resources. Each entry can store:

- Resource ID or handle.
- Resource type.
- Acquire timestamp.
- Owner/context.
- Current state.
- Creating stack or operation if tooling supports it.
- Release timestamp.

A ledger helps spot overly long-lived resources, though the ledger itself consumes memory and must avoid holding references that alter the lifetime of tracked resources.

## 24. Measurement and Diagnostics

Track both current resource counts and creation/release rates:

| Metric | Meaning |
| --- | --- |
| **Open resource count** | Number of currently open handles/resources |
| **Acquire rate** | Rate of resource creation or borrowing |
| **Release rate** | Rate of resource return or release |
| **Outstanding resource count** | Number of unreleased resources |
| **Resource age** | How long a resource has been held |
| **Pool utilization** | Fraction of resources currently borrowed |
| **Acquire wait / timeout** | Wait times and failed acquire counts |
| **Close failure count** | Number of cleanup errors |
| **Active callback/worker count** | Work still holding resources |
| **Shutdown duration** | Time spent draining and cleaning up |
| **Quota / limit headroom** | Distance to the limit |

### Resource Leak Investigation Workflow

1. Identify which resource type is growing.
2. Measure counts before and after a cycle of operations.
3. Locate acquisition/creation sites and corresponding release sites.
4. Check error, timeout, cancellation, and early-return branches.
5. Check whether resources are held by pools, caches, callbacks, or workers.
6. Check whether multiple owners might close or hold references concurrently.
7. Verify cleanup actually completed rather than merely issuing a cancel request.
8. Compare resource age and outstanding counts over time.
9. Use platform-appropriate handle inspectors, profilers, leak detectors, or tracing.

If acquire rate exceeds release rate over an extended period, outstanding resources grow. If both rates match while resource age climbs, a subset of resources may be held too long while others close normally.

## 25. Testing Resource Lifecycles

Good tests verify not only business results but also proper resource release.

Cases to test:

- Normal success path.
- Failure immediately after the first acquire.
- Failure after creating multiple resources.
- Mid-operation exceptions or early returns.
- Timeouts and cancellation.
- Late callbacks arriving after unregister.
- Workers running during shutdown.
- Two threads concurrently requesting close.
- Acquiring from a pool and forgetting to release.
- Close returning an error.
- Concurrent initialization calls.
- Shutdown called before initialization or after already shut down.

### Useful Invariants

- Every owned resource is released exactly once per contract.
- Borrowed resources are never closed by borrowers.
- No new operations start after the context transitions to stopping.
- No buffers are freed while I/O still uses them.
- No contexts are destroyed while workers/callbacks still access them.
- After successful shutdown, context-owned resource counts return to expected levels.
- When initialization fails midway, all previously created resources are cleaned up.

Do not check handle counts at only one point in time. Check across many cycles and across error branches to catch cumulative leaks.

## 26. Practical Examples

### Example A — Opening a File to Parse

An application opens a file, creates a parser using the file, and creates an iterator using the parser. Once parsing finishes, the iterator is destroyed first, the parser second, and only then is the file closed.

If the parser holds a view into a file buffer, closing the file before the parser can cause the parser to use invalid data.

### Example B — Sockets and Asynchronous I/O

A client creates a socket, sends an async request, and registers a completion callback. Both socket and buffer must stay alive until completion/cancellation confirms the operation stopped using them. Only then does the client close the socket and free the buffer per ownership.

### Example C — Connection Pools

A request acquires a connection from a pool, runs a query, and releases the connection back to the pool. The caller does not destroy the connection. If the query broke the connection, the caller notifies the pool to discard it rather than returning it as healthy.

### Example D — Subscription Callbacks

A service subscribes to events and the callback holds a reference to a context. On shutdown, the service unsubscribes, waits for any active callbacks to finish, and only then destroys the context. If it only unsubscribes without awaiting callbacks, a pending callback can access a freed context.

### Example E — Mid-Initialization Failure

A service opens a log, creates a queue, and starts a worker, yet fails to open a socket. It must stop/join the worker, destroy the queue, and then close the log. Simply returning an error can leave the next initialization leaking more workers and handles.

### Example F — File Handle Exhaustion

A server opens a file per request, yet a parse-error branch returns before closing. After many failed requests, open handle counts hit the quota and new requests cannot open files.

The fix must place cleanup in a scope guaranteeing execution on every exit path, then test error branches too.

## 27. Practical Principles

1. **Identify resources:** recognize what has its own lifecycle or limit.
2. **Record the owner:** know who holds the right and obligation to release.
3. **Pair acquire/release:** record the matching teardown operation as soon as a resource is created.
4. **Distinguish owned vs. borrowed:** never close a merely borrowed resource.
5. **Transfer ownership explicitly:** after transfer, only the new owner releases.
6. **Clean up on every exit path:** success, error, timeout, cancellation, and exception.
7. **Release in dependency order:** consumers stop before providers; usually reverse creation order.
8. **Never close blindly:** know handle state and semantics before releasing.
9. **Await async completion:** keep buffers, sockets, and contexts alive until no operations use them.
10. **Coordinate threads:** do not close while another thread uses the resource without synchronization.
11. **Return resources to the right place:** pool leases release back to the pool, not direct destruction.
12. **Check cleanup errors:** close/flush/commit can also fail.
13. **Bound concurrency:** use pools, semaphores, and bounded queues to enforce resource budgets.
14. **Measure outstanding resources:** track acquire/release rates, resource age, and quota headroom.
15. **Test error branches:** especially partial initialization, late callbacks, and concurrent shutdown.

## 28. Self-Check Exercises

**Question 1.** Why is an open file considered a resource rather than just data?

**Suggested answer:** It holds a handle and access state managed by the operating system, consumes a limit, and must be closed per contract.

**Question 2.** How does a borrowed resource differ from an owned resource?

**Suggested answer:** A borrower only uses it temporarily and is not responsible for destroying it; the owner must maintain its lifetime and release it on time.

**Question 3.** Why are interdependent resources usually released in reverse order of creation?

**Suggested answer:** Consumers need provider resources during cleanup; releasing consumers first prevents providers from disappearing while still in use.

**Question 4.** If initialization creates three resources and fails on the fourth step, what must happen?

**Suggested answer:** Clean up the successfully created resources in dependency order and leave the object in a consistent state.

**Question 5.** Is calling `close` twice always safe?

**Suggested answer:** No. Semantics depend on the API; handles may be reused, so track state and ensure each owner releases exactly once.

**Question 6.** Why must a buffer not be freed immediately after starting async I/O?

**Suggested answer:** I/O may still be reading/using the buffer; keep it alive until completion/cancellation confirms it is no longer in use.

**Question 7.** Is releasing a pool-borrowed connection the same as closing a socket?

**Suggested answer:** No. Release typically returns the connection to the pool; the pool decides whether to reuse or close it.

**Question 8.** Why does unsubscribing not necessarily allow destroying the callback context immediately?

**Suggested answer:** A callback may already be pending or running; wait for completion per API semantics.

**Question 9.** When open handle counts climb steadily, what should you check before raising the quota?

**Suggested answer:** Check acquire/release pairing, error branches, resource age, callbacks/workers holding handles, and whether pools/caches intentionally retain resources.

## 29. Takeaways

Runtime resources have lifecycles and limits: identify **who creates, who owns, who borrows, who uses, and who releases**. Every acquire/open/create/register operation needs a matching termination path such as release, close, destroy, unregister, cancel, join, commit, or rollback. These operations are not interchangeable; use exact API semantics.

Cleanup must run on every exit path, including mid-operation errors, timeouts, and cancellation. Release consumers before providers, keep resources alive until all asynchronous operations complete, and coordinate threads before closing. **Monitor resource counts, resource age, and quota headroom** to detect leaks or exhaustion before the system degrades. Raising limits is no substitute for fixing broken ownership and cleanup.
