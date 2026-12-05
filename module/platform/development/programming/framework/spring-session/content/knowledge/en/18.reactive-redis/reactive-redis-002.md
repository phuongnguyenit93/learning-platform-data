# @EnableRedisWebSession and Appropriate Lettuce Connection Configuration

## Lesson Objectives

Spring Session Reactive allows Spring WebFlux applications to store `WebSession` in Redis so multiple instances can restore session state together. To enable this integration, an application can use the `EnableRedisWebSession` annotation. The reactive repository requires a Redis connection that supports reactive operations; Lettuce is a popular client because it provides a non-blocking API and integrates with Spring Data Redis.

This lesson focuses on how to combine WebFlux, Spring Session Redis, and Lettuce, how to configure connections per environment, how to access `WebSession` in a reactive pipeline, and how to test sessions shared across instances.

After this lesson, you will be able to:

- Distinguish WebFlux's `WebSession` from Servlet's `HttpSession`.
- Explain the role of `EnableRedisWebSession` and the reactive Redis repository.
- Configure `ReactiveRedisConnectionFactory` using Lettuce.
- Use Spring Boot properties or explicit factory configuration as needed.
- Set appropriate timeouts, authentication, TLS, and Redis topology.
- Avoid calling blocking APIs in reactive flows.
- Test creating, reading, updating, invalidating, and sharing `WebSession` via Redis.

## 1. Why Use Spring Session Reactive with Redis?

In WebFlux, each request is processed through a reactive pipeline. An application may still need state across requests, such as authenticated user details, a temporary shopping cart, or multi-step workflow progress.

If sessions live only in a single instance's memory, the next request routed by a load balancer to another instance may not find the state. Spring Session Redis stores sessions in a shared store so instances can read and write together.

Deployment example:

~~~text
Browser / API client
       |
       | Cookie containing WebSession ID
       v
Load balancer
    /       \
   v         v
WebFlux A  WebFlux B
   |          |
   +----+-----+
        |
        v
Reactive Redis Session Repository
        |
        v
      Redis
~~~

Each instance must use the same Redis deployment, namespace, and compatible data format. When a request reaches an instance, that instance reads the Session ID from the request, retrieves the `WebSession` from Redis, and continues processing.

Redis is where shared state is stored. Lettuce is the client that manages connections and sends commands to Redis. Spring Session is the layer that manages the `WebSession` lifecycle. The three components have distinct responsibilities.

## 2. How Does WebSession Differ from HttpSession?

Spring WebFlux uses `WebSession` instead of Servlet `HttpSession`.

| Aspect | Servlet | WebFlux |
|---|---|---|
| Session API | `HttpSession` | `WebSession` |
| Request abstraction | `HttpServletRequest` | `ServerWebExchange` |
| Obtaining session | `request.getSession()` | `exchange.getSession()` returning a Mono |
| Processing model | Servlet/filter thread model | Reactive pipeline |
| Redis repository | Servlet Redis session repository | Reactive Redis session repository |
| Redis annotation | `EnableRedisHttpSession` | `EnableRedisWebSession` |

Do not use `EnableRedisHttpSession` for a WebFlux application. That annotation is for Servlet. Similarly, do not inject `HttpSession` into a reactive controller to manage sessions.

`ServerWebExchange` provides `getSession()`, which returns `Mono<WebSession>`. Obtaining the session stays inside the pipeline, so it can be combined with other reactive operations without blocking a thread to wait for the result.

### Sessions Are Created Lazily

In WebFlux, obtaining a `WebSession` object does not necessarily mean a new session has already been saved. A session is typically started when the application modifies attributes or performs an action that requires the session to be persisted. This helps read-only endpoints or requests that do not use sessions avoid creating unnecessary data.

If an endpoint only needs to check login state, read existing attributes and avoid modifying the session unintentionally. If the application writes a new attribute, `WebSession` is marked as needing persistence according to the repository's mechanism.

## 3. Role of @EnableRedisWebSession

`EnableRedisWebSession` enables Spring Session Redis integration for WebFlux. The annotation is placed on a Spring configuration class.

Example:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
public class ReactiveSessionConfiguration {
}
~~~

