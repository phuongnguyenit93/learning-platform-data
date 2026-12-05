# Store Selection When Multiple Session Stores Are on the Classpath

A Spring application can simultaneously declare multiple Spring Session modules, such as `spring-session-data-redis` and `spring-session-jdbc`. This often happens when a project has multiple starters, multiple deployment profiles, or is preparing to migrate its session store. However, having a module on the classpath only means the application is capable of using the corresponding repository. It does not mean a Servlet session will automatically be written concurrently to all stores.

In a Servlet application, `SessionRepositoryFilter` connects the `HttpSession` API to a configured `SessionRepository`. That repository determines where sessions are stored and restored. Therefore, when multiple implementations are present, the application must explicitly choose the active repository and ensure every instance deploys the same selection.

## 1. Understand Classpath, Auto-Configuration, and `SessionRepository`

The classpath is the set of libraries available to load when the application starts. For example, Redis dependencies put the Redis repository classes on the classpath; JDBC dependencies put the JDBC repository classes on the classpath. Spring Boot uses the classpath, existing infrastructure beans, and configuration conditions to decide which auto-configuration is appropriate.

High-level flow in a Servlet application:

```mermaid
flowchart TD
    A[Request with session ID cookie] --> B[SessionRepositoryFilter]
    B --> C[Selected SessionRepository]
    C --> D{Active session store}
    D --> E[Redis repository]
    D --> F[JDBC repository]
    E --> G[(Shared Redis)]
    F --> H[(Shared Database)]
    B --> I[Application uses HttpSession]
```

The filter retrieves the session ID from the cookie, asks the repository to restore the session, and exposes `HttpSession` to Servlet code. When the request finishes, changes are written back through the repository. Controllers continue calling `getAttribute`, `setAttribute`, `removeAttribute`, and `invalidate`; controllers do not need to know whether sessions are stored in Redis or JDBC.

A standard application should have only one repository selected as the Servlet application's session store. Multiple data store types can exist in the same system for different purposes, but a single `SessionRepositoryFilter` does not automatically synchronize or dual-write between Redis and JDBC.

## 2. Why Multiple Session Store Modules Can Coexist

Suppose a project declares both dependency groups:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")

    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.session:spring-session-jdbc")
}
```

Spring Boot dependency management should manage Spring Session versions compatible with the Boot version in use. Avoid mixing different Spring Session versions manually or upgrading a single repository module independently without checking the compatibility matrix.

There are several valid reasons why both modules might be present:

- The application has a local profile using JDBC and a production profile using Redis.
- The project is preparing a migration from JDBC to Redis or vice versa.
- An internal library module pulls a repository dependency onto the classpath even though the current application only uses one store.
- Multiple deployment configurations share a single artifact, yet need to select the store by environment.

The key point to manage is the final selection at startup time. If the project relies on implicit auto-detection when multiple implementations are available, the outcome can depend on auto-configuration conditions and the Spring Boot version. Explicit configuration helps readers, operators, and instances across the cluster share the same understanding of the decision.

## 3. Select a Store with `spring.session.store-type` in Spring Boot

For Spring Boot versions supporting the `spring.session.store-type` property, you can select the repository type via application configuration. Example selecting Redis:

```yaml
spring:
  session:
    store-type: redis
```

Or selecting JDBC:

```yaml
spring:
  session:
    store-type: jdbc
```

These are mutually exclusive configurations. Do not set both values simultaneously for the same run. Valid values and auto-detection behavior should be cross-checked against the configuration documentation for the exact Spring Boot version in your project.

When selecting Redis, the application still needs a properly configured `RedisConnectionFactory`. In Spring Boot, the factory is usually created automatically when Redis dependencies and valid connection settings are present. When selecting JDBC, the application needs a valid `DataSource`; Boot typically creates the `DataSource` from `spring.datasource.*` settings and the matching driver dependency.

The `store-type` property selects the Spring Session repository type. It does not provision a Redis server, create a database server, replace connection settings, or guarantee that the JDBC schema has been applied. Infrastructure resources must be provisioned separately.

If only one compatible Spring Session implementation is on the classpath, Spring Boot can auto-detect and configure that repository according to the rules of the release. When multiple implementations exist, declare your selection explicitly instead of relying on dependency ordering or assuming the first module encountered will be chosen.

## 4. Separate Selections by Deployment Profile

A single artifact can be used across multiple environments. You can set a default value in `application.yml`, then override it in a specific profile:

```yaml
# application.yml
spring:
  session:
    store-type: jdbc
```

```yaml
# application-prod.yml
spring:
  session:
    store-type: redis
