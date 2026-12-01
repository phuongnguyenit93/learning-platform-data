# Distinguishing Slow Queries, System Overload, and Resource Wait Time

In database operations, a slow response can stem from different root causes. A single SQL statement may have a poor execution plan; the entire system may receive more work than its processing capacity; or a query may spend most of its time waiting on locks, disk, connections, or a shared resource. These three situations can produce the exact same symptom on the application side, yet they require completely different remedies.

Within the scope of **DATABASE_PERFORMANCE**, the goal is to practice database performance optimization grounded in load measurement, execution plans, statistics, and data access mechanics. Therefore, the first step is not adding an index or scaling up the server. The first step is to scope the problem accurately, measure what is happening, and gather evidence for a root-cause hypothesis.

## 1. Three Concepts to Distinguish

### Slow Queries

A slow query is a situation where a single SQL statement or a small group of SQL statements takes longer than expected while the rest of the system may still operate normally. The cause usually lies in the query itself, its data access method, or its execution plan:

- The query reads too many rows or too many data pages.
- Filter predicates do not leverage an appropriate index.
- Joins, sorts, or aggregations process large datasets.
- Statistics do not reflect current data distribution, causing the optimizer to pick a suboptimal plan.
- The SQL statement is invoked repeatedly too many times, even if each individual execution is not very long.

The key indicator is that slowness is concentrated in a few query patterns. Other queries maintain latency close to baseline.

### System Overload

System overload occurs when total concurrent workload exceeds the current serving capacity of the database or an infrastructure component. Each individual query may be reasonable, yet many queries compete simultaneously for CPU, memory, I/O, connections, or scheduling capacity.

Common symptoms:

- Many different query types slow down together during a time window.
- Traffic, active sessions, or transaction rates surge.
- CPU remains high, work queues grow, or the OS continuously context-switches processes.
- Memory comes under pressure, triggering temp space reads/writes or swapping.
- Throughput stops scaling with incoming requests; as load rises, latency climbs rapidly.

Overload is a workload-versus-capacity issue. Optimizing one SQL statement can reduce load, but does not always solve primary causes such as traffic spikes, excessive connection counts, or hardware resource caps.

### Resource Wait Time

Resource wait time is the duration a query or transaction cannot proceed because it is waiting for a required condition or resource. While waiting, the query may consume little CPU, yet response time still rises.

Common wait categories:

- **Transaction lock wait:** another session holds a lock on the row or table the current transaction needs to access.
- **I/O wait:** the database needs to read or write data, but the storage device has not responded yet.
- **Connection wait:** the application must wait for an available connection from the connection pool, or the database is near its session limit.
- **Memory or temporary space wait:** sort, hash join, or aggregate operations need more memory; when insufficient, the system may have to spill to temporary storage.
- **Internal synchronization wait:** multiple processes need the same internal structure or resource, causing contention.

Resource waiting describes what the query is waiting on. It does not automatically identify the root cause. For example, I/O wait may result from slow storage, a query reading too much data, or a concurrent load burst generating more I/O than the subsystem can handle.

| Phenomenon | Typical Scope | Evidence to Look For | Initial Investigation Direction |
|---|---|---|---|
| A few slow queries | A SQL pattern or a business flow | Time by query fingerprint, actual rows, execution plan | Filter predicates, indexes, joins, statistics |
| Many queries slow together | Whole system or a resource group | Throughput, concurrency, CPU, memory, I/O, queues | Overall load, serving capacity, connection limits |
| Queries with high wait time | A session, transaction, or session group | Wait event type, wait duration, resource-holding sessions | Locks, I/O, connection pool, memory, synchronization |

All three situations can occur simultaneously. A query reading excessive data can drive up I/O across the whole system; high load can increase lock wait time; or a transaction holding a lock for a long time can cause many other queries to pile up. Hence, find the dominant cause rather than forcing every incident under a single label.

## 2. Measure Latency and Load Before Concluding

A single response-time number is not enough to diagnose an issue. Define the measurement scope, time window, load level, and baseline so comparisons are valid.

### Latency and Percentiles

Latency indicates how long a request takes to complete. When evaluating queries or database-backed APIs, track at minimum:

- **p50:** half of executions complete at or below this value.
- **p95:** 95% of executions complete at or below this value.
- **p99:** reflects the slowest group of requests and helps detect abnormal slowdowns.
- **Call count and throughput:** indicates how often a query is called and how much work the system completes per unit of time.

