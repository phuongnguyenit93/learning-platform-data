# Monitoring Active Sessions, Open Transactions, and Waiting Queries

When a database responds slowly, aggregate metrics such as CPU, memory, or I/O only show where the system is under pressure. To pinpoint the specific cause, operators need to observe which connection sessions are active, which transactions remain open, which queries are waiting, and which session holds resources that prevent other sessions from progressing.

Within the scope of **DATABASE_PERFORMANCE**, performance optimization must be grounded in workload measurements, statistics, execution plans, and data access mechanisms. Monitoring sessions, transactions, and waiting queries is a core part of system observability. It connects symptoms such as rising latency or dropping throughput to concrete activity inside the database.

This lesson explains how to distinguish sessions, queries, and transactions; how to read running and waiting states; how to identify long-open transactions, blocking sessions, and blocked sessions; how to sample over time; and practical considerations when investigating on PostgreSQL and MySQL.

## 1. Distinguishing Sessions, Queries, and Transactions

These three concepts often appear together, yet they describe different scopes.

### Connection Session

A session is the connection context between an application or user and the database management system. One session can execute many SQL statements over time. In a typical connection model, one connection corresponds to one session or one backend worker; exact details depend on the architecture and DBMS.

Useful session attributes typically include:

- Session ID or process ID.
- Database user and connected database.
- Application name, client host, or source address.
- Session state.
- Timestamp when the session entered its current state.
- Wait event and associated resource.
- Current SQL statement or most recent SQL statement.

An open session does not mean a query is currently running. Applications commonly keep connections open in a connection pool for reuse. An idle session can be completely normal.

### Query or Statement

A query is an SQL statement submitted for execution. One session can execute many statements sequentially. A statement can be running, waiting on a resource, or completed.

When observing a query, distinguish:

- When the statement started.
- How long the statement has been running or waiting.
- Execution state.
- CPU time, wait time, and I/O time if metrics are available.
- Rows read, rows returned, and intermediate data volume.
- Execution plan and related wait events.

An SQL statement taking 5 seconds does not necessarily consume 5 seconds of CPU. It may use CPU for only a fraction of that time and spend the rest waiting on locks or I/O.

### Transaction

A transaction is a unit of work comprising one or more statements, managed under the DBMS's consistency and isolation rules. A transaction typically ends with `COMMIT` or `ROLLBACK`.

A transaction can contain multiple completed statements. Thus, when a session is no longer executing SQL while its transaction remains open, it can still hold locks or resources. This is especially noteworthy when an application leaves a transaction open while executing business logic, calling external services, or waiting on a user.

| Object | Question Answered | Example States |
|---|---|---|
| Session | Who is connected and what state is the session in? | active, idle, sleeping |
| Query | Which SQL statement is executing or waiting? | running, waiting, completed |
| Transaction | Which read/write unit of work has started and not yet finished? | open, committed, rolled back |

During diagnosis, connect these three scopes. A waiting session may be running a query blocked by a long-lived transaction in another session.

## 2. Reading Session States and Wait Events

State names and representations vary by DBMS, but they can be grouped into the following general categories:

- **Active:** the session is executing a statement or processing work.
- **Idle:** the session is waiting for the application to send the next statement.
- **Idle in transaction:** the session is not executing a statement, yet remains inside an unfinished transaction.
- **Waiting for a resource:** the session needs a lock, I/O, memory, or another resource to continue.
- **Blocked:** the session cannot proceed because another session holds a required resource.

Do not treat every wait state as a bug. Short wait events are normal. What matters is duration, frequency, number of affected sessions, impact on latency and throughput, and the root cause creating the queue.

### Wait Events

A wait event describes why a process or session is waiting. Common categories include:

| Wait Category | Meaning | Investigation Direction |
|---|---|---|
| Lock | Waiting for a lock held by another session | Find the blocking session, long-open transactions, and locked row scope |
| I/O | Waiting to read or write data | Cross-check I/O latency, block read/write volume, and query plan |
| Buffer / memory | Waiting for buffers, memory, or shared structures | Check memory pressure, buffer contention, and concurrent session count |
| Latch / internal synchronization | Waiting on internal DBMS synchronization | Check latch type, structural hotspots, and workload patterns |
| Client / network | The database or process is waiting on the client side | Check whether the application reads results slowly, holds connections, or stops sending data |
| Connection pool | The application waits to acquire a connection before SQL is sent | Check application-tier pool metrics; the DB may not yet see a waiting request |

