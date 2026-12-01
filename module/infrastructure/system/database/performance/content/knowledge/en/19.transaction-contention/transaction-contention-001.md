# Transaction Duration and Its Impact on Waiting Sessions

The longer a database transaction lasts, the longer the resources it uses or holds remain occupied. If a transaction holds a lock on a row, page, or data range that another transaction also needs to access, incoming requests may have to wait. When multiple requests contend for the same hot resource, wait time can grow much faster than the amount by which the transaction duration was extended.

Therefore, when investigating transaction contention, you should not measure only the execution time of individual SQL statements. You need to know when the transaction started, when the lock was acquired, how long the lock was held, which session is blocking which, and how many requests are queued. A fast-running query can still reside inside a long-running open transaction; conversely, a slow-running query that does not hold exclusive resources may not create many lock-waiting sessions.

Within the scope of DATABASE_PERFORMANCE, this lesson explains the relationship between transaction duration, concurrency, and waiting sessions; how to read waits and blocking across popular database management systems; and measures to shorten resource hold times while preserving business correctness.

## 1. Distinguishing Statement Duration, Transaction Duration, and Wait Duration

Three time intervals are frequently confused:

- **Statement duration:** the time it takes to execute a single SQL statement, from when the DB begins processing the statement until it completes according to the measurement tool.
- **Transaction duration:** the time from when the transaction begins until COMMIT or ROLLBACK completes.
- **Wait duration:** the total or interval time a session spends waiting for a resource, such as a lock, I/O, memory, a worker, or a connection.

A transaction can contain multiple statements, application think time between statements, and periods where no SQL is sent at all. For example:

```text
BEGIN
  SELECT ... FOR UPDATE;     -- acquire row lock
  read and validate data
  call payment service       -- network wait 900 ms
  UPDATE ...
COMMIT
```

If the SELECT and UPDATE statements take only 15 ms in total, but the application keeps the transaction open for 900 ms waiting for the payment service, the lock acquired by the SELECT may be held for nearly that entire duration. Sessions needing the same row may have to wait even though the DB is not continuously executing SQL.

### An Active Session Is Not Synonymous with Running SQL

A connection can be in several states:

| State | Meaning | Can hold transaction resources? |
|---|---|---|
| Executing SQL statement | The DB is executing a command | Yes |
| Waiting for lock | The statement cannot proceed because a resource is held | May hold other locks while waiting for a new lock |
| Idle in transaction | Not executing SQL, but the transaction has not ended | Yes, depending on prior operations and the DBMS |
| Idle/autocommit completed | No open transaction | Typically does not hold transaction locks |
| Waiting for connection in pool | The application does not yet have a DB session to send SQL | Not a session waiting for a lock inside the DB |

The number of open connections, active sessions, open transactions, and waiting sessions are distinct metrics. You should not look at total connections and conclude that all of them are in contention.

## 2. Why Do Long Transactions Increase Waiting Sessions?

A transaction can hold locks or snapshot state for a long time. When a transaction holds a resource needed by another transaction, subsequent requests cannot complete immediately. If requests continue arriving while the resource remains unreleased, the queue grows.

A simple sequence:

1. Session A starts a transaction and locks an account row.
2. Session B needs to update the same row, so it must wait for A to commit or rollback.
3. Session C also needs that row and joins the queue.
4. A waits for an external service before committing.
5. B and C cannot finish even though their SQL statements are very short.

A's duration affects B and C. If multiple hot rows or resources are held simultaneously, one long transaction can increase the number of waiters at multiple points.

### Lock Hold Time Matters More Than Raw Open Transaction Time

Not every long transaction holds the same type of lock from start to finish. A transaction might open before accessing data, acquire locks only when running its first statement, or retain certain locks only after an update. Holding and release rules depend on the DBMS, isolation level, lock type, and statement.

In many database management systems, write locks on rows are typically held until the transaction ends. Read locks may be released early in some isolation levels, or replaced by versioning mechanisms. Range locks, predicate locks, schema locks, and metadata locks have their own rules.

Therefore, you should measure separately:

- How long the transaction is open.
- When the first lock is acquired and when the last lock is released.
- Total lock wait time of affected sessions.
- Time the application spends outside the DB while still holding the transaction.

