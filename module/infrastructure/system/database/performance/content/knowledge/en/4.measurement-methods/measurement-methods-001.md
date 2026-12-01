# Establishing a Baseline Before Changing Queries or Configuration

In database performance optimization, a change is meaningful only when we know how the system behaved before and after that change. Simply observing a query run faster in a single test is not enough to conclude that performance has improved: the subsequent run may have benefited from cache, background load may have dropped, input data may have differed, or another workload may now be slowing down.

A **performance baseline** is the set of metrics and operating conditions recorded before adjusting queries, indexes, or configuration. A baseline establishes a reference point for identifying problems, setting targets, comparing results, and deciding whether to keep a change or roll it back. For the `DATABASE_PERFORMANCE` module, this is the foundational step of an optimization methodology based on measuring load, execution plans, statistics, and data access mechanisms.

A valuable baseline must describe both the **observed results** and the **conditions that produced those results**. Individual query execution times alone are not sufficient; you must record the workload, concurrency level, data, resources, system state, and measurement scope. Without context, before-and-after metrics may not be comparable.

## 1. What Questions Does a Baseline Answer?

Before making changes, the development and operations teams need to be able to answer:

- Which business journey or group of queries is slow? Is it slow on every invocation or only with certain parameters, times of day, or load levels?
- What is the latency observed at the application layer, and how much of it lies within database processing time?
- How many requests or transactions per second is the system serving? What are the error, timeout, and deadlock rates?
- How are CPU, memory, I/O, logs, connections, and locks utilized during the same measurement window?
- How many rows is the execution plan reading, how many pages is it accessing, which nodes is it iterating through, and is it using temporary storage?
- What is the target after the change, and what criteria will lead us to accept, continue tuning, or roll back?

A baseline typically has four interconnected layers of metrics:

| Scope | Example Metrics | Meaning |
|---|---|---|
| Application and business | Response time p50/p95/p99, error rate, timeouts | Reflects user experience and business outcomes |
| Query or transaction | CPU time, elapsed time, call count, row count, logical reads, execution plan | Shows cost and how the database executes the work |
| Workload | Throughput, concurrent connections, read/write ratio, transaction duration | Describes the actual load the system must serve |
| Server and resources | CPU, memory, IOPS, storage latency, temp space, wait events | Shows resource limits and system-level contention |

Not every metric is necessary for every problem. Choose metrics that can validate the hypothesis under investigation while still allowing you to observe important side effects.

## 2. Defining Scope and Hypotheses Before Measuring

### Selecting the Right Target for Improvement

Do not start with a random statement just because it looks complex. Use application logs, APM, statement statistics, and user feedback to select targets with significant impact. A query with a high average duration is not necessarily the top priority; a query that takes only a few milliseconds but is called tens of thousands of times can consume substantial total resources. Conversely, a rare query that sits on the critical path of an important operation can determine the p99 of the user experience.

Targets can be categorized using the following criteria:

- **Business impact:** critical functionality, number of affected users, severity when timeouts occur.
- **Latency:** p50, p95, p99, maximum time, and percentage of requests exceeding the SLO.
- **Total cost:** total execution time, cumulative CPU, call count, and I/O volume.
- **Stability:** variance across runs, parameter dependency, peak-hour impact.
- **Controllability:** whether representative data and load can be generated, the statement reproduced, and the relevant metrics measured.

### Writing a Testable Hypothesis

A good hypothesis clearly states the current symptom, the expected root cause, and the metrics that will change if the cause is correct. For example:

> The order lookup query has high p95 latency when a customer has many orders. The execution plan reads many rows and then discards most of them with a filter. If we create an index aligned with the filter conditions and access order, the number of pages read and p95 latency will decrease while write throughput remains within acceptable limits.

This hypothesis leads to specific measurements: p95 by customer segment, actual row counts, logical reads or buffer reads, query duration, index maintenance overhead, and write operation throughput. If you only write "add an index to make the query faster," you have not defined what result proves the change is effective.

