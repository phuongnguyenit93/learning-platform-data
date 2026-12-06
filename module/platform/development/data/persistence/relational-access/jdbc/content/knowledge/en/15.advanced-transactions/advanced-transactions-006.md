# Passing a Connection in an Explicit Transaction Context

## 1. Why Pass the Same Connection?

In JDBC, a `Connection` represents a session with a database. When `autoCommit` is disabled, statements executed on **that exact Connection** belong to the same transaction until they are `commit()`ted or `rollback()`ed. This is the foundation for coordinating multiple CRUD operations into one atomic unit of work.

Suppose transferring money from account A to account B requires three steps:

1. Decrease A's balance if A has sufficient funds.
2. Increase B's balance.
3. Insert a transfer history record.

If step 1 succeeds but step 2 or 3 fails, the application must undo everything. That requires all three statements to **participate in the same transaction**. Having each repository acquire its own `Connection` from a `DataSource` does not inherently guarantee this requirement, even when all three connections point to the same database.

This lesson belongs to the **Advanced Transactions** chapter in the **JDBC** module. The scope covers standard APIs including `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, `SQLException`, connection management, and transactions. The focus is on **explicitly passing a Connection** across call layers, clearly defining who owns the connection, who decides `commit`/`rollback`, and how to handle errors safely.

After this lesson, you will be able to design a simple transaction coordinator with JDBC, pass a single `Connection` to multiple repositories, spot statements accidentally running outside a transaction, and verify rollback effectiveness on a real database.

## 2. What Is an Explicit Transaction Context?

With the explicit approach, an orchestrating object or method **creates the transaction context**, and then passes the `Connection` inside that context to all operations that need to participate:

```mermaid
sequenceDiagram
    participant S as TransferService
    participant T as TransactionRunner
    participant C as Connection
    participant R as AccountRepository
    S->>T: run(work)
    T->>C: dataSource.getConnection()
    T->>C: setAutoCommit(false)
    T->>S: work.run(connection)
    S->>R: debit(connection, ...)
    R->>C: PreparedStatement / UPDATE
    S->>R: credit(connection, ...)
    R->>C: PreparedStatement / UPDATE
    S->>R: insertHistory(connection, ...)
    R->>C: PreparedStatement / INSERT
    alt All steps succeed
        T->>C: commit()
    else Error occurs
        T->>C: rollback()
    end
    T->>C: Restore state and close()
```

The concept of a **transaction context** here is a contract regarding connection lifecycle and transaction decision authority. Plain JDBC does not automatically provide a hidden "transaction scope" across all repository calls. Passing the `Connection` parameter makes it explicit which calls must use the exact connection participating in the transaction.

| Component | Responsibility | Must not arbitrarily do |
|---|---|---|
| Transaction coordinator (`TransactionRunner`) | Acquire `Connection`, configure transaction, invoke business work, `commit`/`rollback`, return resources | Hide rollback errors or return a live `Connection` for post-transaction use |
| Business layer (`TransferService`) | Define which steps must succeed together, invoke repositories with **the same Connection argument** | Open another connection for a step belonging to the transaction |
| Repository receiving `Connection` | Create and close `PreparedStatement`/`ResultSet` and execute SQL on the provided connection | `close()`, `commit()`, `rollback()`, or alter `autoCommit` on the caller-owned connection |
| `DataSource` / pool | Issue connections and manage physical connections per pool contract | Assume two `getConnection()` calls share a transaction |

Core rule: **whoever owns the Connection lifecycle also owns ending the transaction**. Repositories merely borrow the connection for the duration of the call.

## 3. Why Opening a Connection per Repository Easily Breaks

A seemingly convenient style:

```java
// Unsuitable when debit and credit must share one transaction.
public void transfer(long fromId, long toId, BigDecimal amount)
        throws SQLException {
    accountRepository.debit(fromId, amount);  // opens connection A itself
    accountRepository.credit(toId, amount);   // opens connection B itself
}
```

If both methods use `try (Connection c = dataSource.getConnection())` with `autoCommit = true`, each `UPDATE` can be committed separately. When `debit` succeeds and `credit` throws an error, rolling back on connection B cannot undo the change already committed on connection A.

Calling two methods sequentially on the same thread does **not** automatically place them in the same transaction. `ThreadLocal` or a framework transaction manager can provide an implicit context mechanism, but when writing plain JDBC, you must deliberately choose and follow a clear contract. This lesson uses passing `Connection` so the relationship between operations can be seen directly from method signatures.

Signatures should explicitly show the caller-supplied connection:

```java
// Caller has opened and owns the transaction.
void debit(Connection connection, long id, BigDecimal amount)
        throws SQLException;

