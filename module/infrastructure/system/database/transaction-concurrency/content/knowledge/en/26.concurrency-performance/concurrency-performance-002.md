# How Transaction Duration and Lock Hold Time Affect Each Other

The longer a transaction runs, the more opportunity it has to hold database resources for an extended period. Once a transaction acquires a lock on a row or data range, the lock is typically held until the transaction commits or rolls back. If the transaction goes on to make HTTP calls, wait on a user, process files, or wait for another SQL statement, other transactions needing the same resources must wait behind it. Conversely, when a transaction waits on a lock at a later step, it may continue holding locks it acquired earlier, blocking even more transactions for longer.

Therefore, **transaction duration** (the lifetime of the transaction) and **lock hold time** (how long a lock is held) are closely related, though not always equal. A transaction can stay open for a long time without holding row locks—such as a read-only transaction using MVCC. On the other hand, a short transaction can still cause substantial blocking if it holds an exclusive lock on a hot row. To optimize concurrency, you must measure both intervals and understand what resources a transaction holds.

The goal is not to shorten transactions at all costs. Changes that must succeed or fail together still belong inside an atomic transaction. You need to identify which work truly belongs inside that boundary, reduce the interval from lock acquisition to lock release, and preserve business invariants.

## 1. Transaction Duration and Lock Hold Time Are Different Intervals

**Transaction duration** is the interval from when a transaction starts until it finishes via commit or rollback. During this time, the transaction may read data, write data, wait on locks, wait on I/O, or sit idle while the application pauses.

**Lock hold time** is the interval from when a lock is granted to a transaction until that lock is released. Each lock has its own start and end times. A single transaction may acquire multiple locks at different times; those locks may have different hold times depending on the lock type and DBMS.

```text
Time ----------------------------------------------------------------->

Transaction T1:
BEGIN       read data     acquire X(A)   call external service    COMMIT
  |-------------|-------------|--------------------|------------------|
  <---------------- transaction duration --------------------------->
                              <--------- lock hold time ------------->

Transaction T2:
                  needs to update A -------------------> lock granted
                  |<------------- lock wait ---------->| process, COMMIT
```

T1 begins before acquiring the lock on A. T1 only holds X(A) from the moment the lock is granted until commit, yet the external service call falls inside the lock hold window and extends how long T2 has to wait.

### 1.1. Long Transactions Do Not Necessarily Hold Row Locks

A transaction reading via MVCC can keep a snapshot open for a long time without locking rows to block writers. For example, PostgreSQL and Oracle allow consistent reads where readers generally do not block writers using traditional shared row locks. Even so, a long transaction can pin an old snapshot, delaying reclamation of old row versions or causing the application to read stale data.

In PostgreSQL, a long transaction can hold back `xmin`/an old snapshot, preventing VACUUM from reclaiming dead tuple versions. This contributes to table/index bloat and higher read costs. In InnoDB, a long-lived read view can retain undo versions needed for consistent reads, slowing down purge. In SQL Server when row versioning is enabled, a long transaction can retain versions needed for snapshots and grow the version store. Exact behavior depends on the engine and configuration.

### 1.2. Short Transactions Can Still Hold Critical Locks Too Long

A transaction might run only a single `UPDATE`, yet that statement locks a hot row. If many requests update that row, other transactions queue behind it. Even a brief lock hold time per transaction can build a large queue when the arrival rate is high.

Conversely, a transaction lasting several seconds that only reads under a snapshot may create no row-level lock waits, yet it still holds a connection, snapshot, and other resources. Hence, transaction duration alone cannot tell you the degree of blocking.

## 2. How Long Are Locks Typically Held?

Lock hold duration depends on lock type, isolation level, and DBMS. Some locks are only needed during statement execution; others persist until the end of the transaction.

| DBMS/Mechanism | Common Behavior | Notes |
|---|---|---|
| PostgreSQL row locks | Row locks from `UPDATE`, `DELETE`, or locking reads are held until transaction end | Ordinary MVCC `SELECT` takes no row locks; accompanying table-level locks may still exist |
| PostgreSQL Serializable SSI | SIREAD predicate locks track read ranges and usually do not block writers | Tracking state can persist until related transactions finish and lead to serialization failures |
| MySQL InnoDB | Record/gap/next-key locks from locking reads and DML are typically held until commit/rollback | Ordinary consistent reads use a read view and do not acquire the same row locks |
| SQL Server | Shared locks in classic Read Committed are usually released after the statement; exclusive/update locks are usually held until transaction end | `REPEATABLE READ`, `SERIALIZABLE`, hints, and RCSI change lock duration and scope |
| Oracle | Row locks from DML are held until commit/rollback | Ordinary consistent reads use undo and do not block writers with row locks |

