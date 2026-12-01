# Retrying a Single Statement Inside a Failed Transaction

When an SQL statement fails inside a transaction, re-sending that exact statement will not necessarily recover the business operation. The database may have marked the transaction as uncontinuable, the read snapshot may have become stale, earlier operations may still remain active in the transaction, or the DBMS may have rolled back the entire transaction. If you only retry the last statement, the application can continue from an invalid state and produce wrong results.

You must distinguish between **retrying a statement** and **retrying a transaction**:

- Retrying a statement means re-running one statement inside the current transaction.
- Retrying a transaction means rolling back or ending the old transaction, starting a new transaction, re-reading data, and re-running the entire business unit of work.

For deadlocks and serialization failures, the safe recovery path is usually retrying the entire transaction. Retrying an individual statement is appropriate only when the error is confirmed to be local, the transaction remains valid, earlier steps are still correct, and business logic permits resuming from a savepoint or the current state.

## 1. A transaction is a business unit, not just a set of SQL statements

Suppose a money transfer has three steps:

1. Read the source account balance and check for sufficient funds.
2. Debit the source account.
3. Credit the destination account and record the transfer history.

~~~sql
BEGIN;

SELECT balance
FROM account
WHERE account_id = 10;

UPDATE account
SET balance = balance - 100
WHERE account_id = 10;

UPDATE account
SET balance = balance + 100
WHERE account_id = 20;

INSERT INTO transfer_log (from_account, to_account, amount)
VALUES (10, 20, 100);

COMMIT;
~~~

Suppose the destination account UPDATE hits a deadlock. If the DBMS rolls back the entire transaction, the source account UPDATE has also been undone. Re-running only the destination account UPDATE would credit money without a corresponding debit if the application proceeds improperly.

On a DBMS that rolls back only the failed statement, the source account UPDATE might still remain in the transaction. Re-running only the destination account UPDATE and then committing could complete the transaction. However, that holds true only when the transaction is still valid, the earlier debit remains inside the same transaction, previously read conditions remain sound, and no error corrupted overall business consistency.

A concurrency error can invalidate those assumptions. Therefore, the retry decision must be based on **error type, transaction state, and business boundaries**, not solely on whichever SQL statement just failed.

## 2. Why is retrying a single statement usually wrong?

There are four main reasons.

### 2.1. The transaction may already be aborted or marked uncontinuable

Some DBMSs mark the entire transaction as failed after an error. All subsequent SQL statements are rejected until a rollback occurs. In that state, retrying a statement inside the same transaction cannot succeed.

For example, PostgreSQL returns SQLSTATE **25P02** stating that the current transaction is aborted. That is typically a consequence of an earlier error, not the root error to retry.

### 2.2. Earlier steps may have relied on stale data

Suppose a transaction reads a remaining limit of 500, performs a few operations, and then the final UPDATE hits a serialization failure. Meanwhile, another transaction modified the related data.

If you only re-run the final UPDATE, the application might still rely on the "500 remaining" decision computed from an old snapshot. A new transaction must re-read the inputs and re-evaluate the business conditions.

### 2.3. Part of the earlier changes may still remain in the transaction

Some DBMSs roll back the failed statement while keeping changes from earlier statements. If the application retries the whole code block or re-runs earlier statements without rolling back, it could debit money, increment counters, or create records twice within the same transaction.

Conversely, if the DBMS rolled back the entire transaction while the application assumes earlier steps survived, retrying only the final statement can leave missing or corrupted data.

### 2.4. The error may not be transient

If a statement fails due to a constraint, invalid input data, or insufficient permissions, re-sending the exact same statement usually just repeats the same error. Unlimited retries increase load and mask the true root cause.

## 3. Distinguishing statement-level errors from transaction-level errors

Consult DBMS documentation and specific error codes to know the scope affected by an error.

| Error type | Potentially affected scope | Common handling |
|---|---|---|
| Single-statement data/constraint error | Statement failed; transaction may still be active depending on engine | Fix data or roll back to a savepoint if business rules allow |
| Deadlock victim | Usually the chosen victim transaction is rolled back; exact details depend on engine | End transaction and retry the entire business unit |
| Serialization failure | Transaction cannot continue under current schedule/snapshot | Start a new transaction, re-read, and re-run the whole business unit |
| Lock wait timeout | May roll back statement or transaction depending on engine/configuration | Check transaction state; bounded retry if still appropriate |
| Connection lost during COMMIT | Commit outcome may be unknown to the client | Query by idempotency key or business reference before re-executing |

