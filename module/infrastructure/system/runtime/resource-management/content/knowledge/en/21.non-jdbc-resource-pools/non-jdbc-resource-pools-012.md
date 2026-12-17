# Measuring Pool Utilization, Borrow Duration, and Wait Time

## Objectives

Pools cap the number of expensive or finite resources an application may use concurrently. Examples include HTTP connections, threads, direct buffers, reusable objects, and native resources. To determine whether a pool has sufficient capacity or is creating a bottleneck, measure at least three dimensions: utilization, wait time to acquire a resource, and hold duration after borrowing.

Looking solely at active resource counts does not tell you whether requests are waiting. Looking solely at average wait time can mask brief bursts of saturation. Combine gauges, counters, and histograms, and read them alongside queue depth, timeouts, rejections, and task execution time.

After this lesson, learners can:

- Define capacity, in-use, idle, pending, and utilization.
- Distinguish acquire wait, lease/borrow duration, queue wait, and task execution time.
- Use Little's Law to sanity-check relationships between throughput, hold time, and concurrency.
- Select appropriate metrics for HTTP connection pools, thread pools, and buffer pools.
- Instrument borrow/return timings without altering ownership.
- Track histograms, p95/p99, timeouts, rejections, and pool saturation.
- Design multi-signal dashboards, alerts, and runbooks.
- Use load tests to validate pool capacity and catch long-held resources.

Examples use Java and common libraries. Exact metric names and APIs vary by implementation and version; verify your pool's contract. Alert thresholds in this lesson are illustrative, not fixed thresholds for every workload.

## 1. Pools manage a finite resource supply

A pool holds a supply of resources that can be allocated or lent. When a caller requests a resource:

1. The pool searches for a ready resource.
2. If found, the pool grants a lease to the caller.
3. If none are available, the caller waits, is rejected, or times out per policy.
4. When the caller returns the lease, the resource is reused or discarded.

~~~text
Caller
  |
  | acquire()
  v
Resource pool
  |                \
  | resource idle   \ no resource available
  v                  v
Lease to caller    Pending / wait / reject
  |
  | use resource
  v
  | release()/close()
  v
Pool makes resource available again
~~~

Pools may manage physical connections, worker threads, buffers, or objects. Measurements must reflect the exact resource unit the pool allocates.

## 2. States to measure

For a bounded-capacity pool, fundamental quantities include:

| Quantity | Meaning |
| --- | --- |
| Capacity / max | Maximum resources the pool can grant concurrently |
| In-use / active / leased | Resources currently held by callers |
| Idle / available | Resources ready for immediate allocation |
| Pending / waiters | Callers currently waiting for a resource |
| Queue depth | Queued work items; typically applies to executors |
| Created / destroyed | Resources newly created or evicted |
| Timeouts / rejections | Requests that timed out waiting or were rejected |

In a fixed pool, the usual relation holds:

\[
C_{\text{total}} = C_{\text{in-use}} + C_{\text{idle}}
\]

In pools that create resources on demand, current total may sit below maximum. In pools with resources currently creating or being destroyed, summing point-in-time gauges may not match exactly due to non-atomic sampling.

Do not assume every implementation exposes all these metrics. If a metric is missing, instrument at the application layer or use library-provided telemetry.

## 3. Utilization is the capacity usage ratio

For a pool with positive maximum capacity:

\[
U = \frac{C_{\text{in-use}}}{C_{\text{max}}}
\]

For example, a pool with maximum 20 resources and 15 currently held:

\[
U = \frac{15}{20} = 0.75 = 75\%
\]

75% utilization means three-quarters of capacity is occupied at the measurement instant. By itself it does not indicate a bottleneck: if there are no waiters and acquire latency is low, the pool may be running efficiently.

When maximum is 0 or undefined, do not divide. Record configuration state separately and follow your observability system's conventions.

### Utilization is not CPU utilization

Pool utilization measures resource-slot occupancy. It does not mean the same thing as CPU utilization:

- High pool utilization can be healthy if resources are used efficiently and requests do not queue.
- Low CPU utilization does not prove the pool still has capacity.
- A pool can exhaust even while CPU is nearly idle—for example, every HTTP connection waiting on slow responses.
- CPU can be high while pool utilization is low—for example, CPU-bound work that does not need pool resources.

