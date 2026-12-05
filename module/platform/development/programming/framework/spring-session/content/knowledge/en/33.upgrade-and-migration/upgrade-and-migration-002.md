# Changes to Dependencies, Starters, and Configuration Property Names Across Boot Releases

When upgrading Spring Boot, Spring Session configuration can change at three separate layers: the dependency used to bring the repository onto the classpath, the starter that helps Spring Boot auto-configure the repository, and the property names used to connect to Redis or customize the session. An application upgraded from Boot 2.7 to 3.x and then 4.x may still compile yet fail to connect to the right Redis instance if old prefixes are kept; or it may start up with a different repository than intended if multiple session modules are on the classpath simultaneously.

Spring Session manages `HttpSession`/`WebSession` via repositories such as Redis or JDBC. Spring Boot provides dependency management and auto-configuration to register the repository, filter, or WebSession integration. Therefore, when upgrading, you must align the versions of Boot, Spring Framework, Spring Session, Spring Data, and related starters; and at the same time verify the actual configuration after the application starts.

## 1. Four Layers to Distinguish When Upgrading

### 1.1. Spring Boot Version

The Spring Boot BOM manages a compatible set of versions for Spring Framework, Spring Data, Spring Security, Spring Session, and infrastructure libraries. Upgrading Boot often changes many transitive versions, even when `pom.xml` or `build.gradle` does not declare them directly.

You should not upgrade `spring-session-data-redis` alone to a new major version while keeping an old Spring Boot just to fix a single bug. If a version override is necessary, verify the compatibility matrix and the specific justification.

### 1.2. Spring Session Module

Common modules include:

| Module | Role |
|---|---|
| `spring-session-core` | Core session APIs and abstractions |
| `spring-session-data-redis` | Redis-backed session repository, supporting Servlet and reactive depending on configuration |
| `spring-session-jdbc` | JDBC-backed session repository for Servlet applications |
| `spring-session-hazelcast` | Hazelcast-backed session repository |

The module artifact name `spring-session-data-redis` is still used in direct dependency declarations. Spring Boot 4 adds starters under the `org.springframework.boot` namespace to bundle the module and auto-configuration for each store.

### 1.3. Spring Boot Starter

A starter is a composite dependency provided by Spring Boot. It pulls in the right modules and enables auto-configuration. A starter is not another name for the repository and is not a version of Spring Session.

Older Boot generations typically use the Spring Session module directly, combined with Boot's Redis/JDBC starter if the application does not already have that infrastructure. Boot 4 provides dedicated starters for Spring Session Redis and JDBC.

### 1.4. Configuration Properties

Spring Session properties and Redis connection properties belong to two different groups:

- `spring.session...`: configures the repository, namespace, timeout, flush/save mode, and session schema.
- `spring.redis...` or `spring.data.redis...`: configures the Redis connection such as host, port, password, TLS, and timeout.

When one prefix changes, do not assume the other prefix changes by the same rule. Check each group separately.

## 2. Map of Changes Across Boot 2.x, 3.x, and 4.x

### 2.1. Summary Table

| Spring Boot Line | Typical Redis Dependency/Starter | Redis Connection Properties | Spring Session Redis Properties | Core Platform |
|---|---|---|---|---|
| Boot 2.x (e.g. 2.7) | `org.springframework.session:spring-session-data-redis`; often paired with `spring-boot-starter-data-redis` if Redis client auto-config is needed | `spring.redis.*` | `spring.session.redis.*` | Spring Framework 5.x, Servlet `javax.*` |
| Boot 3.x (e.g. 3.5) | `org.springframework.session:spring-session-data-redis`; use Boot's Redis starter when connection factory infrastructure is needed | `spring.data.redis.*` | `spring.session.redis.*` | Spring Framework 6.x, Servlet `jakarta.*` |
| Boot 4.x | `org.springframework.boot:spring-boot-starter-session-data-redis` | `spring.data.redis.*` | `spring.session.data.redis.*` | Spring Framework 7.x, Jakarta EE 11, Servlet 6.1 |

For JDBC, Boot 2.x/3.x typically use `org.springframework.session:spring-session-jdbc` alongside `spring-boot-starter-jdbc` or an existing JPA starter. Boot 4 provides `org.springframework.boot:spring-boot-starter-session-jdbc`.

