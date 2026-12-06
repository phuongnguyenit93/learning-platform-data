# Dependency Chain Between Connection, Statement, and ResultSet

In **JDBC (Java Database Connectivity)**, three objects often appear together: **`Connection`**, **`Statement`** (or `PreparedStatement`), and **`ResultSet`**. They have a lifecycle dependency relationship: a statement is created from a connection; a result set is created from executing a statement. Understanding this relationship helps you read data correctly, avoid resource leaks, and handle errors consistently.

After this lesson, you will be able to identify which resource creates which, when a result remains valid, the safe closing order, and how to use `try-with-resources` to ensure resources are always released.

## 1. The Three-Tier Dependency Model

~~~text
DataSource / DriverManager
          |
          v
      Connection                   <- JDBC session, transaction context
          |
          +----> Statement         <- SQL execution object
          |          |
          |          +----> ResultSet (if the query returns rows)
          |
          +----> PreparedStatement <- parameterized SQL statement
                     |
                     +----> ResultSet (if the query returns rows)
~~~

- **`Connection`** represents a logical connection to the database. It provides methods to create statements, manage `autoCommit`, `commit()`, `rollback()`, and session/transaction options. A `Connection` object can come from `DriverManager` or a `DataSource`.
- **`Statement`** is created by `Connection.createStatement()`; **`PreparedStatement`** is created by `Connection.prepareStatement(sql)`. They hold the SQL execution context, parameters (for `PreparedStatement`), and may hold driver/database-side resources.
- **`ResultSet`** is the cursor for reading results returned by `executeQuery()` (or other result APIs such as `getGeneratedKeys()`). It is tied to the statement that produced it and is normally iterated only while its parent resources remain open.

This relationship has **two directions to distinguish**: a child object requires its parent object to operate; however, closing a child object **does not mean** closing its parent object. For example, `resultSet.close()` does not automatically close `statement` or `connection`.

| Resource | Created from | Role | Reasonable usage scope |
| --- | --- | --- | --- |
| `Connection` | `DataSource.getConnection()` or `DriverManager.getConnection()` | Associates statements with a session/transaction | One business operation or one transaction |
| `Statement` / `PreparedStatement` | `Connection` | Prepares and executes SQL | Within the operation that needs to execute that statement |
| `ResultSet` | `Statement` / `PreparedStatement` | Iterates over result rows | While the statement and connection remain valid |

This is a **resource lifecycle**, not an object tree that you can arbitrarily detach and continue using. A `ResultSet` is not a `List` pre-populated with every row; depending on the driver and read mode, it may depend on a cursor, buffers, a session, and network resources.

## 2. Order of Opening, Usage, and Closing

The typical sequence of a query is:

1. Obtain a `Connection`.
2. Create a `PreparedStatement` from the `Connection`.
3. Bind SQL parameters and call `executeQuery()` to obtain a `ResultSet`.
4. Call `resultSet.next()`, read the columns, and convert the data into Java objects.
5. Close the `ResultSet`, then the `PreparedStatement`, and finally the `Connection`.

~~~text
Time ───────────────────────────────────────────────────────────────────>

Connection     [============================= close ]
Statement          [=================== close ]
ResultSet                   [========= close ]

Create:  Connection -> Statement -> ResultSet
Release: ResultSet -> Statement -> Connection
~~~

**Practical rule:** a resource opened later should be closed earlier. This is the *last in, first out* (LIFO) model. Java's `try-with-resources` performs automatic closing in the reverse order of declaration, even when the block throws an exception.

### What happens if one object is closed before another?

| Action | Primary effect | What you should not assume |
| --- | --- | --- |
| `resultSet.close()` | Releases the associated result set/cursor | Does not close the statement or connection |
| `statement.close()` | Releases the statement; closes any open `ResultSet` created by it | Does not close the `Connection` |
| `connection.close()` | Releases the logical connection and makes child resources unusable | Do not treat this as a substitute for `commit()` or `rollback()` |

In particular, **re-executing a `Statement` normally closes the current `ResultSet` of that same statement** according to JDBC rules; when processing a sequence of multiple results, moving to the next result also has related closing rules. Therefore, do not keep a `ResultSet` open to continue reading and then call another `executeQuery()` on the *same* `Statement`. Finish reading the old result first, or create a separate statement when truly needed.

## 3. Complete Example with `try-with-resources`

Suppose there is an illustrative table `orders(id, customer_id, status)`. The following method returns a list of Java strings, not a JDBC cursor:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderQueries {

    public static List<String> findOrders(
            DataSource dataSource, long customerId) throws SQLException {

        String sql = """
                SELECT id, status
                FROM orders
                WHERE customer_id = ?
                ORDER BY id
                """;

        List<String> orders = new ArrayList<>();

        // Open Connection first, PreparedStatement second.
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, customerId);

            // executeQuery() runs after parameters have been bound.
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    long id = rows.getLong("id");
                    String status = rows.getString("status");
                    orders.add(id + ": " + status);
                }
            } // Closes ResultSet.
        }     // Closes PreparedStatement, then Connection.

        return orders; // Only Java data remains, independent of JDBC.
    }
}
~~~

