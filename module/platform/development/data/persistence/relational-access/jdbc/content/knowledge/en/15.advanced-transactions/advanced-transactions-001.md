# Creating Named and Unnamed Savepoints in JDBC

When handling a JDBC transaction, an application sometimes needs to keep operations that have already succeeded while rolling back a subset of operations that occur afterward. A **savepoint** (a checkpoint within a transaction) allows placing a marker so you can `rollback` to that point without canceling the entire transaction. JDBC provides two ways to create a savepoint: **named** and **unnamed**.

This lesson belongs to the **Advanced Transactions** chapter of **JDBC (Java Database Connectivity)**, the Java API used to access relational databases. The focus is on how to manage savepoints via `java.sql.Connection` and `java.sql.Savepoint`, the meaning of each way of setting a marker, and how to handle errors safely.

## 1. What Problem Do Savepoints Solve?

Suppose an order has three operations in the same transaction:

1. Create the order — must succeed.
2. Save a delivery note — can be skipped if the note data is invalid **and business rules allow it**.
3. Record the order creation event — must succeed.

If you set a savepoint right after operation 1, when operation 2 fails, you can roll back to that marker, discard the changes from operation 2, and then continue with operation 3. Finally, `commit()` persists the remaining changes.

```text
BEGIN TRANSACTION       (connection.setAutoCommit(false))
    |
    +-- Create order             [succeeded]
    |
    +-- SAVEPOINT before_note    [set marker]
    |
    +-- Save note                [failed]
    |
    +-- ROLLBACK TO before_note  [undo only changes after marker]
    |
    +-- Record order event       [succeeded]
    |
    +-- COMMIT                   [save order + event]
```

Unlike `Connection.rollback()` (which undoes all uncommitted work in the transaction), `Connection.rollback(savepoint)` only asks the database to undo up to the specified marker.

> **Note:** A savepoint does not create an independent transaction and is not a partial commit command. All remaining changes are only actually confirmed when the outer transaction calls `commit()`.

## 2. Prerequisites Before Creating a Savepoint

Savepoints operate inside a **manually managed transaction**. Before creating one, you need to disable auto-commit mode:

```java
connection.setAutoCommit(false);
```

With a JDBC connection in `autoCommit = true`, each SQL statement is typically committed as soon as it completes; calling `setSavepoint()` in this mode throws an `SQLException` according to the JDBC contract. In addition, not every DBMS or driver supports savepoints.

You can check support via metadata:

```java
boolean supported = connection.getMetaData().supportsSavepoints();
if (!supported) {
    throw new IllegalStateException("Driver/database does not support savepoints");
}
```

In applications using Spring, JTA, or a transaction management framework, creating and rolling back savepoints must also respect the framework's transaction ownership. You should not arbitrarily change `autoCommit` or call `commit()` on a connection currently managed by a transaction manager.

## 3. Two Ways to Create a Savepoint

JDBC represents both types with the `java.sql.Savepoint` interface; how the marker is created is the difference.

### 3.1. Unnamed Savepoint

Call `Connection.setSavepoint()` **without passing arguments**:

```java
import java.sql.Savepoint;

Savepoint checkpoint = connection.setSavepoint();

// You can get the ID assigned by the driver/database for an unnamed savepoint.
int id = checkpoint.getSavepointId();

// When needed, undo back to the checkpoint.
connection.rollback(checkpoint);
```

The application keeps the returned `Savepoint` object to reference the marker. For an unnamed savepoint, `getSavepointId()` returns the marker's ID; do **not** call `getSavepointName()` because that method throws an `SQLException` for an unnamed savepoint.

This approach is suitable when you only need an internal marker with no requirement to express a marker name in source code or diagnostic information.

### 3.2. Named Savepoint

Call `Connection.setSavepoint(String name)` and give it a name expressing its business meaning:

```java
import java.sql.Savepoint;

Savepoint beforeOptionalNote = connection.setSavepoint("before_optional_note");

// For a named savepoint, the name can be retrieved from the object.
String name = beforeOptionalNote.getSavepointName();

// Undo changes that occurred after this marker.
connection.rollback(beforeOptionalNote);
```

For a named savepoint, use `getSavepointName()`; do **not** call `getSavepointId()` because that method throws an `SQLException` for a named savepoint. Names should be short, clear, and compatible with the database/driver's identifier rules. Avoid arbitrarily reusing a name within the same transaction because how duplicate names are handled can vary between DBMSs.

Important: even though a savepoint is named, JDBC's rollback call still accepts the **`Savepoint` object**, not a name string:

```java
connection.rollback(beforeOptionalNote); // Correct
// connection.rollback("before_optional_note"); // No such overload exists
```

### 3.3. Quick Comparison

| Criterion | Unnamed | Named |
|---|---|---|
| Creation method | `connection.setSavepoint()` | `connection.setSavepoint("before_note")` |
| Return value | `Savepoint` | `Savepoint` |
| Retrievable property | `getSavepointId()` | `getSavepointName()` |
| Rollback method | `connection.rollback(savepoint)` | `connection.rollback(savepoint)` |
| Suitable use case | Temporary marker, small scope | Business-meaningful marker, readable code |

**Both approaches have the same rollback capability.** A name only helps identify and express intent; it does not make a savepoint more durable or create an additional transaction isolation level.

## 4. Practical Example: Creating an Order with an Optional Note Step

Suppose the database already has the tables `purchase_orders(id, status)`, `order_notes(order_id, note)`, and `order_events(order_id, event_name)`. The example uses `DataSource` to obtain a connection and `PreparedStatement` to pass parameters safely.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.Savepoint;
import java.sql.SQLException;

public final class OrderSavepointExample {

    public static void createOrder(DataSource dataSource, long orderId, String note)
            throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();

            try {
                connection.setAutoCommit(false);

                try {
                    // (1) Mandatory operation: create the order.
                    try (PreparedStatement statement = connection.prepareStatement(
                            "INSERT INTO purchase_orders (id, status) VALUES (?, 'CREATED')")) {
                        statement.setLong(1, orderId);
                        statement.executeUpdate();
                    }

                    // (2) NAMED savepoint before the optional operation.
                    Savepoint beforeNote = connection.setSavepoint("before_optional_note");

                    try (PreparedStatement statement = connection.prepareStatement(
                            "INSERT INTO order_notes (order_id, note) VALUES (?, ?)")) {
                        statement.setLong(1, orderId);
                        statement.setString(2, note);
                        statement.executeUpdate();
                    } catch (SQLException noteError) {
                        // Only continue if business rules allow skipping the note.
                        connection.rollback(beforeNote);
                        System.err.println("Skipped note: " + noteError.getMessage());
                    }

                    // (3) Next mandatory operation.
                    try (PreparedStatement statement = connection.prepareStatement(
                            "INSERT INTO order_events (order_id, event_name) VALUES (?, 'CREATED')")) {
                        statement.setLong(1, orderId);
                        statement.executeUpdate();
                    }

                    // Confirm all remaining changes in the transaction.
                    connection.commit();
                } catch (SQLException | RuntimeException error) {
                    // Error outside the optional branch: roll back the entire transaction.
                    try {
                        connection.rollback();
                    } catch (SQLException rollbackError) {
                        error.addSuppressed(rollbackError);
                    }
                    throw error;
                }
            } finally {
                // Restore original setting, useful when using a connection pool.
                connection.setAutoCommit(originalAutoCommit);
            }
        }
    }
}
```

**Execution flow explanation:**

- Note succeeds: all three `INSERT` statements are committed together.
- Note fails and business rules allow skipping it: roll back to `before_optional_note`, keep the order creation, and still attempt to record the event. If the event succeeds, `commit()` saves the order and the event, without saving the note.
- Order creation or event recording fails: the outer error handler calls the no-argument `rollback()` to cancel the entire transaction.

The example illustrates the savepoint mechanism; the branch that skips the note must be restricted to **errors accepted by business rules**. In a real application, errors should be classified by SQLState/error code appropriate to the DBMS, logged via a logging system, and unexpected errors should be rethrown. Do not ignore an error in a mandatory operation just because a savepoint exists.

To use an **unnamed savepoint** in the same example, replace only the marker creation call:

```java
Savepoint beforeNote = connection.setSavepoint();
// The rollback(beforeNote), commit(), and error handling calls remain the same.
```

The `DataSource`, connection, and data tables are assumed dependencies of the example; you need to configure the appropriate JDBC URL, driver, and schema before running.

## 5. Multiple Savepoints in the Same Transaction

You can create multiple consecutive markers to choose the level of undo:

```java
connection.setAutoCommit(false);

// Operation A completed.
Savepoint afterA = connection.setSavepoint("after_A");

// Operation B completed.
Savepoint afterB = connection.setSavepoint();

// Operation C completed.
connection.rollback(afterB); // Undo C, keep A and B.

// Suppose later you also need to undo B:
connection.rollback(afterA); // Undo B, keep A.

