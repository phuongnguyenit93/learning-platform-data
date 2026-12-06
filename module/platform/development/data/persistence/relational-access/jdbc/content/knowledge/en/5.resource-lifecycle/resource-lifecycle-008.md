# Reading Suppressed Exceptions via getSuppressed in JDBC

In JDBC (*Java Database Connectivity*), Java code typically opens multiple resources in sequence: `Connection`, `PreparedStatement`, and then `ResultSet`. Resources must be closed whether the query succeeds or fails. However, **closing a resource itself can also throw an exception**. If a query has already failed and `close()` fails too, how do you preserve both pieces of information for diagnosis?

That is the role of **suppressed exceptions**. With `try-with-resources`, Java prioritizes the exception thrown during main processing and attaches secondary exceptions that occurred while closing resources onto that exception. The **`Throwable.getSuppressed()`** method allows reading back those suppressed exceptions.

This lesson belongs to the **Resource Lifecycle** chapter and focuses on how this error chain is formed, read, and interpreted in JDBC applications accessing relational databases. Learners will learn:

- Why Java needs to preserve exceptions thrown during `close()`.
- How to distinguish **primary exception**, **suppressed exception**, and **cause** (`cause`).
- How to predict the closing order of multiple JDBC resources and the order in which exceptions are recorded.
- How to read `getSuppressed()`, print stack traces, and inspect `SQLException` metadata.
- How to use `addSuppressed()` when manual rollback or cleanup also fails.
- How to analyze cases where no suppressed exceptions exist even though an error occurs during closing.

## 1. The Problem: Query Fails, and Closing the Connection Also Fails

Suppose an application is reading orders:

1. `ResultSet.next()` or a getter throws a `SQLException` due to a lost connection.
2. The application begins cleaning up `ResultSet`, `PreparedStatement`, and `Connection`.
3. The driver reports an additional error inside `ResultSet.close()` or `Connection.close()`.

In a carelessly written `try/finally` pattern, an exception from `close()` can **replace** the original exception propagating outward:

```java
Connection connection = dataSource.getConnection();
try {
    // SQL operation that may throw SQLException.
    performQuery(connection);
} finally {
    // If close() also throws SQLException,
    // the caller may only receive the error from close().
    connection.close();
}
```

The `dataSource` variable and `performQuery` method in this abbreviated snippet are hypothetical application components. The example demonstrates the **risk of masking the primary error**, not the recommended way to manage JDBC.

Since Java 7, `try-with-resources` solves this case with the rule:

- If the `try` body throws exception **A**, A is the **primary exception**.
- If `close()` subsequently throws exception **B**, B is **attached to A**, rather than replacing A.
- An outer `catch` receives A and can call `A.getSuppressed()` to retrieve B.

As a result, operations engineers see **the initial cause** of the failure while retaining visibility into resource cleanup issues.

## 2. The `try-with-resources` and `getSuppressed()` Mechanism

### 2.1. Reading a minimal example

The following example runs in Java 17 **without needing a database**. `FailingResource` simulates a JDBC object whose close fails:

```java
import java.sql.SQLException;

public final class SuppressedDemo {
    private static final class FailingResource implements AutoCloseable {
        private final String name;

        FailingResource(String name) {
            this.name = name;
        }

        @Override
        public void close() throws SQLException {
            throw new SQLException("Unable to close " + name);
        }
    }

    public static void main(String[] args) {
        try (FailingResource connection = new FailingResource("Connection");
             FailingResource statement = new FailingResource("Statement");
             FailingResource result = new FailingResource("ResultSet")) {

            throw new SQLException("Query failed");
        } catch (SQLException primary) {
            System.out.println("Primary: " + primary.getMessage());

            for (Throwable suppressed : primary.getSuppressed()) {
                System.out.println("Suppressed: " + suppressed.getMessage());
            }
        }
    }
}
```

Expected output:

```text
Primary: Query failed
Suppressed: Unable to close ResultSet
Suppressed: Unable to close Statement
Suppressed: Unable to close Connection
```

Note two points:

1. `primary` remains `SQLException("Query failed")`, **not replaced by any resource-closing exception**.
2. `getSuppressed()` returns a `Throwable[]` array containing the suppressed exceptions. Resources in `try-with-resources` are closed **in reverse order of declaration**: `ResultSet -> Statement -> Connection`.

