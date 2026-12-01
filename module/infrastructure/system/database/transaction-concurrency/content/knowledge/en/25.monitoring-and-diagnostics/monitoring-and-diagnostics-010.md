# Collecting Execution Plans and Parameters Related to Contention

When a SQL statement runs slowly or multiple transactions block each other, saving the SQL text alone is rarely enough to explain why. The exact same SQL statement can pick different indexes, scan vastly different row counts, or hold locks for wildly different durations depending on parameter values, data distribution, optimizer statistics, isolation level, and transaction state.

To investigate concurrency contention, you must connect four types of evidence:

1. **Execution plan:** which indexes, joins, scans, and access order the optimizer intends to use; when safe, also collect actual row counts and timings.
2. **Actual parameters:** bound values and data types, time ranges, tenant IDs, ID lists, or values with varying selectivity.
3. **Transaction and wait state:** which connection executed the statement, which transactions are open, whether the statement is waiting on locks, and which session is blocking it.
4. **Environment context:** database version, schema/indexes, isolation level, autocommit, session configuration, statistics, and collection timestamp.

Execution plans explain the chosen access path; parameters explain why that path was chosen; wait/lock telemetry tells you where contention actually occurred. No single source answers all three questions.

This guide focuses on MySQL InnoDB and PostgreSQL while presenting a general workflow for collecting evidence safely. Exact commands and system columns may vary by version; verify them on your running environment.

## 1. Why Save Both Plans and Parameters?

A query may be written as a prepared statement:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
  AND created_at < ?
ORDER BY created_at, id
LIMIT ?;
```

Different invocations only swap bind values yet can incur radically different costs:

- `tenant_id = 10` may represent a massive tenant; `tenant_id = 900` may have only a few dozen rows.
- `status = 'PENDING'` may match 70% of the table; `status = 'CANCELLED'` may match 0.1%.
- A 1-hour date range may scan a handful of rows; a 3-year range may scan millions of rows.
- `LIMIT 10` can stop early if an index provides the exact sort order; if it must sort or filter many candidates, the engine reads far more rows.

Saving only SQL with `?` placeholders hides which parameters triggered contention. Saving only parameters without the plan hides which access path the optimizer picked. Having both plan and parameters without transaction/wait data still leaves unclear whether delay came from scans, I/O, or lock waits.

### Example of Parameters with Varying Selectivity

```sql
SELECT id
FROM orders
WHERE status = 'PENDING'
  AND tenant_id = 10;
```

For tenant 10 with 2 million orders, the query may read many index entries. For tenant 900 with only 20 orders, the same statement finishes almost instantly. If both run `FOR UPDATE`, the difference in row count and scan time changes both the lock footprint and lock hold duration.

A plan captured against tiny test data does not represent production. Record relevant table sizes and data distributions, not just DDL.

## 2. Distinguishing Estimates, Actual Execution, and Wait Time

When reading plans, separate three categories of data:

| Evidence Type | What It Tells You | What It Does Not Prove Alone |
|---|---|---|
| Estimated plan | How the optimizer expects to scan/index/join and estimated cardinality/cost | Actual rows, actual runtime, or lock waits |
| Actual execution statistics | Actual rows, loops, timings, buffers/I/O observed during execution | Full causes of all waits or behavior under a different concurrent schedule |
| Lock/wait telemetry | What a transaction is waiting on, who blocks it, involved object/index/mode | Why the optimizer picked that plan or whether the query read excessive rows |

A query can have an optimal plan yet wait 20 seconds on a lock. A query can experience zero lock waits yet read millions of rows due to a bad plan. Or a wide scan can prolong lock hold times, forcing other transactions to wait longer. Align all three evidence types by connection/transaction and timestamp.

## 3. Information to Gather Before Capturing a Plan

Before running `EXPLAIN`, record:

- Database engine and full version.
- Database/schema and involved table names.
- Exact SQL template, including hints or locking clauses if present.
- Values and data types of bind parameters.
- Connection ID/PID and transaction ID if available.
- Session isolation level, autocommit, read-only status, and timeouts.
- Query start time, completion time, or timestamp when observed waiting.
- Estimated row counts/table sizes, indexes, and key data distributions.
- Background load, worker/connection counts, and replication status if relevant.

Never substitute an arbitrary "representative" parameter and treat the resulting plan as the incident plan. If anonymization is required, preserve the value's selectivity profile—such as a cardinality bucket or stable hash—and document the transformation.

## 4. Capturing Bound Parameters

A prepared statement has two parts: the SQL template and bind values. Capture both in application traces or appropriate instrumentation.

Structured log example:

```json
{
  "query_name": "find_pending_orders",
  "sql_template": "SELECT id FROM orders WHERE tenant_id = ? AND status = ? AND created_at >= ? AND created_at < ? ORDER BY created_at, id LIMIT ?",
  "parameters": [
    {"position": 1, "type": "BIGINT", "value": 10},
    {"position": 2, "type": "VARCHAR", "value": "PENDING"},
    {"position": 3, "type": "TIMESTAMP", "value": "2026-11-01T00:00:00Z"},
    {"position": 4, "type": "TIMESTAMP", "value": "2026-11-08T00:00:00Z"},
    {"position": 5, "type": "INTEGER", "value": 100}
  ],
  "connection_id": 812,
  "trace_id": "trace-example"
}
```

This is an illustrative example, not output from a live incident. In production, you do not always need raw values for every parameter. For sensitive data, record type, nullness, length, bucket/range, stable hash, or masked value. The goal is enough detail to understand selectivity and reproduce the plan without leaking secrets.

### Why Record Data Types?

Bind types affect comparisons and index usage. For example, if a column is `BIGINT` while the application binds a string, or a timestamp column receives non-standard text, the database may perform implicit conversion. Conversions on indexed columns can break sargability or alter cardinality estimates.

Record:

- SQL/JDBC type of each parameter.
- Value or anonymized representation.
- Whether it is `NULL`.
- For lists/arrays: element count and element type.
- For ranges: lower bound, upper bound, and span width.
- For text: length, and relevant collation/encoding if applicable.

### Never Log Secrets

Never log passwords, access tokens, card numbers, personal data, or secret payloads just to reproduce plans. Use synthetic data in test environments. If production investigation requires it, enforce masking, strict access controls, and short retention for logs containing bind values.

## 5. MySQL InnoDB: Collecting Estimated Plans

In MySQL, `EXPLAIN` shows the optimizer's planned execution strategy. Example:

```sql
EXPLAIN FORMAT=JSON
SELECT id, status, created_at
FROM orders
WHERE tenant_id = 10
  AND status = 'PENDING'
  AND created_at >= '2026-11-01 00:00:00'
  AND created_at < '2026-11-08 00:00:00'
