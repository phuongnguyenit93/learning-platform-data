# Collecting Sessions, Open Transactions, and Transaction Age

When investigating a slow database system, lock waits, or potential resource exhaustion, you need to know which sessions are connected, which transactions remain open, and how long each transaction has existed. A session may be running SQL, waiting on a lock, idle, or in an `idle in transaction` state. The last state is often hard to spot if you only look at the list of currently running queries: the session is not executing any SQL statement, yet the transaction remains open and may continue holding locks or snapshots.

The key point is to measure **session age**, **statement age**, and **transaction age** separately. These three durations answer three different questions. A connection may exist for hours while each transaction lasts only a few milliseconds; conversely, a transaction may have been open for a long time even though the last SQL statement finished and the session is sleeping.

## 1. Distinguishing Session, Request, and Transaction

Database management systems use different terminology, but during diagnostics you must distinguish the following entities:

- **Session/connection:** a logical connection from an application or administrative tool to the database. A session can be long-lived and execute many consecutive transactions.
- **Request/statement:** the SQL statement or batch currently being executed on the session. Under normal connection usage, a session typically has only one concurrent request.
- **Transaction:** a unit of data changes committed or rolled back together. A transaction can consist of multiple SQL statements and can remain open after the last SQL statement has finished.
- **Lock/wait:** a resource the session is holding or waiting for. A session may not be running SQL yet still hold locks from a previous statement in the transaction.

For example, a session in a connection pool might behave as follows:

```text
Session created
    |
    +-- Transaction 1: BEGIN -> SELECT -> UPDATE -> COMMIT
    |
    +-- Idle in pool, no open transaction
    |
    +-- Transaction 2: BEGIN -> UPDATE -> waiting on application -> COMMIT
    |                                             ^
    |                                             |
    |                                  Session idle in transaction
    |
    +-- Transaction 3: BEGIN -> SELECT -> ROLLBACK
```

In this example, session age can be much greater than transaction age. The second transaction may be holding locks even though the session has no active SQL statement.

## 2. Three Types of Age to Collect

| Metric | Measured From | Used to Answer |
|---|---|---|
| Session age | Time the connection/session was created | Which connections have existed unusually long? Is there a connection leak or is the pool holding too many sessions? |
| Query/statement age | Time the current statement started | Which SQL statement is running or waiting too long? |
| Transaction age | Time the current transaction started | Which transaction has been open too long, holding locks or holding a snapshot for too long? |

Do not use session duration to conclude that a transaction has been open too long. It is normal for a connection pool to keep sessions open for hours. Likewise, do not use the last statement time as a substitute for transaction age: a transaction might run an `UPDATE`, then have the application process data in memory for 10 minutes before committing.

Some DBMSs provide both the start timestamp and the elapsed duration; some provide a counter of seconds in the current state. Make sure to clarify whether a time column means "since login", "since statement start", "since session state change", or "since transaction start".

## 3. Why Long-Running Open Transactions Matter

A long-running open transaction can cause multiple issues even when the session is `idle`:

1. **Holding locks:** acquired locks may be held until commit or rollback, forcing other transactions to wait.
2. **Holding old snapshots:** older data versions may need to be retained so the transaction can still read them.
3. **Blocking version cleanup:** under MVCC, an old transaction can pin the read horizon, preventing vacuum or purge from removing obsolete row versions.
4. **Growing undo/version storage:** changes and old versions can accumulate, increasing I/O and memory/disk pressure.
5. **Increasing deadlock risk:** transactions holding resources longer widen the conflict window.
6. **Expensive recovery:** rolling back a transaction that modified a large amount of data can take significant time.
7. **Exhausting the connection pool:** if the application holds a connection while waiting on a user or external service, new requests may fail to obtain a connection.

An `idle in transaction` session is usually a strong signal worth investigating because the application has finished sending statements without ending the transaction. However, not every long transaction is a bug: long reports, large batches, or maintenance tasks may legitimately need time. Cross-reference transaction age with workload type, wait state, lock count, volume of modified data, and SLA.