This is a map for common release lines and does not replace the metadata of a specific minor/patch release. Before modifying dependencies, consult the documentation for the exact Boot and Spring Session versions in use.

### 2.2. Three Key Changes to Remember

1. **Boot 3.0:** Redis connection properties moved from `spring.redis.*` to `spring.data.redis.*`.
2. **Boot 4.0:** Spring Session Redis properties moved from `spring.session.redis.*` to `spring.session.data.redis.*`.
3. **Boot 4:** Dedicated starters `spring-boot-starter-session-data-redis` and `spring-boot-starter-session-jdbc` are available; auto-configuration from the starter replaces manually adding `@Enable*HttpSession` in standard configurations.

Do not merge two separate prefix changes into a single change. When moving from Boot 2.7 to Boot 3.5, the Redis connection prefix changes while the Spring Session Redis prefix remains `spring.session.redis`. When moving from Boot 3.5 to Boot 4, the Spring Session Redis prefix also changes.

## 3. Dependencies on Boot 2.x and 3.x

### 3.1. Redis with the Spring Session Module Directly

In Boot lines prior to Boot 4, the Spring Session module dependency is typically declared directly:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-data-redis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
</dependencies>
```

If the application already has a Redis starter provided by another component, do not add a duplicate dependency. The Spring Session module provides the repository; Boot's Redis starter provides client configuration and `RedisConnectionFactory` via auto-configuration. Inspect the dependency tree to confirm both required layers are present.

In some older Boot/Spring Session guides, examples only declare `spring-session-data-redis` because the sample application already had Redis infrastructure. Read all existing dependencies before adding a starter.

### 3.2. JDBC with the Spring Session Module Directly

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
</dependencies>
```

If the application already uses `spring-boot-starter-data-jpa`, it usually already brings in the necessary JDBC infrastructure. Do not add the JDBC starter just because an example shows it; verify that `DataSource`, transaction manager, and the session schema are configured.

### 3.3. Do Not Manually Pin Spring Session Module Versions When Using the Boot BOM

When a project uses `spring-boot-starter-parent` or imports `spring-boot-dependencies`, normally let Boot manage the versions of `spring-session-data-redis` and `spring-session-jdbc`:

```xml
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-data-redis</artifactId>
</dependency>
```

Do not attach a separate version without a controlled override decision. A Spring Session version incompatible with the Spring Framework/Spring Data versions managed by Boot can cause startup failures, `NoSuchMethodError`, `ClassNotFoundException`, or serialization errors that only appear when requests arrive.

### 3.4. Gradle and Dependency Constraints

With Gradle, declare the modules similarly:

```kotlin
dependencies {
    implementation("org.springframework.session:spring-session-data-redis")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
}
```

If using the Spring Boot Gradle plugin and dependency management, there is no need to declare versions for BOM-managed dependencies. If the project uses a version catalog or custom platform, check that the catalog does not override Spring Session/Redis versions away from the Boot BOM.

## 4. New Starters in Spring Boot 4

### 4.1. Redis Starter

Boot 4 provides a dedicated starter for Spring Session Redis:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-session-data-redis</artifactId>
</dependency>
```

Gradle:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-session-data-redis")
}
```

The starter enables Boot to auto-configure Spring Session Redis and Redis infrastructure by convention. For Servlet applications, auto-configuration registers the repository/filter. For reactive applications, the starter supports Redis-backed `WebSession` per the corresponding reactive configuration.

