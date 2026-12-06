# Detecting Slow Queries, Long Transactions, and Lock Waits

In the **Observability and Operations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a "slow" query is not necessarily an SQL statement with a poor algorithm. A Java request might take three seconds because it **waited to borrow a connection from the pool**, while the SQL itself ran in a few milliseconds; an `UPDATE` might be fast in isolation yet wait for another transaction to release a lock; or a transaction might sit **idle in transaction**, running no SQL at all while still holding resources and blocking others.

Responsible persistence operations require distinguishing **resource-heavy queries**, **long-running transactions**, and **lock-waiting sessions**, then correlating them with requests, SQL, transactions, connections, and business impact. These signals can appear together, yet each demands different measurements and remediation. Actions like enlarging the connection pool or terminating a blocking session only make sense once root causes and consequences are clear.

This lesson uses Java/JDBC, Spring, and PostgreSQL to demonstrate signal instrumentation, observational queries, diagnostic chains, timeout selection, testing, and recovery. SQL examples focus on built-in PostgreSQL views and functions; **column names, extensions, permissions, and measurement behavior depend on version and configuration**, so verify them on your target system before applying them.

> **Principle:** Never jump to a root cause from a single "SQL took 2 seconds" number. First determine time boundaries, session states, and the type of resource being waited on; only then adjust queries, transactions, or load policies.

## 1. Three Phenomena to Distinguish

| Phenomenon | Working definition | Suggestive signals | What cannot yet be concluded |
| --- | --- | --- | --- |
| **Slow query** | An SQL statement/DB request exceeds its target duration in a given context | Long SQL span, statement statistics, slow-query log | Query plan is definitely bad; latency is purely DB CPU |
| **Long-running transaction** | Elapsed time from transaction start to commit/rollback is prolonged | Old `xact_start`, transaction duration metric, `idle in transaction` state | The entire transaction duration was spent executing SQL |
| **Lock wait** | A process needs a lock that is currently blocked by another conflicting holder | `wait_event_type='Lock'`, blocking PID, lock wait log | The blocker is necessarily executing a "slow" query |

A slow `SELECT` may not wait on any lock at all, instead scanning too many pages, sorting, or transferring large results. A lock-blocked `UPDATE` may use an ideal index yet still finish late. A long transaction may simply be waiting for the client to send the next statement; even while "idle", it can still hold locks and snapshots.

### 1.1. Three Outwardly Similar Requests

```text
Request A / GET report:
  pool acquisition:     4 ms
  SQL execution:        2.4 s (scan/sort/I/O)
  map/serialize:        20 ms

Request B / POST reserve:
  pool acquisition:     6 ms
  SQL execution:        2.2 s (waiting on row lock 2.1 s)
  map/serialize:        10 ms

Request C / GET customer:
  pool acquisition:     2.3 s (pool exhausted)
  SQL execution:        5 ms
  map/serialize:        10 ms
```

All three exhibit multi-second user latency. Yet the respective priorities may be: fixing the query plan, shortening lock hold time, or finding why the connection pool is held too long. These numbers are **illustrative assumptions for diagnostic practice**, not real benchmark results.

## 2. Timeline Diagram from HTTP Request to Database

```mermaid
flowchart TD
    A["HTTP / background job"] --> B["Queue and executor"]
    B --> C["Borrow connection from pool"]
    C --> D["BEGIN / transaction context"]
    D --> E["SQL statement: parse/plan/execute"]
    E --> F["DB wait: lock / I/O / LWLock / client ..."]
    E --> G["SQL result and mapping"]
    G --> H["COMMIT / ROLLBACK"]
    H --> I["Return connection to pool"]
    I --> J["Serialize / HTTP response"]
    D -. "External call inside transaction" .-> K["HTTP, broker, or sleep prolonging transaction"]
```

The diagram splits the path into measurable segments; in reality statements may execute multiple times, perform network I/O, or overlap in duration. Never sum metrics of differing scopes into an absolute total without verified start/end boundaries.

### 2.1. Milestones to Observe

| Milestone | Where to measure | What question does it answer? |
| --- | --- | --- |
| Request duration | HTTP server, worker, or trace | How much latency do users/jobs experience? |
| Queue wait | Executor, rate limiter, job queue | Did the request wait before entering application code? |
| Connection acquisition | HikariCP / pool instrumentation | Was the DB not called yet because the pool could not supply a connection? |
| Statement duration | JDBC/ORM instrumentation, DB logs | How long was the SQL round-trip, and does it include lock waits? |
| Transaction duration | Application transaction instrumentation and DB `xact_start` | How long was the connection/transaction held? |
| Lock/wait type | DB wait events, blocking graph, logs | What is the session waiting on and who might be blocking it? |
| DB execution plan | `EXPLAIN`, `pg_stat_statements` | How is SQL scanning, joining, sorting, and using indexes? |
| Commit outcome | Driver, request ID, DB state | Did the DB confirm commit or is the outcome uncertain? |

**Java-side connection acquisition latency is generally absent from PostgreSQL `Execution Time`**, because SQL has not been sent yet. Reading only `EXPLAIN` can miss the dominant cause of API p99.

### 2.2. Distinguishing Wall Time from CPU Time

An SQL statement taking 1.2 seconds of *elapsed time* does not mean the database spent 1.2 seconds of CPU. It may include:

- Waiting on row, table, or advisory locks.
- Waiting on I/O, buffer coordination, WAL, or synchronous commit.
- Waiting on network transfer or slow client reads.
- Actual planning and CPU execution.
- Waiting on internal resources or other processes.

Therefore, whenever you see a slow-query span, cross-reference **wait events and resource metrics** instead of concluding from duration alone.

## 3. Defining "Slow" by Service Objective

No single global threshold fits every endpoint. A lookup expected in tens of milliseconds and a batch report allowed to run for minutes cannot share an alert threshold.

Classification by operational goal:

| Workload type | What to define | Example alert |
| --- | --- | --- |
| Interactive API | End-to-end latency SLO, throughput, error budget | p95/p99 breaches SLO and timeout rate increases |
| OLTP transaction | Expected transaction/lock hold duration | Transactions holding locks abnormally long for that operation type |
| Batch/ETL | Job deadline, checkpoint, progress | Job stops progressing or holds transactions past limit |
| Migration/DDL | Maintenance window and lock budget | `ALTER` waiting on locks blocks OLTP traffic |
| Background cleanup | Cleanup rate/backlog, replication impact | Cleanup too slow or delete batches hold locks too long |

### 3.1. Both Percentiles and Total Load Matter

A query averaging **3 ms but called 1 million times** can consume more total time and CPU than a rare query taking 2 seconds. Conversely, a query group representing just 1% of traffic with a huge p99 can still ruin the experience of key customers.

Monitor concurrently:

- Call counts, throughput, and error rates.
- Cumulative time by query shape/operation.
- p50, p95, and p99 *request/statement latency* from proper histograms or tracing.
- Lock waits, connection acquisition time, and transaction age.
- CPU, I/O, WAL, replication lag, and post-deploy changes.

**Never compute percentiles by averaging per-machine percentiles.** Aggregate from mergeable distributions/histograms or a well-defined approximation. Database `mean_exec_time` is not p99.

### 3.2. Baselines and Measurement Context

Within the same system, latency can vary across peak hours, large tenants, maintenance, vacuum, or cache warm-up. When reporting "queries are slower today", record the **time window, load, configuration, schema/indexes, application version, and parameter cohorts** for a valid comparison.

When sample counts are tiny or stats were recently reset, a dramatic swing may simply be noise. Pair baseline comparisons with concrete traces of affected requests.

## 4. Observing Running Sessions with `pg_stat_activity`

In PostgreSQL, `pg_stat_activity` shows current backend state and key metadata: PID, database, `application_name`, `state`, `xact_start`, `query_start`, `state_change`, `wait_event_type`, and `wait_event`. It is an **instantaneous snapshot**, not a historical slow-query archive.

Diagnostic query:

```sql
SELECT pid,
       usename,
       application_name,
       state,
       wait_event_type,
       wait_event,
       now() - xact_start AS transaction_age,
       CASE WHEN state = 'active'
            THEN now() - query_start
       END AS active_statement_age,
       CASE WHEN state LIKE 'idle in transaction%'
            THEN now() - state_change
       END AS idle_in_transaction_age,
       pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST, pid;
```

**Meaning of key timestamps:**

