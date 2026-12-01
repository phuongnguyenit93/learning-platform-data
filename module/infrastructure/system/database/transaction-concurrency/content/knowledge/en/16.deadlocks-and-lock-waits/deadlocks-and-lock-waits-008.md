# Distinguishing Lock Wait Timeout, Statement Timeout, and Transaction Timeout

Databases have several distinct types of timeouts/deadlines. A statement may have to wait for a lock because another transaction holds a resource; the statement itself may run too long; or the entire transaction may stay alive longer than the application allows. These three situations are related, yet not identical.

- **Lock wait timeout** limits how long an operation is allowed to wait to acquire a lock held by another transaction.
- **Statement/query timeout** limits the total execution time of a single SQL statement or query command.
- **Transaction timeout/deadline** limits how long an entire transaction is allowed to exist, measured from its start until commit or rollback, depending on the system's mechanism.

Accurately distinguishing these three timeouts helps identify why an operation was canceled, choose suitable configurations, and handle transactions properly. Increasing one timeout without understanding its scope can leave the application still getting canceled by another limit or continuing to hold locks after a statement errors out.

## 1. Lock Wait Timeout: Limiting a Single Resource Wait

When a transaction requests a lock that conflicts with a lock held by another transaction, the database engine places the request in a waiting state. The lock wait timeout caps the duration of that wait.

For example, T1 holds an exclusive lock on row `account(10)`. T2 wants to update the same row:

```text
T1                                      T2
----------------------------------------------------------------
BEGIN
UPDATE account(10), holds X lock
                                        BEGIN
                                        UPDATE account(10), requests X
                                        Starts waiting for lock
                                        |
                                        +-- T1 releases lock before timeout
                                        |      -> T2 acquires lock
                                        |
                                        +-- Lock timeout expires first
                                               -> T2 receives timeout error
COMMIT
```

A lock timeout only states that T2 could not acquire the lock within the permitted wait window. It does not prove the SQL query itself is inherently slow, nor does it necessarily mean the entire transaction exceeded its time limit.

A single statement may end up waiting on multiple different locks. Depending on the database engine, the lock wait limit may apply per lock acquisition wait. Consequently, total lock wait time for a statement can exceed a single timeout value if the statement sequentially encounters multiple distinct waits.

### PostgreSQL Example

PostgreSQL provides the `lock_timeout` parameter, configuring the maximum duration for a single lock wait. It can be set within a transaction via `SET LOCAL`:

```sql
BEGIN;

SET LOCAL lock_timeout = '1s';

UPDATE account
SET balance = balance - 100
WHERE id = 10;

COMMIT;
```

If the operation must wait for a lock beyond the limit, PostgreSQL cancels the statement with a lock timeout error. The current transaction enters an aborted/error state; the application must roll back the transaction or roll back to a valid savepoint before continuing. `SET LOCAL` applies only within the current transaction.

Setting `lock_timeout = 0` disables the lock wait limit for this parameter; it does not mean `NOWAIT`. To refuse waiting on a specific locking read, use `FOR UPDATE NOWAIT` if the statement and engine support it.

### MySQL InnoDB Example

InnoDB provides `innodb_lock_wait_timeout` for row lock wait duration:

```sql
SET SESSION innodb_lock_wait_timeout = 2;

START TRANSACTION;

UPDATE account
SET balance = balance - 100
WHERE id = 10;

COMMIT;
```

The value is specified in seconds. This configures InnoDB data lock waits; metadata locks have a separate parameter, `lock_wait_timeout`. When a lock wait timeout occurs, default rollback behavior usually rolls back only the current statement; `innodb_rollback_on_timeout` can change how transaction rollback behaves. Applications should explicitly roll back the transaction if the overall business workflow cannot continue safely.

## 2. Statement Timeout: Limiting Total SQL Execution Time

A statement timeout limits the time from when a statement starts executing until it completes or is canceled. That duration can include:

- Query planning and execution time.
- Reading/writing data and waiting on I/O.
- Lock wait time.
- Processing joins, sorts, aggregates, or other computations.
- Other resource waits during execution.

For example, a reporting query may encounter no lock waits at all yet still run slowly due to scanning a large table or missing an index. A lock timeout will not address this cause; a statement timeout is the appropriate bound.

```text
Statement starts
       |
       +-- planning
       +-- lock wait (if any)
       +-- read/write and computation
       +-- returning results
       |
       +-- if total duration exceeds statement timeout -> cancel statement
```

### PostgreSQL Example

PostgreSQL has `statement_timeout` to bound statement execution duration. It can be set per transaction:

```sql
BEGIN;

SET LOCAL statement_timeout = '5s';

SELECT account_id, SUM(amount)
FROM account_transaction
GROUP BY account_id;

COMMIT;
```

If the statement takes longer than five seconds, PostgreSQL cancels the statement. Lock wait time is included inside statement execution time, so `statement_timeout` can fire before `lock_timeout` if the statement's remaining budget is shorter than the remaining lock wait time.

For instance, with `statement_timeout = 3s` and `lock_timeout = 5s`: if the statement begins waiting for a lock right at the start, `statement_timeout` will typically terminate the statement after three seconds before the five-second `lock_timeout` expires.

### MySQL Example

MySQL provides `max_execution_time` for eligible read `SELECT` statements, in milliseconds:

```sql
SET SESSION max_execution_time = 5000;

SELECT account_id, SUM(amount)
FROM account_transaction
GROUP BY account_id;
```

This setting applies to eligible `SELECT` statements under MySQL's rules; it is not a general timeout for all `INSERT`, `UPDATE`, or `DELETE` statements. Applications and drivers can also configure client-side query timeouts. Distinguish timeouts enforced by the database from timeouts where the client stops waiting or sends a cancellation request.

## 3. Transaction Timeout: Limiting the Entire Transaction

A transaction can span multiple SQL statements and processing intervals between statements. A transaction timeout bounds the total lifetime a transaction is allowed to exist, from start until termination via `COMMIT` or `ROLLBACK`.

Example:

```text
BEGIN
  SELECT ...                  1 second
  application logic           4 seconds
  UPDATE ...                  1 second
  lock wait                   2 seconds
  COMMIT                      1 second
END

Total transaction duration = 9 seconds
```

Even if every individual SQL statement stays within its own statement timeout, the transaction can still stay alive too long because it contains multiple statements or application processing between statements. If the system enforces an eight-second transaction deadline, the example above exceeds the limit even though no individual statement ran longer than eight seconds.

Transaction deadlines can be enforced at different layers:

- **Database engine:** some database engines have a parameter limiting transaction age or an equivalent mechanism.
- **Transaction manager/framework:** frameworks can set a deadline on managed transactions.
- **Application deadline:** the application tracks remaining time itself and requests cancellation when the budget is exhausted.

There is no standard portable SQL command to configure transaction timeouts across all database engines. Verify how the database, transaction manager, and driver coordinate. A framework deadline does not automatically cancel a running SQL statement unless the timeout is propagated down to the driver/database.

### PostgreSQL Example and Version Limits

PostgreSQL provides `transaction_timeout` starting in PostgreSQL 17 to terminate a session when a transaction remains alive past the configured duration. This parameter differs from `statement_timeout` and `idle_in_transaction_session_timeout`; verify the running version and configuration privilege policy before using it.

PostgreSQL also has `idle_in_transaction_session_timeout`, which only limits how long a session sits idle while keeping a transaction open. It does not limit total time spent actively executing SQL statements inside a transaction.

### Application-Layer Transaction Timeout

A transaction manager may accept a timeout when starting a transaction. Conceptual example:

```text
transaction deadline = start time + 10 seconds

BEGIN
  run statement 1
  run statement 2
  if remaining time <= 0:
      cancel work if possible
      ROLLBACK
  if completed within deadline:
      COMMIT
```

This is a processing model, not portable SQL syntax. Whether timeout cancels a running query, marks the transaction rollback-only, or is only checked on the next call depends on the transaction manager, driver, and database. The application must ensure transactions are not left open after the deadline expires.

## 4. Distinguishing Transaction Timeout from Idle-in-Transaction Timeout

These two limits are frequently confused because both relate to long-lived transactions.

- **Transaction timeout:** measures total transaction age, including statement execution time and gaps between statements.
- **Idle-in-transaction timeout:** measures only the duration a transaction is open while the session is not executing a statement—for instance, when the application has read data and is waiting for a user or another service.

Example:

```text
BEGIN
  SELECT ...                 runs 1 second
  application waits on user  idle 30 seconds
  UPDATE ...                 runs 1 second
COMMIT

Transaction age: ~32 seconds
Idle-in-transaction duration: 30 seconds
```

If the transaction timeout is 20 seconds, the transaction exceeds the total age limit. If the idle-in-transaction timeout is 10 seconds, the session can be terminated while the application waits on the user, even before the transaction timeout is reached.

Idle transactions are especially dangerous in MVCC and lock-managing systems. They can hold locks, pin old snapshots, block cleanup of old row versions, or occupy pool connections while performing no useful work. Therefore, avoid opening transactions before user input or during external service calls.

## 5. Comparing the Three Timeout Types

| Criterion | Lock Wait Timeout | Statement Timeout | Transaction Timeout |
|---|---|---|---|
| Scope | One lock acquisition wait | One SQL statement | Entire transaction |
| Starts counting | When a lock request must wait | When the statement starts | When the transaction starts |
| Includes SQL execution time? | No, only lock wait time | Yes | Yes |
| Includes gaps between statements? | No | No | Yes |
| Catches slow non-locked queries? | No | Yes | Yes, if transaction exceeds total deadline |
| Catches long-open transactions while app waits? | No | No | Yes, if it limits total transaction lifetime |
| Configuration scope | Usually database/session/statement | Database, driver, or client | Database, transaction manager, or application |

## 6. Three Timeouts Acting Together on One Operation

All three limits can apply within the same transaction. Whichever limit expires first stops the operation first, while cancellation behavior and resulting transaction state depend on the database engine.

Suppose:

- Lock wait timeout: 2 seconds.
- Statement timeout: 5 seconds.
- Transaction deadline: 8 seconds from `BEGIN`.

If the transaction just started and immediately waits on a lock, lock wait timeout can fire after 2 seconds. If the lock is granted after 1 second but the query continues computing for a long time, statement timeout can terminate the statement at 5 seconds from statement start. If each statement is short yet total transaction runtime exceeds 8 seconds, the transaction deadline becomes the final bound.

```text
Time from BEGIN
0s          2s             5s                 8s
|-----------|--------------|------------------|
BEGIN       lock wait      statement budget   transaction deadline
            may expire     may expire         may expire

The earliest limit can terminate work first.
```

The diagram only illustrates three budgets coexisting. In practice, a statement may start well after the transaction began; a lock wait may begin partway through a statement; and a transaction manager may measure the deadline from business-method entry rather than the exact moment the database receives `BEGIN`.

## 7. How to Coordinate Deadlines

One common design orders limits as:

\[
T_{lock} < T_{statement} < T_{transaction} < T_{request}
\]

This is a common design guideline, not a strict requirement. The idea is to detect lock contention early, give statements enough time to execute, keep overall transactions bounded, and leave the request a margin for error handling and returning a response.

Example budget:

| Limit | Illustrative Value | Goal |
|---|---:|---|
| Lock wait | 1 second | Do not wait too long for a single lock |
| Statement | 4 seconds | Bound a single query or update |
| Transaction | 7 seconds | Bound total transaction duration |
| HTTP request | 9 seconds | Leave time for rollback, logging, and response |