Before starting, record:

1. The target and business journey to measure.
2. Current symptoms along with the source of detection.
3. The root-cause hypothesis and metrics expected to change.
4. Performance targets and boundaries that must not degrade.
5. Acceptance criteria, criteria for further testing, and rollback criteria.

## 3. Describing a Representative Workload

A workload is the set of real work that the database must process over a period of time. A single query running alone on a lightly loaded machine cannot represent a system serving hundreds of concurrent sessions. Therefore, before measuring, describe the load along the following dimensions:

| Workload Dimension | Details to Record |
|---|---|
| Operation type | SELECT, INSERT, UPDATE, DELETE, business transaction, batch, or report |
| Frequency | Calls per second/minute, hourly distribution, and traffic spikes |
| Concurrency level | Sessions, concurrent requests, connection pool, and worker count |
| Parameter distribution | Common values, rare values, small/large datasets, and distribution skew |
| Data scale | Row counts, table/index sizes, growth rate, and fragmentation level if the DBMS has an equivalent concept |
| Read/write mix | Ratio of reads, writes, commits, long-running transactions, and multi-row locking operations |
| Application behavior | Batch size, result row count, pagination method, result consumption rate, and connection hold time |
| Timing | Normal hours, peak hours, scheduled jobs, backups, ETL, or background batches |

Pay special attention to data skew. A statement with a parameter returning 5 rows can use a very different plan than when another parameter returns 500,000 rows. If you measure only a favorable parameter value, the baseline will miss the case causing high latency. Select representative parameter groups: common, rare, small result sets, large result sets, and skewed distributions.

When the full traffic cannot be reproduced, clearly identify which parts are simulated, which are taken from production, and the limits of inference from the measurement. Never label a small test workload as representative of high load without demonstrating equivalence.

## 4. Choosing Metrics and Measurement Rules

### Latency and Throughput

Latency indicates how long one request takes; throughput indicates how much work the system completes per unit of time. Both must be tracked because a system can reduce individual query latency by processing fewer requests, causing overall serving capacity to drop.

For latency, record percentiles:

- **p50 (median):** half of the requests complete faster than or equal to this value.
- **p95:** 95% of requests complete within this value; the slower tail needs examination.
- **p99:** helps observe very slow requests that may occur infrequently.
- **Threshold breach rate:** number of requests exceeding the SLO divided by total requests in the same scope.

The mean (average) is useful for calculating total cost, but it can hide the distribution tail. Do not rely on the mean alone to evaluate user experience. When the sample size is small, p99 fluctuates easily; record the sample count and extend the measurement window until sufficient representative data is collected.

Throughput must have clear units, such as requests/second, transactions/second, or rows processed/second. Do not compare two runs if the definition of "one transaction" or the amount of work differs.

### CPU, I/O, Memory, and Waits

At the query level, collect metrics that can be correlated with the execution plan: CPU time, elapsed time, call count, rows read and returned, logical reads, physical reads, buffer hits/reads, sorts/hashes, temporary data, and wait time by event type.

At the system level, record CPU utilization and CPU run queue, available memory, memory pressure, IOPS, storage throughput, read/write latency, log activity, connection counts, lock waits, and deadlocks. Metrics must be observed in the same window as latency and throughput so that causes can be correlated.

Do not treat `CPU time + wait time = elapsed time` as a universal identity. Different DBMSs measure these differently; wait times across multiple workers can accumulate and overlap. Record the tool name, unit, scope, and definition of each metric.

### Rates and Cost per Unit of Work

Cumulative totals should be converted into deltas generated during the measurement window by taking the difference between two snapshots, then normalized by the number of completed transactions or requests. For example:

```text
CPU per transaction = CPU time generated in window / completed transactions
I/O per transaction = read operations generated in window / completed transactions
Error rate = failed requests in window / total requests in window
Throughput = completed transactions / measurement duration in seconds
```