- `xact_start`: start time of the current transaction; `NULL` if the backend currently has no open transaction.
- `query_start`: when the currently running query began, **or when the last query began** if the session is not active. Hence the example computes `active_statement_age` only when `state='active'`.
- `state_change`: when the session state last changed; useful to estimate how long it has been idle in a transaction, **distinct** from total transaction age.
- `wait_event_type`, `wait_event`: describe what event category the backend is currently waiting on, not a proven root-cause label.
- `pg_blocking_pids(pid)`: returns PIDs involved in blocking the backend per the lock manager, preferable to manually inferring blocking relationships via a `pg_locks` self-join.

Visibility into other users' session details may be restricted; observation roles like `pg_read_all_stats` carry significant privilege and must be granted per policy. Do not expose full query text broadly, as SQL may contain literals or sensitive data.

### 4.1. Distinguishing `state` from `wait_event_type`

| Situation | What is visible | Explanation to check |
| --- | --- | --- |
| `active`, `wait_event_type='Lock'` | Query is waiting for a lock | Find blockers and lock-holding transactions |
| `active`, `wait_event_type='IO'` | Waiting on an I/O operation | Check block access, storage latency, plan, and load |
| `active`, `wait_event_type='LWLock'` | Waiting on internal synchronization lock | Do not automatically treat as row lock; inspect frequency and context |
| `idle in transaction`, often waiting on `Client` | Transaction is open, backend awaits client | May hold locks/snapshots despite not running SQL |
| `idle in transaction (aborted)` | Transaction errored but not yet rolled back/closed | Application must roll back/close at the proper boundary |
| `active`, `wait_event_type IS NULL` | No wait reported at sample time | May be using CPU or between waits; does not prove "no problem" |
| `idle` | Not executing a query and no open transaction | Likely a pooled connection; do not blame it for holding row locks from a finished transaction |

Wait event names and categories vary across PostgreSQL versions; **do not build dashboards assuming every delay has `wait_event_type='Lock'`**.

### 4.2. Reading `xact_start` and `query_start` in Context

Suppose a session shows:

```text
state:                 idle in transaction
transaction_age:       00:08:10
idle_in_transaction:   00:07:55
last query:            UPDATE inventory SET ...
```

This does not mean the `UPDATE` has been running for over eight minutes. The SQL statement may have finished in 15 seconds, after which the application left the transaction open for nearly eight minutes. **Optimizing the index for that UPDATE will not fix** a long transaction caused by slow Java logic or a client failing to commit/roll back.

Even when `state='active'` and `transaction_age` is high, distinguish a single long query, many sequential queries, or a transaction that waited outside the DB before running the current query.

### 4.3. Avoid Treating One Snapshot as Absolute Truth

`pg_stat_activity` captures one instant when queried. A wait can vanish in milliseconds; a blocker may have committed by the time an engineer opens the dashboard. For intermittent issues:

- Perform bounded sampling over a short interval rather than polling indefinitely.
- Correlate with slow-query logs, pool metrics, and traces.
- Record timestamps, database, PID, and sanitized `application_name`.
- Look for **recurring patterns** and SLO impact, not a single PID in one snapshot.

PIDs can be recycled once a backend exits. Never treat PID as a permanent business identifier; before taking any intervention, **re-verify** the exact session, age, application, and scope.

## 5. Diagnosing Lock Waits: Who Is Waiting on Whom?

An `UPDATE` can take seconds even with a perfect index if it waits for another transaction to release a lock on the same row. PostgreSQL uses many lock types: relation-level, row-level, transaction ID, advisory locks, and internal mechanisms. Do not explain every incident simply as "the table is locked".

### 5.1. Querying Waiter–Blocker Pairs

```sql
SELECT w.pid AS waiting_pid,
       w.application_name AS waiting_app,
       w.wait_event_type,
       w.wait_event,
       now() - w.query_start AS waiting_query_age,
       b.pid AS blocking_pid,
       b.application_name AS blocker_app,
       b.state AS blocker_state,
       now() - b.xact_start AS blocking_transaction_age,
       b.wait_event_type AS blocker_wait_type,
       b.wait_event AS blocker_wait_event
FROM pg_stat_activity AS w
CROSS JOIN LATERAL unnest(pg_blocking_pids(w.pid)) AS x(blocking_pid)
JOIN pg_stat_activity AS b ON b.pid = x.blocking_pid
WHERE w.datname = current_database()
ORDER BY waiting_query_age DESC, w.pid;
```

This retrieves currently blocked sessions and their associated blocking backends. For deeper analysis, inspect lock types in `pg_locks`, redacted query shapes, trace history, and transaction IDs within permitted observability scope.

**Important:** the immediate blocker is not always the *root blocker*. A **wait chain** can form:

```text
Session A: wants lock X, waiting on B
Session B: holds X, waiting on lock Y from C
Session C: holds Y, waiting on no one

A → B → C
```

Merely "killing B because B blocks A" can break business logic while leaving the root cause C untouched. Inspect the **entire blocking chain**, each transaction's state, duration, and intervention authorization.

### 5.2. Why Does `transactionid` Appear Instead of an Obvious Row Lock?

In PostgreSQL, when two transactions update the same row, one backend may wait on the other's **transaction ID** to complete. `pg_stat_activity.wait_event` can appear as `transactionid` rather than a business row name or key.

Therefore:

- Do not assume "no `tuple` lock in `pg_locks`" means there is no row contention.
- `pg_locks` does not directly expose every row-level lock as a table easily joined to business IDs.
- Use `pg_blocking_pids` to find the blocker, then trace the application SQL/transaction to identify the contended business row.
- Multiple blockers may exist, and results shift as locks are granted or sessions end.

### 5.3. What Does `pg_locks` Add?

Example summary of ungranted locks being waited on:

```sql
SELECT locktype,
       mode,
       COUNT(*) AS waiting_count
FROM pg_locks
WHERE NOT granted
GROUP BY locktype, mode
ORDER BY waiting_count DESC, locktype, mode;
```

This helps show whether backends are waiting on `relation`, `transactionid`, `advisory`, or other lock types, but **does not replace the blocking graph** or automatically reveal the business cause.

For instance, a DDL migration requiring a strong table lock may be blocked by an old transaction. Behind the DDL in the lock queue, normal incoming queries can also get stalled. This is **lock queue amplification**: fast statements get blocked behind a single operation waiting for or holding a strong lock.

### 5.4. Deadlocks Are Not Ordinary Lock Waits

A **deadlock** is a wait cycle that cannot resolve simply by waiting longer:

```text
Tx A: holds lock on row 1, needs lock on row 2
Tx B: holds lock on row 2, needs lock on row 1
```

PostgreSQL runs a deadlock detector and aborts one transaction, typically returning SQLSTATE `40P01`. The application must roll back the failed transaction and, if retrying, **re-execute the entire business unit in a fresh transaction**, re-reading current data. Mocking a thrown `DeadlockException` does not prove database lock ordering is correct.

Do not confuse `deadlock_timeout` with "automatically cancel any query waiting on a lock longer than this threshold". That setting controls the delay before checking for deadlocks (and logging lock waits when enabled); **`lock_timeout` is what caps lock wait duration** where supported.

## 6. Long Transactions: Risky Even Without Slow Queries

A transaction starts when the application/DB opens a boundary and ends only on commit or rollback. Meanwhile, the database may retain row/table locks, snapshots, and MVCC visibility state depending on operations and isolation level.

### 6.1. `idle in transaction` Demands Investigation

A common pattern:

```java
@Transactional
public void reserveAndNotify(long productId, int quantity) {
    inventory.reserve(productId, quantity);
    externalPaymentClient.callRemoteService(); // Network wait.
    orders.createOrder(productId, quantity);
}
```

If the network call takes 5 seconds, **the DB transaction and locks from `reserve` may remain held** throughout. The thread or virtual thread is waiting on HTTP, while PostgreSQL sees the backend as **idle in transaction**, waiting for the client's next command.

Consequences:

- Concurrent transactions updating the same inventory get blocked.
- Pool connections remain occupied, raising acquisition waits for other requests.
- Transactions holding old snapshots can block MVCC dead-tuple cleanup, contributing to bloat.
- Higher risk of timeouts, deadlocks, or client disconnects before completion.

**Do not equate all long transactions with bugs:** some batches or migrations are intentionally long. However, they require expected durations, lock budgets, safe abort paths, and separation from aggregated OLTP dashboards.

### 6.2. Query Pattern for Finding Long Transactions