ORDER BY created_at, id
LIMIT 100;
```

Notable fields:

- `key`: index chosen by the optimizer.
- `possible_keys`: indexes considered as candidates.
- `access_type`/`type`: access method such as `const`, `eq_ref`, `ref`, `range`, `index`, or `ALL`.
- `rows`: estimated rows the optimizer expects to examine at that step.
- `filtered`: estimated percentage of rows remaining after filter predicates.
- `used_key_parts`: columns/prefixes of a composite index actually used.
- `attached_condition` and `index_condition`: predicates applied at each stage.
- `ordering_operation`/`using_filesort`: whether extra sorting is required.

For example, an index `(tenant_id, status, created_at, id)` can satisfy the first two equality predicates followed by a range on `created_at`. Still, actual plan choice depends on data distribution, statistics, and optimizer version.

### Save DDL and Indexes Too

```sql
SHOW CREATE TABLE orders;
SHOW INDEX FROM orders;
```

A plan cannot be explained without index definitions. Record storage engine, primary key, unique/secondary indexes, foreign keys, and relevant triggers. If optimizer statistics were updated before or after the run, log when and how statistics were refreshed.

## 6. MySQL: Safely Collecting Actual Execution Statistics

MySQL 8.0.18 and later support `EXPLAIN ANALYZE` for supported `SELECT` queries. It executes the query and reports actual time, actual rows, loops, and per-iterator timing:

```sql
EXPLAIN ANALYZE
SELECT id, status, created_at
FROM orders
WHERE tenant_id = 10
  AND status = 'PENDING'
  AND created_at >= '2026-11-01 00:00:00'
  AND created_at < '2026-11-08 00:00:00'
ORDER BY created_at, id
LIMIT 100;
```

Because `EXPLAIN ANALYZE` genuinely executes the statement, do not run it carelessly in production. In particular, avoid running it on statements with locking clauses like `FOR UPDATE` or queries with side effects during an incident unless impact has been evaluated. Run it on a data replica or test environment with controlled transactions and timeouts.

Read actual rows alongside estimated rows:

- If estimated rows are tiny while actual rows are huge, statistics or distribution assumptions may be wrong.
- If an iterator has a large `loops` count, total work can be far larger than a single iteration suggests.
- If time spikes at a specific iterator, inspect its scan, join, sort, or I/O there.
- If the actual plan is fast while application time is huge, inspect lock waits, network, connection pools, and result fetch time.

`EXPLAIN ANALYZE` does not replace wait telemetry. A standalone run capturing the actual plan may not hit the same lock contention as the live incident.

## 7. MySQL: Viewing the Plan of a Running Connection

If a query is still executing and your MySQL version supports the syntax, you can inspect the connection's plan:

```sql
EXPLAIN FORMAT=JSON FOR CONNECTION 812;
```

Replace `812` with the connection ID from `SHOW FULL PROCESSLIST` or instrumentation. This is helpful for inspecting an active statement without re-running SQL manually with potentially different parameters. `PROCESS` or equivalent privileges may be required; syntax and availability depend on version.

Once the query finishes or the connection moves to another statement, the old plan can no longer be retrieved this way. Capture connection ID, SQL, and timestamp as soon as the incident is spotted.

## 8. MySQL Performance Schema: Statement History

`performance_schema` stores current statement events and recent history. Useful tables include:

- `events_statements_current`: currently executing statement per thread.
- `events_statements_history`: recent statements per thread.
- `events_statements_history_long`: recent system-wide statements, if its consumer is enabled.
- `events_statements_summary_by_digest`: aggregated stats grouped by query digest.

Example reading history:

```sql
SELECT
    THREAD_ID,
    EVENT_ID,
    END_EVENT_ID,
    EVENT_NAME,
    CURRENT_SCHEMA,
    SQL_TEXT,
    DIGEST,
    DIGEST_TEXT,
    TIMER_WAIT,
    LOCK_TIME,
    ROWS_EXAMINED,
    ROWS_SENT,
    ROWS_AFFECTED,
    MYSQL_ERRNO,
    RETURNED_SQLSTATE
