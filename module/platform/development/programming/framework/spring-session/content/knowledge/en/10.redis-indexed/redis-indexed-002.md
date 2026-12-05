# @EnableRedisIndexedHttpSession and Choosing a Repository by Version

Spring Session can store `HttpSession` in Redis so multiple Spring instances can look up the same session. Redis has two repository approaches to distinguish: a basic repository optimized for session ID operations and an indexed repository that supports looking up sessions by principal. Starting in Spring Session 3.5, these two choices are explicitly reflected through `@EnableRedisHttpSession` and `@EnableRedisIndexedHttpSession`. Choosing the wrong annotation or Boot configuration for your version can break user-based session lookups even when the application starts up and signs in normally.

This lesson explains the differences between the indexed and non-indexed Redis repositories, how to choose based on your Spring Session and Spring Boot versions, how to configure them explicitly, and how to verify behavior after an upgrade.

## 1. Why Are There Two Types of Redis Session Repositories?

Spring Session decouples the `HttpSession` API from where data is stored. In a Servlet application, `SessionRepositoryFilter` reads the session ID from the request, looks up the session in the repository, and writes changes back to the backing store. With Redis, the repository uses `RedisConnectionFactory` to interact with Redis.

An application may only need basic operations:

- Look up a session by the ID sent by the client.
- Create a new session.
- Save attribute changes.
- Delete a session on logout or invalidation.
- Enforce an inactivity timeout.

These requirements do not necessarily need a per-user index. However, some business workflows need to find all active sessions belonging to a principal, such as:

- Displaying a list of signed-in devices.
- Limiting the number of concurrent sign-in sessions.
- Signing a user out from all devices.
- Revoking all sessions of an account during a security incident.
- Integrating Spring Security with `SpringSessionBackedSessionRegistry` to manage concurrent sessions.

The indexed repository maintains additional data to support these queries. That overhead should be weighed against traffic volume and business requirements.

## 2. The Two Repositories and Their Functional Differences

Spring Session Redis provides two main implementations:

| Repository | Primary Capability | When to Consider |
|---|---|---|
| `RedisSessionRepository` | Stores and looks up sessions by session ID; does not maintain a principal index | Applications that only need to resume sessions by ID and do not need user-based session lookups |
| `RedisIndexedSessionRepository` | Stores sessions and maintains indexes, including lookups by principal | Applications that need to list or revoke sessions by account, or integrate concurrent session management |

Both can share Redis across multiple instances. The difference is not about which repository is more "cluster-ready"; the main difference is indexing capability and the supporting mechanisms that come with it.

`RedisSessionRepository` generally has a simpler structure and lower index maintenance cost. `RedisIndexedSessionRepository` must update auxiliary keys and indexes whenever a session is created, its principal changes, or it is deleted. That increases Redis operations and storage footprint, but in return supports queries by principal.

Do not choose the indexed repository merely because the application runs multiple instances. If every request already carries a session ID and only needs to look up that exact session, the basic repository can handle it. Choose the indexed repository when there is an actual requirement for user-based lookup or features depending on the indexed interface.

## 3. Important Change Starting in Spring Session 3.5

Annotation names carry different meanings depending on the version. This is the first point to check when upgrading.

| Spring Session Version | Annotation | Configured Repository |
|---|---|---|
| Before 3.5 | `@EnableRedisHttpSession` | `RedisIndexedSessionRepository` |
| 3.5 and later | `@EnableRedisHttpSession` | `RedisSessionRepository` (non-indexed) |
| 3.5 and later | `@EnableRedisIndexedHttpSession` | `RedisIndexedSessionRepository` |

Starting in Spring Session 3.5, `@EnableRedisIndexedHttpSession` is used to explicitly request the indexed repository, while `@EnableRedisHttpSession` selects the basic Redis repository. Therefore, existing applications using `@EnableRedisHttpSession` that rely on `findByPrincipalName` or principal-based session management must be reviewed when upgrading to 3.5.