## 4. Information to Collect per Session

A useful diagnostic snapshot should include the following fields if provided by the DBMS:

| Group | Suggested Fields | Meaning |
|---|---|---|
| Identity | Session ID, user, database, host/client address, application name | Identifies which service or operator owns the connection. |
| State | Active, idle, sleeping, idle in transaction, suspended | Shows what the session is doing. |
| Age | Session start, query start, transaction start, state change | Separates the three types of duration. |
| SQL | Current query, previous query, query ID, SQL handle | Finds the relevant statements; watch out for sensitive data in SQL text. |
| Lock Wait | Wait type/event, resource, blocker session | Identifies who the session is waiting on and for which resource. |
| Transaction | Transaction ID, isolation level, read-only/read-write, open transaction count | Understands transaction scope and state. |
| Scale | Rows locked/modified, undo/version usage, log bytes if available | Estimates impact and rollback cost. |

You should also store the collection timestamp and timezone. When correlating application logs with the database, application and database clocks should be synchronized or have clear conversion rules.

## 5. PostgreSQL: Collecting Sessions and Open Transactions

PostgreSQL provides the `pg_stat_activity` view to inspect sessions, states, and queries. A commonly used summary query is:

```sql
SELECT pid,
       usename,
       datname,
       application_name,
       client_addr,
       state,
       clock_timestamp() - backend_start AS session_age,
       clock_timestamp() - query_start AS query_age,
       clock_timestamp() - xact_start AS transaction_age,
       clock_timestamp() - state_change AS state_age,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid) AS blocking_pids,
       backend_xid,
       backend_xmin,
       left(query, 1000) AS query_sample
FROM pg_stat_activity
WHERE pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST, query_start NULLS LAST;
```

Meaning of the timestamp columns:

- `backend_start`: timestamp when the backend/session was created; used to compute session age.
- `query_start`: timestamp when the current statement started if the session is `active`; when the session is not active, this reflects when the most recent statement started, so it must not be treated as the age of a currently running statement.
- `xact_start`: timestamp when the current transaction started; `NULL` if no transaction is open.
- `state_change`: timestamp when the session transitioned to its current state; useful for knowing how long a session has been `idle` or `idle in transaction`.

### 5.1. Finding Idle in Transaction Sessions

```sql
SELECT pid,
       usename,
       application_name,
       client_addr,
       clock_timestamp() - xact_start AS transaction_age,
       clock_timestamp() - state_change AS idle_in_state_for,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid) AS blocking_pids,
       left(query, 1000) AS last_query
FROM pg_stat_activity
WHERE state LIKE 'idle in transaction%'
ORDER BY xact_start;
```

`idle in transaction` means the session is not running a statement at the time of sampling, but the transaction is still open. `idle in transaction (aborted)` indicates that the transaction is in an error state after a failed SQL statement and has not yet been rolled back.

### 5.2. Inspecting Blockers and Locks

```sql
SELECT blocked.pid AS blocked_pid,
       blocked.application_name AS blocked_app,
       blocked.wait_event_type,
       blocked.wait_event,
       blocker.pid AS blocker_pid,
       blocker.application_name AS blocker_app,
       blocker.state AS blocker_state,
       clock_timestamp() - blocker.xact_start AS blocker_xact_age,
       left(blocker.query, 500) AS blocker_query
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
JOIN pg_stat_activity AS blocker ON blocker.pid = p.blocker_pid
ORDER BY blocker.xact_start NULLS LAST;
```

A blocker can be `idle in transaction`: it is not running SQL yet still holds a lock needed by another session. This is why transaction age and state must be collected together.

### 5.3. Transaction Age and Vacuum Horizon