FROM performance_schema.events_statements_history_long
WHERE SQL_TEXT IS NOT NULL
ORDER BY TIMER_START DESC
LIMIT 100;
```

Performance Schema timers are typically measured in picoseconds; convert units properly on dashboards. `LOCK_TIME` reflects statement-level lock wait instrumentation and should not be used alone as exact InnoDB row lock wait time. For row lock waits, inspect `data_lock_waits` and transaction state.

History buffers are ring buffers of bounded size; older events get overwritten. Consumers may also be disabled or undersized. During incidents, capture early and verify consumer status before assuming "no statement history exists."

### Finding High-Time and High-Row Query Digests

```sql
SELECT
    SCHEMA_NAME,
    DIGEST,
    DIGEST_TEXT,
    COUNT_STAR,
    SUM_TIMER_WAIT,
    AVG_TIMER_WAIT,
    SUM_LOCK_TIME,
    SUM_ROWS_EXAMINED,
    SUM_ROWS_SENT,
    SUM_ROWS_AFFECTED,
    FIRST_SEEN,
    LAST_SEEN
FROM performance_schema.events_statements_summary_by_digest
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 20;
```

Digests collapse executions with different literals into one normalized template. This identifies expensive or high-scan query families. However, aggregated stats do not reveal which bind values a single execution used or which transaction was blocked.

## 9. MySQL: Linking Statements with Transactions and Lock Waits

When a slow statement is spotted, find its connection ID and thread ID. Then cross-reference:

```sql
SELECT
    trx_id,
    trx_mysql_thread_id AS connection_id,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS transaction_age_seconds,
    trx_wait_started,
    trx_state,
    trx_rows_locked,
    trx_rows_modified,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

Fetch process/thread details:

```sql
SELECT
    THREAD_ID,
    PROCESSLIST_ID,
    PROCESSLIST_USER,
    PROCESSLIST_HOST,
    PROCESSLIST_DB,
    PROCESSLIST_STATE,
    PROCESSLIST_TIME,
    PROCESSLIST_INFO
FROM performance_schema.threads
WHERE TYPE = 'FOREGROUND';
```

Then retrieve row lock waits:

```sql
SELECT
    waits.REQUESTING_ENGINE_TRANSACTION_ID AS waiting_trx,
    waits.BLOCKING_ENGINE_TRANSACTION_ID AS blocking_trx,
    waiting_thread.PROCESSLIST_ID AS waiting_connection,
    blocking_thread.PROCESSLIST_ID AS blocking_connection,
    requested.OBJECT_SCHEMA,
    requested.OBJECT_NAME,
    requested.INDEX_NAME AS waiting_index,
    requested.LOCK_MODE AS waiting_mode,
    requested.LOCK_DATA AS waiting_key,
    blocking.INDEX_NAME AS blocking_index,
    blocking.LOCK_MODE AS blocking_mode,
    blocking.LOCK_DATA AS blocking_key
FROM performance_schema.data_lock_waits AS waits
JOIN performance_schema.data_locks AS requested
  ON requested.ENGINE_LOCK_ID = waits.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS blocking
  ON blocking.ENGINE_LOCK_ID = waits.BLOCKING_ENGINE_LOCK_ID
LEFT JOIN performance_schema.threads AS waiting_thread
  ON waiting_thread.THREAD_ID = waits.REQUESTING_THREAD_ID
LEFT JOIN performance_schema.threads AS blocking_thread
  ON blocking_thread.THREAD_ID = waits.BLOCKING_THREAD_ID;
```

These views answer distinct questions:

- `events_statements_*`: which SQL ran, how many rows it examined, and how long it took per instrumentation?
- `innodb_trx`: which transactions are open, when did they start, and are they waiting?
- `data_locks`/`data_lock_waits`: which indexes/records are locked and what are the waiting/blocking edges?
- `threads`: which thread ID maps to which connection ID?

