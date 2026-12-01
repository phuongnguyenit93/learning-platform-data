# Identifying Lock-Holding Sessions and Blocking Chains

When a query hangs, the first question is usually: **which session is blocking it, and what resource is that session holding?** In a system with many concurrent transactions, the answer is not always the session with the longest-running SQL statement. A session may have finished its `UPDATE`, transitioned to a `Sleep` state, yet still hold an uncommitted transaction and keep its locks.

To diagnose accurately, you must construct the **blocking chain**: which transaction is waiting, which session it is waiting on, whether that session is itself waiting on another session, and which lock-holding session sits at the head of the chain. You must also distinguish normal blocking from a deadlock, because the two situations require different handling.

This guide covers observation and investigation techniques in MySQL InnoDB, PostgreSQL, and SQL Server, along with a three-session lab demonstrating an A-blocks-B, B-blocks-C chain.

## 1. Roles in a Blocking Chain

A transaction may request a lock that is incompatible with a lock currently held by another transaction. When that happens, the requesting session must wait.

Terms to distinguish:

- **Waiter / blocked session:** a session waiting to acquire a lock or resource.
- **Blocker:** a session holding a resource that prevents the waiter from proceeding.
- **Root blocker:** the blocker at the head of the chain, which is not itself blocked by any other session in the observed chain.
- **Blocking chain:** a chain of wait relationships across multiple sessions.
- **Deadlock:** a closed wait cycle in which each transaction waits for a resource held by another transaction in the cycle.

Example:

~~~text
Session A
  holds lock on row 1
       |
       v
Session B
  holds lock on row 2
  waiting for row 1 held by A
       |
       v
Session C
  waiting for row 2 held by B
~~~

In this example:

- A is the root blocker.
- B is both a waiter on A and a blocker of C.
- C is the waiter at the tail of the chain.
- There is no closed cycle, so this is a blocking chain, not a deadlock.

Arrows in the diagram indicate the **waiter → blocker** relationship (wait chain propagation). During investigation, start from the affected session and trace backward up the chain to find the root blocker.

## 2. Why Can a Sleeping Session Still Block Other Sessions?

A transaction does not end merely because the last SQL statement finished executing. In an explicit transaction, locks are typically held until the transaction issues `COMMIT` or `ROLLBACK`, according to database rules.

Example:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 10;

-- Application has not issued COMMIT or ROLLBACK yet.
-- Connection returns to waiting for the next command.
~~~

After the `UPDATE`, the session may have no SQL statement currently running. However, the transaction remains open and the write lock on row `account_id = 10` can still be held.

If the application starts a transaction before calling an HTTP API, waits for user confirmation, hits an exception and forgets to roll back, returns a connection to the pool without properly ending the transaction, or leaves a session idle for too long with an open transaction, that session can become a prolonged blocker.

This is why you must inspect both **session state** and **transaction age**, not just the currently executing SQL.

## 3. Distinguishing a Blocking Chain from a Deadlock

Blocking and deadlocks both involve lock waits, but their structures differ.

### Blocking chain

~~~text
A holds lock X
 |
 +--> B waits for X, while B still holds lock Y
          |
          +--> C waits for Y
~~~

If A commits, B can proceed. Once B finishes and releases Y, C can proceed. A blocking chain can grow very long without being a deadlock.

### Deadlock

~~~text
A holds X, waits for Y
       |
       v
       B holds Y, waits for X
       |
       +------> A
~~~

Two transactions form a wait cycle. Neither transaction can make progress unless one of the locks is released. The database typically detects the deadlock and chooses a victim transaction to roll back.

| Characteristic | Blocking | Deadlock |
|---|---|---|
| Structure | One or more directed wait chains | Closed wait cycle |
| Resolves when blocker commits | Yes | No, as long as the cycle exists |
| Database picks a victim | Usually no | Usually yes |
| Symptoms | Lock wait, blocked session, blocker | Deadlock graph/report, deadlock error |
| Resolution approach | Find the blocker and shorten lock-holding transactions | Analyze the cycle, lock acquisition order, and retry the victim transaction |

A waiter can wait a very long time without causing a deadlock. Conversely, a deadlock can occur quickly and vanish immediately after the database rolls back the victim, so querying only current state may no longer show it. You need deadlock logs or event history.

## 4. Lab: Creating an A-Blocks-B, B-Blocks-C Chain in MySQL InnoDB

