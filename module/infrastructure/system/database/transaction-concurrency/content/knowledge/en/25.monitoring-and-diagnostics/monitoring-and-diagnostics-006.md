# Monitoring Idle Yet Open Transactions

A database session may not be running any SQL statement while still holding an unfinished transaction. This state typically arises when an application runs `BEGIN`, reads or updates data, and then waits on another step before issuing `COMMIT` or `ROLLBACK`. In PostgreSQL, this state is displayed as `idle in transaction`; after a statement errors out and the application has not rolled back, it appears as `idle in transaction (aborted)`.

This state requires monitoring because the transaction remains open even though the backend is idle. It can hold row locks, hold uncommitted changes, force other transactions to wait, pin snapshots or transaction horizons in certain cases, and occupy connections in the pool. An `idle` session with no open transaction is normally just a connection waiting to be reused; do not confuse it with an open transaction holding resources.

To diagnose properly, answer three questions: which session holds the transaction, how long has that transaction been open, and what resources or work is it holding back? Only then decide whether to have the application finish the transaction, terminate the session, or adjust timeouts.

## 1. Distinguishing Idle Sessions from Idle Transactions

A **session/connection** is a client connection to the database. A **transaction** is a unit of data operations bounded by transaction begin and end. Whether a session is active, waiting, or running no statement does not by itself tell you whether a transaction has ended.

Common states:

| State | Meaning | Primary Risk |
|---|---|---|
| `active` | Backend is executing a statement | May run long, hold locks, or wait on resources |
| `idle` | No running statement and no open transaction pending | Normally an idle pooled connection |
| `idle in transaction` | No running statement, yet a transaction remains open | Can hold locks, snapshots, uncommitted changes, and pool connections |
| `idle in transaction (aborted)` | Transaction hit an error and is aborted, yet the client has not rolled back/ended it | Transaction still exists; subsequent statements are usually rejected until rollback |
| `fastpath function call` | Backend is executing a fast-path function call | Inspect the specific call and workload |

Exact state names vary by DBMS. PostgreSQL explicitly displays `idle in transaction`. MySQL may show a process as `Sleep` in `SHOW PROCESSLIST` while still having an open InnoDB transaction. SQL Server shows a `sleeping` session with `open_transaction_count > 0`. Oracle shows an `INACTIVE` session still linked to a row in `V$TRANSACTION`.

Therefore, looking solely at `Command`, `status`, or `PROCESSLIST` is not enough. Combine session state with engine transaction metadata.

## 2. How Does a Transaction Become Idle in Transaction?

A common pattern:

```sql
BEGIN;

SELECT balance
FROM account
WHERE account_id = 10;

-- Application pauses to make an HTTP call, wait for a user, or process data.

UPDATE account
SET balance = balance - 100
WHERE account_id = 10;

COMMIT;
```

If the application pauses after `SELECT` or `UPDATE` and before `COMMIT`, the session remains inside the transaction. While no statement is executing, PostgreSQL displays `idle in transaction`.

Common causes:

- Application code manually opens a transaction, and a branch forgets to `COMMIT` or `ROLLBACK`.
- An exception occurs, code catches the error, but does not roll back the transaction.
- The application calls an external API or waits on a message while the transaction stays open.
- An ORM or transaction framework opens a transaction at a higher layer than needed.
- A request is canceled or a client logically disconnects while the pooled connection remains held.
- A server-side cursor or streaming workflow keeps a transaction open for a long time.
- A connection is returned to the pool with an unclosed transaction due to improper transaction management.
- A batch job processes chunks sequentially while holding one transaction across the entire job.

An exception in PostgreSQL puts the transaction into an aborted state. If the application catches the exception and holds the connection without running `ROLLBACK`, the session stays in `idle in transaction (aborted)`. Subsequent statements in that transaction typically fail with an error like "current transaction is aborted" until rolled back.

## 3. Why Idle Transactions Are Dangerous

