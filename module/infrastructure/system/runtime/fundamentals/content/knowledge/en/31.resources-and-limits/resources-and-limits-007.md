# Leaking Handles, Threads, or Connections Despite Sufficient Memory

## 1. Why Can a Program Still Run Out of Resources When RAM Is Free?

A process can still have plenty of available memory yet fail to open a file, spawn a thread, or acquire a database connection. The reason is that memory and other operational resources have separate quotas, limits, and lifecycles. A runtime may reclaim objects on the heap without automatically returning every file handle, socket, thread, connection, lock, or session the program created.

A **resource leak** occurs when a component keeps holding a resource after it is no longer needed, or fails to return it to its owner/pool per contract. The retained resource may consume negligible RAM, yet its finite count shrinks until a new operation fails.

Examples:

- Each request opens a file, but an error branch forgets to close the file handle.
- A task spawns a new thread that never terminates or goes unmanaged.
- A caller acquires a connection from a pool and forgets to return it after a timeout.
- A socket created for a canceled request is kept alive by a background operation.
- A child process exits, yet the parent never collects its status as required by the OS.

This lesson belongs to the **Resources and Limits** chapter of the **RUNTIME_FUNDAMENTALS** module, examining runtimes of programs and software in general, independent of a single programming language. The focus is distinguishing memory leaks from resource leaks, understanding handle/thread/connection limits, and designing controllable resource lifecycles.

| Term | Meaning |
|---|---|
| **Resource** | Finite resource used by a process or service |
| **Handle / descriptor** | Identifier used to access an OS- or runtime-managed resource |
| **Resource leak** | Resource no longer needed yet still retained or unreturned |
| **Memory leak** | Memory no longer needed yet not reclaimed/reused |
| **Thread leak** | Thread created yet failing to exit or improperly managed |
| **Connection leak** | Connection acquired/opened yet not closed or returned to pool |
| **Quota / limit** | Cap on resource count or capacity |
| **Ownership** | Responsibility for managing lifetime and releasing the resource |
| **Pool** | Manager for reusing a bounded set of resources |
| **Backpressure** | Mechanism to slow/reject producers when consumers or resources cannot keep up |

## 2. Memory Leaks and Resource Leaks Are Different Problems

### 2.1. Memory Leaks

A memory leak occurs when memory is no longer needed yet stays retained, or when an allocator cannot reuse the region. In a garbage-collected runtime, objects can stay reachable via unintended references; in manually managed runtimes, code can forget to free allocations.

Common symptoms:

- Heap or native memory grows over time.
- GC runs more often or pauses lengthen.
- Working set/RSS rises.
- Allocations fail or the process is terminated by the OS due to memory pressure.

### 2.2. Resource Leaks

A resource leak involves off-heap resources or separate quotas. A wrapper object may be tiny, while the resource it represents is scarce.

For instance, an object might contain only an integer file descriptor, yet each descriptor holds an open file description, kernel metadata, and a reference to a file/socket. If a program creates thousands of descriptors without closing them, the heap can stay nearly flat while the open-handle count climbs.

### 2.3. One Leak Can Occur Without the Other

| Memory | External Resource | Interpretation |
|---|---|---|
| Stable | Stable | Possibly normal state |
| Growing | Stable | Possible memory leak or growing cache |
| Stable | Growing | Classic sign of a resource leak |
| Growing | Growing | Possible simultaneous leak of objects and resources |

Do not conclude a process is healthy from heap usage alone. Monitor resource counts, quotas, pool waits, and resource hold durations too.

## 3. Resources That Can Leak

A process or service can use many resource types with different limits:

| Category | Examples | Potential Limits |
|---|---|---|
| File/device handle | File, directory, device, pipe | Per-process handle/descriptor limit |
| Network | Socket, connection, listening endpoint | Socket/port/resource limits, backlog |
| Threading | OS thread, native thread, worker | Process/system thread limits, stack memory |
| Process | Child process, process handle | Process quotas, zombie/reaping rules |
| Database | Connection, cursor, transaction | Pool capacity, server connection limit |
| Synchronization | Mutex, semaphore, event, lock | Kernel object or application quota |
| Off-heap memory | Native allocation, mapping, pinned page | Address space, locked-memory, or device limits |
| Accelerator | GPU context, buffer, command queue | GPU memory/context quota |
| Messaging | Subscription, consumer, broker session | Broker quota, subscription limit |
| Remote service | Lease, reservation, API session | Service quota and expiration policy |

