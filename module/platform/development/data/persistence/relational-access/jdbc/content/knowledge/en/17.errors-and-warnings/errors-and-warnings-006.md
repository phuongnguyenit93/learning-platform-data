# Handling `SQLTimeoutException` and `SQLFeatureNotSupportedException` in JDBC

## 1. Two Exceptions, Two Different Kinds of Problems

In **JDBC**, Java applications access relational databases via drivers, `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`. When an operation fails, not every `SQLException` should be handled the same way. In particular, distinguish **an operation exceeding a time limit** from **an API or feature unsupported by the driver**.

For example, an application sets `statement.setQueryTimeout(3)` before updating inventory. If the SQL statement runs longer than the limit applied by the driver, the driver may throw `SQLTimeoutException`. Conversely, right when setting that limit, the driver may throw `SQLFeatureNotSupportedException` because it does not support that configuration mechanism. Both are `SQLException`, yet the handling directions are completely different: the former requires reviewing transaction state and retry feasibility; the latter requires addressing **system capability or configuration**, not repeating the exact same call.

| Exception | Nature | Priority Handling Direction |
| --- | --- | --- |
| `SQLTimeoutException` | Driver reports the operation exceeded the timeout and attempted to cancel the running statement. | Handle transaction state, record elapsed time/error codes, consider safe retry. |
| `SQLFeatureNotSupportedException` | Driver does not support a requested JDBC feature. | Stop relying on that feature; inspect driver/DBMS, choose a verified alternative. |
| Other `SQLException` | Constraint, connection, SQL syntax, deadlock, data errors... | Classify by SQLState, exception type, and statement context. |

**Do not interpret the exception class name as an absolute guarantee about DB state.** On timeout, the driver *attempting* to cancel the statement does not prove the command stopped immediately, the transaction rolled back, or the server did not already apply changes. Some drivers/DBMSs also report timeouts, query cancellations, or connection drops using other `SQLException` classes and proprietary SQLStates. The application must verify behavior in the actual target environment.

## 2. Position in the JDBC Exception Tree

The two exceptions inherit from different branches of `SQLException`:

```mermaid
flowchart TD
    A[SQLException] --> B[SQLTransientException]
    A --> C[SQLNonTransientException]
    A --> D[SQLWarning]
    B --> E[SQLTimeoutException]
    C --> F[SQLFeatureNotSupportedException]
```

- **`SQLTimeoutException`** inherits from `SQLTransientException`: the cause *may* be temporary, so in some cases the operation can succeed on retry. Being "transient" **does not authorize automatic retry** for every write operation.
- **`SQLFeatureNotSupportedException`** inherits from `SQLNonTransientException`: the same call on the same driver/configuration will normally continue failing. You must change the implementation or environment capability before retrying.
- **`SQLWarning`** is the branch used for warnings, usually retrieved via `getWarnings()`; the two focus exceptions of this lesson are exceptions handled via `catch`, not elements of the warning chain.

Because both are subclasses of `SQLException`, **`catch` order must go from specific to general**:

```java
try {
    // Execute JDBC operation that may time out or require an optional API.
} catch (SQLTimeoutException timeout) {
    // Handle timeout expiration and conditional retry policy.
} catch (SQLFeatureNotSupportedException unsupported) {
    // Handle feature unsupported by the driver.
} catch (SQLException otherSqlError) {
    // Handle remaining SQL errors.
}
```

The block above is a **structural template**, not a complete Java program. If `catch (SQLException)` is placed first, the specific `catch` blocks below become unreachable code and fail to compile.

## 3. `SQLTimeoutException`: Configuring and Understanding Query Timeout Limits

### 3.1. Using `Statement.setQueryTimeout(int)`

`Statement#setQueryTimeout(int seconds)` asks the driver to limit SQL execution time, measured in **seconds**. `PreparedStatement` inherits this API. A value of `0` per JDBC indicates **no limit** via this mechanism. If the driver does not support timeouts, the call may throw `SQLFeatureNotSupportedException`.

```java
String sql = "SELECT id, display_name FROM customers WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setQueryTimeout(5); // Request maximum 5 seconds
    statement.setLong(1, customerId);

    try (ResultSet rows = statement.executeQuery()) {
        if (rows.next()) {
            long id = rows.getLong("id");
            String displayName = rows.getString("display_name");
            // Use the retrieved data.
        }
    }
}
```

