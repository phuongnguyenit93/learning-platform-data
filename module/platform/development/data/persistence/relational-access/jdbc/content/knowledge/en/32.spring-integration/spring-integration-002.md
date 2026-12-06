# Using a Configured `DataSource` in a Spring Application

In the **Spring Integration** chapter, a Java application can continue using **JDBC** to access relational databases, execute parameterized SQL, perform CRUD operations, read `ResultSet`, manage transactions, batch statements, and handle errors. The difference compared to a plain Java application is that **Spring manages the `DataSource` object** and supplies it to components that need it, rather than having every DAO manually create connections via `DriverManager.getConnection(...)`.

With Spring Boot, a `DataSource` can often be **auto-configured** from `application.yml` and dependencies on the classpath. In Spring Framework without Boot, you can declare a `DataSource` using `@Bean`. In both cases, repositories should receive their dependencies via constructor injection; when participating in `@Transactional`, code must acquire connections through Spring's transaction mechanism.

This lesson helps you:

- Understand the role of `javax.sql.DataSource` and connection pools in Spring.
- Configure and inject a `DataSource` into JDBC code.
- Use `PreparedStatement`/`ResultSet` with proper lifecycles.
- Distinguish between directly acquired connections and connections managed by the Spring transaction manager.
- Use `JdbcTemplate`, `DataSourceUtils`, and `@Transactional` properly.
- Handle multiple DataSources, transaction errors, timeouts, access control, and testing.

## 1. `DataSource` Is Still a JDBC API

`DataSource` belongs to JDBC's `javax.sql` package, not a Spring-specific database type:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;

try (Connection conn = dataSource.getConnection()) {
    // conn is JDBC's java.sql.Connection.
}
~~~

A `DataSource` may allocate a new connection every time or use a **connection pool** to reuse physical connections. Spring simply manages the lifecycle and dependency injection for this bean.

| Component | Responsibility | Examples |
| --- | --- | --- |
| `DataSource` | Supplies `Connection` to the application | `HikariDataSource`, container `DataSource` |
| Connection pool | Limits and reuses physical connections | HikariCP |
| JDBC driver | Translates JDBC APIs into DBMS communication | pgJDBC, MySQL Connector/J |
| `Connection` | Executes SQL, manages JDBC transactions/isolation | `setAutoCommit`, `commit`, `rollback` |
| `PreparedStatement` | Passes parameters safely, executes SQL | `setLong`, `setString`, `executeUpdate` |
| `ResultSet` | Reads returned rows | `next`, `getObject` |
| Spring container | Creates/injects/closes beans per configuration | `@Configuration`, `@Bean`, `@Component` |

Diagram:

~~~mermaid
flowchart TD
    S["Spring ApplicationContext"] --> DS["DataSource bean"]
    S --> A["ProductRepository"]
    S --> B["WalletTransferService"]
    S --> JT["JdbcTemplate bean"]
    A --> DS
    B --> JT
    JT --> DS
    DS --> P["Connection pool, if present"]
    P --> DR["JDBC driver"]
    DR --> DB["PostgreSQL / MySQL / DBMS"]
~~~

**Benefits of Spring owning the `DataSource`:**

1. URL, username, password, timeouts, and pool size live in **one configuration place**.
2. Repositories depend on an interface, without hardcoding drivers and credentials.
3. Multiple components share the same pool instead of creating a separate pool per request.
4. Spring can manage the lifecycle and close pool resources on application shutdown.
5. The transaction manager can coordinate JDBC calls that use the exact same `DataSource`.
6. Integration tests can swap the `DataSource` for a dedicated test DB.

**Note:** “Using the same `DataSource`” **does not mean every method automatically uses the same connection**. A pool may hand out different connections on each checkout. When a shared transaction is required, Spring's binding mechanism must be used properly.

## 2. Where Do Spring Framework and Spring Boot Differ?

**Spring Framework** provides the bean container, `JdbcTemplate`, `DataSourceUtils`, and transaction management. **Spring Boot** adds auto-configuration and convention-based property binding.

| Task | Spring Framework | Spring Boot |
| --- | --- | --- |
| Create `DataSource` | Declare bean manually or configure via container | Can auto-create from `spring.datasource.*` |
| Choose pool | Add and configure implementation manually | Typically prefers HikariCP when dependencies are present |
| Create `JdbcTemplate` | Usually declare `@Bean` manually | Can be auto-configured |
| Create transaction manager | Declare manager and enable transactions | Auto-configured when conditions are met |
| Environment config | `@Value`, properties, secrets | Externalized config, profiles, property binding |

