# CPU Time, Wait Time, and Elapsed Time

When an SQL statement runs slowly, looking only at execution duration tells you how long users had to wait, yet fails to explain why. The statement might consume heavy CPU processing data, wait on disk reads or transaction locks, or finish quickly inside the database while losing time in transit back to the application. Three quantities—**CPU time**, **wait time**, and **elapsed time**—help separate those situations.

The goal of measuring them is to determine which time component dominates latency, correlate it with the execution plan and system load, and then verify changes using the exact same measurement method. Do not optimize a single number in isolation while ignoring user-facing latency, throughput, and the resource consumption of the overall workload.

## 1. Distinguishing the Three Time Types

### Elapsed Time

Elapsed time, often called *wall-clock time*, is the actual time that passes between two measurement points:

```text
elapsed_time = end_time - start_time
```

This is the metric closest to answering "how long did a request take?" However, the result depends on where the two measurement points are placed.

- **On the application side:** duration may include waiting for a connection from the connection pool, sending the request over the network, server-side execution, streaming result rows back, and processing results in the application.
- **On the database side:** duration usually starts when the server receives or begins processing the statement and ends when the statement finishes according to the DBMS's measurement scope. It may exclude connection pool wait time in the application or application-side result processing after receipt.

Therefore, when comparing two reports, confirm they measure the same scope. A statement with low server-side `elapsed time` can still produce high user-facing latency if the application waits on the connection pool, encounters slow networking, or fetches a large result set.

### CPU Time

CPU time is the total time the processor spends actively executing code for the measured work. At the operating system level, CPU metrics are commonly split into user-space execution (*user time*) and kernel-space execution (*system time*). Tools across different DBMS engines may define and collect metrics at different levels, so read the exact definition of the reported field.

CPU time reflects computational cost, not how long a user waits. A query can consume substantial CPU by scanning and filtering many rows, joining large datasets, sorting, evaluating complex expressions, or performing excessive loop iterations in the execution plan.

For parallel queries, CPU time is typically the sum of CPU used across all workers. Consequently, CPU time can exceed elapsed time. For example, four workers running concurrently for about one second may consume nearly four cumulative CPU seconds. This is not a measurement bug; it is the aggregated CPU cost across multiple cores. The ratio of CPU time to elapsed time should only be used as a rough estimate of parallelism when both metrics share the same scope and calculation basis.

### Wait Time

Wait time is the duration a task cannot proceed because it is waiting for a resource or event. While waiting, the task normally does not use CPU to advance its own work. Common wait categories include:

| Wait Category | Common Causes | Investigation Direction |
|---|---|---|
| Data I/O | Reading data or index pages, reading temporary data | Read counts, storage latency, cache, data size, and query plan |
| Transaction locks (lock) | Another transaction holds a required lock | Lock-holding session, transaction duration, update ordering, and contention level |
| Latches or mutexes | Threads contending on internal in-memory structures | Concurrency level, hot spots, and access patterns |
| Log writes or commit | Waiting for transaction log flush to durable storage | Log write latency, commit frequency, and write load |
| Memory and temporary storage | Insufficient memory for sort/hash, spilling to temp space | Sort/hash size, intermediate row count, spill, and memory configuration |
| Network or client consumption | Waiting to send data or waiting for the caller to consume results | Result set size, network speed, and how the application reads rows |
| CPU scheduling or parallel sync | Runnable thread awaiting CPU allocation, or waiting on other workers | Host-wide CPU usage, run queue, and parallelism configuration |

Specific wait event names depend on the DBMS and version. Examine the event category alongside its context; you cannot draw conclusions from an isolated event name alone.

**Not all wait times can simply be summed directly with elapsed time.** If multiple workers wait concurrently, cumulative wait time can exceed actual wall-clock time. Some tools capture only a subset of wait types; some intervals may overlap. Therefore, the formula `elapsed = CPU + wait` is only an intuitive model for a sequential task with non-overlapping intervals, not an exact identity across all DBMSs.

### How the Three Quantities Appear in a Request Lifecycle

A request typically alternates between running on CPU and waiting on resources. If measured from the application, the scope can also include steps before and after database execution:

```mermaid
flowchart TD
    A[Application sends request] --> B[Wait for connection and network transfer]
    B --> C[Database receives statement]
    C --> D[Execute on CPU]
    D --> E{Resource needed?}
    E -->|Yes| F[Wait for I/O, lock, log, or sync]
    F --> D
    E -->|No| G[Finish statement and return results]
    G --> H[Application receives and processes results]
```

