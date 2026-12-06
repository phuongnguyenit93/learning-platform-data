# Connection Establishment Costs and the Role of Connection Pools

A Java service may need hundreds or thousands of database queries per second. If every query opens a new physical connection, authenticates, executes SQL, and then disconnects, session setup time and resource overhead can account for a significant share compared to the actual data read/write work. A **connection pool** solves this problem by maintaining a set of reusable connections and lending them to threads of work for as long as needed.

However, a pool does not turn the database into an infinite resource. Too small a pool causes many requests to wait; too large a pool can overload the DBMS with too many concurrent sessions and queries. Good design requires understanding **connection establishment cost**, **connection hold time**, **system-wide connection budgets**, and **transaction lifecycles**.

This lesson belongs to the **Connections and Resources** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. In the context of Java persistence, connection management must go hand in hand with transaction design, connection error handling, credential security, performance monitoring, and resilience when the database encounters failures.

## 1. Learning Objectives

After studying, you can:

1. Identify the steps that make establishing a physical JDBC connection more expensive than reusing an already open connection.
2. Distinguish between a physical connection, a logical connection borrowed from a pool, a DBMS session, and a transaction.
3. Explain the mechanisms of borrowing, returning, validating, and replacing connections in a pool.
4. Choose pool limits based on concurrent load, connection hold time, and database session budgets.
5. Use `DataSource`, `try-with-resources`, and JDBC transactions to avoid leaks or holding connections for too long.
6. Distinguish connection acquisition timeout, network connect timeout, statement timeout, and lock wait timeout.
7. Recognize pool exhaustion, dead connections, long transactions, replica scaling effects, and risks when using connection proxies.

## 2. What Does Connecting to a Database Actually Involve?

When Java calls:

~~~java
Connection connection = DriverManager.getConnection(url, user, password);
~~~

the driver needs to establish a **physical connection** to the DBMS, unless an underlying proxy layer or reuse mechanism has already done that part. Depending on the database type, driver, TLS, and network path, the process may include:

1. Resolving the server address: host configuration, DNS, cluster endpoint, or routing to the appropriate node.
2. Establishing the network connection, usually TCP or a supported transport.
3. Negotiating TLS if enabled or required.
4. Performing the protocol handshake, user authentication, and database selection.
5. Setting up the *session*, initial properties, and server resources serving the connection.
6. Returning a JDBC `Connection` object so the application can send statements.

~~~mermaid
sequenceDiagram
    participant App as Java application
    participant Driver as JDBC driver
    participant DB as Database
    App->>Driver: Open physical connection
    Driver->>DB: Network connect / TLS (if used)
    DB-->>Driver: Handshake and authentication
    Driver->>DB: Session setup
    DB-->>Driver: Session ready
    Driver-->>App: JDBC Connection
    App->>DB: Execute SQL
    DB-->>App: Result
    App->>Driver: close()
    Driver->>DB: Close physical connection (no pool)
~~~

Each step can incur **latency** and **resource cost**. For example:

- Network and TLS handshakes may require multiple network round trips. With a remote DB, network latency is added to connection opening time.
- Authentication and session creation consume CPU; the server may need to allocate memory or execution structures. Traditional PostgreSQL binds each client connection to a backend process; many other DBMSs have different resource architectures.
- Continuously opening and closing increases connection-control operations and can create load spikes when many requests arrive simultaneously.
- Once the connection is ready, **each query still has its own network and SQL execution cost**; the pool only reduces the repeated cost of **establishing/closing connections**, without bypassing SQL execution.

Do not claim "opening a connection always takes X milliseconds": the cost varies by server, network, certificates, authentication configuration, and current load. Measure in a real environment with the actual DBMS and deployment architecture.

### 2.1. Distinguishing Connection, Session, and Transaction

| Concept | Role | Lifecycle |
|---|---|---|
| **Physical connection** | Communication channel between client/proxy and DBMS | Created, reused, or closed when broken/expired |
| **DB session** | Server context bound to a connection or proxy mechanism | Can store session state such as config variables, prepared statements, temporary tables |
| **Logical connection / lease** | Right to use a connection granted by the pool to a piece of code | Begins when `getConnection()` succeeds, ends on `close()` |
| **Transaction** | Group of operations with commit/rollback boundaries | May include multiple SQL statements on the same connection; ended as soon as possible |
| **Statement / ResultSet** | Objects executing SQL and reading results | Should be closed immediately when done |