// Caller supplies that exact same Connection for the next operation.
void credit(Connection connection, long id, BigDecimal amount)
        throws SQLException;
```

You can provide another convenience method that opens its own transaction for standalone operations, but do not call the self-opening version from the middle of an active transaction.

## 4. Business Example: Atomic Money Transfer

### 4.1. Sample Schema and Data Invariants

Suppose two tables have the following logical structure (illustrative DDL; adjust constraint syntax for the target DBMS):

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance    DECIMAL(19, 2) NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfer_history (
    transfer_id  VARCHAR(36) PRIMARY KEY,
    from_account BIGINT NOT NULL REFERENCES accounts(account_id),
    to_account   BIGINT NOT NULL REFERENCES accounts(account_id),
    amount       DECIMAL(19, 2) NOT NULL CHECK (amount > 0)
);
```

`DECIMAL` and `BigDecimal` are appropriate for money requiring exact decimal precision. `transfer_id` is supplied by the application to identify the request; the `PRIMARY KEY` constraint prevents inserting two history rows with the same ID, though it does not by itself create a complete duplicate-request handling mechanism.

Required invariants:

- Must not debit if the balance is insufficient.
- Amount deducted from source equals amount added to destination.
- History is recorded only when both balance updates succeed.
- If any step fails, **no partial** result is committed.

### 4.2. Reusable Transaction Coordinator Class

`JdbcTransactionRunner` below has a single job: open a connection, disable `autoCommit`, run the callback receiving `Connection`, and conclude the transaction. The example uses Java 17+ and standard JDBC.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Objects;

public final class JdbcTransactionRunner {
    @FunctionalInterface
    public interface SqlWork<T> {
        T run(Connection connection) throws SQLException;
    }

    private final DataSource dataSource;

