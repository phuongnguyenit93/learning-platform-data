# Explicit Configuration with `@Enable*HttpSession` or `@Enable*WebSession`

Spring Session can be activated using `@Enable*` annotations on a Spring configuration class. The annotation is chosen based on the application type (Servlet or WebFlux) and the session store (Redis, JDBC, or an application-provided repository). When enabled, Spring Session registers the appropriate session management components so application code continues working with `HttpSession` in Servlet or `WebSession` in WebFlux, while session data is persisted through the repository.

For the `SPRING_SESSION` module, explicit configuration is important when an application needs to manage sessions independently of any single instance. All instances must use the same repository and compatible configuration so a request can be handled by any instance while still restoring session state. The annotation activates the integration; it does not provision Redis infrastructure, guarantee that the JDBC schema exists, or replace cookie, security, or connection configuration.

## 1. Choose the Annotation by Application Type

Before adding an annotation, determine whether the application uses Servlet or Reactive WebFlux. The two stacks have different session APIs and use different integration filters/interceptors.

| Application Type | Session API | Common Annotation | Example Repository |
|---|---|---|---|
| Spring MVC, Spring Boot Servlet, Servlet container | `HttpSession` | `@EnableRedisHttpSession`, `@EnableJdbcHttpSession` | Redis or JDBC |
| Spring WebFlux | `WebSession` | `@EnableRedisWebSession` | Reactive Redis |
| Servlet with a custom repository | `HttpSession` | `@EnableSpringHttpSession` | Application-provided `SessionRepository` bean |
| WebFlux with a custom reactive repository | `WebSession` | `@EnableSpringWebSession` | Application-provided `ReactiveSessionRepository` bean |

You cannot swap `@EnableRedisHttpSession` with `@EnableRedisWebSession` merely as a configuration rename. A Servlet application uses `HttpSession`; a WebFlux application uses `WebSession` and reactive APIs. Choosing the wrong annotation type can mismatch the web stack or leave the application without the right session management beans.

## 2. Servlet Configuration with Redis

### 2.1. Add Dependencies

For a Spring Boot project using Gradle Kotlin DSL, you need the Redis connection dependency and Spring Session Redis integration:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
```

If the project uses Maven, declare the corresponding artifacts in `pom.xml`. Use Spring Boot dependency management or a compatible BOM to manage Spring Session, Spring Data Redis, and Spring Framework versions. Avoid manually mixing incompatible versions.

### 2.2. Enable the Repository via Annotation

Create a configuration class within the application's component scan:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 30 * 60)
public class HttpSessionConfiguration {
}
```

`@EnableRedisHttpSession` activates Spring Session configuration for Servlet and creates the components needed to map `HttpSession` to the Redis repository. The `maxInactiveIntervalInSeconds` attribute sets the default inactivity timeout to 30 minutes. An individual session can override this value if the application calls `setMaxInactiveInterval`.

The configuration class must be discovered by Spring. If placed outside the component-scanned packages, the annotation will not be applied even though the source code compiles successfully. With pure Java configuration, you can import this configuration class from the root `@Configuration` class.

### 2.3. Configure Redis Connectivity

In Spring Boot, connection details can be supplied via `application.yml`:

```yaml
spring:
  data:
    redis:
      host: redis.internal
      port: 6379
      timeout: 2s
```

Spring Boot can automatically create a `RedisConnectionFactory` from the present properties and dependencies. If the application creates its own `RedisConnectionFactory`, that bean must point to the same Redis deployment used by the other instances. Hostname, port, authentication, TLS, database index, and cluster configuration must match the deployment environment.

When running multiple instances, every instance must connect to the same Redis system and use the same Spring Session namespace. If A writes sessions to Redis A while B reads Redis B, the cookie may be identical yet B still will not find the data. Manage connection properties through environment configuration or a secret store; never commit passwords to the source code repository.

### 2.4. Namespaces and Application Isolation

If multiple applications share a Redis deployment, isolate session key spaces using a namespace. You can configure the namespace in the annotation:

```java
@Configuration
@EnableRedisHttpSession(
    maxInactiveIntervalInSeconds = 30 * 60,
    redisNamespace = "storefront:sessions"
)
public class HttpSessionConfiguration {
}
```