Not every Spring Boot application gets a `DataSource` bean: JDBC-related dependencies, a driver, and proper configuration are required. If you manually define your own bean, default auto-configuration may back off.

## 3. Using `spring-boot-starter-jdbc` in Spring Boot

For a Maven project using Spring Boot dependency management, dependencies typically look like this:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

In this example, the target DBMS is PostgreSQL. If the application uses MySQL, SQL Server, or another DBMS, replace the JDBC driver and URL accordingly. No explicit dependency versions are needed in this snippet if a BOM/parent already manages them; otherwise, the project must supply compatible versions.

### Example `application.yml`

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/inventory_db
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 30000
      validation-timeout: 5000
~~~

Explanation:

- `spring.datasource.url`: JDBC URL pointing to the target DBMS; `localhost` only fits when the DB actually runs on that host.
- `username` and `password`: resolved from environment variables or secrets provisioned to the application.
- `maximum-pool-size`: caps the number of physical connections managed by the pool per configuration.
- `minimum-idle`: number of idle connections the pool tries to maintain under suitable conditions.
- `connection-timeout`: wait time to **acquire a connection from HikariCP**, in milliseconds; not a SQL execution time limit.
- `validation-timeout`: time the pool allows for validating whether a connection is still alive; also not a query timeout.

These numbers are **example configuration values only**, not optimal settings for every application.

### Do You Need to Declare the Driver Class?

In typical cases, Boot detects the driver from the URL and classpath. You can still declare it explicitly when needed:

~~~yaml
spring:
  datasource:
    driver-class-name: org.postgresql.Driver
~~~

More importantly, the JDBC driver dependency must actually be present and compatible with the server. Listing a class name without the driver JAR will not allow the application to open connections.

### Why Not Commit Real Passwords?

Do not place production credentials in files committed to Git. Use deployment environment variables, a secret manager, a vault, or a secure configuration mechanism. Ensure startup logs, error messages, and observability tools do not print passwords or JDBC URLs containing sensitive details.

## 4. Injecting `DataSource` with Constructor Injection

In Spring, any registered bean class can accept `DataSource` through its constructor:

~~~java
import javax.sql.DataSource;
import org.springframework.stereotype.Component;

@Component
public class DatabaseInfo {
    private final DataSource dataSource;

    public DatabaseInfo(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String implementationName() {
        return dataSource.getClass().getName();
    }
}
~~~

The repository does not need to know the username, URL, pool size, or how the driver is instantiated. The Spring container supplies the dependency during bean initialization.

Constructor injection helps:

- Keep dependencies explicit, typically as `final` fields.
- Make testing straightforward with a dedicated `DataSource`.
- Catch missing-bean configuration errors early.
- Avoid manually looking up `ApplicationContext` inside every method.

`getClass().getName()` reveals the `DataSource` class or proxy, but **does not prove** the pool is functioning properly. To verify connectivity, execute a test query with a deadline and use health/metrics tooling.

### Do Not Create a Pool Inside Each Repository

Wrong:

~~~java
@Repository
class BadRepository {
    private final HikariDataSource pool =
        new HikariDataSource(); // A separate, unconfigured pool.
}
~~~

A repository creating its own `DataSource` scatters configuration and risks leaks. If pools were created per request, physical connection counts could grow out of control.

The right approach is to **inject the configured `DataSource` bean** from Spring.

## 5. Using `DataSource` Directly with `PreparedStatement` and `ResultSet`

This is a plain JDBC example inside a Spring repository. It is intended for **standalone reads that do not need to participate in an existing Spring transaction**.

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import org.springframework.stereotype.Repository;

record Product(long id, String name, long priceCents) {}

@Repository
public class PlainJdbcProductReader {
    private final DataSource dataSource;

    public PlainJdbcProductReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<Product> findById(long productId)
            throws SQLException {
        String sql = """
            SELECT id, name, price_cents
            FROM products
            WHERE id = ?
            """;

        try (Connection conn = dataSource.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, productId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Product(
                    rs.getLong("id"),
                    rs.getString("name"),
                    rs.getLong("price_cents")
                ));
            }
        }
    }
}
~~~

