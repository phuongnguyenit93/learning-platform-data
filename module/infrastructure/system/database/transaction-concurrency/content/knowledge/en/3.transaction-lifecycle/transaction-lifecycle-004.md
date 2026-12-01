# Transaction State After Statement Errors or Connection Failures

In systems with concurrent transactions, an SQL error does not just break the current statement: it can also affect **the entire transaction**, held locks, uncommitted changes, and whether the connection can still be used. In particular, when a connection drops right as `COMMIT` is sent, the application may **not know whether the transaction committed or not**. Confusing "an exception was thrown," "it rolled back," and "no commit acknowledgment was received" can cause data loss, duplicate orders, or double payments.

This lesson frames the problem within the database **transaction lifecycle**, focusing on two scenarios:

- **Statement errors:** syntax errors, constraint violations, deadlocks, serialization failures, timeouts, or other execution errors while the connection remains intact.
- **Connection failures:** network drops, database closing the session, process termination, pooled connections becoming invalid, or the client losing the response while a transaction is running or committing.

The core principle is separating **the state on the database side** from **what the client knows for certain**. Those two views can fall out of sync regarding the final outcome.

## 1. Reviewing Key Milestones in the Transaction Lifecycle

A typical transaction goes through these steps:

```text
Connection ready
      |
      | BEGIN / setAutoCommit(false)
      v
Executing transaction
      |
      +-- Statement succeeds ----> continue reading/writing
      |
      +-- ROLLBACK --------------> discard uncommitted changes
      |
      +-- COMMIT succeeds -------> changes confirmed
      |
      +-- Error occurs ----------> must determine how the database handled state
```

Before `COMMIT`, changes normally have not become durable transaction results. If the transaction rolls back, all changes made by that transaction are discarded (except side effects outside the transaction manager, such as HTTP calls or sent emails; those are not automatically undone).

For an open transaction, distinguish the following states:

| State / perspective | Meaning |
|---|---|
| **No active transaction** (*idle*) | Connection is ready to execute operations or start a new transaction. |
| **Active transaction** (*active / in transaction*) | Transaction is open; can read/write and holds uncommitted changes. |
| **Failed transaction** (*failed / aborted*) | Database marked the transaction unable to continue executing normal commands; must roll back or return to a valid savepoint, depending on the database. |
| **Committed** (*committed*) | Database confirmed the transaction; data is retained per the DBMS's guarantees. |
| **Rolled back** (*rolled back*) | Uncommitted changes within the rollback scope are discarded. |
| **Outcome unknown to client** (*outcome unknown / in doubt*) | Client lacks sufficient evidence to conclude whether the transaction committed or rolled back, typically due to losing the response during commit. |

**"Outcome unknown" is not necessarily an internal database state.** The database may have already finished committing or rolling back, while the application only knows it never received a response. This distinction is central to handling connection errors.

### Statement, transaction, and connection are three distinct scopes

- **Statement:** a single SQL command executed. A failed statement does not necessarily force the entire transaction to fail on every DBMS.
- **Transaction:** the unit that must commit or roll back together. A transaction can include many statements on the same connection.
- **Connection/session:** the communication channel to the database, which may carry an open transaction. When a session is actually closed, uncommitted transactions are normally rolled back by the database; however, the moment the database detects a dropped connection may be later than when the client detects the failure.

Therefore, when hearing "the `UPDATE` statement failed," the follow-up questions should be: **which database is used, was an explicit transaction open, what kind of error occurred, and is the connection still usable?**

## 2. After an SQL Error, What State Can the Transaction Be In?

Do not adopt a blanket rule that "every SQL error only rolls back the statement" or "every SQL error automatically rolls back the entire transaction." Different DBMSs handle errors differently; even the same DBMS handles different error types differently.

### 2.1. PostgreSQL: a normal error puts an explicit transaction into `aborted`

In PostgreSQL, after a statement error inside an explicit transaction (`BEGIN ...`), the transaction typically transitions to a **failed** state. The database rejects subsequent normal SQL statements until the application runs `ROLLBACK` or, if an appropriate savepoint was set, `ROLLBACK TO SAVEPOINT`.