    public JdbcTransactionRunner(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public <T> T run(SqlWork<T> work) throws SQLException {
        Objects.requireNonNull(work);

        try (Connection connection = dataSource.getConnection()) {
            // Runner contract: receive Connection in auto-commit mode.
            // If the pool is configured with autoCommit=false, a suitable
            // transaction-ownership design is needed; do not nest transactions blindly.
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Connection is already in manual transaction mode");
            }

            connection.setAutoCommit(false);

            boolean resolved = false;
            Throwable originalFailure = null;

            try {
                T value = work.run(connection);
                connection.commit();
                resolved = true;
                return value;
            } catch (SQLException | RuntimeException | Error failure) {
                originalFailure = failure;

                try {
                    connection.rollback();
                    resolved = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;
            } finally {
                // Only switch back to auto-commit after commit/rollback
                // has succeeded. If rollback failed, avoid changing
                // autoCommit because it may accidentally commit remaining work.
                if (resolved) {
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException restoreFailure) {
                        if (originalFailure != null) {
                            originalFailure.addSuppressed(restoreFailure);
                        } else {
                            throw restoreFailure;
                        }
                    }
                }
            }
        }
    }
}
```

Points to read carefully:

1. `getConnection()` is called **only once for the entire transaction**. `try-with-resources` closes or returns the connection to the pool when the method exits.
2. `setAutoCommit(false)` is called before repositories execute SQL. `commit()` is only on the branch where the callback completes successfully.
3. `SQLException`, `RuntimeException`, and `Error` from the callback/commit all trigger a `rollback()` attempt; a rollback error is attached as a **suppressed exception** to preserve the original cause.
4. If rollback fails, the transaction state may be unknown. The runner **does not** turn `autoCommit` back on because JDBC may commit the transaction when switching modes; the connection is closed, and the pool/driver must handle the unsafe connection according to its policy.
5. If commit succeeds but restoring `autoCommit` or closing the connection fails, the caller may still receive an `SQLException` even though the data committed. Do not infer that every exception proves the transaction rolled back. For critical systems, log commit status and use a request identifier for reconciliation.
6. The example **intentionally rejects** connections that already have `autoCommit=false` at entry, so as not to hijack an externally opened transaction. If your application uses a different pool setting or JTA/framework transaction manager, design an appropriate adapter.

In applications with a connection pool, how session state is restored can depend on the pool provider. Do not assume `close()` on a pooled connection always performs a physical close or automatically rolls back in every failure scenario.

### 4.3. Repository: Only Uses the Passed-In Connection

The repository executes SQL and manages the `PreparedStatement`/`ResultSet` objects it creates. It **does not own** the surrounding transaction and does not store `Connection` as a field.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class AccountRepository {
    public void debit(
            Connection connection, long accountId, BigDecimal amount
    ) throws SQLException {
        String sql = """
                UPDATE accounts
                SET balance = balance - ?
                WHERE account_id = ? AND balance >= ?
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            ps.setBigDecimal(3, amount);

            int affected = ps.executeUpdate();
            if (affected != 1) {
                throw new SQLException(
                        "Source account not found or insufficient balance: "
                                + accountId);
            }
        }
    }

    public void credit(
            Connection connection, long accountId, BigDecimal amount
    ) throws SQLException {
        String sql = """
                UPDATE accounts
                SET balance = balance + ?
                WHERE account_id = ?
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);

            if (ps.executeUpdate() != 1) {
                throw new SQLException(
                        "Destination account not found: " + accountId);
            }
        }
    }

    public void insertHistory(
            Connection connection,
            String transferId,
            long fromId,
            long toId,
            BigDecimal amount
    ) throws SQLException {
        String sql = """
                INSERT INTO transfer_history (
                    transfer_id, from_account, to_account, amount
                ) VALUES (?, ?, ?, ?)
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setString(1, transferId);
            ps.setLong(2, fromId);
            ps.setLong(3, toId);
            ps.setBigDecimal(4, amount);

            if (ps.executeUpdate() != 1) {
                throw new SQLException(
                        "Could not record history: " + transferId);
            }
        }
    }

    public BigDecimal balance(
            Connection connection, long accountId
    ) throws SQLException {
        String sql = """
                SELECT balance FROM accounts WHERE account_id = ?
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, accountId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException(
                            "Account not found: " + accountId);
                }

                BigDecimal value = rs.getBigDecimal("balance");
                if (value == null) {
                    throw new SQLException(
                            "Invalid balance: " + accountId);
                }
                return value;
            }
        }
    }
}
```

Placing `balance >= ?` in **the same `UPDATE` statement** ensures the "only debit when funds are sufficient" constraint is checked as the database performs the update. This avoids the dangerous "`SELECT balance` → check in Java → unconditional `UPDATE`" pattern, which is vulnerable to races between transactions. Still, overall correctness depends on isolation, locks, and DB behavior under concurrency.

The repository closes statements and result sets, but never calls `connection.close()`. This distinction allows `debit`, `credit`, `insertHistory`, and `balance` to work together inside the caller's explicit transaction context.

### 4.4. Service: Deciding the Unit of Work to Commit Together