Namespaces help avoid key collisions across applications or environments. Every instance belonging to the same application must use the same namespace. If one instance uses `storefront:sessions` while another uses a different namespace, sessions will not be shared even if they connect to the same Redis server.

## 3. Servlet Configuration with JDBC

JDBC is an appropriate choice when an organization wants to store sessions in an existing relational database it already operates. Instances share a logical `DataSource` and access the same session tables.

### 3.1. Add Dependencies and Enable the Annotation

Example with Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.session:spring-session-jdbc")
    runtimeOnly("org.postgresql:postgresql")
}
```

Replace the PostgreSQL driver with the driver matching your project's database. Then declare the configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(maxInactiveIntervalInSeconds = 30 * 60)
public class HttpSessionConfiguration {
}
```

`@EnableJdbcHttpSession` activates the JDBC session repository and integrates with Servlet `HttpSession`. The configuration requires a valid `DataSource` bean. In Spring Boot, `DataSource` is typically created from `spring.datasource.*`; if the project manually configures multiple data sources, you must designate the appropriate source for Spring Session using the mechanism supported by your version.

### 3.2. Create the Schema Before Running

Spring Session JDBC requires tables and indexes matching the schema provided by Spring Session for each database management system. Adding the annotation does not mean tables appear automatically in every environment. Use the official schema script matching your database and Spring Session version, and deploy the schema via your migration tool or your organization's database administration process.

For example, a development configuration might declare connection details:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/appdb
    username: app_user
    password: ${APP_DB_PASSWORD}
```

An environment variable or secret store must supply the password at runtime. For production, manage schema changes via Flyway, Liquibase, or an organization-approved migration workflow; avoid relying on automatic table creation at application startup.

### 3.3. Manage Expiration and Cleanup

The JDBC repository stores expiration timestamps alongside session data. Expired records can be excluded from lookups before the cleanup job physically deletes them from the tables. Configure and monitor the cleanup task according to the documentation for your Spring Session version, while keeping an eye on table size, indexes, and query load.

Do not delete tables or rename columns arbitrarily without adjusting the corresponding repository. If schema changes are necessary, check the library version's mappings and test the migration on a data copy before deploying.

## 4. WebFlux Configuration with Redis

WebFlux uses `WebSession`, commonly accessed via `ServerWebExchange.getSession()`. With reactive Redis, you can enable Spring Session using `@EnableRedisWebSession`.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 30 * 60)
public class WebSessionConfiguration {
}
```

The application needs Spring Session Redis and Spring Data Redis dependencies compatible with WebFlux. Spring Boot typically configures `ReactiveRedisConnectionFactory` from Redis properties when the right dependencies and application configuration are present. The reactive repository must use the same data store and namespace across all instances.

In WebFlux, session operations live inside the reactive pipeline:

```java
@RestController
public class CartController {

    @GetMapping("/cart/session")
    public Mono<String> updateCart(ServerWebExchange exchange) {
        return exchange.getSession().map(session -> {
            session.getAttributes().put("cartId", "CART-908");
            return "Session updated";
        });
    }
}
```

`getSession()` returns `Mono<WebSession>`, so downstream processing code must stay in the reactive pipeline. Attribute modifications are persisted via `WebSession` save semantics when the response completes. Do not call Servlet APIs like `HttpServletRequest.getSession()` in a pure WebFlux controller.

To invalidate a session in WebFlux, use the `WebSession` API and compose the reactive result:

```java
@PostMapping("/logout")
public Mono<Void> logout(ServerWebExchange exchange) {
    return exchange.getSession()
        .flatMap(WebSession::invalidate);
}
```

Invalidation must execute by subscribing through the request-processing pipeline; do not call `subscribe()` directly inside a controller to run work detached from the response lifecycle.

## 5. Custom Repositories with Generic Annotations

Store-specific annotations such as `@EnableRedisHttpSession` or `@EnableJdbcHttpSession` are suitable when using implementations provided by Spring Session. If the application has a custom `SessionRepository` for Servlet, you can use `@EnableSpringHttpSession` and supply the corresponding repository bean.

