# Designing Connection Ownership and Transaction Boundaries in JDBC DAOs/Repositories

## 1. The problem: who opens, who closes, and who may commit?

In a Java application using **JDBC**, a DAO (*Data Access Object*) or Repository is usually responsible for running SQL, binding parameters with `PreparedStatement`, reading `ResultSet`, and mapping rows into Java objects. Yet when a business operation consists of **multiple data operations that must succeed or fail together**, a question more critical than how to write `SELECT` arises:

- Who acquires the `Connection` from `DataSource`?
- Who **owns** the connection—meaning who is responsible for ending its usage scope and calling `close()`?
- Who opens the **transaction boundary** and calls `commit()` and `rollback()`?
- May a Repository open its own connection, commit, or close a connection passed in by the caller?

Consider transferring 200.00 from account A to B, involving **debiting A**, **crediting B**, and **writing a transfer journal entry**. If each DAO acquires a connection and commits independently, A could be debited without B being credited when a later step fails. That is a **transaction boundary bug**, not a SQL syntax error.

**Core rule:** the component that creates or is assigned responsibility for the **transaction scope** must decide `commit/rollback`; the DAO/Repository merely executes data operations inside that transaction. A Repository receiving a caller-provided `Connection` **does not own** that connection and **must not close or commit it**.

| Responsibility | Where It Belongs | Why |
| --- | --- | --- |
| Combining multiple operations into one workflow | **Service / Application use case** | Understands the business invariants that must stay atomic. |
| Borrowing and returning one connection for the workflow | **Service or TransactionRunner / Unit of Work** | Establishes a single resource scope. |
| `setAutoCommit(false)`, `commit()`, `rollback()` | **Transaction owner** | Single place deciding overall success or failure. |
| SQL `SELECT/INSERT/UPDATE/DELETE` and `?` binding | **DAO / Repository** | Focuses on data operations and mapping. |
| Closing `PreparedStatement` and `ResultSet` created by the DAO | **DAO / Repository** | Local resources not spanning the transaction lifecycle. |
| Closing `Connection` passed in by service/runner | **Connection owner** | Prevents prematurely ending the caller's transaction. |

## 2. How Connection ownership and transaction ownership differ

A JDBC `Connection` represents a **database session** with the DBMS, holding state such as `autoCommit`, isolation level, read-only mode, schema, and any active transaction. When using a connection pool, `dataSource.getConnection()` usually returns a **logical handle** wrapping a physical connection. `connection.close()` typically **returns the handle to the pool**, rather than closing the underlying TCP socket in every case.

**Connection ownership** means knowing when a handle is borrowed and ensuring it is returned. **Transaction ownership** means deciding when atomicity begins and ends. In manual JDBC designs, both responsibilities are commonly assigned to **the same service/transaction runner**.

```mermaid
flowchart TD
    A[HTTP request or background job] --> B[Application Service]
    B --> C[TransactionRunner: borrow 1 Connection]
    C --> D[setAutoCommit false]
    D --> E[AccountRepository.debit]
    D --> F[AccountRepository.credit]
    D --> G[TransferRepository.insert]
    E --> H{Did all operations succeed?}
    F --> H
    G --> H
    H -- Yes --> I[commit once]
    H -- No --> J[rollback entire transaction]
    I --> K[close logical Connection]
    J --> K
```

The exact same `Connection` is **passed** to all three repositories, so they run inside **one local JDBC transaction** provided the DBMS and driver support transactions for those operations. Each repository closes the statements and result sets it creates, without calling `close()` on the connection.

If one repository calls `dataSource.getConnection()` while the service has already borrowed another connection, it can open **a separate transaction**. Drawing two connections from **the same DataSource/pool** does not put them in the same transaction.

### Three ownership conventions to codify as contracts

1. **Borrower owns:** a method that calls `getConnection()` itself is responsible for closing the handle, even when throwing an exception.
2. **Caller owns:** a method accepting a `Connection` parameter does not close, `commit()`, `rollback()`, or alter transaction state unless the contract explicitly permits it.
3. **Transaction owner owns completion:** only the outer layer decides transaction completion; the repository **propagates errors upward** instead of swallowing them and returning "success."

The second convention prevents one of the sneakiest bugs: a repository using `try (Connection c = callerConnection)` and accidentally closing the connection the service still needs for the next step.

## 3. `autoCommit`: why every SQL statement can become its own transaction

Per JDBC, a fresh connection normally starts in `autoCommit=true` mode unless configured otherwise by the `DataSource`, pool, or transaction environment. In this mode, the DBMS commits each statement when the statement **completes** under JDBC semantics. For queries returning a `ResultSet`, completion also ties to reading/closing the result set, so do not assume the transaction has already ended immediately after `executeQuery()` in all cases.

