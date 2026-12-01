# Distinguishing Lock Blocking, Deadlocks, and Slow-Running Transactions

When a SQL statement takes a long time, the cause is not necessarily that the query processes too much data. It may be waiting for another transaction to release a lock, it may be a victim in a deadlock, or it may genuinely be running slowly due to CPU, I/O, query plan, or workload volume. A transaction can also finish its last SQL statement yet remain uncommitted, continuing to hold locks and block other sessions.

These three situations require different diagnosis and handling approaches:

- **Lock blocking (blocking / lock wait):** a session needs a resource held by another session. Once the lock-holding session finishes, the waiting session can proceed.
- **Deadlock:** transactions form a wait cycle; each transaction needs a lock held by another transaction in the cycle. No transaction can make progress on its own unless one transaction is aborted or intervened upon.
- **Slow-running transaction or query (slow query / long-running transaction):** work does not complete within the expected time. It may be computing, reading data, waiting on I/O, waiting on locks, or sitting idle while the transaction remains open.

A slow query can be the reason another session gets blocked. A lock wait also makes a query's execution time look very long. Therefore, you need to identify the waiting session, the lock-holding session, the transaction state, and the wait event type before drawing a conclusion.

The diagnostic examples in this article use MySQL InnoDB and PostgreSQL. Status names, system views, and rollback behavior vary by database engine and version.

## 1. The Three Situations from the Application's Perspective

Suppose the application updates the `accounts` row with `id = 10`.

### Lock Blocking

Session A updates the row and has not committed yet:

```sql
-- Session A
START TRANSACTION;

UPDATE accounts
SET balance = balance - 100
WHERE id = 10;

-- Keep the transaction open.
```

Session B also wants to update the same row:

```sql
-- Session B
UPDATE accounts
SET balance = balance + 50
WHERE id = 10;
```

Session B must wait for the lock held by A. When A commits or rolls back, B can continue. This is blocking, not yet a deadlock, because there is only a one-way wait relationship.

### Deadlock

Two sessions lock two rows in opposite orders:

```sql
-- Session A
START TRANSACTION;
UPDATE accounts SET balance = balance - 100 WHERE id = 10;
-- Will later update id = 20.
```

```sql
-- Session B
START TRANSACTION;
UPDATE accounts SET balance = balance - 50 WHERE id = 20;
-- Will later update id = 10.
```

When A needs row 20, A waits for B. When B needs row 10, B waits for A. The two transactions form a wait cycle. The database detects the deadlock and selects one transaction as the victim to break the cycle.

### Slow-Running Query or Transaction

A `SELECT` statement can run slowly because it scans many rows, uses a poor plan, reads from slow storage, or processes a large volume of data. No session is holding a lock that forces it to wait, and it does not form a deadlock cycle.

Another case is harder to spot:

```sql
-- Session A
START TRANSACTION;
SELECT * FROM accounts WHERE id = 10;

-- The application takes a long time to process the result without COMMIT/ROLLBACK.
```

Session A may be in the `Sleep` or `idle in transaction` state. The `SELECT` statement has finished, but the transaction remains open and may continue to hold locks or a snapshot depending on the database engine and access type. Another session may be blocked by A even though A has no SQL statement currently running.

## 2. Comparing Symptoms and Handling Approaches

| Criterion | Lock Blocking | Deadlock | Slow-Running Query / Transaction |
|---|---|---|---|
| Nature | A session waits for a lock held by another session | A wait cycle among multiple transactions | Work does not complete within the expected time |
| Is there a wait cycle? | Not necessarily | Yes | Not necessarily |
| Common symptoms | Lock wait, blocking session, Lock wait event type | Deadlock error, deadlock report/log | High query/transaction age, high CPU/I/O, or session idle in transaction |
| Does it resume on its own? | Can proceed once the blocker releases the lock | The database usually has to abort at least one transaction to break the cycle | Proceeds when work completes or resources improve |
| Primary action | Find the blocker and why the lock has not been released | Find the cycle and reduce the likelihood of wait cycles; safely retry the victim | Find what consumes time, optimize the query, or shorten the transaction |

You cannot classify based solely on execution duration. A query taking 30 seconds may be a query that genuinely takes 30 seconds, a query that runs in 2 milliseconds but waited nearly 30 seconds for a lock, or a transaction that has been open for 30 minutes without currently running any SQL statement.

## 3. Blocking: One Session Holds a Lock, Another Must Wait