```java
import java.math.BigDecimal;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferService {
    public record TransferReceipt(
            String transferId,
            BigDecimal fromBalance,
            BigDecimal toBalance
    ) {}

    private final JdbcTransactionRunner transactions;
    private final AccountRepository accounts;

    public TransferService(DataSource dataSource) {
        transactions = new JdbcTransactionRunner(dataSource);
        accounts = new AccountRepository();
    }

    public TransferReceipt transfer(
            String transferId,
            long fromAccount,
            long toAccount,
            BigDecimal amount
    ) throws SQLException {
        if (transferId == null
                || transferId.isBlank()
                || transferId.length() > 36) {
            throw new IllegalArgumentException("Invalid transferId");
        }
        if (fromAccount == toAccount) {
            throw new IllegalArgumentException(
                    "Source and destination accounts must differ");
        }
        if (amount == null
                || amount.signum() <= 0
                || amount.scale() > 2) {
            throw new IllegalArgumentException(
                    "amount must be positive and have at most 2 decimal places");
        }

        return transactions.run(connection -> {
            accounts.debit(connection, fromAccount, amount);
            accounts.credit(connection, toAccount, amount);
            accounts.insertHistory(
                    connection, transferId,
                    fromAccount, toAccount, amount);

            // These two reads are also inside the same transaction.
            BigDecimal fromBalance =
                    accounts.balance(connection, fromAccount);
            BigDecimal toBalance =
                    accounts.balance(connection, toAccount);

            // Return a DTO independent of ResultSet/Connection.
            return new TransferReceipt(
                    transferId, fromBalance, toBalance);
        });
    }
}
```

All SQL inside the lambda receives **the same `connection` variable**. `TransferService` decides the step order and business invariants; `JdbcTransactionRunner` is responsible for concluding the transaction. The return value is `TransferReceipt`, a Java object independent of the closed connection.

Calling `transfer("tx-001", 100, 200, new BigDecimal("50.00"))` performs a successful transaction:

```text
BEGIN (JDBC: setAutoCommit(false))
    UPDATE account 100: -50.00
    UPDATE account 200: +50.00
    INSERT transfer_history: tx-001
    SELECT new balance of 100
    SELECT new balance of 200
COMMIT
Return TransferReceipt
```

`BEGIN` here explains the transactional meaning; JDBC does not require the application to send the literal SQL string `BEGIN` in the example. With `setAutoCommit(false)`, transaction state is managed through `Connection` methods.

## 5. Interpreting Success, Failure, and Unknown Outcomes

| Scenario | What happens in code | Data expectation |
|---|---|---|
| All operations valid, `commit()` succeeds | Callback returns DTO; runner commits and closes connection | Both balances and history are saved together |
| Source account has insufficient funds | `debit()` updates 0 rows, throws `SQLException` | Runner rolls back; no credit or history written |
| Destination account does not exist | `debit()` ran, then `credit()` updates 0 rows | Runner rolls back; source balance returns to pre-transaction value |
| Duplicate `transfer_id` primary key | `insertHistory()` rejected by DB | Runner rolls back both updates |
| Runtime error inside callback | Runner catches and attempts rollback, then rethrows | No partial commit if rollback succeeds |
| `rollback()` also fails | Rollback error stored in suppressed exceptions | Cannot claim DB undid changes; must inspect state |
| `commit()` fails due to lost connection | Runner attempts rollback, but commit outcome may be ambiguous | Must not automatically assert the transaction was not recorded |
| Closing or restoring connection fails after commit | Caller may receive an error even though data committed | Must distinguish post-commit errors from pre-commit errors |

For high-reliability operations, use a stable request identifier (`transfer_id`) and a business state-check mechanism to handle **uncertain commit outcomes**. Do not blindly retry a financial transaction if it might have committed before the connection dropped; design idempotency and reconciliation according to your system's rules.

## 6. Who May Commit, Roll Back, Close, and Modify Connection?

A repository interface accepting a `Connection` is a **resource-borrowing contract**:

```java
public long createOrder(Connection connection, OrderData order)
        throws SQLException {
    // Create statement, bind parameters, executeUpdate, read generated keys...
    // Close only ResultSet and PreparedStatement created by this method.
    // Do not close/commit/rollback the caller's Connection.
}
```

This snippet illustrates the signature and responsibilities, not a complete standalone method definition.

Several rules to establish as codebase conventions:

- **Only one layer owns the transaction.** If business method B is called by method A which is running a transaction, B must receive `Connection` from A or receive a `TransactionContext` containing that connection. B must not open a separate transaction when it is meant to join the same transaction.
- **Repositories do not change transaction modes.** Calling `commit()`, `rollback()`, `setAutoCommit(...)`, or `setTransactionIsolation(...)` can alter the outcome of other operations on the same connection.
- **Do not retain `Connection` after the callback exits.** Never store a connection in a singleton field, cache, uncleaned `ThreadLocal`, or return it to a caller to continue invoking after the runner closes it.
- **Do not return resources tied to the connection.** A `ResultSet` or lazy stream backed by a `ResultSet` cannot be used after the transaction ends. Map to DTOs/collections while the connection is open, or design a streaming API with explicit lifecycle ownership.

### 6.1. The Trap of Calling DataSource from an Inner Repository

Suppose `transfer` passes `Connection` to `accounts.debit`, yet inside `accounts.insertHistory` it calls `dataSource.getConnection()`. Then `insertHistory` can commit independently and will not roll back along with the two transfer steps.

The way to prevent this is to design transaction-participating repository operations with a required `Connection` parameter, while testing rollback across all affected tables. A repository class may still hold a `DataSource` for standalone CRUD methods, but you must clearly distinguish which methods use a passed-in connection and which manage their own transaction.

### 6.2. Do You Need a TransactionContext Object Instead of Raw Connection?

As a system grows, you can wrap information in an explicit context:

```java
public record JdbcContext(Connection connection) {}
```

Repositories can accept `JdbcContext` and access `context.connection()`. This helps if you want to attach tracing IDs, configuration, or statement-allocation policies. However, **wrapping `Connection` does not by itself prevent code from calling commit/close**. To truly restrict repository capabilities, design a narrower context interface or enforce architectural checks and code conventions. In standard JDBC learning examples, passing `Connection` directly is a simple way to make ownership and transaction flow obvious.

## 7. Isolation, Locking, and Effects of Concurrent Operations

Passing a single `Connection` unifies the transaction boundary, but it does not automatically solve all data contention issues. The isolation level still governs how concurrent transactions observe and update data.

Common JDBC levels include:

| JDBC Constant | Basic goal | Considerations |
|---|---|---|
| `Connection.TRANSACTION_READ_UNCOMMITTED` | Allows low isolation (DB-dependent) | May see uncommitted data on supporting systems; some DBs upgrade the effective level |
| `Connection.TRANSACTION_READ_COMMITTED` | Avoids reading uncommitted data | Data can change between reads within the same transaction |
| `Connection.TRANSACTION_REPEATABLE_READ` | Increases consistency of repeated reads | Behavior with phantoms, snapshots, and locks depends on DB |
| `Connection.TRANSACTION_SERIALIZABLE` | Aims for effects equivalent to serial execution | Increases risk of lock waits, deadlocks, or errors requiring retry |

Supported levels and exact semantics must be verified with your DB/driver. `connection.getMetaData().supportsTransactionIsolationLevel(level)` checks driver-advertised support; it does not replace concurrency testing.

If a specific isolation level must be configured for a transaction, the **layer owning the Connection** should set it, save the original level, and restore it before returning the connection to the pool. Configure it at the proper moment before transaction work begins, because some DBMSs disallow changing isolation mid-transaction or have specific state-change semantics. Do not let a repository change isolation for remaining steps.

### Example Contention When Debiting Balances Concurrently

If two concurrent transactions read a balance of `100`, each checks in Java, and then runs `UPDATE accounts SET balance = ?` with its precomputed new balance, the second update can overwrite the first update's result (lost update).

In the repository example, the SQL statement:

```sql
UPDATE accounts
SET balance = balance - ?
WHERE account_id = ? AND balance >= ?
```

places both the condition and subtraction directly into a single DB update operation. This is generally safer than an unlocked read–modify–write. Still, if a transaction makes decisions across multiple rows or tables, you must evaluate isolation, update conditions, constraints, and appropriate lock ordering.

