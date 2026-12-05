# Dedicated Session DataSource and @SpringSessionDataSource

A Spring application often handles multiple categories of data with different workloads and operational requirements. Business data may live in the primary database, while HTTP sessions are stored using Spring Session JDBC. When both share a single `DataSource`, business requests and session read/write operations compete for the same connection pool, access permissions, and database resources.

Spring Session JDBC lets you select a dedicated `DataSource` for the session repository using the `@SpringSessionDataSource` qualifier. An application can keep the business database as `@Primary` while marking the connection source dedicated to sessions. This helps control the pool, credentials, schema, and transactions for sessions without changing how business repositories access the main database.

## 1. Application DataSource and Session DataSource

`DataSource` is the JDBC abstraction used to obtain database connections. A `DataSource` bean typically includes a JDBC URL, driver, authentication credentials, and connection pool configuration.

In an application with only one database, Spring Session JDBC usually uses that same `DataSource`. When an application has multiple data sources, you need to specify clearly which source is for sessions.

For example, an e-commerce application might have:

| Data Source | Responsibility | Typical Data |
|---|---|---|
| Business DataSource | Read/write business data | Orders, products, customers |
| Session DataSource | Store HTTP session state | `SPRING_SESSION`, `SPRING_SESSION_ATTRIBUTES` |
| Reporting DataSource | Reporting and analytics queries | Views or read-only replicas |

Two `DataSource` beans do not have to point to two physically separate database servers. They can use two distinct connection pools and credentials on the same database, or point to two independent databases. The choice depends on workload isolation, security, and availability goals.

## 2. Which DataSource Does Spring Session Choose by Default?

When there is only a single `DataSource` bean, Spring Session JDBC can use that bean. When there are multiple beans, Spring Session defaults to using the `@Primary` `DataSource` in the application context if no session-specific qualifier is present.

This default behavior is convenient for simple applications, yet it may not be appropriate if the business database is primary while sessions need a dedicated source.

For example, suppose an application has:

- `businessDataSource` marked `@Primary` so `JdbcTemplate` and business repositories use the main database.
- `sessionDataSource` dedicated to Spring Session JDBC.

If you merely declare both beans without marking the session bean, Spring Session may continue choosing the primary `DataSource`. In that case, the application still starts, yet sessions end up stored in the business database. To select the right source, mark the session bean with `@SpringSessionDataSource`.

## 3. What Is @SpringSessionDataSource?

`@SpringSessionDataSource` is a qualifier annotation of Spring Session JDBC, located in package:

```java
org.springframework.session.jdbc.config.annotation.SpringSessionDataSource
```

This annotation marks the `DataSource` bean that `JdbcIndexedSessionRepository` should use. It does not create a connection pool, create a database, or initialize a schema. The application still needs to define the `DataSource` bean with appropriate connection settings.

Minimal example:

```java
@Configuration(proxyBeanMethods = false)
@EnableJdbcHttpSession
public class SessionConfiguration {

    @Bean
    @SpringSessionDataSource
    DataSource sessionDataSource() {
        // Create the DataSource dedicated to Spring Session.
        return createSessionDataSource();
    }
}
```

When the repository is configured, Spring Session recognizes the connection source carrying this qualifier and uses it for session operations. The bean name is not the deciding factor; the qualifier is what signals selection for Spring Session.

Mark only one `DataSource` for sessions within the same application context. If multiple beans carry this qualifier, source selection can become ambiguous or fail during initialization.

## 4. Configuring Two DataSources with Spring Boot

With Spring Boot, you can define separate configurations for the business database and session database. The following example uses HikariCP and two separate property groups.

```java
@Configuration(proxyBeanMethods = false)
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
}
```

Corresponding configuration in `application.yml`:

```yaml
app:
  datasource:
    business:
      jdbc-url: ${BUSINESS_DB_URL}
      username: ${BUSINESS_DB_USERNAME}
      password: ${BUSINESS_DB_PASSWORD}
      driver-class-name: org.postgresql.Driver
      maximum-pool-size: 20
    session:
      jdbc-url: ${SESSION_DB_URL}
      username: ${SESSION_DB_USERNAME}
      password: ${SESSION_DB_PASSWORD}
      driver-class-name: org.postgresql.Driver
      maximum-pool-size: 8
```

In this example, `businessDataSource` is primary so regular application components continue using the business database. `sessionDataSource` carries the `@SpringSessionDataSource` qualifier so Spring Session JDBC selects the right source.

