# Classifying Business Errors, Constraint Errors, and Transient Concurrency Errors

When a transaction fails, the application needs to decide whether to return an error to the user, fix the input data, re-read the state, or re-run the entire transaction. This decision depends on the **cause of the error**, not merely on which SQL statement raised the exception.

In transaction processing, errors can be divided into three main categories:

1. **Business errors:** operations that are invalid according to application rules, such as insufficient balance or an already closed order.
2. **Constraint errors:** written data violates integrity rules enforced by the database, such as unique keys, foreign keys, or CHECK constraints.
3. **Transient concurrency errors:** a transaction cannot complete because it conflicts with another transaction or had to wait on lock resources, such as a deadlock, serialization failure, or lock timeout.

These three categories have different handling strategies. Business errors typically require returning a meaningful business result; constraint errors require identifying which data or relationship was violated; transient concurrency errors may be suitable for bounded retries. Retrying every exception easily leads to infinite loops, traffic spikes, and repeated side effects.

## 1. Why Classify Errors?

Suppose an API processes a money transfer command. A request can fail for several reasons:

- The account does not exist or the balance is insufficient: a business condition is not met.
- The transaction code has already been used: a unique constraint violation, or a duplicate request that needs to be recognized by an idempotency key.
- Two concurrent transactions update the same account and one becomes a deadlock victim: a concurrency conflict that can be retried.

If the application handles all three cases with the same retry loop, it will repeat work that cannot succeed even though the input data has not changed. For example, retrying a withdrawal request when the balance is still insufficient does not solve the problem. Conversely, if it immediately returns an error on a deadlock, the application may reject an operation that only failed transiently and would succeed on the next attempt.

A sensible handling flow:

```text
Transaction fails
        |
        v
Identify SQLSTATE / vendor code / constraint
        |
        v
Classify by cause
        |
        +---- Business error ----------------> Return business result
        |
        +---- Constraint error --------------> Identify constraint and data
        |                                      -> return error or handle conflict
        |
        +---- Transient concurrency error ---> Rollback transaction
                                               -> backoff
                                               -> re-run entire transaction
        |
        +---- Other / unknown error ---------> Log, handle according to policy
```

Classification must rely on structured error codes from the driver/DBMS and the business context. Do not classify merely by searching for words like `duplicate`, `timeout`, or `deadlock` in error messages, because messages can change across versions and locales.

## 2. Business Errors

Business errors occur when a request fails to satisfy rules that the application must uphold. The database may not have raised any technical error; the application actively rejects the operation after checking the data or current state.

Examples:

- A user requests to withdraw 500,000 VND while the available balance is only 300,000 VND.
- An order has already transitioned to `SHIPPED`, so it cannot be canceled through the normal workflow.
- The contract end date is earlier than the start date.
- The user does not have permission to perform the operation on the resource.
- A discount code has expired according to business time.

These errors are typically represented by application-defined error codes, such as `INSUFFICIENT_BALANCE`, `ORDER_ALREADY_SHIPPED`, `INVALID_DATE_RANGE`, or `COUPON_EXPIRED`.

### 2.1. Why Are They Usually Not Retried?

A retry simply re-runs the same request with similar data and conditions. If the business condition remains unchanged, the next attempt will usually continue to fail.

Example:

```java
if (account.getAvailableBalance().compareTo(amount) < 0) {
    throw new BusinessException("INSUFFICIENT_BALANCE");
}
```

The application should return a clear business error so the client can modify the request or wait for another event. It should not automatically retry a withdrawal request multiple times when the balance is insufficient.

### 2.2. Business Conditions Must Be Checked Inside the Transaction

A business check performed before a transaction can become stale before the write occurs. For example, the application reads the balance and decides to allow a withdrawal; another transaction can withdraw funds between the read and the write.

For conditions tied directly to a single row, embed the condition into the write statement:

```sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
```

The application checks the number of updated rows. If zero rows were updated, the request could not be executed; the cause may be that the account does not exist or the balance is insufficient. An additional read inside an appropriate transaction can distinguish the two outcomes if the API requires separate messages.

This allows the database to check the condition and perform the update as a concurrently coordinated write operation. For rules involving multiple rows or multiple tables, an appropriate transaction, constraint, lock, or isolation level is needed; a single read before the transaction is not enough to protect that rule.

