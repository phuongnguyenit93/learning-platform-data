# Managing Resource Costs by Throughput and Latency Objectives

Effective database operations require balancing completed work, user wait times, and the resources consumed to produce those results. Increasing concurrent queries can boost throughput up to a point, yet once CPU, memory, I/O, locks, or connections reach their limits, queues lengthen and p95/p99 latency climbs rapidly. Conversely, capping concurrency too low keeps latency steady while wasting system capacity. Managing resource costs must therefore rely on actual workload measurements and agreed service objectives.

In the **Performance Operations** chapter of the **DATABASE_PERFORMANCE** module, this lesson covers managing resource costs around throughput and latency targets. The **DATABASE_PERFORMANCE** module builds a methodology for optimizing database performance based on load measurement, execution plans, statistics, and data access mechanics—covering index design, SQL tuning, transaction contention detection, I/O and memory bottlenecks, and post-change verification. Operational decisions must tie CPU, memory, I/O, storage, connection, and query plan metrics directly to throughput, latency, stability, and cost per unit of completed work.

## 1. Three Quantities That Must Be Managed Together

### 1.1. Throughput and Goodput

Throughput is the volume of work processed per unit of time, for example:

- Transactions completed per second (TPS).
- Queries completed per second (QPS).
- Rows ingested or updated per second.
- Events processed per minute.
- Reports generated per hour.

Distinguish throughput from goodput. Goodput counts only valid, business-useful completed work. If a system accepts 1,000 requests/second while 300 time out, 200 are duplicate retries, and only 500 succeed, raw throughput hides true capacity.

When comparing configurations, record successful transactions, errors, timeouts, retries, and canceled work. Never treat higher accepted request rate as an improvement if completed transactions did not rise.

### 1.2. Latency and Latency Targets

Latency is the time from when a request starts until a result is returned. For database systems, separate its components:

- Wait time in the application queue.
- Wait time to acquire a connection.
- Wait time for locks or resources.
- SQL execution time.
- Result reading and transmission time.
- Commit and log write time.

Measure percentiles rather than averages alone:

- p50 reflects the typical experience.
- p95 reflects a substantial slow subset.
- p99 reveals tail latency and rare outliers that can still cause major impact.

A system with 50 ms average latency yet an 8-second p99 can still violate service targets. Slow requests often hold connections, transactions, and resources longer, driving up latency for subsequent requests.

### 1.3. Resource Cost

Resource cost is the system capacity required to complete work. For databases, track at least:

- CPU time and core utilization.
- Memory for buffers/caches, sorts/hashes, connections, and processes.
- Logical reads, physical reads, and bytes read/written.
- WAL/redo/transaction logs generated.
- Storage IOPS, throughput, and latency.
- Network bytes and round trips.
- Connections, workers, locks, and transaction hold time.
- Table, index, temporary storage, and backup sizes.

No single metric fully captures cost. Low CPU can coincide with high lock waits; a high buffer cache hit ratio can mask heavy temp I/O; high throughput can be achieved by pushing concurrency until p99 becomes unacceptable.

## 2. Define SLOs Before Optimizing

An SLO (Service Level Objective) defines the service target over a time window. For example, an order read API might target:

- p95 under 200 ms.
- p99 under 700 ms.
- Error rate under 0.1%.
- Minimum throughput of 800 requests/second at defined load.

A reporting job can have a different SLO:

- Complete within 20 minutes.
- Do not push OLTP transaction p95 over threshold.
- Stay within an agreed CPU or I/O budget.
- Produce complete, reconcilable results.

SLOs must specify request scope, load conditions, test dataset, measurement interval, and percentile calculation method. Never compare two benchmark runs if one ran warm-cache and the other cold-cache, or if tenant counts, data sizes, and concurrency differed.

A useful target pairs latency with throughput. Targeting low latency alone can over-throttle concurrency; targeting high throughput alone can inflate queues and p99 beyond limits.

## 3. Understanding the Relationship Among Concurrency, Processing Time, and Throughput

Concurrency is the number of tasks actively executing or waiting on resources simultaneously. Raising concurrency can hide I/O wait times and improve CPU utilization. Beyond a saturation point, however, tasks contend with each other and throughput stops scaling proportionally.

Little's Law describes the steady-state relationship:

~~~text
Items in the system (L)
    = average arrival or completion rate (λ)
      × average time spent in the system (W)