Databases use locks to protect concurrent modifications. When one transaction acquires a lock incompatible with another transaction's request, the latter request must wait. Locked objects can be rows, lock ranges, tables, metadata, or other resources depending on the database engine.

A basic blocking relationship:

```text
Session B (waiting)
    |
    | needs lock on accounts.id = 10
    v
Session A (blocking)
    |
    | holding lock on accounts.id = 10
    v
COMMIT or ROLLBACK
    |
    v
Session B proceeds
```

The blocking session may be actively running an `UPDATE` statement, or it may have already finished its statement and be idle in transaction. Therefore, queries to find blockers must inspect both active transactions and transactions with no current SQL.

### Lock Types That Can Cause Blocking

- **Row/record lock:** two transactions access the same row in incompatible modes.
- **Gap or next-key lock:** a transaction protects an index range; other inserts or range accesses may have to wait.
- **Table lock:** an operation requesting a table-level lock can block incompatible accesses.
- **Metadata lock:** DDL may wait for transactions currently using the table's metadata to finish.
- **Advisory/application lock:** the application or database uses logical locks to coordinate work.

A query waiting on a metadata lock does not necessarily appear in row-lock monitoring views. In MySQL, you need to check `performance_schema.metadata_locks` or the `Waiting for table metadata lock` state; `performance_schema.data_lock_waits` primarily describes InnoDB data lock waits.

## 4. Deadlock: A Cycle in the Wait-For Graph

A database can represent wait relationships as a graph. Each transaction is a node; an edge A → B means A is waiting for a resource held by B.

Example:

```text
T1 ──waits for lock──> T2
 ^                      |
 |                      |
 └──waits for lock──────┘
```

The cycle T1 → T2 → T1 is a deadlock. With three transactions, the cycle can be longer:

```text
T1 → T2 → T3 → T1
```

Just one session waiting on another is not enough to conclude a deadlock. There must be a path leading back to the starting transaction. A long chain where T1 waits for T2, T2 waits for T3, and T3 does not wait back on T1 is a blocking chain, not a deadlock.

### Why Inconsistent Access Order Causes Deadlocks

If a business operation updates two accounts, and transaction A locks account 10 then 20 while transaction B locks 20 then 10, they can form a wait cycle. Both execute valid SQL statements; the problem lies in the inconsistent lock acquisition order.

One way to reduce this risk is to sort locks in the same order across all code paths:

```sql
-- Both code paths update the smaller id first, then the larger id.
UPDATE accounts
SET balance = balance - 100
WHERE id = 10;

UPDATE accounts
SET balance = balance + 100
WHERE id = 20;
```

Consistent ordering reduces the chance of forming cycles, though it cannot eliminate all deadlocks. Triggers, foreign keys, secondary indexes, and multi-table operations can also introduce lock acquisition orders that the application does not directly see.

### How Databases Handle Deadlocks

Database engines typically detect the cycle and select one transaction as the victim. The victim transaction is rolled back to release its locks, allowing the remaining transaction(s) to proceed. Victim selection may be based on rollback cost or internal rules; the application should not rely on an assumption that a specific transaction will always be chosen.

A deadlock is a result of concurrency contention, not necessarily a data error or syntax error. The application needs to handle deadlock errors and may retry the entire transaction if the operation is safe to re-run.

## 5. Slow Queries and Long-Running Transactions Are Different Concepts

**Slow query** refers to how long a single SQL statement executes. **Long-running transaction** refers to how long a transaction exists from start to commit or rollback. These two durations can differ significantly.

Example:

```text
Transaction starts
       |
       v
SELECT runs for 50 ms
       |
       v
Application processes for 5 minutes
       |
       v
UPDATE runs for 20 ms
       |
       v
Application waits for another service for 2 minutes
       |
       v
COMMIT
```

No single SQL statement ran slowly, yet the transaction lasted over 7 minutes. Throughout that period, it may hold locks and a snapshot, depending on the operation type and database engine.

Conversely, a `SELECT` statement running for 10 minutes in an autocommit transaction has not finished yet, so the transaction and the resources tied to the statement stay alive for 10 minutes. Once the statement finishes, the autocommit transaction ends with it.

### Common Causes of Slow Queries

- Missing indexes or poor index selection.
- Scanning many rows, joining large datasets, or performing large sorts/hashes.
- Stale optimizer statistics or skewed data distribution.
- Slow I/O, cache misses, overloaded storage, or slow network.
- Waiting on other resources such as CPU, memory, temporary space, or connection pools.
- The query returns too much data and the application reads the result slowly.

