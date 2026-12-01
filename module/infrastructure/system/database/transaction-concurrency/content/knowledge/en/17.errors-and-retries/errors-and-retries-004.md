# Creating a New Transaction and Re-Reading Data Before Each Attempt

When the database reports a deadlock or serialization failure, a transaction usually cannot proceed as if nothing happened. The entire transaction may have rolled back, a single statement may have rolled back, or the connection may be in an errored state. If the application merely re-runs the final SQL statement using previously read data, it may continue relying on an old snapshot and repeat the same conflict.

The safe way to retry is to **terminate the failed transaction, start a new transaction, re-read the necessary data, recompute business decisions, and re-execute the entire sequence of operations**. Each attempt must have a clear transaction boundary. The input data for the new attempt must come from the latest database state visible under the isolation level.

Retries are not a cure for every error. Only retry recoverable transient errors, cap the number of attempts, and ensure external side effects outside the database are not executed repeatedly. This article focuses on Java applications working with MySQL InnoDB and PostgreSQL.

## 1. Why Must a New Transaction Be Created?

A transaction provides a consistent boundary for reads and writes. Depending on the isolation level, a transaction may continue using a previously established snapshot. If an operation fails due to a concurrency conflict, re-running a statement in the same transaction does not necessarily produce a fresh view of the data.

For example, two transactions transfer money between two accounts simultaneously:

```text
Initial: account A = 500, account B = 300

Transaction T1 reads A=500, B=300
Transaction T2 reads A=500, B=300

T1 calculates A=400, B=400
T2 calculates A=450, B=350

T1 writes and COMMITs
T2 hits a deadlock or serialization failure
```

After T2 fails, the application must not simply resend the two `UPDATE` statements with the values `450` and `350` calculated from the old read. Doing so could overwrite T1's result and break the semantics of the transfer operation.

The next attempt must start a new transaction and re-read:

```text
Transaction T3 (new attempt)
    |
    v
BEGIN
    |
    v
Re-read A and B from database
    |
    v
Check balance and business rules
    |
    v
Recalculate new balances
    |
    v
UPDATE A and B
    |
    v
COMMIT
```

T3 can see A=400, B=400 and recalculate results based on that state. If the business condition is no longer satisfied, such as insufficient balance, the application returns a business error instead of trying to apply the stale result.

## 2. Retrying the Entire Atomic Unit of Work

A transaction may consist of multiple interdependent steps:

1. Read the current balance or state.
2. Validate business conditions.
3. Calculate new values.
4. Update one or more rows.
5. Insert an audit record or related business state.
6. Commit.

If step 4 encounters a deadlock, you cannot assume you only need to re-run step 4. The read and calculation steps from the first attempt may already be stale. If the transaction was rolled back, all changes within that transaction must be re-executed in the new attempt.

```text
Wrong: retry a single statement with stale data

BEGIN
  SELECT ... -> data X
  compute from X
  UPDATE ... -> deadlock
  retry UPDATE using result computed from X

Right: retry the entire transaction

Attempt 1: BEGIN -> SELECT -> compute -> UPDATE -> deadlock -> ROLLBACK
Attempt 2: new BEGIN -> new SELECT -> recompute -> UPDATE -> COMMIT
```

The new transaction must encompass the entire operation requiring atomicity. Do not allow part of the previous attempt's updates to commit and then re-run the rest of the business logic as if nothing happened.

## 3. Why Must Data Be Re-Read Before Each Attempt?

### Old Snapshots May No Longer Be Suitable

At `REPEATABLE READ`, a transaction can use the same snapshot for multiple consistent reads. In PostgreSQL, `REPEATABLE READ` and `SERIALIZABLE` maintain a transaction-level snapshot. In MySQL InnoDB, consistent reads under `REPEATABLE READ` typically reuse the read view established on the first read.

If the old transaction failed, the data it read earlier is not a valid basis for continuing calculations. Starting a new transaction lets the database establish a fresh snapshot according to the configured isolation level.

### State May Have Changed After the Initial Read

Between the initial read and the retry, another transaction may have:

- Updated balances, inventory quantities, or order statuses.
- Deleted rows the application is processing.
- Inserted new rows changing aggregation conditions or lock ranges.
- Modified an entity's version.
- Completed a business operation making the original request invalid.