```

When starting with the `prod` profile, the effective configuration selects Redis. You can also pass it via an environment variable following Spring Boot's relaxed binding rules:

```text
SPRING_SESSION_STORE_TYPE=redis
```

Always check Spring Boot's property precedence and the configuration supplied by your deployment platform. Environment variables, command-line arguments, profile files, or ConfigMaps can override values inside the packaged file. Do not read `application.yml` alone and conclude which repository is active.

In a multi-instance cluster, every instance serving the same application and the same cookie must receive the same repository type, the same Redis deployment, or the same database/schema. If instance A selects Redis while instance B selects JDBC, the same cookie may restore the session on A yet fail to find it on B. Users will experience lost logins or new sessions created repeatedly whenever the load balancer switches instances.

If local uses JDBC while production uses Redis, test both configurations using dedicated profiles. Tests should verify the actual repository bean created under each profile, not merely check that a configuration file contains the string `redis` or `jdbc`.

## 5. Select a Repository Using Explicit Java Configuration

In a Spring application not using Boot auto-configuration, or when you want to declare repository configuration directly, you can enable the corresponding configuration.

Example selecting Redis:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class RedisSessionConfiguration {
}
```

Example selecting JDBC:

```java
@Configuration
@EnableJdbcHttpSession(maxInactiveIntervalInSeconds = 1800)
public class JdbcSessionConfiguration {
}
```

The two classes above are mutually exclusive alternatives in a Servlet application. Do not enable both `@EnableRedisHttpSession` and `@EnableJdbcHttpSession` at the same time expecting Spring Session to distribute sessions between the two stores. The `@Enable...HttpSession` configuration imports the components needed for the corresponding repository and filter; combining multiple configurations can create conflicting beans or filters.

If you are using Spring Boot auto-configuration, prefer one consistent selection mechanism. Once you have chosen `spring.session.store-type`, do not add `@Enable...HttpSession` annotations just to repeat that selection. If switching to explicit Java configuration, understand clearly which auto-configuration should be disabled or let Boot's conditions back off cleanly. Duplicate configuration commonly leads to startup errors, duplicate beans, or unintended filter behavior.

## 6. When to Declare a Custom `SessionRepository` Bean

An advanced application might create its own `SessionRepository` bean to use a specialized storage approach or integrate with a proprietary system. When Spring Boot detects a repository bean supplied by the application, the corresponding repository auto-configuration typically backs off due to `@ConditionalOnMissingBean`.

The rule is to declare one clear repository for Servlet sessions. Do not create two `SessionRepository` beans hoping `@Primary` will turn them into a flexible failover selector. `@Primary` only tells Spring which bean to prefer when resolving a single-type dependency; it does not synchronize data, route by request, or implement failover.

If you need to switch stores by environment, choose the repository at startup via properties or profiles. If you need failover, replication, or cross-store migration, design a dedicated, data-controlled, tested workflow; do not treat the presence of two repositories as an automatic fallback mechanism.

## 7. Factors to Consider When Choosing Redis or JDBC

| Criterion | Redis | JDBC |
|---|---|---|
| Access characteristics | In-memory key-value store, typically low latency | Relational store, persisting sessions via tables and SQL queries |
| Required infrastructure | Compatible Redis server or managed Redis service and configured connection | Relational database, JDBC driver, and `DataSource` |
| Schema management | No session table schema like JDBC; requires namespace and Redis configuration management | Requires applying the database-specific Spring Session schema and managing migrations |
| Expiration | Typically relies on Redis TTL and expiration event mechanisms | Repository manages session lifetime and expired-row cleanup jobs |
| Operations | Monitor memory, eviction, connections, persistence, and Redis availability | Monitor connection pools, indexes, queries, table growth, and cleanup |
| Best suited when | You need a dedicated, fast-access session store and Redis infrastructure is available | You want to leverage an existing relational database or keep session data inside the JDBC ecosystem |

There is no single best choice for every system. Weigh operational capability, availability requirements, load patterns, response times, backup policies, and infrastructure costs. Session data is frequently accessed on many requests, so store latency and availability directly affect user requests.

With Redis, configure ACLs, authentication, private networking, and TLS per your infrastructure model; monitor memory pressure and eviction. If Redis evicts active session keys due to memory limits, users can lose their sessions. With JDBC, verify that the schema is installed, indexes are appropriate, and cleanup jobs keep table growth under control. Both options require a shared store across all instances.

## 8. Distinguish Repository Selection from Connection Configuration

The following configurations answer different questions:

| Configuration | Question Answered |
|---|---|
| `spring.session.store-type` | Which repository type does Spring Session use? |
| Redis connection settings | Which Redis server does the application connect to, and with what credentials and TLS? |
| `spring.datasource.*` | Which database does the application connect to, and what pool/credentials does it use? |
| `spring.session.redis.*` or corresponding JDBC settings | Which repository namespace, timeout, or version-specific behavior is configured? |
| Cookie serializer | Under what cookie name, path/domain, and SameSite settings does the browser receive and send the session ID? |

For example, setting `spring.session.store-type: redis` without a valid Redis connection will not establish a connection via that property alone. Likewise, having a `DataSource` does not mean the JDBC repository will be selected if the effective configuration chooses Redis.

Auxiliary property names can change across Spring Boot and Spring Session versions. Always consult configuration references matching your actual dependency versions. Do not copy an entire configuration file from a project on another Boot version without checking property binding and auto-configuration conditions.