A statement returning an error does not automatically mean the entire transaction rolled back. Conversely, the database accepting another SQL statement does not prove it is business-safe to continue.

## 4. Behavior by DBMS

### 4.1. PostgreSQL: errors typically put the transaction into an aborted state

In PostgreSQL, an SQL error inside a transaction normally marks the current transaction as aborted. Subsequent statements are rejected with SQLSTATE **25P02** until the transaction is rolled back or rolled back to a savepoint created before the error.

Example:

~~~sql
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE account_id = 10;

-- Suppose this statement raises an error.
UPDATE account
SET balance = balance + 100
WHERE account_id = 20;

-- Re-running the failed statement directly in this transaction
-- will not recover the transaction.
UPDATE account
SET balance = balance + 100
WHERE account_id = 20;

COMMIT;
~~~

After the first error, the transaction is already marked failed. Standard handling:

~~~sql
ROLLBACK;
~~~

Then start a new transaction and re-run from the first data-reading step.

Two concurrency codes must be identified separately:

- **40P01:** deadlock detected.
- **40001:** serialization failure.

For **40001**, PostgreSQL requires the application to retry the entire transaction. Do not re-run only the last statement because prior decisions may have relied on a snapshot that is no longer valid.

A savepoint is an intentional exception: if a savepoint was created before a potentially failing operation, the application can execute `ROLLBACK TO SAVEPOINT` to restore the transaction to that point. However, a savepoint does not turn a serialization failure into a new transaction and does not refresh the snapshot. Never use it to bypass full-transaction retry when the error is a serialization failure.

### 4.2. MySQL InnoDB: deadlocks and lock timeouts have different rollback scopes

InnoDB automatically detects deadlocks and selects a victim transaction. The victim transaction is normally rolled back completely. The error usually has code **1213** and SQLSTATE **40001**. When encountering this error, the application should discard the current transaction and retry the entire business unit in a new transaction.

Lock wait timeouts differ from deadlocks. By default, InnoDB typically rolls back the timed-out statement; if **innodb_rollback_on_timeout** is enabled, a timeout can roll back the entire transaction. Therefore, you must know the actual configuration before assuming transaction state.

Example configuration check:

~~~sql
SELECT
    @@transaction_isolation,
    @@innodb_rollback_on_timeout,
    @@autocommit;
~~~

Code **1205** is typically a lock wait timeout. If the configuration rolls back only the statement, earlier changes may still sit inside the transaction. Retrying only the statement can be considered only when the application confirms the transaction is still valid and earlier steps remain sound. For multi-step dependent business flows, rolling back and re-running the entire transaction is usually easier to guarantee.

Do not treat **1213** and **1205** as the same error just because both involve locks.

### 4.3. SQL Server: checking transaction state after an error

SQL Server has multiple error classes and transaction behaviors. Some errors only fail the statement; some render the transaction uncommittable; deadlock victims are typically rolled back.

State can be inspected using **XACT_STATE()**:

| Value | Meaning |
|---:|---|
| **1** | An active committable transaction exists; business logic must still decide whether to continue |
| **-1** | An active transaction exists but is uncommittable; can only read or roll back the entire transaction |
| **0** | No active transaction exists |

Example:

~~~sql
BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE dbo.Account
    SET Balance = Balance - 100
    WHERE AccountId = 10;

    UPDATE dbo.Account
    SET Balance = Balance + 100
    WHERE AccountId = 20;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    SELECT
        ERROR_NUMBER() AS error_number,
        ERROR_MESSAGE() AS error_message,
        XACT_STATE() AS transaction_state;

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
~~~

**SET XACT_ABORT ON** causes many runtime errors to abort the transaction rather than rolling back only the statement. Handling should still inspect **XACT_STATE()** in the CATCH block. Deadlock victims typically receive error number **1205**; the victim transaction has already been rolled back by SQL Server.

If **XACT_STATE() = -1**, you cannot roll back to a savepoint to continue the rest of the work. You must roll back the transaction. If **XACT_STATE() = 1**, the transaction is technically committable, yet the application should proceed only if it knows exactly which statement rolled back and that prior business conditions remain valid.

### 4.4. Oracle: statement rollback does not mean transaction rollback

Oracle guarantees statement-level atomicity: if a statement fails, only that statement's changes are undone. Earlier successful statements in the transaction normally remain intact and the transaction can continue.

For instance, if the second UPDATE fails, Oracle can roll back the second UPDATE while keeping the first UPDATE uncommitted. This differs from PostgreSQL's default aborted state.