This is standard JDBC: parameterized SQL, closing `ResultSet`, `PreparedStatement`, and `Connection` via `try-with-resources`.

With a pooled `DataSource`, `Connection.close()` usually returns the **logical connection to the pool** rather than necessarily closing the physical socket. Even so, always close the logical connection within the proper scope so the pool is not exhausted.

**Important warning:** Inside Spring `@Transactional`, calling `dataSource.getConnection()` directly against a pool **can return a connection not bound to the current transaction by the transaction manager**. This snippet is not suitable for coordinating multiple atomic writes under `@Transactional`. The correct approach is covered in sections 7–9.

## 6. `JdbcTemplate` Is the Common Way to Use a DataSource in Spring

Spring JDBC provides `JdbcTemplate`, a utility class built on `DataSource` and the JDBC APIs:

- Acquires a connection compatible with Spring transactions.
- Creates and closes statements and result sets.
- Binds SQL parameters.
- Calls `executeQuery()`/`executeUpdate()`.
- Maps rows into Java objects.
- Translates `SQLException` into `DataAccessException` subclasses.

Example:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class ProductRepository {
    private final JdbcTemplate jdbc;

    public ProductRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<Product> findById(long id) {
        List<Product> results = jdbc.query(
            """
            SELECT id, name, price_cents
            FROM products
            WHERE id = ?
            """,
            (rs, rowNum) -> new Product(
                rs.getLong("id"),
                rs.getString("name"),
                rs.getLong("price_cents")
            ),
            id
        );
        return results.stream().findFirst();
    }

    public int rename(long id, String newName) {
        return jdbc.update(
            "UPDATE products SET name = ? WHERE id = ?",
            newName, id
        );
    }
}
~~~

`JdbcTemplate` is not an ORM: you still write SQL, pick columns, inspect affected row counts, and define transactions. It reduces boilerplate and, notably, ensures connections are acquired and released properly when Spring manages transactions.

### Using Named Parameters

For longer SQL queries, Spring provides `NamedParameterJdbcTemplate`:

~~~java
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

int changed = namedJdbc.update(
    """
    UPDATE products
    SET name = :name
    WHERE id = :id
    """,
    Map.of("name", "Keyboard", "id", 100L)
);
~~~

`:name` and `:id` are named parameters processed by Spring; underneath, values are still bound safely using JDBC.

**Do not confuse parameterization with authorization.** A query with `WHERE id = ?` does not protect another tenant's data if policy requires `tenant_id = ?`. The repository layer must enforce authorization predicates as a mandatory rule.

## 7. Which DataSource Does `@Transactional` Bind To?

For local JDBC transactions, Spring typically manages connections for **a single DataSource** via a transaction manager such as `JdbcTransactionManager` or `DataSourceTransactionManager`.

~~~mermaid
sequenceDiagram
    participant API as Controller/Caller
    participant Proxy as Spring transactional proxy
    participant TM as JDBC Transaction Manager
    participant Repo as JdbcTemplate Repository
    participant DB as Database
    API->>Proxy: transfer(...)
    Proxy->>TM: Begin transaction
    TM->>TM: Bind Connection to thread
    Proxy->>Repo: UPDATE wallet A
    Repo->>DB: Use bound Connection
    Proxy->>Repo: UPDATE wallet B
    Repo->>DB: Same transaction Connection
    alt Success
       Proxy->>TM: commit()
    else RuntimeException
       Proxy->>TM: rollback()
    end
~~~

Key conditions:

1. The transaction manager must manage **the same DataSource** that `JdbcTemplate` uses.
2. Calls to the `@Transactional` method must pass through Spring's transaction mechanism, typically a Spring proxy.
3. All SQL statements needing atomicity must share **the same connection/transaction**.
4. The DBMS/storage engine must support transactions.
5. Errors requiring rollback must propagate out or be marked rollback-only according to policy.

### Money Transfer Example Using `JdbcTemplate` and `@Transactional`

Suppose the table is:

~~~sql
CREATE TABLE wallets (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(19, 2) NOT NULL CHECK (balance >= 0)
);
~~~

Service:

~~~java
import java.math.BigDecimal;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class WalletTransferService {
    private final JdbcTemplate jdbc;

    public WalletTransferService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void transfer(
            long fromId, long toId, BigDecimal amount
    ) {
        if (fromId == toId || amount == null
                || amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Invalid transfer request"
            );
        }

        int debited = jdbc.update(
            """
            UPDATE wallets
            SET balance = balance - ?
            WHERE id = ? AND balance >= ?
            """,
            amount, fromId, amount
        );

        if (debited != 1) {
            throw new IllegalStateException(
                "Source wallet missing or insufficient balance"
            );
        }

        int credited = jdbc.update(
            """
            UPDATE wallets
            SET balance = balance + ?
            WHERE id = ?
            """,
            amount, toId
        );

        if (credited != 1) {
            throw new IllegalStateException(
                "Destination wallet not found"
            );
        }
    }
}
~~~

When the credit statement fails and the method throws `IllegalStateException`, the Spring transaction manager requests a rollback of the current transaction under default rules. The debit from the first step will not be committed if both SQL statements actually ran in the same transaction.

This example covers **a transaction within a single DBMS**; real payment systems also require concurrency control, idempotency, transaction ledgers, reconciliation, and other business rules.

### Why Not Call `commit()` Manually in a Repository?

Under `@Transactional`, the service layer and transaction manager define transaction boundaries. If a repository calls `Connection.commit()` on its own, it may confirm data **before** the entire business flow completes.

Repositories should just run SQL and return results; committing and rolling back belong to the designated transaction layer.

## 8. Critical Mistake: Acquiring a Connection Directly Inside a Spring Transaction

Suppose a `@Transactional` method calls a repository:

~~~java
// POTENTIALLY WRONG when participation in @Transactional is needed:
try (Connection conn = dataSource.getConnection()) {
    // JDBC here may use a different Connection
    // than the Connection Spring bound to the thread.
}
~~~

A standard pooled `DataSource` may hand out another connection with default auto-commit enabled. In that case, even if the service's `@Transactional` rolls back, the repository's SQL may already have committed independently.

**The right approach for new Spring code:** use `JdbcTemplate` or Spring's connection helper `DataSourceUtils`.

### `DataSourceUtils` When You Want to Keep Writing Plain JDBC

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import org.springframework.jdbc.datasource.DataSourceUtils;
import org.springframework.stereotype.Repository;

@Repository
public class ScopedJdbcProductWriter {
    private final DataSource dataSource;

    public ScopedJdbcProductWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int rename(long id, String name)
            throws SQLException {
        Connection conn =
            DataSourceUtils.getConnection(dataSource);

        try {
            try (PreparedStatement ps = conn.prepareStatement(
                    "UPDATE products SET name = ? WHERE id = ?")) {
                ps.setString(1, name);
                ps.setLong(2, id);
                return ps.executeUpdate();
            }
        } finally {
            DataSourceUtils.releaseConnection(
                conn, dataSource
            );
        }
    }
}
~~~

`DataSourceUtils.getConnection(...)` is designed to interact with the connection bound to the current transaction. `releaseConnection(...)` closes/returns the connection only when appropriate, without disrupting a connection held by the Spring transaction manager.

**Do not use `try (Connection conn = DataSourceUtils.getConnection(...))`**: auto-close can interfere with the lifecycle of a connection controlled by the transaction manager. Close only statements and result sets with try-with-resources; release the connection using `DataSourceUtils.releaseConnection(...)`.

For legacy JDBC code that is hard to refactor, Spring also offers `TransactionAwareDataSourceProxy`. This wrapper can make legacy `getConnection()` calls participate in Spring's transaction infrastructure under proper conditions. However, do not introduce multi-layered proxies arbitrarily; for new code, `JdbcTemplate` or `DataSourceUtils` is cleaner and easier to test.

## 9. Limitations of `@Transactional` You Need to Understand

### 9.1. Self-Invocation

~~~java
@Service
class OrderService {
    void outerMethod() {
        innerMethod(); // Direct call on this.
    }

    @Transactional
    public void innerMethod() {
        // A transaction might not be started in proxy mode.
    }
}
~~~

In Spring's standard proxy model, a call within the same object does not pass through the proxy, so the annotation on the internally called method may have no effect. Refactor the service design so transactional calls go through a Spring-managed bean, or use an appropriate transaction mechanism.

### 9.2. Runtime Exceptions and Checked Exceptions

By default, Spring typically rolls back on `RuntimeException` and `Error`, but **does not roll back by default on all checked exceptions**.