A wait event only describes what is happening at the moment of sampling. It does not by itself prove the root cause. For example, an I/O wait may result from slow storage hardware, or from a query reading too much data. A lock wait may stem from a transaction holding locks for a long time, or from many transactions updating the same hotspot concurrently.

### Distinguishing Running Time and Wait Time

Statement latency can consist of several components:

- Planning time.
- CPU processing time.
- Lock wait time.
- I/O read/write wait time.
- Internal synchronization or resource wait time.
- Data transfer time and client interaction.

If the DBMS does not provide a complete breakdown, combine wait events, statement statistics, OS metrics, and application-measured timings. Do not infer CPU time solely from a query's wall-clock duration.

## 3. Why Monitor Open Transactions?

A long-open transaction can degrade performance and operability in several ways:

1. Holding locks longer than necessary, forcing other sessions to wait.
2. Retaining old snapshots or data versions, increasing version cleanup work in MVCC-based DBMSs.
3. Increasing deadlock risk as other transactions continue acquiring locks in different orders.
4. Occupying application connection pool slots and reducing available connections.
5. Making it harder to determine the boundary of a data change during errors or rollbacks.
6. Slowing down maintenance or cleanup tasks depending on the DBMS and transaction type.

### Long-Open Transactions Are Not Always Abnormal

A long transaction can be a legitimate reporting or batch job designed to run for a while. What needs evaluation is:

- Does the transaction hold locks affecting other workloads?
- Does it hold an old snapshot that delays vacuuming or cleanup mechanisms?
- Is it waiting on the application while keeping a transaction open?
- Does its current duration exceed business operational thresholds?
- Are its frequency and impact increasing abnormally?

Pay special attention to the "idle in transaction" state or its equivalent. A session not running SQL while its transaction remains open usually indicates the application finished a statement without committing or rolling back. If that transaction holds locks or a snapshot, those effects can persist even with no active query.

### Common Causes

- The application starts a transaction too early and then performs validations or external service calls.
- A code branch exits early without committing or rolling back.
- Processing records one by one inside one large transaction.
- A user opens an edit screen where a transaction was opened upfront and kept open across user interaction.
- A long-running batch updates large data volumes in a single transaction.
- Connection errors or timeouts prevent transaction state from being handled as expected.

Remediation typically involves narrowing transaction scope, ending transactions immediately after the necessary reads/writes, splitting batches into reasonable chunk sizes, and ensuring every code path terminates its transaction.

## 4. Identifying Blocking and Blocked Sessions

In lock contention, distinguish:

- **Blocking session:** a session holding a lock or resource that prevents another session from continuing.
- **Blocked session:** a session waiting for a resource held by another session.
- **Wait chain:** a dependency chain where a first session is blocked by a second session, and the second session is in turn blocked by a third session.

A single session can be both a blocked session with respect to an upstream transaction and a blocking session with respect to a downstream transaction. Therefore, looking at a single pair of sessions is sometimes insufficient; build the wait chain if the DBMS supports it.

### Wait Chain Diagram

~~~text
Session A
  |
  | holds lock on record X
  v
Session B
  |
  | waiting for lock X, while holding lock Y
  v
Session C
  |
  | waiting for lock Y
  v
Queue of downstream requests
~~~

In this example, Session A is the root blocker. Session B is both a victim of A and a blocker of C. Addressing Session C in isolation generally will not resolve the root cause of the chain.

### Signals to Record

- PID or connection ID of the waiting session and blocking session.
- User, application, client host, and database.
- Lock type and contested object, table, index, or row if provided by the DBMS.
- Transaction start time and wait duration.
- Current or most recent SQL statement of both sessions.
- Number of affected waiting sessions.
- State and lock-hold duration of the blocker.
- Wait chain when multiple blocking layers exist.

Do not assume the session with the longest-running query is the blocker. A blocking session may be idle in transaction, and its displayed SQL may only be the last statement it executed. Cross-check transaction age, lock ownership, and the wait graph.

## 5. Observing Sessions and Transactions in PostgreSQL

PostgreSQL provides the `pg_stat_activity` view to observe each backend. Commonly useful columns include:

- `pid`: backend process ID.
- `usename`: database user.
- `application_name`: connected application name.
- `client_addr`: client address.
- `state`: session state.
- `state_change`: timestamp when the state changed.
- `query_start`: start time of the current statement if active; for other states, this may be the start time of the most recent statement.
- `xact_start`: start time of the current transaction.
- `wait_event_type` and `wait_event`: wait category and wait event.
- `query`: current or most recent SQL statement, depending on state and observation privileges.

### Listing Active and Idle-in-Transaction Sessions

~~~sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    wait_event_type,
    wait_event,
    CASE
        WHEN state = 'active'
        THEN clock_timestamp() - query_start
    END AS active_query_age,
    clock_timestamp() - state_change AS state_age,
    clock_timestamp() - xact_start AS transaction_age,
    left(query, 300) AS query_text
FROM pg_stat_activity
WHERE pid <> pg_backend_pid()
  AND (
      state = 'active'
      OR state = 'idle in transaction'
      OR state = 'idle in transaction (aborted)'
  )
ORDER BY xact_start NULLS LAST, query_start NULLS LAST;
~~~

How to read the results:

- `active` indicates the backend is executing a statement.
- `idle in transaction` indicates the session is waiting on the client while its transaction remains open.
- `idle in transaction (aborted)` indicates the transaction encountered an error and is in a state that needs to be ended.
- `active_query_age` is only computed when `state` is `active`.
- `state_age` shows how long the session has been in its current state.
- `transaction_age` shows how long the transaction has been open.

Use `clock_timestamp()` to measure actual wall-clock time when the expression is evaluated. In PostgreSQL, `now()` returns the start time of the current transaction of the calling session; for a monitoring query running inside a long transaction, this can make ages look unexpected.

### Listing Long-Open Transactions

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    clock_timestamp() - xact_start AS transaction_age,
    clock_timestamp() - state_change AS state_age,
    wait_event_type,
    wait_event,
    left(query, 300) AS last_or_current_query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

This list may include legitimate long-running transactions. Compare against business thresholds, session state, wait events, and impact on other sessions before treating them as abnormal.

### Finding Lock-Waiting Sessions and Blocking Sessions

PostgreSQL provides `pg_blocking_pids(pid)` to retrieve the PIDs of sessions blocking a backend. You can use it to join waiting sessions with blocking sessions:

~~~sql
SELECT
    waiting.pid AS waiting_pid,
    waiting.usename AS waiting_user,
    waiting.application_name AS waiting_app,
    waiting.wait_event_type,
    waiting.wait_event,
    clock_timestamp() - waiting.query_start AS waiting_query_age,
    blocker.pid AS blocking_pid,
    blocker.usename AS blocking_user,
    blocker.application_name AS blocking_app,
    blocker.state AS blocking_state,
    clock_timestamp() - blocker.xact_start AS blocking_xact_age,
    left(waiting.query, 250) AS waiting_query,
    left(blocker.query, 250) AS blocking_query
FROM pg_stat_activity AS waiting
CROSS JOIN LATERAL
    unnest(pg_blocking_pids(waiting.pid)) AS blocked_by(pid)
JOIN pg_stat_activity AS blocker
    ON blocker.pid = blocked_by.pid
WHERE waiting.wait_event_type = 'Lock'
ORDER BY waiting.query_start;
~~~

The output helps identify which session is waiting and which session is blocking. If the blocker is `idle in transaction`, `blocker.query` may be the last statement executed before going idle. Check `transaction_age` and application logs to see why the transaction has not ended.

### Inspecting Lock Details

The `pg_locks` view lists held or requested locks. You can use it for deeper analysis when you need to identify the lock object type or lock mode. Joining `pg_locks` with `pg_stat_activity` should be based on PID and the appropriate lock identifier fields. Do not assume every row in `pg_locks` is a blocking lock; many lock modes are held concurrently during normal operation.

Visibility into query text and details of other sessions can depend on roles. PostgreSQL provides monitoring roles such as `pg_read_all_stats`; superusers can also see more details. In production environments, grant only the minimum necessary monitoring privileges.

## 6. Observing Sessions and Transactions in MySQL

MySQL provides multiple observability sources. For InnoDB, you can combine processlist, `information_schema.innodb_trx`, and Performance Schema to understand sessions, transactions, and locks.

### Listing Connections and Active Statements

~~~sql
SELECT
    ID,
    USER,
    HOST,
    DB,
    COMMAND,
    TIME,
    STATE,
    LEFT(INFO, 300) AS statement_text
