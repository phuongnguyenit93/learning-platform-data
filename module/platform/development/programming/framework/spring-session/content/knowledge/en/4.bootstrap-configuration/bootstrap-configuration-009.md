# `SessionRepositoryCustomizer` and Customizing Pre-Configured Repositories

In a Spring Session application, the repository is usually created by Spring Session configuration or Spring Boot auto-configuration. That repository already knows how to connect to Redis or JDBC, manage session data, and participate in the HTTP request lifecycle. When you need to adjust specific repository behaviors while keeping the existing implementation, you can use `SessionRepositoryCustomizer`.

`SessionRepositoryCustomizer` is a Spring Session configuration hook. It receives the configured `SessionRepository` instance and lets you adjust its properties before repository initialization completes. For instance, an application can change the JDBC table name, customize SQL statements for a specific database management system, alter how Redis session data is mapped, or tune the data write policy.

Importantly, a customizer acts on a specific repository that has already been configured. It does not create the data store itself, does not replace the repository with a different type, and does not execute on every HTTP request. Understanding this lifecycle prevents duplicate configurations or modifying the wrong layer when operating Spring Session across multiple instances.

## 1. Role of `SessionRepositoryCustomizer`

### 1.1. Contract and Package

The interface resides in the package:

```java
org.springframework.session.config.SessionRepositoryCustomizer
```

It is a functional interface with a generic parameter representing the repository type to customize. Condensed contract:

```java
@FunctionalInterface
public interface SessionRepositoryCustomizer<T extends SessionRepository> {

    void customize(T sessionRepository);

}
```

This interface has been available since Spring Session 2.2.0. Because it has only one method, `customize`, you can implement it via a dedicated class or use a lambda when declaring the bean.

The generic parameter matters. For example, `SessionRepositoryCustomizer<JdbcIndexedSessionRepository>` explicitly targets the JDBC repository; `SessionRepositoryCustomizer<RedisIndexedSessionRepository>` targets the indexed Redis repository. Spring Session matches customizers against the repository type created by the configuration.

### 1.2. At Which Stage Is the Hook Invoked?

The configuration flow can be visualized as follows:

```mermaid
flowchart TD
    A[Start ApplicationContext] --> B[Read config and select repository type]
    B --> C[Create Redis or JDBC repository]
    C --> D[Find matching SessionRepositoryCustomizer]
    D --> E[Invoke customize(repository)]
    E --> F[Complete repository initialization]
    F --> G[SessionRepositoryFilter serves HTTP requests]
```

The customizer is designed to adjust the repository before initialization finishes. Therefore, it is the right place for options applied once at application startup. It is not a request interceptor and should not contain per-user business logic.

For example, if the JDBC repository is configured to use `JdbcIndexedSessionRepository`, the customizer can call `setTableName(...)` on that exact instance. Spring Session configuration remains responsible for creating the repository, binding it to `SessionRepositoryFilter`, and managing the bean lifecycle.

### 1.3. When Should You Use It?

Consider `SessionRepositoryCustomizer` when:

- The default configuration has already selected the right repository type, but you need to modify a property exposed via a repository setter.
- You need to adjust JDBC SQL statements for syntax or behavior specific to a database management system.
- You need to customize how the Redis repository maps raw Redis data into a session object.
- You need to configure `FlushMode`, `SaveMode`, default timeout, or namespace directly on the repository.
- You want to retain the built-in repository creation mechanism and isolate custom tweaks inside a small, testable bean.

If you only need to set a value already exposed via a configuration property or annotation attribute, prefer standard configuration. Customizers are useful when programmatic configuration is needed or when an option is not conveniently expressed as a property.

## 2. Distinguish Configuration Layers

Spring Session provides multiple extension points. Choosing the right extension point keeps configuration clear and prevents one bean from taking on too many responsibilities.

| Need | Typically Appropriate Mechanism |
|---|---|
| Set session timeout in application config | `spring.session.timeout`, a `SessionTimeout` bean in supported Spring Boot versions, or the corresponding annotation's timeout attribute |
| Rename JDBC tables | `tableName` on `@EnableJdbcHttpSession` or `SessionRepositoryCustomizer<JdbcIndexedSessionRepository>` |
| Customize JDBC SQL queries | `set*Query` setters on `JdbcIndexedSessionRepository`, typically called from a customizer |
| Change Redis namespace | Spring Boot property, annotation `redisNamespace` attribute, or appropriate repository setter |
| Change Redis serializer | A `RedisSerializer<Object>` bean named `springSessionDefaultRedisSerializer` per Spring Session convention |
| Customize cookies or session ID resolution | `CookieSerializer` or `HttpSessionIdResolver` |
| Replace storage mechanism and repository implementation entirely | Configure or implement a custom `SessionRepository` as required |
| Customize WebFlux repository | Corresponding `ReactiveSessionRepositoryCustomizer`, not the Servlet customizer |

