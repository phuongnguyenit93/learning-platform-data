# Preventing a Single Pool Failure from Exhausting All Threads or Heap

## Why Can One Failing Pool Crash the Entire Application?

An application often calls multiple dependencies: databases, HTTP services, message brokers, object storage, and internal systems. Each dependency has different latencies, capacities, and failure modes. When one dependency slows down or stops responding, requests can hold threads, connections, buffers, and objects while waiting. If all requests share the same executor, queue, or memory budget, one failing dependency can consume the resources of the entire process.

For example: a payment service also calls a reporting service. The reporting service hangs. If both flows share a single executor with a large queue, reporting requests pile up and occupy workers. Healthy payment requests have no workers left to run. If waiting requests retain large payloads, the heap keeps growing even when CPU is low.

This is cascading resource exhaustion. The defense is isolating capacity, bounding wait times, bounding queued work, and providing a degraded functionality path when a dependency is unhealthy.

## 1. Bulkheads and Isolation Layers

A bulkhead partitions resources into independent capacity regions. The idea comes from watertight compartments on a ship: one flooded compartment does not stop all other compartments from operating.

In an application, bulkheads can be applied at multiple layers:

| Layer | How It Isolates | Failure Contained |
|---|---|---|
| Thread/executor | Dedicated executor per dependency or workload | One slow dependency consuming workers of other workloads |
| Queue | Bounded queue and separate admission | Backlog of one request group exhausting heap |
| Concurrency | Semaphore or bulkhead capping in-flight calls | Too many concurrent calls to a dependency |
| Connection | Dedicated connection pool or borrower quota | One dependency consuming all connections |
| Memory/payload | Byte limits, response sizes, and limits on payload-holding requests | Large payloads exhausting heap |
| Tenant/priority | Quotas and admission by tenant or service tier | A noisy-neighbor tenant or workload |
| Process/container | Separate processes or containers | Native memory, GC, or crash failures crossing JVM boundaries |

A bulkhead protects only the resource type it manages. A separate executor does not create a separate heap; a separate semaphore does not limit response memory; a separate connection pool does not protect CPU from an infinite computation loop.

### 1.1. Distinguishing Isolation, Timeouts, and Fault Tolerance

- Isolation bounds the scope of resources a workload can occupy.
- Timeouts/deadlines bound how long a request may wait or execute.
- Fault tolerance keeps the rest of the system running when a dependency fails, through fallbacks, controlled retries, circuit breakers, or load shedding.

All three mechanisms complement one another. Timeouts do not stop thousands of requests from waiting concurrently; bulkheads do not make a hung call terminate on its own; fallbacks are unsafe if they still call the failing dependency on every request.

### 1.2. Identifying Failure Domains

Before creating pools, identify which workloads must continue running when another workload slows down. Typical distinct failure domains include:

- Critical transactions and reporting tasks.
- Read paths and write paths.
- Database calls and HTTP dependency calls.
- Interactive requests and batch/background jobs.
- Large tenants and small tenants.
- Large-payload tasks and lightweight tasks.

You do not need a pool for every method. Split by dependencies or workloads that have different SLOs, capacities, and failure behaviors. Each additional pool also consumes threads, queue metadata, scheduler overhead, and heap; pool count must be kept under control.

## 2. Isolating Threads with Dedicated Executors

### 2.1. Why Is Sharing One Executor Dangerous?

Suppose an executor has 32 workers serving database, HTTP, and export work. If 32 HTTP calls block on a slow upstream, no workers remain for database or lightweight requests. One dependency can occupy all workers even when that dependency uses very little CPU.

Splitting executors by dependency creates explicit boundaries:

- HTTP catalog has its own workers and queue.
- Database has its own connection pool and concurrency limit.
- Export/background jobs have low capacity so they do not compete with interactive request workers.

If the HTTP catalog saturates, catalog requests can time out or be rejected within its executor; database workers can still serve other requests.

### 2.2. Bounded ThreadPoolExecutor

Example of a dedicated executor serving calls to catalog:

    ThreadPoolExecutor catalogExecutor = new ThreadPoolExecutor(
            8,
            8,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(64),
            new ThreadPoolExecutor.AbortPolicy());

