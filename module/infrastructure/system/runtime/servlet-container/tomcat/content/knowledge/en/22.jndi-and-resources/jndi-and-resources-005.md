# Connection Pools and Choosing an Implementation

When a Java web application on Apache Tomcat queries a database, the simplest approach is opening a JDBC connection via `DriverManager.getConnection()` and closing it after every request. However, creating a physical connection typically goes through TCP, TLS, authentication, and database session initialization. A **connection pool** keeps a number of reusable connections, hands out a connection to a request or transaction when needed, and takes it back when code calls `Connection.close()`. A pool reduces the cost of repeatedly opening connections and caps concurrency, but **it does not by itself increase the database's SQL processing capacity**.

In Tomcat, a DataSource can be exposed through **JNDI** so Servlets or frameworks can look it up. It is important to distinguish **JNDI naming**, **`javax.sql.DataSource`**, the **JDBC driver**, the **pool implementation**, and the **database**. Tomcat supports resource management via DBCP 2 or Tomcat JDBC Pool; an application can also manage HikariCP itself through Spring or another framework. Each implementation has its own property names and lifecycle, so copying a configuration verbatim from pool A to pool B can cause hard-to-diagnose errors.

This lesson belongs to the **JNDI and Resources** chapter of the Apache Tomcat operations learning module. The focus is how to choose a pool, configure it properly per implementation, budget connections across multiple WARs/nodes, handle connection leaks, timeouts, failover, metrics, and production procedures.

## 1. Learning outcomes

After this lesson, you should be able to:

1. Describe the borrow/return connection lifecycle and why pooling helps.
2. Distinguish JNDI Resource, DataSource API, connection pool, and JDBC driver.
3. Choose between a Tomcat-managed pool and an application/framework-owned pool.
4. Properly configure **Tomcat DBCP 2**, **Tomcat JDBC Pool**, or **HikariCP** using their matching properties.
5. Place JNDI names, resource references, factories, and JDBC drivers in the right classloader.
6. Estimate total potential connections across multiple nodes, including parallel deployment.
7. Return connections with try-with-resources and manage commit/rollback in the proper scope.
8. Distinguish pool acquisition timeout, connect timeout, socket timeout, and SQL timeout.
9. Analyze connection leaks, stale connections, DB overload, and pool exhaustion.
10. Organize monitoring, testing, safe rollouts, and rollbacks.

## 2. Why not open a new connection for every request?

A physical database connection may require:

- DNS lookup, TCP handshake, and socket setup.
- TLS handshake, plus hostname/certificate verification if configured.
- Account authentication and authorization checks.
- Creating a database session or backend process/thread depending on the RDBMS.
- Initializing session parameters, transaction state, and execution plans.

If 1,000 concurrent HTTP requests all open new physical connections simultaneously, the database can become overloaded before running any SQL. A pool maintains a set of connections and grants a **logical lease** to each task.

```mermaid
flowchart LR
    R1[Servlet request A] --> P[DataSource / Connection Pool]
    R2[Servlet request B] --> P
    J[Background Job] --> P
    P --> C1[Physical JDBC connection 1]
    P --> C2[Physical JDBC connection 2]
    P --> C3[Physical JDBC connection 3]
    C1 --> DB[(Database)]
    C2 --> DB
    C3 --> DB
```

Code borrows via `dataSource.getConnection()`. When `connection.close()` is called on a pool-issued handle, the pool typically marks the connection reusable after resetting its state. **Never omit `close()`** on the grounds that the pool owns the connection: if connections are not returned, the pool drains and other requests must wait.

## 3. A pool is a concurrency limiter, not infinite acceleration

Suppose a pool has a maximum of 16 connections:

1. If an idle connection exists, a `getConnection()` call can borrow it immediately.
2. If below the cap and policy allows, the pool can open an additional physical connection.
3. Once 16 connections are in use, the 17th request must wait.
4. If no connection is granted within the allowed wait window, the API usually throws `SQLException`.

Setting the pool maximum to 64 instead of 16 can allow the database to run **64 concurrent SQL statements**. Under lock-heavy workloads or saturated DB CPU, higher SQL concurrency can spike p95/p99 latency sharply. Good pool sizing balances **useful concurrency** against **database capacity**, rather than maximizing numbers blindly.

A pool is not a durable message queue, does not make non-idempotent transactions safe, and does not stop request threads from piling up if the acquire timeout is too long.

## 4. Five conceptual layers not to confuse

| Layer | Example | Responsibility |
|---|---|---|
| **JDBC API** | `java.sql.Connection`, `javax.sql.DataSource` | Contract for obtaining and using connections |
| **JNDI** | `java:comp/env/jdbc/Orders` | Naming and looking up resources in the component environment |
| **Pool implementation** | Tomcat DBCP 2, Tomcat JDBC Pool, HikariCP | Creates/holds, lends/returns, validates connections, timeouts, metrics |
| **JDBC driver** | PostgreSQL JDBC, MySQL Connector/J, Microsoft JDBC Driver | Speaks the DB protocol, handles TLS and network I/O |
| **Database / DB proxy** | PostgreSQL, MySQL, PgBouncer, RDS Proxy | Executes SQL, transactions, locks, and manages DB connection slots |