This is a general overview. Lock escalation, lock hints, cursors, isolation settings, and versions can alter exact details. When precision is required, observe lock diagnostics on the actual DBMS.

### 2.1. When Locks Are Acquired Matters Greatly

Suppose a transaction starts, reads some data, performs computations, and only then updates a row. If locks are not needed during computation, acquiring the lock closer to the write reduces lock hold time.

However, do not defer locking if your decision depends on data that could change before the lock is acquired. In that case, re-read after locking, use a version check, or express the condition as an atomic update.

For example, do not read inventory outside a transaction and use that stale value to decide a deduction without re-checking. You can prepare payloads and independent calculations beforehand, but the deduction itself should be conditional:

```sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE product_id = :product_id
  AND quantity >= :requested;
```

The affected row count confirms whether the deduction succeeded. This both shrinks the application's read-compute-write window and enforces the inventory invariant inside the database.

## 3. Long Transactions Make Lock Queues Longer

When multiple transactions need the same lock, the DBMS orders them according to lock compatibility. A transaction that holds a lock for a long time forces subsequent transactions to wait longer.

Example of an `inventory` row updated by many requests:

```text
T1: BEGIN
T1: UPDATE inventory WHERE product_id = 42  -> holds X(A)
T1: HTTP call takes 3 seconds

T2: UPDATE inventory WHERE product_id = 42  -> waits for X(A)
T3: UPDATE inventory WHERE product_id = 42  -> waits for X(A)
T4: UPDATE inventory WHERE product_id = 42  -> waits for X(A)

T1: COMMIT after 3 seconds
T2, T3, T4 get a turn to proceed one by one
```

T1 might only need a few milliseconds to update the row, but because it calls an external service before committing, it holds the lock for several extra seconds. T2, T3, and T4 cannot complete their updates until the lock is released.

### 3.1. Cascading Blocking Chains

A transaction waiting on a lock is not necessarily just waiting—it may already hold other locks acquired earlier. When T2 waits on A while holding B, transactions needing B must wait on T2. A single blocker can create a multi-level blocking chain.

```text
T1 holds X(A)
T2 holds X(B), waits for X(A)
T3 holds X(C), waits for X(B)
T4 waits for X(C)

T1 commits
  -> T2 proceeds and commits
     -> T3 proceeds and commits
        -> T4 can finally proceed
```

If T1 or T2 is slowed by I/O, network calls, or application processing, the entire chain stretches out. This is why one long transaction can cause impact far beyond the rows it directly updates.

### 3.2. Waiting on Locks Also Increases Transaction Duration

The relationship runs in both directions. A long transaction increases lock hold time when it keeps locks until commit; conversely, prolonged lock waits increase the waiter's transaction duration. If the waiter already holds other locks, it also extends lock hold times on those resources.

Consequently, measuring SQL statement execution time alone can miss the root cause. You should separate CPU/I/O execution time, lock wait time, application time between statements, and total time from BEGIN to COMMIT.

## 4. Why Throughput Drops Sharply When Lock Utilization Approaches Saturation

A serialized resource—such as a counter row or an exclusive lock—can grant access to only one transaction at a time. When arrivals approach that resource's service capacity, wait times can surge rapidly.

Let:

- \(\lambda\): rate of transactions needing the same resource, in requests/second.
- \(S\): average lock hold time per request.
- \(\mu = 1/S\): ideal service capacity of the single resource.
- \(\rho = \lambda/\mu = \lambda S\): utilization of the resource.

As \(\rho\) approaches 1, the resource is almost always busy. A request arriving while the resource is held must queue. Variance in lock hold time lengthens the queue tail even further.

In an idealized M/M/1 model, queuing wait time has the form:

\[
W_q = \frac{\lambda}{\mu(\mu-\lambda)}
\]

