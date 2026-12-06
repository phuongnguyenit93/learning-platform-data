# Reading and Changing `autoCommit` in JDBC

## 1. What Is `autoCommit` and Which Object Does It Belong To?

In **JDBC (Java Database Connectivity)**, a Java application accesses a relational database through a `java.sql.Connection` object. Besides creating `Statement` and `PreparedStatement`, `Connection` also manages how SQL statements on **that same connection** are grouped into transactions.

The **`autoCommit`** property determines whether JDBC automatically commits each SQL statement upon completion:

- **`autoCommit = true`:** SQL statements are executed and committed as individual transactions according to the JDBC contract. Developers normally do not need to call `commit()` after each statement.
- **`autoCommit = false`:** The application explicitly decides when to end a transaction using `commit()` or `rollback()`. Consecutive statements on the same connection can belong to the same transaction.

By default in JDBC, a new `Connection` has `autoCommit` set to `true`. However, a `DataSource`, connection pool, or framework may reconfigure the connection before handing it to the application. Therefore, when behavior depends on the initial state, **read the actual value via `getAutoCommit()`**.

```mermaid
flowchart LR
    A["Java Application"] --> B["JDBC Connection<br/>autoCommit = true / false"]
    B --> C["JDBC driver"]
    C --> D[("DBMS: transactions, locks, data")]
    E["Statement / PreparedStatement"] --> B
    F["getAutoCommit / setAutoCommit"] --> B
    G["commit / rollback"] --> B
```

The `autoCommit` mode is **state of the `Connection`**, not an independent state of each `PreparedStatement`, a global variable for the entire application, or a setting applied across every account in the DBMS. Two different connections can operate in two different modes.

## 2. Essential API: `getAutoCommit()` and `setAutoCommit(boolean)`

Both methods are defined on `java.sql.Connection`:

```java
boolean getAutoCommit() throws SQLException;
void setAutoCommit(boolean autoCommit) throws SQLException;
```

| Method | Purpose | Result or Effect |
| --- | --- | --- |
| `getAutoCommit()` | Reads the connection's current mode | `true` or `false` |
| `setAutoCommit(false)` | Switches to manual transaction management | Subsequent SQL statements must be ended with `commit()` or `rollback()` |
| `setAutoCommit(true)` | Switches to auto-commit mode | **May commit the current transaction** when actually changing from `false` to `true` |
| `commit()` | Confirms changes in the current transaction | Ends a manual transaction when `autoCommit = false` |
| `rollback()` | Cancels uncommitted changes in the current transaction | Ends a manual transaction when `autoCommit = false` |

These methods can throw `SQLException`, for example due to a closed connection, communication failure, or an invalid request in the current state.

### 2.1. Reading the Current State

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public class AutoCommitInspector {
    public static void inspect(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            boolean autoCommit = connection.getAutoCommit();
            System.out.println("autoCommit = " + autoCommit);
        }
    }
}
```

This example assumes `dataSource` is validly configured to connect to the DBMS. Calling `getAutoCommit()` does not toggle the mode; it simply returns the state of **the connection currently in use**.

### 2.2. Changing the State

```java
try (Connection connection = dataSource.getConnection()) {
    boolean oldValue = connection.getAutoCommit();
    System.out.println("Initially: " + oldValue);

    connection.setAutoCommit(false);
    System.out.println("After disabling: " + connection.getAutoCommit());

    // No SQL run yet; no data changes to commit.
    connection.setAutoCommit(true);
    System.out.println("After re-enabling: " + connection.getAutoCommit());
}
```

This snippet is only for illustrating reading/changing the mode. In real business logic, **do not arbitrarily re-enable `true` while an unfinished transaction is active**, because changing modes can commit pending updates.

## 3. How `autoCommit = true` Works

In auto-commit mode, once an SQL statement finishes, JDBC requests committing the transaction containing that statement. Example:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(true);

    try (PreparedStatement update = connection.prepareStatement(
            "UPDATE products SET active = TRUE WHERE id = ?")) {
        update.setLong(1, 10L);
        int affected = update.executeUpdate();
        System.out.println("Updated rows: " + affected);
    }
}
```

