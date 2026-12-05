# DataSource, Transaction Manager, and Connection Resources

Spring Session JDBC stores session state in relational database tables. To operate reliably, the application needs a `DataSource` pointing to the right database, a transaction manager governing JDBC operations, and an appropriately sized connection pool. These three components determine where sessions are read/written, which transactions SQL statements join, and how requests behave when the database slows down or runs out of connections.

In a simple Spring Boot application, Spring Session can share the `DataSource` and transaction manager with business logic. Larger systems may separate the database or pool for sessions to isolate load. Each choice has different impacts on transaction boundaries, connection capacity, operations, and consistency. This lesson guides you through configuring and verifying these components while explaining the limits to consider when running multiple instances.

## 1. JDBC Session Storage Architecture

When a Servlet application uses Spring Session JDBC, `SessionRepositoryFilter` wraps the request/response so controllers and Spring Security continue interacting via `HttpSession`. The filter uses the JDBC repository to load and save sessions. The repository executes JDBC operations through the `JdbcOperations` and transaction operations configured for the application.

```mermaid
flowchart TD
    B[Browser sends session cookie] --> F[SessionRepositoryFilter]
    F --> C[Controller / Spring Security]
    F <--> R[JdbcIndexedSessionRepository]
    R --> J[JdbcOperations]
    J --> D[DataSource]
    D --> P[Connection pool]
    P --> DB[(Database: session tables)]
    R --> T[TransactionOperations]
    T --> TM[PlatformTransactionManager]
    TM --> D
```

Each component has a distinct role:

| Component | Role |
| --- | --- |
| `DataSource` | Provides JDBC connections to the database or connection pool |
| `JdbcOperations` / `JdbcTemplate` | Executes SQL, manages borrowing/returning connections, and translates JDBC exceptions |
| `PlatformTransactionManager` | Begins, commits, or rolls back transactions on managed resources |
| `JdbcIndexedSessionRepository` | Implements session and attribute persistence and required lookup operations |
| Connection pool | Reuses connections, caps concurrent connections, and enforces wait timeouts |

The session repository sits on the request path. When the filter needs to restore a session, the database must be available for reads. When the request finishes and the session has changes, the repository needs a connection to write. Thus, a slow session database or an exhausted pool can increase latency or cause requests to fail.

## 2. Configuring a Shared DataSource

For an application with a single database, the simplest approach is sharing the same `DataSource` between business logic and Spring Session. Spring Boot usually auto-configures the `DataSource` from `spring.datasource.*`; when the Spring Session JDBC dependency and matching Servlet configuration are present, Boot can auto-configure the JDBC repository.

Gradle dependency example:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.session:spring-session-jdbc")
    runtimeOnly("org.postgresql:postgresql")
}
```

Use Spring Boot's dependency management to align Spring Session, Spring Framework, and driver versions. Do not manually mix incompatible versions.

Example `application.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/store
    username: store_app
    password: ${DB_PASSWORD}
    hikari:
      pool-name: application-pool
      maximum-pool-size: 20
      minimum-idle: 4
      connection-timeout: 3000
  session:
    timeout: 30m
    jdbc:
      initialize-schema: always