~~~java
@Transactional(rollbackFor = SQLException.class)
public void updateWithRawJdbc() throws SQLException {
    // Calls raw JDBC and throws SQLException.
}
~~~

If a checked exception must trigger a rollback, configure `rollbackFor` or an equivalent rule. `JdbcTemplate` generally throws unchecked `DataAccessException`, fitting the default behavior for most SQL error paths.

Do not catch and swallow an exception just to return a default value if business logic requires a rollback. When an exception does not escape the method, the transaction manager may treat the method call as successful unless rollback-only is already set or a DB error prevents commit.

### 9.3. Asynchrony and New Threads

Imperative JDBC transactions are typically bound to a **thread**. Running JDBC inside `CompletableFuture.runAsync(...)` or `@Async` does not automatically carry over the caller thread's transaction.

If asynchronous work needs to write to the DB, design a **separate transaction** per task, handle results/reconciliation, and never arbitrarily share the same `Connection` across multiple threads.

### 9.4. Multiple Databases

A local JDBC transaction manager normally manages **one DataSource**. A `@Transactional` call does not automatically create an atomic transaction across two different DataSources. If writing concurrently to two systems, design distributed transactions or outbox/saga/compensation patterns according to real requirements.

## 10. Declaring `DataSource` Manually in Spring Framework

When not using Spring Boot auto-configuration, or when custom configuration is required, you can declare `DataSource` with `@Bean`. Example with Spring Framework + HikariCP:

~~~java
import javax.sql.DataSource;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class JdbcConfig {
    @Bean
    public DataSource dataSource(
            @Value("${app.db.url}") String url,
            @Value("${app.db.user}") String user,
            @Value("${app.db.password}") String password
    ) {
        HikariConfig cfg = new HikariConfig();
        cfg.setJdbcUrl(url);
        cfg.setUsername(user);
        cfg.setPassword(password);
        cfg.setMaximumPoolSize(12);
        return new HikariDataSource(cfg);
    }

    @Bean
    public JdbcTemplate jdbcTemplate(DataSource dataSource) {
        return new JdbcTemplate(dataSource);
    }

    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource
    ) {
        return new JdbcTransactionManager(dataSource);
    }
}
~~~

This example requires HikariCP and appropriate Spring JDBC/transaction dependencies. The `app.db.*` properties must be supplied from a secure configuration source; plain Spring configurations may also require registering an appropriate property source.

`JdbcTransactionManager` is a transaction manager provided by Spring JDBC in supported versions; `DataSourceTransactionManager` is another common choice. Both manage local transactions backed by a JDBC `DataSource`.

**Do not define beans manually if Boot auto-configuration already meets your needs.** Once you declare `@Bean DataSource`, Boot may stop creating default beans. Properties such as `spring.datasource.hikari.*` do not automatically bind to your manually created bean; you must configure it explicitly using your chosen approach.

## 11. Multiple `DataSource`s: Specify Beans and Transaction Managers Explicitly

If an application uses both an orders DB and a reporting DB:

~~~java
@Component
public class ReportService {
    private final DataSource reporting;

    public ReportService(
            @Qualifier("reportingDataSource")
            DataSource reporting
    ) {
        this.reporting = reporting;
    }
}
~~~

This pattern requires the application to actually declare a `reportingDataSource` bean. If multiple DataSources share the same type without `@Qualifier` or `@Primary`, Spring may not know which bean to inject.

With a named transaction manager, you can write:

~~~java
@Transactional("ordersTransactionManager")
public void performOrderOperation() {
    // Repositories must use the JdbcTemplate/DataSource
    // associated with ordersTransactionManager.
}
~~~

Never assume the orders transaction manager will automatically roll back operations using the reporting `DataSource`. Verify both the transactional method and the bean wiring path when multiple data sources exist.

## 12. A Connection Pool Is Not a Transaction Manager

Pools and transactions serve two distinct roles:

- **The pool** manages **physical/logical connections**, capping concurrency and wait times when borrowing.
- **The transaction manager** manages **begin/commit/rollback boundaries** and connection binding for a unit of business work.
- **`JdbcTemplate`** executes SQL using the connection aligned with Spring's transaction when configured properly.