A transaction that is open for a long time without acquiring locks can still cause impact via snapshots, undo, or vacuum without necessarily creating lock waiters. A short transaction that locks a hot row can create a noticeable queue during peak hours.

## 3. Little's Law: Relating Arrival Rate, Duration, and Concurrent Transactions

Little's Law describes a stable system:

```text
L = λ × W
```

Where:

- **L** is the average number of requests or transactions within the measured system boundary.
- **λ** is the average arrival/completion rate, in requests per second.
- **W** is the average time a request spends within that boundary.

Suppose an application receives and completes an average of 40 transactions per second:

| Average transaction duration | Estimated average open transactions |
|---:|---:|
| 0.25 seconds | 40 × 0.25 = 10 |
| 0.50 seconds | 40 × 0.50 = 20 |
| 0.75 seconds | 40 × 0.75 = 30 |
| 1.00 seconds | 40 × 1.00 = 40 |

If the arrival rate stays constant, increasing transaction duration from 250 ms to 750 ms can raise the average number of concurrent transactions from around 10 to around 30. More concurrent transactions increase occupied connections, transaction state memory, and the likelihood that transactions collide on the same resources.

Little's Law applies to averages in a stable system, with λ and W measured over the same boundary. It does not by itself predict p95/p99, short bursts, or exact lock waiter counts. The number of concurrent transactions is also not equal to the number of waiting sessions: many transactions can run in parallel without blocking each other.

### Distinguishing Concurrency and Queue Length

- **Concurrency:** the amount of work currently existing or being processed at the same time.
- **Queue length:** the amount of work waiting for a resource or processing step.
- **Blocked sessions:** DB sessions blocked by another session.
- **Pool pending requests:** application requests waiting for a connection from the pool.

When transaction duration increases, concurrency usually increases if throughput stays the same. Queue length rises sharply only when a resource is bounded or contended; the rate of increase depends on load distribution, resource hold time, and system scheduling.

## 4. Lock Queues Can Grow Nonlinearly

For an exclusive resource, you can picture a simple queue: each transaction holds the lock for a duration S; requests arrive at rate λ. Resource utilization is approximately:

```text
ρ = λ × S
```

As ρ approaches 1, the resource is almost always busy and wait times can grow very rapidly. If ρ exceeds 1 for an extended period, the queue cannot stabilize because requests arrive faster than the resource can be released.

Illustrative example with a hot lock allowing only one transaction to write at a time:

| Request arrival rate | Lock hold time | Utilization ρ |
|---:|---:|---:|
| 5 times/sec | 100 ms | 0.50 |
| 5 times/sec | 160 ms | 0.80 |
| 5 times/sec | 180 ms | 0.90 |
| 5 times/sec | 195 ms | 0.975 |

Simply increasing lock hold time from 100 ms to 195 ms pushes the resource from 50% utilization to near saturation. This model assumes a single exclusive resource and a relatively steady arrival rate; real systems have many locks, variable service times, and different scheduling policies. Even so, it explains why a small increase in lock hold time can make queues surge when load is already high.

### One Waiter Can Cause Another Waiter

Blocking can form a chain. For example:

```text
Session A: holds lock on row X
    |
    v
Session B: holds lock on row Y, waits for row X
    |
    v
Session C: waits for row Y
```

A is the root blocker in the chain. B is both a waiter of A and potentially a blocker of C because it holds lock Y. If you only look at C, terminating or optimizing C's statement will not solve the root cause. You need to find the root blocker and understand why A has not finished its transaction.

## 5. Causes of Prolonged Transactions

Long transactions usually stem from how the application defines transaction boundaries, slow queries, or waiting on external resources:

### Non-DB Work Inside a Transaction

- HTTP/RPC calls, payments, sending emails, or calling other services.
- Waiting for user confirmation or additional input.
- Reading/writing files, uploading/downloading, or image processing.
- Waiting for a message broker or an asynchronous task.
- Performing heavy CPU computation after acquiring row locks.

If a transaction has already acquired locks before doing these tasks, the locks may be held for the entire wait duration.