In the example, the maximum inactive interval is set to 1,800 seconds, or 30 minutes. Choose a value that fits your security policy and product experience.

This annotation activates the reactive Redis-based `WebSession` management infrastructure. The repository requires a `ReactiveRedisConnectionFactory` bean to communicate with Redis. With Lettuce, `LettuceConnectionFactory` provides the appropriate reactive API.

### Components in the Configuration

| Component | Responsibility |
|---|---|
| `EnableRedisWebSession` | Enables the Redis `WebSession` repository for WebFlux |
| `ReactiveRedisConnectionFactory` | Provides reactive Redis connections |
| `LettuceConnectionFactory` | Lettuce-based factory supporting both imperative and reactive APIs |
| `ReactiveRedisSessionRepository` | Manages `WebSession` data in Redis |
| `WebSessionManager` | Integrates `WebSession` into WebFlux request/response processing |
| `WebSessionIdResolver` | Reads and sends session identifiers over HTTP |

You do not need to create a second repository manually if the annotation already registers the required repository. Creating extra beans or enabling another session mechanism can cause duplicate configuration or cause auto-configuration to back off.

### Choose One Configuration Mechanism

You can let Spring Boot manage Redis connections via properties, or declare a Lettuce factory explicitly when detailed client configuration is required. Do not declare multiple competing `RedisConnectionFactory` beans unless there is an explicit routing requirement.

## 4. Dependencies for WebFlux, Spring Session, and Redis

With Gradle, dependencies typically include:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-data-redis-reactive")
    implementation("org.springframework.session:spring-session-data-redis")
}
~~~

With Maven, declare the corresponding starters and let Spring Boot dependency management manage compatible versions.

Do not pin versions of Spring Session or Spring Data Redis differently from Boot's BOM without checking the compatibility matrix. The versions of Spring Framework, Spring Data Redis, and Spring Session must belong to a mutually supported set.

### Verify the Application Type

The application must run on WebFlux. If the Spring MVC starter is also present, Spring Boot may choose the Servlet application type according to auto-configuration rules. Keep the classpath aligned with WebFlux or configure the application type intentionally and verify the actual runtime behavior.

Do not put both `EnableRedisWebSession` and `EnableRedisHttpSession` in the same application just to experiment. Choose the right web stack and its corresponding session mechanism.

## 5. Configuring Lettuce via Spring Boot

Lettuce is the Redis client Spring Boot typically uses by default when present on the classpath. Lettuce supports reactive communication, so the connection factory created by Boot can be used as a `ReactiveRedisConnectionFactory`.

Configuration example in `application.properties`:

~~~properties
spring.data.redis.host=localhost
spring.data.redis.port=6379
spring.data.redis.connect-timeout=2s
spring.data.redis.timeout=2s
~~~

Common properties:

| Property | Meaning |
|---|---|
| `spring.data.redis.host` | Redis host |
| `spring.data.redis.port` | Redis port |
| `spring.data.redis.username` | ACL username if required by Redis |
| `spring.data.redis.password` | Password or ACL password |
| `spring.data.redis.database` | Logical database to use |
| `spring.data.redis.connect-timeout` | Time allowed to establish a connection |
| `spring.data.redis.timeout` | Command timeout per Boot/client configuration |

Property prefixes can differ across Spring Boot lines. On modern Boot lines, Redis connection properties usually live under `spring.data.redis.*`. When upgrading, check the configuration metadata for that exact release instead of mechanically keeping old prefixes.

Do not commit passwords directly to source control. Supply values via environment variables, a secret manager, or your deployment platform's secure configuration system. Grant ACL permissions only for the database/key namespace the application needs.

### What Does Boot Auto-Configuration Provide?

When dependencies and properties are in place, Boot can create a `LettuceConnectionFactory` and expose it under Spring Data Redis's connection factory interfaces. `EnableRedisWebSession` uses the appropriate reactive bean to create the repository.

In that case, you do not need to create a second factory manually. Before adding Java configuration, check whether the application context already has a factory.

## 6. Explicit Lettuce Configuration When Client Control Is Needed

If you need to configure a command timeout or a specific Redis topology, you can declare `LettuceConnectionFactory` yourself.