| Operation | Controlling Entity |
| --- | --- |
| `dataSource.getConnection()` | DataSource/pool |
| `Connection.close()` on a pooled connection | Returns logical connection to pool per implementation |
| `@Transactional` | Spring transaction interceptor/manager |
| `JdbcTemplate.update()` in a transaction | Spring JDBC using the transaction-bound connection |
| Pool exhaustion timeout | Pool, not equivalent to query timeout |
| `Statement.setQueryTimeout()` | JDBC driver and DBMS per support |
| `Connection.setNetworkTimeout()` | JDBC driver/network layer per support |

**Common misconception:** `spring.datasource.hikari.connection-timeout: 30000` means waiting up to roughly 30 seconds to borrow a connection per Hikari configuration—it does **not** mean every `SELECT` query will automatically cancel after 30 seconds.

Query timeouts and transaction timeouts have separate APIs and policies, and their enforcement must be tested on the target driver/DBMS.

### When the Pool Is Overloaded

A larger pool size is not inherently faster. Consider total connections across **all application instances**, how long each transaction holds a connection, lock waits, query plans, batch/reporting jobs, and DBMS limits.

Monitor active/idle/pending connections, connection acquisition time, query latency, transaction duration, deadlocks, and connection errors. Close `ResultSet`/`Statement` promptly to avoid holding connections unnecessarily.

## 13. Security and Session State When Reusing Connections

Centralizing `DataSource` helps control credentials and access rights, while creating shared responsibilities:

1. Use a **least-privilege** DB runtime role for application operations; separate migration roles when appropriate.
2. Never accept database usernames/passwords from user requests to grant DB permissions arbitrarily.
3. Parameterized SQL protects values from injection, but does not automatically add `tenant_id`/`owner_id`. Authorization must still be enforced in queries or DB policies.
4. If using PostgreSQL Row-Level Security or session variables, reset scope between pooled connection reuses.
5. Prefer transaction-local context when supported by the DBMS, and test commit, rollback, timeouts, and exceptions.
6. Configure TLS/server certificate validation properly for the driver; do not assume every “ssl=true” option verifies hostnames/certificates.
7. Never log passwords or tokens in SQL logs, metric labels, or custom exception messages.

A logical connection used by tenant A and returned to the pool can be borrowed next by tenant B. If the driver/server session still retains a stale `search_path` or tenant variable, tenant B could read out-of-scope data. This is a **connection state hygiene** bug, not a `PreparedStatement` flaw.

## 14. Testing DataSource Configuration and Real Transactions

An integration test should verify:

- The Spring container creates the expected `DataSource` and `JdbcTemplate`.
- URL, driver, schema, and runtime DB role match the test environment.
- All operations inside a `@Transactional` method share the same transaction.
- When the second step fails, the first step rolls back.
- Connections return to the pool upon completion or exception.
- Multiple DataSources are not mismatched.
- Schemas/constraints, isolation, and generated keys are tested against the target DBMS.

### JUnit 5 + Spring Boot Integration Test Example

Assume `WalletTransferService` is registered as a bean and the `wallets` table exists on a **dedicated test database**. This test **does not wrap the test method itself in `@Transactional`**, allowing the service to open/close its own transaction so the subsequent read observes the committed state.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class WalletTransferIntegrationTest {
    @Autowired WalletTransferService transfers;
    @Autowired JdbcTemplate jdbc;

    @Test
    void rollbackWhenDestinationIsMissing() {
        long sourceId = 501001L;
        long missingTargetId = 999999L;

        // Run only on a test DB with isolated fixture data.
        jdbc.update(
            "INSERT INTO wallets(id, balance) VALUES (?, ?)",
            sourceId, new BigDecimal("100.00")
        );

        try {
            assertThrows(IllegalStateException.class, () ->
                transfers.transfer(
                    sourceId, missingTargetId,
                    new BigDecimal("30.00")
                )
            );

            BigDecimal after = jdbc.queryForObject(
                "SELECT balance FROM wallets WHERE id = ?",
                BigDecimal.class,
                sourceId
            );

            assertNotNull(after);
            assertEquals(0,
                new BigDecimal("100.00").compareTo(after));
        } finally {
            jdbc.update(
                "DELETE FROM wallets WHERE id = ?",
                sourceId
            );
        }
    }
}
~~~

**Limitations and preparation:**