`SessionRepositoryCustomizer` acts on the repository. It is not a universal tool for configuring every Spring Session component. For example, changing the cookie serializer belongs to the cookie-handling layer; changing Redis attribute serialization belongs to the serializer; choosing Redis vs. JDBC is decided at the repository configuration step.

## 3. Customizing the JDBC Repository

### 3.1. Renaming Tables with a Customizer

Spring Session JDBC uses `JdbcIndexedSessionRepository`. By default, session data is stored in the `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` tables. If the system requires a custom prefix or different naming convention, you can use the `tableName` attribute of `@EnableJdbcHttpSession`.

Example using a customizer:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.config.SessionRepositoryCustomizer;
import org.springframework.session.jdbc.JdbcIndexedSessionRepository;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession
public class JdbcSessionConfiguration {

    @Bean
    SessionRepositoryCustomizer<JdbcIndexedSessionRepository> jdbcSessionRepositoryCustomizer() {
        return repository -> repository.setTableName("APP_HTTP_SESSION");
    }

}
```

When the repository is created, the customizer sets the primary table name to `APP_HTTP_SESSION`. The corresponding attributes table follows the `_ATTRIBUTES` suffix convention, so the schema must include `APP_HTTP_SESSION_ATTRIBUTES` with matching keys and column types.

If you only need to rename the table, the following direct declaration is usually more concise:

```java
@Configuration
@EnableJdbcHttpSession(tableName = "APP_HTTP_SESSION")
public class JdbcSessionConfiguration {
}
```

The two approaches illustrate two different configuration points. Do not declare both setting the same value. Choose the annotation when the option is directly supported; choose a customizer when additional logic is needed or when combining multiple repository setters.

### 3.2. Customizing SQL Queries per Database Vendor

A practical reason to use a customizer is tailoring SQL statements. Database management systems vary in syntax for upserts, unique-key conflict handling, or type casting. `JdbcIndexedSessionRepository` provides `set*Query` setters for the SQL statements used by the repository.

The following example demonstrates registering a customizer for a PostgreSQL configuration. The `ON CONFLICT` clause is PostgreSQL-specific syntax; do not copy it verbatim to MySQL, SQL Server, Oracle, or DB2.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.config.SessionRepositoryCustomizer;
import org.springframework.session.jdbc.JdbcIndexedSessionRepository;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession
public class JdbcSessionConfiguration {

    private static final String CREATE_ATTRIBUTE_QUERY = """
        INSERT INTO %TABLE_NAME%_ATTRIBUTES
            (SESSION_PRIMARY_ID, ATTRIBUTE_NAME, ATTRIBUTE_BYTES)
        VALUES (?, ?, ?)
        ON CONFLICT (SESSION_PRIMARY_ID, ATTRIBUTE_NAME) DO NOTHING
        """;

    @Bean
    SessionRepositoryCustomizer<JdbcIndexedSessionRepository> jdbcQueryCustomizer() {
        return repository -> repository.setCreateSessionAttributeQuery(CREATE_ATTRIBUTE_QUERY);
    }

}
```

The `%TABLE_NAME%` placeholder is replaced by Spring Session with the table name configured on the repository. The query must preserve the exact parameter order, column names, and semantics expected by the repository. A syntactically valid SQL statement with incorrect semantics can cause lost attribute updates or errors under concurrent requests.

When customizing multiple queries, review the entire related group of operations such as creating attributes, updating attributes, deleting attributes, and updating the session. Override only the necessary statements, leave the rest at defaults, and test concurrency scenarios. Spring Session JDBC also ships vendor-specific customizers that apply optimized queries for common RDBMS engines; check your library version before rewriting built-in queries yourself.

### 3.3. JDBC Concerns That Should Not Go into a Customizer

Not every JDBC customization belongs in `SessionRepositoryCustomizer`:

