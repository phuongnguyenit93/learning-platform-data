# Connection.isValid and Checking JDBC Connection Health in Java

## 1. Why Can an Unclosed Connection Object Still Be Broken?

When a Java application opens a JDBC connection to a database management system, it receives a `java.sql.Connection` object. That connection can be used to execute queries, manage transactions, and read metadata. However, **the existence of the object does not prove the communication channel to the database is still active**.

After minutes or hours, a previously healthy connection can become invalid because of:

- Database restart, failover, or session termination.
- Firewall/NAT/load balancer dropping idle TCP connections.
- Network partitions, VPN drops, DNS errors on reconnect, or transient network outages.
- Database actively closing idle sessions due to resource limits or timeouts.
- The pool keeping an idle connection longer than the infrastructure allows.
- The driver detecting a protocol error or fatal connection failure.

That is why JDBC provides **`Connection.isValid(int timeout)`**: asking the driver to **actively verify** that the connection is still valid rather than only checking a local state flag.

Three questions must be distinguished:

1. **`connection.isClosed()`**: is the object currently marked as closed under the JDBC contract?
2. **`connection.isValid(timeout)`**: can the driver check and confirm the connection is currently valid within the time limit?
3. **Will the next business operation succeed?** You only know for certain when that operation actually runs; network conditions can change right after the check.

Key takeaway: **`isClosed() == false` does not prove the connection is alive; `isValid(...) == true` is only an observation at check time, not a guarantee for the future.**

~~~text
Application / Connection pool
            |
            v
    Connection object
            |
       isClosed()?
            |
   +--------+--------+
   |                 |
  true              false
   |                 |
   v                 v
Closed       Insufficient to conclude
                       |
                       v
                isValid(timeout)
                       |
         +-------------+-------------+
         |             |             |
        true          false       SQLException
         |             |             |
         v             v             v
    Valid signal    Invalid /     Error during check
    at check time   timed out;    / invalid input
                    discard /     per driver
                    recreate
         |
         v
   Perform work
   STILL must handle SQLException
~~~

`Connection.isValid` is part of the standard `java.sql` API, available since JDBC 4.0/Java 6, and **remains the current way to validate connections on Java 17+**. It is not a legacy feature.

## 2. Exact Contract of `Connection.isValid(int timeout)`

Method:

~~~java
boolean isValid(int timeout) throws SQLException;
~~~

This is an **API signature**, not a standalone program. In Java 17+, a typical call is:

~~~java
boolean alive = connection.isValid(2);
~~~

Here `connection` is a `Connection` object returned by a driver/JDBC pool.

According to Java SE documentation:

- Returns `true` if the connection **has not been closed and is still valid**.
- Returns `false` if the connection is invalid **or** the validation operation does not complete before the timeout.
- The driver must submit **a query** on the connection or use **another mechanism that actually verifies the connection is still valid**. Merely checking a local `boolean open` flag is **not sufficient** for a real driver to satisfy this requirement.
- If the driver uses a query to validate, that query must run in the connection's **current transaction context**.
- `timeout` is the **number of seconds** to wait for the validation operation.
- If `timeout == 0`, **no timeout** is applied to the validation operation. This **does not mean an instant check**.
- If `timeout < 0`, the call must throw a `SQLException` per contract.
- `isValid` can be an I/O-bound operation with a cost; it is not a pure in-memory accessor.

### 2.1. Timeout Parameter Reference Table

| Call | Meaning |
| --- | --- |
| `connection.isValid(1)` | Driver has up to about one second for the validation operation limit |
| `connection.isValid(3)` | Requests a three-second validation deadline |
| `connection.isValid(0)` | No validation time limit enforced **by this parameter** |
| `connection.isValid(-1)` | Invalid; throws `SQLException` |
| `connection.isValid()` | **Does not exist** — there is no no-arg overload in the JDBC `Connection` interface |

When using a non-zero timeout, you still need to check driver capabilities and configuration. Other limits such as socket timeout, network timeout, and OS behavior can affect real-world behavior. **Do not treat `isValid(2)` as a millisecond-accurate hard real-time guarantee across every driver/platform**, though by contract the driver must enforce the deadline on the validation operation.

### 2.2. How False and Exceptions Differ

Proper handling pattern:

~~~java
try {
    if (connection.isValid(2)) {
        // Connection currently passes the driver's check.
    } else {
        // Do not continue using: false may mean invalid or timed out.
    }
} catch (SQLException error) {
    // Error while performing check or invalid argument.
}
~~~

This is a **snippet** inside a method that already has `connection`; not a program with `main`. Distinguishing `false` from `SQLException` helps diagnose causes:

- `false` does not specify whether it was a database restart, firewall timeout, or driver timeout; it only tells you **validity could not be confirmed**.
- `SQLException` may carry `SQLState`, vendor error code, and cause useful for diagnosis. Per Javadoc, negative timeout is explicitly documented to throw `SQLException`.
- For health checks or pool validation, both **`false`** and **an error during validation** usually render the connection **unsafe to reuse**. Exact policy belongs to the pool/application.
- Do not automatically treat every exception in **business queries** as "the database is dead"; constraint violations, SQL syntax errors, or permission denials can also throw `SQLException` while the connection remains usable.

### 2.3. Driver Query May Execute Inside an Open Transaction

