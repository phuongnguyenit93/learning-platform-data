# Semaphores and Limiting Concurrent Access Units

A system may receive thousands of requests at once, while underlying resources can only serve a small number at a time. For example, a service may have only 20 database connections, an image processor may have only 4 workers, or a device may allow only a limited number of concurrent operations. If all tasks access resources immediately upon creation, the system can become overloaded, suffer elevated latency, or exhaust resources.

A **semaphore** is a synchronization primitive that uses a permit counter to control how many units of work can enter a processing region or use a pool of resources simultaneously. A task must acquire a permit before proceeding; upon completion, it releases the permit so another task can use it.

This lesson belongs to the **Synchronization** chapter of **RUNTIME_FUNDAMENTALS**. Here, "runtime" refers to the runtime of programs and software in general, not bound to any specific programming language. Semaphores can be used across threads, runtime-managed tasks, or processes, depending on the primitive and sharing scope provided by the platform.

## 1. What Problem Do Semaphores Solve?

Suppose a service has 20 database connections. 500 requests may want to query simultaneously, yet only 20 requests may hold connections at the same time. Remaining requests must wait, queue, or be rejected according to policy.

Without limits:

- Too many connections may be opened or borrowed at once.
- Per-request memory and auxiliary resources spike.
- The database becomes overloaded and responds slowly.
- Request timeouts can cascade into a retry storm.

When bounded by a semaphore with 20 permits:

- Each request must acquire one permit before using a connection.
- At most 20 requests hold permits concurrently.
- The 21st request onward must wait or handle a timeout.
- When a request releases a permit, a waiter can be woken up.

A semaphore therefore controls the **concurrency limit** independently of the total number of existing tasks.

## 2. Permits and the Semaphore Counter

A semaphore maintains a count of **permits** (access rights). For a counting semaphore with current value N:

- If permits remain, an acquire/wait operation takes one permit and decrements the counter by one.
- If no permits remain, the caller must wait until a permit becomes available or the operation ends via timeout/cancellation.
- A release/post operation returns one permit; the counter increments or a waiter is woken according to the primitive's mechanism.

Example of a semaphore initialized with 3 permits:

```text
Initial: 3 permits

Worker A acquire -> 2 remaining
Worker B acquire -> 1 remaining
Worker C acquire -> 0 remaining
Worker D acquire -> must wait

Worker B release -> a waiter may be woken
Worker D receives permit -> proceeds
```

Diagram:

```mermaid
flowchart TD
    A["Semaphore has 3 permits"] --> B["A, B, C acquire"]
    B --> C["Counter at 0"]
    C --> D["D acquire: waits"]
    D --> E["B releases permit"]
    E --> F["D is granted permit"]
    F --> G["D continues work"]
```

A permit represents permission to enter a bounded region, not necessarily a specific resource object. For a connection pool, a permit may represent a connection slot; for request throttling, it may simply represent an execution slot.

## 3. Two Fundamental Operations: Acquire and Release

API names vary across platforms, though meanings are generally equivalent:

| Operation | Other Common Names | Effect |
| --- | --- | --- |
| Acquire | wait, P, down, take | Takes one permit; waits if none remain |
| Release | post, signal, V, up, give | Returns/adds one permit and may wake a waiter |

Pseudocode:

```text
semaphore = Semaphore(initial_permits = 3)

function do_work():
    semaphore.acquire()
    try:
        use_limited_resource()
    finally:
        semaphore.release()
```

A key rule is that **every release must match a successful acquire**. If acquire fails due to timeout or cancellation, the caller must not release as though it had obtained a permit.

### 3.1. Acquire Can Wait or Return Immediately

Some primitives support multiple acquisition modes:

- **Blocking acquire:** waits until a permit is available.
- **Try-acquire:** attempts to acquire immediately; returns failure if none remain.
- **Timed acquire:** waits at most a specified duration.
- **Interruptible/cancellable acquire:** stops waiting on interrupt or cancellation per API contract.

Applications must choose appropriate behavior. An interactive request generally should not wait indefinitely; an internal worker might wait longer provided queues and shutdown are managed properly.

## 4. Counting Semaphores and Binary Semaphores

### 4.1. Counting Semaphore

A **counting semaphore** manages from 0 up to N permits. It fits scenarios requiring a limit on concurrent units:

- At most 10 active database queries.
- At most 4 image decoding tasks.
- At most 32 requests processed against a resource group.
- Up to 8 free slots in a buffer or queue.

