# Concurrency, Queue Depth, and Resource Saturation

In a database system, the number of requests being processed simultaneously, the number of requests waiting, and resource utilization indicate whether the system still has headroom to absorb load or is approaching its limits. These three metric groups must be read together: concurrency describes the amount of work currently present, queue depth indicates the unserved portion of work, and saturation reveals which resource lacks serving capacity.

This lesson belongs to the **Metrics and Goals** chapter of the **DATABASE_PERFORMANCE** module. The module develops a methodology for database performance optimization grounded in workload measurement, execution plans, statistics, and data access mechanisms; its scope covers index design, SQL tuning, identifying transaction contention, I/O bottlenecks, memory, and post-change verification. Accordingly, the metrics below are used to pinpoint where work is waiting, which resource is under pressure, and whether an optimization change improves real serving capacity.

## 1. Why Monitor All Three Metric Groups?

Suppose an application sends many queries to a database. Some queries are running on CPU, some are waiting to read data from disk, some are waiting on locks held by other transactions, and some have not yet acquired a connection from the connection pool. If you only look at CPU, you might conclude the server is idle while users are still waiting a long time due to locks or pool exhaustion.

Three questions need answers:

1. **How much work is currently in flight?** This is the perspective of concurrent requests and active sessions.
2. **How much work is waiting, and for how long?** This is the perspective of queues at the application, connection pool, database, or storage device.
3. **Which resource is nearing exhaustion of its serving capacity?** This is the perspective of CPU, memory, I/O, connection count, locks, and configuration limits.

A system can have low CPU utilization yet still be saturated at the connection pool or stalled by locks. Conversely, CPU can spike briefly while queues still drain rapidly. Therefore, never rely on a single resource utilization percentage to draw conclusions about performance.

## 2. Understanding Each Concept Accurately

### 2.1. Concurrency

Concurrency is the number of units of work present in the system at the same point in time. Depending on the measurement point, that unit may be an HTTP request, a worker task, an executing query, an open transaction, or an active database session.

These concepts are related yet distinct:

- **Open connections** indicate how many connections have been established. A connection may be idle, running a query, or holding a transaction open.
- **Active sessions** indicate sessions currently executing work or in a wait state recorded by the DBMS.
- **Executing queries** represent SQL work currently being processed. A session can execute many queries over time, though it normally does not execute multiple statements concurrently on the same transaction thread.
- **Open transactions** can outlive the execution time of a single SQL statement. Long-running transactions can hold locks or data row versions, increasing contention and cleanup overhead.

Therefore, never treat total open connections as a direct proxy for concurrent queries. When analyzing, explicitly state which layer requests are counted at and which states qualify as active.

### 2.2. Queue Depth

A queue is the set of work that has arrived but has not yet been allocated a resource or served. Queues can form at multiple layers:

- Application requests waiting for a worker thread.
- Requests waiting to acquire a connection from the connection pool.
- Queries or transactions waiting on locks.
- Database processes waiting for CPU, I/O, or an internal resource.
- Read/write requests waiting for the storage device to finish.

Queue depth is the number of waiting items at the moment of measurement. An instantaneous snapshot can fluctuate wildly; also observe the average, high percentiles, wait time, and age of the oldest waiting request. A short queue that persists continuously can still elevate latency. A long queue during a brief burst can drain quickly if the system retains sufficient headroom.

Not every wait state shows up as a queue with a neat, single counter. For instance, the number of lock-waiting sessions reflects contention; wait time grouped by event category helps explain the root cause even when there is no single unified queue depth metric.

### 2.3. Resource Saturation

Saturation occurs when demand for a resource approaches or exceeds its serving capacity. When no headroom remains, new work must wait, get rejected, or time out.

Common resources and limits to monitor include:

| Resource or Limit | Observable Signs | Common Consequences |
|---|---|---|
| CPU | Sustained high CPU busy, rising run queue, high CPU processing time | Queries and background tasks compete for compute time |
| Memory | Memory pressure, page faults, swapping, or shrinking buffer cache | Slower data reads, extra physical I/O, or risk of OS process termination |
| Storage | Rising read/write latency, I/O queue depth, and I/O wait time | Queries scanning large datasets or writing heavily are prolonged |
| Connections | Pool exhausts available connections, rising count of requests waiting for a connection | Application waits before queries even reach the database |
| Locks and transactions | Rising lock wait time, long transactions, deadlocks, or timeouts | Queries are blocked even when CPU and disk are not heavily utilized |
| Internal limits | Worker queues, task limits, or session limits reaching thresholds | Work is not accepted or gets queued |

