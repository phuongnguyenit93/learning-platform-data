# ReactiveRedisSessionRepository and Storing Sessions via the Reactive Redis API

Spring Session can store WebFlux application sessions in Redis through **ReactiveRedisSessionRepository**. This repository uses Spring Data Redis's reactive Redis API to read and write data without blocking request-processing threads. Instead of working with Servlet's HttpSession, a WebFlux application uses WebSession; Spring Session connects the WebSession lifecycle to a shared Redis store.

This model fits when the entire request path is built on the reactive stack: WebFlux, Mono/Flux, reactive Redis connections, and non-blocking I/O components. Calling blocking Redis APIs or calling block() on an event-loop thread can negate the benefits of reactive architecture, increase latency, and exhaust worker threads.

## 1. How do reactive sessions differ from Servlet sessions?

Spring MVC/Servlet typically works with HttpSession and the SessionRepositoryFilter filter. WebFlux works with WebSession and WebSessionManager. Both APIs represent session state, but they belong to two different request-processing models.

| Aspect | Servlet | WebFlux |
|---|---|---|
| Application session API | HttpSession | WebSession |
| Spring Session integration | SessionRepositoryFilter | WebSessionManager and WebSessionStore adapter |
| Repository | SessionRepository | ReactiveSessionRepository |
| Storage operation return type | Typically synchronous at the repository boundary | Mono/Flux |
| Redis API | Blocking Spring Data Redis or per configuration | Reactive Spring Data Redis |
| Thread model | Typically one thread per request under the Servlet model | Event loop and asynchronous publishers |

Do not register @EnableRedisHttpSession for a pure WebFlux application. That annotation configures Servlet integration. For WebFlux and Redis, use @EnableRedisWebSession to configure reactive web sessions.

## 2. What is ReactiveRedisSessionRepository?

ReactiveRedisSessionRepository is the reactive implementation of ReactiveSessionRepository that stores sessions in Redis. It provides asynchronous operations to create, find, save, and delete sessions. Spring Session connects this repository to the WebSession lifecycle so controllers and handlers can use sessions through the WebFlux API.

Conceptual repository operations:

| Operation | Meaning | Reactive result type |
|---|---|---|
| createSession() | Create a new session | Mono<S> |
| findById(id) | Find a session by ID | Mono<S> |
| save(session) | Save session state | Mono<Void> |
| deleteById(id) | Delete a session | Mono<Void> |

Mono represents a result with at most one element or empty completion; Flux represents a sequence of elements. Publishers are typically lazy: Redis operations execute only when the publisher is subscribed to. When using Spring WebFlux, the framework subscribes to the publisher during request/response processing. Therefore, applications should compose operations into a reactive chain and return the publisher to the framework.

Do not call subscribe() inside a controller just to trigger saving a session and then return the response immediately. Doing so detaches the work from the request lifecycle, makes errors hard to propagate back to the client, and may complete the response before the data is saved.

## 3. Enabling Redis WebSession in a WebFlux Application

With Spring Session, reactive Redis session configuration usually starts with @EnableRedisWebSession:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
public class ReactiveSessionConfiguration {
}
~~~

The annotation enables WebFlux session integration with Redis and configures a maximum inactive interval of 1,800 seconds in this example. Spring Session provides the reactive repository and integrates it into the WebSession management mechanism.

The application also needs a ReactiveRedisConnectionFactory. With Spring Boot, the connection factory is usually auto-configured from Redis configuration. If configuring manually, you can use Lettuce:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.ReactiveRedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
public class RedisConnectionConfiguration {

    @Bean
    ReactiveRedisConnectionFactory reactiveRedisConnectionFactory() {
        return new LettuceConnectionFactory("localhost", 6379);
    }
}
~~~

This is a minimal local configuration. Production needs host, TLS, authentication, database/cluster endpoints, timeouts, and connection pooling configured per environment. Do not create an extra manual factory if Spring Boot already provides an appropriate bean; two factories pointing to two different Redis instances will prevent sessions from being shared across instances.

