# Closing JDBC Resources with try-with-resources

When working with **JDBC (Java Database Connectivity)** to access a relational database from Java, an application creates resources such as `Connection`, `Statement`, `PreparedStatement`, and `ResultSet`. These objects may be tied to network connections, server-side sessions, memory, data cursors, and other resources. If not closed properly, the application can exhaust the allowed connection limit, hold resources for too long, and increase the risk of failures under continuous execution.

In the **Resource Lifecycle** chapter, `try-with-resources` is an essential tool for **automatically closing resources when leaving a processing block**, even when SQL throws an error or the program returns early.

This lesson focuses on how to use this syntax with JDBC, resource closing order, how Java preserves exceptions during closing, the meaning of `close()` in a connection pool, and the boundary between **closing resources** and **ending a transaction**.

## 1. Why Does JDBC Need Resource Closing?

A JDBC connection is not just a simple Java object. Depending on the driver and database, opening a `Connection` can create a communication session with the server. `Statement` and `ResultSet` can hold execution structures, buffers, cursors, or other resources while a query remains active.

| Resource | Role | Possible consequence if not closed |
| --- | --- | --- |
| `Connection` | Represents a database access session; creates statements and manages transactions. | Exhausts connection limits, holds server sessions and resources; if using a pool, can exhaust the pool. |
| `Statement` | Sends SQL statements and manages results attached to the statement. | Holds driver/database resources longer than necessary. |
| `PreparedStatement` | A statement capable of binding parameters and prepared in a driver-supported manner. | Holds execution resources, bound data, or statement handles. |
| `CallableStatement` | Calls stored procedures and receives the corresponding results. | Holds statement resources and procedure results. |
| `ResultSet` | Iterates over rows returned from a query. | May hold a cursor or buffered data, and extend the usage duration of the statement/connection. |

The exact resource footprint depends on the driver, `ResultSet` type, fetch configuration, and DBMS. Not every query creates a server-side cursor, but **the program must still manage the lifecycle of JDBC objects**.

A common mistake is believing that the garbage collector will release connections "soon enough." The garbage collector manages Java memory, whereas the lifecycle of sockets, database sessions, and connection pools requires **intentional closing**. Do not rely on finalizers or GC timing to ensure the database releases resources.

## 2. How Does `try-with-resources` Work?

Since **Java 7**, the `try-with-resources` syntax allows declaring one or more objects implementing `java.lang.AutoCloseable` inside parentheses after `try`:

```java
try (SomeResource resource = createResource()) {
    // Work with resource.
} // Java automatically calls resource.close() when exiting the block.
```

The main JDBC objects below all implement `AutoCloseable`:

- `java.sql.Connection`;
- `java.sql.Statement`, including `PreparedStatement` and `CallableStatement`;
- `java.sql.ResultSet`.

Minimal example:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

public class OpenAndClose {
    public static void main(String[] args) throws SQLException {
        String url = System.getenv("JDBC_URL");
        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");

        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {
            System.out.println("Opened JDBC connection");
        }
        // connection.close() has been called automatically.
    }
}
```

This snippet assumes the environment variables are set, the JDBC driver is on the runtime classpath, and the database permits login. `DriverManager.getConnection(...)` can still throw `SQLException` if the driver is missing, the URL is invalid, authentication fails, or the network connection does not succeed.

When the `try` block ends, Java calls `close()` **in all of the following cases**:

1. Code inside the block finishes normally.
2. A `return`, `break`, or `continue` statement transfers control out of the block.
3. An exception is thrown inside the block.

`try-with-resources` guarantees that the program **executes the `close()` call according to Java semantics**. It cannot guarantee physical closing succeeds if the driver, network, or process suffers a severe failure; `close()` itself can also throw an exception that must be handled.

## 3. Comparison with Manual Closing

### Previously: `try-finally`

```java
Connection connection = null;
try {
    connection = DriverManager.getConnection(url, user, password);
    // Perform JDBC operations.
} finally {
    if (connection != null) {
        connection.close();
    }
}
```

This approach can be valid but is more verbose, especially with multiple nested resources. If exceptions are not handled carefully, an error from `close()` inside `finally` can **mask the original error** thrown inside the `try` block.

### Preferred approach: `try-with-resources`

```java
try (Connection connection =
             DriverManager.getConnection(url, user, password)) {
    // Perform JDBC operations.
}
```

Java manages the closing operation itself and preserves exception information thrown during closing in `getSuppressed()`. The code is shorter and reduces the chance of missing a resource cleanup branch.

Lifecycle diagram:

```mermaid
flowchart TD
    A[Initialize resource in try] --> B{Initialization succeeded?}
    B -->|No| C[Throw exception, close already-initialized resources]
    B -->|Yes| D[Perform JDBC operations]
    D --> E{Normal completion or exception thrown?}
    E --> F[Call close in reverse declaration order]
    F --> G[Exit try block or propagate exception]