Concurrent transfers across multiple accounts also risk **deadlocks**—for example, transaction A updates account 1 then 2, while transaction B updates 2 then 1. A rule to lock/update in a consistent identifier order can reduce deadlocks, though the implementation must be adjusted to preserve correct debit/credit rules. When the DB reports a deadlock or serialization error, retry the **entire transaction from the beginning using a fresh Connection/transaction** only when business rules allow, with bounded attempts and backoff. Do not keep using a transaction that the DB has already marked failed.

## 8. Savepoints: Partial Undo While Staying on the Same Connection

A transaction sometimes includes an optional step—for example, after saving an order, trying to save a secondary note, where the main part is still allowed to commit if the secondary step fails. If the DBMS and driver support savepoints, **the transaction owner** can explicitly set a recovery marker:

```java
Savepoint checkpoint = connection.setSavepoint();

try {
    optionalRepository.save(connection, optionalData);
} catch (SQLException optionalFailure) {
    connection.rollback(checkpoint);
    // Only ignore optionalFailure if business rules accept it
    // and the transaction state remains valid after rolling back to the savepoint.
}
```

This snippet assumes `connection` is in an explicit transaction (`autoCommit=false`), `optionalRepository` and `optionalData` already exist, and `java.sql.Savepoint` is imported. The application may call `connection.releaseSavepoint(checkpoint)` while it is still valid and supported by the driver, per DB policy.

**Savepoints do not create independent transactions.** A `commit()` on the connection still commits all remaining changes in the transaction. If rolling back to the savepoint fails, do not swallow the error and commit an uncertain state; let the error propagate to the coordinating layer to attempt a full rollback.

Some DBs/drivers do not support savepoints or restrict them with DDL and special commands. You can check `connection.getMetaData().supportsSavepoints()`, and you should test real scenarios.

## 9. Limitations to Remember When Passing a Connection

### 9.1. Do Not Share One Connection Across Parallel Operations

`Connection`, `PreparedStatement`, and `ResultSet` are stateful, and thread safety/synchronization depends on the driver. Avoid passing the same connection into multiple threads, `CompletableFuture`s, parallel streams, or concurrent asynchronous tasks inside one transaction. Parallel processing usually requires a separate design for locking, transactions, and work distribution.

If a method inside the callback spawns an async task and returns immediately, the runner can commit/close before the task finishes. The explicit callback model here assumes all transactional work runs **synchronously and completes before the callback returns**.

### 9.2. Do Not Keep a Transaction Open During Network Calls or User Waits

Long transactions hold locks, increase wait times, cause deadlocks, occupy pool connections, or extend snapshot lifetimes. Read and normalize input outside the transaction whenever DB access is not needed; keep only the statements that must be consistent inside it. Avoid making HTTP calls to other services or waiting for user interaction while holding a transaction open, unless you have an explicit consistency and error-handling design.

### 9.3. One Connection Does Not Span Multiple Independent Resources

A JDBC `Connection` normally manages a transaction on **one connection to one DB**. If the business operation also writes to another database, sends to a message broker, or calls an external service, rolling back the first connection does not undo operations outside its scope.

The system may need platform-supported distributed transactions (such as JTA/XA), a transactional outbox, idempotent consumers, or sagas depending on requirements. Passing a plain `Connection` across repositories only solves the transaction boundary on the owned connection.

### 9.4. Do Not Misunderstand Changing autoCommit

Under the JDBC contract, changing `autoCommit` while a transaction is in progress can cause the current transaction to be committed. Therefore, **do not enable `autoCommit(true)` as "cleanup" before resolving the transaction** with commit/rollback. Likewise, never change `autoCommit` from deep inside a repository.

In the runner code, the `resolved` flag allows restoring `autoCommit` only after commit or rollback completes without error. This is a key distinction between ordinary resource cleanup and cleaning up a session carrying a transaction.

## 10. Integration Testing Explicit Transactions

Tests should use a DB/driver close to the deployment environment, seed sample data in an isolated scope, execute `TransferService`, and re-query the tables after the method finishes.

