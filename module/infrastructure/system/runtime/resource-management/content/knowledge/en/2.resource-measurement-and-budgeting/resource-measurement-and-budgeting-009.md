# Allocating Budgets Across Components Within the Same Process

An application process typically hosts multiple components sharing one pool of runtime resources: APIs handling requests, consumers reading messages, schedulers running periodic jobs, caches, data transformers, clients calling external services, and observability components. When all of them run inside the same JVM, they share the CPU quota, heap, native memory, garbage collector, process threads, file descriptors, and various connection pools. Rising load in one component can slow down another or push the entire process against container limits.

**Budget allocation** is the practice of defining how much resource each component is allowed to use, what must be reserved for shared runtime activities, and how the application responds when a component nears its limit. Budgets protect critical flows, constrain background tasks, curb cascading failures, and keep total process consumption within JVM/container capabilities.

This lesson sits within **RUNTIME_RESOURCE_MANAGEMENT**: managing lifecycles of CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; setting timeouts and load limits; and tracking JVM/container metrics to resolve bottlenecks or leaks. The focus here is how to share those resources among components running inside the same process.

## 1. What Do Resource Budgets Signify?

A sound budget distinguishes four concepts:

- **Target:** the amount of resource a component should use under normal operating conditions.
- **Limit:** the maximum a component is permitted to occupy or create, typically enforced via bounded queues, semaphores, executors, or connection pools.
- **Reserve:** resources set aside for GC, frameworks, telemetry, error handling, brief bursts, and shared process activities.
- **Alert threshold:** utilization level requiring investigation or load shedding before hitting hard limits.

Not every resource can be partitioned into strict per-component quotas. CPU can be regulated fairly well through concurrency limits and scheduling; connections can be divided via pools or semaphores; queues and caches can enforce max capacities. By contrast, the heap in a single JVM is a shared memory space. The JVM does not enforce hard heap quotas per package, class, or service object. Consequently, per-component heap budgets are usually enforced indirectly by bounding concurrent work, payload sizes, caches, and queues.

Budgets must be set at both levels:

1. **Process/container level:** total CPU, memory, threads, file descriptors, and OS limits.
2. **Component level:** target consumption, concurrency, queues, caches, pools, and rejection or shedding rules.

The sum of component budgets must fit inside the process budget while leaving reserves for unattributable shared resources. Setting only component-level limits without monitoring process totals can let every component stay within its individual cap while their sum still overloads the container.

## 2. Inventorying Components and Resources

Before dividing a budget, list the components actually running inside the process and identify which resources they consume.

| Component | Typical activities | Commonly consumed resources |
|---|---|---|
| API/request handler | Synchronous request processing, auth, data transformation | CPU, heap, threads, connections, sockets, buffers |
| Message consumer | Reading messages, processing, and acknowledging results | CPU, heap, worker threads, queues, connections |
| Scheduler | Running periodic jobs, aggregations, or data refreshes | CPU, heap, threads, files, and connections |
| Cache | Holding data for fast lookups | Heap or off-heap, buffers, CPU for updates |
| Integration clients | Calling databases, HTTP services, object storage | Connections, sockets, buffers, waiting threads, CPU |
| Telemetry/logging | Collecting and exporting metrics, traces, and logs | CPU, heap, queues, sockets, file descriptors |
| Runtime/framework | GC, JIT, class loading, internal threads | CPU, heap, native memory, threads, and files |

Multiple components may share pools. For example, both the API and consumer may use the same HTTP client or database pool. Document both the consumers and the pool owning the resource. Attributing the full pool's connections to the API and again to the consumer double-counts them in reports.

Draw a simple dependency diagram showing work flowing through executors, queues, caches, and pools. This highlights where to enforce limits: at ingress, before queuing, before borrowing a connection, or directly at buffer usage.

## 3. Determining Process-Wide Total Limits

Component budgets begin from the limits the process can genuinely use. Inspect JVM flags alongside container and OS limits.

### 3.1. CPU

The container's CPU quota or deployment CPU limit is the overall ceiling. Target CPU must stay below that ceiling to leave space for bursts, GC, JIT, telemetry, and internal operations. If a container has a 2-core quota, do not assume every component can consume 2 cores at once.

You can express CPU budgets in core-seconds per second, equivalent to average cores:

\[
\text{CPU demand} =
\text{work rate} \times \text{CPU seconds per work}
\]

For example, an API receives 100 requests/s and each request uses an average of 6 ms of CPU:

\[
100 \times 0.006 = 0.6\ \text{CPU core}
\]

If a consumer processes 40 messages/s at 5 ms of CPU per message, consumer demand is 0.2 cores. This is workload-average demand; peak load, cost variance, and GC time must still be added.

### 3.2. Memory

A container's memory limit covers far more than the Java heap: heap, metaspace, code cache, thread stacks, direct buffers, native allocations, native libraries, agent memory, and OS container accounting overhead. Therefore, never set heap max equal to the entire memory limit.

One budgeting formula is:

\[
\text{Container memory} =
\text{heap} + \text{non-heap/native} + \text{headroom}
\]

Here, non-heap/native must be measured or estimated from thread counts, direct buffers, metaspace, and library behavior. Headroom absorbs fluctuations and prevents hitting the memory limit when RSS spikes quickly.

`Xmx` is only the JVM's maximum heap cap; it is neither a per-component budget nor proof that physical memory is always committed up to that mark. Track heap used/committed, post-GC live heap, direct buffers, native memory, and RSS/container working set together.

### 3.3. Threads, File Descriptors, and Connections

Thread count is bounded by OS limits, stack sizes, and native memory. Every platform thread consumes appreciable stack memory. Include framework, GC, JIT, telemetry, client, and third-party library threads; never count only application-created workers.

File descriptors and sockets are bounded by process or container limits. Connection pools usually enforce individual caps, yet combined pools can still exceed database capacity, downstream limits, or file descriptor caps. Maintain an inventory summing max connections across all pools.

## 4. Dividing Budgets by Component

Use a budget table as an operational contract among component owners. Each row should specify target, limit, reserve, and throttling behavior.

| Component | Target CPU | Concurrency/queue | Memory to control | Shared resources |
|---|---|---|---|---|
| API | Enough for expected request load and brief bursts | Cap in-flight requests; short or zero queue | In-flight payloads, response buffers, local caches | Bounded database/HTTP pools |
| Consumer | Remaining CPU after protecting API | Bounded workers and queued messages | In-flight messages and queued payloads | Dedicated pool or quota on shared pool |
| Scheduler | Small budget; avoid overlapping peak hours | Cap concurrent jobs; do not queue infinite runs | Batch data and intermediate results | Pools with timeouts and limits |
| Cache | CPU for refresh/eviction | Cap refresh rate and concurrent operations | Maximum weight/size, TTL, eviction policy | Avoid holding connections long during refresh |
| Telemetry | Small budget; reduce sampling if needed | Bounded export queues with drop policy | Bounded log/trace/metric buffers | Lifecycle-managed sockets/files |

Allocation need not be equal. Interactive request handlers normally prioritize latency and responsiveness. Consumers can slow down when backlogs grow or when the API needs CPU. Low-priority periodic jobs can be deferred, skip a cycle, or run at low concurrency.

Allocation must account for concurrent load. A scheduler running a heavy batch right during peak traffic can consume CPU and heap even if its 24-hour average usage looks tiny. Examine windows when components run simultaneously rather than evaluating each in isolation.

## 5. Allocating the CPU Budget

CPU is directly contested among runnable threads. If a consumer spawns too many workers, its threads contend with request handlers for CPU, driving up context switching and latency. Adding threads does not create CPU capacity once quota is saturated.

### 5.1. Estimating Demand

For each component, measure or estimate:

- Work rate (requests/s, messages/s, batches/s).
- Average and high-percentile CPU time per unit of work.
- Retries, reprocessing, and auxiliary overhead.
- CPU share occurring during peak hours.

Average CPU demand can be estimated as work rate times CPU time per unit. When budgeting, evaluate both averages and high-load scenarios; do not multiply p99 CPU time by all requests and treat that as average utilization.

### 5.2. Regulating via Concurrency

Inside a single JVM, the standard way to partition CPU is capping concurrent work using executors, semaphores, or rate limiters. Giving each component its own worker pool limits contention and prevents a consumer from exhausting API workers.

Example of an executor with bounded workers and a bounded queue:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor reportExecutor = new ThreadPoolExecutor(
        2,                          // core workers
        2,                          // maximum workers
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(40),
        new ThreadPoolExecutor.AbortPolicy()
);
~~~

A finite queue prevents tasks from piling up indefinitely on the heap. When full, the application must define explicit behavior: reject, return a retryable error, slow producers, or spill to durable storage. Never use an unbounded queue to mask slow consumers.

