# Deadlocks, Access Ordering, and Transaction Retry Costs

## Learning Objectives

After this lesson, you will be able to:

- Distinguish deadlocks from blocking, lock timeouts, and serialization failures.
- Represent lock wait cycles using a wait-for graph and explain why transactions form cycles.
- Design consistent table and row access ordering to reduce deadlock risk.
- Shorten lock hold duration by improving queries, indexes, transaction scope, and batch sizes.
- Detect deadlocks using PostgreSQL, SQL Server, and MySQL tools.
- Design bounded retries with backoff, idempotency, and visibility into retry costs.

## 1. What Is a Deadlock?

A deadlock occurs when two or more transactions hold resources needed by other transactions while simultaneously waiting for a resource held by another transaction. The transactions form a wait cycle so none can proceed unless one is aborted or a wait condition is broken.

Simple example:

- Transaction T1 locks row A, then needs to lock row B.
- Transaction T2 locks row B, then needs to lock row A.
- T1 waits for T2 to release B; T2 waits for T1 to release A.
- Neither can progress on its own.

A deadlock differs from ordinary blocking. Blocking simply means one transaction is waiting for a resource held by another; once the lock-holding transaction commits or rolls back, the waiting transaction can proceed. A deadlock involves a wait cycle and requires the DBMS to break the cycle by choosing a victim transaction, or another timeout/coordination mechanism to intervene.

In the DATABASE_PERFORMANCE module, deadlocks must be treated as an issue of access ordering, lock hold duration, execution plans, and concurrency levels. Retries can help a transaction complete, but blind retrying never fixes the underlying cause of the cycle.

## 2. Wait-For Graphs and Lock Cycles

A wait-for graph models which transaction is waiting on which. Each vertex represents a transaction; a directed edge `T1 -> T2` means T1 is waiting for a resource held by T2.

For the two-row example:

```text
T1 holds lock A, waits for lock B
T2 holds lock B, waits for lock A

       waits for B
   T1 -------------> T2
    ^                 |
    |                 |
    +-----------------+
       waits for A
```

The cycle T1 → T2 → T1 indicates a deadlock. With more transactions, the cycle can span more than two edges and involve multiple tables, index keys, pages, or distinct resource types.

Deadlocks do not happen only when two UPDATEs lock two rows in opposite orders. Contended resources can include:

- Row/key locks or record locks across different rows.
- Page/table locks or locks escalated/converted from weaker to stronger modes.
- Range/gap/next-key locks protecting an index range.
- Metadata/schema locks during certain DDL operations.
- Multiple indexes updated by the same INSERT, UPDATE, or DELETE.
- Internal DBMS synchronization resources.

Lock types, lock scopes, and deadlock detection depend on the DBMS, isolation level, execution plan, and index structure.

## 3. Example: Two Transactions Updating the Same Two Accounts

Consider an accounts table:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(19, 2) NOT NULL
);
```

Two transactions transfer money between accounts 101 and 202. T1 transfers from 101 to 202; T2 transfers in the opposite direction.

```sql
-- Transaction T1
BEGIN;
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 101;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 202;
COMMIT;
```

```sql
-- Transaction T2
BEGIN;
UPDATE accounts
SET balance = balance - 50
WHERE account_id = 202;

UPDATE accounts
SET balance = balance + 50
WHERE account_id = 101;
COMMIT;
```

If T1 locks row 101 first and T2 locks row 202 first, and each then requests the other row, the two transactions can deadlock. This illustrates a possible execution schedule; real-world deadlocks depend on timing, isolation level, engine, and statement implementation.

### Consistent Access Ordering

One preventive measure is requiring all business flows to lock accounts in the same order, such as ascending `account_id`. When transferring between 101 and 202, both T1 and T2 lock 101 first and then 202, regardless of transfer direction.

PostgreSQL example:

```sql
BEGIN;

