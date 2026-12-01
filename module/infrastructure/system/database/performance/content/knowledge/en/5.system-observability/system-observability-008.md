# Engine-Specific Tools: pg_stat_statements, Performance Schema, and Query Store

In the **System Observability** chapter of the **DATABASE_PERFORMANCE** module, the focus is on using workload metrics, execution plans, statistics, and data access mechanisms to improve database performance. A system can serve thousands of distinct statements within the same time window. When latency rises or throughput drops, inspecting a single running query is rarely enough to find the root cause. You need tools that gather history and statistics grouped by statement pattern, measure CPU and wait times, track execution plans, and correlate those with server load.

Three widely used tools are PostgreSQL's `pg_stat_statements`, MySQL's Performance Schema, and SQL Server's Query Store. All three help answer which statements run most often, which consume the most time, how many rows are read, and how execution plans change. However, each tool differs in data scope, aggregation method, and historical persistence. Operators must understand those boundaries before using metrics to make optimization decisions.

## 1. Role of Performance Observability Tools

A good performance observability tool should help operations teams connect three layers of information:

1. **Statements and workload:** which SQL statements run, call frequency, parameters or statement patterns, rows read, and rows returned.
2. **Execution cost:** execution time, CPU, I/O, temporary data, read counts, write counts, and wait event types.
3. **Plans and context:** chosen execution plans, plan shifts over time, load intervals, versions, configurations, and server resource state.

The tools covered in this lesson primarily provide statement-level or plan-level statistics. They do not explain the full root cause on their own. For instance, a query with high total time might be called very frequently, run slowly on each call, or both. A query with a low average time can still have occasional very slow executions. Therefore, read `calls` or execution counts alongside total time, average time, percentiles from appropriate sources, and resource metrics.

| Need | PostgreSQL | MySQL | SQL Server |
|---|---|---|---|
| Aggregation by statement pattern | `pg_stat_statements` | `events_statements_summary_by_digest` in Performance Schema | Query Store runtime statistics |
| Observing active events | `pg_stat_activity` and related stats views | `events_statements_current`, `events_waits_current` | DMVs and session monitoring tools; Query Store stores interval stats |
| Execution plan analysis | `EXPLAIN` and `EXPLAIN ANALYZE` | `EXPLAIN`, `EXPLAIN ANALYZE` in supported versions | Plans stored in Query Store and the execution plan cache |
| Plan and performance history | Combine with snapshots or external monitoring | Combine with snapshots or external monitoring | Query Store retains query, plan, and runtime stats history |

Never directly compare similarly named columns across DBMSs without verifying units and definitions. One tool may measure in microseconds while another stores timers in picoseconds; one may store cumulative totals while another stores per-interval averages.

## 2. PostgreSQL: pg_stat_statements

`pg_stat_statements` is a statistics extension for SQL statement execution. It groups structurally similar statements into a single entry, allowing you to spot high-cost query patterns even when parameter values vary across calls.

### 2.1. Prerequisites

To collect statistics, the library must be loaded when PostgreSQL starts. In `postgresql.conf`, configuration typically looks like:

```conf
shared_preload_libraries = 'pg_stat_statements'
pg_stat_statements.max = 10000
pg_stat_statements.track = all
```

If the server already has other libraries in `shared_preload_libraries`, preserve the existing list and append `pg_stat_statements`. Modifying `shared_preload_libraries` requires restarting PostgreSQL. Once the server boots with the library loaded, create the extension in the database where you want to query the view:

```sql
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
```

Creating the extension requires appropriate privileges. Statistics are collected at the instance level; the view can display entries belonging to different databases via `dbid`, though the extension must exist in the database a user connects to in order to query the view. Verify your PostgreSQL version and privilege policies before deploying.

Key configuration settings:

- `pg_stat_statements.track` controls which statements are tracked, typically `top`, `all`, or `none`. Tracking nested statements (`all`) can increase observation overhead.
- `pg_stat_statements.max` caps the number of tracked entries. When too many distinct patterns exist, older entries may be evicted; check the `dealloc` column to detect this.
- `pg_stat_statements.track_planning` enables planning-time statistics on supported versions. Tracking planning adds overhead, so enable it only when needed for analysis.
- `pg_stat_statements.track_utility` controls whether utility commands are tracked.
- PostgreSQL's `track_io_timing` adds I/O timing to relevant counters. Weigh timing measurement overhead on heavily loaded systems.

### 2.2. Finding Time-Consuming Query Patterns

The following example ranks statement patterns by total execution time:

```sql
SELECT queryid,
       calls,
       ROUND(total_exec_time::numeric, 2) AS total_exec_ms,
       ROUND(mean_exec_time::numeric, 2) AS mean_exec_ms,
       rows,
       shared_blks_hit,
       shared_blks_read,
       temp_blks_written
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Key columns:

- `queryid` identifies the statement pattern within PostgreSQL's statistics scope. Do not treat this value as immutable across major upgrades or environment changes.
- `calls` is the recorded execution count.
- `total_exec_time` is accumulated execution time; `mean_exec_time` is average execution time per call. Timing fields are reported in milliseconds in modern versions.
- `rows` is the cumulative number of rows returned or affected according to statement statistics rules.
- `shared_blks_hit` and `shared_blks_read` report blocks found in shared buffers versus blocks read into shared buffers. `shared_blks_read` does not necessarily mean physical device reads, as data may come from the OS page cache.
- `temp_blks_written` helps detect statements generating heavy temporary data, typically from sorts, hashes, or large intermediate operations.

The timing column is named `total_exec_time` in newer versions; older versions may use a different column name. Check the actual view schema before copying monitoring queries across versions.

To find query patterns with high average execution time, filter for patterns that have run enough times to reduce distortion from a single anomalous run:

```sql
SELECT queryid,
       calls,
       ROUND(mean_exec_time::numeric, 2) AS mean_exec_ms,
       ROUND(max_exec_time::numeric, 2) AS max_exec_ms,
       rows
FROM pg_stat_statements
WHERE calls >= 20
ORDER BY mean_exec_time DESC
LIMIT 20;
```

`max_exec_time` is available on supported versions. If your version or setup lacks this field, omit it or use a per-execution measurement tool. `pg_stat_statements` provides aggregates and extrema, but does not directly produce p95/p99 distributions per statement pattern.

### 2.3. Reading Results and Connecting to Execution Plans

Do not look solely at `total_exec_time`. Ask:

- Does the pattern have very high `calls`, or is each individual call slow?
- Are rows read and blocks read large relative to rows returned?
- Is `temp_blks_written` elevated, suggesting sorts or hashes are spilling to temp storage?
- Is there wide variance across parameter values or user groups?
- Does the actual execution plan misestimate rows, loop excessively, or scan unnecessary data?

Once you pick a pattern worth investigating, take representative SQL and analyze its plan with `EXPLAIN`. When runtime figures are needed, use `EXPLAIN (ANALYZE, BUFFERS)` in an appropriate environment. `EXPLAIN ANALYZE` executes the statement; control its side effects if the statement modifies data.

Statistics can be cleared with the administrative function `pg_stat_statements_reset()`. Avoid resetting arbitrarily in production because it erases baselines used by dashboards and other teams. To measure a specific interval, capture snapshots before and after and compute deltas, recording any reset timestamps and observation durations.

## 3. MySQL: Performance Schema

Performance Schema is MySQL's internal telemetry mechanism for statements, waits, stages, transactions, mutexes, and more. Data lives in virtual tables under the `performance_schema` schema; most statistics are kept in memory and can be lost on server restart. The `sys` schema provides more readable views built atop Performance Schema.

### 3.1. Checking Collection Configuration

Before analyzing, verify whether Performance Schema is enabled:

```sql
SHOW VARIABLES LIKE 'performance_schema';
```

Inspect relevant consumers and instruments:

```sql
SELECT NAME, ENABLED
FROM performance_schema.setup_consumers
WHERE NAME LIKE '%statements%'
   OR NAME LIKE '%waits%';

SELECT NAME, ENABLED, TIMED
FROM performance_schema.setup_instruments
WHERE NAME LIKE 'statement/%'
   OR NAME LIKE 'wait/%'
LIMIT 30;
```

Consumers control which event types are stored in current, history, or summary tables; instruments control which operations are measured and timed. Not every consumer or instrument is enabled by default in all installations. Enable only what you need and monitor overhead, memory footprint, and server impact.

For example, if you need longer statement history for a short-term investigation, you can enable the corresponding consumers after assessing impact and privileges:

```sql
UPDATE performance_schema.setup_consumers
SET ENABLED = 'YES'
WHERE NAME IN ('events_statements_current',
               'events_statements_history',
               'events_statements_history_long');