Conceptual structure example:

```java
@Configuration
@EnableSpringHttpSession
public class CustomHttpSessionConfiguration {

    @Bean
    public SessionRepository<? extends Session> sessionRepository() {
        // Return the SessionRepository implementation provided by the application.
        return createCustomRepository();
    }
}
```

`createCustomRepository()` here merely represents an application factory; replace it with your actual implementation. The repository must satisfy Spring Session's contract for creating, finding, saving, updating, and deleting sessions. For WebFlux, the corresponding generic annotation is `@EnableSpringWebSession`, which requires a `ReactiveSessionRepository`.

Generic annotations do not automatically pick Redis or JDBC. Creating the repository and managing connections, expiration, serialization, and availability belong to the implementation provided by the application. Do not declare a generic annotation alongside a store-specific annotation for the same web stack if both attempt to register filters or session managers.

## 6. Customize the Session Cookie

The `@Enable*HttpSession` annotation activates the session storage mechanism; the cookie is a separate piece of configuration. Spring Session Servlet typically uses a cookie to carry the session ID. You can customize the cookie via a `CookieSerializer` bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class SessionCookieConfiguration {

    @Bean
    public CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SESSION");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

`HttpOnly` prevents browser-side JavaScript from reading the cookie via standard APIs; `Secure` restricts the cookie to HTTPS; `SameSite` controls how the cookie is sent on cross-site navigations. The `SameSite` value must align with login flows, SSO, and frontend integrations. If the application runs over local HTTP, configure `Secure` appropriately for testing; production should use HTTPS.

If the application changes the cookie name or `Path`/`Domain`, all instances must use the exact same configuration. The cookie-clearing response on logout must also match the identifying attributes of the cookie previously issued. Cookies should only carry a session identifier, not unprotected authentication data or sensitive business information.

With WebFlux, cookies are managed by the corresponding `WebSession` resolution mechanism. Do not copy a Servlet `CookieSerializer` bean into WebFlux configuration without checking the resolver APIs for your version.

## 7. Combining Annotation Configuration with Spring Boot

Spring Boot can auto-configure Spring Session when dependencies, store configuration, and Boot version satisfy auto-configuration conditions. Explicit annotation configuration is a proactive way to declare the repository. Choose one clear configuration style to avoid creating multiple repositories or multiple filter components managing the same session.

When using annotations:

1. Verify dependencies match the store (Redis or JDBC) and web stack.
2. Place the configuration class inside component scan or import it directly.
3. Supply the corresponding `RedisConnectionFactory`, `ReactiveRedisConnectionFactory`, or `DataSource`.
4. Verify the annotation creates the expected repository and filter/session manager in the application context.
5. Avoid declaring multiple session-enabling annotations simultaneously for the same stack.
6. Check related Spring Boot properties to make sure they do not create competing configurations or override intended values.

If switching from auto-configuration to explicit annotations, check Boot's auto-configuration back-off conditions for your Spring Boot version. Do not assume every Boot version behaves identically when a specific bean or annotation is present.

## 8. Filter Ordering and Spring Security Integration

In Servlet, `SessionRepositoryFilter` must participate in request handling before filters that read or write `HttpSession`, including Spring Security. If the security filter runs first and accesses the session via the container's default mechanism, it may fail to see the session managed by Spring Session.

Spring Boot typically handles filter registration when Spring Session is configured properly. In applications that register filters manually or run in a container outside Boot, verify how the filter is registered and its actual order. Do not manually register an extra `SessionRepositoryFilter` instance if the annotation already creates and registers it.

When using Spring Security, test the following flows:

- Login creates or updates the session according to security policy.
- Session ID is rotated after authentication if session fixation protection requires it.
- Subsequent requests on another instance properly restore the `SecurityContext`.
- Logout invalidates the session in the repository and updates the cookie in the response.
- Expired or revoked sessions are not treated as authenticated.

With WebFlux Security, integration runs on `WebFilter` and `WebSession`. Do not apply Servlet filter ordering to reactive applications; ensure WebFlux Session and Security configurations share the `WebSession` managed by Spring Session.

## 9. Choosing Configuration by Scenario

| Scenario | Configuration Approach |
|---|---|
| Multi-instance Spring MVC needing fast session storage | `@EnableRedisHttpSession` with shared Redis |
| Multi-instance Spring MVC preferring a relational database | `@EnableJdbcHttpSession` with deployed Spring Session schema |
| Multi-instance WebFlux using Redis | `@EnableRedisWebSession` with shared Reactive Redis |
| Servlet with a proprietary session store | `@EnableSpringHttpSession` and custom `SessionRepository` |
| WebFlux with a proprietary reactive session store | `@EnableSpringWebSession` and custom `ReactiveSessionRepository` |

No single annotation fits every application. Choose based on web stack, repository, operations, and version compatibility. For a Servlet application needing JDBC, use the Servlet JDBC annotation. For a WebFlux application, use the WebFlux annotation and a supported reactive repository; do not assume every Servlet store has a corresponding reactive annotation.

## 10. Testing Explicit Configuration

After enabling the annotation, verify that the configuration actually works via HTTP requests and the repository. Having the application context start successfully is not enough to prove sessions are shared.

A baseline test suite should include:

1. Start the application context with the annotation configuration and corresponding repository.
2. Send a request that creates a session, writes a simple attribute, and captures the cookie from the response.
3. Send the next request with that cookie; verify the saved attribute is read back.
4. Start a second instance using the same Redis namespace or database/schema; send the cookie from the first instance and verify session data is restored.
5. Trigger logout or invalidation; resend the old cookie to the other instance and verify the session is no longer valid.
6. Let the session expire and verify behavior according to `maxInactiveIntervalInSeconds`.
7. Test repository connection loss to confirm the application does not grant access when it cannot verify the session.

Additionally, inspect the actual cookie in the response: cookie name, `Path`, `Domain`, `HttpOnly`, `Secure`, `SameSite`, and max-age if present. Check startup logs for missing beans, connection errors, missing schema, or misregistered filters. In production, monitor latency and repository access errors.

## 11. Common Configuration Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No sessions appear in Redis | Missing dependencies, annotation not scanned, or misconfigured Redis connection factory | Check dependencies, configuration package, and Redis connectivity |
| JDBC reports missing tables | Spring Session schema not deployed or wrong database | Run schema migration for the exact database and version |
| Instance A sees the session, B does not | Different Redis endpoint, namespace, database, or cookie resolver | Synchronize configuration across all instances |
| Two repositories or filters exist | Multiple annotations enabled or mixing manual config with auto-configuration | Pick one configuration mechanism and inspect registered beans/filters |
| Spring Security cannot read the session | Improper filter ordering or security using a different container session | Check filter registration order and security integration |
| WebFlux cannot find `HttpSession` | Using Servlet APIs in a reactive application | Use `WebSession` and `ServerWebExchange.getSession()` |
| Cookie is still sent after logout | Cookie cleared with wrong name, `Path`, or `Domain` | Inspect `Set-Cookie` and serializer/resolver configuration |
| Redis or database overloaded | Pool, timeout, TTL, or storing too much session data | Monitor repository load, minimize session payloads, and tune settings |

## 12. Implementation Principles

- Explicitly determine Servlet vs. WebFlux before choosing an annotation.
- Use the right annotation for the repository: Redis HTTP, JDBC HTTP, Redis Web, or a generic annotation for a custom repository.
- Ensure the configuration class is loaded by Spring and dependencies are compatible with Spring Boot.
- Provide a valid connection factory or `DataSource`; prepare the schema before using JDBC.
- Use the same repository, namespace, and cookie configuration across every instance.
- Enable only one session management mechanism per web stack; avoid creating duplicate filters or repositories.
- Verify integration order with Spring Security and use the proper `HttpSession` or `WebSession` API.
- Test across multiple instances, covering session creation, reading, logout, expiration, and repository failures.

The `@Enable*HttpSession` and `@Enable*WebSession` annotations are explicit configuration entry points for Spring Session. They connect the web stack to the repository your application selects. When dependencies, connection beans, schemas, namespaces, cookies, and the filter chain are configured consistently, multiple Spring instances can collaboratively manage session state through a shared store.