Re-reading allows the application to evaluate business rules against the fresh state. If conditions are no longer met, the new attempt must conclude with the appropriate business outcome.

### Re-Read Dependent Data as Well

Do not re-read only the last updated row. If the decision depends on multiple tables, aggregate balances, credit limits, inventory statuses, or configuration, re-read all relevant data inside the new transaction.

For example, checking a credit limit requires re-reading both the current debt balance and the applicable limit. Re-reading only the invoice row while keeping an old limit in memory can still lead to wrong decisions.

## 4. Distinguishing Transaction Retry from Statement Retry

Some errors only roll back the current statement; others cause the entire transaction to roll back or be marked uncontinuable. The application needs to know the transaction state after an error before deciding.

| Scenario | Common state | Appropriate action |
|---|---|---|
| MySQL InnoDB deadlock (1213) | InnoDB picks a victim and rolls back the transaction | Start a new transaction, re-read, and re-run the entire unit of work |
| MySQL InnoDB lock wait timeout (1205) | Default usually rolls back the statement; configuration can roll back the whole transaction | Check transaction state; roll back completely and retry whole transaction if classified as transient |
| PostgreSQL serialization failure (`40001`) | Transaction is aborted and requires rollback | Roll back, start a new transaction, and re-run the entire transaction |
| PostgreSQL deadlock (`40P01`) | One transaction is aborted to break the cycle | Roll back and retry the entire transaction |
| Constraint violation | Data or constraint rule violation | Normally do not retry as-is; fix data or return business error |
| Syntax or permission error | Persistent error until code/config changes | Do not auto-retry |

Not every lock timeout should be retried endlessly. If the blocker does not finish, each attempt may just wait for the timeout and fail again. Investigate the blocking cause and enforce a bounded retry budget.

## 5. Java JDBC Pattern: Each Attempt Uses a New Transaction

The following example illustrates a retry structure for a money transfer operation. Each iteration obtains a connection, starts a transaction, re-reads both accounts, checks the balance, writes changes, and commits. When a retryable error occurs, the transaction is rolled back and the connection is closed before waiting for the next attempt.

```java
public void transfer(
        DataSource dataSource,
        long fromId,
        long toId,
        BigDecimal amount
) throws SQLException, InterruptedException {
    int maxAttempts = 4;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                Account from = loadAccount(connection, fromId);
                Account to = loadAccount(connection, toId);

                if (from.balance().compareTo(amount) < 0) {
                    throw new InsufficientFundsException();
                }

                updateBalance(connection, fromId, from.balance().subtract(amount));
                updateBalance(connection, toId, to.balance().add(amount));

                connection.commit();
                return;
            } catch (SQLException | RuntimeException failure) {
                rollbackQuietly(connection, failure);

                if (!isRetryable(failure) || attempt == maxAttempts) {
                    throw failure;
                }
            }
        }

        sleepWithBackoff(attempt);
    }
}
```

This is a structural skeleton; `loadAccount`, `updateBalance`, `rollbackQuietly`, `isRetryable`, and `sleepWithBackoff` need to be implemented per driver and application. The core point is that `loadAccount()` is called again inside each retry iteration, after the previous attempt's connection/transaction has ended.

### Consistent Lock Ordering

The transfer example should update accounts in ascending ID order to reduce deadlock likelihood when two requests transfer in opposite directions:

```java
long firstId = Math.min(fromId, toId);
long secondId = Math.max(fromId, toId);

Account first = loadAccount(connection, firstId);
Account second = loadAccount(connection, secondId);

// Calculate and write in the same order across all flows.
```

The calculation logic still needs to track which account is the source and which is the destination. Consistent access ordering only reduces wait cycles; it does not replace balance checks and business correctness.

### Do Not Hold a Connection During Backoff

In the example, the `try-with-resources` block finishes before `sleepWithBackoff()`. This returns the connection to the pool while waiting. Do not keep a connection or transaction open during backoff, because doing so can exhaust the connection pool and continue holding database resources.

If `commit()` throws an error due to a lost connection, the commit outcome may be uncertain: the server might have committed while the client never received the response. This is a special case and should not automatically be treated as a rollback to re-transfer funds. The idempotency section below explains how to handle this.

## 6. Classifying Retryable Errors

Do not write `catch (Exception e) { retry(); }`. Doing so can repeat programming bugs, data errors, authentication errors, configuration issues, or business errors.