```

This is a runtime Performance Schema configuration; enabling consumers does not persist history across restarts. History tables have bounded ring-buffer sizes, so older events are overwritten as load increases.

### 3.2. Aggregating by Digest

`events_statements_summary_by_digest` groups statements by digest—normalized SQL templates aggregating structurally similar statements. This is a practical starting point for finding time-consuming patterns:

```sql
SELECT DIGEST,
       DIGEST_TEXT,
       COUNT_STAR AS executions,
       ROUND(SUM_TIMER_WAIT / 1000000000000, 3) AS total_seconds,
       ROUND(AVG_TIMER_WAIT / 1000000000000, 3) AS avg_seconds,
       SUM_ROWS_EXAMINED,
       SUM_ROWS_SENT,
       SUM_CREATED_TMP_DISK_TABLES,
       SUM_SORT_ROWS,
       SUM_NO_INDEX_USED
FROM performance_schema.events_statements_summary_by_digest
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 20;
```

Timers in Performance Schema are expressed in picoseconds; divide by one trillion to convert to seconds. Notable columns include:

- `COUNT_STAR`: number of recorded events.
- `SUM_TIMER_WAIT` and `AVG_TIMER_WAIT`: total and average measured wait/execution time for the statement group.
- `SUM_ROWS_EXAMINED`: total rows inspected during execution.
- `SUM_ROWS_SENT`: total rows returned to the client.
- `SUM_CREATED_TMP_DISK_TABLES`: number of on-disk temporary tables created.
- `SUM_SORT_ROWS`: number of rows processed by sort operations.
- `SUM_NO_INDEX_USED`: number of executions that did not use an index under MySQL's accounting rules.

A digest with high rows examined and low rows sent may be scanning and filtering large datasets. High on-disk temp tables or sort rows can suggest costly intermediate work. Still, interpret these counters alongside statement type, data size, execution plan, and call frequency. Never use `SUM_NO_INDEX_USED` alone to conclude a query definitely needs an index; a full table scan is sometimes the right choice when reading most of a table.

Digests can be truncated by normalized text length limits; distinct patterns may also spill into uncategorized buckets if summary table capacity limits are reached. When `DIGEST` is `NULL`, inspect unbucketed entries and collection limits accordingly.

### 3.3. Viewing History and Wait Events

`events_statements_current`, `events_statements_history`, and `events_statements_history_long` expose events at different scopes. Current shows in-flight or most recent per-thread events; history keeps recent events per thread; history_long retains global history within configured memory bounds. Example:

```sql
SELECT THREAD_ID,
       EVENT_ID,
       SQL_TEXT,
       TIMER_WAIT / 1000000000000 AS elapsed_seconds,
       ROWS_EXAMINED,
       ROWS_SENT,
       MYSQL_ERRNO
FROM performance_schema.events_statements_history_long
WHERE SQL_TEXT IS NOT NULL
ORDER BY TIMER_WAIT DESC
LIMIT 20;
```

To find cumulative wait categories, query the global summary table by event name:

```sql
SELECT EVENT_NAME,
       COUNT_STAR,
       ROUND(SUM_TIMER_WAIT / 1000000000000, 3) AS total_wait_seconds
FROM performance_schema.events_waits_summary_global_by_event_name
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 20;
```

Wait events identify which operation class or resource consumes wait time. Read event names alongside measurement level, instance, and thread context; global aggregates do not by themselves point to the offending SQL statement. Use per-thread or per-instance wait tables to narrow scope.

If MySQL includes the `sys` schema, `sys.statement_analysis` provides a convenient summary across many statement metrics. This view is helpful for quick triage, though operators should still know which underlying Performance Schema tables it reads and what limits apply.

## 4. SQL Server: Query Store

Query Store captures statements, execution plans, and runtime statistics across time intervals. This is a major advantage when investigating performance regressions: you can see that a statement previously ran well under an old plan and later degraded after switching to a different plan. Query Store was introduced in SQL Server 2016; wait statistics tracking inside Query Store arrived in SQL Server 2017. Specific features and options depend on the version.

### 4.1. Enabling and Checking Status

Query Store is configured per database. Enable it with:

```sql
ALTER DATABASE [YourDatabase]
SET QUERY_STORE = ON;
```

Check status, storage usage, and capture mode:

```sql
SELECT actual_state_desc,
       desired_state_desc,
       readonly_reason,
       current_storage_size_mb,
       max_storage_size_mb,
       query_capture_mode_desc,
       wait_stats_capture_mode_desc
