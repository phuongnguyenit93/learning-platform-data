# Distinguishing connection, pool borrow, query, and network timeouts

In **JDBC (Java Database Connectivity)**, a call to the database can be slow for several different reasons: failing to obtain a connection from the pool, failing to establish a physical connection, an SQL statement running too long, or the driver waiting for data to be returned over the network. Each cause requires its **own timeout type**. Setting `Statement.setQueryTimeout(5)` does not mean that the entire HTTP request or `DataSource.getConnection()` will finish in exactly five seconds.

This lesson belongs to the **Timeouts and Cancellation** chapter and focuses on four mechanisms that are often confused: **connection timeout**, **pool borrow timeout**, **query execution timeout**, and **network timeout**. After reading it, you will know which timeout affects which stage, the commonly used APIs or configurations, how to handle timeouts when they occur, and the limitations of query cancellation.

## 1. What stages does a JDBC request go through?

Suppose an API needs to retrieve a list of orders using JDBC:

~~~text
HTTP request
  │
  ├─ A. dataSource.getConnection()
  │     ├─ Wait to borrow a Connection from the pool (if using a pool)
  │     └─ May have to create a physical connection / log in to the DB
  │
  ├─ B. connection.prepareStatement(sql)
  │
  ├─ C. statement.executeQuery()
  │     └─ DB plans, waits for locks, executes, and returns results
  │
  ├─ D. resultSet.next() / getXxx()
  │     └─ May have to receive more data over the network
  │
  └─ E. Close ResultSet → Statement → Connection
~~~

The stages are **not necessarily completely independent**. For example, the pool may create a physical connection right while the application is waiting on `getConnection()`. In addition, the driver may fetch all results in `executeQuery()` or continue fetching in batches during `ResultSet.next()`. Therefore, one timeout usually limits only **one type of wait/operation**, and does not automatically become a shared clock for all stages.

## 2. Comparison table of the four timeouts

| Timeout type | Primary stage | Common mechanism | Usual unit | When expired |
| --- | --- | --- | --- | --- |
| **Connection / login** | Opening a physical connection, authenticating, or handshaking with the DB | `DataSource.setLoginTimeout(...)`; `DriverManager.setLoginTimeout(...)`; driver properties such as `connectTimeout` | Seconds for JDBC login timeout; driver-dependent for socket/connect | Opening the connection fails |
| **Pool borrow** | Waiting for the pool to provide a usable `Connection` | Pool-specific configuration, e.g., HikariCP `connectionTimeout` | Usually milliseconds; depends on the pool | `getConnection()` fails because a connection could not be obtained in time |
| **Query** | Driver executing an SQL statement | `Statement.setQueryTimeout(int seconds)` | Seconds | Driver attempts to cancel the statement; JDBC may throw `SQLTimeoutException` |
| **Network** | Waiting for a response over an established connection | `Connection.setNetworkTimeout(Executor, int milliseconds)`; or driver-specific socket read timeout | Milliseconds for JDBC network timeout; driver may differ | Network call fails; connection may be closed or become unusable |

**Easily confused naming:** HikariCP's `connectionTimeout` property refers to **borrowing a connection from the pool**. Meanwhile, a JDBC driver's `connectTimeout` may refer to **the TCP connection to the server**. Two properties with similar names manage two different things; JDBC does not define a universal configuration property named `connectionTimeout` for all drivers/pools.

## 3. Physical connection and database login timeout

When a new `Connection` needs to be created, the driver may have to resolve DNS, open a TCP socket, establish TLS, exchange protocol messages, and authenticate with the DB. If the server does not respond or the network has issues, the application can be blocked **before running the first SQL statement**.

JDBC provides the relevant APIs:

~~~java
// Applies to a specific DataSource, if the implementation supports it.
dataSource.setLoginTimeout(3);  // Unit: seconds.

// Applies at the DriverManager level, affecting connection acquisitions
// matching DriverManager within the same process.
java.sql.DriverManager.setLoginTimeout(3); // Unit: seconds.
~~~