The initial value typically reflects allowed capacity. If the semaphore represents finite resources, ensure no extra releases push the counter beyond capacity.

### 4.2. Binary Semaphore

A **binary semaphore** has two permit states: one permit available or zero permits available. It is often used for signaling between execution units or guarding simple processing.

However, a binary semaphore is not automatically equivalent to a mutex:

- A mutex typically has ownership: the locking thread is responsible for unlocking.
- A semaphore manages permits; depending on platform semantics, a different thread may release a permit.
- Mutexes often include owner-death handling, priority inheritance, or wrong-owner unlock checks on some systems.
- A binary semaphore can act as an event signal; a mutex is designed to protect critical sections.

Do not substitute a binary semaphore for a mutex merely because both have 0/1 states. Choose primitives based on required ownership and synchronization contracts.

## 5. How Does a Semaphore Differ from a Mutex?

Both primitives can cause work to wait, yet their purposes differ.

| Criterion | Semaphore | Mutex |
| --- | --- | --- |
| State | One or more permits | Lock unlocked / held |
| Primary purpose | Limit resource users or count events | Protect critical sections and shared data |
| Concurrent units passing | Counting semaphore can allow N | Usually only one owner holds the lock at a time |
| Ownership | Usually not tied to an owner like a mutex | Usually tied to the owning thread/task |
| Release/unlock | Returns a permit per semaphore contract | Valid owner releases the mutex |
| Example | Limit to 10 connections, 4 workers | Protect data structure updates |

A semaphore does not automatically protect data structure consistency. If multiple workers acquire different permits and concurrently modify a shared queue or map, a mutex, atomics, or another synchronization protocol is still required for that data.

Conversely, a mutex does not directly express "10 slots available." You could build one with a counter and a condition variable, but a semaphore already provides a permit model tailored to counting.

## 6. Limiting Concurrent Access Units

An application may spawn more tasks than resources permit. A semaphore establishes a control gate:

1. A task is created or dequeued.
2. The task acquires a permit.
3. If a permit is obtained, the task enters the bounded processing region.
4. If permits are exhausted, the task waits or is rejected per policy.
5. Upon completion, the task releases the permit.
6. The next waiting task can proceed.

### 6.1. Concurrency Bound Formula

If a semaphore is initialized with N permits and each task holds exactly one permit for the entire duration it uses the resource, the number of concurrent tasks inside the protected region cannot exceed N.

Example:

```text
MAX_CONCURRENT = 8
semaphore = Semaphore(8)

function handle_request(request):
    semaphore.acquire()
    try:
        call_expensive_service(request)
    finally:
        semaphore.release()
```

If 100 requests arrive at once, at most 8 execute the bounded processing step concurrently. Remaining requests wait at the semaphore; this does not mean only 8 requests exist in the entire system.

### 6.2. What Scope Should a Semaphore Bound?

Permits bound only the work between `acquire` and `release`. Acquiring too early causes tasks to hold permits while waiting for unrelated data or executing steps that do not need the resource, reducing utilization.

Acquiring too late allows multiple tasks to consume the resource before passing through the gate.

Place permit acquisition closely around the section that actually uses the constrained resource, while holding it long enough to guarantee capacity is not exceeded.

## 7. Example: Limiting Database Connections

Suppose an application has a pool of 12 connections. A semaphore with 12 permits limits how many requests may borrow connections.

```text
db_slots = Semaphore(12)

function query_database(sql):
    db_slots.acquire()
    try:
        connection = pool.acquire_connection()
        try:
            return connection.execute(sql)
        finally:
            pool.release_connection(connection)
    finally:
        db_slots.release()
```

In real designs, a connection pool often manages its own limit and queue internally. Adding an external semaphore may be redundant or create two layers of waiting. Choose a single mechanism with clear ownership or clearly define each layer's role.

### 7.1. Why Must Permits Be Returned on Every Path?

If a query throws an error or times out without releasing its permit, that permit is lost. Over repeated errors, the semaphore can be exhausted even when no request is actually using a connection. This is a **permit leak**.

Use `finally`, scope guards, `defer`, or equivalent cleanup mechanisms to ensure a permit is returned after every successful acquire.

### 7.2. Never Release Twice

If an error branch releases a permit and a `finally` block releases it again, the counter can exceed capacity. More tasks than the configured limit can then enter the region.

