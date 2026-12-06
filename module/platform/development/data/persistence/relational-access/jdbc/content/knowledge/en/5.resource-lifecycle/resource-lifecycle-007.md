# Handling Exceptions Thrown While Closing Resources

In **JDBC (Java Database Connectivity)**, work with a relational database does not end the moment a SQL statement finishes running. The application must also release opened resources, typically including `ResultSet`, `Statement`/`PreparedStatement`, and `Connection`. These `close()` operations **can also throw `SQLException`**. If handled improperly, an exception during closing can mask the original SQL error, get ignored making investigation difficult, or cause the program to report the wrong transaction status.

For example, an `INSERT` fails due to a constraint violation, and then `Connection.close()` also fails due to a network issue. Developers need to know **both issues**, yet usually must prioritize preserving **the `INSERT` error** because it is the direct cause preventing the work from completing.

This lesson belongs to the **Resource Lifecycle** chapter and focuses on handling errors when closing JDBC resources, the **`try-with-resources`** mechanism, **suppressed** exceptions, closing order, and key considerations when combining `rollback()` with returning a connection to a pool.

## 1. Why Can `close()` Fail?

`ResultSet`, `Statement`, and `Connection` are JDBC interfaces whose `close()` methods declare `throws SQLException`. Depending on the DBMS and JDBC driver, closing may involve destroying a server-side cursor, releasing statement state, completing protocol exchanges, returning the connection to a pool, or handling the physical connection session.

Some possible causes include:

- **Network or server errors:** the connection drops while the driver is sending or receiving messages related to closing.
- **Invalid resource or transaction state:** the driver or connection management layer detects that the session is in a state where it cannot finish the operation as expected.
- **Pool cannot safely reclaim the connection:** the connection wrapper may detect a broken connection or fail to restore session state.
- **Internal driver/DBMS error:** cleaning up cursors, statements, or connections may throw `SQLException`.

Not every close triggers network communication, and not every driver closes resources the exact same way. **The API contract allows `close()` to report errors**, so application code needs an error-handling path even though closing usually succeeds.

### Which resources need to be closed?

| Resource | Who usually creates it? | How to close | Thing to remember |
|---|---|---|---|
| `Connection` | `DataSource` or `DriverManager` | `connection.close()` | With a pool, usually returns the logical connection to the pool; does not always mean closing the physical socket. |
| `Statement` | `Connection#createStatement()` | `statement.close()` | May hold driver/DBMS resources; should be closed after use. |
| `PreparedStatement` | `Connection#prepareStatement(...)` | `statement.close()` | Also a `Statement`; close when execution scope ends. |
| `CallableStatement` | `Connection#prepareCall(...)` | `statement.close()` | May be associated with stored procedure calls and related resources. |
| `ResultSet` | `Statement#executeQuery()` and similar APIs | `resultSet.close()` | Close after finishing reading; do not let `ResultSet` outlive its owning statement/connection scope. |
| `Blob`, `Clob`, `NClob`, `SQLXML`, `Array` | Driver or DBMS | `free()` per each type's contract | Not all of these are `AutoCloseable`; `free()` can throw `SQLException`, so handle separately. |

Closing a `Statement` normally closes its current `ResultSet` per the JDBC contract, yet **explicitly closing the resources you own** makes code easier to understand and handles errors more accurately. Some resources returned to a caller have a different ownership contract; do not close external resources yourself if the method is merely borrowing them.

## 2. Two Types of Errors Can Happen Together

Suppose a method reads data:

```text
Open Connection -> Create PreparedStatement -> Read ResultSet -> Close ResultSet
                                   ^                                  ^
                            Error reading SQL                  Error in close()
```

There are three main cases:

1. **Operation body succeeds, close fails:** the close error becomes the error reported to the caller.
2. **Operation body fails, close succeeds:** the operation error is propagated intact.
3. **Both operation and close fail:** the operation error must be preserved as the **primary exception**, and the close error saved as an **additional exception** so information is not lost.

Java supports this requirement via the **`try-with-resources`** syntax, introduced in Java 7. Common JDBC resource interfaces such as `Connection`, `Statement`, and `ResultSet` implement `AutoCloseable`; thus they can be declared directly in the resource section of `try`.