`DataSource.setLoginTimeout(...)` configures the maximum wait time when attempting to establish a connection to the database according to the `DataSource` contract. `DriverManager.setLoginTimeout(...)` is a static setting at the `DriverManager` level and should not be used arbitrarily per request because it has a broad scope. Enforcement capability and expiration behavior depend on the driver and `DataSource` implementation; some pools may not support or may not use `setLoginTimeout` in the way you expect.

Many drivers also have their own parameters such as **TCP connect timeout**, **socket timeout**, and **login timeout**. These parameters may use different names and units. TCP connect timeout typically limits socket establishment; JDBC login timeout targets the overall connection/login process. Do not treat them as two names for the same mechanism without checking the driver documentation.

**Identification example:** When the DB is unreachable and the application fails right at `DriverManager.getConnection(...)` or when the pool creates a physical connection, check the connection/login timeout and the driver's error message. Increasing `Statement.setQueryTimeout(...)` will not help because no `Statement` exists yet.

## 4. Pool connection borrow timeout

Web applications typically use a **connection pool**. The pool keeps a number of `Connection` instances ready for reuse, avoiding the need to authenticate and open a new socket for each request.

If a pool has a limit of 10 connections and all 10 are busy, a new request may have to wait for a connection to be returned. That wait is bounded by the **pool acquisition timeout** (also called **borrow timeout**). This is a different issue from whether the DB server can open a TCP socket.

Example with **HikariCP** (a library external to JDBC):

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(username);
config.setPassword(password);
config.setMaximumPoolSize(10);

// Maximum time to wait for the pool to provide a Connection: milliseconds.
config.setConnectionTimeout(1_000L);

try (HikariDataSource dataSource = new HikariDataSource(config)) {
    // Use dataSource across the lifecycle of the component/application.
    // Individual requests close their Connection after use.
}
~~~

The snippet illustrates pool configuration: `jdbcUrl`, `username`, and `password` are existing configuration variables, not secret constants hardcoded in source code. In a server application, `HikariDataSource` is typically created once and closed when the application shuts down, **not** created/closed per request.

With HikariCP, `connectionTimeout` limits how long a connection acquisition call waits for the pool to provide a usable connection. When expired, `getConnection()` typically throws an `SQLException` containing the pool's timeout details. Other pools have different configuration property names and exceptions. Physical connection initialization time can be part of the connection acquisition path and be subject to additional driver/pool limits; do not assume that pool timeout and login timeout always run sequentially and independently in every implementation.

If the pool frequently times out while borrowing connections, check **the number of active connections, pending requests, connection hold time, long-running transactions, and potential connection leaks**. Increasing `maximumPoolSize` does not automatically solve slow queries and may overload the DB further.

## 5. Query timeout: `Statement.setQueryTimeout`

Once a connection is obtained, SQL can run slowly due to reading large amounts of data, choosing an inefficient execution plan, waiting for locks, or server load. JDBC allows setting a timeout on **each statement object**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderRepository {

    public static List<Long> findOrderIds(
            DataSource dataSource, long customerId) throws SQLException {

        String sql = "SELECT id FROM orders WHERE customer_id = ?";
        List<Long> ids = new ArrayList<>();

        // getConnection() has its own pool/connection timeout.
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            // 5 seconds for the JDBC driver to execute the statement.
            statement.setQueryTimeout(5);
            statement.setLong(1, customerId);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    ids.add(rows.getLong("id"));
                }
            }
        } // Closes ResultSet, PreparedStatement, Connection in order.

        return ids; // Java list independent of JDBC resources.
    }
}
~~~

`setQueryTimeout(int seconds)` uses **seconds**; according to the JDBC API, a value of `0` means no statement execution time limit is imposed by this property. JDBC requires the driver to attempt to limit statement execution time and perform cancellation when the time expires; how time is measured, cancellation support, error types, and whether fetching additional data from `ResultSet` is covered can vary by driver.