- Selecting the `DataSource` for sessions may require the `@SpringSessionDataSource` qualifier when the application defines multiple `DataSource` beans.
- Customizing attribute conversion/serialization may require a `ConversionService` bean named `springSessionConversionService`.
- Handling BLOBs may require a `LobHandler` bean named `springSessionLobHandler`.
- Creating tables and indexes requires the SQL schema matching your database vendor.

A customizer can invoke public setters on the repository, but does not replace those dedicated configuration mechanisms.

## 4. Customizing the Redis Repository

### 4.1. Choose the Right Repository Type

Spring Session Redis offers different implementations. `RedisSessionRepository` is the baseline choice; `RedisIndexedSessionRepository` adds indexing and querying sessions by fields such as principal. The chosen repository type determines the generic type of the customizer.

Example:

| Repository Configuration | Corresponding Customizer Type |
|---|---|
| `@EnableRedisHttpSession` | `SessionRepositoryCustomizer<RedisSessionRepository>` |
| `@EnableRedisIndexedHttpSession` | `SessionRepositoryCustomizer<RedisIndexedSessionRepository>` |

If the configuration creates `RedisSessionRepository` while the bean is declared for `RedisIndexedSessionRepository`, the customizer does not match the target type and will not be applied as expected. Identify the actual repository type before writing the generic type.

### 4.2. Tuning Timeout, Flush Mode, and Save Mode

Example using the indexed repository:

```java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.config.SessionRepositoryCustomizer;
import org.springframework.session.data.redis.RedisIndexedSessionRepository;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisIndexedHttpSession;

@Configuration
@EnableRedisIndexedHttpSession
public class RedisSessionConfiguration {

    @Bean
    SessionRepositoryCustomizer<RedisIndexedSessionRepository> redisSessionRepositoryCustomizer() {
        return repository -> {
            repository.setDefaultMaxInactiveInterval(Duration.ofMinutes(25));
            repository.setRedisKeyNamespace("portal:session");
            repository.setFlushMode(FlushMode.ON_SAVE);
            repository.setSaveMode(SaveMode.ON_SET_ATTRIBUTE);
        };
    }

}
```

This example sets a default 25-minute timeout for new sessions, isolates Redis keys under the `portal:session` namespace, flushes changes only when the repository saves the session, and saves only attributes that were set or modified.

`FlushMode` and `SaveMode` govern two separate aspects:

| Mode | Values | Meaning |
|---|---|---|
| `FlushMode` | `ON_SAVE`, `IMMEDIATE` | Determines when changes are written to the store. `ON_SAVE` writes when `save` is called; `IMMEDIATE` writes as soon as possible. |
| `SaveMode` | `ON_SET_ATTRIBUTE`, `ON_GET_ATTRIBUTE`, `ALWAYS` | Determines which attributes are saved. `ON_SET_ATTRIBUTE` saves modified attributes; `ON_GET_ATTRIBUTE` also includes read attributes; `ALWAYS` saves all attributes. |

In environments with multiple concurrent requests on the same session, `ON_SET_ATTRIBUTE` generally reduces the risk of one request overwriting attributes it did not modify. `ALWAYS` rewrites all attributes and increases the chance of overwriting another request's changes. However, `SaveMode` does not turn session updates into business transactions; critical data still requires proper synchronization design.

`IMMEDIATE` can write changes to Redis right as operations occur, but can also increase Redis round trips and expose intermediate state earlier. `ON_SAVE` batches writes to the repository's save point, which typically aligns well with the HTTP session lifecycle. Choose modes based on latency, write volume, update visibility, and concurrent load requirements.

### 4.3. Replacing the Mapper That Reads Redis Data

An advanced case is customizing how Redis data is converted into a session object. The Redis repository reads data from Redis as a map and then uses a mapper to construct a `MapSession`. If data is incomplete or incompatible, the default mapper may throw an exception.

Spring Session documentation illustrates using a customizer to set a custom `RedisSessionMapper`. The mapper can delegate to the default mapper; if corrupted session data is detected for a known scenario, the application can delete the unusable record and return no session. This is a targeted data-error handling strategy, not a reason to swallow every exception when reading Redis.

Complete example for the basic Redis repository:

```java
import java.util.Map;
import java.util.function.BiFunction;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.MapSession;
import org.springframework.session.config.SessionRepositoryCustomizer;
import org.springframework.session.data.redis.RedisSessionMapper;
import org.springframework.session.data.redis.RedisSessionRepository;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession
public class RedisSessionConfiguration {

    @Bean
    SessionRepositoryCustomizer<RedisSessionRepository> redisMapperCustomizer() {
        return repository -> repository.setRedisSessionMapper(new SafeRedisSessionMapper(repository));
    }

    static class SafeRedisSessionMapper implements BiFunction<String, Map<String, Object>, MapSession> {

        private final RedisSessionMapper delegate = new RedisSessionMapper();
        private final RedisSessionRepository repository;

        SafeRedisSessionMapper(RedisSessionRepository repository) {
            this.repository = repository;
        }

        @Override
        public MapSession apply(String sessionId, Map<String, Object> attributes) {
            try {
                return this.delegate.apply(sessionId, attributes);
            }
            catch (IllegalStateException ex) {
                this.repository.deleteById(sessionId);
                return null;
            }
        }
    }
}
```

The mapper delegates reading data to the default `RedisSessionMapper`. If the default mapper throws `IllegalStateException` because session data is missing a required field such as `creationTime`, the custom mapper deletes that session and returns `null`. This is a sample policy for known corrupt session data; if deleting sessions on deserialization errors, record metrics and log safely to investigate root causes. Do not catch all exceptions and return `null`, as Redis connection errors or infrastructure failures do not mean the session simply does not exist. With `RedisIndexedSessionRepository`, deletion must be designed differently to avoid re-invoking the mapper during `deleteById`.

## 5. Combining Customizers with Spring Boot

Spring Boot provides auto-configuration for Spring Session when the application adds the appropriate starter, such as the session data Redis or session JDBC starter. In Servlet applications, Boot can configure the repository and filter without manually declaring `@Enable*HttpSession`.

When deeper repository intervention is needed, you can use the extension point provided by the active Spring Session configuration. Before adding a customizer, verify:

1. Which starters and dependencies are present.
2. Whether the actual selected repository is `RedisSessionRepository`, `RedisIndexedSessionRepository`, or `JdbcIndexedSessionRepository`.
3. Whether the running Spring Boot and Spring Session versions support the setters invoked inside the customizer.
4. Whether auto-configuration is still active or has given way to manual configuration.

If you declare `@EnableJdbcHttpSession`, `@EnableRedisHttpSession`, or a corresponding annotation, manual Spring Session configuration causes Spring Boot auto-configuration to back off. Avoid mixing multiple repository activation mechanisms without clearly understanding which beans are created. With Boot, prefer starters and properties for standard settings; use a customizer when you genuinely need to tweak the created repository object.

Some newer Spring Boot configurations provide a `SessionTimeout` bean to configure timeout programmatically. If you only need to set the timeout, consider the mechanism recommended by your exact Boot version's documentation before calling setters directly via a customizer.

## 6. Conditions for a Customizer to Be Applied

### 6.1. Declare the Customizer as a Bean

The customizer must be Spring-managed in the `ApplicationContext`, typically via `@Bean` inside a `@Configuration` class or a component-scanned class. Instantiating a customizer object with `new` inside a service does not allow Spring Session configuration to discover it automatically.

### 6.2. The Generic Type Must Match the Actual Repository

The generic type identifies the target repository class. For example, if using JDBC, use `JdbcIndexedSessionRepository`; if using indexed Redis, use `RedisIndexedSessionRepository`. Do not use a raw type just to avoid specifying the type parameter, as that makes configuration harder to verify and may prevent the repository configuration from picking it up as intended.

### 6.3. A Corresponding Repository Configuration Must Exist

A customizer does not activate Spring Session by itself. You need the appropriate starter/auto-configuration or `@Enable*HttpSession` configuration creating the repository. Without a target repository, the `customize` method has no object to act upon.

### 6.4. Do Not Mutate the Repository After Requests Start

The customizer runs during the configuration phase. Do not store the repository in a static field and mutate it arbitrarily inside controllers. Runtime mutations can cause inconsistencies across requests, race conditions, or configuration drift between instances.

### 6.5. Avoid Unnecessary Side Effects

A customizer should perform clear configuration assignments. Do not use this callback to run migrations, create schemas, send notifications, call external services, or execute repeatable tasks with side effects. Schemas, connections, secrets, and infrastructure should be managed by dedicated configuration and deployment mechanisms.

## 7. Testing Customizers

A customizer can compile cleanly yet fail to apply because the generic type does not match or the repository configuration differs from expectations. Therefore, tests should verify both the callback and the real repository inside the context.

### 7.1. Inspecting the Bean in `ApplicationContext`

