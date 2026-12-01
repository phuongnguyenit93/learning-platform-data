# Configuring Lock Timeouts, Query Timeouts, and Operation Cancellation

In a database system with concurrent transactions, a query may have to wait on a lock held by another transaction. Another query may run too long due to reading too much data, executing an expensive join, or waiting on I/O. An application may also need to stop an operation when a user cancels a request or an API time budget expires.

Lock timeouts, statement/query timeouts, and operation cancellation solve related but distinct problems. A lock timeout limits how long an operation waits to acquire a lock. A statement timeout limits how long a statement is allowed to execute. Cancellation asks the DBMS to stop a running statement or session. Misconfiguring them can let transactions hold locks too long, cause cascading failures, or trick the application into assuming a query stopped while the database keeps processing it.

Within DATABASE_PERFORMANCE, limits should be derived from the application's time budget, account for engine-specific configuration scopes, handle post-cancellation transaction state cleanly, and measure wait causes with diagnostic tools. No single timeout value fits all workloads; values must reflect SLOs, normal execution times, concurrency levels, and application recovery capabilities.

## 1. Distinguishing Timeout Types

### 1.1. Lock Timeout

A lock timeout bounds how long an operation waits to acquire a lock held by another transaction. Once the threshold is exceeded, the engine returns an error or aborts the statement per its rules.

Example: transaction A updates an orders row and has not yet committed. Transaction B wants to update the same row. If B is allowed to wait at most 500 milliseconds for a lock, after that interval B receives a lock timeout error instead of waiting indefinitely.

Lock timeouts are useful when:

- A transaction holds a lock abnormally long.
- An API must respond within a bounded window.
- Hot rows experience heavy concurrent contention.
- Batches or workers should not tie up connections too long while blocked.

A lock timeout does not limit CPU time, I/O time, or join execution time after the lock is acquired. A query may wait zero milliseconds for locks and still run for minutes.

### 1.2. Statement Timeout or Query Timeout

A statement timeout bounds total statement execution time via the DBMS engine's mechanism. Depending on the engine, this may include lock wait time, reading data, computation, sorting, and returning results.

A query timeout in a driver or application library is typically the limit the client waits for results. Upon expiration, the driver may send a cancel request to the server, abort the current request, or close the connection depending on protocol and implementation.

These two limits are not identical:

- Server-side statement timeouts are enforced by the database per engine settings.
- Client-side command timeouts are tracked by the driver or application.
- If the client times out without the server receiving a cancel signal, the statement can keep running.
- If the server cancels the statement first, the application must catch and handle the corresponding error.

### 1.3. Transaction Timeouts and Idle Timeouts

Do not confuse statement execution limits with transaction or session lifetimes:

- A transaction can contain multiple statements; bounding individual statements does not necessarily bound total transaction duration.
- An idle-in-transaction timeout typically closes a session or aborts a transaction when a client opens a transaction and sends no commands for a configured interval.
- A connection idle timeout typically closes inactive connections; it does not necessarily halt an actively running statement.
- A connection pool acquisition timeout limits how long the application waits to borrow a connection, not how long the database executes SQL.

An API can time out waiting for a connection in the pool before any SQL even reaches the database. When diagnosing timeouts, pinpoint whether the timeout fired at the pool, driver, server statement, lock, or transaction layer.

### 1.4. Cancellation Differs from Timeouts

Cancellation is an explicit action requesting that a running statement or session stop. It can be triggered by:

- A user clicking a cancel button.
- An HTTP request being aborted or hitting its deadline.
- A driver detecting a command timeout.
- A DBA proactively canceling a high-load query.
- A worker stopping work due to lease expiration or rescheduling.

Cancellation does not guarantee that prior writes are rolled back identically across every engine. Determine how far the statement progressed, whether the transaction remains open, and whether the entire transaction must be rolled back.

## 2. Designing a Time Budget from Application to Database

Timeouts should be designed top-down from the request or job deadline and allocated across layers. Never set an arbitrary huge database timeout that lets the API hang past its SLO.

Example API with a 2-second response budget:

| Component | Illustrative budget |
|---|---:|
| Connection pool wait | 200 ms |
| Statement execution, including lock wait time | 1,200 ms |
| Lock wait limit inside the statement budget | Max 300 ms |
| Application processing and response transfer | 300 ms |
| Remaining buffer | 300 ms |