Some semaphores lack an upper bound so over-releasing inflates permits indefinitely; bounded semaphores detect and report an error when releasing past max capacity. Never rely on the primitive catching bugs; ownership and cleanup design must be exact.

## 8. Producer-Consumer and Bounded Buffers

Semaphores are often used to synchronize item counts and empty slots in fixed-capacity buffers.

Suppose a buffer has N slots:

- Semaphore `empty_slots` initialized to N: available empty slots.
- Semaphore `full_slots` initialized to 0: items available to consume.
- A mutex protects queue structure updates.

Pseudocode:

```text
Producer:
    empty_slots.acquire()
    lock(buffer_mutex)
    buffer.push(item)
    unlock(buffer_mutex)
    full_slots.release()

Consumer:
    full_slots.acquire()
    lock(buffer_mutex)
    item = buffer.pop()
    unlock(buffer_mutex)
    empty_slots.release()
    process(item)
```

Diagram:

```mermaid
flowchart TD
    P["Producer"] --> A["Acquire empty slot"]
    A --> B["Lock buffer"]
    B --> C["Push item"]
    C --> D["Unlock buffer"]
    D --> E["Release full slot"]
    E --> Q["Buffer"]
    Q --> F["Consumer acquires full slot"]
    F --> G["Lock buffer"]
    G --> H["Pop item"]
    H --> I["Unlock buffer"]
    I --> J["Release empty slot"]
    J --> A
```

Two semaphores represent two distinct counting conditions. The mutex protects the queue structure against concurrent push/pop operations. Semaphores alone do not make buffer operations safe if multiple producers/consumers modify the data structure simultaneously.

## 9. Semaphores Bounding a Worker Pool

A worker pool may have 100 pending tasks while wanting at most 6 tasks executing an expensive CPU or I/O step concurrently.

A semaphore can limit tasks entering that processing stage:

```text
expensive_slots = Semaphore(6)

worker(task):
    expensive_slots.acquire()
    try:
        perform_expensive_step(task)
    finally:
        expensive_slots.release()
```

If the goal is to limit how many worker threads exist, a semaphore does not replace configuring pool size. If the goal is to limit how many tasks concurrently use a resource, a semaphore complements the pool.

Distinctions:

- **Worker count:** number of worker threads/task runners created.
- **Queue capacity:** number of tasks allowed to wait in the queue.
- **Concurrency limit:** number of tasks currently inside the bounded processing region.
- **Rate limit:** number of operations allowed to start per unit of time.

A semaphore limits concurrency, not the start rate per second. Rate limiting requires token buckets, leaky buckets, fixed/sliding windows, or equivalent mechanisms.

## 10. Weighted Semaphores: Tasks Consuming Multiple Permits

Not every task consumes the same amount of resource. A small task might require one slot, while a large task requires four. A **weighted semaphore** allows acquiring/releasing a specified weight of permits.

Example:

```text
capacity = 10 permits

small_job.acquire(1)
large_job.acquire(4)

... perform work ...

large_job.release(4)
small_job.release(1)
```

If 7 permits are currently held, a task needing 4 permits must wait even though 3 permits remain free. This is correct behavior if the task needs all resources at once.

### 10.1. Fairness Trade-Offs

If the waiter at the head of the queue needs 8 permits while only 5 are free, later waiters needing only 1 permit could either:

- Be allowed to bypass to increase resource utilization, risking starvation for the large waiter.
- Be required to wait in FIFO order to preserve ordering, leaving those 5 free permits idle while waiting.

Policy depends on fairness and utilization goals. Not all weighted semaphores use the same permit granting rules.

## 11. Fairness, Starvation, and Wake-Up Order

With multiple waiters, a semaphore must decide who receives the next permit. Some primitives approximate FIFO; some make no ordering guarantees; some prioritize waiters per custom policies.

### 11.1. FIFO Fairness

If waiters are served in arrival order, earlier work generally receives permits earlier. This reduces starvation, though it can lower utilization in some cases—particularly with weighted acquires.

### 11.2. Starvation

**Starvation** occurs when a waiter repeatedly fails to obtain a permit while the system continues granting permits to other work. Causes include:

- The primitive makes no fairness guarantee.
- Newly arriving tasks repeatedly acquire ahead of older waiters.
- Some holders retain permits for too long.
- Priorities or weighted requests continually pass over a particular group.

### 11.3. Fairness Has a Cost