FROM information_schema.PROCESSLIST
WHERE COMMAND <> 'Sleep'
ORDER BY TIME DESC;
~~~

A few points to keep in mind:

- `COMMAND` indicates the command type or connection state.
- `TIME` generally represents duration in the current state or statement as reported by MySQL.
- `STATE` describes detailed processing state.
- `INFO` can contain the current SQL; when a connection is sleeping, this field may be `NULL`.
- `Sleep` connections are not necessarily a bug because connection pools commonly keep idle connections open for reuse.

### Listing Open InnoDB Transactions

~~~sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS transaction_age_seconds,
    trx_wait_started,
    trx_mysql_thread_id AS connection_id,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
~~~

This view helps find active transactions and their start times. A transaction may have no current SQL statement if the connection is idle while still holding the transaction open. Join `connection_id` with processlist to inspect the application and connection state.

### Finding Waiting Locks via Performance Schema

On MySQL versions supporting `data_locks` and `data_lock_waits`, you can query the relationship between requested locks and blocking locks:

~~~sql
SELECT
    waiting_thread.PROCESSLIST_ID AS waiting_connection_id,
    waiting_lock.OBJECT_SCHEMA,
    waiting_lock.OBJECT_NAME,
    waiting_lock.INDEX_NAME,
    waiting_lock.LOCK_MODE AS waiting_lock_mode,
    blocking_thread.PROCESSLIST_ID AS blocking_connection_id,
    blocking_lock.LOCK_MODE AS blocking_lock_mode
FROM performance_schema.data_lock_waits AS waits
JOIN performance_schema.data_locks AS waiting_lock
    ON waiting_lock.ENGINE = waits.ENGINE
   AND waiting_lock.ENGINE_LOCK_ID = waits.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS blocking_lock
    ON blocking_lock.ENGINE = waits.ENGINE
   AND blocking_lock.ENGINE_LOCK_ID = waits.BLOCKING_ENGINE_LOCK_ID
LEFT JOIN performance_schema.threads AS waiting_thread
    ON waiting_thread.THREAD_ID = waits.REQUESTING_THREAD_ID
LEFT JOIN performance_schema.threads AS blocking_thread
    ON blocking_thread.THREAD_ID = waits.BLOCKING_THREAD_ID;
~~~

This query shows the connection ID of the session requesting the lock and the session holding the conflicting lock, along with the object and lock modes. Column names, accessibility, and Performance Schema contents depend on the MySQL version and instrumentation settings. If a view is missing or empty, check the version, privileges, and enabled consumers/instruments.

### Combining Transactions with Connections

You can join `innodb_trx` with processlist to see transaction age alongside the application and connection state:

~~~sql
SELECT
    trx.trx_id,
    trx.trx_state,
    trx.trx_started,
    TIMESTAMPDIFF(SECOND, trx.trx_started, NOW()) AS transaction_age_seconds,
    trx.trx_wait_started,
    process.ID AS connection_id,
    process.USER,
    process.HOST,
    process.DB,
    process.COMMAND,
    process.TIME AS command_age_seconds,
    process.STATE,
    LEFT(COALESCE(trx.trx_query, process.INFO), 300) AS statement_text
FROM information_schema.innodb_trx AS trx
LEFT JOIN information_schema.PROCESSLIST AS process
    ON process.ID = trx.trx_mysql_thread_id
ORDER BY trx.trx_started;
~~~

This is a starting point for investigation, not an automatic conclusion. If a transaction has been open for a long time while processlist shows `Sleep`, the application may have stopped sending statements without committing or rolling back.

## 7. Sampling Over Time Instead of Taking a Single Snapshot

A monitoring query only shows state at the instant it is sampled. A session might wait on a lock for a few milliseconds and resume before an operator observes it. Conversely, a query appearing in multiple consecutive samples indicates sustained waiting.

### Building an Observation Series

Collect timestamped samples and retain the fields needed for comparison:

- Sample timestamp.
- Session ID or PID.
- Session state.
- Query fingerprint or normalized query identifier.
- Query start time and transaction start time.
- Wait event and resource type.
- Blocker PID or connection ID.
- Application, database, and client.
- Counts of active, idle-in-transaction, and waiting sessions.