This snippet only illustrates worker and queue caps. Real configurations must select worker counts from CPU quota, CPU-bound vs. I/O-bound traits, dependency wait times, and latency objectives. For I/O-bound work, threads may exceed cores while remaining capped to avoid excessive stacks and waiting requests.

### 5.3. Prioritization and Load Shedding

When CPU nears budget:

1. Preserve capacity for critical requests and actions needed for system recovery.
2. Throttle consumers or low-priority background tasks.
3. Defer periodic jobs that can run later.
4. Reject excess work early rather than admitting it and holding threads/heap too long.

Sharing one executor across all work types lets slow or voluminous tasks starve other workers. Bulkheads via separate executors or semaphores isolate blast radius. However, creating too many pools adds threads and overhead; only split flows with distinct load profiles or priorities.

## 6. Allocating Heap and Off-Heap Budgets

The JVM heap is managed by the garbage collector as a shared region. Writing "200 MB heap for service A" in a doc creates no hard cap. To enforce per-component budgets, bound the structures each component controls.

### 6.1. Memory Retained by Active Work

Estimate memory for running work by multiplying concurrent items by average or appropriate-percentile retained data:

\[
\text{In-flight memory} \approx
\text{concurrency} \times \text{bytes retained per work}
\]

For instance, an API caps concurrent requests at 30 and each holds roughly 3 MiB of private data while processing. Reference budget for that data is ~90 MiB. Measure via a heap profiler or realistic workload because object headers, collections, buffers, and shared data can introduce large variance.

For queues, retained memory is roughly waiting items times retained payload size. Long queues can consume huge heap even when workers are idle. Cap both item count and message size; for large payloads, consider holding references or metadata and fetching bodies only when needed.

### 6.2. Caches and Long-Lived Data Structures

Every cache needs:

- A bound on entry count or total weight (maximum size/weight).
- TTL or eviction policy suited to the data.
- A size cap on individual entries if entries can grow unusually large.
- Metrics for hits/misses, evictions, current weight, and update rate.

Do not rely solely on TTL if entries can be inserted faster than they expire. A cache with a long TTL and no size cap can grow until it fills the heap. Conversely, overly small caps hurt hit rates and raise CPU or DB load; measure both memory cost and recomputation cost.

### 6.3. Direct Buffers and Native Memory

Direct buffers normally sit off-heap yet consume process/container memory. If multiple components use NIO or networking libraries, track buffer counts, active bytes, and hold times. Use bounded pools if supported by the library; return or release buffers strictly according to API lifecycles.

Monitor `BufferPoolMXBean`, Native Memory Tracking where appropriate, and RSS/container memory. Never assume memory is safe solely because heap stays low. Native allocations, thread stacks, metaspace, or direct buffers can trigger container OOMKills even when heap has not reached `Xmx`.

### 6.4. Practical Limits of Heap Partitioning

Inside one JVM, there is no general mechanism for hard per-component heap quotas. Component budgets therefore rely on:

- Maximum concurrent in-flight requests/tasks.
- Queue and payload limits.
- Cache maximum weight/size.
- Buffer pool caps and resource hold limits.
- Alerts when allocation rate or retained memory exceeds baseline.

If hard memory isolation is required between workloads of different criticality or reliability, consider splitting them into separate processes/containers. Process boundaries enable independent memory limits in exchange for inter-process communication, serialization, deployment, and operational overhead.

## 7. Allocating Threads, Connections, Sockets, and Files

### 7.1. Threads and Executors

Build the total thread budget from application workers plus internal JVM/framework threads. For each executor, document max workers, queue capacity, wait timeout, rejection policy, and shutdown behavior. Avoid spawning new threads per request or message.

Worker counts depend on more than CPU. For I/O-waiting work, extra workers can help, yet each worker holds a stack, context, and potentially requests/payloads. When dependencies slow down, rising waiting threads can pull heap upward. Thus, concurrency caps must pair with timeouts and queue bounds.

### 7.2. Connection Pools

Combined maximum connections across pools must align with database and target service limits. If the API and consumer share a pool, the consumer can exhaust connections and block interactive requests.

Two common strategies:

- **Dedicated pools per component:** easy to cap and monitor, though total connections equal the sum of all pools and can leave more idle connections.
- **Shared pool with per-component quotas:** conserves connections, yet requires semaphores or admission control so each component has a capped share and cannot monopolize the pool.