```

`initialize-schema: always` is convenient for development or test environments. In production, manage Spring Session tables using Flyway, Liquibase, or your active migration tool. Once the schema is created, configure the application not to run DDL automatically every time an instance starts. This avoids granting unnecessary DDL privileges to the runtime account and prevents multiple instances from concurrently initializing the schema.

With a single `DataSource`, Spring Boot can typically create the corresponding `JdbcTemplate` and JDBC transaction manager. Spring Session JDBC uses these beans to execute repository operations. Avoid declaring an extra `DataSource` or repository if auto-configuration already meets your needs; duplicate configuration can cause the application to pick the wrong bean or fail to start due to missing a unique bean.

## 3. DataSource Is a Connection Source, Not a Fixed Connection

`DataSource` is a factory that supplies `Connection` objects. In production applications, the `DataSource` bean typically wraps a connection pool like HikariCP. When `JdbcTemplate` executes SQL, it borrows a connection from `DataSource`, uses it for the scope of the operation or transaction, and then returns it to the pool.

Do not acquire a `Connection` at startup and hold onto it as a shared connection across all requests. JDBC connections are not thread-safe resources to be shared arbitrarily across requests. The pool manages connection lifecycles and enforces resource limits.

Key properties to consider:

| Property | Meaning | Considerations |
| --- | --- | --- |
| JDBC URL | Database address, database name, and driver parameters | Use the environment-appropriate endpoint; keep credentials out of the URL when configurable separately |
| Username/password | Database access identity | Use a secret manager or environment variables; grant least privileges |
| `maximum-pool-size` | Maximum connections in the pool | Balance against database limits and total instance count |
| `minimum-idle` | Target number of idle connections | Balance connection startup time and database resources |
| `connection-timeout` | Wait time to borrow a connection from the pool | Set a practical bound so requests do not wait indefinitely |
| `max-lifetime` | Maximum lifetime of a connection in the pool | Coordinate with database/proxy timeouts to avoid holding server-closed connections |
| `validation-timeout` | Maximum connection validation duration | Set shorter than connection timeout and suited to infrastructure |

The numbers in the example are illustrative only. Pool size should not be mechanically set equal to application thread count. Account for maximum connections allowed by the database, instance count, other business pools, background jobs, and needs of other applications sharing the database.

## 4. What Does the Transaction Manager Manage?

Spring uses `PlatformTransactionManager` to control transactions. For plain JDBC, common choices are `JdbcTransactionManager` or `DataSourceTransactionManager`. Both manage transactions for a `DataSource`; `JdbcTransactionManager` adds extra support for translating commit/rollback failures into Spring JDBC's exception hierarchy.

Example of explicitly declaring a transaction manager when manual configuration is needed:

```java
import javax.sql.DataSource;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class JdbcTransactionConfiguration {

    @Bean
    PlatformTransactionManager transactionManager(DataSource dataSource) {
        return new JdbcTransactionManager(dataSource);
    }
}
```

In many Spring Boot applications, the transaction manager is already auto-configured when a single `DataSource` is present. Only declare a separate bean when explicit control is needed or when multiple data sources exist. For JPA applications, `JpaTransactionManager` can manage JPA transactions and coordinate JDBC on the same `DataSource` if properly configured; avoid creating unnecessary multiple transaction managers for the same resource.

`@Transactional` normally uses the transaction manager selected by Spring. If multiple managers exist, specify the bean to use:

```java
@Transactional("businessTransactionManager")
public void updateOrder() {
    // Business operations join the business database transaction.
}
```

The qualifier name must match the actual transaction manager bean. If unspecified when multiple managers exist and no `@Primary` bean is marked, Spring may fail to resolve an appropriate manager.

## 5. Spring Session JDBC and Transaction Boundaries

The JDBC repository needs transactions to group session read/write statements appropriately. Spring Boot provides `TransactionOperations` to the repository based on the selected transaction manager. Under standard configuration, repository operations execute within a transaction managed by that component.

This does not mean every session change automatically shares the same transaction as every business change. Examine when the repository save is invoked and which transaction manager governs each operation.

In a typical Servlet flow:

1. `SessionRepositoryFilter` loads the session before the controller runs.
2. A business service may open a transaction via `@Transactional`.
3. The service commits or rolls back when the method finishes.
4. The controller returns and the request proceeds to completion.
5. The filter saves session changes per the flush mode/repository at the end of the request.

Because the service transaction has usually finished before the filter saves the session, session updates do not necessarily commit at the same time as the business transaction. If an order update succeeds but saving the session fails, the order may already be committed while the response errors out or the session fails to reflect the new state. Conversely, do not use the session to record a business event that must commit atomically with an order.

If the same `DataSource` and transaction manager are used, JDBC operations can join the same transaction only when they actually execute within an open transaction using an appropriate propagation (typically `REQUIRED`). Do not assume that happens merely because two components point to the same database. Actual transaction boundaries depend on invocation timing, manager, propagation, and filter lifecycle.

If business rules require data changes and related state to commit atomically, store critical state in business tables within the same transaction. Sessions should hold references or reconstructible UI state.

## 6. Shared DataSource or Separate DataSource for Sessions?

### 6.1. Sharing One DataSource

This is the simplest option when the application already has a relational database:

- Less configuration and fewer connection pools.
- Easier to observe and manage credentials/schema.
- Can leverage the same backup, monitoring, and high-availability infrastructure.
- Opportunity to share the transaction manager when operations truly fall inside the same transaction boundary.

The trade-off is that session load competes with business queries. Web requests can trigger a session read at the start of the request and a session write at the end. As request volume grows, session operations can consume connection pool slots or add database load alongside business SQL statements.

### 6.2. Separating the DataSource or Pool for Sessions

An application can use a dedicated database or at least a separate pool for Spring Session. This limits the impact of session traffic on the business pool and allows tuning timeouts, credentials, and monitoring independently.

Trade-offs:

- Increases total connection count and operational overhead.
- Requires managing an additional database/schema, backups, permissions, and alerts.
- Session transactions and business transactions are typically two independent transactions.
- There is no atomic commit across two databases just because both reside in the same Spring application.

Choose separation when workload isolation, security policies, or distinct operational lifecycles require it. Do not separate purely to "improve performance" without first measuring pool contention or database load.

## 7. Configuring Multiple DataSources in Spring Boot

When multiple `DataSource` beans exist, specify which source is dedicated to Spring Session. Supporting Spring Boot versions provide the `@SpringSessionDataSource` qualifier to mark the `DataSource` for sessions. If you need a separate transaction manager for sessions, supporting versions allow using `@SpringSessionTransactionManager`. Verify these two annotations exist in your project's Spring Boot version.

Conceptual configuration example for two data sources:

```java
import javax.sql.DataSource;