### 3.1. Dependencies

A WebFlux application needs the WebFlux and Spring Session Redis dependencies compatible with the Spring Boot version in use. Gradle example:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.session:spring-session-data-redis")
    implementation("org.springframework.boot:spring-boot-starter-data-redis-reactive")
}
~~~

Manage versions with Spring Boot dependency management or an appropriate BOM. Starter names and transitive dependencies can vary by Boot version; inspect the dependency tree to avoid mixing incompatible versions of Spring Session, Spring Data Redis, and Spring Framework.

## 4. Request Flow with WebSession and Redis

When a client sends a request with a session ID, Spring WebFlux uses WebSessionManager to retrieve the WebSession. Spring Session integration uses the reactive repository to look up the session in Redis. When a handler modifies attributes or ends the session, changes are persisted through the reactive repository as part of the response lifecycle.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant W as WebFlux WebSessionManager
    participant R as ReactiveRedisSessionRepository
    participant D as Redis
    C->>W: HTTP request + session identifier
    W->>R: findById(id)
    R->>D: Reactive Redis operations
    D-->>R: Session data
    R-->>W: Mono<WebSession state>
    W-->>C: Provide WebSession to handler
    Note over W: Handler reads or modifies attributes
    W->>R: save(session) when needed
    R->>D: Reactive write + expiration
    D-->>R: Complete
    R-->>W: Mono<Void> complete
    W-->>C: HTTP response
~~~

The diagram illustrates the conceptual flow; command details, key structure, flush timing, and persistence mechanics may vary by version. Applications should not depend on internal repository key names for business logic.

## 5. Reading and Updating WebSession in a Controller

In WebFlux, you can obtain the session via ServerWebExchange.getSession(). This method returns a Mono<WebSession>, so session operations must stay inside the reactive chain.

Example storing a cart ID:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class CartController {

    @PostMapping("/cart/session")
    public Mono<ResponseEntity<Void>> saveCart(ServerWebExchange exchange) {
        return exchange.getSession()
            .map(session -> {
                session.getAttributes().put("cartId", "CART-908");
                return ResponseEntity.noContent().build();
            });
    }
}
~~~

getAttributes() returns the WebSession attribute map. Modifying this map marks the session as needing to be saved according to the WebSession mechanism. WebFlux/Spring Session manages saving at the response boundary. If you need to explicitly await save() in a special flow, compose session.save() with then(...); do not discard the publisher or call subscribe() standalone.

Reading an attribute:

~~~java
@GetMapping("/cart/session")
public Mono<String> readCart(ServerWebExchange exchange) {
    return exchange.getSession()
        .map(session -> {
            Object value = session.getAttribute("cartId");
            return value == null ? "No cart yet" : value.toString();
        });
}
~~~

This snippet demonstrates reading a single attribute. In a real application, return a DTO and handle a missing session according to business rules; calling getSession() may create or start a session depending on how it is used.

## 6. Removing Attributes, Changing the ID, and Invalidating

WebSession provides reactive operations for the session lifecycle:

- getAttributes().remove(name) to remove an attribute.
- changeSessionId() to rotate the session ID per security policy.
- invalidate() to terminate the session.
- save() to request saving state via the API.

Logout example:

~~~java
@PostMapping("/logout")
public Mono<ResponseEntity<Void>> logout(ServerWebExchange exchange) {
    return exchange.getSession()
        .flatMap(WebSession::invalidate)
        .thenReturn(ResponseEntity.noContent().build());
}
~~~

Logout must invalidate the session on the server side so the old ID no longer points to a valid session. Clearing the ID on the client must also be handled according to the active resolver mechanism, typically by expiring the cookie or clearing the header token on the client. Clearing only the client cookie without invalidating the repository does not revoke a leaked copy of the session ID.