Average time can hide a small group of extremely slow queries. For instance, most requests complete in 20 ms, yet a few taking several seconds can severely degrade the experience for a subset of users. Therefore, examine percentiles alongside sample counts and traffic volume.

### Load and Resource Utilization

Record metrics along the same timeline as latency:

- Total sessions, active sessions, and waiting sessions.
- Database server CPU and storage server CPU.
- Available memory, memory used by the database, memory pressure, and swap activity.
- IOPS, read/write throughput, storage device latency, and I/O queue depth.
- Buffer cache reads versus storage reads, if exposed by the DBMS.
- Transaction count, commit/rollback rates, and query generation rate.
- Long-open transactions, held locks, and lock wait time.
- Writes to temporary memory or temp files from sorts/hashes, if applicable.

Do not interpret a single metric in isolation. 90% CPU can signal saturation, or it can be normal utilization during a brief batch window if latency and queues remain stable. Conversely, low CPU does not prove the database is healthy: queries may be blocked on locks or storage.

### Baseline and Context

A baseline is normal operating behavior under comparable conditions. When recording an anomaly, capture:

1. Incident start and end timestamps.
2. Traffic rate and concurrent sessions during that interval.
3. Queries with high total time consumption or sharp latency spikes.
4. CPU, memory, I/O, lock, and connection metrics.
5. Changes near the incident time: application release, SQL changes, data growth, configuration, scheduled jobs, or new deployments.

Compare the same time of day, workload mix, and data conditions whenever possible. Comparing a peak business hour against an off-peak hour easily leads to false conclusions.

## 3. Process for Scoping the Problem

### Step 1: Confirm the User-Facing Symptom

Clarify what is slow: a screen, an action, an API, or every feature sharing the database. Determine whether response time is measured from the application side or only execution time inside the database.

Application-side time may include waiting for a connection, network transfer, application-tier processing, and database execution. If you look only at SQL duration, you may miss the application waiting on the connection pool. If you look only at API duration, you may confuse application processing time with query time.

### Step 2: Determine Whether One Query or Many Queries Are Affected

Group equivalent SQL statements by query fingerprint, ignoring varying parameter values. Look for patterns with high total time consumption, abnormal jumps in mean or percentile latency, sudden spikes in call counts, or large row read volumes.

Distinguish two cases:

- A query with high per-execution duration: inspect the execution plan and the data the query reads.
- A query with low per-execution duration called tens of thousands of times: total cost can be huge due to call frequency, round-trips, or row-by-row fetching patterns in the application.

Do not rank solely by average duration. A query taking 5 ms called one million times can consume more resources than a 2-second query called once.

### Step 3: Correlate with Resources and Wait Events

Overlay query timing onto CPU, I/O, memory, connection, and lock wait charts. Look for temporal alignment:

- Multiple queries rise in latency together, CPU is saturated, and queues grow: leans toward CPU overload or rising workload.
- Multiple queries slow together while I/O latency and disk queues climb: leans toward a storage bottleneck or excessive read/write volume.
- Queries are slow while CPU is low, with lock wait events: investigate transactions holding locks.
- API is slow, SQL duration is low, while connection acquisition wait is high: investigate connection pool and connection limits.
- Only one SQL pattern is slow while load and other queries remain steady: prioritize analyzing that SQL statement and execution plan.

### Step 4: Inspect a Specific Session and Transaction

When waiting signals appear, identify the waiting session, wait type, involved resource, and which session holds that resource. For lock waits, locate the blocking transaction, its start time, associated SQL statements, and why it has not finished.

Do not assume the waiting session is the culprit. The waiting session is usually the victim of another session holding the lock. Killing the waiting session may only remove the symptom temporarily without resolving the blocking transaction.

### Step 5: Read the Execution Plan if Evidence Points to the Query

Use the execution plan to inspect how the DBMS accesses data, join order, sort method, and row estimates. Compare estimated rows against actual rows if the tool supports it.

Questions to answer:

- Is a large table being sequentially scanned when the filter condition selects very few rows?
- Does the chosen index match the filter predicates and sort order?
- Does a join produce far more intermediate rows than expected?
- Does a sort/hash step consume heavy memory or spill to temporary storage?
- Do row estimates diverge heavily from actual rows?
- Does a query read the same data repeatedly due to nested loops or repeated calls?

Execution plans must be read alongside data statistics and load conditions at measurement time. A plan that performs well on a small dataset can become expensive as data grows.