```sql
SELECT pid,
       application_name,
       state,
       wait_event_type,
       wait_event,
       now() - xact_start AS transaction_age,
       now() - state_change AS time_since_state_change
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
  AND now() - xact_start > interval '30 seconds'
ORDER BY xact_start;
```

`30 seconds` is purely an **illustrative threshold**, not a universal PostgreSQL safe limit. For OLTP transactions expected to finish under 100 ms, 30 seconds is abnormal; for multi-minute batches, it may be normal. Group alerts by **application, operation, and workload type**.

### 6.3. When Long Transactions Affect Vacuum

PostgreSQL MVCC must retain row versions still potentially visible to active snapshots. A long-running transaction or other old-horizon holder can, under corresponding conditions, prevent VACUUM from reclaiming dead tuples. Yet **not every long idle session holds an old snapshot blocking cleanup identically**; it depends on isolation level, prior statements, replication slots, and `xmin` retention mechanisms.

Inspect actual data and horizon holders before concluding vacuum is blocked. If millions of rows were deleted via `DELETE` without table file size shrinking, remember VACUUM generally **reclaims space for internal reuse within the table**, rather than immediately returning file space to the operating system.

### 6.4. Long Transactions from Doing Too Much in One Commit

A batch running `UPDATE` across millions of rows in a single transaction can:

- Generate massive WAL and cause replication backlogs.
- Hold locks long and make rollback very expensive on failure.
- Stall OLTP requests.
- Trigger I/O bursts and memory pressure.

You can split batches using checkpoints and chunked commits if business semantics allow. However, splitting one atomic transaction into multiple transactions **changes atomicity guarantees**; design idempotency, intermediate states, and resumability rather than simply adding `COMMIT` inside a loop.

## 7. Finding Expensive SQL Shapes with `pg_stat_statements`

While `pg_stat_activity` reflects **currently active** state, the `pg_stat_statements` extension aggregates statistics by **query shape**, including call counts, total execution time, mean execution time, rows, and block counters.

When the extension is installed and enabled per version/configuration:

```sql
SELECT queryid,
       calls,
       ROUND(total_exec_time::numeric, 1) AS total_exec_ms,
       ROUND(mean_exec_time::numeric, 2) AS mean_exec_ms,
       rows,
       shared_blks_hit,
       shared_blks_read
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

This extension and its visibility are **not automatically available** on every PostgreSQL instance. Some environments require `shared_preload_libraries`, `CREATE EXTENSION`, and a managed restart; never enable it or reset stats in production outside operational change procedures.

### 7.1. Top by Total Time vs. Top by Mean Time Ask Different Questions

| Query pattern | Hypothetical calls | Mean | Total execution time | Hint |
| --- | ---: | ---: | ---: | --- |
| `SELECT profile WHERE id=?` | 1,000,000 | 3 ms | 3,000 s | Fast individually, huge cumulative cost |
| `SELECT report ...` | 100 | 1,500 ms | 150 s | Rare, but each report request is slow |
| `UPDATE inventory WHERE id=?` | 20,000 | 25 ms | 500 s | Check lock waits, write contention, and SQL |

Numbers illustrate prioritization. If the report SLO allows several seconds, it may not be an incident. If a 3 ms lookup is called excessively due to an **N+1 query**, reducing round-trips matters more than shaving microseconds off an already fast query.

Never rank purely by `mean_exec_time`, which is distorted by small sample sizes or high variance. Nor should you equate `total_exec_time` with pure CPU time: total execution time includes observable wait phases.

### 7.2. Limitations of `pg_stat_statements`

- Statistics are **aggregated** by query identifier/shape and context, not an individual per-execution log.
- Bind parameter values are normally not retained per execution; `WHERE tenant_id=$1` mixes vastly different tenants together.
- `queryid` should not be treated as an immutable ID across PostgreSQL versions, schema changes, or config updates.
- Metrics depend on reset timestamps, tracking settings, and table size limits; infrequent queries may be evicted.
- PostgreSQL execution time and Java JDBC round-trip duration measure different scopes; network, connection acquisition, and mapping may lie outside.
- One normalized query can have **different execution plans** for different parameter values, especially under data skew.

To locate **hot tenants or hot keys**, use controlled application instrumentation or filtered traces—do not log every email, payment ID, or SQL bind value just to find hotspots.

### 7.3. What Do `shared_blks_hit` and `shared_blks_read` Mean?

`shared_blks_hit` counts blocks found in PostgreSQL shared buffers, while `shared_blks_read` counts blocks read into shared buffers. **`shared_blks_read` does not necessarily equal physical disk reads**, as the filesystem/OS page cache may satisfy them.

To measure I/O latency, consider timing statistics with `track_io_timing` enabled per policy and version-appropriate I/O views. Instrumentation can add overhead; benchmark and evaluate before enabling broadly.

## 8. From "Slow Query" to Execution Plan: `EXPLAIN`

Once you pinpoint a high-latency query shape or request, the next step is **explaining the work the DB performs**. `EXPLAIN` shows the estimated plan; `EXPLAIN (ANALYZE, BUFFERS)` executes the SQL and reports observed runtime metrics.

Example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, created_at
FROM orders
WHERE tenant_id = 42
  AND status = 'PENDING'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

This is a read query with synthetic values. **Never run `EXPLAIN ANALYZE` carelessly on `UPDATE`/`DELETE`/`INSERT` in production**, because PostgreSQL **executes** the statement. Even inside a rolled-back transaction, external side effects, sequence advances, or runtime lock contention can occur; prefer a test environment with representative data.

### 8.1. Signals to Read in an Execution Plan

| Signal | Question to ask | Common mistake |
| --- | --- | --- |
| Estimated `rows` vs. `actual rows` | Did the optimizer estimate data cardinality accurately? | Assuming every mismatch means a missing index |
| `loops` | How many times did the node execute? | Overlooking excessive N+1 / nested-loop iterations |
| `Seq Scan` / `Index Scan` / `Bitmap` | Which access path did PostgreSQL pick and why? | Claiming `Seq Scan` is always a bug |
| `Sort` / `Hash` / `Aggregate` | Are intermediate steps spilling memory/I/O? | Looking only at the top node or total time |
| `Buffers: shared hit/read` | Which nodes touch the most blocks? | Assuming `hit=0` proves slow disk |
| `actual time` | Which node/branch consumes the most elapsed time? | Summing parent and child times as independent costs |
| `Planning Time` | Is query planning significant? | Confusing total request time with query execution time |
| `Execution Time` | How long did SQL execution take in the test? | Assuming it includes Java pool wait time |

Numbers in a plan tree are not independent durations: parent times generally include child work. `actual time` also scales with `loops`; follow PostgreSQL plan semantics rather than adding numbers blindly.

### 8.2. Testing Plans with Representative Data and Parameters

A great plan for `tenant_id=42` may perform poorly when `tenant_id=1` owns 80% of the table. Parameterized SQL may use custom or generic plans depending on prepared-statement handling and planner/driver behavior; never conclude all production traffic behaves identically from one `EXPLAIN` with sample literals.

Recommended approach:

1. Identify parameter cohorts behind slow p99 via privacy-safe tracing.
2. Use data, statistics, and schemas closely matching production workload.
3. Compare row estimates against actual rows, block counts, and join strategies.
4. Test hypotheses—indexes, SQL rewrites, keyset pagination, or extended statistics—in a controlled environment.
5. Re-run across diverse parameter cohorts, concurrency levels, and realistic load.
6. Verify write and index maintenance overhead, not just `SELECT` speed.

If a query runs fast in isolation yet slows down under load, measure lock waits and pool contention **before blaming the query plan**.

### 8.3. Does `EXPLAIN` Observe Lock Waits?

`EXPLAIN ANALYZE` can be slowed by locking, I/O, system load, and other runtime factors, yet it **is not a full wait-chain analyzer**. An update blocked by another transaction simply looks like a slow node; identifying the blocker requires `pg_stat_activity`, `pg_blocking_pids`, lock-wait logs, and tracing.

Do not try to fix row lock contention by "forcing an index scan" when the `UPDATE` already locates the exact row instantly and is **waiting for another transaction to commit**.

## 9. Slow-Query and Lock-Wait Logs: Capturing Historical Evidence

Activity views are snapshots; logs preserve an **event history** for post-incident analysis. PostgreSQL provides logging mechanisms depending on version and configuration, including:

| Setting / tool | Role | Notes |
| --- | --- | --- |
| `log_min_duration_statement` | Logs SQL exceeding a duration threshold | Can generate high volume and expose literals; bound threshold and scope |
| `log_lock_waits` | Logs sessions waiting on locks past the check threshold | Understand its link to `deadlock_timeout`; does not cover every wait type |
| `deadlock_timeout` | Delay before running deadlock detection | Not an automatic lock wait timeout |
| `log_line_prefix` or structured logging | Adds timestamp, PID, session/application/context | Avoid inadvertently outputting sensitive data |
| `auto_explain` | Logs execution plans above a threshold with configurable detail | Heavy instrumentation adds overhead; control activation scope |
| `pg_stat_statements` | Aggregates costs across calls | Does not replace per-request logs or p99 histograms |

### 9.1. Choosing Thresholds by Workload Type

Illustrative **policy example**, not literal configuration syntax to copy verbatim:

```text
OLTP lookup:
  log statements > threshold derived from SLO/baseline

