# Handling Rollback After Business Errors or SQL Errors in JDBC

## 1. When must a transaction be rolled back?

In **JDBC**, a business operation often consists of multiple SQL operations that must be confirmed or canceled as a single unit. For example, placing an order might require creating an order, deducting inventory, and inserting order line items. If the last step fails while the first two steps have already been permanently saved, the data becomes inconsistent. The **transaction** mechanism allows the application to explicitly `commit()` when the entire business operation is valid or `rollback()` when it cannot complete.

With a JDBC `Connection`, the three basic operations are:

```java
connection.setAutoCommit(false); // Start managing commit/rollback manually
// Execute related SQL operations on the same connection.
connection.commit();              // Confirm all successful operations
// Or connection.rollback();      // Discard uncommitted changes
```

This is a standalone API snippet; in an application, you need to add `try/catch` structure, result checking, and resource closing as shown later. When `autoCommit` is enabled (typically the default for a new JDBC connection), each SQL statement is confirmed according to JDBC rules upon completion; at that point, an error in a later statement **cannot use `rollback()` to undo statements already committed earlier**.

The condition deciding whether to roll back is not only whether JDBC throws a `SQLException`. A business operation can also fail even when every SQL statement is valid: out of stock, insufficient balance, an order status that disallows modification, or an `UPDATE` returning `0` affected rows. In such cases, Java must deliberately throw a business exception, sending the transaction into the rollback branch.

```mermaid
flowchart TD
    A[Obtain a Connection] --> B[setAutoCommit false]
    B --> C[Execute SQL step 1]
    C --> D[Check business constraints]
    D --> E{SQL or business error?}
    E -- No --> F[Execute remaining steps]
    F --> G{All steps succeeded?}
    G -- Yes --> H[commit]
    E -- Yes --> I[rollback]
    G -- No --> I
    I --> J[Propagate original error to caller]
    H --> K[Return success result]
```

## 2. Distinguishing SQL errors, business errors, and transaction-completion errors

| Situation | Example | Handling at transaction boundary |
| --- | --- | --- |
| **SQL error** (`SQLException`) | `UNIQUE` violation, foreign key, `CHECK`, invalid SQL, connection loss. | Attempt `rollback()` if a transaction was opened, preserving the original cause for the caller to handle. |
| **Business error** | Inventory update affects `0` rows, order is not in a cancellable state. | Throw an intentional business exception; `rollback()` all uncommitted changes. |
| **Java processing error** (`RuntimeException`) | Missing required data, conversion or calculation error inside the transaction. | Usually roll back to avoid keeping partial state, then rethrow the error. |
| **Error during `commit()`** | Communication loss while sending commit or DB rejects commit. | Record the error, attempt rollback if still possible; **commit outcome may be indeterminate** if connection was lost. |
| **Error during `rollback()`** | Broken connection or DB unresponsive. | Preserve the initial error, attach rollback error for diagnostics; do not claim undo succeeded. |

**Note on guarantee scope:** `rollback()` undoes changes **belonging to the transaction on that connection** where the DBMS supports transactions. It does not reverse side effects outside the database such as sending emails, HTTP calls, writing files, or messages already sent to other systems. Some DDL SQL operations also have separate commit rules depending on the DBMS. Therefore, the examples and guarantees in this lesson apply to DML operations on transaction-supporting tables.

## 3. Error-handling pattern: roll back then rethrow the original error

Manage the transaction at a clear boundary, using the **same `Connection`** for all business steps. Basic pattern:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

static void runBusinessOperation(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            // Execute PreparedStatements on connection.
            // If a business condition is not met, throw a RuntimeException
            // or a dedicated business exception.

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
}
```

In the pattern above:

1. `setAutoCommit(false)` allows multiple statements to belong to one explicitly managed transaction.
2. `commit()` is called only when all statements and business checks have succeeded.
3. The `catch` branch handles both JDBC errors and unchecked Java exceptions arising inside the transaction block.
4. If `rollback()` itself fails, `addSuppressed()` keeps the rollback error alongside the **original error**, avoiding losing the first cause.
5. `try-with-resources` closes the `Connection` on both success and failure. When using a pool, `close()` normally returns the connection to the pool; the pool must ensure state cleanup before lending it out again.

`connection.setAutoCommit(false)` sits before the inner `try` block because DML steps have not started yet. If that call fails, the connection is still closed by the outer `try-with-resources`. If the business logic uses **application-defined checked exceptions**, add those exception types to the rollback-handling path or translate them into business errors according to the service contract; never let checked exceptions bypass the `catch` branch accidentally.

**Do not use `finally` to call `commit()`**: the `finally` block also runs when the business logic has just thrown an error. Similarly, do not place `return` or throw a new exception inside `finally` because that can mask important errors.

## 4. Complete example: creating an order and deducting inventory

Suppose a PostgreSQL database has the following three tables (identity syntax and constraint details may differ in other DBMSs):

```sql
CREATE TABLE inventory (
    sku VARCHAR(40) PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
);

