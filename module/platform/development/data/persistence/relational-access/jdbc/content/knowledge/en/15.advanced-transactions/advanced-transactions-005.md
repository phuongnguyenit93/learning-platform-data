# Designing Transaction Ownership When Multiple DAOs Are Called Together

> **Chapter:** Advanced Transactions  
> **Context:** A Java application using **JDBC** with `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` to coordinate multiple CRUD operations on a relational database.

Suppose a money transfer request needs to call `AccountDao` to debit the sender's balance, call `AccountDao` again to credit the recipient, and then call `TransferDao` to record the history. If recording the history fails, both balance updates must be **rolled back together**. When each DAO opens its own connection, runs SQL, and commits, the application can leave data in an inconsistent state.

The core issue is **transaction ownership**: which component decides to start, commit, roll back, and end the transaction, and which components merely participate by running SQL on a provided connection? With plain JDBC, a clean design typically places ownership in the **service/use case** orchestrating the entire business flow, while DAOs handle only SQL and data mapping.

This lesson guides you through designing that contract, implementing across multiple DAOs on **the same `Connection`**, handling errors in the right order, distinguishing savepoints from nested transactions, and testing full rollback capability. Examples use Java 17+, standard JDBC, and a PostgreSQL schema; differences related to SQL dialects, isolation, pools, and drivers are noted explicitly.

## 1. Defining Transaction Boundaries from Business Invariants

Start by asking: *Which changes must succeed or fail as a single unit?*

For an internal single-database money transfer, the related changes are:

1. Verify sufficient funds and debit the source account's balance.
2. Credit the destination account's balance.
3. Insert a transfer history record with the request identifier.
4. Confirm success to the client only after all changes have committed.

If any operation fails, the database must return to its state before the request. Therefore, the transaction boundary covers **all three write operations**, not ending after each individual DAO.

| Organization approach | What happens if the history DAO fails? | Assessment |
|---|---|---|
| Each DAO opens a connection and runs with `autoCommit=true` | Both balance updates may already be committed | Does not satisfy atomicity |
| Each DAO opens its own transaction and commits | Separate transactions cannot be rolled back by the service's transaction | Does not satisfy atomicity |
| Service opens **one connection**, disables auto-commit, calls the DAOs, then decides commit/rollback | All three SQL statements reside in the same DBMS transaction | Suitable model |
| Service A calls microservice B over HTTP | A's transaction does not span B's database | Needs a distributed model; not solved by passing a JDBC connection |

**Distinguish business scope from connection scope.** A typical JDBC transaction is bound to **one connection to one database**. Sharing the same `DataSource` does not imply sharing the same transaction: two calls to `dataSource.getConnection()` normally return two separate connections/sessions, even when using the same pool.

## 2. Ownership Contract: Service Coordinates, DAOs Participate

The two roles should be clearly defined:

| Component | Allowed to do | Must not arbitrarily do inside a service-owned transaction |
|---|---|---|
| **Service / Unit of Work** | Acquire `Connection` from `DataSource`, define business boundary, set auto-commit, invoke multiple DAOs, `commit`/`rollback`, close connection | Hand over commit authority to a DAO mid-way |
| **DAO / Repository** | Receive connection from caller, create and close `PreparedStatement`/`ResultSet`, bind parameters, execute SQL, return results or throw errors | `commit`, `rollback`, `setAutoCommit`, or `close` the passed-in connection |
| **Transaction helper** (if any) | Encapsulate begin/commit/rollback and cleanup under a consistent policy | Create a new transaction per DAO call within the same use case |
| **Database** | Execute SQL and enforce constraints, locks, isolation | Cannot infer business boundaries if the app commits between steps |

Execution flow diagram:

```mermaid
flowchart TD
    A["TransferService.transfer()"] --> B["DataSource.getConnection()"]
    B --> C["setAutoCommit(false)"]
    C --> D["AccountDao.debit(connection, ...)"]
    D --> E["AccountDao.credit(connection, ...)"]
    E --> F["TransferDao.record(connection, ...)"]
    F --> G{"All succeeded?"}
    G -->|Yes| H["connection.commit()"]
    G -->|No| I["connection.rollback()"]
    H --> J["Close/return connection"]
    I --> J
```