Rotating the ID after authentication helps prevent session fixation. When the server issues a new ID, the client must use the new identifier for subsequent requests. Never set the session ID to a username or a client-supplied value.

## 7. Reactive Redis API and Data Storage

Spring Session manages session serialization and reactive Redis API calls inside ReactiveRedisSessionRepository. Typical WebFlux applications should interact through WebSession rather than manually creating Redis keys for individual session attributes.

If implementing a custom repository or an auxiliary cache, Spring Data Redis provides ReactiveRedisTemplate and reactive operations. The simple example below illustrates storing a byte array payload with a TTL; this is not a direct replacement for Spring Session's internal schema:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.ReactiveRedisTemplate;
import reactor.core.publisher.Mono;

public class ReactivePayloadStore {

    private final ReactiveRedisTemplate<String, byte[]> redis;

    public ReactivePayloadStore(
            ReactiveRedisTemplate<String, byte[]> redis) {
        this.redis = redis;
    }

    public Mono<Boolean> save(
            String key,
            byte[] payload,
            Duration ttl) {
        return redis.opsForValue().set(key, payload, ttl);
    }

    public Mono<byte[]> find(String key) {
        return redis.opsForValue().get(key);
    }

    public Mono<Boolean> delete(String key) {
        return redis.delete(key).map(count -> count > 0);
    }
}
~~~

The example shows operations returning publishers. In a real session repository, beyond the payload, you also need to handle metadata, expiration, last-access updates, session IDs, deletion, and serialization according to the Spring Session contract. Do not use this simple cache snippet to build a production session system without implementing all of those requirements.

### 7.1. Serialization and RedisSerializationContext

ReactiveRedisTemplate requires a RedisSerializationContext that defines how keys, values, hash keys, and hash values are serialized. Keys typically use a string serializer; values can use a byte array serializer or an appropriate object serializer.

Example declaring a template that stores bytes:

~~~java
@Bean
ReactiveRedisTemplate<String, byte[]> payloadRedisTemplate(
        ReactiveRedisConnectionFactory connectionFactory) {
    RedisSerializationContext<String, byte[]> context =
        RedisSerializationContext.<String, byte[]>newSerializationContext(
                RedisSerializer.string())
            .value(RedisSerializer.byteArray())
            .hashKey(RedisSerializer.string())
            .hashValue(RedisSerializer.byteArray())
            .build();
    return new ReactiveRedisTemplate<>(connectionFactory, context);
}
~~~

The byte format is a contract across nodes. If node A serializes using Java serialization while node B reads it as JSON, the data cannot be restored properly. When changing serializers, you need a compatibility strategy and testing against existing data.

For repositories configured by Spring Session, use the serializer extension point supported by that version. Do not assume the custom ReactiveRedisTemplate configuration above automatically changes ReactiveRedisSessionRepository's internal serializer.

## 8. Why You Must Not Block in a Reactive Request

WebFlux typically uses a small number of event-loop threads to handle many connections. A blocking operation can hold that thread while waiting for I/O, forcing other requests to wait.

Avoid the following patterns in reactive handlers:

~~~java
// Avoid: blocking the thread while waiting for Redis.
String value = reactiveRedisTemplate.opsForValue()
    .get("some-key")
    .block();

// Avoid: subscribing manually and detaching work from the response lifecycle.
reactiveRedisTemplate.opsForValue()
    .set("some-key", "value")
    .subscribe();
~~~

Instead, compose the publisher:

~~~java
return reactiveRedisTemplate.opsForValue()
    .get("some-key")
    .map(value -> ResponseEntity.ok(value))
    .defaultIfEmpty(ResponseEntity.notFound().build());
~~~

If you must call an irreplaceable blocking library, isolate it on a scheduler dedicated to blocking I/O using subscribeOn(Schedulers.boundedElastic()), but only as a deliberate integration measure. Do not switch all reactive Redis usage to blocking just because of one legacy component.