```java
try (Connection connection = dataSource.getConnection()) {
    // When autoCommit=true, DML statements may commit individually.
    accountDao.debit(connection, fromAccount, amount);
    accountDao.credit(connection, toAccount, amount);
}
```

The pattern above **does not guarantee atomicity** if `autoCommit=true`: the debit can commit before the credit throws an error.

To own a transaction manually:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        accountDao.debit(connection, fromAccount, amount);
        accountDao.credit(connection, toAccount, amount);
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This is an illustrative skeleton: `accountDao`, the IDs, and `amount` are pre-existing values. It demonstrates **one connection, one commit**, and rollback if any step fails. Never arbitrarily call `setAutoCommit(true)` in `finally` before confirming the transaction has finished: **toggling `autoCommit` from `false` to `true` can implicitly commit an active transaction per JDBC**, persisting un-rolled-back work.

In the complete example later, the transaction manager actively checks the `autoCommit` precondition, and returning/resetting connections adheres to the pool's contract.

## 4. Ways to divide responsibilities: pick one consistent model

| Model | Who creates the connection? | Who commits/rolls back? | When appropriate? |
| --- | --- | --- | --- |
| Repository borrows and closes for **one standalone operation** | Repository | Usually connection's `autoCommit` or repository's own transaction. | Single isolated operations needing no multi-DAO atomicity. |
| Service borrows one connection and passes it to DAOs | Service | Service | Small/medium apps, manual JDBC, clear flows. |
| `TransactionRunner` / Unit of Work accepting callback | Runner | Runner | Avoids repeating `try/commit/rollback` boilerplate across use cases. |
| Framework-managed transactions | Framework transaction manager | Framework | Spring/JTA or similar; repositories must enlist in the **exact framework context**. |

**Do not mix models without an explicit contract:** for example, a service opening a manual transaction while a DAO borrows a fresh connection from the pool, or a framework `@Transactional` method failing to cover connections obtained directly through another path. In framework environments, connection acquisition and pool/transaction-manager integration must follow **framework-supported mechanisms**; never assume every `DataSource.getConnection()` call automatically joins an active transaction.

Good design does not strictly force every DAO signature to take `Connection`. What matters is that **transaction scope is enforced by an actual mechanism**. In plain JDBC, passing the connection explicitly is readable, testable, and free of hidden magic.

## 5. Sample data: money transfers must be atomic

Using PostgreSQL with two tables:

```sql
CREATE TABLE bank_accounts (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(18, 2) NOT NULL CHECK (balance >= 0)
);

CREATE TABLE bank_transfers (
    transfer_key VARCHAR(80) PRIMARY KEY,
    from_account_id BIGINT NOT NULL REFERENCES bank_accounts(account_id),
    to_account_id BIGINT NOT NULL REFERENCES bank_accounts(account_id),
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account_id <> to_account_id)
);
```

`transfer_key` is a unique business key preventing **duplicate transfer records with the same key**. It **does not by itself constitute a complete idempotent retry mechanism**: upon a duplicate-key conflict, the caller must reconcile the recorded transaction status rather than assuming every retry is a safe transfer.

Business requirements:

- Reject amounts `<= 0` and transfers from an account to itself.
- Decrease the source account balance **only if** funds are sufficient.
- Increase the destination account balance if the account exists.
- Record a transfer journal row with the same transfer key.
- If any step fails, **never allow a debit-only or credit-only state**.

One transaction guarantees atomicity across all three changes **within the same database**. A transaction alone does not make transfers safe across multiple databases, prevent duplicate client submissions, or eliminate deadlocks when two transactions update accounts in opposite orders.

## 6. DAOs accept Connection from the caller and own only statements

For operations belonging to a single use case, the DAO does not inject `DataSource`, instead taking `Connection` directly. Methods use fixed, parameterized SQL:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