For JDBC, you can write a context test to retrieve the repository and verify the table name after context startup:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.session.jdbc.JdbcIndexedSessionRepository;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class JdbcSessionRepositoryConfigurationTest {

    @Autowired
    JdbcIndexedSessionRepository repository;

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Test
    void persistsSessionToConfiguredTable() {
        var session = repository.createSession();
        repository.save(session);

        Integer rowCount = jdbcTemplate.queryForObject(
            "SELECT COUNT(*) FROM APP_HTTP_SESSION", Integer.class);

        assertThat(rowCount).isEqualTo(1);
    }
}
```

The example assumes the test context created the schema containing `APP_HTTP_SESSION` and `APP_HTTP_SESSION_ATTRIBUTES`, and only one session exists in the table when the assertion runs. Some repository properties do not expose public getters. In those cases, test behavior through the repository or JDBC integration tests rather than using reflection to read internal fields.

### 7.2. Integration Testing Against the Data Store

For JDBC, verify that the schema is valid, both the session table and attributes table use the expected names, custom SQL works on the real database dialect, and two concurrent requests do not trigger duplicate-key errors or unexpected lost updates.

For Redis, verify that the namespace produces the expected key prefix, new sessions receive the expected timeout, the serializer can read attributes back, the mapper handles corrupt data per policy, and the repository exhibits the configured flush/save behavior.

### 7.3. Testing Startup and Multiple Instances

In a multi-instance environment, every instance must use the same repository type and compatible configuration. Test creating a session on instance A and reading it on instance B, updating attributes from two nearly concurrent requests, expiration, logout, and temporary data store unavailability. If one instance applies a customizer while another does not, session data may be interpreted differently or one instance may fail to read data written by another.

## 8. Common Configuration Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| Customizer does not run | Not declared as a bean in the context or no repository configured | Check component scan, `@Enable*HttpSession` config, or starter auto-configuration |
| Customizer does not affect active repository | Generic type targets a different repository class | Check the actual repository type and fix the generic type to match |
| JDBC reports missing table | Changed `tableName` without matching primary and `_ATTRIBUTES` tables in schema | Update schema and indexes for the exact database vendor |
| SQL error at runtime | Custom query uses wrong dialect syntax or wrong placeholder/parameter order | Use DB-compatible SQL, keep `%TABLE_NAME%`, and test against a real DB |
| Redis session read errors after changing serializer/mapper | Legacy data written in a different format or mapper assumes the wrong structure | Plan data compatibility, test upgrades, and handle only known error cases |
| Configuration behaves unexpectedly | Property, annotation, and customizer modify the same property | Choose one authoritative configuration source and verify effective values at startup |
| One instance works, another fails | Instances differ in version, generic target, namespace, serializer, or SQL | Synchronize configuration and test rolling deployments |

Do not work around issues by catching all exceptions and ignoring them. Repository read failures may indicate Redis/JDBC unavailability; in authentication flows, mishandling errors can lead the application to make decisions based on untrusted session state.

## 9. Project Adoption Workflow

When you need to customize a Spring Session-created repository, follow this sequence:

1. Identify the exact requirement: renaming tables, replacing SQL, tuning TTL, flush/save mode, or mapper.
2. Identify the actual repository type and the running Spring Boot/Spring Session versions.
3. Check whether a property or annotation already supports that option.
4. If the repository object itself needs customization, declare a `SessionRepositoryCustomizer` bean with the exact generic type.
5. Call only public setters and keep changes minimal in scope.
6. Write an `ApplicationContext` test to ensure the customizer is applied.
7. Run integration tests against Redis/JDBC covering TTL, concurrent updates, legacy session data, and store failures.
8. Ensure all instances deploy the exact same configuration before release.

`SessionRepositoryCustomizer` lets you fine-tune pre-configured repositories at configuration time. Using the hook properly preserves the benefits of Spring Session's managed Redis/JDBC implementations while letting the application adapt to custom schemas, queries, and persistence policies. When the requirement is to replace the entire storage mechanism, design a custom repository; when only standard settings need adjustment, use the corresponding property or annotation.

## References

- [Spring Session API — SessionRepositoryCustomizer](https://docs.spring.io/spring-session/docs/current/api/org/springframework/session/config/SessionRepositoryCustomizer.html)
- [Spring Session JDBC — customizing table names and SQL queries](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Session Redis — customizing repository and session mapper](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Boot — Spring Session auto-configuration](https://docs.spring.io/spring-boot/reference/web/spring-session.html)