This model assumes simple arrival/service distributions and a single server; real databases are more complex, with multiple lock modes, multiple resources, and custom scheduling. The formula simply illustrates a crucial point: as utilization approaches 100%, waiting grows nonlinearly. Cutting lock hold time from 100 ms to 50 ms can dramatically change a hot row's capacity; adding more workers while lock hold time stays at 100 ms does not make that row process in parallel.

### 4.1. One Slow Transaction Can Spike p99

Suppose 99% of transactions hold a lock for 5 ms, while 1% hold it for 2 seconds because of an external service call. Those rare slow transactions can still pile up subsequent requests behind them. p50 may remain low while p95/p99 climbs sharply.

A long-tailed lock hold time distribution often causes bigger problems than the average suggests. Track histograms and percentiles, not just average lock duration.

## 5. Deadlocks and Long Transactions

Long transactions widen the window in which held locks overlap. When transactions acquire multiple locks in different orders, the probability of forming a wait-for cycle rises.

Example:

```text
T1: BEGIN
T1: locks A
T1: calls external service, still holding A

T2: BEGIN
T2: locks B
T2: requests A -> waits for T1

T1: requests B -> waits for T2

T1 -> T2 -> T1  (deadlock)
```

If T1 did not hold A while calling the external service, the overlap window between the two transactions holding intersecting locks would be shorter. However, the fundamental fix is acquiring locks in a consistent order and keeping transactions short—not merely raising deadlock timeouts or retry limits.

### 5.1. Consistent Lock Ordering

If multiple transactions need to lock A and B, lock them in the same order, such as ascending `account_id`. This reduces the chance of T1 holding A and waiting for B while T2 holds B and waits for A.

```sql
SELECT account_id, balance
FROM account
WHERE account_id IN (:id1, :id2)
ORDER BY account_id
FOR UPDATE;
```

Actual lock order must be verified against the DBMS and execution plan; `ORDER BY` in a query is part of expressing intent, but it does not replace checking real access paths and lock acquisition order when multiple tables are involved.

### 5.2. Retries Do Not Make Long Transactions Harmless

After a deadlock victim selection or serialization failure, applications typically retry the entire transaction. If the original transaction is long and conflicts are frequent, every retry repeats the same work and adds extra load. Use backoff with jitter, limit attempts, shorten transactions, and fix lock ordering to reduce recurrence.

Do not retry only the last statement using values read in the old transaction. You must roll back, start a new transaction, re-read the data, and recompute the decision.

## 6. Common Causes of Accidentally Extending Lock Hold Time

A transaction often holds locks too long because work sits between lock acquisition and commit that does not actually belong in that window.

### 6.1. Calling HTTP, RPC, or Message Brokers Inside a Transaction

```text
BEGIN
UPDATE order SET status = 'CONFIRMING' ...
Call payment service (waits 1.5 seconds)
INSERT payment_audit ...
COMMIT
```

If `UPDATE order` has already acquired a lock, the transaction holds that lock throughout the wait on the payment service. Network timeouts or retries in the external service can stretch it even further.

A better design is usually writing the state change and an outbox record in a short transaction, committing, and letting a worker handle external side effects. You will need a state machine and idempotency to handle payment failures or ambiguous responses.

### 6.2. Waiting on User Input While a Transaction Is Open

Never open a transaction, lock rows, and wait for user confirmation in the UI. A user might read the screen for several minutes before clicking a button; during that entire time, other transactions are blocked.

Instead, read data for display, send a version/token to the client, and when the user confirms, open a new transaction and update conditionally on the version. If the data changed in the meantime, return a conflict for the user to review.

### 6.3. File Processing, Heavy Computation, or Payload Serialization

Compressing files, generating PDFs, running long algorithms, or serializing large payloads usually does not require holding row locks. Prepare these before opening the transaction if inputs do not need locking, or record job state and process asynchronously.

If the computation result depends on mutable data, use a version check or re-read/lock at commit time to verify that inputs are still valid.

### 6.4. Premature ORM Flushing or Request-Scoped Transactions

Some frameworks open a transaction at the start of a request and commit only when the response finishes. If code performs validation, calls APIs, uploads files, or waits after flushing entities, row locks may be held for the remainder of the request.

Inspect framework-managed transaction boundaries, ORM flush timing, lazy loading inside transactions, and interceptors/aspects that implicitly open transactions. Do not assume `save()` commits immediately; many ORMs flush lazily or only at commit.