For metadata lock waits, inspect `performance_schema.metadata_locks`; `data_lock_waits` does not cover every wait type. If a connection is in `Sleep`, `PROCESSLIST_INFO` may be empty while its transaction remains open.

## 10. MySQL: Prepared Statement Parameters May Not Appear in SQL_TEXT

For prepared statements, SQL text may retain `?` placeholders. Performance Schema digests normalize literals to group query families. Do not assume `SQL_TEXT` or `DIGEST_TEXT` always preserves the actual runtime bind values.

To investigate parameter-sensitive plans:

1. Capture the SQL template from Performance Schema or application traces.
2. Retrieve bind values and types from application/driver instrumentation if available.
3. Record timestamp, connection ID, and transaction ID.
4. Reproduce plans with representative values in a safe environment.
5. Compare high- vs. low-selectivity values, narrow vs. wide ranges, and `NULL` vs. non-`NULL`.

The general query log captures more raw statements but adds overhead and risks logging sensitive data. Do not enable it broadly in production solely to hunt bind values without evaluating storage, security, and performance impact. Prefer structured tracing with masking.

## 11. PostgreSQL: Collecting Estimated Plans

PostgreSQL's `EXPLAIN` plans the query without executing it by default:

```sql
EXPLAIN (FORMAT JSON)
SELECT id, status, created_at
FROM orders
WHERE tenant_id = 10
  AND status = 'PENDING'
  AND created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND created_at < TIMESTAMPTZ '2026-11-08 00:00:00+00'
ORDER BY created_at, id
LIMIT 100;
```

Key fields:

- `Node Type`: operator type such as `Index Scan`, `Bitmap Heap Scan`, `Seq Scan`, `Nested Loop`, `Hash Join`, or `Sort`.
- `Relation Name` and `Index Name`: involved table and index.
- `Plan Rows`/`Plan Width`: estimated row count and row width.
- `Startup Cost`/`Total Cost`: relative cost units used by the planner to compare plans, not milliseconds.
- `Index Cond`, `Filter`, `Recheck Cond`: predicates evaluated in the index or filtered afterward.
- `Sort Key`: columns requiring sorting.
- `Join Type`/`Join Filter`: how relations are joined.

JSON plans are convenient to archive as artifacts and diff across runs. Keep the SQL, bind values, PostgreSQL version, and planner-affecting settings alongside the plan.

## 12. PostgreSQL: Actual Plans with EXPLAIN ANALYZE

To measure actual execution:

```sql
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, VERBOSE, FORMAT JSON)
SELECT id, status, created_at
FROM orders
WHERE tenant_id = 10
  AND status = 'PENDING'
  AND created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND created_at < TIMESTAMPTZ '2026-11-08 00:00:00+00'
ORDER BY created_at, id
LIMIT 100;
```

`ANALYZE` actually executes the statement. `BUFFERS` reports buffer hits/reads/dirtied/written blocks; `SETTINGS` prints non-default planner settings; `VERBOSE` adds node/column detail. Your PostgreSQL version determines which options are supported.

Compare `Plan Rows` against `Actual Rows` and `Actual Loops`:

- Severe underestimates can mislead the planner into choosing bad joins or indexes.
- `Actual Rows × Loops` reveals total rows flowing through a repeated node.
- `Buffers` helps distinguish cached work from storage reads at the buffer layer.
- `Sort Method` and temporary blocks expose sort spills to disk.
- High `Rows Removed by Filter` shows many rows were read only to be discarded.

### Warning on Statements with Side Effects

`EXPLAIN ANALYZE` executes the statement. For `UPDATE`, `DELETE`, `INSERT`, or queries calling side-effecting functions, real mutations occur. When measuring DML in a test environment, wrap it in an explicit transaction and roll back afterward—remembering that rollback does not undo sequence advances or external side effects triggered by functions/triggers.

For locking reads such as `SELECT ... FOR UPDATE`, running `EXPLAIN ANALYZE` acquires locks and can block other sessions. Do not run it directly in production just to inspect a plan. Use non-executing `EXPLAIN` first, or reproduce in a safe environment.

## 13. PostgreSQL: Prepared Statements and Parameter-Dependent Plans

PostgreSQL can choose a custom plan tailored to specific parameter values or a generic plan reused across prepared statement executions. This matters greatly when parameter selectivity varies widely.

Example:

```sql
PREPARE find_orders(bigint, text, timestamptz, timestamptz) AS
SELECT id
FROM orders
WHERE tenant_id = $1
  AND status = $2
  AND created_at >= $3
  AND created_at < $4
ORDER BY created_at, id
LIMIT 100;

EXPLAIN (FORMAT JSON)
EXECUTE find_orders(
    10,
    'PENDING',
    TIMESTAMPTZ '2026-11-01 00:00:00+00',
    TIMESTAMPTZ '2026-11-08 00:00:00+00'
);
```