This lab uses three independent connections to the same MySQL server:

- **Session A:** holds a lock on row 1.
- **Session B:** holds a lock on row 2, then waits for row 1.
- **Session C:** waits for row 2.
- **Observer:** a fourth connection used to inspect the wait graph and transactions.

### 4.1. Prepare the Table

Run once when no lab transactions are open:

~~~sql
DROP TABLE IF EXISTS blocking_lab;

CREATE TABLE blocking_lab (
    id INT NOT NULL PRIMARY KEY,
    value INT NOT NULL
) ENGINE = InnoDB;

INSERT INTO blocking_lab (id, value)
VALUES (1, 100), (2, 200);
~~~

### 4.2. Session A Locks Row 1

Run in Session A and leave the transaction open:

~~~sql
START TRANSACTION;

UPDATE blocking_lab
SET value = value + 1
WHERE id = 1;
~~~

A has updated row 1 and holds the write lock until the transaction ends.

### 4.3. Session B Locks Row 2 Then Waits for Row 1

Run in Session B:

~~~sql
START TRANSACTION;

UPDATE blocking_lab
SET value = value + 1
WHERE id = 2;

UPDATE blocking_lab
SET value = value + 1
WHERE id = 1;
~~~

The first `UPDATE` completes, so B holds a lock on row 2. The second `UPDATE` must wait for A because A holds the lock on row 1. Leave Session B waiting without canceling or committing.

### 4.4. Session C Waits for Row 2

Run in Session C:

~~~sql
START TRANSACTION;

UPDATE blocking_lab
SET value = value + 10
WHERE id = 2;
~~~

C must wait for B because B holds the lock on row 2.

The wait graph now looks like this:

~~~text
A (holds row 1)
      |
      v
B (holds row 2, waiting for row 1 held by A)
      |
      v
C (waiting for row 2 held by B)
~~~

### 4.5. Observe and Then Release the Chain

In Observer, run the diagnostic queries from the next section.

After observing, return to Session A:

~~~sql
COMMIT;
~~~

B can now proceed with updating row 1. Once B finishes that statement, run:

~~~sql
COMMIT;
~~~

C can then proceed with updating row 2. Run:

~~~sql
COMMIT;
~~~

Verify the data:

~~~sql
SELECT *
FROM blocking_lab
ORDER BY id;
~~~

The final values depend on exactly how many `UPDATE` statements completed. The goal of the lab is to observe wait relationships, not to produce a specific business result.

If any session throws an error or times out during the lab, end the remaining transactions with `ROLLBACK` before rerunning. Do not leave waiting sessions or old transactions behind to skew subsequent attempts.

## 5. MySQL 8: Inspecting Waiters and Blockers with Performance Schema

MySQL 8 provides Performance Schema tables to observe granted locks and lock waits:

- **performance_schema.data_locks:** currently existing locks.
- **performance_schema.data_lock_waits:** relationships between requested locks and blocking locks.
- **performance_schema.threads:** maps internal threads to connection IDs and session info.
- **information_schema.innodb_trx:** InnoDB transaction details, including start time and current SQL if any.

The following query builds each edge in the blocking chain:

~~~sql
SELECT
    w.REQUESTING_ENGINE_TRANSACTION_ID AS waiting_trx_id,
    wt.PROCESSLIST_ID AS waiting_connection_id,
    wt.PROCESSLIST_USER AS waiting_user,
    wt.PROCESSLIST_COMMAND AS waiting_command,
    wt.PROCESSLIST_TIME AS waiting_state_seconds,
    wt.PROCESSLIST_INFO AS waiting_current_sql,

    req.OBJECT_SCHEMA AS locked_schema,
    req.OBJECT_NAME AS locked_table,
    req.INDEX_NAME AS locked_index,
    req.LOCK_TYPE AS requested_lock_type,
    req.LOCK_MODE AS requested_lock_mode,
    req.LOCK_DATA AS requested_lock_data,

    w.BLOCKING_ENGINE_TRANSACTION_ID AS blocking_trx_id,
    bt.PROCESSLIST_ID AS blocking_connection_id,
    bt.PROCESSLIST_USER AS blocking_user,
    bt.PROCESSLIST_COMMAND AS blocking_command,
    bt.PROCESSLIST_TIME AS blocking_state_seconds,
    bt.PROCESSLIST_INFO AS blocking_current_sql,

    btrx.trx_started AS blocking_trx_started,
    TIMESTAMPDIFF(SECOND, btrx.trx_started, NOW())
        AS blocking_trx_age_seconds,
    btrx.trx_query AS blocking_trx_current_sql,

    blk.LOCK_MODE AS blocking_lock_mode,
    blk.LOCK_DATA AS blocking_lock_data