CREATE TABLE purchase_order_items (
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    sku VARCHAR(40) NOT NULL REFERENCES inventory(sku),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 3),
    PRIMARY KEY (order_id, sku)
);
```

In this example, `CHECK (quantity BETWEEN 1 AND 3)` illustrates a DBMS data constraint to observe the SQL error branch: even if stock is sufficient, inserting an order line with `quantity = 4` is still rejected. Real-world applications should align quantity limits between business policy and database constraints.

The service below executes three steps in **one** transaction: create the order, deduct inventory conditionally in an atomic statement, then create the order item. If stock is insufficient, the service throws `InsufficientStockException` (a business error); if the `INSERT` violates a constraint, JDBC throws `SQLException`. Both errors pass through the same rollback mechanism.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;

public final class OrderService {
    private final DataSource dataSource;

    public OrderService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public static final class InsufficientStockException
            extends RuntimeException {
        public InsufficientStockException(String sku) {
            super("Insufficient stock or SKU does not exist: " + sku);
        }
    }

    public long placeOrder(long customerId, String sku, int quantity)
            throws SQLException {
        Objects.requireNonNull(sku, "sku");
        if (customerId <= 0 || quantity <= 0 || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid order information");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                long orderId = insertOrder(connection, customerId);
                decreaseStock(connection, sku, quantity);
                insertOrderItem(connection, orderId, sku, quantity);

                connection.commit();
                return orderId;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static long insertOrder(Connection connection, long customerId)
            throws SQLException {
        String sql = "INSERT INTO purchase_orders (customer_id) VALUES (?)";
        try (PreparedStatement statement = connection.prepareStatement(
                sql, new String[] { "id" })) {
            statement.setLong(1, customerId);
            if (statement.executeUpdate() != 1) {
                throw new SQLException("Failed to create exactly one order");
            }

            try (ResultSet keys = statement.getGeneratedKeys()) {
                if (!keys.next()) {
                    throw new SQLException("Failed to retrieve generated order ID");
                }
                long orderId = keys.getLong(1);
                if (keys.wasNull()) {
                    throw new SQLException("Generated order ID is NULL");
                }
                return orderId;
            }
        }
    }

    private static void decreaseStock(
            Connection connection, String sku, int quantity)
            throws SQLException {
        String sql =
            "UPDATE inventory " +
            "SET available_qty = available_qty - ? " +
            "WHERE sku = ? AND available_qty >= ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setInt(1, quantity);
            statement.setString(2, sku);
            statement.setInt(3, quantity);

            if (statement.executeUpdate() != 1) {
                throw new InsufficientStockException(sku);
            }
        }
    }

    private static void insertOrderItem(
            Connection connection, long orderId, String sku, int quantity)
            throws SQLException {
        String sql =
            "INSERT INTO purchase_order_items (order_id, sku, quantity) " +
            "VALUES (?, ?, ?)";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, orderId);
            statement.setString(2, sku);
            statement.setInt(3, quantity);

            if (statement.executeUpdate() != 1) {
                throw new SQLException("Failed to create exactly one order item");
            }
        }
    }
}
```

Example of calling `placeOrder()` (assuming `dataSource` is configured with the proper driver):

```java
OrderService service = new OrderService(dataSource);

try {
    long id = service.placeOrder(42L, "BOOK-01", 2);
    System.out.println("Order created: " + id);
} catch (OrderService.InsufficientStockException error) {
    // Inform the user that the requested quantity cannot be fulfilled.
} catch (SQLException error) {
    // Record SQLState/vendor code to investigate and return an appropriate error.
}
```