**JNDI is not a connection pool.** A JNDI DataSource can point to different factories. Seeing only type `javax.sql.DataSource` and name `jdbc/Orders` does not tell you the real implementation. Inspect the `factory`, classpath, and effective resource settings.

Even though Tomcat uses the Jakarta Servlet API, `javax.sql.DataSource` and `javax.naming.InitialContext` keep the `javax` namespace because they belong to **Java SE**; do not change them to `jakarta.sql.DataSource`.

## 5. Container-managed vs. application-managed pools

### Container-managed

Tomcat creates the DataSource and binds it to a Context or server-wide resource; the app looks it up via JNDI.

Advantages:

- Configure URL/database/pool per environment without rebuilding the WAR.
- Operations can control pools, access rights, and JMX.
- Fits traditional WARs deployed on standalone Tomcat.
- Clear resource lifecycle when using the right factory and scope.

Trade-offs: depends on Tomcat config/version, container-level JDBC driver classpath, and managing secrets outside the WAR.

### Application-managed

The application or DI framework creates the DataSource, such as HikariCP in Spring Boot.

Advantages:

- Configuration follows the framework's native mechanisms.
- Integrates smoothly with health, metrics, secret providers, and dependency injection.
- Suits embedded Tomcat or apps deployed across diverse runtimes.

Trade-offs: the application must **close the pool at the right time**; dividing operational vs. developer ownership can be harder without conventions. An app that both creates HikariCP and looks up another JNDI pool should not automatically be viewed as "optimal two-tiering" — it may simply be running two independent pools, inflating connection counts.

## 6. Implementation selection table

| Implementation | Typical model | Main sizing attribute | Highlights |
|---|---|---|---|
| **Tomcat DBCP 2** | Tomcat-managed JNDI Resource | `maxTotal` | Built into many Tomcat distributions, familiar DBCP options |
| **Tomcat JDBC Pool** | JNDI Resource with dedicated factory | `maxActive` | Tomcat's own pool, supports interceptors/JMX features |
| **HikariCP** | Spring/app-managed | `maximumPoolSize` | Lean API, commonly integrated with frameworks/metrics |
| **Custom/third-party pool** | Resource factory or app-owned | Vendor-specific | Must verify factory, lifecycle, and classpath |
| **Database-side pooler** | PgBouncer, RDS Proxy... outside JVM | Proxy-specific | Cuts DB connection churn, does not bound app concurrency itself |

Do not choose solely from microbenchmarks. Factors that usually matter more include **ownership boundaries**, observability, secret injection methods, JDBC driver support, failover behavior, timeout bounds, patch stability, and rollout mechanics.

## 7. Tomcat DBCP 2 and key properties

Tomcat bundles a repackaged Commons DBCP 2 in many distributions, with the common factory:

```text
org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory
```

Commonly used properties:

| DBCP 2 property | Function |
|---|---|
| `maxTotal` | Maximum total connections the pool can hold |
| `initialSize` | Connections created on initialization per policy |
| `maxIdle` | Maximum idle connections kept |
| `minIdle` | Minimum idle level the pool tries to maintain |
| `maxWaitMillis` | Wait time to borrow a connection, in milliseconds where supported |
| `testOnBorrow` | Validate connection upon borrowing |
| `validationQuery` | SQL checking connection health suited to driver/database |
| `testWhileIdle` | Validate idle connections during maintenance |
| `timeBetweenEvictionRunsMillis` | Maintenance/eviction interval |
| `removeAbandonedOnBorrow` | Diagnostic/reclamation mechanism for long-held connections; configure carefully |

Exact property names and defaults depend on the DBCP version packaged by Tomcat. Some newer versions have altered duration APIs; check the manual for your **exact Tomcat version** and verify actual runtime behavior.

## 8. Example JNDI Resource using DBCP 2

A Context descriptor for the `/orders` application can declare:

```xml
<Context>
    <Resource name="jdbc/Orders"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/orders?sslmode=verify-full"
              username="orders_app"
              password="REPLACE_USING_APPROVED_SECRET_SOURCE"
              initialSize="2"
              maxTotal="16"
              maxIdle="8"
              minIdle="2"
              maxWaitMillis="3000"
              testOnBorrow="true"
              validationQuery="SELECT 1"
              testWhileIdle="true"
              timeBetweenEvictionRunsMillis="30000" />
</Context>
```

Explanation:

- `name="jdbc/Orders"`: resource name exposed inside the component environment.
- `auth="Container"`: resource authentication is provisioned/managed by the container per declaration.
- `type="javax.sql.DataSource"`: Java SE contract.
- `factory`: Tomcat-instantiated DBCP 2 implementation.
- `maxTotal="16"`: up to 16 connections in **this pool**.
- `maxWaitMillis="3000"`: borrowing a connection can wait roughly 3 seconds; it does not cap SQL execution at 3 seconds.
- `validationQuery="SELECT 1"`: simple example valid for PostgreSQL; other databases may need a different check query.

**This is an illustrative configuration**, not deployable as-is with a placeholder password. Real passwords should never live in a WAR, Git, or shared files; use external config, a secret manager, or a property source supported by your exact Tomcat version. Never assume every environment-variable reference syntax is resolved by Tomcat automatically.

In XML, JDBC URLs joining parameters with `&` must escape them as `&amp;`, e.g., `...?sslmode=verify-full&amp;connectTimeout=5`.

## 9. Context descriptors and decoupling configuration from the WAR

Common resource config locations:

- `$CATALINA_BASE/conf/Catalina/localhost/orders.xml` for Context `/orders` under the matching Host.
- `META-INF/context.xml` inside the WAR if Host deployment policy allows.
- Context configuration managed by the organization's deployment tooling.

In production deployments, server-side configuration can have tighter read permissions than files inside the WAR. However, when multiple places declare Contexts, verify **which source is active**, avoiding duplicate JNDI resources or credentials from another environment.

Never put a single app's Resource in the shared default Context unless you deliberately want every app granted access to that resource.

## 10. Declaring `resource-ref` in `web.xml`

The application can declare its requirement for the DataSource:

```xml
<resource-ref>
    <description>Database of orders service</description>
    <res-ref-name>jdbc/Orders</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
```

Place this snippet inside `WEB-INF/web.xml` following the element order/schema of your Servlet version. `resource-ref` describes a dependency; **it neither creates a pool nor supplies a driver or JDBC URL**. Without a real JNDI Resource/mapping, the application may fail lookup on startup.

## 11. Obtaining DataSource via JNDI and borrowing per transaction

Pure Java repository example:

```java
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository() throws NamingException {
        this.dataSource = (DataSource) new InitialContext()
                .lookup("java:comp/env/jdbc/Orders");
    }

    public boolean exists(String orderId) throws SQLException {
        String sql = "SELECT 1 FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setString(1, orderId);

            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }
}
```

Key takeaways:

1. JNDI lookup returns a `DataSource`, not a permanent `Connection`.
2. `dataSource.getConnection()` is called per unit of work/transaction.
3. `try-with-resources` releases `ResultSet`, `PreparedStatement`, and returns the connection to the pool.
4. Use prepared statements to separate SQL from parameters and prevent SQL injection.
5. Never place a `Connection` in `HttpSession`, a cross-request singleton field, or an uncleaned `ThreadLocal`.
6. With Spring or another DI framework, let the framework manage DataSource injection and transactions per its contract.

`javax.naming.InitialContext` and `javax.sql.DataSource` **do not change to a Jakarta namespace** because they are Java SE, even when the WAR uses `jakarta.servlet.*`.

## 12. Pool ownership: who is allowed to close what?

| Object | Owner | Closing rule |
|---|---|---|
| `Connection` from DataSource | Borrowing code | **Always call `close()`** when done |
| `ResultSet`, `Statement`, `PreparedStatement` | Code running SQL | Close within lexical scope |
| Tomcat-created JNDI DataSource | Tomcat/resource factory | Container cleans up when Context/resource ends |
| Self-created HikariDataSource in WAR | Application/framework | Close on application context shutdown |
| Global JNDI DataSource | Container at server scope | Never let a single Servlet close it for the whole server |

With a pool, `Connection.close()` usually returns the connection to the pool, whereas `HikariDataSource.close()` **shuts down the entire pool**. Never confuse the two operations.

If a Servlet calls a close method on a Tomcat-owned pool, other requests lose the ability to borrow. Conversely, an app-created pool left unclosed on redeploy pins threads, sockets, and the old Webapp ClassLoader.

## 13. Tomcat JDBC Pool: different factory and properties from DBCP

Tomcat JDBC Pool is a separate implementation with factory:

```text
org.apache.tomcat.jdbc.pool.DataSourceFactory
```

Example:

```xml
<Context>
    <Resource name="jdbc/Orders"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/orders?sslmode=verify-full"
              username="orders_app"
              password="REPLACE_USING_APPROVED_SECRET_SOURCE"
              initialSize="2"
              maxActive="16"
              maxIdle="8"
              minIdle="2"
              maxWait="3000"
              testOnBorrow="true"
              validationQuery="SELECT 1"
              validationInterval="30000"
              jmxEnabled="true" />
</Context>
```

Compared to DBCP:

- **DBCP 2:** `maxTotal`, `maxWaitMillis`.
- **Tomcat JDBC Pool:** `maxActive`, `maxWait`.
- Both share some similar names like `minIdle` and `maxIdle`, yet exact semantics still depend on the implementation.
- Tomcat JDBC Pool provides `jdbcInterceptors` and `jmxEnabled` for advanced observability/lifecycle hooks.

