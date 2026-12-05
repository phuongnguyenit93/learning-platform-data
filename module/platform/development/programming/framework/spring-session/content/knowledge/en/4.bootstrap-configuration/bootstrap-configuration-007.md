# Timeout, Repository, and Connection Properties Across Spring Boot Versions

Spring Session enables Spring applications to store sessions in a shared repository such as Redis or JDBC. When using Spring Boot, most configuration is declared in `application.yml` or `application.properties`; Boot reads the properties, establishes connections to the data store, and automatically configures the repository along with the session management filter for Servlet applications.

An important caveat is that dependency names and certain property prefixes change across Spring Boot generations. A configuration that works in Boot 2.x may no longer be valid in Boot 3.x or Boot 4.x. This lesson focuses on three configuration groups: session inactivity expiration (`timeout`), repository selection, and connection settings for Redis or a database.

## 1. Distinguish Three Groups of Timeouts

In a web application, the term "timeout" can refer to several distinct durations. Identify the exact type before changing configuration.

| Duration Type | Example Property | What Does It Control? |
|---|---|---|
| Session timeout | `spring.session.timeout` | How long a session can remain unaccessed before expiring |
| Cookie max-age | `DefaultCookieSerializer.cookieMaxAge` in Spring Session | How long the browser retains the session cookie; the default `-1` typically means a browser-session cookie |
| Data store connection timeout | `spring.data.redis.connect-timeout`, `spring.data.redis.timeout` | Wait time when establishing a connection or reading a response from Redis |

Session timeout is neither the maximum duration of an HTTP request nor the Redis connection wait timeout. For example, setting session timeout to `30m` means a session can expire after 30 minutes of inactivity; it does not force a currently running request to abort within 30 minutes.

Spring Session writes cookies through `CookieSerializer` (defaulting to `DefaultCookieSerializer`). Therefore, when adjusting cookie max-age for Spring Session, configure the appropriate cookie serializer. Certain Spring Boot cookie properties, such as `server.servlet.session.cookie.same-site`, are also applied to an auto-configured Servlet `SessionRepository`; do not assume every servlet container cookie setting transfers to Spring Session in the exact same way.

For a Servlet application using Spring Session auto-configuration, you can set:

```yaml
spring:
  session:
    timeout: 30m
```

If `spring.session.timeout` is not declared, Spring Boot falls back to `server.servlet.session.timeout` for Servlet applications. Thus, the configuration below can also determine session lifetime when no dedicated Spring Session property is set:

```yaml
server:
  servlet:
    session:
      timeout: 30m
```

When both properties have values, `spring.session.timeout` is specific to Spring Session and takes precedence in auto-configuration. Pick one place as the primary configuration source so operators do not have to reason between two different values. If you enable configuration manually via `@EnableRedisHttpSession` or `@EnableJdbcHttpSession`, Boot auto-configuration backs off; in that case, set the timeout via the annotation attribute or the corresponding session configuration mechanism.

`Duration` values can use suffixes such as `s`, `m`, `h`, and `d`; for example, `900s`, `15m`, `2h`. If no suffix is given on properties whose default unit is seconds, numeric values are interpreted as seconds. Writing units explicitly improves readability and reduces mistakes across environments.

## 2. How Is the Repository Selected?

The repository is the Spring Session component used to create, find, save, and delete session data. In a Servlet application, Spring Session typically provides `SessionRepositoryFilter`, allowing controllers to continue working with `HttpSession` while data is stored in Redis or JDBC.

Spring Boot can auto-configure the repository based on dependencies on the classpath. Thus, configuration consists of two parts:

1. Add the Spring Session module or starter matching the storage backend.
2. Provide connection details for Redis or a `DataSource`.

If only one supported Spring Session implementation is on the classpath, Boot typically detects that implementation. If an application brings in multiple implementations at once, repository selection rules depend on the Boot version. In Boot 3.4/3.5, the documentation describes the Servlet auto-detection order as Redis, JDBC, Hazelcast, and then MongoDB. Do not add multiple modules assuming Boot will guess the application's intent; keep only the needed dependencies or explicitly configure the desired repository.

### 2.1. Spring Boot Generations

| Generation | Typical Spring Session Dependency | Redis Connection Properties | Redis Session-Specific Properties |
|---|---|---|---|
| Spring Boot 2.x | `org.springframework.session:spring-session-data-redis` or `spring-session-jdbc` | `spring.redis.*` | `spring.session.redis.*` |
| Spring Boot 3.x | `org.springframework.session:spring-session-data-redis` or `spring-session-jdbc` | `spring.data.redis.*` | `spring.session.redis.*` |
| Spring Boot 4.x | Boot starter `spring-boot-starter-session-data-redis` or `spring-boot-starter-session-jdbc` | `spring.data.redis.*` | `spring.session.data.redis.*` |

