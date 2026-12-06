# Connecting via DataSource and Connection Pools

When a Java application uses Hibernate/JPA to persist data into a relational database, connection setup is a critical part of **bootstrap and configuration**. A system serving concurrent requests should normally not establish a brand-new TCP/JDBC connection for every query. The standard approach is configuring a `DataSource` and a **connection pool** so operations borrow and return connections.

This lesson explains what a `DataSource` is, how connection pools work, how to integrate them with Hibernate, Spring Boot, or an application server, how to choose pool settings, and common transaction, resource, and performance issues.

## 1. From JDBC Connection to DataSource

### 1.1. JDBC Connections Have Overhead

With raw JDBC, an application can open a new connection like this:

~~~java
try (Connection connection = DriverManager.getConnection(
        "jdbc:postgresql://localhost:5432/shop",
        dbUsername,
        dbPassword)) {

    try (PreparedStatement ps = connection.prepareStatement(
            "SELECT name FROM products WHERE id = ?")) {
        ps.setLong(1, productId);

        try (ResultSet rs = ps.executeQuery()) {
            if (rs.next()) {
                System.out.println(rs.getString("name"));
            }
        }
    }
}
~~~

`DriverManager.getConnection(...)` typically requires establishing a new connection through the driver: opening a network socket, authenticating with the database, and initializing server-side session state. Repeated frequently, this cost becomes significant. The database must also manage resources for every open connection.

This snippet fits a tiny CLI program, whereas applications handling many requests normally need **physical connection reuse**.

### 1.2. DataSource Is the Connection-Provider Interface

`javax.sql.DataSource` is the standard Java interface providing:

~~~java
Connection connection = dataSource.getConnection();
~~~

**`DataSource` is not synonymous with a pool.** A `DataSource` implementation can open a new connection on each call or manage a pool to reuse connections. Behavior depends on the underlying library or container.

| Component | Responsibility | Example |
| --- | --- | --- |
| `DriverManager` | Acquires a JDBC connection from URL and credentials | `DriverManager.getConnection(...)` |
| `DataSource` | Interface supplying `Connection` instances | `javax.sql.DataSource` |
| JDBC driver | Communicates with a specific database engine | PostgreSQL JDBC Driver, MySQL Connector/J |
| Connection pool | Retains and distributes reusable connections | HikariCP or application-server managed pool |
| Hibernate | Uses JDBC connections to execute ORM-generated or native SQL | Hibernate `SessionFactory` and `Session` |

Note: a JDBC `Connection` is the database communication session; a Hibernate `Session` or JPA `EntityManager` is the ORM context managing entity state. These two objects have distinct responsibilities and lifecycles.

## 2. How Does a Connection Pool Work?

When the application initializes a pool, the pool creates or prepares connections according to configuration. When work arrives:

1. A service or Hibernate requests a `Connection` from `DataSource`.
2. The pool lends an idle connection. If none are idle, it may open a new connection up to its configured maximum.
3. Hibernate or JDBC code sends SQL, reads results, and completes the transaction.
4. When done, calling `connection.close()` on a pooled connection typically **returns the connection to the pool**.
5. The pool validates, reuses, or evicts unusable connections according to its policies.

~~~mermaid
flowchart LR
    A["Request A"] --> H["Hibernate / JDBC"]
    B["Request B"] --> H
    H --> D["DataSource"]
    D --> P["Connection pool"]
    P --> C1["Connection 1"]
    P --> C2["Connection 2"]
    P --> C3["Connection ..."]
    C1 --> DB[("Database")]
    C2 --> DB
    C3 --> DB
~~~

Suppose a pool allows at most 10 connections and 100 requests arrive concurrently: this does not open 100 connections on the database. Tasks that cannot borrow a connection immediately wait until one is returned or the wait timeout expires.

### 2.1. Logical Connections vs. Physical Connections

With HikariCP, `dataSource.getConnection()` returns a wrapper/proxy representing a physical connection. Because of this:

- Calling `close()` on a borrowed connection normally returns it to the pool instead of closing the underlying TCP socket immediately.
- Never store a borrowed connection in a global variable to reuse across multiple requests.
- Never share the same `Connection` concurrently across threads; connections carry transaction state and drivers typically do not guarantee concurrent thread safety.
- A pooled `DataSource` is designed for multiple threads requesting connections; initialize it once at the application level rather than once per request.

### 2.2. What Does a Pool Improve?

A pool primarily reduces connection creation/teardown overhead and caps concurrent database connections. A pool **does not optimize SQL by itself**: a `SELECT` missing an index remains slow, a transaction holding locks still blocks others, and an oversized pool can overload the database.

## 3. Creating a DataSource with HikariCP in Plain Java

`HikariCP` is a widely used pool implementation. With PostgreSQL, the runtime classpath needs HikariCP and the PostgreSQL JDBC driver. In Spring Boot Data JPA projects, HikariCP is normally brought in via dependencies and auto-configured by Spring.

### 3.1. Configuring HikariDataSource

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

public final class DataSourceFactory {

    private DataSourceFactory() {}

    public static HikariDataSource create() {
        HikariConfig config = new HikariConfig();

        config.setJdbcUrl(requireEnv("APP_DB_URL"));
        config.setUsername(requireEnv("APP_DB_USERNAME"));
        config.setPassword(requireEnv("APP_DB_PASSWORD"));

        config.setPoolName("shop-db-pool");
        config.setMaximumPoolSize(10);
        config.setConnectionTimeout(30_000);
        config.setMaxLifetime(1_700_000);

        return new HikariDataSource(config);
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing environment variable: " + name);
        }
        return value;
    }
}
~~~

Example environment variables for a development environment:

~~~text
APP_DB_URL=jdbc:postgresql://localhost:5432/shop
APP_DB_USERNAME=shop_app
APP_DB_PASSWORD=<securely-managed-password>
~~~

This is an illustrative configuration. In production, supply credentials through the deployment platform's secret manager, never writing real passwords in source code or logs. For databases outside a trusted network, configure TLS according to infrastructure and JDBC driver requirements.

