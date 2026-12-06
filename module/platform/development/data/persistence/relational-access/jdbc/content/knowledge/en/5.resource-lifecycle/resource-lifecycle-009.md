# Connection Closing Behavior When a Transaction Is Unfinished in JDBC

## 1. Why Is `Connection.close()` Not a Command to End a Transaction?

In the **Resource Lifecycle** chapter, two operations that often appear side by side must be distinguished:

- **Ending a transaction:** confirming changes with `commit()` or undoing them with `rollback()`.
- **Ending connection usage:** calling `close()` to release resources or return the connection to a pool.

**JDBC (Java Database Connectivity)** is Java's API for working with relational databases. The `java.sql.Connection` interface contains both transaction methods and resource management methods, yet **closing a connection does not mean proactively committing or rolling back**.

For example, a money transfer application executes two SQL statements:

~~~sql
UPDATE account SET balance = balance - 100 WHERE id = 1;
UPDATE account SET balance = balance + 100 WHERE id = 2;
~~~

If the application executes only the first statement and then closes the connection while the transaction is unfinished, the final balances depend on how the driver, database, and connection management layer handle an open transaction. This is a bug that can corrupt business data, especially when a write operation has multiple steps.

**Rule to remember:** with an application-managed **local JDBC transaction**, explicitly decide `commit()` or `rollback()` **before** calling `close()`.

## 2. `close()` Semantics While a Transaction Is Active

According to the `java.sql.Connection.close()` contract, applications are strongly recommended to perform `commit` or `rollback` before closing a connection that has an active transaction. **If `close()` is called while a transaction is unfinished, the outcome is implementation-defined**—there is no universal rule saying "JDBC always rolls back."

This has direct consequences:

| Situation | What can be asserted under proper JDBC usage |
| --- | --- |
| `autoCommit=false`, `UPDATE` executed, no `commit/rollback` yet, `close()` called | **Do not rely on a single universal outcome**; inspect the driver, DBMS, and pool contracts. |
| `autoCommit=false`, `commit()` succeeds, then `close()` | The transaction was requested to confirm before releasing the connection. |
| `autoCommit=false`, `rollback()` succeeds, then `close()` | Uncommitted changes in the transaction were requested to undo before releasing the connection. |
| `autoCommit=true`, statement completed and auto-committed per JDBC semantics | There is no manual write transaction left open merely because the application did not call `commit()`. |
| `close()` on a connection pool handle | Normally returns the handle to the pool; handling of unfinished transactions depends on the pool/driver. |

Some systems roll back open transactions when the physical session is closed; some pools proactively roll back before lending the connection to the next borrower; other circumstances may throw errors or follow specific rules. **Do not treat behavior observed in one environment as a guarantee across all JDBC drivers.**

### `isClosed()` does not indicate whether the transaction committed

After closing successfully, `connection.isClosed()` normally returns `true` for that connection object. This value reflects only **the closed state of the JDBC handle**; it cannot answer whether money was committed, rolled back, or whether the previous transaction had an undetermined outcome.

Similarly, `isValid(timeout)` verifies whether the connection is currently usable, not whether a transaction was committed.

## 3. Understanding Transaction Boundaries via `autoCommit`

Typically, a new JDBC connection has `autoCommit=true`. In this mode, each SQL statement is committed automatically when **the statement completes** per JDBC rules. For queries returning a `ResultSet`, completion may involve consuming or closing the result; do not equate "called `executeQuery()`" with "all resources and the transaction have completed."

When the application switches to:

~~~java
connection.setAutoCommit(false);
~~~

the application begins **controlling transaction boundaries itself**: subsequent statements on the same `Connection` belong to the current transaction until `commit()` or `rollback()` occurs. Once one transaction ends, the next statement on that connection can start a new transaction.

~~~mermaid
flowchart TD
    A["Obtain an idle Connection"] --> B["setAutoCommit(false)"]
    B --> C["UPDATE A"]
    C --> D["UPDATE B"]
    D --> E{"Did the whole business flow succeed?"}
    E -->|Yes| F["commit()"]
    E -->|No| G["rollback()"]
    F --> H["Restore connection state if needed"]
    G --> H
    H --> I["close() / return connection to pool"]
~~~

A dangerous misconception is thinking you can call `connection.setAutoCommit(true)` instead of rolling back. **When switching auto-commit mode from `false` to `true`, JDBC specifies that the current transaction is committed.** Therefore:

~~~java
connection.setAutoCommit(false);
updateAccount(connection);