This diagram illustrates stages that may occur; it does not imply every request goes through every type of wait. A simple query may run almost entirely on CPU, whereas another query may alternate many times between CPU and I/O.

## 2. Measuring the Right Scope at the Right Time

Before reading metrics, clearly define four things:

1. **Measurement target:** a single statement execution, a transaction, a session, a query group, or the entire server.
2. **Time boundaries:** measured from when the application sends the request, when the server receives the statement, or when an operator starts inside an execution plan.
3. **Sampling interval:** a single execution or statistics over a workload window. Cumulative counters must be differenced between two points in time to determine the delta generated during that window.
4. **Workload conditions:** query parameters, concurrent connections, cache state, data volume, and configuration must be sufficiently comparable.

For cumulative statistics—such as total CPU or total execution time since server start or stats reset—never read the raw current value as if it were the cost of a single query just executed. Take snapshots before and after the measurement interval and compute the difference. Record reset timestamps and avoid resetting shared production statistics solely for an ad-hoc test.

### Using Query-Level Metrics

In PostgreSQL, `EXPLAIN ANALYZE` reports actual execution times and row counts at each node of the execution plan. You can combine it with `BUFFERS` to inspect buffer activity:

```sql
EXPLAIN (ANALYZE, BUFFERS, WAL, SETTINGS)
SELECT customer_id, COUNT(*)
FROM orders
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
GROUP BY customer_id;
```

Key sections to inspect:

- `Planning Time` is the planning duration; `Execution Time` is the execution duration as measured by PostgreSQL. These two numbers distinguish planning overhead from statement execution cost.
- `actual time`, `actual rows`, and `loops` show actual duration, rows produced, and how many times a node executed. When `loops` is high, a node that looks cheap per iteration can still incur massive total cost due to repetition.
- `Rows Removed by Filter` shows how many rows were discarded after being read or processed at that node. A high count may suggest filter predicates were not applied early enough or the plan processes excessive unnecessary data.
- `Buffers: shared hit` indicates pages found in shared buffers; `shared read` indicates pages read into shared buffers. A `shared read` does not necessarily equate to a physical disk read, as the operating system may satisfy the read from the OS page cache.
- I/O timing appears only when appropriate I/O timing tracking is enabled. Verify configuration and version before concluding that missing numbers mean zero I/O.

`EXPLAIN ANALYZE` actually executes the statement. When analyzing write statements, use a test environment or a controlled transaction workflow. `ROLLBACK` does not undo all side effects outside transaction boundaries, such as certain sequence advances or calls to external systems.

### Using Aggregated Statistics and Wait States

If `pg_stat_statements` is installed and enabled, you can identify the statement patterns contributing the most total execution time:

```sql
SELECT queryid,
       calls,
       total_exec_time,
       mean_exec_time,
       rows
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 10;
```

`total_exec_time` helps locate query groups with high aggregate cost; `mean_exec_time` shows average duration per call. Look at both: a fast query called hundreds of thousands of times can consume more total resources than a slow query executed rarely. These statistics are aggregated per normalized query pattern over the stats window and do not directly provide p95 or p99 percentiles.

To inspect active queries and current wait events, PostgreSQL provides `pg_stat_activity`:

```sql
SELECT pid,
       wait_event_type,
       wait_event,
       state,
       clock_timestamp() - query_start AS elapsed,
       LEFT(query, 120) AS query_sample
FROM pg_stat_activity
WHERE state = 'active'
ORDER BY query_start;
```

`wait_event_type` and `wait_event` show what event a backend is waiting on at the moment of observation. A null value typically means the backend was not recorded as waiting at the sampling instant; it may be running on CPU or in another state. This is a point-in-time snapshot, not a complete history of the statement's entire run. To understand wait distributions over time, take periodic samples or use appropriate profiling/statistics tools.

In other DBMSs, tool names differ while the principles remain the same:

| DBMS | Common Metric Sources | Information to Cross-Reference |
|---|---|---|
| MySQL | Performance Schema, statement and wait event summary tables, `EXPLAIN ANALYZE` in supported versions | Statement duration, rows examined/returned, wait times, sorts, and temporary tables |
| SQL Server | `SET STATISTICS TIME ON`, `SET STATISTICS IO ON`, Query Store, and wait statistics | CPU time, elapsed time, logical reads, execution plans, and wait categories |
| Oracle Database | Statement statistics in `V$SQL`, session/event views, and appropriate SQL tracing tools | CPU time, elapsed time, execution counts, I/O, and wait events |