FIFO queues or reservations can require additional synchronization and bookkeeping. If maximum throughput is the goal, an unfair primitive may be faster, though tail latency and starvation must be evaluated.

Do not assume a semaphore is FIFO by default. If the application depends on ordering, choose a primitive with explicit guarantees or build an application-level admission queue.

## 12. Async Semaphores Without Blocking Workers

In runtimes with event loops or user-level tasks, acquisition can be asynchronous:

```text
async function handle_request(request):
    await async_semaphore.acquire()
    try:
        await call_remote_service(request)
    finally:
        async_semaphore.release()
```

When permits are exhausted, the task can suspend and yield the worker/event loop to handle other tasks. When a permit is returned, the runtime wakes the task.

Key difference:

- **Blocking semaphore:** caller/OS thread may block while waiting.
- **Async semaphore:** the task suspends; the worker can continue running other tasks.

An async semaphore does not automatically make inner operations asynchronous. If a task calls a blocking API on a single-threaded worker, the worker still blocks. Use appropriate I/O APIs and understand the scheduler model.

## 13. Timeouts, Cancellation, and Shutdown

A task waiting for a permit may need to terminate before a permit arrives:

- Request hits its deadline.
- User cancels the operation.
- Service is shutting down.
- Downstream resource becomes unavailable.

Some APIs support timed or cancellable acquisition. On timeout/cancellation, the operation must clearly report that no permit was acquired. The caller releases only if acquisition succeeded.

Pseudocode:

```text
acquired = semaphore.try_acquire(timeout)
if not acquired:
    return BUSY_OR_TIMEOUT

try:
    perform_work()
finally:
    semaphore.release()
```

During shutdown, determine:

- Are tasks holding permits allowed to finish or asked to cancel?
- How are waiting tasks woken up and given errors?
- Are permits returned when tasks are cancelled?
- Can late completion callbacks cause duplicate releases?
- Is the underlying resource closed before permits are released?

Releasing a permit too early can let a new task enter while an old resource is still in use. Releasing too late reduces capacity. Release timing must match when the resource is genuinely no longer occupied.

## 14. Common Mistakes When Using Semaphores

### 14.1. Permit Leak

Acquire succeeds, but an execution path fails to release. Over time, the semaphore drains even though resources are idle.

**Prevention:** put cleanup in `finally`/scope guards; check all return, exception, timeout, and cancellation branches.

### 14.2. Over-Release

Releasing more times than successful acquisitions. The counter can exceed capacity and defeat concurrency limits.

**Prevention:** tie permit ownership to a scope or token; assign release responsibility to a single place; use bounded semaphores or assertions if supported.

### 14.3. Holding Permits Too Long

A task acquires a permit and then performs unrelated work, waits on user input, or waits on another system. Capacity stays occupied while the target resource sits unused.

**Prevention:** wrap acquire/release tightly around the actual resource usage; avoid holding permits across unnecessary waits.

### 14.4. Deadlock-Inducing Acquire Order

One task acquires from semaphore A and waits for B; another acquires B and waits for A. If no permits remain to release, both may wait forever.

**Prevention:** enforce consistent resource acquisition order, avoid unnecessary nested acquires, use timeouts, or redesign so permits are not held while waiting for other permits.

### 14.5. Wrong Semaphore Scope

A semaphore is instantiated per request or per worker instead of being shared. Each instance then has its own capacity, allowing total concurrency to exceed the intended limit.

**Prevention:** place the semaphore at the exact sharing scope of the constrained resource: process, service instance, host, or distributed cluster depending on the goal.

### 14.6. Using a Semaphore Instead of a Rate Limiter

A semaphore bounds active concurrent tasks, but if tasks finish rapidly, starts per second can still be very high.

**Prevention:** to bound requests/second, use a rate limiter; you can combine it with a semaphore to also bound concurrent in-flight requests.

## 15. Semaphores and Resource Limits Across Scopes

Limits can apply at multiple levels:

| Scope | Example | Key Considerations |
| --- | --- | --- |
| Function or component | Max 4 image-processing tasks in a module | Semaphore must be shared across all callers sharing the limit |
| Single process | Max 12 DB connections for the whole process | All threads/tasks must share the same primitive |
| Multiple processes on one host | Multiple workers sharing a device | Needs inter-process semaphore or suitable OS mechanism |
| Multiple hosts in a cluster | Max 30 jobs calling an external service | Needs distributed coordination, leases, timeouts, and network error handling |