FROM performance_schema.data_lock_waits AS w

LEFT JOIN performance_schema.threads AS wt
    ON wt.THREAD_ID = w.REQUESTING_THREAD_ID

LEFT JOIN performance_schema.threads AS bt
    ON bt.THREAD_ID = w.BLOCKING_THREAD_ID

LEFT JOIN performance_schema.data_locks AS req
    ON req.ENGINE = w.ENGINE
   AND req.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID

LEFT JOIN performance_schema.data_locks AS blk
    ON blk.ENGINE = w.ENGINE
   AND blk.ENGINE_LOCK_ID = w.BLOCKING_ENGINE_LOCK_ID

LEFT JOIN information_schema.innodb_trx AS btrx
    ON btrx.trx_mysql_thread_id = bt.PROCESSLIST_ID

ORDER BY blocking_trx_started, waiting_connection_id;
~~~

Each row represents one waiter/blocker edge. In the lab chain, one row shows B waiting on A and another shows C waiting on B.

Key columns:

| Column | How to Use |
|---|---|
| waiting_connection_id | Blocked connection; use to cross-reference `PROCESSLIST` |
| blocking_connection_id | Connection holding the blocking lock |
| locked_table / locked_index | Involved table and index |
| requested_lock_mode | Lock mode requested by the waiter |
| blocking_lock_mode | Lock mode held by the blocker |
| blocking_trx_started | Start time of the blocker's transaction |
| blocking_trx_age_seconds | Transaction age, useful when the blocker is in `Sleep` |
| blocking_current_sql | Currently running SQL statement; may be `NULL` if the session is idle |

`PROCESSLIST_TIME` is how long the session has been in its current state, not transaction age. To know how long a transaction has been open, inspect `trx_started`.

If the blocker is in `Sleep`, `PROCESSLIST_INFO` and `trx_query` can be `NULL` because no statement is running. That does not mean the session holds no locks. Check transaction age, connection state, and prior SQL logs.

### 5.1. Using the sys Schema If Installed

MySQL commonly provides the **sys.innodb_lock_waits** view for a more readable lock wait summary:

~~~sql
SELECT *
FROM sys.innodb_lock_waits;
~~~

This view typically exposes fields such as `waiting_pid`, `blocking_pid`, `wait_age`, `locked_table`, `locked_index`, `waiting_query`, `blocking_query`, and blocker transaction age. Exact names and columns depend on the MySQL version and installed `sys` schema.

### 5.2. Viewing Open Transactions Even Without Running SQL

~~~sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS trx_age_seconds,
    trx_mysql_thread_id AS connection_id,
    trx_rows_locked,
    trx_rows_modified,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
~~~

A transaction with `trx_query` equal to `NULL` can still be open and holding locks. Cross-reference `connection_id` with `SHOW PROCESSLIST` or Performance Schema.

## 6. Identifying the Root Blocker in the Wait Graph

To find the root blocker, check which session appears in the blocker role but does not appear in the waiter role among the observed wait edges.

In MySQL 8, you can build the edge list from `data_lock_waits`:

~~~sql
WITH waits AS (
    SELECT
        REQUESTING_THREAD_ID AS waiter_thread_id,
        BLOCKING_THREAD_ID AS blocker_thread_id
    FROM performance_schema.data_lock_waits
)
SELECT DISTINCT
    t.PROCESSLIST_ID AS root_blocker_connection_id,
    t.PROCESSLIST_USER AS root_blocker_user,
    t.PROCESSLIST_COMMAND AS root_blocker_command,
    t.PROCESSLIST_INFO AS root_blocker_current_sql
FROM waits AS w
JOIN performance_schema.threads AS t
    ON t.THREAD_ID = w.blocker_thread_id
WHERE NOT EXISTS (
    SELECT 1
    FROM waits AS next_wait
    WHERE next_wait.waiter_thread_id = w.blocker_thread_id
);
~~~

In the chain A → B → C, A is the root blocker because A blocks B while A itself is not waiting on another thread in the graph.