~~~

For example, if the system completes 400 requests/second and each request spends 0.1 seconds in the system on average, average concurrent requests are roughly 40.

If processing time climbs to 0.5 seconds while throughput stays at 400 requests/second, average concurrent requests can surge to roughly 200. This explains why a slow query quickly exhausts pools and queues even when incoming traffic has not changed.

Little's Law is a relationship of averages and does not replace p95/p99 or burst analysis. Use it as a sanity check, then measure actual latency distributions and queue depths.

## 4. Utilization, Saturation, and Queueing

Distinguish three concepts:

- **Utilization:** the percentage of resource capacity currently busy.
- **Saturation:** the degree to which work queues waiting for insufficient resources.
- **Errors:** work that fails or is rejected.

High CPU utilization is not necessarily a problem if throughput scales and latency stays within SLO. Conversely, average utilization may look modest while a specific resource like a connection pool, disk queue, or lock manager is saturated.

As a resource nears its limit, wait times typically grow non-linearly. A system running smoothly at 60% load can experience sharp p99 spikes in the 90–100% zone depending on workload traits and parallelism.

Monitor concurrently:

- Resource utilization.
- Queue depth and queue wait times.
- Completed throughput.
- p50/p95/p99 latency.
- Timeouts, errors, and retries.
- Recovery time after bursts.

The operational goal is maintaining enough headroom to absorb variance and prevent runaway queue growth.

## 5. Budgeting Resources per Unit of Work

Instead of merely stating the database uses 70% CPU, calculate resources per unit of completed work. Useful metrics include:

~~~text
CPU cost per transaction =
    total CPU time / successful transactions

Read cost per transaction =
    total bytes read or logical reads / successful transactions

Write cost per transaction =
    total bytes written or WAL/redo bytes / successful transactions

Retry amplification =
    total executions / initial business requests
~~~

Hypothetical example: over 10 minutes, the database consumes 120 CPU-seconds and completes 60,000 transactions. CPU cost is 2 ms per successful transaction. If after a change CPU time rises to 180 seconds while transactions rise only to 63,000, CPU cost jumps to roughly 2.86 ms/transaction. Throughput rose slightly, yet resource efficiency dropped.

Calculations must share the same time window and transaction definition. If one request issues three SQL statements, specify whether the budget is per business request or per statement.

## 6. Building a Multi-Resource Cost Model

A workload consumes multiple distinct resources. You can represent a resource profile as a vector:

~~~text
Resource profile =
    (CPU time,
     memory peak,
     logical reads,
     physical bytes,
     write/WAL bytes,
     network bytes,
     connection hold time)
~~~

Do not directly add quantities with different units into one number without a well-defined conversion basis. Instead, set budgets or thresholds for each resource and identify which resource constrains throughput.

Example:

| Resource | Tracking Unit | Operational Question |
|---|---|---|
| CPU | CPU-seconds/1,000 transactions | Which SQL or expressions consume CPU? |
| Memory | Peak MB, grants, spills | Are sort/hash operations exceeding budget? |
| Read I/O | MB or pages/1,000 transactions | Are there repeated scans or cache misses? |
| Write I/O | MB, IOPS, WAL bytes | Are logging or index maintenance expensive? |
| Storage latency | ms p95/p99 | Are queues or storage devices saturated? |
| Connections | Active, pending, hold time | Are connections held too long? |
| Network | Bytes and round trips | Are too many rows transferred or tiny commands chatty? |

A workload can hit sequential resource limits. For example, a query scanning excessive data increases I/O; large result sets strain the network; large sorts trigger temp I/O; long duration keeps connections checked out and queues the application.

## 7. Classifying Workloads Before Allocating Resources

Not every query shares the same requirements. Classify into groups:

- **Critical OLTP:** short reads/writes needing low latency and high reliability.
- **Interactive dashboards:** broader reads expecting sub-second to few-second responses.
- **Batch import/export:** high throughput, schedulable and chunkable.
- **Historical reporting:** large scans and aggregations, generally less sensitive to sub-second latency.
- **Maintenance:** vacuum, index rebuilds, backups, statistics, and admin tasks.
- **Background workers:** queue consumers, event processors, and sync jobs.

Each group needs its own concurrency budget, timeouts, priority, and schedule. A backfill job must never monopolize I/O and connections to the point where payments or orders miss SLOs.