A single resource can be constrained at multiple layers. For instance, a socket can be limited by process descriptor quota, kernel socket memory, ephemeral port availability, NAT tables, or the remote service's quota.

## 4. Handles and File Descriptors

### 4.1. What Is a Handle?

A handle is an identifier a process uses to ask the OS or runtime to operate on a resource. On Unix-like systems, a file descriptor is typically a small integer in the process's descriptor table. On Windows, a handle is an opaque value managed by the OS. Other APIs may use their own object references or tokens.

A handle is not the resource itself. It is an access capability/identifier for the resource and has its own lifetime.

### 4.2. File Handles Represent More Than Disk Files

A descriptor/handle can represent:

- Regular files or directories.
- Sockets and pipes.
- Devices.
- Events, processes, or certain kernel objects.
- Anonymous pipes or IPC channels.

Hence a handle leak can break diverse capabilities, not just file operations.

### 4.3. Descriptors Can Be Duplicated or Inherited

A handle can be duplicated, inherited across processes, or shared via IPC mechanisms. Closing one descriptor does not necessarily close the underlying resource if other references remain. Conversely, closing a handle too early can strip another component of access if ownership is unclear.

### 4.4. Why Do Handle Leaks Cause Sudden Failures Elsewhere?

When the handle count hits its limit, creating any new file/socket/pipe or resource can fail. The error often surfaces far from the leak site: a request fails to open a log file, a health check fails to create a socket, or the server fails to accept new connections.

## 5. Common Causes of Handle Leaks

Common causes:

- Closing handles only on the success path, forgetting exception/error paths.
- Returning early before the close call.
- Callbacks or tasks holding handles longer than expected.
- Duplicating/inheriting handles without closing the copies.
- Opening files/sockets in a loop without bounding counts.
- Canceling a request without canceling or awaiting background operations.
- Closing a wrapper that does not actually own the underlying handle.
- Ignoring flush/close errors so cleanup does not finish.

### 5.1. Example of Missing Cleanup

~~~text
function process_request(path):
    handle = open_file(path)
    if not validate(path):
        return ERROR       // handle is forgotten
    read_data(handle)
    close(handle)
~~~

If validation fails, the function returns without closing the handle.

### 5.2. Cleanup on Every Exit Path

~~~text
function process_request(path):
    handle = open_file(path)
    try:
        if not validate(path):
            return ERROR
        read_data(handle)
        return SUCCESS
    finally:
        close(handle)
~~~

This is pseudocode. Runtimes/languages may provide `finally`, scope guards, `defer`, RAII, or equivalent APIs. The goal is tying cleanup to scope lifetime so both success and failure paths return resources.

### 5.3. Not Every Close Succeeds

Some APIs can report errors on close due to buffered data or late-detected I/O errors. A program should check the close result when data correctness depends on it. However, if close fails, do not blindly repeat a non-idempotent operation when the contract forbids it.

## 6. Thread Leaks: When Thread Count Rises Without Dropping

### 6.1. What Do Threads Consume?

An OS thread typically requires:

- A kernel thread object and scheduler bookkeeping.
- A stack or address region reserved for the stack.
- Thread-local storage and runtime metadata.
- Synchronization resources.
- CPU time when scheduled and context-switch overhead.

Stacks may reserve a large range while committing only part of it; real cost depends on OS/runtime. Even when RAM remains, thread limits, kernel resources, or scheduler overhead can hit ceilings.

### 6.2. Thread Leaks Differ from Task Backlogs

A runtime can run many tasks/fibers/coroutines on a small number of OS threads. Rising tasks do not automatically mean rising OS threads. Distinguish:

- **Thread leak:** OS/native threads persisting unintentionally or failing to exit.
- **Task leak:** tasks/coroutines not completing, held by references, or never canceled.
- **Queue backlog:** pending work growing because producers outpace consumers.
- **Blocked threads:** threads still alive yet waiting on locks, I/O, or other conditions.