**Why a conditional `UPDATE` statement?** `UPDATE inventory ... WHERE available_qty >= ?` checks and reduces inventory in a single SQL statement, avoiding the pattern of reading stock first and deciding to deduct based on a value that may already be stale. Correctness under concurrent execution still depends on isolation, locking, and DBMS characteristics; this example uses an atomic conditional update as a starting point, not a replacement for an entire inventory-contention design.

## 5. Walking through three realistic scenarios

Suppose `inventory` initially has `('BOOK-01', 5)` and no new orders exist yet:

| Operation | Data inside transaction | Outcome after completion |
| --- | --- | --- |
| `placeOrder(42, "BOOK-01", 2)` | Creates order, reduces stock from `5` to `3`, inserts item with `2`. | `commit()` succeeds: order/item exist, stock is `3`. |
| `placeOrder(42, "BOOK-01", 8)` | Order created; inventory `UPDATE` affects `0` rows, throws business error. | `rollback()` succeeds: temporary order is discarded, stock stays `5`. |
| `placeOrder(42, "BOOK-01", 4)` | Creates order and temporarily deducts stock to `1`; item `INSERT` violates `CHECK(quantity BETWEEN 1 AND 3)`. | `rollback()` succeeds: both order and stock change are discarded, stock stays `5`. |

These scenarios are independent, each starting from stock `5` in a reset test environment. They illustrate that a **business error** (`UPDATE` affecting `0` rows) and a **SQL error** (`CHECK` violation) have different origins yet must lead to the same consistent result if rollback succeeds.

Because identity/sequence keys may increment even when a transaction is rolled back, some IDs may be skipped. Do not infer that a transaction committed simply because `getGeneratedKeys()` returned an ID, and do not assume order keys are always contiguous.

## 6. Preserving the error cause and handling when rollback also fails

`rollback()` itself can also throw `SQLException`, for example due to connection loss or an unresponsive server. The following handling pattern **must never replace the original error with the rollback error**:

```java
catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
```

For example, an `INSERT` statement may throw `SQLException` due to a foreign key violation. If the network drops immediately afterward, `rollback()` also throws an exception. When using `addSuppressed()`, monitoring still sees **the foreign key error as the primary cause** and **the rollback error as supplementary information**. Loggers should display `getSuppressed()` as well for complete diagnostics.

However, if rollback fails, do not report to other systems that the transaction was **definitely** canceled. If `commit()` fails due to communication loss, the state may also be indeterminate: the commit command may already have been processed by the DBMS before the connection dropped. Do not automatically retry operations with side effects without an idempotency strategy and proper status verification.

In case of `SQLException`, you can log the following diagnostic details (avoid logging passwords, SQL containing personal data, or sensitive parameters):

```java
static void reportSqlException(SQLException error) {
    for (SQLException e = error; e != null; e = e.getNextException()) {
        System.err.printf("SQLState=%s, vendorCode=%d, message=%s%n",
            e.getSQLState(), e.getErrorCode(), e.getMessage());
    }
    for (Throwable suppressed : error.getSuppressed()) {
        System.err.println("Suppressed error: " + suppressed);
    }
}
```

`SQLState` and vendor codes help classify errors, though exact codes depend on the DBMS. For example, in PostgreSQL, `23505` indicates a unique constraint violation, `23503` indicates a foreign key violation, and `23514` indicates a `CHECK` violation. These codes are useful for diagnostics; you should not build a rollback mechanism keyed only on a subset of SQLStates, because connection failures and non-constraint errors also occur.

## 7. Common design mistakes

### 7.1. Forgetting to disable auto-commit

```java
// Wrong if you intend both statements to be one transaction:
try (Connection connection = dataSource.getConnection()) {
    insertOrder(connection);       // May already have auto-committed.
    decreaseStock(connection);     // On error, the first statement is not automatically undone.
}
```

This is pseudocode illustrating the mistake; `insertOrder` and `decreaseStock` in the complete example take additional parameters. You must call `setAutoCommit(false)` **before the first DML operations** and establish a single clear `commit()` point.

### 7.2. Each step uses a different connection

If `createOrder()` and `updateInventory()` each call `dataSource.getConnection()` separately, rolling back one connection does not undo work committed on the other. The service owning the transaction must pass the same `Connection` to participating DAOs, or use a unified transaction management mechanism.

### 7.3. Catching only `SQLException`, missing business errors

```java
// Wrong if SQL ran earlier and a business condition throws RuntimeException:
try {
    // ... INSERT order ...
    if (notEnoughStock) {
        throw new IllegalStateException("Out of stock");
    }
    connection.commit();
} catch (SQLException error) {
    connection.rollback();
    throw error;
}
```

