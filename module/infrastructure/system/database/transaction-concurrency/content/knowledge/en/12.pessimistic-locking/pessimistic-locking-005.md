# Lock Waits, NOWAIT, and Lock Timeouts

When multiple transactions access the same resource simultaneously, the database management system must decide which transaction gets the lock first. If one transaction holds a conflicting lock, the next transaction usually enters a **lock wait**. Waiting is normal behavior in concurrency control, but if wait times grow too long, the application can respond slowly, hold onto resources while waiting, and suffer degraded throughput.

There are three common policies when an operation requests a lock that is currently blocked:

- **Default waiting:** keep waiting until the lock is granted, the transaction is aborted, a deadlock is detected, or another limit terminates the request.
- **NOWAIT:** if the lock cannot be granted immediately, return an error right away instead of queuing up to wait.
- **Lock timeout:** wait only for a configured duration; if the time limit expires before the lock is granted, the operation receives a timeout error.

These policies let the application choose a response appropriate for the business workflow: wait to complete, retry later, report that the resource is busy, or move on to process another task.

## 1. Why Do Transactions Have to Wait for Locks?

Suppose T1 is updating the account row with `id = 10` and holds an exclusive lock (`X`). T2 also wants to update the same row, so it must request an `X` lock. Two `X` locks on the same resource are incompatible, so T2 must wait for T1 to finish or release the lock.

```text
Time          Transaction T1                   Transaction T2
----------------------------------------------------------------
1             BEGIN
2             UPDATE account(10), holds X
3                                               BEGIN
4                                               UPDATE account(10), requests X
5                                               Waits for T1
6             COMMIT, releases X
7                                               Granted X
8                                               UPDATE proceeds, COMMIT
```

T2 is not necessarily encountering an error. It simply cannot proceed yet because another transaction holds a conflicting lock. Once T1 commits or rolls back and the lock is released, the DBMS can grant the lock to T2.

The lock causing the wait can exist at many scopes: row, page, table, index key, key range, or metadata resource. Which resource is blocked depends on the statement, indexes, isolation level, and DBMS. A statement that appears to update just a single row may still need additional locks to maintain indexes, foreign key constraints, or internal structures.

## 2. Default Lock Waiting

If a statement does not specify another policy, the DBMS typically applies its default waiting policy. The statement can proceed once the conflicting lock is released.

Illustrative example with two SQL sessions:

```sql
-- Session T1
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE id = 10;

-- T1 has not committed yet, so it still holds the required lock.
```

```sql
-- Session T2
BEGIN;

UPDATE account
SET balance = balance + 100
WHERE id = 10;

-- The UPDATE may wait for T1 to release the lock.
```

When T1 runs `COMMIT` or `ROLLBACK`, T2 can proceed. If T1 keeps the transaction open for too long, T2 and other transactions needing related resources can accumulate wait time.

Default waiting fits when operations should finish and contention durations are normally brief. However, never let a transaction hold locks while waiting on users, making HTTP calls, or performing lengthy work outside the database.

## 3. NOWAIT: Rejecting Waiting Immediately

`NOWAIT` instructs the DBMS to try acquiring the lock right away. If the lock is held by another transaction in a conflicting way, the statement returns an error instead of waiting.

For example, a task wants to claim processing rights for an order right now. If the order is already locked by another transaction, the application can report "currently being processed" or place the request into an application-level queue.

In PostgreSQL:

```sql
BEGIN;

SELECT id, status
FROM orders
WHERE id = 5001
FOR UPDATE NOWAIT;

-- If the row has a conflicting lock, the statement errors immediately.
-- If the lock is acquired, the transaction can process the order.

COMMIT;
```

In Oracle Database, locking reads can use the same policy:

```sql
SELECT id, status
FROM orders
WHERE id = 5001
FOR UPDATE NOWAIT;
```

In MySQL InnoDB (versions supporting this syntax):

```sql
START TRANSACTION;

SELECT id, status
FROM orders
WHERE id = 5001
FOR UPDATE NOWAIT;

COMMIT;
```