### 4.2. JDBC Starter

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-session-jdbc</artifactId>
</dependency>
```

The JDBC starter bundles Spring Session JDBC integration with auto-configuration. The application still needs database connection settings, schema/migrations, and appropriate database permissions.

### 4.3. Do Not Mix New Starters and Old Modules Arbitrarily

When moving to Boot 4, if you already use `spring-boot-starter-session-data-redis`, do not also keep an independent `spring-session-data-redis` declaration with a version override without good reason. The new starter already selects the appropriate module; duplicate declarations can make the dependency graph harder to control.

Do not add both the Redis and JDBC starters if the application only needs one repository. If multiple implementations are on the classpath, auto-configuration may pick a store based on the Boot version's precedence order. Make the intended store explicit and inspect the actual repository bean.

### 4.4. When Manual Configuration Is Needed

Boot 4 allows using the Spring Session module directly instead of the starter and controlling configuration yourself via annotations such as `@EnableRedisHttpSession` or `@EnableJdbcHttpSession` for Servlet. When the annotation is declared, the corresponding auto-configuration backs off.

Choose one consistent configuration approach:

- Boot starter + auto-configuration + properties.
- Direct Spring Session module + manual configuration annotations/beans.

Do not simultaneously enable starter auto-configuration and create overlapping manual annotation/repository configurations without understanding the back-off conditions.

## 5. Redis Connection Prefix Changes

### 5.1. Boot 2.x

Example Redis connection configuration on Boot 2.7:

```yaml
spring:
  redis:
    host: redis.internal
    port: 6379
    password: ${REDIS_PASSWORD}
```

### 5.2. Boot 3.x and Boot 4.x

Starting with Boot 3.0, the Redis connection prefix moved to `spring.data.redis`:

```yaml
spring:
  data:
    redis:
      host: redis.internal
      port: 6379
      password: ${REDIS_PASSWORD}
```

Properties such as database index, username, SSL, Sentinel, Cluster, timeout, and URL also sit under `spring.data.redis.*` per the version's metadata.

### 5.3. Checking Environment Variables

Spring Boot relaxed binding maps properties to environment variables. Therefore, when upgrading Boot 2 to Boot 3/4, rename the corresponding variables:

| Property | Environment Variable |
|---|---|
| `spring.redis.host` | `SPRING_REDIS_HOST` |
| `spring.data.redis.host` | `SPRING_DATA_REDIS_HOST` |
| `spring.session.redis.namespace` | `SPRING_SESSION_REDIS_NAMESPACE` |
| `spring.session.data.redis.namespace` | `SPRING_SESSION_DATA_REDIS_NAMESPACE` |

If Kubernetes manifests, Helm charts, Docker Compose files, secret stores, or CI pipelines still set old variables, the new YAML file may look right while the application still connects to the wrong host or falls back to defaults. Search for both property names and environment variable names in deployment configs.

## 6. Spring Session Redis Prefix Changes in Boot 4

### 6.1. Boot 2.x and 3.x

Example namespace and flush mode:

```yaml
spring:
  session:
    redis:
      namespace: "portal:session"
      flush-mode: on-save
      save-mode: on-set-attribute
```

Common Redis session properties in Boot 3.5 still have the `spring.session.redis` prefix, including namespace, repository type, flush mode, save mode, and configure action.

### 6.2. Boot 4.x

In Boot 4, this property group changed to reflect that Spring Session uses Spring Data Redis:

```yaml
spring:
  session:
    data:
      redis:
        namespace: "portal:session"
        flush-mode: on-save
        save-mode: on-set-attribute
```

Change the prefix `spring.session.redis` to `spring.session.data.redis`. Do not rename the leaf properties if Boot 4 metadata keeps them unchanged; check the property documentation of your target minor release.

### 6.3. Properties That Do Not Change Prefix the Same Way

`spring.session.timeout` remains a top-level session property. JDBC properties such as `spring.session.jdbc.table-name`, `spring.session.jdbc.initialize-schema`, and `spring.session.jdbc.cleanup-cron` continue to live under `spring.session.jdbc` in Boot 4. Do not arbitrarily move them to `spring.session.data.jdbc`.

### 6.4. Detailed Mapping Table

| Meaning | Boot 2.x/3.x | Boot 4.x |
|---|---|---|
| Redis host | `spring.redis.host` (Boot 2) or `spring.data.redis.host` (Boot 3) | `spring.data.redis.host` |
| Redis port | `spring.redis.port` (Boot 2) or `spring.data.redis.port` (Boot 3) | `spring.data.redis.port` |
| Session Redis namespace | `spring.session.redis.namespace` | `spring.session.data.redis.namespace` |
| Session Redis flush mode | `spring.session.redis.flush-mode` | `spring.session.data.redis.flush-mode` |
| Session Redis save mode | `spring.session.redis.save-mode` | `spring.session.data.redis.save-mode` |
| Redis repository type | `spring.session.redis.repository-type` | `spring.session.data.redis.repository-type` |
| Session timeout | `spring.session.timeout` | `spring.session.timeout` |
| JDBC table | `spring.session.jdbc.table-name` | `spring.session.jdbc.table-name` |

## 7. Auto-Configuration and Repository Selection

### 7.1. Boot 2.x

Boot 2 provides Spring Session auto-configuration and the `spring.session.store-type` property to select the store. In applications with multiple session modules on the classpath, declaring the store type explicitly helps avoid selecting the wrong one. For example:

```yaml
spring:
  session:
    store-type: redis