public final class AccountDao {
    public void debit(Connection connection, long accountId, BigDecimal amount)
            throws SQLException {
        Objects.requireNonNull(connection, "connection");

        String sql = """
            UPDATE bank_accounts
            SET balance = balance - ?
            WHERE account_id = ? AND balance >= ?
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            ps.setBigDecimal(3, amount);
            if (ps.executeUpdate() != 1) {
                throw new IllegalStateException(
                    "Source account missing or insufficient funds");
            }
        }
    }

    public void credit(Connection connection, long accountId, BigDecimal amount)
            throws SQLException {
        Objects.requireNonNull(connection, "connection");

        String sql = """
            UPDATE bank_accounts
            SET balance = balance + ?
            WHERE account_id = ?
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            if (ps.executeUpdate() != 1) {
                throw new IllegalStateException(
                    "Destination account does not exist");
            }
        }
    }
}
```

`executeUpdate()` returns the affected row count; for primary-key `UPDATE`s here, `1` is expected. If the source account is missing or underfunded, the `WHERE` predicate fails to match and returns `0`. The `balance >= ?` check sits **inside the UPDATE itself**—not read beforehand and checked in Java, since two separate operations can race under concurrent requests.

This DAO never calls `Connection.close()`, `commit()`, `rollback()`, or `setAutoCommit()`. It only closes the `PreparedStatement` it creates. Business errors use `IllegalStateException` to keep the example simple; real applications should define dedicated domain exceptions distinct from `SQLException`.

DAO for writing the transfer journal:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

public final class TransferDao {
    public void insert(
            Connection connection, String key, long from, long to,
            BigDecimal amount) throws SQLException {
        Objects.requireNonNull(connection, "connection");

        String sql = """
            INSERT INTO bank_transfers (
                transfer_key, from_account_id, to_account_id, amount
            ) VALUES (?, ?, ?, ?)
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setString(1, key);
            ps.setLong(2, from);
            ps.setLong(3, to);
            ps.setBigDecimal(4, amount);
            if (ps.executeUpdate() != 1) {
                throw new SQLException(
                    "Failed to insert exactly one transfer record");
            }
        }
    }
}
```

Because all three DAO calls receive the same `Connection`, they share **one transaction** once the service/runner disables auto-commit. The journal row is written before `commit()`, so it rolls back together with balance updates if any step fails.

## 7. TransactionRunner centralizes ownership and resource cleanup

Instead of repeating `setAutoCommit(false)`, `commit()`, and `rollback()` in every service, build a **TransactionRunner** with a clear contract:

- Borrow **one** `Connection` from `DataSource`.
- Accept only a connection in a valid initial state; here it requires `autoCommit=true` because the runner owns a brand-new transaction.
- Disable auto-commit and pass the connection to the business callback.
- Call `commit()` **once**, after the callback succeeds.
- If the callback or commit throws, **attempt rollback**; if rollback also fails, preserve the original exception.
- Close the logical connection with `try-with-resources` in all cases.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Objects;

public final class JdbcTransactionRunner {
    private final DataSource dataSource;

    public JdbcTransactionRunner(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    @FunctionalInterface
    public interface SqlWork<T> {
        T run(Connection connection) throws SQLException;
    }

    public <T> T inTransaction(SqlWork<T> work) throws SQLException {
        Objects.requireNonNull(work, "work");

        try (Connection connection = dataSource.getConnection()) {
            // Contract: this is a NEW runner-owned transaction.
            // Do not borrow a connection with an active outer transaction.
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                    "DataSource must supply connection with autoCommit=true");
            }
            connection.setAutoCommit(false);

            try {
                T value = work.run(connection);
                connection.commit();
                return value;
            } catch (SQLException | RuntimeException | Error failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
            // try-with-resources calls close() even when commit/rollback fails.
        }
    }
}
```

### Why not automatically call `setAutoCommit(true)` in `finally`?

Per JDBC, switching auto-commit from `false` to `true` can **commit an open transaction**. If `rollback()` failed due to a network error, calling `setAutoCommit(true)` to "reset state" can cause unintended side effects. The example chooses to **close the handle** and relies on a DataSource/pool configured to reset, roll back, or evict broken connections upon return.

This does not mean every pool automatically fixes every broken state. Verify the cleanup policy of your **actual pool/driver**, especially after network failures, timeouts, or severed connections. With an unpooled physical connection, `close()` ends that resource's scope. When using a framework transaction manager, **do not use this runner alongside** a manager owning the same connection.

### Exception handling rules

In the failure branch, `failure` may be:

- `SQLException` from a failed SQL statement.
- `RuntimeException` from a business-rule violation.
- An unexpected `Error`. The code attempts transaction cleanup and rethrows the original cause—never swallowing or turning a serious failure into success.

If rollback fails, the rollback exception is attached to `failure.getSuppressed()`. If `Connection.close()` subsequently throws inside `try-with-resources`, Java also attaches cleanup failures according to exception suppression rules.

**Very important note:** an exception from `connection.commit()` **does not let you conclude the transaction definitely rolled back**. The network can drop after the DBMS committed but before Java received the acknowledgment. Attempting `rollback()` is best-effort cleanup, not proof that nothing persisted; see Section 15 on retries.

## 8. Service defines the transaction for the entire use case

The service is what **knows the three operations must be atomic**, so it calls the runner. DAOs are injected for reuse, without holding a `Connection` in fields:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.SQLException;
import java.util.Objects;

public final class TransferService {
    private final JdbcTransactionRunner transactions;
    private final AccountDao accounts;
    private final TransferDao transfers;

    public TransferService(
            JdbcTransactionRunner transactions,
            AccountDao accounts,
            TransferDao transfers) {
        this.transactions = Objects.requireNonNull(transactions);
        this.accounts = Objects.requireNonNull(accounts);
        this.transfers = Objects.requireNonNull(transfers);
    }

    public record TransferReceipt(String transferKey) {}

    public TransferReceipt transfer(
            String transferKey, long from, long to, BigDecimal amount)
            throws SQLException {
        if (transferKey == null || transferKey.isBlank()
                || transferKey.length() > 80
                || from <= 0 || to <= 0 || from == to
                || amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Invalid transfer parameters");
        }

        // Do not silently round amounts with more than 2 decimal places.
        BigDecimal normalized;
        try {
            normalized = amount.setScale(2, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException badScale) {
            throw new IllegalArgumentException(
                "Amount has more than 2 decimal places", badScale);
        }

        return transactions.inTransaction(connection -> {
            accounts.debit(connection, from, normalized);
            accounts.credit(connection, to, normalized);
            transfers.insert(
                connection, transferKey, from, to, normalized);

            // Receipt is returned to caller ONLY AFTER commit succeeds.
            return new TransferReceipt(transferKey);
        });
    }
}
```