// Do not do this to "clean state" without deciding the transaction:
connection.setAutoCommit(true); // May commit pending changes.
~~~

If you want to undo changes, call `rollback()` **before** restoring `autoCommit=true`.

## 4. Bad Example: Letting `try-with-resources` Decide Transaction Outcome

Java's `try-with-resources` automatically calls `close()` when leaving the block, even when exceptions occur. It **does not automatically insert a `rollback()` call according to business intent**.

~~~java
// Example to avoid: SQL is executed without explicit commit/rollback.
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (PreparedStatement ps = connection.prepareStatement(
            "UPDATE account SET balance = balance - ? WHERE id = ?")) {
        ps.setBigDecimal(1, new BigDecimal("100.00"));
        ps.setLong(2, 1L);
        ps.executeUpdate();
    }

    // If the method ends here, try-with-resources calls close().
    // The transaction has still not been ended via commit()/rollback().
}
~~~

The issue is not `try-with-resources`: that mechanism is very useful for ensuring resources are closed. The issue is **missing a transaction decision before closing**. If software only works in an environment where the pool automatically rolls back, bugs may surface when switching pools, drivers, or configuration.

Another mistake is thinking closing `PreparedStatement` also ends the transaction. `PreparedStatement.close()` only releases statement resources; it **does not replace** `Connection.commit()` or `Connection.rollback()`.

## 5. Good Example: Commit or Roll Back Before Closing the Connection

Suppose you use a relational database supporting transactions for table `account`:

~~~sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(19, 2) NOT NULL,
    CONSTRAINT account_balance_nonnegative CHECK (balance >= 0)
);
~~~

This Java example uses a pre-configured `DataSource` and a single connection to transfer money. Both DAO helpers use **the service's exact `Connection`**; only the service decides when the transaction ends.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (amount == null || amount.signum() <= 0 || fromId == toId) {
            throw new IllegalArgumentException("Invalid transfer information");
        }

        // Example precondition: DataSource returns a newly borrowed connection
        // with no active transaction and autoCommit=true.
        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException("Requires Connection with autoCommit enabled");
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;

            try {
                debit(connection, fromId, amount);
                credit(connection, toId, amount);

                connection.commit();
                transactionEnded = true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                // Only restore when commit/rollback has ended the transaction.
                // If rollback failed, avoid toggling autoCommit which causes implicit commit.
                if (transactionEnded) {
                    connection.setAutoCommit(true);
                }
            }
        } // close() runs after the transaction has been explicitly decided.
    }

    private static void debit(Connection connection, long id,
                              BigDecimal amount) throws SQLException {
        String sql = "UPDATE account SET balance = balance - ? "
                   + "WHERE id = ? AND balance >= ?";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, id);
            ps.setBigDecimal(3, amount);
            if (ps.executeUpdate() != 1) {
                throw new SQLException(
                        "Source account does not exist or insufficient funds");
            }
        }
    }

    private static void credit(Connection connection, long id,
                               BigDecimal amount) throws SQLException {
        String sql = "UPDATE account SET balance = balance + ? WHERE id = ?";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, id);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Destination account does not exist");
            }
        }
    }
}
~~~

### Reading the success flow

1. The service validates inputs and borrows an available `Connection`.
2. Calls `setAutoCommit(false)` to manage the transaction manually.
3. Debits and credits using `PreparedStatement`s created on **the same connection**.
4. Only when both SQL statements succeed, calls `commit()`.
5. After `commit()` succeeds, restores `autoCommit=true` and closes/returns the connection.

### Reading the failure flow

Suppose A was debited, but crediting B discovers the destination account does not exist. The helper throws `SQLException`, and the service attempts `rollback()`; when rollback succeeds, uncommitted changes of the transaction are undone. Only then is the connection state restored and `try-with-resources` calls `close()`.

If rollback fails, **the transaction state may be undetermined**. In the example, `transactionEnded` is not set to `true` when rollback fails, so it does not blindly enable `autoCommit=true`. `close()` still runs to release the handle; in real systems, the pool must have a policy to evict or handle unsafe connections. Because the outcome of closing a connection with a failed transaction is not portable, you must preserve and handle the rollback error rather than claiming the undo succeeded.

**Important limitation:** if `commit()` reports an error due to a connection drop right at confirmation time, the application cannot always tell whether the DBMS committed or not. You can attempt rollback in the error branch, yet a subsequent rollback failure or success does not necessarily prove the earlier transaction was never committed. Real financial operations require reconciliation, request identifiers, and duplicate-processing prevention on retries.