```

With Redis, auto-configuration creates `springSessionRepositoryFilter`, replacing the Servlet container's local `HttpSession` storage with the Spring Session repository.

### 7.2. Boot 3.x

Boot 3 continues to support Servlet and reactive auto-configuration. Newer Boot 3.x documentation describes selecting the repository based on modules on the classpath; when multiple stores are present, precedence depends on the Boot version. For example, Boot 3.5 documentation lists Redis before JDBC, followed by Hazelcast and MongoDB.

Because behavior and properties can vary across minor releases, check the exact version's documentation rather than assuming the old application's `spring.session.store-type` setting is still the best approach. The simplest approach is to include only the module for the store actually used on the classpath.

### 7.3. Boot 4.x

Boot 4 provides dedicated starters for each supported store. For Servlet, Redis and JDBC have corresponding starters; auto-configuration replaces `@Enable*HttpSession` in standard setups. Reactive provides Redis-backed WebSession through the Redis session starter.

If fine-grained control is needed, use the Spring Session module directly with configuration annotations; Boot's corresponding auto-configuration will back off.

### 7.4. Verifying the Actual Repository

After upgrading, verify:

- Exactly one `SessionRepository`/`ReactiveSessionRepository` is selected for the application.
- The `springSessionRepositoryFilter` filter is registered for Servlet requests.
- The Redis namespace or JDBC table/schema matches the environment.
- The session cookie name/domain/path remains unchanged if compatibility requires it.
- No annotation configuration creates a second repository.
- Sessions can be created, read back, updated, invalidated, and expired.

Do not conclude the repository is working simply because the Spring ApplicationContext starts up successfully. Some connection or serialization errors only surface when the first request accesses the session.

## 8. Migrating Servlet `javax` to `jakarta`

### 8.1. The Boot 2 and Boot 3 Boundary

Boot 3 moved to Jakarta EE 10, Spring Framework 6, and Servlet 6.0. Legacy Java EE APIs changed packages from `javax.*` to `jakarta.*`. Therefore, custom code integrating Servlet/Spring Session needs updated imports.

For example:

```java
// Boot 2.x
import javax.servlet.Filter;
import javax.servlet.http.HttpSession;
```

```java
// Boot 3.x and 4.x
import jakarta.servlet.Filter;
import jakarta.servlet.http.HttpSession;
```

Do not keep both `javax.servlet-api` and `jakarta.servlet-api` simultaneously as a quick fix. The two types are not binary compatible. Old dependencies can pull `javax.servlet` onto the classpath and cause errors at startup or deployment.

### 8.2. Boot 4 Raises the Baseline Further

Boot 4 requires Spring Framework 7 and Jakarta EE 11 with a Servlet 6.1 baseline. Beyond the `jakarta` package, verify compatibility of the servlet container, filters, security integration, testing libraries, and customizers.

### 8.3. Finding Dependencies Still Using `javax`

After upgrading, audit:

- `javax.servlet.*` imports in source code.
- `javax.servlet:javax.servlet-api` dependencies.
- Custom filters and listeners.
- Third-party libraries integrating with Servlet.
- Test fixtures and mock requests/responses.

Do not blindly replace every `javax.*` with `jakarta.*`: some Java SE packages such as `javax.crypto`, `javax.net`, or `javax.sql` do not belong to Jakarta EE and must not be changed.

## 9. Phased Upgrade Procedure

### 9.1. Upgrading Boot 2.7 to Boot 3.x

Break the work into small steps:

1. Upgrade the application to the latest patch release of Boot 2.7 before starting.
2. Confirm Spring Session modules are managed by the Boot BOM, with no unintended version overrides.
3. Upgrade Boot to 3.x and Java to at least 17.
4. Migrate Servlet dependencies from `javax` to `jakarta`.
5. Change the Redis connection prefix from `spring.redis` to `spring.data.redis`.
6. Keep the Spring Session Redis prefix per the Boot 3 line, typically `spring.session.redis`.
7. Audit Spring Security 6 and any custom filters or session strategies.
8. Verify JDBC schema, Redis serialization, and cookie/session IDs.
9. Run integration tests against real Redis/JDBC.

### 9.2. Upgrading Boot 3.x to Boot 4.x

1. Upgrade the application to the latest minor/patch of the Boot 3 line chosen as the starting point.
2. Read the Boot 4 migration guide and review the dependency management diff.
3. Confirm Java, Spring Framework 7, Jakarta EE 11, and the Servlet container meet the baseline.
4. Replace the direct Spring Session module with the Boot 4 session starter if choosing auto-configuration.
5. Change the Redis session prefix from `spring.session.redis` to `spring.session.data.redis`.
6. Keep the Redis connection prefix `spring.data.redis`.
7. Check `spring.session.jdbc.*` and `spring.session.timeout` against the new metadata.
8. Remove manual session configuration annotations if switching to starter auto-configuration; or keep the direct module and manage annotations consistently.
9. Check serializers, schemas, session cookies, and the ability to read old sessions during rollout.
10. Run startup, integration, security, timeout, logout, and multi-instance tests.

### 9.3. Do Not Upgrade Multiple Majors at Once Without Checkpoints

If you upgrade Boot, Spring Session, Spring Security, Redis major version, database driver, and serializer in a single change, pinpointing the cause when an error occurs becomes very difficult. Split changes into independently buildable and testable milestones, save dependency trees before and after, and preserve rollback capability.

## 10. Using Properties Migrator Properly

### 10.1. Purpose

Spring Boot provides `spring-boot-properties-migrator` to detect renamed or removed properties. The migrator can print warnings and temporarily map some properties at runtime to assist migration.

Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-properties-migrator</artifactId>
    <scope>runtime</scope>
</dependency>
```

