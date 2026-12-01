# Comparing Lock Syntax, Error Codes, and Retry Requirements

Relational database management systems all provide locks, isolation levels, and conflict detection mechanisms, yet their syntax and post-error behavior differ. PostgreSQL uses `SELECT ... FOR UPDATE`, MySQL InnoDB provides locking reads and `SKIP LOCKED`, SQL Server commonly uses table hints, and Oracle supports `FOR UPDATE` with `NOWAIT`, `WAIT`, or `SKIP LOCKED`. Error codes for deadlocks, timeouts, and serialization failures also differ.

Therefore, a data access layer must not assume every database shares identical locking behavior or identical post-error transaction state. Map errors per driver and DBMS, determine whether the transaction is still committable, and only then decide to roll back, retry, or return a business error. The general rule is to retry only potentially transient errors, re-run the entire transactional unit, and protect side effects with idempotency.

## 1. Dimensions to Compare

When porting a feature across DBMSs or supporting multiple DBMSs, compare at least five dimensions:

1. **Locking syntax:** row-locking clauses, wait modes, skipping locked rows, and advisory locks.
2. **Lock scope:** rows, index keys, key ranges, pages, tables, or predicates.
3. **Isolation levels:** identical level names can hide different semantics and defaults.
4. **Error codes:** deadlocks, lock timeouts, serialization failures, query cancellations, and constraint errors each carry distinct codes.
5. **Post-error transaction state:** whether only the statement rolls back, the whole transaction rolls back, the transaction enters an aborted/doomed state, or commit outcome is indeterminate.

A SQL statement that parses on two products does not necessarily have the same lock footprint. Similarly, a timeout error may stop only the statement in one DBMS while leaving the transaction open in another.

## 2. Comparing Row-Locking Syntax

| Requirement | PostgreSQL | MySQL InnoDB | SQL Server | Oracle Database |
|---|---|---|---|---|
| Lock rows for update | `SELECT ... FOR UPDATE` | `SELECT ... FOR UPDATE` | `WITH (UPDLOCK)` or an appropriate `UPDATE` | `SELECT ... FOR UPDATE` |
| Fail immediately if locked | `FOR UPDATE NOWAIT` | `FOR UPDATE NOWAIT` (MySQL 8.0+) | `NOWAIT` table hint or `SET LOCK_TIMEOUT 0` | `FOR UPDATE NOWAIT` |
| Skip locked rows | `FOR UPDATE SKIP LOCKED` | `FOR UPDATE SKIP LOCKED` (MySQL 8.0+) | `READPAST` combined with appropriate lock hints | `FOR UPDATE SKIP LOCKED` |
| Maximum wait | `lock_timeout` or client timeout | `innodb_lock_wait_timeout` | `SET LOCK_TIMEOUT <milliseconds>` | `FOR UPDATE WAIT n` |
| Application-named advisory lock | `pg_advisory_lock` and `pg_advisory_xact_lock` | No direct equivalent advisory-lock API in InnoDB; typically uses coordinator rows or another mechanism | `sp_getapplock` | `DBMS_LOCK` when granted privileges and configured appropriately |

The examples in this table are starting points. Detailed syntax, locking-clause limitations, and isolation-level compatibility depend on version and configuration. Never mechanically swap a `FOR UPDATE` clause for a similarly named hint on another DBMS.

## 3. PostgreSQL: FOR UPDATE, NOWAIT, and SKIP LOCKED

PostgreSQL uses locking clauses in `SELECT`:

```sql
BEGIN;

SELECT account_id, balance
FROM account
WHERE account_id = :account_id
FOR UPDATE;

UPDATE account
SET balance = balance - :amount
WHERE account_id = :account_id;

COMMIT;
```

`FOR UPDATE` locks the selected rows until the transaction ends. PostgreSQL also provides `FOR NO KEY UPDATE`, `FOR SHARE`, and `FOR KEY SHARE` to pick an appropriate conflict strength.

To avoid waiting on locked rows:

```sql
SELECT job_id
FROM job_queue
WHERE status = 'PENDING'
ORDER BY job_id
LIMIT 20
FOR UPDATE NOWAIT;
```

When building a worker queue and skipping rows handled by other workers:

```sql
SELECT job_id
FROM job_queue
WHERE status = 'PENDING'
ORDER BY job_id
LIMIT 20
FOR UPDATE SKIP LOCKED;
```