Because properties bind directly onto `HikariDataSource`, the URL property uses the name `jdbc-url`. If using `DataSourceProperties` to build the pool, you can use the `url` property on the properties class and then call `initializeDataSourceBuilder()` to handle the difference between `url` and the pool's `jdbcUrl`.

The corresponding JDBC driver dependency and Spring Session JDBC dependency are required. If the project uses a Spring Boot starter or BOM, let dependency management select compatible versions.

## 5. Combining with Spring Boot Auto-Configuration

In a Spring Boot application, when Spring Session JDBC is on the classpath and the store is properly configured, Boot can automatically configure the repository and `SessionRepositoryFilter`. The `@SpringSessionDataSource` bean lets you designate a dedicated connection source in a context with multiple DataSources.

Maven dependency example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-session-jdbc</artifactId>
</dependency>
```

If the project uses the `spring-session-jdbc` dependency directly instead of the starter, ensure the appropriate JDBC and auto-configuration dependencies are present.

You can configure timeout and schema initialization using the Boot properties matching your version:

```yaml
spring:
  session:
    timeout: 30m
    jdbc:
      initialize-schema: never
      table-name: SPRING_SESSION
```

`initialize-schema: never` is usually appropriate when the schema is already managed by Flyway or Liquibase. Schema creation must run on the database pointed to by the session `DataSource`, not automatically on the business database.

When using auto-configuration, you do not need to add `@EnableJdbcHttpSession` merely to specify the `DataSource`. If you intentionally use explicit Java configuration via `@EnableJdbcHttpSession`, you can still mark the `DataSource` bean with `@SpringSessionDataSource`. Avoid enabling both auto-configuration and overlapping explicit configuration unless it is clear which mechanism is responsible for registering the repository and filter.

## 6. Combining with @EnableJdbcHttpSession

In plain Spring applications or when explicitly managing Spring Session with Java configuration, `@EnableJdbcHttpSession` enables `JdbcIndexedSessionRepository` and the Servlet integration filter.

Example:

```java
@Configuration(proxyBeanMethods = false)
@EnableJdbcHttpSession
public class SessionConfiguration {

    @Bean
    @SpringSessionDataSource
    DataSource sessionDataSource() {
        return DataSourceBuilder.create()
                .type(HikariDataSource.class)
                .url("jdbc:postgresql://session-db:5432/session_store")
                .username("session_app")
                .password("change-me")
                .build();
    }
}
```

The snippet illustrates qualifier placement; in production, connection details should be externalized into configuration and managed with a secret store. You must add the PostgreSQL driver, an appropriate pool, and the Spring Session schema on the target database.

`@EnableJdbcHttpSession` does not create the physical database itself. It configures the repository and filter within the application; the database must already exist, be reachable, and contain the corresponding Spring Session tables.

## 7. A Dedicated DataSource Can Point to a Separate Database or Schema

There are three common organizational models:

| Organization Model | Isolation Level | Considerations |
|---|---|---|
| Same database, same schema, separate pool | Connection pool isolation | Still shares CPU, I/O, storage, and database limits |
| Same database, dedicated schema | Separates namespace and permissions by schema | Requires configuring default schema, migrations, and access permissions |
| Dedicated database or cluster | Higher resource and operational isolation | Increases cost, backup, monitoring, and failover management |

Using a separate pool on the same database can be a sensible first step if the goal is preventing sessions from exhausting the application pool. If sessions carry heavy traffic or require separate retention policies, a dedicated schema/database can provide better control over permissions and data lifecycle.

The default Spring Session table names are typically `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`. If multiple applications share a schema, consider dedicated table names or schemas to avoid collisions. Table names must be configured consistently across all instances of the same application.

## 8. Least-Privilege Database Permissions for the Session DataSource

An important benefit of a dedicated `DataSource` is using credentials that only have permissions on the session tables. The application does not need read or write access to order, customer, or payment tables just to maintain sessions.

Depending on how the schema is managed, the session runtime account typically needs:

- `SELECT` to look up sessions and attributes.
- `INSERT` to create sessions or attributes.
- `UPDATE` to update last access timestamps and session data.
- `DELETE` to delete sessions and related attribute data.

The runtime account usually does not need `CREATE TABLE`, `ALTER TABLE`, or database admin permissions. A separate migration account can be granted DDL privileges during deployment.

Permission model example:

```text
session_migrator:
  - CREATE / ALTER session schema
  - run Spring Session migrations

session_runtime:
  - SELECT / INSERT / UPDATE / DELETE
  - only on SPRING_SESSION and SPRING_SESSION_ATTRIBUTES