This pool has at most 8 workers and 64 waiting tasks. When both workers and queue are full, new tasks are rejected. Values are only illustrative; size according to latency, downstream capacity, and the process thread budget.

Never use an unbounded queue. An unbounded queue may mask overload briefly, but converts backlog into unbounded heap growth and unbounded latency.

### 2.3. Choosing a Rejection Policy Intentionally

| Policy | Behavior | Notes |
|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Caller can return an overload response or fall back |
| `CallerRunsPolicy` | Caller runs the task itself | Can create backpressure, but dangerous on event-loop/request threads |
| `DiscardPolicy` | Drops the new task | Use only when task loss is acceptable and metered |
| `DiscardOldestPolicy` | Drops the head of the queue and retries submitting the new task | Can drop critical work or break ordering |

For synchronous requests, explicit rejection is usually much easier to observe than silently dropping tasks. For droppable or coalescible background tasks, discarding can make sense if the contract allows it. Never use `CallerRunsPolicy` on an event loop if tasks can block or run long.

### 2.4. Avoid Sharing One Executor for All Fallbacks

If a catalog call times out and falls back by calling another service on the same saturated executor, the fallback cannot run either. If the fallback runs synchronously on the caller, it can occupy the calling layer's workers.

Fallbacks should have dedicated capacity and timeouts, or return a fast cached/default response. Never let fallbacks trigger unbounded call chains to other dependencies.

### 2.5. Bounding Total Process Threads

Separating executors does not mean each executor gets as many workers as CPU cores. With 6 pools of 32 threads each, a process can have nearly 200 workers—before counting web server, scheduler, GC, driver, and background threads.

Establish a total thread budget:

    maxApplicationWorkers =
            httpWorkers + databaseWorkers + batchWorkers + otherWorkers

This is the total across application-created worker pools. When calculating total process threads, add web server, scheduler, runtime, GC, and driver/library-created threads. Pools for CPU-bound tasks rarely need more workers than useful CPUs; pools for blocking I/O can have more, but must be bounded by downstream capacity and memory per task.

### 2.6. Prevent Dependent Tasks from Causing Starvation

A common bug occurs when a task running on executor A submits a child task to the same executor A and blocks on `Future.get()`. If all workers do this, child tasks have no workers left to run. This is thread-starvation deadlock.

Avoid blocking on child tasks within the same finite pool. Use async composition, a separate executor for child stages, or structure tasks so workers never wait on work queued behind them.

## 3. Isolating Concurrency with Semaphores and Bulkheads

An executor bounds worker counts, yet is not always the right mechanism to protect a dependency. A semaphore can limit running calls regardless of whether calls execute on platform threads or virtual threads.

### 3.1. Bounding In-Flight Calls

Example capping at most 20 concurrent calls to inventory:

    Semaphore inventoryPermits = new Semaphore(20);

    InventoryResult loadInventory(Deadline deadline, String sku)
            throws InterruptedException, TimeoutException {
        long remaining = deadline.remainingNanos();
        if (remaining <= 0) {
            throw new TimeoutException("Request deadline expired");
        }
        if (!inventoryPermits.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
            throw new TimeoutException("Inventory bulkhead is full");
        }
        try {
            return inventoryClient.fetch(sku, deadline);
        } finally {
            inventoryPermits.release();
        }
    }

Acquire the permit before calling the dependency and release it in `finally`. If acquisition times out, do not call the dependency. The example assumes the client accepts the deadline or remaining timeout; never reset timeouts inside the client.

### 3.2. Semaphores Do Not Bound Waiting Requests

A semaphore bounds operations that have acquired permits, yet if tens of thousands of threads call `tryAcquire` with long timeouts, they still hold request state and consume threads or memory. Pair semaphores with admission control and bounded queues upstream.

If there is no capacity to wait, reject fast. Only queue work that can wait within defined limits while keeping a useful deadline.

### 3.3. Permits Must Represent Real Capacity