connection.commit();         // Confirm only A.
```

The "Operation A/B/C" lines are placeholders for SQL statements. They illustrate the order of changes, not standalone runnable Java statements.

Typically, when rolling back to an older savepoint, savepoints created **after** that marker also become invalid; therefore, after `rollback(afterA)` you should not continue using `afterB`. Depending on the DBMS, changes such as DDL may have separate transaction rules, so you should check the behavior of the target DBMS.

When a marker is no longer needed, JDBC also provides:

```java
connection.releaseSavepoint(afterA);
```

`releaseSavepoint` releases the marker so you can no longer roll back to it; **it does not commit data**. Some drivers or DBMSs may not support releasing savepoints and throw `SQLException`/`SQLFeatureNotSupportedException`. In the example above, the release call should only be made while `afterA` is still valid and the transaction is still open.

## 6. Lifecycle and Pitfalls to Avoid

| Situation | Impact / How to handle |
|---|---|
| `autoCommit = true` when setting a marker | No suitable manual transaction; `setSavepoint` may throw `SQLException`. Disable auto-commit first. |
| Driver/database does not support savepoints | Check `supportsSavepoints()`; have an alternative such as rolling back the whole transaction and retrying. |
| Calling `getSavepointName()` on an unnamed marker | `SQLException`; use `getSavepointId()` instead. |
| Calling `getSavepointId()` on a named marker | `SQLException`; use `getSavepointName()` instead. |
| Calling no-argument `rollback()` | Undoes the entire current transaction, not just up to the savepoint. |
| After `commit()` or full rollback | Savepoints from the old transaction expire; must create new markers in a new transaction. |
| Using a released or invalidated savepoint | May receive `SQLException`; do not retain `Savepoint` objects for reuse across transactions. |
| Two threads sharing the same `Connection` | Transaction/savepoint state can interfere with each other; do not share an active transactional connection across threads. |
| Rolling back to a marker and forgetting `commit()` | No guarantee remaining changes are saved; still need `commit()` or full `rollback()` at the end of the transaction. |

Additionally, **savepoints do not replace concurrency control**: isolation levels (`TRANSACTION_READ_COMMITTED`, `TRANSACTION_REPEATABLE_READ`, etc.), locks, and deadlock risk are still managed by the database. Rolling back to a savepoint may affect locks depending on the DBMS; do not assume all locks acquired after the marker are released identically across all systems.

## 7. Choosing a Savepoint Type and Best Practices

**Choose unnamed** when you want to mark a short recovery point in a small block of code, such as before a secondary import operation. Use **named** when there are multiple markers, complex business flows, or when clear names are needed for reading logs and code reviews. Both types should be held in a `Savepoint` variable and used within the scope of the transaction that created them.

When implementing, keep four principles in mind:

1. **Clear transaction boundaries:** same `Connection`, `setAutoCommit(false)` before setting a marker, `commit()` on the success path, and full `rollback()` on the mandatory error path.
2. **Intentional rollback:** only continue after `rollback(savepoint)` if the failed operation is optional according to business rules; handle unexpected technical errors by rethrowing.
3. **Proper resource cleanup:** use `try-with-resources` for `Connection` and `PreparedStatement`; if restoring `autoCommit`, do so after the transaction has ended.
4. **Test on a real DBMS:** verify driver savepoint support, reaction to SQL errors, validity of markers after rollback, and `releaseSavepoint()` behavior.

## 8. Self-Check Questions

**Question 1.** A transaction has A → savepoint S → B → C. When calling `rollback(S)` and then `commit()`, which operation remains in effect?  
**Answer:** A; B and C are undone (assuming all are rollbackable operations in that DBMS).

**Question 2.** Which method creates an unnamed savepoint?  
**Answer:** `Connection.setSavepoint()`.

**Question 3.** Does a savepoint named `after_import` allow calling `connection.rollback("after_import")`?  
**Answer:** No. JDBC uses `connection.rollback(savepointObject)`, where the object is obtained from `setSavepoint("after_import")`.

**Question 4.** After `releaseSavepoint(s)`, is the data before the marker committed immediately?  
**Answer:** No. `releaseSavepoint` only releases the marker, while `commit()` confirms the transaction.

**Question 5.** Why should you not swallow every `SQLException` when rolling back to a marker?  
**Answer:** A connection failure, schema error, or mandatory business error may leave the transaction unsafe to continue; only predefined optional errors may be skipped after successful recovery.

Savepoints help control the **undo scope inside a transaction**. The key when using JDBC is to place markers at the right time, hold the right `Savepoint` object, choose partial or full rollback according to business rules, and still end the transaction with an appropriate `commit()` or `rollback()`.