This limit is a **request sent to the driver**, not a millisecond-accurate execution stopwatch. When counting starts, cancellation latency, and whether it applies to reading the entire `ResultSet` can vary across drivers/DBMSs. If the operation times out, the driver per JDBC contract *attempts* to cancel the statement, though cancellation may arrive late or fail.

`getQueryTimeout()` reports the value held by the statement, not proof that the server actually enforced every limit:

```java
statement.setQueryTimeout(5);
int configuredSeconds = statement.getQueryTimeout();
System.out.println("Query timeout: " + configuredSeconds + " s");
```

Do not call `setQueryTimeout(0)` merely to avoid exceptions if the business logic requires a maximum duration. Doing so can leave connections holding locks and consuming resources indefinitely from the application's perspective.

### 3.2. Distinguishing Types of Timeouts

| Mechanism | Unit | Typical Scope |
| --- | --- | --- |
| `Statement.setQueryTimeout(seconds)` | Seconds | SQL execution duration managed by the driver; may raise `SQLTimeoutException` when exceeded. |
| `Connection.setNetworkTimeout(executor, milliseconds)` | Milliseconds | Wait time for network operations per JDBC; may close or mark connection failed on timeout, depending on driver. |
| Driver/socket-specific settings | Driver-specific | Connection establishment, socket reads, or network I/O; no single universal API for all properties. |
| Server-side timeout | DBMS-specific | SQL/lock/session time limits on the database server; returned error codes may differ from `SQLTimeoutException`. |
| HTTP/request deadline | Application-specific | Maximum time the caller is willing to wait; request expiration does not automatically prove SQL was canceled. |

`Connection#setNetworkTimeout()` is also an API that a driver may not support. Network timeout **does not replace** query timeout or transaction rules. Nor should you assume that canceling an HTTP request automatically rolls back an underlying JDBC transaction.

## 4. `SQLFeatureNotSupportedException`: Detecting Missing Capability

`SQLFeatureNotSupportedException` reports that **the driver does not support a requested JDBC feature**. This is an implementation capability signal: the driver may be old, a thin driver with limited features, or the DBMS may lack the corresponding mechanism. Some JDBC methods have APIs to query support beforehand, but there is no single universal check guaranteeing every method will work.

For example, before using batches you can call `DatabaseMetaData.supportsBatchUpdates()`; before using generated keys you can call `supportsGetGeneratedKeys()`. However, with `setQueryTimeout()`, the program still must **handle exceptions when calling the method**. `getQueryTimeout()` returning a value also does not replace testing the limit against real SQL.

```java
try (PreparedStatement statement = connection.prepareStatement(
        "UPDATE inventory SET available_qty = available_qty - ? " +
        "WHERE sku = ? AND available_qty >= ?")) {

    try {
        statement.setQueryTimeout(3);
    } catch (SQLFeatureNotSupportedException unsupported) {
        // Policy: do not allow running UPDATE without the required limit.
        throw unsupported;
    }

    statement.setInt(1, requestedQty);
    statement.setString(2, sku);
    statement.setInt(3, requestedQty);
    int updated = statement.executeUpdate();
}
```

This snippet demonstrates **fail fast**: if timeout is mandatory, do not execute write SQL when the driver lacks the chosen mechanism. In other systems, a fallback could be a configured and tested DBMS-side timeout, or switching to a supporting driver. Do not silently ignore "feature not supported" errors and run unbounded queries without an explicit engineering decision.

## 5. Complete Example: Inventory Update Transaction Handling Both Exceptions

Suppose PostgreSQL has the table:

```sql
CREATE TABLE inventory (
    sku VARCHAR(40) PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);
```

Each order placement must deduct inventory as a single business unit. The `UPDATE` uses `available_qty >= ?` to verify sufficient stock within one SQL statement. The service enables manual transactions, requests a query timeout **before execution**, and rolls back if SQL or business errors arise:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLTimeoutException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Objects;

public final class InventoryService {
    private final DataSource dataSource;

    public InventoryService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void reserve(String sku, int quantity) throws SQLException {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid SKU or quantity");
        }