## 4. Identifying Resource Wait Categories

### Waiting on CPU

If queries are active, consuming high CPU, and the system has many runnable tasks, CPU may be the bottleneck. Causes include heavy computational expressions, joins on large datasets, sorting, aggregation, or excessive query concurrency.

How to check:

- Inspect per-process and host CPU over the same interval as the latency spike.
- Locate SQL patterns consuming high total CPU time.
- Check input row counts to joins, sorts, and aggregates in the plan.
- Compare throughput against CPU usage: when CPU climbs while throughput flattens or drops, the system may be nearing saturation.

Remedies may include reducing processed data, fixing joins or filter predicates, cutting call counts, capping concurrency, or provisioning more compute once real load exceeds design capacity.

### Waiting on I/O

I/O waits occur when the database needs to read or write data pages and storage operations have not completed. Distinguish heavy I/O caused by queries from high latency of the storage device itself.

How to check:

- Inspect read/write latency, IOPS, throughput, and device queue depth.
- Compare pages read by the query against rows returned.
- Check cache hit ratio or buffer/cache read metrics provided by the DBMS.
- Look for queries scanning large tables, reading unnecessary columns, or repeating identical reads.
- Check background jobs such as backups, batch imports, vacuum, checkpoints, or concurrent reports, depending on the DBMS.

If a query reads millions of rows to return a few, review filter predicates, indexes, and data fetching logic. If I/O volume is reasonable yet devices show high latency or deep queues, investigate the storage layer and I/O-competing jobs.

### Waiting on Locks and Transaction Contention

Locks maintain consistency when multiple transactions read and write data concurrently. However, transactions holding locks too long or multiple transactions updating the same data region can block other sessions.

Common scenarios:

- A transaction stays open for a long time without committing or rolling back.
- The application performs network calls or waits on user input while keeping a transaction open.
- Many transactions update the same row, summary balance, or status record.
- Transactions access multiple tables in inconsistent orders, raising deadlock risk.
- A wide-ranging update statement holds many locks for an extended duration.

How to investigate:

1. Identify the waiting session and the lock type being awaited.
2. Find the blocking session and when its transaction started.
3. Review the SQL statements executed, affected row scope, and commit status.
4. Check why the transaction holds locks so long: slow queries, application logic inside the transaction, or large update volume.
5. Inspect deadlock logs and resource acquisition order if available.

Improvements typically include shortening transaction duration, wrapping transactions strictly around necessary reads/writes, batching updates appropriately, standardizing resource access order, and redesigning write hotspots. Simply raising timeouts usually prolongs waiting without reducing contention.

### Waiting on Connections

An application can be slow before a SQL statement is even sent to the database. If every connection in the pool is busy, new requests must wait for a connection to be returned.

Measure connection acquisition time, connection hold time, and SQL execution time separately. Check pool size, pools per application instance, running instance count, and database connection limits. Arbitrarily enlarging the pool can spike concurrent sessions, putting heavier pressure on CPU, memory, or locks.

### Waiting on Memory and Temporary Space

Sorts, hash joins, hash aggregates, and certain other operators require working memory. When memory is insufficient, the DBMS may write intermediate data to temporary disk. Signals include rising temp reads/writes, high sort/hash duration, and temporary I/O appearing while queries run.

Inspect the execution plan, intermediate row counts, data sizes, and memory limits applied per query or session. Increasing memory can help in some cases, but if too many concurrent queries each claim large allocations, total memory consumption can exceed server limits.

## 5. Reading Query Statistics and Execution Plans

Query statistics help answer where the system spends time. Look at call count, total time, and data read volume. A query with low average duration still matters if called at very high frequency.

The example below uses PostgreSQL to illustrate finding query patterns with high total execution time. Column names and telemetry capabilities may vary by version or DBMS:

```sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    shared_blks_read,
    shared_blks_hit,
    temp_blks_read,
    temp_blks_written
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 10;
```

Results must be interpreted in context:

- High `calls` indicates the SQL pattern is invoked frequently.
- High `total_exec_time` indicates the SQL pattern consumes substantial cumulative time.
- High `mean_exec_time` suggests each individual execution is relatively slow.
- High `shared_blks_read` indicates many blocks had to be loaded into shared buffers; this metric alone does not confirm all data was physically read from storage devices.
- High `temp_blks_read` and `temp_blks_written` may suggest intermediate operations spilling to temporary storage.