Thus `JdbcTransactionRunner` is the **owner** of the connection and transaction; `TransferService` is the **owner** of business decisions; `AccountDao` and `TransferDao` are **borrowers** of the connection to run SQL. When a DAO raises an error, the callback exits with an exception and the runner rolls back.

Wiring and calling example, assuming `dataSource` is configured:

```java
JdbcTransactionRunner runner = new JdbcTransactionRunner(dataSource);
TransferService service = new TransferService(
    runner, new AccountDao(), new TransferDao());

TransferService.TransferReceipt receipt = service.transfer(
    "transfer-2026-1001",
    100L,
    200L,
    new BigDecimal("200.00"));

System.out.println("Transfer committed: " + receipt.transferKey());
```

When running the sample code, both source and destination accounts must exist in the DBMS. This illustrates **single-database atomicity**, not a complete production banking model: production also needs source-account authorization, transfer limits, fraud checks, concurrency controls, immutable journals/audits, balance reconciliation, and idempotency handling.

### Tracing three failure scenarios

| Failing Step | Prior Work Done | Transaction Expectation |
| --- | --- | --- |
| `accounts.debit` reports insufficient funds | Neither credit nor journal ran. | Roll back (typically no changes), return business error. |
| `accounts.credit` reports missing destination | Debit ran in the same transaction. | Roll back so the debit is **not persisted**. |
| `transfers.insert` hits duplicate `transfer_key` | Debit and credit ran, not yet committed. | Roll back both balance changes and the failed journal insert. |
| `commit()` fails due to lost connection | Statements may already have reached DBMS. | **Outcome may be unknown**; reconcile state rather than retrying blindly. |

These rollback conclusions assume the DBMS supports transactions on the involved tables and `rollback()` actually succeeds. **Never swallow** a rollback error and still claim "guaranteed reverted."

## 9. Why shouldn't DAOs decide transactions themselves?

### 9.1. Anti-pattern: each DAO borrows a connection and auto-commits

```java
// WRONG if these operations must be atomic together.
void debit(DataSource source, long accountId, BigDecimal amount)
        throws SQLException {
    try (Connection connection = source.getConnection();
         PreparedStatement ps = connection.prepareStatement(
             "UPDATE bank_accounts SET balance = balance - ? " +
             "WHERE account_id = ?")) {
        ps.setBigDecimal(1, amount);
        ps.setLong(2, accountId);
        ps.executeUpdate();
    }
}
```

If a service calls this debit DAO and then calls a credit DAO that calls `getConnection()` separately, the two steps may run in **two distinct transactions**. Disabling auto-commit on a connection in the service **does not affect** the connection borrowed internally by the DAO.

This does not mean every DAO acquiring a connection is wrong. For an independent read or a DML statement intentionally designed as **its own transaction**, a DAO can own and close the connection. The issue is **an interface that prevents callers from joining multiple operations into one transaction boundary**.

### 9.2. Anti-pattern: DAO closes a service-supplied connection

```java
// WRONG: callerConnection is owned by the service.
void debitWrong(Connection callerConnection, BigDecimal amount)
        throws SQLException {
    try (Connection connection = callerConnection) {
        // ... execute SQL ...
    }
}
```

`try-with-resources` closes `callerConnection` as soon as the method returns. The service no longer has a valid connection to credit or commit. **Never put a borrowed resource into `try-with-resources` when the caller owns it.** Only put `PreparedStatement` and `ResultSet` created by the DAO inside `try-with-resources`.

### 9.3. Anti-pattern: Repository commits itself to "make sure it saves"

```java
// WRONG if the service owns the transaction.
repository.updateSomething(connection);
connection.commit(); // Called inside the repository.
```