### Common Causes of Long-Running Transactions

- Opening a transaction before making HTTP/RPC calls or performing work outside the database.
- Waiting for user interaction while the transaction remains open.
- Forgetting to commit/rollback in an error-handling branch.
- A connection pool returning a connection with an open transaction.
- A batch processing too many records in a single transaction.
- Unclosed cursors or result sets, keeping the transaction and snapshot alive.

A long-running transaction can be a blocker even if it is not a slow query. It can also pin a snapshot, preventing PostgreSQL vacuum from reclaiming dead tuples or preventing InnoDB purge from cleaning up undo history.

## 6. Distinguishing by Duration and State

When inspecting a session, distinguish at least three timestamps/durations:

- **Query age:** how long the current SQL statement has been running.
- **Transaction age:** how long the transaction has been open.
- **Lock wait age:** how long the session has been waiting for a lock.

A session with a small query age but a large transaction age may be idle in transaction between two statements. A session with a large query age and a Lock wait event may have spent most of its time waiting. A session with a large query age but no lock wait may genuinely be processing data or waiting on I/O.

In PostgreSQL, `pg_stat_activity` provides `query_start`, `xact_start`, `state`, `wait_event_type`, and `wait_event`. In MySQL, `information_schema.innodb_trx` provides the transaction start time; `SHOW FULL PROCESSLIST` displays the state and the time the session has been in its current state. Use metrics with the right semantics—do not treat a `Time` column or `query_start` as the transaction age.

## 7. Diagnosing Blocking in MySQL InnoDB

### Step 1: Find Waiting Sessions

```sql
SHOW FULL PROCESSLIST;
```

Look for states such as `Waiting for ... lock` or `Waiting for table metadata lock`. Record the connection id, user, host, database, state, and SQL statement. `Time` in the process list indicates how long the thread has been in its current state; for a running query, it usually corresponds to how long the query has been in that state, but it is not the overall transaction age.

### Step 2: Inspect Row Lock Wait Relationships

In MySQL 8.0, `performance_schema.data_lock_waits` links waiting locks with blocking locks:

```sql
SELECT
    waiting_thread.PROCESSLIST_ID AS waiting_connection,
    waiting_thread.PROCESSLIST_USER AS waiting_user,
    waiting_thread.PROCESSLIST_TIME AS waiting_state_seconds,
    waiting_thread.PROCESSLIST_INFO AS waiting_sql,
    blocking_thread.PROCESSLIST_ID AS blocking_connection,
    blocking_thread.PROCESSLIST_USER AS blocking_user,
    blocking_thread.PROCESSLIST_TIME AS blocking_state_seconds,
    blocking_thread.PROCESSLIST_INFO AS blocking_sql,
    requested.OBJECT_SCHEMA,
    requested.OBJECT_NAME,
    requested.INDEX_NAME,
    requested.LOCK_MODE AS requested_lock_mode,
    blocking.LOCK_MODE AS blocking_lock_mode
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

The output joins the waiting session with the blocking session and shows the involved table, index, and lock modes. Permissions to read Performance Schema may be required. Column names and view details depend on the MySQL version.

### Step 3: Find Long-Open Transactions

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

Cross-reference the connection id with the process list and `performance_schema.threads`. `trx_query` may be empty if the connection is idle between statements; the transaction can still hold locks.

### Step 4: Inspect Metadata Locks if DDL Is Blocked

```sql
SELECT
    t.PROCESSLIST_ID AS connection_id,
    t.PROCESSLIST_USER AS user_name,
    t.PROCESSLIST_TIME AS state_seconds,
    t.PROCESSLIST_STATE AS process_state,
    ml.OBJECT_TYPE,
    ml.OBJECT_SCHEMA,
    ml.OBJECT_NAME,
    ml.LOCK_TYPE,
    ml.LOCK_DURATION,
    ml.LOCK_STATUS,
    t.PROCESSLIST_INFO AS current_sql
FROM performance_schema.metadata_locks AS ml
LEFT JOIN performance_schema.threads AS t
  ON t.THREAD_ID = ml.OWNER_THREAD_ID
WHERE ml.LOCK_STATUS = 'PENDING'
   OR (
       ml.OBJECT_SCHEMA = DATABASE()
       AND ml.OBJECT_NAME = 'accounts'
   )