Normalization helps compare two windows with different total work volumes. However, per-transaction metrics still need to be interpreted alongside concurrency level and transaction type distribution; a large reporting transaction is not equivalent to a simple lookup transaction.

## 5. Recording Environmental Conditions

Performance metrics are strongly influenced by the environment. Before each measurement, record enough information so others can understand and reproduce the test conditions.

| Information Group | Details to Record |
|---|---|
| DBMS | Product, version, edition, patches, and relevant extensions |
| Server | CPU, core count, RAM, architecture, container/VM limits, and resource utilization |
| Storage | Device type, volume configuration, IOPS/throughput limits, latency, and data/log/temp placement |
| DB configuration | Memory parameters, parallelism, connection limits, timeouts, checkpoints, logs, and relevant optimizer settings |
| Schema | DDL, primary/foreign keys, indexes, partitions, constraints, and table/index sizes |
| Optimizer statistics | Last statistics update time, estimated row counts, data distribution, and histograms if applicable |
| Data | Row counts, size, skew, growth rate, and whether data is anonymized or synthetically generated |
| Application | Version, connection pool, worker count, timeouts, pagination strategy, and batch size |
| System state | Warm/cold cache, background jobs, backups, replication lag, vacuum/maintenance, and concurrent load |
| Measurement scope | Start/end timestamps, time zone, tools, sampling frequency, and filters |

Not all DBMSs share the same concepts of statistics, caching, or configuration. Save the exact values and interpretation rules of the platform in use. If the test environment has different CPU, memory, or storage than production, explicitly record the differences to avoid over-extrapolation.

### Warm Cache and Cold Cache

Cache state can dramatically alter data read times. When measuring a warm-cache state, run a warm-up phase with a representative workload before collecting metrics. When measuring a cold-cache state, use a separate procedure and an appropriate environment.

Do not clear caches or restart production servers just to take a cold-cache measurement. Doing so can cause disruptions and trigger I/O spikes. If cache state cannot be controlled, record the actual state and repeat the measurement enough times to understand variance.

## 6. Baseline Establishment Procedure

Follow this sequence so that every result has context and is comparable:

1. **Finalize the question and hypothesis.** Clearly document the problem, scope, query group, goal, and proving metrics.
2. **Select a representative window.** Include both normal load and peak load periods if the issue appears in both. Record start/end times and background tasks occurring during the window.
3. **Verify data and environment.** Confirm schema, row counts, optimizer statistics, versions, configuration, hardware, cache, and connection pool.
4. **Capture the workload.** Record operation mix, representative parameters, frequency, concurrency level, batch size, and result size.
5. **Take the initial snapshot.** Capture cumulative counters and resource states before the measurement window; record the snapshot timestamp and the most recent reset time if known.
6. **Run or observe the workload.** Use representative load and do not alter configuration mid-run. Separate warm-up from the recording interval if measuring steady state.
7. **Take the ending snapshot.** Capture the same set of counters. Compute deltas, generation rates, and cost per transaction.
8. **Collect execution plans.** Capture execution plans of critical statements with representative parameters; save estimated/actual rows, loop counts, buffers, I/O, and notable operators.
9. **Aggregate and validate.** Cross-check application, query, and server metrics; exclude noisy windows or clearly flag disruptive events.
10. **Archive the baseline record.** Store raw data, measurement queries, timestamps, conditions, aggregated results, hypotheses, and next decisions in an accessible location.

If the metrics show that load during the measurement window differs significantly from target conditions, do not force a comparison by taking just a single average number. Re-select the window, re-run the measurement, or clearly document the limitations of the result.

## 7. Collecting Metrics Using Database Tools

Specific tools depend on the DBMS and version. The examples below illustrate PostgreSQL; verify your version and access privileges before using them in a real environment.

### Statement Statistics with pg_stat_statements

If the `pg_stat_statements` extension is installed and enabled, you can retrieve a list of statement patterns with high total execution time:

```sql
SELECT queryid,
       calls,
       total_exec_time,
       mean_exec_time,
       rows,
       shared_blks_hit,
       shared_blks_read,
       temp_blks_written
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

`calls` shows the invocation count; `total_exec_time` helps identify statement groups contributing the most time; `mean_exec_time` shows the average per call. Block and temporary counters guide investigation into I/O and temporary data. These statistics usually accumulate since the last reset or collection start; record the timestamp and compute differences between two snapshots to analyze a specific window. Column names and collection behavior may vary across PostgreSQL versions.

### Database-Level Statistics

You can take a snapshot of counters from `pg_stat_database`:

```sql
SELECT datname,
       numbackends,
       xact_commit,
       xact_rollback,
       blks_read,
       blks_hit,
       tup_returned,
       tup_fetched,
       temp_files,
       temp_bytes,
       deadlocks,
       stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

Save the results at the beginning and end of the measurement window, then compute deltas for cumulative counters such as commits, rollbacks, blocks read, blocks hit, temporary data, and deadlocks. `numbackends` is the number of backends at sampling time, not a cumulative counter. `stats_reset` helps detect when statistics were reset; if counters were reset between two snapshots, simple subtraction is no longer valid.

### Inspecting Execution Plans and Runtime Statistics

For critical queries, save the execution plan and actual runtime metrics. PostgreSQL supports:

```sql
EXPLAIN (ANALYZE, BUFFERS, SETTINGS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 4201
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
```

Compare estimated `rows` against `actual rows`, `loops`, per-node timing, and buffer hits/reads. Large discrepancies between estimates and actuals can indicate that optimizer statistics do not accurately reflect data distribution. A high loop count can turn a small node into a significant cost. High buffer reads indicate many pages had to be brought into shared buffers; do not assume every such read is physical device I/O.

`EXPLAIN ANALYZE` executes the statement. For write statements, triggers, or functions with side effects, run it only in a test environment or under a controlled procedure. Use representative parameters and save the exact statement and parameters for subsequent comparisons.

### Monitoring Active State

`pg_stat_activity` helps observe active sessions and wait events at the time of sampling:

```sql
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       clock_timestamp() - query_start AS elapsed,
       LEFT(query, 160) AS query_sample
FROM pg_stat_activity
WHERE state = 'active'
ORDER BY query_start;
```

This is a point-in-time snapshot of the current state, not a complete history of a statement. To understand cumulative wait time or wait event distributions, sample periodically or use a monitoring system that stores history. Avoid logging query contents that may contain sensitive data; apply appropriate access controls and anonymization policies.

### Comparison Across Other DBMSs

| DBMS | Common Tools for Baselining | Collectible Information |
|---|---|---|
| MySQL | Performance Schema, `sys` schema, slow query log, `EXPLAIN ANALYZE` in supported versions | Statement timing, row counts, waits, sorts, temp tables, I/O, and plans |
| SQL Server | Query Store, execution plans, `SET STATISTICS TIME`, `SET STATISTICS IO`, wait statistics | CPU/elapsed time, logical reads, historical plans, waits, and resource usage |
| Oracle Database | AWR/ASH when appropriately licensed and configured, `V$SQL`, session wait events, SQL Trace | CPU/elapsed time, execution counts, buffer gets, I/O, wait events, and plans |

Field names, required privileges, retention scopes, and licensing terms vary. Use tools supported in your organization's environment and check the documentation for your exact version.

## 8. Designing Repeatable and Comparable Measurements

### Keeping Conditions Equivalent

To make before/after comparisons valid, fix or record factors that can affect results:

- Same application version, statement, parameters, and parameter binding method.
- Same dataset or data with equivalent scale, distribution, and freshness.
- Same hardware, database, storage, connection pool, and concurrency configuration.
- Same measurement method, units, start/end boundaries, and window duration.
- Same cache state or same warm-up procedure.
- Same background tasks, or clearly document differences in background tasks and their impact.