`getSuppressed()` returns an **empty array** if no exceptions were suppressed, never `null`. Each element is a `Throwable`; suppressed exceptions may be `SQLException`, `IOException`, `RuntimeException`, or other types depending on the resource.

### 2.2. Visualizing the exception diagram

```text
try-with-resources
  |
  +-- try body throws SQLException A
  |
  +-- close(ResultSet)       throws SQLException B
  +-- close(Statement)       throws SQLException C
  +-- close(Connection)      throws SQLException D
  |
  v
catch receives A
  A.getSuppressed() = [B, C, D]
```

In real JDBC applications, some or all close operations may succeed normally; in that case, the suppressed array has fewer elements or is empty. The mere presence of `try-with-resources` **does not mean** suppressed exceptions will always occur.

### 2.3. Priority order across different scenarios

| `try` body | `close()` | Exception propagated | `getSuppressed()` |
|---|---|---|---|
| Succeeds | Succeeds | No error | Not applicable |
| Fails with A | Succeeds | A | Empty array |
| Succeeds | One `close()` fails with B | B | Usually empty |
| Fails with A | `close()` fails with B | A | Contains B |
| Succeeds | Multiple `close()` calls fail with B, C | B from the first resource that failed to close | Contains C and subsequent close errors |
| Fails with A | Multiple `close()` calls fail with B, C | A | Contains B, C in order of occurrence |

When **the `try` body throws no error**, the first error occurring during closing **becomes the primary error**. Subsequent close errors are suppressed onto that error. Therefore, do not assume "the primary exception always comes from the SQL query"; sometimes it comes from `close()`.

Another point: if **initializing a later resource fails** (for example, `statement.executeQuery()` throws an error in the `ResultSet` declaration), Java still closes the resources **that were already created successfully**. Exceptions while closing those earlier resources will be suppressed onto the initialization error. The uncreated resource has nothing to close.

## 3. How to Read Suppressed Exceptions in JDBC

### 3.1. A DAO method using `try-with-resources`

The example below uses table `books(id, title)`. `DataSource` is configured externally by the application, such as from a connection pool. You do not need to know the specific driver to understand resource lifecycles:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class BookDao {
    private final DataSource dataSource;

    public BookDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<String> findTitle(long id) throws SQLException {
        String sql = "SELECT title FROM books WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, id);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.ofNullable(rows.getString("title"));
            }
        }
    }
}
```

In this method:

- If `rows.next()` or `getString()` fails, Java still attempts to close `rows`, `statement`, and `connection`.
- If `rows.close()` also fails, the close exception is attached to the exception thrown while reading data.
- If additional errors occur from `statement.close()` or `connection.close()`, those errors are also suppressed.
- If opening `connection` fails, `Connection` was not created; there cannot be a close error for that connection. If opening statement/ResultSet fails, previously opened resources are still handled.

The example uses `Optional.ofNullable` so it does not assume column `title` is always `NOT NULL`. If the column allows SQL `NULL`, returning `Optional.empty()` treats "no row" and "row exists with NULL title" the same; the business API should be designed differently if those two states need to be distinguished.

### 3.2. Recording the primary exception and suppressed exceptions

At the error-handling boundary, you can inspect all available information:

```java
try {
    Optional<String> title = bookDao.findTitle(42L);
    System.out.println(title.orElse("(no title)"));
} catch (SQLException primary) {
    System.err.println(
            "Primary SQL: " + primary.getMessage()
            + ", SQLState=" + primary.getSQLState()
            + ", vendorCode=" + primary.getErrorCode());

    for (Throwable suppressed : primary.getSuppressed()) {
        System.err.println("Resource cleanup error: " + suppressed);

        if (suppressed instanceof SQLException sqlError) {
            System.err.println(
                    "  SQLState=" + sqlError.getSQLState()
                    + ", vendorCode=" + sqlError.getErrorCode());
        }
    }

    primary.printStackTrace(); // Includes stack trace of suppressed exceptions.
    throw primary;
}
```

This snippet is in the **calling method**, with variable `bookDao` already initialized. `SQLException.getSQLState()` and `getErrorCode()` help categorize errors by SQLState and vendor-specific code; do not rely solely on text messages since wording varies across drivers/versions.

In real applications, replace `System.err` with a centralized logger and pass **the exception object**:

```java
// Example with a logging API that supports logging a Throwable:
logger.error("Failed to read book id={}", bookId, primary);
```

Loggers typically print the stack trace along with suppressed exceptions when given the full `Throwable`. Never log only `primary.getMessage()`: a standalone message loses the stack trace, cause, and cleanup errors. Nor is it necessary to log every suppressed exception separately as duplicate events if the logger already renders the full error structure.

**Safety note:** avoid writing passwords, tokens, URLs containing credentials, or sensitive data values into logs. If exception text can contain SQL and parameters, apply an appropriate logging policy.

## 4. Distinguishing `suppressed`, `cause`, and `SQLException.getNextException()`

These three mechanisms serve three different purposes:

| Mechanism | Read call | Relationship between exceptions |
|---|---|---|
| **Suppressed exceptions** | `throwable.getSuppressed()` | Secondary errors retained, typically during resource closing or rollback |
| **Cause chain** | `throwable.getCause()` | This exception was caused or wrapped by another exception |
| **SQL next-exception chain** | `sqlException.getNextException()` | Additional JDBC exception chain provided by the driver |

A `SQLException` can **simultaneously** have a cause, suppressed exceptions, and a next-exception chain. Do not assume only one of the three mechanisms will appear.

For example, SQL execution fails due to a connection-related cause. The driver may provide:

- `primary.getMessage()`: message of the primary SQL error.
- `primary.getCause()`: lower-level exception, such as a network connection error.
- `primary.getSuppressed()`: additional errors when closing `ResultSet`, statement, or connection.
- `primary.getNextException()`: extra details in the `SQLException` chain recorded by the driver.

Two common ways to print them:

```java
SQLException sqlError = primary;