`NOWAIT` and `SKIP LOCKED` alter row-lock waiting behavior. Table-level locks are still acquired normally and can still wait. `SKIP LOCKED` intentionally yields an incomplete result, fitting task distribution rather than reporting queries.

To cap lock wait time, PostgreSQL can configure it per transaction:

```sql
BEGIN;
SET LOCAL lock_timeout = '2s';

SELECT *
FROM account
WHERE account_id = :account_id
FOR UPDATE;

COMMIT;
```

`lock_timeout` bounds waiting for a lock; `statement_timeout` bounds statement execution time. When setting both, ensure the lock wait limit is no longer than the operational statement timeout.

## 4. MySQL InnoDB: Locking Reads and Gap/Next-Key Locks

With InnoDB, locking reads are normally used inside an explicit transaction:

```sql
START TRANSACTION;

SELECT account_id, balance
FROM account
WHERE account_id = :account_id
FOR UPDATE;

UPDATE account
SET balance = balance - :amount
WHERE account_id = :account_id;

COMMIT;
```

In InnoDB, `SELECT ... FOR UPDATE` requires an active transaction; if autocommit is enabled without opening a transaction properly, locks are not retained across a sequence of statements as the application might expect.

MySQL 8.0 supports `NOWAIT` and `SKIP LOCKED` on locking reads:

```sql
START TRANSACTION;

SELECT job_id
FROM job_queue
WHERE status = 'PENDING'
ORDER BY job_id
LIMIT 20
FOR UPDATE SKIP LOCKED;

-- Update claimed rows within the same transaction.

COMMIT;
```

InnoDB locks index records accessed along the execution path. Depending on isolation level, predicates, and indexes, a range query can use gap locks or next-key locks to prevent phantom inserts. Therefore, indexes and execution plans directly determine lock scope. Lacking a suitable index can cause the query to scan and lock far more entries than expected.

Lock wait duration can be tuned with `innodb_lock_wait_timeout`. This timeout differs from a deadlock: the deadlock detector can pick a victim immediately upon finding a wait cycle, whereas a lock wait timeout occurs when a request waits past the configured limit.

## 5. SQL Server: Lock Hints and Isolation Levels

SQL Server typically uses table hints instead of `SELECT ... FOR UPDATE`:

```sql
BEGIN TRANSACTION;

SELECT account_id, balance
FROM dbo.account WITH (UPDLOCK, ROWLOCK)
WHERE account_id = @account_id;

UPDATE dbo.account
SET balance = balance - @amount
WHERE account_id = @account_id;

COMMIT TRANSACTION;
```

- `UPDLOCK` requests update locks on read, reducing conversion deadlocks when two transactions both read and then try to upgrade locks.
- `ROWLOCK` hints row-level locking, though it is not an absolute guarantee that the engine will avoid page or table locks.
- `HOLDLOCK` applies `SERIALIZABLE` semantics to the specified table reference in the statement.
- `READPAST` skips certain locked rows, commonly used in queues; it has limitations tied to isolation level and `READ_COMMITTED_SNAPSHOT`.
- `NOWAIT` fails immediately if waiting on a lock for the referenced resource is required.

Worker queue example:

```sql
;WITH picked AS (
    SELECT TOP (@batch_size) *
    FROM dbo.job_queue WITH (UPDLOCK, READPAST, ROWLOCK)
    WHERE status = 'PENDING'
    ORDER BY available_at, job_id
)
UPDATE picked
SET status = 'PROCESSING',
    claimed_by = @worker_id,
    claimed_at = SYSUTCDATETIME()
OUTPUT inserted.job_id, inserted.payload;
```

This is a SQL Server pattern; verify hints and isolation level in your deployed configuration. `READPAST` is not an exact drop-in equivalent to PostgreSQL or InnoDB `SKIP LOCKED`. `ROWLOCK` also does not guarantee no lock escalation occurs.

SQL Server can cap lock wait time with:

```sql
SET LOCK_TIMEOUT 2000; -- milliseconds
```

This applies at the session level, so applications using a connection pool must reset session settings before returning a connection to the pool or reapply them consistently per application convention.

## 6. Oracle: FOR UPDATE with NOWAIT, WAIT, and SKIP LOCKED

Oracle supports locking clauses in `SELECT`:

```sql
SELECT account_id, balance
FROM account
WHERE account_id = :account_id
FOR UPDATE;
```

You can choose the waiting behavior:

```sql
-- Fail immediately if rows are locked
SELECT job_id
FROM job_queue
WHERE status = 'PENDING'
FOR UPDATE NOWAIT;

-- Wait up to 5 seconds
SELECT job_id
FROM job_queue
WHERE status = 'PENDING'
FOR UPDATE WAIT 5;

-- Skip rows locked by other sessions
SELECT job_id
FROM job_queue
WHERE status = 'PENDING'
FOR UPDATE SKIP LOCKED;
```

For large batches, you can use a `FOR UPDATE SKIP LOCKED` cursor in PL/SQL and fetch in chunks. The `FOR UPDATE` clause has restrictions on certain complex queries such as aggregates, `DISTINCT`, `GROUP BY`, or certain views/joins; consult Oracle documentation for specific statements.

Oracle provides `DBMS_LOCK` to coordinate application-named logical locks, though using this package may require explicit privileges and careful lock lifecycle management. Never confuse it with automatic row locks from `FOR UPDATE`.

## 7. Comparing Isolation Level Syntax

Identical isolation level names do not guarantee identical implementation or defaults:

| DBMS | Starting a Serializable Transaction | Notes |
|---|---|---|
| PostgreSQL | `BEGIN ISOLATION LEVEL SERIALIZABLE;` | Uses SSI to detect dangerous dependencies; can return error `40001`. |
| MySQL InnoDB | `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE; START TRANSACTION;` | InnoDB combines locks and MVCC per isolation level; common default is `REPEATABLE READ`. |
| SQL Server | `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE; BEGIN TRANSACTION;` | Can combine row/page/key locks and range locks; `SNAPSHOT` is a separate option requiring database configuration. |
| Oracle | `SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;` before the first statement of the transaction | Oracle uses consistent reads and update conflict detection; can return `ORA-08177`. |

Common defaults also differ: PostgreSQL and Oracle typically default to `READ COMMITTED`; MySQL InnoDB typically defaults to `REPEATABLE READ`; SQL Server typically defaults to `READ COMMITTED`, though read behavior differs when `READ_COMMITTED_SNAPSHOT` is enabled. Always inspect effective configuration rather than relying on defaults from another environment.

## 8. Comparison Table of Common Error Codes

The error codes below help classify root causes and select recovery actions. In PostgreSQL, SQLSTATE is a structured standard code; MySQL provides both error numbers and SQLSTATE; SQL Server applications usually inspect native error numbers; Oracle uses `ORA-xxxxx` codes.

| Scenario | PostgreSQL | MySQL InnoDB | SQL Server | Oracle |
|---|---|---|---|---|
| Deadlock | SQLSTATE `40P01` | Error `1213`, SQLSTATE `40001` | Error `1205` | `ORA-00060` |
| Serialization/update conflict | SQLSTATE `40001` | Depends on isolation/mechanism; distinguish from deadlock `1213` | Error `3960` for snapshot update conflict | `ORA-08177` |
| Lock wait timeout | SQLSTATE `55P03` on lock timeout/lock unavailable under matching config | Error `1205`, SQLSTATE typically `HY000` | Error `1222` | `ORA-30006` with `WAIT` timeout; `ORA-00054` for resource busy/NOWAIT |
| Statement cancel / query timeout | SQLSTATE `57014` | Timeout/cancel errors depend on driver or admin kill; codes vary by cancel mechanism | Client timeouts are typically surfaced by the driver separately; lock timeout is `1222` | `ORA-01013` |
| Unique constraint | SQLSTATE `23505` | Error `1062`, SQLSTATE `23000` | Error `2601` or `2627` | `ORA-00001` |
| Foreign key | SQLSTATE `23503` | Error `1451`/`1452`, SQLSTATE `23000` | Error `547` | `ORA-02291`/`ORA-02292` |

Error codes and post-error states can vary by version, driver, statement type, and configuration. Confirm against documentation for your exact running version. In particular, never lump every error in this table into a single "retryable" bucket.

## 9. Meaning of Contention Errors and Appropriate Actions

### 9.1. Deadlock

A deadlock means a wait cycle formed. The DBMS selects one transaction or statement as the victim to break the cycle.

- PostgreSQL: `40P01` (`deadlock_detected`). The transaction failed and must roll back before reusing the connection.
- MySQL InnoDB: `1213` (`ER_LOCK_DEADLOCK`); InnoDB normally rolls back the entire victim transaction.
- SQL Server: `1205`; the transaction is chosen as deadlock victim and rolled back.
- Oracle: `ORA-00060`; Oracle normally rolls back the statement causing the deadlock, while the transaction may remain open.

