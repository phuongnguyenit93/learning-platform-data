# Why Creating a New Connection for Each Operation Is Expensive in JDBC

In a Java application accessing a relational database through **JDBC (Java Database Connectivity)**, a data read or write operation is often very short: looking up an order, updating a payment status, or checking a record. If **each operation opens a new `Connection` with `DriverManager.getConnection(...)` and closes it immediately**, the program has to repeat the entire database session setup process.

This overhead can be larger than the SQL statement itself, especially when the application and the database server are on two different machines or when request traffic increases rapidly. That is why high-traffic systems often use a **connection pool** to reuse active connections.

The goal of this lesson is to distinguish **connection setup** cost from **query execution** cost, see the consequences of repeatedly opening connections at scale, and understand which part of the cost a pool helps reduce.

## 1. A `Connection` Is Not Just a Java Object

The JDBC call:

```java
Connection connection =
        DriverManager.getConnection(url, username, password);
```

returns a Java object implementing the `java.sql.Connection` interface. However, to return a usable object, the JDBC driver typically must create or establish an actual communication session with the database.

Depending on the database management system and driver implementation, a new connection may require:

1. **Parsing configuration:** checking the JDBC URL, port, driver parameters, and credentials.
2. **Locating the server address:** DNS resolution if the URL contains a hostname that has not yet been looked up or cached.
3. **Establishing transport:** creating a TCP connection or appropriate transport between the application and the database.
4. **Security negotiation:** performing a TLS handshake and verifying certificates if configured to use TLS.
5. **Authentication and session initialization:** exchanging credentials, checking permissions, and creating server-side session state.
6. **Preparing the connection for use:** applying the necessary session settings before executing SQL.

Not every driver performs all steps in the exact same order or with the same number of network round trips. DNS may be cached, TLS may have session resumption, and an embedded in-process database does not need a TCP connection. Even so, **opening a new physical connection usually takes much more work than reusing an already prepared session**.

### Lifecycle Illustration Without a Pool

```mermaid
sequenceDiagram
    participant App as Java Application
    participant Driver as JDBC driver
    participant DB as Database
    App->>Driver: getConnection(url, user, password)
    Driver->>DB: Establish transport / TLS (if configured)
    DB-->>Driver: Accept connection
    Driver->>DB: Authenticate, initialize session
    DB-->>Driver: Session ready
    Driver-->>App: Connection
    App->>DB: Execute SQL
    DB-->>App: Result
    App->>Driver: connection.close()
    Driver->>DB: End session / close connection
```

If the application calls `getConnection()` for *each* operation, the entire front part of the diagram may repeat multiple times within the same business request.

## 2. Types of Repeated Costs

| Cost Type | Where Does It Occur? | Why Does It Matter? |
| --- | --- | --- |
| **Network latency** | Exchanges between the Java process and the database during handshake, authentication, and session setup. | Multiple network round trips accumulate into response time, especially when the two systems are far apart. |
| **CPU and encryption** | Driver, TLS, authentication, and database software. | Continuously opening many connections creates extra work outside SQL, reducing capacity available for useful queries. |
| **Memory and session state** | Server resources, backend/thread/process, or per-connection state structures depending on the DB. | Many concurrent sessions increase server resource consumption. |
| **Connection count limits** | Configuration or serving capacity of the database and proxy. | Large bursts can hit the allowed connection ceiling. |
| **Connection cleanup** | Driver, network stack, server. | Closing a physical session also requires processing, releasing state, and potentially network exchanges. |
| **Application-side resources** | Sockets, buffers, driver objects, and lifecycle management work. | Continuously opening and destroying creates extra overhead, even when the SQL statement is very simple. |

There are two costs that are easy to confuse:

- **Connection cost:** the time and resources to make a session ready.
- **Query cost:** the time to send SQL, plan and execute, lock/wait if any, and receive results.

A very fast `SELECT` statement can still take a long time to wait if before each execution it is forced to open a new connection.

## 3. Direct Impact on Per-Operation Latency