An in-memory semaphore inside one process does not limit total concurrency across multiple processes. If each process has a 10-permit semaphore and 5 processes run, total concurrency can reach 50.

### 15.1. Distributed Semaphores

In distributed systems, semaphores can be built using a coordination service or datastore supporting atomic operations. Additional concerns must be handled:

- Client disconnects after acquiring a permit.
- Lease expires while older work is still running.
- Stale client continues operating after the permit was granted to a new client.
- Clocks and timeouts across nodes are not perfectly synchronized.
- Retries can cause duplicate acquire/release calls.

Some designs pair time-bounded **leases** with monotonically increasing **fencing tokens** so the target resource rejects operations from stale owners. A lease alone is insufficient if an old client can still write after expiration.

A distributed semaphore is a coordination problem with distinct network and failure modes; a local per-node semaphore cannot replace it when limits apply cluster-wide.

## 16. Do Semaphores Guarantee Memory Visibility?

Semaphore primitives typically include synchronization semantics, though exact memory ordering depends on the API and platform. If one thread writes data and releases a semaphore, another thread acquiring the corresponding permit may be guaranteed to observe prior writes per the primitive's contract.

However, never assume every semaphore on every system provides identical memory-order guarantees. Consult the primitive's documentation, especially with shared memory, devices, or inter-process mechanisms.

Moreover, a semaphore protects data only if its usage protocol actually encloses the protected reads/writes. Acquiring a permit and modifying a data structure unrelated to the bounded region does not make that structure safe.

## 17. How to Choose the Permit Count

Do not pick capacity solely from CPU count or max incoming requests. Appropriate values depend on the actual constrained resource:

- For connection pools, limits usually relate to allocated connections and database capacity.
- For CPU-bound work, sensible concurrency is often near available CPUs, adjusted after measurement for other workloads.
- For I/O-bound work, more concurrent tasks waiting on I/O than CPUs may be fine, bounded by memory, sockets, and downstream capacity.
- For external APIs, respect target quotas and service capacity.
- For buffers, capacity balances burst absorption against memory usage.

### 17.1. Initial Estimation Example

Suppose a database handles 30 concurrent queries steadily, beyond which p99 latency spikes. You might start testing a semaphore with 24 or 28 permits, then measure:

- Query throughput.
- p95/p99 latency.
- Permit wait duration.
- Request timeout counts.
- Actual active connection counts.
- Database CPU, memory, and queue depth.

If increasing permits yields no throughput gain while latency rises, higher limits are likely overloading downstream. If permits are too low and wait time climbs while the database has spare capacity, try stepping upward gradually.

This is a measurement-driven process, not a universal capacity formula.

## 18. Measuring and Diagnosing Semaphores

Key metrics to monitor:

| Metric | Meaning |
| --- | --- |
| Configured capacity | Total configured maximum permits |
| Available permits | Permits currently free |
| Acquired permits | Permits currently held |
| Waiter count | Tasks currently waiting for a permit |
| Acquire wait duration | Time spent waiting to acquire a permit |
| Acquire timeout/cancel count | Failures to acquire due to timeout/cancellation |
| Hold duration | How long a task holds a permit |
| Over-release/error count | Invalid or excess releases if measurable |
| Throughput behind semaphore | Work units completing the bounded section per second |
| Downstream latency | Latency of the protected resource |

For a simple bounded semaphore, you can check the invariant:

```text
available_permits + acquired_permits = capacity
```

This equation assumes permits are not dynamically created/destroyed, excludes waiting tasks not yet granted permits, and requires consistent metric sampling. For weighted semaphores, sum the weights of held permits.

### 18.1. Symptoms and Causes

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| Waiters grow continuously | Low capacity, slow downstream, or long hold duration | Measure permit hold times and downstream latency |
| No permits left despite idle workers | Permit leak or stuck tasks | Track owners/tokens and all cleanup paths |
| Concurrency exceeds limit | Over-release or multiple independent semaphore instances | Audit sharing scope and release counts |
| Low throughput despite idle resources | Capacity too low or semaphore placed around wrong scope | Measure utilization and wait duration |
| Some waiters wait very long | Lack of fairness or starvation | Check grant order and hold durations |
| Shutdown hangs | Waiters or holders not cancelled/woken | Inspect cancellation, timeout, and cleanup paths |
| Requests time out before processing | Waiting on semaphore too long | Measure acquire wait, queue depth, and deadlines |
| DB still overloaded despite semaphore | Semaphore not shared across full scope or limit too high | Check process/instance count and total concurrency |