Gradle:

```kotlin
runtimeOnly("org.springframework.boot:spring-boot-properties-migrator")
```

### 10.2. Do Not Keep the Migrator Long-Term

The migrator is a transitional tool, not a long-term configuration compatibility layer. Once properties have been updated, remove the migrator dependency and re-run the entire test suite. Leaving it in place allows misconfigured properties to keep working temporarily and go unnoticed when deploying to other environments.

### 10.3. The Migrator Does Not Replace Dependency Migration

Properties Migrator does not automatically fix:

- Wrong dependency artifacts.
- Incompatible Spring Session/Spring Framework versions.
- Remaining `javax` imports.
- Unmigrated JDBC schemas.
- Redis serializers unable to read old sessions.
- Custom `@Configuration` creating duplicate repositories.

Treat migrator logs as a checklist of items to fix, not confirmation that the application upgrade is complete.

## 11. Configuration Examples Across Three Boot Lines

### 11.1. Boot 2.7 with Redis

```yaml
spring:
  session:
    store-type: redis
    timeout: 30m
    redis:
      namespace: "portal:session"
      flush-mode: on-save
  redis:
    host: redis.internal
    port: 6379
```

### 11.2. Boot 3.5 with Redis

```yaml
spring:
  session:
    timeout: 30m
    redis:
      namespace: "portal:session"
      flush-mode: on-save
  data:
    redis:
      host: redis.internal
      port: 6379
```

In Boot 3.x, verify how the store is selected if multiple repository modules are on the classpath. Boot 3.5 documentation describes auto-configuration selection by precedence order; avoid adding unused modules.

### 11.3. Boot 4.2 with Redis Starter

Dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-session-data-redis</artifactId>
</dependency>
```

Configuration:

```yaml
spring:
  session:
    timeout: 30m
    data:
      redis:
        namespace: "portal:session"
        flush-mode: on-save
  data:
    redis:
      host: redis.internal
      port: 6379