When this timeout occurs, `executeQuery()`, `executeUpdate()`, or the corresponding API may throw `SQLTimeoutException`. However, in real-world operation, the driver may also report a different `SQLException`/SQLState, or cancellation may not complete immediately. **Query timeout is a request to the driver to control the statement; it is not an absolute guarantee of total request time.**

**Distinguishing query execution from reading results:** a statement may return early while the application continues calling `rows.next()` thousands of times, combined with business logic processing or external service calls. Do not assume by default that `setQueryTimeout(5)` bounds the entire loop or every data fetch from the server. To bound total time, the application needs a deadline at the caller layer and appropriate resource cancellation/closing mechanisms.

## 6. Network timeout: waiting for a response from the database

An SQL statement may have been sent successfully, but the driver gets blocked waiting for a response over the network. JDBC provides:

~~~java
// networkTimeoutExecutor is an Executor managed by the application.
// connection is an open Connection.
connection.setNetworkTimeout(networkTimeoutExecutor, 8_000);

// 8_000 milliseconds is the network response wait limit per JDBC.
// Read the current value:
int networkTimeoutMillis = connection.getNetworkTimeout();
~~~

`Connection.setNetworkTimeout(Executor, int milliseconds)` sets the wait threshold for database responses for connection-related operations. According to JDBC, `0` means no limit is imposed by this property. The `Executor` parameter is used to execute timeout handling and must be an available executor; driver support for the API and specific implementations may vary.

Unlike `Statement.setQueryTimeout(...)`, network timeout targets **waiting for a response over the network**, including query or data-reading situations where the driver is waiting on the server. When expired, the driver may mark or close the connection; you should not continue using that connection as if it were guaranteed to be healthy. The pool needs to evict invalid connections.

Some drivers also have a **socket read timeout** property (`socketTimeout`, `readTimeout`, or another name), usually configured in the JDBC URL/properties. The name, unit, scope of application, and interaction with `setNetworkTimeout(...)` are **not uniform** across drivers. TCP keepalive helps detect certain dead connections over the long term, but **does not replace** query timeout or network read timeout within a request.

When changing the network timeout on a `Connection` obtained from a pool, let the pool/framework manage that configuration, or restore the initial state before returning it to the pool if the connection is still valid. Avoid setting a very short timeout directly on a shared connection object without knowing its impact on subsequent operations.

### Why can query timeout and network timeout compete?

Suppose a statement has a 5-second query timeout, while the connection has a 3-second network timeout. If the driver is waiting for a DB response, the network timeout may trigger before the query cancellation mechanism, and the connection may become unusable. The outcome depends on where the driver is blocked, the timeout definitions, and how the driver implements them.

Therefore, when configuring them together, choose thresholds **deliberately**, test them against the actual driver/database, and have a mechanism to discard broken connections. A common design gives the network timeout enough headroom for normal query operations while still handling unresponsive networks, though no single timeout ratio is right for every system.

## 7. Comprehensive example: four mechanisms in one request

The scenario below assumes an application using a pool:

| Step | What is it waiting for? | Relevant timeout | Observable signs |
| --- | --- | --- | --- |
| 1. Call `dataSource.getConnection()`, pool is full | A connection to be returned | Pool borrow timeout | Pool wait time rises; active connections near the limit |
| 2. Pool tries to open a new physical connection | DB accepting TCP/TLS/login | Connection/login timeout and driver options | Connection/login error; target network or server may appear unresponsive |
| 3. Call `statement.executeQuery()` | Statement executing on DB | Query timeout | Slow query, lock wait, timeout/cancel error |
| 4. Driver waits for DB to send more data | Response packets on the connection | Network/read timeout | I/O/socket/connection error; connection may be broken |
| 5. Java processes results and returns HTTP | Business logic, serialization, other services | Application/request deadline | High API latency even though no single JDBC call exceeded its timeout |

For example: a request waits to borrow from the pool for a while, then runs SQL close to the query timeout, then maps results to JSON. **Total request time can exceed query timeout** because query timeout only controls part of the chain. Similarly, setting a low pool timeout does not force already-executing SQL statements to finish early.

