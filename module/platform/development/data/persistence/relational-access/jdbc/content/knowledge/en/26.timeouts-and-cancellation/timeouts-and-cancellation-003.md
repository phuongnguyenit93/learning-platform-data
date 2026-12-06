# Setting query timeout on a Statement in JDBC

When a Java application accesses a database via **JDBC**, an SQL statement can run longer than expected due to a poor query plan, missing indexes, large data volumes, lock contention, or DBMS overload. Without an appropriate limit, a request can hold processing threads and connections for a long time, increasing latency and exhausting the connection pool.

The **`Statement.setQueryTimeout(int seconds)`** API lets you set a **statement execution time limit in seconds** on a `Statement` object. This API also applies to `PreparedStatement` and `CallableStatement` because they extend `Statement`. However, this is **not a countdown timer for the entire request**, and it does not guarantee that every driver/DBMS will cancel at the exact second.

This lesson belongs to the **Timeouts and Cancellation** chapter of the **JDBC** module and focuses on calling `setQueryTimeout(...)`, checking configuration with `getQueryTimeout()`, catching `SQLTimeoutException`, managing `Connection`, `PreparedStatement`, and `ResultSet` resources, and ending transactions properly when a statement times out.

## 1. What is query timeout?

**Query timeout** sets a limit on how long the JDBC driver waits for a `Statement` to execute. If the limit is exceeded and the driver detects it, the driver attempts to cancel the running statement and reports an error to the application, typically via **`SQLTimeoutException`**.

Example:

```java
try (Connection connection = dataSource.getConnection();
     Statement statement = connection.createStatement()) {

    statement.setQueryTimeout(5); // Unit: seconds.

    try (ResultSet rs =
                 statement.executeQuery("SELECT id, name FROM product")) {
        while (rs.next()) {
            System.out.println(rs.getLong("id")
                    + ": " + rs.getString("name"));
        }
    }
}
```

In this example:

1. `getConnection()` borrows or opens a JDBC connection.
2. `createStatement()` creates a `Statement` bound to that connection.
3. `setQueryTimeout(5)` requests an execution wait limit of about **5 seconds** for commands run on this statement.
4. `executeQuery(...)` executes the SQL. If the driver determines the timeout has been exceeded, the command may be canceled and throw `SQLTimeoutException`.
5. `try-with-resources` closes `ResultSet`, `Statement`, and `Connection` even when an error occurs.

This example uses a plain `Statement` with application-controlled SQL. When SQL has dynamic parameters, use `PreparedStatement` and `?` placeholders instead of concatenating user input into the query string.

### A timeout is not a promise to finish in exactly N seconds

Depending on the driver and DBMS, the timeout mechanism may rely on a client-side timer, server-side timeout, a cancel request over the network, or a combination. Consequences:

- Actual elapsed time before receiving an error can be longer than the configured value due to network latency, cancel-request processing time, or driver limitations.
- Some drivers do not fully support query timeout or cannot cancel a statement in every state.
- A limit on a single SQL execution call does not equate to a limit on the entire sequence of `getConnection()`, reading the full `ResultSet`, processing data in Java, or `commit()`.
- Once a write command has been sent, **a timeout does not prove the operation had no effect**. You must handle the transaction and uncertain-outcome cases.

Therefore, setting a query timeout is a **resource-control measure**, not a substitute for SQL design, request-level time limits, transaction control, or network error handling.

## 2. Three important values of `setQueryTimeout(int seconds)`

| Call | Meaning | Notes |
|---|---|---|
| `statement.setQueryTimeout(5)` | Sets a 5-second limit for statement execution on that statement. | Does not guarantee immediate interruption at the 5th second. |
| `statement.setQueryTimeout(0)` | Imposes no query timeout limit **via this property**. | Does not disable DBMS, network, pool, or application timeouts. |
| `statement.setQueryTimeout(-1)` | Invalid negative value. | JDBC may throw `SQLException`; do not use negative numbers to represent "infinite". |

Under the JDBC contract, the typical default query timeout is **0**, meaning no limit imposed by `Statement`. A `DataSource` or driver may have its own configuration and the DBMS still enforces its own timeout policies; thus **`0` does not mean the SQL statement is guaranteed to run forever**.

You can read back the value the statement reports:

```java
statement.setQueryTimeout(5);

int seconds = statement.getQueryTimeout();
System.out.println("Query timeout (seconds): " + seconds);
```

`getQueryTimeout()` helps inspect the configuration state on the `Statement`. It is **not a test** proving that the driver can actually cancel every kind of SQL within that time. Verify with integration tests on the DBMS/driver in use.

### The unit is seconds, not milliseconds

`setQueryTimeout(3)` means **3 seconds**, not 3 milliseconds. Do not pass a value taken from a milliseconds configuration directly without converting.

```java
int configuredSeconds = 3;
statement.setQueryTimeout(configuredSeconds);
```

If the application's time configuration uses `Duration`:

```java
import java.time.Duration;

Duration timeout = Duration.ofSeconds(3);
long wholeSeconds = timeout.getSeconds();

if (wholeSeconds < 1 || wholeSeconds > Integer.MAX_VALUE) {
    throw new IllegalArgumentException("Timeout is outside supported range");
}
statement.setQueryTimeout((int) wholeSeconds);
```

The conversion above **only accepts positive whole seconds**. If an SLA requires precision of a few hundred milliseconds, do not silently round down to 0 because `0` means **no limit** in this API. Choose an intentional rounding policy and consider server/driver timeout options along with the overall request deadline.

## 3. Query timeout belongs to `Statement`, not the entire Connection

When one `Connection` creates multiple statements:

```java
try (Connection connection = dataSource.getConnection();
     Statement fast = connection.createStatement();
     Statement slow = connection.createStatement()) {

    fast.setQueryTimeout(2);
    slow.setQueryTimeout(15);

    // The two statements have separate query timeout configurations.
}
```

No `Statement.setQueryTimeout` call automatically applies to **all statements on the same connection**, other connections, or all sessions in the pool.

For `PreparedStatement`:

```java
String sql = "SELECT id, name, stock FROM product WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {

    ps.setQueryTimeout(4); // Works because PreparedStatement extends Statement.
    ps.setLong(1, 42L);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            System.out.println(rs.getString("name"));
        }
    }
}
```

For a `CallableStatement` invoking a stored procedure, you can also call `setQueryTimeout(...)` on it, **if the driver supports it**. A stored procedure may execute multiple internal server-side statements; when and how the timeout applies can depend on the DBMS, so test with actual routines.

### Set the timeout before executing

Order to remember:

```text
DataSource.getConnection()
      │
      ▼
Connection.prepareStatement(sql) or createStatement()
      │
      ▼
Statement.setQueryTimeout(seconds)
      │
      ▼
Bind parameters if PreparedStatement
      │
      ▼
executeQuery() / executeUpdate() / execute() / executeBatch()
      │
      ├── Success → process results → commit if needed
      │
      └── Timeout/error → handle exception → rollback if needed
```

Setting the timeout **after** `executeQuery()` has no effect on an execution call that has already finished. Do not mutate the timeout on the same `Statement` concurrently from multiple threads; an in-use statement is not an object to be shared freely across requests.

## 4. Read example: `PreparedStatement`, timeout, and `ResultSet`

Suppose the database has the table:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    stock INTEGER NOT NULL
);
```

Repository pattern using `DataSource`, parameterized SQL, row-count limit, and query timeout:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLTimeoutException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class ProductReader {
    private final DataSource dataSource;

    public ProductReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<String> findProductNames(int minimumStock)
            throws SQLException {

        String sql = "SELECT name FROM product "
                + "WHERE stock >= ? ORDER BY id";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setQueryTimeout(5);
            ps.setMaxRows(100); // Limits the number of rows in the ResultSet.
            ps.setInt(1, minimumStock);

            try (ResultSet rs = ps.executeQuery()) {
                List<String> names = new ArrayList<>();
                while (rs.next()) {
                    names.add(rs.getString("name"));
                }
                return names;
            }
        } catch (SQLTimeoutException timeout) {
            // Timeout error can be classified. Caller decides message/retry.
            throw timeout;
        }
    }
}
```

In this example:

- `ps.setQueryTimeout(5)` sets the SQL execution limit on the statement.
- `ps.setMaxRows(100)` limits the maximum number of rows in `ResultSet`; it is **not a time limit** and does not guarantee that the database processes at most 100 rows in its query plan.
- `ps.setInt(1, minimumStock)` binds input data safely instead of concatenating into SQL.
- `ResultSet` is processed and closed while the statement/connection are still open.
- `SQLTimeoutException` is an exception that can be classified in the service or API layer. Catching and rethrowing in the example illustrates the error type; do not write a `catch` block that only rethrows if no actual handling is needed.