Read utilization alongside wait time, pending count, and lease hold duration.

## 4. Point-in-time utilization vs. usage over time

Utilization gauges are usually snapshots at scrape time. Scraping every 15 or 30 seconds can completely miss 2-second bursts.

Observe:

- Current value to see live state right now.
- Windowed averages to understand steady load.
- Windowed maximums or percentiles to catch peaks.
- Continuous duration spent in high-utilization bands.
- Fraction of time the pool has pending waiters.

For instance, average utilization may be 40% while hitting 100% spikes at the start of every minute. Requests arriving during those bursts still suffer higher acquire waits. Never look solely at average utilization.

## 5. Acquire wait: time spent waiting to borrow a resource

Acquire wait is the elapsed time from when a caller requests a resource until the pool grants it or the request ends in timeout/rejection.

\[
T_{\text{wait}} =
t_{\text{acquired}} - t_{\text{acquire started}}
\]

When resources are available, this time is usually tiny. When pool capacity is exhausted, callers wait for resources to be returned or for new ones to be created.

Acquire wait answers:

- Are callers waiting on the pool?
- Does the pool frequently run out of ready resources?
- Does wait time breach request SLAs?
- Are bursts driving waiters up despite low average utilization?

Record both successful and failed acquires. For timeouts, the elapsed time from start until timeout is a failed wait sample and must not be dropped from telemetry.

## 6. Lease duration: time a resource is held after borrowing

Lease duration, borrow duration, or usage duration is the interval from when the pool grants the resource until the caller returns it:

\[
T_{\text{lease}} =
t_{\text{returned}} - t_{\text{acquired}}
\]

During this window, no other caller may borrow that resource. It may include:

- Actual work using the resource.
- Application-level data processing.
- Waiting on another I/O operation.
- Waiting on another lock or semaphore.
- Waiting on callbacks or remote services.
- Cleanup before returning the resource.

A long lease duration does not always mean the resource is doing useful work the whole time. A connection can be held while a thread waits on HTTP; a buffer can sit in a collection after processing finished; a worker thread can block on I/O.

### Distinguishing wait from lease

| Metric | Measures what interval? | What to investigate when rising |
| --- | --- | --- |
| Acquire wait | Before receiving the resource | Exhausted pool slots, bursts, pool locks, slow creation |
| Lease duration | From acquisition until return | Long work, resources held idle, delayed cleanup |
| Queue wait | From task submission until execution starts | Executor lacks workers, large queues |
| Execution duration | From task start until completion | Slow work, downstream latency, or CPU |

Never add or compare metrics that do not share exact start/end boundaries.

## 7. Queue wait and execution time in thread pools

Thread pools differ from connection pools. Callers submit tasks; the executor queues them or dispatches them to workers. Tasks do not "borrow threads" with the same lease/return API as connections, yet you can still measure:

- Task submission-to-start: time spent sitting in the queue.
- Task execution duration: time from worker start until task completion.
- Task end-to-end duration: total time from submission to completion.
- Active worker count: workers currently executing tasks.
- Queue depth: tasks waiting.
- Rejection count: tasks rejected when the executor cannot accept more.

Relationship:

\[
T_{\text{end-to-end}} =
T_{\text{queue wait}} + T_{\text{execution}}
\]

For multi-stage tasks, execution duration may still include time blocked on I/O or locks. Do not mistake it for CPU time.

## 8. Little's Law for pools

Little's Law describes the relationship in a stable system:

\[
L = \lambda \times W
\]

Where:

- `L` is the average number of items in the system.
- \(\lambda\) is the average arrival/completion rate in units per second.
- `W` is the average time an item spends in the system.

For a resource pool:

\[
C_{\text{in-use, avg}} \approx
\lambda_{\text{acquire}} \times
T_{\text{lease, avg}}
\]

If an application acquires 200 resources/sec and holds them for 30 ms on average:

\[
C_{\text{in-use, avg}} =
200 \times 0.030 = 6
\]

On average, roughly 6 resources are in use. If lease duration rises to 100 ms while the acquire rate stays 200/sec:

\[
C_{\text{in-use, avg}} =
200 \times 0.100 = 20
\]

Average concurrency jumps to 20. If the pool has a maximum of 16, callers will begin waiting or being rejected under steady conditions.