This finds root-blocker candidates in the current snapshot. If multiple tables, lock types, or insufficient monitoring privileges are involved, the output may not reflect the entire system. A blocker may also be waiting on a resource outside the scope of the query being inspected.

## 7. PostgreSQL: Finding Direct Blockers with pg_blocking_pids

PostgreSQL provides the **pg_blocking_pids(pid)** function, which returns the PIDs of sessions blocking a given backend.

The following query builds the waiter/blocker relationship along with session details:

~~~sql
SELECT
    blocked.pid AS waiting_pid,
    blocked.usename AS waiting_user,
    blocked.application_name AS waiting_application,
    blocked.client_addr AS waiting_client,
    blocked.state AS waiting_state,
    now() - blocked.query_start AS waiting_query_age,
    blocked.wait_event_type,
    blocked.wait_event,
    blocked.query AS waiting_query,

    blocker.pid AS blocking_pid,
    blocker.usename AS blocking_user,
    blocker.application_name AS blocking_application,
    blocker.client_addr AS blocking_client,
    blocker.state AS blocking_state,
    blocker.xact_start AS blocking_xact_started,
    now() - blocker.xact_start AS blocking_xact_age,
    blocker.query AS blocking_current_or_last_query

FROM pg_stat_activity AS blocked

CROSS JOIN LATERAL
    unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)

JOIN pg_stat_activity AS blocker
    ON blocker.pid = p.blocker_pid

WHERE blocked.wait_event_type = 'Lock'
ORDER BY blocker.xact_start NULLS LAST, blocked.pid;
~~~

How to read the output:

- `waiting_pid`: the waiting backend.
- `blocking_pid`: the blocking backend.
- `wait_event_type` and `wait_event`: the wait event category and specific event.
- `waiting_query`: the waiting SQL statement.
- `blocking_state`: whether the blocker is active or idle.
- `blocking_xact_started` and `blocking_xact_age`: blocker transaction start time and age.
- `blocking_current_or_last_query`: current query or most recent query depending on backend state.

A blocker in `idle in transaction` state may have no currently executing SQL statement yet still hold locks. Inspect `xact_start`, `state`, and its most recent query to understand what it did before becoming idle.

### 7.1. Viewing Long-Running Transactions

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    now() - xact_start AS transaction_age,
    query_start,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

This query is useful for finding long transactions, especially `idle in transaction` sessions. Not every long transaction is blocking other sessions; combine it with `pg_blocking_pids` or `pg_locks`.

### 7.2. Viewing Ungranted Locks

~~~sql
SELECT
    l.pid,
    a.usename,
    a.application_name,
    a.state,
    l.locktype,
    l.mode,
    l.relation::regclass AS relation_name,
    l.page,
    l.tuple,
    l.transactionid,
    l.waitstart,
    a.query
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a
    ON a.pid = l.pid
WHERE NOT l.granted
ORDER BY l.waitstart;
~~~

`pg_locks` shows locks currently held or requested. To determine which backend is actually blocking another, `pg_blocking_pids` is usually easier and more accurate than matching every lock mode manually.

Some locks are relation-level, transaction ID, advisory locks, or other resource types; not all of them are row locks.

## 8. SQL Server: Finding Blocked Sessions and Blockers

SQL Server provides dynamic management views (DMVs) to inspect running requests, sessions, and lock waits.

The following query finds requests that have a direct blocker:

~~~sql
SELECT
    r.session_id AS waiting_session_id,
    r.blocking_session_id,
    r.status AS waiting_request_status,
    r.wait_type,
    r.wait_time AS wait_time_ms,
    r.wait_resource,
    DB_NAME(r.database_id) AS database_name,
    s.login_name AS waiting_login,
    s.host_name AS waiting_host,
    s.program_name AS waiting_program,
    waiting_sql.text AS waiting_sql,

    blocker_session.status AS blocker_session_status,
    blocker_session.open_transaction_count AS blocker_open_tran_count,
    blocker_session.login_name AS blocker_login,
    blocker_session.host_name AS blocker_host,
    blocker_session.program_name AS blocker_program,
    blocker_input.event_info AS blocker_last_input

FROM sys.dm_exec_requests AS r

JOIN sys.dm_exec_sessions AS s
    ON s.session_id = r.session_id

LEFT JOIN sys.dm_exec_sessions AS blocker_session
    ON blocker_session.session_id = r.blocking_session_id