A reference configuration (not a recommended default for every system) might look like:

~~~text
Pool borrow:       connectionTimeout = 800 ms    (pool config)
Driver login:      loginTimeout      = 3 s       (if supported)
JDBC statement:    setQueryTimeout(5)            (seconds)
JDBC network:      setNetworkTimeout(..., 8000)  (milliseconds)
HTTP request:      application deadline          (separate mechanism)
~~~

These are **different time scopes**; some scopes can overlap. Do not mechanically add the numbers above to deduce maximum request time. Determine the end-to-end deadline and the remaining time for each stage based on business requirements.

## 8. Timeout does not equate to successful query cancellation

When a limit expires, the application may want to stop running SQL. JDBC provides `Statement.cancel()` to **request** that the driver cancel the currently executing statement, even when called from another thread. The driver and DB decide how to handle the request, so this operation does not guarantee immediate termination.

~~~java
// Illustrated inside a timeout coordinator.
// 'statement' is executing on another thread.
try {
    statement.cancel(); // Best effort: request SQL cancellation.
} catch (java.sql.SQLException cancelFailure) {
    // Record cancellation failure; do not assume the query has stopped.
    cancelFailure.printStackTrace();
}
~~~

The snippet above only illustrates the cancel call; a real application must coordinate threads safely, manage the lifetime scope of `Statement`, and close resources after handling. `Future.cancel(true)` or `Thread.interrupt()` only requests interruption of the Java thread; **they do not automatically guarantee that the JDBC driver sent a cancel command to the DB**. If needed, the application should retain the ability to call `Statement.cancel()` and close the statement/connection according to their lifecycle, while avoiding reusing a connection not verified to be safe.

In an explicit transaction (`autoCommit=false`), a timeout or cancel can leave **the statement failed while the transaction is still in a state that must be handled**. Specific behavior depends on the DB; some DBs mark the transaction as failed until rollback. After an error, perform `rollback()` when still possible, or let the transaction-managing framework perform rollback. Do not treat a timeout as proof that all effects of previous statements have been undone.

## 9. How to diagnose the right timeout type

A "connection timeout" message alone is not enough to know which parameter to change. When analyzing logs and metrics, identify **which JDBC call was in progress** at the time of failure.

1. **Error at `getConnection()`:** inspect pool metrics (active/idle/pending, borrow duration), max connections, and physical connection opening logs. If the pool can still allocate connections but the driver cannot open a socket, shift the investigation to login/connect timeout.
2. **Error at `executeQuery()` or `executeUpdate()`:** inspect SQL, execution plan, lock waits, query timeout, transaction, and DB-side logs. Measure SQL execution time separately from connection acquisition time.
3. **Error at `ResultSet.next()` or when reading columns:** check whether the driver is fetching additional data, network health, and socket/network timeout; slow-query investigation is still necessary because reading results may wait on the server.
4. **Error during `close()` or rollback:** preserve both the primary exception and suppressed exceptions (`getSuppressed()`), verify whether the pool evicts invalid connections, and check whether the transaction has ended.
5. **Slow API but JDBC does not time out:** measure end-to-end request time, pool wait time, SQL time, result-processing loops, and non-DB calls; if there is an overall deadline, ensure cancellation is propagated to where work is running.

Example error handling that does not assume all drivers throw a single exception type:

~~~java
try {
    List<Long> ids = OrderRepository.findOrderIds(dataSource, 42L);
    System.out.println(ids.size());
} catch (java.sql.SQLTimeoutException timeout) {
    // Case where JDBC reports timeout in the standard way.
    System.err.println("SQL timeout: " + timeout.getMessage());
} catch (java.sql.SQLException jdbcError) {
    // Pool, connect, network, or vendor-specific errors may arrive here.
    System.err.println("SQLState: " + jdbcError.getSQLState());
    System.err.println("Vendor code: " + jdbcError.getErrorCode());
    System.err.println("Reason: " + jdbcError.getMessage());
}
~~~