These values merely illustrate layering. Choose actual values based on SLAs, normal query times, network latency, peak load, and real system timeout behavior.

Key considerations:

- If lock timeout exceeds statement timeout, statement timeout may terminate the statement before lock timeout expires.
- If statement timeout exceeds remaining transaction time, the transaction deadline may expire first.
- If the request deadline expires while the database is still running, the application needs a mechanism to cancel the statement or close/roll back the transaction; merely stopping waiting at the HTTP layer can leave the database continuing to work.
- Session-level timeouts must be reset or restored when using connection pools so subsequent requests do not inherit unintended settings.
- Reserve part of the budget for rollback and error handling; do not set every timeout equal to the request deadline.

## 8. A Timeout Does Not Mean a Deadlock

A timeout is a time limit. A deadlock is a wait cycle where transactions hold resources needed by each other.

```text
T1 holds lock A and waits for lock B
T2 holds lock B and waits for lock A

T1 needs T2 to release B.
T2 needs T1 to release A.
       -> deadlock
```

A database engine with deadlock detection can abort a victim transaction as soon as it detects a cycle, without waiting for lock timeout or statement timeout to expire. Conversely, a transaction can wait on a lock for a very long time without forming a cycle; that situation may end via lock timeout or statement timeout.

When investigating failures, distinguish:

- Lock timeout: a lock request waited beyond its limit.
- Statement timeout: the entire statement ran past its limit.
- Transaction timeout: the transaction stayed alive past its total limit.
- Deadlock victim: the database engine detected a cycle and selected a transaction to abort.
- Client/request timeout: the application or gateway stopped waiting; the database may still be processing if it did not receive a cancellation signal.

## 9. What Is the Transaction State After a Timeout?

Not every timeout triggers the same rollback behavior. This is why applications should not catch every timeout error and keep running subsequent SQL statements in the same transaction.

| Database Engine / Mechanism | Behavior to Watch |
|---|---|
| PostgreSQL statement error | Transaction usually enters an aborted/error state; requires `ROLLBACK` or rolling back to a savepoint before proceeding. |
| MySQL InnoDB lock wait timeout | By default usually rolls back the statement; depending on config may roll back the entire transaction. Application must decide to roll back if workflow cannot proceed. |
| SQL Server lock timeout | Statement is canceled; transaction may remain open depending on state and error-handling settings. Check `XACT_STATE()`/transaction state before continuing. |
| Client-side query timeout | Client/driver may send a cancel request; whether the statement stops and the transaction rolls back depends on driver/database. |
| Transaction manager deadline | May mark the transaction rollback-only or request statement cancellation; follow transaction manager and driver rules. |

A safe handling flow typically is:

1. Classify errors by error code and origin, not just by messages containing the word "timeout."
2. Stop subsequent operations that depend on the failed statement's result.
3. Check whether the transaction is still active, aborted, or rollback-only via the driver/framework API.
4. Roll back the transaction if consistency cannot be guaranteed.
5. Only retry the entire unit of work when the error is retryable and the operation is safe to repeat.
6. Never return success to the caller when commit has not been confirmed.

In particular, if the client loses connection right while sending `COMMIT`, the commit outcome may be ambiguous to the application: the database may have committed while the response never reached the client. Do not blindly re-run order creation or payment immediately. Use idempotency keys or status-query mechanisms to determine the outcome.

## 10. Combined Configuration Example in PostgreSQL

PostgreSQL illustrates the three timeout scopes clearly. The following example assumes a version supporting `transaction_timeout` (PostgreSQL 17 or later):

```sql
-- Session-level configuration; actual values must fit the workload.
SET lock_timeout = '1s';
SET statement_timeout = '4s';
SET transaction_timeout = '7s';

BEGIN;

UPDATE account
SET balance = balance - 100
WHERE id = 10;

COMMIT;
```