### 2.3. Not Every Business Error Is a SQL Error

For example, `ORDER_ALREADY_SHIPPED` is typically detected by the application when reading the order status. It does not necessarily correspond to any SQLSTATE. The service layer should have stable business error codes, independent of database vendor codes.

A unique violation can also be translated into a business error. For instance, when registering an already existing username, the database reports a unique constraint violation; the API can translate that error into `USERNAME_ALREADY_TAKEN`. The technical cause is a constraint error, while the presentation to the user is a business result. These two perspectives do not conflict: technical classification informs retry decisions, while business classification builds appropriate responses.

## 3. Constraint Errors

A constraint is an integrity rule declared in the database. It protects data even when multiple applications, batch jobs, or different SQL statements write to the table concurrently.

Common constraint types:

| Constraint | Rule | Violation example |
|---|---|---|
| `PRIMARY KEY` | Each row has a unique and non-null primary key | Inserting two rows with the same `customer_id` |
| `UNIQUE` | Value or column combination must be unique per DBMS rules | Creating two accounts with the same normalized email |
| `FOREIGN KEY` | Referenced value must point to a valid parent row | Inserting an order with a non-existent `customer_id` |
| `NOT NULL` | Required column must have a value | Writing `NULL` to a required `email` |
| `CHECK` | Value must satisfy a check expression | Writing `quantity = -3` when CHECK requires non-negative |

When a constraint is violated, the database rejects the statement or transaction according to DBMS rules. The application needs to know which constraint was violated and which input data was involved.

### 3.1. Unique Violation

Example:

```sql
CREATE TABLE account (
    account_id BIGINT PRIMARY KEY,
    email      VARCHAR(255) NOT NULL UNIQUE
);

INSERT INTO account (account_id, email)
VALUES (1, 'lan@example.test');

INSERT INTO account (account_id, email)
VALUES (2, 'lan@example.test'); -- unique violation
```

If the email already exists, retrying the exact same `INSERT` with the same data will not resolve the error. The application can:

- Return `EMAIL_ALREADY_REGISTERED`.
- Re-read the existing account if business logic allows linking or updating.
- Use UPSERT if the requirement is genuinely insert-if-absent/update-if-present.
- For an idempotency key, check whether this is a request that was already processed previously.

Do not automatically turn every unique violation into an UPSERT. The violation may occur on a unique key other than the business key the application intended to use; updating the wrong row can corrupt data.

### 3.2. Foreign Key Violation

Example:

```sql
INSERT INTO orders (order_id, customer_id)
VALUES (9001, 404);
```

If customer `404` does not exist, the database rejects the insert. This error usually indicates an invalid input reference or an incorrect data creation order.

In a multi-transaction workflow, sometimes the parent row is being created concurrently and the child transaction runs first. If the application knows clearly that this is a transient situation that can occur due to processing order, it may re-read/delay/retry under a bounded policy after checking the parent transaction state. However, blindly retrying a foreign key violation is usually unhelpful: if the parent ID truly does not exist, the error will repeat.

### 3.3. Check and NOT NULL Violations

Example:

```sql
CREATE TABLE inventory (
    sku      VARCHAR(40) PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);

INSERT INTO inventory (sku, quantity)
VALUES ('A-17', -5); -- CHECK violation
```

If the input data is `-5`, retrying changes nothing. An appropriate data or business error should be returned. If the application believes the data is valid yet the database rejects it, check for discrepancies between application validation and schema constraints.

### 3.4. Constraints as the Last Line of Defense

Data validation at the application layer provides early, user-friendly messages, but it does not replace constraints. Two requests can check the same condition concurrently before writing. A unique constraint or foreign key is what protects integrity under contention.

A safe workflow typically combines:

1. Application-level validation to return clear feedback.
2. Transactions to group related changes.
3. Database constraints to protect data against every write path.
4. Specific constraint exception handling to map to responses or business flows.

## 4. Transient Concurrency Errors

Transient concurrency errors occur when a transaction cannot proceed due to interaction with another transaction. After the competing transaction finishes or the system chooses a different execution order, the same operation can succeed.

Common types:

- **Deadlock:** two or more transactions wait for resources held by each other, forming a wait cycle. The DBMS typically picks one transaction as a victim and rolls it back to break the cycle.
- **Serialization failure:** the DBMS detects a concurrent schedule that cannot be accepted under the required isolation level, so it aborts a transaction.
- **Lock wait timeout:** a transaction waits for a lock longer than the configured duration and is denied from continuing.
- **Snapshot/update conflict:** a transaction attempts to write to a version already modified by another transaction under the DBMS's snapshot/isolation rules.
- **Resource busy/lock unavailable:** an operation requests an immediate lock, but the resource is currently locked or the `NOWAIT` policy prohibits waiting.

These errors can be retried, but only after the current transaction has been rolled back or brought to a valid state to start a new transaction.

## 5. Deadlocks and How to Handle Them

Suppose two transactions update two accounts in opposite order:

```text
T1                              T2
---------------------------     ---------------------------
BEGIN                           BEGIN
UPDATE account A                UPDATE account B
holds lock A                    holds lock B
                                UPDATE account A -> waits for T1
UPDATE account B -> waits for T2
```

T1 waits for lock B held by T2; T2 waits for lock A held by T1. Neither transaction can proceed. The DBMS detects the deadlock and selects one transaction as the victim.

The application receives a deadlock error from the aborted transaction. Typical handling:

1. Roll back the failed transaction as required by the DBMS/driver.
2. Wait for a short interval with jitter.
3. Start a new transaction.
4. Re-read the data and re-execute the entire business operation.
5. Stop after the maximum number of retries; if it still fails, return a retryable error or record it for later processing.

One measure to reduce deadlocks is to require all flows that update multiple accounts to acquire them in the same order, for example always locking the account with the smaller ID first. This does not eliminate all deadlocks, but reduces the likelihood of transactions holding resources in opposing orders.

Do not merely re-run the final `UPDATE` statement after a deadlock. Previously read data and decisions may no longer be valid; the entire transaction must be re-run with a fresh snapshot/state.

## 6. Serialization Failures and Snapshot Conflicts

At the `SERIALIZABLE` isolation level, the DBMS may detect a concurrent execution schedule that is not equivalent to any serial order. When that happens, one transaction is aborted to preserve correctness.

For example, two transactions both read a rule "at least one doctor is on call" and then each disables a different doctor's on-call status. If both commit, the rule is violated. SSI or serializable validation mechanisms can detect the dependency and abort one transaction.

A serialization failure does not mean the input data is wrong. It indicates that this execution could not commit under the current concurrent schedule. The application can re-run the transaction, read the fresh state, and make a new decision.

In PostgreSQL, SQLSTATE `40001` indicates a serialization failure. PostgreSQL also uses `40P01` for deadlock detected. In SQL Server, a snapshot update conflict typically has error code `3960`; a deadlock victim has code `1205`. MySQL/InnoDB returns code `1213` for deadlock and commonly uses SQLSTATE `40001`. These codes are product-specific examples; applications should verify against the exact DBMS version and driver in use.

## 7. Lock Timeout Is Not the Same as Deadlock

A deadlock is a wait cycle; a lock timeout means a transaction has waited longer than the allowed duration. When a timeout occurs, the transaction holding the lock might still be running legitimately but slowly, or a session might be hung for a long time.

For example, T1 updates a row and then performs additional work before committing. T2 wants to update the same row and has to wait. If the wait time exceeds the configuration, T2 receives a lock timeout.

A lock timeout may be suitable for retry after a waiting period, but the cause must be examined:

- If the lock-holding transaction is running normally and nearly finished, retrying immediately may collide again.
- If the lock-holding transaction is hung or the application forgot to commit/rollback, repeated retries only increase load.
- If the timeout is configured very short, the system may generate many errors even for fleeting contention.
- If the statement uses `NOWAIT`, a lock unavailable error is an immediate policy result, not evidence of a broken database.

Monitor transaction duration, blocker sessions, lock wait duration, and timeout counts. Retries should use backoff and limits, while also addressing the root cause of holding locks too long if that is the main issue.

## 8. Common Error Codes by DBMS

The codes below help identify error categories. They do not replace the documentation for the specific DBMS version, driver, or framework in use.

### 8.1. PostgreSQL

