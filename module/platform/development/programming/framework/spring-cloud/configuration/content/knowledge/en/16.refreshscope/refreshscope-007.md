# DataSource, Connection Pools, and the `never-refreshable` List

`DataSource` is the database connection access point in a Spring Boot application. In production, this bean typically represents a connection pool such as HikariCP, managing the creation, borrowing, reclamation, and closing of physical connections. When database configuration changes—such as URL, username, password, or pool limits—updating the `DataSource` bean must be carefully evaluated because it affects connections actively used by the application.

`@RefreshScope` can refresh a bean by evicting the cached target and creating a new target on the next access. However, Spring Cloud marks `HikariDataSource` as non-refreshable by default. Therefore, merely adding `@RefreshScope` to a Hikari bean does not guarantee the pool will be replaced. To change a pool at runtime, you must understand the `never-refreshable` list, resource lifecycles, and how to transition safely from the old pool to the new pool.

## Learning Objectives

After this lesson, you will be able to:

- Explain the lifecycle of `DataSource` and connection pools in Spring Boot.
- Understand why `HikariDataSource` is in the `never-refreshable` list by default.
- Configure `spring.cloud.refresh.never-refreshable` and `spring.cloud.refresh.extra-refreshable` as needed.
- Assess the risks of recreating a pool while the application is processing requests.
- Choose between pool refresh, controlled pool replacement, or a rolling restart.
- Test connections, credentials, pool metrics, and behavior when refresh fails.

## 1. DataSource and Connection Pools

Spring Boot typically auto-configures a `DataSource` when a JDBC driver and connection pool library are on the classpath. With HikariCP, the concrete bean is usually `com.zaxxer.hikari.HikariDataSource`.

`DataSource` provides connections to JDBC, JPA, and data-access components. A connection pool holds a set of physical connections to the database to avoid creating a new connection for every query.

```mermaid
flowchart TD
    A[Repository / JPA / JdbcTemplate] --> B[DataSource]
    B --> C[Connection Pool]
    C --> D[Connection borrowed by app]
    C --> E[Idle connection]
    C --> F[Database]
    D -->|close returns connection to pool| E
```

In JDBC, calling `Connection.close()` on a pooled connection typically returns the connection to the pool for reuse rather than immediately closing the physical connection. The pool controls maximum limits, wait timeouts, connection lifetimes, and connection validity checks.

Some properties that commonly vary across environments:

| Property | Meaning |
|---|---|
| `spring.datasource.url` | Database JDBC URL. |
| `spring.datasource.username` | Connection username. |
| `spring.datasource.password` | Connection password; should be fetched from a secret store. |
| `spring.datasource.hikari.maximum-pool-size` | Maximum number of connections in the pool. |
| `spring.datasource.hikari.minimum-idle` | Minimum number of idle connections the pool tries to maintain. |
| `spring.datasource.hikari.connection-timeout` | Time to wait when borrowing a connection from the pool. |
| `spring.datasource.hikari.max-lifetime` | Maximum lifetime of a connection in the pool. |

These properties do not share the same runtime applicability. Some can be rebound onto a configuration bean, yet an already-initialized pool might not automatically change its corresponding behavior. If you need to update them, check the pool's API and how the bean is constructed.

## 2. Why Must `DataSource` Be Handled Specially on Refresh?

A simple configuration bean like `SearchProperties` can be rebound when the Environment changes. `DataSource`, however, manages resources outside the JVM: sockets, database sessions, transactions, and connections currently held by requests.

If a pool is replaced too early, requests holding connections may fail mid-transaction. If the old pool is kept too long, connections may keep using old credentials or endpoints. If a new pool is created without closing the old pool, total connections to the database may exceed limits.

Therefore, changing database configuration requires answering three questions:

1. Is the `DataSource` bean actually allowed to refresh by class type?
2. When the old target is evicted, how are the old pool and borrowed connections handled?
3. Has the new pool connected and passed checks before traffic switches over?

`@RefreshScope` only provides a target bean caching/invalidation mechanism. It does not automatically orchestrate a zero-disruption pool swap workflow for every application.

## 3. Caching and Proxy Mechanism of `@RefreshScope`

An `@RefreshScope` bean is accessed through a proxy. The scope caches the target instance after its initial creation. When the refresh scope is invalidated, the cached target is removed; the next access through the proxy creates a new target from the current Environment.