These conditions can coexist yet require separate diagnoses.

### 6.3. Causes of Thread Leaks

- Spawning a new thread per request without stopping it properly.
- Workers waiting forever on queues or conditions that are never signaled again.
- Threads blocked on I/O without timeouts/cancellation.
- Thread pools creating workers without bound.
- Threads exiting while the runtime/native API requires join/reap that callers skip.
- Callbacks holding threads or event loops stuck in loops.

### 6.4. Join, Detach, and Lifecycle

Some OSes/runtimes require exited threads to be joined or detached to reclaim part of their bookkeeping. Rules vary by API. Detaching a thread does not make it exit; it only changes how status is reclaimed after exit. Define who requests stop, who awaits completion, and who owns the thread handle.

## 7. Connection Leaks: Connections Opened Yet Never Returned

### 7.1. Connections Can Hold Many Resources

A database or network connection can hold:

- Sockets and kernel buffers.
- Server-side sessions.
- Authentication/session state.
- Transactions or cursors.
- Server-side memory and workers.
- Slots in a connection pool.

A connection leak can therefore exhaust resources on both client and server.

### 7.2. Connection Leaks in Pools

A pool typically issues a connection/lease to a caller. Once finished, the caller must return the connection to the pool or close it per contract. If the caller forgets to release, the pool treats the connection as still borrowed even after business code finishes.

~~~text
connection = pool.acquire()
execute_query(connection)
// Forgot pool.release(connection)
~~~

After several requests, the pool has no idle connections left. New requests wait or time out, even though both database and application process still have RAM.

### 7.3. Connection Leaks vs. Unhealthy Connections

Not every unreturned connection is a leak. A connection might be executing a long query, awaiting a transaction, stuck in a network partition, or intentionally kept idle by the pool. Distinguish:

- Active connections serving requests.
- Borrowed connections not yet returned.
- Idle connections belonging to the pool.
- Stale/broken connections needing removal.
- Connections held by unclosed transactions/cursors.

### 7.4. Cursors and Transactions Have Separate Lifetimes

Closing a connection without handling cursors/transactions can trigger rollbacks, errors, or retained server-side resources depending on the API. Close cursors/result sets and commit/roll back transactions per contract before returning a connection to the pool.

## 8. Why Leaks Often Surface Only Under Load

A small application or test run with few requests may never hit quotas. Under higher load, each request holds a resource longer or drops a tiny fraction without releasing; counts accumulate until hitting limits.

For example, if each request leaks one descriptor at 5 requests/second, after 10 minutes roughly 3,000 descriptors accumulate. Each wrapper's heap footprint is a few bytes or tens of bytes, so memory charts stay nearly flat.

### 8.1. Linear Leaks

If each operation creates \(a\) resources and releases only \(r\), the net increase is:

\[
\Delta R = a-r
\]

After \(N\) operations, absent other reclamation mechanisms:

\[
R_N = R_0 + N(a-r)
\]

Even a small positive \(a-r\) drives resource counts up without bound over operations.

### 8.2. Hold-Time Leaks

Even without permanent leaks, holding resources longer than necessary increases concurrent usage. By Little's Law in steady state, average held resources approximately equal arrival rate times average hold time:

\[
L \approx \lambda W
\]

Where \(L\) is average resources in use, \(\lambda\) is request rate/second, and \(W\) is resource hold time. If a connection is held across work that does not need the database, \(W\) increases and the pool can exhaust even though every connection is eventually returned.

### 8.3. Resource Leaks Trigger Failure Cascades

One progression pattern:

~~~mermaid
flowchart TD
    A["Resource not released"] --> B["Available resources shrink"]
    B --> C["Acquire/open starts waiting"]
    C --> D["Request latency increases"]
    D --> E["Requests time out and retry"]
    E --> F["Concurrency and queues grow"]
    F --> G["Resources held longer"]
    G --> B
~~~

Retries and queueing can amplify the problem. A small initial leak can escalate into an outage when the system retains many requests waiting on resources.

## 9. Resource Limits Sit at Multiple Layers

Free RAM does not mean every quota has room:

| Layer | Example Limits |
|---|---|
| Process | File descriptors, handles, threads, address space |
| OS/kernel | Total sockets, processes, kernel objects, locked memory |
| Container/cgroup | PID/thread quota, memory/CPU quota, file limits per config |
| Runtime | Thread pools, workers, task queues, native allocation budgets |
| Application | Connection pools, semaphores, bounded queues |
| Database/service | Max connections, cursors, sessions, concurrent requests |
| Device | GPU contexts, buffers, command queues |
| Remote platform | API quotas, leases, sessions, reservations |

An operation can fail at any layer. For instance, spawning a thread requires process, OS, container, and runtime resources; a connection requires a pool slot, a client socket, and a database slot/session.

### 9.1. Per-Process vs. System-Wide Limits

A process may hit its per-process handle limit while the OS still has many global handles. Conversely, each process may stay below its individual limit while the global system runs out of kernel resources.

### 9.2. Dynamic Limits

Quotas can change with container configs, admin policies, server load, or autoscaling. Do not hard-code assumptions that a machine always allows the same number of threads/connections.

## 10. File Descriptor and Socket Exhaustion

### 10.1. Sockets Consume Handles Too

Each socket usually needs a descriptor/handle plus kernel state and buffers. If a program opens outbound connections without closing them, socket count climbs. This can cause:

- Inability to create new sockets.
- Inability to accept new connections.
- Ephemeral port exhaustion under certain connection patterns.
- Increased kernel memory and connection tracking state.
- Holding connection state longer on peers or NAT devices.

### 10.2. TIME_WAIT Does Not Equal a Socket Leak

After a TCP connection closes, the system may retain the TIME_WAIT state briefly per protocol to handle delayed packets and preserve sequence safety. TIME_WAIT is an intentional network state and does not automatically prove the application forgot to close. Distinguish sockets still owned by the process from kernel TCP state retained post-close.

### 10.3. Connection Pooling and Keep-Alive

Connection pools or HTTP keep-alive intentionally keep sockets idle for reuse. That is not a leak if capacity, idle timeouts, maximum lifetimes, and shutdown policies exist. A leak occurs when resources are held outside policy or cannot return to the pool.

## 11. Pool Exhaustion and Backpressure

Finite pools must specify behavior when resources run out:

- Wait until acquire timeout.
- Reject new requests.
- Reduce producer concurrency.
- Use bounded queues.
- Prioritize critical work.
- Expand capacity only when downstream allows.

Do not create unbounded connections/threads to dodge pool exhaustion. Doing so simply shifts the bottleneck onto the database, OS, or scheduler.

### 11.1. Capacity Does Not Equal Max Concurrent Requests

If each request needs a connection for only a fraction of its duration, a pool can serve more concurrent requests over time than its connection count. Yet if callers hold connections for the entire request, hold times rise and throughput drops.

### 11.2. Keep Resource Holds Short

Do not hold a database connection while:

- Waiting for user input.
- Calling an unrelated external API.
- Serializing a large response.
- Running a long CPU task.
- Waiting on another timer or queue.

Acquire resources close to when they are needed and release immediately after completing the work that depends on them.

### 11.3. Timeouts Are Needed on Every Wait Step

Pool acquires, connects, reads/writes, lock waits, and shutdowns all need appropriate timeouts or cancellation policies. Waiting indefinitely can turn a resource leak into a thread/task leak because workers stay stuck waiting.

## 12. Ownership and Cleanup Across All Control Paths

### 12.1. Identify the Owner

For each resource, answer:

1. Who creates or acquires it?
2. Does ownership transfer to the caller?
3. Who is allowed to close/release it?
4. Who is responsible if the operation errors or cancels?
5. Is the resource truly closed or returned to a pool?
6. Can it be released multiple times?

### 12.2. Scope-Based Cleanup

A general pattern:

~~~text
resource = acquire()
try:
    perform_work(resource)
finally:
    release(resource)
~~~

Mechanisms like RAII, `using`, `defer`, `finally`, or scope guards automate cleanup on scope exit. They cover early returns and exceptions, though proper ownership must still be established.

### 12.3. Finalizers Are Only a Fallback