An easy upgrade pitfall is the Redis Session prefix in Boot 4.x: `spring.session.redis.*` from Boot 2.x/3.x moves to `spring.session.data.redis.*` in the Boot 4.x documentation. Redis connection settings remain under `spring.data.redis.*` in Boot 3.x and 4.x; in Boot 2.x they are typically under `spring.redis.*`.

Boot 2.x includes `spring.session.store-type` to select `redis`, `jdbc`, or `none`, which is especially helpful when multiple store modules are on the classpath. In Boot 3.x, the configuration reference shifted to auto-detection and documents precedence order by implementation; do not blindly copy `store-type` from a Boot 2.x project. Boot 4.x uses dedicated Spring Session starters and corresponding auto-configurations. For any version, check the documentation for the exact minor version you run rather than relying on an outdated example.

## 3. Choosing the Right Dependencies

### 3.1. Redis

For Spring Boot 2.x and 3.x, the Spring Session Redis dependency is typically:

```xml
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-data-redis</artifactId>
</dependency>
```

Or with Gradle:

```kotlin
implementation("org.springframework.session:spring-session-data-redis")
```

For Spring Boot 4.x, use the starter provided by Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-session-data-redis</artifactId>
</dependency>
```

```kotlin
implementation("org.springframework.boot:spring-boot-starter-session-data-redis")
```

### 3.2. JDBC

For Spring Boot 2.x and 3.x, use the module:

```xml
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-jdbc</artifactId>
</dependency>
```

For Spring Boot 4.x, use the starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-session-jdbc</artifactId>
</dependency>
```

JDBC also requires the driver for the database your application uses and a `DataSource` configuration. Do not specify an arbitrary Spring Session version alongside a Spring Boot version. Let Spring Boot dependency management or a BOM manage compatible versions, unless the project has a separate, verified dependency-management process.

## 4. Redis Configuration: Connection and Repository Are Separate Parts

Spring Boot creates a `RedisConnectionFactory` from Redis configuration when the required dependencies are present. Spring Session uses that connection factory to read and write sessions. Host, port, authentication credentials, and connection timeouts live in the Spring Data Redis namespace; Spring Session's own namespace configures how the repository stores sessions.

### 4.1. Example for Spring Boot 3.x

```yaml
spring:
  session:
    timeout: 30m
    redis:
      namespace: shop:session
      flush-mode: on-save
      save-mode: on-set-attribute

  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME:}
      password: ${REDIS_PASSWORD:}
      connect-timeout: 2s
      timeout: 2s
```

In this example:

- `spring.session.timeout` sets the session inactivity timeout.
- `spring.session.redis.namespace` provides a dedicated prefix for session keys, isolating data across applications sharing a Redis instance.
- `flush-mode` determines when session changes are written to the store; `on-save` typically batches changes to write when the session is saved.
- `save-mode` determines how attribute changes are tracked; `on-set-attribute` tracks calls that set attributes.
- `spring.data.redis.*` defines the Redis endpoint and connection timeouts.

If using Boot 2.x, connection properties typically take the form `spring.redis.host`, `spring.redis.port`, `spring.redis.password`; Spring Session properties still reside under `spring.session.redis.*`. Do not rename a single property in isolation without checking the entire namespace for that version.

### 4.2. Example for Spring Boot 4.x

Boot 4.x uses the new starters and adds the `data` segment to the Redis Session namespace:

```yaml
spring:
  session:
    timeout: 30m
    data:
      redis:
        namespace: shop:session
        flush-mode: on-save
        save-mode: on-set-attribute

  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME:}
      password: ${REDIS_PASSWORD:}
      connect-timeout: 2s
      timeout: 2s
```

The two branches `spring.session.data.redis` and `spring.data.redis` serve two different purposes. The first controls the session repository; the second configures the client connecting to Redis. Do not move `namespace` or `flush-mode` under `spring.data.redis`, as they are not connection properties.

### 4.3. Namespace and Multi-Instance Connectivity

All instances of the same application must use a compatible namespace to locate the same set of sessions. If application A uses `shop:session` while application B uses `other:session`, both may connect to the same Redis server yet fail to find each other's data. Namespaces are also useful when multiple applications share one Redis database.