-- Lock rows in a consistent order
SELECT account_id
FROM accounts
WHERE account_id IN (101, 202)
ORDER BY account_id
FOR UPDATE;

-- Once all required rows are locked, apply updates
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 101;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 202;

COMMIT;
```

This example demonstrates ordered locking in PostgreSQL. In other DBMSs, syntax and lock-order guarantees can differ. An `ORDER BY` in a SELECT is not a universal guarantee that every engine acquires every lock strictly in that order under every execution plan. Verify engine documentation, actual plans, and concurrent tests.

In the application, another option is normalizing and sorting the ID list ascending and locking rows sequentially within the same transaction. That is easy to reason about, though it adds round trips; a set-based lock statement can be used if the DBMS guarantees the required behavior.

Crucially, every code path capable of locking the same resource set must obey the same rule—including background jobs, admin APIs, and batch flows.

## 4. Multi-Table Access Ordering

Deadlocks also occur when two transactions access multiple tables in different orders.

For example:

- Order placement locks `customers`, then locks `inventory`.
- Inventory restock locks `inventory`, then updates `customers`.

If both flows act on the same customer and item simultaneously, they can wait on each other.

Establish an application-wide resource order, for example:

1. Lock customer row.
2. Lock order row.
3. Lock inventory rows in ascending `product_id` order.
4. Write ledger or history table.

The exact order depends on the data model. All write flows must follow the same order; having only one flow comply is not enough.

For tables with multiple child rows, sort locks by the same deterministic criterion. If one transaction updates multiple products, lock ascending by product ID; any other transaction must do the same.

### Watch Out for Indexes and Execution Plans

The order in which rows are accessed by the engine can be affected by execution plans. When adding indexes, updating statistics, or upgrading versions, the optimizer may change scans, join orders, or row retrieval order. An identical-looking query may acquire locks on a different schedule.

Therefore, if safety relies on lock ordering, use explicit engine-supported locking mechanisms and verify with concurrency tests. Never rely on current physical table order or assume an index scan will always traverse rows identically.

## 5. Reducing Deadlocks by Shortening Lock Hold Times

The longer a transaction holds locks, the wider the conflict window. These practices usually help:

- Open a transaction only once required data is prepared.
- Never call HTTP APIs, send emails, wait on users, or run slow tasks while holding locks.
- Read and process data outside the transaction where possible, then open a short transaction to validate and write.
- Keep statement counts and locked row counts as small as necessary.
- Commit or roll back immediately once transaction work completes.
- Avoid transactions spanning multiple interactive steps or message queues.

A bad example is starting a transaction, locking an order, calling a payment service that takes several seconds, and then updating status. While waiting on the external service, other transactions can pile up behind the lock.

A safer design typically calls the external service first under an appropriate protocol, then opens a short transaction to validate current state and persist results. If external events and database updates must stay consistent, consider a transactional outbox or saga workflow instead of holding DB locks across network calls.

## 6. How Indexes and Query Width Affect Contention

Appropriate indexes help the engine locate target rows with fewer reads. When a query lacks a suitable index, the engine may scan many rows or pages before finding the rows to update. Depending on isolation level and engine, scanning or predicate evaluation can hold locks longer or lock wider ranges.

For instance, if an update filters by `customer_id` without an index on that column, the DBMS may read many rows to find matching orders. A suitable index can cut search work and transaction duration.

However, adding indexes also forces INSERT/UPDATE/DELETE operations to maintain additional structures. Too many indexes can increase write amplification, page contention, and write latency. Measure both read gains and write costs.

Points to inspect:

- Do predicates use indexed columns?
- Do parameter data types match column types?
- Are implicit conversions or functions on columns preventing index access?
- Does the execution plan scan too many rows before updating?
- Are too many indexes on the same table forcing every write to update many pages?
- Does the index distribute writes or concentrate hotspots on a trailing page?

## 7. Isolation Levels, Range Locks, and Deadlocks

Isolation levels affect lock types, lock durations, version reads, and conflict likelihood.

- **Read Committed:** generally holds read locks briefly or uses MVCC depending on engine; writes still require appropriate locks.
- **Repeatable Read:** ensures previously read rows stay consistent per engine implementation; may hold locks longer or retain snapshots.
- **Serializable:** provides higher isolation, possibly using range/predicate locks or serialization conflict detection; may raise blocking or retryable errors.
- **Snapshot/MVCC modes:** reduce some read-write conflicts via row versioning, but do not eliminate conflicts among concurrent writers touching the same data.

Do not raise the isolation level to fix deadlocks without identifying the cause. Higher isolation can add locks or serialization failures. Conversely, blindly lowering isolation can corrupt business logic via dirty reads, non-repeatable reads, or phantoms depending on the engine.

### Range Locks and Phantom Protection

A transaction checking `WHERE quantity > 0` before updating may need to protect not just existing rows, but also the key range where new rows could appear, depending on isolation and engine. Range locks, gap locks, or predicate locks can make two transactions conflict even when they do not modify the same existing row.

For example, MySQL InnoDB at certain isolation levels can use next-key locks to lock records and index gaps. SQL Server under SERIALIZABLE can use key-range locks. PostgreSQL SERIALIZABLE uses Serializable Snapshot Isolation and may abort a transaction on serialization conflicts rather than locking every range the same way.

Thus, when investigating deadlocks, record the isolation level, used index, predicate, and actual lock types—not just the SQL text.

## 8. Avoiding Lock Conversions and Contended Updates

A deadlock-prone pattern occurs when multiple transactions read the same row with shared locks and then both try to upgrade to exclusive locks for an update. Each transaction holds a shared lock the other needs to convert, forming a wait cycle.

For flows guaranteed to update, use an update lock or write lock upfront using DBMS-specific syntax, rather than reading for a long time and upgrading later. SQL Server provides the `UPDLOCK` hint in certain cases; PostgreSQL has `SELECT ... FOR UPDATE`; MySQL InnoDB has `FOR UPDATE` locking reads.

Do not sprinkle lock hints or stronger locks indiscriminately. Early locking can prevent one deadlock pattern while increasing blocking and hurting concurrency. Apply it only to identified paths and re-measure.

### Use Atomic Updates When Suitable

Instead of reading a balance into the application, computing, and writing back, use a conditional UPDATE:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = ?
  AND quantity >= 1;
```