Familiar error message:

```text
ERROR: current transaction is aborted,
commands ignored until end of transaction block
SQLSTATE: 25P02
```

Code `25P02` (*in_failed_sql_transaction*) indicates that **the transaction was already broken by an earlier error**. It is usually not the root cause. Look at the first error, such as `23505` for a unique constraint violation.

A PostgreSQL connection that is still alive after this error can be reused **after the transaction is rolled back**. Conversely, continuing to send `SELECT` or `UPDATE` inside a failed transaction only produces more `25P02` errors.

### 2.2. Per-statement auto-transactions differ from multi-statement transactions

When using *autocommit*, each standalone SQL statement is processed by the database as its own transaction (in the standard usage model):

```text
Statement 1 succeeds -> transaction 1 committed
Statement 2 fails    -> transaction 2 aborted/failed
Statement 3          -> independent transaction 3
```

**Statement 2 failing does not automatically undo Statement 1, which already committed.** This matters greatly if the business operation requires multiple statements to succeed or fail together: you must wrap them in an explicit transaction.

With JDBC, `Connection` defaults to `autoCommit = true`; calling `setAutoCommit(false)` places subsequent statements into one transaction until `commit()` or `rollback()`. Do not infer transaction boundaries merely from statements being called inside the same Java method.

### 2.3. MySQL InnoDB may roll back only the failing statement

For example, in MySQL InnoDB, a duplicate key error normally aborts **only the failing `INSERT` statement**, while the transaction can continue. A deadlock, on the other hand, usually causes InnoDB to pick one transaction as a victim and roll back **that entire transaction**. For lock wait timeouts, InnoDB's default configuration typically rolls back only the timed-out **statement**; depending on `innodb_rollback_on_timeout`, behavior can differ.

| Illustrative scenario | PostgreSQL inside an explicit transaction | MySQL InnoDB (typical behavior) |
|---|---|---|
| Duplicate key on `INSERT` | Transaction enters failed state; must roll back or recover via savepoint | Typically aborts statement; transaction remains active |
| Deadlock | Transaction aborted; must start a new transaction | Victim transaction is typically rolled back completely |
| Lock wait timeout | Statement may be aborted and transaction enters failed state | By default typically rolls back statement; can be configured to roll back entire transaction |
| Can subsequent commands run immediately after error? | No, if transaction is failed and unrecovered | Depends on error type and transaction state |

This table only describes common cases. When writing cross-database code, consult the documentation for your exact DBMS version, configuration, and driver. **A safe application-layer rule** is usually: if a mandatory step fails, proactively roll back the entire transaction and decide whether to retry or return an error in one clear place.

## 3. PostgreSQL Experiment: One Statement Error Affects Subsequent Statements