// Read suppressed exceptions separately:
for (Throwable issue : sqlError.getSuppressed()) {
    System.err.println("Suppressed: " + issue);
}

// Traverse SQL next-exception chain:
for (SQLException next = sqlError.getNextException();
     next != null;
     next = next.getNextException()) {
    System.err.println("Next SQLException: " + next.getMessage());
}
```

This snippet illustrates working on an already-caught `primary`. In environments with custom drivers or complex exception structures, use a tested logger/analysis tool and bound chain traversal to avoid duplicate logs or unusual reference cycles.

When `Throwable.printStackTrace()` prints suppressed exceptions, they typically appear with the `Suppressed:` label and stack traces truncated for repeated frames. `printStackTrace()` also displays `Caused by:` chains. Nevertheless, Throwable's stack trace printing **is not a guarantee that every SQL next-exception chain case will be displayed the way you need**; inspect `getNextException()` if the driver may append errors there.

## 5. `addSuppressed()`: Preserving Rollback Errors Without Masking Original SQL Errors

`try-with-resources` automatically attaches exceptions thrown from `close()`. However, many cleanup operations in JDBC occur **outside `close()`**, notably `Connection.rollback()` when a transaction fails.

Scenario:

1. The second `UPDATE` throws exception A.
2. The application attempts `rollback()`, but rollback throws exception B.
3. The application must report A as the primary error while keeping B so operators know transaction recovery encountered trouble.

Use `Throwable.addSuppressed(Throwable exception)`:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransactionExample {
    private final DataSource dataSource;

    public TransactionExample(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void runTransaction() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                // Transaction PreparedStatements must use the same
                // connection object and be properly closed.
                performUpdates(connection);

                connection.commit();
            } catch (SQLException original) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    original.addSuppressed(rollbackFailure);
                }
                throw original;
            }
        }
    }

    private void performUpdates(Connection connection) throws SQLException {
        // Implement business updates here.
    }
}
```

The code focuses on illustrating the error path: `performUpdates` is where real business updates would be implemented. Because `try-with-resources` wraps the connection, if `connection.close()` fails after `original` is rethrown, the close exception will **also be attached to `original`**. With connection pools, real applications must also handle restoring connection state (such as auto-commit) per the pool/transaction manager's contract, and ensure recovery errors do not accidentally mask the primary error. In systems using Spring or JTA, prefer letting the transaction manager coordinate transactions.