Example for standalone Redis in a development environment:

~~~java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisStandaloneConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
public class LettuceConfiguration {

    @Bean
    public LettuceConnectionFactory redisConnectionFactory() {
        RedisStandaloneConfiguration server =
                new RedisStandaloneConfiguration("localhost", 6379);

        LettuceClientConfiguration client =
                LettuceClientConfiguration.builder()
                        .commandTimeout(Duration.ofSeconds(2))
                        .build();

        return new LettuceConnectionFactory(server, client);
    }
}
~~~

`LettuceConnectionFactory` implements both `RedisConnectionFactory` and `ReactiveRedisConnectionFactory`. This allows the same factory to be used by both imperative and reactive components if the application needs both and the configuration is designed clearly.

This example does not set a username or password. In environments with authentication, configure them from a secure secret into `RedisStandaloneConfiguration` or use Boot properties. Do not hardcode credentials in source code.

### Do Not Accidentally Mix Auto-Config and a Custom Factory

When you declare a factory bean manually, Boot's auto-configuration may back off because a matching bean already exists. Therefore:

- Create a custom factory only when genuinely needed.
- Use one clear factory bean for the session repository.
- If there are multiple Redis deployments, specify which factory the repository uses.
- Use qualifiers or explicit repository configuration when multiple factories are a real requirement.
- Inspect the context after startup to confirm the right factory is used.

Do not let a Redis cache use factory A while the session repository accidentally uses factory B because the default bean or `@Primary` changed.

## 7. Configuring Timeouts and Session Expiration

Redis connection timeouts and session expiration are two different types of durations.

| Duration | Meaning |
|---|---|
| Connect timeout | Maximum time to wait when establishing a connection to Redis |
| Command timeout | Time to wait for a Redis command to complete |
| Session idle timeout | Maximum inactive time for a `WebSession` |
| Redis key TTL | Physical lifetime of the session key |
| Cookie expiration | How long the client retains the identifier cookie |

In the annotation example:

~~~java
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
~~~

the session idle timeout is 30 minutes. The repository uses this policy to manage data expiration. Do not increase the command timeout to make sessions last longer; the two settings solve completely different problems.

A command timeout that is too long can cause requests to hold resources for too long when Redis has issues. A timeout that is too short can trigger false failures under normal network latency. Set values based on actual latency, SLAs, and retry policies.

Do not use cookie expiration as the sole mechanism to end a session. Server-side data must expire according to the repository, even if the client retains an old cookie.

## 8. WebSession in a Reactive Controller

WebFlux controllers interact with sessions inside the reactive pipeline.

Example incrementing a visit counter:

~~~java
import java.util.Map;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveSessionController {

    @GetMapping(value = "/api/session/visit",
            produces = MediaType.APPLICATION_JSON_VALUE)
    public Mono<Map<String, Integer>> visit(ServerWebExchange exchange) {
        return exchange.getSession().map(session -> {
            Integer current = session.getAttribute("visits");
            int next = current == null ? 1 : current + 1;

            session.getAttributes().put("visits", next);

            return Map.of("visits", next);
        });
    }
}
~~~

Each request sending the same session cookie reads the previous value, increments it, and writes it back. The session is saved via the repository when WebFlux finishes processing the response and session persistence runs.

Do not call `block()` in a reactive controller to wait for the session. Blocking an event-loop thread reduces concurrency and can stall the entire application.

### Reading Sessions Without Creating Unnecessary Data

If you only need to read attributes, do not modify the session. Avoid adding default attributes or updating auxiliary timestamps on every request if unnecessary.

A public endpoint should not touch the session just to check unrelated information. Every session access can generate additional Redis operations.

## 9. Invalidating and Changing the Session ID

WebFlux `WebSession` provides reactive operations to terminate or rotate the session identifier.

Logout example:

~~~java
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@PostMapping("/api/session/logout")
public Mono<Void> logout(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(session -> session.invalidate());
}
~~~

The invalidate operation returns `Mono<Void>`. Return that publisher to the framework so session termination stays inside the pipeline. Do not call `block` to wait.

When the Session ID needs to be rotated after authentication, `WebSession` has a `changeSessionId()` method that returns a publisher. Example:

~~~java
@PostMapping("/api/session/rotate-id")
public Mono<String> rotateId(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(session ->
                    session.changeSessionId()
                            .thenReturn("Session identifier changed"));
}
~~~

ID rotation is commonly used to reduce session fixation risk after a user logs in or changes privilege levels. In applications using Spring Security WebFlux, prefer the framework's session fixation protection configuration and avoid performing overlapping ID changes on top of that mechanism.

### Cookies and Resolvers in WebFlux

WebFlux uses `WebSessionIdResolver` instead of Servlet's `HttpSessionIdResolver`. The default configuration typically passes the `WebSession` ID via a cookie. If customizing the cookie, use the WebFlux resolver API and keep cookie name, path, domain, and security attributes consistent across instances.

Do not use Servlet's `CookieHttpSessionIdResolver` in WebFlux. These are two APIs belonging to two different web stacks.

## 10. Lettuce and the Non-Blocking Model

Lettuce is built on Netty and supports Spring Data Redis's reactive API. When used in WebFlux, Redis operations can be represented as publishers and composed with other publishers.

Conceptual example:

~~~text
HTTP request
     |
     v
WebFlux handler
     |
     v
Mono / Flux pipeline
     |
     v
ReactiveRedisConnectionFactory
     |
     v
Lettuce reactive API
     |
     v
Redis server
~~~

Key principles:

- Do not call blocking APIs on the event loop.
- Do not use blocking `RedisTemplate` or JDBC directly inside a reactive chain.
- For business Redis data requiring reactive operations, consider `ReactiveRedisTemplate`.
- Do not create a new connection per request if the factory already manages connections.
- Set timeouts for connections and commands.
- Limit concurrency on downstream flows with finite capacity.

The Spring Session repository manages session operations itself. Do not manually write session keys with `ReactiveRedisTemplate`, as this can break key structure, serialization, expiration, or metadata managed by the repository.

### Why Not Use Blocking Jedis?

Jedis primarily provides an imperative/blocking API. In a WebFlux application, calling blocking commands on the event loop can hold the thread while waiting on the network and slow down many other requests.

Lettuce has reactive support and fits a non-blocking pipeline. If an application still needs a blocking library for specific work, isolate that work on an appropriate scheduler and do not let it block the event loop. For reactive sessions, use a factory supporting `ReactiveRedisConnectionFactory`.

## 11. Standalone, Sentinel, and Cluster

Lettuce can connect to Redis standalone, Sentinel, or Cluster. Choose the configuration matching the actual topology.

| Topology | When to Use | Points to Watch |
|---|---|---|
| Standalone | Development or simple Redis setups | Single endpoint; requires separate HA plan |
| Sentinel | Redis primary/replica with Sentinel-managed failover | Configure Sentinel list and master name |
| Cluster | Data sharding and horizontal scaling | Client must handle topology and redirects |

Sentinel or Cluster configurations require using the corresponding Spring Data Redis configuration classes. Do not use a standalone configuration and simply point the host at an arbitrary node in a cluster without understanding the topology.

For production environments:

- Use DNS/service discovery or a stable endpoint.
- Enable TLS if traffic crosses untrusted networks.
- Use ACL username/password with least privilege.
- Test failover and reconnect behavior.
- Monitor latency, connection errors, command timeouts, and pool usage if pooling is enabled.
- Verify that sessions remain readable after failover.

### Connection Pooling

Lettuce connections can be shared and are safe for concurrent operations as managed by Spring Data Redis. Do not assume every reactive application needs a large pool.

Configure a pool only when measurements or specific operation types require dedicated connections. If pooling is used, check pool dependency support, active/idle limits, borrow wait times, and behavior when Redis is slow. Too small a pool can cause queueing; too large a pool can overload Redis with too many connections.

## 12. Namespace Configuration and Multiple Instances

WebFlux instances must share a compatible session configuration. If each instance uses a different namespace, requests switching instances will not find the session.

For example, an application might use separate namespaces per environment:

~~~text
shop:dev:web-session
shop:prod:web-session
~~~

Namespace configuration can be set via annotation attributes or extension points supported by your Spring Session version. Check the exact release API before adding attributes. Do not use the same namespace for applications that do not share the same session format.