The JDBC specification states that if a driver sends a query to validate, that query must execute **in the current transaction context**.

Example:

~~~java
connection.setAutoCommit(false);
// A business transaction is currently open.
boolean valid = connection.isValid(2);
// Does not imply the transaction has committed or rolled back.
~~~

This is a snippet inside a method handling `SQLException`. Do not infer that `isValid` **auto-commits** or **auto-rolls back**; nor assume validation "never interacts with transactions", because the driver may execute a query within that context.

With long transactions, the simplest approach is usually **avoiding unnecessary health-check round trips** in the middle of business logic and relying on actual query/transaction results with proper error handling.

## 3. `isClosed()`, `isValid()`, and SQL Execution

### 3.1. Why Is `isClosed()` Not Enough?

`Connection.isClosed()` only queries the closed status of the connection object. Per Javadoc, this method is only guaranteed to return `true` after `close()` has been called (and may return `true` under certain fatal error states detected by the driver). It is **not designed to detect all situations where the database connection is no longer valid**.

Suppose infrastructure dropped the TCP connection while the driver has not yet performed any I/O. The object can still be in the state:

~~~text
isClosed() = false
isValid(2) = false
~~~

This is a **plausible simulated scenario**, not a guaranteed outcome for every DB. Only when the driver performs validation can it realize the physical channel is unusable.

Conversely:

~~~text
connection.close()
isClosed() = true
isValid(2) = false
~~~

matches the normal behavior of a connection closed per contract.

**Do not replace `isValid` with `!isClosed` in health-management code.**

### 3.2. Even After `isValid` Succeeds, You Must Still Catch SQL Errors

Between two points in time:

~~~text
T1: connection.isValid(2) == true
T2: connection.prepareStatement(...).executeQuery()
~~~

the network can drop, the database can fail over, or the session can be killed. `isValid` takes an **instantaneous snapshot**, not locking the database into an operational state for subsequent operations.

Therefore:

~~~java
try (PreparedStatement statement =
        connection.prepareStatement("SELECT id FROM items WHERE id = ?")) {
    statement.setLong(1, id);
    try (ResultSet result = statement.executeQuery()) {
        // Read results.
    }
} catch (SQLException e) {
    // Handle real business/I/O error; classify appropriately.
}
~~~

This is an illustrative snippet needing `connection` and `id` variables; **not a standalone application**, and the `items` table is hypothetical. Prior validation **does not eliminate the need to handle `SQLException` here**.

A reliable strategy is usually to let the pool manage acquiring a valid connection, and then have the application **execute the operation and handle real errors**, rather than always pinging before every SQL statement.

## 4. How Do JDBC Drivers Perform a Health Probe?

The `isValid(...)` contract does not force all databases to use one specific SQL string. A driver may:

- Send a lightweight query compatible with the database dialect.
- Use a protocol-level ping/round trip if supported by the driver and it genuinely verifies the session.
- Use another mechanism designed by the driver developer, as long as it satisfies the JDBC contract.

Thus **`isValid(2)` is not guaranteed to be equivalent to `SELECT 1`**. A driver might not send that SQL string, or might send a different validation operation.

### 4.1. Why Prefer `isValid` Over Manually Writing `SELECT 1`?

If written manually:

~~~java
try (Statement statement = connection.createStatement();
     ResultSet ignored = statement.executeQuery("SELECT 1")) {
    return ignored.next();
}
~~~

this is an **illustrative conceptual snippet**, not code usable across all DBs:

- Not all SQL dialects and JDBC drivers share the same syntax requirements.
- You must manually configure `Statement.setQueryTimeout(...)`, handle exceptions, and close resources.
- The query can create transaction work and round trips different from the driver's specialized mechanism.
- If the pool already performs validation, adding this query can double the cost.

In the modern JDBC ecosystem, **prefer `Connection.isValid` if the driver supports the standard properly**. For example, HikariCP documentation recommends not configuring `connectionTestQuery` for JDBC 4 drivers that comply with `isValid`; custom queries are mainly for cases where the driver cannot use the standard API.

### 4.2. What If the Driver Is Non-Compliant?

An older driver or non-compliant implementation might implement `isValid` inadequately. For Java 17+ projects, you should:

1. Upgrade to a **maintained JDBC driver** compatible with the running DB server and JDK.
2. Test `isValid(timeout)` in an integration environment, including network drops and database restarts.
3. Configure the pool per driver documentation when a special case requires `connectionTestQuery`.
4. Do not sprinkle hand-written `SELECT 1` everywhere as a default fallback, forfeiting JDBC 4's standardization benefits.

Do not rely on superseded JDBC APIs or unsupported drivers just to maintain an old validation mechanism.

## 5. Timeouts: Seconds, Milliseconds, and Different Kinds of Deadlines

One of the most serious bugs is **mixing up units**.

| API / configuration | Unit | Scope |
| --- | --- | --- |
| `Connection.isValid(int timeout)` | **Seconds** | Wait time for the connection-validation operation |
| `Statement.setQueryTimeout(int seconds)` | **Seconds** | Limit for `Statement` execute operations |
| `Connection.setNetworkTimeout(Executor, int milliseconds)` | **Milliseconds** | Limit waiting on database responses for driver network requests |
| `DriverManager.setLoginTimeout(int seconds)` | **Seconds** | Wait time for login/connection establishment, per driver |
| `HikariCP.validationTimeout` | **Milliseconds** | Pool validation configuration limit |
| `HikariCP.connectionTimeout` | **Milliseconds** | Time caller waits to borrow a connection from the pool |