## 3. `try-with-resources`: The Default Choice for JDBC

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public String findEmail(DataSource dataSource, long customerId)
        throws SQLException {
    String sql = "SELECT email FROM customers WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, customerId);

        try (ResultSet rows = statement.executeQuery()) {
            return rows.next() ? rows.getString("email") : null;
        }
    }
}
```

This snippet assumes `DataSource` is configured and table `customers` exists. Even if `rows.next()` or `rows.getString(...)` throws `SQLException`, Java still attempts to call `close()` on all successfully initialized resources.

When both the `try` body and `close()` throw errors, Java follows these rules:

- **Keep the exception from the `try` body as the primary exception**.
- **Attach exceptions thrown in `close()` to the primary exception** using the `Throwable.addSuppressed(...)` mechanism.
- **Close resources in the reverse order of declaration**, even when one close operation has already failed.
- **If there is no error from the `try` body**, the error from `close()` becomes the primary exception; errors from subsequent `close()` calls may be attached to it as suppressed.

This pattern avoids writing multiple manual `finally` blocks and reduces the risk of masking the original exception.

### Closing order when multiple resources are in the same `try`

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "SELECT id FROM customers");
     ResultSet rows = statement.executeQuery()) {
    while (rows.next()) {
        System.out.println(rows.getLong(1));
    }
}
```

Creation order is **`Connection` -> `PreparedStatement` -> `ResultSet`**. Upon leaving the block, Java closes in order **`ResultSet` -> `PreparedStatement` -> `Connection`**. If `ResultSet.close()` throws an error, Java still continues trying to close the statement and connection.

This matters because a higher-level resource typically depends on a lower-level resource: to release a `ResultSet` cursor, the connection and statement usually still need to be in a working state.

### What if creating the second resource fails?

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement("SELECT 1")) {
    // ...
}
```

If `getConnection()` succeeds but `prepareStatement(...)` throws `SQLException`, Java still closes the created `connection`. If closing the connection also throws an error, the close error is added to the statement initialization exception. If `getConnection()` itself fails before returning a `Connection`, no connection object was successfully declared in the block for Java to close.

## 4. Understanding *Primary* and *Suppressed* Exceptions

To see Java's mechanism clearly, look at an `AutoCloseable` example independent of a DBMS:

```java
public class SuppressedDemo {
    static class Resource implements AutoCloseable {
        private final String name;

        Resource(String name) {
            this.name = name;
        }

        @Override
        public void close() throws Exception {
            throw new Exception("Unable to close " + name);
        }
    }

    public static void main(String[] args) {
        try (Resource first = new Resource("A");
             Resource second = new Resource("B")) {
            throw new Exception("Error executing work");
        } catch (Exception error) {
            System.out.println("Primary: " + error.getMessage());
            for (Throwable suppressed : error.getSuppressed()) {
                System.out.println("Suppressed: " + suppressed.getMessage());
            }
        }
    }
}
```

Output in order:

```text
Primary: Error executing work
Suppressed: Unable to close B
Suppressed: Unable to close A
```

`B` is closed first because it was declared after `A`. Since the `try` body already threw an error, both closing errors are attached to it. **A suppressed exception is not a `cause`**: `getCause()` returns the underlying cause in a *causal chain*, whereas `getSuppressed()` returns secondary exceptions that occurred while releasing resources or were explicitly added.

| Scenario | Exception thrown outward | Additional information |
|---|---|---|
| `try` body fails, no close error | Error from `try` body | No suppressed from `close()` |
| `try` body succeeds, final `close()` fails | Close error | Not necessarily any suppressed |
| `try` body fails, two `close()` calls also fail | Error from `try` body | Both close errors are in `getSuppressed()` |
| `try` body succeeds, multiple `close()` calls fail | First close error in reverse closing order | Subsequent close errors are suppressed on the primary error |
| Resource initialization fails, earlier resources also fail to close | Initialization error | Close errors are suppressed on the initialization error |

### Viewing suppressed exceptions in JDBC code

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "SELECT id FROM customers");
     ResultSet rows = statement.executeQuery()) {

    while (rows.next()) {
        System.out.println(rows.getLong(1));
    }
} catch (SQLException primary) {
    System.err.println("JDBC primary: " + primary.getMessage());

    for (Throwable extra : primary.getSuppressed()) {
        System.err.println("JDBC suppressed: " + extra.getMessage());
    }
    throw primary;
}
```