```

If the session `DataSource` points to a separate database, configure TLS, authentication, and network policies just as for any other sensitive data. Sessions can contain `SecurityContext` or user details; separating the database does not make session data public or less sensitive.

## 9. Transaction Manager When Multiple DataSources Exist

When multiple DataSources exist, an application typically has multiple corresponding `PlatformTransactionManager` beans. Spring Session JDBC needs the transaction manager matching the selected `DataSource`.

By default, Spring Session JDBC looks for the primary transaction manager in the application context. If the primary transaction manager is tied to the business database while the session repository uses a dedicated session `DataSource`, you must specify the transaction manager for Spring Session with `@SpringSessionTransactionManager`.

Example:

```java
@Configuration(proxyBeanMethods = false)
public class TransactionConfiguration {

    @Bean
    @Primary
    PlatformTransactionManager businessTransactionManager(
            @Qualifier("businessDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }

    @Bean
    @SpringSessionTransactionManager
    PlatformTransactionManager sessionTransactionManager(
            @SpringSessionDataSource DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

`@SpringSessionTransactionManager` is the qualifier for the transaction manager used by Spring Session JDBC. Placing this qualifier on the manager bean bound to the session `DataSource` prevents the repository from accidentally executing transactions against the business database.

If you need to customize how the repository manages transactions, Spring Session JDBC also supports `TransactionOperations` via a bean named `springSessionTransactionOperations`. This is an advanced extension point; change it only after understanding its impact on consistency, rollbacks, and when sessions are saved.

## 10. Session Transactions and Business Transactions Are Not Automatically Atomic

When sessions and business data reside in two different DataSources, a single local transaction cannot automatically span both databases. For example, a request creates an order in the business database and updates a session attribute in the session database. These two operations do not automatically commit or roll back as a single atomic transaction.

Spring Session JDBC executes repository operations in their own transactions; by default the transaction uses `REQUIRES_NEW` propagation to avoid unexpected interference from an existing transaction. Therefore, session writes can commit independently of the request's business transaction.

Avoid storing critical business state solely in the session under the assumption it will commit simultaneously with the primary database. Sessions fit transient interactive state such as a cart ID or the current step of a flow. Orders, payments, and inventory must be persisted inside their corresponding business transactions.

If business logic requires coordinating multiple databases, design distributed transactions or consistency workflows such as saga/outbox based on actual requirements. Do not try to turn `@SpringSessionDataSource` into a cross-database transaction mechanism.

## 11. Connection Pools and Resource Limits

Separating a `DataSource` for sessions usually means adding another connection pool. This isolates load between sessions and business logic, yet the total number of connections the application opens to databases increases.

For example, with 6 application instances, each having:
- Business pool max 20 connections.
- Session pool max 8 connections.

The theoretical maximum can reach `6 × (20 + 8) = 168` connections, excluding background jobs and other services. The database must have sufficient connection limits and compute resources for that combined load.

When sizing pools, base decisions on:
- Maximum instance count during autoscaling or rolling deployments.
- Request traffic requiring session reads/writes.
- Query and transaction durations.
- Connections reserved for migrations, cleanup jobs, and administration.
- Connection limits of the database and shared applications.

Do not size the session pool overly large simply because sessions are accessed on most requests. Measure connection wait times, active/idle connection counts, query latency, and timeouts. If the session database becomes overloaded, requests needing sessions can slow down or fail even when the business database remains healthy.

## 12. Schema and Migrations on the Session DataSource

The Spring Session tables must exist in the database selected by `@SpringSessionDataSource`. If the application has the schema on the business database while the session `DataSource` points to an empty database, the repository will encounter missing-table errors when reading or writing sessions.

In production, manage the session schema with Flyway or Liquibase. Migrations must connect to the exact session database and create the tables, primary keys, indexes, and foreign keys according to the DBMS-appropriate script.

A safe deployment workflow:
1. Create the database/schema dedicated to sessions.
2. Create separate migration credentials and runtime credentials.
3. Run the Spring Session migration on the target database.
4. Configure the session `DataSource` bean and transaction manager.
5. Start the application and confirm the repository accesses the right schema.
6. Run tests for creating, reading, updating, expiring, and deleting sessions.

If using Spring Boot schema initialization in development, verify the initializer uses the right `DataSource`. Do not rely on the application starting up without error as proof that the schema was created on the intended database.

## 13. Multiple Instances Must Share the Same Logical Session DataSource

In a multi-instance system, every instance needs to access the same logical session store. They can maintain separate connection pools, but they must point to the same database/schema, use the same table name, and share compatible configurations.

```mermaid
flowchart TB
    LB["Load balancer"] --> A["Spring app A"]
    LB --> B["Spring app B"]
    A --> BA["Business DataSource A"]
    B --> BB["Business DataSource B"]
    A --> SA["Session DataSource A"]
    B --> SB["Session DataSource B"]
    SA --> DB[("Session database<br/>SPRING_SESSION tables")]
    SB --> DB
    BA --> BDB[("Business database")]
    BB --> BDB
```

Each instance can open its own connection pool to the session database. If instance A uses schema `SESSION_A` while instance B uses `SESSION_B`, they will not see the same session even when the cookie holds the same session ID.

Keep these consistent:
- JDBC URL or database endpoint.
- Schema and table name.
- Credentials with equivalent permissions.
- Selected transaction manager.
- Compatible timeout, serialization, and schema version.

During failover or database migration, update configuration consistently and plan how to preserve session data. If the session database is replaced with an empty store, users may be forced to log in again.

## 14. Diagnosing When Spring Session Uses the Wrong DataSource

Some common symptoms:

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Session tables appear in business DB | Spring Session uses primary DataSource | Check bean with `@SpringSessionDataSource` and repository configuration |
| Missing table error in session DB | Migration ran on wrong database or has not run | Check JDBC URL of session DataSource and schema |
| Repository fails to initialize due to multiple beans | Multiple DataSources exist without clear selection | Check qualifiers and bean definitions |
| Session queries run against business DB | Session repository receives wrong DataSource | Check transaction/query logs and bean configuration |
| Transaction error or manager not found | Repository uses a transaction manager not bound to session DB | Check `@SpringSessionTransactionManager` |
| Session pool exhausted | Pool too small, slow queries, or cleanup contention | Monitor active/pending connections and database metrics |

Diagnostic checklist:
1. Confirm there is exactly one `@SpringSessionDataSource` bean in the application context.
2. Verify that bean actually points to the intended JDBC URL and schema.
3. Confirm the repository is `JdbcIndexedSessionRepository` and created in the context.
4. Check the transaction manager for sessions if multiple managers exist.
5. Check tables and permissions of the runtime account on the target database.
6. Use SQL logging or database auditing in a test environment to verify queries go to the right destination.
7. Create a new session, read it back in a subsequent request, and verify the row in the session database.

Do not log passwords, JDBC URLs containing credentials, or sensitive session contents. You can log bean names, masked database hosts, schemas, and connection status to aid diagnosis.

## 15. Testing a Dedicated DataSource

An integration test should verify that Spring Session actually uses the qualified `DataSource`, while business repositories continue using the business `DataSource`.

You can prepare two separate test databases:
- Business database with a business test table.
- Session database with the Spring Session schema.

After starting the application context:
1. Call an endpoint that creates a session.
2. Verify the record appears in the session database.
3. Verify no corresponding session record exists in the business database.
4. Send a follow-up request with the session cookie and verify attributes are restored.
5. Verify `JdbcTemplate` or business repositories still access the business database.
6. Log out and verify the session is deleted from the session database.
7. If two transaction managers exist, verify the session repository uses the specifically qualified manager.
8. Run multiple instances or multiple application contexts against the same session database to confirm session sharing.

Do not merely check that a bean carries the annotation. Verify actual behavior and that rows are written to the right database. This test can uncover configuration mistakes that a test checking only `ApplicationContext` startup would miss.

## 16. When Should You Separate the Session DataSource?

A dedicated `DataSource` is useful when sessions generate significant read/write load, the business database requires independent connection limits, operations teams want least-privilege access for sessions, or the system needs independent session lifecycle management.

However, separating the `DataSource` also adds another pool, credential set, migration path, transaction manager, monitoring target, and failure point. If the application is small and session load is negligible, using the primary `DataSource` may be simpler. Separate them when you have concrete operational goals and measurable benefits.

Before deploying, confirm:
- The session `DataSource` bean is marked `@SpringSessionDataSource`.
- The business `DataSource` is still selected properly for business repositories.
- The session transaction manager is selected properly when multiple managers exist.
- The Spring Session schema has been created on the target database.
- Runtime credentials have least-privilege permissions.
- Pool sizing matches the maximum instance count.
- All instances point to the same session database/schema.
- Integration tests prove sessions are written to, read from, and deleted from the right source.

`@SpringSessionDataSource` lets Spring Session JDBC explicitly select the `DataSource` dedicated to sessions in applications with multiple connection sources. Combined with a `@Primary` `DataSource` for business logic, a matching transaction manager, a dedicated schema, and least-privilege database permissions, applications can isolate session load and operate sessions more independently. This separation must be deployed consistently across every instance and verified with real data.