Permit counts should reflect the dependency's safe limit, such as concurrent requests the downstream sustains or the connection pool slice allocated to the operation. Do not pick permits solely from local thread counts.

If operations use multiple connections or differing amounts of memory, a unit permit may not reflect cost. You can use weighted semaphores or separate budgets, provided weights are defined and fairness is handled.

### 3.4. Never Leak Permits

Release only when acquisition succeeded. Never release twice in both a timeout callback and `finally`. With async APIs, hold the lease/token until the operation actually finishes or cancellation stops resource usage; a caller-side future timeout does not prove the operation ended.

### 3.5. Isolating by Dependency and by Operation

One dependency may serve multiple operations with different costs. For example, lightweight metadata reads and heavy report exports call the same service. Use separate per-operation bulkheads or weighted permits, without splitting so finely that global capacity becomes hard to coordinate.

When multiple bulkheads protect one downstream, the sum of their permits must not exceed what the downstream can tolerate. Maintain a shared global cap or allocator if independent bulkheads could concurrently grow to overload levels.

## 4. Isolating Connection Pools

### 4.1. One Shared Pool Can Become a Bottleneck

If every repository and dependency pulls connections from one pool, a group of slow queries can hold all connections. Lightweight queries afterward must wait even though the database could still serve them.

Split pools by database, workload, or service tier when failure domains and SLOs differ. For example:

- Main transactional pool serving interactive reads/writes.
- Reporting pool with a small cap and longer queries.
- Read-replica pool dedicated to read-only workloads.
- Pool to secondary databases isolated from the primary database.

Never create a separate pool per request or per tenant when tenant counts are large. Every physical connection consumes database slots, sockets, and memory on both client and server. The sum of max pool sizes across all application replicas must fit within database limits.

### 4.2. Separate Pools Require a Global Connection Budget

Suppose the database gives the application at most 120 connections. If the service has three pools, their maximum sizes must not automatically be set to 120 each. Allocate, for instance, 70 connections for transactions, 20 for reporting, and 10 for background work, keeping 20 for migrations, administration, or operational headroom.

With multiple replicas, potential total connections equal replica count times the sum of max sizes across all pools per replica. Account for rolling deployments, autoscaling, and job workers. If replicas double while pool sizes stay unchanged, potential connections double too.

### 4.3. Connection Timeouts and Usage Duration

Pool acquire timeouts limit how long a caller waits to borrow a connection. They do not limit how long code holds a connection once acquired. Use `try-with-resources`, transaction timeouts, and appropriate query timeouts; never hold connections while making HTTP calls, processing files, or waiting on user input.

Measure connection usage duration by transaction/use case. High pool pending counts can result from long-held connections, slow queries, long transactions, or leaks; raising pool size will not help if the database is out of capacity.

### 4.4. Bulkheads Do Not Replace Connection Pool Sizing

Semaphores and pools can protect the same dependency. If a semaphore permits 100 concurrent calls while the pool has only 20 connections, 80 calls wait on the pool. If the pool has 100 connections while the downstream sustains only 20 concurrent queries, the database still overloads.

Set aligned limits across layers and avoid chaining multiple long queues. A request should be rejected or timed out early at the admission layer when no useful budget remains.

## 5. Isolating Heap and Payloads

### 5.1. The JVM Heap Is Not Automatically Hard-Partitioned per Executor

Separate executors divide only workers and queues. Objects from all executors are still allocated on the shared JVM heap. If tasks for a failing dependency retain large responses, buffers, retry state, or closures, the entire process heap can still exhaust.

Therefore, memory isolation inside the same JVM is typically a logical budget enforced via admission, size caps, and accounting—not a physically separate heap per pool.

### 5.2. Bounding Requests Holding Payloads

A 100-task queue does not guarantee low heap usage if each task holds a 20 MiB payload. Concurrently bound:

- Waiting task counts.
- Inbound payload and response sizes.
- Total bytes retained by in-flight requests.
- Responses buffered for serialization or retries.
- Batch sizes and records per batch.