## 6. Situations Where `close()` Can Appear Unexpectedly

### 6.1. `return` or exception inside `try-with-resources`

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    executeUpdate(connection);

    if (someCondition) {
        return; // Java still calls close() before exiting the method.
    }

    connection.commit();
}
~~~

If the condition is true, the method returns before `commit()`; `close()` is called while the transaction is still open. Structure code so that **every path** (success, failure, early `return`) resolves the transaction before leaving connection ownership scope.

Similarly, if `executeUpdate()` throws an exception and the application only uses `try-with-resources` without a rollback branch, the connection will be closed in an explicitly unresolved state.

### 6.2. Exceptions while closing resources

`Connection.close()` can throw `SQLException`. In `try-with-resources`, if the `try` body already threw an exception and `close()` also throws an error, Java keeps the initial exception as primary and records the close error in `getSuppressed()`:

~~~java
try (Connection connection = dataSource.getConnection()) {
    // Handle transaction with explicit commit/rollback.
} catch (SQLException error) {
    System.err.println("Primary error: " + error.getMessage());
    for (Throwable suppressed : error.getSuppressed()) {
        System.err.println("Additional error: " + suppressed.getMessage());
    }
    throw error;
}
~~~

Distinguish **rollback errors** intentionally added by the application via `addSuppressed()` from **resource-closing errors** automatically added by Java. Both can be helpful when tracing why a connection or transaction failed.

### 6.3. DAO accidentally closing a service-managed connection

~~~java
void updateBalance(Connection connection) throws SQLException {
    // Wrong when the caller owns the transaction:
    try (Connection ignored = connection) {
        // Run UPDATE...
    } // Closes the caller's connection too.
}
~~~

When a service must call multiple DAOs in the same transaction, **the service or transaction manager owns the connection**. A DAO should only close the `PreparedStatement`/`ResultSet` it created itself. Closing `Connection` early can terminate the session before the service has a chance to `commit()` or `rollback()`.

### 6.4. Closing a connection with open `ResultSet` or `Statement`

Closing a connection normally renders attached resources unusable. However, closing `ResultSet` or `Statement` is **not** a rollback command for an open transaction. For large queries, leaving cursors/statements open can also hold resources or affect when a statement is considered complete depending on JDBC mode. Close child resources in the proper scope, then finish the transaction, and then close the connection.

## 7. How Does a Connection Pool Change the Meaning of `close()`?