Little's Law uses averages in stable systems. It does not precisely predict bursts, percentiles, retries, or rapidly shifting workloads; use it to sanity-check metrics and estimate baselines.

## 9. Measuring acquire wait and lease duration in code

For pools with acquire/release APIs, instrument the two intervals separately. Use a monotonic clock such as `System.nanoTime()` for elapsed intervals:

~~~java
long waitStarted = System.nanoTime();
ResourceLease lease;

try {
    lease = pool.acquire(timeout);
} finally {
    long waitNanos = System.nanoTime() - waitStarted;
    acquireWaitTimer.record(waitNanos, TimeUnit.NANOSECONDS);
}

long acquiredAt = System.nanoTime();
try {
    use(lease.resource());
} finally {
    try {
        lease.close();
    } finally {
        long leaseNanos = System.nanoTime() - acquiredAt;
        leaseDurationTimer.record(leaseNanos, TimeUnit.NANOSECONDS);
    }
}
~~~

This snippet is pseudocode because lease types and timer APIs vary by library. In real implementations, guarantee:

- If acquire fails, record only wait duration; never record lease duration.
- If acquire succeeds, always record lease duration in `finally`.
- `close`/`release` is invoked exactly once.
- If `close` throws an exception, the metric is still recorded.
- Never start recording lease duration before the resource is actually granted.

If the pool delivers resources via callbacks or asynchronous futures, start/end timestamps must match when the lease is actually delivered, not when the callback was registered.

## 10. Never alter ownership when adding metrics

Instrumentation must never close resources on the caller's behalf, return leases twice, or hold references longer than needed.

A timing wrapper must obey the resource's contract:

- If the wrapper takes ownership, it must delegate `close` and close at most once.
- If the wrapper only observes a borrowed resource, it must never close it.
- If the pool API returns a lease whose `close()` means return, the wrapper must invoke the lease's `close()` properly.
- If the resource is a thread pool task, never fabricate a wrapper simulating thread release on task completion; the executor manages worker lifecycles.

Never add metrics by calling `close()` in a new `finally` block if existing code already has another owner closing the resource. Place instrumentation at the exact existing acquire/release boundaries.

## 11. Core metrics to standardize

A common schema may use these conceptual names:

| Metric | Metric type | Unit |
| --- | --- | --- |
| `pool_capacity_max` | Gauge | resources |
| `pool_in_use` | Gauge | resources |
| `pool_idle` | Gauge | resources |
| `pool_pending` | Gauge | callers |
| `pool_utilization` | Gauge | ratio 0..1 |
| `pool_acquire_wait_seconds` | Histogram/timer | seconds |
| `pool_lease_duration_seconds` | Histogram/timer | seconds |
| `pool_acquire_timeouts_total` | Counter | count |
| `pool_rejections_total` | Counter | count |
| `pool_created_total` | Counter | resources |
| `pool_destroyed_total` | Counter | resources |
| `pool_queue_depth` | Gauge | tasks |
| `pool_task_execution_seconds` | Histogram/timer | seconds |

Not every pool has fixed capacity or an idle concept. For buffer pools, total bytes and buffer count can be more informative than a single utilization ratio. For thread pools, queue depth and task duration are typically more critical than lease duration.

Standardize units and semantics across services. If a library already exports clean native metrics, prefer them and document mappings rather than inventing duplicate names with conflicting semantics.

## 12. Histograms and percentiles matter more than bare averages

Average wait time can look low even when some callers wait a very long time. For example, 99 near-instant acquires and one 2-second wait get obscured by an average over a wide dashboard window.

Track:

- p50: typical experience.
- p90/p95: tail affecting a substantial slice of requests.
- p99: tail latency.
- Maximum: slowest sample in the window, interpreted carefully because of outlier sensitivity.

Histograms allow computing percentiles across observation windows and aggregating across instances if buckets match consistently. Process-local summary percentiles generally cannot be summed or averaged to compute cluster-wide percentiles.

Choose bucket boundaries aligned with timeouts and SLAs. If timeout is 500 ms, histograms need adequate resolution across tens to hundreds of milliseconds.

## 13. Counters, gauges, and timers answer different questions