import com.zaxxer.hikari.HikariDataSource;
import org.springframework.boot.autoconfigure.session.SpringSessionDataSource;
import org.springframework.boot.autoconfigure.session.SpringSessionTransactionManager;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.jdbc.DataSourceBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class DataSourceConfiguration {

    @Bean
    @Primary
    @ConfigurationProperties("app.datasource.business")
    HikariDataSource businessDataSource() {
        return DataSourceBuilder.create()
                .type(HikariDataSource.class)
                .build();
    }

    @Bean
    @SpringSessionDataSource
    @ConfigurationProperties("app.datasource.session")
    HikariDataSource sessionDataSource() {
        return DataSourceBuilder.create()
                .type(HikariDataSource.class)
                .build();
    }

    @Bean
    @SpringSessionTransactionManager
    PlatformTransactionManager sessionTransactionManager(
            @SpringSessionDataSource DataSource dataSource) {
        return new JdbcTransactionManager(dataSource);
    }
}
```

This example assumes the Spring Boot version includes the qualifiers above and the application also configures a transaction manager for the business database. In a real project, you may need to declare a separate `businessTransactionManager` and mark it `@Primary` or use qualifiers when injecting. Do not create two transaction managers with the same name or leave a bean ambiguous about which `DataSource` it manages.

Corresponding `application.yml` example:

```yaml
app:
  datasource:
    business:
      jdbc-url: jdbc:postgresql://db-business:5432/orders
      username: orders_app
      password: ${ORDERS_DB_PASSWORD}
      maximum-pool-size: 20
    session:
      jdbc-url: jdbc:postgresql://db-session:5432/sessions
      username: session_app
      password: ${SESSION_DB_PASSWORD}
      maximum-pool-size: 10
```

The `session_app` account only needs permissions on the Spring Session schema/tables and required operations. Do not grant database admin privileges if the application only needs to read, write, and clean up sessions.

## 8. Managing Connections in Application Code

When writing business JDBC queries, prefer `JdbcTemplate` or `JdbcOperations` instead of managing `Connection` manually:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderRepository {

    private final JdbcTemplate jdbcTemplate;

    public OrderRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public int markSubmitted(long orderId) {
        return jdbcTemplate.update(
                "UPDATE orders SET status = ? WHERE id = ?",
                "SUBMITTED", orderId);
    }
}
```