### 3.1. Holding Locks After a Statement Finishes

Locks acquired during a transaction are typically held until the transaction ends. For instance, a session that executed an `UPDATE` and paused before committing still holds its row lock. Another session trying to update the same row must wait, even though the lock-holding session is executing no SQL.

```text
Session A                         Session B
------------------------------    ------------------------------
BEGIN                             BEGIN
UPDATE account ...                UPDATE account ...
  acquires row lock                 waits on A's row lock
no statement running              still blocked
idle in transaction               lock wait
```

One idle transaction can block multiple sessions. Downstream sessions can form a blocking chain: B waits on A, C waits on B, D waits on C. Finding the first waiting session does not automatically point to the root lock holder; trace backward up the blocking chain.

### 3.2. Holding Uncommitted Changes

If a transaction has executed `INSERT`, `UPDATE`, or `DELETE` without committing, those changes have not become committed state for other transactions. Other transactions may read older versions, wait on locks, or hit conflicts depending on the statement and isolation level.

Long-open transactions also increase the time required if the application or engine rolls back a large volume of work. If the session is terminated, the DBMS must undo uncommitted changes; rollback can take significant time and generate extra I/O.

### 3.3. Potentially Blocking VACUUM and Retaining Old Row Versions

In PostgreSQL, an old snapshot can prevent `VACUUM` from reclaiming tuple versions still visible to that snapshot. A `REPEATABLE READ` or `SERIALIZABLE` transaction holding an old snapshot can pin the visibility horizon backward, causing dead tuples to accumulate.

However, not every `idle in transaction` session pins an old snapshot in the same way. Under `READ COMMITTED`, snapshots are normally statement-scoped; once a statement finishes, an idle transaction does not necessarily hold that statement snapshot. Transactions that performed writes, cursors, exported snapshots, and other states still require inspection. Check `backend_xmin` alongside isolation level instead of jumping to conclusions from the state label alone.

### 3.4. Exhausting the Connection Pool

A connection sitting inside an unfinished transaction cannot be safely reused by the pool for another request. If many requests leave transactions idle, the pool can run out of connections even while database CPU is low and few queries are active.

Common symptoms:

- New requests wait a long time to acquire a connection.
- Pool metrics report pending acquisitions or timeouts.
- The database shows many `idle in transaction` sessions or sleeping sessions with open transactions.
- Throughput drops despite low database CPU usage.
- A few lock-holding transactions cause cascading slowdowns across other requests.

### 3.5. Increasing Deadlock and Timeout Risks

An idle session holding locks forces other transactions to wait longer. If other transactions hold additional locks and wait in the opposite direction, a deadlock can form. An idle session does not create a deadlock cycle merely by being idle, yet it can act as a resource-holding link in the wait cycle.

## 4. Monitoring in PostgreSQL with pg_stat_activity

`pg_stat_activity` is the primary view to inspect. It provides state, transaction start time, statement start time, backend xmin, wait events, application name, and the most recent query.

```sql
SELECT pid,
       usename,
       application_name,
       client_addr,
       state,
       xact_start,
       clock_timestamp() - xact_start AS transaction_age,
       state_change,
       clock_timestamp() - state_change AS state_age,
       backend_xid,
       backend_xmin,
       age(backend_xmin) AS xmin_age,
       wait_event_type,
       wait_event,
       left(query, 300) AS last_query
FROM pg_stat_activity
WHERE datname = current_database()
  AND state IN ('idle in transaction', 'idle in transaction (aborted)')
ORDER BY xact_start NULLS LAST;
```

Key columns:

- `pid`: backend process ID; used to correlate with locks and administrative functions.
- `usename`, `application_name`, `client_addr`: identify the user, application, and client source.
- `state`: distinguishes `idle in transaction` from `idle` or `active`.
- `xact_start`: timestamp when the current transaction started; `NULL` if no transaction is open.
- `state_change`: timestamp when the backend entered its current state; useful for seeing how long it has been idle.
- `backend_xid`: backend's transaction ID if one has been assigned.
- `backend_xmin`: `xmin` held by the backend if any; helps assess snapshot horizon impact.
- `wait_event_type`, `wait_event`: what the backend is waiting on. An idle session typically waits on the client to send the next command; this does not mean it is waiting on a lock.
- `query`: for idle sessions, usually the most recently executed statement, not a currently running one.

`xact_start` measures transaction age; `state_change` measures time in the current state. These two values answer different questions. A transaction may have been open for 30 minutes yet idle for only 5 seconds, or idle for nearly the entire transaction duration.

### 4.1. Listing the Longest-Open Transactions

```sql
SELECT pid,
       usename,
       application_name,
       state,
       clock_timestamp() - xact_start AS transaction_age,
       clock_timestamp() - state_change AS state_age,
       backend_xmin,
       left(query, 200) AS last_query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
  AND pid <> pg_backend_pid()
ORDER BY xact_start
LIMIT 30;
```

This query includes both transactions actively executing statements and idle transactions. It helps find the oldest transactions, though you still need to filter by state and wait events to understand the cause.

### 4.2. Counting Sessions by State

```sql
SELECT state,
       COUNT(*) AS session_count,
       MAX(clock_timestamp() - xact_start) AS oldest_transaction
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY session_count DESC;
```

Tracking trends over time is more valuable than a single snapshot. A handful of brief idle-in-transaction sessions may be benign; steadily rising counts or transaction ages exceeding business thresholds warrant alerts.

## 5. Finding Blockers Caused by Idle Transactions in PostgreSQL

An idle session is only a blocker when it holds a lock or resource needed by another session. Use `pg_blocking_pids()` to find direct wait relationships:

```sql
SELECT waiting.pid AS waiting_pid,
       waiting.application_name AS waiting_app,
       waiting.state AS waiting_state,
       waiting.wait_event_type,
       waiting.wait_event,
       blocker.pid AS blocker_pid,
       blocker.usename AS blocker_user,
       blocker.application_name AS blocker_app,
       blocker.state AS blocker_state,
       blocker.xact_start AS blocker_xact_start,
       clock_timestamp() - blocker.xact_start AS blocker_xact_age,
       left(blocker.query, 250) AS blocker_last_query
FROM pg_stat_activity AS waiting
CROSS JOIN LATERAL unnest(pg_blocking_pids(waiting.pid)) AS blocked_by(pid)
JOIN pg_stat_activity AS blocker ON blocker.pid = blocked_by.pid
WHERE waiting.wait_event_type = 'Lock'
ORDER BY blocker.xact_start NULLS FIRST;
```

If `blocker_state` is `idle in transaction`, the backend holds locks without executing a statement at observation time. Identify the owning application and transaction age before deciding how to respond.

To inspect locks held by involved backends:

```sql
SELECT a.pid,
       a.application_name,
       a.state,
       l.locktype,
       l.mode,
       l.granted,
       l.relation::regclass AS relation,
       l.page,
       l.tuple,
       a.xact_start,
       left(a.query, 200) AS last_query
FROM pg_locks AS l
JOIN pg_stat_activity AS a ON a.pid = l.pid
WHERE a.datname = current_database()
ORDER BY a.xact_start NULLS LAST, a.pid;
```

`pg_locks` can contain many lock types; not every entry is a row lock or a blocking lock. Read `locktype`, `mode`, and `granted`, and cross-reference with waiting PIDs. PostgreSQL implements tuple-level locking whose metadata differs from a simple one-row-per-lock-entry model in `pg_locks`; do not count `pg_locks` rows to infer how many table rows are locked.

## 6. Monitoring Impact on VACUUM and MVCC

If you suspect an idle transaction is pinning an old snapshot, inspect `backend_xmin`:

```sql
SELECT pid,
       usename,
       application_name,
       state,
       xact_start,
       backend_xmin,
       age(backend_xmin) AS xmin_age,
       left(query, 200) AS last_query
FROM pg_stat_activity
WHERE backend_xmin IS NOT NULL
ORDER BY age(backend_xmin) DESC;
```

Also inspect dead tuples and the most recent autovacuum run:

```sql
SELECT schemaname,
       relname,
       n_live_tup,
       n_dead_tup,
       last_autovacuum,
       autovacuum_count
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 20;
```

`n_dead_tup` is a statistical estimate, not an exact instantaneous count. An idle transaction with an old `backend_xmin` is one clue; also check replication slots, prepared transactions, and standby feedback because those sources can also hold back the horizon.

Inspect replication slots:

```sql
SELECT slot_name,
       slot_type,
       active,
       xmin,
       catalog_xmin,
       restart_lsn
FROM pg_replication_slots
ORDER BY slot_name;
```

If `backend_xmin` is `NULL` or the idle session does not hold a persistent snapshot, that does not prove the session is harmless: it can still hold row/table locks or uncommitted writes. Combine lock info with transaction state.

## 7. Monitoring MySQL and InnoDB

In MySQL, `SHOW PROCESSLIST` may show a connection in `Sleep` state. `Sleep` only indicates the connection is not currently executing a statement. To check whether it has an open InnoDB transaction, inspect `information_schema.innodb_trx`.

```sql
SELECT trx_id,
       trx_state,
       trx_started,
       TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS trx_age_seconds,
       trx_mysql_thread_id,
       trx_isolation_level,
       trx_rows_locked,
       trx_rows_modified,
       trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

Join with the process list to identify sleeping sessions:

```sql
SELECT p.ID,
       p.USER,
       p.HOST,
       p.DB,
       p.COMMAND,
       p.TIME AS command_time_seconds,
       p.STATE,
       t.trx_id,
       t.trx_state,
       t.trx_started,
       TIMESTAMPDIFF(SECOND, t.trx_started, NOW()) AS trx_age_seconds,
       t.trx_rows_locked,
       t.trx_rows_modified,
       t.trx_query
FROM information_schema.PROCESSLIST AS p
JOIN information_schema.innodb_trx AS t
  ON t.trx_mysql_thread_id = p.ID
ORDER BY t.trx_started;
```

If `COMMAND = 'Sleep'` while a matching row exists in `innodb_trx`, the connection is idle yet holds an open InnoDB transaction. `trx_query` can be `NULL` when no statement is running; `trx_started` shows when the transaction began.

### 7.1. Viewing Transactions Waiting on Locks

```sql
SELECT *
FROM sys.innodb_lock_waits;
```

This view helps inspect waiting vs. blocking transactions on MySQL versions that include the `sys` schema. If unavailable or lacking permissions, use `performance_schema.data_locks`, `performance_schema.data_lock_waits`, and `information_schema.innodb_trx` for your running version.

### 7.2. Distinguishing Wait Timeouts from Idle Transactions

`innodb_lock_wait_timeout` limits how long a transaction waits for an InnoDB lock; it is not a dedicated timeout for an idle transaction holding locks. `wait_timeout` governs how long a connection can remain inactive before the server closes it per configuration; relying on `wait_timeout` to manage transactions can cause unexpected connection pool disconnects.

If the server closes a connection with an uncommitted transaction, InnoDB rolls back that transaction when cleaning up the connection. However, do not treat connection timeouts as a primary transaction-management mechanism. Applications must explicitly commit or roll back and monitor long-open transactions.

## 8. Monitoring SQL Server

SQL Server can have sessions in `sleeping` status that still hold open transactions. `sys.dm_exec_sessions.open_transaction_count` and transaction DMVs help identify this condition.

```sql
SELECT s.session_id,
       s.login_name,
       s.host_name,
       s.program_name,
       s.status AS session_status,
       s.open_transaction_count,
       at.transaction_id,
       at.transaction_begin_time,
       DATEDIFF(SECOND, at.transaction_begin_time, SYSDATETIME())
           AS transaction_age_seconds,
       at.transaction_state,
       r.status AS request_status,
       r.wait_type,
       r.blocking_session_id,
       txt.text AS current_sql