- Gauges show current state: active, idle, pending, queue depth.
- Counters accumulate events: timeouts, rejections, resource creations/destructions.
- Timers/histograms capture time distributions: acquire wait, lease duration, task wait, and execution.

Counters are normally viewed as rates or deltas over a window, not read as raw cumulative totals representing current failures. Gauges go up and down. Timers need sufficient samples for percentiles to be meaningful.

When an instance restarts, counters reset. Monitoring backends must handle counter resets per their conventions.

## 14. HTTP connection pools

HTTP connection pools typically manage physical connections per host or route. Typical metrics:

- Leased: connections currently held by requests.
- Available/idle: connections ready for reuse.
- Pending: requests waiting for a connection.
- Max: connection limit.

Some libraries such as Apache HttpClient expose `PoolStats` with `leased`, `pending`, `available`, and `max` fields. Exact APIs and names vary by version.

### Example reading

Pool has max 40, leased 36, available 4, and pending 12:

\[
U = \frac{36}{40} = 90\%
\]

90% utilization alongside 12 pending requests is a much clearer pressure signal than 90% utilization with 0 pending.

With HTTP/1.1, an unconsumed/unclosed response body can hold the connection and block reuse. Monitor body lifecycles and how long requests hold connections.

With HTTP/2, multiple request streams can multiplex over one connection. Leased connection count does not directly reflect active requests; add stream/request concurrency metrics if exposed by the library or instrument at the application layer.

### JDK `HttpClient`

`java.net.http.HttpClient` does not provide a general public API exposing internal connection pool states like leased/available/pending. Never rely on internal properties as a stable contract. Measure in-flight requests, response body lifecycles, and latency, and use JFR or appropriate telemetry to investigate transport behavior.

## 15. Thread pools and executors

With `ThreadPoolExecutor`, commonly available getters include:

- `getPoolSize()`: current worker count.
- `getActiveCount()`: approximate count of workers executing tasks.
- `getCorePoolSize()` and `getMaximumPoolSize()`: configured bounds.
- `getQueue().size()`: tasks waiting in the queue.
- `getTaskCount()` and `getCompletedTaskCount()`: received and completed task counts per executor counters.
- `getLargestPoolSize()`: peak worker count reached during executor lifetime.

Values such as active count, task count, completed task count, and queue size are approximate snapshots that can change right after reading. Never treat consecutive getter calls as an atomic snapshot.

### Utilization for thread pools

A reference ratio:

\[
U_{\text{workers}} =
\frac{\text{active workers}}{\text{maximum workers}}
\]

If maximum workers is 0 or the executor has no corresponding bound, do not apply this formula blindly.

Read alongside queue depth, task wait, execution duration, and rejection rate. 100% active workers can be fine if queue depth is 0 and tasks meet SLAs. 100% active workers with rising queue depth and rising p95 task wait signals insufficient executor capacity or blocked tasks.

## 16. Queue depth and rejections in executors

Queue depth shows work waiting for workers. Sustained queue growth can lead to:

- Tasks waiting longer before starting.
- Rising end-to-end request latency.
- Growing heap from queued `Runnable`s, closures, and request contexts.
- Deadlines expiring before tasks even run.
- Rejections when queues fill or executors shut down.

Unbounded queues do not solve capacity shortages; they simply accumulate more work and memory. Use bounded queues paired with rejection policies or backpressure.

Measure task wait from submission timestamp to task start timestamp. Measure execution duration from task start to completion. Never treat total `Future` lifetime as execution time.

## 17. Buffer pools and off-heap memory

Buffer pools may manage direct buffers or memory-mapped buffers. Beyond buffer counts, monitor byte capacity and allocated native memory.

Java exposes `BufferPoolMXBean` to inspect certain JVM buffer pools via platform MBeans:

- `getName()`: pool name, commonly `direct` or `mapped`.
- `getCount()`: number of managed buffers.
- `getTotalCapacity()`: total buffer capacity.
- `getMemoryUsed()`: memory used as reported by the implementation.

These values do not always equal physical heap usage or process resident memory. Buffer pool metrics help track direct/mapped memory trends, but do not replace container memory metrics.

Example metric collection:

~~~java
for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    long count = pool.getCount();
    long capacity = pool.getTotalCapacity();
    long memoryUsed = pool.getMemoryUsed();

    recordBufferPool(pool.getName(), count, capacity, memoryUsed);
}
~~~