These values are illustrative to show budget allocation. The four components summing to 2 seconds are pool wait, statement execution, application processing, and buffer. The 300 ms lock wait limit sits inside the 1,200 ms statement budget rather than adding extra time on top.

A practical ordering of limits:

1. Lock timeout shorter than statement timeout so contention fails fast.
2. Server-side statement timeout short enough that the database halts the statement before the request's final deadline.
3. Client command timeout slightly longer than the server timeout so the application can receive the server error and clean up the transaction.
4. Overall request deadline covering pool wait, SQL, application logic, and response transfer.

If the client timeout is shorter than the server timeout, connections may be abandoned while the server keeps running. If the server timeout greatly exceeds the request deadline, database resources remain tied up long after the user has disconnected.

### 2.1. Choosing Limits by Workload Type

| Workload | Limits to consider |
|---|---|
| Interactive API | Short lock wait, SLO-aligned statement timeout, cancel on request abort |
| Large reports | Longer timeout paired with quotas, concurrency caps, and resource governance |
| Batch jobs | Per-batch deadlines, bounded transaction sizes, and resumability |
| Queue workers | Lock wait aligned with lease, short transactions, and claim/retry mechanisms |
| Migrations/DDL | Dedicated DDL lock wait limits and safe abort procedures |
| Administrative tasks | Controlled timeouts, progress tracking, and rollback on stop |

Never apply ultra-short timeouts uniformly to every query. Legitimate multi-minute reports would fail repeatedly under interactive API policies. Segregate workloads by role, connection pool, job class, or per-statement configuration.

## 3. PostgreSQL: `lock_timeout` and `statement_timeout`

PostgreSQL provides distinct parameters:

- `lock_timeout`: limits wait time for each lock acquisition attempt.
- `statement_timeout`: limits statement execution duration.
- `idle_in_transaction_session_timeout`: terminates sessions holding an open transaction idle beyond the configured duration.

Example setting transaction-local limits:

~~~sql
BEGIN;

SET LOCAL lock_timeout = '300ms';
SET LOCAL statement_timeout = '1500ms';

UPDATE orders
SET status = 'PROCESSING'
WHERE id = 125;

COMMIT;
~~~

`SET LOCAL` applies only to the current transaction and resets after COMMIT or ROLLBACK. This suits pooled connections because it minimizes the risk of leaking session settings to subsequent requests.

### 3.1. Relationship Between the Two Timeouts

`statement_timeout` tracks total statement time; `lock_timeout` applies only while waiting on a lock. If `lock_timeout` is greater than or equal to `statement_timeout`, `statement_timeout` usually aborts the operation before `lock_timeout` ever fires.

Example:

- `lock_timeout` = 300 ms.
- `statement_timeout` = 1,500 ms.

If the statement waits on a lock for over 300 ms, PostgreSQL raises a lock timeout error. If unblocked but running past 1,500 ms, `statement_timeout` cancels the statement.

### 3.2. Canceling Queries and Terminating Sessions

PostgreSQL supports two distinct administrative actions:

- `pg_cancel_backend(pid)` sends a request to cancel the backend's currently running statement.
- `pg_terminate_backend(pid)` terminates the backend session.

Canceling generally keeps the session alive so the client can recover after handling transaction state. If a statement is canceled inside an explicit transaction, the transaction usually enters an aborted state and rejects further normal statements until `ROLLBACK` or rolling back to an appropriate savepoint.

Terminating a session is stronger: the connection closes and any uncommitted transaction rolls back as the backend exits. Both require proper privileges and exact PID verification; avoid terminating a session for a single slow query when canceling suffices.

### 3.3. Common Errors

- Lock timeout typically reports SQLSTATE `55P03`.
- Statement timeout typically reports SQLSTATE `57014` with a `query canceled` message.
- `idle_in_transaction_session_timeout` targets sessions leaving transactions idle, not active statement runtimes.

When an application receives a statement cancellation error inside a transaction, roll back the transaction before returning the connection to the pool. Never return a connection with an errored transaction to the pool as if it were clean.

### 3.4. Observing Lock Waits

Inspect active sessions and wait events:

~~~sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    query_start,
    now() - query_start AS query_age,
    pg_blocking_pids(pid) AS blocking_pids,
    query
FROM pg_stat_activity
WHERE state <> 'idle';
~~~