Applications should generally roll back the transaction unit and retry the full operation if safely repeatable. Retrying only the final statement risks reusing decisions computed from stale data.

### 9.2. Lock Wait Timeout or NOWAIT

A timeout means a lock could not be acquired within the allowed time limit; it is not necessarily a deadlock.

- PostgreSQL: `lock_timeout` can produce `55P03`; the transaction is in an aborted error state after the exception and must roll back or roll back to a savepoint.
- MySQL InnoDB: `1205` by default rolls back only the timed-out statement, not necessarily the entire transaction. `innodb_rollback_on_timeout` can change this behavior; the application should roll back the entire unit of work if it is no longer valid.
- SQL Server: `1222`; check transaction state via `XACT_STATE()` and `@@TRANCOUNT`, then roll back if needed.
- Oracle: `ORA-00054` or `ORA-30006`; the statement failed, while the transaction may remain open.

If business requirements tolerate waiting, increasing timeouts may be appropriate. If users need fast feedback, use `NOWAIT`/try-locks and return a busy status. Never retry immediately in a tight loop, as that worsens contention.

### 9.3. Serialization Failure or Snapshot Conflict

These errors indicate the transaction cannot commit under the chosen isolation guarantee:

- PostgreSQL: `40001`; normally requires re-running the entire transaction under `SERIALIZABLE`.
- SQL Server: `3960` when a transaction under snapshot isolation hits an update conflict; roll back and re-execute logic from the start.
- Oracle: `ORA-08177` when a Serializable transaction cannot proceed because data was modified by another transaction in a conflicting way; normally retry the entire transaction.
- MySQL InnoDB: has no single error code mapping to all serialization conflicts; deadlock `1213` and lock wait `1205` must be classified separately according to actual mechanism.

Never retry a single update statement with previously read values. The new transaction must re-read and re-evaluate invariants.

## 10. What State Is the Transaction In After an Error?

This is the single most important difference when writing a shared data access layer:

| DBMS | Behavior to Watch For After Statement Errors |
|---|---|
| PostgreSQL | Most SQL errors inside a transaction block put the transaction into an aborted state. Subsequent statements are rejected until `ROLLBACK` or `ROLLBACK TO SAVEPOINT`. |
| MySQL InnoDB | Deadlocks normally roll back the whole transaction; default lock wait timeouts normally roll back only the statement; many constraint errors cancel only the statement. Applications must know the configuration and explicitly roll back the unit of work when needed. |
| SQL Server | Depending on error and `SET XACT_ABORT`, the transaction may remain committable, already be rolled back, or become uncommittable. `XACT_STATE()` reports the current state. |
| Oracle | Many errors roll back only the statement; the transaction can continue. Deadlocks normally roll back the chosen statement, not the whole transaction by default. Applications must roll back when the full workflow must be atomic. |

### 10.1. PostgreSQL: Aborted Transactions

After an error such as a deadlock or lock timeout inside a transaction, PostgreSQL normally refuses further normal statements. You must roll back:

```sql
BEGIN;

UPDATE account SET balance = balance - 10 WHERE account_id = 1;

-- Suppose the next statement raises an error.

ROLLBACK;
```

If you only want to discard an optional step, create a savepoint before that step and roll back to the savepoint on error. The transaction still must conclude with commit or rollback.

### 10.2. MySQL: Distinguishing Statement Rollback from Transaction Rollback

With InnoDB, deadlocks normally roll back the entire victim transaction. However, a default lock wait timeout normally rolls back only the waiting statement. For example, if the first statement updated a row and the second timed out, the first update can remain pending inside the transaction.

Applications must never proceed to commit half a business workflow merely because the connection still accepts new statements. When the full operation must be atomic, roll back the transaction after a timeout before deciding whether to retry.

### 10.3. SQL Server: XACT_STATE

Inside `TRY/CATCH`, `XACT_STATE()` tells whether the transaction can still commit:

- `1`: an active transaction exists and is committable.
- `-1`: the transaction is in an uncommittable state; it can only read or roll back, never commit.
- `0`: no active user transaction exists.

Handling example:

```sql
BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE dbo.account
    SET balance = balance - @amount
    WHERE account_id = @account_id;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
```

`SET XACT_ABORT ON` causes many runtime errors to abort the entire transaction, yet it does not replace checking state inside `CATCH`. Always verify session configuration and specific error classes.

