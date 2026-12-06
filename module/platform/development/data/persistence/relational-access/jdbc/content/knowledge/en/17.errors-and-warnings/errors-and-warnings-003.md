# Distinguishing Root Cause from Cleanup Failures

> **Chapter:** Errors and Warnings  
> **Context:** Java applications using **JDBC** via `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` to execute parameterized SQL, CRUD, transactions, and batching.

An `INSERT` operation is rejected by the database due to a duplicate key. As the program exits the `try` block, the driver reports another error in `PreparedStatement.close()`; if a transaction is active, `Connection.rollback()` may also fail due to a lost connection. **Which error should be reported to the caller?** If you only log the last error that occurred, you might wrongly conclude that closing resources was why the order failed to be created.

In JDBC, a single operation can produce **multiple related errors differing in timing and role**:

- **Business execution failure (primary failure):** for example, `executeUpdate()` fails due to a constraint violation, or `executeUpdate() == 0` causes the application to proactively throw an exception.
- **Resource cleanup failure (cleanup failure):** occurs in `ResultSet.close()`, `Statement.close()`, `Connection.close()`, `rollback()`, or when restoring connection state for a pool.
- **Driver/database linked errors (linked SQL exceptions):** multiple SQL details may accompany an `SQLException` via `getNextException()`, especially when using batches.
- **Warnings:** `SQLWarning` reports conditions needing attention but normally does not terminate an operation like a thrown exception.

The goal of this lesson is to **preserve information about the first error that caused the business operation to fail**, while not losing the trace of errors occurring during rollback/close. This is also an essential skill when diagnosing incomplete transactions, connection pool troubles, or JDBC batches returning multiple errors.

## 1. Distinguishing Errors by Role, Not Just by Exception Name

The **root cause** in incident investigation is the initial error or condition leading to the failure to be explained. The **primary exception** is the exception kept as the main thread of error propagation within a `try` scope. These two concepts often coincide, but not absolutely: an exception from a driver might merely be a symptom of a lower-level network or database issue.

| Timing | Example | Role in Analysis |
|---|---|---|
| When binding/calling SQL | `executeUpdate()` throws `SQLException` due to duplicate unique key | Usually the primary error of the write operation |
| When processing results | `ResultSet.getLong()` fails when reading data | Primary error of the read operation |
| When handling business logic | Application throws `IllegalStateException` due to insufficient stock | Primary error of the use case |
| When rolling back after primary error | `Connection.rollback()` throws `SQLException` due to broken connection | Secondary error to preserve; must not mask the earlier error |
| When closing statement/result set | `close()` throws an error while exiting `try` | Secondary error if a primary error already exists; can be primary if `try` body succeeded |
| When closing connection after commit | `Connection.close()` fails | Cleanup error observed first; **does not mean commit failed** |

Example sequence:

```text
T0   PreparedStatement.executeUpdate()  -> SQLException: unique violation
T1   transaction catch block            -> rollback()
T2   Connection.rollback()              -> SQLException: connection lost
T3   try-with-resources                 -> close() may also fail
T4   caller receives primary error along with cleanup failures
```

**Questions to answer in order:** What failed first? In which business operation did that error arise? Did subsequent errors appear while trying to undo/clean up, or in a different business operation? Is the transaction state confirmed, rolled back, or still unknown?

Do not infer that the exception with the *last* stack trace or longest message is the root cause.

## 2. Why Can `finally` Mask the Initial Error?

In Java, if `finally` throws another exception while an exception from `try` is pending, the exception in `finally` can replace the original exception on the method's exit path.

### 2.1. How to Easily Lose the Primary Error

```java
// Intentionally WRONG example: close() can mask executeUpdate() error.
Connection connection = dataSource.getConnection();

try {
    PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO customers (id, name) VALUES (?, ?)"
    );
    try {
        ps.setLong(1, 10L);
        ps.setString(2, "An");
        ps.executeUpdate();            // May fail with duplicate key.
    } finally {
        ps.close();                    // May throw another SQLException.
    }
} finally {
    connection.close();                // May further mask the earlier error.
}
```