These examples use very similar syntax, but detailed post-error behavior depends on the DBMS. In PostgreSQL, a statement error normally puts the transaction into an aborted state; the application must roll back the transaction or roll back to a savepoint before continuing. In MySQL InnoDB, a `NOWAIT` error fails the statement; the application must still handle the transaction according to business flow and inspect state after the error.

### When Is NOWAIT Useful?

- An API that needs to respond fast if a resource is busy.
- An administrative action that should not queue behind a record currently being processed.
- A worker that can try picking another job when one record is already locked by another worker.
- An application that wants to control its own retry policy rather than holding a connection and transaction open while waiting.

`NOWAIT` does not mean "skip locked rows and grab another row." It means the lock request fails immediately upon conflict. If the goal is to fetch unlocked rows from a result set, see `SKIP LOCKED` in a later section.

## 4. Lock Timeouts

A lock timeout allows a transaction to wait for a bounded duration. If the lock has not been granted when time expires, the DBMS returns a timeout error.

For example, a business request tolerates waiting at most two seconds to acquire a lock. If another transaction still holds the lock after that interval, the application can return a transient error, retry after a backoff, or ask the user to try again.

```text
T2 requests lock at time 0
       |
       +---- lock released before deadline ----> proceed
       |
       +---- deadline expires, still blocked --> lock timeout
```

A lock timeout differs from a statement execution timeout:

- **Lock timeout** limits the wait time for acquiring a specific lock or a single lock-wait event, depending on the DBMS.
- **Statement/query timeout** limits the total execution time of the entire statement. A statement can time out due to a slow query, I/O, CPU, or waiting on other resources even without a long lock wait.
- **Request deadline** is the total time budget the application allocates for a request. It may include connection acquisition, pool wait, multiple SQL statements, lock waits, and application processing.

A single statement can experience multiple lock waits. Consequently, a per-wait timeout setting does not necessarily guarantee that the total statement or request time stays within that same bound. Applications should align database, JDBC/driver, connection pool, and HTTP request timeouts under a unified time budget.

## 5. Configuring Timeouts in Popular DBMSs

Timeout syntax and units differ across products. Do not copy a configuration command verbatim from one DBMS to another.

### PostgreSQL: `lock_timeout`

PostgreSQL provides the `lock_timeout` parameter, specifying how long a statement may wait to acquire a lock. Its scope can be limited to a single transaction using `SET LOCAL`:

```sql
BEGIN;

SET LOCAL lock_timeout = '2s';

SELECT id, status
FROM orders
WHERE id = 5001
FOR UPDATE;

COMMIT;
```

If waiting for a lock exceeds the limit, PostgreSQL raises a lock timeout error. The error puts the current transaction in a state requiring rollback; `SET LOCAL` also takes effect only within the current transaction. A value of `lock_timeout = 0` disables the lock wait limit—meaning unlimited wait with respect to this parameter; it is not equivalent to `NOWAIT`.

If you want zero waiting for a specific locking read, you can use `NOWAIT` directly in the statement:

```sql
SELECT id, status
FROM orders
WHERE id = 5001
FOR UPDATE NOWAIT;
```

### Oracle Database: `NOWAIT` and `WAIT n`

Oracle supports specifying wait time directly inside locking reads:

```sql
-- Do not wait if the lock cannot be acquired immediately
SELECT id, status
FROM orders
WHERE id = 5001
FOR UPDATE NOWAIT;

-- Wait at most 3 seconds
SELECT id, status
FROM orders
WHERE id = 5001
FOR UPDATE WAIT 3;
```

`WAIT 3` specifies seconds in Oracle syntax. If time runs out and the lock is still unavailable, the statement returns an error. This is Oracle-specific syntax.

### MySQL InnoDB: `innodb_lock_wait_timeout`

InnoDB provides the `innodb_lock_wait_timeout` variable to configure row lock wait duration. It can be set per session:

```sql
SET SESSION innodb_lock_wait_timeout = 3;

START TRANSACTION;

UPDATE orders
SET status = 'PROCESSING'
WHERE id = 5001;

COMMIT;
```

This variable uses seconds and applies to InnoDB row lock waits. It is not a universal timeout for every lock type; for example, metadata lock waits have a separate setting such as `lock_wait_timeout`. MySQL InnoDB also supports `NOWAIT` in locking reads on supported versions.

When InnoDB hits a lock wait timeout, by default usually only the current statement is rolled back; the `innodb_rollback_on_timeout` setting can change transaction rollback behavior. Locks previously acquired by the transaction may still be held if the transaction remains open. The application must explicitly roll back the transaction when it cannot continue the business flow consistently.

### SQL Server: `SET LOCK_TIMEOUT`

SQL Server uses `SET LOCK_TIMEOUT` in milliseconds:

```sql
-- Wait for locks at most 2 seconds in the current session
SET LOCK_TIMEOUT 2000;

BEGIN TRANSACTION;

UPDATE dbo.Orders
SET Status = 'PROCESSING'
WHERE Id = 5001;

COMMIT TRANSACTION;
```

Common values:

| Value | Meaning |
|---:|---|
| `-1` | Wait indefinitely (common default value) |
| `0` | Do not wait; return an error immediately if the lock is unavailable |
| Positive integer | Maximum milliseconds to wait for a lock |

`SET LOCK_TIMEOUT` is session-scoped and stays in effect until the session changes it. When using a connection pool, reset session settings appropriately to avoid affecting the next request reusing the connection.

## 6. How Do NOWAIT, Timeout, and Deadlock Differ?

All three situations can prevent a statement from completing, but their causes and handling differ.

| Situation | Trigger condition | Behavior | Common handling |
|---|---|---|---|
| Normal lock wait | Conflicting lock exists that may be released | Statement continues waiting | Keep transactions short, monitor wait times |
| NOWAIT | Lock cannot be granted immediately | Returns error immediately | Report busy, try other work, or retry with backoff |
| Lock timeout | Waited past configured limit | Returns timeout error | Appropriate rollback, bounded retry, or transient error |
| Deadlock | Transactions form a mutual wait cycle | DBMS chooses a victim transaction and aborts/rolls back per product | Retry the entire victim transaction |

A deadlock is not merely "waiting too long." Example:

```text
T1 holds lock A, waits for lock B
T2 holds lock B, waits for lock A

T1 cannot continue unless T2 releases B.
T2 cannot continue unless T1 releases A.
       => forms a wait cycle (deadlock)
```

The DBMS can detect cycles in the wait-for graph and pick one transaction as the victim. This can occur before the lock timeout expires. Conversely, a transaction waiting on a single lock for a long time without forming a cycle can end with a lock timeout rather than a deadlock.

Do not use a large timeout to "fix" deadlocks. Review lock acquisition order, shorten lock hold times, and implement retry handling for deadlock errors.

## 7. `SKIP LOCKED`: Skipping Currently Locked Rows

`SKIP LOCKED` solves a different need than `NOWAIT`. When a query selects multiple rows for processing, the DBMS can skip rows currently holding conflicting locks and return the remaining rows that can be locked.

This pattern is useful for job queue tables. Multiple workers can claim different jobs simultaneously without waiting behind one another on a row being handled by another worker.

PostgreSQL example:

```sql
BEGIN;

SELECT id, payload
FROM job_queue
WHERE status = 'READY'
ORDER BY created_at
LIMIT 10
FOR UPDATE SKIP LOCKED;

-- Mark the claimed jobs as processing within the same transaction.

COMMIT;
```

In MySQL InnoDB, `FOR UPDATE SKIP LOCKED` locking read syntax is also supported in appropriate versions. Check the documentation for the version in use.

Key points to remember:

- `NOWAIT` causes the entire lock request to fail upon encountering a conflict.
- `SKIP LOCKED` skips locked rows and continues looking for other rows.
- A `SKIP LOCKED` result is not a complete snapshot of all matching rows. It fits worker queues, not reports needing full data reads or business invariant checks.
- A row locked for a long time may repeatedly be skipped and delayed in processing. Queue systems need monitoring, lease/recovery mechanisms, or stuck-job detection.

## 8. Designing Timeouts for Applications

A useful timeout must align with the business workflow's responsiveness targets and resilience. Setting it too short creates unnecessary errors and retries; setting it too long holds connections and transactions open when the application no longer has enough time to respond to the user.

Practical guidelines:

1. **Derive time budget from the request:** if an API only has a short window to respond, the lock timeout must be smaller than the remaining budget after connection setup and processing.
2. **Keep transactions short:** avoid HTTP calls, waiting for input, or long computations while holding locks.
3. **Classify errors:** distinguish lock timeouts, `NOWAIT` conflicts, deadlocks, statement timeouts, and connection failures. Each has a different recovery strategy.
4. **Retry the entire transaction:** when an error aborts the transaction or invalidates the snapshot, start a new transaction and re-read data. Do not rerun only the final `UPDATE` if the prior decision rested on stale data.
5. **Use backoff and retry limits:** prevent many concurrent requests from retrying simultaneously and piling load onto an already busy resource.
6. **Do not retry unconditionally:** if the business flow cannot be safely auto-retried, return an appropriate error or ask the user to re-confirm.
7. **Monitor wait times:** log lock type, statement, wait duration, and long-holding transactions; avoid logging sensitive data.
8. **Check session state with connection pools:** session-scoped settings like `SET LOCK_TIMEOUT` or MySQL session variables can persist when connections are reused from a pool.

Example application-level retry policy:

```text
Attempt transaction
    |
    +-- Success -----------------------> return result
    |
    +-- NOWAIT / lock timeout / deadlock
           |
           +-- Retryable error and budget remaining?
                  |
                  +-- Yes --> rollback, brief backoff, rerun entire transaction
                  |
                  +-- No  --> return transient error or busy status
```

Backoff intervals can use exponential backoff with jitter to reduce simultaneous retries across requests. Bound total elapsed time and attempt counts so retries never turn into an infinite loop.

## 9. Choosing a Policy by Business Need

| Need | Commonly suitable policy | Reason |
|---|---|---|
| Update must complete, brief contention | Default wait with sensible timeout | Lets the prior transaction finish and then proceeds |
| API must respond immediately if record is busy | NOWAIT | Avoids tying up requests and connections while waiting |
| Task can wait briefly to complete | Lock timeout | Balances waiting against bounding latency |
| Workers pulling tasks from a queue | SKIP LOCKED | Multiple workers claim distinct rows |
| Protecting business invariants | Appropriate locking/serialization with retries | Must not skip locked rows if doing so invalidates the decision |

No single timeout value fits every statement. Limits should be grounded in SLAs, normal transaction duration, database latency, contention levels, and request time budgets. Measure real metrics before tuning.

## 10. Key Takeaways

- Lock waits occur when a lock request conflicts with a lock held by another transaction on the same resource.
- Default waiting allows the statement to resume once the lock is released.
- `NOWAIT` errors immediately if the lock cannot be granted right away.
- Lock timeouts bound lock wait time; units, scope, and rollback behavior depend on the DBMS.
- Lock timeouts differ from statement timeouts and request deadlines.
- Deadlocks are wait cycles; the DBMS may choose a victim before any timeout expires.
- `SKIP LOCKED` skips locked rows, useful for worker queues, though it returns an incomplete result set.
- After a locking error, the application must handle the transaction state properly and retry the entire transaction only when business rules allow.
- Session-scoped timeouts must be managed carefully when connections are reused through a pool.

When designing an operation prone to lock contention, decide clearly whether the business workflow should wait, fail immediately, or skip busy resources. Then choose syntax and timeouts matching your DBMS, set limits aligned with application response times, and handle errors at the transaction level so data remains consistent.
