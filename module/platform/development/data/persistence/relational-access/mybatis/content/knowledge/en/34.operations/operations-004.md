# Observing Connection Pools, Long Transactions, and Lock Waits

A slow Mapper call may not have reached the database yet because it is waiting for a connection. It may also have sent SQL but is waiting on a lock held by another transaction. Conversely, a connection may be held for several seconds while the database runs almost no SQL at all, because the application is calling an external service inside the transaction.

Operating MyBatis effectively requires looking at three lifecycles simultaneously: borrowing/returning connections, starting/ending transactions, and executing/waiting for each SQL statement. Looking only at active connection counts or a single slow SQL line is usually insufficient to identify the cause.

This article guides how to combine pool metrics, transaction traces, and database state to distinguish these scenarios, using HikariCP, Spring, and PostgreSQL as examples.

## 1. Three Types of Duration to Keep Separate

```text
Request starts
      |
      | wait to acquire connection
      v
Connection borrowed
      |
      | connection held: SQL + lock wait + application processing
      v
Commit/rollback and return connection
      |
      v
Request completes
```

Transaction boundaries and connection acquisition times do not always coincide. Some configurations acquire a connection when the transaction starts, while others use lazy acquisition. Observe the application's actual configuration and timeline.

| Duration | Meaning | Should Not Be Confused With |
| --- | --- | --- |
| Acquisition/wait | Time to borrow a connection | Time the database spends running SQL |
| Usage/hold | Duration the connection stays with the borrower | Pure total SQL time |
| Transaction duration | From transaction start to completion | Duration of the slowest statement |
| Statement duration | SQL execution scope per measurement point | Database CPU alone |
| Lock wait | Time waiting for a lock/locked resource | Waiting on the connection pool |

Statement duration may include lock wait time. Connection usage may include time when no SQL is running. A single request may involve multiple transactions or connections, so the timeline can be more complex than the simple diagram above.

## 2. Reading Connection Pool Metrics

With HikariCP integrated with Micrometer, you may encounter metrics such as `hikaricp.connections.active`, `idle`, `pending`, `max`, along with timers/counters related to acquire, usage, and timeout. Emitted backend names and support levels depend on version/configuration; check which metrics actually exist in the system.

| Metric Group | What to Know |
| --- | --- |
| Active/borrowed | How many connections are currently borrowed from the pool |
| Idle | How many connections are available in the pool |
| Total/max | How many connections the pool currently has and the allowed ceiling |
| Pending/waiting | How many threads are waiting to borrow a connection |
| Acquisition latency | Borrow time, especially high percentiles |
| Usage duration | How long a connection is held before return |
| Timeout/failure | Number of times a connection could not be obtained within timeout or creation/validation failed |

`active` in the pool means currently borrowed, not that the database is using CPU to execute SQL on every one of those connections.

A pool with active near max but zero pending and acceptable latency may be operating normally. Clearer pressure signals are rising pending counts, rising acquisition latency, and accompanying timeout errors.

### Observing per Pool and per Instance

An application with multiple datasources must distinguish pools by name. Aggregating all instances into a single number can allow healthy instances to mask one bottlenecked instance or a slow reporting datasource.

Dashboards should allow drilling down:

```text
Entire service
  -> instance
     -> pool/datasource
        -> acquisition, usage, active, pending, timeout
```

Use labels with bounded cardinality. Statement IDs or business groups can be useful in tracing systems; raw SQL and parameter values should not become metric labels with uncontrolled cardinality.

## 3. Combining Pool Metrics with Database State

| Concurrent Observation | Primary Hypothesis |
| --- | --- |
| Active hits max, pending rises, many long-running SQL queries | Database or queries are holding connections for a long time |
| Active hits max, database shows many sessions idle in transaction | Transaction boundaries are too broad or application is not finishing |
| Many sessions waiting on locks, one long-lived blocker | A lock chain is keeping connections held and spilling into the pool |
| High usage but short SQL, traces show long HTTP calls | Connections are held while the application waits on other work |
| Total below max, zero idle, connection creation fails/is slow | Connectivity issue, database limits, or connection validation |
| Pool timeouts but few SQL logs | Requests may be waiting before SQL runs; inspect acquire and lifecycle |
| Borrowed connections not returned after work finishes | Check for leaks or resource-release paths |

These observations must share the same time window. Metrics sampled tens of seconds apart can miss a short burst; traces and event logs help fill in the details.