- `missingTargetId` must definitely **not exist** in the fixture.
- Use a dedicated schema/DB or unique fixture identifiers; do not run other tests concurrently on the same IDs.
- The test writes and cleans up real data in the test DB; never point it at production.
- If errors occur during setup or cleanup, organize fixtures/transactions so the test does not leave orphaned rows.
- This test verifies **service rollback when invoked through a Spring bean**. A test that merely asserts an exception—or wraps itself in a rolling-back outer transaction—may fail to prove this clearly.

### `@JdbcTest` Can Replace the DataSource with an Embedded DB

In some Spring Boot test slice setups, `@JdbcTest` can automatically replace the `DataSource` with an embedded DB if present on the classpath. When testing against target PostgreSQL/MySQL, configure it not to replace the `DataSource`, for example in Boot versions supporting the annotation:

~~~java
import org.springframework.boot.test.autoconfigure.jdbc.JdbcTest;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;

@JdbcTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class JdbcTargetDatabaseTest {
    // Tests using the DataSource configured for the test DB.
}
~~~

`Replace.NONE` does not start a DBMS automatically: the project must still provide a server/container, credentials, and migrations. Across different Boot versions, check the exact packages/APIs of the corresponding test annotations.

Do not rely on tests against H2 in PostgreSQL compatibility mode to conclude that all PostgreSQL transaction/locking semantics, RLS, JSONB, or generated keys are proven.

## 15. Distinguishing `SQLException` and `DataAccessException`

Plain JDBC can throw checked `SQLException`:

~~~java
try {
    int updated = ps.executeUpdate();
} catch (SQLException error) {
    System.err.println("SQLState: " + error.getSQLState());
    System.err.println("Vendor code: " + error.getErrorCode());
    throw error;
}
~~~

`JdbcTemplate` normally translates these into subclasses of `org.springframework.dao.DataAccessException` (unchecked), categorizing DB errors without forcing every method to declare `throws SQLException`.

~~~java
import org.springframework.dao.DataAccessException;

try {
    repository.rename(productId, "New Name");
} catch (DataAccessException error) {
    // Let the transaction manager recognize the required failure.
    throw error;
}
~~~

Do not assume every driver maps to the exact same specific subclass. When diagnosing, inspect the root cause, SQLState, vendor code, and logs.

Merely placing `@Repository` on a plain-JDBC class **does not automatically translate all `SQLException`s thrown by that class**. `JdbcTemplate` performs exception translation within the APIs it manages.

With PostgreSQL, many SQL errors inside a transaction place the transaction in an aborted state requiring rollback. Do not attempt to continue sending SQL just because Java code caught an exception.

## 16. Common Configuration and Usage Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Every DAO reads JDBC URL and calls `DriverManager` | Scattered config, bypasses pooling | Inject `DataSource` bean |
| Creating a Hikari pool per request | Connection explosion and leaks | Single Spring-managed pool |
| Defining `@Bean DataSource` manually and expecting Boot to still bind all old properties | Config mismatch | Choose auto-config or manual bean clearly |
| `@Transactional` combined with direct `dataSource.getConnection()` | SQL may run outside transaction | `JdbcTemplate` or `DataSourceUtils` |
| Using try-with-resources for a connection acquired via `DataSourceUtils` | Closes transaction-bound connection prematurely | `releaseConnection` |
| Repository manually commits inside a service transaction | Breaks atomicity | Let transaction manager own commits |
| `@Transactional` method called via `this` | Proxy usually does not intercept | Separate bean / adjust design |
| Swallowing mandatory exceptions | Transaction may partially commit | Rethrow or mark rollback-only |
| Using checked exceptions without `rollbackFor` | May not roll back | Configure proper policy |
| Spawning a new thread inside a transaction assuming same connection | Transaction is thread-bound | Dedicated transaction per task |
| Multiple DataSources without qualifiers | Injecting/transacting wrong DB | `@Qualifier` and separate managers |
| Confusing Hikari connection timeout with SQL timeout | Misdiagnosing pool bottlenecks | Measure and configure each timeout properly |
| Testing only the happy path | Hides pool/rollback bugs | Integration test on target DB |
| Leaving session tenant context on pooled connections | Cross-request scope leak | Transaction-local / reset state |
| Storing real passwords in Git files | Secret exposure | Use secret manager / env vars |
| Increasing max pool size without measuring DB load | DBMS may overload even faster | Monitor pool, queries, and lock waits |

## 17. Practice Scenarios