`lock_timeout` limits lock wait time; `statement_timeout` limits each statement; `transaction_timeout` limits transaction age. Verify PostgreSQL version, configuration privileges, and deployment policies before using `transaction_timeout`. If running an older PostgreSQL version, transaction deadlines may need to be enforced at the application or transaction-manager layer.

To avoid leaking session settings across a connection pool, use `SET LOCAL` for eligible parameters inside the transaction:

```sql
BEGIN;

SET LOCAL lock_timeout = '1s';
SET LOCAL statement_timeout = '4s';

-- Business statements

COMMIT;
```

`SET LOCAL` takes effect only for the current transaction. Not every parameter can be set the same way across all versions; consult documentation for the PostgreSQL version in use.

## 11. Application-Layer Configuration Example

In many Java applications, timeouts can be set across multiple layers:

- Transaction manager/framework limits transaction duration.
- JDBC `Statement.setQueryTimeout(...)` or equivalent API limits client-side wait time for statement execution.
- Database session sets lock timeout and statement timeout.
- HTTP server or gateway sets request deadline.

These layers do not synchronize automatically. For example, an HTTP request has a 5-second deadline while JDBC query timeout is 30 seconds. The user may already receive a gateway error while the query keeps running for another 25 seconds if cancellation is not propagated to the database.

An application-layer deadline management model:

```text
Request deadline: 8 seconds
       |
       +-- start transaction, 8 seconds remaining
       |
       +-- run statement 1, max timeout 3 seconds
       |
       +-- run statement 2, use only remaining budget
       |
       +-- if deadline nearly exhausted:
              cancel statement if possible
              roll back transaction
              return appropriate timeout error
```

If the transaction manager does not automatically cancel running SQL statements, the application must configure query timeouts or driver-level cancellation. Canceling a statement also does not replace rollback; the transaction may still hold locks if left open.

## 12. Observing and Diagnosing Timeouts

When the system experiences timeouts, collect enough data to identify which limit fired:

- SQLState/vendor error code and application-layer exception name.
- Timeout type: lock wait, statement, transaction, idle transaction, client query, or request deadline.
- Transaction and statement start timestamps, plus when the timeout occurred.
- Running statement or operation type, execution time, and lock wait duration.
- Transaction holding locks or snapshots the longest, along with contended resources.
- Post-error transaction state and rollback/commit outcome.
- Retry count, backoff duration, and retry success rate.

Do not log sensitive information such as personal data, tokens, or secret values. Log operation names, trace IDs, resource types, durations, and error codes for investigation.

## 13. Key Takeaways

- Lock wait timeout bounds waiting to acquire a lock, not total query runtime.
- Statement timeout bounds total runtime of a single statement and typically includes time spent waiting on locks.
- Transaction timeout bounds the age of the entire transaction, including multiple statements and idle gaps between them while open.
- Idle-in-transaction timeout only bounds how long a session sits idle without running a statement while keeping a transaction open; it differs from total transaction timeout.
- There is no single cross-database SQL syntax for transaction timeout; verify whether timeouts are enforced by the database, transaction manager, or application.
- Lock timeout, statement timeout, and transaction timeout can coexist; whichever limit expires first can terminate work first.
- A deadlock is a wait cycle, not a timeout type; the database engine may detect and abort a transaction before any timeout expires.
- Canceling a statement does not guarantee automatic transaction rollback on every database engine. Applications must check state and roll back when needed.
- The client stopping waiting does not mean the database stopped the query; explicit cancellation and cleanup mechanisms are required.

When designing deadlines for a database operation, clearly distinguish which limit protects resources, which limit protects a single SQL statement, and which limit protects the entire unit of work. Align them with request deadlines, reserve time for rollback and error handling, and verify actual database and driver behavior so transactions are never left open after a timeout.