Suppose an operation has an approximate duration:

```text
Without a pool:
  Total ≈ open connection + execute SQL + receive result + close connection

Pool with a ready connection:
  Total ≈ borrow connection + execute SQL + receive result + return connection
```

This is a breakdown for analysis, not a formula guaranteeing actual timing. Borrowing from a pool sometimes has to wait for an idle connection, validate the connection, or create a new connection if the pool does not have enough yet; closing a physical connection may also happen partly asynchronously.

### Hypothetical Numerical Example

Suppose each operation executes only one SQL statement and load is still low:

| Component | New Connection Every Time | Borrow Ready Connection |
| --- | ---: | ---: |
| Open physical connection | 20 ms | 0 ms |
| Borrow/return connection from pool | 0 ms | 1 ms |
| SQL and receive result | 5 ms | 5 ms |
| **Illustrative total time** | **25 ms** | **6 ms** |

Under the assumptions above, an operation can take **25 ms instead of 6 ms** even though the SQL statement does not change. This is an **example to understand the mechanism, not a benchmark result or a guaranteed improvement level**. Reality depends on the driver, network, TLS, SQL complexity, result size, and pool state.

If a processing flow calls three SQL operations and **opens three independent connections**, the setup cost may be paid three times. With the same prepared session, the processing flow can save a significant portion of this cost. When operations need the same transaction, there is also a business reason for them to share a single `Connection`.

## 4. Rising Request Volume Multiplies the Cost

Single-call latency is only one aspect. The problem becomes severe when hundreds or thousands of operations compete for connection resources at the same time.

As a hypothetical example, suppose an application receives **100 requests per second**, each performing **2 SQL operations**:

- If each operation calls `DriverManager.getConnection()` separately, the connection creation rate can reach **200 new connections per second** during steady load.
- If operations borrow a connection from a pool and return it immediately when done, the database does not necessarily have to receive 200 new session creations per second. Already opened physical sessions are reused across many requests over time.

The number of **connections created per second** differs from the number of **concurrently existing connections**. For instance, considering only the 20 ms setup time in the example above and a steady rate of 200 setups/second, on average about `200 × 0.020 = 4` tasks are in the *setup phase* at any given moment (by the average throughput–time relationship). This figure does not yet include SQL execution time, connection hold time, connection closing, or load spikes. It should not be confused with the pool size to configure.

### When Traffic Spikes Suddenly

A burst can cause batches of threads to open new connections simultaneously:

```mermaid
flowchart TD
    A[100 requests arrive almost simultaneously] --> B[100 calls to open a new connection]
    B --> C[Database must handle handshakes and authentication concurrently]
    C --> D{Still has capacity to accept?}
    D -- Yes --> E[Application runs SQL]
    D -- No --> F[Wait, timeout, or connection refused]
    G[Bounded pool] --> H[Request to borrow connection]
    H --> I{Idle connection available?}
    I -- Yes --> J[Reuse existing session]
    I -- No --> K[Wait within timeout limit]
```

A pool helps **limit the number of physical sessions** used by the application and turns sudden pressure spikes into an application-side connection wait queue. This mechanism can help the database avoid connection overload, but it does not make the database's SQL processing capacity infinite. If the request rate continuously exceeds processing capacity, users will still experience latency and timeouts.

### Total System-Wide Limit

Suppose a database allows at most 100 application connections, while a service runs 4 instances, each configured with a maximum pool of 30 connections. The potential total is:

```text
4 instances × 30 connections/instance = 120 connections
```

120 exceeds the limit of 100 even when each individual instance is operating normally. Besides the application's pool, there are also connections from administration tools, maintenance jobs, and other services. Therefore, **you must sum the pools across all instances**, leave sufficient headroom for other components, and plan for automatic replica scaling.

## 5. JDBC Code: Patterns That Cause Repeated Connection Creation