## 4. Long Transactions May Contain Very Little SQL

Example service:

```java
@Transactional(transactionManager = "ordersTransactionManager")
public void confirmOrder(long orderId) {
    orderMapper.markProcessing(orderId);
    paymentClient.confirm(orderId);
    orderMapper.markConfirmed(orderId);
}
```

Suppose the actual timeline is:

```text
0 ms         start, acquire connection
0–10 ms      UPDATE, acquires related locks
10–2010 ms   wait on paymentClient
2010–2020 ms next UPDATE
2020 ms      commit and return connection
```

SQL accounts for only about 20 ms, yet the connection and transaction may exist for over 2 seconds. While waiting for the external service, the transaction may also hold locks from the first update statement.

Measure transaction spans or connection usage, not only slow SQL. The database state during the wait window may be `idle in transaction` rather than an actively running query.

### Shortening Boundaries Per Business Contract

Data preparation or non-database work can be performed before a short transaction if correctness permits. For workflows coordinating multiple systems, patterns like outbox or failure-aware orchestration workflows may be needed.

Moving a call outside a transaction must preserve race conditions, idempotency, and error handling. Do not merely move code lines to lower duration and assume atomicity remains intact.

In Spring, the new boundary must actually be applied via beans/proxies or the project's transaction mechanism. Self-invoking a method on the same object does not automatically trigger a new transaction interception in standard proxy mode.

## 5. Observing Sessions and Transactions with PostgreSQL

The queries below are read-only examples for PostgreSQL. Appropriate observation privileges are required to see full details of other sessions; do not infer lack of visible data as lack of activity.

### 5.1. Viewing Current State

```sql
SELECT pid,
       application_name,
       usename,
       datname,
       state,
       clock_timestamp() - xact_start AS transaction_age,
       CASE
         WHEN state = 'active'
         THEN clock_timestamp() - query_start
       END AS active_query_age,
       clock_timestamp() - state_change AS state_age,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid) AS blocking_pids,
       LEFT(query, 500) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST, query_start;
```

How to read it:

- `transaction_age` reflects the age of the current transaction when `xact_start` exists.
- `active_query_age` is calculated only for sessions in the active state.
- `state_age` shows how long the session has been in its current state.
- `wait_event_type='Lock'` signals lock waiting; other wait types have different meanings.
- `blocking_pids` identifies the backends blocking this backend according to PostgreSQL's mechanism.

For inactive sessions, `query_start` can be when the most recent statement started. Therefore, do not take elapsed time from `query_start` and call every large value a "long-running query."

`state='active'` also does not mean CPU is being used: the session may be executing while waiting on a lock or I/O.

Query text may contain business data or literals. Restrict access scope and store diagnostic records appropriately; do not expose full raw query contents on public dashboards.

### 5.2. Listing Edges in the Blocking Chain

```sql
SELECT blocked.pid AS blocked_pid,
       blocker.pid AS blocker_pid,
       blocked.application_name AS blocked_application,
       blocker.application_name AS blocker_application,
       clock_timestamp() - blocked.xact_start
           AS blocked_transaction_age,
       clock_timestamp() - blocker.xact_start
           AS blocker_transaction_age,
       blocker.state AS blocker_state,
       LEFT(blocked.query, 250) AS blocked_query,
       LEFT(blocker.query, 250) AS blocker_last_query
FROM pg_stat_activity blocked
CROSS JOIN LATERAL
     unnest(pg_blocking_pids(blocked.pid)) AS blockers(pid)
JOIN pg_stat_activity blocker
  ON blocker.pid = blockers.pid
WHERE blocked.datname = current_database()
ORDER BY blocker.xact_start NULLS LAST, blocked.xact_start;
```

This query illustrates live backends blocking one another. Some specific situations such as prepared transactions require additional diagnostic data and will not necessarily appear completely as backends in this join.

Follow the chain to find the root blocker, rather than looking only at the longest-waiting query. The root blocker may not be running SQL at the time of observation; its most recent statement acquired locks and the transaction has not completed.

### 5.3. Reading Locks by Database Mechanism

`pg_locks` is useful when analyzing lock types and related resources. However, waiting to update a row does not always appear as an easily readable entry containing the business primary key; it may appear via a transaction ID lock.

Use blocking relationships and SQL statements to orient first, then cross-check lock type, isolation, and relevant data. Do not rely on a single `pg_locks` row to deduce an entire business flow.

