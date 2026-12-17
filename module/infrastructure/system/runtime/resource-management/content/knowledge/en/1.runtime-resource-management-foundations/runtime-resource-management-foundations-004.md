# Throughput, Latency, Utilization, and Resource Saturation

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners study how to manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to detect bottlenecks or leaks. The four concepts—**throughput, latency, utilization, and saturation**—form the foundation for reading those metrics and deciding where a system needs optimization.

These four concepts are closely related yet describe different aspects. Throughput shows how much work the system completes. Latency shows how long each unit of work takes. Utilization shows how much of an available resource is being consumed. Saturation shows whether a resource has become a bottleneck forcing work to queue, wait, get rejected, or fail. Runtime health cannot be assessed from any single metric in isolation.

## 1. Throughput: How Much Work Does the System Complete?

**Throughput** is the amount of work a system completes per unit of time. For an HTTP service, the unit is typically requests per second (RPS). For an event-processing system, it might be messages per second; for background jobs, jobs per minute or records per second.

If a service completes 8,000 requests in 10 seconds, the average throughput over that measurement window is:

\[
X = \frac{8,000\ \text{requests}}{10\ \text{seconds}} = 800\ \text{requests/second}
\]

The symbol \(X\) is commonly used for completion throughput. Distinguish this from **arrival rate** (denoted \(\lambda\)). When a system is stable, neither losing nor shedding work over a sufficiently long interval, completion throughput roughly matches the arrival rate. When overloaded, the two diverge significantly: requests arrive faster than they can be processed, queues grow, requests time out or get rejected, while completion throughput stops increasing.

Throughput must also be paired with output quality. If a system fails fast and returns errors quickly, responses per second may look high while successful completions are low. Therefore, to measure true serving capacity, track **goodput**—the throughput of validly completed work—alongside total throughput and error rate.

A throughput number is meaningful only when you know:

- What unit of work is counted: requests, messages, transactions, or records.
- Whether the count tracks work admitted, started, or successfully completed.
- The sampling window and aggregation method: 1-minute average, 5-minute window, or instantaneous rate.
- The measurement scope: one instance, the entire cluster, a single endpoint, or the whole service.
- Whether the workload mix is uniform. A cache-hit request has a vastly different cost than a request running multiple database queries.

When comparing two versions or configurations, keep the workload equivalent. Raising RPS merely by shifting the ratio of lightweight to heavyweight requests does not prove that capacity for the same workload has improved.

## 2. Latency: How Long Does One Unit of Work Take?

**Latency** is the elapsed time from a defined starting point until a unit of work completes. For HTTP requests, a common boundary runs from when the server receives the request until it finishes sending the response. From the user's perspective, timing may start when the client sends the request and end when the client receives the full response. Different measurement boundaries yield different numbers.

End-to-end latency typically comprises several parts:

1. Queue wait time before a worker or serving resource becomes available.
2. CPU execution time and application logic processing time.
3. Time spent waiting on shared resources such as connection pools, locks, thread pools, or buffers.
4. Time spent waiting on dependent services such as databases, caches, filesystems, or external services.
5. Network transfer, serialization/deserialization, and response completion time.

Not every request traverses these steps in the exact same order; some stages may run concurrently. Even so, decomposing latency shows where delays originate instead of staring only at total time.

### Do Not Look Only at Averages

Latency distributions are usually skewed: most requests finish quickly while a small fraction wait much longer. Averages hide that slow tail. Track percentiles instead:

| Metric | Meaning |
|---|---|
| p50 | 50% of requests finish at or below this duration; represents the median of the distribution. |
| p90 | 90% of requests finish at or below this duration. |
| p95 | 95% of requests finish at or below this duration; useful for tracking the slow group. |
| p99 | 99% of requests finish at or below this duration; sensitive to long latency tails. |
| max | Slowest request in the measurement window; easily skewed by a single outlier. |

For example, p50 = 35 ms and p99 = 1,200 ms means most requests respond promptly, yet roughly 1% experience latencies around 1.2 seconds or higher. Reporting only a 60 ms average could overlook that slow tail entirely.

