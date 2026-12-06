# Checking `isClosed` and `isValid` for Their Intended Purpose in JDBC

## 1. Why Distinguish Between the Two Checks?

In the **Connection Management** chapter, a common question is: before running SQL, how do you know if a `Connection` is still usable? JDBC (**Java Database Connectivity**) is the API for Java to access relational databases; the `java.sql.Connection` interface has two related methods that answer **two different questions**:

- **`isClosed()`:** Is this `Connection` object currently in a *closed* state according to JDBC?
- **`isValid(timeout)`:** According to the JDBC driver's check, is this connection still **valid and usable** at the moment of inspection?

A connection can be **unclosed on the Java side** yet unable to communicate with the database because the network dropped, the server restarted, or the connection session expired. In that case, `isClosed()` may still return `false`. Conversely, `isValid(2)` asks the driver to perform an actual verification check, rather than just looking at local closed state.

| Criterion | `Connection.isClosed()` | `Connection.isValid(int timeout)` |
| --- | --- | --- |
| Core question | Has the JDBC object been closed? | Is the connection currently usable? |
| Return value | `true` when closed; `false` when not determined to be closed | `true` when valid; `false` when closed or invalid |
| Requires verifying with DBMS? | **No**; not designed to check network connectivity | **Checks validity** using a driver-implemented mechanism |
| Has timeout parameter? | No | Yes: `timeout` in **seconds** |
| When appropriate | Checking lifecycle, identifying closed handles, aiding diagnostics | Health checks, on-demand checks, pool connection validation |
| Guarantees the next SQL statement will succeed? | No | **No**: the connection can break right after the check |

**Foundational rule:** `!connection.isClosed()` does not mean `connection.isValid(2)`. And `connection.isValid(2) == true` still does not guarantee that every subsequent SQL operation will succeed.

## 2. Understanding `isClosed()`: Connection Lifecycle State

Method signature:

~~~java
boolean closed = connection.isClosed(); // throws SQLException
~~~

When calling `Connection.close()`, the application signals it has finished using the connection. With direct connections, this typically releases the underlying session or connection resources. With connections managed by a **connection pool**, `close()` usually closes only the *logical handle* and returns the physical connection to the pool for reuse.

~~~java
Connection connection = dataSource.getConnection();
try {
    System.out.println(connection.isClosed()); // Usually false.
    // Use connection.
} finally {
    connection.close();
}

System.out.println(connection.isClosed()); // true after close succeeds.
~~~

This example assumes `close()` succeeds. Do not continue using a closed `Connection` object to run SQL, even if the database and physical connection inside the pool are still active.

Under the JDBC contract, `isClosed()` reports `true` when the connection has been closed or when certain fatal errors cause the connection to be considered closed. However, **it does not actively verify network/DBMS status**. For example:

~~~text
Time T1: Java acquires Connection -> isClosed() = false.
Time T2: DBMS restarts or network link drops.
Time T3: Java has not executed more SQL yet; driver has not detected the failure.
         isClosed() may still = false.
Time T4: Next SQL statement raises SQLException.
~~~

This is why you cannot write:

~~~java
// Check is insufficient to conclude DBMS is still reachable.
if (!connection.isClosed()) {
    // There is no guarantee the statement below will succeed.
    // preparedStatement.executeQuery();
}
~~~

`isClosed()` can be helpful after an error to see whether the handle was closed by the driver, but it should not be used as proof that the connection is still healthy.

## 3. Understanding `isValid(timeout)`: Checking Usability

JDBC 4.0 added:

~~~java
boolean valid = connection.isValid(2); // Up to 2 seconds allowed for the check.
~~~

`isValid()` asks the driver to actively verify connection usability using a test query or another mechanism supported by the driver/DBMS. Under the API contract:

- Returns `true` if the connection is not closed and is still valid.
- Returns `false` if the connection is closed or no longer valid.
- May throw `SQLException`, such as when the `timeout` parameter is negative.
- Some older drivers or incomplete implementations may not support the feature and report a related error.

### Timeout Is in Seconds, Not Milliseconds