ORDER BY ml.LOCK_STATUS, t.PROCESSLIST_TIME DESC;
```

Replace the schema and table name according to the incident. `PENDING` is a waiting request; `GRANTED` is a lock already acquired. Metadata lock waits are a separate type of blocking—you should not check only `data_lock_waits` and conclude there is no blocker.

## 8. Diagnosing Deadlocks in MySQL

MySQL InnoDB typically detects deadlocks and rolls back a victim transaction. The application commonly receives errors:

- Error `1213`, SQLSTATE `40001`: deadlock found when trying to get lock.
- Error `1205`: lock wait timeout exceeded. This is a lock wait timeout and does not automatically mean a deadlock occurred.

To view the most recent deadlock:

```sql
SHOW ENGINE INNODB STATUS\G
```

In the `LATEST DETECTED DEADLOCK` section, examine:

- Two or more participating transactions.
- The SQL statements holding locks and the SQL statements waiting.
- The involved table, index, record, or lock range.
- The transaction chosen as the victim and the rollback outcome.

This is typically the most recent deadlock report stored in InnoDB status. If you need to retain more events, consider configuring `innodb_print_all_deadlocks` to log every deadlock to the error log; log volume and operational retention policies must be managed.

Do not confuse a deadlock with a lock wait timeout. A deadlock has a wait cycle and is detected by the deadlock detector. A lock wait timeout can simply be a session waiting too long because the blocker has not finished. A timeout can occur without any cycle.

## 9. Diagnosing Blocking and Long Transactions in PostgreSQL

### Find Waiting Sessions and Blockers

PostgreSQL provides `pg_blocking_pids()` to retrieve the PIDs of sessions blocking a backend:

```sql
SELECT
    waiting.pid AS waiting_pid,
    waiting.usename AS waiting_user,
    waiting.application_name AS waiting_application,
    waiting.state AS waiting_state,
    waiting.wait_event_type,
    waiting.wait_event,
    now() - waiting.query_start AS query_age,
    now() - waiting.xact_start AS transaction_age,
    left(waiting.query, 200) AS waiting_query,
    blocker.pid AS blocking_pid,
    blocker.usename AS blocking_user,
    blocker.application_name AS blocking_application,
    blocker.state AS blocking_state,
    now() - blocker.xact_start AS blocking_transaction_age,
    left(blocker.query, 200) AS blocking_query