Percentiles must be calculated from histograms or proper distribution data. Never average per-instance p99 values to estimate cluster-wide p99; proper aggregation depends on the underlying metric type. With Prometheus histograms, percentiles can be computed from aggregated buckets:

```promql
histogram_quantile(
  0.99,
  sum by (le) (rate(http_server_request_duration_seconds_bucket[5m]))
)
```

Metric names in this example are illustrative; applications should use the exact metric names and labels emitted by their instrumentation library.

## 3. Utilization: How Much of the Resource Is Being Used?

**Utilization** is the ratio of consumed resources to the capacity allocated or permitted over a time interval. How it is calculated depends on the resource type; no single formula fits every metric.

For CPU, utilization over a measurement window can be approximated as the fraction of time the CPU is actively busy relative to total allocated CPU capacity. In containers, compare CPU usage against the container's quota or limit, not solely against the physical host's total core count.

For other resources, track both active usage and configured limits:

| Resource | Common utilization metrics | Additional signals to watch |
|---|---|---|
| JVM heap | Used heap vs. max heap; post-GC usage | Allocation rate, GC frequency and duration, old-generation trend across GC cycles |
| Off-heap/direct memory | Direct/native memory used vs. configured or container limit | Native allocations, off-heap footprint, risk of hitting container memory limit |
| Threads and thread pools | Active threads vs. max worker count | Runnable, waiting, blocked threads; task queue depth and worker wait time |
| Connection pool | Borrowed connections vs. max pool size | Idle connections, pending requests, acquisition time, and hold duration |
| File descriptors | Open descriptors vs. process limit | Open/close rate, unreleased descriptors, errors opening files/sockets |
| Sockets and network connections | Connections by state, active connection count | Lingering connections, close times, timeouts, and OS limits |
| Buffers/queues | Current items or bytes vs. capacity | Age of oldest item, queue growth rate, and dropped item count |

High utilization does not automatically signal a problem. High CPU while efficiently processing useful work may simply mean capacity is well utilized. High heap usage before GC that consistently drops after GC means something very different from heap climbing after every GC cycle. A connection pool at 90% borrowed with zero waiting requests is very different from a full pool with a growing wait queue.

Conversely, low utilization does not guarantee a healthy service. Requests may be waiting on an external service, locks, a small connection pool, or another limiting resource. Utilization must therefore be read alongside latency, throughput, and saturation signals.

## 4. Saturation: Is the Resource Limiting Work?

**Saturation** describes the degree to which a resource lacks enough capacity to meet current demand, forcing work to queue, wait, get rejected, or fail. Saturation typically manifests as queuing, wait times, and hitting limits; it is not necessarily captured by a single percentage.

Typical signs include:

- CPU: growing run queue, runnable threads waiting for CPU, container CPU throttling, or rising latency when CPU stays near its quota.
- Heap/GC: more frequent GC cycles, longer pause times, slowed allocations, out-of-memory errors, or container termination by the OS for exceeding its memory limit.
- Thread pool: all workers busy, tasks waiting long in the queue, full queue, or new tasks rejected.
- Connection pool: all connections borrowed, rising pending requests, acquisition wait exceeding thresholds, or timeouts occurring.
- File/socket: process nearing its descriptor limit, inability to create new files/sockets, growing backlog of connections, or frequent connection timeouts.
- Buffer/queue: steadily growing queue, aging messages, consumer lagging behind producer, or the system dropping data.

Distinguishing **utilization** from **saturation** is crucial. Utilization answers "how much capacity is in use?", while saturation answers "does demand exceed effective capacity and cause work to wait or be rejected?" Both can rise together, yet direct saturation signals such as queue wait or pending requests usually provide clearer diagnostics than a bare utilization percentage.

## 5. Relationships Among Throughput, Latency, and Utilization

As load increases, throughput usually rises until a resource hits its limit. Before that point, the system can complete more work with only mild latency increases. Near maximum capacity, queue wait times can surge rapidly. If load keeps growing, completion throughput may flatten or drop while latency, timeouts, and errors rise.

### Utilization Factor and Queuing

In a simple single-server queuing model, let:

- \(\lambda\): arrival rate in work items per second.
- \(\mu\): average service capacity in work items per second.
- \(\rho = \lambda / \mu\): utilization factor of the server in this model.

As \(\rho\) approaches 1, the server is nearly always busy. Even minor variance in processing time or arrival rate can build a long queue. If \(\lambda \geq \mu\) long enough, an unbounded queue grows indefinitely; the system must shed load, add capacity, or reject some work.

In an ideal M/M/1 queuing model, the average time in the system is:

\[
W = \frac{1}{\mu - \lambda}, \quad \lambda < \mu
\]

Suppose service capacity is 500 items/second. This illustrative model yields:

| Arrival rate \(\lambda\) | Utilization \(\rho\) | Modeled average time in system |
|---:|---:|---:|
| 450 items/second | 90% | 20 ms |
| 490 items/second | 98% | 100 ms |
| 495 items/second | 99% | 200 ms |

This is a theoretical single-server model assuming specific arrival and service distributions; real systems have multiple workers, varied request types, and sequential or parallel resources. Do not use this table to predict production latency directly. The takeaway is that queuing latency grows nonlinearly as load approaches service capacity.

### Little's Law: Linking Work in Progress and Latency

In a steady-state system, Little's Law states:

\[
L = \lambda W
\]

Where \(L\) is the average number of items in the system, \(\lambda\) is the steady-state throughput passing through the system, and \(W\) is the average time an item spends in the system. If a service completes 600 requests/second at an average latency of 50 ms (0.05 seconds), the average number of concurrent requests in the system is approximately:

\[
L = 600 \times 0.05 = 30\ \text{requests}
\]

This result helps when choosing concurrency limits or estimating active tasks holding workers or connections. It does not mean every pool should be set to exactly 30; requests pass through multiple stages with varying latencies and hold each resource for only part of their total duration.

## 6. Reading Metrics Together to Locate Bottlenecks

A practical approach is to inspect throughput, latency, utilization, and saturation signals over the same time window, then find the resource whose behavior matches the load shift.

| Observation | Possible interpretation | Next check |
|---|---|---|
| Throughput climbs, latency stays steady, no queue growth | System is absorbing extra load within current bounds | Continue monitoring as load grows; verify error rate and output quality |
| Throughput flattens, latency climbs, CPU near quota with throttling | CPU may be the bottleneck | Check per-container/thread CPU, profile hot paths, inspect per-request compute cost |
| Throughput flattens, CPU low, connection pool full and pending climbs | Bottleneck may be the connection pool or downstream service | Measure connection acquisition wait, hold duration, and dependency query latency |
| Latency rises alongside GC pauses or steadily rising post-GC heap | Memory pressure or long-lived object retention | Check allocation rate, generational heap usage, GC logs, and object retention paths |
| Thread count grows, many threads waiting on locks or I/O, throughput flat | Adding threads fails if threads contend on the same resource | Inspect thread dumps, thread states, lock contention, and I/O timeouts |
| Queue grows continuously despite low CPU utilization | Consumers may be limited by I/O, pools, locks, or downstream speed | Monitor queue age, consumer throughput, and per-dependency wait times |
| Error/timeout rate climbs while goodput drops | System has likely exceeded effective capacity | Check queue limits, timeouts, retries, and load-shedding behavior |

Rows in this table are diagnostic hypotheses, not automatic conclusions. For instance, high CPU might be either the cause or the effect of retries and repeated work; a full pool could stem from an undersized pool or overly long connection holds. Always correlate start times, logs, traces, and per-stage metrics before modifying configurations.

## 7. Measuring Properly in JVMs and Containers

To make these four concepts actionable in operations, instrument clear boundaries and tie metrics to the proper resource.

### Recommended Metric Groups