Items that must match:

- Redis endpoint and database/cluster.
- Session namespace.
- Serializer and attribute format.
- Session idle timeout.
- Cookie resolver and cookie attributes.
- Compatible Spring Session versions during rolling deployments.

If one instance uses a different serializer, another instance may find the session but fail to restore its attributes. If the cookie name differs, clients may fail to send the right Session ID to an instance.

## 13. Security and Connection Error Handling

A Session ID is sensitive bearer data. Anyone who possesses and sends the ID can continue the session while valid data remains in the repository.

Measures to apply:

- Use HTTPS.
- Enable `Secure` and `HttpOnly` on session cookies; choose `SameSite` based on application flows.
- Do not place Session IDs in URLs or logs.
- Do not log Redis passwords or URIs containing credentials.
- Use Redis ACLs with least privilege.
- Protect Redis from public access.
- Keep session DTOs small and avoid storing unnecessary secrets.
- Control CORS if the frontend is on a different origin.

### When Redis Is Unavailable

If Redis loses connectivity, the reactive repository cannot load or save sessions. Requests using sessions may receive errors from the pipeline. Do not silently create a new in-memory local session to mimic old state; that breaks consistency across instances.

Define an error policy:

- Which endpoints can return temporary errors for the client to retry.
- Which endpoints must not proceed if the session cannot be read.
- Timeouts and circuit breakers for downstream services.
- How to report errors without leaking internal infrastructure details.
- How to monitor connection failures and latency.

Do not retry infinitely in a reactive pipeline. Retries must have bounded attempts, backoff, and apply only to recoverable errors. For write operations, consider the possibility that the command executed on Redis but the response was lost; retries may require idempotency.

## 14. Testing WebSession with Redis and WebTestClient

A test that only verifies an endpoint returns HTTP 200 does not prove the session was saved in Redis. You must check cookies, session attributes, and restoration on the next request.

### Testing Multiple Requests with the Same Client

A test workflow:

1. Send a request to the endpoint that increments the counter.
2. Receive the `WebSession` ID cookie in the response.
3. Send the next request with that cookie.
4. Verify the counter incremented from the previous value.
5. Call the logout endpoint.
6. Resend the old ID and verify the session is no longer restored.

Example testing with WebTestClient:

~~~java
EntityExchangeResult<String> first = webTestClient.get()
        .uri("/api/session/visit")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .returnResult();

String sessionCookie = first.getResponseCookies()
        .getFirst("SESSION")
        .getValue();

webTestClient.get()
        .uri("/api/session/visit")
        .cookie("SESSION", sessionCookie)
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.visits").isEqualTo(2);
~~~

The example assumes the cookie is named `SESSION` and the endpoint returns JSON. If the application uses a different cookie name, substitute the configured name. In full tests, check that the cookie is non-null before reading its value.

### Testing with Real Redis

Use Testcontainers or a test Redis instance to verify:

- The reactive repository actually connects to Redis.
- Sessions are saved after requests.
- Sessions are restored on subsequent requests.
- Invalidation renders the session invalid.
- TTL is set according to configuration.
- The serializer works with stored DTOs.

Mocking `WebSession` does not test Redis connections, serialization, or TTL.

### Multi-Instance Testing

Start two application contexts or two instances sharing the same Redis, namespace, and serializer:

1. Send a session-creating request to instance A.
2. Extract the cookie from the response.
3. Send a request to instance B with the same cookie.
4. Verify B reads the attributes saved by A.
5. Update the session on B and read it back on A.

This test proves session data lives in the shared store rather than one instance's local memory.

## 15. Common Mistakes

**Using @EnableRedisHttpSession in WebFlux.**  
That is a Servlet annotation. Use `EnableRedisWebSession` for reactive `WebSession`.

**ReactiveRedisConnectionFactory not found.**  
Check the Lettuce dependency, Redis starter, custom factory beans, and auto-configuration conditions.

**The app has RedisConnectionFactory, but reactive sessions fail to start.**  
Verify whether the factory implements `ReactiveRedisConnectionFactory`. An imperative-only factory is not enough for the reactive repository.