If you upgrade the dependency while keeping the old annotation, the application may continue creating and reading sessions by ID without issue, while principal-based session lookup is no longer available. This is the kind of regression that easily slips past basic login tests.

The table above applies to Spring Session Redis annotations. Spring Boot auto-configuration can select the repository via its own property; distinguish explicit annotation configuration from Boot's automatic selection.

## 4. Using @EnableRedisIndexedHttpSession in Servlet Configuration

When the application needs the indexed repository and wants explicit configuration, you can use the new annotation:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisIndexedHttpSession;

@Configuration(proxyBeanMethods = false)
@EnableRedisIndexedHttpSession(
        maxInactiveIntervalInSeconds = 1800,
        redisNamespace = "shop:session"
)
public class RedisSessionConfiguration {
}
```

`maxInactiveIntervalInSeconds` sets the maximum inactivity interval of a session in seconds. For example, `1800` corresponds to 30 minutes. `redisNamespace` isolates this application's keys from other applications sharing the same Redis.

This configuration requires a valid `RedisConnectionFactory`. In Spring Boot, the factory bean is typically created from Redis configuration properties if the appropriate dependency and auto-configuration are present. For example:

```yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
      password: ${REDIS_PASSWORD:}
```

If the application creates `RedisConnectionFactory` itself, ensure pool settings, TLS, authentication, timeouts, and Redis topology match the environment. The annotation does not start a Redis server and does not replace connection configuration.

Annotation attributes may vary across versions. Check the Javadoc for the exact Spring Session version managed by your project, especially if the application also configures flush mode, save mode, cleanup cron, or serializers.

## 5. Using @EnableRedisHttpSession When Only the Basic Repository Is Needed

In Spring Session 3.5 and later, if the application only needs to store and look up sessions by ID, you can use:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration(proxyBeanMethods = false)
@EnableRedisHttpSession(
        maxInactiveIntervalInSeconds = 1800,
        redisNamespace = "shop:session"
)
public class RedisSessionConfiguration {
}
```

This configuration selects `RedisSessionRepository` in the Spring Session 3.5+ line. Do not use it when business logic requires a principal index unless a separate indexing mechanism is explicitly designed and tested.

In Spring Session versions prior to 3.5, `@EnableRedisHttpSession` configures `RedisIndexedSessionRepository`. You cannot apply conclusions from newer versions to legacy applications. Always verify the dependency version actually running before interpreting annotations.

Do not declare both `@EnableRedisHttpSession` and `@EnableRedisIndexedHttpSession` in the same `ApplicationContext`. Both configurations attempt to set up Redis session infrastructure, which can cause bean conflicts or ambiguous configuration.

## 6. Selecting the Repository via Spring Boot Auto-Configuration

If the application uses Spring Boot and you want Boot to configure sessions, you can select the repository type using the `spring.session.redis.repository-type` property in Boot versions that support it, such as Boot 3.5 and later:

```yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
  session:
    timeout: 30m
    redis:
      namespace: shop:session
      repository-type: indexed
```

Common values for the repository type are:

- `default`: basic, non-indexed Redis repository.
- `indexed`: `RedisIndexedSessionRepository`.

This property belongs to Spring Boot auto-configuration. Its exact name, valid values, and supported versions should be verified against the configuration metadata of your specific Boot version. Do not assume an older Boot `application.yml` understands newer properties.

When relying on auto-configuration, you usually do not add `@EnableRedisHttpSession` or `@EnableRedisIndexedHttpSession` to an application configuration class. Only add an annotation if you intentionally choose explicit configuration and understand which auto-configurations will back off.

Example Maven dependencies for Spring Session Redis:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-data-redis</artifactId>
    </dependency>
</dependencies>
```

Let Spring Boot dependency management control compatible versions of Spring Data Redis and Spring Session. Avoid upgrading `spring-session-data-redis` independently without verifying compatibility with your Spring Framework, Spring Data, and Boot versions.

## 7. When Does Business Logic Truly Need the Indexed Repository?

A clear indicator is when the application needs to look up sessions by principal. The `FindByIndexNameSessionRepository` interface provides querying by index name and index value. Spring Session defines the standard principal index name via `PRINCIPAL_NAME_INDEX_NAME`.

Conceptual example:

```java
@Autowired
FindByIndexNameSessionRepository<? extends Session> sessions;