## 9. Verify Which Repository Is Actually Selected

After startup, verify that the application creates the expected repository and filter. You can check in the following ways:

1. Inspect the effective configuration across profiles and external config sources.
2. Read startup logs and the auto-configuration conditions report when running in debug mode.
3. Inspect the `SessionRepository` bean in the application context or via an integration test.
4. Execute a session-creating request, then verify data appears in the chosen store.
5. Send that cookie to another instance in the same cluster and confirm the second instance restores the session.

Example test verifying the repository type in the context. The exact class name depends on the Spring Session module and version used:

```java
@SpringBootTest
class SessionStoreSelectionTest {

    @Autowired
    SessionRepository<?> sessionRepository;

    @Test
    void usesRedisRepository() {
        assertThat(sessionRepository)
                .isInstanceOf(RedisIndexedSessionRepository.class);
    }
}
```

This test must run with the matching profile and test infrastructure; for example, Redis must have a valid test connection. If the application selects JDBC, verify the corresponding JDBC implementation for the version in use. Do not only inspect property names in `Environment`, as configuration may have been overridden or auto-configuration may not have created the bean as expected.

Beyond checking the bean type, include behavioral integration tests: create a session on instance A, save an attribute, use the cookie on instance B to read the attribute, and verify that logout or expiration is reflected on both instances. This provides concrete proof that instances share the same repository and data store.

## 10. Migrating from One Store to Another

Changing `spring.session.store-type` from `jdbc` to `redis` only changes which repository is used after the application restarts. It does not automatically copy active sessions from the database to Redis. The session ID in the user's cookie may still exist, but the new repository will not find a corresponding record and the application may treat the request as having no session.

Before switching, decide on the user experience and rollout process:

- Accept terminating active sessions and require users to log in again.
- Or build a controlled migration process: read data from the old repository, convert format/serializer, write to the new repository, thoroughly verify, and only then shift traffic.

Do not leave some instances writing to Redis and others writing to JDBC in the same cluster serving the same cookie, unless an explicitly designed and tested compatibility/migration layer is in place. During a rolling deployment, all nodes must agree on the session store throughout the transition phase. Also verify whether session attributes are compatible between old and new application versions.

If re-login is acceptable, you can proactively terminate legacy sessions on schedule and communicate with users. If sessions must be preserved, treat migration as a data change: maintain backups, measure migrated session counts, handle per-record errors, verify access permissions, and prepare a rollback plan. Do not use `@Primary` or add a second repository as a migration shortcut.

## 11. Common Errors When Multiple Stores Are on the Classpath

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Application reports missing or uncreatable repository | Store type not appropriately selected, missing module, or auto-configuration conditions unmet | Check dependencies, Boot version, properties, and the conditions report |
| Multiple repository beans or filter errors | Auto-configuration enabled alongside multiple `@Enable...HttpSession` annotations or duplicate manual bean declarations | Choose one configuration mechanism and remove redundant configurations |
| Redis selected but fails to connect | Missing `RedisConnectionFactory`, wrong host/port/credentials/TLS, or Redis unavailable | Check connection configuration and Redis status |
| JDBC selected but table-not-found errors occur | Spring Session schema not applied or wrong DBMS dialect | Apply the appropriate schema/migration and check database privileges |
| Works locally but production keeps losing sessions | Profile or environment variable overrides store type; instances use different stores | Check effective configuration on each instance and align repositories |
| After switching stores all users must log in again | The new repository does not contain data from the old repository | Expected behavior without migration; plan session termination or data migration |
| Tests use Redis while CI uses JDBC | Test profile or environment configuration not activated as intended | Check profiles, environment variables, and repository beans in the test context |
| Two modules present and unclear which store is used | Relying on implicit auto-detection or reading a non-effective config file | Explicitly declare store type and inspect the actual bean |

When troubleshooting, do not print real session IDs, cookies, or sensitive session attributes in logs. Log the repository type, profile name, instance ID, connection status, and request correlation ID to narrow down the issue.

## 12. Pre-Deployment Selection and Verification Workflow

1. Inventory the Spring Session modules and starters present on the classpath.
2. Identify the runtime environment and data store matching operational requirements.
3. Choose one repository for Servlet sessions; with Spring Boot when multiple implementations exist, declare `spring.session.store-type` per the version in use.
4. Configure `RedisConnectionFactory` or `DataSource` and verify actual connectivity.
5. Do not combine multiple `@Enable...HttpSession` annotations or multiple repository beans outside an intentional design.
6. Confirm all instances share the same store type, endpoint, namespace/schema, and serializer configuration.
7. Test session creation, restoration, updating, expiration, and revocation against the chosen repository.
8. If changing stores, define how legacy sessions are handled and test rolling deployments.

When an application has both Redis and JDBC on the classpath, the critical decision is which repository is bound to `SessionRepositoryFilter` at startup. Make the choice explicitly per environment, verify the actual bean and behavior, and keep configuration consistent across instances. Doing so keeps `HttpSession` stable for the application while giving the team clear control over the active session store.