**There is no implicit conversion between these APIs.**

For example:

~~~java
boolean ready = connection.isValid(3); // 3 seconds
~~~

is not the same as:

~~~java
connection.setNetworkTimeout(executor, 3000); // 3000 milliseconds
~~~

The two snippets illustrate two different methods. The second needs a suitable `Executor executor` supplied by the application/pool; a driver may not support `setNetworkTimeout` and throw `SQLFeatureNotSupportedException`. Do not add it just to "make `isValid` faster" when the pool already manages network timeouts.

### 5.1. `isValid(0)` Does Not Mean a "0-Second" Check

`0` **disables the timeout on the validation operation**. During network issues, lacking an explicit limit can block the thread indefinitely depending on driver/socket/OS. When a health check needs a latency budget, pick a positive number of seconds and verify the driver actually enforces the cap.

Careful: `isValid` is not a tool for setting a timeout when **opening a connection**. `DriverManager.getConnection(...)` or `DataSource.getConnection()` have separate mechanisms for configuring connection/login/socket timeouts.

### 5.2. `setNetworkTimeout` Is Not a Copy of `isValid`

`setNetworkTimeout` can cause the driver to **mark the connection closed** if a request waits too long for a database response; it is a stricter I/O limiting mechanism. Meanwhile, `isValid(timeout)` returns `false` when the validation operation expires per contract; you should not assume every driver closes the connection when `isValid` returns `false`.

If a pool already manages network timeouts, changing it manually on a borrowed connection can break the pool's assumptions. Let the pool and driver enforce unified limits instead of altering them arbitrarily per business request.

### 5.3. Do Not Use Another Thread Just to Impose a Timeout While Leaving I/O Running

Dangerous pattern:

~~~text
Future<Boolean> future = executor.submit(() -> connection.isValid(0));
future.get(2, SECONDS);   // expires on caller side
// ... then assume I/O on connection has stopped
~~~

This is an **anti-pattern diagram**, not a complete program. `Future.get(...)` timing out **does not guarantee** JDBC I/O has stopped or that the connection remains in a safe state. If the caller times out while the driver thread is still running, reusing that connection immediately afterward can interleave operations. Prefer driver/pool-supported timeouts and policies that close/discard failing connections.

## 6. When Should `isValid` Be Called?

### 6.1. Appropriate Cases

- **Pool validation:** before re-issuing a connection that has been idle for a long time, per connection pool policy.
- **Bounded health probe:** checking a connection acquired from `DataSource` with a short timeout and closing/returning it afterward.
- **After a known incident:** validating connections under a designed recovery workflow, usually managed by the pool.
- **Driver integration testing:** verifying the driver actually detects connections closed on the database or network side.
- **Diagnostics:** distinguishing a closed object from a session that is still open locally yet unreachable.

### 6.2. Cases Not to Overuse

- **Before every query:** validation can be a redundant round trip, increasing latency and DB load.
- **In the middle of a long transaction:** can introduce extra I/O inside the active transaction.
- **As a substitute for SQL exception handling:** status can change immediately after the probe.
- **As business readiness proof:** `isValid` does not confirm schema/migrations, `SELECT` permissions, replication lag, or a specific table.
- **On a connection shared across threads without control:** a JDBC `Connection` is generally not a resource to operate on concurrently at will; pools grant per-request connection ownership.

If using a **modern connection pool**, let the pool decide **when** to validate, rather than having every business function ping manually. Application-layer code should use `DataSource` to borrow/return connections and handle real errors properly.

## 7. Self-Runnable Java 17+ Example: Simulating JDBC Connection States

### 7.1. Why Does This Example Use a Test Double?

The JDK provides `java.sql` but **does not bundle a working JDBC driver and database for every environment**. A program proving real networking needs a DB server, driver JAR, credentials, and reachable connectivity for the learner.

To ensure the lesson has a **complete, self-compiling, and runnable example using only Java 17+**, this section uses a **dynamic proxy simulating `Connection`**. It verifies **application logic** around `isValid`, without pretending to have performed a real DB round trip.

The test double simulates:

- Open connection and reachable backend → `isValid(2) == true`.
- Backend marked unreachable while `close()` has not been called on the connection → `isClosed() == false`, `isValid(2) == false`.
- Probe encounters driver error → throws `SQLException`.
- Negative timeout → throws `SQLException` with simulated SQLState `HY092`.
- Calling `close()` → `isClosed() == true` and `isValid(2) == false`.

**Limitations:** the test double uses `AtomicBoolean` to represent state and **does not fulfill the round-trip requirement of a production JDBC driver**; it is strictly for unit/demo testing. Section 8 provides a real-database example for readers who have a driver and DB.

### 7.2. Complete Source: `JdbcHealthDemo.java`

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.concurrent.atomic.AtomicBoolean;

public class JdbcHealthDemo {
    enum Health { VALID, INVALID, ERROR }

    static Health check(Connection connection, int timeoutSeconds) {
        try {
            return connection.isValid(timeoutSeconds)
                    ? Health.VALID : Health.INVALID;
        } catch (SQLException e) {
            return Health.ERROR;
        }
    }