The application checks affected rows: 1 means deducted successfully; 0 means missing item or insufficient stock. Distinguish those two cases if business rules require it.

An atomic statement shortens the read-modify-write chain and prevents application-computed lost updates. It does not eliminate all deadlocks if multiple resources are touched or other transactions lock in different orders.

## 9. Deadlocks, Lock Timeouts, and Serialization Failures

These three error categories generally require different handling:

| Phenomenon | Meaning | Remediation direction |
| --- | --- | --- |
| Deadlock | Lock wait cycle exists; engine picks a victim transaction or breaks the cycle | Retry the entire transaction if classified transient; also fix lock ordering or hold durations |
| Lock timeout | An operation waited for a lock beyond the configured limit | Investigate blockers and wait times; controlled retry if appropriate, never assume it is a deadlock |
| Serialization failure | Transaction could not complete while preserving the requested isolation level | Re-run the entire transaction with re-read data/conditions |

Timeouts can happen without any cycle. For example, a long report holds a lock and an update times out waiting; once the report ends, subsequent updates succeed without cycle breaking.

Serialization failures can also occur in MVCC engines without any wait-for cycle. Do not lump all database errors into one identical retry handler.

## 10. How DBMSs Detect and Handle Deadlocks

### PostgreSQL

PostgreSQL tracks lock waits and runs deadlock detection after a delay controlled by `deadlock_timeout`. When a cycle is detected, one transaction is aborted with SQLSTATE `40P01` (`deadlock_detected`). The application must roll back/reset transaction state per driver semantics before retrying.