| Call | Meaning |
| --- | --- |
| `connection.isValid(2)` | Requests the driver to limit the verification check to **2 seconds**. |
| `connection.isValid(5)` | Desired limit is **5 seconds**. |
| `connection.isValid(0)` | Sets no timeout limit on the verification check via this parameter. |
| `connection.isValid(-1)` | Invalid; may lead to `SQLException`. |

For standard drivers, timeout is interpreted in seconds; exact enforcement during network issues still depends on the driver and cancellation mechanisms. **`isValid(2)` is not a time limit for the entire `dataSource.getConnection()` call, application query, or whole HTTP request.**

Example:

~~~java
import java.sql.Connection;
import java.sql.SQLException;

public final class ConnectionChecks {
    private ConnectionChecks() {}

    public static boolean isUsableNow(Connection connection)
            throws SQLException {
        if (connection == null) {
            return false;
        }
        // isValid() checks closed connections itself;
        // calling isClosed() beforehand is not required.
        return connection.isValid(2);
    }
}
~~~

`isValid()` provides status at **a point in time**; it does not keep the connection alive. Even after returning `true`, a network loss can still happen before the next `executeQuery()`. Therefore, the only way to know an operation succeeded is to **execute that operation and inspect its result/handle errors**.

### Checks Can Have Cost

Depending on the driver, `isValid()` may cause an extra network round-trip or run a validation query. It is not a free local flag read. If the driver validates using SQL, the validation may execute in the current transaction context. Avoid inserting `isValid()` between multiple statements in a transaction just to "ensure" status, as it adds overhead without eliminating the risk of subsequent connection failure.

## 4. Choosing the Right Method per Scenario

| Scenario | Appropriate Approach |
| --- | --- |
| Want to know if a handle has already been `close()`d | `isClosed()`. |
| Need to check if the DB is reachable from the application | Acquire a connection and call `isValid(timeout)` or use the pool's health check mechanism. |
| Just borrowed a connection from a healthy pool to run a query | **Use the connection directly**; the pool usually manages validation and reuse already. |
| Just encountered `SQLException` while executing SQL | Handle exception, rollback if needed, close/return or evict broken connection per pool policy; do not assume `isClosed() == false` means you can continue. |
| Want to know if a transaction committed successfully | Inspect `commit()` outcome and business reconciliation mechanisms when outcome is uncertain; neither method proves commit. |
| Want to know if a running query is taking too long | Configure query timeout/appropriate cancellation mechanism; `isValid(timeout)` does not monitor that query. |

A decision flowchart:

~~~mermaid
flowchart TD
    A["What needs to be checked?"] --> B{"Is the JDBC object closed?"}
    B -->|Yes| C["isClosed()"]
    B -->|No| D{"Need to verify connection right now?"}
    D -->|Yes| E["isValid(timeout) or pool health check"]
    D -->|No, need to run SQL| F["Execute SQL and handle SQLException"]
    E --> F
    F --> G["Close/return connection when done"]
~~~

## 5. Example: Normal Connection Usage Without Redundant Checks

In Java applications using `DataSource`, the common flow is **acquire connection → execute SQL → read results → close connection**. `isClosed` or `isValid` usually does not need to be called before every SQL statement.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ProductReader {
    private final DataSource dataSource;

    public ProductReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String findName(long id) throws SQLException {
        String sql = "SELECT name FROM product WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString("name") : null;
            }
        }
    }
}
~~~

In this example, resources are automatically released in the order `ResultSet` → `PreparedStatement` → `Connection`. If the connection drops or SQL fails, JDBC throws `SQLException`; the calling layer decides how to handle and report it. Adding `if (!connection.isClosed())` before `prepareStatement` does not make the flow safer. Adding `isValid(2)` before every query can increase network cost without guaranteeing the next query will succeed.

When using a pool, the pooling software typically validates connections on borrow/return or on a configured schedule. The application should rely on that built-in mechanism and monitor timeouts/errors, rather than layering duplicate manual checks.

## 6. Example: Writing a Health Check When Verification Is Truly Needed