Do not rely on a single exception message to infer the entire root cause. Combine SQLState/vendor code, exception type, pool metrics, driver logs, and DB logs. When logging, avoid recording passwords, tokens, sensitive data, or full SQL containing actual values.

## 10. Choosing timeouts based on a time budget

A practical design starts from **the maximum time allowed by the business**, then sets appropriate limits for each stage:

- **Borrow timeout:** prevent requests from waiting too long on the pool when the application is overloaded; measure pending requests and connection hold time.
- **Login/connect timeout:** detect when the DB or network cannot establish connections; pair with a retry strategy to avoid connection storms.
- **Query timeout:** prevent SQL statements from consuming resources for too long; choose per query group, optionally combined with DB statement timeout when appropriate.
- **Network timeout:** keep JDBC threads from hanging too long when the DB or network stops responding; account for the need to discard the connection.
- **Request deadline:** ensure the application has a total limit covering pool, SQL, result reading, processing, and response; coordinate work cancellation across relevant layers.

Do not increase all timeouts just because timeouts are observed. For instance, when a pool runs out of connections due to long-blocked queries, increasing borrow timeout usually just creates more waiting requests. Resolve the root cause of slow queries or long transactions first, then select appropriate thresholds.

## 11. Common misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| "Setting a 5-second query timeout means the API takes at most 5 seconds." | Pool wait, connection opening, result reading, and application processing lie outside this limit or depend on the driver. |
| "Pool `connectionTimeout` is the TCP connection timeout." | In HikariCP, that is the wait time to borrow a `Connection`; TCP connect timeout is a separate driver/socket setting. |
| "Login timeout stops running SQL." | Login timeout relates to creating a new connection; already-running SQL needs appropriate query/network/server-side timeouts. |
| "Query timeout always stops a query immediately." | The driver typically has to send a cancel request; the DB may process cancellation slowly or via its own mechanism. |
| "Socket timeout and network timeout are identical in every driver." | They may differ in scope, unit, starting point of the timer, and impact on the connection. |
| "After a timeout, the `Connection` can be returned to the pool and reused immediately." | On network errors, the connection may no longer be valid; the pool must validate or evict it. |
| "Interrupting the Java thread is enough to stop JDBC." | Interrupting a thread does not guarantee the driver/DB cancels the SQL; `Statement.cancel()` and resource cleanup may be needed. |

## 12. Self-check

**Question 1.** A HikariCP application reports `Connection is not available, request timed out` when all connections are busy. Which timeout should be investigated?

This is primarily a **pool connection borrow timeout**. Check active/pending connections, connection hold duration, long queries/transactions, and the `connectionTimeout` configuration. Do not immediately conclude that the DB is refusing TCP connections.

**Question 2.** Does `statement.setQueryTimeout(4)` guarantee that `resultSet.next()` will never block for more than 4 seconds?

Do not assume that. Timeout coverage during data fetching can vary by driver. If waiting for a response over the network, check the driver's network/socket read timeout mechanism and application-layer deadline.

**Question 3.** The driver hangs waiting for a response from the DB even though the SQL was sent successfully. Which mechanism should be checked?

Check network timeout (`Connection.setNetworkTimeout`) or the driver's socket read timeout, along with network and DB logs. Query timeout may also be involved, but the two mechanisms serve different purposes.

**Question 4.** After `Statement.cancel()` returns, can you state that the transaction has rolled back and the connection is still safe?

No. Cancellation is a best-effort request. You must check the outcome, transaction state, perform rollback as designed, and verify that the connection is still valid.

**Key takeaway:** Classify the stage accurately: **pool borrow → physical connection/login → statement execution → waiting for network response**. Each timeout protects one type of wait; an application deadline is the overall limit that must be designed and enforced separately. JDBC provides standard APIs for login, query, and network timeouts, while pools/drivers add their own settings whose names, units, and behavior must be verified.