The example below illustrates a coding pattern that can cause overhead if the method is called continuously. Every time `countOrders(...)` is called, `DriverManager` opens a connection through a standard driver and closes it right after the query.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class DirectConnectionExample {
    public static long countOrders(
            String url,
            String user,
            String password,
            long customerId) throws SQLException {

        try (Connection connection =
                     DriverManager.getConnection(url, user, password);
             PreparedStatement statement =
                     connection.prepareStatement(
                             "SELECT COUNT(*) FROM orders WHERE customer_id = ?")) {

            statement.setLong(1, customerId);

            try (ResultSet result = statement.executeQuery()) {
                result.next();
                return result.getLong(1);
            }
        }
    }
}
```

This code is **not wrong regarding resource closing**: `try-with-resources` ensures closing `ResultSet`, `PreparedStatement`, and `Connection` even when an error occurs. The issue is that placing `getConnection()` inside a frequently called method can repeatedly incur session initialization costs.

When using `DriverManager.getConnection()` directly with a standard JDBC driver, `Connection.close()` usually closes the physical connection. `DriverManager` itself **does not include a built-in connection pool** to retain sessions for next time. Some systems have proxies or special mechanisms at a lower layer, but you should not assume that is available by default.

## 6. How Does a Connection Pool Reduce Overhead?

A **connection pool** manages a set of physical connections to the database and lets the application **borrow** them when needed. When work is finished, the application calls `close()` on the connection provided by the pool. With common pool implementations, this operation returns a valid connection to the pool for another request to reuse.

```mermaid
sequenceDiagram
    participant App as Request A
    participant Pool as Connection Pool
    participant DB as Database
    Note over Pool,DB: Physical connections are created upfront or on demand
    App->>Pool: dataSource.getConnection()
    Pool-->>App: Available connection
    App->>DB: SQL
    DB-->>App: ResultSet / result
    App->>Pool: connection.close()
    Note over Pool: Connection is returned to idle state
    participant App2 as Request B
    App2->>Pool: dataSource.getConnection()
    Pool-->>App2: Reuse idle connection
```

The difference is that **the lifetime of the handle borrowed by the application** can be short, while **the lifetime of the physical connection** spans across many borrows. The pool still has to create connections initially, when scaling up within limits, or when an old connection is broken/due for replacement. Therefore, pooling **reduces connection creation frequency in steady state**, rather than eliminating connection opening overhead completely.

### Switching to a Pooled `DataSource`

JDBC provides the `javax.sql.DataSource` interface to obtain a `Connection`. `DataSource` itself **does not have pooling by default**; you need to choose a pooled implementation, such as HikariCP.

In an application with a preconfigured pooled `DataSource`, query code can be written as:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class PooledConnectionExample {
    private final DataSource dataSource;

    public PooledConnectionExample(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long countOrders(long customerId) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(
                             "SELECT COUNT(*) FROM orders WHERE customer_id = ?")) {

            statement.setLong(1, customerId);

            try (ResultSet result = statement.executeQuery()) {
                result.next();
                return result.getLong(1);
            }
        }
    }
}
```

Compared to the `DriverManager` snippet, the SQL part is virtually unchanged. The difference is that `DataSource` is configured and shared within the application. Calling `connection.close()` is still **mandatory**; forgetting it can exhaust the pool because connections remain held in the borrowed state indefinitely.

Example of initializing a HikariCP pool (requires adding HikariCP and the appropriate JDBC driver to dependencies):

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