```

In particular, if multiple resources are declared and a later resource fails to initialize, Java still closes the preceding resources **that were initialized successfully**.

## 4. Closing All of `Connection`, `Statement`, and `ResultSet`

A query operation typically uses three objects:

1. `Connection` to access the database.
2. `PreparedStatement` to send SQL.
3. `ResultSet` to iterate over results.

They have a dependency relationship:

```mermaid
flowchart LR
    A[Connection] --> B[PreparedStatement]
    B --> C[ResultSet]
    C --> D[Close ResultSet]
    D --> E[Close PreparedStatement]
    E --> F[Close Connection]
```

The proper closing order is **`ResultSet` first, `PreparedStatement` next, and `Connection` last**.

### Example: reading data and closing everything

Suppose the database has a table `products(id, name, price)`:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class FindProduct {
    public static void main(String[] args) {
        String url = System.getenv("JDBC_URL");
        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");

        String sql = "SELECT id, name, price FROM products WHERE id = ?";

        try (Connection connection =
                     DriverManager.getConnection(url, user, password);
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, 101L);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (resultSet.next()) {
                    long id = resultSet.getLong("id");
                    String name = resultSet.getString("name");
                    java.math.BigDecimal price =
                            resultSet.getBigDecimal("price");

                    System.out.printf(
                            "id=%d, name=%s, price=%s%n",
                            id, name, price);
                } else {
                    System.out.println("Product not found");
                }
            } // Closes ResultSet.
        } catch (SQLException error) {
            System.err.println("JDBC error: " + error.getSQLState());
        } // Closes PreparedStatement then Connection.
    }
}
```

Here `ResultSet` is declared in a nested `try` block because `statement.setLong(...)` must be called **before** running `executeQuery()`. Nesting blocks clearly expresses the order and boundaries of resource usage.

You can declare all three resources together in a single `try` if the SQL statement needs no bound parameters:

```java
try (Connection connection =
             DriverManager.getConnection(url, user, password);
     Statement statement = connection.createStatement();
     ResultSet resultSet = statement.executeQuery(
             "SELECT id, name FROM products")) {

    while (resultSet.next()) {
        System.out.println(resultSet.getString("name"));
    }
}
// Automatically closes in order:
// resultSet.close() -> statement.close() -> connection.close()
```

The second snippet requires `import java.sql.Statement;`, and the variables `url`, `user`, `password` must exist in the calling context. In production code, you should still use `PreparedStatement` to bind dynamic values to avoid SQL injection.

### Is it necessary to close `ResultSet` if the statement is already closed?

Per the JDBC contract, closing a `Statement` closes the current `ResultSet` managed by that statement. However, **declaring `ResultSet` separately in `try-with-resources` remains a clear practice** because it:

- Shows exactly where row reading ends.
- Helps release results early, even while the statement remains active.
- Reduces reliance on indirect closing behaviors when code is refactored.
- Clarifies resource ownership in the method and during code review.

There is no need to call `resultSet.close()` manually after its own `try-with-resources` block finishes.

## 5. Rule of Closing in Reverse Declaration Order

When declaring multiple resources in the same list, **Java closes them from right to left**, in the reverse order of initialization:

```java
try (Connection connection = openConnection();
     PreparedStatement statement =
             connection.prepareStatement("SELECT 1");
     ResultSet resultSet = statement.executeQuery()) {

    resultSet.next();
}
// 1. resultSet.close()
// 2. statement.close()
// 3. connection.close()
```

`openConnection()` in the snippet above is an illustrative method name that the application needs to define. The example works for databases that support `SELECT 1`.

This order matters because `ResultSet` depends on the statement and the statement depends on the connection. If the connection is closed too early, continuing to read the result set may no longer be valid.

### When initialization of the second or third resource fails

```java
try (Connection connection = openConnection();
     PreparedStatement statement =
             connection.prepareStatement("SELECT * FROM missing_table");
     ResultSet resultSet = statement.executeQuery()) {
    // If executeQuery fails, the body block does not run.
}
```