### MySQL

- Error code `1213`, SQLSTATE `40001`: deadlock. Usually suitable for retrying the entire transaction after rollback.
- Error code `1205`: lock wait timeout. Can be retried with limits after rolling back the transaction, but investigate blockers if it recurs.
- Lost connection or communication error at commit time: commit state may be unknown. Reconcile using an idempotency key or business identifier.

### PostgreSQL

- SQLSTATE `40001`: serialization failure. Retry the entire transaction.
- SQLSTATE `40P01`: deadlock detected. Retry the entire transaction after the failed transaction is rolled back.
- SQLSTATE `55P03`: lock not available, commonly seen with `NOWAIT`. Can be retried if business logic allows waiting and retries are bounded.
- SQLSTATE `57014`: query canceled, possibly due to statement timeout or manual cancellation. Do not auto-retry without identifying the cause.

Example classification by SQLSTATE and vendor code in JDBC:

```java
boolean isRetryable(SQLException exception) {
    for (SQLException current = exception;
         current != null;
         current = current.getNextException()) {

        String state = current.getSQLState();
        int vendorCode = current.getErrorCode();

        if ("40001".equals(state) || "40P01".equals(state)) {
            return true;
        }

        // MySQL lock wait timeout: only retry after rolling back the transaction.
        if (vendorCode == 1205) {
            return true;
        }
    }
    return false;
}
```

This is only a starting example. SQLSTATE `40001` can represent serialization failure in PostgreSQL and deadlock in MySQL. Verify your driver's error codes, distinguish timeouts per database, and add conditions per operation type. Do not put connection errors at commit time into a simple retry list without a mechanism to verify the commit outcome.

## 7. Backoff and Attempt Limits

If many clients retry simultaneously right away, they can trigger another load spike and keep contending. Backoff spaces out attempts over time. Jitter adds randomness so clients do not wake up simultaneously.

A bounded exponential backoff strategy:

```text
delay = min(maxDelay, baseDelay * 2^(attempt - 1))
sleep  = random(0, delay)
```

Example with `baseDelay = 50 ms`, `maxDelay = 800 ms`:

| Next attempt | Max delay range before jitter |
|---:|---:|
| 2 | 50 ms |
| 3 | 100 ms |
| 4 | 200 ms |
| 5 | 400 ms |
| 6 onward | 800 ms |

Attempts must be finite. A business operation with a 2-second SLA cannot retry 10 times with a 5-second lock wait each time. Coordinate `maxAttempts`, statement timeout, transaction timeout, and request deadline.

Example delay function with jitter:

```java
private void sleepWithBackoff(int attempt) throws InterruptedException {
    long baseMillis = 50L;
    long maxMillis = 800L;
    int exponent = Math.min(attempt - 1, 10);

    long cap = Math.min(maxMillis, baseMillis * (1L << exponent));
    long delay = ThreadLocalRandom.current().nextLong(cap + 1);
    Thread.sleep(delay);
}
```

In systems with deadlines, delay must be capped by the remaining request time budget. Once the budget runs out, return an appropriate error instead of continuing to retry.

## 8. Retrying in Spring: The Retry Loop Must Sit Outside the Transaction Boundary

A common mistake in Spring is placing the retry loop inside a single `@Transactional` method:

```java
@Transactional
public void updateWithRetry() {
    for (int attempt = 1; attempt <= 3; attempt++) {
        try {
            // read and write
        } catch (RuntimeException ex) {
            // retry within the same transaction
        }
    }
}
```

This is not a safe structure. If the transaction has already been marked rollback-only or the database aborted it, re-running inside the same scope does not create a new transaction. At commit time, Spring may throw `UnexpectedRollbackException` or the database may reject subsequent statements.

Place the retry coordinator outside the transaction and invoke a separate transactional unit of work for each attempt:

```java
public final class TransferRetryService {
    private final TransferTransactionService transactionService;

    public void transfer(TransferCommand command) {
        for (int attempt = 1; attempt <= 4; attempt++) {
            try {
                transactionService.transferOnce(command);
                return;
            } catch (RuntimeException failure) {
                if (!isRetryable(failure) || attempt == 4) {
                    throw failure;
                }
                backoff(attempt);
            }
        }
    }
}
```

```java
@Service
public class TransferTransactionService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void transferOnce(TransferCommand command) {
        // Re-read data inside this transaction.
        // Validate business rules and write all changes.
    }
}
```