A health check answers a narrow question: "Can the application currently acquire a `Connection` and verify it can communicate with the database?" This is a legitimate operational need, but **should not run on every business request**.

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class DatabaseHealth {
    private final DataSource dataSource;

    public DatabaseHealth(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean isDatabaseReachable() {
        try (Connection connection = dataSource.getConnection()) {
            // Perform timed verification and return connection to pool.
            return connection.isValid(2);
        } catch (SQLException error) {
            // In a real app, log/emit metrics on the cause in the appropriate place.
            return false;
        }
    }
}
~~~

Characteristics of this code:

1. **Acquires a real connection** instead of merely asking the state of a `close()`d object.
2. Uses `isValid(2)` to request a connection usability check.
3. Uses `try-with-resources` to return the connection to the pool immediately afterward.
4. Translates `SQLException` into `false` **strictly at the health check boundary**, because this interface intentionally returns healthy/unhealthy status. In read/write business operations, never silently convert SQL errors into a fake success value.

A health check does not prove every connection in the pool is good, nor does it guarantee a subsequent transaction or query will succeed. If the pool is waiting to allocate a connection, the wait time inside `getConnection()` still depends on pool configuration; the 2-second limit in `isValid(2)` does not cover that entire wait time. For production operations, tune check frequency, acquisition timeout, and alert thresholds to avoid overloading the DBMS during outages.

## 7. Failure Illustration: `isClosed() == false` Yet SQL Still Fails

Suppose the application borrows a `Connection` and holds it for a long time:

~~~text
T0: connection = dataSource.getConnection()
    connection.isClosed() -> false

T1: Network link between application and DB drops.
    Java connection object has not been close()d yet.

T2: connection.isClosed() -> may still be false
    because the driver has not detected the lost connection.

T3: connection.isValid(2) -> typically false or raises corresponding error
    when driver detects it cannot verify the connection.

T4: Executing SQL -> may throw SQLException.
~~~

Do not treat this as a fixed outcome sequence across all drivers. Some drivers detect failures early and report `isClosed() == true`; some systems have long network timeouts so detection is not instantaneous. The takeaway is that **the two methods have different contracts**, and their results are affected by failure-detection timing.

### Does `isValid()` Replace `SQLException` Handling?

No. Consider this snippet:

~~~java
if (connection.isValid(2)) {
    // Between these two lines, network can still drop, DB can restart, or session can expire.
    preparedStatement.executeUpdate();
}
~~~

Even when `isValid(2)` returns `true`, `executeUpdate()` can still fail. That is the **time-of-check to time-of-use** gap. No status check makes a connection "immune" to failures occurring after the check.

## 8. What About Inside a Transaction?

In JDBC, statements created from the same `Connection` can participate in a single transaction if `autoCommit=false`. If `SQLException` occurs mid-transaction, do not simply call `isClosed()` and continue working just because the driver returns `false`. The transaction may already be in an errored or invalid state, depending on the DBMS.

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // Execute UPDATEs using statements created from connection.
        // May throw SQLException.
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
~~~

This is conceptual code illustrating the error and rollback flow. In applications using a pool, also manage restoring connection state after the transaction **has finished successfully** and handling broken connections per pool policy. Specifically, do not blindly re-enable `autoCommit=true` after a failed rollback, because changing that mode can implicitly commit an open transaction on some connections.

**`isValid()` also does not determine the outcome of a failed `commit()`.** For instance, losing connectivity right as `commit()` is sent can leave the application unsure whether the DBMS committed or not. Afterward, `isClosed()` or `isValid()` cannot replace outcome reconciliation, idempotency, or business-state checks before retrying.

## 9. Connection Pool: Handle State vs. Physical Connection

In a system with a connection pool, distinguish:

~~~mermaid
flowchart LR
    A["Java Code"] -->|"dataSource.getConnection()"| B["Logical Connection Handle"]
    B --> C["Physical Connection managed by pool"]
    C --> D[("Database")]
    A -->|"handle.close()"| E["Return handle to pool"]
    E --> C
~~~

When calling `connection.close()` on a borrowed handle, `connection.isClosed()` normally returns `true` for **that handle**. Meanwhile, the pool may keep the underlying physical connection to serve another borrow request. Therefore:

- Do not save a `close()`d handle for reuse.
- Do not conclude the database is "dead" merely because one handle is closed.
- Do not try calling `isValid()` on a closed handle to inspect connections sitting in the pool; it does not represent the entire pool's state.
- Prefer configuring validation, maximum lifetime, idle timeout, and connection acquisition timeout using the pool's supported options.

If the application uses a pool, `isValid()` may be called internally by the pool during connection validation, though details depend on the library. Business code does not need to write its own "ping" loop before every query when the pool already handles this duty.

## 10. Common Mistakes and Fixes

| Misuse or Wrong Assumption | Problem | Resolution |
| --- | --- | --- |
| `if (!connection.isClosed())` before every SQL statement | Cannot reliably detect network drops or DB restarts | Execute SQL, handle `SQLException`; use `isValid()` only when verification is needed. |
| `isValid(0)` in a health check needing fast response | Value `0` sets no timeout limit on the check | Choose a positive timeout, and configure pool/network timeouts if needed. |
| `isValid(2000)` thinking the unit is milliseconds | Parameter is actually in **seconds** | Use `isValid(2)` if you want a 2-second limit. |
| Calling `isValid()` on every request | Can add expensive round-trip checks | Rely on pool validation; call only with a specific reason. |
| `isClosed()==false` so rollback is guaranteed to work | Transaction may already be aborted or network lost | Attempt rollback when appropriate, preserve rollback errors, and handle indeterminate connections. |
| Health check returned `true` so transaction is guaranteed to commit | Connection status can change after the check | Still handle errors at each step and on commit outcome. |
| Closing a connection then calling `isValid()` to verify the DB | Querying the state of an already-closed handle | Borrow a new handle or use the pool's health check. |
| Checking connection in an infinite retry loop | Easily saturates the pool and overloads DBMS during outages | Set retry caps, backoff, timeouts, and appropriate recovery policies. |
| Catching `SQLException` and ignoring it because `isClosed()==false` | Loses original error and risks continuing on a broken transaction | Preserve the exception and rollback/close the connection appropriately. |

For older drivers that do not support `isValid()`, use a validation strategy matching the driver documentation or the pool's validation query/health check mechanism. Do not assume a single `SELECT 1` query works on **every** DBMS; both syntax and timeout setup can differ.

## 11. Practice Exercises and Self-Check Questions

### Exercise 1 — Observing Connection Closure

Acquire a connection from `DataSource`, call `isClosed()`, then call `close()` and check `isClosed()` again. If using a pool, continue borrowing a new connection and observe: closing **the old handle** does not mean the entire pool stops working.

### Exercise 2 — Writing a Health Check

Write a `boolean isDatabaseReachable()` method using `try-with-resources`, `getConnection()`, `isValid(2)`, and `SQLException` handling. Observe the behavior with invalid credentials or an unreachable DBMS. Remember that the `isValid` timeout and the connection acquisition wait timeout can be two separate limits.

### Exercise 3 — Scenario Analysis

**Scenario A:** `isClosed()` returns `false`, then `executeQuery()` throws `SQLException` due to network loss. Do the two results contradict each other?

**Answer:** No. `isClosed()` checks the closed state of the JDBC object; it does not prove the connection can still exchange data with the DBMS.

**Scenario B:** `isValid(2)` returns `true`, and a few milliseconds later `executeUpdate()` fails. Can SQL error handling be omitted because a check was done?

**Answer:** No. `isValid` only verifies at the moment of the call; the application must still handle errors during SQL execution.

**Scenario C:** `connection.close()` is called on a handle from a pool. `connection.isClosed()` returns `true`, yet the next request successfully borrows a connection from the same pool. Is this valid?

**Answer:** Yes. Calling `close()` on a pooled handle usually returns the physical connection to the pool; the state of the old handle does not reflect the whole pool.

## 12. Key Takeaways

In JDBC, **`isClosed()` answers a lifecycle question: has the handle been closed; `isValid(timeout)` answers a verification question: is the connection still valid at the time of inspection**. Neither replaces executing SQL, managing transactions, or handling `SQLException`. For normal business flows, borrow a connection from `DataSource`, use it within a short scope, and release it with `try-with-resources`; reserve `isValid` for health checks and validation mechanisms that genuinely require it.