OUTER APPLY sys.dm_exec_sql_text(r.sql_handle) AS waiting_sql

OUTER APPLY sys.dm_exec_input_buffer(
    r.blocking_session_id,
    NULL
) AS blocker_input

WHERE r.blocking_session_id > 0
ORDER BY r.wait_time DESC;
~~~

Columns to inspect:

- `waiting_session_id`: the waiting session.
- `blocking_session_id`: the blocking session.
- `wait_type`: the wait type, such as `LCK_M_X` or `LCK_M_S`.
- `wait_resource`: the resource being waited on.
- `wait_time_ms`: current wait duration in milliseconds.
- `blocker_session_status`: the blocker may be `sleeping`.
- `blocker_open_tran_count`: number of open transactions on the session.
- `blocker_last_input`: the most recent input buffer recorded for the blocker.

If a blocker has no running request, it will not appear as a request in `sys.dm_exec_requests`. Therefore, querying only this DMV may not reveal the SQL statement that previously acquired the lock. Inspect session, transaction, and input buffer views as well.

### 8.1. Viewing Open Transactions and Transaction Age

~~~sql
SELECT
    s.session_id,
    s.status AS session_status,
    s.login_name,
    s.host_name,
    s.program_name,
    s.open_transaction_count,
    act.transaction_begin_time,
    DATEDIFF(SECOND, act.transaction_begin_time, SYSDATETIME())
        AS transaction_age_seconds,
    ib.event_info AS last_input
FROM sys.dm_tran_session_transactions AS st
JOIN sys.dm_tran_active_transactions AS act
    ON act.transaction_id = st.transaction_id
JOIN sys.dm_exec_sessions AS s
    ON s.session_id = st.session_id
OUTER APPLY sys.dm_exec_input_buffer(s.session_id, NULL) AS ib
ORDER BY act.transaction_begin_time;
~~~

This query helps find sessions with long-open transactions, even when the session has no active request.

### 8.2. Finding Root Blockers Among Waiting Requests

~~~sql
WITH waiting AS (
    SELECT
        session_id,
        blocking_session_id
    FROM sys.dm_exec_requests
    WHERE blocking_session_id > 0
)
SELECT DISTINCT
    w.blocking_session_id AS root_blocker_candidate
FROM waiting AS w
WHERE NOT EXISTS (
    SELECT 1
    FROM waiting AS next_wait
    WHERE next_wait.session_id = w.blocking_session_id
);
~~~

This identifies root blockers within the scope of observed requests. Some negative values of `blocking_session_id` are special codes rather than regular session IDs. For example, `-2` can indicate an orphaned distributed transaction; other negative values represent special resource states. Do not join them as positive session IDs.

### 8.3. Viewing Locks in SQL Server

~~~sql
SELECT
    request_session_id,
    resource_type,
    resource_database_id,
    resource_associated_entity_id,
    request_mode,
    request_status,
    request_owner_type
FROM sys.dm_tran_locks
ORDER BY request_session_id, resource_type;
~~~

This DMV shows requested locks and their `GRANT`/`WAIT` status. Combine it with request, session, transaction, and execution plan views to pinpoint the blocker accurately.

Some DMVs require permissions such as `VIEW SERVER STATE` or the corresponding permission for your SQL Server version.

## 9. How to Trace Back a Blocking Chain

When given a list of waiters and blockers, follow this order:

1. Pick an affected session with high wait duration or high business priority.
2. Find that session's direct blocker.
3. Check whether that blocker is waiting on another session.
4. If so, continue tracing backward.
5. Stop at a blocker that is not blocked in the current graph.
6. Check transaction age, session state, and current or most recent SQL.
7. Identify the held resource and the associated business operation.
8. Determine why the transaction has not committed or rolled back.

Example relationship table:

| Waiter | Blocker | Resource | Meaning |
|---|---|---|---|
| B | A | accounts row 1 | B needs row 1, which A holds |
| C | B | accounts row 2 | C needs row 2, which B holds |

Do not just count how many waiters a session has. One root blocker can block multiple branches:

~~~text
              A
          (root blocker)
           /        \
          v          v
          B          C
         / \          \
        v   v          v
        D   E          F
~~~

If A ends its transaction, many sessions may be unblocked at once. However, B or C might still hold locks and become the new blockers for sessions downstream. Therefore, after the root blocker is released, re-check the graph if the application still experiences waits.