        String sql =
            "UPDATE inventory " +
            "SET available_qty = available_qty - ? " +
            "WHERE sku = ? AND available_qty >= ?";

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement statement = connection.prepareStatement(sql)) {
                    // If driver does not support this, the UPDATE will not run.
                    statement.setQueryTimeout(3);
                    statement.setInt(1, quantity);
                    statement.setString(2, sku);
                    statement.setInt(3, quantity);

                    int changedRows = statement.executeUpdate();
                    if (changedRows != 1) {
                        throw new InsufficientStockException(sku);
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                rollbackPreserving(connection, failure);
                throw failure;
            }
        }
    }

    private static void rollbackPreserving(
            Connection connection, Throwable failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
    }

    public static final class InsufficientStockException
            extends RuntimeException {
        public InsufficientStockException(String sku) {
            super("Insufficient stock or SKU not found: " + sku);
        }
    }
}
```

Key characteristics:

- **A single `Connection`** for the entire transaction; `setAutoCommit(false)` is called before the update statement.
- `setQueryTimeout(3)` executes before `executeUpdate()`. If the driver throws `SQLFeatureNotSupportedException`, the transaction has not written data yet still passes through the rollback branch.
- If the query exceeds the deadline and the driver throws `SQLTimeoutException`, the service **does not retry by default within the same transaction**; it performs rollback and then rethrows the exact original exception.
- Business failure (`0` updated rows) also causes transaction rollback. The `executeUpdate()` return value is the affected row count, not the sole signal determining overall business success.
- If `rollback()` fails, the original cause is preserved and the rollback failure is added via `addSuppressed()`.
- `try-with-resources` closes statement/connection. Connections damaged by timeouts must be handled by the driver/pool per system policy; do not manually reuse a connection with an uncertain state.

In this example, `commit()` can also raise `SQLException`. If communication with the DBMS drops right at commit, **you cannot conclude with certainty whether the transaction committed or rolled back** based solely on the received exception. When retrying write operations, higher layers need result-checking and idempotency mechanisms.

Example caller distinguishing the two error types accurately:

```java
InventoryService inventoryService = new InventoryService(dataSource);

try {
    inventoryService.reserve("BOOK-01", 2);
} catch (SQLTimeoutException timeout) {
    // Record SQLState/vendor code; report that operation did not certainly complete.
    // Verify state before deciding to retry the write operation.
} catch (SQLFeatureNotSupportedException unsupported) {
    // Report configuration/driver does not meet mandatory query timeout.
    // Do not immediately retry the same command on the same environment.
} catch (InventoryService.InsufficientStockException insufficient) {
    // Report insufficient stock or non-existent SKU.
} catch (SQLException other) {
    // Classify other SQL errors by SQLState and business context.
}
```

The calling snippet above assumes `dataSource` is already configured. The example uses PostgreSQL to illustrate schema; actual timeout support and reporting depend on the real JDBC driver and DBMS version.

## 6. Recording Errors for Diagnostics Without Losing the Root Cause

`SQLException` exposes `getSQLState()`, `getErrorCode()`, `getMessage()`, and the `getNextException()` chain. If rollback or resource closing fails after a primary exception, `getSuppressed()` can hold those errors. Record sufficient technical details while avoiding logging passwords, sensitive parameter values, or verbatim SQL containing personal data.

```java
import java.sql.SQLException;

static void reportJdbcFailure(SQLException failure) {
    for (SQLException current = failure;
         current != null;
         current = current.getNextException()) {

        System.err.printf(
            "JDBC error=%s SQLState=%s vendorCode=%d%n",
            current.getClass().getSimpleName(),
            current.getSQLState(),
            current.getErrorCode()
        );
    }

    for (Throwable suppressed : failure.getSuppressed()) {
        System.err.println("Suppressed failure type: "
            + suppressed.getClass().getName());
    }
}
```

Some DBMSs/drivers may report `HYT00` for timeout or `0A000` for unsupported features; PostgreSQL may report `57014` for a canceled statement. **These are diagnostic examples, not a universal code table.** Some server timeout or connection loss cases are thrown as `SQLException` subclasses other than `SQLTimeoutException`. When supporting multiple drivers, combine **exception type, SQLState, vendor code, and the failed call site**.

Do not convert every `SQLException` containing the word "timeout" in its message into `SQLTimeoutException` via string matching. Messages can vary by locale, version, and driver; classification policies should be verified by integration tests.

## 7. Retry: When Can You Retry?

`SQLTimeoutException` is an `SQLTransientException`, yet retry must be based on **operation safety** and **transaction state**:

| Situation | What Can Be Done? | Notes |
| --- | --- | --- |
| Pure read `SELECT` with no side effects | Consider bounded retry after ending the failed transaction and acquiring an appropriate connection. | Avoid infinite loops; set an overall deadline and monitor DB load. |
| `UPDATE`/`INSERT` in transaction where rollback is not certain | Check state on DBMS before retrying the entire business operation. | Prevent duplicate records, double inventory deductions, or repeated payments. |
| `commit()` times out or loses connection | Treat commit outcome as potentially indeterminate; reconcile via business/idempotency key. | Retry only when designed to be safe against repeated execution. |
| Repeated `SQLFeatureNotSupportedException` | Adjust driver/DBMS/configuration or choose a supported alternative API. | Retrying the same API with the same configuration usually will not resolve the issue. |

A proper retry policy needs: **a bounded attempt count**, controlled wait intervals, an overall business deadline, explicit error classification, and a new transaction when needed. For write operations, include a unique business key or idempotency key to check whether the request was already processed. Never automatically call `executeUpdate()` again on the same `PreparedStatement` and same transaction right after a timeout when connection state is unknown.

For `SQLFeatureNotSupportedException`, long-term fixes are usually upgrading or replacing the driver, redesigning the statement, or configuring an equivalent DBMS-supported feature. If choosing a fallback, confirm that the fallback **preserves correctness, security, and resource limits** required by business rules; for example, never drop a timeout on a write SQL statement if timeout is a mandatory requirement.

## 8. Integration Testing on Real Driver and DBMS

Proper testing verifies exception type, SQLState, handling timing, and post-error data state. On PostgreSQL, you can use the following **read-only** test query in a development environment, never against production data:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "SELECT pg_sleep(?)")) {

    statement.setInt(1, 5);
    statement.setQueryTimeout(1);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            // Case where query completes before deadline.
        }
    }
} catch (SQLException failure) {
    reportJdbcFailure(failure);
    // Inspect actual error type instead of assuming it is always SQLTimeoutException.
}
```