You can picture a JDBC error with two suppressed sources:

```text
SQLException: UPDATE failed                    <-- primary error
  Suppressed: SQLException: ROLLBACK failed    <-- added manually
  Suppressed: SQLException: CLOSE failed       <-- added by try-with-resources
```

Those exceptions provide different signals. **A failed rollback is especially noteworthy** because server-side transaction state may not be determinable from the client message alone. Do not automatically re-run write operations without assessing idempotency and the possibility that changes were already committed.

`addSuppressed()` does not automatically change `cause`, does not rethrow the secondary exception, and does not change the type of the primary exception. Do not call `original.addSuppressed(original)`: Java rejects self-suppression. Passing `null` is also invalid. Normally you do not need to call `addSuppressed()` for `close()` when using `try-with-resources` properly.

## 6. Easily Misunderstood Cases

### 6.1. Not every error has suppressed exceptions

If SQL fails but every close succeeds:

```text
primary: SQLException "syntax error"
primary.getSuppressed().length == 0
```

This is completely normal. `getSuppressed()` helps **preserve secondary errors if any occur**, not measure whether `try-with-resources` worked.

If SQL succeeds yet `Connection.close()` throws an error, the close error may become the primary exception. In that case `getSuppressed()` may be empty. Especially with `autoCommit=true`, the SQL statement may already have committed before the caller receives the connection-close error; do not deduce that every exception at the end of a method means the write did not occur.

### 6.2. Multiple resources, closed in reverse order of opening

With:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql);
     ResultSet result = statement.executeQuery()) {
    // Use ResultSet.
}
```

The closing order is **`result -> statement -> connection`**, even when the `try` body is throwing an error. Java closes resources that were initialized successfully; one close error does not prevent trying to close remaining resources per the `try-with-resources` mechanism.

You can nest multiple `try-with-resources` blocks for readability; the same rules for preserving exceptions and closing resources apply. When analyzing stack traces with multiple nesting levels, inspect `getSuppressed()` on **the exact primary exception object** propagated to the handling boundary.

### 6.3. Losing secondary exceptions when writing catch/finally manually

Patterns like the following lose diagnostic information:

```java
catch (SQLException failure) {
    throw new RuntimeException(failure.getMessage());
}
```

This snippet creates a new exception without **preserving the cause**, removing the old error's suppressed exceptions from the exception chain. Replace it with:

```java
catch (SQLException failure) {
    throw new IllegalStateException("Database access failed", failure);
}
```

Now you can retrieve `failure` via `getCause()`, and then read `failure.getSuppressed()`. Do not arbitrarily copy the suppressed array onto the new exception if the cause is already preserved, as that can duplicate information and make logs harder to read.

### 6.4. Suppressed exceptions differ from errors that were "caught and ignored"

If code is written as:

```java
try {
    connection.close();
} catch (SQLException ignored) {
    // Ignored without saving or recording anything.
}
```

The `ignored` exception **does not automatically** appear in `getSuppressed()` of another exception. Automatic suppression only applies per `try-with-resources` rules (or when a developer explicitly calls `addSuppressed()`). Therefore, do not confuse "caught" with "suppressed."

### 6.5. Suppression can be disabled in certain special `Throwable` classes

`Throwable` has a constructor that allows disabling suppression. When suppression is disabled, `addSuppressed()` has no effect and `getSuppressed()` still returns an empty array. This is not a common case with JDBC's `SQLException`, yet it explains why the suppressed array should not be treated as a complete log of every error that ever occurred.

Additionally, a driver or library might log and swallow an error inside its close method. An exception that is neither thrown nor attached to another exception will not be detected by `getSuppressed()`.

## 7. Diagnostic Workflow When Receiving a `SQLException`

When a JDBC task fails and logs contain multiple exceptions, proceed in order:

1. **Identify the primary exception.** Read the error type, message, `SQLState`, vendor code, and stack trace to determine whether the error occurred while opening the connection, executing the statement, processing results, or closing resources.
2. **Read `getSuppressed()`.** If there are `close()` errors, note which resource failed and whether it signals a broken connection or incomplete cleanup.
3. **Inspect `getCause()` and `getNextException()`.** These mechanisms may contain network details, driver details, or multiple SQL errors; do not conflate them with suppressed exceptions.
4. **Check transaction boundaries.** Did a commit occur before the error? Did rollback fail? Was the connection returned to the pool? Is there a risk of ambiguous transaction state?
5. **Correlate server and driver logs.** Use timestamps, correlation IDs, request IDs, or session identifiers if available; you do not need to log secrets or personal data to do this.
6. **Fix the business-meaningful root cause first.** Syntax/constraint/timeout errors during SQL operations are usually more important than secondary cleanup errors; however, repeated close errors may indicate driver, pool, or network issues requiring separate attention.

Example log:

```text
java.sql.SQLException: Query cancelled due to timeout
    ...
    Suppressed: java.sql.SQLException: Error closing ResultSet
        ...
    Suppressed: java.sql.SQLException: Failed to return Connection to pool
        ...