## 10. Distinguishing the Root Blocker from an Intermediate Wait-Forwarding Session

A session in the middle of a chain plays two roles:

- It is waiting on an upstream session.
- It may still hold locks acquired before it started waiting, thereby blocking downstream sessions.

In the lab:

- B waits on A for row 1.
- B still holds a lock on row 2 acquired earlier.
- C waits on B for row 2.

If you only look at C, you might conclude B is the root cause. Yet B is also blocked by A. Unblocking B by addressing the true root blocker A can allow the entire chain to move forward.

Conversely, if B has a long-open transaction because the application locked row 2 and then called an external service, B itself may be the main cause of C's wait even if B also happens to be blocked by another session. You must inspect the entire chain and transaction timestamps to pinpoint the root cause.

## 11. Sleeping or Idle-in-Transaction Sessions Need Special Attention

A blocker with no currently executing SQL statement is a common production scenario.

### MySQL

In `SHOW PROCESSLIST`, a session may show `Command = Sleep`. Yet `information_schema.innodb_trx` still shows an open transaction with an old `trx_started`.

Investigate the connection ID, transaction start time, rows locked and rows modified, the most recent query in application logs or general/audit logs if available, application name, host and user, and the request trace that opened the transaction.

### PostgreSQL

`pg_stat_activity.state = 'idle in transaction'` indicates the backend is not executing a statement while its transaction remains open.

Important fields:

- `xact_start`: timestamp when the transaction began.
- `state_change`: timestamp when the state changed.
- `query`: current or most recent statement.
- `application_name`: connecting application.
- `client_addr`: client address.

Prolonged `idle in transaction` sessions can hold row locks and prevent `VACUUM` from removing obsolete tuples needed no longer by newer snapshots.

### SQL Server

A session can have no active request while still keeping an open transaction. Inspect `open_transaction_count`, `sys.dm_tran_session_transactions`, and `sys.dm_tran_active_transactions`.

If the session belongs to a connection pool, locate the application request or thread that checked out the connection and failed to finish the transaction cleanly.

## 12. Identifying the Actual Resource Being Blocked

A wait is not always a row lock. Inspect the resource type:

- Row/key lock.
- Page lock.
- Table/object lock.
- Key-range/gap/next-key lock.
- Metadata lock.
- Transaction ID lock.
- Advisory/application lock.
- Schema stability/modification lock.
- Latch or other internal engine resource.

For example, MySQL can wait on record/gap/next-key locks or metadata locks; PostgreSQL has row-level, relation-level, transaction ID, and advisory locks; SQL Server has `KEY`, `RID`, `PAGE`, `OBJECT`, `METADATA`, and many other lock types.

If the wait event is not a lock wait, row-lock blocker queries may fail to explain the incident. Inspect the specific wait type/event and the engine's corresponding diagnostics.

## 13. Metadata Locks Can Block Seemingly Unrelated Queries

In MySQL, DDL such as `ALTER TABLE` requires a metadata lock. A transaction using a table can hold a metadata lock until the transaction finishes. While DDL is waiting, new queries against that table can also queue up behind the waiting DDL depending on the situation.

Example:

~~~text
Session A:
    START TRANSACTION
    SELECT ... FROM orders
    -- Transaction not finished yet

Session B:
    ALTER TABLE orders ADD COLUMN note VARCHAR(100)
    -- Waiting for metadata lock

Session C:
    SELECT ... FROM orders
    -- May be affected by the waiting DDL
~~~

When you see many queries piling up on the same table, do not assume a single row `UPDATE` is blocking all of them. Check metadata locks and pending DDL.

In MySQL 8, metadata locks can be inspected via `performance_schema.metadata_locks` if the appropriate instrument is enabled. Example:

~~~sql
SELECT
    OBJECT_TYPE,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    LOCK_TYPE,
    LOCK_DURATION,
    LOCK_STATUS,
    OWNER_THREAD_ID
FROM performance_schema.metadata_locks
WHERE LOCK_STATUS = 'PENDING'
   OR LOCK_STATUS = 'GRANTED';
~~~

Join `OWNER_THREAD_ID` with `performance_schema.threads` to get the connection ID. Not every metadata lock is causing a block; focus on `PENDING` locks and the matching `GRANTED` locks on the same object.

## 14. When Should You Kill a Blocker Session?

Killing a session can clear a blocking chain, but it can also trigger a large transaction rollback or abort valid business work. Do not kill a session solely because it has many waiters.