If `executeQuery()` throws an error, the previously initialized `statement` and `connection` **are still closed automatically**. Errors occurring during the resource initialization phase are also handled by `try-with-resources` rules, provided the JVM is executing normally.

## 6. `close()` Can Throw Exceptions: Understanding Suppressed Exceptions

`AutoCloseable.close()` can throw an exception; JDBC `close()` methods normally declare `SQLException`. When **there is both an error in the body and an error in `close()`**, Java prioritizes the error in the body and attaches the closing error to the list of *suppressed exceptions*.

Pure Java example, without requiring a database:

```java
public class SuppressedExceptionDemo {
    static final class DemoResource implements AutoCloseable {
        @Override
        public void close() throws Exception {
            throw new Exception("Error closing resource");
        }
    }

    public static void main(String[] args) {
        try (DemoResource ignored = new DemoResource()) {
            throw new IllegalStateException("Main processing error");
        } catch (Exception error) {
            System.out.println("Main error: " + error.getMessage());

            for (Throwable suppressed : error.getSuppressed()) {
                System.out.println(
                        "Close error: " + suppressed.getMessage());
            }
        }
    }
}
```

Illustrative output:

```text
Main error: Main processing error
Close error: Error closing resource
```

If the body has no error but `close()` throws an exception, the error from `close()` becomes the primary error. If multiple resources fail in `close()`, one close error becomes the primary error and subsequent close errors may be recorded as suppressed.

### How to log errors in JDBC

```java
try (Connection connection =
             DriverManager.getConnection(url, user, password)) {
    // Use connection here.
} catch (SQLException error) {
    System.err.println(
            "SQLState=" + error.getSQLState()
            + ", vendorCode=" + error.getErrorCode());

    for (Throwable suppressed : error.getSuppressed()) {
        System.err.println("Additional close error: "
                + suppressed.getClass().getSimpleName());
    }
}
```

Not every error has suppressed exceptions, and some drivers may attach additional details via `SQLException.getNextException()`. When diagnosing complex issues, inspect **the primary exception, cause, suppressed exceptions, and the SQL exception chain** in a proper logging system. Avoid writing passwords or connection URLs containing secrets into logs.

## 7. `try-with-resources` Does Not Automatically Handle Transactions

**Closing a connection** and **committing/rolling back a transaction** are two separate responsibilities.

In the default `autoCommit = true` mode, many JDBC operations are committed according to database/driver rules after a SQL statement completes. After calling `connection.setAutoCommit(false)`, the application must decide:

- `commit()` when all operations have succeeded.
- `rollback()` when uncommitted changes need to be canceled.

**Do not rely on `Connection.close()` as a default rollback command.** Per JDBC, the behavior of closing a connection with an unfinished transaction may be implementation-dependent; with a pool, `close()` on a borrowed connection typically returns it to the pool, making explicit transaction management even more critical.

### Example: updating two records within the same transaction

Suppose table `accounts(id, balance)` has a balance column of an appropriate data type and the database supports transactions. The example uses two parameterized SQL statements:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class TransferMoney {
    public static void transfer(
            String url,
            String user,
            String password,
            long fromAccount,
            long toAccount,
            BigDecimal amount) throws SQLException {

        if (amount == null || amount.signum() <= 0
                || fromAccount == toAccount) {
            throw new IllegalArgumentException("Invalid transfer request");
        }

        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {

            connection.setAutoCommit(false);

            try {
                int debited;
                try (PreparedStatement debit =
                             connection.prepareStatement(
                                 "UPDATE accounts SET balance = balance - ? "
                               + "WHERE id = ? AND balance >= ?")) {

                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromAccount);
                    debit.setBigDecimal(3, amount);
                    debited = debit.executeUpdate();
                }

                if (debited != 1) {
                    throw new SQLException(
                            "Insufficient balance or source account does not exist");
                }

                int credited;
                try (PreparedStatement credit =
                             connection.prepareStatement(
                                 "UPDATE accounts SET balance = balance + ? "
                               + "WHERE id = ?")) {

                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toAccount);
                    credited = credit.executeUpdate();
                }

                if (credited != 1) {
                    throw new SQLException(
                            "Destination account does not exist");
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
        } // Connection is still closed on block exit, even if rollback fails.
    }
}
```

This example only illustrates **resource lifecycle and commit/rollback flow**. A real money transfer system requires additional business constraints, concurrency handling, idempotency, and appropriate transaction/isolation design; do not use this verbatim as a payment service.

Notable points:

1. `Connection` lives in the outermost `try-with-resources`.
2. Each `PreparedStatement` lives in a small block and closes right after use.
3. `commit()` is called only when both updates satisfy their conditions.
4. If an error occurs, the program attempts `rollback()` and preserves any rollback error in `suppressed` so the original cause is not lost.
5. If `commit()` fails due to network loss, **the actual commit status may be ambiguous**; attempting a rollback does not prove the transaction was definitely aborted. Handle this according to application context.
6. `Connection.close()` is still called at the end; it does not replace transaction control.

With a connection pool, changing `autoCommit` and session settings must be properly reset by the pool/framework at the appropriate time. If an application holds a connection outside the scope of a single unit of work, the application itself must restore the appropriate state before reuse.

## 8. Using `try-with-resources` with a Connection Pool

In server applications, connections are typically obtained from a `javax.sql.DataSource`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class ProductRepository {
    private final DataSource dataSource;

    public ProductRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long countProducts() throws SQLException {
        String sql = "SELECT COUNT(*) FROM products";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql);
             ResultSet resultSet = statement.executeQuery()) {

            resultSet.next();
            return resultSet.getLong(1);
        }
    }
}
```