```mermaid
sequenceDiagram
    participant App as Application
    participant Proxy as RefreshScope proxy
    participant Scope as RefreshScope cache
    participant DS as DataSource target
    App->>Proxy: getConnection()
    Proxy->>Scope: get target
    Scope-->>Proxy: current target
    Proxy->>DS: getConnection()
    Note over Scope,DS: On refresh, cached target is invalidated
    App->>Proxy: next call
    Proxy->>Scope: create target if cache empty
    Scope->>DS: initialize new DataSource
    DS-->>Scope: new target
    Scope-->>Proxy: new target
```

Creation of the new target happens when the bean is accessed after refresh, not necessarily at the moment the refresh endpoint returns. This means errors initializing the new pool may only surface when the first request touches the `DataSource`.

If the bean is invalidated and has a destroy callback, the scope can invoke the lifecycle callback to close the old target. However, closing a pool while connections are still in use can disrupt running requests or transactions. Check the pool's close behavior and design an appropriate rollout.

## 4. `HikariDataSource` in the `never-refreshable` List

Spring Cloud Context places `com.zaxxer.hikari.HikariDataSource` in the `spring.cloud.refresh.never-refreshable` list by default. The goal is to avoid directly refreshing this pool type under the default refresh scope mechanism, since its lifecycle and connection state require careful management.

Explicit representation of the default configuration:

```yaml
spring:
  cloud:
    refresh:
      never-refreshable:
        - com.zaxxer.hikari.HikariDataSource
```

If a bean's target belongs to a class listed in `never-refreshable`, adding `@RefreshScope` does not mean the target will be replaced in a normal refresh flow. Verify the bean's actual class, because a `DataSource` configuration might return Hikari, Tomcat JDBC Pool, DBCP2, or another implementation depending on dependencies and configuration.

`never-refreshable` accepts a list of fully qualified class names. When modifying the list, use the exact class name the application instantiates. Configuring a different class or specifying only the `javax.sql.DataSource` interface is not equivalent to specifying the concrete implementation.

## 5. When Should `DataSource` Stay in `never-refreshable`?

For many production systems, keeping the pool in the non-refreshable list and using a rolling restart when changing endpoints or credentials is a more predictable choice.

Keep the default behavior when:

- The pool has no safe transition mechanism while requests are in flight.
- The database limits connection counts and lacks headroom for two pools to coexist temporarily.
- Credential rotation requires closing old sessions under a dedicated security procedure.
- The application runs long transactions or background jobs holding connections.
- The operations team already has reliable rolling deployments and health checks.

In a rolling restart workflow, a new instance starts with the new database configuration, verifies successful connectivity, and then receives traffic. Old instances are drained and stopped once requests/transactions complete. This may create a window where two pools coexist across different instances, yet the process is coordinated by deployment infrastructure and readiness probes rather than abruptly swapping a target inside a single JVM.

## 6. Allowing `HikariDataSource` to Refresh

If you have evaluated and tested that the pool can be safely replaced, you can remove Hikari from `never-refreshable`. Example configuring an empty list:

```yaml
spring:
  cloud:
    refresh:
      never-refreshable: []
```

With this configuration, no classes are excluded by the `never-refreshable` list set in that source. Inspect other overrides from Config Server, environment variables, or profiles to ensure the final effective value matches expectations.

Example declaring a Hikari bean in refresh scope:

```java
import com.zaxxer.hikari.HikariDataSource;
import org.springframework.boot.autoconfigure.jdbc.DataSourceProperties;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class DatabaseConfiguration {

    @Bean
    @RefreshScope
    @ConfigurationProperties("spring.datasource.hikari")
    HikariDataSource dataSource(DataSourceProperties properties) {
        return properties.initializeDataSourceBuilder()
            .type(HikariDataSource.class)
            .build();
    }
}
```

This example illustrates building a pool from `DataSourceProperties` and binding Hikari properties. This bean can only be replaced via refresh if the actual implementation is permitted to refresh in your Spring Cloud version and is no longer excluded by `never-refreshable`.

Do not put `never-refreshable: []` into production merely to test whether the endpoint works. Verify connection counts, in-flight transactions, old-pool close callbacks, and rollback capability before permitting replacement.

## 7. The `extra-refreshable` List

In addition to `never-refreshable`, Spring Cloud Context provides `spring.cloud.refresh.extra-refreshable` to add bean types allowed to refresh according to your version's mechanism.

Illustrative example:

```yaml
spring:
  cloud:
    refresh:
      extra-refreshable:
        - com.example.legacy.LegacyConnectionFactory
```

This property is useful for custom implementations or bean types that the refresh mechanism does not recognize by default. It does not by itself make an external resource safe to replace. Before adding a class, confirm:

- The bean can be proxied and managed by the scope in the current architecture.
- The old instance has a clear resource closing/release lifecycle.
- The new instance is created from the updated Environment.
- Consumers hold references to the proxy, not to old targets outside the scope.
- Tests exist for the case where creating the new instance fails.

If a class is placed in both `extra-refreshable` and `never-refreshable`, resolve the conflicting configuration according to your release train's rules; avoid configuring the same class in both lists.

## 8. Checking the Actual `DataSource` Implementation

Before modifying refresh lists, check whether the `DataSource` bean is created by auto-configuration or custom configuration. You can log the class without printing URLs, usernames, or passwords:

```java
import javax.sql.DataSource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class DataSourceDiagnostics {
    private static final Logger log =
        LoggerFactory.getLogger(DataSourceDiagnostics.class);

    @Bean
    ApplicationRunner reportDataSourceType(DataSource dataSource) {
        return args -> log.info(
            "DataSource implementation: {}",
            dataSource.getClass().getName()
        );
    }
}
```

In some applications, the bean is wrapped by a proxy or wrapper so `getClass()` may report the proxy class. You can inspect the target type using appropriate Spring AOP utilities in diagnostic environments, but never expose internal details or connection values over public endpoints.

In Spring Boot 3, servlet and validation APIs use the Jakarta namespace; `javax.sql.DataSource` remains part of Java SE and did not change namespaces. Thus, importing `javax.sql.DataSource` in the example is correct for Spring Boot 3 applications as well.

## 9. Borrowed Connections When the Pool Is Replaced

A connection issued by the pool may be actively used in a transaction when a refresh occurs. If the old target pool is closed immediately, that connection may be closed or fail before the transaction completes. Exact behavior depends on the pool, driver, and connection state.

A safe pool replacement strategy requires these steps:

1. Validate the new configuration before creating the pool.
2. Create the new pool and test database connectivity.
3. Switch consumers to the new pool only after the new pool passes health checks.
4. Stop issuing new connections from the old pool.
5. Wait for borrowed connections to complete within a bounded drain window.
6. Close the old pool once no connections remain in use or after a configured timeout policy.
7. If the new pool fails, keep the old pool or roll back to the previous configuration.

`@RefreshScope` alone does not provide this full atomic pool-switching workflow. If zero-downtime rotation is required, build a pool-management component capable of explicit target swapping, or use rolling deployments. Never close the old pool from a listener without accounting for running transactions.

## 10. Changing Database URL or Credentials

Database configuration changes carry different levels of impact:

| Change | Impact | Operational Notes |
|---|---|---|
| `maximum-pool-size` | Changes pool limit | Check whether the implementation applies it dynamically or reads it only at startup. |
| `connection-timeout` | Changes wait time to borrow a connection | Check the pool API; rebinding the bean does not guarantee the pool updated itself. |
| JDBC URL | Changes database endpoint | Typically requires creating a new pool to open connections to the new host/database. |
| Username/password | Changes connection identity | Existing connections may keep using old sessions; test the new pool before switching. |
| SSL trust/key material | Changes TLS configuration | Usually requires recreating physical connections or the pool. |

Credentials must come from a secret store or protected source. Never place database passwords in logs, exception messages, metric labels, or Actuator response bodies.

During password rotation, there can be a transition window where both old and new credentials are accepted by the database. Coordinate the update order across the database, secret store, Config Server, and pool clients so all instances do not lose connectivity at the same time.

## 11. Environment-Specific Hikari Configuration Example

Common base configuration example:

```yaml
spring:
  datasource:
    url: ${CATALOG_DB_URL}
    username: ${CATALOG_DB_USERNAME}
    password: ${CATALOG_DB_PASSWORD}
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 30000
      max-lifetime: 1800000
```

Hikari timeout and lifetime values in this example are in milliseconds. Environment variable names are mapped by Spring Boot to their corresponding properties. Actual secrets must be supplied by a secret store or deployment platform.

If production needs a different pool size than local, override values in the `prod` profile. Changing a profile only updates the Environment; an already-created Hikari pool may keep the old configuration until recreated via a supported mechanism.