Batch reporting:
  separate threshold, tagged with job id and query family

Lock monitoring:
  enable lock wait logging during authorized investigation windows
  monitor deadlock_timeout and log volume/overhead

Post-incident:
  revert verbose logging back to normal operational levels
```

Setting thresholds very low on a busy DB can produce thousands of logs/s, spike disk I/O, leak sensitive literals, and worsen an outage. Never enable unrestricted full bind-parameter logging or detailed SQL tracing permanently in production.

### 9.2. Logs Must Aid Correlation Without Leaking Payloads

When logging in Java, include **operation name, request/trace ID, elapsed time, error class/SQLSTATE, transaction state, and allowed shard/region**, while avoiding raw SQL literals, passwords, tokens, emails, or `toString()` objects containing PII.

Example sanitized structured log event:

```json
{
  "event": "persistence_statement_slow",
  "operation": "reserve_inventory",
  "traceId": "e317a1f0c8f54b5e",
  "dbSystem": "postgresql",
  "queryShape": "UPDATE inventory WHERE product_id=?",
  "elapsedMs": 1420,
  "outcome": "timeout",
  "sqlStateClass": "55"
}
```

These values are illustrative and do not imply SQLSTATE class `55` results from every timeout: PostgreSQL emits different codes per failure mode. **Never map every timeout to one SQLSTATE or one rollback conclusion.**

### 9.3. Query Expiration Is Not Always Transaction Completion

When a statement is canceled by timeout, the transaction may enter an aborted state requiring **rollback** before the connection can be reused. `statement_timeout`, `lock_timeout`, and HTTP/driver timeouts interrupt different phases; a statement-canceled log does not prove the application rolled back cleanly or returned a healthy connection to the pool.

Inspect errors at the Java boundary, transaction manager behavior, session state in `pg_stat_activity`, and committed data if the prior outcome was uncertain.

## 10. Java/JDBC Instrumentation: Observing Accurate Time Boundaries

In Java applications, **application-layer tracing and metrics** answer questions PostgreSQL cannot know: whether a request waited in an executor, waited on the pool, sent multiple SQL statements, spent time mapping results, or made an external HTTP call while holding a transaction open.

### 10.1. Timing Operations with the Right Clock

A simple example:

```java
public OrderView getOrder(long tenantId, long orderId) {
    long startNs = System.nanoTime();
    String outcome = "success";

    try {
        return orderRepository.findVisibleById(tenantId, orderId);
    } catch (RuntimeException error) {
        outcome = "error";
        throw error;
    } finally {
        long elapsedNs = System.nanoTime() - startNs;
        metrics.recordDuration(
            "order_repository_read", outcome, elapsedNs
        );
    }
}
```

`metrics` and `orderRepository` are hypothetical abstractions. `System.nanoTime()` is suited for measuring **elapsed duration inside a single process**, not as a wall-clock timestamp to compare directly against the DB host's clock. The `finally` block measures **wrapper duration**, which may combine pool wait, round-trip, mapping, and anything else the repository invokes without separating them.

If this method runs inside a Spring transaction and returns before the proxy commits, this timer **does not measure full transaction duration**. To capture full transaction time, instrument at the transaction manager/proxy boundary or lifecycle callback, ensuring the end timestamp is recorded **after commit/rollback**.

### 10.2. Timing Connection Acquisition

In plain JDBC, you can measure connection borrowing:

```java
public Connection borrowConnection() throws SQLException {
    long started = System.nanoTime();
    try {
        return dataSource.getConnection();
    } finally {
        metrics.recordDuration(
            "db_connection_acquire",
            System.nanoTime() - started
        );
    }
}
```

This illustrative snippet needs outcome classification and connection release handling by the caller. In Spring/JPA applications, the framework may **borrow connections lazily** or bind them to a transaction; manually wrapping `getConnection()` in the wrong layer can mismeasure or open connections outside the transaction.

Use metrics provided by your pool implementation where available, and check application points before and after borrow. When acquisition time spikes, do not immediately blame DB CPU: consider connection leaks, long-held transactions, an undersized pool, or unthrottled concurrency.

### 10.3. Tag Traces with Query Shapes, Not Full Parameters

A useful trace:

```text
trace: POST /orders/{id}/confirm
  ├─ authentication:                3 ms
  ├─ transaction/service:        1850 ms
  │    ├─ acquire connection:      6 ms
  │    ├─ UPDATE order:         1730 ms
  │    │    └─ DB lock wait (observed)
  │    ├─ INSERT outbox:           8 ms
  │    └─ COMMIT:                20 ms
  └─ HTTP serialization:           2 ms
```

These numbers are examples. When a trace shows a 1.7-second SQL span and the DB shows a corresponding `Lock` wait, that is far stronger evidence than saying "the API is slow because of PostgreSQL".

Useful span metadata (per conventions and security policy):

- Standardized business operation name, e.g., `confirm_order`.
- DB system, database alias, or internally permitted logical cluster/region.
- Statement/query shape or fingerprint **stripped of sensitive literals**.
- Error class/SQLSTATE and result row count where appropriate.
- Trace/context ID to correlate application logs and DB samples from the same window.
- Transaction state/outcome on a signal with the right measurement boundary.

Never put emails, payment tokens, raw SQL parameters, or high-cardinality tenant/customer IDs into **metric labels**. Traces and logs may carry richer details, but still require sampling, retention limits, access controls, and redaction.

### 10.4. Session Naming in PostgreSQL

Setting `application_name` at the service or pool level links DB sessions to workloads like `orders-api` or `billing-worker`. Avoid injecting per-request IDs or emails into `application_name` on every query if doing so causes leaks, churn, or stale metadata persisting across pooled connection reuse.

When pooling, remember **session state can survive across checkouts** if you manually set session variables without resetting them. Avoid code that mutates `search_path`, role, timeouts, or `application_name` without proper lifecycle resets; such bugs can leak across tenants on subsequent requests.

## 11. Connection Pools Can Cause "Slow Queries" Before a Query Even Starts

Suppose HikariCP has 20 connections, and 20 transactions are all holding connections while waiting on a payment provider. Then 100 incoming requests must queue in the pool, even though PostgreSQL CPU is largely idle.

Key metric groups to watch:

| Pool metric (exact names vary by library) | Interpretation |
| --- | --- |
| Active/borrowed connections | How many connections are currently held by the application |
| Idle connections | How many connections are free to borrow at sample time |
| Pending/waiting threads | How many requests are waiting for a connection |
| Acquisition duration | Time spent waiting to obtain a connection |
| Connection timeout count | Number of times the pool failed to grant a connection before deadline |
| Usage/checkout duration | Time a connection remains borrowed before return |
| Pool size/max | Concurrency limit for one instance, not the whole system |

HikariCP leak detection warns when a connection is held past a threshold, **but not every warning proves a permanent leak**. A legitimate long transaction can trigger it too. Inspect stack traces, requests, transaction boundaries, and whether the connection eventually returns.

### 11.1. When Raising `maximumPoolSize` Makes Things Worse

Suppose 20 transactions simultaneously `UPDATE` the same `inventory` row, contending on its row lock. Raising the pool to 100 lets 80 more transactions enter the DB and **wait on the same lock**, increasing p99 and DB session count without increasing throughput through the critical section.

Choose pool size based on:

1. Total DB connection limit after accounting for **all instances**, workers, migrations, and operational tools.
2. Actual connection hold times and how many independent queries can run concurrently.
3. Lock wait ratio, I/O, CPU, and p95/p99 of the workload.
4. Traffic bursts, timeouts, and application backlog capacity.

Java virtual threads do not increase physical DB connections. 10,000 virtual threads borrowing from a 20-connection pool will still wait/queue; **virtual threads do not eliminate row locks or disk bandwidth limits**.

### 11.2. Incorrect Transaction Scope in Spring

An anti-pattern to avoid:

```java
@Transactional
public void processOrder(OrderRequest request) {
    inventory.reserve(request);
    fraudApi.check(request);      // Remote call may take seconds.
    emailGateway.notify(request); // External side effect.
    orders.persist(request);
}
```

Here, external calls prolong the transaction and hold locks. Nor do they **automatically roll back** with the database if the DB transaction fails after an email was already sent.

Design improvements:

- Move validation that does not require DB locks outside the transaction.
- Scope the transaction strictly around operations that **must commit atomically**.
- Record an outbox entry or workflow state inside the same transaction for post-commit side effects.
- Handle payment/email asynchronously via workers or protocols with proper idempotency and reconciliation.

Do not simply slap `@Async` inside a transaction and assume it is solved: transaction context, connection ownership, and commit ordering of async tasks must be explicitly designed.

### 11.3. Diagnosing Bottleneck Order

```text
API p99 rises
  ├── Pool pending rises first, few active DB queries
  │      → investigate checkout duration, connection leaks/long transactions
  ├── DB active queries and CPU/I/O rise, pool pending rises afterward
  │      → investigate query cost and DB capacity first
  └── DB Lock waits rise, many requests target the same table/key
         → investigate blockers, transaction scope, and write contention