With a pooled `DataSource`, calling `close()` on a borrowed `Connection` handle **typically returns the connection to the pool** for other requests to use, rather than closing the physical socket every time. `close()` is still critically necessary.

Notes:

- `DataSource` **is a JDBC interface, not pooled by default**. HikariCP and similar libraries provide pooled implementations.
- The earlier a connection is borrowed and the longer it is held, the higher the number of busy connections.
- Returning connections via `try-with-resources` reduces the risk of pool exhaustion caused by forgetting `close()`.
- Do not casually share a `Connection` across requests/threads; share a centrally managed `DataSource` and borrow a connection for each unit of work.
- If keeping a transaction across multiple operations, operations belonging to the same transaction must use the same connection; do not return the connection to the pool in the middle of an incomplete transaction.

In a pool, calling `close()` is the operation of **releasing the application's lease on the connection**. It may trigger rollback/reset/return to the pool or discard a broken connection depending on the pool and session state; do not assume every implementation behaves identically.

## 9. Keeping the Proper Scope of Resource Usage

### 9.1. Do Not Return `ResultSet` After Closing the Connection

The following example has a **broken lifecycle**:

```java
// Example NOT TO USE:
public ResultSet findProducts(Connection connection) throws SQLException {
    try (PreparedStatement statement =
                 connection.prepareStatement("SELECT * FROM products")) {
        return statement.executeQuery();
    } // Statement is closed; the returned ResultSet may already be closed.
}
```

When `Statement` closes, the `ResultSet` it manages is also closed per the JDBC contract. Calling code may receive a `ResultSet` that is no longer usable.

If a method also opens the `Connection` and returns `ResultSet`, the lifecycle bug is even clearer because the connection has already left scope before the caller reads the data.

**Better approach:** read the `ResultSet` *inside* the owning scope and return Java data decoupled from JDBC:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ProductLookup {
    public record ProductSummary(long id, String name) {}

    public static ProductSummary findById(
            Connection connection, long id) throws SQLException {

        String sql = "SELECT id, name FROM products WHERE id = ?";

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return null; // No rows: result and statement still close.
                }

                return new ProductSummary(
                        result.getLong("id"),
                        result.getString("name"));
            }
        }
    }
}
```

This example uses Java 16+ `record`; on older Java versions, a POJO can be used. The method receives `Connection` from the caller, so it **does not close `Connection` itself**: the caller owns the connection lifecycle. The method only owns and closes the `PreparedStatement` and `ResultSet` it creates.

### 9.2. Early Exit with `return` Still Closes Resources

```java
public boolean exists(Connection connection, long id) throws SQLException {
    try (PreparedStatement statement = connection.prepareStatement(
            "SELECT 1 FROM products WHERE id = ?")) {
        statement.setLong(1, id);

        try (ResultSet resultSet = statement.executeQuery()) {
            return resultSet.next();
        }
    }
}
```

Even though `return` appears inside the nested block, Java still closes `ResultSet` and then `PreparedStatement` before completing the return. The `Connection` provided by the caller will be closed by **its owner**.

### 9.3. Avoid Holding a `Connection` While Waiting on External I/O

An anti-pattern that easily exhausts the pool:

```java
try (Connection connection = dataSource.getConnection()) {
    // Execute short SQL.
    // Wait on an HTTP API or file processing for several seconds.
    // connection is still held even though temporarily unused.
}
```

Unless there is a transaction/consistency reason requiring you to hold the connection, finish SQL work and return the connection before waiting on an independent operation. Also avoid returning a lazy `Stream` or callback that still reads `ResultSet` after the `try` block has ended; design clear data consumption boundaries.

## 10. Java 9 Syntax: Declaring Existing Resources

Java 7 required declaring resources directly in the `try(...)` list. Since **Java 9**, you can pass an already-declared resource variable if it is `final` or *effectively final*:

```java
Connection connection =
        DriverManager.getConnection(url, user, password);