Investigation tools:

- `pg_stat_activity` for sessions, states, and running statements.
- `pg_blocking_pids(pid)` to find sessions blocking a backend.
- `pg_locks` to inspect held and waiting locks.
- Server logs for deadlock messages and process/statement details.
- `log_lock_waits` combined with `deadlock_timeout` to log prolonged lock waits; consider log volume when enabling.

Example viewing waiting sessions and blockers:

```sql
SELECT
    pid,
    wait_event_type,
    wait_event,
    state,
    query,
    pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE wait_event_type = 'Lock';
```

Querying requires privileges to inspect corresponding session details. A point-in-time snapshot captures only the current instant; already-resolved deadlocks require checking logs.

### SQL Server

SQL Server runs a deadlock monitor to detect deadlocks and choose a victim based on internal criteria and `DEADLOCK_PRIORITY`. The victim transaction typically receives error 1205 and is rolled back.

Observation tools:

- Extended Events with the `xml_deadlock_report` event.
- The default `system_health` session usually captures deadlock graphs, subject to configuration and retention.
- Actual execution plans, Query Store, and lock/wait DMVs to correlate statements with workloads.
- Deadlock graphs to inspect processes, resources, lock modes, and owner/waiter relationships.

Do not simply raise `DEADLOCK_PRIORITY` for an application without understanding the impact. Changing priority only biases victim selection; it never eliminates the lock cycle.

### MySQL InnoDB

InnoDB detects deadlocks and typically rolls back a chosen victim transaction. The common deadlock error code is 1213 (`ER_LOCK_DEADLOCK`). Lock wait timeout commonly raises error 1205 (`ER_LOCK_WAIT_TIMEOUT`), with rollback scope depending on configuration, version, and statement/transaction boundaries.

Investigation tools:

- `SHOW ENGINE INNODB STATUS` to inspect the LATEST DETECTED DEADLOCK section.
- Performance Schema `data_locks` and `data_lock_waits` on supported versions.
- InnoDB monitor or deadlock logging if continuous capture is needed.
- Execution plans and indexes to understand record/range access ordering.

Example viewing the latest deadlock state:

```sql
SHOW ENGINE INNODB STATUS\G
```

The deadlock report typically lists the transactions, statements, indexes, record locks, and rolled-back transaction. Because it holds only the latest snapshot, capture it promptly or enable persistent deadlock logging so events are not lost.

## 11. Reading Deadlock Graphs to Find the Root Cause

When reviewing a deadlock report, do not stop at SQL statement names. Reconstruct the event sequence:

1. Which transaction holds which resource?
2. Which transaction is waiting on which resource?
3. Which table, index, key, or range does the resource belong to?
4. Which statement acquired the earlier lock?
5. Are the transactions accessing the same tables/rows in different orders?
6. Are wide scans, range locks, triggers, or cascades widening lock scope?
7. Did a transaction perform network calls, application work, or long waits while holding locks?

For example, a deadlock graph might show T1 holding index key K1 on `orders` and waiting for K2, while T2 holds K2 and waits for K1. That points to two transactions updating the same two orders in reverse order.

If the resource is a range or page, inspect isolation levels and index access paths. If a transaction fires triggers or updates secondary tables, include those indirect operations in the access-order diagram.

## 12. Transaction Retries: Re-Running the Exact Unit of Work

When the engine aborts a transaction due to a deadlock, the application generally must re-execute the entire transactional unit of work from the start. Re-running only the last statement is wrong because prior statements were rolled back or the transaction is no longer viable.

Basic retry workflow:

1. Recognize the exact transient error code of the DBMS.
2. Roll back the transaction or close/reset the connection as required by the driver.
3. Wait briefly using backoff and jitter.
4. Start a fresh transaction.
5. Re-read current data and conditions.
6. Re-execute the entire business operation from the beginning.
7. Commit; if another transient error occurs, increase delay and retry within bounds.