Example bounding in-flight payload bytes:

    if (payloadBytes > maxPayloadBytes) {
        throw new PayloadTooLargeException();
    }
    if (!payloadBudget.tryReserve(payloadBytes)) {
        throw new OverloadedException("Payload memory budget exhausted");
    }
    try {
        processPayload();
    } finally {
        payloadBudget.release(payloadBytes);
    }

This illustrative snippet requires a thread-safe budget coordinator. Reservations must be atomic; release only once and only when reservation succeeded. If a payload transfers to an async task, reservation ownership must follow the task until the payload is no longer used.

### 5.3. Use Weighted Budgets Instead of Count-Only Limits

Count limits fit when requests have roughly uniform costs. For varying payload sizes, compute budgets by estimated bytes:

    MemoryBudgetUsed = sum(estimatedBytes(request))

Estimates should include decoded objects, temporary copies, serialization buffers, and overhead. A 5 MiB JSON payload can produce an object graph many times larger once parsed; never treat wire size as exact retained heap size.

### 5.4. Streaming and Batch Limits

Do not read entire large files or responses into a byte array just to forward them. Use streaming with bounded buffers, backpressure, and proper lifecycle closing. With databases, process in bounded pages/chunks rather than materializing entire result sets.

Streaming does not automatically protect memory if a slow downstream leaves producers buffering unboundedly. Buffers must be bounded, and producers must pause when consumers fall behind.

### 5.5. Direct Memory and Native Memory

`DirectByteBuffer`, TLS buffers, compression/native libraries, and memory-mapped files consume native memory off-heap. Logical heap budgets do not see all of this usage. Monitor direct buffer pools, `BufferPoolMXBean`, Native Memory Tracking where appropriate, container RSS, and cgroup memory.

Bound direct memory and in-flight buffer counts. Release or return buffers according to ownership contracts; never rely on GC as a precise timing mechanism to reclaim native memory.

### 5.6. Queues Are Also Part of the Memory Budget

Queues retain references to tasks, payloads, and request contexts. Bounded queues should cap both entry counts and estimated total bytes when tasks vary in size. Queue capacity should derive from arrival rate, service time, and maximum acceptable wait time—not just a large number picked to reduce rejections.

## 6. Circuit Breakers and Load Shedding

### 6.1. Circuit Breakers Prevent Repeated Calls to Failing Dependencies

Bulkheads bound running or waiting calls. Circuit breakers decide whether to start new calls to a dependency based on recent outcomes. Both mechanisms complement each other.

A circuit breaker typically has three states:

| State | Behavior |
|---|---|
| Closed | Lets calls pass through and records success/failure |
| Open | Rejects calls immediately without occupying workers or connections waiting on the dependency |
| Half-open | Lets a limited number of probes retry to evaluate whether the dependency has recovered |

When failure or slow-call rates exceed thresholds in the observation window, the breaker opens for a duration. Then it transitions to half-open and lets only a small number of probes through. If enough probes succeed, the breaker closes; if they fail, it reopens.

### 6.2. Choosing Appropriate Failure Signals

Not every exception proves a dependency failed. Validation errors, authorization failures, or business errors should usually not open a breaker. Timeouts, connection resets, server errors, and threshold-exceeding latencies can serve as signals per contract.

Separate caller-caused errors from dependency-caused errors. For example, a request cancelled before the call began should not count as a downstream failure. A business 4xx response may be a valid outcome rather than a dependency outage.

### 6.3. Half-Open Must Enforce a Probe Limit

If a breaker turns half-open and lets every incoming request retry simultaneously, a traffic spike can knock down a recovering dependency. Bound both concurrent probes and total probes in the window. Remaining requests fail fast or use fallbacks.

### 6.4. Load Shedding When Capacity Runs Out

Load shedding proactively rejects part of the load when the system nears overload. Reject at the admission layer when:

- Executor queues are full.
- Semaphore permits are unavailable within the allowed time.
- Payload or in-flight request budgets are exhausted.
- Connection pool pending counts exceed thresholds.
- Remaining deadline is too short for useful completion.
- The dependency breaker is open.

Prioritize preserving capacity for critical transactions or requests with stricter deadlines/SLOs. Background exports, cache refreshes, and batches can be deferred, throttled, or rejected first.