### Slow Queries Inside a Transaction

- Missing indexes or poor access path selection.
- Wrong cardinality estimates leading to expensive joins or scans.
- Sort/hash spills to disk.
- Queries returning too many rows or fetching slowly row by row.
- Waiting on I/O, workers, memory grants, or other resources.
- Updating many indexes, triggers, or cascades.

A slow SQL statement prolongs a transaction if it runs inside a transaction holding locks or a snapshot. Query tuning can shorten resource hold times, provided you confirm which statement is actually prolonging the transaction.

### Application Failing to Close Transactions

- Error branches skipping rollback.
- Connections returned to the pool while a transaction is still open.
- Framework opening a transaction at a higher layer than expected.
- Autocommit disabled without commit/rollback on every code path.
- Cursors or streaming results kept open too long.
- Sessions left idle in transaction because an application thread is waiting.

### Overly Broad Transactions

A business operation might bundle multiple steps that do not belong in the same transaction. The more steps included, the longer the duration and the more resources may be held. However, splitting transactions must preserve business invariants; you must not split commits if doing so exposes invalid intermediate states.

## 6. Isolation Levels and Their Impact on Blocking

The isolation level determines how a transaction sees concurrent changes and what type of locking or versioning the DB uses. Higher isolation can improve consistency, but can also increase wait times or version management overhead.

| Isolation/mechanism | General characteristics | Impacts to observe |
|---|---|---|
| Read Uncommitted | Can read uncommitted data on DBMSs that support it | Reduces some read waits but can expose dirty data; not a general solution |
| Read Committed | Each statement reads committed data per DBMS semantics | May use shared locks or MVCC depending on engine |
| Repeatable Read | Preserves read consistency within transaction scope per DBMS | May hold locks longer or retain older snapshots |
| Serializable | Guarantees highest isolation level per DBMS semantics | May incur blocking or serialization failures requiring retries |
| Snapshot/RCSI | Reads data versions rather than blocking writers in many cases | Reduces reader-writer blocking but increases version store/undo overhead and still has write conflicts |

You cannot compare isolation level names across DBMSs as if they behave identically. For instance, PostgreSQL Repeatable Read is based on transaction snapshots and can detect serialization anomalies according to its own rules; InnoDB Repeatable Read uses consistent reads and next-key locking for certain locking operations; SQL Server can enable READ_COMMITTED_SNAPSHOT to use row versioning for Read Committed.

### MVCC Reduces Some Blocking, Not All Contention

MVCC allows readers to read an appropriate row version without necessarily waiting for a writer modifying that row. However:

- Two writers modifying the same row may still have to wait for each other.
- SELECT FOR UPDATE or explicit locking operations can still block other sessions.
- DDL and metadata locks follow their own rules.
- Serializable may abort transactions to preserve correctness.
- Long snapshots can retain old versions for a long time, preventing vacuum/purge cleanup.
- Locks on unique keys, foreign keys, or data ranges can still occur.

Do not lower the isolation level just to reduce the waiter count. First determine which read anomalies the business can tolerate, and only then change isolation.

## 7. Long Transactions in Popular DBMSs

### PostgreSQL

PostgreSQL uses MVCC. Writes and row-locking operations typically hold row locks until the transaction ends. Regular readers can read the previously committed version without waiting on a writer's row lock, though SELECT FOR UPDATE, DDL, advisory locks, and certain other conflicts can still wait.

Long transactions or idle in transaction sessions can hold back an old snapshot. This can prevent VACUUM from reclaiming dead tuples, causing table and index bloat, higher I/O, and degraded plans. Distinguish lock contention from the effects of old xmin/snapshots.

View open transactions and wait events:

```sql
SELECT
    pid,
    usename,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    now() - query_start AS query_age,
    pg_blocking_pids(pid) AS blocking_pids,
    left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

The fields `xact_start`, `state`, and `wait_event` help identify long transactions, idle in transaction sessions, and waiting sessions. `pg_blocking_pids` returns the PIDs blocking the queried session. Inspect both blockers and waiters, not just the session with the longest wait time.

You can check transaction duration and idle state:

```sql
SELECT
    pid,
    state,
    now() - xact_start AS transaction_age,
    now() - state_change AS state_age,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE state LIKE 'idle in transaction%'