This is a display example for learning; in real production, use a centralized logging system. Many logging frameworks, when passed the whole `Throwable` object, print the stack trace and suppressed section; however, that depends on the logger configuration. If you need to analyze incidents, **do not log only `exception.getMessage()`** and discard the exception object or stack trace.

## 5. Why Does Manual `finally` Easily Mask Errors?

In older code, the following pattern is common:

```java
Connection connection = dataSource.getConnection();
try {
    executeBusinessSql(connection); // May throw SQLException
} finally {
    connection.close();             // May also throw SQLException
}
```

If `executeBusinessSql(...)` throws an error and `connection.close()` also throws an error, the exception from `finally` **can replace** the original exception propagating outward. Then the logs contain only the connection-close error while the query error is hidden. This is a crucial difference compared to `try-with-resources`.

Another seemingly simple approach also has issues:

```java
finally {
    try {
        connection.close();
    } catch (SQLException ignored) {
        // Wrong: silently loses error signal when releasing resources.
    }
}
```

Swallowing close errors prevents operators from knowing whether resources are being safely released. Logging only the close error and discarding the original business error can also make execution results confusing.

### Cases requiring manual cleanup

When a resource does not implement `AutoCloseable`, or custom cleanup logic is needed, actively protect the primary exception. The example below uses a `release()` method that can throw `SQLException`:

```java
SQLException primary = null;

try {
    performSqlWork();
} catch (SQLException error) {
    primary = error;
    throw error;
} finally {
    try {
        release();
    } catch (SQLException closeError) {
        if (primary != null) {
            primary.addSuppressed(closeError);
        } else {
            throw closeError;
        }
    }
}
```

This example only handles the case where `performSqlWork()` throws **`SQLException`** and assumes the two illustrative methods already exist; if the operation body can also throw `RuntimeException` or `Error`, the primary-exception preservation logic must cover those cases as well. For standard JDBC resources, **using `try-with-resources` is normally more accurate and maintainable** than rebuilding the entire suppressed mechanism manually.

## 6. Distinguishing `rollback()` Errors from `close()` Errors

`rollback()` and `close()` are **two operations with different purposes**:

- `rollback()` asks the DBMS to cancel uncommitted work in the current transaction.
- `close()` releases or returns the logical connection after work has finished.