FROM sys.dm_exec_sessions AS s
LEFT JOIN sys.dm_tran_session_transactions AS st
  ON st.session_id = s.session_id
LEFT JOIN sys.dm_tran_active_transactions AS at
  ON at.transaction_id = st.transaction_id
LEFT JOIN sys.dm_exec_requests AS r
  ON r.session_id = s.session_id
OUTER APPLY sys.dm_exec_sql_text(r.sql_handle) AS txt
WHERE s.is_user_process = 1
  AND s.open_transaction_count > 0
ORDER BY at.transaction_begin_time;
```

A `sleeping` session with `open_transaction_count > 0` is a clear warning sign: the previous request finished or the session is waiting on the client, yet the transaction was never closed. `current_sql` may be `NULL` since no request is active; check the input buffer, application name, host, and application logs to identify what opened the transaction.

### 8.1. DBCC OPENTRAN

In the target database under investigation:

```sql
DBCC OPENTRAN;
```

This command reports the oldest active transaction in the database. It is useful for spotting transactions preventing log truncation or long-running transactions, though it does not replace listing all sessions and blocking chains.

### 8.2. Finding Blockers

```sql
SELECT r.session_id AS waiting_session_id,
       r.blocking_session_id,
       r.wait_type,
       r.wait_time,
       s.status AS blocker_session_status,
       s.open_transaction_count,
       s.login_name,
       s.host_name,
       s.program_name
FROM sys.dm_exec_requests AS r
JOIN sys.dm_exec_sessions AS s
  ON s.session_id = r.blocking_session_id
WHERE r.blocking_session_id <> 0
ORDER BY r.wait_time DESC;
```

If the blocker session is `sleeping` with an open transaction, identify which application owns the connection and why the transaction has not ended. DMV read privileges depend on the monitoring account's server/database permissions.

## 9. Monitoring Oracle

In Oracle, `V$SESSION.STATUS = 'INACTIVE'` indicates the session is not currently executing a database call. The session can still be attached to an open transaction. Join `V$SESSION.TADDR` with `V$TRANSACTION.ADDR`:

```sql
SELECT s.sid,
       s.serial#,
       s.username,
       s.status,
       s.machine,
       s.program,
       s.module,
       s.last_call_et,
       t.start_time,
       t.used_ublk,
       t.used_urec
FROM v$session s
JOIN v$transaction t
  ON t.addr = s.taddr
WHERE s.type = 'USER'
  AND s.status = 'INACTIVE'
ORDER BY t.start_time;
```

For an inactive session, `LAST_CALL_ET` is the number of seconds since the last call finished. `START_TIME` is when the transaction began; `USED_UBLK` and `USED_UREC` indicate undo consumption in blocks and records. An inactive session with an open transaction is not always a bug: an application might be midway through a valid workflow. Evaluate transaction age, locks, module, machine, and actual impact together.

`V$` views require appropriate privileges. In RAC environments, query `GV$` views to cover all instances.

## 10. Hands-On Lab: Creating an Idle-in-Transaction Blocker in PostgreSQL

This lab uses a dedicated test table. Do not run it on production business tables.

### Setup

```sql
DROP TABLE IF EXISTS idle_tx_demo;

CREATE TABLE idle_tx_demo (
    id INTEGER PRIMARY KEY,
    value INTEGER NOT NULL
);

INSERT INTO idle_tx_demo VALUES (1, 100);
```

Open three PostgreSQL sessions: A, B, and Monitor.

### Session A: Open a Transaction and Hold a Row Lock

```sql
BEGIN;