```

These examples illustrate the prefix differences. For each minor release, check property metadata and select `flush-mode`, `save-mode`, and repository type as needed. Do not copy a Boot 2 configuration into Boot 4 and change only a single prefix.

## 12. What to Check When Migrating JDBC

### 12.1. Dependencies

Boot 2.x/3.x typically use `spring-session-jdbc` directly alongside `spring-boot-starter-jdbc` or JPA. Boot 4 provides `spring-boot-starter-session-jdbc`.

### 12.2. Schema and Migration

Check the `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` schemas, indexes, timestamp column types, session ID length, and DDL/DML permissions. Do not let automatic schema initialization overwrite production data. For production, use Flyway/Liquibase or reviewed migrations.

### 12.3. JDBC Properties

Properties such as:

```yaml
spring:
  session:
    jdbc:
      table-name: SPRING_SESSION
      initialize-schema: never
      cleanup-cron: "0 * * * * *"
```

remain under `spring.session.jdbc` in current Boot lines. The `initialize-schema` value should match the environment and version; for example, `never` is suitable when the schema is managed by a separate migration tool. Check target Boot metadata before using.

### 12.4. Verifying Transactions and Connection Pools

After upgrading, measure query latency, the cleanup job, connection pools, and transactions. Driver/database versions may change with the Boot BOM; do not blame Spring Session if the underlying driver dependency or SQL dialect changed.

## 13. Inspecting the Dependency Graph

### 13.1. Maven

Inspect the dependency tree before and after upgrading:

```bash
mvn dependency:tree -Dincludes=org.springframework.session,org.springframework.data,org.springframework.boot,javax.servlet,jakarta.servlet
```

Inspect the effective POM:

```bash
mvn help:effective-pom
```

Look for:

- Multiple versions of `spring-session-core` or `spring-session-data-redis`.
- Spring Data Redis not matching the Boot BOM line.
- `javax.servlet-api` still appearing in Boot 3/4.
- Both the new session starter and the old module pinned to different versions.
- Duplicate or conflicting Redis client dependencies between Lettuce/Jedis.

### 13.2. Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-session-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-session-data-redis --configuration runtimeClasspath
```

Inspect the final resolved version, not just directly declared dependencies. Version conflict resolution can select an unintended version due to plugins, platforms, or transitive dependencies.

### 13.3. Checking Boot-Managed Dependencies

If the project imports multiple BOMs, platform order can affect resolved versions. The Spring Cloud release train must also be compatible with the Boot line. Do not import a separate Spring Session BOM or Spring Data BOM if the Boot BOM already manages them and there is no explicit override decision.

## 14. Testing After Changing Dependencies and Properties

### 14.1. Startup and Auto-Configuration Checks

Start the application context in the appropriate profile and verify that the repository/filter is created. When needed, enable the condition evaluation report (`--debug`) to see which auto-configurations matched or backed off. Do not rely solely on the absence of startup exceptions to conclude the right store was selected.

### 14.2. Session Lifecycle Testing

With a dedicated test Redis or JDBC store:

1. Create a session over HTTP.
2. Capture the `SESSION` cookie.
3. Send a subsequent request with that cookie and verify attributes are restored.
4. Update an attribute and verify the change is persisted.
5. Logout/invalidate and verify the old session is no longer loaded.
6. Wait for the idle timeout and verify the session expires.

### 14.3. Multi-Instance Testing

Run two nodes sharing the same repository/namespace/schema. Create a session on node A and send the cookie to node B. Verify B can read the session. This detects namespace, serializer, or repository mismatches across nodes after rollout.

### 14.4. Cookie and Security Testing

Verify that cookie name, domain, path, `Secure`, `HttpOnly`, and `SameSite` do not change unintentionally. Test the Spring Security session fixation strategy, concurrent session control, logout handler, and CSRF. Upgrading Boot may bring a new Spring Security major version, so session tests should not stop at the repository layer.

### 14.5. Backward Data Compatibility Testing

During a rolling deployment, new-version nodes may need to read sessions written by old nodes and vice versa. Check serializers, class names, DTO/attribute versions, and `SecurityContext`. If compatibility cannot be guaranteed, plan for forced re-login or controlled session migration.