### 3.2. Borrowing and Returning Connections Properly

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ProductReader {
    private final DataSource dataSource;

    public ProductReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String findName(long id) throws SQLException {
        String sql = "SELECT name FROM products WHERE id = ?";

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

`try-with-resources` guarantees that `ResultSet`, `PreparedStatement`, and `Connection` are closed both on normal completion and when exceptions occur. When `DataSource` is pooled, closing `Connection` returns it to the pool for reuse.

**Never call `new HikariDataSource(...)` inside each request-handling method.** Data-access classes should receive the same `DataSource` via constructor or dependency injection. If an application connects to multiple independent databases, multiple `DataSource` instances may be needed, each backed by its own pool.

### 3.3. Pool Lifecycle

Open the pool at application startup and close it at application shutdown, after components using connections have stopped. Short-lived program example:

~~~java
public static void main(String[] args) throws Exception {
    try (HikariDataSource dataSource = DataSourceFactory.create()) {
        ProductReader reader = new ProductReader(dataSource);
        System.out.println(reader.findName(42L));
    } // Pool is closed when work completes.
}
~~~

In web applications or long-running services, let Spring or the application container manage the pool lifecycle. Closing the pool while requests are still active causes connection-dependent operations to fail.

## 4. Configuring Hibernate to Share a DataSource

Hibernate can obtain connections from an existing `DataSource` instead of creating connections directly from URL, user, and password settings. When using Hibernate ORM directly, pass the `DataSource` into configuration when building `SessionFactory`:

~~~java
import com.zaxxer.hikari.HikariDataSource;
import org.hibernate.SessionFactory;
import org.hibernate.boot.MetadataSources;
import org.hibernate.boot.registry.StandardServiceRegistry;
import org.hibernate.boot.registry.StandardServiceRegistryBuilder;

HikariDataSource dataSource = DataSourceFactory.create();

StandardServiceRegistry registry =
    new StandardServiceRegistryBuilder()
        .applySetting("hibernate.connection.datasource", dataSource)
        .build();

SessionFactory sessionFactory = new MetadataSources(registry)
    .addAnnotatedClass(Product.class)
    .buildMetadata()
    .buildSessionFactory();
~~~

`Product.class` is a Hibernate/JPA entity defined by the project, such as a class annotated with `@Entity`. This snippet shows the initialization steps; real applications must handle errors during factory creation and close `SessionFactory` and the pool at shutdown. If `SessionFactory` creation fails, any registry or pool created earlier must be released.

Once configured:

~~~java
try (var session = sessionFactory.openSession()) {
    var tx = session.beginTransaction();
    try {
        Product product = session.find(Product.class, 42L);
        if (product != null) {
            product.setName("Updated name");
        }
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

Component lifecycles:

| Object | Typical Lifespan | Usage |
| --- | --- | --- |
| Pooled `DataSource` | Entire application lifetime | Shared across threads, supplies connections |
| `SessionFactory` / `EntityManagerFactory` | Entire application lifetime | Designed for sharing and opening sessions/entity managers |
| `Session` / `EntityManager` | Single unit of work / transaction | Do not share concurrently across threads |
| Borrowed JDBC `Connection` | Query / transaction scope | Used within appropriate bounds and returned to pool |
| `PreparedStatement` / `ResultSet` | Single SQL operation | Closed immediately after use |

Hibernate may borrow a connection lazily after `openSession()` and release it depending on connection handling strategy, transaction type, and configuration. **A `Session` does not necessarily hold a physical connection for its entire lifetime.** Still, long-running transactions or open result sets can keep connections checked out longer.

Avoid conflicting connection settings, such as supplying `hibernate.connection.datasource` while also setting an incompatible custom connection provider. Clearly determine which component owns the pool.

## 5. Spring Boot + Spring Data JPA

In a Spring Boot application using Hibernate as the JPA provider, the typical path is:

~~~text
Controller / Service
         |
    @Transactional
         |
Repository / EntityManager
         |
       Hibernate
         |
Spring-managed DataSource
         |
       HikariCP
         |
     JDBC Driver
         |
       Database
~~~

Typical Gradle dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    runtimeOnly 'org.postgresql:postgresql'
}
~~~

With proper dependency management, Spring Boot manages dependency versions. Illustrative `application.yml`:

~~~yaml
spring:
  datasource:
    url: ${APP_DB_URL}
    username: ${APP_DB_USERNAME}
    password: ${APP_DB_PASSWORD}
    hikari:
      pool-name: shop-db-pool
      maximum-pool-size: 10
      connection-timeout: 30000
      max-lifetime: 1700000

  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate
~~~

- `spring.datasource.*` provides connection details.
- `spring.datasource.hikari.*` configures HikariCP when Spring Boot uses HikariCP.
- `open-in-view: false` prevents keeping the persistence context open throughout web response rendering; lazy associations must be resolved via appropriate transactions/fetch plans in services.
- `ddl-auto: validate` requires the schema to already exist and match entities. It does not create tables. If migrations have not run or mismatches exist, startup may fail.

With Spring Boot auto-configuration, you normally do not define a separate `HikariDataSource` bean manually. If you must define a custom `DataSource` bean, understand how auto-configuration selects beans so you do not accidentally create two pools.

Service example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {
    private final ProductRepository productRepository;

    public ProductService(ProductRepository productRepository) {
        this.productRepository = productRepository;
    }

    @Transactional
    public void rename(long id, String newName) {
        Product product = productRepository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                "Product not found"));

        product.setName(newName);
    }
}
~~~

`ProductRepository` is the repository for `Product`. Hibernate synchronizes changes within the Spring-managed transaction. The service never manually calls `dataSource.getConnection()` or `commit()`.

## 6. Application-Server Managed DataSource and JNDI

In Jakarta EE or applications deployed to an application server, the container can create the pool, manage credentials, and expose the `DataSource` via **JNDI**. The application references only the resource name.

Example `META-INF/persistence.xml` for JTA-based JPA transactions:

~~~xml
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.0">
    <persistence-unit name="shopPU" transaction-type="JTA">
        <jta-data-source>java:comp/env/jdbc/ShopDB</jta-data-source>
        <class>com.example.shop.Product</class>
    </persistence-unit>
</persistence>
~~~

`java:comp/env/jdbc/ShopDB` is only an example and must be bound in the deployment environment. The pool is owned by the application server, so the application **must not close a container-provided `DataSource`**.

If the persistence unit uses local transactions, `<non-jta-data-source>` can be configured alongside `transaction-type="RESOURCE_LOCAL"` as appropriate for the deployment model. Do not switch JTA and RESOURCE_LOCAL arbitrarily: that distinction determines who manages transactions and how connections enlist in them.

JNDI decouples environment-specific connection details from application code. Pool size, accounts, and security policies can be configured at the server level.

## 7. Key Connection Pool Parameters

| HikariCP Setting | Role | Notes |
| --- | --- | --- |
| `maximumPoolSize` | Caps total connections in the pool (idle + in-use) | Does not automatically speed up SQL; too large can overload the DB |
| `minimumIdle` | Minimum idle connections the pool tries to maintain | Can be left at default unless custom tuning is needed |
| `connectionTimeout` | Max wait time for a task to borrow a connection | Not SQL execution time |
| `idleTimeout` | How long an idle connection may remain before eviction (subject to pool rules) | Effect depends on `minimumIdle` and other settings |
| `maxLifetime` | Expected maximum lifetime of a connection in the pool | In-use connections are not forcibly closed solely for reaching max lifetime |
| `keepaliveTime` | Interval to test/keep alive idle connections when enabled | Align with DB/proxy/network timeouts |
| `validationTimeout` | Timeout for checking if a connection is alive | Distinct from query timeout |
| `leakDetectionThreshold` | Threshold to log a warning when a connection is held too long | Diagnostic only; does not auto-reclaim at threshold |

Example values `maximumPoolSize = 10` and `connectionTimeout = 30,000ms` are illustrative, not universal defaults for every system.

### 7.1. Calculating Total Connections Across Multiple Instances

Suppose an application deploys 4 replicas, each with a maximum pool size of 15 connections. The total connections this application alone may demand is:

\[
4 \times 15 = 60
\]

You must also account for connections from other services, background jobs, admin tools, and reserve capacity. If the total exceeds database limits or practical capacity, increasing pool size per instance can destabilize the system.

Size pools based on concurrent database demand, connection hold time, database capacity, and replica count. **Concurrent HTTP requests do not necessarily equal needed connections**, because not every request accesses the database simultaneously.

### 7.2. Timeouts Have Distinct Roles

- **Pool connection timeout:** max wait to *borrow a connection*.
- **Query/statement timeout:** max time allowed for *SQL execution*, depending on API and JDBC driver.
- **Transaction timeout:** max duration of the entire transaction, if supported/configured by the transaction manager.
- **Driver connect/socket timeout:** network-level limits for establishing a connection or socket read/write.

Raising `connectionTimeout` will not cure a slow query missing an index. Nor is `maxLifetime` a transaction time limit.

## 8. Transactions and Connection Usage

### 8.1. With Direct JDBC

Without an external transaction manager, JDBC manages transactions manually:

~~~java
public void transferStock(DataSource ds,
                          long sourceId,
                          long destinationId,
                          int quantity) throws SQLException {
    try (Connection connection = ds.getConnection()) {
        connection.setAutoCommit(false);

        try {
            try (PreparedStatement dec = connection.prepareStatement(
                    "UPDATE inventory SET stock = stock - ? " +
                    "WHERE product_id = ? AND stock >= ?")) {
                dec.setInt(1, quantity);
                dec.setLong(2, sourceId);
                dec.setInt(3, quantity);
                if (dec.executeUpdate() != 1) {
                    throw new IllegalStateException("Insufficient stock");
                }
            }

            try (PreparedStatement inc = connection.prepareStatement(
                    "UPDATE inventory SET stock = stock + ? " +
                    "WHERE product_id = ?")) {
                inc.setInt(1, quantity);
                inc.setLong(2, destinationId);
                if (inc.executeUpdate() != 1) {
                    throw new IllegalStateException("Destination missing");
                }
            }

            connection.commit();
        } catch (SQLException | RuntimeException ex) {
            connection.rollback();
            throw ex;
        }
    }
}
~~~

This example illustrates two UPDATE statements within **the same connection/transaction**. Complete inventory logic also requires handling concurrency, locking, bounds checking, and idempotency. The application must cleanly end the transaction before returning the connection to the pool.

### 8.2. With Hibernate- or Spring-Managed Transactions

In a JPA/Spring `@Transactional` application, the transaction manager coordinates connections and commit/rollback. If code directly calls `dataSource.getConnection()` outside the transaction-enlistment mechanism, the new SQL **may execute on a separate transaction**.

To run JDBC on the connection currently bound to a Hibernate session, use Hibernate's API:

~~~java
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);