A DAO design that participates in a transaction can be expressed directly in its method signatures:

```java
int debit(Connection connection, long accountId, BigDecimal amount)
        throws SQLException;

int credit(Connection connection, long accountId, BigDecimal amount)
        throws SQLException;

void record(Connection connection, UUID requestId,
            long fromAccountId, long toAccountId, BigDecimal amount)
        throws SQLException;
```

Passing the `Connection` reference clarifies responsibility: **the caller owns it**, and the DAO **borrows** it for the duration of the method call. The DAO still closes the `PreparedStatement` and `ResultSet` it creates, since those resources belong to the DAO's scope.

**Do not store `Connection` in a DAO singleton field.** A `Connection` carries transaction state and should not be used concurrently across multiple requests/threads. DAO instances can be reused as long as they do not hold active connections in shared state.

## 3. JDBC Fundamentals: Auto-Commit, Commit, Rollback, and Close

JDBC normally supplies new connections in `autoCommit=true` mode: each SQL statement is committed upon completion per JDBC/driver rules. To create a transaction spanning multiple statements, the owner uses:

```java
Connection connection = dataSource.getConnection();

connection.setAutoCommit(false); // Begin manual transaction management.
// ... execute SQL on THIS SAME connection
connection.commit();            // Or connection.rollback()
connection.close();             // Return/close connection
```

This is only an **explanatory skeleton**, not safe error-handling code. Points to remember:

- `setAutoCommit(false)` enables manual commit control; on many DBMSs, the physical transaction starts when the first statement runs. There is no need to issue a separate SQL `BEGIN` if you control it via the JDBC API.
- `commit()` confirms the changes of the current transaction. DAOs must not call it early, because later steps would lose the ability to undo committed changes.
- `rollback()` asks to discard uncommitted changes of the current transaction.
- **`close()` must not be used as a substitute for `rollback()`**. When closing a connection with an unfinished transaction, behavior depends on the implementation/driver/pool; always handle the transaction explicitly before closing.
- Calling `setAutoCommit(true)` while a transaction is unfinished **can cause the transaction to be committed under JDBC rules**. Therefore, do not blindly re-enable auto-commit in `finally` if rollback failed or connection state is uncertain.
- When obtaining a connection from a pool, `close()` on the proxy usually **returns the connection** to the pool rather than closing the physical network socket. The pool should be configured/tested to clean up failed transaction states, while the service remains responsible for calling rollback and managing scope properly.

A transaction should not remain open while making slow HTTP calls, waiting for user input, sending emails, or running long CPU work: connection hold time and database lock duration increase, reducing throughput and increasing deadlock risk. Move such work outside the transaction or use an appropriate outbox/saga design.

## 4. Preparing the Example Schema

The example below assumes a transfer between **two accounts in the same currency**, inside **the same PostgreSQL database**. Constraints keep balances non-negative and detect duplicate writes for the same `request_id`:

```sql
CREATE TABLE bank_accounts (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(19, 2) NOT NULL CHECK (balance >= 0)
);

CREATE TABLE money_transfers (
    request_id UUID PRIMARY KEY,
    from_account_id BIGINT NOT NULL
        REFERENCES bank_accounts (account_id),
    to_account_id BIGINT NOT NULL
        REFERENCES bank_accounts (account_id),
    amount NUMERIC(19, 2) NOT NULL CHECK (amount > 0),
    CHECK (from_account_id <> to_account_id)
);

INSERT INTO bank_accounts (account_id, balance)
VALUES (101, 1000.00), (202, 300.00);
```

`money_transfers` is the recorded transfer history, using `request_id` as a stable request key. It helps detect duplicate requests, **but a single unique key does not by itself solve every retry case**: the client still needs to distinguish a previously successful request from a new request with a different payload.

To avoid race conditions when two requests debit concurrently, the DAO does not follow the pattern "read balance, check in Java, then run an unconditional UPDATE." Instead, the debit SQL embeds the balance condition directly:

```sql
UPDATE bank_accounts
SET balance = balance - ?
WHERE account_id = ?
  AND balance >= ?;
```

With `amount > 0` and type `NUMERIC(19,2)`, a row is updated when the account exists and the balance satisfies the condition at the moment the SQL statement actually performs the update. The DBMS's locking/isolation mechanism handles concurrent updates according to its rules. Even with `CHECK (balance >= 0)`, the `balance >= ?` predicate lets you report a business failure without waiting for a constraint violation error.

## 5. Implementing Two DAOs Participating in the Same Transaction

Each method below receives `Connection` from the caller, uses `PreparedStatement`, and **never calls commit, rollback, or close on the connection**. Java 17+ and PostgreSQL JDBC are used for the complete code example.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

final class AccountDao {

    int debit(Connection connection, long accountId, BigDecimal amount)
            throws SQLException {
        String sql = """
            UPDATE bank_accounts
            SET balance = balance - ?
            WHERE account_id = ? AND balance >= ?
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            ps.setBigDecimal(3, amount);
            return ps.executeUpdate();
        }
    }

    int credit(Connection connection, long accountId, BigDecimal amount)
            throws SQLException {
        String sql = """
            UPDATE bank_accounts
            SET balance = balance + ?
            WHERE account_id = ?
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            return ps.executeUpdate();
        }
    }
}

final class TransferDao {