In the code above, the business error bypasses `catch`. Closing the connection might cause the driver/pool to clean up the transaction, but **do not use closing the connection as your rollback plan**. Catch all business error types the service can raise and invoke rollback explicitly.

### 7.4. Swallowing errors and committing incomplete data

```java
try {
    // ... UPDATE inventory ...
} catch (SQLException error) {
    System.err.println(error.getMessage());
}
connection.commit(); // Risks confirming an incomplete state.
```

Do not proceed to `commit()` after an error on a branch that must abort the business operation. If *partial success* is intentionally allowed, that must be an explicit business requirement with corresponding transaction boundaries, not an accidental consequence of ignoring exceptions.

### 7.5. Re-enabling auto-commit while the transaction is still unfinished

According to JDBC, switching from `autoCommit=false` to `true` can **commit the active transaction**. Therefore, never call `setAutoCommit(true)` unconditionally in `finally` when you are not certain the transaction has successfully `commit()`ed or `rollback()`ed. For connections borrowed from a pool, follow the pool's contract for state restoration and broken-connection eviction; the example in this lesson closes the connection after each operation.

## 8. Transaction boundaries, checked exceptions, and external systems

Several principles when scaling from the example to real DAOs/repositories:

- **One transaction owner:** the service layer decides `commit`/`rollback`; DAOs sharing the `Connection` do not call `commit()` in the middle, unless the design intentionally separates independent operations.
- **Application checked exceptions:** if the business method uses `throws BusinessException` (checked), the `catch` branch must cover that type before the exception leaves the transaction. Otherwise, the service may skip rollback.
- **Keep transactions short:** avoid calling external APIs, waiting for users, or doing lengthy computations while holding DB locks. When coordinating with other systems, consider outbox, idempotency, or an appropriate orchestration mechanism instead of assuming JDBC `rollback()` undoes everything everywhere.
- **Do not assume every SQL error aborts the entire transaction:** for example, PostgreSQL marks a transaction as failed after many SQL errors and requires rollback, whereas another DBMS may abort only the failing statement. At a business boundary requiring atomicity, still proactively roll back whenever any mandatory step fails.
- **Rollback scope:** `rollback()` does not undo changes already `commit()`ted. When using savepoints, `rollback(savepoint)` only reverts to a marker within the transaction; that is a specific design choice, not a substitute for full rollback when the entire business operation must fail.

For applications handling concurrent requests, a single `Connection` should not be arbitrarily shared across threads running independent transactions. Each request or unit of work should obtain an appropriate connection from `DataSource` and return it upon completion.

## 9. Testing rollback by failure cause

Verify state **in the database after the transaction**, rather than merely asserting that the method threw an exception. Sample integration test matrix:

| Case | Input | Expectation to verify |
| --- | --- | --- |
| Success | Stock `5`, order `2` | Order and item exist, stock is `3`. |
| Business error after `INSERT` | Stock `5`, order `8` | Throws `InsufficientStockException`, no new order/item, stock stays `5`. |
| SQL error at final step | Stock `5`, order `4` (violates line limit `<= 3`) | Throws `SQLException`, no new order/item, stock stays `5`. |
| SQL error at first step | In test env, add constraint or trigger so `INSERT purchase_orders` is rejected | No partial data, original error is preserved. |
| Rollback failure | Use test env able to simulate connection/rollback failure | Original error remains primary, rollback error is in suppressed, DB state not assumed. |
| Commit error or connection loss | Simulate missing commit acknowledgment | Report uncertain status; verify via business key/idempotency before retrying. |

For business/SQL error scenarios, compare record counts in `purchase_orders` and `purchase_order_items`, as well as `available_qty`, before and after calling the service. Tests should run against a real DBMS/driver because auto-commit, transaction isolation, SQL constraints, and connection failures are all environment-dependent.

## 10. Takeaways

Proper rollback handling in JDBC starts with **disabling auto-commit before executing the DML sequence**, using **a single `Connection`**, checking both **SQL errors and business conditions**, calling `commit()` only when all steps are valid, and calling `rollback()` immediately upon failure. Preserve the original error, attach any rollback failure via `addSuppressed()`, and propagate the information to the caller. If rollback or commit encounters a connection failure, explicitly report that the final state may be indeterminate and verify data before any repeatable operations.