*This example uses SQL text blocks (Java 15 and later). On older Java versions, replace the text block with ordinary concatenated SQL strings.*

Four points determine correctness:

- `statement` is within the scope where `connection` is still open; `rows` is within the scope where both parent resources are still open.
- The `?` parameter is bound with `setLong(1, customerId)` before `executeQuery()`; this is also how you avoid concatenating user data directly into SQL.
- Data is copied into `List<String>` **while** `ResultSet` is still open. After exiting the `try` block, the data in `List` remains usable.
- If `next()`, `getString()`, or any line inside throws an exception, Java still attempts to close the opened resources.

You can declare resources in nested `try` blocks as above because `executeQuery()` must run after binding parameters. When there are no parameters to bind, in many cases you can declare `ResultSet` in the same resource list within a single `try` block; the closing order is still the reverse of the declaration order.

## 4. Why Must You Not Return a `ResultSet` Outside the Connection Scope?

Consider the following code with a **broken lifecycle**:

~~~java
public static ResultSet findIdsWrong(DataSource dataSource)
        throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
                 connection.prepareStatement("SELECT id FROM orders")) {

        return statement.executeQuery(); // Returns ResultSet...
    } // ...but Statement and Connection are already closed here.
}
~~~

The return value looks like a normal `ResultSet`, but when the caller invokes `next()`, the parent resources have already been closed; the read operation may fail with a `SQLException` (for example, "ResultSet closed"). Removing `try-with-resources` to keep the `ResultSet` alive longer shifts the burden of closing all three resources onto the caller, which very easily causes leaks.

**Common fix:** map the data into a DTO, `List`, or Java value right inside the `try` scope. If you design a streaming API for large data, you must clearly specify who owns `Connection`/`Statement`/`ResultSet`, when they are closed, and how early termination by the consumer is handled. Do not return a cursor-backed `Stream` from a method that has already closed the connection.

## 5. One Connection Can Create Multiple Statements

A single `Connection` can create multiple `Statement`/`PreparedStatement` objects to serve an operation or transaction. They share that connection's context, but each statement must be closed individually.

~~~java
try (Connection connection = dataSource.getConnection()) {
    try (PreparedStatement check = connection.prepareStatement(
            "SELECT status FROM orders WHERE id = ?")) {
        check.setLong(1, orderId);

        try (ResultSet rows = check.executeQuery()) {
            if (rows.next()) {
                System.out.println(rows.getString("status"));
            }
        }
    }

    try (PreparedStatement update = connection.prepareStatement(
            "UPDATE orders SET status = ? WHERE id = ?")) {
        update.setString(1, "PROCESSED");
        update.setLong(2, orderId);
        update.executeUpdate();
    }
} // Both Statements are closed before closing Connection.
~~~

The snippet assumes `dataSource` and `orderId` are already declared in an outer scope. `executeUpdate()` returns the number of affected rows and **does not produce a `ResultSet` to iterate over** like `executeQuery()`. However, if the statement requests reading generated keys, `statement.getGeneratedKeys()` may return another `ResultSet`, and you must manage its lifecycle as well:

~~~java
try (PreparedStatement insert = connection.prepareStatement(
        "INSERT INTO orders(customer_id, status) VALUES (?, ?)",
        java.sql.Statement.RETURN_GENERATED_KEYS)) {

    insert.setLong(1, customerId);
    insert.setString(2, "NEW");
    insert.executeUpdate();

    try (ResultSet keys = insert.getGeneratedKeys()) {
        if (keys.next()) {
            long newId = keys.getLong(1);
            System.out.println("ID: " + newId);
        }
    }
}
~~~

In this example, `connection` and `customerId` must be created beforehand; key generation syntax and level of support may vary across drivers and databases. The core point: **whether a `ResultSet` comes from `executeQuery()` or `getGeneratedKeys()`, it is still bound to the statement that created it**.

## 6. Resource Dependencies in a Transaction

A `Connection` is not merely a "SQL pipe"; it also holds transaction state. If `autoCommit=false` is set, statements on the same connection participate in the same transaction until `commit()` or `rollback()`.

Example illustrating checking and updating an order's status on **a single connection**:

~~~java
public static void approveOrder(DataSource dataSource, long orderId)
        throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            try (PreparedStatement check = connection.prepareStatement(
                    "SELECT status FROM orders WHERE id = ?")) {
                check.setLong(1, orderId);

                try (ResultSet rows = check.executeQuery()) {
                    if (!rows.next()) {
                        throw new SQLException("Order not found: " + orderId);
                    }
                    if (!"PENDING".equals(rows.getString("status"))) {
                        throw new SQLException("Order is not pending");
                    }
                }
            }

            try (PreparedStatement update = connection.prepareStatement(
                    "UPDATE orders SET status = 'APPROVED' " +
                    "WHERE id = ? AND status = 'PENDING'")) {
                update.setLong(1, orderId);
                if (update.executeUpdate() != 1) {
                    throw new SQLException("Order changed concurrently");
                }
            }

            connection.commit();
        } catch (SQLException | RuntimeException error) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }
            throw error;
        }
    }
}
~~~