Before intervening, determine the connection and service owner, what business operation the transaction is performing, how much data it has modified, whether it is doing non-idempotent work that cannot safely be retried, whether the application can be asked to finish or roll back cleanly, the impact of rollback on duration and database load, and whether a legitimate maintenance or batch job is running.

### MySQL

- **KILL QUERY connection_id** stops the current statement, but does not necessarily end the transaction or release all locks.
- **KILL CONNECTION connection_id** closes the connection; InnoDB rolls back any uncommitted transaction, and that rollback can take time.

### PostgreSQL

- **pg_cancel_backend(pid)** requests cancellation of the current query. Inside an explicit transaction, the transaction may transition to an aborted state and still require `ROLLBACK` to finish.
- **pg_terminate_backend(pid)** terminates the backend and the database rolls back any uncommitted transaction.

### SQL Server

- **KILL session_id** terminates the session and rolls back the transaction. Rollback can continue in the background and take considerable time if the transaction modified a lot of data.

Prefer resolving through the application or transaction owner when possible. When intervention is necessary, record the session ID, SQL, transaction age, reason, and timestamp beforehand. After killing, monitor rollback progress and confirm that lock waits clear.

## 15. Why Killing Only the Waiter Is Usually Not Enough

Killing a waiter usually only cancels the waiting request. The root blocker still holds its locks, so other sessions continue waiting.

Example:

~~~text
A holds lock
 |
 +--> B waits on A
 |
 +--> C waits on A
~~~

If you kill B, C still waits on A. If A is an abandoned transaction, acting on B does not fix the root cause.

However, killing a waiter is sometimes appropriate if the request has passed its deadline, the client disconnected, or the work is no longer needed. Base the decision on request ownership and semantics.

## 16. Patterns Indicating Application-Side Root Blockers

Common patterns include:

### Long-Open Transaction with an Idle Session

The application likely started a transaction and then waited on HTTP calls, business logic, or forgot to commit/roll back.

### A Small UPDATE Blocking Many Sessions

This is often a hot row, summary account, counter, order status, or single record updated by many concurrent requests.

### DDL Waiting on a Metadata Lock

An old transaction may still be referencing the table and holding a metadata lock; the waiting DDL then stalls subsequent queries.

### Blocking Appearing in Waves

This can result from batch jobs updating many rows, overly long transactions, execution plan regressions, or sudden traffic spikes.

### Blocker Holding Many Locked Rows

The transaction may be running a large batch or executing a query missing an index, causing a wide scan range. Inspect the execution plan and actual lock count.

### Blocker Is an Admin Tool Session

An operator may have opened a transaction in a SQL client and forgotten to commit or roll back after testing an `UPDATE`.

These signs only provide direction. Combine the wait graph with SQL text, transaction age, lock resources, and application logs before drawing conclusions.

## 17. Step-by-Step Analysis of a Blocking Incident

When the system reports request timeouts or latency spikes due to database lock waits, work from symptoms to root cause:

1. **Identify the waiter:** collect session ID, SQL, wait duration, database, and resource.
2. **Find the direct blocker:** use Performance Schema, `pg_blocking_pids`, or DMVs.
3. **Trace back the chain:** check whether each blocker is waiting on another session.
4. **Find the root blocker:** the lock-holding session not blocked in the current graph.
5. **Check transaction age:** distinguish a slow SQL query from a long-open transaction.
6. **Check blocker state:** active, sleeping, idle in transaction, or waiting on another resource.
7. **Identify resource and lock mode:** record/key, range/gap, page, table, metadata, or advisory.
8. **Find the statement that took the lock:** the blocker may have no current query; use logs, traces, and application correlation IDs.
9. **Assess blast radius:** number of waiters, graph branches, wait durations, and impacted workloads.
10. **Choose action:** wait for completion, ask the application to roll back, perform a controlled query/session cancel, or handle the error at the application layer.
11. **Verify recovery:** re-check the graph after intervention, confirm the transaction ended, and verify requests resume.
12. **Fix the underlying cause:** shorten transaction scope, fix lock ordering, add missing indexes, reduce hot-row contention, or fix connection lifecycle management.

During an incident, capture diagnostic output before the blocker disappears. Lock waits are transient; once a transaction commits or rolls back, rows in Performance Schema/DMVs may no longer reflect the incident.

## 18. Continuous Monitoring Instead of Ad-Hoc Queries Only