In practice, it is not always possible to hold all factors constant. When that happens, document the differences explicitly and avoid attributing the entire delta solely to the recent change.

### Running Enough Iterations and Separating Warm-Up

A single run is easily skewed by cache, CPU scheduling, checkpoints, backups, vacuum activity, or load from other sessions. Run a warm-up if the target is steady state, then collect multiple iterations or a sufficiently long window. Report sample counts, percentiles, variance, and anomalous runs.

If you need to evaluate a cold cache, separate it into its own scenario. Do not combine cold-cache and warm-cache results into a single average, because the two states describe different behaviors.

### Reproducing Concurrency Levels

When the real system has many concurrent requests, a single-connection test cannot reveal lock contention, CPU queues, connection pool limits, or I/O pressure. Ramp load in controlled steps, such as low load, normal load, and expected peak load. At each level, measure throughput, p95/p99, errors, CPU, wait events, and connection counts.

Distinguish between load-generation models:

- **Closed-loop model:** each worker sends the next request only after the previous request completes. When the system slows down, the request arrival rate also drops automatically.
- **Open-loop model:** requests are generated at a predetermined rate, closer to systems where incoming traffic arrives independently of processing time. When serving capacity is insufficient, queues and latency can grow.

Choose the model that matches real behavior. A closed-loop test can mask the fact that a system cannot keep up with the incoming request rate if you do not track queued or unissued requests.

## 9. Example Baseline Record

Suppose the operations team needs to improve an order lookup API. During a 30-minute peak-hour window, the team collects the following illustrative metrics:

| Metric | Baseline |
|---|---:|
| Completed requests | 180,000 |
| Average throughput | 100 requests/second |
| p50 latency | 42 ms |
| p95 latency | 310 ms |
| p99 latency | 820 ms |
| Error/timeout rate | 0.25% |
| Average server CPU | 68% |
| Average logical reads per call | 1,850 |
| Primary query call count | 180,000 |

The execution plan for parameter sets representing customers with many orders shows the DBMS reading a large set of rows, then filtering by status and sorting by timestamp. The actual row count is much higher than for customers with few orders. The team records the schema, existing indexes, optimizer statistics, table sizes, server configuration, cache state, and concurrency level during the same window.

From this data, the team hypothesizes that the query reads too many rows for customers with large order histories. The experiment target is defined as reducing p95 latency and logical reads per call, while keeping throughput from dropping, error rate from increasing, and CPU/write overhead within agreed limits.

The baseline also shows why a single call's execution time should not be compared in isolation. After tuning, the team must re-run the same parameter groups, on the same data and equivalent load level; measure long enough; and check p50/p95/p99, throughput, errors, logical reads, CPU, and write overhead. If p95 drops but p99 spikes sharply or write operations degrade significantly, the result does not yet meet the overall objective.

The numbers above only illustrate how to document a baseline, not standard thresholds for every system. SLOs must be defined according to specific business requirements and infrastructure capacity.

## 10. Baseline Documentation Template

You can use the following template in optimization tickets, runbooks, or change records:

| Field | Details to Fill In |
|---|---|
| Issue ID / Feature | Ticket name, API, or transaction |
| Measurement goal | Symptom and desired outcome |
| Hypothesis | Expected root cause and proving indicators |
| Statement / query fingerprint | Query ID, sanitized SQL template, and representative parameters |
| Measurement interval | Date/time, time zone, duration, and sample count |
| Workload | Throughput, concurrency level, read/write ratio, parameter groups |
| Environment | DB version, hardware, storage, configuration, schema, and application version |
| Data state | Row counts, sizes, optimizer statistics, and cache state |
| Latency results | p50, p95, p99, mean, and SLO breach rate |
| Resource results | CPU, memory, I/O, waits, logical reads, temp space, locks/deadlocks |
| Execution plan | Execution plan, actual rows, estimated rows, loops, and key operators |
| Disruptive events | Backups, batches, deployments, checkpoints, or unusual background load |
| Decision | Whether data is sufficient to test a change or re-measurement is needed |