`pg_locks` provides lower-level lock visibility. Combine blocked PIDs with blocker PIDs, transaction age, and running SQL to trace root causes. Restrict access to query text because statements may contain sensitive data.

## 4. SQL Server: `SET LOCK_TIMEOUT` and Command Timeouts

SQL Server provides:

~~~sql
SET LOCK_TIMEOUT 300;
~~~

Values are in milliseconds:

- `-1`: wait indefinitely (typical default).
- `0`: do not wait; return an error immediately if the lock cannot be acquired.
- Positive integer: maximum wait time in milliseconds.

Example:

~~~sql
SET LOCK_TIMEOUT 300;

BEGIN TRANSACTION;

UPDATE dbo.Orders
SET status = 'PROCESSING'
WHERE id = 125;

COMMIT TRANSACTION;

SET LOCK_TIMEOUT -1;
~~~

`SET LOCK_TIMEOUT` is session-scoped and persists after COMMIT. When using a connection pool, restore the original value before returning the connection or rely on a verified pool session-reset mechanism.

### 4.1. Handling Lock Timeout Errors

SQL Server typically raises error 1222 when a lock wait times out. The statement aborts, yet you must not assume the enclosing transaction automatically rolled back completely. Applications or stored procedures must inspect transaction state and roll back as appropriate.

Handling pattern:

~~~sql
SET LOCK_TIMEOUT 300;

BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE dbo.Orders
    SET status = 'PROCESSING'
    WHERE id = 125;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    SET LOCK_TIMEOUT -1;
    THROW;
END CATCH;
~~~

This is an illustrative pattern; integrate it with your application's transaction ownership rules. If an outer caller owns the transaction, avoid blindly rolling back a transaction owned by the caller if the contract expects the caller to manage it.

### 4.2. Query Timeouts Live on the Client

SQL Server has no general T-SQL setting equivalent to PostgreSQL's `statement_timeout` for all incoming client requests. Query timeouts are normally configured in the driver or framework, such as ADO.NET `CommandTimeout` or JDBC `setQueryTimeout`.

When a command timeout fires, the driver typically sends an attention packet asking SQL Server to halt the request. Verify exact behavior by driver, version, and network conditions. Explicit transactions may still require explicit application rollback.

Do not confuse SQL Server's `remote query timeout` option with client SQL query timeouts. `remote query timeout` primarily governs outbound queries from SQL Server to remote servers.

### 4.3. Canceling Requests and KILLing Sessions

- Client/driver cancellation requests stopping the active request.
- `KILL session_id` terminates the session, requiring SQL Server to roll back open transactions.
- Rollback can take significant time; use `KILL session_id WITH STATUSONLY` to check rollback progress where appropriate.

`KILL` has far broader impact than canceling a statement. Verify session ID, login, host, active transaction, and blocker details before using it.

### 4.4. Diagnosing Blocking

Start with:

- `sys.dm_exec_requests`: active requests, `blocking_session_id`, `wait_type`, `wait_time`.
- `sys.dm_tran_locks`: granted and requested locks.
- `sys.dm_exec_sessions`: session metadata.
- Actual execution plans and Extended Events to inspect statements and timeout/deadlock events.

Wait types prefixed with `LCK_M_` usually relate to lock waits. Locate the transaction holding the lock long, not just the blocked session.

## 5. MySQL InnoDB: Row Locks, Metadata Locks, and Query Timeouts

MySQL uses distinct parameters for different wait types:

- `innodb_lock_wait_timeout`: InnoDB row lock wait limit, in seconds.
- `lock_wait_timeout`: metadata lock wait limit, also in seconds.
- `max_execution_time`: SELECT execution time limit, in milliseconds on supported versions.

These two lock wait settings do not substitute for one another. An `ALTER TABLE` can wait on a metadata lock regardless of `innodb_lock_wait_timeout`.

### 5.1. Setting InnoDB Row Lock Timeouts

~~~sql
SET SESSION innodb_lock_wait_timeout = 2;

START TRANSACTION;

UPDATE orders
SET status = 'PROCESSING'
WHERE id = 125;

COMMIT;
~~~

The value above illustrates two seconds. `innodb_lock_wait_timeout` can be set at session or global scope depending on privileges and version. With connection pooling, reset session variables after requests or initialize connections with a consistent profile.

### 5.2. Metadata Lock Timeouts

Metadata locks protect table structure and metadata when DDL or other statements require access. Configure a separate limit:

~~~sql
SET SESSION lock_wait_timeout = 5;
~~~

This limits metadata lock waits to five seconds. It does not replace InnoDB's row lock timeout. When DDL blocks, identify which transaction holds the metadata lock; even an uncommitted read or write transaction can block DDL.

### 5.3. Limiting SELECT Duration

MySQL supports limiting SELECT execution time via system variables or optimizer hints in supported versions:

~~~sql
SELECT /*+ MAX_EXECUTION_TIME(1200) */
    id, customer_id, total_amount
FROM orders
WHERE status = 'OPEN';
~~~

The value 1200 is in milliseconds. `max_execution_time` can be set at session or global scope. Verify version and statement compatibility; this mechanism is not a general timeout for INSERT, UPDATE, DELETE, or full transactions.

### 5.4. Canceling Queries

MySQL distinguishes:

- `KILL QUERY connection_id`: cancels the active statement while keeping the connection open.
- `KILL CONNECTION connection_id`: terminates the connection; uncommitted transactions roll back when the session closes.

Applications can also send cancellations through drivers. Verify that the driver actually transmits the cancel and that the connection remains healthy afterward.

### 5.5. Transaction State After Lock Wait Timeouts

By default, InnoDB typically rolls back only the statement that hit a lock wait timeout, not necessarily the entire transaction. `innodb_rollback_on_timeout` can change this behavior to roll back the entire transaction. Deadlocks are handled differently by InnoDB: one transaction is chosen as the victim and rolled back.

For multi-statement business flows, applications should usually roll back the entire transaction when any statement times out to avoid committing unintended partial work. Do not keep using a transaction solely because the engine rolled back only one statement by default.

### 5.6. Diagnosing Lock Waits

Use Performance Schema:

- `performance_schema.data_locks`
- `performance_schema.data_lock_waits`
- `performance_schema.metadata_locks`
- `performance_schema.threads`

Views in the `sys` schema such as `sys.innodb_lock_waits` make reading blocker/waiter relationships easier depending on version. Combine with `SHOW PROCESSLIST`, transaction age, and active statements to pinpoint the lock-holding session.

## 6. Oracle Database: WAIT, NOWAIT, and DML_LOCK_TIMEOUT

Oracle supports lock wait controls at multiple levels:

- `SELECT ... FOR UPDATE WAIT n`: waits up to `n` seconds to acquire row locks.
- `SELECT ... FOR UPDATE NOWAIT`: fails immediately if locks cannot be acquired.
- `SELECT ... FOR UPDATE SKIP LOCKED`: skips locked rows; useful for worker queues, though it returns an incomplete snapshot at read time.
- `DML_LOCK_TIMEOUT`: limits DML lock wait time via session/system configuration.
- `DDL_LOCK_TIMEOUT`: limits how long DDL waits for locks required to alter objects.

Example:

~~~sql
SELECT id, status
FROM orders
WHERE status = 'READY'
FOR UPDATE WAIT 3;
~~~

This statement waits up to three seconds to lock matching rows. With `NOWAIT`, it errors immediately if locks are unavailable. `SKIP LOCKED` has different semantics from `WAIT`: it proceeds with unlocked rows, so use it only when business logic permits skipping rows handled by other workers.

### 6.1. `DML_LOCK_TIMEOUT` and `DDL_LOCK_TIMEOUT`

Example session configuration:

~~~sql
ALTER SESSION SET DML_LOCK_TIMEOUT = 3;
ALTER SESSION SET DDL_LOCK_TIMEOUT = 5;
~~~

Values are in seconds. `DML_LOCK_TIMEOUT` governs DML lock waits per Oracle rules; `SELECT FOR UPDATE` can specify `WAIT`/`NOWAIT` explicitly. `DDL_LOCK_TIMEOUT` governs DDL waiting on DML locks. Check version-specific documentation and reset `ALTER SESSION` settings when using connection pools.

### 6.2. Query Timeouts and Cancellation

Oracle typically receives execution limits from the driver/client, such as JDBC query timeout or OCI call timeout. These differ from `DML_LOCK_TIMEOUT`: query timeouts bound the overall call duration, whereas `DML_LOCK_TIMEOUT` focuses on lock waits.

Client cancellation can raise cancellation errors like `ORA-01013`. Terminating sessions administratively via `ALTER SYSTEM KILL SESSION` is stronger and may require rollback time. Use it only after confirming SID/serial and assessing the running transaction.