### 6.5. Cursors/Streaming Queries and Long Batches

A cursor can hold a transaction or snapshot open while the client reads chunk by chunk. If code streams data while doing slow processing, the connection and snapshot stay open for a long time. With locking or update cursors, locks can be held for extended periods.

If you only need to export data, consider a separate snapshot/read-only transaction, keyset pagination, or paginating by a stable watermark. Note that multi-transaction pagination may observe data changing between pages; define export consistency requirements before splitting.

## 7. Long Transactions Put Pressure Beyond the Lock Manager

Even when a transaction holds no row locks blocking writers, a long transaction still consumes resources and alters version cleanup behavior.

### 7.1. Old Snapshots and MVCC Cleanup

MVCC retains multiple row versions so transactions read the proper snapshot. A long-lived transaction can require old versions for a long time, preventing vacuum/purge/version cleanup from removing them.

Consequences may include:

- Increased PostgreSQL table/index bloat and heavier VACUUM workload.
- Growing InnoDB undo history, slower purge, and high history list length.
- Growing SQL Server version store when row versioning is active.
- Higher I/O, storage usage, and query cost due to multiple retained versions.

Specific metrics and mechanisms vary by DBMS, but the general rule holds: overly long transactions/snapshots increase how long old versions must be retained.

### 7.2. Connection Pool Exhaustion

A long transaction typically holds a connection for its entire lifetime. If many requests wait on external calls inside transactions, the pool can run out of connections even when the database is doing little useful work.

New requests must wait to acquire a connection; only after getting one do they start querying. This adds an application-tier queue on top of database lock queues.

Increasing pool size may simply shift the queue from the application into the database, raising active sessions and contention. Measure pool wait time, connections in use, active transactions, and lock waits together.

### 7.3. Logs, Replication, and Recovery

Transactions that write heavily or run long can generate large log volumes, pin log records needed for rollback/recovery, and affect replication. Depending on engine architecture, long transactions can slow replica apply or log truncation. Monitor transaction log/WAL growth, replication lag, and rollback duration.

Not every long transaction generates heavy logs; a read-only transaction can still pin a snapshot for a long time. Distinguish pressure caused by write volume from pressure caused by transaction lifetime.

## 8. Measuring Transaction Duration and Lock Hold Time

To investigate properly, you need at least three timestamps:

1. Transaction start.
2. Lock granted or wait started.
3. Transaction commit/rollback and lock release.

For a transaction, you can record:

```text
transaction_duration = commit_time - begin_time
lock_hold_time       = release_time - acquire_time
lock_wait_time       = grant_time - request_time
```

These quantities answer different questions:

- Transaction duration tells you how long the transaction lived.
- Lock hold time tells you how long a resource was held.
- Lock wait time tells you how long a transaction waited to acquire a resource.

Do not add or compare these metrics as if they were always equal. A single transaction can hold multiple locks; analyze both by lock/resource and by transaction.

### 8.1. Metrics to Track

| Metric | Meaning | Signals to Investigate |
|---|---|---|
| Transaction duration p50/p95/p99 | Time from begin to end | High p99, idle transactions, or waiting outside DB |
| Lock wait duration | Time spent waiting for a lock grant | A resource has long-waiting sessions or growing queue |
| Lock hold duration | Time from acquire to release | A blocker holds a lock abnormally long |
| Longest active transaction | Oldest open transaction | `idle in transaction`, cursors, or hung requests |
| Blocking chain depth | Levels of transactions waiting on one another | One blocker impacting many sessions |
| Deadlock count | Wait cycles detected | Inconsistent lock order or long transaction overlap |
| Connection pool wait | Time waiting for a connection | Transactions holding connections too long or pool too small |
| MVCC cleanup pressure | Bloat, undo/history, or version store | Snapshots/transactions living too long |
| Commit latency | Time to complete commit | Slow log flush, replication acknowledgment, or I/O |

Track percentiles and max alongside averages. A few extremely long transactions can dominate p99 and sharply inflate lock queues.

## 9. Observing Transactions and Locks in PostgreSQL

PostgreSQL provides `pg_stat_activity` to inspect running transactions, start times, and wait states.

```sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    query_start,
    clock_timestamp() - xact_start AS transaction_age,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

Find blocked sessions and their blockers:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocked.xact_start AS blocked_xact_start,
    clock_timestamp() - blocked.query_start AS blocked_query_age,
    blocked.wait_event_type,
    blocked.wait_event,
    blocker.pid AS blocker_pid,
    blocker.xact_start AS blocker_xact_start,
    clock_timestamp() - blocker.xact_start AS blocker_xact_age,
    blocker.state AS blocker_state,
    blocker.query AS blocker_query
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = p.blocker_pid;
```

A blocker in `idle in transaction` state is a major warning sign: the transaction is open, but the backend is not running a statement. The application may have run DML and is now waiting on network or external logic before committing.

To inspect locks:

```sql
SELECT
    l.pid,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    l.page,
    l.tuple,
    a.state,
    a.xact_start,
    a.query
FROM pg_locks AS l
JOIN pg_stat_activity AS a
  ON a.pid = l.pid
ORDER BY l.pid, l.granted, l.locktype;
```

`pg_locks` shows current locks and granted status; not every lock corresponds to a single row. Interpret it together with `pg_stat_activity`, `pg_blocking_pids`, query plans, and the transaction timeline.

## 10. Observing InnoDB Transactions and Lock Waits

In MySQL 8.0, open transactions can be viewed via `information_schema.innodb_trx`:

```sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS transaction_age_seconds,
    trx_wait_started,
    trx_rows_locked,
    trx_rows_modified,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

Inspect locks and wait relationships via Performance Schema:

```sql
SELECT
    ENGINE_TRANSACTION_ID,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    INDEX_NAME,
    LOCK_TYPE,
    LOCK_MODE,
    LOCK_STATUS,
    LOCK_DATA
FROM performance_schema.data_locks;
```

```sql
SELECT
    req.ENGINE_TRANSACTION_ID AS waiting_trx,
    req.OBJECT_NAME,
    req.INDEX_NAME,
    req.LOCK_MODE AS waiting_lock_mode,
    blk.ENGINE_TRANSACTION_ID AS blocking_trx,
    blk.LOCK_MODE AS blocking_lock_mode
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS req
  ON req.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS blk
  ON blk.ENGINE_LOCK_ID = w.BLOCKING_ENGINE_LOCK_ID;
```

Column names and privileges depend on version. `SHOW ENGINE INNODB STATUS` is also useful for viewing the latest deadlock and details of transactions holding or waiting on locks.

## 11. Observing Locks and Transactions in SQL Server

SQL Server provides `sys.dm_tran_locks` to inspect lock requests and `sys.dm_exec_requests` to inspect waiting requests.

```sql
SELECT
    request_session_id,
    resource_type,
    request_mode,
    request_status,
    resource_description
FROM sys.dm_tran_locks
WHERE resource_database_id = DB_ID()
ORDER BY request_session_id, resource_type;
```

```sql
SELECT
    session_id,
    status,
    command,
    start_time,
    wait_type,
    wait_time,
    blocking_session_id,
    total_elapsed_time,
    cpu_time,
    reads,
    writes
FROM sys.dm_exec_requests
WHERE session_id <> @@SPID;
```

You can join `sys.dm_tran_session_transactions`, `sys.dm_exec_sessions`, and `sys.dm_exec_sql_text` to identify related transactions and statements. DMV permissions depend on version and server/database privileges.

Do not infer lock hold time solely from a request's `total_elapsed_time`. A request might be waiting on a lock; distinguish wait time, execution time, and when the lock was granted/released.

## 12. Observing Sessions and Blockers in Oracle

Oracle provides views such as `V$SESSION`, `V$LOCK`, `V$TRANSACTION`, and `V$SQL`.

```sql
SELECT
    sid,
    serial#,
    username,
    status,
    logon_time,
    sql_id,
    event,
    blocking_session,
    seconds_in_wait,
    last_call_et
FROM v$session
WHERE type = 'USER'
ORDER BY last_call_et DESC;
```

Active transactions can be joined to `V$TRANSACTION` using the corresponding transaction address. View access depends on DBA privileges or catalog grants. `LAST_CALL_ET` is not lock hold time; interpret it alongside `EVENT`, `BLOCKING_SESSION`, and transaction state.

## 13. Shortening Transactions While Preserving Atomicity

The practical rule is **open transactions as late as possible and commit as early as possible**, without splitting changes that must be atomic into unrelated transactions.

A business transaction can often be split into three parts:

1. Preparatory work that requires neither locks nor a transaction.
2. A short database section requiring atomic reads/writes and invariant protection.
3. External side effects executed post-commit via an outbox or compensating workflow.

Example order-confirmation flow:

```text
Before transaction:
  validate request format
  compute payload/values independent of mutable state