Separation can use connection pools, workload groups, resource governors, queues, or replicas depending on the engine. Always measure aggregate database resources and cross-group interference.

## 8. Attributing Costs to Queries and Services

Aggregate metrics show the system is busy without revealing which workload drives the load. Tie resources to query fingerprints, application names, tenants, or services.

Collect:

- Query fingerprints or normalized SQL.
- Execution counts.
- Total and mean execution time.
- CPU time if exposed by the DBMS.
- Logical/physical reads.
- Rows returned and rows processed.
- Temp reads/writes or spills.
- Wait events and lock waits.
- Application/service name.
- Call frequency and representative parameter cohorts.

Avoid storing raw sensitive literals or attaching user IDs as ultra-high-cardinality metric labels. Use fingerprints for aggregate stats and controlled traces/logs for inspecting specific requests.

### 8.1. PostgreSQL Example with pg_stat_statements

If `pg_stat_statements` is enabled and permissions allow, view top time-consuming SQL statements:

~~~sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    shared_blks_read,
    shared_blks_hit,
    temp_blks_read,
    temp_blks_written,
    left(query, 160) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

Fields and units vary by version. Summary views typically accumulate since the last reset; note reset timestamps and compare equivalent intervals. High `total_exec_time` can come from a fast query called very frequently; high `mean_exec_time` points to individually slow queries. Examine calls, totals, and trace-level percentiles together.

Never optimize solely based on `total_exec_time`. Weigh successful requests, business criticality, tail latency, and other resources.

## 9. Evidence-Based Bottleneck Identification

A diagnostic workflow locates which resource limits throughput:

**CPU-bound:** high CPU, growing runnable queue, high query CPU time. Inspect expressions, row counts, joins, aggregations, parallelism, and query plans.

**I/O-bound:** high storage latency or queues, rising physical reads/writes, queries waiting on I/O. Inspect scan volume, indexes, cache working sets, temp I/O, and log flushes.

**Lock-bound:** rising lock waits and blocking chains, possibly with low CPU. Inspect lock-holding transactions, update ordering, and transaction scope.

**Memory-bound:** memory grant waits, spills, swapping, or cache pressure. Inspect sorts/hashes, row widths, cardinality estimates, concurrency, and configuration.

**Connection-bound:** active pool at limit, rising pending waiters, high acquire latency. Inspect hold times, leaks, transactions, and aggregate pools across all instances.

**Network-bound:** high result transfer time or round-trip overhead. Inspect rows returned, fetch size, chatty queries, payloads, and network latency.

A single anomalous metric is only a clue. Combine timing, query fingerprints, execution plans, and traces to prove the root cause.

## 10. Finding Optimal Concurrency Through Testing

Adding workers or connections raises throughput until a resource saturates. Beyond that point, throughput plateaus while latency and queues keep climbing.

Run load tests across several concurrency levels, such as 1, 4, 8, 16, 32, and 64 workers depending on the system. At each level, record:

- Goodput or successful transactions/second.
- p50/p95/p99 latency.
- CPU, memory, I/O, and network.
- Active/pending connections.
- Lock waits, deadlocks, and timeouts.
- Retry rate.
- Temp I/O and transaction logs.
- Recovery time once load stops.

Pick concurrency near the high-throughput knee where latency stays within SLO and headroom remains. Never assume highest concurrency is best.

Use representative workloads: matching parameter distributions, read/write ratios, data sizes, cache state, and transaction mixes. Test both short bursts and sustained load, as systems may survive bursts while failing under steady load.

## 11. Managing Headroom and Capacity Planning

Headroom is spare capacity to absorb peaks, growth, and partial failures. No single headroom percentage fits every database; base it on load volatility, scaling lead time, recovery targets, and criticality.

Capacity planning should track:

- Daily/weekly/seasonal peak throughput.
- Row count and index size growth.
- CPU, memory, and I/O growth rates.
- WAL/redo growth rate and log capacity.
- Growth in tenants, service instances, and background jobs.
- Growing query sizes or reporting scopes.
- Time required to scale storage/compute.
- Impact when a replica or node is unavailable.

A database averaging 40% CPU that hits 95% daily peaks may lack sufficient headroom. Evaluate peak windows and p95/p99, not just 24-hour averages.