The sampling interval depends on goals and overhead. An interval that is too long can miss short waits; an interval that is too short can create monitoring load and large log volumes. Use a normal cadence for trend monitoring and increase frequency during incident investigations.

### Comparing Consecutive Samples

Suppose the same session appears in three samples:

| Timestamp | Session | State | Wait event | Blocker |
|---|---:|---|---|---:|
| 10:00:00 | 241 | active | Lock | 188 |
| 10:00:05 | 241 | active | Lock | 188 |
| 10:00:10 | 241 | active | Lock | 188 |

Repeating the same blocker across multiple samples indicates prolonged waiting. If blocker 188 also holds a long transaction, investigate that transaction and any other sessions in the wait chain.

A single sample may reflect a brief wait. Multiple consecutive samples reveal a trend, though you still need to check timestamps and state transitions to avoid misinterpreting reused PIDs after a session terminates.

### Snapshots and Cumulative Data

Some statistics are cumulative counters since a reset or startup. When comparing, take two snapshots and compute the difference over the interval. Never directly compare counters with different accumulation durations.

For session state, each sample is an instantaneous snapshot. For query statistics, wait counters, or I/O counters, know the DBMS's accumulation scope and reset rules.

## 8. Combining DB Observability with Application Metrics

The database only sees requests that have reached it. A request can wait a long time in the application tier before acquiring a connection, or after the database has returned data.

To get the full picture, measure on both sides:

| Layer | Metrics to Observe | What Can Be Detected |
|---|---|---|
| Application | Connection pool wait time | Exhausted available connections or undersized pool |
| Application | Connection acquisition, usage, and idle counts | Connections held too long or poorly configured pool |
| Application | Request latency, timeouts, retries | User experience and retry amplification |
| Database | Active sessions and transaction age | Concurrency levels and long-open transactions |
| Database | Wait events and blocking sessions | Locks, I/O, or internal synchronization |
| Database | Query duration, rows, buffers, and plan | SQL cost and data volume processed |
| Operating system | CPU, memory, disk latency, and queue | Infrastructure bottlenecks beneath the database |

If pool wait is high while the database has few active sessions, the issue may be connections held too long in the application, uneven pools across instances, or code paths failing to release connections. If the DB has many active sessions and high lock waits, investigate concurrency and transactions.

Retries can also amplify load. When many timed-out requests retry immediately, query volume can spike while the system is already overloaded. Inspect retry and timeout rates alongside session counts and throughput.

## 9. Investigation Workflow When Many Queries Are Waiting

When alerted about slow queries or rising lock waits, follow this sequence:

### Step 1: Determine Scope of Impact

Identify whether a single API or business flow is slow, or whether multiple applications are affected. Compare p50, p95, p99, throughput, and timeout rates.

### Step 2: Capture Session States

Pull the list of active sessions, sessions with wait events, `idle in transaction` sessions, and transaction ages. Record timestamps, applications, and databases.

### Step 3: Find the Wait Chain

Identify waiting sessions, blocking sessions, and wait chains. For locks, record the object, lock mode, wait duration, and the blocker's transaction age.

### Step 4: Identify the Related SQL

Read the current or most recent SQL statement, query fingerprint, execution plan, and statistics. If the blocker is idle in transaction, use application logs to identify the preceding statement and the code branch that failed to end the transaction.

### Step 5: Find the Root Cause

A transaction holding locks for a long time may be caused by slow queries inside the transaction, prolonged application processing, oversized batches, or write hotspots. An I/O wait session may be caused by a query reading too much data or busy storage hardware. Verify data supporting the hypothesis.

### Step 6: Choose Remediation Actions

Actions may include shortening transactions, rewriting SQL, adding or adjusting indexes, splitting batches, throttling concurrency, changing resource access ordering, or managing queues at the application layer.

### Step 7: Re-measure and Confirm

Monitor waiting session counts, transaction age, lock wait duration, p95/p99, throughput, timeouts, and resources. Compare before/after under comparable load conditions.

## 10. Operational Scenario Examples

### Scenario A: Multiple Order Update Requests Waiting on Locks

A data import causes multiple workers to update order statuses. APIs begin timing out; database CPU is moderate, but lock-waiting sessions rise.

Inspecting the wait graph shows many sessions waiting on a single blocker. The blocker opened a transaction long ago and is `idle in transaction`. The query text displays the last `UPDATE` statement, with no SQL currently running.