### 6.3. Diagnosing Blocking

DBAs can inspect:

- `V$SESSION`: session status, event, wait class, `blocking_session`.
- `V$LOCK`: lock type, mode, and request.
- `V$LOCKED_OBJECT`: locked objects.
- `V$SQL` and related views to locate active SQL.

Dynamic performance views require appropriate privileges. Identify the root blocker, transaction age, and lock-acquiring statement before terminating anything.

## 7. SQLite and Embedded Applications

SQLite generally uses database/page-level locking depending on journal mode and version concurrency mechanisms. Applications can configure busy waiting:

~~~sql
PRAGMA busy_timeout = 2000;
~~~

The value is in milliseconds. When the database is busy, SQLite waits up to the configured interval before returning `SQLITE_BUSY` if it still cannot proceed.

At the C API level, `sqlite3_interrupt()` requests halting a running operation on a connection. Applications using other language bindings should check their library's equivalent API. `busy_timeout` is not a general execution timer for all SQL; it governs waiting on busy/locked states per SQLite's locking model.

## 8. Statement Cancellation, Rollback, and Connection State

After a statement times out or is canceled, the application must check the transaction's state before returning the connection to the pool.

| DBMS | Statement cancel | What to verify about the transaction |
|---|---|---|
| PostgreSQL | Driver cancel or `pg_cancel_backend` | Errors inside an explicit transaction usually put the transaction in aborted state; requires `ROLLBACK` or savepoint handling |
| SQL Server | Driver sends attention/cancel | Statement halts, yet explicit transaction may remain open; check `XACT_STATE()` and roll back per contract |
| MySQL InnoDB | Driver cancel or `KILL QUERY` | Default lock wait timeout usually rolls back statement; deadlock rolls back transaction; application must enforce atomicity |
| Oracle | Driver cancel/call timeout | Statement is canceled; transaction may stay open and require rollback per business unit |
| SQLite | `sqlite3_interrupt()` or expired busy timeout | Inspect error code and transaction state; roll back if business operation requires atomicity |

Canceling one statement does not automatically undo earlier changes in the same transaction. If a transaction executed three statements and the fourth was canceled, the first three may still remain inside the open transaction. The application must roll back the entire transaction to preserve atomicity.

### 8.1. Application Handling Rules

A safe execution flow typically follows these steps:

1. Start the transaction at the rightful transaction-owning layer.
2. Apply timeouts tailored to the workload type.
3. Execute statements while observing cancellation tokens/deadlines.
4. On timeout or cancellation, stop sending new statements.
5. Roll back the transaction if business semantics require all-or-nothing atomicity.
6. Confirm the connection is clean before returning it to the pool.
7. Log timeout type, wait duration, SQL fingerprint, transaction age, and blocker if available.
8. Retry only if the error is recoverable and the operation is idempotent or guarded by an idempotency key.

Never swallow a timeout error and return success. Nor return a connection with an open transaction to the pool; the next request could inherit the previous request's transaction state or session settings.

## 9. Deadlocks Differ from Lock Timeouts

A lock timeout happens when one operation waits on a lock too long. A deadlock is a lock dependency cycle: transaction A holds a lock needed by B while B holds a lock needed by A. When the engine detects a cycle, it picks a victim transaction and aborts/rolls it back per DBMS rules.

Timeouts do not replace deadlock detection:

- A transaction can wait a long time without any deadlock.
- Deadlocks can be detected even when lock timeouts are configured very high.
- Increasing lock timeout never fixes the lock ordering causing deadlocks.
- Setting lock timeout too low can turn healthy load into timeout errors.

Common deadlock error codes:

| DBMS | Code or symptom |
|---|---|
| PostgreSQL | SQLSTATE `40P01` |
| SQL Server | Error 1205 |
| MySQL InnoDB | Error 1213 |
| Oracle | `ORA-00060` |

Root fixes usually involve consistent lock ordering, shorter transactions, updating fewer rows, indexing to avoid broad scans when locking rows, and avoiding user waits inside transactions.

### 9.1. Bounded Retries

Deadlocks or serialization failures may be retried at the transaction level if business rules allow. Use a small retry cap, exponential backoff with jitter, and an overall deadline. Before retrying, roll back the failed transaction and ensure the prior attempt triggered no uncontrolled external side effects.