`EXPLAIN EXECUTE` shows the plan for the prepared statement in the current session with those supplied parameters. PostgreSQL may switch from custom plans to a generic plan depending on cost and execution history. Thus, the plan observed when running literal SQL directly can differ from the application's prepared statement plan.

`plan_cache_mode` can be used in test environments to compare `auto`, `force_custom_plan`, and `force_generic_plan`. Never alter this setting in production solely for a one-off measurement without understanding workload-wide effects.

## 14. PostgreSQL: pg_stat_statements for Query Families

The `pg_stat_statements` extension aggregates statistics by query identity while normalizing literals/parameters. It helps locate query families with abnormal total time, mean time, call counts, or row counts.

Example:

```sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    min_exec_time,
    max_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read,
    temp_blks_read,
    temp_blks_written,
    query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Exact column names vary by extension version. `pg_stat_statements` stores normalized queries; it does not retain bind values of individual executions. Use it to pinpoint suspect query patterns, then correlate with application traces or logs containing parameter metadata.

In most deployments, the extension must be loaded via `shared_preload_libraries` and created inside the database. Enabling it carries memory and CPU overhead; configure and monitor according to your PostgreSQL version's documentation.

## 15. PostgreSQL: Linking Queries with Transactions and Lock Waits

`pg_stat_activity` shows what each backend is running and which event it is waiting on:

```sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    xact_start,
    query_start,
    state_change,
    wait_event_type,
    wait_event,
    backend_xmin,
    query_id,
    left(query, 300) AS query_text
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
```

`query_id` is populated when query identifier tracking is enabled and supported by your version; omit it if unavailable. `query` may be truncated at `track_activity_query_size`. `state = 'idle in transaction'` means the backend is not currently executing a query while its transaction stays open.

Find direct blockers:

```sql
SELECT
    waiting.pid AS waiting_pid,
    waiting.query_start AS waiting_query_start,
    waiting.xact_start AS waiting_xact_start,
    waiting.wait_event_type,
    waiting.wait_event,
    left(waiting.query, 200) AS waiting_query,
    blocker.pid AS blocking_pid,
    blocker.state AS blocking_state,
    blocker.xact_start AS blocking_xact_start,
    left(blocker.query, 200) AS blocking_query