**RedisTemplate works, but WebSession fails to save.**  
RedisTemplate only proves a different connection/serializer path works. Check the reactive factory and Spring Session repository.

**Reactive requests are slow or stalled.**  
Look for `block()`, blocking Jedis, JDBC, or blocking HTTP clients on the event loop. Switch to reactive APIs or isolate blocking work.

**Every request creates a new session.**  
Check whether the cookie is returned and sent back, domain/path/SameSite/Secure settings, the resolver, and proxies.

**Instance A can read it, but B cannot.**  
Check the Redis endpoint, namespace, serializer, cookie settings, and library versions.

**Logout returns a response, but the old session still exists.**  
Ensure the publisher returned by `invalidate()` is returned and completes; verify the repository and cookie resolver.

**Confusing Redis timeout with session timeout.**  
Connect/command timeouts are network/command wait limits; session idle timeout is the `WebSession` lifecycle policy.

## 16. Pre-Production Configuration Checklist

- Application runs in reactive WebFlux mode.
- Compatible Spring Session Redis and Lettuce dependencies are present.
- Exactly one appropriate Redis connection factory for the reactive API is configured.
- `EnableRedisWebSession` is enabled once if using annotation configuration.
- Redis endpoint, ACL, password, and TLS are configured from secure sources.
- Connect timeout and command timeout match real-world latency.
- Session idle timeout is chosen per policy.
- Cookie resolver has appropriate security attributes.
- Namespace and serializer are consistent across instances.
- No blocking calls exist on the reactive event loop.
- Metrics exist for Redis latency, connection errors, and session requests.
- Integration tests cover creating, loading, updating, invalidating, and sharing sessions.
- Failover or reconnect behavior is tested according to the Redis topology.

## 17. Self-Check

1. Is `EnableRedisWebSession` used for Servlet or WebFlux?
2. Why does WebFlux use `WebSession` instead of `HttpSession`?
3. Which connection factory interface does the reactive repository require?
4. Why is Lettuce a good fit for WebFlux?
5. What connection factory types can `LettuceConnectionFactory` provide?
6. How does connect timeout differ from session idle timeout?
7. Why should you avoid calling `block()` in a reactive controller?
8. When should you declare a Lettuce factory manually instead of relying on Boot auto-configuration?
9. Why do multiple instances need the same namespace and serializer?
10. What should you test to verify `WebSession` is shared via Redis?
11. Why does a working `RedisTemplate` not prove the reactive session repository is configured properly?
12. When Redis is unavailable, why should you not silently fall back to local sessions?

### Answer Key

1. WebFlux.
2. WebFlux uses reactive requests/responses and manages sessions with publishers; `WebSession` fits that model.
3. `ReactiveRedisConnectionFactory`.
4. Lettuce supports a reactive/non-blocking API through Spring Data Redis.
5. It implements both `RedisConnectionFactory` and `ReactiveRedisConnectionFactory`.
6. Connect timeout limits how long opening a connection may take; session idle timeout limits how long an inactive session remains valid.
7. Because blocking holds an event-loop thread and reduces concurrency.
8. When you need custom client or topology settings that Boot properties cannot express.
9. So other instances can locate the right session and deserialize the data.
10. Create a session on A, send the cookie to B, verify attributes, update them, and test invalidation.
11. `RedisTemplate` may use an imperative factory and a different serializer than the reactive repository.
12. Because local sessions are not shared across instances and corrupt authentication state or user data.

## Conclusion

`EnableRedisWebSession` enables Spring Session for WebFlux and requires a reactive Redis connection. Lettuce is a suitable choice because `LettuceConnectionFactory` provides `ReactiveRedisConnectionFactory` alongside the imperative Redis API. You can use Boot auto-configuration with properties or declare a factory explicitly when client control is needed; avoid creating duplicate factories or selecting the wrong bean.

WebFlux operates via `WebSession` and publishers, so do not block the event loop with blocking APIs. Session timeout, Redis command timeout, and cookie expiration are separate policies. In multi-instance environments, the Redis endpoint, namespace, serializer, and resolver must be compatible. Verify creation, reading, updating, invalidation, TTL, and session sharing using `WebTestClient` and real Redis before deploying to production.