When using a manual local transaction, a SQL error can trigger **an execution error, a rollback error, and a close error**. In many situations, keep the execution error as the primary exception and attach the rollback error as suppressed; Java will continue managing close errors via `try-with-resources`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public void updatePrice(DataSource dataSource, long productId, int newPrice)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            String sql = "UPDATE products SET price = ? WHERE id = ?";
            try (PreparedStatement statement = connection.prepareStatement(sql)) {
                statement.setInt(1, newPrice);
                statement.setLong(2, productId);
                if (statement.executeUpdate() != 1) {
                    throw new SQLException("Product not found");
                }
            }

            connection.commit();
        } catch (SQLException | RuntimeException original) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                original.addSuppressed(rollbackError);
            }
            throw original;
        }
    }
}
```

In the example, `Connection` is owned by the method and closed when the outer `try` block ends. If the SQL operation fails, Java attempts to roll back; a failed rollback is added to the original exception. If `connection.close()` then fails too, the close error is added to the primary exception by `try-with-resources`. The example assumes `DataSource` supplies connections for local JDBC transactions; **do not apply this verbatim to connections coordinated by a transaction manager/JTA**.

This illustrative pattern does not cover every branch of production transaction management, especially restoring connection state before returning to the pool, retries, and errors during `commit()`. When using Spring/JTA, delegate transaction coordination to the framework and close only resources you genuinely own.

### What if `commit()` succeeds but `close()` fails?

This is an important situation: **a close error does not imply the transaction rolled back**. If the application already received confirmation from the DBMS that `commit()` succeeded, and then `Connection.close()` throws `SQLException`, report the connection-release error, but do not automatically describe the changes as unsaved.

Conversely, if `commit()` itself throws a network error, it may be **undetermined** whether the DBMS committed or not. Do not automatically re-run an operation with side effects solely because you see a `SQLException`; for operations like payments or order creation, you need idempotency, status lookup, or reconciliation workflows.

To distinguish these two cases in operational observability, logs should indicate whether the error occurred at the **SQL, `commit`, `rollback`, or `close`** step, without sacrificing preservation of the original exception and suppressed exceptions.

## 7. Returning a Connection to the Pool When a Close Error Occurs

With a connection pool, `close()` on a logical connection usually means **returning usage rights to the pool**. The pool may validate/restore session state, mark a broken connection, and destroy the physical connection if needed. Therefore:

1. **The application must still call `close()`** after use, even when a SQL exception occurred.
2. **Do not assume the connection is still reusable** if `close()` threw an error; the pool infrastructure may have destroyed or be handling it.
3. **Do not call `close()` infinitely** or keep a reference trying to reuse it after the scope has ended.
4. **Do not swallow close error information** when investigating pool exhaustion, connection leaks, or network issues.
5. **Do not manually close the pool's physical connection** using driver-specific APIs if that is not the application's responsibility outside pool infrastructure.

Special care is needed with open transactions: JDBC does not guarantee that every implementation resolves an unfinished transaction identically when `close()` is called. End the transaction with `commit()` or `rollback()` via the proper owner before returning the connection; for framework-managed transactions, let the framework define that boundary.

### Closing `ResultSet`/`Statement` before the connection

When a `Connection` closes, the driver usually renders associated resources unusable. However, you should still declare `try-with-resources` in **resource creation order** and let Java close in reverse. This preserves the opportunity to identify errors from each cleanup step and keeps the code clear for maintainers.

## 8. Analyzing `SQLException` Properly

In JDBC, a `SQLException` provides much more information beyond its message:

| API | Meaning |
|---|---|
| `getMessage()` | Message provided by the driver or DBMS; often needs extra context to understand fully. |
| `getSQLState()` | SQL state code per JDBC/DBMS convention; useful for grouping errors. |
| `getErrorCode()` | Vendor-specific error code reported by the DBMS/driver. |
| `getNextException()` | Next SQL exception in the JDBC chain; often appears in scenarios with multiple related errors. |
| `getCause()` | Deeper underlying cause in Java's exception chain. |
| `getSuppressed()` | Additional exceptions, usually including errors occurring in `close()` within `try-with-resources`. |

**`getNextException()` does not replace `getSuppressed()`**. The two mechanisms serve different relationships, so when investigating complex failures, inspect both if default logs do not display everything.

```java
static void report(SQLException error) {
    System.err.printf("JDBC error: %s, SQLState=%s, VendorCode=%d%n",
        error.getMessage(), error.getSQLState(), error.getErrorCode());

    for (Throwable suppressed : error.getSuppressed()) {
        System.err.println("Suppressed: " + suppressed);
    }

    for (SQLException next = error.getNextException();
         next != null; next = next.getNextException()) {
        System.err.println("Next SQLException: " + next);
    }
}
```

This is code illustrating reading error metadata; in real services, use structured logging and restrict data allowed in logs. Avoid logging passwords, JDBC URLs containing credentials, sensitive values, or full SQL statements concatenated with user data. When using a logging system that already prints stack traces and suppressed exceptions automatically, avoid repeating the entire exception at multiple layers, which makes logs hard to read.

## 9. Common Design Mistakes

| Coding pattern or assumption | Consequence | Recommended handling |
|---|---|---|
| `connection.close()` directly in `finally` without protecting original exception | Close error can mask preceding SQL error | Prefer `try-with-resources` to keep primary/suppressed |
| `catch (SQLException ignored)` when closing | Loses resource leak or driver error information | Preserve/record error appropriately, preferring suppressed when primary error exists |
| `return` in `finally` | Can mask both return value and propagating exception | Do not use `return` in `finally` to control JDBC results |
| Closing only `Connection`, leaving child resources active until scope end | Hard to know when result set/statement are released | Close `ResultSet`, `Statement` when done using them, before connection |
| Calling `close()` on a caller-provided connection | Closes a resource the method does not own | Close only resources created and owned by the method |
| Close error after commit triggers automatic retry of entire `INSERT` | May create duplicate records or repeated side effects | Determine commit status; use idempotency and reconciliation when needed |
| Treating every `SQLException` as a SQL query error | Hard to distinguish execute, rollback, and close errors | Record execution step context and preserve exception chain |
| Turning off suppressed logs because they are "just cleanup errors" | Misses resource, network, and pool errors | Keep suppressed exceptions in the primary error's log |

### What to do when there are multiple exception-handling layers?

A repository should **keep or wrap the exception with the proper `cause`**, the service adds necessary business context, and the API layer decides what information is returned to the client. When wrapping exceptions, do not lose the cause or suppressed exceptions on the original exception; typically:

```java
try {
    repositoryOperation();
} catch (SQLException sqlError) {
    throw new DataAccessException("Unable to read customer data", sqlError);
}
```

This example assumes `DataAccessException` is an application-defined runtime exception type with a `(String, Throwable)` constructor. The `cause` chain points to the original `SQLException`, and the suppressed exceptions on the original error can still be inspected via `getCause()`.

## 10. Checklist When Designing a JDBC API

Before finalizing a method working with JDBC, check:

1. **Who owns each resource?** A method that opens a resource usually closes it; connections passed from the caller must maintain a clear borrowing contract.
2. **Can `try-with-resources` be used?** With `Connection`, `Statement`, and `ResultSet`, it can almost always be applied.
3. **Is the creation/closing order reasonable?** Declare connection first, statement second, result set last; Java closes in reverse.
4. **If both SQL and close fail, is the SQL error preserved?** Verify suppressed exceptions and logging behavior.
5. **If a manual transaction fails, is rollback attempted and failure recorded?** Additional rollback errors must not be swallowed or mask the initial error.
6. **If commit succeeds and then close fails, does code mistakenly report rollback?** Do not automatically retry operations with side effects.
7. **If using a pool/framework, is closing the connection done by the proper owner?** Do not close resources outside the contract.
8. **If opening statement or result set fails, are already-opened resources reclaimed?** Use resource initialization inside `try-with-resources`.

### Self-check scenarios

**Scenario A:** `executeQuery()` throws `SQLException("query failed")`; afterward `ResultSet` was not initialized, and `PreparedStatement.close()` also fails. Which exception should take priority? -> The exception from `executeQuery()` is **primary**; the statement close error is **suppressed** when using `try-with-resources`. `Connection` is still attempted to be closed.

**Scenario B:** The JDBC block body succeeds; both `ResultSet.close()` and `Connection.close()` fail. Which exception does Java propagate outward? -> Due to reverse closing order, the error from `ResultSet.close()` usually becomes **primary**; the `Connection.close()` error is suppressed, assuming resources are in the same declaration order and the statement closes between these two steps.

**Scenario C:** An `UPDATE` fails, `rollback()` also throws an error, and then `close()` fails. How should information be preserved? -> Keep the `UPDATE` error as the primary exception; add the rollback error as suppressed; let `try-with-resources` add the connection-close error. This lets operators see the full incident chain.

**Scenario D:** `commit()` already returned successfully, yet `Connection.close()` throws `SQLException`. Should you tell the user the transaction was aborted? -> No. Distinguish connection-release failure from a confirmed commit result; do not automatically retry write operations with side effects.

**Scenario E:** A repository is passed a `Connection` owned by a service. Should the repository place that connection in its `try-with-resources` resource list? -> No, because exiting the block would close the service's connection. The repository closes only the statement/result set it created itself.

## Key Takeaways

In JDBC, **closing a resource is an operation that can fail**, so exceptions in `close()` must be handled with the same care as exceptions during SQL execution. `try-with-resources` closes in the proper order and **keeps the operation error as primary and cleanup errors as suppressed** when both occur. When combined with transactions, distinguish `execute`, `commit`, `rollback`, and `close` so you neither mask the root cause nor misreport persistence outcomes. Close only the resources you own, preserve full exception context, and let the transaction manager or pool perform the work within their responsibility.