public Map<String, ? extends Session> sessionsFor(String principalName) {
    return sessions.findByPrincipalName(principalName);
}
```

This snippet assumes the active repository actually implements `FindByIndexNameSessionRepository`. Not every `SessionRepository` supports this method.

For the principal index to hold data, the repository must be able to identify the session's principal. With Spring Security, Spring Session can integrate to determine the principal from the security context. In applications managing login themselves, principal information must be stored or supplied according to the index convention used by the repository.

Do not assume every session is automatically indexed just because the repository is indexed. Verify how the principal is recorded in the session and confirm `findByPrincipalName` returns expected results in integration tests.

Some applications do not need to list sessions directly but still want to limit concurrent sessions. In that case, Spring Security can integrate with `SpringSessionBackedSessionRegistry` if the repository implements the required interface. This feature should be tested end-to-end because principal indexing is a core part of finding active sessions.

## 8. Cost and Operations of the Indexed Repository

Indexing increases storage and update costs. When a session is created, modified, or deleted, the repository may need to update additional index keys and auxiliary structures. At high session volumes, account for:

- Number of Redis keys per session.
- Session size and principal attributes.
- Additional write operations when updating indexes.
- Cleanup cost when sessions expire or are deleted.
- Memory usage for expiration tracking and auxiliary index keys.
- Latency when looking up sessions by principal.

The Redis namespace should be isolated per application and environment, such as `shop:dev:session` and `shop:prod:session`. Instances in the same cluster must share the same namespace, while independent applications must not accidentally share one.

Do not store large objects or unnecessary business data in the session. The larger the session, the higher the Redis read/write cost and serialization/deserialization overhead. A principal index does not replace a business database or a dedicated device management system.

## 9. Redis Keyspace Notifications and Session Lifecycle

`RedisIndexedSessionRepository` uses Redis mechanisms to handle expiration metadata and publish session lifecycle events. Part of this behavior relies on Redis keyspace notifications, especially key expiration notifications.

Redis provides the `notify-keyspace-events` setting to enable the required event groups. In Spring Session Redis setups, the setting generally needs to support expiration events and the relevant key operation events; `Egx` is a commonly used configuration. Check the documentation for your exact Redis version and environment before changing this value, as it can affect other applications.

Some managed Redis services restrict the `CONFIG SET` command. In that case, enable keyspace notifications through your provider's configuration and configure Spring Session not to attempt modifying Redis configuration if your version provides that option.

Do not treat keyspace notifications as a durable queue. Subscribers can miss notifications during disconnections, and delivery can lag behind the actual TTL expiration moment. If business logic requires complete auditing or exactly-once side effects, use an outbox or durable message broker with idempotency.

With the basic repository, do not assume index or event capabilities behave the same way as in the indexed repository. Check the API and documentation of your running version before depending on event listeners.

## 10. Upgrading from Older Versions: What to Review

When upgrading Spring Session from pre-3.5 to 3.5 or later, determine which repository the application depends on before changing dependencies.

Review checklist:

1. Identify the actual Spring Boot and Spring Session versions at runtime.
2. Locate existing `@EnableRedisHttpSession` configuration or Redis session auto-configuration.
3. Search the codebase for calls to `findByPrincipalName`, `findByIndexNameAndIndexValue`, or usage of `SpringSessionBackedSessionRegistry`.
4. Determine whether the application needs session events or principal-based lookups.
5. If indexing is needed, use `@EnableRedisIndexedHttpSession` or set `repository-type: indexed` in supported Boot versions.
6. If only session ID lookup is needed, the basic repository may be appropriate.
7. Verify namespace, key layout, serializer, and data compatibility during rolling updates.
8. Run integration tests covering both pre-existing and newly created sessions before release.

Do not assume the two repositories can read and write all session data in the exact same format across every version. During multi-instance rolling updates, avoid having incompatible versions or repository types write to the same namespace simultaneously. You may need a forced re-login plan, namespace separation, or controlled migration depending on verified compatibility.

If the application no longer uses the principal index, you can switch to the basic repository to reduce overhead. Before doing so, locate all dependencies in the business layer and Spring Security, then test session management features thoroughly.

## 11. Common Configuration Mistakes

### Keeping the Old Annotation After Upgrading to Spring Session 3.5

The application still boots with `@EnableRedisHttpSession`, but the configured repository is now non-indexed under the new semantics. Features requiring a principal index may silently stop working. Inspect the actual bean type and switch to `@EnableRedisIndexedHttpSession` when needed.

### Using an Annotation That Does Not Exist in an Older Version

`@EnableRedisIndexedHttpSession` does not exist in Spring Session releases prior to its introduction. If compilation fails with class not found, check your dependencies and BOM before changing imports or creating a custom replacement annotation.

### Choosing Indexed but Having an Empty Principal Index

The indexed repository cannot look up sessions by principal if the corresponding principal cannot be determined. Verify whether the session stores a security context or principal attribute using a mechanism supported by the repository. Also verify that login actually creates a session and that the repository writes the index.

### Using a Boot Property in an Unsupported Version

A newer property may be ignored or fail to bind in an older Boot version. Check configuration metadata and binding logs; if necessary, use a configuration approach supported by that version.

### Enabling Both Auto-Configuration and Explicit Annotations Simultaneously

Both mechanisms may attempt to create repositories or filters. Choose one clear configuration path and verify that the `ApplicationContext` contains only one appropriate repository and one `SessionRepositoryFilter`.

### Instances Using Different Repository Types or Namespaces

One instance may write sessions using a format or namespace that another instance cannot read properly. Ensure configuration is deployed uniformly across the entire cluster before routing traffic.

## 12. Testing Repository Selection

A simple startup test is not enough to prove the right repository was selected. Verify both the bean type and functional behavior.

For applications requiring the indexed repository:

- Confirm the `ApplicationContext` contains `RedisIndexedSessionRepository` or a bean implementing `FindByIndexNameSessionRepository`.
- Create a session associated with a principal.
- Query `findByPrincipalName` and confirm the session is returned.
- Delete the session and confirm subsequent queries no longer return it.
- Test concurrent session limits if Spring Security relies on this repository.
- Verify Redis keyspace notifications if the application depends on expiration events.

For the basic repository:

- Confirm the bean is `RedisSessionRepository` in versions supporting this implementation.
- Create a session, store attributes, and read it back with the same session ID.
- Confirm requests routed to another instance read the same session when both share Redis.
- Test timeouts, logout, and Redis error handling.
- Confirm the application does not accidentally invoke APIs available only on the indexed repository.

You can verify beans via an `ApplicationContext` test or a Spring Boot integration test. For Redis, use a real Redis instance in the test environment—such as a shared test container—to validate TTLs, notifications, and data structures instead of mocking the repository alone.

## 13. Making the Choice in Your Project

Use `RedisSessionRepository` when the application needs shared session storage with retrieval by session ID and has no requirement to search sessions by principal. Use `RedisIndexedSessionRepository` when you need per-user session lookup, concurrent login management, or features built on the principal index.

In Spring Session before 3.5, `@EnableRedisHttpSession` configures the indexed repository. From Spring Session 3.5 onward, use `@EnableRedisIndexedHttpSession` when you need the indexed repository, and `@EnableRedisHttpSession` for the basic Redis repository. When using Spring Boot auto-configuration, set `spring.session.redis.repository-type` according to the values supported by your Boot version.

Before upgrading, review principal lookup APIs, Spring Security configuration, session events, namespaces, and existing data in Redis. Only when the repository, configuration, and all cluster instances align will Spring Session maintain predictable session behavior across deployments.