```

In real incidents, symptoms can form feedback loops: slow queries keep connections held longer, exhausting the pool; pool exhaustion increases request queues; retries add even more DB load. Identify the **earliest actionable bottleneck** rather than treating only the downstream symptom.

## 12. Timeouts and Transaction Budgets: Guardrails, Not Error Hiders

Different timeouts protect different boundaries:

| Timeout / budget | Typical scope | Does not automatically solve |
| --- | --- | --- |
| HTTP/request deadline | Entire request from receipt to response | Already-sent SQL may continue or leave commit outcome unknown |
| Executor/queue timeout | Wait time before execution starts | DB locks or query plans |
| Connection pool timeout | Wait time to borrow a connection | Transactions holding connections too long |
| JDBC query/driver timeout | Client-side cap on SQL/network call | Does not guarantee every commit error rolled back |
| PostgreSQL `statement_timeout` | Statement duration per DB config | Does not bound non-DB work or multi-statement transactions |
| PostgreSQL `lock_timeout` | Wait time to acquire a lock where supported | Does not bound CPU/I/O once lock is acquired |
| `idle_in_transaction_session_timeout` | Session sitting idle inside an open transaction | Active transactions or CPU-bound queries |
| Application transaction budget | Allowed transaction lifetime | Does not replace DB/driver timeouts or transaction cleanup |

Illustrative example **inside a controlled JDBC/SQL transaction**:

```sql
BEGIN;
SET LOCAL lock_timeout = '500ms';
SET LOCAL statement_timeout = '3s';

UPDATE inventory
SET available = available - 1
WHERE product_id = 101
  AND available >= 1;

COMMIT;
```

`SET LOCAL` applies only to the current transaction and resets when the transaction ends per command semantics, helping prevent settings from leaking to the next pooled request. The example uses synthetic IDs and must check **affected rows**. In Spring applications managed by a transaction manager, do not issue raw `BEGIN`/`COMMIT` when the framework owns the connection; use compatible transaction mechanisms.

If `statement_timeout` is shorter than or equal to `lock_timeout`, the statement may abort with a statement timeout before `lock_timeout` provides a clear signal. Order timeouts coherently around SLOs, recovery times, and allowed error modes.

### 12.1. When a Statement Is Canceled

PostgreSQL puts an active transaction into an **aborted** state after an SQL error; the application must roll back or end the transaction properly. If a `Connection` returns to the pool without cleanup, subsequent requests can fail with "current transaction is aborted" or unexpected session state.

In Spring, understand rollback rules and exception types; `@Transactional(timeout=...)` depends on the transaction manager and participating statements, **not guaranteeing an HTTP request will terminate at that exact millisecond in every scenario**.

### 12.2. When `COMMIT` Outcome Is Unknown

```text
Java sends COMMIT
DB commits successfully
Network drops before ACK
JDBC throws SQLException/timeout
```

The client **cannot assume the DB definitely rolled back** from the exception alone. Retrying an order creation or charge with a new ID can duplicate side effects. Maintain durable request/operation IDs, idempotent commands, and reconciliation against the authoritative source.

That is why a runbook saying "retry every timeout three times" is dangerous for writes with side effects. Retries must distinguish **transactions explicitly rolled back by the DB**, **retryable conflicts in a fresh transaction**, and **unknown commit outcomes**.

## 13. Building Actionable Dashboards and Alerts

Dashboards showing only CPU and total connection counts struggle to separate slow queries, long transactions, and lock waits. Provide a **top-down view from requests to the DB**, separating performance signals from correctness signals:

| Layer | Recommended signals | Purpose |
| --- | --- | --- |
| API / worker | Throughput, error rate, p50/p95/p99 latency, queue length | Identify which users/jobs are impacted |
| Connection pool | Active, idle, pending, acquisition duration, checkout duration | Spot pool exhaustion and long connection holds |
| DB statements | Calls, total/mean execution time, slow-query count | Find resource-intensive query families |
| Transactions | Active transaction age, idle-in-transaction age, rollback count | Spot oversized scopes and abandoned transactions |
| Locks | Waiting backends, wait duration, blocker counts, deadlocks | Detect contention and blocking chains |
| Compute/storage | CPU, I/O latency, buffer activity, WAL/checkpoint signals | Separate query cost from resource saturation |
| Replication/vacuum | Lag, dead tuples, vacuum progress, `xmin` retention if available | Detect long-term impacts of long transactions |
| Application correctness | Duplicate requests, retries, ambiguous commits, outbox backlog | Prevent fixing performance by breaking idempotency |

Not every metric exists in every DB or needs high-resolution retention. Pick signals tied to **actions** with sensible retention, instead of attaching millions of tenant/query/request ID labels to metrics.

### 13.1. Alert on Impact, Not a Single PID

One session waiting 500 ms on a lock may be normal during a planned migration, whereas 20 `POST /reserve` requests timing out on the same blocker is a priority incident. Combine conditions:

- SLO/error-budget burn impact.
- Affected request count and ratio of waiting sessions.
- Wait/transaction duration compared to that operation's baseline.
- Pending connections and cascading failure risk.
- Declared workload class (interactive vs. batch vs. migration).

Example policy expression:

```text
IF (API p99 breaches SLO across multiple measurement windows)
AND (lock-wait sessions / active sessions rises significantly)
THEN classify incident under "DB contention"
     + link blocking graph dashboard and pool metrics
```

Parameters like "multiple windows" and "significantly" must be calibrated from real workloads and SLOs, not hardcoded across all services. Alerting purely on `transaction_age > 30s` creates noisy false alarms whenever valid batch jobs run longer.

### 13.2. Observing by Shard, Tenant, and Query Type

In multi-instance/sharded systems or multi-tenant apps, cluster-wide averages can hide an overloaded shard. Distinguish at least:

- Cluster/role (primary, replica) and region/shard using a stable taxonomy.
- Standardized use-case/query-family names.
- Read vs. write, interactive vs. batch.
- Contended business operation group (inventory, payment, reporting), avoiding raw customer IDs in metric labels.

Fine-grained per-key diagnostics can use **bounded heavy-hitter sampling** or traces with appropriate permissions and retention. For sensitive business metrics, even knowing which tenant generates high traffic may require access protection.

### 13.3. Clock Skew Between Java and the DB

Java traces use application clocks, while PostgreSQL `now()`, log timestamps, and metric backends use their own clocks. When correlating an incident:

1. Ensure hosts maintain reasonable clock synchronization.
2. Record trace IDs, explicit timezones, and sampling timestamps.
3. Never compare `System.nanoTime()` directly against server wall-clock timestamps.
4. When two events sit milliseconds apart, account for clock skew before asserting event A preceded event B.

In PostgreSQL, `now()` returns the start time of the current transaction; in standalone diagnostic snapshot queries it usually suffices for relative ages. If you need advancing wall time inside **the same long transaction**, understand the difference between `now()`/`transaction_timestamp()` and `clock_timestamp()`.

## 14. Runbook: Triaging and Resolving a Persistence Incident

When API p99 rises or timeouts appear, follow a structured flow:

```mermaid
flowchart TD
    A["API p99 / errors rising"] --> B{"Pool acquisition wait rising?"}
    B -->|Yes| C["Check checkout duration, pool leak, long tx"]
    B -->|No / unclear| D{"DB sessions waiting on Lock?"}
    D -->|Yes| E["Fetch waiter→blocker graph + xact age"]
    D -->|No| F{"Query cost / I/O / CPU rising?"}
    F -->|Yes| G["pg_stat_statements + EXPLAIN + I/O"]
    F -->|No / unclear| H["Check queues, network, client, replica, logs"]
    C --> I["Verify root cause and scope"]
    E --> I
    G --> I
    H --> I
    I --> J["Choose least destructive mitigation"]
    J --> K["Re-measure SLOs, errors, locks, data"]