| SQLSTATE | Meaning | Common category | Suggested handling |
|---|---|---|---|
| `23505` | `unique_violation` | Constraint | Check unique key; return business error or handle conflict intentionally |
| `23503` | `foreign_key_violation` | Constraint | Check parent record and data creation order |
| `23514` | `check_violation` | Constraint | Fix data/logic; do not retry blindly |
| `23502` | `not_null_violation` | Constraint | Provide required value or fix mapping |
| `40001` | `serialization_failure` | Transient concurrency | Roll back and retry entire transaction |
| `40P01` | `deadlock_detected` | Transient concurrency | Roll back and retry with backoff; review lock acquisition order |
| `55P03` | `lock_not_available` | Concurrency/lock policy | Check `NOWAIT`/lock timeout; retry only if policy allows |
| `57014` | `query_canceled` | Cancellation/timeout | Determine whether caused by user cancel, statement timeout, or admin; do not retry by default |

PostgreSQL normally marks a transaction as being in an error state after a failed statement. The application must roll back the transaction or roll back to an appropriate savepoint before continuing to use that transaction. For serialization failures, PostgreSQL documentation recommends re-running the entire transaction so reads and decisions are refreshed.

### 8.2. MySQL / InnoDB

| Error code | Name/meaning | Common category | Suggested handling |
|---:|---|---|---|
| `1062` | Duplicate entry | Constraint | Identify unique index; handle duplicate per business logic/UPSERT |
| `1452` | Cannot add or update child row | Constraint | Check foreign key and parent record |
| `3819` | Check constraint violated | Constraint | Fix data or logic |
| `1213` | Deadlock found | Transient concurrency | Roll back transaction and retry with backoff |
| `1205` | Lock wait timeout exceeded | Transient concurrency | Check blocker and configuration; handle transaction per actual state |

MySQL/InnoDB normally rolls back the entire victim transaction when a deadlock is detected. For lock wait timeouts, by default InnoDB usually rolls back only the timed-out statement, while rolling back the entire transaction depends on settings such as `innodb_rollback_on_timeout`. Applications must not assume both error types leave the same transaction state; perform an explicit rollback according to application policy before retrying.

### 8.3. SQL Server

| Error code | Meaning | Common category | Suggested handling |
|---:|---|---|---|
| `2601` | Duplicate key in unique index | Constraint | Identify index and handle duplicate |
| `2627` | PRIMARY KEY or UNIQUE constraint violation | Constraint | Return business error or handle conflict intentionally |
| `547` | FOREIGN KEY/CHECK or related constraint violation | Constraint | Identify specific constraint from message/metadata |
| `1205` | Deadlock victim | Transient concurrency | Victim transaction is rolled back; retry entire transaction |
| `1222` | Lock request timeout | Transient concurrency/policy | Check transaction state and blocker before retrying |
| `3960` | Snapshot isolation transaction aborted due to update conflict | Transient concurrency | Start a new transaction and re-read data |

In SQL Server, the application should check `XACT_STATE()` after an error to know whether the transaction is still committable, in an uncommittable state, or no longer exists. Some errors render a transaction uncommittable; in that case, it must be rolled back before starting new work. Do not continue writing in an errored transaction just because the next statement can still be sent.

### 8.4. Oracle Database

| Error code | Meaning | Common category | Suggested handling |
|---|---|---|---|
| `ORA-00001` | Unique constraint violated | Constraint | Identify constraint and handle duplicate |
| `ORA-02291` | Parent key not found | Constraint | Check foreign key parent record |
| `ORA-02290` | Check constraint violated | Constraint | Fix data or logic |
| `ORA-00060` | Deadlock detected | Transient concurrency | Statement fails; roll back per transaction policy then retry appropriate unit of work |
| `ORA-08177` | Cannot serialize access for this transaction | Transient concurrency | Retry transaction under serializable isolation |
| `ORA-30006` | Resource busy; acquire with WAIT timeout expired | Concurrency/lock wait | Check blocker and timeout policy |

Oracle normally rolls back the failing statement, but not every error automatically rolls back the entire transaction. The application must explicitly decide whether to roll back the current transaction or use a savepoint to recover partial work. For deadlocks and serialization failures, retries must start from a valid transaction boundary.

## 9. Distinguishing Errors by Code and Context

Do not rely solely on a generic code if that code can appear in multiple situations. For example:

- SQLSTATE class `23` in PostgreSQL indicates an integrity constraint violation; subcodes like `23505` or `23503` must be read to know the constraint type.
- SQLSTATE `40001` generally denotes transaction rollback due to serialization/deadlock depending on the DBMS, yet vendor codes still help distinguish the specific cause.
- MySQL lock wait timeout uses SQLSTATE `HY000` along with error code `1205`; looking only at the generic SQLSTATE may not be sufficient.
- SQL Server and Oracle often require combining the vendor error number with transaction state and statement context.

A classifier should examine at least:

1. Vendor/database product and version.
2. SQLSTATE if provided by the driver.
3. Vendor error code.
4. Constraint name or resource name if available.
5. Whether the current transaction has rolled back, is still active, or is uncommittable.
6. The type of operation and business rule being executed.

Error messages should only be used for logging/diagnostics or supplemental context, not as the primary key for retry logic.

## 10. Retry Decisions: When to Retry and When Not To?

| Error type | Auto-retry? | Typically appropriate action |
|---|---|---|
| Insufficient balance, closed order, expired coupon | No | Return business error; wait for user or business condition change |
| Unique violation due to existing username | No | Return `USERNAME_ALREADY_TAKEN` or handle duplicate as required |
| Foreign key missing parent record | Usually no | Check referenced data and data creation order |
| Check/NOT NULL violation | No | Fix input data or mapping |
| Deadlock victim | Possible | Roll back, backoff, bounded retry of entire transaction |
| Serialization failure | Possible | Start new transaction, re-read and re-run entire logic |
| Lock wait timeout | Conditional | Identify blocker, transaction state, and timeout policy before retrying |
| User canceled query | No by default | Respect cancellation; do not automatically re-run canceled work |
| Connection lost during commit | Unknown | Handle ambiguous commit outcome with idempotency/reconciliation |

A unique violation sometimes appears when two requests create the same resource concurrently. If the business requirement is "create once, duplicate requests receive the same result," use an idempotency key or intentional UPSERT/`DO NOTHING`. This is conflict handling by design, not unconditional retry.

## 11. How to Retry the Entire Transaction?

For deadlocks or serialization failures, the safe approach is usually to re-run the entire transactional unit of work. Do not simply resend the last SQL statement, because previously read data may have changed.

Pseudocode:

```text
for attempt in 1..MAX_ATTEMPTS:
    begin new transaction
    try:
        read current data
        validate business conditions
        perform all writes
        commit
        return success

    catch error:
        rollback if transaction is still active

        if error is a retryable concurrency error
           and attempt < MAX_ATTEMPTS:
            wait with exponential backoff and jitter
            continue

        throw mapped error
```

A conceptual Java example:

```java
Result executeWithRetry(Command command) {
    int maxAttempts = 4;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return transactionTemplate.execute(status -> {
                // Entire logic is re-executed in a new transaction.
                Account account = repository.findForUpdate(command.accountId());
                validateBusinessRules(account, command);
                repository.apply(command);
                return Result.success();
            });
        } catch (RuntimeException ex) {
            if (!isTransientConcurrencyError(ex) || attempt == maxAttempts) {
                throw mapToApplicationError(ex);
            }

            sleepWithBackoffAndJitter(attempt);
        }
    }

    throw new IllegalStateException("Unreachable");
}
```

This is pseudocode. In a real application, `transactionTemplate.execute` must genuinely open a new transaction on each call. Do not place a retry loop inside a transaction that has already been marked rollback-only or lost validity.

### 11.1. Backoff and Jitter

If multiple requests hit a deadlock and immediately retry, they can collide again in lockstep. Exponential backoff gradually increases the wait time; jitter adds a random offset so requests do not retry simultaneously.

Example base wait times:

```text
attempt 1: 50 ms  + jitter
attempt 2: 100 ms + jitter
attempt 3: 200 ms + jitter
attempt 4: stop, return error
```

Cap the maximum wait time and total request deadline. Retries should not extend past how long the client will wait or exceed the service's SLA.

### 11.2. Retries Must Be Bounded

Never retry indefinitely. Configure:

- Maximum number of attempts.
- Minimum/maximum backoff and jitter.
- Total allowed duration for the request.
- List of retryable errors per DBMS/driver.
- Metrics on retry counts, final errors, and post-retry success rate.

If errors spike, investigate contention, overly long transactions, resource access order, indexes, and system load rather than simply increasing the retry count.

## 12. Ensure Rollback Before Retrying