- **Request/workload:** arrival rate, successful completion rate, errors by type, active in-flight requests, and timeout rate.
- **Latency:** histograms for total processing time, queue wait time, connection acquisition time, and per-dependency call times; track at least p50, p95, and p99.
- **CPU/container:** CPU usage, CPU quota/limit, throttled time, allocated cores, and per-instance load.
- **Memory/JVM:** heap used/committed/max, post-GC heap, direct memory, container working set, allocation rate, GC counts, and GC pauses.
- **Thread/executor:** active threads, pool size, queue size, rejected tasks, task wait time, and thread states.
- **Pool and I/O:** active/idle/max connections, pending borrowers, connection acquisition time, open file descriptors, sockets by state, and connection creation errors.
- **Queue/buffer:** item count, capacity, enqueue/dequeue rates, oldest item age, and dropped items.

Metrics need labels sufficient for isolation—such as service, instance, endpoint, or pool name—while avoiding high-cardinality labels like request ID, user ID, or arbitrary query-parameter URLs. Per-request identifiers belong in controlled traces or logs.

### Choosing Measurement Windows and Baselines

Rates and utilization are computed over time windows; too short a window introduces noise, while too long a window masks bursts. Observe multiple granularities: short windows to spot spikes and longer windows to detect trends. Compare identical time-of-day windows, traffic profiles, and configurations when evaluating before/after changes.

In multi-instance deployments, check both aggregates and per-instance distributions. Aggregate CPU might look normal while one instance receives skewed traffic; cluster-wide p99 can hide a subset of degraded instances. Also monitor skew, unhealthy instance counts, and traffic distribution per instance.

### Setting Thresholds Based on SLOs and Observed Behavior

No single utilization threshold fits every system. 80% CPU, 80% heap, or 80% pool usage may be safe for one workload and risky for another. Base alerts on a combination of:

- Service latency and error-rate SLOs.
- Sustained utilization and proximity to hard limits.
- Saturation signals such as queue wait, pending counts, throttling, rejections, or timeouts.
- Time required to scale out capacity or recover after a burst.

A good alert indicates that user experience is impacted or approaching a limit that threatens impact, while identifying the resource involved.

## 8. Validating Capacity Through Load Testing

Load testing establishes the relationship between arrival rate, throughput, latency, and utilization under repeatable conditions. A baseline workflow includes:

1. **Define the workload:** specify read/write ratios, payload sizes, data distribution, dependency count, and cache hit ratio. Use production-representative data stripped of secrets and personal data.
2. **Measure the baseline:** run at low load to establish baseline latency, per-request cost, and utilization before significant contention occurs.
3. **Step up load:** raise request rate or concurrency incrementally; hold each step long enough for queues and GC to reach steady state.
4. **Watch the saturation point:** record when latency inflects sharply upward, throughput stops scaling proportionally, queues begin accumulating, pools hit caps, or errors appear.
5. **Run burst and soak tests:** burst tests verify absorption of short spikes; soak tests expose leaks, queue buildup, and performance degradation over time.
6. **Verify recovery:** drop load back down and observe whether the system drains queues, releases resources, and returns to baseline.

Results should plot load curves against throughput and p95/p99 latency while capturing CPU, heap, GC, threads, pools, queues, and errors. Never report just "max RPS"; state clearly whether latency and error rate still meet SLOs at that load level.

## 9. Using Metrics to Control Resources

Once the limiting resource is identified, select actions matched to the root cause:

- **Reduce per-item cost:** optimize algorithms, queries, serialization, memory access, or dependency call counts to increase effective serving capacity.
- **Set timeouts and deadlines:** bound waits at every layer; propagate deadlines so expired work stops occupying threads, connections, and buffers.
- **Limit concurrency:** permit only as much simultaneous work as CPU, pools, and dependencies can sustain, preventing one overloaded layer from dragging down the rest.
- **Use bounded queues:** set capacities and full-queue policies such as rejection, intentional dropping, or degraded fallback. Unbounded queues merely delay overload symptoms while raising memory, latency, and recovery time.
- **Apply backpressure/admission control:** pace work intake to match processing capacity; signal producers to slow down or reject early when requests cannot meet deadlines.
- **Size pools with evidence:** tune workers or connections based on hold durations, downstream capacity, and concurrency. Oversizing pools raises CPU contention, memory footprint, and database load.
- **Release resources along proper lifecycles:** close files/sockets, return connections to pools, free buffers, and drop stale references. Enforce timeouts on resources that could be held indefinitely.
- **Isolate load (bulkheads):** separate pools or concurrency limits across workload groups so a slow dependency cannot starve critical flows.
- **Scale capacity:** add replicas or resources when workloads parallelize cleanly and downstream dependencies have headroom. Autoscaling must use appropriate signals and account for startup time, warm-up, and downstream limits.