In PostgreSQL, an old transaction can hold `backend_xmin` and prevent vacuum from removing old tuple versions still needed by that snapshot. When investigating table bloat or autovacuum not making progress, inspect `backend_xmin`, XID age, and vacuum information in addition to `xact_start`.

```sql
SELECT pid,
       usename,
       application_name,
       state,
       xact_start,
       age(backend_xmin) AS backend_xmin_age,
       clock_timestamp() - xact_start AS transaction_age,
       left(query, 500) AS query_sample
FROM pg_stat_activity
WHERE backend_xmin IS NOT NULL
ORDER BY age(backend_xmin) DESC;
```

`backend_xmin` is the transaction ID horizon that a backend may need to retain; a large age can contribute to holding back the vacuum horizon. A single large value should not be treated as sole proof of wraparound risk. Correlate it with the database's `age(datfrozenxid)`, the table's `age(relfrozenxid)`, and autovacuum warnings.

### 5.4. Permissions to View Data

Regular users may only see full details for their own sessions; viewing details of other sessions requires appropriate privileges, such as `pg_read_all_stats` or superuser/administrative privileges. Query text may contain sensitive literals; restrict access and avoid storing raw SQL logs unnecessarily.

## 6. MySQL InnoDB: Inspecting Active Transactions

MySQL InnoDB provides `INFORMATION_SCHEMA.INNODB_TRX` to inspect open InnoDB transactions:

```sql
SELECT trx_id,
       trx_state,
       trx_started,
       TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS transaction_age_seconds,
       trx_wait_started,
       trx_mysql_thread_id AS connection_id,
       trx_query,
       trx_tables_locked,
       trx_lock_structs,
       trx_rows_locked,
       trx_rows_modified,
       trx_isolation_level
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

Useful columns:

- `trx_started`: timestamp when the transaction started.
- `trx_state`: transaction state, such as `RUNNING` or `LOCK WAIT`.
- `trx_wait_started`: timestamp when lock waiting started, if any.
- `trx_mysql_thread_id`: corresponding connection ID in the process list.
- `trx_rows_locked` and `trx_rows_modified`: estimates of the lock and modification footprint held by the transaction.

Combine this with the process list to identify the session and application:

```sql
SELECT p.ID,
       p.USER,
       p.HOST,
       p.DB,
       p.COMMAND,
       p.TIME,
       p.STATE,
       p.INFO,
       t.trx_state,
       t.trx_started,
       TIMESTAMPDIFF(SECOND, t.trx_started, NOW()) AS transaction_age_seconds
FROM information_schema.processlist AS p
LEFT JOIN information_schema.innodb_trx AS t
       ON t.trx_mysql_thread_id = p.ID
WHERE p.ID <> CONNECTION_ID()
ORDER BY t.trx_started;
```

`processlist.TIME` is the duration the session has been in its current state, not transaction age. Use `trx_started` to measure transaction age. A connection may show `Sleep` in the process list yet still appear in `INNODB_TRX`, meaning the application left the transaction open while not sending SQL statements.

### 6.1. Finding Lock Waits and Blockers

In MySQL 8, `performance_schema.data_locks` and `performance_schema.data_lock_waits` provide lock details and wait relationships. You can join them with `performance_schema.threads` or `INNODB_TRX` to find waiting and blocking threads. Exact column structures depend on the version; consult the documentation for your running MySQL version.

For a quick snapshot of recent InnoDB state:

```sql
SHOW ENGINE INNODB STATUS;
```

The `TRANSACTIONS` section helps inspect open transactions, lock waits, and certain lock details. The `History list length` metric helps evaluate the amount of undo history awaiting purge. A long-lived transaction or read view can prevent purge from cleaning up old versions and cause the history list to grow.

### 6.2. Distinguishing Sleeping Sessions from Closed Transactions

`Sleep` only describes a connection state where no statement is currently executing. It does not prove that the connection has no open transaction. Always cross-reference the process list with `INNODB_TRX`. When a connection is sleeping while having an entry in `INNODB_TRX`, investigate whether the application forgot to commit/rollback or is intentionally holding the transaction across a processing step.

## 7. SQL Server: Sessions, Requests, and Transactions

SQL Server stores session and request details in Dynamic Management Views (DMVs). A diagnostic query can join session, request, and transaction information:

```sql
SELECT s.session_id,
       s.login_name,
       s.host_name,
       s.program_name,
       s.status AS session_status,
       s.open_transaction_count,
       tran.transaction_id,
       tran.name AS transaction_name,
       tran.transaction_begin_time,
       DATEDIFF(SECOND, tran.transaction_begin_time, SYSDATETIME())
           AS transaction_age_seconds,
       r.status AS request_status,
       r.command,
       r.start_time AS request_start_time,
       CASE WHEN r.start_time IS NOT NULL
            THEN DATEDIFF(SECOND, r.start_time, SYSDATETIME())
       END AS request_age_seconds,
       r.wait_type,
       r.wait_time,
       r.blocking_session_id,
       DB_NAME(dt.database_id) AS database_name,
       txt.text AS request_sql