FROM sys.database_query_store_options;
```

In operational setups, verify `actual_state_desc` is `READ_WRITE`. If Query Store transitions to `READ_ONLY`, inspect `readonly_reason`, storage limits, cleanup policies, and conditions that halted writes. `wait_stats_capture_mode_desc` exists on versions supporting Query Store wait stats; on SQL Server 2016, omit that column from the status query. You can configure interval length, capture mode, max storage size, and cleanup policies to match retention requirements.

The following example configuration is illustrative only; choose size limits, intervals, and capture modes to fit your actual workload:

```sql
ALTER DATABASE [YourDatabase]
SET QUERY_STORE
(
    OPERATION_MODE = READ_WRITE,
    QUERY_CAPTURE_MODE = AUTO,
    INTERVAL_LENGTH_MINUTES = 15,
    MAX_STORAGE_SIZE_MB = 1000,
    CLEANUP_POLICY = (STALE_QUERY_THRESHOLD_DAYS = 30)
);
```

Avoid setting storage too small—which causes continuous premature cleanup—or capturing every statement indiscriminately if the workload contains massive numbers of ad hoc queries. Monitor Query Store storage consumption as an operational resource.

### 4.2. Finding High Total-Cost Queries

Query Store stores runtime statistics per plan and interval. The following query computes execution-weighted averages over the last seven days, ranked by estimated total execution time:

```sql
SELECT TOP (20)
       q.query_id,
       qt.query_sql_text,
       SUM(rs.count_executions) AS executions,
       SUM(rs.avg_duration * rs.count_executions)
           / NULLIF(SUM(rs.count_executions), 0) / 1000.0
           AS weighted_avg_duration_ms,
       SUM(rs.avg_cpu_time * rs.count_executions)
           / NULLIF(SUM(rs.count_executions), 0) / 1000.0
           AS weighted_avg_cpu_ms,
       SUM(rs.avg_logical_io_reads * rs.count_executions)
           / NULLIF(SUM(rs.count_executions), 0)
           AS weighted_avg_logical_reads
FROM sys.query_store_query AS q
JOIN sys.query_store_query_text AS qt
  ON qt.query_text_id = q.query_text_id
JOIN sys.query_store_plan AS p
  ON p.query_id = q.query_id
JOIN sys.query_store_runtime_stats AS rs
  ON rs.plan_id = p.plan_id
JOIN sys.query_store_runtime_stats_interval AS rsi
  ON rsi.runtime_stats_interval_id = rs.runtime_stats_interval_id
WHERE rsi.start_time >= DATEADD(day, -7, SYSUTCDATETIME())
GROUP BY q.query_id, qt.query_sql_text
ORDER BY SUM(rs.avg_duration * rs.count_executions) DESC;
```

In Query Store, `avg_duration` and `avg_cpu_time` are stored in microseconds; divide by 1,000 to convert to milliseconds. `avg_logical_io_reads` represents average logical reads per execution. Weighting by execution count avoids misleading simple averages across intervals with vastly different call volumes. The sample query aggregates across plans for the same query; when investigating regressions, include `plan_id` and inspect each plan separately to pinpoint which plan caused the change.

Query Store runtime statistics are interval- and plan-level aggregates. Never interpret `weighted_avg_duration_ms` as p95 or p99. For percentile analysis, you need per-execution telemetry or application-layer measurements.

### 4.3. Analyzing Wait Statistics and Plan Regressions

When Query Store wait statistics are supported and enabled, you can rank wait categories by query:

```sql
SELECT TOP (20)
       q.query_id,
       ws.wait_category_desc,
       SUM(ws.total_query_wait_time_ms) AS total_wait_ms,
       MAX(ws.max_query_wait_time_ms) AS max_wait_ms
FROM sys.query_store_wait_stats AS ws
JOIN sys.query_store_plan AS p
  ON p.plan_id = ws.plan_id
JOIN sys.query_store_query AS q
  ON q.query_id = p.query_id