    static Connection simulatedConnection(
            AtomicBoolean reachable, AtomicBoolean probeThrows) {
        AtomicBoolean closed = new AtomicBoolean(false);

        InvocationHandler handler = (proxy, method, args) -> {
            switch (method.getName()) {
                case "isValid" -> {
                    int seconds = (Integer) args[0];
                    if (seconds < 0) {
                        throw new SQLException(
                                "Negative validation timeout", "HY092");
                    }
                    if (closed.get()) {
                        return false;
                    }
                    if (probeThrows.get()) {
                        throw new SQLException(
                                "Simulated transport failure", "08006");
                    }
                    return reachable.get();
                }
                case "isClosed" -> {
                    return closed.get();
                }
                case "close" -> {
                    closed.set(true);
                    return null;
                }
                case "toString" -> {
                    return "SimulatedJdbcConnection";
                }
                default -> throw new SQLFeatureNotSupportedException(
                        method.getName() + " is not implemented in test double");
            }
        };

        return (Connection) Proxy.newProxyInstance(
                Connection.class.getClassLoader(),
                new Class<?>[] {Connection.class}, handler);
    }

    public static void main(String[] args) throws SQLException {
        AtomicBoolean reachable = new AtomicBoolean(true);
        AtomicBoolean probeThrows = new AtomicBoolean(false);
        Connection connection =
                simulatedConnection(reachable, probeThrows);

        try (connection) {
            System.out.println("Initially closed: " + connection.isClosed());
            System.out.println("Initially valid: " + check(connection, 2));

            reachable.set(false);
            System.out.println("Closed after simulated outage: "
                    + connection.isClosed());
            System.out.println("After simulated outage: "
                    + check(connection, 2));

            reachable.set(true);
            probeThrows.set(true);
            System.out.println("On simulated SQLException: "
                    + check(connection, 2));

            probeThrows.set(false);
            try {
                connection.isValid(-1);
                throw new AssertionError("Negative timeout accepted");
            } catch (SQLException expected) {
                System.out.println("Negative timeout SQLState: "
                        + expected.getSQLState());
            }
        }

        System.out.println("Closed after try-with-resources: "
                + connection.isClosed());
        System.out.println("After close: " + check(connection, 2));
    }
}
~~~

All imports belong to Java SE. `Proxy.newProxyInstance(...)` creates an object implementing `Connection` without writing dozens of interface methods by hand. `InvocationHandler` receives the method name and simulates only the necessary calls:

- `isValid` checks the timeout and simulated state.
- `isClosed` reads the closed state variable.
- `close` transitions the closed state; `try-with-resources` calls this method.
- Other JDBC methods throw `SQLFeatureNotSupportedException` so they are not mistaken for real database query capabilities.

`AtomicBoolean` here lets test state be adjusted cleanly. It **does not prove a real connection should be shared across threads**.

### 7.3. The `check(...)` Method and Three States

Instead of returning only a `boolean`, the demo function distinguishes:

| State | Interpretation |
| --- | --- |
| `Health.VALID` | Driver/test double confirmed the connection was valid at probe time |
| `Health.INVALID` | `isValid` returned false — connection cannot be trusted for further use |
| `Health.ERROR` | `isValid` threw `SQLException`, requiring diagnosis; do not treat the connection as confirmed |

The advantage of three states is easy classification for **metrics/logs** in tests. However, production applications **should not always swallow `SQLException`** like the demo method: where diagnosis and recovery are needed, record SQLState, cause, and whether to replace the connection/abort the request. The demo function uses an enum solely for deterministic output without driver-dependent system logs.

### 7.4. Compile and Run

Save the file with exact name `JdbcHealthDemo.java` and run:

~~~sh
javac --release 17 JdbcHealthDemo.java
java JdbcHealthDemo
~~~

**Exact stdout** (compiled with JDK 24 using `--release 17` and executed):

~~~text
Initially closed: false
Initially valid: VALID
Closed after simulated outage: false
After simulated outage: INVALID
On simulated SQLException: ERROR
Negative timeout SQLState: HY092
Closed after try-with-resources: true
After close: INVALID
~~~

These lines were generated from a **controlled simulation**, not measurements of a real database.

### 7.5. Takeaways from the Output

1. The first two lines show normal state: the object is unclosed and validation confirms validity.
2. `Closed after simulated outage: false` followed by `After simulated outage: INVALID` proves **`isClosed` does not replace `isValid`**.
3. `On simulated SQLException: ERROR` shows the exception branch needs separate handling.
4. `HY092` is a **SQLState chosen by the test double**, illustrating error-code collection; it is not a promise that every JDBC driver uses that exact SQLState for negative timeouts.
5. `try-with-resources` invokes `close`, so the final output reports the object is closed and no longer valid.

**Testing scope:** all demo branches ran properly with Java 17 syntax. Verifying real networking, drivers, and databases relies on external conditions; do not infer from a mock that a production driver has been verified.

## 8. Second Example: Calling `isValid` on a Real Database with a JDBC Driver

Using `DriverManager` quickly demonstrates a real probe. In long-lived server applications, **`DataSource` and a connection pool are usually better choices**; `DriverManager` is mainly convenient for small tools, tests, or learning code.