Never retry infinitely. Retrying a non-idempotent transaction can send duplicate emails, double-charge accounts, or call external services multiple times. For payments or order creation, use idempotency keys and a transactional outbox or equivalent side-effect guard.

## 10. Diagnose Causes Before Raising Timeouts

When a request times out, pinpoint where it waited:

| Symptom | Possibilities to inspect |
|---|---|
| Pool acquisition timeout | Exhausted pool, connections held too long, or pool size too small |
| Lock timeout | Blocker holding locks, long transactions, hot rows, or lock ordering |
| Statement timeout | Large scans, poor joins, sort/hash spills, slow I/O, or wrong cardinality estimates |
| Client command timeout | Short driver deadline, slow network, missed cancel on server, or huge result transfer |
| Idle-in-transaction timeout | Application opens transaction then waits on external work |
| DDL lock timeout | Active transaction holding metadata/schema locks |
| Deadlock | Lock dependency cycle across transactions |

Raising timeouts only lets requests wait longer; it neither speeds up queries nor releases blockers. Before changing limits, measure:

- Time from statement submission to execution start.
- Lock wait duration and blockers.
- CPU, logical reads, physical reads, and I/O waits.
- Estimated vs. actual row counts.
- Sort/hash spills and memory grants.
- Transaction age and statements inside the transaction.
- Active, idle, and waiting connections in the pool.
- Timeout, deadlock, retry, and client-aborted request rates.

### 10.1. Finding the Root Blocker

A blocked session may be waiting on another session, which in turn waits on a third session. Trace the chain to the root blocker instead of terminating only the first waiter.

Inspect:

- How long has the blocker's transaction been open?
- Is it running SQL or sitting idle in transaction?
- Is it holding locks by reading/writing too many rows?
- Is it calling external services or waiting on a user inside the transaction?
- Can an index narrow the lock scope?
- Are multiple transactions acquiring locks in different orders?

Terminate a blocker only after assessing impact and consulting business owners. Killing a session performing heavy writes can trigger a long rollback and heavy I/O.

## 11. Timeouts and Connection Pools

Connection pools reuse sessions, meaning some timeout settings can outlive a single request:

- PostgreSQL session-level `SET` persists until reset or session close; `SET LOCAL` stays scoped to the transaction.
- SQL Server `SET LOCK_TIMEOUT` is session-scoped.
- MySQL `SET SESSION` alters connection variables.
- Oracle `ALTER SESSION` alters session attributes.

If one request sets a 200 ms timeout and returns the connection unreset, the next request may unexpectedly hit a 200 ms timeout. Conversely, a reporting request setting a huge timeout can let subsequent API requests hang far too long.

Best practices:

1. Prefer transaction-local or statement-level settings when supported by the engine.
2. If session settings are unavoidable, capture initial values and restore them in a `finally`/cleanup block.
3. Configure pool session-reset hooks and verify they run after errors and cancellations.
4. Never return connections to the pool with uncommitted/unrolled-back transactions.
5. Track connection borrow duration and pool wait counts.
6. Separate workloads with vastly different timeout profiles into distinct pools or roles if needed.

## 12. Example Timeout Design for an Order Update API

Requirement: An API transitions an order from `READY` to `PROCESSING`. If the order is locked by another transaction, the API should not wait long. Total request response must complete within roughly two seconds.

In PostgreSQL, an illustrative implementation:

~~~sql
BEGIN;

SET LOCAL lock_timeout = '250ms';
SET LOCAL statement_timeout = '1200ms';

UPDATE orders
SET status = 'PROCESSING',
    started_at = CURRENT_TIMESTAMP
WHERE id = :order_id
  AND status = 'READY';

COMMIT;
~~~

The application sets its command timeout slightly higher than the statement timeout while staying within the request deadline. When receiving a lock timeout or statement timeout error, the application rolls back the transaction, classifies the error, and returns an appropriate response.

Checks to verify:

1. An index exists on the lookup key, typically the primary key `id`.
2. The `UPDATE` touches at most one row.
3. If affected rows equal 0, the application distinguishes a nonexistent order from one no longer `READY`.
4. `lock_timeout` is short enough to prevent long waits without causing false failures under normal load.
5. `statement_timeout` covers both execution and lock wait time per PostgreSQL rules.
6. The transaction rolls back on errors before returning the connection to the pool.
7. Whether the operation can safely retry is governed by business state and idempotency.