How to investigate:

1. Record the PID, `application_name`, and `transaction_age` of the blocker.
2. Cross-reference application logs to find the request or worker owning that connection.
3. Check whether the code path calls an external service or waits on retries inside the transaction.
4. Shorten transaction scope and ensure every branch commits or rolls back.
5. Re-run with comparable worker count and data, measuring lock waits and p99.

### Scenario B: Long Active Session Caused by Heavy Data Reads

A report runs for a long time and appears `active` across multiple samples. There is no blocker; wait events frequently relate to I/O. The execution plan shows the query scanning a large amount of data while returning few rows.

This may be a data access issue or an I/O bottleneck rather than transaction locking. Inspect filter predicates, indexes, statistics, and buffers. After tuning, compare blocks read, execution duration, and the latency of other queries using the same table.

### Scenario C: Connection Pool Exhausted While Database Has Few Queries

The application reports connection acquisition waits and rising request latency. Inside the database, most sessions are `idle`, and active session counts are low.

This suggests connections are being held too long in the application layer or the pool is misconfigured. Measure acquisition time, connection hold duration, connections in use per instance, and code paths holding connections across non-database work. Simply increasing pool size can raise total session counts without fixing connections not being returned promptly.

## 11. Common Mistakes During Observation

- **Treating every idle session as a bug:** connection pools commonly keep idle connections open for reuse.
- **Ignoring idle in transaction:** a session not running SQL can still hold a transaction, snapshot, or locks.
- **Looking only at the longest-running SQL:** a blocker may not be executing SQL at the moment of observation.
- **Taking only a single snapshot:** can miss brief waits or misread transient states.
- **Confusing query duration with CPU time:** execution duration may consist mostly of wait time.
- **Terminating a blocker immediately:** can trigger large rollbacks, lose work, or create extra recovery load.
- **Monitoring only the DB:** fails to detect connection pool waits, network delays, or post-query processing.
- **Omitting timestamps and session identifiers:** makes it hard to correlate samples over time; keep in mind PIDs can be reused.
- **Logging all SQL statements and parameters:** can expose sensitive data while increasing storage and processing costs.
- **Running monitoring queries too frequently:** observation itself can generate load, especially when querying complex catalogs or lock metadata.

## 12. Operational and Safety Rules When Handling Sessions

Before terminating or killing a session, clearly determine:

- Which application, user, or business flow owns the session.
- Whether the session is the root blocker or only one link in a wait chain.
- What changes the transaction has made and how long a rollback might take.
- Whether it can be handled at the application tier or safely allowed to finish.
- Who has authority to approve actions impacting production sessions.

During investigation, prioritize read-only monitoring queries and preserve evidence before altering session state. Terminate or kill commands can cause rollbacks, spike I/O, and disrupt business workflows. Use them only under approved operational procedures.

Access to monitoring data must be governed. Query text, usernames, client addresses, and query parameters can contain sensitive information. Normalize SQL statements, mask parameter values, limit log retention, and enforce role-based access control.

## 13. Checklist for Monitoring Sessions, Transactions, and Waiting Queries

During an incident investigation, verify:

1. Have the affected application, business flow, database, and time window been accurately identified?
2. How many sessions are active, idle, idle in transaction, and waiting?
3. Which queries are running long, and does that time reflect CPU or waits?
4. Are there long-open or idle-in-transaction sessions?
5. Are there lock-waiting sessions, and which session is the root blocker?
6. Is there a multi-layer wait chain or multiple sessions waiting on the same resource?
7. Is the displayed query text currently executing or only the session's most recent statement?
8. Is the connection pool exhausted or holding connections too long in the application tier?
9. Do observation samples share consistent timestamps and cover enough samples to confirm a trend?
10. After remediation, did lock waits, transaction age, p95/p99, throughput, and timeouts improve?

## Conclusion

Monitoring active sessions identifies who is using the database; monitoring open transactions reveals which units of work have not finished and may still hold resources; monitoring waiting queries identifies which resource is stalling progress. By connecting these signals into a wait chain over time, operators can pinpoint the root blocker and understand the blast radius.

An effective observation workflow combines session states, transaction age, wait events, query text, query statistics, application metrics, and operating system data. Every remediation should be verified with before-and-after metrics under comparable load conditions. This enables operations teams to find the true cause, reduce wait times, and maintain stable database performance.