## 6. `idle in transaction` Must Be Explained by Timeline

This state means the connection has an open transaction but is not currently executing a statement. Possible causes include:

- The application is processing data or waiting on the network between two SQL statements.
- A transaction wraps too broad a business segment.
- Work failed but has not reached rollback/proper lifecycle closure.
- Manual code holds a connection/session while waiting for the next operation.

Long transactions can hold locks or retain read snapshots that affect data-version cleanup, depending on isolation and actual activity. A regular SELECT does not always hold locks blocking every UPDATE; inspect lock types and the database engine's behavior.

`idle in transaction (aborted)` indicates the transaction encountered an error and has not completed the proper termination protocol. The application must follow the proper rollback/release path; do not continue treating that connection as a healthy transaction.

A snapshot taken right between two valid statements can also show idle in transaction. What warrants investigation is duration, count, and blocking/resource impact, not merely the existence of the state.

## 7. Linking Database Backends to Java Requests

To find the owner of a blocker, connect information across layers:

```text
Trace/request id
   -> service transaction
      -> datasource/pool/instance
         -> connection/database backend
```

Useful data points:

- Application instance and version.
- Pool name/datasource.
- Business operation name or transaction span.
- MyBatis statement ID.
- Timestamps for acquire, SQL, commit/rollback, and release.
- `application_name` or equivalent identifying attribute on the database.

With PostgreSQL, `pg_backend_pid()` reports the backend of the connection running that statement. If used for diagnostics, retrieve it on the exact connection in question. A diagnostic query borrowing a different connection from the pool will not tell you the PID of the blocked request.

There is no need to run a query fetching PID for every statement if the observability system already has a more efficient correlation method. Choose enough detail for investigation without creating unnecessary overhead.

In traces, look for large gaps between short SQL calls. They may be remote calls, queue waits, retries, or CPU processing while the connection remains held.

## 8. Detecting Long-Held Connections with HikariCP

HikariCP's leak detection can log a warning and the borrow stack trace when a connection is held past a threshold. Example diagnostic configuration:

```yaml
spring:
  datasource:
    hikari:
      pool-name: orders-pool
      leak-detection-threshold: 15000
```

`15000` is 15 seconds and is illustrative only. Choose a threshold based on legitimate hold times for the workload and the configuration limits of the version in use.

A threshold warning does not automatically prove a connection is permanently lost. A legitimate but overly long transaction/report can also exceed the threshold. This mechanism helps locate the borrow stack; it does not safely commit, rollback, or reclaim a connection currently used by the application.

Follow-up checks after a warning:

1. Was the connection eventually returned?
2. Is the request/transaction still active or already completed?
3. Are there exceptions or return branches skipping resource closure?
4. Does the lifecycle use `SqlSessionTemplate` or manual sessions/connections?
5. Is there a remote call or lock wait occurring during that hold window?

With pure MyBatis, use an explicit session-closing lifecycle, typically via try-with-resources. With MyBatis Spring, use Mappers/templates under Spring's management model and avoid creating extra sessions without clear ownership.

## 9. Which Timeout Protects Which Segment?

| Mechanism | Primary Scope | What Cannot Be Inferred |
| --- | --- | --- |
| Pool connection timeout | Limits waiting to borrow a connection | Does not limit every SQL statement after borrowing |
| JDBC/MyBatis statement timeout | Limits statement execution per driver support | Does not automatically limit Java work or remote calls |
| Spring transaction timeout | Transaction deadline per manager and resource integration | Not a general thread interrupter for all operations |
| PostgreSQL `lock_timeout` | Waiting to acquire locks per configuration | Not a limit on total request duration |
| PostgreSQL `statement_timeout` | Statement duration per server mechanism | Does not count pool wait time before SQL reaches the server |
| Idle-in-transaction timeout | Sessions idle in transaction for too long | Does not replace fixing boundaries or error handling in the app |
| Connection max lifetime/idle policy | Connection lifecycle within the pool | Not a timeout for a currently running SQL statement |

For example, MyBatis's statement `timeout` attribute is specified in seconds and passes through the corresponding JDBC mechanism. Cancellation capability and error behavior must be tested with the actual driver/database.

With HikariCP, a currently borrowed connection is not simply closed immediately upon hitting max lifetime; connection replacement follows the pool lifecycle. Thus, lowering max lifetime is not the way to handle a transaction holding locks for too long.