FROM sys.dm_exec_sessions AS s
LEFT JOIN sys.dm_tran_session_transactions AS st
       ON st.session_id = s.session_id
LEFT JOIN sys.dm_tran_active_transactions AS tran
       ON tran.transaction_id = st.transaction_id
LEFT JOIN sys.dm_tran_database_transactions AS dt
       ON dt.transaction_id = tran.transaction_id
LEFT JOIN sys.dm_exec_requests AS r
       ON r.session_id = s.session_id
OUTER APPLY sys.dm_exec_sql_text(r.sql_handle) AS txt
WHERE s.is_user_process = 1
ORDER BY tran.transaction_begin_time;
```

A transaction may appear in multiple rows if it spans multiple databases. When aggregating reports, group by `transaction_id` or filter to the target database to avoid double counting.

The DMVs serve distinct roles:

- `sys.dm_exec_sessions`: session, login, host, program, and the open transaction count reported by the session.
- `sys.dm_exec_requests`: currently executing request, start time, status, wait type, and blocker.
- `sys.dm_tran_session_transactions`: maps sessions to transactions.
- `sys.dm_tran_active_transactions`: transaction start time and state.
- `sys.dm_tran_database_transactions`: per-database transaction details and associated log usage.
- `sys.dm_tran_locks`: lock resources and modes currently held or requested.

### 7.1. Finding Sleeping Sessions with Open Transactions

```sql
SELECT s.session_id,
       s.login_name,
       s.host_name,
       s.program_name,
       s.status,
       s.open_transaction_count,
       tran.transaction_begin_time,
       DATEDIFF(SECOND, tran.transaction_begin_time, SYSDATETIME())
           AS transaction_age_seconds
FROM sys.dm_exec_sessions AS s
JOIN sys.dm_tran_session_transactions AS st
  ON st.session_id = s.session_id
JOIN sys.dm_tran_active_transactions AS tran
  ON tran.transaction_id = st.transaction_id
LEFT JOIN sys.dm_exec_requests AS r
  ON r.session_id = s.session_id
WHERE s.is_user_process = 1
  AND r.session_id IS NULL