Instances must agree on serialization configuration and how attributes are interpreted. During a rolling update with multiple application versions running simultaneously, changing classes stored in the session or switching serializers can prevent new instances from reading legacy sessions. Keep session data types simple and backward-compatible across versions, and plan transitions when attribute structures change.

Do not write Redis passwords directly into committed configuration files. Use environment variables, a secret manager, or your platform's secrets mechanism. In real environments, configure TLS, username/password, network policies, and Redis access restrictions appropriate for your infrastructure.

## 5. JDBC Configuration: `DataSource`, Schema, and Timeout

With JDBC, Spring Session uses the `DataSource` provided by Spring Boot. `spring.datasource.*` configures the application's database connection; `spring.session.jdbc.*` configures the session repository specifically.

```yaml
spring:
  session:
    timeout: 30m
    jdbc:
      initialize-schema: never
      table-name: APP_SESSION
      cleanup-cron: "0 * * * * *"

  datasource:
    url: ${SESSION_DB_URL:jdbc:postgresql://localhost:5432/app}
    username: ${SESSION_DB_USERNAME:app}
    password: ${SESSION_DB_PASSWORD:}
```

In this example, the application uses the configured `DataSource` to connect to PostgreSQL. `table-name` customizes the session table; the JDBC implementation also uses an attributes table named relative to the session table. `cleanup-cron` controls the cleanup schedule for expired sessions according to the implementation's capabilities. `initialize-schema: never` is appropriate when the schema is already created and managed by a migration tool such as Flyway or Liquibase.

When developing with an embedded database, `initialize-schema: embedded` can help Boot initialize the schema automatically. With an external database, proactively verify that the schema matches the Spring Session version and dialect in use. You can choose `always` if you intentionally want Spring Session to run its initialization script per configuration, but evaluate how the script interacts with an existing schema. In production, controlled migrations are usually easier to audit and predict.

The example above does not contain real connection credentials. When using PostgreSQL, the corresponding JDBC driver is required. With multiple `DataSource` beans, designate the proper data source for Spring Session using the mechanism supported by your Spring Session version, such as the `@SpringSessionDataSource` qualifier when using manual JDBC configuration. If unspecified, the repository typically uses the primary Spring-managed `DataSource`.

## 6. Manual Repository Configuration with Annotations

In typical Spring Boot applications, having the appropriate dependencies and properties is sufficient. Boot automatically registers `SessionRepositoryFilter` for Servlet and connects the repository to `HttpSession`.

When you need Spring Session-level control, you can enable annotations manually:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
class RedisSessionConfiguration {
}
```

Or for JDBC:

```java
@Configuration
@EnableJdbcHttpSession(maxInactiveIntervalInSeconds = 1800)
class JdbcSessionConfiguration {
}
```

The annotations above are for Servlet applications. For WebFlux with Redis, the corresponding annotation is `@EnableRedisWebSession`. When declaring an annotation for manual configuration, Spring Boot's Spring Session auto-configuration backs off. You must then ensure that connection beans such as `RedisConnectionFactory` or `DataSource` exist and configure timeout, repository, and filter settings properly.

Avoid simultaneously enabling auto-configuration via a starter and creating another manual repository/filter without understanding the back-off conditions. Two competing configurations can lead to duplicate beans of the same type, misregistered filters, or the application using the wrong session store. Choose one configuration approach per application and verify the created beans at startup.

## 7. Relationship Between Session Timeout and Store TTL

Spring Session expresses the inactivity expiration period on the session. The repository translates that information into an appropriate storage policy. With Redis, a TTL can be set on the session key; with JDBC, the session stores expiration metadata and stale records are removed by the cleanup mechanism.

Do not rely solely on when a physical record disappears to determine whether a session is still valid. An expired JDBC record may still exist until the next cleanup run; the repository must treat that session as expired when reading it. Likewise, a cookie may still be sent by the browser after session data has expired. In that case, the application must handle the request as one without a valid session.

Choose timeouts based on expected user inactivity windows, data sensitivity, and authentication requirements. Too short a timeout forces users to log in repeatedly; too long a timeout extends the window during which a stolen session remains useful. Sensitive workflows may require re-authentication even while the session is still valid.

## 8. Environment-Specific Configuration

Do not use a single hardcoded connection configuration across local, test, staging, and production. You can keep the same property structure while pulling values from environment variables or profiles:

```yaml
spring:
  config:
    activate:
      on-profile: production
  session:
    timeout: 20m
  data:
    redis:
      host: ${REDIS_HOST}
      port: ${REDIS_PORT:6379}
      password: ${REDIS_PASSWORD}
      connect-timeout: 2s
      timeout: 2s