Create the sample table in PostgreSQL and run it once on a test database:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(14, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (id, balance)
VALUES (1, 1000.00), (2, 500.00);
```

Suppose the business flow transfers 100 from account 1 to account 2. Intentionally trigger a unique constraint error within the same transaction.

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 1;
-- Succeeds inside the transaction: balance of id=1 is now 900.

INSERT INTO accounts (id, balance)
VALUES (2, 999.00);
-- ERROR: duplicate key value violates unique constraint
-- SQLSTATE 23505

SELECT balance
FROM accounts
WHERE id = 1;
-- ERROR: current transaction is aborted
-- SQLSTATE 25P02
```

At this moment:

1. The first `UPDATE` ran successfully **within the transaction scope**, but has not committed.
2. `INSERT` failed because `id = 2` already exists.
3. The PostgreSQL transaction switched to failed; the subsequent `SELECT` cannot run normally.
4. The `UPDATE` that succeeded before the error **does not become committed data**.

Ending cleanly:

```sql
ROLLBACK;

SELECT id, balance
FROM accounts
ORDER BY id;
-- id=1: 1000.00
-- id=2:  500.00
```

After `ROLLBACK`, the connection returns to idle/ready state and all uncommitted changes are discarded.

### What if you try `COMMIT` on a failed PostgreSQL transaction?

When a transaction is in the aborted state, `COMMIT` **does not commit the changes made before the error**. PostgreSQL finishes by rolling back (in `psql`, the command tag typically prints `ROLLBACK`). Therefore, never treat "the application called `commit()`" as proof that data committed; verify the actual outcome returned by the database.

Good habit: if all required business steps cannot complete properly, **proactively call `ROLLBACK`** and return a contextual error rather than relying on how the database interprets `COMMIT` after a broken transaction.

### Errors from statement cancellation or timeout

PostgreSQL can report `SQLSTATE 57014` (*query_canceled*) when a statement is canceled, such as due to `statement_timeout`. Inside an explicit transaction, this error can also put the transaction into the failed state:

```sql
BEGIN;

SET LOCAL statement_timeout = '200ms';

SELECT pg_sleep(2);
-- ERROR: canceling statement due to statement timeout

SELECT 1;
-- ERROR: current transaction is aborted

ROLLBACK;
```

`statement_timeout` bounds single-statement execution time; it **does not replace** managing deadlines for the entire transaction or connection at the application layer. Other settings like `lock_timeout` and `idle_in_transaction_session_timeout` address different issues. Know exactly which timeout triggered before deciding the recovery scope.

## 4. Savepoint: Handling Local Errors While Keeping the Larger Transaction

Sometimes an operation is optional: you want to skip an error on a secondary step while preserving the main steps already done. PostgreSQL supports **savepoints** as a rollback marker *inside* a transaction.

```sql
BEGIN;

-- Main step: deduct 50 from account 1.
UPDATE accounts
SET balance = balance - 50
WHERE id = 1;

-- Place a marker before a step that may fail.
SAVEPOINT optional_step;

INSERT INTO accounts (id, balance)
VALUES (2, 123.00);
-- Duplicate key error; transaction is now failed.

-- Discard changes since the savepoint and restore command execution.
ROLLBACK TO SAVEPOINT optional_step;

-- Continue with valid steps.
UPDATE accounts
SET balance = balance + 50
WHERE id = 2;

RELEASE SAVEPOINT optional_step;

COMMIT;
```

Result if all remaining steps succeed: account 1 decreases by 50 and account 2 increases by 50; the failing `INSERT` is not kept.

Key points to understand:

- `SAVEPOINT` **does not create an independent transaction**. If the parent transaction eventually rolls back, every change in the parent transaction (including steps that succeeded after rolling back to the savepoint) is discarded.
- `ROLLBACK TO SAVEPOINT` only undoes changes after the savepoint and restores a runnable state, provided the error and connection state still allow it.
- `RELEASE SAVEPOINT` removes the marker; it **does not commit** data.
- You must create the savepoint **before** the risky statement. If no savepoint exists and the PostgreSQL transaction is already failed, you cannot add a savepoint afterward to rescue it.
- Severe errors that drop the connection or force the entire transaction to end cannot be recovered by a savepoint if the session is gone.

Savepoints are useful for steps that can tolerate local failure. Never use them to mask a mandatory business failure: if writing a transfer ledger entry or updating a balance is required, roll back the entire transaction when that step fails.

## 5. Concurrency Errors: Deadlocks and Serialization Failures

When multiple transactions run concurrently, some errors stem not from bad SQL but from **conflicts between transactions**.

### Deadlock

Suppose T1 updates account A and then needs a lock on B, while T2 updates B and then needs a lock on A:

```text
T1: holds lock A ----------------------> waits for lock B
                                       ^
                                       |
                                       |
T2: holds lock B ----------------------> waits for lock A

Each transaction waits for a lock held by the other.
```

The DBMS can detect the wait cycle and abort one transaction as a victim to release locks. PostgreSQL reports `SQLSTATE 40P01` (*deadlock_detected*). The aborted transaction must be re-executed **from the beginning** if the business operation still needs to run.

Ways to reduce deadlocks include acquiring resources in a consistent order (e.g., ascending ID), keeping transactions short, and avoiding unnecessary waits while holding locks. Yet even well-designed systems must handle errors that can still occur.

### Serialization failure

At `SERIALIZABLE` isolation, the database can detect concurrent transactions whose joint commit would violate equivalence to a serial schedule. PostgreSQL may abort one transaction with `SQLSTATE 40001` (*serialization_failure*).

For example, both T1 and T2 read the same on-call schedule and update **two different rows**, removing the last on-call doctor. This may not exhibit a direct write-write conflict on the same row, yet still conflicts on **the business condition that was read**.

When encountering `40001`, do not merely replay the final `UPDATE`. Retry **the entire transaction**, including reads and business checks, because the data used to make the earlier decision is no longer trustworthy for the new attempt.

```text
Attempt 1:
  BEGIN -> read data -> check rules -> write -> 40001 -> ROLLBACK

Attempt 2 (new transaction):
  BEGIN -> re-read data -> re-check -> write -> COMMIT
```

Retries need a max attempt limit, optionally short backoff with jitter under high contention, and guarantees that external side effects are not duplicated. Not every SQL exception is retryable: a duplicate key caused by truly duplicate input is usually a business error to return to the caller.

## 6. Connection Loss: Why the Client Does Not Always Know the Final Outcome

When a connection drops, the application may see `SQLException`, timeout, EOF, or driver/pool errors. However, **observing a connection error does not prove the transaction rolled back**.

Consider a transfer transaction:

```text
Client/JDBC                           Database
     |                                    |
     | BEGIN ---------------------------> |
     | UPDATE account A ----------------> |
     | UPDATE account B ----------------> |
     | COMMIT --------------------------> |
     |                          processing COMMIT
     |       X network drop / lost reply  |
     |                                    |
     | SQLException / timeout             |
```

At the moment the client loses the connection, there are at least two possibilities:

- The database **had not received or finished `COMMIT`**, and rolled back the transaction once the session truly ended.
- The database **committed successfully**, but the confirmation packet never reached the client.

Both can surface as a similar-looking exception in the application. Therefore, never automatically conclude "commit failed, so no data changed."

### Distinguishing connection-loss milestones

| Incident | What can be known | What should not be concluded |
|---|---|---|
| Connection lost while holding a transaction, **before sending commit** | Normally the DB rolls back the uncommitted transaction once it confirms the session closed | Do not assume locks are released instantaneously before the DB detects the dead connection |
| Connection lost **while sending/waiting for commit** | Client did not receive definite confirmation | Cannot deduce whether the transaction committed or rolled back |
| `COMMIT` clearly returned success | Client has commit confirmation per DB protocol/guarantees | Do not treat the transaction as unknown merely because the connection fails afterward |
| Connection pool reports broken connection | Must evict/recreate the connection per pool policy | The pool detecting a broken socket does not reveal the outcome of an in-flight commit |
| Connection error in autocommit mode while running a single SQL statement | Outcome of the implicit statement/transaction may be unknown | Never assume that because it was "just one SQL statement," no effect occurred |

A subtle detail: **the client can detect a network disconnect before the server does**. While the server still considers the session alive, the uncommitted transaction may keep holding locks or resources until the server detects the dead socket or a related timeout fires. Hence client-side timeouts and server-side cleanup do not always happen at the same instant.

### Is "called rollback" proof?

If `rollback()` returns success on **a still-valid connection for the right transaction**, that is useful feedback. But if `commit()` just threw an exception due to a dropped connection, calling `rollback()` afterward will usually also fail or never reach the original session. Even if a later rollback command were issued, **it cannot undo an already-completed commit**.

In particular, opening **a new connection** and calling `ROLLBACK` cannot roll back the old transaction: the old transaction belonged to a different session. A new connection only lets you **reconcile data state** or perform an independent compensating action if business rules allow.

## 7. How to Handle Uncertain `COMMIT` Outcomes

For retryable requests such as "transfer 200,000 VND" or "create order," a dangerous approach is:

```text
Send request -> timeout at commit -> immediately create another equivalent request
```

If the first request committed and only its response was lost, the second request can write a duplicate. This is the problem of **idempotency** (*safety when re-executing the same request*).

### Using a stable business identifier

Suppose every transfer operation carries a unique `request_id` generated by the application or client. The database stores a business record keyed by that unique ID:

```sql
CREATE TABLE transfer_requests (
    request_id UUID PRIMARY KEY,
    from_account BIGINT NOT NULL,
    to_account BIGINT NOT NULL,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    status TEXT NOT NULL
);
```

Inside **one transaction**, the application performs:

1. Insert `request_id` into a uniquely constrained request record.
2. Validate transfer conditions and update accounts.
3. Record the corresponding business outcome in the same transaction.
4. `COMMIT`.

If the commit response is lost, the application can reconnect and **query the authoritative data source** using the exact same `request_id`. If the record already committed, return the recorded outcome. If the earlier attempt never completed, a new attempt reuses **the same `request_id`**, so the unique constraint prevents creating two successful business transactions.

Real-world edge cases to handle:

- A `request_id` must bind to **the exact same request payload**; if the ID matches while the amount or recipient differs, return a conflict error rather than treating it as a valid retry.
- Not finding the record immediately after a timeout **is not sufficient proof** that the prior transaction did not commit: the old transaction might still be finishing, or the read might hit a lagging replica. Design synchronization/retries with unique keys, read from the primary or an appropriately consistent source, and apply wait/reconciliation policies.
- A unique constraint only protects an identifier saved in **the same transaction scope as the effect being deduplicated**. Saving the request ID in one transaction and debiting money in another without a clear protocol can still leave partial states.
- For external payment APIs outside the database, an SQL transaction cannot roll back the provider's action. Use provider-supported idempotency keys, reconcilable business outcomes, and an explicit state workflow.

### Transactional outbox and effects outside the DB

Suppose after creating an order, the system must publish an `OrderCreated` event to another service. Sending the event **before commit** risks a later rollback leaving the other service processing a "phantom order." Sending it **after commit** risks the process crashing before sending.

A common pattern is the *transactional outbox*: write both the order and the event record to be published inside **the same transaction**, committing them together; another process reads the outbox to publish the event afterward. Consumers still need duplicate/idempotent handling because redelivery can occur. This pattern bridges the gap between DB writes and event publishing, though it does not turn a distributed system into a single SQL transaction.

## 8. JDBC: Managing Transactions and Exceptions at the Right Boundary

In Java/JDBC, `SQLException` signals an error, yet the exception itself **does not convey the full transaction state**. Define clear transaction boundaries and handle rollbacks on pre-commit errors.

Example illustrating a simple operation using `DataSource`:

```java
public void transfer(DataSource dataSource,
                     long fromId,
                     long toId,
                     BigDecimal amount) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            try (PreparedStatement debit = connection.prepareStatement(
                    """
                    UPDATE accounts
                    SET balance = balance - ?
                    WHERE id = ? AND balance >= ?
                    """)) {
                debit.setBigDecimal(1, amount);
                debit.setLong(2, fromId);
                debit.setBigDecimal(3, amount);

                if (debit.executeUpdate() != 1) {
                    throw new SQLException("Source account missing or insufficient funds");
                }
            }

            try (PreparedStatement credit = connection.prepareStatement(
                    """
                    UPDATE accounts
                    SET balance = balance + ?
                    WHERE id = ?
                    """)) {
                credit.setBigDecimal(1, amount);
                credit.setLong(2, toId);

                if (credit.executeUpdate() != 1) {
                    throw new SQLException("Destination account missing");
                }
            }

            connection.commit();
        } catch (SQLException original) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                original.addSuppressed(rollbackFailure);
            }
            throw original;
        }
    }
}
```

Key takeaways from the example:

- `setAutoCommit(false)` places both update statements in the same transaction on the same connection.
- `UPDATE ... WHERE balance >= ?` enforces the balance check right in the database; checking affected row counts detects when preconditions fail.
- `rollback()` is appropriate cleanup on error; if `commit()` itself lost its response, **calling rollback in `catch` does not prove the transaction was aborted**. Production code needs `request_id` and the reconciliation flow from Section 7.
- `try-with-resources` closes resources even when exceptions occur. However, with a connection pool, calling `close()` on the handle typically **returns the connection to the pool** rather than immediately closing the TCP socket. Rely on a trusted pool/transaction manager to sanitize state before reusing connections.

This example focuses on transaction boundaries; real applications also need input validation, authorization, retry limits, global invariants, and handling for uncertain commit outcomes.

### Reading SQLSTATE codes properly

JDBC lets you extract SQLSTATE from the exception:

```java
catch (SQLException ex) {
    String sqlState = ex.getSQLState();
    // Classify according to the specific database/driver,
    // then decide rollback, retry, reconciliation, or returning an error.
    throw ex;
}
```

Notable PostgreSQL codes to remember:

| SQLSTATE | Meaning | Handling direction |
|---|---|---|
| `23505` | Unique constraint violation | Check business duplicates; roll back or revert to a savepoint in PostgreSQL |
| `23514` | Check constraint violation | Fix data/logic; do not blindly retry |
| `25P02` | Transaction is in failed state | Find root error; roll back or revert to a valid savepoint |
| `40P01` | Deadlock detected | Roll back and consider retrying the entire transaction |
| `40001` | Serialization failure | Retry the entire transaction with fresh reads |
| `57014` | Query canceled, possibly due to statement timeout | Identify cancellation cause; recover transaction per PostgreSQL semantics |
| Class `08` (e.g. `08006`) | Connection failure | Verify connection; if response lost at commit, treat outcome as unknown until reconciled |

**SQLSTATE is a clue for classification, not proof of commit/rollback.** Drivers can wrap exceptions in multiple layers, error codes are engine-specific, and network drops sometimes omit full SQLSTATE details. Logs should capture the root error, request ID, transaction phase, and observable metadata while avoiding sensitive data.

### Never reuse a broken connection

If the driver or pool flags a connection as invalid, let the pool evict or recreate it. For a PostgreSQL connection that is still alive with a failed transaction, roll back before reusing it. Do not treat the two cases as identical:

```text
Alive connection + failed transaction
    -> ROLLBACK / ROLLBACK TO SAVEPOINT if possible
    -> continue on valid connection

Broken connection / session gone
    -> discard that connection
    -> start a new transaction on another connection
    -> reconcile if prior commit outcome is unknown
```

## 9. Spring `@Transactional`: Can Exceptions Cause Rollback or Commit?

In Spring applications, the transaction manager manages transaction boundaries instead of manual JDBC:

```java
@Service
public class TransferService {

    @Transactional
    public void transferOnce(/* request id, account ids, amount */) {
        // Read/write database inside Spring-managed transaction.
        // If a mandatory step fails, let the exception propagate out
        // or explicitly mark rollback-only.
    }
}
```

Under Spring's common default configuration, a `RuntimeException` or `Error` crossing the `@Transactional` method boundary triggers a rollback; **checked exceptions** do not trigger rollback by default unless `rollbackFor` or an equivalent rule is configured. This policy is customizable.

Example requiring rollback on checked exceptions as well:

```java
@Transactional(rollbackFor = Exception.class)
public void applyOperation() throws Exception {
    // Business steps that must succeed or fail together.
}
```

A common mistake is catching an exception inside a transactional method and **swallowing it**:

```java
@Transactional
public void incorrectFlow() {
    try {
        repository.save(/* ... */);
    } catch (RuntimeException ex) {
        log.warn("SQL failed", ex);
        // Returns normally without deciding whether the transaction is still valid.
    }
}
```

If the database is PostgreSQL and the statement put the transaction into failed state, subsequent commands will hit `25P02`; at completion, the transaction cannot commit aborted changes. In another scenario, if the database still lets the transaction remain active, swallowing the error can cause earlier changes to commit **even though business logic intended to abort everything**.

To abort a transaction, let an appropriate exception cross the transaction boundary or deliberately mark it **rollback-only**. To ignore an error from an optional step, use a savepoint or a sub-transaction design matching your transaction manager's capabilities rather than assuming `catch` alone suffices.

Additionally, when retrying a transaction, each attempt must enter a **fresh transaction boundary**. With standard `@Transactional` proxy mechanics, direct internal calls between methods on the same object may bypass interception. A controllable structure places the retry loop in an outer layer and calls the transactional service method for **each attempt**.

### Ambiguous commit states in Spring

Even when the framework throws an exception during commit, the question "did the server commit before the connection dropped?" remains. The framework cannot deduce with certainty what the network protocol lost. Operations exposed to duplication still need idempotent designs and reconciliation using stable business keys.

## 10. Recovery Strategies by Failure Stage

Instead of classifying solely by exception name, record **which stage the error occurred in**.

| Stage | Example | Reasonable action |
|---|---|---|
| Before transaction starts | Failed to acquire connection from pool | Report error or retry connection per policy; no business transaction exists for that attempt yet |
| Executing SQL, connection alive | Constraint violation, bad SQL | Follow DB semantics: roll back entire transaction or `ROLLBACK TO SAVEPOINT` if appropriate |
| Lock contention / waiting | Deadlock, serialization failure | Roll back and consider retrying entire transaction with freshly read data |
| Connection lost before commit confirmation | Socket timeout, server closed connection | Discard broken connection; determine whether commit was sent or could have completed; reconcile via request ID |
| After sending `COMMIT`, no acknowledgment received | Network failure/timeout | Treat as **outcome unknown**; reconcile before creating a new business effect |
| `COMMIT` clearly acknowledged | Network drops on a subsequent request | Treat transaction as committed; do not roll back old transaction over a new connection |
| Rollback also fails | Connection dies during cleanup | Log cleanup failure, discard connection, and reconcile if commit was ever attempted |

### Implementable application flow

```text
Start request with stable request_id
                 |
                 v
          Open new transaction
                 |
                 v
      Read + validate + update data
                 |
       +---------+----------+
       |                    |
  Statement error      Eligible to commit
       |                    |
       v                    v
  Classify error         Send COMMIT
       |                    |
       |             +------+------+
       |             |             |
       v          ACK succeeds   No ACK
  Rollback (if       |             |
  still possible)    v             v
       |          Success    Outcome unknown
       |                           |
       v                           v
  Retry whole tx            Reconcile by request_id
  or return error           or idempotent retry
```

Three distinct outcome classes should be surfaced clearly to callers/APIs:

1. **Confirmed success:** commit evidence exists and results can be returned.
2. **Confirmed failure:** transaction was rolled back / not applied; can report error or allow a new operation.
3. **Pending reconciliation:** cannot confirm success or failure. Keep the same request ID for lookup or safe retry; do not automatically issue a new independent business command.

For financial APIs or actions that must never execute twice inadvertently, representing "processing / outcome unknown" is an essential business requirement, not merely an infrastructure error.

## 11. Operational Concerns: Held Locks, Pool Reuse, and Timeouts

Transaction failures can affect other requests even after the failing request has stopped.

### Transactions open too long

If an application holds a connection inside a transaction while waiting on external IO, user interaction, or a hung query, it can retain locks and old data versions longer than needed. Other transactions may block or deadlock. A one-way network drop can also leave the server unaware that the client gave up.

In PostgreSQL, you can monitor sessions in states like `idle in transaction`, transaction age, and lock waiters. Settings like `idle_in_transaction_session_timeout` help bound abandoned idle-in-transaction sessions; configure them carefully to match application behavior since timeouts close the session and force affected requests to recover.

### Returning connections to the pool

A connection pool typically holds **physical connections** and hands temporary handles to the application. Calling `close()` on a handle usually means returning it to the pool. The pool/transaction manager must ensure unfinished transactions are cleaned up and auto-commit, isolation, read-only, and session settings are reset appropriately before assigning the connection to another request.

If managing connections manually and forgetting to roll back a failed transaction, the next request may encounter `25P02` or unexpected session state. That is one reason to enforce consistent transaction boundaries and never swallow exceptions carelessly.

### Logging for investigation

A helpful error log usually records:

- **Request/operation ID** for reconciliation and deduplication.
- **Stage**: after BEGIN, reading/writing, sending COMMIT, received commit ACK, or rolling back.
- **Database and SQLSTATE/vendor code**, root exception, and any cleanup errors added as suppressed exceptions.
- **Whether the connection remains usable** and whether the transaction was marked rollback-only.
- **Retry attempt count**, start/end timestamps, and relevant wait/timeout details.

Never log passwords, connection strings with secrets, sensitive financial details, or full SQL parameters unnecessarily. The purpose of logging is to trace state and choose the right recovery path, not replicate private data.

## 12. Common Misconceptions

**"Getting an SQLException means the database rolled everything back."** False: the error might affect only one statement; prior autocommit statements already committed; a commit whose response was lost may even have succeeded.

**"Error `25P02` is the root cause."** Usually false: it signals that the PostgreSQL transaction already failed earlier. Find the first exception that broke the transaction.

**"Just catch the exception and keep running."** Only valid when you know the transaction state and recovery mechanism. In PostgreSQL, a failed transaction must roll back or revert to a savepoint.

**"Calling `ROLLBACK` after `commit()` fails definitely discards the data."** False if commit already completed before the response was lost. Rollback cannot undo a completed commit.

**"Opening a new connection lets you resume the old transaction."** False for standard SQL transactions. The old transaction belonged to the original session; on a new connection you must start a new transaction with freshly established reads and decisions.

**"Raising isolation eliminates all errors."** False: stronger isolation levels can actively reject a conflicting concurrent transaction and require retries. Isolation ensures correctness of committed transactions; it does not promise every transaction commits on its first try.

**"Not finding the request record after a timeout means the previous attempt definitely failed."** Not guaranteed: the prior transaction might still be running, uncommitted, or the read might come from a lagging replica. Reconciliation requires unique/idempotency keys and knowing your read source.

## 13. Reasoning Exercises

### Exercise 1: One error, two ways to handle it

In PostgreSQL, a transaction runs:

```sql
BEGIN;
UPDATE accounts SET balance = balance - 10 WHERE id = 1;
INSERT INTO accounts (id, balance) VALUES (2, 200);
SELECT balance FROM accounts WHERE id = 1;
COMMIT;
```

Suppose `id = 2` already exists. Describe the transaction state after `INSERT`, the outcome of `SELECT`, and whether the first `UPDATE` is committed. Then modify the scenario with a savepoint placed right before `INSERT` and explain which statements are needed to continue safely.

### Exercise 2: Same error type, different DBMS

In MySQL InnoDB, a duplicate key error may roll back only the statement. If a business flow consists of five SQL statements that all must succeed, should the application run the last three statements and commit? Distinguish **the database allowing the transaction to continue** from **the business logic allowing the transaction to continue**.

### Exercise 3: Transfer timeout at `COMMIT`

A transfer request has `request_id = R123`. Both accounts were updated; the client calls `COMMIT` and gets a connection error before seeing a response. Write two possible schedules: one where the transaction committed and one where it rolled back. Why does sending a new request with `request_id = R124` risk transferring money twice?

### Exercise 4: Serialization retry

Two `SERIALIZABLE` transactions both read an on-call schedule and allow doctors to take leave. One transaction is aborted by PostgreSQL with `SQLSTATE 40001`. Why is re-running only the final `UPDATE` wrong? Which reads and condition checks must re-run in the new transaction?

### Exercise 5: Spring and rollback

A `@Transactional` method catches a `RuntimeException` thrown by a repository, logs it, and returns normally. Analyze both cases: PostgreSQL where the transaction is already failed, and another DBMS that keeps the transaction active after a statement error. How should the flow be fixed so a failed mandatory business operation never commits halfway?

## Conclusion

Handling transactions after errors must start with the question **"what state was actually confirmed, and on which side?"** A statement error can break the entire transaction or only the statement, depending on the database and error type. In PostgreSQL, a failed explicit transaction usually requires `ROLLBACK` or `ROLLBACK TO SAVEPOINT` before continuing. Deadlocks and serialization failures may require retrying **the entire** transaction anew.

Connection loss, especially losing the response to `COMMIT`, is a different problem: the database may have committed without the client knowing. Proper design therefore requires clear transaction boundaries, connection cleanup, database-specific error classification, bounded retries, **idempotent request identifiers**, and a reconciliation workflow. These measures keep business invariants intact even amid concurrent transactions, failing statements, or network disruptions.