Never retry constraint violations, syntax errors, invalid data, or business validation failures because they will not resolve upon re-execution.

### Backoff and Jitter

Exponential backoff increases wait time after each failure, e.g., 50 ms, 100 ms, 200 ms. Jitter adds randomness so clients do not retry simultaneously and trigger a synchronized load spike.

Illustrative example:

```text
attempt 1: delay = random(0, 50 ms)
attempt 2: delay = random(0, 100 ms)
attempt 3: delay = random(0, 200 ms)
attempt 4: stop and return error
```

Actual values should reflect target latency, request timeouts, and load levels. Always enforce max retry count, max total retry time, and an overall request deadline.

### Never Retry Infinitely

Retries add work when the system is already overloaded. If every request retries simultaneously, useful throughput drops and deadlocks can repeat even more frequently. Use retry budgets, backoff, jitter, and circuit breakers or concurrency limits where appropriate.

Retries are only a recovery mechanism for transient conflicts. If the same transaction pair always locks in opposite order, deadlocks can keep recurring on every retry. Fix the access order or transaction design.

## 13. Idempotency and External Side Effects

Safe retries require operations that can execute again without producing duplicate side effects.

For example, this statement:

```sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = ?;
```

can be idempotent if the business rule simply sets status to PAID and state transitions are guarded.

Conversely:

```sql
UPDATE accounts
SET balance = balance + 100
WHERE account_id = ?;
```

is not idempotent: running twice adds 200. If the client loses connection and cannot tell whether the prior commit succeeded, retrying risks double-crediting.

### Using Idempotency Keys

For transaction-creating operations, applications can pass a unique idempotency key and persist it inside the same transaction as the business update. A unique constraint prevents the same request from being applied twice.

High-level example:

```sql
CREATE TABLE processed_requests (
    idempotency_key VARCHAR(100) PRIMARY KEY,
    result_reference BIGINT,
    created_at TIMESTAMP NOT NULL
);
```

The transaction checks or inserts the key, performs the business update, and saves the result atomically. Implementation must handle two concurrent requests carrying the same key and define how to return the stored result.

### Never Send Emails or Call External Services Before Commit

If a transaction updates the database and sends an email before committing, the transaction may roll back after the email has already been sent. If the email is sent after commit and the process crashes beforehand, the email may be lost.

A transactional outbox solves this by writing the outbound event to an outbox table in the same transaction as the business update. A separate worker polls the outbox and dispatches events; consumers must be idempotent since delivery may be retried.

Never hold database locks while waiting on external services. Move side effects to post-commit steps or controlled compensating workflows.

## 14. The Cost of Retrying Transactions

Retries cost far more than re-running a single SQL statement. Each attempt can consume:

- CPU to re-parse, re-plan, or re-execute.
- I/O to re-read data and update indexes.
- Log/WAL volume for work performed before the transaction rolled back, depending on engine.
- Lock wait time and connection pool resources.
- Network bandwidth and request latency.
- Application overhead to rebuild transaction context and re-evaluate conditions.

Rollback does not make prior work free. The engine still must undo transaction state and process log/undo/version structures per its design.

### Retry Amplification

If a request normally runs once, but under high load takes 3 attempts, database execution volume can triple during that window. Extra load breeds more conflicts, conflicts trigger more retries, and retries add more load. This is retry amplification.

Track:

- Percentage of transactions retried out of total transactions.
- Average and percentile retry counts.
- Total duration from first attempt to completion.
- CPU, I/O, lock waits, and connection usage attributable to retries.
- Rate of requests ultimately failing after exhausting the retry budget.

Bound retries to the business SLA deadline. If a request has a 500 ms SLA, you cannot retry repeatedly with backoffs exceeding remaining time.

## 15. Retries in Java/JDBC

The following example illustrates transaction-level retry structure. `isRetryableDeadlock` must be implemented using the actual SQLState/vendor codes of your DBMS and driver.