If the service still has follow-up steps and one fails, earlier work has already committed so the service's `rollback()` can no longer undo it. A DAO should **return a result or throw an error**, never finalize the transaction for the service.

### 9.4. Anti-pattern: catching SQLException and returning fake success

```java
// WRONG: debit failure is swallowed and callback may proceed to commit.
try {
    accountDao.debit(connection, accountId, amount);
} catch (SQLException ignored) {
    // Do nothing.
}
```

When the service sees no error, it can commit other steps despite a failure. To handle an ignorable failure, you need an **explicit business rule**, an understanding of DBMS transaction state, and possibly a savepoint; never assume any `SQLException` is safe to ignore.

## 10. Service calling another service: propagate transaction or start a new one?

Real systems often have use case A invoke use case B—for instance, `CheckoutService` creates an order and calls `InventoryService.reserve()`. If both call `transactions.inTransaction()` as written above, each **borrows a new connection**. Those are **two independent transactions**, with no way for transaction A's `Connection.rollback()` to undo B.

In manual JDBC, distinguish three options:

| Design | What happens? | Recommendation |
| --- | --- | --- |
| Service A calls Service B; B calls `DataSource.getConnection()` | B has its own transaction; B's commit is independent of A's commit. | Use only when the two tasks are **truly independent**. |
| Service A passes the same `Connection` to component B | All SQL runs in A's transaction; A decides commit/rollback. | Suitable when steps must be **atomic** in one database. |
| B uses a `Savepoint` on the same connection | Partial rollback back to the savepoint is possible, **still inside A's transaction**. | Use only when business logic allows one step to fail while the rest of the transaction continues. |

An API naming convention that prevents accidentally opening nested transactions:

```java
// Public entry point: defines the transaction.
public void checkout(CheckoutCommand command) throws SQLException {
    transactions.inTransaction(connection -> {
        reserveInventoryInCurrentTransaction(connection, command);
        insertOrderInCurrentTransaction(connection, command);
        return null;
    });
}

// Internal helper: uses caller's Connection, NEVER calls getConnection().
private void reserveInventoryInCurrentTransaction(
        Connection connection, CheckoutCommand command)
        throws SQLException {
    inventoryDao.reserve(connection, command.sku(), command.quantity());
}
```

This snippet illustrates naming and call flow, assuming `CheckoutCommand` and `inventoryDao` are defined by the application. It is not a standalone program. The key idea is that "in current transaction" methods **never open another transaction**.

### Comparison with framework propagation

In frameworks with a transaction manager, terms like `REQUIRED`, `REQUIRES_NEW`, or `NESTED` have specific meanings:

- `REQUIRED` typically joins an existing transaction, or creates one if none exists.
- `REQUIRES_NEW` typically suspends the current transaction and starts an **independent transaction**, so committing the new transaction is **not** rolled back by the outer one.
- `NESTED` can use savepoints if supported by the transaction manager and driver, rather than an independent database transaction.

This is only a **conceptual comparison**, not built-in modes on `java.sql.Connection`. The sample `JdbcTransactionRunner` in Section 7 has a contract to **always start a new transaction on a new connection**, unaware of ambient transactions. Real propagation support requires an explicit context/API or a suitable transaction manager.

## 11. Savepoints: partial rollback without breaking the outer boundary

JDBC offers `Connection.setSavepoint()`, `Connection.rollback(Savepoint)`, and `Connection.releaseSavepoint()` where supported by driver/DBMS. A savepoint is a **marker within the current transaction**, not a second transaction with an independent `commit()`.

Illustrative example when a secondary step is genuinely **allowed to fail**:

```java
// connection passed by transaction owner, already autoCommit=false.
// auxiliaryDao and businessEvent were created beforehand.
Savepoint optionalStep = connection.setSavepoint("optional_step");
try {
    auxiliaryDao.writeOptionalMetadata(connection, businessEvent);
} catch (SQLException optionalFailure) {
    // Allow continuing ONLY if business accepts missing this metadata.
    try {
        connection.rollback(optionalStep);
    } catch (SQLException rollbackFailure) {
        optionalFailure.addSuppressed(rollbackFailure);
        throw optionalFailure; // Let owner roll back entire transaction.
    }
    // Record failure per policy; never swallow silently.
}
// Optionally release savepoint per driver capability;
// transaction owner still commits/rolls back the ENTIRE transaction.
```

This code sits inside a use case that already holds the connection, DAO, and business variables. For production, add a **logging/reconciliation policy** and check `DatabaseMetaData.supportsSavepoints()` on your target driver. If `releaseSavepoint()` throws, do not let cleanup errors mask the primary error; if the transaction is no longer trustworthy, propagate to the transaction owner for full rollback.

