# `@EnableRedisHttpSession` and Equivalent Configuration in Spring Boot

Spring Session can store `HttpSession` in Redis so multiple instances of a Spring application can read and update session state together. In traditional Spring configuration, `@EnableRedisHttpSession` enables the Redis-backed session infrastructure. In Spring Boot applications, auto-configuration can create equivalent infrastructure when the required dependencies and a `RedisConnectionFactory` are present; properties in `application.yml` configure timeout, namespace, and how sessions are written.

Both approaches serve the same goal: controllers continue using `HttpSession`, while Spring Session replaces local Servlet container session storage with a Redis-backed repository. Choose one clear configuration mechanism per application rather than enabling the manual annotation while also expecting auto-configuration to wire the same infrastructure.

## 1. What Does `@EnableRedisHttpSession` Do?

`@EnableRedisHttpSession` is Spring Session's Java configuration annotation for Servlet applications. When declared on a Spring `@Configuration` class, the annotation activates the Redis repository configuration and registers the beans required to integrate sessions with the Servlet API. A key component is the filter bean named `springSessionRepositoryFilter`.

This filter handles sessions on each request:

1. Reads the session ID from a cookie or the configured resolver.
2. Looks up the corresponding session in Redis via the repository.
3. Wraps `HttpServletRequest` and `HttpSession` so controllers use the familiar Servlet API.
4. Tracks attribute changes and saves the session according to the selected flush/save mode.
5. Issues or expires the cookie carrying the session ID when needed.

```mermaid
flowchart TD
    C[Browser sends session ID cookie] --> F[SessionRepositoryFilter]
    F --> R[Redis-backed SessionRepository]
    R <--> D[(Redis)]
    F --> H[HttpSession wrapper]
    H --> A[Spring Security / Controller]
    A --> H
    H --> F
    F -->|Save changes when request completes| R
    F -->|Set-Cookie when needed| C
```

`@EnableRedisHttpSession` does not install a Redis server or provide network connectivity to Redis on its own. The application still needs a `RedisConnectionFactory`, usually created by Spring Data Redis with Lettuce or Jedis. Redis handles storing the data; Spring Session handles representing and managing the session lifecycle.

## 2. Required Dependencies

For a Spring Boot application, you typically need the Spring Session Redis module and the Spring Data Redis starter to provide Redis connectivity:

**Maven**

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

**Gradle**

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'
    implementation 'org.springframework.session:spring-session-data-redis'
}
```

When using Spring Boot dependency management, let Boot's BOM manage compatible versions. If managing dependencies manually, select compatible versions of Spring Session, Spring Data Redis, and Spring Framework. Do not arbitrarily mix a newer Spring Session version with an older Spring Boot or Spring Data Redis release.

Spring applications without Boot also need the `spring-session-data-redis` module, Spring Data Redis, and a Redis client such as Lettuce or Jedis. The main differences lie in how `RedisConnectionFactory` is created, how configuration is loaded, and how the filter is registered with the Servlet container.

## 3. Manual Configuration with `@EnableRedisHttpSession`

In a traditional Spring MVC application or an application where you want explicit control over session configuration, place the annotation on a `@Configuration` class:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    redisNamespace = "store:sessions",
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE
)
public class RedisSessionConfiguration {
    // RedisConnectionFactory is provided by Spring Data Redis configuration.
}
```

In this example, sessions expire after 1,800 seconds of inactivity, data is stored under the `store:sessions` namespace, changes are written using `ON_SAVE`, and the repository only tracks attributes set or removed via `ON_SET_ATTRIBUTE`. This is an illustrative configuration; timeout and namespace must be tailored to your application and environment.

### Providing `RedisConnectionFactory`

A non-Boot application can declare the Redis connection manually using Lettuce:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.RedisStandaloneConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
public class RedisConnectionConfiguration {