For deadlock **ORA-00060**, Oracle typically rolls back the statement that detected the deadlock to break the cycle; the entire transaction is not necessarily rolled back automatically. Locks acquired by earlier statements may still be held.

However, this does not mean simply retrying the individual statement is safe. If an earlier statement read data and made a decision based on old state, or the overall workflow requires atomicity, the application should still roll back and re-run the entire transaction.

**ORA-08177** indicates inability to serialize access in a SERIALIZABLE transaction. Treat this as a conflict requiring a fresh transaction and re-reading data across the whole business unit.

## 5. An example where a stale decision makes statement retry wrong

Suppose a customer may have no more than 10 open orders. The transaction runs:

~~~sql
BEGIN;

SELECT COUNT(*) AS open_count
FROM orders
WHERE customer_id = 77
  AND status = 'OPEN';

-- Application sees open_count = 9 and allows creating an order.

INSERT INTO orders (customer_id, status)
VALUES (77, 'OPEN');

UPDATE customer_summary
SET open_order_count = open_order_count + 1
WHERE customer_id = 77;

COMMIT;
~~~

Between checking and writing, another transaction may create the 10th order. An error on the final UPDATE or a concurrency conflict forces the current transaction to handle recovery.

If only the summary UPDATE is retried, the application might finish the operation based on the old decision that open orders were 9. If a new transaction re-reads, it can see 10 orders already exist and reject creating another one.

This is why retries must restart from the point where the business decision was made. When decisions depend on mutable data, that point is typically the start of the transaction.

## 6. Bad pattern: catching an error and re-running the statement in the same transaction

A common antipattern in code:

~~~java
connection.setAutoCommit(false);

try {
    debitSourceAccount(connection, sourceId, amount);

    try {
        creditDestinationAccount(connection, destinationId, amount);
    } catch (SQLException error) {
        if (isDeadlock(error)) {
            // Wrong: transaction may already be rolled back or in an error state.
            creditDestinationAccount(connection, destinationId, amount);
        } else {
            throw error;
        }
    }

    insertTransferLog(connection, sourceId, destinationId, amount);
    connection.commit();
} catch (SQLException error) {
    connection.rollback();
    throw error;
}
~~~

This code assumes that:

- The transaction remains active after the error.
- Only the credit statement was affected.
- The earlier debit statement still exists.
- The data underlying the transfer decision is still valid.
- Retrying the statement creates no duplicate effects.

Those assumptions fail across databases or error types. For InnoDB or SQL Server deadlock victims, the transaction may already be rolled back. For PostgreSQL, the transaction is aborted. For Oracle, a statement rollback can leave earlier steps intact, yet business logic must still be re-evaluated.

## 7. Good pattern: retry the entire transaction in a new transaction

For deadlocks or serialization failures, place the retry loop outside the transaction boundary.

Flow:

~~~mermaid
flowchart TD
    A["Start attempt"] --> B["Open new transaction"]
    B --> C["Read data and validate business rules"]
    C --> D["Execute all writes"]
    D --> E{"COMMIT succeeded?"}
    E -->|Yes| F["Return result"]
    E -->|No, retryable error| G["Rollback/end transaction"]
    G --> H{"Attempts left?"}
    H -->|Yes| I["Backoff with jitter"]
    I --> B
    H -->|No| J["Return error to caller"]
    E -->|Non-retryable error| K["Rollback and return error"]
~~~

Java example with JDBC:

~~~java
static <T> T executeWithRetry(
        DataSource dataSource,
        int maxAttempts,
        SqlWork<T> work) throws SQLException {

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                T result = work.execute(connection);
                connection.commit();
                return result;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        } catch (SQLException error) {
            if (!isRetryableConcurrencyError(error)
                    || attempt == maxAttempts) {
                throw error;
            }

            pauseWithBackoffAndJitter(attempt);
        }
    }

    throw new IllegalStateException("Unreachable branch");
}
~~~

**SqlWork** is an interface accepting a connection and executing the entire business operation:

~~~java
@FunctionalInterface
interface SqlWork<T> {
    T execute(Connection connection) throws SQLException;
}
~~~

Each iteration obtains a fresh connection from the pool and starts a new transaction. In some pools, the underlying physical connection may be reused; what matters is that the old transaction ended and the connection was reset to a clean state before reuse.

**work.execute()** must contain all reading, checking, and writing steps. Do not pass in a balance, inventory count, or decision computed during an earlier attempt for reuse.

**isRetryableConcurrencyError()** must classify by database vendor, SQLSTATE, and vendor code. Examples:

- PostgreSQL: **40P01** deadlock; **40001** serialization failure.
- MySQL InnoDB: **1213** deadlock; **1205** lock wait timeout handled per configuration and policy.
- SQL Server: **1205** deadlock victim; **3960** snapshot update conflict.
- Oracle: **60** for ORA-00060; **8177** for ORA-08177.

Do not retry every **SQLException**. Constraint violations, syntax errors, permission errors, or invalid input data generally must be treated as terminal failures.

## 8. Retrying with Spring: the loop must be outside the transaction boundary

With Spring, a common mistake is catching an exception inside the same **@Transactional** method and re-invoking business logic. The transaction may already be marked rollback-only; the subsequent call still runs inside the old transaction or ends with **UnexpectedRollbackException**.

Use **TransactionTemplate** so each attempt starts a fresh transaction:

~~~java
public OrderResult createOrderWithRetry(CreateOrderRequest request) {
    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return transactionTemplate.execute(status ->
                createOrderInsideTransaction(request)
            );
        } catch (RuntimeException error) {
            if (!isRetryableConcurrencyError(error)
                    || attempt == maxAttempts) {
                throw error;
            }

            pauseWithBackoffAndJitter(attempt);
        }
    }

    throw new IllegalStateException("Unreachable branch");
}
~~~

Here the retry loop wraps outside **transactionTemplate.execute()**. Each execution ends with a commit or rollback before the next attempt begins.

If combining **@Retryable** with **@Transactional**, verify interceptor ordering so each retry creates a new transaction. Also, internal calls within the same object can bypass Spring proxies; never assume self-invocation triggers a new transaction boundary.

## 9. When is retrying an individual statement reasonable?

Retrying a statement can be valid in controlled scenarios:

- The error affects only the current statement.
- The transaction remains in a continuable state.
- Earlier changes are still valid and have not rolled back.
- Inputs and prior decisions do not need to be re-read.
- Business rules allow continuing from the current point.
- The application has an explicit savepoint if local work needs undoing.

For example, an import encounters a duplicate on an optional row and business rules allow skipping that row. The application can create a savepoint before inserting the optional row, roll back to the savepoint on duplicate key, and proceed with the rest. This is deliberate local error handling, not retrying a deadlock or serialization failure.

A useful rule of thumb: if an error occurred because concurrent data changed, lean toward a new transaction. If the error is an anticipated local condition and the transaction remains valid, a savepoint may fit.

## 10. A savepoint is not a new transaction

A savepoint marks a point inside the current transaction. Rolling back to a savepoint undoes only changes after that point, while keeping the transaction and earlier changes.

~~~sql
BEGIN;

UPDATE import_job
SET status = 'RUNNING'
WHERE job_id = 55;

SAVEPOINT optional_step;

INSERT INTO optional_metadata (job_id, metadata_key, metadata_value)
VALUES (55, 'source', 'partner');

-- If only the optional operation hits a duplicate:
ROLLBACK TO SAVEPOINT optional_step;

-- The transaction can still continue with valid operations.
UPDATE import_job
SET status = 'COMPLETED'
WHERE job_id = 55;

COMMIT;
~~~

Keep in mind:

- A savepoint does not create a new snapshot.
- A savepoint does not erase decisions already made from an old snapshot.
- Not all transaction errors allow rolling back to a savepoint.
- SQL Server forbids rolling back to a savepoint when the transaction is uncommittable (**XACT_STATE() = -1**).
- PostgreSQL can recover a transaction to a savepoint after a statement error, yet serialization failures still require full-transaction retry.
- A savepoint does not bring an already rolled-back deadlock victim back to life.

Use savepoints for optional steps or anticipated local errors, not as a generic mechanism to retry failed transactions.

## 11. Batches and multi-statement runs: redefine retry boundaries

A batch may contain multiple statements. When a batch fails, **BatchUpdateException** may provide update counts, though how many statements executed and how the driver halts depend on the driver.

If the entire chunk is an atomic unit:

1. Catch the batch error.
2. Roll back the chunk's entire transaction.
3. Do not mark the chunk checkpoint complete.
4. If the error is retryable, start a new transaction and re-run the entire chunk.
5. Use unique keys or idempotency to guard re-execution.

Do not re-run only the statements presumed to have failed if earlier statements have dependencies or the batch rolled back more broadly.

If each row is independent and partial success is acceptable, record per-row outcomes and define clear resumption rules. Do not infer commit success from update counts; only commit confirms transaction completion per durability policy.

## 12. Do not blindly retry when COMMIT returns a connection error