For example, given a 40-connection pool, allocate up to 28 slots to the API and 8 slots to the consumer, leaving 4 slots for maintenance or reserve. Validate numbers against load and database capacity; reserved slots do not automatically require pre-opening physical connections.

Set connect timeouts, acquire timeouts, read timeouts, and max connection hold limits. Never hold a connection while running long computations or waiting on an unrelated service.

### 7.3. Sockets and File Descriptors

Sockets usually accompany connections, yet file descriptors also include log files, config files, pipes, and other OS handles. Monitor open descriptor totals, process limits, and trends after load drops. Every component must close streams, response bodies, files, and sockets properly—even upon exceptions or timeouts.

Independent per-component FD quotas are rarely enforceable inside a single process. Track counts per client/pool at the app layer, bound connection counts, and alert on total descriptors. If hard OS-level boundaries are required, separate into distinct processes.

### 7.4. Buffers and Queues

Every queue/buffer needs capacity bounds and full-state policies. Capacity can be bounded by item count, bytes, or both. Counting items alone is insufficient when payload sizes vary widely.

When a queue fills, choose an appropriate response:

- Reject and return an error so callers retry with backoff.
- Apply backpressure to throttle producers.
- Write to durable queues if business rules forbid dropping work.
- Discard lower-priority data if policy permits, emitting drop-count metrics.

Never silently drop critical messages or retry tight loops without backoff; both worsen outages.

## 8. Managing Shared Resources

Multiple components often call the same database, HTTP service, cache, or broker. Budgets must account for both the global limit and each caller's share.

Suppose a database pool has 50 connections. If independent configs allow the API to take 50, the consumer 50, and the scheduler 50, real combined load can far exceed expectations. Use one shared pool capped at 50, or separate pools whose combined limits fit database capacity. With a shared pool, per-component semaphores can cap each group's maximum usage.

A simple throttling pattern uses a semaphore before calling a dependency:

~~~java
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class DependencyBulkhead {
    private final Semaphore permits = new Semaphore(12);

    <T> T call(Duration acquireTimeout, java.util.concurrent.Callable<T> action)
            throws Exception {
        boolean acquired = permits.tryAcquire(
                acquireTimeout.toMillis(), TimeUnit.MILLISECONDS);
        if (!acquired) {
            throw new IllegalStateException("Dependency capacity exhausted");
        }
        try {
            return action.call();
        } finally {
            permits.release();
        }
    }
}
~~~

The semaphore caps concurrent calls passing through the owning component. The acquire timeout stops threads from waiting forever. In production code, throw domain-appropriate exceptions and emit metrics for acquire timeouts, permit hold times, and active permits. If `action` runs asynchronously, hold the permit until completion rather than releasing right after registering a callback.

For shared resources, assign clear ownership of limits. Avoid stacking redundant semaphore/pool layers without reason, as nested queues obscure latency diagnostics.

## 9. Example In-Process Budget Table

Suppose a service runs in a container with a 2-core CPU quota and a 2 GiB memory limit. The tables below illustrate budgeting structure only; real figures must come from profiling, load tests, and downstream limits.

### 9.1. CPU Budget

Choose an operational target of 1.6 cores, leaving ~0.4 cores of headroom below the quota:

| Consumer group | Target CPU budget |
|---|---:|
| API/request handler | 0.90 core |
| Message consumer | 0.35 core |
| Scheduler/batch | 0.10 core |
| GC, JIT, telemetry, and shared overhead | 0.25 core |
| **Target total** | **1.60 core** |
| Headroom against 2-core quota | 0.40 core |

When API load rises, the consumer can throttle concurrency to preserve request budget. The scheduler can defer batches if CPU throttling or request latency crosses thresholds. These operational policies must be implemented via worker limits, queues, and admission rules; a table alone does not regulate CPU.

### 9.2. Memory Budget

With a 2 GiB memory limit, suppose testing leads operations to set heap max to 1.3 GiB and reserve the remainder for native/non-heap and headroom. The target heap breakdown below assigns data-management responsibility, not a hard JVM quota:

| Data group | Reference target level |
|---|---:|
| API: in-flight request data | 300 MiB |
| Consumer: in-flight messages | 180 MiB |
| Bounded caches | 350 MiB |
| Queues and waiting payloads | 150 MiB |
| Scheduler/intermediate batch data | 120 MiB |
| Shared objects and intra-heap reserve | 200 MiB |
| **Target heap total** | **1,300 MiB** |