Save both raw metrics and aggregated results. Do not save only screenshots, as screenshots may omit units, filters, or timestamps. Ensure records are traceable and do not expose SQL containing personal data, tokens, or secrets.

## 11. Using the Baseline to Evaluate Changes

Once the baseline is sufficiently reliable, apply changes in a controlled cycle:

1. Record configuration and state before the change; confirm the baseline is complete.
2. Change only one group of factors clearly tied to the hypothesis, such as an index or a single configuration parameter.
3. Record the exact change details, executor, timestamp, and rollback plan.
4. Run the same workload and measurement conditions; separate the warm-up phase if needed.
5. Compare primary and guardrail metrics: latency, throughput, errors, CPU, I/O, memory, locks, and write overhead.
6. Check related workloads to detect side effects, such as a new index increasing INSERT/UPDATE times or storage consumption.
7. Accept the change when results are repeatable and meet targets; if results are unstable or violate limits, investigate further or roll back per the plan.

Compare both absolute values and relative changes. For example, reducing p95 from 400 ms to 300 ms is a 25% reduction; however, if throughput simultaneously drops by 30%, it cannot be considered an improvement. Examine both the result distribution and other workloads sharing the same resources.

Do not rely on an old baseline indefinitely. When data grows, software versions change, hardware is upgraded, workloads shift, or platform configurations change, establish a new baseline or at least record a new reference point for fair comparison.

## 12. Common Mistakes When Establishing a Baseline

- **Measuring only once:** results may be outliers caused by cache, CPU scheduling, or background load.
- **Using only the mean:** slow distribution tails are hidden while users still experience timeouts.
- **Running only a single isolated query:** misses contention, connection pooling, I/O, and queueing under concurrent load.
- **Not saving query parameters:** the same SQL can produce different plans or row counts depending on parameter values.
- **Not recording cache state:** comparing a warm run with a cold run leads to false conclusions.
- **Reading cumulative counters as window metrics:** failing to take start/end snapshots or check reset timestamps.
- **Measuring application and server over different scopes:** makes it impossible to explain time discrepancies.
- **Ignoring background tasks:** backups, batches, checkpoints, or maintenance can skew metrics.
- **Looking only at the target query:** a change may slow down other workloads or increase write overhead.
- **Not saving the execution plan:** lacks evidence to explain why metrics changed.
- **Changing multiple factors at once:** makes it hard to determine which change produced the result and hard to roll back safely.
- **Setting targets disconnected from business needs:** a lower number does not necessarily improve user experience or serving capacity.

## 13. Pre-Optimization Checklist

- [ ] Identified the query, transaction, or business journey to improve.
- [ ] Documented the hypothesis and the metrics that will be used to validate it.
- [ ] Workload has representative concurrency, frequency, read/write ratio, and parameters.
- [ ] Test data reflects the scale and distribution of the data being optimized.
- [ ] Recorded DB version, hardware, storage, configuration, schema, and statistics state.
- [ ] Clearly defined measurement scopes and boundaries at both application and database layers.
- [ ] Captured p50/p95/p99, throughput, error rate, and sample counts.
- [ ] Captured CPU, I/O, memory, waits, locks, and temporary data relevant to the issue.
- [ ] Saved execution plans and actual runtime metrics for critical queries.
- [ ] Captured start/end snapshots for cumulative counters and checked reset timestamps.
- [ ] Separated warm-up from the measurement window when steady state is required.
- [ ] Archived raw data, measurement conditions, disruptive events, and next decisions.

A solid baseline turns performance optimization from trial-and-error guesswork into a verifiable process. When workload, environmental conditions, metrics, and hypotheses are thoroughly documented, teams can pinpoint true bottlenecks, evaluate the impact of changes, and sustain stable performance as load or data continues to grow.