session.doWork(connection -> {
    try (PreparedStatement ps = connection.prepareStatement(
            "UPDATE products SET last_checked_at = ? WHERE id = ?")) {
        ps.setTimestamp(1, timestamp);
        ps.setLong(2, productId);
        ps.executeUpdate();
    }
});
~~~

`doWork()` supplies the session's connection; do not close the connection or call commit/rollback inside the callback. Transaction lifecycle remains managed outside. With Spring JDBC, `JdbcTemplate` can also participate in Spring transactions when `DataSource` and the transaction manager are properly configured.

**Note:** native SQL or direct JDBC can modify database rows while managed entities in the persistence context still hold stale state. When mixing access mechanisms, consider calling `flush()` before raw SQL and `refresh()`, `clear()`, or another synchronization strategy afterward to avoid reading stale data. Sharing a connection/transaction does not automatically update managed entities.

## 9. Common Connection Errors

### 9.1. Connection Acquisition Timeout

Messages such as `Connection is not available, request timed out` appear when all pool connections are in use and none become free within `connectionTimeout`.

Potential causes include:

- Long-running transactions holding connections, e.g., making external HTTP calls while a database transaction remains open.
- Forgetting to close `Connection` on some code branch.
- Slow SQL, lock waits, or database overload.
- Traffic spikes or a pool smaller than concurrent demand.
- Network/database unable to establish new connections.