Here, `check`, `rows`, and `update` are all closed before `Connection` finishes. Checking the updated row count makes it explicit that the operation can fail if the status changed between the read and the write; when strict concurrency prevention is required, you must choose an appropriate locking strategy and isolation level for your database.

**Do not rely on `connection.close()` as a substitute for `commit()` or `rollback()`.** JDBC does not guarantee consistent behavior when closing a connection that still has an unfinished transaction; end the transaction explicitly. In an application with a connection pool or a transaction-management framework, follow the convention of restoring `autoCommit`, isolation, and session properties before the connection is reused; if using Spring transactions, for instance, let the transaction manager own `commit`/`rollback`.

## 7. What Happens When an Error Occurs?

With `try-with-resources`, Java only closes resources **that were initialized successfully**, and does so in reverse order:

- `dataSource.getConnection()` fails: there is no `Connection` to close yet.
- `prepareStatement()` fails: the opened `Connection` will be closed.
- `executeQuery()` or `rows.next()` fails: opened resources are closed according to their respective scopes.
- Errors occur **both in the main processing and during closing**: the primary error is thrown; errors during closing are typically recorded in `Throwable.getSuppressed()` so the original cause is not lost.

Additional error diagnostics example:

~~~java
try {
    // Call a JDBC query method using try-with-resources.
    findOrders(dataSource, 42L);
} catch (SQLException error) {
    System.err.println("JDBC error: " + error.getMessage());

    for (Throwable suppressed : error.getSuppressed()) {
        System.err.println("Close/rollback error: " + suppressed);
    }
}
~~~

If you close resources manually using `finally`, you must handle exceptions when closing each resource so that remaining closing steps are not skipped; therefore, `try-with-resources` is the default choice for JDBC objects that implement `AutoCloseable`.

## 8. Notes on Connection Pools and Large Results

In real-world applications, `DataSource` typically obtains `Connection` objects from a **connection pool**. Calling `connection.close()` on a pooled connection normally returns the logical connection back to the pool for reuse; it is still a **mandatory** operation at your resource ownership boundary. Do not keep an application-wide shared `Connection` or share the same `Statement`/`ResultSet` across threads without an explicit synchronization design.

For queries returning many rows, keeping a `ResultSet` open for too long can hold cursors, memory, connections, or locks, depending on the driver/database and transaction configuration. You can consider pagination, incremental processing, `setFetchSize(...)` (only a hint to the driver), and query timeouts. Regardless of the strategy used, the lifecycle **Connection -> Statement -> ResultSet -> close in reverse order** must still be managed.

## 9. Common Mistakes and How to Fix Them

| Situation | Possible consequence | How to handle |
| --- | --- | --- |
| Closing only `Connection`, forgetting to close statements/results | Relies on the driver to clean up resources; hard to pinpoint leak sources | Use `try-with-resources` for all three tiers |
| Returning `ResultSet` from a function that closed `Statement` | Caller cannot read valid results | Map data directly inside the `try` block |
| Executing new SQL on the same `Statement` while still using an old `ResultSet` | Old result is closed/invalidated | Finish reading and close the old result; or create a separate statement |
| Using `ResultSet` after closing `Connection` | Read operations are no longer valid | Keep all read operations within the open connection scope |
| Skipping `rollback()` when a transactional operation fails | Transaction may remain incomplete or depend on driver/pool behavior | End the transaction explicitly; handle rollback errors |
| Keeping `ResultSet` open during very long external data processing | Occupies connections and resources unnecessarily | Read/map or process in batches within a short scope |

## 10. Self-Check

**Question 1.** `resultSet.close()` has been called. Can you continue using the `PreparedStatement` on the same `Connection`?

Yes, if the statement and connection are still open and application logic permits. Closing a result set does not automatically close its two parent resources.

**Question 2.** If `statement.close()` runs before `resultSet.next()`, what happens?

The `ResultSet` created by that statement is no longer valid; you must not continue reading from it.

**Question 3.** Why must data be processed before the `try` block ends?

Because upon exiting the `try-with-resources` block, `ResultSet`, `Statement`, and `Connection` will be closed. Data already transferred into independent Java objects remains usable as normal.

**Question 4.** Is a `ResultSet` needed when using `executeUpdate()`?

No, because `executeUpdate()` returns the affected row count. Only when additional data is needed, such as auto-generated keys via `getGeneratedKeys()`, is there an additional `ResultSet` that needs to be closed.

**Key takeaway:** Design the lifetime of `ResultSet` to lie **inside** the lifetime of `Statement`, and the lifetime of `Statement` to lie **inside** the lifetime of `Connection`. Use `try-with-resources` so Java closes them in the reverse order of opening, while explicitly ending transactions when `autoCommit=false`.