| Scenario | Condition | Post-transaction expectation |
|---|---|---|
| Transfer succeeds | A has 100, B has 20, transfer 30 | A = 70; B = 50; exactly one history row |
| Insufficient source balance | A has 10, transfer 30 | A/B unchanged; no history row |
| Destination does not exist | A has enough, B absent from table | A is not debited; no history row |
| History insert fails | Duplicate `transfer_id` or constraint violation | Both debit and credit are rolled back |
| Runtime error at middle step | Callback throws `RuntimeException` after debit | No partial updates remain |
| Read within same transaction | Read balances after two `UPDATE`s, before commit | Sees own transaction's changes per DB semantics |
| Read from another connection before commit | Hold an uncommitted transaction and read from another session | Observe isolation differences; do not treat uncommitted data as published |
| Multiple concurrent transactions | Opposite-direction transfers and concurrent withdrawals | No negative balance; history and total balance consistent with committed transactions |
| Simulate commit/rollback failure | Use controlled environment or appropriate fault injection | Error reported clearly; mechanism exists to reconcile uncertain state |

An important check is **reading the data after the transactional connection has closed**, using a new connection, to verify the truly committed or rolled-back state. Confirm atomicity only after checking all participating tables, not merely because each `executeUpdate()` reported success.

Driver, pool, and transaction tests may also cover correctness of `autoCommit`, `isolation`, returning connections to the pool, and timeout limits. Do not rely solely on JDBC mocks to draw conclusions about real rollback behavior.

## 11. Design Questions to Answer Before Implementation

| Question | Decision direction |
|---|---|
| Who opens and closes the connection? | A single coordinating layer responsible for the entire transaction. |
| Who is allowed to call `commit()` or `rollback()`? | Only the transaction owner, or a delegated transaction manager. |
| How does a repository join an active transaction? | Receive `Connection` explicitly from the caller and use it for all SQL in that scope. |
| Can a self-opening repository be called from inside the callback? | Only if that operation is **intentionally** transactionally independent; if it must be atomic with the group, use the passed-in connection. |
| Can a method return a `ResultSet` after the callback ends? | No; map data while the connection is open or design a separate lifecycle. |
| What if you want to nest an independently undoable step? | Consider a savepoint if supported by the DB; do not assume independent nested transactions exist. |
| What if the DB returns a serialization/deadlock error? | Roll back the old transaction and retry the entire unit of work per a designed policy. |
| What if commit reports a lost-connection error? | Outcome may be unknown; use a request identifier, inspection, and duplicate prevention. |
| What if multiple DBs or message brokers participate? | Need a multi-resource consistency strategy; a single Connection is insufficient. |

### Practice Exercise

Add a `transferWithMemo` method to `TransferService` that includes an operation writing `transfer_note` after updating balances and before committing.

1. Write `TransferNoteRepository.save(Connection, ...)` using `PreparedStatement`, closing only the statement.
2. Make `save` fail via a column or key constraint violation; verify balances and history both roll back.
3. Intentionally change `save` to a version that calls `dataSource.getConnection()` itself; observe why atomicity breaks or blocking/different consistency issues appear depending on the DB.
4. Fix it so all repositories receive the exact same `Connection`; add a runtime-error test case.
5. If business rules allow skipping the note write, try a savepoint and compare partial rollback scope against full rollback.

## 12. Key Takeaways

- **A transaction in JDBC is tied to a specific Connection**, not automatically attached to a Java call chain or a `DataSource` in general.
- **Passing Connection explicitly** is a direct way for multiple repositories to join the exact same transaction context.
- **One owner manages commit, rollback, and close**; repositories only create and close their own statements/result sets.
- **Sharing one transaction does not automatically guarantee concurrency safety**: you still need atomic SQL, isolation, lock ordering, retries, and proper DB constraints.
- **Handle cleanup errors and uncertain commit outcomes too**; avoid changing `autoCommit` when rollback fails.
- **Code is verified only when failures mid-chain are tested** across multiple operations, and post-rollback data is observed from an independent connection.