Finalizers/GC are not guaranteed to run immediately when a wrapper becomes unreachable. If the handle quota is much smaller than the heap budget, a program can exhaust handles long before GC decides to collect wrappers. Explicit cleanup remains the primary mechanism.

### 12.4. Cleanup Must Be Idempotent When Multiple Paths Trigger It

If a timeout handler and normal completion both try to release a resource, ensure only one path performs the actual release. State machines or ownership tokens prevent double-close/double-return.

## 13. Cancellation, Timeouts, and Async Operations

### 13.1. Canceling a Task Does Not Mean Resources Are Returned

A canceled task may still have OS I/O operations, pending callbacks, or native code using buffers. Releasing handles/buffers prematurely can cause use-after-close or corruption.

### 13.2. Wait for Completion/Cancellation Acknowledgment

For async I/O, follow the contract:

1. Request cancellation if the API supports it.
2. Wait for completion or cancellation result.
3. Confirm the operation no longer accesses the buffer/handle.
4. Release the resource.

Some APIs automatically cancel operations when closing a handle; others require waiting for completion. Never guess behavior.

### 13.3. Timeouts and Uncertain Outcomes

A caller timeout does not prove the server stopped processing. A database query may still be running or a transaction may have committed. Use cancellation protocols, server-side query timeouts, request IDs, and state checks when side effects matter.

## 14. Thread Pools, Worker Pools, and Task Backlogs

Thread pools bound OS thread counts and reuse them. Yet pools do not automatically prevent task backlogs:

- If workers block long, queues can grow.
- If queues are unbounded, memory and latency grow.
- If workers wait on resources held by other tasks, deadlock or starvation can occur.
- If pools spawn threads without limit, thread exhaustion still happens.

### 14.1. Bounded Worker Pools

A worker pool must specify:

- Maximum worker count.
- Queue capacity.
- Behavior when queue is full.
- Shutdown/drain policy.
- Task timeouts/cancellation.
- Error handling and worker replacement.

### 14.2. Thread Starvation

Thread starvation occurs when existing workers are occupied by waiting or blocking tasks, leaving runnable work without threads. This is not necessarily a thread leak, yet symptoms look similar: new requests fail to progress even though thread count stays flat.

### 14.3. Do Not Block Workers Waiting on Their Own Pool

If every worker waits on another task enqueued into the same pool, no workers remain to execute that task. This is a form of thread-pool starvation/deadlock. Avoid nested blocking waits or separate executors appropriately.

## 15. Processes, Child Processes, and Thread Lifecycles

A process may spawn child processes to run tools or workers. The parent must manage:

- When the child exits.
- Exit status.
- Process handles/descriptors.
- Standard input/output/error pipes.
- Timeouts and termination policies.
- Waiting/reaping per OS rules.

On some Unix-like systems, an exited child process not yet waited on by its parent can remain in a zombie state so the parent can collect its exit status. On other systems, handle/process object mechanisms differ. Do not assume closing a process handle alone terminates the child or reclaims all associated resources.

## 16. Detecting Resource Leaks with Metrics

Useful metrics:

| Metric | What to Observe |
|---|---|
| **Open handles/descriptors** | Open handles per process and type |
| **Socket states** | Established, listening, closing, TIME_WAIT, and process-owned sockets |
| **Thread count** | OS thread count over time |
| **Thread states** | Running, runnable, blocked, waiting |
| **Worker pool active/idle** | Busy vs. available workers |
| **Task queue depth** | Pending work count |
| **Connection pool active/idle** | Borrowed vs. idle connections |
| **Pool waiters/acquire latency** | Waiting callers and acquire durations |
| **Connection age/borrow duration** | Resource hold duration |
| **Cursor/transaction count** | Open database resources |
| **Resource acquire/release rate** | Resource creation vs. return rates |
| **Cleanup failure count** | Failed close/release counts |
| **Quota utilization** | Usage relative to limit |

### 16.1. Counting Over Time Matters More Than a Single Snapshot

A snapshot shows only how many handles exist right now. A time series reveals whether counts stay flat, climb linearly, spike in bursts, or drop after load ends. Leaks typically show up as baselines failing to return after each load wave.

### 16.2. Track Lifetimes