Capacity forecasts need explicit assumptions. If throughput grows 20% monthly, you cannot assume CPU or storage also grows exactly 20% if query mixes, caching, and indexes shift. Periodically recalibrate forecasts against real measurements.

## 12. Scaling: Vertical, Horizontal, and Database Limits

**Vertical scaling** increases CPU, RAM, or storage capacity on a single node. It can be straightforward and lets workloads leverage faster hardware, though bounded by hardware ceilings, cost, and upgrade downtime.

**Read scaling** adds replicas to distribute read workloads. Account for replication lag, consistency, failover, and query routing. Replicas do not solve write bottlenecks on the primary.

**Partitioning/sharding** splits data or workloads to expand capacity, at the expense of query complexity, distributed transactions, operations, and data rebalancing.

**Caching/precomputation** avoids repeated work, adding freshness lag, storage, and invalidation complexity.

Before scaling infrastructure, identify the bottleneck. If a query reads excessive rows due to a missing index or bad cardinality estimate, adding CPU merely lets the query waste work faster. If lock contention is the culprit, adding RAM will not resolve the contention.

## 13. Reducing Query Cost Before Adding Resources

SQL and data access improvements often yield more durable cost reductions:

- Filter early with sargable predicates.
- Select only needed columns.
- Use indexes aligned with filters, joins, and ordering.
- Eliminate N+1 queries and chatty round trips.
- Batch appropriate write operations.
- Reduce unnecessary fan-out before aggregations.
- Use keyset pagination instead of large `OFFSET` where appropriate.
- Leverage partition pruning for partitioned tables.
- Refresh statistics when data distributions shift.
- Compare actual rows against estimated rows.
- Reduce spills by narrowing rows/counts and tuning memory carefully.

Every added index brings storage and write overhead. Every cache brings refresh and invalidation overhead. Every precomputation adds update cost. Evaluate total workload impact rather than tuning one query in isolation.

## 14. Memory Budgets and Memory Grants

Database memory serves multiple roles: buffer cache, connections/sessions, sorts/hashes, plan caches, and internal operations. Granting too little causes spills; granting too much per query risks RAM exhaustion as concurrency grows.

Monitor:

- Memory grants requested, granted, and used if exposed by the engine.
- Sort/hash spills and temp bytes.
- Buffer cache hits alongside physical reads.
- OS swapping/page faults.
- Memory pressure and grant waits.
- Concurrent running queries/workers.
- Peak memory by workload.

Never raise global work memory just because one query spills. First inspect estimated rows, actual rows, row widths, number of sort/hash operators, and concurrent query counts. Shrinking intermediate results often cuts both RAM and I/O.

## 15. I/O and Storage Budgets

I/O must be evaluated by both bytes transferred and completion time. Two databases reading 1 TB can perform vastly differently depending on storage throughput, IOPS, queue depth, caches, and access patterns.

Distinguish:

- Sequential reads/writes vs. random reads/writes.
- Data I/O vs. temporary I/O.
- Transaction log/WAL/redo flushes.
- Checkpoints and background maintenance.
- I/O latency p50/p95/p99.
- Queue depth and throughput.
- Cache hits and working set.

A query with high logical reads and low physical reads still burns CPU and memory bandwidth. A query with few data reads that spills heavily generates massive temp I/O. A write workload can be throttled by log flush latency even while data files have spare capacity.

Never look at IOPS alone. Measure bytes, latency, and queues per volume type, comparing against SLOs and workload access patterns.

## 16. Managing Write and Transaction Log Costs

INSERT/UPDATE/DELETE operations incur costs beyond the SQL statement itself:

- Updating indexes.
- Checking constraints and foreign keys.
- Firing triggers.
- Writing WAL/redo/transaction logs.
- Syncing logs per durability policy.
- Replicating changes to standbys.
- Subsequent VACUUM or maintenance.

Many indexes on a table speed up SELECTs while increasing CPU, I/O, and log volume per write. Batching cuts round trips, yet overly large batches swell logs, prolong locks, and make rollbacks costly.

Measure write amplification: bytes written to storage or logs relative to business data modified. If updating a small business row triggers many page/index/log writes, review indexes, fillfactor, update patterns, and data design.

Never disable durability or constraints just to boost benchmarks if production requires those guarantees. Benchmarks must preserve commit, replication, and integrity semantics.

## 17. Limiting Concurrency and Admission Control