Short transaction:
  check current order status
  update order
  conditionally update inventory
  write outbox event
  COMMIT

After commit:
  worker publishes event/calls external service
  consumer processes idempotently
```

If the inventory update fails, the transaction rolls back both order status and outbox record. If the transaction commits, the worker can publish the event afterward. Consumer idempotency and retry/compensation rules for external services are required.

### 13.1. Prepare Beforehand, Re-Verify Inside the Transaction

You can calculate prices, construct payloads, or load reference data before opening the transaction. However, mutable data such as balances, inventory, quotas, or order states must be re-verified inside the transaction via atomic predicates, version checks, or locks.

Never rely on a value cached before the transaction as the final authority for a critical limit without checking it again in the database.

### 13.2. Use Atomic Updates to Reduce Round Trips

Instead of `SELECT`, computing in the application, and then `UPDATE`, use a single statement:

```sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE product_id = :product_id
  AND quantity >= :requested;
```

The condition and mutation are evaluated together during the write. This narrows the read-to-write gap and lets the DBMS serialize updates on the same row. The application must still check the affected row count and keep the statement in a transaction with related business changes.

### 13.3. Optimistic Locking for Potentially Conflicting Operations

For low-contention data, use a version column to avoid holding pessimistic locks while users think or computations run. At flush time, update conditionally on version. If the version has changed, return a conflict and ask the caller to re-read or merge.

Optimistic locking reduces lock hold time but is not free: conflicts cause rollbacks/retries and can trigger a retry storm on a hot row. Choose based on actual conflict frequency.

## 14. Decoupling External Side Effects with an Outbox

A transaction cannot roll back an email already sent or a payment accepted by an external provider. Calling those services while holding locks both lengthens the transaction and introduces hard distributed failure cases.

A transactional outbox records the intent to emit an event inside the same transaction as the business state change:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = :order_id
  AND status = 'PENDING';

INSERT INTO outbox(event_id, aggregate_id, event_type, payload)
VALUES (:event_id, :order_id, 'OrderConfirmed', :payload);

COMMIT;
```

A worker reads the outbox and sends the message after commit. If the worker crashes after sending but before marking the event as sent, the message may be delivered again; consumers must deduplicate using an event ID/idempotency key.

An outbox shortens lock hold time in the business transaction and preserves atomicity between data changes and event emission intent. It does not provide exactly-once delivery over the network.

## 15. Batching Reduces Lock Duration per Transaction but Changes Semantics

A single transaction updating 100,000 rows can hold many locks and generate huge logs. Splitting it into batches of 500 rows makes each transaction shorter, but between batches the data sits in a partially updated state.

Before batching, determine whether the business process requires one of three models:

- **All-or-nothing:** all data must commit together. Do not split the transaction unless an equivalent protocol guarantees the semantics.
- **Progressive:** partial completion is acceptable. Requires checkpoints, progress state, and idempotency.
- **Eventually complete:** the job can resume after a crash. Requires leases, retries, and reconciliation.

Example keyset-based batch update:

```sql
UPDATE large_table
SET normalized_value = :value
WHERE id > :last_id
  AND id <= :next_id;
```

After each batch, persist the checkpoint inside the same transaction as that batch's data. On restart, resume from the committed checkpoint. Avoid `OFFSET` over mutable datasets if it could skip or reprocess rows.

Smaller batches reduce lock hold time per step, but increase commit frequency and can lower throughput if commit overhead is high. Benchmark both lock wait and commit cost.

## 16. Why You Should Not Only Increase Lock Timeouts

Raising a lock timeout does not make the blocker release locks any sooner. It only lets waiters wait longer before failing.

If a transaction holds a lock for 30 seconds, raising the timeout from 5 to 60 seconds can keep more requests waiting longer, pin connections longer, and exhaust the pool. It may reduce visible timeout errors while increasing p99 latency and queued work.