`transferOnce()` must be called through a Spring proxy for `@Transactional` to take effect. If the coordinator and transactional method reside in the same object and are called via `this.transferOnce()`, self-invocation bypasses the proxy.

`REQUIRES_NEW` creates a separate transaction and suspends the current transaction if one exists. Ideally the retry coordinator does not sit inside an outer transaction; if an outer transaction exists, it might still hold locks or snapshots throughout the retry period and keep causing blocking. With Spring Retry, also ensure interceptor ordering is configured so each retry crosses a new transaction boundary rather than retrying inside a failed transaction.

## 9. Every Attempt Must Recompute Business Decisions

Re-reading data only makes sense if the application uses the fresh data to recompute the outcome. Do not read fresh data and still apply values calculated from the previous attempt.

Inventory deduction example:

```java
@Transactional
public void reserveOnce(long productId, int requestedQuantity) {
    Inventory inventory = repository.findById(productId)
        .orElseThrow(ProductNotFoundException::new);

    if (inventory.getAvailable() < requestedQuantity) {
        throw new InsufficientStockException();
    }

    inventory.setAvailable(
        inventory.getAvailable() - requestedQuantity
    );
}
```

Each call to `reserveOnce()` must load the entity inside the persistence context of the new transaction. Do not pass an entity loaded from a previous attempt into the transactional method and reuse it. If the entity is cached or held in an old persistence context, it may contain stale state.

With JPA, each new transaction usually needs a fresh persistence context, or must ensure entities are reloaded in the current context. Do not use an `EntityManager` already in an errored state to continue operations after an optimistic lock/serialization failure. Let the transaction end and create an appropriate context for the new attempt.

## 10. Do Not Repeat External Side Effects Outside the Database

A transaction may fail after the application has already sent an email, called a payment API, published a message, or written a file. A database rollback cannot automatically undo side effects that already happened externally.

Dangerous example:

```text
BEGIN
  UPDATE orders
  send "order confirmed" email
  INSERT payment_record
  -> deadlock
ROLLBACK

Retry:
  UPDATE orders
  send email a second time
  INSERT payment_record
  COMMIT
```

The customer may receive a confirmation email even though the first transaction rolled back, and then receive another email on retry. With payments or external APIs, repeated calls can create duplicate transactions.

### Recording the Intent to Send in the Same Transaction

A common approach is using a transactional outbox. The business transaction records the state change and an outbox event in the same commit:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE id = :order_id;

INSERT INTO outbox_events(event_id, event_type, aggregate_id, payload)
VALUES (:event_id, 'ORDER_CONFIRMED', :order_id, :payload);