// Since Java 9, an effectively final variable can appear in try(...).
try (connection) {
    // Use connection.
} // connection.close() is called automatically.
```

Points to understand:

- The variable `connection` may still be in **Java scope** after the `try` block, but the connection has been closed; do not continue using it.
- The variable must satisfy the effectively final requirement, meaning it is not reassigned after initialization.
- This syntax is especially useful for pre-prepared resources, though in many cases declaring directly in `try` makes ownership boundaries clearer.

Since Java 10, `var` can be used for local type declarations in the resource block:

```java
try (var connection =
             DriverManager.getConnection(url, user, password)) {
    System.out.println(connection.isClosed());
}
```

`var` only lets Java infer the type at compile time; it does not change `AutoCloseable` rules or closing order.

## 11. Common Mistakes When Closing JDBC Resources

| Mistake | Why is it a problem? | How to fix |
| --- | --- | --- |
| Closing only `Connection`, not managing statement/result set | Child resources may live longer than needed, making lifecycles hard to control. | Declare `Statement` and `ResultSet` in separate or shared `try-with-resources` blocks. |
| `return ResultSet` from a `try` that closed `Statement` | Result set is invalid when the caller reads it. | Read data inside the block and return a DTO/record/list, or design an API that transfers ownership clearly. |
| Calling `connection.close()` before finishing reading `ResultSet` | Result set can no longer be used reliably. | Keep connection open until reading finishes and close children before parents. |
| Trusting GC to close connections | No reliable release timing. | Use `try-with-resources` on every processing path. |
| Forgetting `close()` because a connection pool is used | Handle is not returned to the pool, eventually exhausting the pool. | Always call `close()` when done, usually with `try-with-resources`. |
| Thinking `close()` automatically commits or rolls back as intended | Transaction may remain unfinished, behavior depends on driver/pool. | Call `commit()` or `rollback()` explicitly. |
| Catching `SQLException` and only logging "failed" | Loses diagnostic information for SQL and close errors. | Inspect `SQLState`, vendor code, cause, and suppressed/next exceptions as appropriate. |
| Borrowing a connection and waiting on non-DB work | Ties up connections unnecessarily; other requests must wait on the pool. | Narrow the connection-holding duration if no transaction requires it. |
| Using the same `Connection` concurrently across multiple threads | Can mix statement, transaction, and result states. | Use a pool that provides connections scoped per unit of work. |
| Closing a resource owned by the caller | Caller cannot continue using it within its promised scope. | Define clearly which party creates, manages, and closes the resource. |

### Issues when using `Statement.execute()` returning multiple results

A `Statement` can provide multiple `ResultSet`s or update counts, especially when calling procedures. Results must be consumed/closed according to the `Statement.getMoreResults()` contract and driver capabilities. `try-with-resources` on the statement guarantees the statement itself is closed in the end, but **does not automatically write logic to iterate over or manage each individual result** for the program.

If the system uses a streaming `ResultSet` or large fetch size, finish reading and close within the proper scope to avoid holding cursors/connections longer than expected.

## 12. Detecting Resource Leaks in Production Applications

Several symptoms can suggest missing `close()` calls or holding connections too long:

- After running for a while, the pool has **active connections** near maximum capacity while new requests must wait.
- Database connection count rises abnormally; the DBMS reports too many connections.
- `DataSource.getConnection()` latency increases or borrow timeouts occur.
- Requests have finished but connections are still reported as in use.
- Pool library logs warn of a **connection leak**; a warning is a signal to investigate, not always proof that code forgot to close, since long-running requests can also trigger it.

To investigate:

1. Locate every place that opens a `Connection`, `Statement`, or `ResultSet`.
2. Verify there is a `try-with-resources` block or equivalent closing mechanism for **every branch**: success, error, and early return.
3. Check whether any `ResultSet` or lazy stream still dependent on closed resources is returned.
4. Examine connection hold times, active/idle/pending connection counts, and running SQL.
5. Verify that transactions are committed or rolled back before returning the connection to the pool.
6. Test error paths such as constraint violations, SQL exceptions, and timeouts; confirm connections are released per contract, not only on the happy path.

`try-with-resources` eliminates many kinds of leaks, but if code holds a connection for a very long time inside the `try` block, it still causes resource starvation. **The scope of the `try` block is just as important as having `try`.**

## 13. Practice Exercises

### Exercise 1: Convert from `finally` to `try-with-resources`

Given the snippet:

```java
Connection connection = null;
Statement statement = null;
ResultSet result = null;