public class PoolSetupExample {
    public static void main(String[] args) throws Exception {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(System.getenv("JDBC_URL"));
        config.setUsername(System.getenv("DB_USER"));
        config.setPassword(System.getenv("DB_PASSWORD"));
        config.setMaximumPoolSize(10);

        try (HikariDataSource pool = new HikariDataSource(config)) {
            PooledConnectionExample repository =
                    new PooledConnectionExample(pool);

            System.out.println(repository.countOrders(123L));
            System.out.println(repository.countOrders(456L));
        } // Close the pool when the application actually terminates.
    }
}
```

The example assumes the environment variables, database, and `orders` table already exist. In a real web service, the pool is typically **initialized once in the application lifecycle** (or managed by the framework) and reused across many requests. Creating a new `HikariDataSource` inside **every request** loses the primary benefit of pooling.

## 7. A Pool Is Not a Solution for Every Performance Problem

A pool solves the cost of **managing and reusing connections**. It does not make slow queries fast on its own, does not replace index design, and does not guarantee correct transactions.

| Scenario | What Does a Pool Help With? | What Does a Pool Not Solve Automatically? |
| --- | --- | --- |
| Many small SQL queries, short connections | Reduces repeated session initialization. | SQL execution cost or transferring large result sets. |
| Sudden load spike | Limits physical connections, lets requests wait within bounds. | Database CPU, I/O, and locking capacity. |
| A SQL query running for tens of seconds | Can reduce initial connection opening cost. | The slow SQL itself and connection hold duration. |
| SQL waiting on locks | Manages the number of waiting connections. | Causes of lock/contention inside transactions. |
| Network loss or DB restart | Can detect, evict, and replace broken connections. | Preventing all errors in in-flight requests or guaranteeing instant failover. |

There are also cases of very small applications, running a single command a few times a day, where the simplicity of `DriverManager` can be appropriate. You need to consider **usage frequency, runtime, operational cost, and concurrent load**, rather than applying a pool out of habit.

## 8. When a Pool Is Misconfigured, Cost Can Turn Into a New Problem

A pool that is too small relative to the SQL workload being processed will cause requests to wait on `getConnection()`. Conversely, a pool that is too large can create too many sessions, consume resources, and make the database slower.

Common important parameters:

| Parameter | Meaning | If Configured Without Care |
| --- | --- | --- |
| Maximum size | Limit on physical connections held by the pool. | Too small: requests wait; too large: database session overload. |
| Idle connection count | Number of sessions kept ready for reuse. | Too many holds unnecessary resources; too few can increase new creations as load rises. |
| Borrow wait timeout | How long a request is allowed to wait for an idle connection. | Too long hangs requests; too short easily times out during normal fluctuations. |
| Maximum lifetime | When a connection should be replaced. | May retain overly old sessions or cause too frequent replacement churn. |
| Idle timeout | When underused connections are allowed to be reclaimed. | Improper values let dead connections linger or cause high churn. |
| Validity check | How broken connections are detected before/after borrowing. | Risk of stale connection errors or unnecessary validation overhead. |

Parameter names, time units, and interactions between them depend on the pool library. You should not infer that settings with similar names across different pools behave identically.

### Pool Exhaustion From Holding Connections Too Long

A connection should only be borrowed when DB access is needed and returned early after the operation completes. The following example holds a connection unnecessarily while calling another service:

```java
try (Connection connection = dataSource.getConnection()) {
    // Execute a database query.
    // Then call an HTTP API taking several seconds even though DB is no longer needed.
    // While waiting for HTTP, the connection remains occupied.
}
```

If you do not need to maintain a transaction or consistency across steps, finish the query, close the JDBC resources, and only then move on to unrelated work. Borrowing a connection too early or returning it too late causes pool waiting even when the database is not busy running SQL.

For a transaction that genuinely requires multiple SQL steps, you must keep the same connection until `commit()` or `rollback()`; you must not return the connection to the pool mid-transaction just to reduce resource hold time.

### Do Not Arbitrarily Share a Single `Connection` Across Requests

A pool is designed to share the **connection provider** (`DataSource`); it does not mean requests can concurrently use **the same `Connection` object**. Mixing queries, transactions, or session state across threads can cause hard-to-reproduce bugs.

## 9. How to Measure to Confirm Overhead in a Real System

Do not just measure a SQL query after already connecting and conclude that JDBC operations are fast. You need to clearly separate session creation time, pool wait time, and SQL execution time.

Useful measurements:

1. **`DriverManager.getConnection()` duration:** measure when creating a new physical connection in a representative test environment.
2. **`dataSource.getConnection()` duration:** measure both when an idle connection is available and when waiting is required; this value is not synonymous with network handshake time.
3. **End-to-end operation latency:** measure from the start of request handling until results are received and resources are released.
4. **New connections per second:** observe whether frequent connection creation/destruction cycles occur.
5. **Pool active/idle/pending counts:** track how many connections are in use, idle, and how many requests are waiting.
6. **DB server metrics:** concurrent connections, CPU, memory, authentication rate, lock state, and SQL execution time.
7. **Latency percentiles (p95/p99):** evaluate impact on slow requests during load spikes, not just the average.

When comparing two approaches, keep the same SQL set, data, TLS configuration, concurrent request count, and network environment. Observe both **newly started pool** and **warmed-up pool** states; run multiple rounds to distinguish cache effects from pre-established connections. You must check throughput, error rate, and server load alongside latency, because optimizing one metric can worsen another.

## 10. Common Misconceptions

**“`Connection` is just a Java object; creating a new one is negligible.”** — The object is the API surface; the driver usually needs transport and server state behind it. The major cost lies in this step.

**“Closing a `Connection` is wasteful, so keep it forever.”** — No. In pooled code, calling `close()` at the right time is usually the action of **returning the connection to the pool**. Not closing is a common cause of pool exhaustion.

**“Using `DataSource` gives you a pool by default.”** — No. `DataSource` is an interface; pooling depends on the implementation and configuration.

**“A 100-connection pool is definitely twice as fast as a 50-connection pool.”** — No. More connections can increase CPU, I/O, and lock contention on the DB. The optimal level depends on query types and server capacity.

**“With a pool, there are no timeouts or connection errors.”** — No. A pool can run out of connections, old connections can break, the network can drop, or the database can lack capacity. Applications still need to handle `SQLException`, timeouts, controlled retries, and appropriate rollbacks.

**“With a pool, every query is automatically in the same transaction.”** — No. Each connection borrow is one usage turn; transactions must be explicitly managed on the appropriate connection. Multiple borrows are not implicitly in the same transaction.

## 11. Practice Exercises and Thought Questions

1. **Find connection open count:** an API calls three repository methods, each using `DriverManager.getConnection()`. If the API receives 50 requests/second and all three methods are always called, how many new connection opens occur per second? Under the assumptions, the answer is **150**.
2. **Analyze latency:** opening a new connection takes 15 ms, SQL takes 4 ms, while borrowing/returning an idle connection takes 1 ms. For an independent operation ignoring other costs, calculate the corresponding times for both approaches. The answer is **19 ms** versus **5 ms**.
3. **Calculate total limit:** deploying 5 instances with a maximum pool of 25 connections/instance; the theoretical total demand is **125 connections**. Check whether the DB still has enough connections for other applications, administration, and background jobs.
4. **Identify pool leak:** a service has `maximumPoolSize = 10`; after a few minutes, all requests start waiting on `getConnection()` while SQL activity on the database is low. Look for places that borrow a connection and forget `close()` or hold the connection while performing non-database I/O.
5. **Design a measurement:** run the same set of queries with two versions using `DriverManager` and a pool. Collect connection creation time, p95 request latency, pool active/idle/pending counts, and database session count; explain the differences.

## Key Takeaways

- Every time a new JDBC connection is opened, it may have to establish transport, security, authentication, and session state before running SQL.
- Doing that for every operation causes repeated overhead that increases latency and can put heavy load on the database as request volume grows.
- A connection pool **reuses physical sessions**: the application borrows a connection for work and then calls `close()` to return it to the pool.
- `DriverManager` does not provide built-in pooling; `DataSource` only has pooling when implemented/configured with an appropriate pooling mechanism.
- A pool needs bounded sizing, timeout management, and monitoring under real load. An oversized pool, long-held connections, or missing `close()` calls can all cause bottlenecks.
- The clearest benefits usually appear in applications with many small, repeated database operations; measure latency, throughput, and database resources to confirm in your specific system.