Counters can be reset and may accumulate over a time window different from the incident window. Therefore, record sampling timestamps, accumulation intervals, and statistics reset history before comparing.

To inspect active sessions and wait events, PostgreSQL provides data from `pg_stat_activity`:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS elapsed
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY query_start;
```

This is a point-in-time snapshot of sessions. Take multiple samples over time to distinguish a brief wait from a prolonged wait state. When investigating locks, join waiting session info with blocking session info using the DBMS's appropriate mechanism.

Once a notable SQL statement is identified, inspect its execution plan. In PostgreSQL, an example for a read query:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
```

`EXPLAIN` shows the chosen plan; `ANALYZE` executes the query and records actual metrics; `BUFFERS` shows buffer access activity. Because `ANALYZE` actually runs the query, consider generated load and use it only on safe read queries in an appropriate environment. Syntax and output details vary across DBMSs.

When reading the output, focus on:

- **Actual rows vs. estimated rows:** large discrepancies can cause the optimizer to choose the wrong join order or access method.
- **Loop counts (loops):** a node may run many times inside a nested loop; per-iteration cost is small, but total cost is large.
- **Seq scan vs. index scan:** sequential scan is not always bad. For small tables or queries reading most of a table, sequential scan can be cheaper than using an index.
- **Buffer hit/read:** helps identify how much data was served from memory versus read from storage.
- **Sort, hash, and temporary I/O:** inspect intermediate data size, allocated memory, and disk spills.
- **Join order and join conditions:** verify whether large datasets are narrowed down before being combined.

Do not pick an index just because you see a sequential scan node. Evaluate selected row counts, selectivity, table size, index maintenance cost, and write queries. A new index can improve reads while increasing storage footprint and insert/update/delete overhead.

## 6. Diagnostic Guidance Table

| Observed Signal | Priority Hypothesis | Confirming Evidence | Actions to Try |
|---|---|---|---|
| One query fingerprint has rising p95, other queries steady | Suboptimal query or execution plan | Actual rows, buffers, loops, timing by SQL pattern | Optimize SQL, check statistics and indexes |
| One query has low mean but high total time | Excessive call frequency | Calls and total execution time | Reduce repeated calls, consolidate queries, paginate or batch properly |
| Many queries slow together, high CPU, flat throughput | CPU saturation or excessive concurrency | CPU, runnable queue, active sessions, CPU-heavy SQL patterns | Cut unnecessary work, cap concurrency, optimize dominant queries |
| Many queries slow simultaneously, I/O latency rises | Storage bottleneck or excessive read/write load | IOPS, queues, read/write latency, block reads | Reduce data read/written, check I/O-competing jobs, evaluate storage |
| A group of sessions has prolonged lock waits | Transaction contention | Blocking session, transaction age, lock graph or wait events | Shorten transactions, reduce write hotspots, standardize update order |
| API slow yet SQL runs fast | Connection pool wait or out-of-DB processing | Pool wait, connection usage, network and app timing | Tune connection lifecycle and call flow |
| Temp I/O rises alongside sort/hash queries | Working memory pressure or oversized intermediate sets | Sort/hash plan, temp blocks, intermediate row counts | Shrink intermediate data, review joins/sorts and memory settings |

This table helps choose the first direction to inspect. A symptom only generates a hypothesis; measured data is needed to confirm it.

## 7. Practical Examples

### Scenario A: One Slow Reporting Query

A report that previously finished in 300 ms now takes 4 seconds. Other APIs remain stable, and overall CPU and I/O show no notable increase. Query statistics show this SQL pattern's average time increased. The execution plan shows a large table is sequentially scanned while the filter returns only a tiny fraction of data; actual row counts also diverge sharply from estimates.

Reasonable approach:

1. Check filter predicates and parameter data types to ensure conditions can leverage an appropriate access path.
2. Verify table statistics and data distribution.
3. Evaluate an index matching filter conditions and sort order, considering both existing read and write queries.
4. Re-run the query under equivalent measurement conditions, comparing actual rows, buffers, and p95.
5. Check related queries to ensure the change does not significantly raise write cost or storage footprint.

The conclusion here points to the query and execution plan because the blast radius is narrow and evidence centers on one SQL pattern.

### Scenario B: Entire System Slows Down During Peak Hours

At the start of the workday, many features slow down together. Requests and concurrent sessions surge; CPU stays near maximum; throughput fails to rise even as incoming requests keep climbing. Many different SQL patterns show high latency.