Depending on the distribution, ensure the `tomcat-jdbc` library is present on the classpath. **Never swap `factory` while keeping all old pool properties unchanged**; unrecognized properties can leave the pool running with unexpected defaults.

## 14. Comparing parameter names across three pools

| Requirement | DBCP 2 | Tomcat JDBC Pool | HikariCP |
|---|---|---|---|
| Maximum size | `maxTotal` | `maxActive` | `maximumPoolSize` |
| Minimum idle | `minIdle` | `minIdle` | `minimumIdle` |
| Maximum idle | `maxIdle` | `maxIdle` | No separate maxIdle design |
| Borrow wait | `maxWaitMillis` | `maxWait` | `connectionTimeout` |
| Connection validation | `testOnBorrow`/`validationQuery` | `testOnBorrow`/`validationQuery` | JDBC `isValid`/driver and validation policy |
| Idle/connection lifetime | Eviction properties | Eviction properties | `idleTimeout`/`maxLifetime`/`keepaliveTime` |
| Leak/abandoned | Abandoned detection settings | Abandoned detection/interceptors | `leakDetectionThreshold` warnings |
| Metrics/JMX | Per Tomcat/DBCP configuration | JMX properties/MBeans | Framework metrics and `registerMbeans` |

Many timeouts are in milliseconds, yet some implementation abandoned timeouts use **seconds**. Read the manual and inspect effective configuration before copying values.

Hikari's `connectionTimeout` is also the wait time to **obtain a connection**, not how long an SQL query may execute.

## 15. HikariCP in framework-managed applications

HikariCP normally fits Spring Boot or applications managing their own DataSource. It is **not provided by Tomcat as a built-in JNDI factory on every version**.

Example of creating a DataSource when application lifecycle is managed:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

public final class PoolFactory {
    public static HikariDataSource create(String jdbcUrl,
                                         String username,
                                         String secret) {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(jdbcUrl);
        config.setUsername(username);
        config.setPassword(secret);
        config.setMaximumPoolSize(16);
        config.setMinimumIdle(2);
        config.setConnectionTimeout(3_000L);
        config.setMaxLifetime(1_800_000L);

        return new HikariDataSource(config);
    }
}
```

This snippet requires the HikariCP JAR and JDBC driver. `secret` must come from an approved secret manager, never hardcoded or logged. If calling `create()` manually, the creator must ensure `dataSource.close()` runs on application shutdown.

If Spring already auto-configures a DataSource, avoid adding a second parallel Hikari pool just because of a new configuration class. Verify how many pool instances are actually connecting to the database.

## 16. Classpath: `WEB-INF/lib` or `CATALINA_BASE/lib`?

Tomcat uses a dedicated Webapp ClassLoader per Context and a shared classloader for the container.

- When Tomcat uses a **container-managed JNDI Resource factory**, the JDBC driver/factory usually must be visible to the container-level classloader, e.g., under `$CATALINA_BASE/lib` per Tomcat documentation.
- When the app owns HikariCP and the driver, the JARs can live in `WEB-INF/lib`.
- If the driver sits only in the WAR while the factory loads from Common ClassLoader, the pool can throw `ClassNotFoundException` even if Servlet code imports the driver cleanly.
- Duplicate driver JARs in Common and WAR risk classloader/version conflicts.
- An app-owned pool surviving undeploy can pin the old Webapp ClassLoader via threads/background tasks.

**Never treat driver placement as an aesthetic detail.** Know which classloader instantiates the pool, who cleans up its lifecycle, and which libraries can see one another.

## 17. Per-Context Resource or `GlobalNamingResources`?

A `<Resource>` declared in Context normally belongs to that application. Tomcat can also create shared resources in `<GlobalNamingResources>` inside `server.xml` and expose them to webapps via `<ResourceLink>`.

Conceptual global DataSource example:

```xml
<!-- server.xml: under <Server> -->
<GlobalNamingResources>
    <Resource name="jdbc/SharedOrders"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/orders"
              username="orders_app"
              password="REPLACE_USING_APPROVED_SECRET_SOURCE"
              maxTotal="20" />
</GlobalNamingResources>
```

Link inside Context:

```xml
<Context>
    <ResourceLink name="jdbc/Orders"
                  global="jdbc/SharedOrders"
                  type="javax.sql.DataSource" />