This example is a **read-only** flow, so it does not manually start a multi-step transaction. In a real application, an HTTP request may have an overall deadline and the pool has its own acquisition timeout; those limits **must be coordinated**, rather than merely increasing `setQueryTimeout`.

### Does the timeout on `executeQuery()` include iterating through the entire ResultSet?

**Do not assume so.** The `setQueryTimeout` API applies to the `Statement` execution time waited on by the driver. Whether `ResultSet.next()` continues accessing the network, fetches additional pages, or shares the same timer depends not only on standard JDBC APIs but also on the driver, fetch mode, and how the DBMS streams results.

For example, an SQL statement finishes quickly, but the application reads one million rows and runs CPU processing for several minutes: **a 5-second query timeout must not be treated as a 5-second limit for the entire result-processing phase**.

If you need to bound total request time, add an application-layer deadline and design controlled data reading: pagination, selecting only needed columns, limiting row counts, choosing an appropriate fetch size, and driver-supported task cancellation.

## 5. Timeout on writes: do not skip rollback

If the SQL is `INSERT`, `UPDATE`, or `DELETE`, a timeout may occur after the driver/DBMS has already begun executing the operation. **Do not deduce that data certainly did not change** simply because `executeUpdate()` threw `SQLTimeoutException`.

For business operations requiring atomicity, use a local JDBC transaction:

```sql
UPDATE product
SET stock = stock - ?
WHERE id = ? AND stock >= ?;
```

Service pattern:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLTimeoutException;
import javax.sql.DataSource;

public final class StockReservation {
    private final DataSource dataSource;