FROM pg_stat_activity AS waiting
CROSS JOIN LATERAL unnest(pg_blocking_pids(waiting.pid)) AS p(blocking_pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = p.blocking_pid;
```

`pg_blocking_pids()` identifies backends directly blocking the waiter. If the blocker is itself waiting on another backend, continue tracing to the head of the chain. For deadlocks, retain server logs containing deadlock reports; a `pg_stat_activity` snapshot taken after the deadlock detector rolled back the victim will no longer show the cycle.

### Inspecting Lock Objects and Modes

```sql
SELECT
    l.pid,
    l.locktype,
    l.relation::regclass AS relation_name,
    l.page,
    l.tuple,
    l.transactionid,
    l.mode,
    l.granted,
    a.state,
    a.wait_event_type,
    a.wait_event,
    left(a.query, 200) AS query_text
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a
  ON a.pid = l.pid
ORDER BY l.granted, l.pid;
```

Not every PostgreSQL lock is a direct row lock entry; many row-level locks are tracked via transaction IDs and must be interpreted alongside `pg_blocking_pids()`. Never draw conclusions from a single `pg_locks` row in isolation.

## 16. PostgreSQL: Logging Queries, Plans, and Parameters

Server log sources that complement `pg_stat_activity`:

- `log_min_duration_statement`: logs statements exceeding a duration threshold.
- `log_lock_waits`: logs details when lock waits exceed `deadlock_timeout`.
- `deadlock_timeout`: wait interval before deadlock checking; also governs lock wait logging threshold.
- `auto_explain`: automatically logs execution plans for statements exceeding a configured duration.
- `log_line_prefix`: adds PID, user, database, application name, session ID, or transaction ID.

Inspect current settings while checking privileges and version before making changes:

```sql
SHOW log_min_duration_statement;
SHOW log_lock_waits;
SHOW deadlock_timeout;
SHOW log_line_prefix;
```

`auto_explain` captures plans of slow SQL without needing to re-run the query post-incident. Carefully weigh `auto_explain.log_analyze`, `log_buffers`, `log_timing`, and the duration threshold because collecting actual timing adds overhead.

PostgreSQL offers settings controlling bind parameter logging on supported versions, such as `log_parameter_max_length` and `log_parameter_max_length_on_error`. Logging parameters can expose sensitive data and bloat log volume. Enable only within security policies, with strict length limits and access controls; never log full parameter values by default.

## 17. Query Digests and Query Instances Are Two Different Levels

Digests group structurally identical SQL statements into one query family. They help rank workloads, yet hide parameter-level differences.

Example of two runs:

```sql
SELECT * FROM orders WHERE tenant_id = 10 AND status = 'PENDING';
SELECT * FROM orders WHERE tenant_id = 900 AND status = 'PENDING';
```

Both map to the same digest, yet tenant 10 has millions of rows while tenant 900 has very few. Aggregated stats reveal that the query family is slow, whereas explaining a specific spike requires finding the query instance, parameters, timestamp, and connection.

During analysis, always distinguish:

- **Query family:** normalized SQL template and aggregated metrics.
- **Query instance:** one specific execution with its own bind values, connection, timing, and outcome.
- **Transaction:** a unit that can span multiple query instances and hold locks/snapshots across them.

A long transaction may contain many short SQL statements. Looking solely at slow query logs misses idle gaps where the transaction still held locks.

## 18. How Do Parameters and Data Skew Affect Plans?

Optimizers rely on statistics to estimate how many rows match a predicate. Under skewed data distributions, the same predicate can have vastly different selectivity depending on parameter values.

Signals to capture:

- Extremely high- or low-frequency values.
- Largest vs. smallest tenants/partitions.
- Narrow vs. wide date ranges.
- List parameters with varying element counts.
- `NULL` or sentinel values.
- Common vs. rare text prefixes.
- Skewed join keys or keys with heavy duplicates.

When actual rows diverge sharply from estimated rows, you may need refreshed statistics, histograms/extended statistics where supported, or query/index adjustments. Never add an index based on a single execution; compare across representative parameters.

### MySQL

MySQL supports column histograms and `ANALYZE TABLE` to update statistics. Record when `ANALYZE TABLE` runs because plans can shift afterward. Histograms do not replace all multi-column statistics; correlation between `tenant_id` and `status` can still skew estimates.

### PostgreSQL

PostgreSQL uses statistics targets, histograms, most-common-values lists, and extended statistics for correlated columns. `ANALYZE` updates statistics. Prepared statements can switch between generic and custom plans; heavily skewed parameters make this distinction critical.

## 19. Why Must Plans and Waits Be Captured Near the Same Time?

A plan captured separately from the incident may no longer reflect what actually ran if:

- Statistics were updated in between.
- Indexes were created/dropped or schema changed.
- Bind values differed.
- A prepared statement used a generic plan instead of a custom plan.
- Optimizer settings or session variables differed.
- Data volume or distribution shifted significantly.
- The real query ran on a different connection than the session used for `EXPLAIN`.

Wait telemetry is also a point-in-time snapshot. Querying `data_lock_waits` after the blocker commits sees no wait edge. Querying `pg_stat_activity` after the statement finishes sees changed query text. Therefore, monitoring should sample at an appropriate cadence or use event-driven tracing, preserving timestamps and connection identities.

## 20. Propagating Correlation IDs Across Application and Database

A single business request may open multiple connections or run multiple SQL statements. Correlation IDs tie application traces to database telemetry.

In the application, record:

- Stable `trace_id`/`request_id`.
- Operation name and endpoint/job name.
- Connection ID/PID once acquired.
- Transaction begin/commit/rollback timestamps.
- Query name, SQL template, parameter metadata, and query duration.
- `SQLSTATE`/vendor code and retry attempt.

MySQL can use session attributes, query comments, or connection metadata depending on tooling; PostgreSQL provides `application_name` on connections/sessions to identify services and workers. Do not rely on SQL comments as the sole correlation mechanism because proxies/drivers may strip them or logs may truncate them.

PostgreSQL example:

```sql
SET application_name = 'orders-api trace=trace-example';
```

In production, use short, well-formatted values without personal data. With connection pools, reset `application_name` when returning connections so subsequent requests do not inherit stale trace tags.

## 21. Evidence to Retain for a Contention Incident

A minimum evidence bundle should include:

| Category | Artifact |
|---|---|
| Query | Verbatim SQL template, query digest/query ID, statement timestamp |
| Parameters | Masked bind types/values, nullness, range/list size, tenant or cardinality bucket |
| Plan | Estimated plan, actual plan if safely collected, schema/indexes, and stats timestamp |
| Session | Connection ID/PID, user, application, database, isolation level, autocommit, and timeouts |
| Transaction | Transaction ID, start time, state, rows locked/modified if available |
| Wait | Waiting transaction, blocking transaction, lock object/index/mode, wait duration |
| Outcome | Row count, `SQLSTATE`/vendor error, commit/rollback, final data state |
| Environment | Database version, driver, app build, host, time zone, and background load |

Not every incident will yield an actual plan or raw parameters. Explicitly note which artifacts could not be collected and why—for example, the query finished before capture or monitoring privileges were restricted. Never equate "no data captured" with "no problem existed."

## 22. Investigation Workflow from Slow Query to Contention Root Cause

1. Identify the request/trace ID and specific SQL statement.
2. Find the connection ID/PID, transaction ID, and execution timestamp.
3. Capture the SQL template alongside masked bind values and data types.
4. Confirm isolation level, autocommit, and session settings.
5. Obtain the estimated plan; if an actual plan is needed, collect it in a safe environment.
6. Compare estimated rows vs. actual rows, chosen indexes, rows examined, and sorts/joins.
7. Check transaction age and active/idle state.
8. Capture wait events, lock rows, and blocker relationships while the query is waiting.
9. Compare parameters of the slow run against normal runs of the same query digest.
10. Inspect data skew, statistics, indexes, and plan caching.
11. Reproduce with matching parameters against safe data and archive the execution plan.
12. After changing queries, indexes, or config, re-measure plan, wait time, and correctness under concurrent load.

General flow:

```text
Slow query or blocked transaction
                 |
                 v
     Locate query instance/trace
                 |
                 v
    Save SQL template + bind values
                 |
                 v
     Capture plan and chosen index
                 |
                 v
    Compare estimated vs actual rows
                 |
                 v
     Lock wait present at that time?
           /                 \
         Yes                  No
         |                     |
         v                     v
 Find blocker, object,      Analyze scans, joins,
 lock mode & transaction    sorts, I/O, CPU, network
         |                     |
         +----------+----------+
                    |
                    v
     Compare parameters and data skew
                    |
                    v
     Reproduce safely and re-measure
```

## 23. Comparing a Slow Run with a Normal Run

Do not compare total duration alone. Compare runs within the same query family across these dimensions:

| Dimension | Normal Run | Slow Run | Possible Meaning |
|---|---|---|---|
| Bind values | Small tenant, short range | Large tenant, wide range | Different data volume |
| Index/access type | `range`/`ref` | `ALL` or different index | Plan/access path shifted |
| Estimated rows | Close to actual | Large divergence | Stale stats or data skew |
| Actual rows examined | Low | Very high | Wide scan or late filtering |
| Lock wait | None | Long blocker wait | Direct contention |
| Transaction age | Short | Long/idle | Locks potentially held too long |
| Rows returned | Similar | Similar | Small output does not imply small scan |
| Buffers/I/O | High cache hit | High physical reads/temp spill | I/O pressure or working set size |

If duration spiked while plan, actual rows, and buffers stayed similar and wait time rose, the cause is likely contention. If lock wait is zero while rows examined surged, inspect the query plan or parameters. Both can happen together.

## 24. Caution with EXPLAIN ANALYZE on Loaded Systems

`EXPLAIN ANALYZE` is not a read-only metadata command; it executes the SQL statement. For ordinary `SELECT`s, it still consumes CPU/I/O and competes for resources. For locking reads, it acquires locks. For DML, it modifies data unless rolled back—and rollback still does not undo external side effects.

Practical rules:

- Run `EXPLAIN` first to inspect the estimated plan.
- Do not run `EXPLAIN ANALYZE` on production DML merely to inspect a plan.
- Do not run `SELECT ... FOR UPDATE` with `EXPLAIN ANALYZE` in production just to inspect lock footprint.
- Reproduce on staging or a clone with comparable schema, statistics, and data distribution.
- Set statement timeouts and limit concurrency for measurement runs.
- If running in production is unavoidable, get operational approval and verify query impact.
- Document explicitly whether the query was executed or only planned.

## 25. Parameter Logging: Benefits and Risks

Parameter logging helps reproduce plans, yet can expose:

- Emails, phone numbers, addresses, and user identifiers.
- Tokens, secrets, or authentication codes.
- Search terms or sensitive business payloads.
- Payment details or financial records.

Prefer structured application tracing with an allowlist of query names and parameter metadata. Log selectivity buckets instead of raw values—for example, `tenant_size_bucket=large`, `date_range_days=365`, `id_list_size=500`. For values needed to reproduce exact plans, use synthetic or masked data in test environments.

If enabling temporary database parameter logging, set a short duration, narrow scope, strict log-read permissions, and an explicit end date. Turn off extra logging after investigation and enforce retention policies.

## 26. Common Mistakes When Collecting Plans and Parameters

| Mistake | Consequence | Fix |
|---|---|---|
| Saving only SQL with placeholders | Cannot tell which values caused skew or plan shifts | Log masked bind types/values in traces |
| Saving only ad-hoc literal queries | May differ from application prepared statements | Capture exact SQL template and bind mechanism |
| Relying on one plan from tiny staging data | Cardinality and statistics differ from production | Record production data distribution and plans per representative parameter |
| Looking only at query digests | Loses per-execution differences within the same template | Correlate digests with query instances/traces |
| Looking only at `EXPLAIN` | Misses real waits and blockers | Collect transaction and lock telemetry simultaneously |
| Treating `LOCK_TIME` as exact row lock wait | Can misclassify slowdown source | Check data lock wait views and wait events |
| Running `EXPLAIN ANALYZE` on production DML | Can mutate data or add heavy load | Use safe environments and controlled transaction rollback |
| Capturing plans after the query finished | Original statement/parameter instance may be lost | Capture traces and plans early using connection correlation |
| Omitting session settings | Cannot reproduce isolation/timeout/plan behavior | Record settings of the exact session running the query |
| Logging all raw bind values | Leaks sensitive data and bloats logs | Mask, allowlist, bucket, and limit retention |

## 27. Query Contention Evidence Template

You can store an incident dossier using this structure:

```markdown
# Query contention evidence

## Identity
- Incident/run ID:
- Trace/request ID:
- Query name/digest/query ID:
- Database and version:
- Application build:
- Timestamp and time zone:

## Session and transaction
- Connection ID/PID:
- Transaction ID:
- Isolation level:
- Autocommit:
- Transaction start:
- Query start/end:
- Session timeout settings:

## SQL and parameters
- SQL template:
- Bind parameter positions/types:
- Sanitized values or selectivity buckets:
- Prepared statement/generic-custom plan details:

## Schema and plan
- Table DDL/indexes:
- Statistics timestamp:
- Estimated plan artifact:
- Actual plan artifact (if safely collected):
- Estimated vs actual rows:
- Rows examined/sent:
- Buffers/I/O/sort details:

## Contention
- Wait event/type:
- Waiting transaction:
- Blocking transaction:
- Lock object/index/mode:
- Wait duration:
- Blocker state and transaction age:

## Outcome
- Rows affected:
- SQLSTATE/vendor error:
- Commit/rollback result:
- Final data verification:
- Difference from a normal run:

## Limitations and privacy
- Missing evidence:
- Masking applied:
- Collection window/retention:
```

If a field does not apply, record `N/A` with a reason. If data could not be collected, record `not captured` rather than leaving an empty field that readers might misinterpret.

## 28. Collection Checklist

1. Identify query instance, trace ID, and connection ID.
2. Record SQL template and masked bind parameter metadata.
3. Record database version, schema, indexes, and session settings.
4. Capture the estimated plan for the exact statement and parameters.
5. If an actual plan is required, assess impact and run in a safe environment.
6. Record estimated rows, actual rows, loops, buffers/I/O, and rows examined.
7. Capture transaction age, active/idle state, and isolation level.
8. Capture lock/wait edges along with blocker, object, index, and mode.
9. Correlate the query event with transaction logs and application traces.
10. Compare the slow run against a normal run with corresponding parameters.
11. Archive raw artifacts with timestamps while masking sensitive data.
12. Explicitly document any sources missing data or expired retention.

## 29. Self-Check

**Why is a SQL template with `?` placeholders insufficient to reproduce a plan?**

Because bind values and types affect selectivity, implicit conversions, and planner choices. You need the specific run's parameters, at least in masked form or meaningful selectivity buckets.

**What does a query digest tell you, and what does it hide?**

Digests group structurally identical queries to expose query-family statistics. They do not tell you the bind values, connection, transaction, or waits of an individual execution.

**How does `EXPLAIN ANALYZE` differ from `EXPLAIN`?**

`EXPLAIN` generates a plan without running the statement. `EXPLAIN ANALYZE` executes the statement to measure actual rows and timings, so it can consume resources, acquire locks, or modify data depending on the statement.

**Why can a good plan still run slowly under contention?**

The plan may locate the target row quickly yet the transaction still has to wait for locks held by another session. Inspect wait telemetry and blocker relationships.

**Why record isolation level and autocommit alongside the plan?**

They govern visibility, locking read behavior, transaction lifetime, and lock retention. The same SQL and index can behave very differently under concurrency when session settings differ.

**If `pg_stat_statements` shows a slow query family, can it tell you which bind value caused the slowdown?**

Not from digest metrics alone. Correlate with application traces or masked parameter logs to locate the specific query instance and parameters.

**Can you run `EXPLAIN ANALYZE SELECT ... FOR UPDATE` in production just to inspect locks?**

Do not run it carelessly. Executing a locking read acquires locks and can impact other transactions. Use the estimated plan first and reproduce in a safe environment.

**Does seeing zero rows in `data_lock_waits` prove a query was not blocked?**

No. You might have sampled at the wrong time, lacked privileges, or the query might be waiting on a metadata lock or another wait type. Check the right telemetry source and capture timestamp.

Collecting execution plans and parameters is only valuable when tied to the exact run's transaction and wait telemetry. Keep **SQL template, masked bind values/types, plan, schema/statistics, connection identity, and lock telemetry** together in one dossier. This makes it possible to distinguish bad plans from skewed parameters, lock waits from execution time, and slow queries from long-open transactions—while providing clear evidence to reproduce and validate fixes.