`pg_sleep` is a **PostgreSQL-specific function**. If timeout is enforced, the command may raise an exception related to query cancellation; the exact Java class and SQLState must be confirmed for the JDBC driver version in use. Do not design tests that assume waiting exactly 1 second: cancellation and error propagation can take longer.

Scenarios to include in the test suite:

1. **Under the limit:** short query completes, returns a valid `ResultSet`, and is not mistaken for a timeout.
2. **Over the limit:** long-running query; record actual exception type, SQLState, total elapsed time, and statement cancellation behavior.
3. **Unsupported configuration:** test `setQueryTimeout()` on a driver/mock raising `SQLFeatureNotSupportedException`; confirm write SQL **did not execute** if policy mandates timeout.
4. **Timeout after changes:** trigger error in a multi-step transaction; verify rollback occurs and no connection leaks or lingering locks remain.
5. **Failed rollback or connection loss:** simulate via test infrastructure; preserve original error in diagnostics and do not claim transaction definitely canceled.
6. **Across versions:** re-run when upgrading JDBC driver, database, or pool/server configuration, since timeout and API support behavior can change.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Catching every `SQLException` and retrying immediately | Repeats configuration errors and unrecoverable failures. | Distinguish `SQLTimeoutException`, `SQLFeatureNotSupportedException`, and other errors. |
| Believing timeout equals rollback | Transaction may remain open or commit outcome may be unclear. | Call rollback at transaction boundaries and verify state when needed. |
| `setQueryTimeout(0)` when driver lacks support | Loses mandatory bound, easily lets queries hold resources long. | Fail fast or use a verified alternative timeout mechanism. |
| Retrying `INSERT` after connection drop without checking | Can create duplicate records or repeat side effects. | Use idempotency/business key and reconcile state. |
| Assuming SQLState is identical across all drivers | Misses or misclassifies errors. | Record exception class, SQLState, vendor code, and driver. |
| Setting only HTTP timeout at the caller | Backend SQL may still run after request expires. | Configure appropriate limits at JDBC/DB layers as well. |
| Logging all SQL parameters on error | Risks exposing sensitive data. | Log diagnostic metadata and error codes; mask input data. |
| Swallowing `SQLFeatureNotSupportedException` and continuing | Business logic runs without expected safeguard. | Clarify mandatory vs. fallback policy before execution. |

## 10. Key Takeaways

In JDBC, **`SQLTimeoutException`** states that the driver detected a timeout limit was exceeded and attempted to cancel the statement; **`SQLFeatureNotSupportedException`** indicates a requested JDBC feature is not supported by the driver. Configure timeouts before running SQL, classify exceptions along the inheritance tree, manage transactions and rollbacks explicitly, preserve the root error alongside suppressed/chained errors, and retry only when business safety is guaranteed. Assumptions about timeouts, query cancellation, and fallback capability must be verified against the exact **driver, DBMS, and deployment configuration**.