**Never use savepoints to bypass core invariants.** In the money transfer example, none of debit, credit, or journal is optional. If any fails, roll back **the whole transaction**. Savepoints fit optional steps whose absence is acceptable to the business.

Some DBMSs place the transaction in an aborted state after a `SQLException` and require rolling back to a savepoint before continuing; others behave differently. Never catch any SQL error and blindly run new statements on the connection as if nothing happened.

## 12. Isolation, concurrency, and transaction boundaries

A transaction that is right about **atomicity** must still consider **isolation** and concurrent interactions:

- `READ COMMITTED` usually lets each statement see data committed as of its own start. A read followed by an update can race without proper locks or SQL predicates.
- `REPEATABLE READ`/`SERIALIZABLE` can provide stronger guarantees depending on the DBMS; higher levels can trigger more conflicts or serialization failures that must be handled.
- `SELECT ... FOR UPDATE` or conditional `UPDATE`s can lock database rows. Lock acquisition and release span **the whole transaction**, not just the DAO call duration.
- Two concurrent transfers A → B and B → A can acquire locks in opposite orders and cause **deadlocks** without consistent lock ordering.

`AccountDao.debit()` uses:

```sql
UPDATE bank_accounts
SET balance = balance - ?
WHERE account_id = ? AND balance >= ?;
```

The balance check and subtraction happen in **one statement**, avoiding the dangerous `SELECT balance` then compute-in-Java pattern without concurrency control. Even so, two debit/credit pairs can still deadlock when another transaction updates the same two accounts in reverse order.

One mitigation is establishing a **consistent lock ordering rule** (for example, locking the lower account ID first), keeping transactions short, and handling deadlock/serialization failures by policy. Do not treat the demo as an algorithm covering all production banking edge cases.

### Who sets isolation?

If isolation must be changed, the **transaction owner** decides and applies it on the connection **before any transaction SQL begins**:

```java
// Illustrative setup before beginning transaction work.
int supportedLevel = Connection.TRANSACTION_READ_COMMITTED;
connection.setTransactionIsolation(supportedLevel);
connection.setAutoCommit(false);
// ... invoke DAOs, then commit/rollback at owner ...
```

Never let a DAO quietly change isolation mid-flight; changing isolation inside an active transaction can be driver/DBMS-dependent or alter state unexpectedly. With pools, isolation and session attributes must be restored per the **pool/transaction-manager contract** so settings from one request do not leak to the next. If a DBMS does not support the requested level, fail fast or choose an alternative **intentionally**, never assuming success.

### Keep transactions short

An open transaction can hold locks, MVCC snapshots, buffers, or server resources. **Never** hold a connection/transaction open while waiting on slow HTTP APIs, user confirmation, large uploads, or retry sleep delays. Validate inputs upfront, open the transaction right when SQL is needed, finish quickly, and close the connection.

When external services are involved, redesign the business boundary: a DBMS transaction **cannot roll back an email already sent** or a payment already processed by another system.

## 13. Do not mix external side effects into JDBC transactions

Suppose after transferring money, the service calls a notification API:

```java
transactions.inTransaction(connection -> {
    accounts.debit(connection, fromId, amount);
    accounts.credit(connection, toId, amount);
    notificationClient.sendTransferEmail(); // WRONG if atomicity is needed.
    transfers.insert(connection, key, fromId, toId, amount);
    return null;
});
```

This is **intentionally flawed code**: the email may already be sent while the SQL transaction later rolls back. Conversely, sending the email **after commit** risks the process crashing right before sending, leaving committed data with no notification.

A common solution is the **transactional outbox**: the service inserts an event record into **the same transaction** as the data updates, and a separate worker reads the outbox and dispatches notifications with retry/idempotency:

```text
JDBC transaction in one DB:
    debit(A)
    credit(B)
    insert(transfer_journal)
    insert(outbox_event)
    COMMIT

Independent worker:
    reads committed outbox_event
    sends notification
    marks processed / retries per policy
```

An outbox does not guarantee exactly-once delivery; consumers must be designed to be **idempotent** or accept at-least-once delivery as required. However, it records **the intent to emit an event** atomically alongside the data changes in one database.

### Two DataSources do not create a distributed transaction

```java
Connection dbA = dataSourceA.getConnection();
Connection dbB = dataSourceB.getConnection();
```

These two connections do not become **one shared transaction** just by sharing a thread or request. Atomicity across two different DBMSs/resources requires a supported distributed mechanism (such as a JTA/XA transaction manager when appropriate and properly configured), or eventual consistency / saga / outbox patterns with compensating actions. A local `Connection.commit()` only completes the transaction on its own connection.

## 14. Connection pools, lifecycles, and leaky states

With a pool, `DataSource` may keep physical connections alive far longer than a single request. Thus the key boundary is not just "was `close()` called?" but **was the connection returned to the pool in a clean, safe state?**