### 6.5. Do Not Turn Load Shedding into a Retry Storm

Upon receiving an overload response, clients should not immediately retry at full rate. Return `Retry-After` if the contract supports it, and use jittered backoff plus retry budgets. For non-idempotent requests, require an idempotency key before allowing retries.

Load shedding works only when clients and upstreams honor rejection signals. If every client retries immediately, load simply turns into a larger wave.

## 7. Fallbacks and Degraded Modes

### 7.1. Fallbacks Must Be Low-Cost and Bounded

A fallback can return a cached value, a meaningful default, permitted stale data, or a partial response. Fallbacks must not launch a new synchronous call chain across other dependencies without a dedicated budget.

Examples:

- Catalog unresponsive: return cached data within the freshness window if business rules allow.
- Recommendations unavailable: omit recommendations and still return the product page.
- Background reporting fails: mark the job for later retry without blocking interactive requests.
- Secondary dependency fails: return a partial response clearly marked degraded.

Never use stale fallbacks for authorization, permissions, balances, payments, or security state if stale data could cause wrong decisions.

### 7.2. Avoid Fallback Amplification

If dependency A fails and all requests shift to dependency B, B can become the next failure point. Fallbacks also need independent concurrency caps, timeouts, and breakers. If no capacity remains, return a controlled error or partial response instead of trying more dependencies.

### 7.3. Fallback Caches Also Need Limits

Caches used for degraded mode need max weight/entries, TTLs, invalidation, and proper tenant scoping. An upstream outage can cause many keys to miss together and trigger a refresh storm. Single-flight, refresh concurrency caps, and stale windows help reduce pressure.

### 7.4. Degraded Modes Need Contracts

Specify which fields may be omitted, how stale data may be, what status callers receive, and whether degradation is recorded. Never return an apparently normal success response if vital data was omitted without the caller being able to tell.

## 8. Isolating by Tenant, Priority, and Workload

### 8.1. No Single Tenant May Consume All Shared Capacity

In multi-tenant applications, one tenant can send request bursts, generate high key cardinality, or invoke memory-heavy operations. Enforce per-tenant quotas for in-flight calls, payload bytes, queue entries, cache weight, and rates.

Quotas must take tenant identity from an authenticated context. Never let callers choose arbitrary tenant IDs to bypass quotas or cross namespaces.

### 8.2. Combining Hard Quotas with Shared Headroom

Hard quotas set ceilings a tenant cannot cross. Shared headroom lets tenants borrow unused capacity when the system has slack. When other tenants need capacity, admission policies reclaim the shared slice via eviction, rejecting new admissions, or lowering concurrency.

Do not lock all capacity as rigid reservations for idle tenants. Nor allow shared headroom to let large tenants monopolize resources; hard caps must still hold.

### 8.3. Priority Must Be Bounded and Avoid Starvation

You can prioritize interactive requests or critical transactions when capacity is scarce. However, if every request is tagged high priority, prioritization fails. Priority must be assigned server-side by trusted policy, not taken directly from clients.

Reserve minimum quotas for critical work and cap the capacity percentage usable by priority classes. Monitor starvation of low-priority work; use weighted fair queueing or reserved slots when operational requirements demand it.

### 8.4. Background Work Must Not Starve Request Capacity

Exports, cache warmups, compaction, batch imports, and scheduled refreshes should have separate executors, queues, concurrency caps, and payload budgets. When interactive request load surges, background work can be throttled or paused.

Do not share the same scheduler or executor between slow maintenance tasks and critical timeout tasks if a single task can occupy a worker for a long time.

## 9. When to Separate Processes or Containers?

### 9.1. In-Process Bulkheads Have Limits

Executors, semaphores, and logical memory budgets still share one JVM. A global memory leak, native crash, prolonged stop-the-world pause, or OOM kill can affect every bulkhead in the process.

When stronger protection is needed, run high-risk workloads in a separate process or container—such as document conversion, user-supplied plugins, native image processing, or batches with unpredictable peak memory.