Check load distribution by application and SQL pattern, identify background jobs coinciding with peak hours, inspect connections per app instance, and identify CPU-heavy workloads. Measures may include limiting application concurrency, rescheduling batch jobs off-peak, eliminating redundant queries, reducing processed data, and scaling capacity once long-term demand is confirmed.

Simply increasing connection count in this scenario can make more queries compete for CPU and push the system into overload faster.

### Scenario C: Low CPU Yet Update Operation Hangs

An order update operation takes several seconds. Database CPU is low, yet the executing session shows a lock-related wait event. Investigation reveals another transaction has been open for a long time and holds a lock on the record to be updated.

Find the lock-holding session, determine when its transaction began, and why it has not ended. If the application holds a transaction open while calling an external service or waiting on user input, narrow the transaction scope so locks are released early. After fixing, verify lock hold duration and latency percentiles of concurrent updates.

Adding CPU or indexes does not directly resolve a session waiting on a lock. Evidence from wait events and blocking sessions provides the right basis for remediation.

## 8. Verification After Tuning

A change is considered effective only when post-change metrics improve under comparable conditions. Before applying, record baseline metrics; after applying, re-measure the same query patterns, load profile, and duration.

Verify at minimum:

- p50, p95, p99, and execution count of the target query or business flow.
- Throughput and concurrent sessions to ensure lower latency did not result from lower load.
- CPU, memory, I/O, and wait times to verify the bottleneck did not shift to another resource.
- Actual rows, buffers, loops, and operator node times in the execution plan if the change involves SQL or indexes.
- Lock waits, transaction duration, and deadlock count if the change involves writes or transactions.
- Side costs: index size, write duration, batch runtime, background load, and impact on other queries.

Make small, scoped changes, record configurations or SQL statements before and after, and compare results. If one metric improves while another worsens, evaluate the net impact. For instance, adding an index may cut read time but increase write time; raising sort memory may cut temp I/O but increase RAM usage when many queries run concurrently.

## 9. Common Diagnostic Pitfalls

- **Looking only at averages:** can miss p95/p99 or a severely delayed subset of requests.
- **Looking only at CPU:** low CPU can still accompany lock, I/O, or connection waits; high CPU must also be correlated with throughput and queues.
- **Adding an index whenever a query is slow:** an ill-fitting index may go unused while raising write cost and storage usage.
- **Increasing the pool whenever many sessions appear:** more connections can worsen contention and concurrent workload.
- **Killing waiting sessions without finding the blocker:** the problem will likely persist across other sessions.
- **Comparing metrics across two different load levels:** results lack a valid basis to conclude the change improved performance.
- **Running benchmarks without recording data and configuration:** results are hard to reproduce and hard to explain.
- **Changing multiple variables at once:** makes it impossible to tell which change produced the impact and hard to roll back cleanly.

## 10. Diagnostic Checklist

When receiving a report of a slow database, check each item in turn:

1. Have you confirmed the exact operation, time window, and where latency is measured?
2. Is one SQL pattern affected or are multiple SQL patterns slow together?
3. How did p50, p95, p99, call count, and throughput change?
4. Did CPU, memory, I/O, connections, and queues shift during the same window?
5. Do any wait events or blocking transactions explain the delay?
6. Which SQL patterns consume the most total time or read the most data according to query statistics?
7. Does the execution plan show estimation errors, excessive row reads, or large intermediate data?
8. Does the root-cause hypothesis have direct, testable evidence?
9. After tuning, did latency and throughput improve under equivalent load conditions?
10. Are there side effects on other queries, write transactions, memory, or storage?

If evidence is not yet sufficient, document what was observed, the hypothesis under test, and what data is still missing. This habit prevents the operations team from tuning configurations by guesswork and preserves explainability of results.

## Conclusion

Slow queries focus on a single SQL statement or a small group of query patterns; system overload reflects total workload exceeding serving capacity; resource wait time indicates queries are held back by locks, I/O, connections, memory, or synchronization mechanisms. All three phenomena can interact and amplify one another.

A reliable diagnostic workflow starts with blast radius, measures latency alongside load, analyzes query statistics and wait events, and then inspects execution plans when evidence points to the query. Every adjustment requires before-and-after metrics to prove its effect. This is the foundation for controlled database optimization, lowering risk and maintaining stable performance as both data and traffic grow.