`JdbcTemplate` obtains a connection from `DataSource` and participates in the thread-bound transaction if present. Do not call `dataSource.getConnection()` in a service and pass the connection manually across layers; if direct JDBC API usage is unavoidable, use Spring's transaction-aware utilities such as `DataSourceUtils` and ensure proper release.

Do not pass a JDBC `Connection` to `@Async`, an executor, or another thread. Spring JDBC transactions are typically bound to the current thread; a new thread does not automatically inherit a transaction-bound connection. For asynchronous processing, open a separate transaction inside the task and use appropriate services/repositories.

## 9. Connection Pools and Capacity Across Multiple Instances

Each application instance typically maintains its own pool. If there are `N` instances and each instance allows up to `P` connections, maximum connections can reach approximately `N × P` for that pool. If business and session are split into two pools, total connections must account for both:

\[
C_{max} = N \times (P_{business} + P_{session})
\]

For example, 6 instances with a business pool of 20 and a session pool of 10 can allow up to 180 connections from the application to the corresponding databases if all pools reach capacity simultaneously. This figure excludes migration jobs, monitoring, DBA clients, and other services. Determine database limits before increasing pool sizes.

Operational principles:

- Set `connectionTimeout` so requests do not wait forever when a pool is exhausted.
- Monitor active, idle, and pending connections along with connection acquisition time.
- Monitor session read/write SQL latency, timeout counts, and connection errors.
- Choose `maxLifetime` aligned with database/proxy timeouts so the pool proactively rotates connections before infrastructure closes them.
- Do not hold transactions open across slow HTTP calls or long-running tasks.
- Estimate session load by request count, since each request may trigger at least one session read and one write if changes occur.
- Calculate total connections across all instances and all pools, not just a single local process.

A larger pool is not always faster. If the database has already hit CPU or I/O limits, adding connections can worsen contention. Optimize queries, indexes, session payloads, and write frequency before blindly increasing pool sizes.

## 10. When the Session Database Experiences Outages

Spring Session JDBC sits on the request processing path, so database errors can prevent requests from restoring sessions or saving changes. Common incidents:

| Incident | Observable symptoms | Resolution |
| --- | --- | --- |
| Database unreachable | Connection errors when loading or saving sessions | Check network, database health, credentials, and connection timeout |
| Pool exhausted | Requests wait for a connection and then time out | Check active/pending connections, slow queries, leaks, and total pool capacity across instances |
| Missing or mismatched schema version | SQL/table/column errors when repository accesses DB | Verify migrations ran properly before deploying app |
| Insufficient database permissions | Permission errors during insert/update/delete or cleanup | Grant proper permissions to runtime user; separate migration and runtime roles |
| Slow database | Request p95/p99 spikes despite normal application CPU | Measure query latency, lock waits, I/O, and connection acquisition |
| Database failover | Old connections closed, brief request error burst | Verify pool recovery and retry policy; avoid aggressive retry storms |

Do not automatically fall back to `MapSessionRepository` in production when JDBC fails without an explicit architectural design. Such fallback creates two unsynchronized session sources: one instance reads sessions from the database, another reads from a local map, and users can lose sessions or experience inconsistent authentication behavior. Keep errors observable, handle them per the application's availability policy, and restore the shared repository.

If retries are needed, retry only transient recoverable errors with capped attempts and backoff. Do not retry session writes indefinitely, as that adds load when the database is already overloaded. Log exceptions and correlation IDs, but never log cookies or session IDs.

## 11. Schemas, Migrations, and Cleanup Tasks

Spring Session JDBC requires a schema matching the library version. Tables are typically named `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`; the session table stores metadata such as session ID, creation time, last access time, expiration time, and maximum inactivity interval. The attributes table stores serialized session attributes.

In development, automatic schema initialization can be enabled. In production, you should:

1. Use the schema script matching the exact database vendor and Spring Session version.
2. Run migrations before deploying new application instances.
3. Grant DDL privileges to the migration user, not unnecessarily to the runtime user.
4. Verify indexes on the expiration column and columns used by repository lookups.
5. Configure expired session cleanup on a suitable schedule and monitor execution time.