If `executeUpdate()` threw an error and then `ps.close()` also throws an error, the exception object received by the caller may be the statement-closing error. The `INSERT` error is lost unless actively saved. Adding a `catch` just to log before rethrowing still does not guarantee that monitoring systems or calling layers see the right error.

Do not write cleanup like this in `finally` if it can throw:

```java
finally {
    connection.rollback(); // If it throws, it can mask the exception that triggered rollback.
    connection.close();    // If rollback throws, this line won't even run.
}
```

### 2.2. Prefer `try-with-resources` for JDBC Resources

`try-with-resources` handles resource closing using Java's mechanism: when the `try` body has already thrown an exception, exceptions from `close()` are stored in the **suppressed** list of the primary exception.

```java
String sql = "INSERT INTO customers (id, name) VALUES (?, ?)";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, 10L);
    statement.setString(2, "An");
    statement.executeUpdate();

} catch (SQLException primary) {
    System.err.println("Primary: " + primary.getMessage());

    for (Throwable cleanup : primary.getSuppressed()) {
        System.err.println("Suppressed cleanup: " + cleanup.getMessage());
    }

    throw primary; // Preserve stack trace and SQLException metadata.
}
```

The closing order here is **reverse** of the declaration order: `statement.close()` then `connection.close()`. If `executeUpdate()` throws an exception, `close()` errors are attached via `getSuppressed()`; the initial exception remains the exception thrown to the caller.

Cases to distinguish:

1. **`try` body fails; `close` also fails:** the error from the `try` body is primary; closing errors are suppressed.
2. **`try` body succeeds; `close` fails:** the closing error becomes the primary exception because no earlier error existed at that point. Do not assume the SQL failed.
3. **Multiple resources; multiple `close` calls fail:** the first closing error becomes primary if the `try` body succeeded; subsequent closing errors are suppressed.
4. **Later resource initialization fails:** previously initialized resources are still closed; closing errors during this process may be suppressed onto the initialization error.

With `ResultSet`, the clear ownership pattern is:

```java
String sql = "SELECT customer_name FROM customers WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, 10L);

    try (ResultSet rs = statement.executeQuery()) {
        if (rs.next()) {
            System.out.println(rs.getString("customer_name"));
        }
    }
}
```

If a DAO creates a `ResultSet`, the DAO closes the `ResultSet`; if a DAO creates a `PreparedStatement`, the DAO closes the statement. If a `Connection` is **lent by a service to participate in a shared transaction**, the DAO must **not** put that connection in `try-with-resources` and must not call `close()`, `commit()`, or `rollback()`. Only the owner of the connection/transaction decides completion and closing of the connection.

## 3. Proving How Suppressed Exceptions Work Yourself

You can verify Java's mechanism with the following self-contained example, without needing a database. Both the main operation and the close operation intentionally throw errors:

```java
import java.sql.SQLException;

public class SuppressedDemo {
    public static void main(String[] args) {
        try (AutoCloseable resource = () -> {
            throw new SQLException("close failed", "08006");
        }) {
            throw new SQLException("insert violated unique constraint", "23505");
        } catch (Exception failure) {
            System.out.println("MAIN: " + failure.getMessage());
            for (Throwable suppressed : failure.getSuppressed()) {
                System.out.println("SUPPRESSED: " + suppressed.getMessage());
            }
        }
    }
}
```

Expected output:

```text
MAIN: insert violated unique constraint
SUPPRESSED: close failed
```

Here the SQLStates are **illustrative data** only; no database executes real SQL. The key point is that `failure` retains the `INSERT` error as primary, and the `close` error is preserved for investigation.

If you remove the `throw new SQLException(...)` line inside the `try` body and let only the resource throw during close, `close failed` becomes the primary exception. Therefore, **do not dismiss every exception in `getSuppressed()` as a "harmless error"**: they can signal a broken connection, an unsuccessful rollback, or a systematic resource leak.

## 4. Three Different Link Paths in Java/JDBC Error Information

JDBC has multiple exception-linking mechanisms. When diagnosing, inspect **all three**:

| Mechanism | API | Typical Content |
|---|---|---|
| Java causal relationship | `Throwable.getCause()` | Lower-level exception wrapped into a higher-level exception |
| Resource cleanup exceptions | `Throwable.getSuppressed()` | `close()` errors from try-with-resources; manually added `rollback()`/reset errors |
| JDBC SQL chain | `SQLException.getNextException()` | Linked SQL info provided by driver/DBMS, possibly containing multiple batch errors |

These three mechanisms are **not synonymous** and do not always represent the same causal tree. `getNextException()` is JDBC's additional linked list, not the list of suppressed errors. `getCause()` reflects the cause stored via Java's chaining mechanism. A single `getMessage()` call on the first exception will not show all of these branches.

Error wrapping example:

```java
try {
    customerDao.insert(connection, customer);
} catch (SQLException sqlFailure) {
    throw new CustomerPersistenceException(
        "Could not create customer", sqlFailure
    );
}
```

When using a constructor that preserves `cause`, outer layers can inspect:

```java
Throwable cause = error.getCause();
if (cause instanceof SQLException sql) {
    System.err.println(sql.getSQLState());
    System.err.println(sql.getErrorCode());
}
```

If you only create a new exception with a message and drop the cause, investigators lose SQLState, vendor code, the SQL exception chain, and suppressed info from the original error.

### 4.1. Reading `SQLException` Properly

Properties commonly needed during triage:

- `getSQLState()`: status code per SQLState convention, if provided by the driver.
- `getErrorCode()`: vendor-specific error code, may be `0` if not provided.
- `getMessage()`: description for diagnostics; should not be used as an error classification API.
- `getNextException()`: SQL error linked to the current exception.
- `getCause()` and `getSuppressed()`: Java context and cleanup errors.

Example of reading the SQL chain:

```java
static void printSqlChain(SQLException first) {
    for (SQLException current = first;
         current != null;
         current = current.getNextException()) {

        System.err.printf(
            "SQLState=%s vendorCode=%d message=%s%n",
            current.getSQLState(),
            current.getErrorCode(),
            current.getMessage()
        );
    }
}
```

This snippet is meant for normal JDBC chains, not corrupted cyclic link graphs. In production logging, add a depth/count limit and cycle detection so a buggy driver cannot cause infinite logging.

SQLState class `23` usually relates to integrity constraint violations; `08` usually relates to connections; `40` usually relates to transaction rollbacks. However, exact values and classification support still depend on the driver/DBMS. **The technically closest SQLState is not necessarily the business root cause**: a connection error might happen *during rollback after an INSERT was already rejected*.

### 4.2. Batches Can Contain Multiple Error Details

`PreparedStatement.executeBatch()` can throw `BatchUpdateException`. This exception also reports the update counts the driver provided:

```java
try {
    statement.executeBatch();
} catch (java.sql.BatchUpdateException failure) {
    int[] counts = failure.getUpdateCounts();
    System.err.println("Reported batch results: " + counts.length);

    for (int count : counts) {
        if (count == java.sql.Statement.EXECUTE_FAILED) {
            System.err.println("A reported batch item failed");
        }
    }

    printSqlChain(failure);
    throw failure;
}
```

Depending on the driver and batch execution mode, `counts` may be shorter than the number of submitted statements or contain `SUCCESS_NO_INFO`/`EXECUTE_FAILED` elements. For very large update row counts, consider `getLargeUpdateCounts()` if supported by the driver. **Do not conclude the transaction committed** merely because some items in the batch had positive results: the transaction owner must still roll back when the group of operations must be atomic and an essential step failed.

## 5. Rollback Errors: Keeping Both Cause and Cleanup Consequence

In a service-owned JDBC transaction, an SQL error usually leads to a `rollback()` decision. However, **rollback can also fail**, for example if the network connection is already broken or the database is unresponsive. If you write:

```java
// Avoid: rollbackFailure can mask originalFailure.
catch (SQLException originalFailure) {
    connection.rollback();
    throw originalFailure;
}
```