## 9. TTL and Session Lifecycle in Redis

Sessions usually have a maximum inactive interval (maxInactiveInterval). The Redis repository needs to store data with a corresponding expiration so expired data is removed. When a session is accessed and its timeout is renewed, the repository updates the expiration according to its policy.

Concepts to distinguish:

- **Idle timeout:** the maximum duration a session can go without being accessed.
- **Redis TTL:** the remaining time before the storage key expires.
- **Absolute lifetime:** a cap on total existence time if the application has its own policy.
- **Session invalidation:** proactively revoking a session before its TTL expires.

Do not assume the Redis TTL always equals the exact remaining time on the client clock. The repository may use expiration keys or supporting structures to process expiration events. Key names and implementation details are internal; do not manually set TTLs on keys managed by Spring Session.

If an absolute lifetime limit is needed, enforce an additional policy at the session/application layer and test it alongside the idle timeout. Do not let per-request TTL renewal inadvertently allow sessions to live indefinitely if security requirements specify an absolute time limit.

## 10. Keyspace Notifications and Expiration Events

Redis keyspace notifications can help Spring Session detect expired or deleted key events, depending on the repository and version. For self-managed Redis, the notify-keyspace-events parameter must be configured as required by the library; for managed Redis, the parameter may need to be enabled in a parameter group or provider console.

Do not confuse TTL working with subscribers receiving events. Redis can still evict expired keys while the application misses notifications due to configuration, ACLs, or Pub/Sub disconnections. Application listeners should not rely on Pub/Sub expiration events as the sole source of truth for business logic requiring durability guarantees.

For reactive repositories, check the documentation for the exact version to see which events are supported and how to configure notifications. Do not assume every feature of Servlet's RedisIndexedSessionRepository exists in ReactiveRedisSessionRepository.

## 11. Cookies, Headers, and WebSession Identifiers

The repository stores session data; the resolver manages how the client sends the session ID. In WebFlux, identification is handled via WebSessionIdResolver, not Servlet's HttpSessionIdResolver.

Typically, browser applications use cookies to send the ID. You can configure the resolver to customize cookie name, path, domain, Secure, HttpOnly, and SameSite according to security requirements. For API clients, a header resolver can be used if the application supports it and has a clear ID protection policy.

Principles:

- Transmit session IDs only over HTTPS in production.
- Protect cookies with Secure, HttpOnly, and an appropriate SameSite attribute when using cookies.
- Do not put session IDs in URLs or logs.
- Keep resolver configuration consistent across all instances.
- When the ID changes or the session is invalidated, the client must receive and apply the new ID or expiration instruction.

Do not use both cookies and headers simultaneously as two independent session ID sources unless precedence and revocation behavior are explicitly defined.

## 12. Reactive Redis and Multi-Instance Scalability

Every WebFlux instance in the same cluster must share the same Redis endpoint/cluster, namespace, serializer, and timeout policy. When a request moves from node A to node B, node B must be able to find and deserialize the session written by A.

Items to synchronize:

- Compatible Spring Session and Spring Data Redis versions.
- ReactiveRedisConnectionFactory pointing to the same logical store.
- Redis namespace not colliding with other applications.
- Identical serializer and type mappings.
- Identical TTL and idle timeout policies.
- Consistent cookie/header resolver configuration.
- ACLs allowing the Redis commands and Pub/Sub channels required by the repository.

Sticky sessions at the load balancer do not replace a shared store. They can reduce how often requests switch nodes, but nodes can still restart, fail over, or receive different traffic; session state must live outside a single instance's heap.