```yaml
# application-prod.yml
spring:
  datasource:
    hikari:
      maximum-pool-size: 40
      minimum-idle: 10
```

Do not increase `maximum-pool-size` based solely on one instance's load. Total maximum connections roughly equals the number of instances multiplied by pool size, plus other applications and jobs sharing the database. Reconcile against database connection limits and system-wide connection budgets.

## 12. Testing DataSource Refresh

A meaningful test must verify pool and connection behavior, not merely assert that the Environment value changed.

Recommended steps:

1. Start the context with a test database and confirm the actual DataSource class.
2. Check whether the class is included in `spring.cloud.refresh.never-refreshable`.
3. Record the initial pool and open a connection to simulate an active request.
4. Change URL, credentials, or pool size using an appropriate test property source.
5. Trigger refresh via the mechanism used by the application.
6. Check whether the target was replaced; if not, confirm that matches expected `never-refreshable` behavior.
7. Confirm borrowed connections follow the drain policy and the old pool closes properly.
8. Verify the new pool can create connections and execute a validation query.
9. Simulate wrong credentials or an unavailable database to verify rollback and readiness.

Never use a production database to test pool or credential replacement. Use a dedicated test database and test with active requests running during refresh.

## 13. Observing and Alerting on Connection Pools

After replacing a pool, monitor both the application and the database:

- Active, idle, pending, and total connection counts.
- Connection acquisition wait times and timeout rates.
- Failed connection creation counts.
- Leaked or abnormally closed connection counts.
- Transaction and query error rates after refresh.
- Number of live pools inside one JVM during the transition phase.
- Total connections across all instances compared to the database limit.

If using Actuator/Micrometer, Hikari metrics can be exported according to your observability setup. Expose metrics endpoints only to authenticated monitoring systems, and never use usernames, URLs with sensitive parameters, or secrets as labels.

Readiness checks should confirm the application can acquire a connection and execute an appropriate operation. If the new pool is not ready, avoid routing traffic to the instance merely because the JVM process is alive.

## 14. When Should You Use a Rolling Restart?

A rolling restart is generally the right choice when:

- You need to change the JDBC URL or credentials and lack a safe pool-swapping mechanism.
- The driver or pool does not support updating the required properties at runtime.
- Long-running transactions make closing the old pool hard to control.
- Changes require reinitializing TLS contexts or infrastructure components.
- The application already has readiness probes, graceful shutdown, and multi-replica concurrency.

Workflow:

1. Update and review configuration and secrets.
2. Start a new replica with the new configuration.
3. Wait for health/readiness and verify database queries.
4. Shift traffic to the new replica.
5. Drain and stop the old replica.
6. Repeat for the remaining replicas.

If the database does not allow two pools to coexist during rollout, plan connection limits or phased updates. A rolling restart does not eliminate the need to manage total connections; it simply makes the replacement lifecycle easier to observe and control.

## 15. Key Takeaways

- `DataSource` typically represents a connection pool managing database resources outside the JVM.
- `@RefreshScope` caches targets behind a proxy; refresh evicts the target and creates a new one on the next access.
- `HikariDataSource` is in `spring.cloud.refresh.never-refreshable` by default, so merely adding the annotation does not guarantee the pool is replaced.
- `spring.cloud.refresh.never-refreshable` is a list of fully qualified class names excluded from refresh; modify it only after understanding resource lifecycles.
- `spring.cloud.refresh.extra-refreshable` adds bean types permitted to refresh according to your Spring Cloud version's mechanism.
- Recreating a pool can impact borrowed connections, active transactions, and database connection limits.
- Safe pool replacement requires validating the new pool, shifting traffic, draining old connections, and supporting rollback.
- For JDBC URL, credential, or TLS changes, rolling restarts are usually more predictable unless you have a safe pool-swap mechanism.
- Verify the actual DataSource class, pool metrics, readiness, and system-wide connection totals.

When managing `DataSource` with RefreshScope, it is essential to understand both the list of refreshable classes and connection pool lifecycles. Never treat an updated Environment as proof that the active pool has changed. Verify the target, borrowed connections, the new pool, and rollback readiness before applying refresh to production databases.

## References

- [Spring Cloud Commons – Refresh Scope and Environment Changes](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Boot – Configure a DataSource](https://docs.spring.io/spring-boot/reference/data/sql.html#data.sql.datasource)
- [HikariCP – Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby)