ORDER BY xact_start;
```

Permissions to see full queries and sessions of other users depend on monitoring privileges. Be careful with query text because it may contain sensitive data.

### MySQL InnoDB

InnoDB uses row-level locking and MVCC. Write locks are usually held until commit or rollback. Under Repeatable Read, next-key locks/gap locks can lock index ranges to protect query predicates during certain locking reads, UPDATEs, or DELETEs.

Long-open transactions can retain needed undo records and slow down purge. This increases history list length, undo size, and purge work. An uncommitted transaction that is not actively executing SQL can still hold locks and a snapshot.

View open transactions:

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

In MySQL 8.0, Performance Schema provides the `data_locks` and `data_lock_waits` tables to inspect lock/wait relationships. You can use the `sys.innodb_lock_waits` view if installed and granted. `SHOW ENGINE INNODB STATUS` provides additional details on the latest deadlock and InnoDB state.

Not every gap lock is a problem; they may be necessary to preserve isolation semantics. If you see many waiters, check access paths, indexes, isolation level, and which range the predicate is locking before changing configuration.

### SQL Server

SQL Server has a lock manager and many lock modes such as S, U, X, IS, IX, key, page, object, and schema locks. Write locks are typically held until the end of the transaction. Lock escalation can convert many small locks into a coarser-grained lock when conditions are met.

READ_COMMITTED_SNAPSHOT or SNAPSHOT isolation uses row versioning for reads in supported cases, reducing reader-writer blocking. However, writer-writer conflicts, schema locks, lock hints, and certain operations can still wait. Long snapshot transactions can grow the version store; where versions are stored depends on configuration and version.

View waiting requests and blockers:

```sql
SELECT
    r.session_id,
    r.status,
    r.command,
    r.wait_type,
    r.wait_time,
    r.blocking_session_id,
    r.open_transaction_count,
    r.total_elapsed_time,
    DB_NAME(r.database_id) AS database_name
FROM sys.dm_exec_requests AS r
WHERE r.blocking_session_id <> 0
   OR r.open_transaction_count > 0
ORDER BY r.total_elapsed_time DESC;
```

To inspect open transactions per session, you can join `sys.dm_tran_session_transactions`, `sys.dm_tran_active_transactions`, and `sys.dm_exec_sessions`. These DMVs require appropriate permissions. Wait types starting with `LCK_M` are usually related to lock waits, though you must identify the specific resource and blocker.

### Oracle

Oracle uses consistent reads and undo so that readers normally do not block writers and writers normally do not block readers for standard read queries. However, two transactions updating the same row can still wait on a TX enqueue; `SELECT FOR UPDATE` and DDL/metadata locks can also cause waits.

Long transactions retain undo needed for recovery and consistent reads. Long-running queries can encounter "snapshot too old" errors if required undo is overwritten before the query finishes. Distinguish long-running read queries from long-open transactions, and review undo retention alongside concurrent write workloads.

View waiting sessions and blockers:

```sql
SELECT
    sid,
    serial#,
    username,
    status,
    event,
    wait_class,
    seconds_in_wait,
    blocking_session,
    sql_id,
    prev_sql_id
FROM v$session
WHERE blocking_session IS NOT NULL
   OR event LIKE 'enq: TX%'