Admission control governs how much work may start at once. Near saturation, rejecting or delaying lower-priority work protects latency for critical workloads.

Mechanisms include:

- Application-level semaphores capping concurrent queries.
- Connection pools capping active connections.
- Bounded queues capping waiting requests.
- Workload groups allocating CPU/memory or priorities.
- Rate limits per service/tenant.
- Bulkheads isolating resources across workloads.
- Load shedding dropping low-priority work under overload.

Queues must never be unbounded. Long queues pin requests, threads, and memory; once the system recovers, queued requests can stampede the database in a secondary peak. Propagate timeouts and deadlines across layers.

## 18. Retries Multiply Resource Costs

Retries may be necessary for transient errors, yet uncontrolled retries multiply executions per business request.

Track:

~~~text
Retry amplification =
    actual executions / initial business requests
~~~

If a request executes 1.4 times on average, the system consumes 40% more work than initial request volume. During outages, this ratio can climb rapidly.

Retries require:

- Separating transient from permanent errors.
- Capping retry attempts and total elapsed time.
- Exponential backoff with jitter.
- Request- or service-level retry budgets.
- Idempotency for retryable operations.
- Circuit breakers and load shedding when dependencies overload.

Never retry constraint violations, syntax errors, or invalid data. When a timeout occurs after sending `COMMIT`, commit outcome may be uncertain; reconcile using an idempotency key or business state before retrying.

## 19. Setting Budgets by Workload Class

A practical operational model assigns explicit budgets per group:

| Workload Group | Concurrency | Latency | Resource Budget | Policy |
|---|---|---|---|---|
| Critical transactions | Bounded stable cap | Strict p95/p99 | Priority CPU/connections | Prevent batch contention |
| Dashboards | Bounded per user | Few seconds | Read I/O and memory | Cache or precompute |
| Batch imports | Bounded workers | By job deadline | Write I/O and logs | Chunked, safe retries |
| Historical reports | Low or scheduled | Can be longer | Heavy scans/CPU | Replicas or analytical store |
| Maintenance | Windowed | Progress-paced | Controlled I/O and CPU | Monitor OLTP impact |

Budgets do not have to start as hard limits. Begin with observability targets, then enforce concurrency limits and admission control once load behavior is understood. Where a DBMS offers resource governors/workload management, test exact version semantics and side effects.

## 20. Benchmarking Across Multiple Load Levels

Benchmarking at a single concurrency level misses the saturation knee. Test:

1. **Low-load baseline:** measure uncontended latency and resource cost.
2. **Step-up load:** measure throughput, p95/p99, and queues at each concurrency step.
3. **Target load:** run representative workload mixes at expected production scale.
4. **Peak/burst:** simulate sudden traffic spikes.
5. **Sustained load:** hold load long enough to expose checkpoints, vacuuming, cache evictions, and log pressure.
6. **Soak test:** detect connection leaks, memory growth, and queue drift.
7. **Recovery test:** drop load or stop generators and measure how long queues and latency take to normalize.

Hold datasets, query mixes, parameters, cache state, indexes, and transaction configs constant across comparisons. Warm up before recording measurements, and state clearly whether warm-up time is included.

Use open-loop generators when simulating request arrival rates independent of latency. Use closed-loop generators when simulating a fixed number of concurrent clients. Each produces different behaviors; pick the model closest to production and avoid coordinated omission that understates tail latency.

## 21. Example: Throughput Rises While Latency and Cost Worsen

Suppose an order read/write API is benchmarked at three concurrency levels:

| Concurrency | Goodput | p95 latency | CPU | CPU ms/transaction |
|---:|---:|---:|---:|---:|
| 16 | 600 TPS | 90 ms | 45% | 1.2 |
| 32 | 900 TPS | 160 ms | 72% | 1.6 |
| 64 | 940 TPS | 850 ms | 96% | 2.7 |

At concurrency 64, goodput increases only about 4.4% over 32, yet p95 jumps more than 5x and CPU cost per transaction rises sharply. The system is nearing CPU saturation; queues and latency escalate quickly.

If the target is p95 under 250 ms, concurrency 32 is far more suitable. Optimize queries or reduce CPU cost to raise goodput within the SLO rather than pushing concurrency higher.

These numbers are hypothetical to illustrate how to read results. In practice, also track p99, errors, lock waits, I/O, memory, retries, and concurrent workloads.