One difference across DBMSs is the transaction state after a statement fails.

| DBMS | Notable behaviors |
|---|---|
| PostgreSQL | A statement error typically puts the transaction into an aborted state; `ROLLBACK` or rolling back to a savepoint is required before continuing |
| MySQL/InnoDB | Deadlocks usually roll back the entire victim transaction; lock wait timeouts roll back the statement by default, configurable to roll back the entire transaction |
| SQL Server | Depending on the error and `XACT_ABORT`, the transaction may remain active or become uncommittable; check `XACT_STATE()` |
| Oracle | Many errors roll back the statement; the transaction may continue, but the application still needs to choose an appropriate rollback/savepoint |

Because of these differences, a data access layer must not assume "an exception means the transaction has rolled back." Use the transaction manager/framework properly, check state when necessary, and ensure connections are not returned to the pool in a failed transaction state or holding unintended locks.

If a constraint error occurs inside a multi-step transaction, rolling back the entire transaction is usually the safe choice unless the application uses pre-designed savepoints. Savepoints allow rolling back partial work in certain cases, but cannot be used to make every error continuable; in particular, you must understand the rules of the DBMS and transaction manager.

## 13. Ambiguous COMMIT Outcomes and Connection Errors

A case that must be separated is when the client loses connection right while sending `COMMIT`. The application may not know whether the transaction committed on the server or not. This is not simply a concurrency error that can be immediately retried.

```text
Client sends COMMIT
       |
       v
Database commits successfully
       |
       +---- response is lost on the network
       |
       v
Client receives connection error / timeout
```

If the client re-runs the transaction when the previous attempt actually committed, the operation may be executed twice. For order creation, payment capture, or transaction issuance, this can have serious consequences.

Handling approach:

1. Use a unique idempotency key for each business request.
2. Record the processing result and idempotency key in the same transaction as the business change.
3. When the commit outcome is unknown, query the state using the idempotency key to determine whether the previous transaction was recorded.
4. Only re-run the operation if it can be proven the previous attempt was not applied or the operation is designed to be idempotent.
5. For side effects outside the database, use a transactional outbox and idempotent consumers to avoid duplicate event emission.

Do not classify every network/timeout error as a transient concurrency error. Some infrastructure errors may be retryable, but unknown commit outcomes require reconciliation before re-execution.

## 14. Transaction Boundaries and External Side Effects

Retrying the entire transaction means code inside the transaction may run multiple times. If that code sends an email, calls a payment API, or writes external files before committing, a retry may repeat side effects.

Unsafe example:

```text
BEGIN
  update order
  call email service
  deadlock -> rollback

RETRY
  update order
  call email service again
  commit
```

The email may have been sent on the first attempt even though the database transaction rolled back. On retry, the customer receives two emails.

Instead, store the intent to emit an event in the same transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = :order_id;

INSERT INTO outbox_event (event_id, event_type, payload, created_at)
VALUES (:event_id, 'ORDER_PAID', :payload, CURRENT_TIMESTAMP);

COMMIT;
```

A separate worker reads the outbox after commit and dispatches the event. The consumer still needs idempotency because messages may be redelivered. This pattern prevents transaction retries from sending emails/messages before the data is committed.

## 15. Designing an Application-Layer Error Mapper

A maintainable architecture typically separates three layers:

| Layer | Responsibility |
|---|---|
| Database/driver adapter | Reads SQLSTATE, vendor code, constraint name, and transaction state |
| Transaction policy | Decides which errors to retry, roll back, back off, or stop |
| Application/domain layer | Maps errors to business codes and API responses |

Example internal classification type:

```java
enum FailureKind {
    BUSINESS,
    CONSTRAINT,
    TRANSIENT_CONCURRENCY,
    UNKNOWN
}
```

A PostgreSQL adapter can map `23505` to `CONSTRAINT`, and `40001` and `40P01` to `TRANSIENT_CONCURRENCY`. A SQL Server adapter can use vendor codes `1205` or `3960` for concurrency errors, and `2601`/`2627` for unique violations. Avoid leaking all vendor codes into the domain layer; keep DBMS-specific logic inside the adapter.

The business layer can map a specific constraint to a user-friendly error:

```text
PostgreSQL 23505 + constraint uq_customer_email
        |
        v
Application error: EMAIL_ALREADY_REGISTERED
        |
        v