then `rollback()` throwing an error prevents `throw originalFailure` from ever running. You must proactively attach the rollback error to the original failure.

### 5.1. Rollback Pattern Preserving the Initial Exception

```java
try {
    accountDao.debit(connection, fromId, amount);
    accountDao.credit(connection, toId, amount);
    connection.commit();

} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
```

The pattern above assumes `connection` was set by its owner to `autoCommit=false`, the DAOs use **that same connection**, and the caller manages when the connection is closed. The business or SQL failure remains the primary exception; the rollback error is kept in `getSuppressed()`.

This is **not yet** a complete transaction manager: it does not show `Connection` acquisition, pool state cleanup, or distinguishing `commit()` failures. A fuller example appears in section 6.

**Do not automatically treat a successful `rollback()` after a failed `commit()` as proof that data was not committed.** If the network fails right when the server committed but before the client received the response, the transaction may already have completed on the server. A stable business/idempotency key is needed to reconcile the outcome before retrying.

### 5.2. Is Manual `addSuppressed()` Needed in All Cases?

- For errors from `AutoCloseable.close()` in `try-with-resources`, **Java automatically adds suppressed exceptions** when a primary exception already exists.
- For errors from `connection.rollback()` called **inside `catch`**, Java **does not automatically add** them to the caught exception. In that case, call `addSuppressed()` manually if you want to keep the original error as primary.
- For errors from state cleanup such as `setAutoCommit(original)` or restoring `readOnly`/isolation, determine whether it is the first primary error or a secondary error after an earlier failure; do not simply overwrite an existing error.

`Throwable.addSuppressed()` requires the suppressed object to be distinct from the primary exception object; if a custom adapter returns the exact caught instance, do not add self-suppression.

## 6. Complete Example: Service Managing Transaction and Safe Cleanup

Suppose the database has two tables:

```sql
CREATE TABLE inventory (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    reservation_id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL REFERENCES inventory(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

An order request deducts stock and then records a reservation. Both SQL statements must succeed together or roll back together. The following example uses standard JDBC, Java 17+, and assumes `DataSource` supplies a **clean connection currently at `autoCommit=true`** so the service has full control over the transaction; the DAOs do not own the connection.

### 6.1. Two DAOs Managing Only Statements

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class InventoryDao {
    int reserve(Connection connection, String sku, int quantity)
            throws SQLException {

        String sql = """
            UPDATE inventory
            SET available = available - ?
            WHERE sku = ? AND available >= ?
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setInt(1, quantity);
            statement.setString(2, sku);
            statement.setInt(3, quantity);
            return statement.executeUpdate();
        }
    }
}

final class ReservationDao {
    void insert(Connection connection, long id, String sku, int quantity)
            throws SQLException {

        String sql = """
            INSERT INTO reservations (reservation_id, sku, quantity)
            VALUES (?, ?, ?)
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            statement.setString(2, sku);
            statement.setInt(3, quantity);

            if (statement.executeUpdate() != 1) {
                throw new SQLException("Expected one reservation row");
            }
        }
    }
}
```

If `statement.executeUpdate()` fails and `statement.close()` also fails, `try-with-resources` preserves the DML statement's SQL exception as primary. The DAOs **do not catch-and-ignore** errors and **do not roll back** the service's transaction themselves.