UPDATE idle_tx_demo
SET value = value + 1
WHERE id = 1;

-- Stop here, do not COMMIT or ROLLBACK.
```

Session A modified the row without committing. After `UPDATE` completes, A enters `idle in transaction` while still holding the row lock.

### Session B: Attempt to Update the Same Row

```sql
BEGIN;

UPDATE idle_tx_demo
SET value = value + 10
WHERE id = 1;
```

B's statement waits on the lock held by A.

### Session Monitor: Find the Blocker

```sql
SELECT waiting.pid AS waiting_pid,
       waiting.state AS waiting_state,
       blocker.pid AS blocker_pid,
       blocker.state AS blocker_state,
       blocker.xact_start AS blocker_xact_start,
       clock_timestamp() - blocker.xact_start AS blocker_age,
       blocker.application_name,
       blocker.query AS blocker_last_query
FROM pg_stat_activity AS waiting
CROSS JOIN LATERAL unnest(pg_blocking_pids(waiting.pid)) AS b(pid)
JOIN pg_stat_activity AS blocker ON blocker.pid = b.pid;
```

The output shows B waiting on A; A is the blocker even though A's state is `idle in transaction`.

### End the Experiment

Return to A:

```sql
ROLLBACK;
```

B's statement proceeds once the lock is released. After B succeeds, finish B:

```sql
COMMIT;
```

Verify the data:

```sql
SELECT * FROM idle_tx_demo WHERE id = 1;
```

Because A rolled back and B committed, the final value is `110`. This lab illustrates how an idle transaction can block another transaction even while the lock-holding backend is running no SQL statement.

## 11. Diagnostic Workflow When Detecting Long-Idle Transactions

When a dashboard or alert reports an idle yet open transaction, follow these steps:

1. Identify the DBMS, database, session ID, and actual transaction state.
2. Record transaction start time, time spent idle, user, host, application/module, and most recent statement.
3. Determine whether the transaction holds locks, blocks other sessions, or sits in a blocking chain.
4. For PostgreSQL, check `backend_xmin`, isolation level, prepared transactions, replication slots, and `VACUUM` impact if MVCC bloat is suspected.
5. For MySQL, join `Sleep` processlist entries with `innodb_trx`; inspect locked/modified row counts and lock waits.
6. For SQL Server, inspect `open_transaction_count`, active transaction DMVs, `DBCC OPENTRAN`, and blocking sessions.
7. For Oracle, inspect `V$SESSION`, `V$TRANSACTION`, module, machine, and undo usage.
8. Contact the application owner to identify which request/job opened the transaction and which code path failed to close it.
9. Where possible, have the application safely commit/roll back or close the connection per procedure.
10. Terminate the session only after assessing impact, confirming authorization, and accepting rollback of uncommitted work.
11. Monitor the blocking chain, pool utilization, rollback duration, and data consistency afterward.

Never terminate a session based on transaction age alone. A long transaction may be a legitimate batch or workflow; conversely, a transaction only a few seconds old holding a hot lock can cause a severe outage. Prioritize by real impact rather than a single time threshold.

## 12. Deliberate Session Termination and Rollback

Prefer handling from the application side because the application understands the active request and can finish cleanly according to business logic. If a transaction is abandoned, operations can ask the application to roll back or close the connection cleanly.

In PostgreSQL, administrators can use:

```sql
-- Requests cancellation of the running query; not a reliable way
-- to terminate a transaction that is already idle.
SELECT pg_cancel_backend(:pid);