Non-heap/native space must be budgeted separately for metaspace, code cache, thread stacks, direct buffers, native allocations, and libraries. Verify RSS/container memory at peak load to confirm headroom remains. If live heap or RSS exceeds projections, locate the memory holder before raising `Xmx`.

### 9.3. Concurrency and Connection Budget

Another illustrative configuration:

| Component | Max workers/requests | Max queue | Max connections or quota |
|---|---:|---:|---:|
| API | 40 in-flight requests | 20 waiting at admission layer | 28 slots |
| Consumer | 8 workers | 100 messages, byte-bounded | 8 slots |
| Scheduler | 2 jobs | 2 queued or skip overlapping runs | 4 slots |
| Reserve/shared | Per runtime need | Per queue policy | 4 slots |
| **Total connection quota** |  |  | **44 slots** |

If the actual pool holds 44 connections, total quotas must enforce against that pool or via separate pools summing to the same ceiling. Never add the table's quotas onto another pool without verifying total open connections.

## 10. Monitoring and Attributing Usage

A budget is useful only if measurable. Track metrics at both process and component levels.

| Group | Process-level metrics | Component-level metrics |
|---|---|---|
| CPU | Process CPU, container CPU, throttling | CPU time by operation/worker where reliably measurable, completed tasks |
| Heap | Heap used/committed, post-GC live heap, allocation rate | Concurrency, payload bytes, cache weight, queue bytes |
| Off-heap | Direct buffer pool, native memory, RSS | Borrowed buffers, capacity, and hold time per client |
| Threads | Total threads, thread states, stack/limits | Active workers, queue depth, rejected tasks |
| Connections | Total sockets/connections and descriptors | Active/idle/pending, acquire wait, timeouts per pool/caller |
| Buffers/queues | Aggregate backlog if combinable | Item counts, total bytes, oldest item age per queue |

Thread CPU time helps measure synchronous single-thread work, yet does not automatically attribute full CPU for an async request crossing multiple threads. Use traces/spans, profilers, or JFR to inspect execution paths; keep metric labels low-cardinality such as operation name or worker pool. Request/task IDs belong in traces or logs.

Because heap is shared, do not subtract pre/post-request heap to assign exact bytes to a request. Use allocation profiling to inspect allocation sites, track caches/queues/payloads owned per component, and compare trends under equivalent workloads.

Avoid double-counting shared resources. If a pool has 30 active connections, pool-level active count is 30. Per-caller metrics might show 20 from the API and 10 from the consumer, which reconcile to the pool; do not add another 30 to the process total.

## 11. Adjusting Budgets When Load Shifts

Static budgets are easy to reason about and verify, yet can leave capacity idle when one component is quiet. Dynamic budgets work when governed by clear control rules.

A dynamic policy typically defines:

- **Minimum floor:** capacity protected for critical components.
- **Maximum ceiling:** hard upper bound never exceeded, even when other components are idle.
- **Borrowable capacity:** resources lent out while the owning component does not need them.
- **Reclamation condition:** when high-priority load climbs, borrowing components throttle concurrency or pause intake.
- **Hysteresis:** distinct scale-up and scale-down thresholds to prevent oscillation when metrics hover near one point.

For example, a consumer can borrow extra workers while API load is low. When API latency or CPU throttling climbs, the consumer stops pulling new messages and drains active workers safely. Never abruptly cancel non-idempotent work or release resources mid-operation.

Dynamic adjustments require rate-of-change caps, sufficiently long observation windows, and feedback metrics. Never adjust concurrency from a single instantaneous CPU sample; factor in queue age, latency, errors, and dependency load.

## 12. Process for Building and Validating Budgets

Implement budgets using these steps:

1. **Inventory:** list APIs, consumers, schedulers, caches, clients, telemetry, and pools; map dependencies.
2. **Measure baseline:** run isolated and combined workloads; capture CPU, allocation, live heap, RSS, threads, queues, connections, and file descriptors.
3. **Identify global limits:** read CPU/memory quotas, `Xmx`, native memory, thread stacks, file descriptors, and DB/target limits.
4. **Set reserves:** carve out headroom for GC, JIT, telemetry, native memory, bursts, and ops.
5. **Allocate by priority:** protect critical requests; set targets and limits for consumers, schedulers, caches, and telemetry.
6. **Enforce limits:** use bounded executors/queues, semaphores, connection pools, cache max weights, timeouts, and backpressure.
7. **Test combined load:** run API, consumer, and scheduler together, especially when batch/scheduled jobs overlap peak traffic.
8. **Test overload:** fill queues, slow dependencies, enlarge payloads, and tighten CPU quota in staging; verify controlled rejection or load shedding.
9. **Calibrate:** reconcile budgets against latency, throughput, error rate, GC, throttling, and backlogs; update configs from evidence.
10. **Monitor across changes:** re-evaluate whenever code, JVM, container limits, replica count, traffic mix, or dependencies change.