ORDER BY tran.transaction_begin_time;
```

`r.session_id IS NULL` indicates the session has no currently running request; it may still hold an open transaction. This is a way to detect sleeping sessions with open transactions.

### 7.2. Inspecting Blockers and Waits

`blocking_session_id`, `wait_type`, and `wait_time` in `sys.dm_exec_requests` help locate waiting requests. For complex blocking chains, combine `sys.dm_os_waiting_tasks`, `sys.dm_tran_locks`, and transaction views to build the wait graph.

Required permissions depend on the SQL Server version. Newer versions may require `VIEW SERVER PERFORMANCE STATE`; earlier versions commonly use `VIEW SERVER STATE`. Avoid granting broad permissions just so a dashboard can read session info if you can scope access through a controlled view or stored procedure.

## 8. Oracle Database: V$SESSION and V$TRANSACTION

Oracle tracks sessions in `V$SESSION` and active transactions in `V$TRANSACTION`. Join them via transaction address (`TADDR` and `ADDR`) to calculate transaction age:

```sql
SELECT s.sid,
       s.serial#,
       s.username,
       s.status AS session_status,
       s.machine,
       s.program,
       s.module,
       s.sql_id,
       s.prev_sql_id,
       s.sql_exec_start,
       CASE WHEN s.sql_exec_start IS NOT NULL
            THEN ROUND((SYSDATE - s.sql_exec_start) * 86400)
       END AS current_sql_age_seconds,
       s.last_call_et,
       s.event,
       s.wait_class,
       s.blocking_session,
       s.logon_time,
       t.start_date AS transaction_start,
       CASE WHEN t.start_date IS NOT NULL
            THEN ROUND((SYSDATE - t.start_date) * 86400)
       END AS transaction_age_seconds,
       t.used_ublk,
       t.used_urec
FROM v$session s
LEFT JOIN v$transaction t
       ON t.addr = s.taddr
WHERE s.type = 'USER'
ORDER BY t.start_date NULLS LAST;
```

Time fields to distinguish:

- `LOGON_TIME`: timestamp when the session logged in; used to compute session age.
- `SQL_EXEC_START`: timestamp when the current SQL execution started while the session is running SQL.
- `V$TRANSACTION.START_DATE`: timestamp when the transaction started.
- `LAST_CALL_ET`: seconds since the session entered its current `ACTIVE` or `INACTIVE` state; does not directly substitute for transaction age.

`V$TRANSACTION` only contains rows for active transactions. An `INACTIVE` session can still have a `TADDR` and an open transaction; therefore, join the two views instead of filtering only `V$SESSION.STATUS = 'ACTIVE'`.

### 8.1. Inspecting Blockers

`BLOCKING_SESSION`, `BLOCKING_INSTANCE`, and wait event columns in `V$SESSION` help identify blocking sessions. Views such as `V$LOCK`, `DBA_BLOCKERS`, and `DBA_WAITERS` are also helpful depending on privileges and version. In Oracle RAC, use the `GV$` views and include `INST_ID` to distinguish sessions across instances.

Reading dynamic performance views typically requires appropriate privileges such as `SELECT_CATALOG_ROLE` or explicit `SELECT` grants on the views. Grant only the minimum privileges needed for the monitoring tool.

## 9. An Idle Session Does Not Mean the Transaction Has Ended

This is one of the most common misinterpretations. States like `idle`, `Sleep`, `sleeping`, or `INACTIVE` mean the session is not executing a request at the moment of observation. They do not necessarily mean the transaction has committed or rolled back.

Example:

```sql
BEGIN;

UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 99;