HTTP 409 Conflict
```

A different constraint can be mapped to a different error. Code `23505` alone is insufficient to conclude it is the email; the actual constraint/index causing the error must be identified.

## 16. Logging and Metrics for Diagnostics

Logs should help determine the root cause without exposing sensitive data. Useful fields:

- Transaction/request ID and appropriately masked or hashed idempotency key.
- Business operation name and statement type.
- DBMS, version, SQLSTATE, and vendor error code.
- Constraint name or related resource/index if available.
- Transaction attempt, retry count, and backoff duration.
- Transaction state after the error and rollback outcome.
- Transaction hold duration, lock wait duration, and blocker if provided by the DBMS.
- Final outcome: succeeded after retry, business error, constraint error, or retries exhausted.

Metrics should be separated:

| Metric | What to observe |
|---|---|
| `business_rejection_count` | Requests rejected by business rules |
| `constraint_violation_count` | Unique/FK/CHECK/NOT NULL violations by constraint |
| `deadlock_count` | Number of transactions chosen as deadlock victims |
| `serialization_failure_count` | Number of transactions aborted due to serialization |
| `lock_timeout_count` | Number of lock waits exceeding timeout |
| `transaction_retry_count` | Total retries and retries per request |
| `retry_success_rate` | Rate at which retried executions succeed |
| `unknown_commit_outcome_count` | Number of requests losing connection or timing out during commit |

Lumping everything into a single `database_error_count` metric makes it hard for operations teams to tell whether to fix validation, schema, queries, transaction duration, or retry policy.

## 17. Common Classification Mistakes

**Retrying every exception.** This repeats business and constraint errors that cannot resolve on their own. Retry only the defined list of transient concurrency errors.

**Treating every duplicate key as a deadlock or transient error.** A unique violation is usually a deterministic outcome of current data. Only handle it via UPSERT/idempotency if business logic allows.

**Treating every timeout as a lock timeout.** Timeouts can originate from the client, query execution, network, or lock waiting. Identify the timeout source before retrying.

**Retrying only the SQL statement that threw the exception.** Previous reads may already be stale. For serialization failures/deadlocks, you usually must roll back and re-run the entire transaction.

**Assuming a statement error always rolls back the transaction.** Rules differ across PostgreSQL, MySQL, SQL Server, and Oracle. Check transaction state and roll back appropriately.

**Turning every constraint violation into a generic 400 error.** Some errors may represent a conflict with an existing resource (409), invalid data (422), or an internal bug where the application violated an invariant. Map according to API semantics.

**Retrying after an ambiguous COMMIT outcome.** If the previous attempt committed, re-running the operation can create duplicate side effects. Use idempotency keys and reconciliation.

## 18. Practical Decision Workflow

When a transaction fails, the following sequence can be applied:

1. Collect SQLSTATE, vendor code, constraint/resource name, and transaction state.
2. If the error was intentionally raised by the application due to a business rule, return the business code; do not auto-retry.
3. If the error belongs to the constraint group, identify the specific constraint and inspect input data or existing state. Only use UPSERT/re-read when that is a defined business behavior.
4. If the error is a deadlock, serialization failure, or snapshot conflict, roll back the transaction and re-run the entire logic in a new transaction with bounded attempts.
5. If the error is a lock timeout or lock unavailable, inspect the blocker, timeout policy, and transaction state before deciding to retry.
6. If the connection was lost during commit, determine the outcome via idempotency key/reconciliation before re-running.
7. If the error is unrecognized, do not retry indefinitely; log fully and fall back to general error handling.
8. Monitor metrics by category to tune schema, queries, transaction duration, and retry policy.

## 19. Key Takeaways

A business error indicates that the request does not satisfy application rules; usually a meaningful result should be returned so the caller can modify the request or wait for business conditions to change. A constraint error indicates that the database protected integrity and rejected the data; the constraint and related data must be identified, followed by returning an error or handling the conflict intentionally. A transient concurrency error indicates that the current execution could not complete in that contention state; it can be retried after rollback, backoff, and re-reading data in a new transaction.

Proper classification prevents the application from retrying operations guaranteed to fail, prevents giving up too early on temporary conflicts, and prevents executing a transaction twice when the commit outcome is uncertain. This is the foundation for building a reliable transaction policy and consistent error responses for users.