### 10.4. Oracle: Statement-Level Rollback

Oracle generally guarantees statement-level atomicity: if one statement fails, changes made by that statement are rolled back while earlier statements in the transaction remain intact. That does not mean an application should commit the earlier portion when the business workflow failed. Roll back the entire transaction when all steps must succeed together.

## 11. Classifying Errors Before Deciding to Retry

A data access layer can categorize errors into these groups:

| Category | Examples | Typical Appropriate Action |
|---|---|---|
| Transient contention | Deadlock, serialization failure, snapshot update conflict | Roll back transactional unit and retry the full unit with limits and backoff. |
| Lock unavailable in time | NOWAIT, lock timeout | Return busy status or retry after backoff if business rules allow. |
| Data/constraint error | Unique, foreign key, check constraint | Normally do not retry blindly; validate input or handle business conflict. |
| User/client canceled | Query cancellation or request cancellation | Stop work, roll back if needed, and verify transaction closed. |
| Connection lost during commit | Client never received commit response | Outcome indeterminate; reconcile via operation ID/idempotency key before retrying. |
| Programming/config bug | Bad SQL, missing permissions, missing object | Fix root cause; retries rarely help. |

A unique violation can be an expected conflict in a "create if absent" operation. In that case, the application can read the existing record and return an appropriate result. However, for order creation or funds transfers, never treat a duplicate key as success without verifying it matches the exact same idempotency key and business payload.

## 12. Retry the Whole Transaction Rather Than Only a Single Statement

Suppose a transaction performs:

1. Read balances of two accounts.
2. Check transfer limits.
3. Debit source account.
4. Credit destination account.
5. Insert transfer history.

If step 4 hits a deadlock, retrying only step 4 preserves earlier decisions and stale reads. A fresh transaction must re-read balances, re-check limits, and execute all steps within one atomic unit.

Pseudocode:

```text
for attempt in 1..MAX_RETRIES:
    begin transaction
    try:
        read current state
        validate business rules
        apply all database changes
        commit
        return success
    catch retryable concurrency error:
        rollback if transaction is still active
        wait with bounded exponential backoff and jitter

return retryable failure
```

Only errors explicitly classified as retryable should enter this branch. Every attempt must use a fresh transaction and a clean connection.

## 13. Never Let Retries Duplicate Side Effects

Retrying an entire transaction re-executes application logic. If that logic sends emails, calls payment APIs, or publishes messages before commit, retries can duplicate side effects.

Two common techniques:

- **Idempotency keys:** each business request carries a stable ID; the receiving system stores the ID and rejects duplicate processing.
- **Transactional outbox:** the transaction writes business data and an event record in the same commit; a separate worker dispatches events post-commit, using retries and idempotent consumers.

In particular, losing a connection while sending `COMMIT` yields an outcome that cannot be deduced from the timeout. The server may have committed while the response was lost. Never retry non-idempotent operations until you reconcile the operation ID or durable state.

## 14. Designing Multi-DBMS Abstractions

If an application supports multiple DBMSs, do not couple business logic directly to specific error codes or lock syntax. Create a per-DBMS adapter layer mapping errors to a shared taxonomy:

```text
DatabaseErrorCategory:
    DEADLOCK
    SERIALIZATION_CONFLICT
    LOCK_TIMEOUT
    LOCK_NOT_AVAILABLE
    QUERY_CANCELLED
    CONSTRAINT_VIOLATION
    CONNECTION_LOST
    UNKNOWN
```

The adapter must inspect the driver's proper error fields:

- PostgreSQL JDBC: SQLSTATE from `SQLException.getSQLState()` plus vendor code if needed.
- MySQL Connector/J: SQLSTATE and vendor error number.
- Microsoft JDBC/SqlClient: SQL Server error number, SQLSTATE, and transaction state.
- Oracle JDBC: vendor error code and SQLState when provided by the driver.

Never match solely on error message text, since messages change across versions and locales. Nor should you match solely on SQLSTATE when a DBMS reuses one SQLSTATE across errors requiring different handling. Combine vendor error code, SQLSTATE, exception type, and transaction state.

Conceptual mapping example:

```text
PostgreSQL 40P01       -> DEADLOCK
PostgreSQL 40001       -> SERIALIZATION_CONFLICT
MySQL 1213             -> DEADLOCK
MySQL 1205             -> LOCK_TIMEOUT
SQL Server 1205        -> DEADLOCK
SQL Server 3960        -> SERIALIZATION_CONFLICT
Oracle ORA-00060       -> DEADLOCK
Oracle ORA-08177       -> SERIALIZATION_CONFLICT
```