Utilization and saturation are two different concepts. Utilization describes the share of capacity currently in use; saturation reflects unmet demand and queuing pressure. CPU can be at 80% utilization with no meaningful queue, while a connection pool can be completely saturated even when CPU is only at 30%.

## 3. Relationship Between Load, Processing Time, and Concurrency

Little's Law relates the amount of work inside a system to arrival rate and residence time:

\[
L = \lambda \times W
\]

Where:

- `L` is the average number of items of work in the system.
- `λ` is the rate at which work enters the system, typically measured in requests per second.
- `W` is the average time a unit of work spends in the system, measured in seconds.

If considering only the queued portion, the same relationship applies:

\[
L_q = \lambda \times W_q
\]

Where `Lq` is the average number of waiting items and `Wq` is the average wait time. Use the exact same measurement scope and time units; never combine an HTTP-layer request rate with a database-only wait time without accounting for the ratio of requests that actually hit the database.

**Example:** a system processes an average of 10 queries per second. If each query spends an average of 0.2 seconds within the measured scope, the average number of queries inside that scope is:

\[
L = 10 \times 0.2 = 2 \text{ queries}
\]

If duration rises to 1.5 seconds while the arrival rate remains 10 queries per second, the average number of queries in the system rises to 15. Incoming load has not changed, yet longer residence time causes concurrency to increase. If these queries continue holding connections, locks, or memory, they can reduce capacity available for new queries.

Little's Law describes an average relationship in a steady-state system; it does not diagnose why duration increased and does not replace percentile measurements. When arrival rate exceeds serving capacity over a sustained period, queues tend to grow unbounded and steady-state assumptions no longer hold.

### 3.1. Arrival Rate and Serving Capacity

Let `λ` be the arrival rate of work and `μ` be the maximum serving capacity within the same scope. As long as arrival load stays below serving capacity, the system can clear incoming work. As load approaches maximum capacity, headroom shrinks and small fluctuations in processing time can cause queues to surge sharply.

If `λ ≥ μ` persists, the system cannot keep up with incoming work. Queues grow, latency climbs, or the system must reject/shed load. In practice, `μ` is not a fixed constant: it depends on query types, data volume, cache state, transaction size, contention levels, and resource configuration.

Therefore, operational goals should not aim to keep every resource at 100% utilization. Sufficient headroom is required to absorb traffic spikes and query variance. Appropriate headroom must be determined through load testing and real-world system observation.

## 4. Metric Set to Collect

To diagnose root causes, combine metrics covering incoming load, latency, queues, and resources. Specific metric names depend on the DBMS and monitoring platform, yet the underlying measurements should be equivalent.

| Category | Metrics to Monitor | Question to Answer |
|---|---|---|
| Incoming Load | Requests/queries per second, transactions per second | Is incoming load rising or falling? |
| Concurrency | Running queries, active sessions, open transactions | How much work is occupying resources? |
| Queues | Queue depth, requests waiting for connections, lock-waiting sessions, I/O queue | At which layer is work waiting? |
| Duration | Wait time, execution time, p50/p95/p99 latency | How slow are users or queries experiencing responses? |
| Resources | CPU, memory, cache, IOPS, storage throughput and latency | Which resource is approaching its limit? |
| Outcomes | Timeouts, connection errors, deadlocks, canceled queries | Is the system rejecting or failing to complete work? |

Collect data over the same time intervals and break it down by workload, query type, endpoint, user group, or server where appropriate. System-wide aggregates can mask a heavy query or a contending transaction group.

### 4.1. Measuring Duration by Percentiles

Averages are useful for load-law calculations, yet can hide a small group of very slow requests. Observe at least p50, p95, and p99:

- **p50** describes the experience of requests in the middle of the distribution.
- **p95** indicates the threshold at or above which the slowest 5% of requests fall.
- **p99** helps expose the very slow tail, often linked to contention, anomalous queries, or resource volatility.

For example, a p50 of 40 ms paired with a p99 of 4 seconds indicates most requests are fast while a small subset faces severe delays. In that case, analyze the corresponding queries, wait states, and workloads rather than looking only at average latency.

### 4.2. Measuring Queues by Both Count and Time

Queue depth answers how many items of work are waiting; wait time answers how long work must wait. These two values complement each other. A queue of 5 requests where the oldest request has already waited 20 seconds may be far more alarming than a queue of 20 requests that drains in a few milliseconds.