```

Proper interpretation: **query timeout is the primary error**; closing the result set and handling the connection produced additional errors. Do not count these three errors as three independent failed requests, yet do not ignore the impact of the connection error on the pool either.

## 8. Hands-On Exercises Executable Without a Database

Reuse the `SuppressedDemo` class from section 2 and test it yourself:

**Exercise 1 — `try` body succeeds.** Remove `throw new SQLException("Query failed")` from the `try` body and print the error in `catch`. Which error becomes the primary error? Where do the remaining errors appear?

*Solution outline:* `ResultSet.close()` fails first when closing in reverse order, so it becomes the primary error; errors from `Statement.close()` and `Connection.close()` become suppressed on that error.

**Exercise 2 — Only one resource fails.** Change `close()` so that it throws an error only for the resource named `"Connection"`; other resources close successfully. When the `try` body throws a SQL error, how many elements does the suppressed array contain?

*Solution outline:* One element, which is the connection-close error.

**Exercise 3 — SQL fails but close does not fail.** Modify `close()` into a method that throws no exception, keeping the error in the `try` body. What is `getSuppressed().length`?

*Solution outline:* Equal to 0; the primary error remains the query error.

**Exercise 4 — Rollback fails.** In the transaction example, suppose `performUpdates` throws `SQLException("UPDATE failed")` and `rollback()` throws `SQLException("ROLLBACK failed")`. Explain the role of `addSuppressed()` and why throwing only the rollback error would make diagnosis difficult.

**Exercise 5 — Distinguish error chains.** Given a `SQLException` with `cause` as `IOException`, one suppressed exception as a statement-close error, and one next exception added by the driver. State the API to read each type and why all three cannot be replaced by `getMessage()`.

### Quick Self-Check

| Question | Key conclusion to remember |
|---|---|
| What does `getSuppressed()` return? | A `Throwable[]` array, possibly empty and never `null` |
| When SQL error and `close()` error occur together? | SQL error is usually primary; close error is suppressed |
| Which resource closes first? | The resource declared **later** closes **earlier** |
| What if only `close()` fails? | The first close error can be the primary exception |
| Are rollback errors automatically suppressed? | No; manual management is needed, e.g. `addSuppressed()` |
| Is `getSuppressed()` equivalent to `getCause()`? | No; they represent two different relationships |
| Is printing the stack trace useful? | Yes; `printStackTrace()` displays suppressed and cause in structured form |
| Should you log only `getMessage()`? | No; that loses the stack trace and secondary exceptions |

## 9. Conclusion

`try-with-resources` is the default approach to use for closing `ResultSet`, `Statement`, and `Connection` in JDBC. When main processing code has already failed, Java keeps that exception as the **primary error** and attaches errors thrown in `close()` to `getSuppressed()`; multiple resources are closed in reverse order of declaration.

In manual cleanup scenarios such as `rollback()`, `addSuppressed()` helps preserve secondary errors without masking the initial SQL error. When troubleshooting incidents, examine the **primary exception**, **suppressed exceptions**, **cause**, and when necessary **next `SQLException`** together, then combine with transaction/connection pool information to accurately assess the impact of the failure.