Even after classification, a shared policy must decide rollback, retry, and backoff. An adapter cannot make every business decision alone; for example, a lock timeout might return "resource busy" rather than auto-retrying.

## 15. Timeouts and Cancellations Are Not Deadlocks

A deadlock is a detected wait cycle. A timeout only reports that a wait or execution budget expired; there may be no cycle at all.

Common timeouts:

- PostgreSQL `lock_timeout`: bounds lock wait time; `statement_timeout`: bounds statement execution time.
- MySQL `innodb_lock_wait_timeout`: bounds InnoDB lock waits.
- SQL Server `SET LOCK_TIMEOUT`: bounds lock waits; driver command timeout is a separate mechanism.
- Oracle `WAIT n` in locking clauses: bounds wait time; `NOWAIT` fails immediately.

When a user cancels or a client times out, the driver may send a cancel signal, yet the server might not halt instantaneously. The transaction may still remain open afterward. Always close/roll back the transaction, verify a clean connection, and distinguish indeterminate outcomes when errors occur during commit.

## 16. Testing the Same Business Flow Across Multiple DBMSs

A compatibility test suite must verify runtime behavior, not merely whether SQL parses.

### Deadlock scenario

1. Create two rows A and B.
2. Transaction T1 locks A and then requests B.
3. Transaction T2 locks B and then requests A.
4. Confirm the DBMS detects the deadlock and one transaction receives the expected error code.
5. Confirm the application rolls back/cleans the connection and retries the entire transaction.

### Lock timeout / NOWAIT scenario

1. T1 locks a row and keeps the transaction open.
2. T2 requests a lock on the same row using NOWAIT or a short timeout.
3. Confirm the error code matches the DBMS.
4. Check whether T2's transaction remains open, enters an aborted state, or rolled back.
5. Confirm the connection is cleaned before reuse.

### Serialization conflict scenario

1. Define an invariant spanning multiple rows.
2. Two transactions read the same state and then write different rows.
3. Run under each DBMS's corresponding isolation level.
4. Confirm invalid schedules are blocked via serialization error, locking, or the appropriate engine mechanism.
5. Confirm the retry re-reads data and re-checks the invariant from scratch.

### Lost commit-response scenario

1. Send an operation carrying an idempotency key.
2. Simulate connection loss immediately after sending commit.
3. Use a fresh connection to reconcile the operation ID.
4. Confirm a retry does not produce a second business side effect.

## 17. Checklist When Writing Multi-DBMS Code

- [ ] Identified exact locking syntax per DBMS and version.
- [ ] Verified effective isolation levels and default configurations.
- [ ] Understood differences across `NOWAIT`, `SKIP LOCKED`, lock hints, and timeouts.
- [ ] Mapped deadlock, serialization, timeout, and cancellation codes using vendor codes and SQLSTATE.
- [ ] Documented which errors roll back a statement, which roll back a transaction, and which leave a transaction uncommittable.
- [ ] Used `XACT_STATE()` in SQL Server error-handling branches where needed.
- [ ] Rolled back transactions and reset connection state before returning connections to the pool.
- [ ] Retried entire transactions with caps, backoff, and jitter.
- [ ] Distinguished transient contention errors from constraint and business errors.
- [ ] Protected re-executable side effects with idempotency keys or an outbox.
- [ ] Reconciled outcomes when connections drop during commit.
- [ ] Tested deadlocks, timeouts, serialization conflicts, and cancellations on every supported DBMS.

## 18. Safe Retry Rules

A reliable multi-DBMS retry strategy preserves three clear boundaries:

1. **Error boundary:** retry only contention errors classified as transient; handle data, permission, or business errors according to their root cause.
2. **Transaction boundary:** roll back or confirm the transaction ended, acquire a clean state, and re-run the entire unit of work.
3. **Side-effect boundary:** every external effect must be idempotent or emitted via a post-commit outbox; indeterminate commit outcomes must be reconciled before retrying.

Comparing lock syntax and error codes equips a data access layer to navigate differences among PostgreSQL, MySQL InnoDB, SQL Server, and Oracle. More importantly, keep the same core engineering discipline: lock the right resources, classify errors accurately, know the transaction's state, and re-execute the whole unit of work only when proven safe to repeat.