FROM pg_stat_activity AS waiting
CROSS JOIN LATERAL unnest(pg_blocking_pids(waiting.pid)) AS p(blocking_pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = p.blocking_pid
ORDER BY waiting.query_start;
```

`wait_event_type = 'Lock'` indicates the backend is waiting on some type of lock. `pg_blocking_pids()` identifies direct blocking PIDs; if there are multiple layers of waiting, continue tracing the blocker's blocker to find the root of the chain.

### Find Long-Idle Transactions

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    now() - xact_start AS transaction_age,
    query_start,
    state_change,
    backend_xmin,
    wait_event_type,
    wait_event,
    left(query, 200) AS last_query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

Pay attention to `idle in transaction` and `idle in transaction (aborted)`. A backend that is idle in transaction has no actively executing query, yet its transaction has not ended. It can hold row/table locks and a snapshot. An old `backend_xmin` can also force vacuum to retain old row versions.

### Inspect Active Locks

```sql
SELECT
    l.pid,
    a.usename,
    a.application_name,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    l.page,
    l.tuple,
    a.state,
    a.wait_event_type,
    a.wait_event,
    left(a.query, 160) AS query_sample
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a
  ON a.pid = l.pid
ORDER BY l.granted, l.pid;
```

`pg_locks` shows lock requests and whether they have been granted (`granted`) or not. Not every lock is associated with a relation; advisory locks or transaction ID locks may have a null `relation`. Use `pg_blocking_pids()` to determine blocking relationships rather than inferring them solely from two rows in `pg_locks`.

## 10. Identifying Deadlocks in PostgreSQL

PostgreSQL detects deadlocks after `deadlock_timeout` and aborts one transaction to break the cycle. The application typically receives SQLSTATE `40P01` (`deadlock_detected`).

Investigation sources include:

- PostgreSQL server logs: deadlock reports typically record the participating processes, lock types, resources, and statements involved.
- `pg_stat_database.deadlocks`: cumulative deadlock counter per database since the last statistics reset.
- `pg_locks` and `pg_stat_activity`: lock and transaction state while an incident is still ongoing.

Example checking the counter:

```sql
SELECT datname, deadlocks
FROM pg_stat_database
ORDER BY deadlocks DESC;
```

The counter shows the number of occurrences within the statistics window, without providing the full cycle or SQL statements. To find the root cause, keep server logs with deadlock details and correlate them with application logs.

## 11. Triage Workflow for a Slow-Running Query

When receiving a report of a "hung query," follow this sequence:

1. **Identify the session:** get the connection id or PID, database, user, application name, and current SQL statement.
2. **Check the wait event:** is the session waiting on a lock, I/O, client, network, or running without a clear wait event?
3. **Find the blocker:** use `data_lock_waits`/metadata locks in MySQL or `pg_blocking_pids()` in PostgreSQL.
4. **Trace the blocking chain:** is the blocker waiting on another session? If the wait path loops back to the starting node, it is a deadlock; otherwise, it is a blocking chain.
5. **Measure transaction age:** compare query age with transaction age. Look for sessions that are idle in transaction.
6. **Inspect resources:** if not lock-bound, check the execution plan, rows examined, CPU, I/O, memory, temp spill, and data volume returned.
7. **Determine blast radius:** which tables, tenants, workflows, or connection pools are affected? How many sessions are queued behind?
8. **Choose an action:** let the blocker commit/rollback, cancel the waiting query, handle deadlocks with retries, or optimize the genuinely slow query.
9. **Verify recovery:** waiting sessions have resumed, the transaction has ended, connection count has dropped, and errors do not keep recurring.

Decision flowchart:

```text
Slow-running query or operation
              |
              v
      Is it waiting on a lock?
          /          \
        Yes           No
        |              |
        v              v
   Find blocker    Check CPU/I/O/plan
        |              |
        v              v
 Wait cycle exists?  Long query/transaction?
    /       \          /        \
  Yes        No      Yes         No
  |           |       |            |
  v           v       v            v
Deadlock   Blocking  Optimize     Check other wait
victim     chain     or close     events, connections,
safe       handle    transaction  network
retry      blocker   timely
```

## 12. Mitigating Incidents Without Making Damage Worse

### When It Is Only Blocking

Identify the longest lock-holding transaction and its application owner. If the transaction is performing valid business work, you may wait for it to finish or coordinate with the service owner to commit/rollback. If the blocking session was abandoned, assess the impact of terminating the connection and rolling back before intervening.

Canceling the waiting session may free an application connection, but it does not make the blocker release its lock. To eliminate the root cause, you must address the lock-holding transaction or the statement that acquired the lock.

### When a Deadlock Occurs

The database has usually already rolled back the victim transaction. The application should:

- Catch the exact error type/SQLSTATE.
- Roll back and retry **the entire transaction**, not just the final SQL statement.
- Bound the number of retries and use short backoff with jitter where appropriate.
- Ensure the transaction can be safely re-run without duplicating emails, payments, or external side effects outside the database.
- Log the business transaction id, statements, and retry count to spot recurring deadlocks.

If deadlocks occur frequently, fix the root cause by standardizing resource access order, reducing lock hold duration, adding indexes to reduce the number of locked records, and splitting large transactions.

### When a Query Is Genuinely Slow

If there is no blocker and no lock wait event, analyze the execution plan, rows read, joins, sorts, indexes, I/O, and returned data volume. Optimize the SQL or schema based on measured evidence. Do not `KILL` a query solely because its runtime is high without understanding what it is doing and whether it is a critical business batch job.

### Cancel Query or Terminate Connection?

The two actions have different impacts:

- Canceling the current statement usually keeps the connection alive. The transaction may remain open and require rollback or commit according to the post-error state.
- Terminating the connection closes the session and usually forces any uncommitted transaction to roll back. Rollback can take time, especially for transactions that modified a lot of data.

In MySQL, `KILL QUERY <connection_id>` cancels the current statement; `KILL CONNECTION <connection_id>` terminates the connection. In PostgreSQL, `pg_cancel_backend(pid)` requests canceling the current query; `pg_terminate_backend(pid)` terminates the backend. These operations require appropriate privileges and must target the verified PID/connection before execution.

Do not confuse canceling a waiting SQL statement with releasing the blocker's locks. Likewise, do not terminate a session merely because it is in `Sleep` or `idle in transaction`; first determine which transaction is open and the impact of rolling it back.

## 13. A Timeout Is Not a Deadlock

A timeout is a limit on wait or execution time. When the limit expires, the database cancels the statement or returns an error per configuration. A deadlock is a wait cycle detected via the lock graph. A session can time out even when no deadlock exists.

| Database | Scenario | Common Symptom |
|---|---|---|
| MySQL InnoDB | Deadlock | Error 1213, SQLSTATE `40001` |
| MySQL InnoDB | InnoDB lock wait timeout | Error 1205; `innodb_lock_wait_timeout` controls row lock wait duration |
| MySQL | Metadata lock wait timeout | `lock_wait_timeout` governs metadata lock wait duration |
| PostgreSQL | Deadlock | SQLSTATE `40P01` |
| PostgreSQL | `NOWAIT` fails to acquire lock | SQLSTATE `55P03` (`lock_not_available`) |
| PostgreSQL | Statement timeout | SQLSTATE `57014` (`query_canceled`) |

In MySQL, `innodb_lock_wait_timeout` controls InnoDB lock waits; it is not the timeout for metadata locks. By default, an InnoDB lock wait timeout usually rolls back the current statement; if `innodb_rollback_on_timeout` is enabled, the entire transaction may be rolled back. Check the configuration and handle the transaction accordingly instead of assuming the post-error state.

PostgreSQL `statement_timeout` limits statement duration. If a query is canceled inside an explicit transaction, the transaction usually enters an aborted/failed state until rolled back or rolled back to an appropriate savepoint. The application must close the transaction properly.

## 14. Preventing Blocking and Deadlocks

### Keep Transactions Short

- Open a transaction right before the group of operations requiring atomicity.
- Commit or roll back immediately upon completion.
- Do not wait on HTTP/RPC calls, emails, users, or files while holding row locks.
- Close cursors/result sets and return connections to the pool in a clean state.
- Configure reasonable timeouts for queries, transactions, and idle-in-transaction states.

### Use a Consistent Lock Acquisition Order

If a workflow updates multiple rows or tables, define a fixed order and follow it across all code paths. For example, always lock accounts in ascending id order or always access parent tables before child tables if the business model permits.

### Design Indexes to Reduce Scanned Rows

An `UPDATE` missing an index may scan and lock more records than necessary. Proper indexes help the engine locate target rows quickly, reducing lock duration and conflict probability. After adding an index, verify the actual execution plan.

### Split Large Batches

Instead of updating millions of records in one transaction, consider splitting into batches with explicit commit boundaries. This reduces lock hold times and rollback cost. Ensure the business logic tolerates partial progress and can resume safely if a batch is interrupted.

### Controlled Retries

Deadlocks can still occur in high-contention systems. Retrying is part of application design, but retries must re-run the entire transaction, be bounded, and be idempotent. Never retry indefinitely or retry a single statement when earlier steps have already mutated state.

## 15. Incident Triage Checklist

When a database operation is slow or hung, record:

1. Connection id/PID, user, application, host, and SQL statement.
2. Query age, transaction age, and lock wait age.
3. Current wait event or processlist state.
4. Waiting session and direct lock-holding session.
5. Whether the blocker chain forms a cycle.
6. Involved table/index/record or metadata object.
7. Isolation level, autocommit setting, and transaction state.
8. Execution plan and resource consumption if not a lock wait.
9. Actions taken, errors returned, and rollback status.
10. Post-mitigation outcome: blocker ended, waiting session resumed, and whether errors recur.

## 16. Self-Check

**Transaction B is waiting for transaction A to commit. Is this a deadlock?**

Not yet. This is one-way blocking. It is a deadlock only when there is a wait cycle returning to the starting transaction.

**Can a `Sleep` session block another session?**

Yes. If the connection holds an uncommitted or unrolled-back transaction, it can still hold locks even when no SQL statement is executing at the time of observation.

**Why should query age and transaction age be inspected separately?**

Because a SQL statement can run very briefly inside a long-open transaction, or a SQL statement can run slowly inside an autocommit transaction. These two metrics measure two different durations.

**Does a lock wait timeout prove a deadlock occurred?**

No. A timeout only indicates that the wait duration exceeded the limit. A deadlock requires a wait cycle and is usually detected separately by the database.

**When receiving a deadlock error, should you retry the last SQL statement or the entire transaction?**

Typically you must roll back and retry the entire transaction so that reads and writes execute against a fresh consistent state. Retrying is safe only when side effects are controlled.

**What should you do if a query is slow but there is no lock wait?**

Check the execution plan, rows read, CPU, I/O, memory, sorts/joins, and returned data volume. In that case, optimizing the query or resources is more appropriate than intervening in other transactions.

When investigating concurrency issues, clearly identify **who is waiting, who is holding the lock, whether a wait cycle exists, and how long the transaction has been open**. These facts distinguish blocking that can be released, deadlocks that require breaking a cycle, and genuinely slow work that needs optimization.