For connection pools, record active connections, available connections, waiting requests, connection acquisition wait time, and timeout counts. For locks, record blocked sessions, blocking duration, lock-holding sessions, and involved transaction types. For storage, examine I/O latency alongside queue depth and throughput rather than drawing conclusions from IOPS alone.

## 5. How to Read Metric Combinations

There is no single utilization threshold that fits every system. Look for time-correlated patterns across incoming load, queues, latency, and resources.

| Observation | Possible Interpretation | Next Verification Step |
|---|---|---|
| Concurrency rises, latency rises, queue rises | Serving capacity cannot keep up with load or processing time increased | Identify whether the queue is at the pool, locks, CPU, or I/O |
| Sustained high CPU, rising run queue, many active queries | CPU contention or compute-heavy queries | Inspect execution plans, joins, sorts, expressions, and high-frequency queries |
| Low CPU yet high I/O waits and read/write latency | Bottleneck likely lies in storage or data access patterns | Check physical reads, writes, cache hit ratio, scan sizes, and device latency |
| Pool exhausted, requests waiting for connections, DB not busy | Pool limit, connections held too long, or transactions not closed promptly | Measure connection hold duration, inspect transaction lifecycle and slow queries |
| Many sessions waiting on locks, long transaction durations | Write contention or unfavorable resource acquisition order | Find long lock-holding transactions, queries updating the same rows, and deadlocks |
| p99 latency rises while p50 remains stable | A small subset of queries or load windows is causing slowdowns | Group by SQL statement, parameters, tables, servers, and time of day |
| Queues grow despite low average utilization | Possible local limits, uneven load partitioning, or lock waits | Inspect per node, pool, shard, worker, and wait event type |

The interpretations in this table are hypotheses to investigate, not automatic conclusions. Confirm them with execution plans, query statistics, wait events, logs, and resource data from the exact same timeframe.

## 6. Example: Full Pool While Storage Is Saturated

A service has a connection pool capped at 40 connections. During peak hours, the dashboard records:

- 36 connections are in use and 4 available connections drop near zero.
- 22 requests are waiting to acquire a connection.
- Read operation p95 latency increases from 120 ms to 2.4 seconds.
- Many queries are waiting on data reads; storage read latency rises and the device consistently has an I/O queue.
- Database server CPU is only moderate.

Looking only at CPU, someone might think the server has spare capacity and raise the pool size to 80. However, the data shows queries are holding connections for a long time because they are waiting on reads. Increasing connection count would push even more concurrent queries onto the same storage device, worsening I/O contention, prolonging connection hold times, and making queues even larger.

A sound remediation process is:

1. Identify the SQL statements accounting for the most read time and inspect their execution plans.
2. Check rows examined versus rows returned, filter predicates, indexes, and whether queries scan excessive data.
3. Adjust queries or indexes based on plans and statistics; consider pagination, result limits, or reducing repeated accesses if aligned with business requirements.
4. Re-run the exact same workload scenario, keeping data and comparison conditions identical.
5. Cross-reference p95/p99 latency, concurrent query count, I/O wait time, queue depth, and requests waiting on the connection pool.

Only consider resizing the pool after understanding the database's serving capacity and connection hold times. A pool must be large enough to utilize resources effectively without generating concurrency beyond what the system can handle.

## 7. Setting Goals and Alert Thresholds

Goals must be tied to user experience and business requirements. No universal figure such as CPU under 70%, pool under 80%, or queue always at 0 applies to every database.

When setting goals, define:

1. **Expected load level:** normal request rates, peak hours, traffic bursts, and data growth rate.
2. **Latency targets:** p95/p99 for critical operations, connection acquisition wait time, and lock wait time.
3. **Acceptable error limits:** timeouts, errors, deadlocks, and rejected requests.
4. **Headroom margin:** remaining capacity when the system is running at forecasted peak load.
5. **Sustained duration:** a brief spike may not warrant paging in the same way a queue growing continuously for several minutes does.

You can start with provisional targets and calibrate them using real production load data. Illustrative example: a service sets a goal for read query p95 under 300 ms at expected peak load, zero connection acquisition timeouts during load testing, and non-growing queues during steady state. This is purely a hypothetical target; real systems must select thresholds based on SLOs, query profiles, and infrastructure capacity.