**Scenario A.** Spring Boot has `spring.datasource.url`, username/password, and the `spring-boot-starter-jdbc` dependency. Does a repository need to call `DriverManager.getConnection(...)`?

**Answer:** Usually no. Boot can create a `DataSource` bean and the repository injects it. Use `JdbcTemplate` or lifecycle-aware JDBC according to transaction goals.

**Scenario B.** Two repositories inject the same pooled `DataSource`, yet each calls `dataSource.getConnection()` directly inside a `@Transactional` service method. Are both operations guaranteed to share the same transaction?

**Answer:** No. They may obtain connections different from the one managed by the transaction manager. Use `JdbcTemplate` or `DataSourceUtils` on the right `DataSource`.

**Scenario C.** A repository calls `DataSourceUtils.getConnection()` and immediately closes it with `conn.close()`. Why is that risky?

**Answer:** The connection may be held by the transaction manager. Release it with `DataSourceUtils.releaseConnection(conn, dataSource)` to follow Spring's mechanism.

**Scenario D.** `WalletTransferService.transfer()` is called through a Spring bean, debits successfully, then fails because the destination wallet does not exist. What is the correct outcome?

**Answer:** If the Spring transaction is active and both SQL statements share the same connection, `IllegalStateException` triggers a rollback, preserving the debited balance.

**Scenario E.** A `@Transactional` method catches `DataAccessException`, logs it, and returns normally. Is rollback guaranteed?

**Answer:** No. The transaction may commit if the exception is swallowed and the transaction was not marked rollback-only. Do not ignore mandatory errors.

**Scenario F.** Does `spring.datasource.hikari.connection-timeout: 30000` mean every SELECT stops after 30 seconds?

**Answer:** No. That is the wait limit to borrow a connection from the pool, in milliseconds—different from query timeout.

**Scenario G.** An app has `ordersDataSource` and `analyticsDataSource`. Does `@Transactional("ordersTransactionManager")` roll back the analytics DB too?

**Answer:** Not by default. A local transaction manager manages only its assigned `DataSource`. A different consistency design is required across multiple DBs.

**Scenario H.** A method has `@Transactional` but is invoked via `this.update()` from another method in the same class. Is the proxy guaranteed to start a transaction?

**Answer:** No under typical proxy mode. Internal calls bypass the Spring proxy; organize beans and call paths appropriately.

**Scenario I.** After tenant A uses a connection, it returns to the pool and is handed to tenant B while a session variable still holds tenant A. Which layer has the bug?

**Answer:** Session state management on pooled connections. Verified transaction-local context or state resetting is needed, not just parameterized SQL.

**Scenario J.** `@JdbcTest` passes against H2 while production uses PostgreSQL. Does that prove PostgreSQL transactions and driver behavior match H2?

**Answer:** No. Run integration tests on the target DBMS and control whether the test slice replaces the `DataSource` with an embedded DB.

**Scenario K.** An app defines a manual `@Bean DataSource` yet edits `spring.datasource.hikari.maximum-pool-size`—why does the connection count not change?

**Answer:** A manually created bean may not receive Boot's default property binding. Configure/bind the bean explicitly and verify the active pool.

**Scenario L.** An app sends parameterized SQL through `JdbcTemplate` filtering only `WHERE id = ?`. Is tenant authorization automatically enforced?

**Answer:** No. Parameter binding prevents SQL injection, not authorization bypasses. Repositories must include validated permission predicates in SQL or apply suitable DB policies.

## Takeaways

- **`DataSource` is a JDBC API managed as a bean by Spring**; it can represent a connection pool, centralizing configuration and lifecycles.
- **Spring Boot commonly configures `DataSource` from `spring.datasource.*`** when dependencies are present; Spring Framework can declare it with `@Bean`.
- **Constructor injection** ensures repositories use the shared bean rather than creating drivers/pools themselves.
- **`JdbcTemplate` is still JDBC**, while reducing boilerplate, closing resources properly, and integrating with Spring transactions.
- **`@Transactional` requires SQL to participate on the connection managed by the transaction manager**. Use `JdbcTemplate`/`DataSourceUtils`, and avoid checking out connections directly from the raw pool.
- **Connection pools, transaction managers, query timeouts, and network timeouts are distinct mechanisms**; distinguish and measure them in practice.
- **Test rollbacks, connection state, access controls, and the target DBMS** before considering a JDBC/Spring configuration production-ready.