A manual diagnostic query is just a point-in-time snapshot. For critical systems, continuously track:

- Number of sessions waiting on locks.
- Total lock wait time.
- Age of the oldest open transaction.
- Number of `idle in transaction` sessions.
- Number of waiters per blocker.
- Tables/indexes/resources frequently appearing in waits.
- Deadlock counts and deadlock graphs.
- Rate of database-induced request timeouts.
- Transaction duration p95/p99.
- Retry counts and retry success rates.

Avoid overly frequent polling with heavy queries against catalogs or lock managers. Choose an appropriate interval and prefer built-in monitoring/event mechanisms.

In MySQL, use Performance Schema and the `sys` schema. In PostgreSQL, monitor `pg_stat_activity`, `pg_locks`, `pg_stat_database`, and lock wait logging. In SQL Server, use Extended Events, Query Store, and DMVs.

Protect sensitive data in SQL text and bind parameters when persisting logs. Grant metadata read permissions following the principle of least privilege.

## 19. Common Misconceptions

**"The session with the longest-running query is definitely the blocker."**

No. A long-running query may just be a waiter. You must inspect lock wait relationships and which session actually holds the lock.

**"A blocker must be actively running SQL."**

No. A `Sleep` or `idle in transaction` session can still hold locks from an earlier statement.

**"The session blocking C is the root cause."**

Not necessarily. It may itself be blocked by A while holding a lock that makes C wait. Trace the entire chain.

**"A long blocking chain is a deadlock."**

No. A deadlock requires a closed wait cycle. A directed chain can clear on its own once the root blocker commits or rolls back.

**"Killing the waiter frees the blocker."**

No. Killing a waiter usually cancels only the waiting request; the blocker still holds its resources.

**"KILL QUERY is equivalent to rolling back the transaction."**

No. Stopping a statement does not necessarily end the transaction. Check transaction state and remaining locks after canceling a query.

**"Not seeing a blocker query means there is no blocker."**

No. The session may be idle, query text may be `NULL`, or monitoring privileges may be insufficient. Check transaction and session metadata.

**"A lock wait is always a row lock."**

No. It could be a key-range, gap, metadata, advisory, or other resource lock.

**"Just increasing lock timeout solves the problem."**

No. Increasing timeout only makes requests wait longer. It does not eliminate lock holding or blocking chains.

## 20. Quick Diagnostic Checklist

When handling a blocking incident, record:

| Question | Evidence to Collect |
|---|---|
| Who is waiting? | Session ID, SQL, wait duration, wait resource |
| Who is directly blocking? | Blocking session ID or PID |
| Is there a multi-level chain? | List of waiter → blocker edges |
| Who is the root blocker? | Blocker not blocked in the current graph |
| How long has the transaction been open? | Transaction start time and transaction age |
| What is the blocker doing? | Current/last SQL, state, application/host |
| Which locks are conflicting? | Object, index, resource, lock mode |
| Is this blocking or a deadlock? | Wait graph or deadlock graph |
| Is it an idle session? | Sleep/idle in transaction/open transaction count |
| What action is safe? | Owner, business operation, rollback impact |
| Has it recovered? | Wait graph cleared, requests resumed, transaction ended |
| What is the long-term fix? | Transaction scope, hot row, index, plan, lock ordering, connection lifecycle |

## Conclusion

To identify lock-holding sessions, construct the waiter → blocker relationships and trace the blocking chain back to the root blocker. A session can simultaneously wait on an upstream session and hold locks blocking downstream sessions; therefore, addressing only the immediate blocker of the tail request may fail to resolve the incident. `Sleep` or `idle in transaction` sessions can still hold locks even with no SQL currently running.

MySQL 8 provides `performance_schema.data_lock_waits` and `data_locks`; PostgreSQL provides `pg_blocking_pids`, `pg_stat_activity`, and `pg_locks`; SQL Server provides `sys.dm_exec_requests`, `sys.dm_exec_sessions`, `sys.dm_tran_locks`, and transaction DMVs. Combine these sources with transaction age, session state, current or recent SQL, and the locked resource.

A blocking chain is a directed wait chain; a deadlock is a wait cycle. When responding, distinguish the two cases, identify the root blocker, and understand the consequences of canceling a query or terminating a session. After releasing the blocker, re-verify the wait graph and fix the root cause in the application or database layer to prevent recurrence.