### 8.1. Program `LiveJdbcProbe.java`

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public class LiveJdbcProbe {
    public static void main(String[] args) throws SQLException {
        String url = System.getenv("JDBC_URL");
        if (url == null || url.isBlank()) {
            System.out.println("Set JDBC_URL and provide a JDBC driver.");
            return;
        }

        Properties properties = new Properties();
        String user = System.getenv("JDBC_USER");
        String password = System.getenv("JDBC_PASSWORD");
        if (user != null) properties.setProperty("user", user);
        if (password != null) properties.setProperty("password", password);

        try (Connection connection =
                     DriverManager.getConnection(url, properties)) {
            boolean valid = connection.isValid(3);
            System.out.println("Reachable now: " + valid);
            if (!valid) {
                throw new SQLException("Connection validation failed");
            }
        }
    }
}
~~~

**Pure-JDK compile command:**

~~~sh
javac --release 17 LiveJdbcProbe.java
~~~

Compiled successfully with JDK 24, needing no driver JAR at **compile time** because the program references only standard JDBC interfaces.

If **`JDBC_URL` is not provided**, the command:

~~~sh
java LiveJdbcProbe
~~~

prints the **exact stdout**:

~~~text
Set JDBC_URL and provide a JDBC driver.
~~~

The unconfigured branch was tested. This is a defensive branch and does **not** connect to a database.

### 8.2. Running with a Real Driver

Once you have a database, a compatible driver JAR, and credentials, configure environment variables `JDBC_URL`, `JDBC_USER`, and `JDBC_PASSWORD`. Example URL for PostgreSQL:

~~~text
jdbc:postgresql://localhost:5432/appdb
~~~

This is an **example URL syntax**, not a claim that a PostgreSQL server exists there on the learner's machine. Use the real hostname/database of an environment you have permission to access.

Place the driver on the runtime classpath. On Linux/macOS, **command template**:

~~~sh
java -cp ".:/path/to/postgresql-driver.jar" LiveJdbcProbe
~~~

On Windows PowerShell/cmd, the classpath separator is `;`:

~~~powershell
java -cp ".;C:\drivers\postgresql-driver.jar" LiveJdbcProbe
~~~

The driver paths in these two commands are **examples to replace with your actual JAR path**, not pre-existing files.

If the connection succeeds and the driver confirms validity, stdout is:

~~~text
Reachable now: true
~~~

If the driver returns false, the program prints `Reachable now: false` and throws a `SQLException` with the written message. If connecting fails, `DriverManager.getConnection(...)` may throw `SQLException` **before `isValid` is called**. There was no live DB/driver in the lesson's test environment, so **the live database branch has not been runtime-verified**.

### 8.3. Do Not Hardcode Credentials or Leak Information in Logs

The exercise reads credentials from environment variables to avoid placing them directly in source code. For production, consider a secret manager, TLS configuration, IAM/database auth, and secret provisioning/rotation workflows. Environment variables are not an absolute security solution either; values can leak through config, process inspection, or logs if systems are misoperated.

Do not print URLs containing passwords, do not log raw properties, and do not return internal database SQL exception details to end users. When logging connection errors, record metadata stripped of secrets, along with SQLState, vendor code, and appropriate context.

## 9. Using `DataSource` in Real Applications

`javax.sql.DataSource` is the Javadoc-recommended way to configure, manage, and obtain connections for many applications. A `DataSource` can be backed by a pool managing physical connections underneath.

Health-check function example:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class DatabaseReadiness {
    private DatabaseReadiness() {}

    public static boolean reachable(DataSource source) {
        try (Connection connection = source.getConnection()) {
            return connection.isValid(2);
        } catch (SQLException e) {
            return false;
        }
    }
}
~~~

This is a **valid Java 17+ class**, though the caller must supply a real configured `DataSource`. `reachable(...)` is not a self-running network test because it does not create a DB or pool itself.

Behavior:

1. Borrows a connection from the data source.
2. Calls validation with a short timeout.
3. Upon completion or exception, `try-with-resources` calls `close()` on the borrowed connection.
4. If this is a pool proxy, `close()` normally **returns the logical connection to the pool** (the pool decides whether to discard the physical connection). Never assume every `close()` tears down a physical socket.
5. If validation returns false or throws an exception, the health result is `false`; the pool/driver must be configured to handle broken connections. Do not try to reuse a connection just marked unsafe.

In production programs, exceptions can be preserved for logs/metrics:

~~~java
try (Connection c = source.getConnection()) {
    if (!c.isValid(2)) {
        // Record failure; return not-ready status.
    }
} catch (SQLException e) {
    // Log SQLState, vendorCode, error category without leaking secrets.
}
~~~

This is a **snippet** assuming `source` is already provided, not a standalone program.

### 9.1. Readiness, Liveness, and "DB Reachable" Are Not Identical

When deploying under container orchestration:

- **Liveness:** whether the application can still process its basic event loop/requests. It should not always depend on a temporarily unavailable DB.
- **Readiness:** whether the instance is ready to receive business traffic; may depend on borrowing a connection and querying essential resources.
- **Connection validation:** whether one specific connection is considered valid by the driver at ping time.

A `connection.isValid(2)` alone **does not prove** migrations succeeded, tables exist, the DB user has read/write permissions, replicas are caught up with the primary, or other external services are ready. For readiness with business requirements, consider a **minimal read-only query** matching system contracts, while avoiding turning every health probe into an expensive transaction.