    @Bean
    RedisConnectionFactory redisConnectionFactory() {
        RedisStandaloneConfiguration server =
                new RedisStandaloneConfiguration("localhost", 6379);
        return new LettuceConnectionFactory(server);
    }
}
```

This example uses a standalone Redis on a development machine. In production, never hardcode passwords or sensitive details in source code. Obtain host, port, username, password, and TLS settings from your environment's secret/configuration management. If Redis runs in Sentinel or Cluster mode, use the corresponding connection configuration instead of `RedisStandaloneConfiguration`.

`RedisConnectionFactory` must be Spring-managed and available in the same application context used by the session configuration. When using multiple application contexts, place the connection bean and session configuration in the appropriate context so the filter can resolve the repository and its dependencies.

### Registering the Filter in Servlet Applications

The annotation creates the Spring filter bean, but the Servlet container still needs to invoke it. Traditional applications typically register a `DelegatingFilterProxy` named `springSessionRepositoryFilter` mapped to `/*`. The proxy delegates requests to the Spring Session filter bean. The session filter must run before the Spring Security filter chain so Security uses the session loaded from Redis.

When using Spring Boot, auto-configuration typically registers the filter for web applications. Do not register a duplicate `DelegatingFilterProxy` when Boot already creates the filter. If the application uses `web.xml` or a custom Java Servlet initializer, follow that application's filter registration pattern.

## 4. Important Attributes of `@EnableRedisHttpSession`

The annotation provides attributes to tune session lifecycle and persistence behavior. Commonly configured attributes include:

| Attribute | Meaning | Configuration Considerations |
|---|---|---|
| `maxInactiveIntervalInSeconds` | Maximum inactivity time before a session expires | Choose based on how long users may remain idle and security requirements |
| `redisNamespace` | Prefix/namespace used to group session data in Redis | Separate applications, environments, and data groups to prevent collisions |
| `flushMode` | When session changes are written to Redis | Balance timeliness against write frequency |
| `saveMode` | Determines which attributes are saved when the session is saved | Choose based on how the application reads and updates attributes |
| `cleanupCron` | Schedule for running expired-data cleanup per the repository | Adjust based on load and cleanup requirements |

Attribute names and default values may vary across Spring Session versions. When upgrading, check the annotation API and documentation for your exact version.

### Timeout and TTL

`maxInactiveIntervalInSeconds` sets the session's maximum inactivity interval. Spring Session updates the access timestamp and corresponding TTL when the session is used/saved according to the repository mechanism. Once expired, requests sending the old ID will no longer restore the expired session.

Server-side session timeout differs from browser cookie lifetime. A cookie may still exist after Redis has expired the session; in that case, the ID in the cookie simply points to a nonexistent session. Conversely, an earlier cookie expiration does not mean Redis immediately deletes the session data; server-side data is cleaned up according to TTL and cleanup mechanisms.

Do not use session TTL as a business data retention policy. Orders, profiles, payments, and drafts should be stored in a business database with their own retention rules.

### Namespace

Namespaces prevent applications from overwriting each other's session keys when sharing a Redis deployment. For example:

- `store:dev:sessions` for the store application in development.
- `store:prod:sessions` for production.
- `admin:prod:sessions` for the admin portal.

Independent applications should not share a namespace merely because they connect to the same Redis. When sharing sessions across instances of the same application, those instances must use the same namespace, data structure, and compatible serialization configuration.

## 5. `flushMode` and `saveMode`

These two modes control different aspects of session persistence.

### Flush mode

`FlushMode` determines when changes are written down to Redis:

- `ON_SAVE`: Spring Session buffers changes and writes when the session is saved as the request finishes. This is a common choice because it reduces writes per request.
- `IMMEDIATE`: Changes are written as soon as they occur. This mode can make changes visible sooner to other requests, but increases Redis operations and network overhead.

Example choosing `IMMEDIATE` when the application has a specific reason to persist session changes immediately while the request is still running:

```java
@Configuration
@EnableRedisHttpSession(
    flushMode = FlushMode.IMMEDIATE,
    maxInactiveIntervalInSeconds = 900
)
class ImmediateSessionConfiguration {
}
```

Do not choose `IMMEDIATE` assuming it automatically solves all concurrency issues. Two requests can still read/write different states and overwrite each other. If business logic requires atomic updates, use transactions, locks, versioning, or appropriate synchronization at the business data layer.

### Save mode

`SaveMode` determines how the repository handles attributes when a session is saved. For example, `ON_SET_ATTRIBUTE` fits when the application explicitly calls `setAttribute` or removes an attribute whenever state changes. `ALWAYS` can save a broader set of session attributes, but increases the amount of data written. Additional modes may exist depending on the Spring Session version.

A key detail is that Spring Session cannot always detect a deep mutation inside a mutable object if the application only mutates the object's contents without calling `setAttribute` again. For example:

```java
Cart cart = (Cart) session.getAttribute("cart");
cart.addItem(product); // Only modifies the object currently stored in the attribute.
```

To ensure changes are explicitly detected under a set-attribute-based save mode, re-set the attribute:

```java
Cart cart = (Cart) session.getAttribute("cart");
cart.addItem(product);
session.setAttribute("cart", cart);
```

Even better, keep sessions small and avoid using sessions to store large shopping carts or business data requiring strong consistency. You can store a cart ID in the session and read cart contents from the database.

## 6. Equivalent Configuration in Spring Boot

With Spring Boot, the standard approach is to add `spring-session-data-redis`, supply Redis connection properties, and let auto-configuration create the repository and filter. You do not need to declare `@EnableRedisHttpSession` when using auto-configuration.

Example `application.yml`:

```yaml
spring:
  session:
    timeout: 30m
    redis:
      namespace: store:prod:sessions
      flush-mode: on-save
      save-mode: on-set-attribute
  data:
    redis:
      host: redis.internal.example
      port: 6379
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      ssl:
        enabled: true
```

The properties mean:

- `spring.session.timeout`: Maximum session inactivity interval. `30m` is 30 minutes.
- `spring.session.redis.namespace`: Namespace used to isolate session keys in Redis.
- `spring.session.redis.flush-mode`: When sessions are written, e.g., `on-save`.
- `spring.session.redis.save-mode`: How saved attributes are selected, e.g., `on-set-attribute`.
- `spring.data.redis.*`: Spring Boot's Redis connection configuration, including host, port, credentials, and TLS.

Redis connection property names differ across Spring Boot generations. Older Boot applications typically use the `spring.redis.*` prefix; newer Boot applications use `spring.data.redis.*`. Check the configuration metadata for the exact Boot version in your project. Session properties should also be verified against your Spring Boot/Spring Session versions.

When running locally, you can use `localhost` and the default Redis port. In production, use a secret manager or environment variables for credentials; never commit real passwords to the repository. Configure TLS and network policies appropriate for managed Redis or Redis in a private network.

### Boot Auto-Configuration vs. Manual Annotation

Two implementation models should be distinguished:

| Model | How Redis Session Is Enabled | Where Configured |
|---|---|---|
| Traditional Spring Framework/Servlet | `@EnableRedisHttpSession` | Java config and `RedisConnectionFactory` bean |
| Spring Boot using auto-configuration | Spring Session Redis dependency and Redis connection config | `application.yml` or `application.properties` |
| Spring Boot wanting full manual control | Manual annotation/bean configuration per Boot version | Must inspect auto-configuration to avoid duplicate registration |

Do not mechanically add `@EnableRedisHttpSession` in a Boot application that already auto-configures sessions. Enabling both mechanisms can make configuration ambiguous, create duplicate beans, or cause auto-configuration to back off conditionally. If you need deeper customization of the repository or filter, review your Boot version's auto-configuration conditions and replace only the specific bean needed.

## 7. Repository and How Data Is Stored in Redis

Spring Session uses Redis to store session metadata, access timestamps, timeouts, and attributes. The browser cookie typically holds only the session ID; actual session data lives in Redis. Key names, hash structures, indexes, and cleanup mechanisms depend on the repository implementation and Spring Session version.

Do not depend directly on Spring Session's internal key structure in business logic. Avoid writing application code that modifies Redis session keys directly or assumes specific hash names. Use `HttpSession`, `SessionRepository`, or the corresponding Spring Session APIs to work with sessions.

### Serialization

Session attributes must be serialized for storage. Therefore:

- Prefer strings, numbers, enums, and small DTOs with stable schemas.
- Avoid storing JPA entities, lazy proxies, objects tied to runtime resources, or large object graphs.
- Ensure data types can be serialized by the configured serializer.
- When deploying a new version, consider whether existing sessions created by the previous version remain compatible.
- Never store passwords, secret keys, or sensitive payment data in the session.

If using default Java serialization, class or package changes can render old sessions unreadable. You can consider alternative serializers and versioned DTOs, but plan data migration and compatibility between instances running in parallel.

## 8. Redis Expiration, Cleanup, and Session Events

Redis supports TTL on keys so session data expires automatically. Spring Session also provides mechanisms to track and clean up data associated with expired sessions. How expiration events and cleanup work depends on the repository, Redis configuration, and library version.

Some Spring Session Redis event mechanisms rely on Redis keyspace notifications. If Redis is managed by an external service or an environment that prohibits applications from running `CONFIG SET`, configure notifications on the Redis administration side and use the appropriate Spring Session configuration option, such as `ConfigureRedisAction.NO_OP`, if the application must not alter Redis configuration itself.

Do not enable or alter keyspace notifications on a shared Redis without understanding the impact on other applications. Coordinate with Redis operators, enable only the required notification types, and monitor the overhead. Expiration events are typically processed asynchronously; do not rely on events to enforce access control on a sensitive request. The repository and authentication checks on incoming requests must remain the source of truth for whether a session is valid.

## 9. Running Multiple Application Instances

For multiple instances to share sessions, all instances must align on:

- The same Redis deployment or Redis cluster reachable from every instance.
- The same namespace for a given application and environment.
- The same cookie name, domain, path, and resolver configuration.
- The same serialization format and session data version compatibility.
- The same timeout, flush mode, and save mode policies.

For example, the first request hits instance A, creating a session and returning a response with a cookie containing the ID. The next request is routed by the load balancer to instance B. B reads the same cookie and uses the repository connected to Redis to load the session. Sticky sessions can reduce instance switching for requests, but they do not replace a shared repository when the goal is instance fault tolerance and shared state.

```mermaid
flowchart LR
    U[Client] --> LB[Load balancer]
    LB --> A[Spring instance A]
    LB --> B[Spring instance B]
    A <--> R[(Shared Redis)]
    B <--> R
```

Redis becomes critical infrastructure for login sessions. Monitor latency, connection counts, memory usage, evictions, replication/failover, and network errors. If Redis is unavailable, requests should handle the error explicitly; do not silently fall back to local sessions because that can abruptly drop user state or produce inconsistent behavior across instances.

## 10. Testing the Configuration

An integration test should prove that cookies and sessions are genuinely persisted through Redis, not merely that the Spring context starts up.

Basic testing steps:

1. Start a dedicated test Redis or Redis Testcontainer.
2. Send a request that creates a session and a simple attribute.
3. Extract the session ID cookie from the response.
4. Send a follow-up request with the same cookie and confirm the attribute persists.
5. Send a request that updates the attribute and verify the new value on a subsequent request.
6. Wait for or simulate the configured timeout, verify the session expires, and confirm old requests can no longer restore the data.
7. Start two application contexts/instances sharing Redis and the namespace; create a session on instance A and read it on instance B.
8. Test logout, cookie expiration, and any required events if the application uses listeners.

Never run cleanup tests against production Redis. Avoid `FLUSHDB` or `FLUSHALL` on a shared Redis. Use a dedicated test namespace, synthetic data, and key cleanup scoped to tests. When checking TTLs with Redis CLI, do not print session IDs or sensitive attributes to public logs.

## 11. Common Configuration Errors

| Symptom | Possible Cause | How to Resolve |
|---|---|---|
| Repository cannot be created | Missing `RedisConnectionFactory` or missing Spring Session Redis module | Check dependencies and Redis connection bean |
| Application cannot connect to Redis | Wrong host/port/credentials/TLS or network policy | Verify environment configuration and connectivity |
| Every request gets a new session | Cookie not sent back, filter not running, or mismatched namespace | Check `Set-Cookie`, request cookies, filter order, and namespace |
| Instance B cannot see session from A | Different Redis, namespace, or serializer | Synchronize connection, namespace, and session schema version |
| Session disappears prematurely | Low timeout, incorrect TTL update, or cleanup/eviction | Check max inactive interval, TTL, and Redis memory policy |
| Attribute changes are not saved | Unsuitable save/flush mode or mutating an object without re-setting attribute | Choose an appropriate `SaveMode` and explicitly re-set the attribute |
| Old sessions fail after deployment | Incompatible serialization | Keep DTOs stable, plan versioning, or expire old sessions |
| Expiration events not received | Keyspace notifications disabled or Redis config permissions restricted | Check notifications and listener setup for your environment |

## 12. Configuration Decision Process

When starting a Redis session integration, determine these decisions in order:

1. Does the application use Spring Boot or traditional Spring Servlet configuration? Choose auto-configuration or `@EnableRedisHttpSession` accordingly.
2. How is `RedisConnectionFactory` created? Determine standalone, Sentinel, or Cluster, client choice, authentication, and TLS.
3. How long should a session survive without activity? Set a timeout balancing security and user experience.
4. Do multiple applications/environments share Redis? Set a dedicated namespace and keep it consistent across instances.
5. How does the application modify attributes? Choose `flushMode` and `saveMode` accordingly; watch out for mutable objects.
6. Are expiration events or principal-based session queries needed? Check repository capabilities, keyspace notifications, and additional configuration.
7. Have you tested requests across multiple instances, logout, timeouts, serialization, and Redis failures?

With Spring Session, `@EnableRedisHttpSession` is the way to enable the Redis repository in traditional Java configuration, while Spring Boot provides an equivalent setup through auto-configuration and `application.yml`. Whichever approach you choose, instances of the same application must share the same Redis, namespace, cookie settings, and data format. Properly configuring timeouts, flush/save modes, serialization, and Redis operations keeps sessions consistent as requests traverse multiple instances.