    void record(
            Connection connection,
            UUID requestId,
            long fromId,
            long toId,
            BigDecimal amount
    ) throws SQLException {
        String sql = """
            INSERT INTO money_transfers (
                request_id, from_account_id, to_account_id, amount
            ) VALUES (?, ?, ?, ?)
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setObject(1, requestId); // PostgreSQL UUID via JDBC driver.
            ps.setLong(2, fromId);
            ps.setLong(3, toId);
            ps.setBigDecimal(4, amount);

            if (ps.executeUpdate() != 1) {
                throw new SQLException("Could not record transfer");
            }
        }
    }
}
```

A DAO knows how to manipulate data and report the affected row count. **It does not know** that the three SQL statements form a money transfer operation; the service decides how to handle missing accounts, insufficient funds, or history-recording failures.

If the system needs a DAO method to be used standalone elsewhere, create a separate service/use case that owns the transaction at that call site. Avoid changing DAO behavior to "auto-commit if no transaction exists," because such an API obscures boundaries and easily causes partial commits.

## 6. Service Owning the Transaction from Start to Finish

`TransferService` accepts the request, validates input, acquires **one** connection from `DataSource`, and uses that same connection across `debit`, `credit`, and `record`.

To illustrate connection recovery clearly, the code assumes the pool returns fresh connections with `autoCommit=true`. This is a **service-specific contract**; if the application runs inside a framework/container-managed transaction, let the framework own the boundary and do not use this service to manually manage a transaction inside it.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

record TransferRequest(
    UUID requestId,
    long fromAccountId,
    long toAccountId,
    BigDecimal amount
) {}

public final class TransferService {
    private final DataSource dataSource;
    private final AccountDao accountDao = new AccountDao();
    private final TransferDao transferDao = new TransferDao();

    public TransferService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void transfer(TransferRequest request) throws SQLException {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(request.requestId(), "requestId");

        BigDecimal amount = Objects.requireNonNull(
            request.amount(), "amount"
        ).setScale(2, RoundingMode.UNNECESSARY);

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (request.fromAccountId() == request.toAccountId()) {
            throw new IllegalArgumentException("accounts must differ");
        }

        try (Connection connection = dataSource.getConnection()) {
            // Only accept a connection not already inside a caller transaction.
            if (!connection.getAutoCommit()) {
                throw new SQLException("Expected autoCommit=true");
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                int debited = accountDao.debit(
                    connection, request.fromAccountId(), amount
                );
                if (debited != 1) {
                    throw new IllegalStateException(
                        "Source account absent or insufficient funds"
                    );
                }

                int credited = accountDao.credit(
                    connection, request.toAccountId(), amount
                );
                if (credited != 1) {
                    throw new IllegalStateException(
                        "Destination account absent"
                    );
                }

                transferDao.record(
                    connection,
                    request.requestId(),
                    request.fromAccountId(),
                    request.toAccountId(),
                    amount
                );

                // Only the service decides to end the transaction.
                connection.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;

                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;

            } finally {
                // Only restore auto-commit once commit or rollback
                // has completed; re-enabling early could commit remaining work.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException resetFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
            // try-with-resources closes or returns the connection to the pool.
        }
    }
}
```

Example service invocation:

```java
TransferService service = new TransferService(dataSource);

// Generate ID once per request, retain it for reconciliation on timeout.
UUID requestId = UUID.randomUUID();
TransferRequest request = new TransferRequest(
    requestId, 101L, 202L, new BigDecimal("125.50")
);

service.transfer(request);
```

After a successful commit, the expected state from the test data is:

| Table/row | Before | After |
|---|---:|---:|
| `bank_accounts`, ID 101 | `1000.00` | `874.50` |
| `bank_accounts`, ID 202 | `300.00` | `425.50` |
| `money_transfers` with generated `request_id` | Not present | One row inserted with `amount = 125.50` |

In this example, `setScale(2, UNNECESSARY)` prevents Java from silently rounding an amount with more than two decimal places. In a real application, currency rules, account identifiers, authorization, and distinguishing "does not exist" from "insufficient funds" should be modeled more explicitly; they do not change the principle of **a single service-owned transaction**.

### Error Branch Analysis

- If `debit` returns `0` because the account is missing or funds are insufficient, the service throws an exception and rolls back.
- If money was debited but `credit` returns `0`, rollback cancels the debit as well.
- If both balances were updated but `money_transfers` violates `PRIMARY KEY`/`FOREIGN KEY`, the `SQLException` triggers rollback of both updates.
- If all SQL statements succeed but `commit()` fails, the service attempts rollback and reports the error. **The client cannot deduce with certainty whether the transaction committed or not solely from a network error at commit time**; reconcile using `request_id` before retrying.
- If `rollback()` also fails, the code preserves the rollback error as a *suppressed exception* and **does not call `setAutoCommit(true)`** while the transaction state is unknown. The connection is closed/returned to the pool; you must rely on the pool/driver to evict or reset the broken connection per actual configuration.
- If restoring auto-commit fails **after commit already succeeded**, the caller may also receive an `SQLException`. That does not mean data was not saved: treat the uncertain outcome just like an error at the commit boundary.

### Who Closes Resources?

| Resource | Where created | Where closed |
|---|---|---|
| `Connection` | `TransferService` acquires from `DataSource` | `TransferService` via try-with-resources |
| `PreparedStatement` for debit/credit | `AccountDao` | `AccountDao` via try-with-resources |
| `PreparedStatement` for history | `TransferDao` | `TransferDao` via try-with-resources |
| `ResultSet`, if a `SELECT` exists | DAO executing the `SELECT` | That DAO via try-with-resources |

Do not close the connection inside a DAO because the DAO does not own it. Returning the connection to the pool between two `UPDATE` statements breaks the operation's atomicity.

## 7. Faulty Implementations and How to Spot Them

### Mistake 1: Each DAO Acquires Its Own Connection

```java
// Unsuitable for a use case needing one transaction across multiple DAOs.
void debitWrong(DataSource dataSource, long accountId, BigDecimal amount)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        // Statement may auto-commit immediately.
        // UPDATE bank_accounts SET balance = balance - ? ...
    }
}
```

Even if `debitWrong()` and `creditWrong()` use the same `DataSource`, they are **not** in the same transaction. The fix is to pass the service-owned connection into each DAO.

### Mistake 2: DAO Commits on Its Own

```java
void recordWrong(Connection connection) throws SQLException {
    // INSERT money_transfers ...
    connection.commit(); // DAO ends the caller's transaction!
}
```

A DAO does not know how many more steps the service will call next. If it commits, the service cannot roll back the newly confirmed steps when a later step fails.

### Mistake 3: DAO Closes the Borrowed Connection

```java
void updateWrong(Connection connection) throws SQLException {
    try (Connection borrowed = connection) {
        // UPDATE ...
    } // borrowed.close() also closes the handle owned by the service.
}
```

Close only statements/result sets inside a DAO. The passed-in `Connection` is a **borrowed** resource, not a transfer of ownership.

### Mistake 4: Hiding Errors and Letting the Service Commit

```java
void writeWrong(Connection connection) {
    try {
        // Execute INSERT/UPDATE using PreparedStatement.
    } catch (SQLException exception) {
        System.err.println(exception.getMessage());
        // Does not report failure to the service.
    }
}
```

If a DAO swallows an exception, the service may call `commit()` even though an essential operation failed. On some DBMSs such as PostgreSQL, the transaction can even be marked aborted so subsequent statements fail until rollback. DAOs should **throw errors or return results explicitly checked by the service**, never silently turning failure into success.

### Mistake 5: Nested Services Opening Separate Transactions

```text
CheckoutService.checkout()
  ├─ InventoryService.reserve()  -> connection A, commit
  └─ OrderService.create()       -> connection B, error, rollback
```

When both services own separate transactions, the outer transaction cannot roll back what already committed on connection A. For nested use cases, separate **transaction-coordinating methods** from **transaction-participating methods** (accepting `Connection`/unit of work), or use a transaction manager with clear propagation. Do not indiscriminately call `setAutoCommit(false)` inside nested service methods.

## 8. Savepoints Are Partial Rollback, Not Independent Transactions

Sometimes an **optional** operation may be attempted inside the main transaction: for instance, writing a secondary note where the invoice may still be saved if writing the note fails. If the DBMS and driver support savepoints, **the transaction owner** can intentionally mark a recovery point:

```java
import java.sql.Connection;
import java.sql.Savepoint;
import java.sql.SQLException;

void writeOptionalNote(Connection connection, NoteDao noteDao)
        throws SQLException {
    Savepoint mark = connection.setSavepoint();

    try {
        noteDao.insert(connection); // DAO does not create a separate transaction.
        connection.releaseSavepoint(mark);
    } catch (SQLException noteFailure) {
        connection.rollback(mark);
        // Handle/log appropriately and continue permitted work.
        // If rolling back to the savepoint fails, the exception propagates.
    }
}
```

**Prerequisites:** `connection` is in a manual transaction (`autoCommit=false`), the driver/DBMS supports savepoints, and the note is genuinely an **optional** step under the business contract. You can check `connection.getMetaData().supportsSavepoints()` beforehand if cross-DBMS compatibility is needed.

Savepoints are **not nested transactions with separate commits**:

- `rollback(savepoint)` only discards changes after the savepoint within the same transaction.
- `releaseSavepoint(savepoint)` drops the recovery marker; it **does not commit** data written after the marker.
- If the outer transaction rolls back, changes "past the savepoint" roll back too.
- Do not use savepoints to ignore errors in mandatory steps such as debiting funds or recording transfer history. For operations that must be atomic, any failure must roll back the entire transaction.

Certain constraints, DDL, or resources behave differently under savepoints across DBMSs. Always test partial rollback logic against the target database/driver.

## 9. Isolation, Locking, and Concurrency: Ownership Also Includes Transaction Policy

A connection allows setting the isolation level via `setTransactionIsolation()`; for example:

```java
try (Connection connection = dataSource.getConnection()) {
    // Configure on a clean connection, before running transaction SQL.
    connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
    connection.setAutoCommit(false);
    // DAOs will use the same connection and the same isolation level.
}
```

The snippet above **only illustrates configuration**, not a complete transaction since it lacks commit/rollback handling. In real code, combine it with the cleanup mechanism in section 6, restoring isolation and `readOnly` per the pool's contract after the transaction ends; never change them midway after SQL has run.

The isolation level affects what a DAO sees from other transactions, such as non-repeatable reads, phantoms, and serialization conflicts. However, **isolation does not replace grouping multiple DAOs into the same transaction**. Even `SERIALIZABLE` cannot rescue a use case split into two independent transactions that commit separately.

In the transfer example, balance updates place conditions directly in SQL. Yet if two opposite-direction transfers update two rows in reverse order, **deadlocks** can still occur. You can reduce risk with a policy of locking accounts in a deterministic order before modifying them (per DBMS mechanism, such as PostgreSQL `SELECT ... FOR UPDATE`) or an equivalent strategy; simultaneously, handle deadlock/serialization failures with a bounded retry policy.

A locking flow can be designed as follows:

```sql
-- PostgreSQL-specific example, executed inside the transaction before UPDATE.
SELECT account_id
FROM bank_accounts
WHERE account_id IN (?, ?)
ORDER BY account_id
FOR UPDATE;
```

You must verify that both accounts were found and ensure every transfer flow follows the same locking rule. Ordering in code alone without actual DBMS lock enforcement is not enough to claim deadlock freedom.

**Thread ownership:** An active transactional `Connection` must not be shared across parallel threads. Running two DAOs asynchronously on the same connection can interleave SQL and make commit/rollback ordering unpredictable. If parallel work is needed, separate only independent tasks outside the transaction or design an appropriate coordination mechanism; do not treat a connection as thread-safe by default.

## 10. Retries, Idempotency, and Uncertain Commit Outcomes

A transaction can fail due to transient errors such as deadlock, serialization conflict, or lost connection. However, **not every `SQLException` can be retried**:

| Situation | Preferred handling |
|---|---|
| Insufficient balance, account missing | Report business failure; do not blindly retry |
| Duplicate `request_id` | Inspect prior request and compare payload/result; do not create a new transfer |
| Deadlock or serialization failure | Consider retrying the **entire transaction** on a fresh connection, with bounded attempts and backoff |
| Lost connection during/right at `commit()` | Reconcile state using a stable request identifier before deciding to retry |
| Other constraint violation | Analyze root cause; do not change IDs or retry infinitely |

In PostgreSQL, SQLSTATE `40P01` typically indicates deadlock detected, `40001` is serialization failure, and `23505` is unique violation. These codes are **DBMS-specific information**; when using another driver/DBMS, follow that system's error conventions.

Example idempotency flow for `TransferRequest.requestId()`:

1. Client/service generates `requestId` **once** and keeps it identical across all retries of the same request.
2. `INSERT money_transfers` uses `request_id` as `PRIMARY KEY`, ensuring only one transaction can insert the same ID.
3. If a duplicate-ID error or unknown commit outcome occurs, query `money_transfers` by `request_id` on a fresh connection/transaction.
4. Compare `from_account_id`, `to_account_id`, `amount`, and related identifying fields; if they match the succeeded request, return the prior result per API contract. If they do not match, report a conflict.
5. If verified absent and retry conditions apply, re-execute the **entire** use case with the **same requestId**; do not re-run only `credit` or `record`.

To avoid drawing conclusions from data not yet visible due to another in-flight transaction, real-world retry/idempotency handling needs clear rules for timeouts, visibility, isolation, and how to wait on or lock the same request key.

If the business operation includes sending emails, calling external payments, or publishing events to a broker, those systems **do not automatically participate in the JDBC transaction**. You can apply a **transactional outbox**: write state and an outbox row on **the same connection/transaction**, and only after commit does a worker publish events externally, along with duplicate handling. Do not send external requests and assume `connection.rollback()` can undo them.

## 11. When Using a Transaction Management Framework

In Spring applications or Jakarta EE/JTA environments, transactions are usually managed by an interceptor/transaction manager. The ownership contract then changes: the **framework/container** owns the transaction, and DAOs participate via connections bound to the transaction context through the configured mechanism.

Conceptual example with Spring:

```java
// Illustrative only: Spring manages the transaction and both DAOs
// must use a properly configured DataSource/transaction manager.
@Transactional
public void transfer(TransferRequest request) {
    accountDao.debit(...);
    accountDao.credit(...);
    transferDao.record(...);
}
```

You cannot assume a transaction exists merely by adding an annotation to any method: ensure the bean is proxied/intercepted, the method is invoked through the proxy as configured, DAOs acquire transaction-aware connections, and the rollback policy for checked exceptions is configured appropriately. For example, Spring rolls back by default on `RuntimeException`/`Error`; `SQLException` is a checked exception, so `rollbackFor` or equivalent handling must be configured when rollback is required.

**Do not manually call `dataSource.getConnection()` and `setAutoCommit(false)` where a framework already owns the transaction**, unless intentionally using an API compatible with the transaction manager. An independent connection taken directly from the pool may not join the framework-coordinated transaction. Conversely, in plain JDBC without a transaction manager, passing `Connection` into DAOs as shown is a clear, easily testable contract.

A system calling multiple separate databases or services needs a solution broader than a local JDBC transaction: XA/JTA if requirements and infrastructure support it, or outbox/saga with compensation and idempotency. The scope of this lesson is **multiple DAOs operating on a single database/connection**.

## 12. Testing Transaction Boundaries and DAO Interfaces

The most important tests are **integration tests against a real database or equivalent environment**, because mocked DAOs do not prove database commit/rollback or isolation behavior.

| Test scenario | How to construct | What must be observed |
|---|---|---|
| All DAOs succeed | Transfer `125.50` from account 101 to 202 | Both balances change properly and exactly one history row exists |
| Error at first DAO | Insufficient balance | No balance changes, no history row |
| Error at second DAO | Destination account does not exist | Debit from first step **is rolled back** |
| Error at final DAO | Existing `request_id` or FK violation | Both balances remain unchanged |
| Concurrent debit | Two requests withdrawing nearly the whole balance | No negative balance; results consistent with atomic updates |
| Opposite-direction updates | Two concurrent transfers A→B and B→A | Deadlocks may occur; verify bounded retry and data integrity |
| Uncertain commit outcome | Simulate connection failure near commit time | Use `request_id` to reconcile; avoid double recording |
| DAO called outside service | Call on a test-owned connection, roll back afterward | DAO **does not auto-commit** and does not close caller's connection |

Example state check after attempting to transfer to a non-existent account:

```sql
SELECT account_id, balance
FROM bank_accounts
WHERE account_id IN (101, 202)
ORDER BY account_id;

SELECT request_id, from_account_id, to_account_id, amount
FROM money_transfers
ORDER BY request_id;
```

If `TransferService` debited in the first step and the credit step failed, after rollback all balances must match their pre-request values, and there must be no history row for the failed request.

To test error paths reliably, do not modify DAOs to swallow exceptions; instead, supply inputs that trigger constraint failures or inject a test fault point in the service, then **verify the data stored in the database**.

### Hands-On Exercises

1. Create the schema and sample data from section 4. Run `TransferService.transfer()` with a new request and inspect both balances and the row in `money_transfers`.
2. Replace the destination account with a non-existent ID. Prove with `SELECT` that the earlier debit is gone after the service rolls back.
3. Write a DAO version that calls `getConnection()` and commits itself, then re-run the failure scenario from step 2. Explain why a partial commit occurs and fix it by passing a shared connection.
4. Place `connection.commit()` inside `AccountDao.credit()` in a test environment. Observe why a history-recording failure cannot undo the two balance updates.
5. Add an **optional** note-writing task after recording the history; try `Savepoint` to roll back only the note. Explain why a savepoint does not allow committing a single DAO independently.
6. Run two concurrent requests involving the same two accounts, testing balance correctness, deadlock handling, and full-transaction retry policy.
7. Design an `inTransaction(ConnectionWork<T>)` helper or unit-of-work mechanism to reuse service boundaries; state clearly who opens, commits, rolls back, restores state, and closes the connection.

**Completion criteria:** learners can identify a single transaction owner per JDBC use case; pass a shared connection to participating DAOs; guarantee proper commit/rollback when any DAO fails; distinguish close, auto-commit, savepoints, and nested transactions; and design tests as well as retry/idempotency strategies aligned with transaction boundaries.