In the typical synchronous JDBC model, SQL statements of a transaction use the same `Connection`. A connection can serve **multiple consecutive transactions**, but that does not mean multiple concurrent threads are allowed to arbitrarily share that connection.

**Do not equate "having a Connection object" with "owning a new physical connection."** When using a pool, the returned object may be a wrapper/proxy; `close()` usually ends the borrow and returns the physical connection to the available pool.

## 3. How Does a Connection Pool Work?

A pool maintains up to a configured number of physical connections and manages sharing them over time. Common components include:

- **Idle connections:** connections ready for the next request.
- **Active/in-use connections:** connections currently borrowed by the application.
- **Pending/waiting requests:** `getConnection()` calls that must wait because no idle connection is available and the pool has reached its limit or has not finished creating a connection.
- **Acquisition timeout:** maximum time to wait for the pool to grant a connection.
- **Lifecycle maintenance:** detecting dead connections, closing connections that are too old or no longer needed, and creating replacement connections within configured limits.

~~~mermaid
flowchart LR
    A["Java request / job"] --> B["DataSource / pool"]
    B --> C{"Idle connection available?"}
    C -->|Yes| D["Borrow connection"]
    C -->|"No; capacity to create"| E["Open physical connection"]
    E --> D
    C -->|"At limit"| F["Wait in queue"]
    F -->|"Connection returned"| D
    F -->|"Timed out"| G["Acquisition timeout"]
    D --> H["Execute SQL / transaction"]
    H --> I["close() returns lease"]
    I --> B
~~~

The diagram describes general behavior; a specific pool may proactively pre-create connections, maintain a minimum level, or use its own queuing algorithm.

### 3.1. What Does Reuse Help With?

Without a pool, an API running three queries and opening an independent connection each time may repeat the connect–authenticate–close cycle three times. With a pool, the API can borrow one connection, run all three queries within the appropriate scope, and return it for another request to use. The next borrow typically skips the network handshake and re-authentication.

Key benefits:

- Reduces connection-opening latency for repeated requests.
- Reduces session creation/destruction frequency on the DBMS.
- **Limits the number of open connections** from an application to the DBMS.
- Enables control over wait timeouts, connection health, and maximum connection count.
- Provides observability signals of load pressure such as active, idle, pending, and wait time.

A pool does not make slow queries algorithmically faster. If a SQL statement lacks an index, scans many pages, or waits long on locks, it still occupies a connection while running.

### 3.2. Why Is an Oversized Pool Also Harmful?

Every physical connection carries a cost on the DBMS. Too many concurrent connections can lead to:

- Increased memory and processing resource consumption for sessions/backends.
- Many concurrent SQL statements competing for CPU, I/O, buffer cache, and locks.
- Increased context switching and longer average execution times.
- Hitting `max_connections` or connection thresholds of a managed DB service.
- When the DB slows down, more connections hold queries longer, further increasing queues and system load.

**A pool is a contention limiter**, not merely a connection cache. Increasing `maximumPoolSize` may reduce pool wait time in the short term while increasing query duration and errors on the DB.

## 4. Quantitative Example: Connection Establishment Cost

Suppose a request executes a single SQL statement with illustrative costs:

| Component | Assumed value |
|---|---:|
| Physical connection setup, authentication, and session prep | 25 ms |
| SQL execution and receiving results | 8 ms |
| Closing physical connection | 2 ms |

If every request opens a new connection, the cost excluding other Java processing time is roughly:

~~~text
No pool: 25 + 8 + 2 = 35 ms
~~~

If an already open connection is borrowed and the borrow/return overhead is around 0.2 ms in this example:

~~~text
Idle pool: 0.2 + 8 = 8.2 ms
~~~

These are **assumed numbers for explanation**, not a benchmark or a promise of reducing 35 ms to 8.2 ms in every system. With a pool, a request may also have to **wait** if no idle connection is available. In that case, the data-processing time seen by the user is:

~~~text
Request DB time ≈
    wait to acquire connection
  + connection usage time (SQL, lock wait, transaction)
  + related driver / network work
~~~

When the pool is saturated, **connection wait time can far exceed connection setup cost**. That is why observing the two components separately is more important than looking only at total endpoint latency.

## 5. Using a Connection Pool in Java

### 5.1. Using `DataSource` Instead of Opening New Connections in Every Repository

`javax.sql.DataSource` is the standard interface for an application to obtain a connection. A pool is a concrete implementation of `DataSource`; Java also has non-pooling `DataSource` implementations, so calling `getConnection()` alone does not prove connection reuse.

Example of a JDBC repository that only knows about `DataSource`:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean exists(long customerId) throws SQLException {
        String sql = "SELECT 1 FROM customers WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, customerId);

            try (ResultSet rows = statement.executeQuery()) {
                return rows.next();
            }
        }
    }
}
~~~

If `dataSource` is configured with a pool, `Connection.close()` in `try-with-resources` usually **returns the connection to the pool**, rather than closing the socket immediately. The physical connection remains managed by the pool and can be used for the next request.

The snippet also closes `ResultSet` and `PreparedStatement` in the proper order. Do not keep a `ResultSet` or connection-dependent stream after the connection has been returned; late read operations may fail or hold the connection open unintentionally.

### 5.2. Illustrative Configuration with HikariCP

HikariCP is a popular JDBC pool library in the Java ecosystem. The values below **only illustrate syntax and units**; they must be measured and checked against the real DBMS:

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import javax.sql.DataSource;

public final class DatabaseConfig {
    public static HikariDataSource createDataSource() {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(System.getenv("APP_DB_URL"));
        config.setUsername(System.getenv("APP_DB_USER"));
        config.setPassword(System.getenv("APP_DB_PASSWORD"));

        config.setMaximumPoolSize(16);    // Max 16 physical connections.
        config.setMinimumIdle(4);         // Try to maintain 4 idle connections.
        config.setConnectionTimeout(3000); // Wait up to 3,000 ms to borrow.
        config.setValidationTimeout(1000); // Connection check timeout.
        config.setIdleTimeout(600000);     // 10 minutes for excess idle connections.
        config.setMaxLifetime(1800000);    // Configured max lifetime 30 minutes.

        return new HikariDataSource(config);
    }
}
~~~

Here, the `HikariDataSource` object must be created once per application lifecycle (or according to an explicit configuration decision), shared with repositories, and then **the pool closed when the application shuts down**:

~~~java
try (HikariDataSource pool = DatabaseConfig.createDataSource()) {
    CustomerRepository repository = new CustomerRepository(pool);
    boolean found = repository.exists(42L);
    System.out.println(found);
}
// pool.close() releases the managed physical connections.
~~~

The `try-with-resources` example above represents the **entire application lifecycle in miniature**. In a real web service, the pool typically lives for the entire time the service is running and is closed by a shutdown hook or container/framework; do not create and close an entire pool on every request.

Some configuration notes:

- `maximumPoolSize` caps the number of physical connections managed by the pool, including active and idle.
- `minimumIdle` is the target number of idle connections to maintain; some implementations default to keeping a near-fixed-size pool when this target is not configured.
- `connectionTimeout` in HikariCP is the wait time to **borrow a connection**; it does not directly set a SQL execution limit.
- `validationTimeout` applies when checking connections; checking and evicting broken connections depends on how the pool operates.
- `idleTimeout` usually applies to **idle connections exceeding the minimum**, subject to library limits and policies; it is not a guarantee of closing at an exact moment.
- `maxLifetime` rotates connections over their lifecycle; a currently borrowed connection is normally not yanked away from code just for reaching the age threshold, but is handled upon return.
- The time unit in the setters above is **milliseconds**. Configuration names and limits may differ when using Spring Boot properties or different library versions.

In real systems, credentials should be retrieved from a secret store/appropriate configuration manager; avoid printing password values to logs, and establish a process to refresh credentials upon rotation.

### 5.3. Transaction Boundaries with Pooled Connections