### 9.2. Container Limits Do Not Replace Application Admission

Container memory/CPU limits are the last line of defense. When hit, processes can be throttled or OOM-killed; container limits do not fairly partition heap across executors.

Applications must still size heap below the container memory limit to leave room for metaspace, thread stacks, direct/native memory, code cache, and off-heap regions. Measure RSS and cgroup usage, not heap used alone.

### 9.3. Process Isolation Has Costs

Splitting processes establishes clearer boundaries at the expense of IPC, serialization, deployment, health checks, resource overhead, and operational complexity. Choose boundaries by blast radius and risk level rather than splitting every small method into a separate process.

### 9.4. Do Not Share an External Bottleneck

Two separate processes may still depend on the same database, broker, filesystem, or network node. Application isolation does not give external dependencies extra capacity. Enforce quotas and admission at the dependency, or shard workloads across appropriate instances/clusters.

## 10. Bulkhead Design Process

### 10.1. Start from the Dependency Map

For each request path, list dependencies and held resources:

| Call | Potentially Held Resources | Failure Mode |
|---|---|---|
| HTTP catalog | Worker, socket, response buffer | Slow response, connection reset |
| Database transaction | Connection, worker, transaction state | Pool exhaustion, lock wait, slow query |
| Report export | Worker, queue entry, heap/direct buffer, file descriptor | Large payloads, slow disk |
| Cache refresh | Loader slot, queue, heap | Miss storm, upstream outage |

Identify which calls can run independently and which share capacity. Never place a bulkhead based solely on service name; know which resources it protects.

### 10.2. Budget from the Outside In

One approach:

1. Determine container CPU/memory limits and expected replica counts.
2. Reserve headroom for the JVM, server threads, GC, native memory, and operations.
3. Set global in-flight request and payload budgets.
4. Allocate threads/queues by workload.
5. Allocate connections and downstream concurrency within dependency limits.
6. Set deadlines, pool acquire timeouts, circuit breakers, and retry budgets.
7. Measure under load and tune using real data.

Never sum pools independently and check totals afterward. Every pool lives inside one process and dependency budget.

### 10.3. Size Capacity by Throughput and Service Time

Little's Law states that average requests in the system roughly equal throughput times residence time:

    InFlight ~= Throughput * AverageLatency

For example, a downstream handling 100 calls/second at 200 ms average latency has roughly 20 calls in flight in steady state. This is a starting estimate, not an automatic safe cap. Account for bursts, p95/p99, timeouts, retries, and headroom.

Queues absorb only short bursts. If arrival rate stays above service rate, queues fill; raising queue size merely delays rejection and increases memory/latency.

### 10.4. Capacity Allocation Example

Suppose a service has 8 useful CPUs and a 1 GiB heap budget for the request-side working set after subtracting runtime needs. An illustrative configuration:

| Workload | Worker or Concurrency Cap | Queue/Budget |
|---|---:|---|
| HTTP catalog | 8 workers | 32 waiting tasks |
| Database interactive | 16 concurrent operations | 16 connection pool share |
| Report export | 2 workers | 4 waiting jobs, 128 MiB payload budget |
| Cache refresh | 2 workers | 8 waiting tasks |

These limits are not a production formula. Add workers to web server/scheduler/runtime threads, check aggregate connections across all replicas, and verify total memory reservations stay within heap/native budgets.

### 10.5. Check Order When an Acquisition Step Fails

If a request needs a queue slot, permit, and connection, define a clear acquisition order. When a later step fails, release prior reservations exactly once. Never hold connections while waiting on permits; never hold permits while sleeping in backoff; never hold locks across network calls.

Every request needs an overall deadline. Each phase receives the minimum of its phase cap and the remaining deadline. When a breaker is open or budget is gone, fail fast before occupying more workers, connections, or buffers.

## 11. Metrics and Diagnosing Isolation

### 11.1. Per-Bulkhead Metrics

Monitor each dependency and workload separately:

| Metric | Meaning |
|---|---|
| Active workers / max workers | Remaining worker capacity in pool |
| Queue depth / capacity | Backlog and fullness |
| Rejected task count | Rejected admissions |
| Queue wait duration | How long tasks wait for workers |
| In-flight call count | Calls actively using a dependency |
| Permits available / wait / timeout | Concurrency budget utilization |
| Pool active / idle / pending | Connection pool state |
| Connection usage duration | How long borrowers hold connections |
| Payload bytes reserved | Total payload budget currently retained |
| Heap used / old-gen occupancy | Heap memory pressure |
| Direct buffers / native memory / RSS | Off-heap and container memory |
| Circuit breaker state / transitions | Whether dependency is closed, open, or half-open |
| Fallback / degraded response count | Degree of degraded operation |

Tag metrics with stable dependency or workload names. Avoid labels for request IDs, full URLs, raw SQL, or unbounded tenant IDs because label cardinality itself can overload metrics backends.

### 11.2. Reading Signals by Resource

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| One executor queue full, others normal | Specific dependency slowed down | Dependency latency, workers, and rejections |
| All executor queues rising together | Process-wide overload or shared downstream | CPU, GC, request rate, and shared dependencies |
| Thread count rising while CPU stays low | Many threads blocking | Thread dumps, locks, sockets, and pool waits |
| Heap growing alongside queue depth | Tasks retaining payloads/references | Queue size, payload bytes, and retained heap |
| Heap stable while RSS rises | Direct/native memory or memory mapping | `BufferPoolMXBean`, NMT, cgroup |
| Pool pending high, active at max | Long-held connections or slow database | Query duration, transactions, and connection leaks |
| Breaker flapping open/half-open | Unstable dependency or mis-tuned thresholds | Error classes, slow-call rates, and probe results |
| Fallbacks rising and secondary dependency slowing | Fallback amplification | Fallback caps, timeouts, and dependency graph |

### 11.3. Trend and SLO-Based Alerts

Do not alert only when queues reach 100%. Track p95/p99 queue wait, rejection rates, payload budget utilization, pool pending durations, and deadline exhaustion. A queue can break SLOs long before reaching maximum capacity.

Alerts should distinguish localized faults from process-wide outages. If one dependency breaker opens while critical request paths still meet SLOs, that proves isolation is working; still alert on the dependency outage to restore service.

## 12. Testing Isolation and Fault Tolerance

Do not test pools only under normal operation. Intentionally make one dependency slow, hung, error-prone, or payload-heavy, then verify failures do not spill into other workloads.

Scenarios to include:

1. Slow down the HTTP dependency until its dedicated executor fills; confirm new requests reject/time out while the database executor keeps running.
2. Exhaust the database pool; confirm pool acquire timeouts do not block workers indefinitely and other HTTP dependencies keep working.
3. Push queues to capacity; confirm bounded queues, rising rejection counts, and bounded heap growth.
4. Send payloads exceeding max bytes; confirm rejection before parsing/materializing the full payload.
5. Generate bursts of valid payloads; confirm weighted budgets are never exceeded when requests reserve concurrently.
6. Slow down a downstream; confirm semaphore caps hold and permits release on completion/cancel.
7. Make a task hold a worker long; confirm the background pool does not steal interactive request workers.
8. Open the circuit breaker; confirm calls fail fast without occupying workers/connections.
9. Transition the breaker to half-open; confirm only bounded probes pass through.
10. Slow down a fallback dependency; confirm fallback caps prevent failure from spreading to secondary dependencies.
11. Increase replica counts in load tests; confirm total potential connections remain below the database budget.
12. Increase native/direct memory; confirm alerts use RSS/buffer metrics rather than heap alone.
13. Cancel a request mid-call; confirm the underlying operation stops or is marked best-effort without releasing resources early.
14. Run high/low-priority workloads concurrently; confirm low-priority work does not starve outside policy.
15. Create nested executor tasks; confirm no thread-starvation deadlocks occur.

### 12.1. Pass Criteria for a Bulkhead Test