-- Application pauses to call an external service.
-- No SQL statement is running, but the transaction is not committed yet.
```

If the application holds the connection and waits 30 seconds for an external service response, the session may appear idle/sleeping while the transaction still holds a lock on the inventory row. Other requests needing the same row will have to wait.

In operations, you should maintain separate dashboards or queries for:

- Active sessions whose query age exceeds a threshold.
- Sessions waiting on locks and their corresponding blockers.
- Idle sessions with open transactions.
- Transaction age exceeding thresholds per application type.
- Longest-running transactions per database or service.
- Connection pools with many sleeping sessions that still hold open transactions.

## 10. Transaction Age Is Not Always Lock Hold Duration

Transaction age indicates how long ago the transaction began. It does not directly measure how long a specific lock has been held.

For example, a transaction might begin with a non-locking `SELECT`, wait 5 minutes in the application, and only then update a row. The transaction age is 5 minutes, while the write lock has only been held since the `UPDATE`. Conversely, a transaction might acquire a lock on its very first statement and then wait 10 minutes before committing; in that case, both transaction age and lock hold duration are long.

To understand the real impact, combine:

- Transaction age.
- Session state and state age.
- Lock inventory and lock wait graph.
- Start time of the updating or locking-read statement.
- Number of rows locked or modified, if provided by the DBMS.
- Application logs to identify which step the transaction is waiting on.

Do not assume that the oldest transaction is always the most dangerous blocker. A long-running snapshot-only read transaction may not block writers under standard MVCC rules, even though it may hold back the vacuum horizon. A shorter transaction holding a lock on a hot row can cause far greater disruption.

## 11. Finding the Longest Transactions and Setting Alert Thresholds

A dashboard can list open transactions sorted by age descending. Alert thresholds should vary by workload:

| Workload Type | Threshold Strategy |
|---|---|
| OLTP API | Transactions are normally short; an age of just a few seconds may warrant investigation if lock waits exist. |
| Batch update | Longer durations allowed, but monitor batch duration, rows modified, log growth, and blockers. |
| Long reports | Monitor snapshot age, vacuum/undo impact, and read resource consumption. |
| Migration/DDL | Monitor lock mode, blockers, and maintenance windows; do not rely on transaction age alone. |
| User-interactive tasks | Transactions should not remain open while waiting for user input or interaction. |

Do not apply a single fixed threshold such as 60 seconds to all transactions. A 3-second transaction blocking hundreds of requests can be more severe than a 20-minute read-only reporting transaction running on a controlled snapshot.

An alerting policy can combine conditions:

- Transaction age exceeds the workload-specific threshold.
- Session is `idle in transaction`.
- Other sessions are waiting on it.
- Locked row count or log/undo usage exceeds a threshold.
- Transaction holds an overly old `xmin` or read view.

## 12. Periodic Collection and Historical Storage

Session views typically reflect current state rather than full history. Deadlocks or brief lock waits may vanish before a dashboard polls them. To investigate trends, you need periodic sampling and storage of key fields.

A basic collection design:

1. Run the collector at an appropriate interval, such as every 10–30 seconds for operational dashboards; adjust based on load and required sensitivity.
2. Record sample timestamp, DBMS, instance, session ID, user, application, state, transaction start, query start, and wait details.
3. Store SQL text only when necessary and with sensitive-data masking policies in place.
4. Note that session IDs can be reused; combine session start/logon time or transaction ID to uniquely identify a lifecycle.
5. Retain enough history to compare before and after deployments or during lock contention incidents.
6. Bound storage size and retention of telemetry tables so monitoring itself does not introduce excessive load.

Sampling too frequently creates overhead and can still miss very brief events. For deadlocks, enable the DBMS's dedicated deadlock logging/event mechanisms rather than relying solely on polling.

## 13. Associating Sessions with Application Services and Requests

A session ID is only useful if you can trace which application owns it. Set identifying metadata wherever supported by the DBMS and driver:

- Application name or program name.
- Host/container/pod or worker ID.
- Dedicated database user or role per service.
- Module/action or client identifier.
- Request/trace ID passed via session context when appropriate.

For example, PostgreSQL has `application_name`; SQL Server has `program_name` and session context; Oracle has `MODULE`, `ACTION`, and `CLIENT_IDENTIFIER`; MySQL can identify clients via user, host, process list, and Performance Schema. Use connection initialization hooks or the appropriate driver API to set these values.

Do not embed tokens, passwords, or personal data in `application_name`, module fields, or query comments. Metadata should be sufficient to trace back to the service and job type without leaking secrets.

## 14. Handling Long-Running Open Transactions

When a long-running transaction is detected, investigate before terminating the session:

1. Identify which service, worker, or user owns the session.
2. Check whether the session is active, idle, sleeping, or idle in transaction.
3. Measure transaction age and identify the most recent SQL statement.
4. Check whether the session is blocking other transactions or holding an old snapshot.
5. Correlate with application logs to determine if the transaction is waiting on I/O, an external service, a thread pool, or user logic.
6. Decide whether to let the transaction finish naturally, ask the application to roll back, or terminate the session.
7. Monitor the rollback progress and confirm that locks are released.

Do not terminate a session solely because of its age. Rolling back a large transaction can take time and generate heavy I/O. If the session belongs to a migration, batch job, or maintenance task, aborting mid-way may force a rerun or require manual recovery.

### 14.1. Canceling a Statement vs. Terminating a Session

Depending on the DBMS, canceling a query typically stops only the current SQL statement; the transaction may remain open. Terminating/killing a session typically closes the session and triggers rollback of the uncommitted transaction, though cleanup may take time.

- PostgreSQL provides `pg_cancel_backend(pid)` to request cancellation of the current query and `pg_terminate_backend(pid)` to terminate the backend.
- MySQL provides `KILL QUERY connection_id` to cancel the current statement and `KILL CONNECTION connection_id` to terminate the connection.
- SQL Server provides `KILL session_id`; rollback may continue asynchronously after the kill command is issued. `KILL session_id WITH STATUSONLY` can report rollback progress.
- Oracle can use `ALTER SYSTEM KILL SESSION 'sid,serial#'` according to privileges and operational procedures; in RAC, target the appropriate instance. In some cases, the session is marked for asynchronous cleanup.

Perform these operations only under authorized operational procedures. Verify the session ID and connection lifecycle before killing, because IDs can be reused or belong to a critical workload.

## 15. Measures to Prevent Long-Running Open Transactions

- Keep transactions scoped strictly around the database statements that must commit or roll back together.
- Never wait on user input, HTTP calls, file I/O, or message brokers while a transaction is open.
- Configure appropriate timeouts for queries, lock waits, and transactions.
- Use `try/finally` or a transaction manager to roll back on exceptions.
- Return connections to the pool only after the transaction has ended and the session is reset.
- For large batches, split work into independent commit units where business logic permits.
- For side effects outside the database, consider the transactional outbox pattern.
- Monitor `idle in transaction`, sleeping sessions with open transactions, and transaction age per service.
- Audit for connection leaks and code paths that miss commit/rollback.

Some DBMSs provide specialized timeouts to limit sessions idle in a transaction. For example, PostgreSQL has `idle_in_transaction_session_timeout`; MySQL has session/transaction timeouts suited to specific scenarios, though `wait_timeout` primarily handles idle connections and does not replace transaction policies; SQL Server and Oracle have their own session and resource management mechanisms. Test timeout impacts before enabling them broadly, as they can abort legitimate work.

## 16. Checklist for Collecting Sessions and Transaction Age

- [ ] Distinguished session age, query age, and transaction age.
- [ ] Collected session ID, user, database, host, and application/service name.
- [ ] Recorded active/idle/sleeping/idle in transaction state.
- [ ] Retrieved transaction start time and query start time from the appropriate DBMS source.
- [ ] Checked for idle sessions that still hold open transactions.
- [ ] Collected wait event/type, blocker, and lock resource information.
- [ ] Reviewed MVCC, vacuum/purge, or undo/version storage impact.
- [ ] Verified required permissions and restricted access to sensitive SQL text.
- [ ] Configured historical sampling with reasonable frequency and retention.
- [ ] Verified which workload a session belongs to before canceling or terminating.
- [ ] Monitored rollback/cleanup and confirmed locks were released.
- [ ] Configured timeouts and transaction cleanup in application code.

Collecting sessions, open transactions, and transaction age helps distinguish a normal long-lived connection from a transaction that is genuinely holding resources too long. Combine session state, start timestamps, blockers, lock footprint, and MVCC impact to assess severity. When intervening, prioritize understanding what the transaction is doing and which workload owns it; cancel or terminate only after evaluating impact and having a way to verify rollback completion.