A useful alert typically combines multiple conditions: growing queues, wait time exceeding target, rising p95 latency, and persistence over a sufficient duration. Alerting on a single raw metric can trigger false alarms—for example, a brief CPU spike that does not increase latency or queues.

## 8. Measurement and Verification Process During Optimization

To verify whether a change improves performance, compare before and after under equivalent conditions.

1. **Select a representative workload.** Document query types, read/write ratio, data size, parameter distribution, and concurrency level.
2. **Establish a baseline.** Measure throughput, concurrency, queue depth and wait time, p50/p95/p99, CPU, memory, I/O, connections, and locks.
3. **Ramp load in a controlled manner.** Test from low load to target load, then step up gradually to locate where queues and latency start rising sharply.
4. **Pinpoint where work waits.** Correlate time-series data to determine whether work waits on the connection pool, locks, CPU, I/O, or another limit.
5. **Make a single deliberate change.** For instance, fix an execution plan, add an appropriate index, or shorten transaction duration. Record the hypothesis and expected impact.
6. **Re-run the same scenario.** Keep data, cache state, client count, duration, and arrival rate equivalent; log any environmental differences.
7. **Evaluate both performance and cost.** Check throughput, p95/p99, queues, wait times, resources, index footprint, and write overhead.
8. **Verify peak load and endurance.** A change might look good for a few minutes yet cause memory growth, cache bloat, or index maintenance overhead over longer runs.

Never treat lower CPU or fewer connections as a success if throughput drops or user-facing latency rises. A good outcome must improve the chosen targets while preserving data correctness and operational boundaries.

## 9. Common Pitfalls

- **Equating connections with concurrent queries:** many connections may sit idle; few connections can still be held open long by transactions.
- **Looking only at averages:** p95/p99 and maximum wait times can expose hidden problems.
- **Measuring only one layer:** the application may wait on the pool while the database shows few active queries.
- **Looking only at utilization:** resources may not appear heavily utilized while a local limit or lock forces work to wait.
- **Increasing pool size to fix everything:** more connections can increase CPU, I/O, memory, and lock contention.
- **Relying on single point-in-time snapshots:** observe trends, sustained durations, and correlations across metrics.
- **Comparing two non-equivalent load tests:** differences in data, cache, arrival rate, or client counts can skew results.
- **Setting arbitrary alert thresholds:** thresholds must reflect SLOs, measured capacity, and the real impact of queuing.

## 10. Self-Check Exercises

### Exercise 1: Calculating Average In-Flight Queries

A workload processes 25 queries per second. The average time a query spends within the measured scope is 0.4 seconds. Estimate the average number of queries in the system using Little's Law.

**Hint:** multiply the query rate by residence time, making sure to keep units in seconds.

**Answer:** `L = 25 × 0.4 = 10`. There is an average of about 10 queries inside the measured scope. This is not necessarily the number of open connection sessions.

### Exercise 2: Identifying the Layer Causing Waits

An application reports rising response times. Active connections hit the pool limit and requests waiting for a connection increase. Meanwhile, database CPU is low and running query counts are not high.

**Question:** what should you check before increasing the pool size?

**Suggested answer:** measure connection hold duration, find slow queries or transactions, verify whether connections are returned promptly after processing, and determine whether requests are waiting at the application or database layer. Only then assess whether the database has capacity to accept additional concurrent queries.

### Exercise 3: Distinguishing Utilization and Saturation

Average CPU is only 45%, yet I/O queues are growing and read query p99 latency surges sharply.

**Question:** why can you not conclude the system still has plenty of capacity based on CPU alone?

**Suggested answer:** CPU is not the only resource. Queries may be waiting on storage; examine read/write latency, throughput, I/O queue depth, physical data read volume, and execution plans.

### Dashboard Reading Checklist

- [ ] Clearly identified the layer and unit of the concurrency metric.
- [ ] Distinguished open connections, active sessions, running queries, and open transactions.
- [ ] Measured queue depth alongside wait time or request age.
- [ ] Reviewed p50, p95, and p99 alongside average values.
- [ ] Correlated arrival load with throughput and saturated resources.
- [ ] Inspected CPU, I/O, lock, and connection pool wait states.
- [ ] Compared before/after optimization results on an equivalent workload.

When engineering teams read workload volume, wait locations, and resource saturation together, they can pinpoint bottlenecks with evidence. This forms the basis for selecting changes to SQL, indexes, transactions, pool configuration, or infrastructure resources, and then verifying that the system serves higher load while keeping latency and error rates within target goals.