```

### Step 1 — Confirm Impact

Identify which endpoints or background jobs are slow, when it began, and whether it aligns with a deploy, migration, or traffic spike. Capture throughput, p95/p99, error rates, request deadlines, queues, and pool metrics. Verify the exact primary/replica/shard serving the workload so you do not inspect the wrong environment.

### Step 2 — Capture State Before Changing Anything

Snapshot `pg_stat_activity`, the blocking graph, `pg_locks`, and relevant dashboards with clear timestamps. Minimize raw query literals; store evidence in an access-controlled incident system.

For chains like `A→B→C`, trace to root blocker C and **inspect what its transaction is doing, who owns it, rollback implications, and business state**. A planned migration blocker has a very different runbook from a worker bug that forgot to commit.

### Step 3 — Separate the Three Diagnostic Branches

| Finding | Primary hypothesis | Next checks |
| --- | --- | --- |
| High pool pending, few active DB queries | Overly long transaction checkouts or pool/connection leaks | Checkout duration, stack/traces, `idle in transaction`, instance count |
| Long active SQL queries, minimal lock waits | Scans/joins/sorts/I/O/CPU or network transfer | `pg_stat_statements`, plans, buffers, I/O, row counts |
| Many `Lock` waits sharing a blocker | Long lock-holding transaction or DDL lock queue | `pg_blocking_pids`, `xact_age`, app owner, lock modes |
| Slow-query logs spike post-deploy | SQL shape, parameter, index, or schema change | Compare baselines, query plans, and data distribution |
| Only read replicas are slow/stale | Replication/redo lag or replica saturation | Replica lag, apply state, replica-specific workload |
| Many `idle in transaction` sessions | Incorrect code/connection lifecycle or external wait | Trace transactions, `@Transactional` scope, pool usage |
| Deadlock `40P01` errors rising | Concurrent transactions acquiring locks in differing orders | Deadlock logs, SQL ordering in transactions, retry policy |

### Step 4 — Choose Bounded Interventions

Prefer **low-risk, reversible** actions:

1. Throttle batch or background workloads contending with OLTP.
2. Enforce bounded queues/admission control and curb retry storms.
3. Narrow transaction scopes and decouple external calls if code is holding locks.
4. Fix queries/indexes when backed by plan evidence.
5. Reschedule migrations/DDL or switch to low-lock rollout strategies outside peak hours.
6. Only consider canceling queries or terminating backends once owner, operation type, and rollback consequences are verified.

Never enlarge pool sizes, create production indexes, or kill random backends before understanding the cost. Any of those can make the system **slower** or disrupt in-flight data/operations.

### Step 5 — Verify After Mitigation

After intervening, confirm:

- API p95/p99, error rate, and throughput have stabilized.
- Pool pending, lock waits, and transaction ages dropped.
- DB CPU/I/O/WAL/replication lag did not become a new bottleneck.
- Any aborted/timed-out transactions rolled back cleanly or were safely reconciled.
- No orders, inventory, or payments were duplicated by retries.
- Background jobs, outbox relays, and ETL resume draining backlog safely.

Record **before-and-after signals** and exact actions taken for the postmortem, rather than writing "restarted DB, fixed".

## 15. Intervening on Blocking Sessions: When and What Risks?

PostgreSQL provides administrative functions such as `pg_cancel_backend(pid)` to request canceling a running query and `pg_terminate_backend(pid)` to terminate a session. They differ in scope, require appropriate privileges, and must follow an approved runbook.

### 15.1. `cancel` vs. `terminate`

| Measure | Typical effect | Risks to weigh |
| --- | --- | --- |
| Have the application cleanly finish/roll back | Preserves business logic | Ineffective if app is hung or disconnected |
| Cancel running query | Requests DB to abort current statement; may leave transaction aborted | Does not automatically release all locks; still requires rollback/cleanup |
| Terminate backend | Ends session; uncommitted transaction normally rolls back on cleanup | Disrupts request, rollback can be costly, retries may duplicate side effects |
| Stop job/batch owner | Stops upstream load and prevents new requests | Must understand checkpoints, partial progress, and resume behavior |

Never state "canceling the query immediately frees all locks": until the transaction ends, locks may remain held per DB semantics; the application must roll back or the session must be cleaned up. Terminating a session also does not undo already-sent emails, HTTP calls, or broker events.

### 15.2. Pre-Intervention Checklist

Operational checklist:

1. Confirm the **exact cluster/database/PID** and workload owner; re-check the PID right before acting because PIDs can exit and be recycled.
2. Inspect state, transaction age, blockers, and SQL category without pasting raw PII into chat or tickets.
3. Verify whether the transaction handles charges, ledger entries, migrations, or critical batches.
4. Prefer stopping the work cleanly from the application if safe control exists.
5. Notify the owner/incident commander if termination could trigger a heavy rollback.
6. Use least privilege; log who acted, when, and why for auditing.
7. Afterward, confirm locks cleared, the pool recovered, and business state is reconciled.

**Never auto-terminate every transaction exceeding 30 seconds.** Systems can have valid long batches, and rolling back a huge transaction can consume heavy time, disk, and WAL. For writes with uncertain outcomes, reconciliation by operation ID is mandatory before destructive retries.

### 15.3. Long-Term Preventive Measures

- Keep transactions short; avoid external network calls while holding locks whenever designs allow.
- Acquire locks in a consistent order across workflows to reduce deadlocks.
- Use conditional updates or optimistic versioning to protect invariants.
- Bound batch sizes, enforce workload admission control, and set use-case-appropriate transaction/query timeouts.
- Isolate background/batch traffic from interactive OLTP traffic where needed.
- Govern schema migrations with lock budgets, wait monitoring, and rollback plans.
- Bound retries with jitter, idempotency, and ambiguous-commit reconciliation.
- Include `application_name`, trace instrumentation, and metrics from initial design—not only during incidents.

## 16. Real-World Scenarios: Same Latency, Different Fixes

### 16.1. Scenario A — Order List Slow Due to Query Plan

Symptoms:

```text
GET /orders?status=PENDING
  - p99 rises from baseline to 2.5s
  - pool pending is low
  - no significant Lock waits
  - CPU and shared block reads rise