Inspect active, idle, pending/waiting counts, connection hold times, and SQL latency before enlarging the pool.

### 9.2. `Too many connections`

The database hit its connection limit, possibly due to many replicas, multiple pools, or pools instantiated repeatedly per request/repository. Calculate total connections across the entire application and other services before changing configuration.

### 9.3. Connections Closed After Idle Periods

The database, proxy, load balancer, or network equipment can drop idle or aged sockets. Align network/DB idle policies with `maxLifetime`, `keepaliveTime`, and JDBC driver timeouts. Do not increase every timeout arbitrarily.

### 9.4. Wrong Driver, URL, or Permissions

Errors like `No suitable driver`, bad credentials, or unreachable hosts typically surface before the ORM runs queries. Verify the driver on the runtime classpath, JDBC URL, host/port, account, schema privileges, DNS, firewall, and TLS.

### 9.5. Connection Leaks vs. Long Hold Times

A connection held for a long time is not always a leak: huge queries, lock waits, or long transactions show the same symptom. `leakDetectionThreshold` only logs a diagnostic warning and does not force-close connections. Cross-check stack traces, transaction durations, and metrics.

## 10. Metrics to Monitor

| Metric | Interpretation |
| --- | --- |
| Active connections | Tasks currently holding a connection |
| Idle connections | Connections available to lend |
| Pending threads/waiting requests | Tasks queued waiting for a connection |
| Connection acquisition time | Latency from requesting to borrowing a connection |
| Connection usage/hold time | Duration a connection is held; tied to transactions and SQL |
| Connection creation/failures | Driver, network, database, or connection-limit failures |
| SQL latency/lock waits | Bottleneck may reside in the database |