### 6.2. Service Preserving Primary Error Across Commit, Rollback, and Close

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class ReservationService {
    private final DataSource dataSource;
    private final InventoryDao inventoryDao = new InventoryDao();
    private final ReservationDao reservationDao = new ReservationDao();

    public ReservationService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void reserve(long reservationId, String sku, int quantity)
            throws SQLException {

        Objects.requireNonNull(sku, "sku");
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean previousAutoCommit = connection.getAutoCommit();
            if (!previousAutoCommit) {
                throw new SQLException("Expected an idle, auto-commit connection");
            }

            connection.setAutoCommit(false);

            Throwable primaryFailure = null;
            boolean transactionEnded = false;

            try {
                int updated = inventoryDao.reserve(connection, sku, quantity);
                if (updated != 1) {
                    throw new IllegalStateException(
                        "SKU absent or insufficient stock: " + sku
                    );
                }

                reservationDao.insert(
                    connection, reservationId, sku, quantity
                );

                connection.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;

                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    // Keep the first error, along with failed rollback context.
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;

            } finally {
                // Only reset auto-commit if the transaction ended
                // via a successful commit/rollback per JDBC response.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(previousAutoCommit);
                    } catch (SQLException resetFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
            // Connection.close() is handled by try-with-resources.
        }
    }
}
```

Interpretation by error path:

| Scenario | Primary Exception Reached by Caller | Cleanup Information |
|---|---|---|
| `inventoryDao.reserve()` reports insufficient stock | `IllegalStateException` from service | Rollback/close errors, if any, are suppressed |
| `reservations` violates `PRIMARY KEY` | `SQLException` from `executeUpdate()` | Rollback and close errors are preserved |
| `PreparedStatement.close()` fails after SQL succeeds | `close()` error becomes the DAO's primary exception | Service rolls back because not yet committed |
| `rollback()` fails after `INSERT` fails | `INSERT` exception remains primary | Rollback exception is suppressed |
| `commit()` fails | Commit exception is primary | Rollback is attempted, but commit outcome may be unknown |
| `commit()` succeeds, auto-commit reset fails | Reset exception is primary | Transaction may already have committed; do not retry as if SQL hadn't run |
| `commit()` and reset succeed, `Connection.close()` fails | Close exception is primary | Business operation may already have committed |

**Limitations:** `transactionEnded=true` means JDBC returned successfully from `commit()` or `rollback()`; if a network error occurs right at `commit()`, the actual server outcome may still be indeterminate. A `rollback()` returning successfully after a commit error is insufficient to prove the earlier commit failed. Restoring connection state is a shared responsibility between transaction-owning code and the pool; the pool must evict broken connections according to its own mechanism.

The `catch` block includes `Error` to attempt rollback even when a serious JVM error occurs, though it cannot guarantee rollback succeeds under every `Error` or when the process terminates abruptly. Ultimate atomicity relies on the DBMS and its transaction recovery.

**Error-handling note:** do not turn every `SQLException` into "safely rolled back." If both rollback and close report errors, the connection or transaction state must be treated as suspect. Returning the error to the caller should preserve original details so upper services can decide whether to retry or reconcile.

## 7. Reading and Logging the Error Tree Without Losing Information

When investigating, logging `ex.getMessage()` alone is insufficient. An exception can contain:

```text
SQLException: INSERT violates unique constraint
  ├── nextException: detailed database error from driver
  ├── cause: lower-level I/O failure (if present)
  └── suppressed:
       ├── SQLException: rollback failed
       └── SQLException: connection close failed
```

These branches do not necessarily appear simultaneously or in the exact shape above. Some drivers may attach different information to `cause` and `getNextException()`.

Example helper recording **primary**, JDBC chain, and suppressed errors in a bounded way:

```java
import java.sql.SQLException;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

final class JdbcFailureReporter {
    private JdbcFailureReporter() {}

    static void report(Throwable failure) {
        Set<Throwable> seen = Collections.newSetFromMap(
            new IdentityHashMap<>()
        );
        describe("primary", failure, seen, 0);
    }