Avoid running database checks so frequently that health checks themselves increase load and worsen outages. Combine timeouts, cadence, short caching, and thresholds per operational design.

## 10. `Connection.isValid` Inside Connection Pools

Many modern Java applications use connection pools like HikariCP, Agroal, or pooling built into application servers. A pool maintains a set of physical connections to reduce the cost of opening/reconnecting to the database for every request.

Role of the pool:

~~~text
Pool (physical connections)
  |
  +--> idle healthy
  +--> idle stale
  +--> in-use
  |
  v
Borrow connection
  |
  +--> Pool may check validity per policy
  |    (e.g., calling JDBC4 Connection.isValid(timeout))
  |
  v
Application uses logical Connection
  |
  +--> SQL operations, transaction
  |
  v
close() logical connection
  |
  +--> Pool decides reuse / discard / replace
~~~

### 10.1. `isValid` Is Usually Called by the Pool on Your Behalf

Current HikariCP documentation notes that with a compliant JDBC4 driver, you should **not configure `connectionTestQuery`** and instead let the pool use its default `Connection.isValid(...)` validation mechanism. This avoids unnecessary custom SQL validation queries.

Do not misunderstand: using a pool does not mean every single borrow must be pinged under all circumstances. Pools apply optimizations and validation policies to balance latency with safety, as well as keepalive on idle connections when configured.

**Do not build your own loop pinging all physical connections in the pool with `isValid`**, because the pool already owns their lifecycle and synchronization.

### 10.2. Important Yet Distinct Pool Settings

For HikariCP, configuration names to understand:

| Setting | Purpose |
| --- | --- |
| `validationTimeout` | Time limit allowed for pool validation (in **milliseconds**) |
| `connectionTimeout` | Time to borrow a connection from the pool before failing (milliseconds) |
| `maxLifetime` | Maximum lifetime of a physical connection in the pool |
| `idleTimeout` | Controls eviction of idle connections when pool conditions allow |
| `keepaliveTime` | Interval for pinging idle connections to reduce drops by infrastructure |
| `connectionTestQuery` | Custom validation SQL when truly needed; usually omitted if JDBC4 driver supports `isValid` |

Do not take `2000` from `validationTimeout=2000` and pass it into `isValid(2000)`; the first is **2,000 ms**, the second is **2,000 seconds**. Pools normally handle unit conversion and combine separate network timeouts.

With a good driver, configuring connection pool lifecycle/keepalive properly is usually more effective than adding another `connection.isValid` call inside every repository method.

### 10.3. Choosing `maxLifetime` Shorter Than Infrastructure Limits

If the database or infrastructure closes connections after a fixed duration, the pool should have a suitable retirement policy instead of letting stale physical connections linger too long. The pool can replace expired connections automatically.

However, max lifetime/idle timeout must be determined from actual deployment conditions, not copied from blog posts for every system. Observe database connection caps, firewall idle timeouts, pool sizing, failovers, traffic patterns, and validation error rates.

## 11. Error and Recovery Strategy After `isValid` Fails

An important question: **if `isValid` returns false, should you retry immediately on the same `Connection`?**

Usually, **no**. The connection could not be confirmed valid and may have corrupted protocol/session state. If using a pool, return/close the logical handle for the pool to manage and acquire a **new connection** for the next attempt according to the application's retry policy.

### 11.1. Retrying Only Makes Sense with Transaction Semantics

Suppose a balance update or order creation is executing:

~~~text
START TRANSACTION
UPDATE balances ...
network error occurs during COMMIT
~~~

On error, **do not automatically re-run the entire transaction without knowing whether the previous commit succeeded**. `isValid` after an error does not answer "did the previous transaction commit?"; it only checks whether the connection is currently valid.

A recovery strategy needs:

- Error classification for retryability (SQLState, vendor code, operation type).
- **Idempotency keys** or duplicate-write prevention when retrying critical requests.
- Understanding the indeterminate outcome of an in-flight commit.
- Letting the pool create a new connection if the old one suffered a protocol error.
- Using backoff and retry limits to avoid retry storms during database outages.

**Do not turn a passing `isValid` into a license to retry a failed transaction without considering atomicity.**

### 11.2. `SQLState` Aids Diagnosis but Is Not an All-Powerful Rule

`SQLException` provides:

~~~java
String sqlState = e.getSQLState();
int vendorCode = e.getErrorCode();
SQLException next = e.getNextException();
~~~

This is a snippet inside a `catch (SQLException e)`. Many drivers use SQLState class `08` to denote connection-related errors, though exact reporting and vendor codes depend on the driver. Never assume every `SQLException` is a network error.

Conversely, a `SQLException` caused by data violating a unique constraint does not automatically mean the connection must be discarded. Pools have logic to detect exceptions that render a connection unusable; do not override that mechanism with a blanket `catch`.

### 11.3. When `close()` Also Throws an Exception

`Connection.close()` declares `throws SQLException`. `try-with-resources` guarantees attempting to close the resource when leaving scope. If both a business error and a connection-close error occur, Java provides **suppressed exceptions**; do not inspect only the outermost exception and lose the root cause.

When using a pool, `close()` normally returns the handle; if an error occurs while returning to the pool, handle it per framework standards. Never swallow all errors and still report transaction success.

## 12. When Should Connection Health Be Checked in a Transaction?