</Context>
```

The application still looks up `java:comp/env/jdbc/Orders`. With a resource/factory using appropriate singleton semantics, multiple Contexts can share **the same DataSource/pool**, though you must confirm actual scope for your factory and Tomcat version.

A shared pool trims spare connection overhead, yet introduces **noisy neighbor** risk: application A hogging all connections causes application B to time out. Especially with two WAR versions during parallel deployment, verifying whether they have separate pools or actually share a global resource is essential when calculating the DB budget.

## 18. Deciding between shared and separate pools

| Criterion | Pool per Context | Global pool and ResourceLink |
|---|---|---|
| Quota isolation between apps | Better | Prone to contention |
| Lifecycle on WAR redeploy | Tied to Context | Can survive at server scope |
| Independent credential/schema config | Flexible | Higher coupling |
| Total idle connections | Can scale up with Context count | Can drop if pooled together |
| Per-app metric visibility | Easier | Requires tagging at borrow time |
| Risk of one app starving another | Lower when split | Higher when shared |
| Rolling back a single app | Less cross-impact | Shared resource could change together |

Never choose a global pool solely to "optimize connection count" without verifying fairness, access rights, schema impacts, and who is permitted to rotate credentials.

## 19. Total connection budget across multiple nodes and WAR versions

Pool limits are normally **per pool instance**. If a WAR has a max pool of 30 connections and runs on four Tomcat nodes, theoretically up to `4 × 30 = 120` connections already exist from that group, before other pools.

With Tomcat parallel deployment, each Context version can instantiate its own pool. For example:

```text
DB max_connections = 120
Reserved for admin, migrations, monitoring, and other apps = 24
Remaining budget for Tomcat fleet = 96

3 Tomcat nodes × 2 WAR versions/node × 12 connections/pool
    = 72 potential connections

Budget 96 leaves 24 connections of headroom.
```

These numbers are illustrative and **do not** imply pools always hold max connections open. However, if you ignore peak rollout overlap, the database can report `too many connections` right when deploying a new version.

Include batch jobs, migration runners, DB proxies, sidecars, cron jobs, reporting, admin connections, and failover headroom. Never raise pool sizes across all nodes without calculating the sum.

## 20. Sizing based on connection hold time

An initial estimate of average concurrency:

```text
DB transactions per second × average connection hold time
≈ average active connections
```

For example, 150 transactions/s holding connections for 80 ms on average:

```text
150 × 0.080 = 12 active connections (average).
```

**12 is not automatically the optimal pool size.** Account for peak load, tail latency, long transactions, database locks, query contention, and batch workloads. Benchmark different pool sizes and correlate **borrow latency**, **DB query latency**, and DB CPU/locks.

If active constantly hits max and pending rises, do not raise the pool immediately: slow SQL or code holding connections while calling external APIs may be the cause.

## 21. Distinguishing timeout layers

| Timeout | Phase | Example |
|---|---|---|
| Borrow/acquisition wait | Waiting for pool to grant connection | DBCP `maxWaitMillis`, JDBC Pool `maxWait`, Hikari `connectionTimeout` |
| TCP connect timeout | Driver opening physical connection | Driver-specific `connectTimeout` |
| Socket/read timeout | Waiting for response bytes from DB | Driver-specific `socketTimeout` |
| Statement/query timeout | Waiting for SQL execution | `Statement.setQueryTimeout()` if driver/DB supports it |
| Transaction timeout | Total transaction duration | Framework/DB transaction policy |
| HTTP request timeout | End-to-end request handling | Proxy/Servlet/application deadline |
| Pool idle/lifetime | Connection age and idle time | Pool maintenance settings |

For example, `maxWaitMillis=3000` does not cancel an SQL statement after 3 seconds. If the request deadline is only 4 seconds, spending 3 seconds waiting on the pool leaves too little budget to run queries.

JDBC drivers use different timeout units; a PostgreSQL property in **seconds** does not match a Hikari setting in **milliseconds**.

## 22. Validation, idle connections, and database failover

Databases or firewalls can drop long-idle connections. A pool might retain a handle unaware the physical socket died.

Detection options:

- `testOnBorrow`: checks at borrow time; helpful for some workloads but adds overhead.
- `testWhileIdle`: maintenance thread periodically checks idle connections.
- `Connection.isValid(timeout)`: JDBC4 capability implemented by the driver.
- `validationQuery="SELECT 1"`: minimal SQL when suited to the database and driver.
- Connection lifetime/keepalive: replaces aging connections or probes liveness to cut stale errors.
- Circuit breaker/backoff retries: prevents connection storms after DB failover.

No validation guarantees a connection cannot die **immediately after being checked**. Applications must still catch `SQLException` and consider retries only when operations are genuinely idempotent.

Running validation extremely frequently across thousands of connections can burden the DB; measure cost versus benefit.

## 23. Proper transactions, timely connection return

Example write operation with explicit transaction handling:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class OrdersWriter {
    public void insert(DataSource ds, String id) throws SQLException {
        try (Connection conn = ds.getConnection()) {
            conn.setAutoCommit(false);

            try {
                try (PreparedStatement ps = conn.prepareStatement(
                        "INSERT INTO orders (id) VALUES (?)")) {
                    ps.setString(1, id);
                    ps.executeUpdate();
                }
                conn.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

Principles:

- Hold the connection for the shortest scope the transaction requires.
- `try-with-resources` ensures the connection is returned on both success and failure.
- Explicitly roll back when a transaction fails.
- Never hold connections in `HttpSession`, static fields, long-lived thread-locals, or across tens of seconds waiting on another HTTP API.
- If a Spring/JTA transaction manager owns the transaction, **do not manually commit/rollback** inside the DAO.
- Pools have mechanisms to reset `autoCommit`, `readOnly`, isolation, etc., yet you must never rely on that to skip transactional correctness.

Long-held transactions drive active counts up even with zero leaks.

## 24. Connection leaks, slow SQL, and pool exhaustion

```mermaid
flowchart TD
    A[Pool active hits max; waiters climb] --> B{Are connections returned?}
    B -->|Yes, but slowly| C[Slow SQL, locks, long transactions, or network]
    B -->|No| D[Leak, hung task, or missing close]
    C --> E[Query plan, locks, transaction scope, timeouts]
    D --> F[Try-with-resources, stack trace, lifecycle cleanup]