Timeouts are useful as guardrails for resources and deadlines. However, investigate blockers, lock hold time, execution plans, and transaction boundaries before tuning them.

A sound policy usually combines:

- Lock timeouts short enough that requests do not wait past their deadlines.
- Bounded retries with backoff/jitter for recoverable errors.
- Short transactions and consistent lock ordering.
- Admission control to avoid flooding hot resources.
- Alerts on long-lived blockers and transactions.

## 17. Long Transactions and `idle in transaction`

The idle-in-transaction state occurs when a transaction is open but the session is not running any statement. This typically happens when the application finishes a read/write step and waits on other code before committing.

Example:

```text
BEGIN
SELECT ... FOR UPDATE
Application waits for user confirmation
Application waits for HTTP response
Application serializes response
COMMIT
```

While the session is idle, the transaction may still hold row/table locks, snapshots, and a connection. This is a common cause of prolonged blocking.

PostgreSQL provides `idle_in_transaction_session_timeout` to terminate sessions idle in a transaction for too long. This setting is a safety net, not a replacement for fixing transaction boundaries. When timed out, the application must handle the closed connection and transaction rollback.

Other DBMSs have their own timeout, session, or resource governor settings. Do not assume a timeout parameter has the same name or scope across engines.

## 18. Actions That Do Not Release Locks as Many Assume

- **Savepoints:** rolling back to a savepoint does not necessarily release all locks acquired after that savepoint in the same way across DBMSs. Do not use savepoints as a substitute for commit to release locks.
- **ORM flush:** flushing sends DML to the database without committing; locks usually remain held until transaction end.
- **Re-reading data:** issuing a new `SELECT` does not release write locks currently held.
- **Returning an object to a controller:** does not mean the transaction committed if the framework wraps the entire request in a transaction.
- **Sleeping between statements:** the transaction remains open and acquired locks may still be held.
- **Opening additional connections:** does not release locks from the old transaction; it may increase the number of contending sessions.

To release transaction-level locks, you generally must commit/roll back the transaction or terminate the session per DBMS rules. If a transaction must be split, re-evaluate atomicity and intermediate states.

## 19. Two-Session Experiment: Lock Hold Time Extends Waiters

The following experiment uses PostgreSQL. Create the table:

```sql
CREATE TABLE lock_duration_lab (
    id    integer PRIMARY KEY,
    value integer NOT NULL
);

INSERT INTO lock_duration_lab(id, value)
VALUES (1, 100);
```

### Session A — acquire lock and leave transaction open

```sql
BEGIN;

UPDATE lock_duration_lab
SET value = value + 1
WHERE id = 1;

-- Do not COMMIT yet. Keep the transaction open.
```

### Session B — request the same row

```sql
BEGIN;

UPDATE lock_duration_lab
SET value = value + 10
WHERE id = 1;

-- Statement waits for the lock held by A.
```

While B is waiting, inspect `pg_stat_activity` and `pg_blocking_pids` from a third session or monitoring tool. Record when the wait started.

### Return to Session A

```sql
COMMIT;
```

B proceeds, then:

```sql
COMMIT;
```

Check the final value:

```sql
SELECT * FROM lock_duration_lab WHERE id = 1;
```

The value must be 111 if both transactions committed. This experiment shows that B waits from when it requests the lock until A commits; the time A keeps the transaction open after its `UPDATE` directly inflates lock hold time.

### 19.1. Repeat with Session A Committing Immediately

Reset to the initial value. Have A run `UPDATE` and commit right away with no artificial pause. B gets to proceed much faster. Compare B's lock wait between the two runs.

There is no need to use `pg_sleep` in production. In a lab, you can hold A open manually to observe; if using sleep for automation, run it only on test tables with controlled rollback/commit.

## 20. Experiment: Long Transaction Duration Without Blocking Writers via MVCC

This experiment shows that transaction duration does not equal lock hold time. Use PostgreSQL Read Committed or Repeatable Read.

### Session A — read via MVCC

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT value
FROM lock_duration_lab
WHERE id = 1;

-- Keep the transaction open without taking FOR UPDATE.
```

### Session B — update the same row

```sql
BEGIN;

UPDATE lock_duration_lab
SET value = value + 5
WHERE id = 1;