For SQL Server, MySQL, or Oracle, substitute the corresponding timeout mechanisms described earlier. Never copy millisecond/second units verbatim or assume identical session scoping.

## 13. Workflow for Setting Up and Operating Timeouts

1. **Define business deadlines:** API, batch, or report SLOs and application overhead buffers.
2. **Classify wait types:** pool, lock, statement, metadata/DDL, network, or idle transaction.
3. **Measure baselines:** p50/p95/p99, lock wait times, query durations, CPU, I/O, and transaction age.
4. **Choose configuration scope:** statement, transaction, session, role, database, or client driver.
5. **Set lock and statement timeouts:** lock timeout normally shorter than statement timeout; align client deadlines with the server.
6. **Define cancellation behavior:** does the driver send cancel or close the connection; do DBAs cancel statements or terminate sessions?
7. **Define rollback rules:** determine which errors abort statements vs. transactions and who owns the transaction.
8. **Test under contention:** introduce controlled blockers, verify waiters time out on schedule, and verify blockers are not unexpectedly disrupted.
9. **Test long queries:** confirm statement timeouts halt queries and free resources.
10. **Test pooling:** confirm session settings reset and connections return clean after cancellations and rollbacks.
11. **Re-measure under load:** monitor throughput, latency, timeout rates, deadlocks, lock waits, and pool utilization.
12. **Tune from evidence:** fix queries/indexes/transactions when performance or contention is the cause; raise timeouts only when legitimate workloads need more time.

## 14. Common Mistakes

- **Using lock timeout as a query timeout:** queries with zero lock waits can still run very long.
- **Using query timeout as a lock timeout:** lets requests hang behind a blocker until nearly the entire deadline expires.
- **Configuring timeouts only in the driver:** the server may keep working if cancellation is not sent or received.
- **Configuring timeouts only on the server:** the client may abandon requests prematurely, leaving connections in unclear states.
- **Using identical timeouts for APIs and reports:** the two workloads have very different budgets and profiles.
- **Setting timeouts too low:** causes spurious failures under normal load and triggers retry storms.
- **Raising timeouts to mask blockers:** holds connections longer and lengthens queues.
- **Confusing idle connection timeout with query timeout:** idle connections and running statements are separate states.
- **Skipping rollback after cancel:** transactions may stay open, pinning locks and tainting the pool.
- **Failing to reset session settings:** subsequent requests inherit the prior request's timeouts.
- **Using KILL session when canceling a statement suffices:** causes broader rollbacks and disrupts other work on the session.
- **Infinite retries after timeouts/deadlocks:** raises load and risks duplicate side effects.
- **Confusing deadlocks with lock timeouts:** one is a lock cycle; the other is an exceeded wait limit.
- **Ignoring the root blocker:** killing waiters never resolves the transaction holding the lock.

## 15. Timeout and Cancellation Configuration Checklist

- [ ] Distinguished pool timeout, lock timeout, statement timeout, idle-in-transaction timeout, and client deadline.
- [ ] Defined SLOs and time budgets per workload.
- [ ] Configured lock timeout shorter than statement timeout where appropriate for the engine.
- [ ] Aligned client command timeouts with server-side timeouts and request deadlines.
- [ ] Verified exact units and session/transaction/statement scoping for your DBMS.
- [ ] Verified whether timeout errors roll back only the statement or the entire transaction.
- [ ] Used statement cancellation vs. session termination appropriately.
- [ ] Rolled back transactions or savepoints before returning connections to the pool.
- [ ] Ensured session settings are reset after requests.
- [ ] Tested timeouts both with active blockers and with unblocked long-running queries.
- [ ] Measured p95/p99, throughput, lock waits, CPU, I/O, and timeout rates.
- [ ] Diagnosed deadlocks separately with bounded retries.
- [ ] Logged enough context to identify blockers, SQL fingerprints, transaction age, and timeout type.
- [ ] Established DBA cancel/kill procedures with session verification and rollback impact assessment.

Properly configured timeouts bound how long resources remain held and give applications resilience under contention. Lock timeouts control lock wait durations; statement/query timeouts control execution durations; cancellation requests halting operations. Align all limits with application deadlines, understand your DBMS's transaction semantics, and diagnose root causes before raising limits. After every timeout or cancellation, handle transaction and connection state cleanly to avoid holding locks or leaking settings into subsequent requests.