-- Terminates the backend session; uncommitted transactions will roll back.
SELECT pg_terminate_backend(:pid);
```

`pg_cancel_backend()` mainly cancels the currently running query. If the backend is idle with no active query, canceling does not end the transaction. `pg_terminate_backend()` terminates the session; the DBMS rolls back the uncommitted transaction, which can take time.

In MySQL:

```sql
KILL QUERY <processlist_id>;
KILL CONNECTION <processlist_id>;
```

`KILL QUERY` cancels the current statement while keeping the connection; `KILL CONNECTION` closes the connection and rolls back any uncommitted transaction. In SQL Server, `KILL <session_id>` terminates the session and rolls back the transaction; use `KILL <session_id> WITH STATUSONLY` to check rollback progress where applicable. Oracle uses `ALTER SYSTEM KILL SESSION 'sid,serial#' IMMEDIATE` per DBA permissions and procedures.

Termination can trigger large rollbacks, generate heavy I/O, and cause client requests to fail. If the transaction completed partial work without committing, uncommitted changes are discarded and the application may need to retry. Log the session ID, owner, reason, timestamp, and rollback outcome for post-incident review.

## 13. Configuring Timeouts and Alerts

Timeouts are an extra safety guardrail. They do not replace proper transaction boundaries in code.

### 13.1. PostgreSQL

`idle_in_transaction_session_timeout` terminates sessions that remain idle inside a transaction longer than the configured threshold. It can be set at the role level:

```sql
ALTER ROLE app_user
SET idle_in_transaction_session_timeout = '2min';
```

Or configured at the database/role level per policy. On timeout, the session is terminated and its uncommitted transaction rolls back. Choose a threshold aligned with legitimate processing times; setting it too low can break valid operations.

Distinguish the timeouts:

| Parameter | Effect |
|---|---|
| `idle_in_transaction_session_timeout` | Terminates a session idle inside a transaction for too long |
| `idle_session_timeout` | Terminates an idle session outside a transaction; use caution with connection pools |
| `statement_timeout` | Cancels a statement running longer than the limit |
| `lock_timeout` | Cancels a statement waiting on a lock longer than the limit |

`statement_timeout` and `lock_timeout` do not handle a session that becomes idle after a fast statement succeeds. To catch that case, you need a dedicated idle-in-transaction timeout.

### 13.2. MySQL/InnoDB

Monitor `innodb_trx` and the process list periodically. `innodb_lock_wait_timeout` governs how long a transaction waits for a lock, not how long a transaction may stay idle. `wait_timeout` controls connection inactivity; closing connections can trigger rollbacks and force the pool to open new connections. Weigh pool and application impact before tuning it.

### 13.3. SQL Server

SQL Server lacks a single simple server parameter equivalent to `idle_in_transaction_session_timeout` across all sessions. Monitor DMVs, transaction age, blocking, and transaction log usage; configure appropriate timeouts in the application/driver and ensure code always rolls back on error paths. `SET LOCK_TIMEOUT` only limits lock wait time and does not terminate a sleeping session holding an open transaction.

### 13.4. Oracle

Oracle Profiles can use `IDLE_TIME` to limit session inactivity when resource limits are enabled. When a session is terminated, uncommitted transactions roll back. DBAs must check profile policies, enforcement scope, and impact on session pools before enabling.

### 13.5. Designing Alerts

Do not apply one threshold across all workloads. Track:

- Count of `idle in transaction` / sleeping-with-open-transaction sessions.
- Maximum transaction age and transaction age percentiles.
- Age in idle state.
- Blocker count and sessions blocked per blocker.
- Total lock wait time and blocking duration.
- Connection pool active, idle, and pending acquisition counts.
- Dead tuples, vacuum lag, and oldest `xmin` in PostgreSQL.
- Transaction log/undo usage appropriate to the DBMS.
- Counts of terminated, timed-out, and rolled-back transactions.

Alerts should distinguish an idle session affecting nobody from a session blocking hundreds of requests. Emit early warnings on transaction age and escalate severity when the session becomes a blocker or degrades pooling or maintenance.

## 14. Prevention at the Application Layer

### 14.1. Scope Transactions Strictly Around Atomic Work

Follow a clear boundary pattern:

```text
validate request outside transaction