## 13. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| WebFlux app does not see created sessions | Using Servlet configuration or non-reactive repository | Use @EnableRedisWebSession and a reactive connection factory |
| Requests hang or throughput drops | Calling block() or blocking Redis API on the event loop | Compose Mono/Flux and remove blocking calls |
| Session is created but next request loses state | Cookie/header not sent, mismatched resolver, or nodes using different Redis | Check response ID, request ID, and endpoint/namespace |
| Deserialization errors between nodes | Inconsistent serializer or class versions | Align serializers and deploy compatible migrations |
| Redis connection error at startup | Wrong endpoint, TLS, secret, or connection factory | Check configuration and health indicators |
| TTL differs from expectations | Mismatched timeout config or unexpected renewal | Check max inactive interval and repository TTL |
| Expiration events not received | Incorrect keyspace notifications or Pub/Sub ACL | Check Redis parameters, channels, and subscribers |
| Old ID still works after logout | Only client cookie cleared, not invalidated server-side | Call WebSession.invalidate() and verify repository |
| Saving session manually with ReactiveRedisTemplate fails | Missing metadata, TTL, serialization, or concurrency handling | Use Spring Session's repository or implement the full repository contract |

## 14. Testing Reactive Sessions

Testing should verify both the WebFlux API and the state in Redis. You can use WebTestClient for HTTP flows and a real Redis instance or container for persistence.

Test matrix:

| Scenario | How to Test | Expected Result |
|---|---|---|
| Create session | Call endpoint that sets an attribute | Response contains session identifier per resolver |
| Read session | Resend cookie/header | Endpoint reads the stored attribute |
| Switch instance | Send next request to another node | Second node restores the same session |
| Update attribute | Change value and request again | New value is saved and read correctly |
| Remove attribute | Invoke remove operation | Attribute is gone |
| Logout | Call invalidate endpoint | Session can no longer be restored |
| Idle expiration | Create short-TTL session and wait | Repository rejects session after timeout |
| Serializer compatibility | Write with old version, read with new version | Payload is restored or error is handled safely |
| Redis outage | Temporarily stop Redis in test | Error propagates through reactive chain without hanging event loop |
| Blocking detection | Check threads/BlockHound if project uses it | No blocking calls outside allowed regions |

Example testing an endpoint with WebTestClient:

~~~java
webTestClient.post()
    .uri("/cart/session")
    .exchange()
    .expectStatus().isNoContent()
    .expectCookie().exists("SESSION");
~~~

The cookie name in the assertion must match the application's resolver configuration. For complete tests, capture the cookie from the first response and send it back in the subsequent request; do not only check that a cookie was issued.

### 14.1. Checking for Non-Blocking Behavior

Reactive tests can verify publisher completion with StepVerifier. For applications that must ensure the event loop is never blocked, BlockHound can be used in tests to detect disallowed blocking operations. Do not put block() into production code just because tests use block() to inspect results; tests and runtime serve different purposes.

## 15. Implementation Principles

- Use ReactiveRedisSessionRepository through @EnableRedisWebSession integration for WebFlux.
- Work with WebSession, WebSessionManager, and the reactive repository; do not use Servlet HttpSession filters for pure WebFlux.
- Configure ReactiveRedisConnectionFactory and compatible Spring Data Redis dependencies.
- Compose Mono/Flux; do not call block() or subscribe() manually in controllers.
- Let Spring Session manage serialization, session metadata, and TTL; do not manipulate internal keys directly.
- Align namespace, serializer, timeouts, and resolver across all nodes.
- Distinguish idle timeout, Redis TTL, absolute lifetime, and invalidation.
- Configure notifications/ACLs if required by the version in use; do not treat Pub/Sub as a durable queue.
- Test creation, reading, updating, deletion, expiration, and node switching against real Redis.
- Monitor connection errors, latency, deserialization failures, and signs of blocking.

ReactiveRedisSessionRepository connects the WebSession lifecycle to Redis using reactive operations. When an application keeps the entire request path non-blocking, uses the right resolver and serializer, and shares the same Redis configuration across nodes, sessions can be consistently restored even when subsequent requests are handled by a different WebFlux instance.