COMMIT;
```

In PostgreSQL, a normal `SELECT` in A uses MVCC and takes no row lock blocking B's update. B can commit while A's transaction remains open.

If A re-runs `SELECT` under Read Committed, the new statement can see the value B just committed. If A uses Repeatable Read and already established its snapshot, A continues seeing the old value within that transaction.

Conclusion: A has a long transaction duration and a long-lived snapshot, yet holds no row lock blocking B. That does not mean the long transaction is harmless; it still holds a connection and snapshot, which can affect cleanup and version retention.

## 21. Choosing Transaction Boundaries for a Business Operation

When designing a transaction, answer these questions:

1. Which changes must commit or roll back together?
2. Which data must be read consistently to make the decision?
3. Can computations or external service calls be moved before or after the transaction?
4. Can read-modify-write be replaced with an atomic update?
5. Are pessimistic locks, version checks, or Serializable isolation required?
6. At which statement are locks acquired and when are they released?
7. Does any code wait on network, user input, queues, or file I/O while the transaction stays open?
8. If splitting into batches, can the business tolerate partially completed states?
9. If commit succeeds but the response is lost, how does idempotency handle it?

A well-designed transaction usually encompasses only what requires atomicity. It does not need to span the entire HTTP request lifecycle or a multi-minute business workflow.

## 22. Investigation Workflow for Long Lock-Holding Transactions

When blocking occurs or p99 rises, investigate in order:

1. **Find waiters and blockers.** Identify which sessions are waiting and which hold locks.
2. **Identify the resource and lock mode.** Row, index key, range, table, or another resource?
3. **Measure the blocker's transaction age.** When did the transaction start, and how long has it been idle?
4. **Find the statement that acquired the lock.** Do not inspect only the current query; the lock may have been acquired in an earlier statement.
5. **Check what the application is doing between acquire and commit.** HTTP calls, user waits, serialization, file I/O, retries, or CPU work?
6. **Inspect execution plans and lock footprint.** Wide scans, missing indexes, or non-sargable predicates can expand lock scope.
7. **Check blocking chains and deadlocks.** Is the waiter holding other locks?
8. **Measure p95/p99 transaction/lock hold/wait times.** Find tail transactions instead of looking only at averages.
9. **Propose transaction boundary or atomic operation changes.** Preserve steps requiring atomicity.
10. **Re-run concurrency tests and benchmarks.** Verify both throughput and invariants.

Do not conclude a transaction is long solely from query duration. A 10 ms query might start a transaction and then hold locks for 5 seconds before commit; a 2-second snapshot read query might not block any writer.

## 23. Key Takeaways

- Transaction duration is the time from BEGIN to COMMIT/ROLLBACK; lock hold time is the time a specific lock is held. The two intervals are related but not identical.
- Long transactions can hold transaction-level locks longer, pin connections and snapshots, and increase MVCC cleanup pressure.
- Lock waits can lengthen the waiter's transaction; if the waiter already holds other locks, it worsens cascading blocking.
- A transaction waiting on HTTP, users, files, or queues after acquiring locks can hold database resources throughout the entire wait.
- As a hot resource nears saturation, wait times climb rapidly; a few long-tail transactions can push p99 up sharply.
- Long transactions lengthen lock overlap windows and increase deadlock risk; consistent lock ordering and short transactions mitigate the risk.
- MVCC reads can keep transactions/snapshots open without blocking writers, yet can still slow vacuum/purge/version cleanup.
- ORM flushes are not commits; savepoints, sleeps, or returning objects from controllers do not release transaction-level locks.
- Shorten transactions by preparing beforehand, opening transactions close to writes, committing right after atomic work, and using an outbox for external effects.
- Atomic updates, version columns, constraints, and guard rows can reduce lock hold time while preserving invariants when scoped properly.
- Batching reduces per-transaction lock duration but sacrifices all-or-nothing semantics; checkpoints and idempotency are needed if partial commits are acceptable.
- Measure transaction duration, lock hold time, lock wait, connection pool wait, and MVCC cleanup pressure separately; use p95/p99/max to spot long tails.

Effective concurrency optimization starts with knowing which transaction holds which resource and for how long. Shortening transactions reduces the lifetime of snapshots, connections, and transaction-level locks; shortening lock hold time frees contended resources earlier. Move non-atomic work outside the transaction, keep co-committed changes within a clear boundary, and verify invariants under concurrent load.