    private static void describe(
            String role,
            Throwable failure,
            Set<Throwable> seen,
            int depth
    ) {
        if (failure == null || depth > 20 || !seen.add(failure)) {
            return;
        }

        String sqlDetails = "";
        if (failure instanceof SQLException sql) {
            sqlDetails = " sqlState=" + sql.getSQLState()
                       + " vendorCode=" + sql.getErrorCode();
        }

        System.err.printf(
            "%s: %s: %s%s%n",
            role,
            failure.getClass().getSimpleName(),
            failure.getMessage(),
            sqlDetails
        );

        // Do not assume nextException is cause or suppressed.
        if (failure instanceof SQLException sql) {
            describe("sql-next", sql.getNextException(), seen, depth + 1);
        }

        for (Throwable suppressed : failure.getSuppressed()) {
            describe("suppressed", suppressed, seen, depth + 1);
        }

        describe("cause", failure.getCause(), seen, depth + 1);
    }
}
```

This helper serves to **illustrate link paths**, not as a complete logging library. In production, prefer logging frameworks that support stack traces and suppressed exceptions; limit recursion/log length, use correlation IDs, and avoid directly logging sensitive SQL parameters (passwords, tokens, personal data, payment details).

If wrapping errors in a business exception, pass `cause` to the constructor. When you need to preserve a rollback error arising during additional handling, attach it to the appropriate **propagated exception** and preserve the original exception's links; do not "translate" to a new exception containing only a message string.

## 8. `SQLWarning` Is Not a Cleanup Error

`SQLWarning` inherits from `SQLException` but is designed by JDBC to represent **retrievable warnings** on a connection, statement, or result set. It typically does not appear in `catch (SQLException)` because drivers do not necessarily throw warnings as errors; code must query them proactively:

```java
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLWarning;

try (PreparedStatement statement =
         connection.prepareStatement("SELECT id FROM customers")) {

    try (ResultSet rs = statement.executeQuery()) {
        // Consume query results per business requirements.
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }

        for (SQLWarning warning = rs.getWarnings();
             warning != null;
             warning = warning.getNextWarning()) {
            System.err.println("ResultSet warning: " + warning.getMessage());
        }
    }

    for (SQLWarning warning = statement.getWarnings();
         warning != null;
         warning = warning.getNextWarning()) {
        System.err.println("Statement warning: " + warning.getMessage());
    }
}
```

You can read `connection.getWarnings()` when needed. Which warnings are recorded, where they are attached, and when they are cleared depend on the driver. If warnings matter to business logic, read them **while the resource is still open**; `clearWarnings()` clears the stored warning list per the appropriate API.

Do not treat `SQLWarning` as `getSuppressed()` of an SQL exception. `getNextWarning()` is the warning chain, whereas `getNextException()` is the general SQL exception chain. Do not automatically roll back on every warning; base the decision on business policy and the impact level of the specific warning.

## 9. Diagnosing Errors When Using Batches and Connection Pools

### 9.1. Batch: Distinguishing Individual Statement Errors from Transaction-Ending Errors

Suppose a batch has 100 records, 60 records report success, and then the 61st statement violates a constraint. `BatchUpdateException` may come with `updateCounts` and an SQL exception chain. If the use case requires writing **100 records as a single unit**, the owner must roll back on the **same connection**, regardless of some items succeeding earlier.

An error in `PreparedStatement.close()` after the batch fails is a cleanup error. It should be suppressed so it does not lose the record/constraint information that caused the failure. If the connection was lost and rollback could not execute, evaluate commit/transaction state instead of inferring from the count of successful items.

### 9.2. Pool: Closing a Connection Means Returning the Resource

In many pools, calling `connection.close()` on a wrapper returns the connection to the pool rather than closing the physical TCP socket immediately. Common mistakes:

- A DAO closes a connection that the service is sharing across multiple CRUD operations.
- `finally` calls `setAutoCommit(true)` before rolling back, inadvertently committing unfinished changes.
- Ignoring cleanup errors and returning a connection with an unknown transaction state to the pool.
- The service logs only the `Connection.close()` error and concludes the preceding `INSERT` was never committed.

If a connection is in an uncertain state, the system must rely on the pool/driver to discard or reset unusable connections. When configuring a pool, check timeouts, validation mechanisms, and state recovery policies; a pure JDBC example cannot guarantee all pools behave identically.

### 9.3. Error Handling Order and API Response

Practical decision table:

| First Identified Error | Additional Cleanup Failures | Handling Direction |
|---|---|---|
| SQL constraint violation before commit | Rollback/close may fail | Report business error or conflict by constraint, save cleanup for investigation; review transaction state if rollback is unclear |
| Connection loss error before commit | Rollback/close may fail | Record full error chain; transaction state may be unclear if at commit boundary |
| Error during `commit()` | Rollback/close may fail | Do not retry blindly; reconcile via idempotency key/request ID |
| No SQL error, only statement close fails before commit | Rollback may fail | This is the first observed error; transaction did not commit if service proactively rolls back successfully |
| Commit succeeds, then close fails | Not necessarily another error | Distinguish cleanup error from committed business outcome; do not create a new record on retry |

## 10. Testing Strategy to Detect Masked Errors

Testing should have **two levels**: testing Java's exception handling mechanics without a database, and integration tests with a real driver/database to verify SQL/rollback behavior.

| Scenario | Triggered Errors | Assertion Needed |
|---|---|---|
| Body fails, close succeeds | `executeUpdate()` throws `SQLException` | SQL exception is preserved as primary |
| Body fails, close also fails | Both `executeUpdate()` and `close()` throw | Body error is primary, close error appears in `getSuppressed()` |
| Body succeeds, close fails | Only `close()` throws | Close error is primary, not interpreted as execute error |
| SQL fails, rollback fails | DAO throws first, `rollback()` throws later | SQL exception is not replaced; rollback error is suppressed |
| SQL fails, rollback succeeds | DAO throws, service rolls back successfully | Data retains no changes from the failed transaction |
| Commit succeeds, close fails | `commit()` succeeds then `close()` fails | Record may already exist; API does not recreate the record |
| Batch violates constraint | `BatchUpdateException` | Preserves update counts, next exceptions, and rollback of whole transaction if atomicity is required |
| Error wrapped at service layer | Service creates business exception with cause | Can trace back to cause, SQLState, and suppressed of the SQL exception |

### 10.1. A Simple Test Without a Mock Framework

Instead of forcing real errors on a connection pool, you can simulate the principle with `AutoCloseable`:

```java
import java.io.IOException;