```

This is a configuration example for Boot 3.x; if using Boot 4.x, the Redis Session repository section requires the `spring.session.data.redis` namespace as shown earlier. In real deployments, shared defaults can live in `application.yml` and environment-specific values in profile files or platform environment variables.

Items that must stay consistent across instances:

- Same data store, database, or Redis cluster.
- Same session repository namespace.
- Same serializer and attribute readability across running versions.
- Same timeout policy, cookie name, and session ID resolution strategy.
- Compatible TLS configuration, credentials, and access permissions.

If instances use different stores or different namespaces, a follow-up request may be routed to an instance that cannot find the session. This is usually a distributed configuration issue rather than a controller bug.

## 9. Post-Startup Configuration Verification

Do not conclude configuration is correct just because the application starts cleanly. Verify the full session lifecycle:

1. Inspect the dependency tree to confirm only the intended Spring Session modules are present at Boot-managed versions.
2. Confirm the application establishes connections to Redis or the database; check startup logs and relevant health indicators.
3. Create a session via one request and confirm the response returns the session cookie per the active resolver.
4. Send a follow-up request with the cookie and verify the application reads back the saved attribute.
5. Test across two different instances to confirm session data is shared.
6. Set a short timeout in a test environment, wait past expiration, and confirm the session is no longer restored as valid.
7. Test logout, session deletion, and behavior when the data store is temporarily unreachable.

Common symptoms and causes:

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| No `SessionRepository` | Missing module/starter, mixing up Servlet and reactive stacks, or auto-configuration conditions unmet | Check dependencies, auto-config condition logs, and web application type |
| Cannot connect to Redis | Wrong host/port, credentials, TLS, DNS, or network policy | Check `spring.redis.*` in Boot 2.x or `spring.data.redis.*` in Boot 3.x/4.x |
| Sessions not shared across instances | Different namespace, database, cluster, or serializer | Compare configuration across instances and test with the same session ID |
| JDBC reports missing table or column | Schema not created or mismatched version | Check migrations, `initialize-schema`, `schema`, and `table-name` |
| Sessions expire prematurely | Timeout set in wrong unit or unexpected fallback configuration | Check `spring.session.timeout`, `server.servlet.session.timeout`, and duration units |
| Attribute changes not persisted | Save/flush configuration, mutating mutable objects in place, or serialization error | Check `flush-mode`, `save-mode`, serializer, and request completion timing |

When upgrading Boot, check both dependencies and property configurations. Renaming Servlet packages from `javax.servlet` to `jakarta.servlet` when moving from Boot 2.x to Boot 3.x also affects filters, integration libraries, and custom configuration code. Upgrade according to the compatibility matrix for Spring Boot, Spring Framework, and Spring Session, and test legacy sessions if new instances must read data written by older versions.

## 10. Configuration Selection Workflow

When starting a project or upgrading versions, follow this sequence:

1. Identify the Spring Boot version and application type: Servlet or WebFlux.
2. Choose Redis or JDBC based on operational requirements and add the exact module/starter for that version.
3. Configure connectivity using the matching Spring Data namespace: `spring.redis.*` for Boot 2.x, `spring.data.redis.*` for Boot 3.x/4.x, or `spring.datasource.*` for JDBC.
4. Set `spring.session.timeout` and verify the Servlet fallback value if that property is omitted.
5. Configure the repository: namespace/flush/save modes for Redis; schema/table/cleanup for JDBC.
6. Let Boot auto-configure when using standard setups; enable manual annotations only when direct control is needed and with the understanding that auto-configuration will back off.
7. Test session creation, reading, updating, expiration, and sharing across multiple instances.

## 11. Official Documentation for Version Cross-Checking

Property and starter names are part of the configuration API of each Spring Boot line. When upgrading minor or major versions, cross-check the corresponding documentation:

- [Spring Boot 2.7 — Spring Session](https://docs.spring.io/spring-boot/docs/2.7.18/reference/htmlsingle/#web.spring-session)
- [Spring Boot 3.5 — Spring Session](https://docs.spring.io/spring-boot/3.5/reference/web/spring-session.html)
- [Spring Boot 4.x — Spring Session](https://docs.spring.io/spring-boot/reference/web/spring-session.html)
- [Spring Session — Redis configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)

Timeout defines how long a session can remain inactive; the repository determines where and how session data is stored; connection properties allow each instance to reach that data store. When these three configuration layers are set accurately for your Spring Boot version, instances can share sessions consistently and the application maintains clear control over session lifetime and storage behavior.