## 15. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Boot 3 fails to connect to Redis | Still using `spring.redis.*` | Move Redis connection config to `spring.data.redis.*` |
| Boot 4 uses default namespace instead of old namespace | Still using `spring.session.redis.namespace` | Change to `spring.session.data.redis.namespace` |
| Boot 4 does not auto-configure session | Old dependency instead of starter or auto-config excluded | Use the appropriate session starter or configure module/annotations manually |
| JDBC selected when Redis was intended | Multiple store modules on classpath or unclear starter | Remove unused dependencies and verify auto-configuration selection |
| Two `SessionRepositoryFilter` or duplicate session beans | Mixing starter with `@Enable*HttpSession`/manual config | Pick one configuration mechanism and check back-off |
| `ClassNotFoundException: javax.servlet...` | Legacy Servlet dependency still present in Boot 3/4 | Update library to a Jakarta-compatible version and remove old APIs |
| `NoSuchMethodError` in Spring Session/Data | Manually pinning versions mismatched with Boot BOM | Remove override or choose a compatible version matrix |
| Sessions lost after deploy | Mismatched namespace/cookie/serializer across nodes | Synchronize configuration or plan migration/reauthentication |
| Properties migrator warns about old properties | Configuration not fully migrated | Update YAML files, env vars, Helm/CI, then remove migrator |
| Tests pass but production uses different Redis | Profile/env var overrides host/namespace | Check effective configuration in the deployment environment |
| Redis client conflict | Mixing Lettuce/Jedis or multiple versions | Check dependency tree and keep only the intended client |
| JDBC schema errors after upgrade | Incompatible driver/schema/index | Run reviewed migrations and integration tests against target DB |

## 16. Upgrade Checklist

- [ ] Record current Boot, Spring Framework, Spring Session, Spring Security, and Spring Data versions.
- [ ] Confirm Boot BOM manages dependencies; remove unnecessary version overrides.
- [ ] Choose the right dependency module/starter for Redis or JDBC per the Boot line.
- [ ] Verify the Redis client starter and `RedisConnectionFactory` are properly present.
- [ ] Rename `spring.redis.*` to `spring.data.redis.*` when moving from Boot 2 to Boot 3+.
- [ ] Rename `spring.session.redis.*` to `spring.session.data.redis.*` when moving from Boot 3 to Boot 4.
- [ ] Keep `spring.session.jdbc.*` and `spring.session.timeout` aligned with version metadata.
- [ ] Update environment variables, Helm, Kubernetes, Docker Compose, and CI pipelines.
- [ ] Migrate `javax.servlet` to `jakarta.servlet` when upgrading to Boot 3+.
- [ ] Verify Jakarta EE/Servlet baseline and container when upgrading to Boot 4.
- [ ] Avoid combining starter auto-config with overlapping manual annotations/repositories.
- [ ] Inspect the actual repository, filter, namespace, schema, and cookies.
- [ ] Run Redis/JDBC, security, timeout, logout, and multi-node integration tests.
- [ ] Test session serialization and rolling deployment compatibility.
- [ ] Use Properties Migrator temporarily if needed, then remove it.

When upgrading Spring Session across Boot generations, treat dependencies, starters, and properties as three parts of a single controlled change. Boot 2 uses `spring.redis.*` and `spring.session.redis.*`; Boot 3 moves Redis connection properties to `spring.data.redis.*` while Spring Session Redis stays on `spring.session.redis.*`; Boot 4 moves Spring Session Redis further to `spring.session.data.redis.*` and provides dedicated session starters. After each step, verify the dependency graph, auto-configuration, actual repository, and ability to read sessions back over HTTP against shared Redis/JDBC.

## References

- [Spring Boot 2.7 — Spring Session Guide](https://docs.spring.io/spring-session/docs/2.7/guides/boot-redis.html)
- [Spring Boot 3.0 Migration Guide — Redis Properties](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.0-Migration-Guide)
- [Spring Boot 3.5 — Spring Session](https://docs.spring.io/spring-boot/3.5/reference/web/spring-session.html)
- [Spring Boot 4.0 Migration Guide — Spring Session Properties](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide)
- [Spring Boot 4.2 — Spring Session Starters](https://docs.spring.io/spring-boot/reference/web/spring-session.html)
- [Spring Session 3.5 — Redis Configuration](https://docs.spring.io/spring-session/reference/3.5/configuration/redis.html)
- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