## 22. Resource Cost Management Workflow

An actionable workflow:

1. **Define units of work:** requests, transactions, queries, batches, or completed events.
2. **Define SLOs:** throughput, p95/p99, error rates, and load conditions.
3. **Measure baselines:** CPU, memory, I/O, logs, network, connections, and storage.
4. **Attribute costs:** query fingerprints, services, tenants, and workload classes.
5. **Find bottlenecks:** CPU, memory, I/O, locks, connections, or network.
6. **Measure the concurrency curve:** locate where throughput plateaus and latency climbs sharply.
7. **Set budgets:** resource cost per unit of work and headroom.
8. **Tune queries first:** SQL, indexes, statistics, row widths, and round trips.
9. **Bound load:** pools, queues, workers, rate limits, and workload priorities.
10. **Evaluate scaling:** vertical, replicas, partitioning, caching, or precomputation matched to the bottleneck.
11. **Re-benchmark:** same data, query mix, caches, and transaction semantics.
12. **Monitor production:** alert on SLOs, queues, retries, resource saturation, and cost per transaction.
13. **Update capacity forecasts:** adjust budgets using observed growth and seasonality.

Every change requires an explicit hypothesis: which resource will drop, which throughput or latency metric will improve, and which side effects must be watched.

## 23. Common Mistakes

- **Optimizing throughput while ignoring p95/p99.** The system may process more work while users wait far longer.
- **Watching only average CPU.** Pools, disks, or lock managers can saturate while CPU looks low.
- **Uncapped pools or workers.** Excessive concurrency drives up queues and contention.
- **Equating request rate with goodput.** Timeouts and retries inflate request rate while useful work stagnates.
- **Tracking costs only at the database level.** Attribute costs down to queries, services, and workloads.
- **Summing metrics with mismatched units arbitrarily.** CPU, bytes, and memory need separate budgets or grounded conversions.
- **Benchmarking only on tiny datasets or warm caches.** Unrepresentative of production.
- **Ignoring write amplification.** Indexes and logs can heavily inflate write costs.
- **Scaling before locating the bottleneck.** Adding CPU does not fix lock contention or SQL reading too many rows.
- **Leaving zero headroom.** Peaks or node failures push the system past SLOs.
- **Running batches at the same priority as OLTP.** Reports or backfills starve OLTP of I/O and connections.
- **Not measuring recovery time.** Backlogged queues continue loading the DB after the initial incident ends.

## 24. Throughput, Latency, and Resource Cost Checklist

- [ ] Defined goodput and units of completed work.
- [ ] Set SLOs for throughput, p95/p99, and error rates.
- [ ] Measured queue times, connection waits, SQL time, and transaction durations.
- [ ] Monitored CPU, memory, read/write I/O, logs, network, and storage.
- [ ] Calculated resource cost per successful transaction or request.
- [ ] Tracked retry amplification and canceled requests.
- [ ] Attributed costs to query fingerprints, services, and workloads.
- [ ] Distinguished utilization from saturation and queueing.
- [ ] Measured concurrency curves and saturation knees.
- [ ] Set connection, worker, queue, and resource budgets by workload class.
- [ ] Reserved headroom for peaks, autoscaling, and partial failures.
- [ ] Matched scaling options to actual bottlenecks.
- [ ] Checked SQL, indexes, statistics, spills, and write amplification.
- [ ] Benchmarked with representative data, caches, and query mixes.
- [ ] Verified p95/p99, goodput, and costs after adjustments.
- [ ] Tracked recovery time and capacity trends.

## 25. Principles to Remember

Managing resource costs around throughput and latency objectives means balancing processing capacity, wait times, and resources spent per unit of completed work. Raising concurrency increases goodput up to a limit; once resources saturate, queues and p95/p99 climb rapidly while throughput barely budges. CPU, memory, I/O, logs, network, connections, and locks must be observed together.

Define SLOs first, measure goodput instead of raw request rates, attribute costs to queries and workloads, pinpoint bottlenecks with execution plans and wait metrics, and choose suitable concurrency and headroom. Tune SQL and access paths before scaling hardware; use admission control, bounded queues, and budgeted retries to protect the system. After every adjustment, benchmark on representative workloads and confirm throughput, p95/p99, error rates, and resource cost per transaction.