A multi-step business operation requiring atomicity must use the **same connection within one transaction**. For example, transitioning an order to paid status:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderPaymentService {
    private final DataSource dataSource;

    public OrderPaymentService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void markPaid(long orderId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            boolean oldAutoCommit = connection.getAutoCommit();
            try {
                connection.setAutoCommit(false);

                try (PreparedStatement statement = connection.prepareStatement(
                        "UPDATE orders SET status = 'PAID' "
                      + "WHERE id = ? AND status = 'PENDING'")) {
                    statement.setLong(1, orderId);
                    if (statement.executeUpdate() != 1) {
                        throw new IllegalStateException(
                            "Order missing or not pending");
                    }
                }

                // Mandatory SQL statements belonging to the same business operation run here.
                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            } finally {
                connection.setAutoCommit(oldAutoCommit);
            }
        }
    }
}
~~~

This is an example of **connection and transaction lifecycles**; real payment systems require additional auditing, idempotency handling, external payment states, and appropriate business logic.

Remember:

- `getConnection()` starts the borrow duration; `close()` ends the borrow.
- `commit()` or `rollback()` ends the transaction, but **does not automatically return the connection to the pool** if the JDBC object is still held.
- Do not make slow network API calls, wait for user input, or perform unnecessary heavy CPU processing while a connection/transaction is still held.
- Session changes such as `autoCommit`, isolation, `readOnly`, schema, or DB-specific variables must be restored according to the pool/transaction manager policy. Do not assume arbitrary session changes are automatically reset by the pool.
- When cleanup fails, do not mask the original error; the simplified example above may need a dedicated transaction management layer to handle all connection reset errors.
- With Spring/JPA, a transaction manager may borrow and hold a connection for the scope of `@Transactional`; repository code should not manually open transactions in conflict with how the framework manages them.

## 6. Pool Sizing: How Many Maximum Connections Should Be Set?

There is no fixed formula like "pool equals twice the CPU count" that fits every system. A starting approach is to measure **request throughput needing the DB** and the **average time a request holds a connection**.

By Little's Law in steady state:

\[
L \approx \lambda \times W
\]

Where:

- \(L\): average number of active borrowed connections.
- \(\lambda\): connection borrows per second (not necessarily equal to HTTP requests per second if one request borrows multiple times).
- \(W\): average connection hold time in seconds, from successful borrow to return.

For example, a service at peak hour has about **250 borrows/second**, and each borrow holds the connection for an average of **40 ms**:

\[
L \approx 250 \times 0{,}04 = 10
\]

The result of 10 is an **estimated average concurrency**, not the optimal `maximumPoolSize`. Load spikes, long-tail distributions, lock-waiting transactions, and DB variability can push the required level higher. You can test a suitable range of values in a load-testing environment, such as **12–20** in this illustrative scenario, then compare pool wait time, throughput, and SQL latency. This is not a default recommendation for all applications.

### 6.1. The Connection Budget Is Shared Across the Entire DB

Suppose:

~~~text
DB limit for application sessions (after reserving admin/overhead): 90
Service A: 3 replicas × maximumPoolSize 20 = max 60
Service B: 2 replicas × maximumPoolSize 15 = max 30
Theoretical total max = 90
~~~

At this level, the pool budget is already full and **there is no room left** for operational tools, migrations, or new scenarios if reserves were not properly accounted for. When autoscaling increases Service A to 5 replicas, the theoretical total jumps to **130**, exceeding the 90 budget even though each pool is configured to "only 20."

Be sure to account for:

- All instances/replicas across every service and worker.
- Separate pools for read/write, tenants, shards, or databases.
- Migration, administration, and monitoring jobs.
- Proxy connections and direct connections bypassing the proxy.
- Necessary reserve capacity for operations and incident recovery.

**The sum of pool limits may exceed the actual number of connections currently in use**, but you should never rely on the assumption that pools will never fill up simultaneously. Budget for peak load and autoscaling scenarios.

### 6.2. Measure Bottlenecks Before Increasing the Pool