`BufferPoolMXBean` does not expose acquire wait or lease duration for arbitrary pools. If your application runs a custom buffer pool, instrument its acquire/release APIs directly.

## 18. Object pools and resource leases

For object pools, typical metrics include:

- Active objects currently borrowed.
- Idle objects available.
- Maximum objects.
- Waiting borrowers.
- Object borrow duration.
- Object creation and validation durations.
- Objects evicted due to errors or age.

Not every object belongs in a pool. Pools can add locks, contention, retained memory, and ownership complexity. Pool only when creation cost is substantial or the object represents a finite resource.

For mutable pooled objects, reset state before returning to the pool. Otherwise, data from an earlier borrower can leak to the next borrower.

## 19. Metrics by route, tenant, and workload class

Splitting metrics helps locate which workload creates pressure. Examples:

- HTTP pools by upstream or route group.
- Thread pools by executor name.
- Buffer pools by buffer type or purpose.
- Object pools by resource class.
- Foreground vs. background requests.

Never attach unbounded-cardinality labels like user IDs, request IDs, session IDs, full URLs, or exception messages. Those labels can exhaust metric system memory and storage.

Prefer small, stable label sets:

- `service`
- `pool_name`
- `resource_type`
- `upstream_group`
- `workload_class`
- `outcome`

To investigate an individual request, use sampled tracing or logs rather than creating a dedicated time series per request.

## 20. Instrumentation with Micrometer

Micrometer provides `Timer`, `Counter`, and `Gauge` to record application metrics. Exact naming and export behavior depend on the configured registry.

Example measuring acquire time:

~~~java
Timer acquireTimer = registry.timer(
    "resource.pool.acquire",
    "pool", poolName
);

long started = System.nanoTime();
try {
    return pool.acquire(timeout);
} finally {
    acquireTimer.record(
        System.nanoTime() - started,
        TimeUnit.NANOSECONDS
    );
}
~~~

This snippet measures both successful and failed acquires if `pool.acquire()` throws after waiting. To distinguish outcomes, add a low-cardinality tag such as `success`/`timeout`/`rejected`; avoid putting exception messages into tags.

### Gauge for pool state

~~~java
Gauge.builder(
    "resource.pool.in.use",
    pool,
    ResourcePool::inUseCount
).tag("pool", poolName)
 .register(registry);
~~~

Gauges should read current state directly from the pool or a safe snapshot. Never allocate new objects or run slow I/O inside gauge callbacks.

### Lease duration

~~~java
long acquiredAt = System.nanoTime();
try {
    use(resource);
} finally {
    try {
        pool.release(resource);
    } finally {
        leaseTimer.record(
            System.nanoTime() - acquiredAt,
            TimeUnit.NANOSECONDS
        );
    }
}
~~~

Place the timer immediately after acquire succeeds and record after release completes. That way lease duration includes resource return time. To isolate release overhead separately, record an extra timer around `release` alone.

## 21. JMX and library-provided metrics

Many pools and executors expose state via JMX or management interfaces:

- `ThreadPoolExecutor` provides getters for workers and tasks.
- `BufferPoolMXBean` provides count, total capacity, and memory used.
- Some HTTP pools expose `PoolStats`.
- Some object pools expose active, idle, waiters, and timings.

Prefer native library metrics when semantics are clear. Before standardizing metric names, check:

- Does `active` mean leased or actively executing?
- Does `pending` mean waiting callers or queued tasks?
- Is `idle` immediately ready or undergoing validation?
- Is `maximum` fixed or dynamically adjustable?
- Does usage duration include cleanup time?
- Does timeout count include cancellations?

Two metrics with identical names yet differing semantics will skew aggregate dashboards.

## 22. What should a pool dashboard show?

A practical dashboard can be organized into four groups:

### Capacity and utilization

- Max capacity.
- In-use/active.
- Idle/available.
- Current utilization and windowed peak.

### Waiting and saturation

- Pending/waiters or queue depth.
- Acquire wait p50/p95/p99.
- Timeout and rejection rates.
- Fraction of time with waiters present.

### Lifecycle and duration

- Lease duration p50/p95/p99.
- Task queue wait and execution duration.
- Resource creation/destruction rates.
- Evicted resources or validation failures.