```

The application executes:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PENDING'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

`pg_stat_statements` shows this query shape dominates total execution time, and `EXPLAIN (ANALYZE, BUFFERS)` on representative test data shows heavy row processing and sorting. The hypothesis is an unsuitable index or skewed statistics.

A **candidate** index, not a blind default:

```sql
CREATE INDEX orders_tenant_status_recent_idx
ON orders (tenant_id, status, created_at DESC, id DESC);
```

Before deploying, check write overhead, bloat, redundant indexes, pagination ordering, and selectivity. If `status='PENDING'` covers most of the table, or the query matches a large fraction of rows, the index may not help. Never copy an index name from a guide straight to production without testing plans on your real schema.

**Diagnostic conclusion:** evidence points to query cost/plan rather than lock waits. Focus on SQL, access paths, and statistics/query design—not enlarging the pool.

### 16.2. Scenario B — Inventory Reservation Blocked by a Transaction Making HTTP Calls

Symptoms:

```text
POST /inventory/reserve p99 climbs to 4s
pg_stat_activity: many sessions waiting on Lock/transactionid
pg_blocking_pids: all point to one root blocker
root blocker: idle in transaction, xact_age ~30s
pool active near max, pending rising
```

The blocker's trace shows:

```text
BEGIN
UPDATE inventory WHERE product_id=101
CALL payment gateway: 28s
COMMIT
```

The `UPDATE` uses the primary key efficiently; adding indexes will not stop the transaction from holding locks while waiting on HTTP. Remediation:

1. Throttle/limit concurrent reservations on hot products if needed to protect the service.
2. Move the payment call into an async workflow after a short DB transaction using durable state, outbox, and idempotency.
3. Apply timeouts and operational decisions to the current blocker; never terminate blindly if the payment outcome is unclear.
4. Monitor transaction age, lock waits, pool pending, inventory levels, and retries.

**Invariant:** even while reducing latency, never oversell inventory; reservations must use conditional updates or an equivalent authoritative protocol.

### 16.3. Scenario C — `idle in transaction (aborted)` After an `SQLException`

A JDBC service does:

```text
BEGIN
INSERT customer... → unique violation
catch SQLException
return "duplicate"
// missing rollback, transaction stays open
```

Depending on connection management, the pool may keep or receive back a connection in a failed transaction state; later operations may fail, or the backend may sit in `idle in transaction (aborted)`.

Proper fixes:

- Use `try-with-resources` and a transaction boundary that **rolls back on errors**.
- In Spring, let the transaction manager handle rollback according to propagation/rules instead of swallowing exceptions and returning fake success.
- Ensure connections are cleaned up before reuse; never attempt to commit after an error that aborted the transaction.
- Measure checkout duration and `idle in transaction (aborted)` counts after fixing, not just request error rate.

**Diagnostic conclusion:** the failing query is not the entire cause of pool exhaustion; **transaction lifecycle after exceptions** is the core issue.

### 16.4. Scenario D — Migration Holding or Waiting on a Strong Lock

During peak traffic, a migration running `ALTER TABLE orders ...` may wait for a lock because active transactions are accessing the table. Queueing DDL behind active transactions can cause new incoming queries behind the DDL to stall too, depending on lock modes and queue ordering.

Signals:

- Many backends waiting on `Lock` on the same relation.
- An unfinished migration session.
- Blocking graph shows long OLTP transactions or DDL ahead in line.
- API p99 spikes immediately after migration rollout begins.

Do not open multiple sessions repeatedly retrying `ALTER` to "see if it finishes". Instead:

1. Identify the lock/DDL type and maintenance requirements.
2. Check if the migration can be split into lower-lock phases.
3. Set appropriate lock budgets/timeouts and monitor waits before and during deployment.
4. If aborting DDL, verify transaction state, migration tracking state, and a safe rerun path.
5. Prevent concurrent migrations from contending on the same tables.

**Diagnostic conclusion:** schema changes can stall reads and writes even when OLTP queries haven't changed and remain well-indexed.

### 16.5. Scenario E — Pool Exhausted While DB CPU Is Low

Symptoms:

```text
GET /customers p99 3s
Hikari active=max, pending high, borrow timeouts
DB CPU low, many idle in transaction sessions
```

Check whether code holds `@Transactional` across external calls, large file reads, or async waits. If connection checkout duration is long, fixing **transaction scope** usually helps far more than enlarging the pool.

If no long transactions exist, look for connection leaks, misconfigured pools, instance count × pool size exceeding DB limits, or requests holding connections while slowly streaming a `ResultSet`.

**Diagnostic conclusion:** never infer from "DB CPU has headroom" that raising connections indefinitely is safe; pool and transaction lifecycles are integral to persistence architecture.

## 17. Tests to Reproduce Slow Queries, Long Transactions, and Lock Waits

Observability tests should go beyond "the metric exists" and create **reproducible conditions** verifying accurate signals without impacting live systems.

### 17.1. Two-Connection Lock-Wait Test

A scenario **strictly for an isolated test PostgreSQL instance**:

```text
Setup: inventory(product_id=101, available=10), COMMIT.

Connection A:
    BEGIN
    UPDATE inventory SET available=9 WHERE product_id=101
    → hold transaction open, do not COMMIT yet

Connection B:
    BEGIN
    SET LOCAL lock_timeout = '500ms'
    UPDATE inventory SET available=8 WHERE product_id=101
    → expected to wait on lock and fail with DB timeout
    ROLLBACK

Observer connection:
    while B is waiting, query pg_stat_activity/pg_blocking_pids
    → B is waiter, A is blocker

Connection A:
    ROLLBACK

Final:
    SELECT available → 10