```java
int maxAttempts = 4;

for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            transferWithinTransaction(connection, fromId, toId, amount);
            connection.commit();
            return;
        } catch (SQLException e) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                e.addSuppressed(rollbackError);
            }

            if (!isRetryableDeadlock(e) || attempt == maxAttempts) {
                throw e;
            }
        }
    }

    sleepWithExponentialBackoffAndJitter(attempt);
}
```

This snippet is an illustrative skeleton. Production code needs deadlines, interruption handling, driver-specific error classification, total duration caps, metrics, and handling ambiguous commit outcomes when connections drop. Never retry on a connection left in an errored transaction state.

With Spring or other transaction frameworks, retries must wrap outside the transaction boundary so each attempt opens a brand-new transaction. If retry runs inside an already rollback-only transaction, the next attempt will fail immediately or run in an invalid state.

### Error Classification by DBMS

| DBMS | Common deadlock error | Other errors to distinguish |
| --- | --- | --- |
| PostgreSQL | SQLSTATE `40P01` | `40001` serialization failure; lock timeouts may carry a distinct SQLSTATE depending on config |
| SQL Server | Error 1205 | Lock timeout is typically 1222; snapshot/update conflicts may carry different codes |
| MySQL InnoDB | Error 1213 | Lock wait timeout is typically 1205 |

These are common codes, not an exhaustive list. Verify SQLStates, vendor codes, and transaction states for your exact driver and DBMS version.

## 16. Batches and Deadlocks

Updating many rows in a batch reduces round trips, but causes the transaction to hold more locks simultaneously. If multiple workers run batches over overlapping data in different orders, deadlock probability rises.

Mitigations:

- Sort keys in a consistent order before updating.
- Size batches modestly to bound duration and concurrently held locks.
- Avoid batches spanning unrelated data regions.
- Use `SKIP LOCKED` or work partitioning where suitable to keep multiple workers off the same rows.
- Persist checkpoints if committing per batch and business rules allow partial progress.
- Limit concurrent workers when resources or hotspots saturate.

Smaller batches do not guarantee zero deadlocks; they only reduce lock hold times and simultaneous lock counts. If access orders remain reversed, deadlocks can still happen.

## 17. Optimistic Concurrency and Avoiding Long Locks

For low-contention data, optimistic concurrency control can outperform holding locks from read to write. A version or timestamp column confirms the record has not changed since it was read.

Example:

```sql
UPDATE documents
SET body = ?,
    version = version + 1
WHERE document_id = ?
  AND version = ?;
```

If affected rows equal 0, another transaction updated the record or the version no longer matches. The application must re-read, reconcile changes, or return a conflict to the user.

Optimistic concurrency shortens lock holds in some flows, yet can cause heavy retry churn under high contention. It does not replace transactions and does not fit every business rule.

## 18. Controlled Deadlock Testing

To reproduce deadlocks, create two independent sessions and coordinate execution timing. Never run lock-inducing experiments on production data.

Illustrative scenario:

1. Session A starts a transaction and updates row 101.
2. Session B starts a transaction and updates row 202.
3. Session A attempts to update row 202 and blocks.
4. Session B attempts to update row 101, closing the cycle.
5. Observe the engine pick a victim and the surviving transaction proceed once locks release.

Next, update both flows to lock rows in the same order, rerun across concurrency levels, and confirm deadlocks drop.

Benchmarks should capture:

- Deadlocks per 1,000 or 1 million transactions.
- Percentage of transactions rolled back and retried.
- Mean and p95/p99 retry counts.
- Successful transaction throughput.
- p50/p95/p99 latency including retry delays.
- Lock wait time, CPU, I/O, and log bytes.
- Final failure rate after exhausting the retry budget.

Measuring only fewer deadlocks is not enough. A change might cut deadlocks while slowing every transaction down through overly early locking or excessive serialization.

## 19. Investigation and Remediation Workflow