### Application impact

- Request latency and error rates.
- Thread counts and blocked threads.
- Heap, direct memory, and container memory.
- File descriptor/socket counts.
- Upstream latency or underlying resource service time.

Always display capacity beside utilization. 90% utilization on a pool of max 10 means something very different from max 1,000.

## 23. Multi-signal alerting

Never alert solely because utilization crossed a fixed percentage. Combine sustained duration with signals that callers are genuinely waiting.

Illustrative policy:

| Level | Illustrative condition | Action |
| --- | --- | --- |
| Warning | Sustained utilization above 80% and non-zero pending | Inspect hold duration and load |
| Critical | Utilization near 100%, acquire p95 breaching SLA, or rising timeouts | Shed load, check pool and downstream |
| Queue pressure | Queue depth steadily rising and p95 task wait rising | Throttle submit rate or add workers within budget |
| Suspected resource leak | In-use fails to drop after workload ends | Inspect release/close paths |
| Churn | Persistently high creation/destruction rates | Inspect pool sizing, lifetimes, and upstream |

Thresholds are illustrative only. A pool running steadily at 95% utilization with zero waiters may simply be well utilized. A pool at 60% utilization with rising acquire wait may have per-route limits, internal lock contention, or metrics misrepresenting true capacity.

## 24. Diagnosing common metric patterns

| Observation | Likely investigation target |
| --- | --- |
| High utilization, pending = 0, low wait | Pool is efficiently utilized; watch peaks and headroom |
| High utilization, rising pending, rising p95 wait | Pool saturation or resources held too long |
| Rising lease duration and rising acquire wait | Work holds resources longer; check slow downstreams or delayed cleanup |
| Rising acquire wait with stable lease duration | Bursts, pool cap, slow resource creation, or per-route limits |
| High pending with low in-use | Slow creation/validation, internal lock contention, or unsynchronized metric snapshots |
| Low utilization with high task queue | Executor lacks workers, blocked tasks, or queue belongs to another layer |
| Continuously high creation/destruction | Pool churn, overly short lifetimes, or upstream closing resources |
| In-use climbs and stays elevated after load drops | Leaks, hung tasks, or unreturned leases |
| Low buffer count with high `memoryUsed` | A few huge buffers; check total capacity and byte usage |

These are investigation leads, not automatic conclusions. Correlate traces, logs, stack dumps, and dependent resource metrics.

## 25. Example: pool saturation caused by rising lease duration

Suppose a pool has max 24. At baseline:

- Acquire rate: 120/sec.
- Average lease duration: 100 ms.
- Average in-use per Little's Law: 12.

When an upstream slows down, lease duration rises to 250 ms while acquire rate stays 120/sec:

\[
C_{\text{in-use, avg}} = 120 \times 0.25 = 30
\]

Theoretical average demand is 30 leases, exceeding the maximum of 24. Callers will wait or time out.

If you look only at acquire rate, load appears unchanged. If you look only at pool max, sizing seems generous. Lease duration metrics reveal that holding resources longer caused concurrency demand to climb.

Action should start by finding why leases stretched: unclosed response bodies, tasks waiting on remote services, lock contention, data processing inside the lease, or slow cleanup. Increase pool size only if the downstream still has capacity and resource budgets allow it.

## 26. Example: thread pool queue grows while workers sit idle on CPU

An executor has 20 workers and active count stays near 20. Queue depth climbs and p95 task wait rises, yet process CPU is only 25%.

This can indicate workers are blocking on I/O, locks, or semaphores. Adding workers might briefly increase concurrency, yet can also overload downstreams.

Check:

- Thread dumps to pinpoint where workers block.
- Task execution duration and task wait duration.
- Requests waiting on HTTP/JDBC or locks.
- Rejection counts and queue capacity.
- Per-thread CPU time via a profiler or JFR.

Distinguish wall-clock execution duration from CPU time. A task taking 2 seconds yet consuming only 20 ms of CPU is likely waiting on resources.

## 27. Verifying metrics with load tests

Load tests should reproduce production-like workloads:

1. Start at low load and capture baseline.
2. Ramp arrival rate in steps.
3. Record acquire wait, lease duration, utilization, and pending.
4. Record queue wait/execution if testing a thread pool.
5. Record timeouts, rejections, and errors.
6. Record upstream or dependent resource latency.
7. Ramp load until throughput plateaus or SLAs breach.
8. Drop load and verify the pool returns to idle cleanly.