| Resource State | Who Is Responsible? | Required Control |
| --- | --- | --- |
| Borrowed logical `Connection` | Service / TransactionRunner | `try-with-resources` so the handle is always returned. |
| `PreparedStatement`, `ResultSet` | DAO/Repository that created them | Close within DAO scope; never leak open result sets outward. |
| `autoCommit`, isolation, read-only, schema | Transaction owner or manager | Never modify arbitrarily in DAOs; reset per pool contract. |
| Uncommitted transaction | Transaction owner | Commit on success; roll back on error, note uncertain rollbacks. |
| Broken physical connection after network error | Pool/driver and integration layer | Detect and evict before reuse; never auto-retry on a broken handle. |
| Data objects returned from DAO | Service / caller | Return materialized DTOs/value objects, never `ResultSet` needing open connections. |

### A `Connection` does not belong in a singleton field

```java
// WRONG: singleton DAO holds a Connection shared across requests.
public final class UnsafeAccountDao {
    private final Connection sharedConnection;

    public UnsafeAccountDao(Connection connection) {
        this.sharedConnection = connection;
    }
}
```

Because a connection holds transaction state and JDBC APIs are generally **not guaranteed thread-safe** across drivers, concurrent threads can bind, execute, roll back, or close each other's scopes. Inject **`DataSource` into the transaction owner** or pass the connection for the duration of a single use case; never store a pooled connection in an application-scoped object.

### Async flows and request scopes

Never pass a borrowed `Connection` into a `CompletableFuture` or background thread and **close the connection on the calling thread before the task finishes**. Conversely, do not hold a connection across a minutes-long task just because an API returns a future. A background job should manage **its own connection borrowing and transaction scope**, or run JDBC work inside a callback that finishes cleanly before returning the handle.

When an application uses a context/thread-bound transaction manager, switching work to another thread may **not propagate the transaction**, depending on the framework and configuration. Never assume transactions carry automatically across async boundaries.

## 15. Retries, timeouts, and unknown commit outcomes

In networked systems, a `SQLException` can arise when:

- Borrowing a connection fails due to pool exhaustion, DBMS unavailability, or bad credentials.
- A statement times out, deadlocks, violates a constraint, or loses connection.
- `commit()` reaches the DBMS, but the response never reaches Java.
- `rollback()` or `close()` fails after an earlier error already occurred.

**Never retry individual DAOs inside a failed transaction.** After certain SQL errors, a transaction may be marked non-continuable; after connection loss, the handle may no longer be valid. Retries, when permitted, must be decided at the use-case layer and run via a **new transaction and new connection**, relying on idempotency of the **entire operation**.

| Situation | Appropriate Action |
| --- | --- |
| `debit` insufficient funds | Return business error; do not retry with same balance or commit other steps. |
| Duplicate `transfer_key` | Roll back and **reconcile** existing record by key; do not debit again. |
| Deadlock or serialization failure | DBMS may roll back transaction; consider bounded retry of **entire use case** with backoff and idempotency. |
| Connection error before sending SQL | May retry if transient and allowed by policy; separate permanent config errors. |
| `executeUpdate()` timeout | Outcome may depend on DBMS/driver; do not assume the statement was completely aborted. |
| Lost response on `commit()` | **Unknown outcome**: DBMS may have committed. Check state via business key on a fresh connection. |
| Rollback failure | Keep original exception, attach rollback error via `addSuppressed()`, never claim guaranteed revert. |

In the transfer example, `transfer_key` provides a basis for **reconciliation** after incidents. Because a transaction can commit right before the client loses the response, a duplicate-key failure on retry must not automatically mean "transfer failed"; it can be evidence the earlier attempt committed. The workflow must read the journal and related balances, verify sender/recipient/amount, and resolve per policy.

### Timeouts are not transaction boundaries

`Statement.setQueryTimeout(seconds)` bounds statement execution per driver behavior, not transaction commit/rollback. `Connection.setNetworkTimeout(executor, millis)` controls connection-level network timeouts where supported and can render a connection non-reusable. Pool borrow timeout limits **waiting for a handle**. These three timeouts serve different purposes and **do not replace** transaction lifecycles owned by the runner/service.

## 16. Testing ownership and atomicity

Unit tests with fakes/spies can verify call contracts: DAOs **never call `Connection.close()`**, the service passes one shared connection to every DAO, the runner calls `commit()` once on callback success and `rollback()` on failure. However, JDBC mocks do not prove the DBMS actually rolls back updated rows.

**Integration tests** must run against a real driver and DBMS using a dedicated test database:

| Scenario | Outcome to Verify |
| --- | --- |
| Transfer succeeds | A drops by exact amount, B rises by exact amount, journal has exactly one row after commit. |
| Source insufficient funds | Balances unchanged, no journal added. |
| Destination does not exist | Debit ran but **rolled back**; A's balance stays intact. |
| `transfer_key` already exists | No new debit/credit applied; existing journal row untouched. |
| DAO throws `SQLException` mid-way | Runner rolls back entire transaction, connection closed/returned to pool. |
| DAO throws `RuntimeException` | Runner still rolls back; original error preserved. |
| `rollback()` also throws | Original exception contains rollback failure in `getSuppressed()`. |
| `commit()` throws | Do not treat transaction as definitely failed; business flow handles reconciliation state. |
| Opposite concurrent transfers A→B and B→A | Observe deadlocks, lock ordering, and full-use-case retry policy. |
| Concurrent requests using pool | No sharing of active logical connections; auto-commit/isolation state does not leak. |
| Service A calls Service B | Confirm B **joins the same connection** when atomicity is required. |
| Service sends external notification | Verify outbox and post-commit dispatch; never emit notifications for rolled-back transactions. |

### An easy-to-follow manual check

Seed test data:

```sql
INSERT INTO bank_accounts (account_id, balance)
VALUES (100, 500.00), (200, 100.00);
```

Call `service.transfer("tx-001", 100, 200, new BigDecimal("200.00"))`, then query via a **fresh connection** after the service finishes:

```sql
SELECT account_id, balance
FROM bank_accounts
WHERE account_id IN (100, 200)
ORDER BY account_id;

SELECT transfer_key, from_account_id, to_account_id, amount
FROM bank_transfers
WHERE transfer_key = 'tx-001';
```

After the successful transfer, expected balances are **300.00** and **300.00**, with one matching journal row. Next, trigger an intentionally invalid destination transfer, e.g., from 100 to non-existent account 999. Verify the **source balance is undeducted** after the service throws. Tests must use distinct transfer keys and **clean up test data between cases**, never running on production accounts or databases.

### Do not just count `commit()` calls

A spy confirming the runner called `commit()` cannot prove data persisted properly. Combine **unit tests for responsibilities**, **integration tests for atomicity**, and **concurrency tests** for locks/isolation. In particular, testing with a real connection pool catches auto-commit or isolation state leaking across connection borrows.

## 17. DAO/Repository and transaction design checklist

1. **Place transaction boundaries at the use case.** Clearly define the set of SQL statements that must succeed or fail together.
2. **Assign one owner per `Connection`.** Whatever opens/borrows a connection to manage it must close it; DAOs passed a connection are merely users.
3. **Pass the same connection** to all DAOs participating in a local JDBC transaction; never open another connection mid-use-case.
4. **Close resources at the right layer.** DAOs close statements/result sets; the transaction owner closes the connection; never leak live `ResultSet` objects beyond connection scope.
5. **Manage auto-commit explicitly.** Do not assume pool defaults; never call `setAutoCommit(true)` on a transaction that may still be uncommitted/un-rolled-back.
6. **Only the owner commits/rolls back.** Repositories never finalize transactions or swallow errors causing the service to commit incorrectly.
7. **Separate business errors from SQL errors.** Catch errors at a layer with enough context to decide rollback, retry, or caller notification.
8. **Preserve the original failure.** When rollback or close also fails, attach suppressed exceptions and retain diagnostic context.
9. **Control isolation and lock order.** Choose isolation before running SQL; avoid long transactions and handle deadlocks.
10. **Do not assume nested transactions exist automatically.** To join the active transaction, pass the connection/context; savepoints are not independent commits.
11. **Decouple external side effects.** Use outbox or proper consistency patterns instead of sending emails inside a transaction and expecting rollback to recall them.
12. **Do not blindly retry commits.** Use business keys/idempotency and check state on a fresh connection when outcomes are unknown.
13. **Measure and test.** Write real integration tests for rollback, pooling, concurrent updates, and failure paths.

## 18. Key takeaways

In the **JDBC DAO/Repository** model, the Repository knows **SQL and mapping**, while the service/transaction runner knows **the boundary of one business operation**. When operations must be atomic, borrow **one `Connection`**, pass it across multiple DAOs, use parameterized `PreparedStatement`s, close `ResultSet`/statements inside the DAO, and **commit once or roll back everything** at the owner. `Connection.close()` must always be called in the right scope; with pools it usually returns a logical handle and does not automatically guarantee a transaction was committed or rolled back.

What makes the difference is **codifying ownership as a contract**, not merely naming a class `Repository`. Prevent DAOs from self-committing, closing borrowed connections, or silently opening new connections within the same use case. When facing network errors, savepoints, nested work, isolation, multiple databases, or external side effects, evolve the architecture at the **transaction boundary** rather than letting individual DAOs decide on their own. That is the foundation for Java JDBC applications to perform consistent, testable CRUD safely alongside connection pools.