try {
    connection = DriverManager.getConnection(url, user, password);
    statement = connection.createStatement();
    result = statement.executeQuery("SELECT id FROM products");

    while (result.next()) {
        System.out.println(result.getLong(1));
    }
} finally {
    if (result != null) result.close();
    if (statement != null) statement.close();
    if (connection != null) connection.close();
}
```

Rewrite this into a single `try-with-resources` block declaring the three objects in the order `Connection`, `Statement`, `ResultSet`. Explain why the resources are closed in reverse order.

### Exercise 2: Error in `executeQuery()`

Change the SQL to a non-existent table name in a test database. Observe the `SQLException`. Explain why `Connection` and `Statement` are still closed even when `ResultSet` could not be created.

### Exercise 3: Early `return`

Write a method `boolean exists(Connection, long)` that returns the result from `ResultSet.next()` directly inside the `try` block. Point out when `ResultSet` and `PreparedStatement` are closed.

### Exercise 4: Suppressed exceptions

Run `SuppressedExceptionDemo`. Modify the body block so that it **does not throw an error**, and only resource `close()` throws an error. Compare the primary error in both scenarios and the meaning of `getSuppressed()`.

### Exercise 5: Transaction

In a test database, use two `UPDATE` statements within the same transaction. Intentionally make the second statement fail, perform `rollback()`, and confirm data is not partially updated. Verify that both `PreparedStatement`s and `Connection` are closed.

### Exercise 6: Connection pool

Suppose a pool has a maximum of 10 connections. 10 requests borrow connections and do not return them. Predict what happens to the 11th request; then add `try-with-resources` and measure active/idle connection counts via pool metrics.

## 14. Self-Check Questions

**Does `try-with-resources` close resources when the `try` block has a `return`?** Yes, resources are closed before completing the value return.

**If there are three resources in the same `try`, in what order are they closed?** In the **reverse order** of their declaration.

**Can `Connection`, `Statement`, and `ResultSet` be used with `try-with-resources`?** Yes, these JDBC interfaces implement `AutoCloseable`.

**If `executeQuery()` fails during `ResultSet` initialization, is `Connection` closed?** Yes, if the connection was successfully initialized in the `try` resource list.

**If both the body and `close()` fail, how do you find the close error?** Inspect `Throwable.getSuppressed()` on the primary exception.

**When using a connection pool, can you omit `Connection.close()` to reuse faster?** No. With a typical pool, `close()` is how you **return the borrowed connection to the pool**.

**Does closing a connection with `try-with-resources` replace `commit()` or `rollback()`?** No. A transaction must be ended explicitly according to business logic.

## Key Takeaways

- `try-with-resources` is a Java 7+ mechanism for automatically closing resources implementing `AutoCloseable`, including `Connection`, `Statement`, `PreparedStatement`, `CallableStatement`, and `ResultSet`.
- Declare resources in dependency order; Java will **close them in reverse order of declaration**.
- This syntax handles normal completion, exceptions, and early returns; additional closing errors can be recorded via **suppressed exceptions**.
- Read data from `ResultSet` while the statement/connection remain open; do not return a result set bound to closed resources.
- Even when using a pool, you must still call `close()` at the right time to return the connection to the pool, and never share a single connection arbitrarily across requests.
- **Closing resources is distinct from transaction management:** when auto-commit is disabled, you must actively call `commit()` or `rollback()`.
- Keep resource holding times narrow and monitor active/idle/pending connections to prevent leaks and pool contention.