Verify every change against the same workload and metrics. If raising thread count increases throughput yet degrades p99, queue wait, or database errors, the change may simply have shifted the bottleneck elsewhere.

## 10. Real-World Example: API Slow Despite Low CPU

An API receives 800 requests/second. Goodput reaches only about 620 requests/second; p95 jumps from 120 ms to 1.4 seconds. Container CPU sits near 45%, post-GC heap is stable, and no CPU throttling appears. Over the same period, the connection pool shows 40/40 connections borrowed and pending connection requests climbing steadily.

These signals point to the connection pool or the backing database as the likely throughput limiter. Low CPU does not rule out saturation because requests may be waiting on I/O or connections. Investigate further:

1. How much of total latency is spent waiting to acquire a connection.
2. Per-request connection hold duration and query execution time distribution.
3. Slow queries, locks, or long-running transactions on the database.
4. Concurrent requests, retry counts, and timeouts at the application layer.
5. Database capacity and total connection limits across multiple application instances.

Suppose a connection is held for an average of 80 ms. With 40 connections, theoretical capacity based on hold time is roughly:

\[
\frac{40\ \text{connections}}{0.08\ \text{seconds/connection}} = 500\ \text{borrows/second}
\]

This is a rough estimate; a request might borrow multiple connections or hold a connection for only part of its execution. Still, it shows why a pool can become the bottleneck before CPU gets busy. Remediation should start by measuring and shortening hold duration, optimizing queries, and eliminating unnecessary retries, while setting timeouts and concurrency caps so queues do not grow unbounded. Expand the pool only after confirming the database has spare capacity and overall connection limits permit it.

After applying changes, re-run the same workload. A healthy outcome simultaneously shows higher goodput, lower or within-SLO p95/p99, fewer waiting requests, no rise in error rate, and remaining headroom on the database.

## 11. Dashboard Reading Workflow During an Incident

When latency or errors spike, follow this sequence:

1. Confirm when the shift started and which endpoints, instances, or user groups are affected.
2. Compare arrival rate against successful throughput to determine whether work is completing, queuing, or being rejected.
3. Check p50, p95, p99, and timeout rate; determine whether all traffic slowed down or only a tail subset.
4. Find resources with high utilization or hitting limits, then inspect direct saturation signals such as queue wait, pending counts, throttling, and rejections.
5. Use traces, logs, thread dumps, or profiling to see whether requests spend time on CPU, locks, pools, or specific dependencies.
6. Apply one hypothesis-driven change, then observe throughput, latency, errors, and resources together to confirm the cause.

Do not simply increase timeouts to make errors vanish from dashboards: longer timeouts keep threads, connections, and requests alive longer, worsening saturation. Nor should you expand queue or pool sizes before verifying which downstream layer can handle the extra load.

## 12. Key Takeaways

- **Throughput** measures work completed per unit of time; distinguish admitted, completed, and successfully completed work (goodput).
- **Latency** measures completion time; p95/p99 percentiles expose slow requests hidden by averages.
- **Utilization** measures consumption against allocated capacity; formulas and meaning vary across CPU, memory, threads, pools, files/sockets, and buffers.
- **Saturation** appears when a resource becomes the constraint, typically through queuing, wait times, throttling, rejections, or timeouts.
- As load approaches serving capacity, latency can surge sharply before throughput reaches or passes its limit.
- Read all four metric groups over the same window and correlate with traces/logs to pinpoint the real bottleneck.
- Timeouts, concurrency caps, bounded queues, backpressure, proper resource lifecycles, and evidence-based pool sizing keep runtime behavior predictable under fluctuating load.

Monitoring these four concepts aims to reveal which resource is constraining the system, understand how that constraint impacts users, and apply targeted controls before bottlenecks or leaks cascade across components.