    public StockReservation(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean reserve(long productId, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        String sql = "UPDATE product SET stock = stock - ? "
                + "WHERE id = ? AND stock >= ?";

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                int affected;

                try (PreparedStatement ps =
                             connection.prepareStatement(sql)) {
                    ps.setQueryTimeout(3);
                    ps.setInt(1, quantity);
                    ps.setLong(2, productId);
                    ps.setInt(3, quantity);

                    affected = ps.executeUpdate();
                }

                if (affected == 0) {
                    connection.rollback();
                    return false;
                }
                if (affected != 1) {
                    throw new SQLException("Invalid updated row count");
                }

                connection.commit();
                return true;

            } catch (SQLTimeoutException timeout) {
                // Do not commit when the statement has timed out.
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    timeout.addSuppressed(rollbackError);
                }
                throw timeout;

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

Under normal circumstances, the conditional `UPDATE` ensures `stock` is not reduced below zero for a found row, depending on DBMS transaction semantics; `executeUpdate()` returning `0` means the row does not exist or stock is insufficient, so the example rolls back and returns `false`.

When `SQLTimeoutException` occurs:

1. The application **does not call commit**.
2. The application attempts `rollback()` to ask the DBMS to undo **uncommitted** changes on the connection.
3. If rollback also fails, the rollback error is attached to the original exception via `addSuppressed(...)`.
4. The caller still receives the error; a timeout must not be interpreted as an "out of stock" business result.

**Important limitation:** `rollback()` can fail due to a broken connection or a transaction no longer in a normal state. If `commit()` was sent and then failed due to a lost response, the commit outcome may be **uncertain**; a subsequent rollback cannot undo an already-completed commit. Operations that may be resent require **idempotency**, a unique request identifier, or data reconciliation before retrying.

### Avoid automatically retrying every timeout

`SQLTimeoutException` is categorized under transient errors in the JDBC exception hierarchy, but that **does not mean every operation is safe to retry**:

- For a read-only `SELECT`, bounded retries may be appropriate if the system still has time budget and acceptable latency.
- For an `UPDATE` inside a transaction that was successfully rolled back, retrying **the entire business operation** may be considered depending on error/DBMS policy.
- For an auto-commit `INSERT` or an operation that also sent calls outside the DB, the effect's state may be unknown. Do not retry blindly.
- If timeouts are caused by high load or missing indexes, consecutive retries can overload the DBMS further.

Always cap retry attempts, apply controlled backoff, and respect the request's remaining deadline.

## 6. Distinguishing query timeout from other timeouts

A system often has multiple timers operating at different layers:

| Timeout type | Scope | Common API / mechanism | What does it NOT guarantee? |
|---|---|---|---|
| **Query timeout** | Statement execution time via `Statement` | `Statement.setQueryTimeout(int seconds)` | Does not bound the whole request or connection borrow time. |
| **Login timeout** | DB connection/login setup | `DataSource.setLoginTimeout(int seconds)` or driver config | Does not bound SQL execution time. |
| **Pool acquisition timeout** | Waiting for the pool to give a `Connection` | Pool config, parameter name varies by library | Does not control how long the DBMS executes SQL. |
| **Network timeout** | Wait time for JDBC network operations per driver support | `Connection.setNetworkTimeout(Executor, milliseconds)` | Not pure SQL execution time or a safe business cancellation mechanism. |
| **Lock timeout** | Time a transaction waits for a lock in the DBMS | Session/SQL/DBMS configuration | Does not replace query timeout for all causes of slowness. |
| **Transaction timeout** | Total transaction limit managed by environment/framework | Transaction manager or DBMS, platform-dependent | Not a single setting present on every `java.sql.Connection`. |
| **Request deadline** | Maximum duration of a task at the API/service layer | Application timeout mechanism | Does not automatically ensure running JDBC statements stopped unless cancellation is integrated. |

### An SQL statement can be constrained by multiple layers

Suppose:

- An HTTP request has a 10-second deadline.
- Borrowing a connection from the pool takes 3 seconds.
- Query timeout is set to 8 seconds.

If `executeQuery()` only starts after borrowing the connection, the request's overall remaining time budget is about 7 seconds, **not 8 seconds**. Setting a query timeout larger than the remaining time can allow JDBC to keep running after the HTTP layer has passed its deadline if there is no coordination.

Good design passes or computes a **deadline** in the service layer and configures sub-step limits from the remaining budget, accounting for second-level rounding and timeouts with different resolutions. Avoid using `setQueryTimeout(0)` as the result of rounding down a sub-second budget.

### Query timeout differs from network timeout

`Connection.setNetworkTimeout(...)` takes a timeout in **milliseconds**, whereas `Statement.setQueryTimeout(...)` takes **seconds**. When a network timeout occurs, the driver may mark the connection unusable; the impact on transactions and connection reuse depends on the driver/DBMS.

Do not increase network timeout to "fix" query timeout, or vice versa. If SQL is waiting on locks for a long time, a server-side lock timeout can give clearer diagnostic information. If the network fails, query timeout alone may not be enough to rescue an operation stuck at the socket layer in every driver.

## 7. Manual cancellation with `Statement.cancel()`

`setQueryTimeout(...)` is a time-based limit; `Statement.cancel()` lets the application **request cancellation of a currently executing statement** when supported by the driver and DBMS.

For example, a user clicks "Cancel report" in the UI. The coordinator layer can call `cancel()` on the specific running statement:

```java
// Illustrates the mechanism, not a standalone runnable example:
Statement runningStatement = ...;

// On the cancellation-coordinating thread, only while the statement is valid:
runningStatement.cancel();
```

JDBC allows calling `cancel()` from one thread to cancel a statement executing on another thread if supported by the DBMS/driver. However, **sharing a statement across threads for other SQL operations** is unsafe and must not be done. You must manage lifecycle, avoid races between `cancel()` and `close()`, and handle exceptions from the executing thread.

Limitations to remember:

1. `cancel()` is a **cancellation request**, not a promise that the DBMS stopped immediately.
2. The returned error may be an `SQLException` or a driver-specific subclass/SQLState; it does not have to match an automatic query-timeout error.
3. For write statements, cancellation is not equivalent to `rollback()` or `commit()`.
4. When canceling inside an active transaction, the transaction owner must still decide on rollback/closing the connection according to actual state.
5. Some drivers do not support cancel or cannot intervene at every execution phase; verify on the target deployment system.

Do not try to "cancel" by simply calling `Thread.interrupt()` and assuming the SQL stopped. Java thread interruption is not a guaranteed mechanism to cancel SQL statements on the DBMS. Similarly, closing a connection from another thread while SQL is running can cause state hazards and must follow driver/pool contracts.

### When to use timeout vs cancel?

| Scenario | Appropriate mechanism |
|---|---|
| All report queries must have a default execution limit | Set `setQueryTimeout(...)` on the statement used for reports. |
| User explicitly clicks "Cancel" on a running task | Request `Statement.cancel()` through a controlled coordinator, if supported by driver. |
| Total API/service quota must finish before a deadline | Application-layer deadline + per-step timeouts + cancellation mechanism. |
| Query waiting too long for locks | Diagnose lock waits, tune SQL/transactions, and use DBMS lock timeout when appropriate. |
| Network loss during `commit()` | Reconciliation/idempotency mechanisms; neither query timeout nor cancel determines commit outcome. |

## 8. Batches, stored procedures, and multiple results: test per driver

`PreparedStatement`, `CallableStatement`, and `Statement` all share the `Statement` interface for query timeout. However, do not assume all execution modes count time in the exact same way.

### `executeBatch()`

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "UPDATE product SET stock = stock + ? WHERE id = ?")) {

    ps.setQueryTimeout(10);

    ps.setInt(1, 3);
    ps.setLong(2, 101L);
    ps.addBatch();

    ps.setInt(1, 1);
    ps.setLong(2, 102L);
    ps.addBatch();

    int[] results = ps.executeBatch();
    // Inspect update counts and transaction per business requirements.
}
```

This snippet illustrates the API, using auto-commit per the connection's configuration. When "either the entire batch succeeds or the entire batch fails" is required, you must use a transaction with explicit `setAutoCommit(false)`, `commit()`, and `rollback()`.

**With batches**, the driver may process individual commands or use a dedicated batch protocol; query timeout may apply to the whole call or to individual operations internally depending on implementation. If a command fails, `BatchUpdateException.getUpdateCounts()` can provide information about what ran. Do not assume a timeout means "no rows were modified", especially if auto-commit is enabled.

### `CallableStatement`

```java
try (Connection connection = dataSource.getConnection();
     CallableStatement call =
             connection.prepareCall("{call generate_report(?)}")) {

    call.setQueryTimeout(15);
    call.setLong(1, 42L);
    call.execute();
}
```

A stored procedure can execute many internal SQL commands or return multiple `ResultSet`s. Different drivers and DBMSs execute and cancel them differently; test with actual routines, call permissions, and representative data. Query timeout is not a guarantee that "each SQL statement inside the procedure is limited to 15 seconds".

## 9. Time sizing and performance: choose timeouts based on data

A fixed number like 3 or 5 seconds is only an **educational example**, not a universal recommendation for every workload.

When determining query timeouts, consider:

- **Workload classification:** primary-key lookups, multi-table reports, write batches, and long stored procedures have different requirements.
- **Latency distribution:** p50/p95/p99 query latencies under realistic load, not just averages.
- **Network latency and DBMS load:** overly short timeouts can trigger false failures when the system is under load yet still able to recover.
- **Lock waiting:** a query slowed because another transaction holds a lock requires investigating transactions/locking, not simply raising the timeout.
- **Overall SLA:** remaining request time after authentication, connection borrowing, result processing, and external calls.
- **Retry cost:** overly short query timeouts combined with aggressive retries can slow the system down even further.
- **Pool resources:** long-running SQL holds connections and increases wait times for other requests.

For example, business categories may choose **different** policies:

| Workload | How to think about time limits |
|---|---|
| Product lookup for fast HTTP response | Set a limit aligned with the request SLA, after measuring actual latency. |
| Interactive multi-table report | May allow longer duration, combined with row limits and UI cancel capability. |
| Background batch job | Consider transactions, batch chunking, and recovery to decide per-command/chunk timeout. |
| Balance/inventory updates | Timeouts must go alongside rollback, idempotency, and conflict handling, not just "retry when expired". |

### Observing SQL timeouts

When logging, collect:

- Statement type or controlled query name; do **not** log sensitive data.
- Configured timeout and actual elapsed time.
- `SQLState`, DBMS error code (`SQLException.getErrorCode()`), driver/DBMS name when needed for investigation.
- Whether the transaction was rolled back or the outcome remains unknown.
- Connection borrow time, SQL execution time, lock wait time (if provided by the DBMS).
- Timeout error rate, p95/p99 latency, and connection pool utilization.

In systems using JDBC via a framework, check whether the framework sets its own query timeout, transaction timeout, or overrides values before execution. Do not assume that configuring a value in one service applies to every newly created `Statement`.

## 10. Common mistakes when setting query timeout

| Mistake | Consequence | Correct practice |
|---|---|---|
| Using `setQueryTimeout(5000)` thinking the unit is milliseconds | Sets 5,000 seconds instead of 5 seconds. | Pass `5` for 5 seconds; state configuration units clearly. |
| Using `setQueryTimeout(0)` to request immediate cancellation | `0` means unlimited for the query timeout property. | Use an appropriate positive limit, or cancel/deadline mechanisms to stop. |
| Not setting timeout on the specific statement running SQL | Another statement does not inherit the previous statement's configuration. | Configure each `Statement/PreparedStatement/CallableStatement` upon creation. |
| Configuring only login timeout and assuming SQL is bounded | Connection may be created quickly while queries still run long. | Use `setQueryTimeout(...)` for SQL execution time. |
| Assuming query timeout covers pool wait or the entire request | Request may expire before or after the SQL call. | Coordinate pool acquisition timeout, request deadline, and query timeout. |
| Assuming millisecond-exact timeout enforcement | JDBC API takes seconds and cancel behavior depends on driver/DBMS. | Measure actual timings and keep buffer budget. |
| Catching `SQLTimeoutException` and treating it as "no records found" | Timeout is an execution failure, not a 0-row query result. | Return an appropriate error status and read results only when the query succeeds. |
| `UPDATE` times out yet code still calls `commit()` | Risks committing an unverified state. | Stop the success path and attempt to roll back the uncommitted transaction. |
| Calling `rollback()` and assuming undo succeeded even on a broken connection | Rollback may fail to execute. | Check rollback errors, mark outcome uncertain, and reconcile. |
| Retrying every timeout immediately | Increases DB load and can cause duplicate side effects. | Bound retries, use backoff, idempotency, and business-specific policy. |
| Using `Thread.interrupt()` as a guarantee of canceling SQL | Driver may still be executing on the DBMS. | Use `Statement.cancel()` when supported and manage lifecycle carefully. |
| Tuning only timeouts instead of SQL | Queries remain slow due to missing indexes, locks, or bad plans. | Analyze execution plans, indexes, queries, and transactions. |
| Ignoring `SQLException` that is not `SQLTimeoutException` | Some drivers report timeouts via SQLState/vendor codes. | Record full SQL exception details and verify on the specific driver. |

## 11. Verifying on a real DBMS and driver

Only create slow-query or lock-wait experiments in a **test database**, never in production or on a shared DB.

### Exercise 1 — Inspect Statement configuration

1. Create a `Statement` from a `Connection`.
2. Print `getQueryTimeout()` before configuring it.
3. Call `setQueryTimeout(2)`, then read it back via `getQueryTimeout()`.
4. Call `setQueryTimeout(0)`, then read it back again.
5. Try a negative number in a test environment and observe `SQLException`.

The goal is to understand the API and the **seconds** unit, not to use `0` as an immediate timeout.

### Exercise 2 — Distinguish fast vs slow queries

Run a fast `SELECT` with `setQueryTimeout(1)`, then run an SQL statement deliberately designed to be slower than the limit using the syntax of the DBMS in use. Record start time, exception time, exception class, `SQLState`, and how closely the configured seconds match actual elapsed time.

There is no single standard "sleep N seconds" function across all DBMSs; `SLEEP`, `pg_sleep`, `WAITFOR`, or equivalents are **DBMS-specific**. Use official syntax and respect the test environment's resource limits.

### Exercise 3 — Timeout caused by lock waiting

1. Open connection A, start a transaction, and update a test row without committing.
2. On connection B, set a short query timeout and try updating the same row.
3. Observe whether B waits and throws `SQLTimeoutException` or a DBMS-specific timeout/lock error.
4. End A with `rollback()` or `commit()`, and verify the state of both transactions.

If the DBMS has a separate lock timeout, compare its effect with query timeout; do not treat them as a single API.

### Exercise 4 — ResultSet reading time

Run a `SELECT` returning many rows in a test environment, set a short query timeout, and intentionally slow down Java processing between `rs.next()` calls. Record total `ResultSet` consumption time and observe whether the driver continues counting query timeout during the fetch phase. Do not generalize results from one driver to all others.

### Exercise 5 — Write transaction timeout

Use `StockReservation.reserve(...)` and create a situation where the statement times out due to lock waiting. Verify that the `catch` block attempts rollback and does not commit; then open a new read transaction to reconcile stock quantity. Repeat with a simulated rollback failure at the test layer to see why suppressed errors must be preserved.

### Exercise 6 — Query timeout vs pool acquisition timeout

Hold all connections in a small test pool for a short, controlled duration, then have another request call `getConnection()`. Observe how a request can time out **before creating a Statement**. Contrast this with borrowing successfully and then hitting SQL query timeout. Log the two durations separately.

### Exercise 7 — Cancel feature

In a test environment, have one thread execute a sufficiently long-running SQL statement. A coordinator thread calls `statement.cancel()` on **that exact running statement**; inspect the outcome, statement lifecycle, and connection lifecycle. Do not share the statement for other SQL operations and do not treat cancel as an automatic rollback guarantee.

## 12. Self-check questions

**1. Does `Statement.setQueryTimeout(5)` take seconds or milliseconds?**

It takes **seconds**. The value `5` indicates an execution limit of roughly 5 seconds according to driver support.

**2. Does `setQueryTimeout(0)` mean the SQL must finish immediately?**

No. `0` means no limit is imposed via the query timeout property; timeouts at other layers may still apply.

**3. Does `setQueryTimeout` on Statement A apply to PreparedStatement B?**

Not automatically. The setting belongs to each `Statement` instance (including subclasses); it must be set on the specific statement executing the SQL.

**4. If `executeQuery()` throws `SQLTimeoutException`, can you return an empty list as a normal result?**

No. An empty list means the query completed successfully and returned 0 rows; a timeout is an execution error indicating the query did not finish normally.

**5. Does query timeout always bound `ResultSet.next()`, connection pool waiting, and `commit()`?**

There is no universal guarantee. Query timeout primarily targets `Statement` execution; other stages require their own mechanisms and must be verified with the driver.

**6. If `executeUpdate()` times out while auto-commit is off, what should the application do?**

Do not follow the success commit path; attempt to roll back the unconfirmed transaction, preserve full error details, and verify outcomes when in doubt.

**7. Can `Statement.cancel()` be replaced with `Thread.interrupt()` to reliably interrupt SQL?**

No. Interrupting a Java thread does not mean the DBMS canceled the statement; use JDBC/driver-supported cancellation and manage lifecycle carefully.

**8. Can the same query timeout be used for fast lookups, complex reports, and write batches?**

Possible, but usually suboptimal. Policies should be chosen based on workload, real latency, overall deadline, and retry safety.

## 13. Application checklist

- Did you confirm the **unit is seconds** and treat `0` as unlimited on `Statement`, not immediate timeout?
- Is `setQueryTimeout(...)` called **before execute** on the exact `Statement/PreparedStatement/CallableStatement` being used?
- Did you check `getQueryTimeout()`, driver support, and actual timeout behavior on the target DBMS?
- Did you distinguish query timeout from login timeout, pool borrow time, network timeout, lock timeout, transaction timeout, and request deadline?
- Are `ResultSet`, `Statement`, and `Connection` closed even when SQL times out, using `try-with-resources`?
- For DML, does the transaction end explicitly via `commit/rollback`, without treating a timeout as proof that no changes were applied?
- Are `SQLState`, vendor error code, and rollback errors preserved as suppressed exceptions when needed for diagnosis?
- If retries are supported, do they include backoff, an attempt cap, remaining deadline checks, and **idempotency** for operations with side effects?
- Is there a plan to invoke `Statement.cancel()` from a controlled coordinator when a user actively cancels?
- Is query timeout paired with SQL optimization, indexes, fetch size/row limits, and overall time limits, rather than used as the sole solution?

**Key takeaway:** `Statement.setQueryTimeout(int seconds)` sets an **execution time limit on a statement in seconds**; `getQueryTimeout()` reports the statement's configured value. When the driver detects expiration, it may cancel the SQL and throw `SQLTimeoutException`, though timing and cancellation behavior depend on the driver and DBMS. The application must still manage `Connection`, `ResultSet`, transactions, retries, and other timeouts independently. Setting query timeout properly helps control the risk of long-running queries, but does not replace efficient SQL or safe transaction design.