1. **Gather evidence.** Collect deadlock graphs/logs, timestamps, transaction IDs, statements, resources, and lock modes.
2. **Identify the cycle.** Construct the wait-for graph to see which transaction holds and waits for which resource.
3. **Correlate workloads.** Locate business flows, batches, triggers, cascades, or background jobs executing concurrently.
4. **Read execution plans.** Inspect scans, index lookups, join orders, actual row counts, and lock scopes.
5. **Determine access order.** Compare table, lock, and index traversal order across transactions.
6. **Shorten transactions.** Remove non-DB waits and reduce statement and locked-row counts.
7. **Fix access paths.** Add or adjust indexes when evidence shows overly wide scans; verify write impact.
8. **Standardize lock ordering.** Enforce consistent table and key lock order across all flows.
9. **Design safe retries.** Retry full transactions only for transient errors, with backoff, jitter, deadlines, and idempotency.
10. **Re-benchmark.** Compare deadlock rate, throughput, latency, lock waits, and resources at identical concurrency.
11. **Monitor post-deployment.** Confirm errors stay low and did not simply shift into timeouts or prolonged queueing.

## 20. Common Mistakes

- **Treating every lock wait as a deadlock.** Ordinary blocking resolves on its own when the lock holder commits or rolls back.
- **Only raising lock timeouts.** Longer timeouts just make requests wait longer without breaking deadlock cycles.
- **Retrying only the failed statement.** The transaction may already be rolled back or unusable; re-run the entire unit of work.
- **Infinite retries.** Increases load and amplifies contention when the system is already overloaded.
- **Retrying data/constraint errors.** Constraint violations and business logic errors will not heal upon retry.
- **Omitting idempotency.** Re-executed requests can double-credit balances, duplicate orders, or emit duplicate events.
- **Standardizing order in only one API.** Background jobs or other flows can still lock in reverse order.
- **Relying on accidental physical order or plans.** Optimizers change plans when stats or indexes change.
- **Raising isolation level to cure deadlocks.** Can add blocking, range locks, or serialization failures.
- **Adding indexes without measuring.** Indexes cut scans but increase write overhead and page contention.
- **Holding transactions during external calls.** Network waits widen the lock-holding window.
- **Tracking only deadlock count.** Account for retry amplification, p95/p99 latency, and committed throughput.

## 21. Pre-Deployment Checklist

- [ ] Distinguished deadlocks, blocking, lock timeouts, and serialization failures.
- [ ] Obtained deadlock graphs/logs or evidence of resources and lock modes.
- [ ] Identified the wait-for cycle and participating transactions.
- [ ] Enforced consistent lock ordering across every flow touching the same resources.
- [ ] Eliminated network calls and user waits while transactions hold locks.
- [ ] Verified execution plans and indexes do not cause unnecessarily wide scans.
- [ ] Verified isolation level matches consistency requirements.
- [ ] Measured batch sizes and concurrency on representative workloads.
- [ ] Scoped retries strictly to classified transient errors.
- [ ] Configured bounded retries, backoff, jitter, and deadlines.
- [ ] Re-executed the entire transaction inside a fresh transaction.
- [ ] Added idempotency keys or duplicate-side-effect guards.
- [ ] Handled emails, messages, and external side effects post-commit or via an outbox.
- [ ] Measured deadlock rate, retry counts, throughput, p95/p99, lock waits, and log/I/O.
- [ ] Set alerts for retry amplification or final failures exceeding thresholds.

## Conclusion

Deadlocks arise when transactions form a resource wait cycle; they differ from simple blocking and lock timeouts. Effective prevention starts with consistent table and row access ordering, short transactions, proper access paths, and tight lock scopes. When deadlocks still occur, applications must detect the exact error, roll back, and re-run the full transaction in a fresh transaction using clear backoff, jitter, and retry bounds. Retries must remain safe through idempotency and controlled side effects, while teams monitor retry costs, lock waits, throughput, and p95/p99 latency so recovery mechanisms never become load amplifiers.