HikariCP supports exporting metrics through application integrations. In Spring Boot, Actuator/Micrometer can expose pool metrics when appropriately configured. Inspect SQL logs and query durations, while avoiding logging passwords or sensitive bind parameter values.

## 11. Design Principles to Prevent Errors

### 11.1. Single Owner per Pool

- **Java SE:** the application creates `HikariDataSource` and closes it at shutdown.
- **Spring Boot:** Spring creates/manages `DataSource` and Hibernate uses that bean.
- **Jakarta EE:** the container creates the pool; JPA references it via JNDI.

Do not create extra private pools inside repositories targeting the same database and access policy.

### 11.2. Choose the Right Scope

`DataSource` and `SessionFactory` are shared infrastructure components. `Session`/`EntityManager` holds entity state per unit of work; `Connection` carries transaction state; `PreparedStatement`/`ResultSet` belong to one SQL execution. **Sharing a connection pool does not mean requests share the same `Connection` or `Session` object.**

### 11.3. A Pool Does Not Replace Transactions

A connection serves different requests over time, so transactions must terminate properly before the connection is returned and reused. Place transaction boundaries clearly in services, avoid holding transactions across unnecessary network I/O, and handle rollbacks consistently.

### 11.4. Close Resources in Reverse Ownership Order

If the application creates all resources, at shutdown stop accepting new work, finish active transactions, close `SessionFactory` and dependent components, and finally close `DataSource`/pool. If a container owns the pool, close only the resources owned by the application.

## 12. Practical Progression from Plain Java to Spring Boot

Suppose you are building a product API backed by PostgreSQL:

**Phase A — Plain Java:** create one `HikariDataSource` at startup, inject it into data-access classes, and use `try-with-resources` for connections and statements. Close the pool when the program stops.

**Phase B — Add Hibernate:** initialize `SessionFactory` using the existing `DataSource`; repositories manipulate entities via `Session`. Design explicit transaction boundaries for each unit of work.

**Phase C — Move to Spring Boot:** place URL, credentials, and pool settings in `application.yml`/environment variables. Use Spring Data JPA with `@Transactional` in services. Verify no duplicate self-created pools remain.

**Phase D — Scale Out:** deploy 5 replicas, each with max 10 connections, meaning this service alone can demand up to 50 connections. Measure active, waiting, acquisition time, hold time, and SQL latency before tuning pool size. Also check database limits and other applications.

### Self-Check Exercises

1. Why can calling `new HikariDataSource(...)` per request overload a database even when each request runs only one query?
2. With a pooled `DataSource`, what normally happens at the end of `try (Connection c = dataSource.getConnection())`?
3. If a service runs 6 replicas with a max of 12 connections each, how many connections might that service alone request?
4. An API reports connection acquisition timeouts. Which metrics should be inspected before increasing `maximumPoolSize`?
5. Why can borrowing `DataSource.getConnection()` directly inside a Spring/JPA-managed transaction cause SQL to execute outside that transaction?
6. Why should Hibernate `SessionFactory` and `Session` never share the same scope?

**Hints:** (1) multiple pools create far more total connections than expected; (2) `close()` normally returns the connection to the pool; (3) `6 × 12 = 72`; (4) active, waiting, connection hold time, and SQL latency; (5) the new connection may not be enlisted properly; (6) the factory is shared infrastructure whereas a session holds per-unit-of-work ORM state.

---

When bootstrapping Hibernate/JPA, clearly identify **who creates the DataSource, who manages the pool, who manages transactions, and when each connection is returned**. A centrally managed `DataSource` enables connection reuse, caps database load, and stabilizes operations; business code must keep transactions, `Session`/`EntityManager`, and JDBC resources within proper scopes.