| Observation | Likely possibility | Investigation direction |
|---|---|---|
| Pool `active` near max, `pending` rising | Pool is saturating | Measure connection hold time, slow SQL, long transactions |
| Pool `active` high, DB CPU/I/O also saturated | DB may be the bottleneck | Optimize queries/indexes, reduce queries, consider concurrency limits |
| Pool `active` high, but DB doing little work | Connections held during Java processing/network waits | Look for long transactions or connection leaks |
| Pool still has plenty of `idle`, but API is slow | Bottleneck may be in queries, network, or other logic | Trace SQL and requests instead of enlarging the pool |
| Multiple services opening pools simultaneously after restart | Connection storm and concurrent authentication cost | Staggered startup, total connection limits, retry with backoff |
| DB reports too many connections | Cluster-wide budget is misconfigured | Recalculate replicas, pools, background jobs, and reserves |

Identify the true bottleneck before tuning `maximumPoolSize`. A larger pool can **queue more work onto the DB** and slow down the entire system.

## 7. Timeouts and Common Errors

### 7.1. Connection Acquisition Timeout Differs from Network Connect Timeout

Code can fail right at `dataSource.getConnection()` for multiple reasons:

- No idle connection is available and the pool has reached maximum capacity: **acquisition timeout**.
- The pool tries to create a new connection, but the DB is slow, the host is unreachable, or TLS/authentication fails: **connection establishment failure/timeout**.
- An old connection has died and is unusable, requiring the pool to validate and replace it: may incur waiting or error depending on policy.
- The DBMS rejects new connections due to session limits or access policies: server/driver error, which may be wrapped as a connection-level error.

Do not assume every error at `getConnection()` means the pool is too small. Log the error code, cause chain, pool metrics, and DB status at the time of occurrence.

### 7.2. SQL Execution Timeout and Lock Wait Timeout

Once a connection is borrowed:

- `Statement.setQueryTimeout(...)` can request a SQL execution time limit depending on the driver.
- The DBMS may provide `statement_timeout` or an equivalent concept.
- Waiting for a lock while another transaction is writing may have a separate limit, such as PostgreSQL's `lock_timeout`.
- A transaction manager may impose a limit on the entire transaction.
- A network/socket timeout may reflect lost communication rather than directly indicating slow SQL.

If a transaction waits 20 seconds on a lock, the connection is held throughout that duration, simultaneously increasing the number of waiters in the pool. Therefore, when `getConnection()` timeouts occur on other endpoints, the root cause may lie in **long transactions or lock waits** on the endpoints holding connections.

### 7.3. Connection Loss and Uncertain COMMIT State

If a connection drops during a transaction, rollback and close resources as allowed by driver state. If the network breaks **after the client sends COMMIT but before receiving the result**, the application may not know whether the server committed.

A pool cannot solve the **ambiguous commit** problem. For critical business operations, you need unique operation IDs, data constraints, idempotency, and a reconciliation procedure before retrying. Never use a connection retry loop to automatically re-submit a payment transaction without verifying the outcome.

## 8. Managing Connection Lifecycle and Pool Health

### 8.1. Idle, Maximum Lifetime, and Server-Closed Connections

A connection unused for a long time may be closed by the DBMS, firewall, proxy, or network device. A heavily reused connection may also need replacement when credentials, topology, or server policies change.

Pools typically support:

- **Idle eviction:** reducing idle connections above the target minimum.
- **Maximum lifetime:** rotating connections after a configured age.
- **Health check/validation:** avoiding handing a dead connection to the application.
- **Keepalive while idle:** where supported, checking or maintaining idle connections to reduce the risk of silent drops.
- **Retirement:** marking a connection not to be reused upon return if it is past age or broken.

Do not set `maxLifetime` higher than every infrastructure connection-age limit without understanding the mechanism: a connection could be severed by the server right before the pool plans to replace it. However, **setting the time too short** also causes excessive connection creations and defeats the benefit of reuse.

Thresholds to align include timeouts of the database, proxy/load balancer, TLS settings, and pool implementation. Ensure monitoring is in place to catch abnormal connection errors after configuration changes.

### 8.2. Connection Leaks and Excessive Borrow Time

A **connection leak** occurs when code borrows a connection and fails to return it—for example, an exception branch does not close the `Connection`. After enough leaked borrows, the pool is exhausted and new requests only wait and time out.