Cleanup deletes expired sessions from storage tables. If the session database is shared with business workloads, cleanup can generate delete load and locks. Monitor deleted row counts, query duration, and impact on other transactions. Do not run unbounded manual delete statements on session tables during peak hours without measuring impact.

## 12. Testing DataSource and Transaction Manager

Verify everything from bean configuration to repository behavior:

1. Start the application context and confirm the runtime `DataSource` has the expected URL/database.
2. Confirm `JdbcOperations` uses the intended `DataSource`.
3. Confirm the transaction manager manages the right `DataSource` and is selected for Spring Session.
4. Create a session via HTTP, let the request finish, and verify the row appears in the session database.
5. Send a subsequent request with the same cookie and verify session attributes are restored.
6. Update the session and confirm changes commit; try rolling back a business transaction and verify clearly whether the session update shares the same transaction.
7. With two `DataSource` beans, confirm session rows go to the session database and business data goes to the business database.
8. Simulate pool exhaustion or database interruption in a test environment to verify timeouts, logs, and recovery.
9. Run two instances sharing the same session `DataSource` to verify session sharing.

You can use Testcontainers to run a production-equivalent database. H2 is useful for quick checks, but does not fully replace PostgreSQL, MySQL, or real databases if the application relies on specific SQL dialects, locking, or indexes.

Example configuration check using an `ApplicationRunner` under a diagnostic profile:

```java
@Bean
ApplicationRunner logDataSourceMetadata(DataSource dataSource) {
    return args -> {
        try (var connection = dataSource.getConnection()) {
            var metadata = connection.getMetaData();
            log.info("JDBC database={}, driver={}",
                    metadata.getDatabaseProductName(),
                    metadata.getDriverName());
        }
    };
}
```

Log only non-sensitive metadata; do not log JDBC URLs that might contain credentials, sensitive usernames, or connection properties. Place the runner behind a diagnostic profile and disable it after verification.

## 13. Deployment Checklist

Before release, confirm:

- [ ] Runtime `DataSource` points to the right database and schema for sessions.
- [ ] Runtime user relies on securely managed secrets and holds least privileges.
- [ ] `JdbcTemplate`/`JdbcOperations` and repository use the intended `DataSource`.
- [ ] Transaction manager is explicitly selected, especially when multiple `DataSource` beans exist.
- [ ] It is understood that session saves and business transactions may lie across separate transaction boundaries.
- [ ] Connection pools are sized across total instances and all pools.
- [ ] Metrics exist for active/idle/pending connections, acquisition latency, query latency, and JDBC errors.
- [ ] Schema is migrated before new application instances start; runtime user has no excess DDL privileges.
- [ ] Expired session cleanup does not cause abnormal load on the database.
- [ ] Database outages, pool exhaustion, and connection recovery have been tested.
- [ ] Two instances can read/write the same session through the shared JDBC repository.

## 14. Knowledge Self-Check

You have mastered this lesson if you can answer:

- Which responsibilities do `DataSource`, `JdbcOperations`, and `PlatformTransactionManager` handle in Spring Session JDBC?
- Why is a single shared `DataSource` suitable for simple applications, and when should you separate the session pool or database?
- How is a transaction manager bound to a `DataSource`, and why does `@Transactional` not automatically guarantee that session saves commit together with business transactions?
- When do connection pools affect requests, and how should total connections be calculated across multiple instances?
- Why should a single JDBC `Connection` never be shared across multiple threads?
- What should you do when the session database loses connectivity or the pool is exhausted?
- Why should you not automatically fall back to a Map repository when JDBC fails?
- How do you verify that two instances are using the same session database and matching transaction manager?

Spring Session JDBC depends directly on the quality of your `DataSource`, transaction manager, and connection pool configuration. A proper configuration ensures the repository reads/writes the right database, transaction boundaries are clearly understood, pools do not exhaust under expected load, and multiple instances observe a single session source. When sessions only retain short-lived interaction state while business data requires dedicated transactions, clearly separating the two roles keeps the system maintainable and prevents false assumptions about atomicity.