public class CleanupOrderCheck {
    static class Broken implements AutoCloseable {
        private final String name;

        Broken(String name) {
            this.name = name;
        }

        @Override
        public void close() throws IOException {
            throw new IOException("close " + name);
        }
    }

    public static void main(String[] args) {
        try (Broken first = new Broken("connection");
             Broken second = new Broken("statement")) {
            throw new IllegalStateException("business operation failed");
        } catch (Exception ex) {
            System.out.println(ex.getMessage());
            for (Throwable extra : ex.getSuppressed()) {
                System.out.println(extra.getMessage());
            }
        }
    }
}
```

Output:

```text
business operation failed
close statement
close connection
```

The example demonstrates closing order opposite to declaration order and **two close errors not masking the business error**. When moving to real JDBC, use a test environment `DataSource`, intentionally trigger `UNIQUE`/`FOREIGN KEY` violations, and read data after rollback to verify atomicity. Do not attempt to break production connections just to test suppressed exceptions.

### 10.2. Self-Assessment Questions

1. An `INSERT` throws `SQLException`, and `PreparedStatement.close()` also throws. Which exception does the caller receive in `try-with-resources`, and which API finds the remaining error?
2. If all SQL statements succeed but `Connection.close()` fails after `commit()`, can you conclude the transaction rolled back? Why?
3. Why can calling `connection.rollback()` directly in `catch` and then `throw original` lose the first error? Write the fix with `addSuppressed()`.
4. In `BatchUpdateException`, what different information do `getUpdateCounts()` and `getNextException()` provide?
5. Distinguish `getCause()`, `getSuppressed()`, and `SQLException.getNextException()` using your own exception diagram.
6. Which resources may a DAO participating in a service-owned transaction close, and which resource must it leave to the service?
7. Why is an `SQLWarning` from `statement.getWarnings()` not equivalent to a suppressed `statement.close()` error?
8. When connection is lost at `commit()` time, why must an order-creation retry use the same idempotency key and check stored results?

**Completion criteria:** the learner distinguishes initial business failures from subsequent rollback/close failures; knows how to use `try-with-resources` to preserve suppressed exceptions automatically, `addSuppressed()` for manual cleanup, and `getCause()` and `getNextException()` to read full context; and can design JDBC transactions as well as logging/testing mechanisms that do not lose the root cause during resource cleanup.