If the update completes successfully and the DBMS supports corresponding transactions, the change is committed under the current mode. The next statement on the same connection is not automatically grouped into the previous transaction.

**Note on when a statement "completes":** For ordinary update statements, completion usually aligns with when execution finishes. For queries returning a `ResultSet`, JDBC ties completion to the result lifecycle; for example, a `SELECT` typically completes only when the associated `ResultSet` is closed. Consequently, an open large-read query can hold resources/transactions longer than the `executeQuery()` call itself.

Mode `true` is convenient for standalone queries or single operations, but **does not guarantee atomicity across multiple business-related SQL statements**. For instance, a stock-deduction statement already committed before an order-creation statement fails will not be undone automatically by the second statement's failure.

## 4. How `autoCommit = false` Works

When `connection.setAutoCommit(false)` is called, the application chooses to end transactions explicitly. Next:

1. Execute one or more SQL statements on **the same `Connection`**.
2. If all required operations succeed, call `connection.commit()`.
3. If an operation fails and the whole group must be cancelled, call `connection.rollback()`.

```mermaid
sequenceDiagram
    participant A as Java Application
    participant C as JDBC Connection
    participant D as DBMS
    A->>C: setAutoCommit(false)
    A->>C: executeUpdate(SQL A)
    C->>D: SQL A (in transaction)
    D-->>C: Result A
    A->>C: executeUpdate(SQL B)
    C->>D: SQL B (same transaction)
    D-->>C: Result B
    alt Both succeed
        A->>C: commit()
        C->>D: COMMIT
    else Error occurs
        A->>C: rollback()
        C->>D: ROLLBACK
    end
```

There is no need to manually send raw SQL `BEGIN TRANSACTION` in most normal JDBC usage. Once auto-commit is disabled, the driver/DBMS manages the transaction start point per the JDBC contract. After a `commit()` or `rollback()`, the mode remains `false` until changed again; subsequent SQL operations can begin a new transaction.

**Do not call `commit()` or `rollback()` to end a transaction manually when `getAutoCommit() == true`.** Under the JDBC contract, these methods are only valid with auto-commit disabled and may throw `SQLException` if called while auto-commit is enabled.

## 5. Most Important: Switching from `false` to `true` Can Implicitly Commit

An easily overlooked rule of `Connection.setAutoCommit(...)` is: **if the method is called during a transaction and the auto-commit mode actually changes, the current transaction is committed**. Calling the method with its existing value is a no-op.

The example below illustrates a dangerous bug:

```java
connection.setAutoCommit(false);

try (PreparedStatement statement = connection.prepareStatement(
        "UPDATE accounts SET balance = balance - 100 WHERE id = 1")) {
    statement.executeUpdate();
}

// DANGEROUS if you intended to cancel changes:
// Switching false -> true can commit the pending update.
connection.setAutoCommit(true);

// At this point, rollback can no longer undo the just-committed transaction.
```

Never use `setAutoCommit(true)` as a way to "clean up a transaction" or replace `rollback()`. Always **commit or rollback explicitly before restoring the mode**.

### 5.1. State Transition Table

| Prior State | Call | Important Outcome |
| --- | --- | --- |
| `true` | `setAutoCommit(true)` | No mode change; no state transition occurs |
| `true` | `setAutoCommit(false)` | Switches to manual transactions; subsequent SQL in scope must be explicitly ended |
| `false` | `setAutoCommit(false)` | No mode change; **does not auto-commit** the active transaction |
| `false` | `setAutoCommit(true)` | Switches to auto-commit; **the active transaction is committed upon mode change** |

The key point is not that every `setAutoCommit` call triggers a commit: this special commit behavior is specifically tied to **changing the mode while a transaction is active**. Because transaction state can become complex when SQL fails or connections drop, the safest approach is never to change the mode in the middle of an unfinished unit of work.

## 6. Practical Example: Disabling `autoCommit` for Two Operations That Must Succeed Together

Suppose the application needs to **reserve inventory** and **create a reservation record** in one transaction. Both SQL statements must succeed together; if creating the record fails, the deducted stock must be undone. The example assumes the DBMS supports transactions for the relevant tables:

```sql
-- Illustrative schema; may require adjustments per DBMS.
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available_qty INTEGER NOT NULL
);

CREATE TABLE reservations (
    reservation_id BIGINT PRIMARY KEY,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL
);
```

The Java method below acquires its own owned connection from `DataSource`. After reading and saving the initial state, it disables auto-commit, executes both operations, and then commits or rolls back. It **only restores the mode once the transaction has ended cleanly via commit/rollback**; this is a crucial detail because switching from `false` to `true` can implicitly commit if rollback fails.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class InventoryReservation {
    private final DataSource dataSource;

    public InventoryReservation(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void reserve(long reservationId, long productId, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();
            connection.setAutoCommit(false);

            boolean transactionEnded = false;
            Throwable primaryFailure = null;
            try {
                String decreaseStock = """
                    UPDATE inventory
                    SET available_qty = available_qty - ?
                    WHERE product_id = ? AND available_qty >= ?
                    """;

                try (PreparedStatement update =
                        connection.prepareStatement(decreaseStock)) {
                    update.setInt(1, quantity);
                    update.setLong(2, productId);
                    update.setInt(3, quantity);

                    if (update.executeUpdate() != 1) {
                        throw new SQLException(
                            "Product does not exist or insufficient stock");
                    }
                }

                String createReservation = """
                    INSERT INTO reservations
                        (reservation_id, product_id, quantity)
                    VALUES (?, ?, ?)
                    """;

                try (PreparedStatement insert =
                        connection.prepareStatement(createReservation)) {
                    insert.setLong(1, reservationId);
                    insert.setLong(2, productId);
                    insert.setInt(3, quantity);
                    if (insert.executeUpdate() != 1) {
                        throw new SQLException("Unable to create reservation");
                    }
                }

                connection.commit();
                transactionEnded = true;
            } catch (SQLException | RuntimeException failure) {
                primaryFailure = failure;
                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                // Do not switch false -> true if rollback also failed:
                // doing so risks committing dangling work.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(originalAutoCommit);
                    } catch (SQLException restoreFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(restoreFailure);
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

**Meaning of each part:**

- `originalAutoCommit = connection.getAutoCommit()` reads the actual state of the allocated connection, rather than assuming the pool always returns `true`.
- `setAutoCommit(false)` creates a scope where **both** statements can be committed together.
- Both `PreparedStatement`s use **the same connection**; if they used two separate connections, calling `rollback()` on one connection would not undo changes on the other.
- `UPDATE ... WHERE available_qty >= ?` and checking `executeUpdate() == 1` reject insufficient stock directly within the update statement. This does not replace all business validations or constraints.
- `commit()` confirms both the stock update and the reservation record. If any step throws an error, `rollback()` attempts to cancel uncommitted changes.
- After a successful commit/rollback, `setAutoCommit(originalAutoCommit)` restores the borrowed state. If rollback fails, the code does not re-enable auto-commit; the connection is closed at the end of the scope.

**Limitations of the example:** In real systems, you also need to manage `reservationId` for idempotency, access permissions, connection-loss errors, and uncertain commit outcomes. If rollback fails, the transaction state cannot be assumed clean; the connection pool needs a mechanism to detect/discard broken connections. This example uses a connection directly owned by the method; do not apply it verbatim when a framework already owns the transaction.

## 7. Risks of Mismanaging `autoCommit`

### 7.1. Re-enabling `true` in `finally` Without Knowing Whether Rollback Succeeded

A common but potentially dangerous pattern is:

```java
connection.setAutoCommit(false);
try {
    // Multiple SQL statements...
} finally {
    connection.setAutoCommit(true); // Can commit un-rolled-back work!
}
```

If an error occurs mid-way while the transaction is still active and the restore command runs without `rollback()`, incomplete changes **may be committed unintentionally**. Separate the two responsibilities: **finish the transaction** first, then **restore connection settings**.

### 7.2. Forgetting to Commit or Rollback

When `autoCommit = false`, newly updated data may not yet be visible as committed changes to other connections. Keeping a transaction open for long increases lock holding, snapshot retention, resource consumption, and contention for other requests.

Do not rely on `Connection.close()` to implicitly "auto-rollback" or "auto-commit" all unfinished work. Under JDBC, the result of closing a connection with an unfinished transaction is **implementation-defined**. Applications should confirm or cancel transactions explicitly before closing.

### 7.3. Changing the Mode of a Framework-Managed Connection

In Spring or systems with a transaction manager, the framework may have already called `setAutoCommit(false)` and managed commit/rollback boundaries itself. If a repository calls `setAutoCommit(true)` on its own, it can prematurely commit the framework's transaction.

Rule: **the component owning the transaction decides the auto-commit mode and when the transaction ends**. The repository layer should simply execute SQL on the provided connection if the transaction is managed by an outer layer.

### 7.4. Sharing One Connection Across Independent Threads

`autoCommit` is a property of the whole connection. If thread A disables auto-commit and thread B shares the connection and re-enables it, thread A's transaction can be unexpectedly committed. Never share a `Connection` across independent requests or threads as a concurrency-safe resource.

### 7.5. Trusting a Connection Pool's Default State

A pool may set its own default value, or reset state when returning a connection. This depends on the specific pool and configuration. If a method must work with manual transactions, inspect the initial state and determine who is responsible for restoration. Never assume two `dataSource.getConnection()` calls return the same connection or the exact same state.

## 8. Special Considerations About Transactions and DBMSs

### 8.1. `autoCommit` Does Not Replace DDL Knowledge

DDL statements such as `CREATE TABLE`, `ALTER TABLE`, or `DROP TABLE` can have special commit rules. Some DBMSs implicitly commit before/after DDL or do not support rolling back certain DDL commands, regardless of Java's transaction intent. Do not assume `setAutoCommit(false)` makes every DDL statement rollback-capable.

### 8.2. Databases Vary in Transaction Support

JDBC provides transaction management APIs, but actual capabilities depend on the DBMS, storage engine, statement type, and configuration. You can use `DatabaseMetaData.supportsTransactions()` to check general support, then consult DBMS documentation for specific cases.

### 8.3. Isolation Level Is a Separate Setting

`autoCommit` determines **who ends a transaction and when**; *transaction isolation* determines **interaction/visibility** between concurrent transactions. Example:

```java
connection.setTransactionIsolation(
        Connection.TRANSACTION_READ_COMMITTED);
connection.setAutoCommit(false);
```

Choosing isolation and auto-commit are two separate decisions. A manual transaction can still encounter conflicts, deadlocks, or concurrency anomalies depending on isolation/DBMS; merely setting `false` does not guarantee all data access is strictly serializable.

### 8.4. Failed Commits Can Leave an Indeterminate State

When `commit()` throws `SQLException` due to connection loss or timeout, the application **does not always know for sure** whether the DBMS committed or not. Record unique request IDs, use idempotent operations where possible, classify SQLState, and design status-checking/reconciliation before retrying. Do not re-run an operation with side effects merely because `commit()` threw an error.

## 9. Reading and Changing `autoCommit` When Using `DataSource`

In small programs using `DriverManager.getConnection(...)`, code usually owns the entire connection lifecycle. In pooled applications, `DataSource.getConnection()` may return a **proxy**; `close()` usually means returning the connection to the pool, not necessarily closing the physical connection.

| Scenario | Who Decides `autoCommit`? | Approach |
| --- | --- | --- |
| Standalone JDBC script creating its own connection | The code using the connection itself | Read state, change if needed, commit/rollback before closing |
| Service acquiring its own connection from a pool and managing transactions manually | Service or designated owning infrastructure layer | Keep transactions short, restore state safely, close connection promptly |
| Code running inside a framework-managed transaction | Transaction manager/framework | Do not manually change auto-commit/commit/rollback inside repositories |
| Running a single standalone `SELECT` | Usually no need to change manually | Use the default state configured by infrastructure |
| System supporting multiple DBMSs | Application defines scope; DBMS/driver executes | Use standard APIs while verifying transaction and DDL capabilities |

When using a pool, "returning to the pool" does not remove the obligation to close `ResultSet` and `Statement`. Every JDBC operation should use `try-with-resources` or equivalent framework resource management.

## 10. Observing and Inspecting State for Diagnostics

Reading `getAutoCommit()` is useful when diagnosing why a transaction did not commit or why `commit()` failed. However, this value **does not tell you** which SQL statements ran, how many changes are in the transaction, or whether the DBMS successfully committed an earlier request.

Example of a read-only inspection helper:

```java
public static void logConnectionMode(Connection connection)
        throws SQLException {
    System.out.println("JDBC autoCommit: " + connection.getAutoCommit());
}
```

For deeper analysis, use controlled logs and metrics:

- Record transaction start/end points along with request IDs, without logging passwords, secret connection strings, or sensitive values.
- Monitor connection wait times from the pool, active borrowed connections, and transaction hold duration.
- Inspect long-locked queries, deadlocks, and transaction states on the DBMS side when tools are available.
- Measure `executeUpdate()`, `commit()`, and `rollback()` separately when investigating latency causes.

Never toggle `autoCommit` inside a logging utility "just to test," as doing so can alter the transaction state of active business work.

## 11. Common Mistakes and Resolutions

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| `commit()` throws `SQLException` | Connection has `autoCommit = true` or a connection issue occurred | Check `getAutoCommit()`, transaction ownership, and JDBC error |
| Step 1 update persists even though step 2 failed | Two statements auto-committed independently or `setAutoCommit(true)` called too early | Group statements in a manual transaction on the same connection |
| Changed data not visible on other connections | Transaction not yet committed or different isolation level | Verify `commit()`, isolation, and transaction state |
| Transaction committed while preparing to return connection to pool | Re-enabled `true` before rollback/commit | Finish the transaction explicitly before restoring the mode |
| Connection holds locks too long | `autoCommit=false` without finishing the transaction | Audit all error branches and resource hold times |
| Repository breaks framework transaction | Calling `setAutoCommit` or `commit` inside a managed transaction | Yield control to the transaction manager |
| DDL results cannot be rolled back | DBMS performs implicit commit or does not support DDL rollback | Consult DBMS documentation and SQL dialect rules |
| After network error, unclear if request completed | Response lost during `commit()` | Design status reconciliation and idempotency |

## 12. Self-Check Exercises

**Question 1.** A new connection has `getAutoCommit() == true`. The application runs two `UPDATE` statements; the first succeeds, and the second fails. By default, is the first statement rolled back?

**Answer:** No. In auto-commit mode, each completed SQL statement is committed individually; an error in a later statement does not automatically roll back an earlier one.

**Question 2.** After `setAutoCommit(false)`, the application executes two SQL statements successfully and wants to keep the changes. What must it do?

**Answer:** Call `connection.commit()` on the exact connection that executed both statements. To cancel uncommitted changes, call `rollback()` instead.

**Question 3.** After an `UPDATE` statement in `false` mode, `setAutoCommit(true)` is called to "restore the default" without calling `commit()` or `rollback()`. What can happen?

**Answer:** Changing the mode during a transaction commits the current transaction. This is not a safe way to cancel unfinished operations.

**Question 4.** Inside a framework's transaction manager, should repository code call `setAutoCommit(false)` to "be sure it runs in a transaction"?

**Answer:** Do not do this arbitrarily. The transaction manager owns the mode and transaction scope; repositories should use the framework-provided connection and transaction.

**Question 5.** Does `setAutoCommit(false)` guarantee that two `UPDATE`s on two different connections commit together?

**Answer:** No. It applies only to the connection it is called on. Transactions spanning multiple connections/data sources require an appropriate transaction coordination mechanism.

**Question 6.** Why should you save `boolean original = connection.getAutoCommit()` before changing the mode?

**Answer:** Because a connection obtained from a pool/framework may not have the default state you expect; once the transaction finishes, the owning component needs to restore the configuration matching the state it received.

## 13. Principles to Remember

**`getAutoCommit()` reads the `Connection`'s current transaction mode; `setAutoCommit(boolean)` changes that mode.** `true` suits standalone statements; `false` allows ending a group of SQL statements with `commit()` or `rollback()`. When switching from `false` to `true` while a transaction is active, JDBC may **commit the active transaction**, so always finalize the transaction before restoring the mode. Applications must clearly define who owns the connection/transaction, handle error branches, and verify behaviors that depend on the driver, pool, or DBMS.