COMMIT;
```

A separate worker reads the outbox and dispatches events after commit. If the transaction rolls back, neither the business change nor the outbox event exists. If the worker resends due to a network error, the consumer or target service still needs idempotency to handle duplicate messages.

Do not send emails or call external APIs directly during each attempt before commit, unless that operation has an idempotency mechanism and is explicitly designed for retries.

## 11. Idempotency and Cases Where COMMIT Success Is Unknown

There is a harder scenario than deadlock: the application sends `COMMIT`, the database commits successfully, but the connection breaks before the client receives the response. The client does not know whether the transaction committed or not.

If the application treats it as a rollback and re-executes the operation, it may create duplicate side effects. This is not the normal deadlock victim case; the commit status is **unknown from the client's perspective**.

For APIs that can be retried, use a unique idempotency key for a single business request:

```sql
CREATE TABLE processed_requests (
    request_key VARCHAR(100) PRIMARY KEY,
    result_json JSON,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Inside the transaction, the application records `request_key` and the business outcome. If the key already exists, it returns the recorded outcome instead of executing the business logic again. Recording the key and applying the business change must occur in the same transaction to avoid a state where the key is saved but the operation did not commit, or vice versa.

The idempotency key needs to be generated stably at the request level, not regenerated for each internal retry. If the client resends the same request after a timeout, the server recognizes it as the same operation.

## 12. Cases That Should Not Be Automatically Retried

Do not retry as-is if:

- Syntax errors, mapping bugs, or programming errors cause the exact same statement to always fail.
- Constraint violations occur due to invalid data, such as a duplicate key outside a designed idempotency flow.
- The user lacks permissions or the target object does not exist.
- Business rules are no longer satisfied after re-reading, such as insufficient balance or an order that already changed state.
- Timeouts are caused by a long-lived blocker without a load-shedding mechanism or total wait cap.
- The commit outcome is unknown and the system lacks idempotency/reconciliation.
- The operation has non-repeatable external side effects outside the database.

An optimistic lock conflict does not always call for automatic retry either. If two people edit a form concurrently, the application may need to show the new changes and ask the user to merge rather than silently overwriting with old content.

## 13. Logging and Observing Retries

Retries can mask transient concurrency errors, so without logging it is difficult for operations teams to tell whether the system is experiencing frequent deadlocks or serialization failures.

Each attempt should log non-sensitive details:

- Request ID or idempotency key.
- Business operation type and related entity identifiers.
- Current attempt number and maximum attempts.
- SQLSTATE, vendor error code, and error classification.
- Transaction duration, backoff duration, and total request duration.
- Final outcome: success, business conflict, or retry budget exhausted.

Do not log full sensitive payloads or confidential SQL parameters. Use metrics to track retry rates, deadlocks, serialization failures, lock timeouts, and budget-exhausted requests. A sustained increase in retry rate may signal a need to fix lock ordering, indexing, or transaction size.

## 14. Standard Retry Workflow

```text
Receive business request
        |
        v
Generate stable request/idempotency key
        |
        v
Open new transaction
        |
        v
Re-read all dependent data
        |
        v
Validate and recompute business rules
        |
        v
Perform all database changes
        |
        v
COMMIT succeeded?
     /        \
   Yes         No
    |           |
    v           v
Return       Classify error
result          |
         Retryable and attempts left?
             /          \
           Yes           No
            |             |
            v             v
      ROLLBACK/close  Return appropriate error
      transaction     and log
            |
            v
      Backoff + jitter
            |
            v
      New transaction
```

Read and calculation steps must reside inside the new transaction. Backoff happens after the old transaction has ended and connection resources have been returned.

## 15. Retry Implementation Checklist

1. Identify retryable errors using specific SQLSTATE/vendor codes.
2. Determine whether the transaction was rolled back completely, statement-rolled-back, or marked aborted.
3. Ensure each new attempt crosses a fresh transaction boundary.
4. Re-read all data and versions that business decisions depend on.
5. Recompute conditions and write values; never reuse stale entities or computed results.
6. Retry the entire atomic unit of work, not just the last SQL statement.
7. Configure finite attempt counts, backoff, jitter, and deadlines.
8. Do not hold connections or transactions while waiting during backoff.
9. Move emails, messages, and external APIs after commit or protect them with outbox/idempotency.
10. Handle unknown commit outcomes using request keys and reconciliation mechanisms.
11. Emit metrics/logs for retry counts, error types, and final outcomes.
12. Test with two or more concurrent transactions to verify retries read fresh data and do not produce duplicate side effects.

## 16. Self-Check

**Why shouldn't you retry only the last UPDATE statement after a deadlock using values computed from the previous read?**

Because another transaction may have modified the data. Stale values can overwrite newer state or violate business rules. You need to start a new transaction, re-read, and recompute.

**PostgreSQL returns SQLSTATE `40001`. What should the application do?**

Roll back the failed transaction, start a new transaction, re-read data, and re-run the entire unit of work if retry attempts remain.

**Why might a retry loop inside a single `@Transactional` method fail to create a new transaction?**

Because iterations may still execute inside the same transaction already marked rollback-only or aborted by the database. The retry loop must sit outside the transaction boundary, calling a separate transactional method via a proxy for each attempt.

**Should every exception be retried?**

No. Only retry classified transient errors. Data, permission, syntax, and business rule errors require separate handling.

**If `COMMIT` loses its response due to a network error, can you assume the transaction rolled back?**

No. The database may have committed while the client never received the acknowledgment. An idempotency key or status reconciliation is required before re-running the business operation.

**Where should side effects like sending emails take place?**

Usually after commit, via an outbox or idempotency mechanism so rollbacks/retries do not create duplicate emails or messages.

Safe retries rest on one principle: **every attempt is a new transaction with re-read data and recomputed decisions**. Combining error classification, explicit rollback, bounded backoff, and side-effect idempotency enables applications to recover from concurrency conflicts while preserving business correctness.