A tricky case occurs when a client sends COMMIT and loses the connection before receiving the response. The client does not know whether the transaction committed.

If it re-runs the entire transaction with a new key, the application might create a duplicate order or payment. If it does not retry, the client may never receive a result even though the business action succeeded.

How to handle:

- Every critical business request carries a unique idempotency key or business reference.
- Persist the key and business result within the same transaction.
- When the connection drops at commit time, open a new connection and look up the key.
- If a completed result already exists, replay that result.
- Only re-execute per policy once certain no transaction committed.
- If state remains unclear, proceed to reconciliation; never generate a new logical request merely to get past a timeout.

Idempotency resolves uncertainty between database commit and client receipt of response. It complements transaction retry rather than replacing determining which transaction succeeded.

## 13. External side effects must sit outside the retry loop or be idempotent

Suppose a transaction creates an order, sends an email, and then hits a deadlock. If the application retries the entire method, the email may be sent twice even though the first database transaction rolled back.

Do not call external services inside a retryable transaction without deduplication. You can:

- Write an event to an outbox table in the same transaction as the order.
- Commit the transaction.
- Have a worker send the email or message post-commit.
- Use an event ID / idempotency key so consumers handle duplicates safely.

Transaction retries should repeat only changes that can roll back inside the database. External effects need separate boundaries and recovery mechanisms.

## 14. Backoff and retry limits

If multiple transactions deadlock and retry immediately, they can collide again on the exact same schedule. Backoff with jitter staggers retry timing and lowers the chance of repeated collisions.

Typical policy includes:

- A small, configurable maximum attempt count.
- Increasing wait times via exponential backoff.
- Random jitter.
- Bounding total retry duration by the request deadline.
- Respecting interrupts/cancellations.
- Logging attempt counts and original error codes.

Do not retry data errors, constraint errors, or programming bugs. Lock timeouts may be retried per specific policy; if timeouts reflect system overload, aggressive retries can worsen the condition.

## 15. Decision table: retry statement or transaction?

| Situation | Should you retry only the statement? | Handling |
|---|---|---|
| PostgreSQL **25P02** | No | Roll back transaction; find the earlier root error |
| PostgreSQL deadlock **40P01** | No | New transaction, re-run entire business operation |
| PostgreSQL serialization **40001** | No | New transaction, re-read and re-run entire business operation |
| MySQL InnoDB deadlock **1213** | No | New transaction and full retry |
| MySQL lock timeout **1205** | Only if transaction is confirmed valid and business rules allow | Check **innodb_rollback_on_timeout**; full rollback is usually simpler and safer |
| SQL Server deadlock victim **1205** | No | Transaction already rolled back; start new transaction |
| SQL Server **XACT_STATE() = -1** | No | Roll back entire transaction only |
| Oracle **ORA-00060** | Possible at statement scope, but not automatically business-safe | Evaluate prior state; usually retry entire business unit |
| Oracle **ORA-08177** | Should not | Roll back and re-run transaction from the beginning |
| Duplicate key on an optional step with savepoint | Possible | Roll back to savepoint and continue if business rules allow |
| Syntax or permission error | No | Fix root cause, do not retry |

This table is a recovery guide, not a substitute for checking actual transaction state and version-specific documentation.

## 16. Checklist when a statement fails

- [ ] Recorded the original SQLSTATE and vendor error code?
- [ ] Distinguished deadlock, serialization failure, lock timeout, and data error?
- [ ] Determined whether the DBMS rolled back the statement or the entire transaction?
- [ ] Is the current transaction still active, aborted, or uncommittable?
- [ ] Did earlier statements modify data or hold locks?
- [ ] Did earlier decisions rely on a snapshot or predicate that may be stale?
- [ ] When retrying, is a new transaction started when needed?
- [ ] Are all read, check, and write steps re-executed?
- [ ] Does the retry have limits, backoff, and jitter?
- [ ] Are external side effects idempotent or backed by an outbox?
- [ ] Are ambiguous COMMIT outcomes looked up by idempotency key?
- [ ] Are savepoints used only for local errors where the transaction remains valid?

When a statement fails, never assume you can re-run that statement inside the current transaction. The DBMS may have rolled back the whole transaction, marked it uncommittable, or kept earlier changes while rendering business decisions stale. For deadlocks and serialization failures, end the current transaction, start a fresh transaction, re-read data, and re-execute the entire business operation. Only retry an individual statement when you have verified the transaction remains valid, rollback scope is clear, and earlier steps remain sound; savepoints can assist local cases, but they do not replace a new transaction.