During testing, check both low-priority component saturation and high-priority load surges. A sound budget protects priority flows while still letting background components progress when spare capacity exists.

## 13. Signals of Misallocated Budgets

| Symptom | Possible interpretation | Investigation direction |
|---|---|---|
| API latency rises when consumer backlog grows | Consumer competes with API for CPU, threads, or connections | Lower consumer concurrency, split quotas/pools, check CPU time |
| One component's queue grows continuously | Provisioned capacity is below arrival rate or dependency is slow | Measure arrival rate, service rate, queue age, and dependency limits |
| Heap/RSS climbs as queues grow | Queued payloads retain large memory | Bound queues by bytes and concurrency; check payload sizes |
| GC spikes after scheduler runs | Batch creates heavy allocation or long-lived objects | Cap batch size, paginate processing, reduce intermediate data |
| Pool pending rises while another pool sits idle | Connection budget split too rigidly or misallocated per dependency | Consider a shared pool with quotas while keeping a global cap |
| Many threads wait on the same dependency | Concurrency too high or timeout too long | Add bulkheads, acquire timeouts, and worker limits |
| Container OOMKilled while heap is below `Xmx` | Native/direct memory, stacks, or RSS exceeded remaining space | Inspect native memory, direct buffers, thread count, and container memory |
| File descriptors climb over time | Unclosed sockets/files or pools retaining too many connections | Track per client, inspect lifecycles, and cap connections |
| Low CPU usage with high latency | Component waiting on I/O, locks, or pools | Inspect wall time, queue wait, acquire wait, and thread states |

Do not react by raising every pool or limit simultaneously. Each adjustment can expand another resource: adding workers adds threads and stacks; enlarging queues grows heap; raising connections adds sockets and DB load. Tune one limit intentionally, then re-run combined-load tests.

## 14. Mistakes to Avoid

1. **Splitting equally across components:** ignores criticality, workload shapes, and peak timing.
2. **Treating heap budgets as hard quotas:** the JVM manages one shared heap; cap queues, caches, payloads, and concurrency to enforce budgets indirectly.
3. **Measuring only total CPU:** hides which component contends for CPU and confuses wait time with execution time.
4. **Using unbounded queues:** backlogs convert into retained memory and widen outages.
5. **Creating too many separate pools:** inflates threads, idle connections, and complexity; combined limits can exceed target system capacity.
6. **Omitting shared reserves:** leaves GC, JIT, native memory, telemetry, and bursts without safe operating room.
7. **Double-counting shared resources:** inflates total budgets or causes per-component reports to diverge from real pool counts.
8. **Testing components only in isolation:** misses contention when API, consumer, and scheduler run concurrently.
9. **Shedding load by cancelling work arbitrarily:** breaks consistency or triggers duplicate processing; use backpressure, backoff retries, and idempotency.
10. **Ignoring container limits:** `Xmx` and internal pools do not reflect total memory/CPU consumed by the process.

## 15. Completion Criteria for a Component Budget

A budget is ready for operations when it meets these criteria:

- Component inventory, owners, and a map of shared pools/resources exist.
- Process/container limits for total CPU, memory, threads, connections, and file descriptors are established.
- Every critical component has defined targets, limits, reserves, or borrowing policies.
- Executors, queues, caches, buffers, and connection pools carry explicit limits; queues define full-state policies.
- Timeouts, backpressure, rejection, or load-shedding rules fit each workflow.
- Process- and component-level metrics suffice to spot contention, backlogs, saturation, and rising memory trends.
- Combined pools and quotas do not exceed database, broker, external service, or OS capacity.
- Combined load tests confirm priority flows meet targets when lower-priority components surge.
- Headroom for GC, JIT, native memory, telemetry, and bursts is verified by empirical measurements.

Allocating budgets across components keeps a process orderly when diverse workloads run concurrently. When limits sit at the right boundaries, shared resources are counted once, and overload policies are verified under combined load, applications can protect critical requests, contain background backlogs, and avoid letting one component drag the entire JVM/container into saturation.