Test short bursts, sustained load, slow responses, cancellations, and mid-flight failures. A pool may look fine at steady load yet exhaust when many concurrent requests hold resources longer.

Never run load tests merely to reach 100% utilization. The goal is finding the concurrency where throughput and latency meet SLAs with safe headroom.

## 28. Runbook when acquire wait or pending rises

When callers wait on a pool:

1. Identify the exact pool and resource type.
2. Inspect max, in-use, idle, and pending.
3. Compare p50/p95/p99 acquire wait against baseline and SLAs.
4. Inspect lease duration and the longest-held leases.
5. Check whether resources are waiting on remote I/O, locks, or callbacks.
6. Inspect queues, timeouts, and rejections.
7. Inspect metrics of related upstreams, databases, or devices.
8. Lower submission rates or background concurrency if downstream is saturated.
9. Increase capacity only if underlying resources have headroom and budgets allow.
10. Verify pending and wait fall after the change.

Never expand a pool solely because pending grew. If resources are held longer due to a slow upstream, enlarging the pool piles more requests onto the upstream and widens the outage.

## 29. Runbook when suspecting a resource leak

When in-use grows and fails to drop:

1. Verify load actually dropped or related jobs finished.
2. Inspect lease duration distributions and counts exceeding thresholds.
3. Audit acquire/release paths missing `finally` or `try-with-resources`.
4. Check cancellation, timeouts, and executor rejections.
5. Inspect thread dumps or stack traces of callers holding resources.
6. Verify wrappers close/return resources via the right owner.
7. Check whether resources are retained unexpectedly in collections/caches.
8. Fix lifecycle bugs and test success, failure, timeout, and cancellation paths.

Never force-release resources from another thread unless the pool explicitly supports that operation. Closing or returning a resource from the wrong owner can corrupt active work.

## 30. Cardinality and observability overhead

Metrics consume resources too. Creating a separate time series per request, full URL, user, or connection ID causes unbounded series growth.

Keep labels low-cardinality. Use sampled traces or logs with correlation IDs for deep investigations. Set suitable retention and histogram buckets; avoid logging every acquire/release synchronously under high volume.

Metric collection should stay lightweight:

- Use monotonic clocks.
- Avoid global locks on acquire/release paths.
- Never perform network I/O when recording metrics.
- Avoid string formatting or capturing stack traces on every borrow.
- Use thread-safe histograms/counters from your metrics library.
- Benchmark overhead.

## 31. Pool measurement checklist

- [ ] Identified exact resource unit and maximum capacity.
- [ ] Exposed in-use/active, idle/available, and pending metrics.
- [ ] Utilization uses the right denominator and handles zero capacity.
- [ ] Acquire wait histogram includes timeouts.
- [ ] Lease/usage duration histogram exists for borrow/return pools.
- [ ] For executors, task queue wait and execution duration are measured separately.
- [ ] Queue depth, timeout, and rejection counters exist.
- [ ] Resource creation/destruction or churn metrics exist where relevant.
- [ ] Tracking p50/p95/p99 rather than averages alone.
- [ ] Reading utilization alongside pending and wait times.
- [ ] Measuring with monotonic clocks at exact ownership boundaries.
- [ ] Timing wrappers never double-close or double-release resources.
- [ ] Using native library metrics once semantics are verified.
- [ ] Separate metrics exist for direct/mapped buffers when used.
- [ ] Labels have low, stable cardinality.
- [ ] Dashboards display capacity beside utilization.
- [ ] Alerts combine saturation, wait times, timeouts, and SLAs.
- [ ] Load tests and runbooks cover pool pressure, leaks, and downstream slowdowns.

Observing a pool requires combining utilization, acquire wait, and lease duration. Utilization shows how much capacity is occupied; acquire wait shows how long callers wait for resources; lease duration shows how long resources are held before return. For thread pools, track queue wait and execution time; for buffer pools, track counts and byte capacities; for HTTP pools, track leased, available, and pending. Histograms, timeouts, rejections, and downstream metrics separate true capacity deficits from long-held resources or saturated dependencies.