ORDER BY seconds_in_wait DESC;
```

Access to `V$SESSION` and performance views depends on DBA/catalog privileges. Inspect the root transaction, current SQL, and previous SQL of the blocker to understand why the lock has not been released.

## 8. Reading Blocking Chains and Finding the Root Blocker

A waiting session is not always the root cause. It may be waiting on another session, which in turn is waiting on a third session. You need to reconstruct the blocking chain to find the transaction holding the initial resource.

Process:

1. Find waiters with lock-related wait types/events.
2. Retrieve the session ID/PID of the immediate blocker.
3. Inspect transaction start time, session state, current SQL, and most recent SQL of the blocker.
4. Determine whether the blocker is itself waiting on another resource.
5. Follow the chain until reaching a session that is not blocked but holds locks.
6. Identify the held resource, the statement that acquired the lock, and when the transaction can commit.
7. Assess other waiters also dependent on that blocker.

### Metrics to Examine Together

| Metric | Question |
|---|---|
| Transaction age | How long has the transaction been open? |
| Query age | How long has the current SQL statement been running? |
| Lock wait duration | How long has the session been waiting for a lock? |
| Blocking session count | How many sessions is a single blocker blocking? |
| Wait type/event | Is it waiting on lock, I/O, memory, worker, or another resource? |
| Rows locked/modified | How many rows has the transaction locked or modified? |
| Open transaction count | Does the session have an unfinished transaction? |
| Application name / client | Which service, job, or user did the request come from? |
| SQL fingerprint | Which statements appear most often in the blocking chain? |

A blocker may be idle with a NULL current query, or its current query may no longer reflect the SQL statement that acquired the lock. Therefore, use transaction start time, last query, application traces, and logs to identify the earlier operation.

### Distinguishing Lock Waits from Other Wait Types

- Lock wait: session waiting for a lock held by another transaction.
- I/O wait: session waiting for storage read/write; there is not necessarily a blocker session.
- CPU/run queue: session is ready to run but has not been scheduled onto CPU.
- Memory grant wait: session waiting for execution memory.
- Latch/buffer wait: waiting on internal DB synchronization structures.
- Network/client wait: DB may be waiting for the client to consume or send data.
- Connection pool wait: application has not acquired a connection yet; the DB may not even see that request.

If you mistake an I/O wait for a lock wait, terminating a blocker transaction will not resolve the bottleneck. Classify the wait event before taking action.

## 9. Transaction Duration and Connection Pools

A connection pool limits the number of concurrent connections from an application to the DB. A connection borrowed for the duration of a transaction generally cannot serve other requests until it is returned.

If each request holds a connection for 500 ms and the system receives 100 requests/sec, the average number of borrowed connections can be around 50 by Little's Law. If transaction or connection hold time rises to 1.5 seconds, average demand can rise to around 150 connections.

This can create two distinct queues:

1. Requests waiting for a connection in the application pool.
2. Sessions already inside the DB waiting on locks or other resources.

Both queues can appear at the same time. For example, some connections are held by transactions waiting on locks; the pool runs out of connections; new requests queue up in the application. Operators see API timeouts while the DB only shows a bounded number of waiting sessions.

### Why Increasing Pool Size Can Make Things Worse

If the DB is already saturated on CPU, I/O, or a hot lock, increasing the connection count lets more transactions enter the contention. This can increase waiters and context switching without improving throughput.

Determine:

- Maximum total connections across all application instances.
- Active, idle, and pending acquires in each pool.
- Connection hold time and transaction duration.
- Active, idle in transaction, and blocked DB sessions.
- Actual processing capacity of the DB.

Pool size should be based on DB capacity and required concurrency. Do not set max pool size to a huge number just to eliminate pool waits.

## 10. Measuring Transaction Duration and Waiting Sessions

A useful dashboard should display metrics over time and by application:

### Transaction Metrics

- Transactions started and completed per second.
- Transaction duration p50/p95/p99.
- Number of open transactions and age of the oldest transaction.
- Number of idle in transaction sessions.
- Number of transactions exceeding duration thresholds.
- Rows locked/modified and lock hold time if exposed by the DBMS.

### Blocking Metrics

- Current waiter count and distinct waiters over a time window.
- Total lock wait time per minute.
- Lock wait p95/p99.
- Number of root blockers and sessions blocked by each blocker.
- Deadlock count and lock timeout count.
- Resource types, objects, or keys most frequently contended.

### Application and Pool Metrics

- Connection acquire wait and timeouts.
- Connection hold time.
- Transaction begin-to-commit duration by endpoint/job.
- Time spent waiting on external services inside transactions.
- Number of requests waiting for workers.
- Error rate, retries, and request timeouts.

Do not rely solely on point-in-time waiter counts. A short blocking spike may vanish before the dashboard refreshes. Recording wait durations, occurrence counts, total wait time, and request traces helps reconstruct incidents.

## 11. Practical Example: A Hot Account Row

A debit processing service needs to update account balance and transaction history. Current flow:

1. Begin transaction.
2. SELECT account FOR UPDATE.
3. Call limit-check service over HTTP.
4. Insert transaction record and update balance.
5. Commit.

The limit-check service takes 700 ms on average. The account row lock is held for most of this time. Concurrent requests for the same account have to wait.

### Observed Symptoms

- Multiple sessions waiting for a row lock on the same `account_id`.
- Blocker has a high transaction age while running no SQL for a period.
- Application traces show an HTTP span between `SELECT FOR UPDATE` and `COMMIT`.
- Active pool connections rise, acquire waits increase, and API p95 degrades.

### Redesign Direction

If business rules allow, perform the external service check before acquiring the lock, then start a short transaction to lock the row, re-verify critical conditions, and write the changes. If the check result can become stale, use versioning, reservations, or confirmation mechanisms to prevent race conditions.

Another option is using an intermediate state and outbox/saga for multi-service workflows. In that case, clearly design the PENDING state, confirmation, compensation, and retry handling. Do not simply move the HTTP call outside the transaction if doing so breaks atomicity or allows invalid debits.

After the change, measure again:

- Row lock hold time.
- Waiters on `account_id`.
- Transaction duration p95/p99.
- Connection hold time and pool waits.
- Version conflict or retry rates.
- Balance correctness when two requests arrive concurrently.

The goal is not only to reduce waiting sessions; the system must preserve financial invariants.

## 12. Example of a Multi-Table Blocking Chain

Suppose an order and inventory transfer flow works as follows:

- Session A updates a row in the Inventory table and continues processing.
- Session B updates Order, then needs to update Inventory.
- Session C needs to update Order and must wait for B.

If B holds the Order lock while waiting on Inventory held by A, C can be blocked by B. This forms a blocking chain:

```text
Session A --holds Inventory--> resource
Session B --waits Inventory; holds Order--> Session A
Session C --waits Order--> Session B
```

To reduce risk, flows should acquire locks in a consistent order, such as always locking Inventory before Order if business semantics permit. Transactions should be short and update row sets in a deterministic order. If two operations require locks in opposite orders, deadlocks can occur even when each individual statement executes quickly.

Consistent lock ordering reduces wait cycles but does not eliminate all deadlocks. Handle deadlock errors with bounded retries and re-check business conditions.

## 13. Shortening Transactions While Preserving Correctness

### Narrow Transaction Boundaries

- Begin a transaction only when ready to read/write the data that needs protection.
- Commit immediately after completing the atomic state changes.
- Do not hold transactions open while waiting for users, network calls, or files.
- Close cursors and release connections early when no longer needed.
- Ensure every success and error branch commits or rolls back properly.

### Reduce Statement Execution Time Inside Transactions

- Use indexes that support predicates, joins, and foreign keys.
- Fix inaccurate cardinality estimates and poor execution plans.
- Reduce the number of rows read or updated.
- Avoid updating unchanged columns.
- Split bulk updates/deletes into batches if business logic permits.
- Reduce unnecessary triggers or cascades after evaluating semantics.

### Narrow Lock Scope

- Lock only the rows that actually need to be modified.
- Use sufficiently selective WHERE predicates and appropriate indexes.
- Avoid `SELECT FOR UPDATE` on a broad set if only one row is updated.
- Update multiple rows in a deterministic lock order.
- Avoid range scans that lock too broadly due to missing indexes or unsuitable predicates.
- Consider optimistic concurrency with a version column when conflicts are rare and retries are safe.

### Move Non-DB Work Out of the Lock-Holding Window

If an external service call is needed, execute it before the transaction and then re-verify conditions inside the transaction. If DB and message broker updates must stay synchronized, use a transactional outbox or stateful workflow instead of holding a DB transaction open across network waits.

Not every business flow can be split. List required invariants, permissible intermediate states, and behavior when one step succeeds while another fails.

## 14. Choosing Isolation Levels and Concurrency Controls

If waiters are primarily readers waiting on writers, row versioning or MVCC can reduce blocking in some DBMSs. If waiters are writers waiting on writers for the same rows, changing the isolation level usually does not resolve the data conflict.

Before changing isolation:

1. Identify which anomalies must be prevented: dirty read, non-repeatable read, phantom, or write skew.
2. Identify whether waits come from read locks, write locks, range locks, or serialization conflicts.
3. Evaluate enabling row versioning and its version store/undo overhead.
4. Check whether queries using locking reads or hints override the default behavior.
5. Test under concurrent workloads and verify data correctness.

### Optimistic Concurrency

For low-contention data, read the version and perform a conditional update:

```sql
UPDATE inventory
SET quantity = :new_quantity,
    version = version + 1