~~~java
// Wrong: may fail to return connection if executeQuery() throws an error.
Connection connection = dataSource.getConnection();
PreparedStatement statement =
    connection.prepareStatement("SELECT * FROM customers");
ResultSet rows = statement.executeQuery();
// No finally/try-with-resources to close.
~~~

The fundamental fix is using `try-with-resources` or a reliable transaction manager. However, **not every long-held connection is a leak**: a long-running report may be legitimate yet still put pressure on the pool. Distinguish them using traces and business intent.

Some pools support suspected leak detection by logging a stack trace when a borrow exceeds a threshold. That signal aids investigation, but by itself does not prove a real leak and does not replace closing resources.

### 8.3. Session State Leaking Across Borrows

Connection reuse carries a risk: session state from a previous request can affect the next request if not properly reset.

Types of state to consider:

- `autoCommit`, isolation level, `readOnly` mode, catalog/schema.
- Session variables, time zone, locale, or tenant context.
- Temporary tables, session-level locks, and session-bound prepared statements.
- Open transactions left behind because code forgot to rollback.
- Session-level security settings, such as variables used for row-level security in supporting DBMSs.

A JDBC pool can track and reset certain standard JDBC properties, but **it does not guarantee clearing every DBMS-specific change**, especially `SET` statements issued directly via SQL. The application must adhere to the pool and transaction manager contracts and choose transaction-scoped session settings when appropriate.

In multi-tenant systems, leaked session context can cause **cross-tenant data isolation** bugs, not just performance degradation. Access controls must still reside in the security design; do not simply trust the pool to hand out a "fresh connection" every time.

## 9. Pools, Transactions, and Java Frameworks

### 9.1. Spring and JPA

In Spring/JPA, applications usually do not call `Connection.close()` directly in every repository. The transaction manager borrows a connection from the pool, uses it within the transaction scope, and returns it according to the framework-managed lifecycle.

Example:

~~~java
@Service
public class InvoiceService {
    private final InvoiceRepository repository;