```

Common sources of connection leaks:

1. Missing `close()` on an exception path.
2. Borrowing a connection and storing it in a singleton or session.
3. Async task holding a connection when canceled without cleanup.
4. App-owned pool left unclosed on Context stop/redeploy.
5. Connection held open inside a transaction waiting on a user or external service.
6. Unclosed Statement/ResultSet/cursor preventing timely connection return.

**Long-lived active connections do not prove a leak on their own.** Inspect active DB queries, thread dumps, transaction durations, and connection usage times before concluding.

A pool timeout may stem from a slower-than-normal DB; increasing max connections can make lock contention worse.

## 25. Abandoned connection detection and leak diagnostics

Different implementations offer different tools:

- DBCP 2: abandoned detection settings that can log or reclaim under configured conditions.
- Tomcat JDBC Pool: `removeAbandoned`/`removeAbandonedTimeout` and matching interceptors depending on version.
- HikariCP: `leakDetectionThreshold` emits **warnings** for long-held connections; it is not an auto-remediation mechanism that closes every connection.

Setting thresholds too low flags legitimate long transactions as leaks. Forcibly reclaiming a connection mid-transaction can also cause errors or unexpected rollbacks.

Run leak diagnostics in staging to locate unclosed borrow paths, then fix the code. If enabled in production, assess stack-trace overhead, log volume, and sensitive data exposure.

## 26. Database restarts and connection storms

After a database restart or failover, pooled connections become invalid. If dozens of Tomcat nodes simultaneously open replacements, the database can suffer a connection storm.

Mitigations:

1. Pool removes stale connections via validation/lifetime.
2. Driver uses bounded connect/socket timeouts.
3. Retries use backoff and concurrency limits rather than unbounded loops.
4. Readiness checks distinguish DB unavailability from broken app startup.
5. App operations auto-retry only when idempotency and transaction state are guaranteed.
6. Alert on DB connection creation failures, queue waits, and active sessions.

For example, retrying an `INSERT` after timeout can create duplicate data if the DB committed before the response returned. Pools do not solve idempotency; business/transaction design must.

## 27. Can a database-side pooler replace a JVM pool?

PgBouncer, RDS Proxy, or other database proxies can multiplex connections to the backend database. They help reduce connection churn and manage sessions at the infrastructure layer. Still, the app needs to:

- Bound requests waiting on or holding connections.
- Enforce acquisition timeouts and bounded concurrency.
- Manage Connection leases and transaction lifecycles.
- Understand transaction pooling vs. session pooling and session-level state.
- Monitor client-to-proxy and proxy-to-database connections separately.

A Hikari pool with max 20 client connections to a database proxy does not mean the backend DB always holds 20 sessions. Transaction pooling changes the mapping, yet imposes constraints on temporary tables, session variables, or prepared statements depending on driver/proxy/version.

Evaluate application semantics before switching pooling modes.

## 28. Monitoring: which metrics matter?

| Metric | Meaning |
|---|---|
| Active connections | Borrowed connections |
| Idle connections | Connections ready to lend |
| Waiting/pending requests | Requests waiting to borrow |
| Pool total/max | Physical connection count and cap |
| Borrow/acquisition latency p50/p95/p99 | Time spent waiting to get a connection |
| Borrow timeout rate | Failures from wait expiration |
| Connection creation errors | DB down, credential/TLS/network issues |
| Validation failures | Stale connections caught |
| Connection usage time | Hold duration |
| DB active sessions/max_connections | Real DB-side capacity |
| SQL query latency and lock waits | Separates query bottlenecks from pool bottlenecks |
| Heap/threads/classloaders after redeploy | Detects app resource leaks |

Tomcat JDBC Pool and other implementations expose dedicated JMX/metrics; MBean names and attributes vary by version. HikariCP integrates metrics/JMX via compatible frameworks.

Never expose JMX or Manager publicly just to scrape metrics. Use protected management agents/networks, and never put SQL containing personal data, usernames/passwords, or connection URLs with credentials into metric labels.

## 29. Common errors and isolation steps

| Symptom | Possible cause | Check |
|---|---|---|
| `NameNotFoundException` for `jdbc/Orders` | Missing resource or wrong lookup name | `java:comp/env`, Context descriptor, web.xml |
| `ClassNotFoundException: org.postgresql.Driver` | Driver in wrong classloader | `WEB-INF/lib`/Common lib, factory, startup logs |
| Set `maxTotal` yet pool stays small | Actual factory is Tomcat JDBC Pool using `maxActive` | Check factory and effective properties |
| Timeout on `getConnection()` | Pool exhausted, slow SQL, or connection leak | Active/idle/waiters, acquisition time |
| DB returns "too many connections" | Sum of pools across nodes/versions exceeds budget | DB max_connections and total pool maxima |
| Queries fail after DB failover | Stale sockets, TLS/driver reconnect, or timeout | Driver logs, validation, network |
| Heap/threads grow after every redeploy | Unclosed app-owned pool or classloader leak | Shutdown hooks, thread dumps, JFR |
| Pool hands out connection with wrong session state | Unreset transaction/isolation/schema | Transaction scope, reset policy, tests |
| Fails on one Tomcat node only | Resource factory, credentials, driver JAR, or network differs on that node | Compare per-node configs and logs |
| Raising pool worsens latency | DB CPU/lock I/O saturated | SQL plans, lock waits, DB telemetry |
| Validation queries flood SQL | Test frequency too high | testOnBorrow/testWhileIdle and traffic |
| Global JNDI pool causes other app to time out | Two Contexts competing for connections | Global pool active/waiters, ownership |
| Secret rotated yet new connections fail | Pool/config still uses old credentials | Secret version and restart/reinit scope |

Determine whether the error happens **before borrow**, **during transaction**, or **on return**, rather than simply adjusting max pool size.

## 30. Choosing an implementation by context

**Case 1 — Traditional WAR on standalone Tomcat.** If operations owns JNDI configuration and wants DB settings decoupled from the WAR, consider **Tomcat DBCP 2** first. If the organization already standardizes on Tomcat JDBC Pool for specific interceptors/JMX, keep that factory with its exact properties.

**Case 2 — Spring Boot / embedded Tomcat.** When Spring/the framework instantiates and manages the DataSource, **HikariCP** normally aligns best with the ecosystem, dependency injection, and metrics. Do not force JNDI just because Tomcat is the web server.

**Case 3 — Multiple WARs sharing a database.** Consider a global pool with `ResourceLink` when conserving connections matters and coupling is acceptable. If SLAs differ or noisy-neighbor isolation is needed, choose per-Context pools.

**Case 4 — Low database connection limit.** Keep pools conservatively sized, optimize SQL/transactions, sum limits cluster-wide, and evaluate a database proxy suited to the workload; switching pool implementations does not conjure extra database capacity.

**Case 5 — Frequent rolling/parallel deployments.** Pick a pool layout offering per-node/per-version visibility, headroom when two versions run concurrently, and clean resource teardown on undeploy.

Good decisions should be backed by benchmarks capturing connection latency, SQL duration, DB pressure, and failure tests—not synthetic pool ops/second in ideal conditions.

## 31. Lab 1: configure and compare two Tomcat factories

Execute on isolated staging Tomcat with a test database:

1. Prepare the JDBC driver and place it on a classpath visible to the factory.
2. Configure `jdbc/Orders` using DBCP 2 with `maxTotal=8` and a short borrow wait.
3. Deploy a small WAR looking up `java:comp/env/jdbc/Orders` and querying `SELECT 1`.
4. Observe active/idle/waiters, borrow time, and active DB connections.
5. Introduce a few controlled transactions holding connections briefly so requests wait when the pool fills.
6. Switch to factory `org.apache.tomcat.jdbc.pool.DataSourceFactory`; change `maxTotal` to `maxActive` and `maxWaitMillis` to `maxWait`.
7. Rerun the test with the same driver, SQL, concurrency, and timeouts.
8. Compare p95/p99 borrow latency, error rates, memory, physical connection counts, and metric differences.
9. Verify zero connection leaks and clean resource teardown on shutdown.
10. Restore configuration, close resources, and purge lab data.

Do not crown the "fastest" pool from one short test; the objective is verifying **effective factory, property semantics, and lifecycle**.

## 32. Lab 2: budget calculation and failover handling

1. Stand up two staging Tomcat nodes, each with a small pool.
2. Record actual DB-side physical connections when idle and under load.
3. Simulate parallel deployment of two WAR versions if supported; verify whether there are 2 pools per node or one global pool.
4. Sum maximum connections and check against the test DB limit.
5. Intentionally hold connections for a **bounded** time on a test endpoint; observe active/waiters and acquisition timeouts.
6. Verify the difference between a real leak and slow SQL/transactions.
7. Restart the test DB following authorized scripts; observe validation, new connection creation, and backoff.
8. Adjust timeout/validation configs, rerun, and verify cleanup.
9. Never put real data or production credentials into the lab.

Bound every test by duration, concurrency, and early-stop thresholds to avoid destabilizing any shared staging database.

## 33. Production rollout procedure for pool configurations

1. **Inventory:** confirm Tomcat/JDK versions, factory, driver, JDBC URL, Context, and scope.
2. **Ownership:** who creates the pool, supplies secrets, closes the pool, and owns metrics.
3. **Capacity:** sum max connections across nodes, WAR versions, background jobs, and other database clients.
4. **Timeout policy:** borrow, connect, socket, statement, transaction, and HTTP deadlines.
5. **Validation:** choose a stale-connection check with reasonable overhead.
6. **Staging:** test load, long transactions, failover, secret rotation, and undeploy/redeploy.
7. **Node-by-node rollout:** drain traffic, apply config/JAR changes per scope, restart/redeploy the right component, verify readiness.
8. **Verify:** JNDI lookup, SQL smoke test, certificate verification, active/waiters, connection counts.
9. **Observe:** compare p95/p99, errors, DB locks, CPU, and connection creation post-release.
10. **Rollback:** retain valid config/JAR/secret backups and know which changes require restarting Tomcat.

Editing `server.xml` or Common ClassLoader libraries may require an instance restart; reloading a WAR does not automatically reapply all container settings.

## 34. Production checklist

- [ ] Verified whether the `DataSource` is instantiated by **DBCP 2**, **Tomcat JDBC Pool**, **HikariCP**, or another factory.
- [ ] `maxTotal`/`maxActive`/`maximumPoolSize` are not mixed across implementations.
- [ ] JNDI `<Resource>`, `resource-ref`, and `java:comp/env/...` names match consistently.
- [ ] JDBC driver sits in the classloader matching the resource factory.
- [ ] No duplicate JDBC JARs causing conflicts on redeploy.
- [ ] Credentials/secrets are managed outside source/WAR with minimal read permissions.
- [ ] Database TLS and hostname/CA verification configured properly for the driver.
- [ ] Pool max sized for **total cluster plus parallel WAR version overlap**.
- [ ] Borrow wait timeout fits HTTP deadline; socket/SQL/transaction timeouts are independent.
- [ ] Every Connection/Statement/ResultSet closed via try-with-resources.
- [ ] Never hold Connections in HttpSession, static caches, or uncleaned async tasks.
- [ ] Container-owned pools are never closed by Servlets; app-owned pools close on stop.
- [ ] Validation handles stale connections without generating excessive redundant queries.
- [ ] Leak detection serves as a signal; never auto-reclaim legitimate long transactions unconditionally.
- [ ] Active/idle/waiters, borrow time, SQL time, and DB max_connections are monitored.
- [ ] Failover/retries tested without triggering connection storms.
- [ ] Runbooks exist for credential rotation, JAR/factory changes, deploys, rollbacks, and shutdown.

## 35. Self-check questions

1. Why does a connection pool cut connection-creation latency without automatically making the database execute SQL faster?
2. How do JNDI and `javax.sql.DataSource` differ from a pool implementation?
3. When should you prefer a container-managed DataSource vs. HikariCP inside Spring Boot?
4. Which implementations own `maxTotal`, `maxActive`, and `maximumPoolSize`?
5. Why is `Connection.close()` still mandatory when using a pool?
6. Distinguish `DataSource.close()` on an application-owned pool from `Connection.close()`.
7. Why might a Common-level JNDI Resource factory fail to see a JDBC driver located solely in `WEB-INF/lib`?
8. How do `GlobalNamingResources` and `ResourceLink` alter resource scope?
9. With three nodes and two WAR versions per node, each pool capped at 12 connections, what maximum connection budget must be reserved?
10. Does the pool borrow wait timeout limit SQL execution time?
11. Why can't validation guarantee a connection stays alive until the end of a transaction?
12. Which metrics help separate a connection leak from locked SQL?
13. Why does raising pool max usually fail to fix database lock contention?
14. Right after a database fails over, how do you prevent a connection storm?
15. What noisy-neighbor risk arises when sharing one global pool across two WARs?
16. Why doesn't a database-side pooler automatically replace application-side concurrency limits?

## 36. Conclusion

A **connection pool** is a mechanism to reuse JDBC connections and bound how many connections an application borrows concurrently; **JNDI** is a naming and lookup mechanism for `DataSource`, not an implementation name. Tomcat can manage **DBCP 2** or **Tomcat JDBC Pool**, while applications/frameworks can own **HikariCP** or another implementation. Making the right choice requires knowing **who owns the pool, which classloader holds the factory and JDBC driver, which property names take effect, which timeouts apply at each layer**, and ensuring code always returns connections promptly. In production, the most critical practices are calculating the **connection budget across all nodes and WAR versions**, monitoring active/waiters/borrow latency alongside database health, and testing leaks, failover, and rollbacks before modifying configs or enlarging pools.