```

To reliably observe B **waiting before it times out**, coordinate threads with barriers and controlled sampling windows. If B times out too quickly, the observer may miss it; increase test timeouts or insert a controlled test hook. **Never share one `Connection` across two transactions**, and never leave A open if the test fails—clean up in `finally`.

On PostgreSQL, a lock timeout typically yields SQLSTATE `55P03`; if a statement timeout or other cancellation fires first, the code may differ. Assert against real DB errors rather than configuring mocks to simulate them.

### 17.2. Idle-Transaction Test

Scenario:

1. Open a transaction on connection A.
2. Execute an `UPDATE` and keep the transaction uncommitted.
3. Pause thread A on a barrier **after the SQL** waiting for a test release signal.
4. Use connection B to verify `pg_stat_activity` shows A as `idle in transaction` with non-NULL `xact_start`.
5. Have A roll back and verify via B that the session no longer has an open transaction.

This proves instrumentation separates **transaction age** from **active query time**. Do not use unbounded `Thread.sleep()` to simulate idle time; enforce timeouts and release connections in all paths.

### 17.3. Slow Query Without Lock Waits

On a test dataset of representative size, run a `SELECT` requiring enough scanning/sorting to yield measurable latency, and record:

- JDBC span and server execution time.
- `pg_stat_statements` calls/total/mean after the test window.
- `EXPLAIN (ANALYZE, BUFFERS)` on the exact query shape.
- Concurrent CPU, I/O, and lock wait status.

Never create slow queries in production by scanning entire user tables. Running `SELECT pg_sleep(2)` in tests only checks that **instrumentation measures wait duration**, not planner, index, or data-distribution performance.

### 17.4. Pool Acquisition and Cleanup Test

Use a small pool in an isolated test (e.g., 1 connection):

```text
Task A: borrow connection and hold until release signal
Task B: attempt borrow while A still holds connection
Observe: B enters pending, acquisition wait rises or times out per config
Release A: B borrows successfully after A returns connection
Assert: active/pending return to expected baseline
```

This verifies connection acquisition metrics, though not DB query slowness. A separate test should create a **long-held transaction** to observe combined pool and DB effects.

### 17.5. Rollback-After-Error and Retry Test

A fault-injection test should:

- Trigger a real unique/check violation or deadlock/serialization failure in a real DB.
- Verify the failed transaction **rolls back**.
- If retrying, ensure a fresh transaction opens, re-reads state, and bounds attempt count.
- Verify the connection returns cleanly to the pool.
- Re-read the DB from a new transaction to verify invariants.
- For unknown commit failures, verify reconciliation via request ID rather than assuming every exception rolled back.

### 17.6. Testing Dashboards and Alerts as Operational Artifacts

Do not test only backend responses. Under the scenarios above, verify:

1. Traces and metrics guide operators from a slow API down to pool or DB waits.
2. Blocking graphs accurately identify waiters and root blockers under controlled schedules.
3. Alerts trigger based on SLO/impact conditions, not merely because one test PID appeared.
4. No unauthorized SQL parameters or PII appear in metric labels or logs.
5. Once transactions end, alerts resolve and no "ghost sessions" linger from overly sticky metric caches.
6. If exporters/collectors fail, application transaction correctness is never compromised by telemetry failures.

## 18. Distinguishing Performance Tuning from Data Correctness

An intervention can improve latency numbers while corrupting business state:

| "Quick fix" proposal | Risk if applied blindly | What to verify first |
| --- | --- | --- |
| Kill every query over 1 second | Aborts valid work, triggers retry storms | Classify workloads/SLOs, query types, rollback behavior |
| Raise pool from 20 to 200 | Adds DB sessions fighting over locks, hits connection limits | Measure lock waits, CPU, DB capacity, and cluster-wide pools |
| Drop unique/FK constraints to write faster | Duplicate/corrupt data | Keep invariants; optimize write flow, batching, or verified indexes |
| Remove transactions across multi-step writes | Partial commits, broken atomicity | Design proper transaction boundaries or sagas |
| Read from replica to avoid slow primary | Stale reads, violates read-your-writes | Establish consistency contract/versioning and monitor replica lag |
| Retry every timeout | Duplicate writes when commit actually succeeded | Idempotency keys and reconciliation |
| Force-terminate blocker | Costly rollback, disrupts payments/jobs, retry side effects | Verify owner/operation type, rollback cost, and recovery |
| Turn off logging/metrics to cut overhead | Blind during future incidents | Tune sampling/thresholds and scrub sensitive data |

**Valid performance optimization must preserve correctness, availability, and recoverability.** Reducing p99 while corrupting balances, inventory, or order states is never a successful production improvement.

## 19. Persistence Observability and Operations Checklist

Before declaring "the database is slow" or changing DB settings, walk through these questions:

1. **Which SLO is impacted?** Which endpoints/workers, since when, and how much did p95/p99/error rate shift?
2. **Where is the time going?** Queue, connection borrow, statement, lock wait, transaction, commit, or response serialization?
3. **Do we have a baseline?** Compare against the same workload type, schema version, and time-of-day window.
4. **Are pool metrics complete?** Active/idle/pending, acquisition duration, checkout duration, and timeouts.
5. **Have we checked `pg_stat_activity`?** `state`, `xact_start`, `query_start`, `wait_event_type`, `wait_event`, `application_name`.
6. **Are there `idle in transaction` sessions?** How long have they held transactions, and are they waiting on clients/network/external services?
7. **If waiting on Locks, do we have the blocking graph?** Use `pg_blocking_pids` and separate waiters, blockers, and root blockers.
8. **Are we misreading row locks?** A `transactionid` wait can stem from concurrent updates on the same row.
9. **Do we have slow-query history?** `pg_stat_statements`, slow-query logs—are queries high-call-volume or slow per execution?
10. **Is the SQL plan verified?** `EXPLAIN` on representative data/parameters: row estimates, buffers, loops, sorts, indexes.
11. **What resource is the DB waiting on?** Locks, I/O, LWLocks, client, CPU, or another version-specific mechanism.
12. **Are migrations/DDL, batches, or vacuum involved?** Avoid jumping to conclusions solely from the last query name on an idle session.
13. **Are timeouts properly scoped?** Pool timeout, statement timeout, lock timeout, idle transaction timeout, and request deadline.
14. **Could commit errors leave unknown outcomes?** Are operation IDs/idempotency and reconciliation present before retries?
15. **Is instrumentation leaking data?** Are SQL literals, bind parameters, PII, tokens, and high-cardinality labels controlled?
16. **Do interventions have owners and rollback plans?** Never terminate backends blindly; assess impact on live data/jobs.
17. **Are invariants protected?** Could changes to isolation, transactions, indexes, caching, or concurrency violate business rules?
18. **Have reproduction tests been run?** Two connections, barriers, timeouts, DB state verification, and dashboard checks?
19. **Was recovery verified afterward?** Did p99, throughput, lock waits, pool pending, retries, and final data return to valid baselines?
20. **Were operational lessons recorded?** Incident timeline, query fingerprints, root cause, mitigations, and regression tests.

### 19.1. Quick On-Call Reference Table

| Initial signal | Next tool / metric | Decisive question |
| --- | --- | --- |
| API p99 rises, DB CPU low | Pool metrics, transaction duration | Waiting on connections or threads/queues? |
| Many `idle in transaction` | `xact_start`, `@Transactional` traces, owner | Is code holding transactions open after stopping SQL? |
| Many `Lock` waits | `pg_blocking_pids`, `pg_locks`, blocker age | Who is the root blocker and why is it holding locks? |
| Long active queries without lock waits | `pg_stat_statements`, `EXPLAIN`, I/O | Is SQL doing heavy work or waiting on storage/network? |
| Aborted transactions not closing | State/exception logs, pool checkout | Are rollbacks happening and returning clean connections? |
| Migration stalling queries | DDL timeline and lock graph | Should DDL be canceled/rescheduled per runbook? |
| Retries/timeouts rising | SQLSTATE, operation ID, outcome | Are there unknown commits and duplicate side-effect risks? |
| Replica serving stale reads | Replica lag, commit/version markers | Is the endpoint violating read-your-writes? |

## 20. Self-Check Questions

**Question 1.** The API takes three seconds, while `EXPLAIN ANALYZE` of the SQL takes 5 ms. Can we conclude the database is uninvolved?

**Hint:** No. Measure connection borrowing, queues, network, lock waits, transactions, SQL call counts, and mapping. Standalone `EXPLAIN` may not reproduce concurrent load.

**Question 2.** `pg_stat_activity` shows `state='idle in transaction'` with `query_start` eight minutes ago. Does that mean the last SQL statement has been running for eight minutes?

**Hint:** No. When not active, `query_start` reflects the last query; use `xact_start` for total transaction age and `state_change` for when the session went idle.

**Question 3.** A session is waiting on `wait_event_type='Lock'`, `wait_event='transactionid'`. Why shouldn't you say "there is no row lock so this isn't update contention"?

**Hint:** PostgreSQL can surface row update contention as waiting on the other transaction's ID; identify the blocker via `pg_blocking_pids` and trace back to the business operation.

**Question 4.** `pg_blocking_pids(A)` returns B. Is that enough reason to terminate B immediately?

**Hint:** No. B might be waiting on C, holding a critical transaction, or running an owned migration. Check the full blocking chain, transaction scope, rollback impact, and authorization.

**Question 5.** `pg_stat_statements` shows Query A averages 2 ms and Query B averages 500 ms. Can we conclude B creates more load than A?

**Hint:** No. Consider call counts, total execution time, CPU/I/O, waits, frequency, and SLO impact. Query A might execute millions of times.

**Question 6.** Does a large `shared_blks_read` always equal physical disk reads?

**Hint:** No. Blocks may be served from the OS/filesystem cache; use appropriate metrics and definitions to measure physical I/O.

**Question 7.** What could happen if you run `EXPLAIN (ANALYZE)` on a `DELETE` in production?

**Hint:** PostgreSQL actually executes the statement. It can delete data, acquire locks, and trigger side effects; never run it carelessly outside appropriate test environments.

**Question 8.** Why can a long transaction affect VACUUM even when its SQL ran very fast?

**Hint:** Open transactions/snapshots may require keeping older row versions per MVCC rules. Inspect transaction type and `xmin` holders; not every idle session affects cleanup identically.

**Question 9.** Does `deadlock_timeout=1s` mean every query waiting over one second for a lock is canceled?

**Hint:** No. That threshold triggers deadlock detection; `lock_timeout` bounds lock wait time where configured, and `statement_timeout` bounds statement execution time.

**Question 10.** HikariCP `active=max` and `pending` is rising. Should doubling `maximumPoolSize` be the first move?

**Hint:** No. Inspect transaction checkout time, row lock waits, DB capacity, instance count, and whether connections are held during external calls.

**Question 11.** Does calling `pg_cancel_backend` guarantee the transaction rolled back and released all locks immediately?

**Hint:** Do not assume so. Canceling a query/statement differs from terminating a session; the transaction still needs proper ending/cleanup and post-action verification.

**Question 12.** A service gets a timeout from `Connection.commit()`. Can it assume the transaction rolled back and retry creating a new order?

**Hint:** No. The ACK may have been lost after DB commit. Use durable request IDs, idempotency, and outcome verification before retrying.

**Question 13.** Does a timer inside a `@Transactional` repository method always include commit time?

**Hint:** No. If placed inside the method, commit handled by the proxy/transaction manager after the method returns lies outside the timer. Instrument at the right boundary.

**Question 14.** Does `wait_event_type IS NULL` in a single sample prove a session never waited on a lock?

**Hint:** No. It is just one snapshot; the session could be using CPU or between waits. Intermittent issues require repeated sampling, logs, and traces.

**Question 15.** Can an `ALTER TABLE` migration waiting on a lock slow down incoming OLTP queries?

**Hint:** Yes. Depending on lock modes and queue ordering, DDL waiting for a lock can queue subsequent requests behind it; evaluate lock queues and deployment windows.

**Question 16.** Why must you verify data correctness after "fixing" a slow query or long transaction?

**Hint:** Terminating sessions, altering isolation levels, retrying timeouts, or routing reads to replicas can corrupt balances, inventory, or order states even while p99 drops. Performance improvements must **preserve invariants**.

**Key Takeaway:** **Slow queries, long transactions, and lock waits are three related phenomena requiring distinct diagnostic signals.** Correlate Java traces, connection pool metrics, `pg_stat_activity`, `pg_blocking_pids`, `pg_stat_statements`, `EXPLAIN`, and logs on one timeline; separate SQL execution time from wait time; fix actual transaction scopes or real bottlenecks first; and verify no intervention compromises data consistency, durability, or idempotency.