## 19. End-to-End Example: Image Processing Service

Suppose a service receives 200 concurrent image processing requests, yet has only 4 hardware accelerators and each task needs one accelerator. A 4-permit semaphore limits concurrent tasks using the device pool.

### 19.1. Processing Flow

1. Requests enter a queue.
2. A worker picks up a request.
3. The worker acquires one permit.
4. The worker borrows an available device and processes the image.
5. The worker finishes or encounters an error.
6. The worker returns the device and releases the permit.
7. The next waiting worker is woken up.

### 19.2. What Happens on Error?

If the device reports an error after acquisition, the worker must still return the device and release the permit exactly once. If a cancellation request has not yet actually stopped hardware execution, the permit must not be released early while the hardware task still occupies the device.

### 19.3. Choosing Wait Policies

- Interactive requests with tight deadlines can return BUSY/429 if no permit is obtained within budget.
- Batch jobs can wait in a bounded-capacity queue.
- When the queue fills, the system needs backpressure or early rejection.
- During shutdown, workers waiting for permits must be woken or cancelled per policy.

The semaphore bounds active tasks using the devices; the queue bounds waiting tasks. These two limits solve two different problems.

## 20. Common Misconceptions

**"A semaphore is always a mutex."** Incorrect. Counting semaphores manage multiple permits; mutexes protect critical sections with clear ownership.

**"Having 10 permits means only 10 tasks exist."** Incorrect. It only limits tasks that have acquired permits and are inside the protected scope.

**"A semaphore automatically rate-limits requests per second."** Incorrect. It limits concurrent work, not directly the start rate.

**"Releasing is always safe."** Incorrect. Extra releases can push the counter past capacity; releasing after a failed acquire is a bug.

**"Every semaphore is FIFO."** Incorrect. Fairness varies by primitive and implementation; verify the contract if order matters.

**"One local semaphore limits an entire cluster."** Incorrect. Each process may maintain its own counter; cluster-wide limits require distributed primitives or a shared coordinator.

**"A semaphore protects all shared data."** Incorrect. It only coordinates permits; data structures still need proper synchronization when modified by multiple workers.

**"An async semaphore makes every operation non-blocking."** Incorrect. It can suspend tasks while waiting for a permit, yet an inner blocking API can still block the worker.

## 21. Self-Check

**Question 1.** A semaphore is initialized with 5 permits. At most how many tasks can hold permits concurrently if each task acquires only one permit?

**Answer:** At most 5 tasks inside the protected scope, assuming no over-releases or multiple independent semaphore instances.

**Question 2.** A request acquires a permit successfully and then throws an exception. When must it release?

**Answer:** Once the request has stopped using the constrained resource and cleanup completes per contract; release must happen exactly once, including on error paths.

**Question 3.** Why doesn't a 10-permit semaphore mean only 10 requests exist?

**Answer:** Requests that have not yet acquired permits may be sitting in queues or waiting on the semaphore. Permits limit only requests holding permission to pass through the bounded region.

**Question 4.** When should a counting semaphore be used instead of a mutex?

**Answer:** When up to N concurrent operations or resources should be allowed simultaneously, such as limiting connections or workers. When protecting data via a single exclusive owner, a mutex is usually more appropriate.

**Question 5.** Can a semaphore enforce a 100 requests/second limit?

**Answer:** Not directly. A semaphore bounds concurrent in-flight requests; rate limiting requires a rate limiter.

**Question 6.** Why do distributed semaphores need leases or fencing tokens?

**Answer:** Clients can disconnect or keep running after their permission expired and was granted to another client. Leases bound hold duration; fencing tokens allow resources to reject late operations from stale owners.

**Question 7.** Why do producer-consumer designs often use both semaphores and a mutex?

**Answer:** Semaphores count empty slots and available items; the mutex protects queue structure updates. The two primitives address different concerns.

**Takeaway:** **Semaphores manage permits to bound concurrent access units.** Acquire takes permission and may wait; release returns permission so other work can proceed. Counting semaphores fit N-way limits, while binary semaphores can signal events but do not automatically replace mutexes. Safe usage requires releasing permits exactly once per successful acquire, scoping the limit properly, handling timeouts/cancellations, and measuring both wait times and hold times in the runtime of programs and software in general.