Column names, access privileges, and collection capabilities depend on version, configuration, and account permissions. Check the documentation for your exact version before building permanent monitoring queries.

## 3. Reading CPU, Wait, and Elapsed Time Together

No universal CPU or wait threshold applies to every database. Compare against your own workload baseline, expected load, and latency goals. The table below guides the next investigative step:

| Symptom | Initial Interpretation | What to Check |
|---|---|---|
| High elapsed, high CPU, low wait | Query may be compute-bound or processing too many rows | Execution plan, actual rows, loop counts, joins, sorts, expressions, and parallelism |
| High elapsed, low CPU, high wait | Query spends most of its time waiting on resources | Categorize wait events; check I/O, locks, log, memory, network, or synchronization |
| High CPU and cumulative CPU time exceeds elapsed | Multiple parallel workers may be active | Worker count, host-wide CPU usage, parallel efficiency, and impact on other queries |
| High application-side duration yet low server elapsed | Slowdown likely lies outside statement execution | Connection pool, network, result transmission/reading time, and application processing |
| Low average yet high p95/p99 | A small group of requests is slow, often hidden by the mean | Outlier queries, specific parameters, locks, traffic spikes, and connection queues |

### When CPU Dominates

If CPU time accounts for most of a sequential query's duration, check whether the plan processes more rows than necessary. Common signs include large table scans, nested loops with excessive iterations, sorts or hashes over huge datasets, inaccurate cardinality estimates, and per-row function evaluations.

Improvement paths may include creating or adjusting indexes to match filter predicates and access order, rewriting conditions so the engine can use indexes, reducing the columns and rows read, or adjusting join methods. Do not add an index solely because CPU is high: confirm via the execution plan and measure write overhead, storage footprint, and impact on other queries.

### When Wait Time Dominates

If CPU is low yet elapsed time is high, break down wait time by event. Prolonged I/O waits can stem from queries reading too many pages, an undersized or mismatched cache, or storage latency. Lock waits usually require finding the blocking session, the contending statement, and transactions holding locks too long. Log waits may relate to write volume or log storage latency. Network or client-side waits appear when result sets are large or the application consumes rows too slowly.

Do not address every wait by scaling up hardware. For example, adding memory will not resolve a transaction holding locks for seconds; adding an index will not fix a connection pool queue; increasing worker threads can saturate CPU and slow down other workloads. Identify the specific event and its driver before changing configuration.

## 4. Example Analysis of a Slow Query

Suppose an API call yields the following illustrative metrics:

| Metric | Value |
|---|---:|
| Time from application send to complete receipt of results | 2.3 seconds |
| Database-side elapsed time | 1.9 seconds |
| Statement CPU time | 0.32 seconds |
| Recorded I/O wait time | 0.95 seconds |
| Recorded lock wait time | 0.40 seconds |

These numbers suggest the statement is not primarily dominated by CPU computation. I/O and locks account for a substantial portion of recorded waits. The 0.4-second gap between application duration and server-side duration also indicates a need to inspect the connection pool, network, and application result consumption. Never assume you can add recorded wait times together to deduce the exact remainder of elapsed time without confirming how the tool aggregates waits and whether wait intervals overlap.

A sound investigation workflow is:

1. Read the execution plan to identify which nodes read many pages, process many rows, or loop repeatedly. Compare `BUFFERS` and actual row counts against optimizer estimates.
2. Inspect I/O wait events to determine whether the query is waiting on data reads, temporary file reads, or another I/O operation. Check storage latency and concurrent I/O load during the same window.
3. Identify the lock-holding session and blocked statement. Check when the blocking transaction started, whether it holds the transaction open while waiting on application logic, and whether the update scope can be shortened.
4. Measure connection acquisition time and full result-reading duration separately in the application to explain the off-server gap.
5. Form a testable hypothesis, change one factor, and re-run with identical parameters and load conditions.

If the plan reveals excessive data scanning, test a suitable index or reduce the dataset processed. If lock waits are the primary cause, prioritize reducing lock hold time, shortening transactions, or ordering updates consistently to minimize contention. After each change, verify both write overhead and related queries to ensure the optimization did not simply shift the bottleneck elsewhere.

## 5. Building Performance Goals from Metrics

Goals should reflect user experience and system serving capacity. Track the following metrics per workload group:

| Metric | Question to Answer |
|---|---|
| Elapsed time p50, p95, p99 | How long do most requests and slow-tail requests take? |
| Throughput (requests or transactions per second) | How much work does the system serve at the committed load level? |
| CPU time per call or transaction | Is the CPU cost per unit of work growing over time? |
| Wait time by event category | Which resource is limiting processing speed? |
| Logical reads, physical reads, and temp data | How much data does the query traverse, and does it spill to temporary storage? |
| Lock waits and deadlocks | Is transaction contention affecting latency and stability? |
| Host-level CPU, memory, IOPS, and storage latency | Does the system still have headroom as load grows or peaks? |

Avoid setting a single blanket number like "every query must be under 100 ms" without classifying workloads. Single-record lookups, aggregate reports, and background jobs have distinct characteristics. Define SLOs by business journey—for instance, p95 of a lookup operation below an agreed limit at peak load, while maintaining target throughput and error rates.

When optimizing, monitor latency and resource cost together. A change that makes one query faster while increasing total CPU, raising lock contention, or lowering another workload's throughput can make the overall system less stable. The objective is to improve workload outcomes under realistic load conditions.

## 6. Measurement and Post-Adjustment Verification Process

1. **Choose the workload and measurement boundaries.** Specify the statement or transaction, representative parameters, where elapsed time is measured, and p95/p99 or throughput targets.
2. **Capture a baseline.** Collect metrics over a window representative of both normal and peak load. Record cache state, concurrent connections, software versions, configuration, and measurement timestamps.
3. **Locate top cost contributors.** Examine both queries with high total execution time and queries with high per-call latency. Distinguish averages from percentiles and outliers.
4. **Combine plans, waits, and host resources.** Use execution plans to understand SQL work; use wait events to identify awaited resources; cross-reference CPU, memory, I/O, logs, network, and locks within the same interval.
5. **Form hypotheses and make controlled changes.** Tie every change to a measurable signal, such as reducing rows read or shortening lock hold time. Avoid changing multiple settings simultaneously, which makes causal attribution impossible.
6. **Re-measure under equivalent conditions.** Use identical parameters, data, concurrency, and measurement methods. Compare p50/p95/p99, throughput, CPU per transaction, wait events, I/O, and error rates.
7. **Check system-wide impact.** Run related workloads and monitor long enough to catch changes in write load, index size, lock contention, queues, and resource utilization.

A credible optimization result must include before-and-after numbers, documented test conditions, and an explanation of why the change produced the observed outcome. If average time drops yet p99 rises, or a single query gets faster in isolation yet throughput drops under multi-user load, investigate further before declaring the change a success.

## 7. Common Pitfalls

- **Looking only at elapsed time:** you know the query is slow, yet not whether CPU, I/O, or locks caused it.
- **Looking only at host-wide CPU:** machine-level CPU does not reveal how much CPU a specific statement consumed; conversely, cumulative CPU time for a parallel query can exceed elapsed time.
- **Summing all wait times and subtracting from elapsed:** wait intervals may overlap or be summed across multiple workers.
- **Using averages instead of percentiles:** a small number of very slow requests can ruin user experience even while the mean stays low.
- **Reading cumulative counters as single-run metrics:** always verify the unit, scope, and time interval of a counter.
- **Comparing two runs under different conditions:** cache state, parameters, data volume, connection counts, and background load can alter outcomes.
- **Optimizing one statement without checking the workload:** a new index may speed up reads while making writes costlier and increasing resource contention.
- **Running `EXPLAIN ANALYZE` on write statements without controlling side effects:** the command actually executes the analyzed statement and can modify real data.

## 8. Checklist When Reading a Performance Report

- [ ] Verified whether elapsed time is measured at the application or database server.
- [ ] Confirmed CPU time and wait time belong to the same statement, session, or interval under analysis.
- [ ] Checked tool units, cumulative counters, and wait time calculation methods.
- [ ] Examined p50, p95, p99, and throughput rather than averages alone.
- [ ] Cross-referenced execution plans with actual row counts, loop counts, and I/O activity.
- [ ] Categorized wait events and identified the associated resources or sessions.
- [ ] Verified the change's impact on other queries, transactions, and workloads.
- [ ] Re-measured under equivalent conditions and recorded before/after results.

When all three time dimensions are measured within the same scope and interpreted in the context of realistic load, they provide the basis for distinguishing queries that are CPU-bound, resource-blocked, or slowed outside the database server. From there, engineering teams can pick the right point to investigate and verify improvements with repeatable data.