Record acquire timestamps, owner/component, resource type, and release timestamps. Unusually long-held resources can be spotted via lifetime histograms/percentiles.

### 16.3. Correlate with Workload

Compare resource counts against request rates, concurrency, queue depth, error rates, and deployment events. If every request nudges handle count up by one and it never drops afterward, that is a strong leak signal.

## 17. Platform-Specific Diagnostic Tools

Tool names and paths depend on the operating system, though information falls into clear groups:

- **Process handles:** list of open descriptors/handles and their targets.
- **Threads:** thread list, states, stacks, and wait reasons.
- **Sockets:** process-owned sockets, TCP states, local/remote endpoints.
- **Database:** open sessions, connection pools, transactions, and cursors.
- **Runtime:** thread pools, task queues, native memory, and resource counters.
- **Container/OS:** PID limits, descriptor limits, cgroup quotas, and kernel resource pressure.

For example, on Unix-like environments `/proc/<pid>/fd`, `lsof`, `ps`, `ss`, or `ulimit` can observe certain states. On Windows, Process Explorer, Resource Monitor, Performance Monitor, or appropriate handle/process tools apply. These are platform examples; permissions and interpretation vary.

Do not look solely at system-wide socket totals to conclude a specific process is leaking. Filter by PID, owner, endpoint, and lifetime.

## 18. Testing for Leaks with Load Tests and Soak Tests

### 18.1. Load Tests

Load tests generate controlled traffic to check resource counts at varying concurrency levels. Monitor:

- Resource counts before, during, and after load.
- Peak usage and quota utilization.
- Acquire/release balance.
- Error rates as load increases.
- Acquire and request latencies.

### 18.2. Soak Tests

Soak tests sustain steady load over an extended period. They catch slow leaks invisible in short tests. After each load cycle, resource counts should return to baseline or an explainable idle pool level.

### 18.3. Failure Injection

Exercise failure paths:

- Validation failure after acquire.
- Mid-operation exceptions.
- Timeouts while holding connections.
- Cancellation during I/O.
- Downstream connection resets.
- Pool exhaustion.
- Shutdown with in-flight tasks.
- Cleanup/close errors.

### 18.4. Verify Baseline After Idle

After stopping load and waiting for the system to drain per policy, re-measure resource counts. If handle/thread/borrowed connection counts keep climbing across identical cycles, investigate lifetimes and cleanup.

## 19. Designing to Prevent Resource Leaks

Practical principles:

1. Give every resource a clear owner.
2. Keep acquire and release close together in code structure.
3. Run cleanup on all success/error/cancel paths.
4. Use scope-based cleanup when supported by the runtime.
5. Bound thread, connection, and queue counts.
6. Set timeouts on acquires and blocking operations.
7. Return connection leases to pools rather than closing under the wrong owner.
8. Never spawn unbounded threads/connections per request.
9. Wait for async operations to finish before releasing required buffers/handles.
10. Track resource counts and lifetimes with metrics.
11. Test failure paths and run soak tests.
12. Use leases/expirations for remote resources where appropriate.

### 19.1. Resource Budgets

A service can define budgets by category:

~~~text
max_open_files
max_outbound_sockets
max_database_connections
max_worker_threads
max_inflight_tasks
max_gpu_contexts
max_pending_subscriptions
~~~

Budgets should sit at or below actual quotas after reserving headroom for logging, monitoring, health checks, and admin work. Never let individual subsystems independently consume the entire process limit.

### 19.2. Admission Control

Before accepting more work, a service can check capacity or use semaphores/bounded pools. Once budgets are reached, failing fast or applying backpressure protects the system from accepting work without resources to execute it.

### 19.3. Graceful Shutdown

Orderly shutdown should:

- Stop accepting new requests.
- Stop producers/timers creating new work.
- Drain or cancel running tasks per policy.
- Wait for required I/O completions.
- Return connections and handles.
- Close pools and workers.
- Record cleanup failures.

Forced termination can still skip cleanup; remote resources need timeouts, lease expiry, or reconciliation mechanisms.

## 20. Example: Connection Pool Exhausted Despite Stable Heap

Suppose a service has a pool of 20 connections. Each request borrows a connection, queries the database, and returns it. An error branch forgets to return the connection:

~~~text
connection = pool.acquire()
try:
    result = query(connection)
    if invalid_result(result):
        return ERROR
    return SUCCESS
finally:
    pool.release(connection)
~~~

Without `finally` or equivalent scoped cleanup, requests taking the error branch increment borrowed connections. After 20 such errors, no idle connections remain in the pool.

Symptoms:

- Heap and GC stay stable.
- The database may still be far below its server-wide limit.
- Pool active/borrowed hits 20/20.
- Pool waiters and acquire latency climb.
- Request timeouts and retries amplify load.

Investigation should inspect connection borrow durations, stack traces/owners of the longest borrowers, open transactions/cursors, and non-releasing error paths. Increasing pool size merely delays failure if the leak persists.

## 21. Example: Thread Count Climbs While Memory Hardly Rises

A server spawns a new thread per long-lived connection:

~~~text
on_connection(socket):
    thread = create_thread(handle_connection, socket)
    // No concurrency limit or stop policy
~~~

If many connections arrive and some handlers wait forever, thread count grows. Each thread carries stack reservations, kernel metadata, and scheduler cost. Application heap objects may be tiny, so memory charts show no obvious trend.

Solutions can include:

- Using bounded worker pools or event-driven I/O where appropriate.
- Setting idle/read timeouts.
- Bounding concurrent connections.
- Propagating cancellation when clients disconnect.
- Tracking thread states and stack/wait reasons.
- Ensuring workers have explicit lifecycles and shutdown paths.

## 22. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Plenty of RAM means the process still has resources." | Handles, threads, connections, and other quotas may already be exhausted. |
| "Resource leaks always increase heap usage." | Wrappers can be tiny while resource counts climb. |
| "GC will close files/sockets as soon as wrappers lose references." | GC does not guarantee timely release of external resources. |
| "Thread leaks and task backlogs are the same." | Tasks can run on fixed worker pools; threads and tasks need separate metrics. |
| "A thread exiting means all bookkeeping is reclaimed." | Some APIs require join/detach/reap per contract. |
| "Idle connections in a pool are a leak." | Idle connections can be kept intentionally for reuse. |
| "A connection timeout means the server canceled the query." | Client timeout does not prove the server-side operation stopped. |
| "TIME_WAIT proves the application forgot to close sockets." | TIME_WAIT can be a normal post-close TCP state. |
| "Increasing pool size fixes a connection leak." | It only increases quota temporarily; the leak keeps accumulating. |
| "Closing a wrapper always closes the underlying handle." | True only if the wrapper owns the resource per contract. |
| "Canceling a task frees all resources immediately." | Async operations may still be in-flight; wait for completion/cancel semantics. |
| "Raising OS limits is always safe." | It can mask leaks and increase pressure on the kernel/dependencies. |
| "One resource-count snapshot is enough to conclude." | Need time series, lifetimes, and workload correlation. |
| "Process exit undoes all external resources." | Remote sessions, leases, transactions, and child processes may persist. |

## 23. How to Reason About Resource Leaks

~~~text
          ACQUIRE RESOURCE
                 |
           USE RESOURCE
                 |
       SUCCESS / ERROR / CANCEL
                 |
          RELEASE / RETURN
                 |
       VERIFY RESOURCE COUNT
                 |
      +----------+-----------+
      |                      |
  COUNT STABLE           COUNT GROWS
      |                      |
  HEALTHY LIFECYCLE      INVESTIGATE LEAK
                             |
              OWNERSHIP / CLEANUP / QUOTA
                             |
              BOUND / BACKPRESSURE / RECOVER
~~~

A resource leak does not need to increase RAM. A tiny handle, thread, or connection can hold a finite resource in the OS, runtime, database, or external service. When counts or hold times exceed capacity, new operations fail; retries and queueing can amplify the incident.

When designing a runtime or application, specify **which resources are acquired, which layer holds the quota, which owner must release, whether all error/cancel paths clean up, until which completion async operations still hold resources, whether pools/workers are bounded, and which metrics prove counts return to baseline**. Clear ownership, lifetime, timeout, and backpressure management prevents handle, thread, or connection exhaustion even when memory remains ample, in software runtimes in general and independent of a specific programming language.