GROUP BY q.query_id, ws.wait_category_desc
ORDER BY total_wait_ms DESC;
```

Wait categories isolate CPU, I/O, lock, log, and other wait types. Cross-check wait times with runtime statistics and matching load intervals. A wait category with high total time may result from many executions accumulating waits; it does not mean a single run waited that long.

To investigate plan regressions, compare `plan_id`, average duration, CPU, logical reads, and execution counts across intervals. Query Store can force a known stable plan, though this is a conditional intervention. Before forcing a plan, verify the older plan still suits current data and parameters, investigate why the optimizer switched plans, monitor after forcing, and prepare a rollback step to unforce if performance worsens. Never use plan forcing to mask unresolved statistics or schema design issues.

## 5. Workflow for Using These Tools to Locate Bottlenecks

Although the three tools store data differently, the investigation workflow can stay consistent:

1. **Define scope:** select the database, time window, workload, load level, and improvement target. Note any restart or statistics reset timestamps.
2. **Rank query patterns:** use total time to find top resource consumers; use call count and mean time to separate high-frequency queries from per-call slow queries.
3. **Assess work volume:** inspect rows examined, rows returned, logical reads, block reads, temporary data, sorts, and execution counts. Compare data processed against results needed.
4. **Categorize waits:** examine wait events or wait categories to identify whether I/O, locks, logs, synchronization, or other resources dominate. Use session/thread data when isolating culprits.
5. **Read execution plans:** compare estimated vs. actual figures, and inspect scans, joins, sorts, hashes, loop counts, and plan changes over time.
6. **Form a hypothesis:** for example, reducing rows read, eliminating repeated calls, shortening lock hold durations, or removing disk spills.
7. **Re-measure and compare:** use the same load window or an equivalent benchmark; compare latency, throughput, CPU, I/O, waits, logical reads, and error rates.

Cumulative statistics must be converted into interval metrics by taking deltas between two snapshots. If the server restarted, views were reset, or cleanup purged data within the interval, delta calculations can break. Record any such events alongside measurement results.

## 6. Examples of Choosing Tools and Interpreting Results

Suppose the operations team notices an order-lookup endpoint slowing down during peak hours. On PostgreSQL, `pg_stat_statements` shows one query pattern with millions of calls and high total time, while its mean time looks moderate. `shared_blks_read` and `temp_blks_written` rise rapidly. This points toward examining both call frequency and intermediate data volume, then running `EXPLAIN (ANALYZE, BUFFERS)` to inspect the plan.

In a MySQL system with similar symptoms, `events_statements_summary_by_digest` reveals `SUM_ROWS_EXAMINED` far exceeds `SUM_ROWS_SENT`, alongside rising on-disk temporary tables. Developers examine filter predicates, index column order, and sort operations. A new index is accepted only after re-measuring both read queries and write overhead.

On SQL Server, operators observe execution time for the same `query_id` jumping sharply after a deployment. Query Store shows `plan_id` switched during that timeframe and logical reads climbed. The team compares both plans, inspects statistics and input parameters, and tests the stable plan under controlled conditions. Plan forcing is kept only if load testing and production monitoring confirm sustained gains.

These examples show each tool offers a distinct starting point. Optimization decisions should only be made after connecting query statistics with execution plans, wait events, and real workload conditions.

## 7. Limitations and Mistakes to Avoid

- **Treating cumulative counters as single-run results:** counters usually accumulate since startup, reset, or stats interval start. Define the measurement window and compute deltas when needed.
- **Ranking strictly by total time:** very high-frequency queries can rank first even when each call is fast. Also inspect calls, mean, row counts, and per-execution latencies when available.
- **Inferring p95/p99 from averages:** average statistics do not describe distribution tails. Per-execution telemetry is needed for percentiles.
- **Treating every block read as a physical disk read:** OS page cache and database buffer cache affect how I/O numbers should be interpreted.
- **Enabling all instruments and consumers:** overly broad collection increases overhead and memory consumption; enable only the necessary scope.
- **Assuming data always survives restarts:** Performance Schema stores most data in memory; PostgreSQL statistics can be reset; Query Store has its own storage caps and cleanup policies.
- **Comparing metrics with mismatched units:** verify whether timers are milliseconds, microseconds, or picoseconds before doing math or charting on dashboards.
- **Concluding an index is needed from a single counter:** non-indexed execution counts or rows examined are investigative clues, not standalone proof. Full table scans are sometimes the optimal plan.
- **Forcing plans or resetting stats without control:** these actions can impact operations and destroy diagnostic history; require change procedures, baselines, and rollback plans.

## 8. Deployment and Operations Checklist

- [ ] Verified the tool is enabled and collecting the required event types.
- [ ] Recorded DBMS version, configuration, access privileges, and restart/reset timestamps.
- [ ] Checked timer units and scope for every counter.
- [ ] Tracked total time, call counts, mean time, and rows read/returned.
- [ ] Combined query statistics with execution plans and wait events.
- [ ] Defined storage limits, cleanup, history size, and tool overhead bounds.
- [ ] Restricted access to SQL text and data that may contain sensitive information.
- [ ] Saved baselines and re-measured under equivalent conditions after changes.

`pg_stat_statements`, Performance Schema, and Query Store provide complementary lenses for understanding workloads. When you know how to enable, query, interpret, and respect each tool's limits, operations teams can locate the exact SQL patterns needing optimization, detect plan and wait shifts, and confirm improvements with before-and-after metrics.