Choose time budgets consistent with request requirements and error handling. If a timeout at one layer triggers immediate retries across multiple layers, load can surge right when the system is congested.

## 10. A Larger Pool Does Not Automatically Make the System Faster

Average connections in use can be estimated via steady-state queueing reasoning:

```text
Average connections in use
    ≈ connection acquisitions per second
      × average connection hold time in seconds
```

Hypothetical example for a workload borrowing one connection per transaction:

```text
100 transactions/sec × 0.04 s = ~4 connections
100 transactions/sec × 0.40 s = ~40 connections
```

This is an average estimate, excluding bursts and tail distributions. It shows that shortening hold time can matter more than raising the pool limit.

Increasing the pool can help if the system lacks connection serving capacity while the database still has spare capacity. But if the database is already bottlenecked on CPU, I/O, or locks, adding connections can increase contention and lengthen usage further.

Calculate the total connection budget across all instances, jobs, operational tools, and other services. Application autoscaling can raise total maximum connections even when each instance keeps the same pool configuration.

Size the pool via load testing and database capacity. Do not use HTTP thread counts or a fixed formula as the sole reason to raise maximum pool size.

## 11. Lock Waits and Deadlocks Need Different Handling

A transaction waiting on a lock can resume on its own once the blocker commits/rolls back. A deadlock is a wait cycle that the database must resolve via its detection/timeout mechanism, usually failing one transaction.

Directions to evaluate based on evidence:

- Keep transactions short, especially after modifying data.
- Access resources in a consistent order when business logic allows.
- Inspect indexes and the data scope that UPDATE/DELETE must scan or lock.
- Choose isolation levels and locking mechanisms appropriate for concurrency demands.
- Handle clearly identified transient errors with bounded retries at transaction boundaries.

Retries must account for idempotency, attempt limits, backoff, and concurrent load. Retrying only the last statement inside a failed transaction may violate database protocol or break atomicity.

Mechanisms such as skipping locked rows are suitable only for workloads whose semantics accept it, such as specific queue designs. Using them merely to lower lock-wait graphs can alter the set of processed data.

Intervening on a live blocker must follow runbooks and involve business owners because canceling queries or terminating sessions has transactional consequences. Observability dashboards should provide sufficient evidence for decisions, rather than simply flagging the oldest PID as the culprit.

## 12. Workflow for Investigating a Pool Timeout Surge

### Step 1: Lock Down Time Window and Scope

Identify affected instances, pools, request load, errors, and related deployment changes. Synchronize timestamps across metrics, traces, and the database so observations describe the same event.

### Step 2: Inspect Acquire and Usage Together with Active/Pending

If acquire increases, determine whether connections are held long or the pool is failing to create connections. If usage rises before pending, investigate what is extending hold times.

### Step 3: Capture Database State

Classify sessions into active, lock-waiting, idle in transaction, and normal idle. Collect blocking chains when present. A single sample can miss short-lived blockers; use appropriate observations across the investigation window.

### Step 4: Find Owning Transactions or Requests

Correlate pool/instance, application name, backend, and traces. Look for connection hold intervals unexplained by SQL.

### Step 5: Fix the Specific Cause

It could be an unoptimized query, a transaction containing a remote call, unclosed resources, amplifying retries, the wrong transaction manager, or database connection limits. Choose a change matching the evidence.

### Step 6: Verify Both Function and Operations

Re-run representative load, including error scenarios. Confirm pending/acquisition drops, transactions terminate properly, lock waits are acceptable, and throughput/latency meet requirements.

Pending dropping because requests are rejected or timed out early does not prove healthy recovery. Check both success rates and total completed work.

## 13. A Minimal Useful Dashboard

| Observation Row | Content |
| --- | --- |
| Traffic and outcomes | Request rate, success/error/timeout, p95/p99 |
| Pool by instance | Active, idle, total/max, pending, acquire/usage |
| Transactions | Duration, rollbacks, long-running transactions and owners |
| SQL | Query count, duration, result rows, statement ID |
| Database | Session states, wait events, blocking chains, and core resources |
| Changes | Deployment versions and related configuration events |

Alert thresholds should be based on impact and workload behavior. Sustained pending counts paired with rising acquire/errors are more useful than an alert merely stating active exceeded an arbitrary percentage.

Good observability tells where connections are waiting, who is holding them, and which transaction determines release timing. Once those three questions have evidence, tuning the pool, shortening transactions, or optimizing SQL becomes targeted and verifiable.