    public InvoiceService(InvoiceRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void approveInvoice(long invoiceId) {
        Invoice invoice = repository.findById(invoiceId)
            .orElseThrow();
        invoice.approve();
        // SQL generated within the transaction is managed by the framework.
    }
}
~~~

You must understand the actual transaction manager and ORM configuration. `@Transactional` can keep a connection held while Java performs non-DB work; exact connection acquisition and release timing also depends on the framework's acquisition/release mode.

Common mistake: putting HTTP calls, queue waits, large file reads, or email sending inside a `@Transactional` method. This can prolong transactions and connection hold times. Structure transaction boundaries tightly around DB operations requiring consistency.

### 9.2. Asynchrony and Execution Threads

A standard JDBC connection is not an object to pass arbitrarily across threads and use concurrently. Nor does a transaction on one thread automatically propagate to another thread just because calls share the same `DataSource`.

With `CompletableFuture`, `@Async`, or background workers, clarify transaction and connection ownership for each task. A large batch of tasks can simultaneously request connections and fill the pool even when HTTP traffic has not increased. Application-layer concurrency limits and DB capacity must be designed together.

For reactive applications, reactive driver connection pools differ from JDBC pools. Do not directly apply JDBC blocking/thread assumptions or the `DataSource` API to reactive protocols.

## 10. Proxies and Multi-Tier Connection Pooling

When multiple application instances connect to the same DB, an additional proxy or server-side pool layer may be introduced:

~~~text
Java replicas
    |
    +-- JVM A: JDBC pool (max 20)
    +-- JVM B: JDBC pool (max 20)
    +-- JVM C: JDBC pool (max 20)
    |
Database connection proxy (if deployed)
    |
Database server and backend sessions
~~~

For example, in the PostgreSQL ecosystem, **PgBouncer** is a commonly used connection pooler/proxy. Pool modes have major differences:

- **Session pooling:** a backend connection is typically bound to a client for the entire session; many session features work more naturally, but backend sharing across clients is limited.
- **Transaction pooling:** a backend connection is borrowed per transaction and returned after the transaction ends; it can serve many client connections with fewer backends under suitable workloads.
- **Statement pooling:** limits scope accordingly; imposes restrictions on transactions and session state, requiring careful consultation of the tool's exact documentation.

With transaction pooling, **a client connection may not stay pinned to the same backend session after each transaction**. This can affect temporary tables, session variables, session-level advisory locks, prepared statements, and session-dependent features. Prepared statement support also depends on proxy and driver versions/configurations; do not assume it is always forbidden or always supported.

Having a proxy **does not** mean eliminating the Java-side pool. The JDBC pool still bounds application concurrency and reduces client connection creation overhead. However, concurrency budgets and timeouts must be designed across both layers to avoid hidden queuing.

## 11. Observing and Tuning in Operations

A system with a healthy pool needs metrics to assess status during loaded periods:

| Metric | Purpose |
|---|---|
| Connections active / idle / total | Know how much of the pool is in use and whether there is slack or exhaustion |
| Threads/requests pending acquisition | Know how many requests are waiting for the pool |
| Acquisition time p50/p95/p99 | Measure latency to obtain a connection, distinct from SQL execution time |
| Connection usage/hold time | Measure how long connections are borrowed; detect long transactions |
| Connection creation time / failures | Detect slow authentication, network issues, DB limits, and failed connections |
| Leak suspicion logs | Trace code paths holding connections for a long time |
| DB active sessions, CPU, I/O, memory | Assess whether the DB can accept additional concurrency |
| Query duration, lock wait, deadlock | Distinguish slow SQL from contention waits |
| Application p95/p99 and throughput | Assess impact on user experience |

A common diagnostic flow:

~~~mermaid
flowchart TD
    A["Slow API or getConnection timeout"] --> B{"Pending acquisition rising?"}
    B -->|No| C["Check queries, network, application logic"]
    B -->|Yes| D{"Active connections near max?"}
    D -->|No| E["Check connection create/validate, DB/network errors"]
    D -->|Yes| F["Measure hold time, SQL, transactions, lock waits"]
    F --> G{"Does DB have spare capacity?"}
    G -->|No| H["Optimize queries, limit concurrency, shed load"]
    G -->|Yes| I["Test pool sizing via load measurement"]
~~~

The chart depicts an investigative sequence. For example, rising pending counts can also occur because the DB rejects new connections, and multiple bottlenecks can happen simultaneously.

### 11.1. What Should Load Testing Measure?

When changing `maximumPoolSize` from 10 to 20, measure under comparable conditions:

1. Actual throughput and API p95/p99 latency.
2. Acquisition time and pending requests at the pool.
3. SQL latency, locks, CPU/I/O, and session counts on the DB.
4. Failed requests, connection creation errors, and transaction rollbacks.
5. Impact on **other** services sharing the same DB.

If pending drops while SQL p99 spikes and DB CPU hits the ceiling, a larger pool may degrade overall experience. If the DB still has spare resources, queries are fast, and pending accounts for most of the latency, increasing the pool may help. Base decisions on real load data.

### 11.2. Re-evaluate When Scaling or Failing Over

Pool sizing should be re-evaluated when:

- Increasing replica counts or adding background workers.
- Changing database instance types, adding read replicas, or introducing a proxy.
- Network latency changes due to region moves.
- Queries become heavier as data grows or query plans change.
- Database failover or credential rotation causes many connections to drop simultaneously.

When multiple instances reconnect immediately after failover, rate-limit retries with backoff to avoid a connection storm. A pool can only recover connections within real DB and network capacity; it cannot automatically guarantee business operations are safely re-executed.

## 12. Typical Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating a new `HikariDataSource` per request | Repeats connection setup cost; defeats pooling | Create pool with application-level lifecycle |
| Storing `Connection` in a singleton repository field | Multiple requests misuse a shared connection/transaction | Borrow per unit of work and return |
| Forgetting `close()` on exception paths | Leaks and pool exhaustion | Use `try-with-resources`/transaction manager |
| Calling `commit()` then forgetting to return connection | Pool still considers connection borrowed | Close lease when done, even after commit |
| Setting pool size equal to DB limit per replica | Total pools exceed DB budget when scaling | Account for all replicas and reserve capacity |
| Increasing pool whenever API slows down | Can push DB further into overload | Measure acquisition, hold time, queries, and DB saturation |
| Wrapping HTTP calls inside a transaction | Holds connections/locks too long | Narrow transaction boundaries |
| Trusting pool to reset every session variable | Leaks user/tenant state | Use transaction-scoped settings and contract-compliant resets |
| Retrying all connection errors by re-submitting business ops | May duplicate payments on ambiguous COMMIT | Use operation IDs, idempotency, and reconciliation |

## 13. Applied Exercises

### Exercise 1: Estimating Active Connections

A service has 300 connection borrows/second. Each borrow holds a connection for an average of 30 ms. Estimate the average number of concurrent leases.

**Hint:** `L ≈ λW = 300 × 0.03 = 9`. This is an **average**, not the final pool limit; you need to measure peak distributions and DB capacity.

### Exercise 2: Scaling Replicas

The DB reserves 70 connections for an application. The service has 4 replicas, each configured with `maximumPoolSize = 20`. What is the risk?

**Hint:** Theoretical ceiling is 80, exceeding the 70 budget. Even if not every replica uses its full quota simultaneously, spikes or simultaneous restarts can hit the limit. Allocate across the whole system while keeping reserve capacity.

### Exercise 3: Pool Timeout with Low DB CPU

Monitoring shows `active = max`, `pending` rising, and DB CPU at only 20%. Some Java transactions hold connections for over 30 seconds to call external HTTP APIs. Should you increase the pool immediately?

**Hint:** Investigate and shorten connection hold time first. The issue may be long transactions, not insufficient DB capacity to execute SQL.

### Exercise 4: Does `commit()` Return the Connection?

A repository opens a connection from the pool, runs a transaction, calls `commit()`, and keeps the connection object in a field for later reuse. Does `active connections` drop immediately?

**Hint:** Not necessarily. `commit()` ends the transaction; returning to the pool usually occurs when code calls `close()` on the lease (or the framework releases the connection).

### Exercise 5: Changing Isolation Then Returning to Pool

One request sets `Connection.TRANSACTION_SERIALIZABLE`, finishes, and returns the connection. The next request reuses the same physical connection. What is the risk?

**Hint:** If session changes are not properly restored, the next request may run under an unintended isolation level, causing blocking or altered semantics. You need a transaction manager or consistent connection property reset rules.

### Exercise 6: PgBouncer Transaction Pooling

An application uses prepared statements or session variables that persist across multiple transactions. Does switching the proxy to transaction pooling require compatibility testing?

**Hint:** Yes. The backend session can change after every transaction. You must verify session-dependent features, proxy/driver versions, and actual configuration.

### Exercise 7: Losing Connection During COMMIT

An application sends COMMIT for an order creation, but the network drops before receiving a response. Is it safe to immediately open a new connection and INSERT again?

**Hint:** No. The original order may have committed. Check/reconcile using a business key or unique operation ID, using idempotency to prevent duplicate writes.

## 14. Key Takeaways

- **Creating physical connections is costly** in network, protocol, authentication, and session resources; pools reuse connections to avoid repeating these costs.
- **`Connection.close()` usually returns the lease to the pool** when using a pooled `DataSource`. `commit()` does not automatically return the connection.
- **Pools manage contention**: too small causes borrow waits, too large can push the DB into overload; sum pools across all replicas.
- **Connection hold time** matters just as much as connection count. Slow SQL, lock waits, HTTP calls inside transactions, and connection leaks can all exhaust a pool.
- **Timeouts occur at multiple layers**; distinguish acquisition, network, query, lock, and transaction timeouts before retrying or changing configuration.
- **Session reuse requires discipline**: close resources, rollback on error, reset connection state, protect tenant context, and design idempotency for ambiguous COMMITs.
- **Optimize through measurement**, including acquisition time, connection hold time, DB saturation, actual queries, and peak load after scaling.

A connection pool is an essential resource management component in the Java persistence layer. It saves connection setup overhead and keeps DB access load within controllable limits. Sustainable effectiveness comes from designing proper transaction boundaries, using `DataSource` safely, allocating connection budgets across the entire system, and monitoring real behavior as load changes.