- The faulted pool hits its configured cap and does not grow unboundedly.
- Rejections/timeouts occur within the latency budget.
- Threads, permits, connections, and payload reservations are properly returned.
- Queue depth, in-flight counts, and memory return to normal once load subsides.
- Independent workloads continue meeting SLOs within defined bounds.
- Breakers/fallbacks transition per policy without creating retry/fallback storms.

Test with both single and multiple replicas. A pool can be safe inside one JVM while aggregate connections or downstream concurrency still exceed budgets under autoscaling.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sharing one executor across all dependencies | One blocked dependency takes all workers | Separate executors by failure domain |
| Using unbounded queues | Backlogs retain heap and inflate latency | Bounded queues and admission |
| Limiting workers without limiting in-flight calls | Requests still pile up in queues or semaphores | Combine workers, queues, permits, and deadlines |
| Giving every executor many threads independently | Total threads exceed process budget | Establish a global thread budget |
| Separating executors alone to protect heap | Objects still live on the shared heap | Payload byte budgets and memory accounting |
| Bounding queues by count with unbounded payloads | Few tasks can still exhaust heap | Max payloads and weighted byte budgets |
| Creating large connection pools per workload | Total connections exceed database capacity | Global connection budget across all replicas |
| Setting semaphore permits higher than downstream capacity | Dependency still overloads | Size to dependency and shared caps |
| Future times out while operation keeps running | Permits/connections held or released prematurely | Cancellation hooks and lease ownership |
| Fallbacks calling extra dependencies without limits | Failures spread to secondary dependencies | Fallback caps, timeouts, and breakers |
| Half-open letting every request probe | Recovering dependency gets knocked down | Bound probe concurrency |
| Retrying immediately after overload | Retry storm | Backoff, jitter, and retry budgets |
| Measuring heap only, ignoring RSS/direct memory | Misses native memory pressure | Monitor heap, direct buffers, NMT, and cgroups |
| Splitting processes while sharing overloaded downstreams | External bottleneck remains | Quotas/admission at the dependency |
| Priority without fairness | Low-priority workloads starve | Reserved capacity and fair scheduling |

## 14. Production Review Checklist

Before deploying bulkheads to production, verify:

1. Are failure domains and dependency maps identified?
2. Does each dependency/workload have an appropriate executor or concurrency cap?
3. Are queues bounded by both count and estimated bytes?
4. Do total threads across all pools fit within the process budget?
5. Are connection pool sizes calculated across all replicas and rolling deployments?
6. Is there a global connection/concurrency budget for shared downstreams?
7. Are payloads, responses, batches, and direct buffers bounded?
8. Does memory accounting perform atomic reservations and release-once cleanup?
9. Does every phase have a timeout and every request an overall deadline?
10. Do circuit breakers classify failures accurately and bound half-open probes?
11. Do fallbacks have dedicated capacity, timeouts, and breakers?
12. Do retries have backoff, jitter, idempotency, and retry budgets?
13. Do tenant/priority quotas prevent noisy neighbors and avoid starvation?
14. Are queues, workers, permits, connections, heap, RSS, and breaker states monitored?
15. Have fault-injection tests slowed/failed one dependency and confirmed independent workloads keep running?
16. Is it defined when process/container isolation is required?

## Conclusion

A slow dependency must not be allowed to exhaust workers, queues, connections, or memory across the entire application. Apply bulkheads by failure domain: separate executors and queues, semaphores/concurrency caps, connection pools with global budgets, payload byte budgets, and per-tenant/workload quotas. Every pool must fit within global process and dependency budgets; splitting pools without totaling capacities merely moves bottlenecks elsewhere.

Combine isolation with deadlines, circuit breakers, load shedding, and bounded fallbacks. Circuit breakers stop new calls to failing dependencies; half-open admits only controlled probes; fallbacks must have dedicated capacity without amplification. Monitor queues, workers, permits, connections, heap, native memory, and breaker states to catch localized faults before they spread.

In-process bulkheads cannot protect against whole-JVM OOMs, native crashes, or container kills. For high-risk workloads, consider separate processes/containers while still bounding shared external dependencies. Test by intentionally slowing or exhausting one pool; success means that pool stays bounded, resources return cleanly, and independent workloads continue meeting SLOs.