### 12.1. Before the Transaction

When the pool lends a connection, validation can be helpful if the connection has been idle for a long time. Afterward, the application starts the transaction.

~~~text
borrow -> (pool validates if needed) -> begin transaction
                                  -> business SQL
                                  -> commit/rollback
                                  -> return connection
~~~

A reasonable check at the lifecycle boundary can catch stale sessions before business SQL hits an error. Yet there is **no 100% guarantee** because the network can drop after validation.

### 12.2. Inside the Transaction

Because a driver's validation query must execute **in the current transaction context**, inserting `isValid` repeatedly between operations can increase latency and make the transaction hold locks longer.

Do not use `isValid` as a heartbeat for long-running transactions. If a transaction must stay open for a long time, revisit business design/timeouts/connection ownership; long transactions typically carry risks beyond health validation.

### 12.3. When a Transaction Fails

After a severe `SQLException` in a transaction:

- Do not assume rollback can always succeed if the connection has lost connectivity.
- Do not try to keep using the connection just because `isClosed()` is still false.
- If commit status is indeterminate, reconcile with data/idempotency per business rules.
- Let the pool/driver decide whether to discard the physical connection and recreate the session.
- Add properly layered logging to distinguish DB outages from business constraint errors.

## 13. Testing: Do Not Mix Mock Unit Tests with Real Integration Tests

This lesson covers two testing tiers with distinct goals.

| Tier | What is tested? | Needs real database? |
| --- | --- | --- |
| Unit test with dynamic proxy | Code handling true/false/`SQLException`, closed state, negative timeout | **No** |
| Driver integration test | Driver actually sending a validation round trip and enforcing timeout | **Yes** |
| Pool integration test | Pool evicting stale connections and supplying fresh ones | **Yes** |
| Fault injection | TCP drop, DB restart, network partition, idle timeout | **Needs safe test infrastructure** |
| Production monitoring | Validation failure rate, borrow wait, failover, pool exhaustion | **Yes** |

### 13.1. Important Unit Tests

The proxy pattern in section 7 can be extracted into a test fixture. A test suite should cover:

1. `isClosed=false` and `isValid=true` in normal state.
2. Backend unreachable yet `isClosed=false`; `isValid=false`.
3. Driver probe throws `SQLException`; application does not report `VALID`.
4. `isValid(-1)` triggers `SQLException`.
5. `close()` is called on exiting `try-with-resources`.
6. After close, `isClosed=true` and `isValid=false`.
7. Connection is not reused after receiving an invalid/error result.
8. Timeout is passed **in seconds**, not confused with milliseconds.

**This only tests application logic**, and does not verify JDBC compliance of an external driver.

### 13.2. Practical Integration Tests

When a test database is available:

1. Open a connection using the production driver.
2. Verify `isValid(2)` returns true on a newly opened connection.
3. Trigger an authorized DB session close or connection kill in the **test environment**.
4. Verify the next `isValid(timeout)` call returns false or throws an error handled safely by code/pool.
5. Measure **actual elapsed time** and verify the driver/pool enforces the timeout reasonably.
6. Verify the old connection is not reused after a failed health check.
7. Acquire a new connection and confirm recovery once the DB returns.
8. Test open transactions or failover within test resource boundaries.
9. Verify health/liveness checks do not trigger retry storms or leak resources.

Never test TCP drops, DB stops, or session kills on production just to verify an example.

### 13.3. Do Not Infer Outage From a Single Unanswered Network Request

In distributed systems, a validation timeout can result from a network latency spike, server overload, or transient link instability. Therefore:

- **One failing physical connection** → do not reuse that connection until verified.
- **System-wide database service outage** → requires aggregated signals across multiple connections/requests/metrics, not a conclusion from a single probe.
- **Readiness/liveness** → use appropriate thresholds and backoff to avoid flapping instances between ready/not-ready on jitter.

In production designs, track disconnection durations, broken-connection rates, pool borrow latency, and SQLState error counts rather than logging a bare boolean.

## 14. Observability: What to Record When Validation Fails?

A useful health failure event might include:

~~~text
timestamp
pool_name
database_role_or_alias
validation_timeout_seconds
elapsed_ms
result = false | SQLException
sql_state (if available)
vendor_error_code (if available)
driver_version (at config/metadata level)
pool_active / pool_idle / pool_pending
~~~

This is an **illustrative telemetry schema**, not a default JDBC format.

Security rules:

- Do not log passwords, access tokens, or entire connection `Properties`.
- Be careful with JDBC URLs if they contain credentials/secrets/sensitive hostnames.
- Do not log every ping as an error if the pool performs frequent health checks; prefer counters, histograms, and rate-limited diagnostics.
- Do not use raw exception messages as metric labels with unbounded cardinality.
- Clearly distinguish **validation** failures from **business query failures**.

If using HikariCP, the pool already exports metrics covering borrow, active, idle, pending, and connection timeouts; leverage built-in integration metrics instead of opening extra connections just to measure health.