In applications with a pool (for instance using a connection management library's `DataSource`), calling `getConnection()` normally returns a **logical handle** representing a physical connection managed by the pool.

~~~mermaid
flowchart LR
    A["Service"] -->|"getConnection()"| B["Connection handle"]
    B -->|"SQL / transaction"| D[("DBMS")]
    A -->|"handle.close()"| C["Connection pool"]
    C -->|"validate / reset / re-issue"| B
~~~

`Connection.close()` on a logical handle can return the physical connection to the pool rather than dropping the network socket. If `commit/rollback` is omitted, a pool may try to roll back or reset state when the connection is returned, yet **do not treat this behavior as a JDBC standard guarantee for every pool**.

Several things to note:

| Behavior | Practical meaning |
| --- | --- |
| Closing the borrowed handle | Ends usage rights for the current borrow lease. |
| Pool keeps the physical connection | Optimizes the cost of creating new connections; does not mean the old handle remains usable. |
| Pool resets `autoCommit`, isolation, read-only... | Helps the next borrow start with expected state; exact config/mechanism depends on the pool. |
| Pool detects faulty transaction or connection | May roll back, physically close, or evict the connection; monitor pool policies and metrics. |

**Particularly dangerous pitfall:** calling `setAutoCommit(true)` yourself to "reset" a connection before rolling back can **commit unfinished changes**. Even if a pool has automatic state-reset features, the application must still finish transactions proactively.

If rollback fails due to a network failure, a good pool must detect or evict the broken connection. API details for discarding a connection (evict, invalidate, mark broken) vary by library, so no single universal call applies to every `DataSource`.

## 8. When a Framework Manages Transactions

In environments with a transaction manager (such as Spring `@Transactional`, JTA, or a container-managed transaction), **the transaction owner may not be the DAO method**. The framework typically takes responsibility for identifying transaction boundaries, committing or rolling back, and then cleaning up managed resources.

Example of **architectural intent**:

~~~java
// Conceptual code when using an appropriate transaction manager.
@Transactional
public void changeBalances(long fromId, long toId, BigDecimal amount) {
    accountRepository.debit(fromId, amount);
    accountRepository.credit(toId, amount);
}
~~~

In this architecture, repositories must use a connection-acquisition mechanism **that participates in the same transaction manager**. If a DAO creates its own connection outside that context or closes/commits a framework-owned connection itself, operations may fall outside the intended transaction.

Do not mechanically apply manual `Connection.commit/rollback` examples to connections coordinated by JTA/container: some local transaction operations on a managed connection may be invalid or cause conflicts. Follow your framework's contract and its corresponding data-access APIs.

## 9. How to Handle Errors During Commit or Rollback

An important principle is to **distinguish determined outcomes from undetermined outcomes**:

| Event | What the application can conclude |
| --- | --- |
| `commit()` returns normally | Driver reports the transaction committed successfully. |
| `rollback()` returns normally before a successful commit | Driver reports the current transaction rolled back. |
| `rollback()` throws `SQLException` | **Cannot conclude** changes were undone. |
| `commit()` throws `SQLException` on connection loss | May not know whether the DBMS committed or not; reconcile per business rules. |
| `close()` returns normally after an open transaction | Only know close completed per driver/pool; do not deduce the transaction rolled back. |

Do not **blindly** retry a write transaction simply because `commit()` reported an error. For example, in payments or money transfers, the DBMS may have committed while the response never reached the application. Resending a request without idempotency can cause duplicate writes.

For many scenarios, reasonable handling is:

1. Log sufficient `SQLState`, error codes, and cause chains, while avoiding logging secrets or sensitive data.
2. Preserve both rollback errors and connection-close errors via `addSuppressed()`/`getSuppressed()` or equivalent exception handling.
3. Let the pool/transaction manager handle evicting unreliable connections.
4. Decide to retry only after knowing the error type, safe repeatability, and how to verify business state.

## 10. Hands-On Verification with Your DBMS

The following illustrative exercise is useful for **observing** behavior, not as the basis for a design depending on automatic rollback:

1. Create a test table and one record with a known initial balance.
2. Acquire `Connection` A, call `setAutoCommit(false)`, and update the record; do not `commit()`.
3. Use `Connection` B to read the data and note what is observed (may wait on a lock, see the old value, or differ depending on isolation/DBMS).
4. Try calling `A.rollback()` **and then** `A.close()`. Check the result after undoing.
5. Repeat on test data, this time calling `A.commit()` **and then** `A.close()`. Check the persisted result.
6. Only in an isolated test environment, if you want to observe how your driver/pool handles an unfinished transaction on `close()`, use a non-critical table and note the exact driver, DBMS, and pool versions. This result is **not a portable guarantee** for other environments.

A theoretical exercise:

~~~java
connection.setAutoCommit(false);
updateA(connection);
connection.commit();
updateB(connection);
connection.close();
~~~

**Question:** after `close()`, can you be certain `updateB` rolled back?

**Answer:** No. `updateA` belonged to the committed transaction; `updateB` belonged to a new transaction without an explicit `commit/rollback`. The outcome of that transaction upon closing the connection is implementation-dependent. To cancel `updateB`, you must call `rollback()` before `close()`.

## 11. Checklist Before Releasing `Connection`

- **Atomicity:** do all SQL operations that must succeed together use the same `Connection` or the same transaction manager context?
- **Ending the transaction:** does every success path call `commit()` at the right time, and does every failure path attempt `rollback()` without masking errors?
- **Order:** when switching `autoCommit=false` back to `true`, has the transaction already successfully committed/rolled back?
- **Resources:** who creates `ResultSet` and `PreparedStatement`, and are they closed within the proper scope?
- **Ownership:** is the class calling `close()` truly the owner of the connection, or is the connection managed by another service/transaction manager?
- **Pool:** are there policies to detect and evict broken connections, restore state, and limit connection borrow duration?
- **Abnormal errors:** if `commit/rollback` fails, does the application preserve the root cause, avoid false conclusions, and prevent duplicate retries?

**Takeaway:** `Connection.close()` releases usage rights to the connection; it is **not** a portable way to decide the fate of an open JDBC transaction. Call `commit()` when business work completes or `rollback()` when cancellation is needed, and only then close or return the connection to the pool. `try-with-resources` guarantees resource cleanup, while **the application or transaction manager** is responsible for transaction boundaries.