BEGIN
  read/lock required data
  check invariants
  write related changes
COMMIT

call external services or perform post-processing after commit
```

If external service calls are needed, consider a transactional outbox to record the intent within the same transaction and let a worker send it post-commit. Never hold a transaction open while waiting on HTTP calls, messages, or user input.

### 14.2. Always Roll Back on Errors

In Java JDBC, manage transactions and connections with `try/finally` or a transaction framework. Example:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateAccount(connection, request);
        insertLedgerEntries(connection, request);
        connection.commit();
    } catch (Exception e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            e.addSuppressed(rollbackError);
        }
        throw e;
    }
}
```

This snippet illustrates rolling back on error and closing the connection. Production code must also handle failures during `setAutoCommit(false)`, ambiguous commit outcomes on connection loss, exception hierarchies, and framework transaction managers. If commit fails with a network error, do not assume rollback occurred; reconcile by idempotency key or request ID before retrying.

### 14.3. Never Return Connections to the Pool with an Open Transaction

Connection pools may reset certain states upon return, yet you should never rely on ambiguous reset behavior to rescue sloppy code. Always commit or roll back before returning the connection. Some pools provide leak detection or rollback open transactions on recycle; treat those as safety nets, not a substitute for transaction management.

### 14.4. Avoid Holding Transactions Across Slow Operations

- Do not wait for user input inside a transaction.
- Do not call partner APIs while holding row locks.
- Do not process large files or run heavy CPU computations between `BEGIN` and `COMMIT` if separable.
- Do not stream large result sets inside a single snapshot transaction unless that snapshot consistency is strictly required.
- For large batches, break work into chunks with checkpoints and proper idempotency.

### 14.5. Record Transaction Context

Set `application_name` in PostgreSQL or the equivalent module/client identifier in your DBMS so DBAs can trace sessions back to services/jobs. Logs should include request ID, transaction start, connection ID, and commit/rollback timestamps. Avoid logging sensitive data or statements containing secret literals.

## 15. Quick Diagnostic Checklist

When an idle yet open transaction is detected, determine:

1. Is the session `idle`, `idle in transaction`, `sleeping`, or `INACTIVE`?
2. Is a transaction actually open: `xact_start`, `innodb_trx`, `open_transaction_count`, or `V$TRANSACTION`?
3. How long has the transaction been open, and how long has it been idle?
4. Who is the user, host, application, module, and request/job owner?
5. Which data did the most recent SQL statement read or write?
6. Is the session holding locks or acting as a blocker?
7. Is there a blocking chain or pool exhaustion?
8. In PostgreSQL, is `backend_xmin` old and is `autovacuum` hindered?
9. In MySQL, does the transaction have many locked/modified rows?
10. In SQL Server, is the transaction pinning the log or holding critical locks?
11. In Oracle, how many undo blocks/records is the transaction consuming?
12. Can the application be asked to roll back or commit safely?
13. If terminated, how long might rollback take and which requests will be affected?
14. What timeout, leak detection, or code fix is needed to prevent recurrence?

## 16. Conclusion

A session executing no SQL statement does not mean its transaction has ended. `idle in transaction` in PostgreSQL, `Sleep` paired with an `innodb_trx` row in MySQL, `sleeping` sessions with `open_transaction_count` in SQL Server, and `INACTIVE` sessions linked to `V$TRANSACTION` in Oracle can all represent unclosed transactions.

Idle transactions can hold locks, block other requests, retain uncommitted changes, exhaust connection pools, and in some engines pin snapshots that stall MVCC cleanup. Monitor transaction age alongside state age, identify owners, locate blockers, and assess real impact. When intervening, prefer closing the transaction from the application; terminate sessions only after understanding rollback cost. Timeouts and leak detection enable early detection, but the lasting fix is keeping transactions short, rolling back on every error path, and never waiting on external services while holding a transaction open.