## 15. Common Mistakes and How to Fix Them

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using `!connection.isClosed()` as a health check | Locally unclosed does not prove network is alive | Use `isValid(timeout)` when a check is truly needed |
| Using `isValid(0)` to "not wait" | `0` means **apply no timeout** | Use an appropriate positive number of seconds |
| Passing `2000` to `isValid` thinking milliseconds | Becomes 2,000 seconds | Distinguish seconds timeouts vs. pool milliseconds |
| Using `isValid(-1)` | Invalid, throws `SQLException` | Validate timeout config beforehand |
| Treating `isValid(true)` as a guarantee the next query will run | TOCTOU: network state can change | Catch SQL errors at the real operation |
| Running `SELECT 1` manually in every repository | Redundant query, potentially non-portable | Let driver/pool use `isValid` |
| Pinging before every statement | Latency and DB load increase | Let the pool manage validation by lifecycle |
| Reusing a connection with `isValid=false` | No safety confirmation | Return/discard connection, borrow a new one |
| Putting every `SQLException` into "connection lost" | Includes data/schema/permission errors | Classify by SQLState/vendor/operation |
| Blindly retrying write transactions after network error | Can cause duplicate writes or double-commit effects | Business-level idempotency and recovery |
| Calling `isValid` inside a transaction as a continuous heartbeat | Costs I/O, runs in current transaction | Probe at reasonable boundaries |
| Setting `setNetworkTimeout` ignoring pool policy | Affects all DB requests/driver lifecycle | Configure at pool/driver level and test |
| Using a test double and claiming real DB is reachable | Mock only simulates state | Integration test with real driver/server |
| Not closing/returning connection after checking | Leaks pool slots/sessions | `try-with-resources` |
| Treating `isValid` as a permission or schema check | It only verifies connection validity | Dedicated readiness/business checks |
| Logging passwords during connection incidents | Leaks sensitive data | Structured logs with redaction |

## 16. Knowledge Check Questions

**Question 1.** Why is `connection.isClosed() == false` insufficient to conclude the DB is reachable?

**Answer:** `isClosed` describes the object's closed state and does not perform a mandatory database verification. Network/session loss can occur unbeknownst to the object; `isValid` asks the driver to verify via query or suitable mechanism.

**Question 2.** What unit does `connection.isValid(2)` use?

**Answer:** **Two seconds** for the validation operation per JDBC contract. Not two milliseconds.

**Question 3.** What does `isValid(0)` mean?

**Answer:** No timeout applied via this validation parameter. It does not guarantee immediate return; other driver/OS timeouts still apply.

**Question 4.** When the validation timeout expires before completion, what does `isValid` return per Javadoc?

**Answer:** `false`. When the timeout parameter is negative, the API specifies `SQLException`.

**Question 5.** May a driver implement `isValid` simply by reading an "unclosed" flag without checking the database?

**Answer:** It would not satisfy the real JDBC contract. The driver must send a query or use a mechanism that **genuinely verifies** the connection is still valid.

**Question 6.** Under which transaction does `isValid` execute its query?

**Answer:** If the driver uses a query to validate, that query runs in the connection's **current transaction context** per Javadoc.

**Question 7.** After `isValid(true)`, is an immediate `UPDATE` guaranteed to succeed?

**Answer:** No. Connection/network can fail between the two operations; business SQL must handle `SQLException` and transaction outcomes properly.

**Question 8.** When using HikariCP with a compliant JDBC4 driver, should you always set `connectionTestQuery=SELECT 1`?

**Answer:** No. HikariCP documentation recommends letting the pool use `Connection.isValid` by default when the driver supports the standard; custom queries are only for special requirements.

**Question 9.** Is `HikariCP.validationTimeout=2000` equivalent to `Connection.isValid(2000)`?

**Answer:** No. `validationTimeout` is in **milliseconds**; `isValid` is in **seconds**.

**Question 10.** If `isValid` returns false after a `COMMIT` lost network connectivity, can you be sure the `COMMIT` failed?

**Answer:** No. Validation only tests connection usability at call time; the previous transaction's outcome may be indeterminate. Reconcile/idempotency mechanisms are required.

**Question 11.** Does the mock `Connection` in section 7 prove a real JDBC driver enforces timeouts?

**Answer:** No. It tests application logic and result branches; only integration tests on a real driver/database test actual round trips and timeouts.

**Question 12.** Once a readiness check returns true, does the DB definitely have the right schema and full business permissions?

**Answer:** Not necessarily. `isValid` only confirms the connection, not tables, migrations, permissions, or other dependencies.

**Remember:** In modern JDBC, **`Connection.isValid(timeout)` is the standard API for checking a connection**, with `timeout` in **seconds** and non-negative. `isClosed` is not a health check; nor does `isValid` guarantee subsequent work will succeed. In production, prefer **pools/`DataSource`** to manage validation and lifecycle, apply appropriate timeouts, avoid redundant pings, always handle `SQLException` on business SQL, and never blindly retry non-idempotent transactions.

### Current Official Documentation and References

- [Oracle Java SE 26 — java.sql.Connection](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `isValid`, `isClosed`, `setNetworkTimeout`, transactions, and `close`.
- [Oracle Java SE 26 — java.sql.Statement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Statement.html): `setQueryTimeout` and execution timeouts.
- [Oracle Java SE 26 — DriverManager](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DriverManager.html): connections, login timeout, and service provider drivers.
- [Oracle Java SE 26 — DataSource](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/DataSource.html): JDBC connection source.
- [HikariCP — official configuration documentation](https://github.com/brettwooldridge/HikariCP): `validationTimeout`, `connectionTestQuery`, `keepaliveTime`, `maxLifetime`.