WHERE item_id = :item_id
  AND version = :expected_version;
```

If affected rows equal 0, the data changed since it was read; the application must re-read and decide whether to retry or report a conflict. This avoids holding locks during external computations, though it still needs a short transaction for the write and requires defined contention handling.

Optimistic concurrency is unsuitable if every request conflicts on the same row and retry rates become high. In that case, serialize by business key, use a queue, or redesign the data model.

### Pessimistic Locking

`SELECT FOR UPDATE` or lock hints fit when update ownership must be held over a brief step and conflicts are frequent. Acquire locks only when ready to update, keep the transaction short, and lock in a consistent order.

Explicit locking does not increase the throughput of an exclusive resource; it only enforces access order and protects semantics. If locks are held too long, queues can grow larger.

## 15. Batch Transactions and the Limits of Splitting

For bulk update workloads, large transactions can hold locks and log space for a long time. Splitting into batches with commits between chunks reduces resource hold times and creates resume points. However, not all business requirements permit partial commits.

Batching fits when:

- Each group of rows can be processed independently.
- Intermediate states are acceptable or hidden from users.
- Durable checkpoints and safe retries exist.
- Processed row counts can be verified.

Do not split commits if the entire change set must be atomic. When needed, use staging tables, publish states, versioned datasets, or an appropriate two-phase switchover process.

Batch size should be tuned based on transaction duration, lock waits, log throughput, I/O, and online workload p95/p99. Batches that are too small increase commit overhead; batches that are too large still create long transactions.

## 16. Deadlocks, Lock Timeouts, and Retries

Blocking is a wait state; a deadlock is a wait cycle where no transaction can proceed unless at least one is aborted. The DBMS usually detects deadlocks and chooses a victim transaction.

A lock timeout occurs when a session waits past a configured or application limit. It is not necessarily a deadlock and does not automatically mean the blocker is faulty.

When an error occurs:

- Log the error code, transaction, SQL fingerprint, resource, and blocker.
- Roll back the transaction according to driver/DBMS state semantics.
- Retry only explicitly classified transient errors.
- Use bounded retries with exponential backoff and jitter.
- Ensure operations are idempotent or carry an idempotency key.
- Do not retry immediately in an unbounded loop.

If a transaction is aborted due to a deadlock, all changes in the transaction are usually rolled back per DBMS semantics. The application must start a new transaction and re-execute the entire unit of work, not merely resume from the last statement.

## 17. Investigation Workflow for Transaction Contention Incidents

1. **Confirm symptoms.** Record timestamps, endpoint/job, p95/p99, timeouts, request counts, and waiting session counts.
2. **Classify waits.** Determine whether waits are lock waits or I/O, CPU, memory, latch, network, or pool waits.
3. **Find the root blocker.** Reconstruct the blocking chain and identify the session holding the initial resource.
4. **Measure transaction age.** Check start time, session state, current statement, and most recent operation.
5. **Identify the lock/resource.** Table, row, index key, range, metadata, or advisory lock.
6. **Correlate with application traces.** Find network waits, CPU processing, or non-DB operations occurring inside the transaction.
7. **Inspect SQL execution plans.** Check scans, row estimates, locked row counts, indexes, and execution times.
8. **Check isolation and versioning.** Inspect row versioning, snapshots, gap/range locks, lock escalation, or vacuum/undo.
9. **Propose targeted changes.** Shorten transactions, narrow predicates, fix indexes, enforce lock ordering, or adjust concurrency control.
10. **Re-measure the same workload.** Compare transaction duration, waiter count, lock wait time, deadlocks, throughput, and p95/p99.

During an active incident, terminating a blocker can clear the queue, but it can also roll back a large amount of work or trigger application errors. Before intervening, understand what transaction is running, its rollback impact, and approved operational procedures. After resolving the immediate emergency, still find out why the transaction ran long.

## 18. Before-and-After Metrics Example

Suppose an API processes 30 transactions per second. Each transaction updates the same group of accounts and holds locks for an average of 200 ms. When the transaction is shortened to 60 ms by moving an HTTP call outside the lock-holding window and reducing SQL time, average concurrency and lock overlap can drop significantly.

| Metric | Before | After |
|---|---:|---:|
| Transaction throughput | 30/s | 30/s |
| Average transaction duration | 900 ms | 300 ms |
| Estimated concurrent transactions (Little's Law) | 27 | 9 |
| Hot lock hold time | 200 ms | 60 ms |
| Waiter p95 | 480 ms | 70 ms |
| Deadlocks per hour | 12 | 2 |

These numbers are illustrative, not predictive. Reducing transaction duration from 900 ms to 300 ms reduces estimated average concurrent transactions proportionally if throughput remains constant. Actual waiter counts and wait times also depend on lock distribution, bursts, lock hold times, and DB scheduling.

After making changes, verify business logic. If an external service is called before the transaction, data may change between validation and write; use version checks, reservations, or re-validation before commit.

## 19. Design and Operations Checklist

| Question | What to verify |
|---|---|
| Are statement duration and transaction duration distinguished? | Have begin/commit timestamps and corresponding traces |
| Does the transaction wait on network or users after acquiring locks? | Measured non-DB time inside the transaction |
| Are there idle in transaction sessions? | Have dashboard/alerts and application source |
| Which session is the root blocker? | Have blocking chain and specific resource |
| Is the wait a lock or another resource type? | Classified wait event/type |
| How many waiters and what is total lock wait time? | Track both count and duration |
| Do predicates and indexes narrow the lock scope? | Reviewed execution plan and actual row counts |
| Is the isolation level required for invariants? | Analyzed anomalies and semantics |
| Is pool wait being confused with DB lock wait? | Measured the two queues separately |
| Can the transaction be shortened or use optimistic concurrency? | Checked contention and retry behavior |
| Are retries bounded and idempotent? | Have backoff, idempotency keys, and error handling |
| Did the tuning reduce end-to-end impact? | Compared p95/p99, throughput, and correctness |

## 20. Common Mistakes

- **Measuring only SQL statement duration:** ignores time the transaction stays open between statements.
- **Treating every open session as a waiting session:** idle, active, and blocked connections have different meanings.
- **Increasing connection pool size to fix lock waits:** can increase concurrency and contention on the DB.
- **Terminating a blocker without evaluating rollback:** can discard large amounts of work or cause cascading errors.
- **Lowering isolation level by intuition:** can introduce dirty reads, write skew, or inconsistent results.
- **Moving network calls outside transactions without re-verification:** can cause race conditions and violate invariants.
- **Looking only at instantaneous waiter counts:** misses short blocking spikes or waiters that already timed out.
- **Confusing I/O waits with lock waits:** treats the wrong root cause.
- **Failing to monitor idle in transaction:** sessions not running SQL can still hold locks or snapshots.
- **Unbounded retries:** increases load right when the system is already under contention.
- **Optimizing only the blocker while ignoring the workload that produced it:** the incident can recur in the next load wave.

## 21. Decision Principles

Transaction duration determines how long transaction state and many types of locks can persist. As load rises, long transactions increase concurrent transactions according to the average relationship in Little's Law; if multiple transactions need the same exclusive resource, lock queues can grow rapidly as utilization approaches saturation.

Measure transaction duration, lock hold time, waiter count, wait duration, and blocking chains separately. Correlate DB metrics with application traces to uncover network waits or non-DB processing inside transactions. Then shorten transaction boundaries, narrow lock scopes, improve queries, and adjust isolation only when semantics allow.

A good improvement must reduce wait times and end-to-end latency while preserving correctness under concurrent transactions. Fewer waiting sessions is only one signal; throughput, p95/p99, deadlocks, consistency, and workload stability must all be verified.
