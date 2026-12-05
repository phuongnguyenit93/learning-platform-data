# Building a WebFlux Version Using ReactiveSessionRepository

## Practice Objectives

This practice builds a Spring WebFlux application capable of storing `WebSession` with Spring Session through `ReactiveSessionRepository`. The application provides a small API to create, read, update, rotate identifiers, and invalidate sessions. When using reactive Redis as the store, multiple WebFlux instances can restore the same session from a cookie without relying on a single node's memory.

WebFlux uses `WebSession` and reactive `Mono`/`Flux` APIs. Therefore, this practice must keep I/O non-blocking from the HTTP handler down to the repository. Do not use `HttpSession`, synchronous `SessionRepository`, or blocking JDBC on the event-loop. Spring Session provides `ReactiveSessionRepository` to create, find, save, and delete `Session` instances reactively; WebFlux integrates this repository via `WebSessionManager`.

After completing this practice, you can:

- Create a Spring Boot WebFlux project with the appropriate dependencies.
- Distinguish `WebSession`, `ReactiveSessionRepository`, and `WebSessionManager`.
- Choose `ReactiveMapSessionRepository` for local tests or a Redis repository for multiple instances.
- Configure Redis using `@EnableRedisWebSession` or Spring Boot auto-configuration.
- Configure the `WebSession` identifier cookie.
- Write a reactive controller to create and read session attributes.
- Rotate the Session ID and invalidate `WebSession` properly.
- Persist `SecurityContext` in `WebSession` when the application requires persistent login.
- Test the repository with `StepVerifier` and test HTTP with `WebTestClient`.
- Test persistence, expiration, logout, and session sharing between two instances.
- Recognize errors caused by blocking calls, serializers, TTL, cookies, or misconfigured dependencies.

## 1. Architecture to Build

The application consists of these layers:

1. Spring Boot starts Spring WebFlux.
2. WebFlux creates `ServerWebExchange` and manages `WebSession`.
3. Spring Session provides a `WebSessionManager` backed by `ReactiveSessionRepository`.
4. `ReactiveSessionRepository` reads and writes `Session` through Redis or another implementation.
5. `CookieWebSessionIdResolver` reads the Session ID from cookies and emits a new cookie when a session starts or rotates IDs.
6. Spring Security, if enabled, stores `SecurityContext` in `WebSession`.
7. Controllers return `Mono` or `Flux` and never block the event-loop.

Diagram:

~~~mermaid
flowchart TD
    C[Browser / API client] -->|Cookie SESSION| W[Spring WebFlux]
    W --> E[ServerWebExchange]
    E --> M[WebSessionManager]
    M --> R[ReactiveSessionRepository]
    R --> RR[Reactive Redis Operations]
    RR --> L[Lettuce / Reactive Redis Connection]
    L --> DB[(Redis)]
    E --> S[Spring Security WebFilter]
    S --> SC[SecurityContext in WebSession]
    E --> H[Reactive Controller]
    H -->|Mono / Flux| E
~~~

With multiple instances, nodes share a single Redis repository and namespace:

~~~text
                 Load balancer
                 /           \
                v             v
          WebFlux Node A   WebFlux Node B
                |               |
                +-------+-------+
                        |
                 Shared Redis
                 WebSession data
~~~

The client sends the same cookie to A or B. Each node loads the session from Redis by Session ID. Session objects in A's and B's heaps remain independent; what is shared is the session data in the repository.

### Distinguishing the Three APIs

| Component | Role |
|---|---|
| `WebSession` | The session API used by WebFlux controllers |
| `ReactiveSessionRepository` | Reactive contract to create, find, save, and delete `Session` instances |
| `WebSessionManager` | Creates and manages `WebSession` for `ServerWebExchange`, backed by the repository |

Typical applications should interact with `WebSession` via `ServerWebExchange` or controller arguments. There is no need to call the repository manually in every endpoint. Direct repository access is appropriate for repository tests, custom adapters, or intentional infrastructure work.

## 2. Creating the WebFlux Project

Create a Spring Boot application with Java and Spring WebFlux. Do not add Spring MVC if the goal is running a reactive server.

### Maven Dependencies for Boot 3

Example with Spring Boot 3.x using the Spring Session Redis module with Spring Data Redis:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-data-redis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
        <optional>true</optional>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Dependency versions should be managed by the Spring Boot BOM. Do not manually specify versions for Spring Session, Spring Data Redis, or Spring Security when Boot already manages them.

### Dependencies with Boot 4

Newer Spring Boot lines have dedicated session starters, for example:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-session-data-redis</artifactId>
</dependency>
~~~

Artifact names vary by Boot generation. Choose the right starter for your project's version. Do not mix multiple configuration approaches without knowing which repository Boot auto-configuration selects.

### Avoiding Unintentional Spring MVC Inclusion

If both `spring-boot-starter-web` and `spring-boot-starter-webflux` exist on the classpath, Spring Boot usually chooses Spring MVC. This can prevent the application from running WebFlux as intended.

Inspect the dependency tree and startup logs to confirm the reactive web application type. If the project is forced to include both starters, you can explicitly configure `WebApplicationType.REACTIVE`, though you should review why MVC is on the classpath.

## 3. Configuring the Redis Connection

In local development, you can run Redis at `localhost:6379`. With Spring Boot, configure the connection in `application.yml`:

~~~yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
      timeout: 2s

  session:
    timeout: 30m
    data:
      redis:
        namespace: "shop:webflux:session"
~~~

In production, supply host, credentials, and TLS through secret/configuration management. Never commit passwords or URIs containing secrets to Git.

Spring Boot auto-configures `RedisConnectionFactory`. With Lettuce, the factory supports both synchronous and reactive operations. Spring Session WebFlux requires `ReactiveRedisConnectionFactory`.

Verify connectivity via health indicators or integration tests. Never put blocking ping calls on the request path to check if Redis is alive.

### Redis Namespace

Namespaces separate your application's session keys from other applications sharing Redis. Choose a stable prefix per application and environment, for example:

~~~text
shop:dev:webflux:session
shop:staging:webflux:session
shop:prod:webflux:session
~~~

A namespace is not a security boundary. Pair it with Redis ACLs so the service account only accesses required key patterns.

## 4. Enabling Spring Session Redis for WebFlux

There are two primary approaches:

- Let Spring Boot auto-configure reactive Redis sessions when matching dependencies and conditions are present.
- Configure explicitly using `@EnableRedisWebSession`.

### Approach A: Using Auto-Configuration

If your Spring Boot version supports reactive Redis session auto-configuration and matching dependencies are present, Boot creates a `WebSessionManager` backed by Spring Session. Then configure timeout and namespace via properties.

Do not simultaneously add `@EnableRedisWebSession` if Boot already creates `WebSessionManager`. When declared manually, the corresponding auto-configuration may back off.

### Approach B: Using Annotation

If you want explicit control over Spring Session configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration(proxyBeanMethods = false)
@EnableRedisWebSession(
        maxInactiveIntervalInSeconds = 1800,
        redisNamespace = "shop:webflux:session"
)
public class ReactiveSessionConfiguration {
}
~~~

`@EnableRedisWebSession` registers a `WebSessionManager` backed by `ReactiveRedisSessionRepository`. The configuration requires a `ReactiveRedisConnectionFactory` in the application context. Spring Boot Redis auto-configuration normally provides that factory when dependencies and properties are valid.

`maxInactiveIntervalInSeconds` sets the default session idle timeout. The value `1800` corresponds to 30 minutes. The repository is responsible for storing sessions and applying expiration per its implementation.

Never use `@EnableRedisHttpSession` in a WebFlux application. That annotation configures `HttpSession`/Servlet filters, not `WebSessionManager`.

## 5. Creating a ReactiveSessionRepository for Local Testing

To understand the repository contract, you can use `ReactiveMapSessionRepository`:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.MapSession;
import org.springframework.session.ReactiveMapSessionRepository;
import org.springframework.session.ReactiveSessionRepository;
import org.springframework.session.config.annotation.web.server.EnableSpringWebSession;

@Configuration(proxyBeanMethods = false)
@EnableSpringWebSession
public class InMemoryWebSessionConfiguration {

    @Bean
    ReactiveSessionRepository<MapSession> reactiveSessionRepository() {
        return new ReactiveMapSessionRepository(new ConcurrentHashMap<>());
    }
}
~~~

`@EnableSpringWebSession` creates a `WebSessionManager` from a `ReactiveSessionRepository` bean. Without a single matching repository, the context cannot configure `WebSessionManager`.

`ReactiveMapSessionRepository` is useful for:

- Unit tests and slice tests.
- API demos.
- Local development without Redis.
- Verifying simple `WebSession` logic.

It is not a production option for multiple instances because the map resides in a single JVM's heap. Restarts lose data and other nodes cannot see sessions. `@EnableSpringWebSession` also does not automatically configure full expiration infrastructure for arbitrary custom repositories; expired session cleanup depends on the implementation.

Do not use an in-memory repository in a cluster and expect clients to hit arbitrary nodes.

## 6. The ReactiveSessionRepository Contract

`ReactiveSessionRepository<S extends Session>` provides four core operations:

| Method | Return Type | Meaning |
|---|---|---|
| `createSession()` | `Mono<S>` | Creates a new `Session` ready to be saved |
| `findById(id)` | `Mono<S>` | Finds a session by ID; empty if absent |
| `save(session)` | `Mono<Void>` | Saves session state |
| `deleteById(id)` | `Mono<Void>` | Deletes a session by ID |

Example using the repository directly in a test:

~~~java
@Test
void savesAndLoadsSession() {
    StepVerifier.create(
            repository.createSession()
                    .flatMap(session -> {
                        session.setAttribute("theme", "dark");
                        String id = session.getId();

                        return repository.save(session)
                                .then(repository.findById(id));
                    })
    )
    .assertNext(session ->
            assertThat(session.getAttribute("theme")).isEqualTo("dark"))
    .verifyComplete();
}
~~~

The example assumes `repository` is injected with the right generic type. Never call `block()` in a reactive application just to fetch a `Session`. Compose `Mono`/`Flux` all the way to the HTTP response.

### Responsibilities When Writing a Custom Repository

If implementing a custom `ReactiveSessionRepository`, ensure:

- Session IDs have sufficient randomness and are unpredictable.
- `createSession` creates a fresh session without premature persistence.
- `findById` returns `Mono.empty()` when the session does not exist or is no longer valid.
- `save` writes required attributes and metadata.
- `maxInactiveInterval` and expiration are enforced consistently.
- `deleteById` is idempotent.
- I/O is genuinely non-blocking.
- The serializer handles all allowed storable attributes.
- Backend errors propagate as reactive error signals.
- A cleanup strategy and storage bounds exist.
- Concurrent operations do not corrupt data beyond defined invariants.

Never wrap blocking JDBC in `Mono.just` and claim the repository is reactive. `Mono.just` merely emits a value; the JDBC call still executes synchronously on the calling thread. If a reactive relational store is needed, evaluate R2DBC and design an appropriate repository; do not confuse JDBC with R2DBC.

## 7. Building a WebFlux Controller Using WebSession

Controllers can accept `ServerWebExchange` and retrieve `WebSession` via `exchange.getSession()`. The method returns `Mono<WebSession>`, so all subsequent processing must stay within the reactive chain.

DTOs:

~~~java
public record UpdateSessionRequest(
        String theme,
        Integer cartCount
) {
}

public record SessionView(
        boolean started,
        String theme,
        Integer cartCount
) {
}
~~~

Controller:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/session")
public class SessionController {

    @PostMapping
    public Mono<SessionView> update(
            @RequestBody UpdateSessionRequest request,
            ServerWebExchange exchange
    ) {
        return exchange.getSession().map(session -> {
            session.getAttributes().put("theme", request.theme());
            session.getAttributes().put("cartCount", request.cartCount());

            return view(session);
        });
    }

    @GetMapping
    public Mono<SessionView> read(ServerWebExchange exchange) {
        return exchange.getSession().map(this::view);
    }

    @PostMapping("/change-id")
    public Mono<String> changeId(ServerWebExchange exchange) {
        return exchange.getSession()
                .flatMap(session -> {
                    String oldId = session.getId();

                    return session.changeSessionId()
                            .thenReturn(oldId);
                });
    }

    @DeleteMapping
    public Mono<ResponseEntity<Void>> invalidate(ServerWebExchange exchange) {
        return exchange.getSession()
                .flatMap(WebSession::invalidate)
                .thenReturn(ResponseEntity.noContent().build());
    }

    private SessionView view(WebSession session) {
        return new SessionView(
                session.isStarted(),
                session.getAttribute("theme"),
                session.getAttribute("cartCount")
        );
    }
}
~~~

This is a learning example. The `change-id` endpoint only returns the old ID for demonstration; never return Session IDs in production APIs. In real systems, return an updated status without exposing identifiers.

### Why Use map and flatMap?

- `map` synchronously transforms a `WebSession` value into a DTO.
- `flatMap` is used when an operation returns a `Mono`, such as `changeSessionId()` or `invalidate()`.
- `then()` discards intermediate values and keeps only the completion signal.
- Never call `subscribe()` manually inside a controller; the framework manages subscriptions.
- Never call `block()` to wait on the repository.

When session attributes are modified, `WebSession` is marked for saving per the WebFlux lifecycle. The session manager saves data when the response is completed/committed per implementation.

### getSession() Can Create a New Session

`exchange.getSession()` provides the `WebSession` for the exchange and can create a new session when needed. If you only want to check whether a session exists, do not rely on a probe endpoint calling `getSession()` and concluding the old cookie was valid. Tests must distinguish a newly created session from a session loaded from a cookie.

## 8. Rotating Session IDs and Invalidating

`WebSession` exposes reactive operations:

- `changeSessionId()`: `Mono<Void>` rotates the session identifier.
- `invalidate()`: `Mono<Void>` terminates the session.
- `save()`: `Mono<Void>` persists the session.
- `start()`: marks the session as started/needing persistence per lifecycle.

### Rotating IDs

Rotating the ID after authentication mitigates session fixation. The `changeSessionId()` API returns `Mono<Void>`, so you must wait for the operation to complete in the pipeline before producing a response that depends on the new ID.

The client must use the new cookie emitted by `WebSessionIdResolver`. Do not keep sending the old ID on subsequent requests.

### Invalidating

`invalidate()` terminates the `WebSession`. Subsequent requests must not restore authenticated state from the destroyed ID. The cookie resolver may emit an expired cookie so the client clears it; server-side invalidation remains the essential security control.

If you need to invalidate all sessions of a user, a basic repository that only looks up by ID is insufficient. You need a principal index or a dedicated session management mechanism, along with caller authorization checks.

## 9. Configuring the WebSession Cookie

WebFlux uses `WebSessionIdResolver` to read and write the Session ID. The default is `CookieWebSessionIdResolver`.

You can configure the cookie name and attributes:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration(proxyBeanMethods = false)
public class WebSessionCookieConfiguration {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
                new CookieWebSessionIdResolver();

        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(builder -> builder
                .path("/")
                .httpOnly(true)
                .sameSite("Lax"));

        return resolver;
    }
}
~~~

In HTTPS production, consider enabling `Secure` per policy. Local HTTP tests may not send `Secure` cookies like production browsers; inspect `Set-Cookie` headers separately and run HTTPS tests when verifying client behavior.

Attributes:

| Attribute | Meaning |
|---|---|
| `Name` | Cookie name carrying the Session ID |
| `Path` | URL scope where the cookie is sent |
| `Domain` | Host or domain permitted to receive the cookie |
| `Secure` | Sent only over HTTPS |
| `HttpOnly` | Prevents JavaScript from reading the cookie via `document.cookie` |
| `SameSite` | Restricts sending cookies in cross-site contexts |
| `Max-Age`/`Expires` | Client-side cookie lifetime if configured |

Do not use wildcard domains or `SameSite=None` without enabling `Secure` and thoroughly understanding cross-site flows. A session cookie is a bearer credential; protect it like an authentication secret.

### Cookies and CORS

If the frontend is on a different origin than the backend, configure CORS credentials appropriately. Browsers send cross-origin cookies only when the client enables credentials and the server returns `Access-Control-Allow-Credentials` with a specific origin. Never combine credentials with an `Access-Control-Allow-Origin` wildcard.

CORS does not replace CSRF protection. With cookie authentication, evaluate CSRF based on how the frontend sends state-changing requests.

## 10. Integrating Reactive Spring Security

If the application requires persistent login across requests, `SecurityContext` must be stored in `WebSession`.

Spring Security WebFlux uses `ServerSecurityContextRepository`. For cookie-based sessions, `WebSessionServerSecurityContextRepository` is the standard choice.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.ServerSecurityContextRepository;
import org.springframework.security.web.server.context.WebSessionServerSecurityContextRepository;

@Configuration(proxyBeanMethods = false)
public class ReactiveSecurityConfiguration {

    @Bean
    ServerSecurityContextRepository securityContextRepository() {
        return new WebSessionServerSecurityContextRepository();
    }

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http,
            ServerSecurityContextRepository repository
    ) {
        return http
                .authorizeExchange(authorize -> authorize
                        .pathMatchers("/health", "/login").permitAll()
                        .anyExchange().authenticated()
                )
                .securityContextRepository(repository)
                .formLogin(form -> form
                        .securityContextRepository(repository)
                )
                .build();
    }
}
~~~

This is a skeleton configuration. Add user details, authentication providers, CSRF policies, and success/failure handlers as needed for your application.

For stateless APIs using bearer tokens, you can use `NoOpServerSecurityContextRepository` and authenticate every request. Do not choose `NoOp` if you want session cookies to maintain login state.

### Never Use ThreadLocal SecurityContextHolder in Reactive Flows

Use `ReactiveSecurityContextHolder` to read `Authentication` inside `Mono`/`Flux`. Never assume `ThreadLocal` follows the pipeline when schedulers switch threads.

### Logout

Logout must invalidate `WebSession` and clear `SecurityContext`. With reactive Spring Security, configure the appropriate logout handler and test post-logout requests using the old cookie. Clearing the cookie on the client is not enough to prove the repository invalidated the session.

## 11. Configuring Timeout and Expiration

`WebSession` idle timeout is expressed as max idle interval. When there is no activity within the configured duration, the session expires.

Timeout can be configured via Boot properties:

~~~yaml
spring:
  session:
    timeout: 30m
~~~

When using `@EnableRedisWebSession` manually, configure `maxInactiveIntervalInSeconds` on the annotation or configure the corresponding repository. When using `@EnableSpringWebSession` with a custom repository, the implementation itself must handle expiration; the generic annotation does not provide full cleanup infrastructure automatically.

### Redis Expiration

The reactive Redis repository stores sessions and applies TTLs. When a session is accessed or updated, expiration time adjusts per repository policy. Verify:

- Actual TTL of the session key.
- `maxInactiveInterval` on `WebSession`.
- TTL refresh behavior on incoming requests.
- Cleanup and expiration metadata if used by the repository.
- Redis keyspace notifications if the application needs session expiration events.

Do not assume physical keys vanish at the exact millisecond of timeout. Redis expiration can occur via lazy or active expiration mechanisms. What matters is that requests after timeout never restore an expired session.

### Session Timeout and Cookie Expiration Differ

Server-side session timeout determines whether the session remains valid. Cookie `Max-Age`/`Expires` determines how long the browser retains the cookie. These two lifetimes do not have to be identical.

Even while the cookie still exists, the server must reject an expired Session ID. Conversely, the browser may delete a cookie before the server session expires, leaving the session alive until its TTL while the client can no longer use it.

## 12. Serializers and Session Attributes

The Redis repository must serialize session attributes. Choose a serializer suited to your data types and application upgrade strategy.

Simple values like `String`, `Integer`, and `Boolean` are usually straightforward. Complex DTOs require configured serializers that remain compatible across versions.

Avoid storing:

- Passwords or raw credentials.
- Unnecessary access tokens.
- Large JPA entities.
- Objects holding connections, file handles, or threads.
- Data with unstable class names or schemas.
- Large payloads that inflate Redis memory and latency.

Prefer storing IDs or small snapshots. Critical business data belongs in a business database; sessions should hold only state required for UX and authentication.

### Compatibility During Rolling Deployments

If old and new nodes read Redis concurrently, the serializer must remain compatible during rollout. If class definitions or type metadata change, old nodes might fail to deserialize sessions written by new nodes.

Plan an expand-contract migration or accept intentional invalidation. Never wipe all Redis sessions to fix serializer errors without evaluating user impact.

## 13. Creating a Custom ReactiveSessionRepository

In most applications, use a built-in repository such as `ReactiveRedisSessionRepository`. Only write a custom one when a specialized backend or semantics is required.

Conceptual skeleton:

~~~java
public final class CustomReactiveSessionRepository
        implements ReactiveSessionRepository<CustomSession> {

    @Override
    public Mono<CustomSession> createSession() {
        return Mono.fromSupplier(CustomSession::new);
    }

    @Override
    public Mono<CustomSession> findById(String id) {
        return store.find(id);
    }

    @Override
    public Mono<Void> save(CustomSession session) {
        return store.save(session).then();
    }

    @Override
    public Mono<Void> deleteById(String id) {
        return store.delete(id).then();
    }
}
~~~

This is pseudocode: `store` is a reactive backend API supplied by the application, and `CustomSession` must implement `Session`. This snippet will not compile verbatim without defining those types.

Registering the repository:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableSpringWebSession
class CustomWebSessionConfiguration {

    @Bean
    ReactiveSessionRepository<CustomSession> reactiveSessionRepository(
            CustomStore store
    ) {
        return new CustomReactiveSessionRepository(store);
    }
}
~~~

A custom repository must be tested independently for IDs, expiration, save, delete, serialization, concurrent updates, error propagation, and cleanup. If the backend only offers a blocking API, reconsider the technology choice or isolate blocking operations on a dedicated scheduler; never run them directly on the Netty event-loop.

## 14. Testing ReactiveSessionRepository with StepVerifier

`StepVerifier` verifies `Mono`/`Flux` signals: next values, completion, and errors.

Example test saving and loading a session:

~~~java
@Test
void savesAndReadsSession() {
    StepVerifier.create(
            repository.createSession()
                    .flatMap(session -> {
                        session.setAttribute("theme", "dark");
                        String id = session.getId();

                        return repository.save(session)
                                .then(repository.findById(id));
                    })
    )
    .assertNext(session ->
            assertThat(session.getAttribute("theme")).isEqualTo("dark"))
    .verifyComplete();
}
~~~

Deletion test:

~~~java
@Test
void deletesSession() {
    StepVerifier.create(
            repository.createSession()
                    .flatMap(session -> {
                        String id = session.getId();
                        return repository.save(session)
                                .then(repository.deleteById(id))
                                .then(repository.findById(id));
                    })
    )
    .verifyComplete();
}
~~~

The second test expects `findById` to return `Mono.empty()` after deletion. If a custom repository uses tombstones or eventual consistency, define the contract explicitly and test against the chosen semantics.

### Testing Backend Errors

Use mocks or test doubles to verify connection errors propagate as reactive errors. Never swallow errors with `onErrorResume` returning empty when empty means "session does not exist"; otherwise, Redis outages could be mistaken for anonymous requests.

## 15. Testing HTTP with WebTestClient

`WebTestClient` is the right tool for WebFlux. Do not use `MockMvc` as the primary tool for testing reactive `WebSession`.

Session creation test:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class WebSessionIntegrationTests {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void sessionAttributesSurviveAcrossRequests() {
        EntityExchangeResult<byte[]> created =
                webTestClient.post()
                        .uri("/api/session")
                        .bodyValue(new UpdateSessionRequest("dark", 3))
                        .exchange()
                        .expectStatus().isOk()
                        .expectBody()
                        .returnResult();

        ResponseCookie cookie =
                created.getResponseCookies().getFirst("SESSION");

        assertThat(cookie).isNotNull();

        webTestClient.get()
                .uri("/api/session")
                .cookie("SESSION", cookie.getValue())
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.theme").isEqualTo("dark")
                .jsonPath("$.cartCount").isEqualTo(3);
    }
}
~~~

The example assumes the cookie is named `SESSION`. If the application renames the cookie or uses a different resolver, use the configured name.

### Why Must Cookies Be Sent Manually?

An independent request does not automatically know the previous request's session. The test must extract the cookie from the first response and send it back on the next request. Otherwise, the server may create another session and the test stops verifying persistence.

### Verifying ID Rotation

- Create a session and capture the old cookie.
- Send a `change-id` request with the old cookie.
- Extract the new cookie from the response.
- Verify the new cookie value differs from the old cookie.
- Send a subsequent request with the new cookie and verify attributes remain intact.
- Send a new request with the old cookie and verify the old session is not reloaded.

### Verifying Invalidation

- Create a session.
- Keep a copy of the cookie.
- Send an `invalidate` request.
- Verify the response cookie is expired per the resolver.
- Send a new request with the old cookie.
- Verify the session no longer restores attributes or `SecurityContext`.

If an endpoint calls `getSession()` to read, it may create a new session. Design test probes that distinguish a fresh session from a session loaded via the old ID.

## 16. Testing Against Real Redis with Testcontainers

Mock repositories do not verify Redis serialization, TTLs, key namespaces, or connection behavior. Use a Redis test instance or Testcontainers for integration tests.

Configuration skeleton example:

~~~java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RedisWebSessionIntegrationTests {

    @Container
    static GenericContainer<?> redis =
            new GenericContainer<>("redis:7.4-alpine")
                    .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                () -> redis.getMappedPort(6379));
    }
}
~~~

Testcontainers configuration and package imports must match the Testcontainers version in your project. Do not treat a test container as a substitute for testing production Redis topologies; clusters, TLS, ACLs, and failover require dedicated testing.

Essential tests:

- Create and read back a session.
- Update attributes.
- Rotate Session ID.
- Invalidate.
- Expiration/TTL.
- DTO serialization.
- Two application contexts sharing Redis.
- Redis unavailability and reconnection.
- Restricted ACL users if production uses ACLs.

## 17. Testing Multiple Instances

To prove sessions are shared, you need two independent application instances sharing Redis.

Scenario:

1. Start WebFlux A and WebFlux B pointing to the same Redis endpoint.
2. Send a POST creating a session to A.
3. Capture the cookie from A's response.
4. Send a GET reading the session to B using that cookie.
5. Verify attributes are restored.
6. Update attributes on B.
7. Send a new request to A and verify the updated values per repository semantics.
8. Invalidate on B.
9. Send the old cookie to A and verify the session is no longer valid.

Do not use two `WebTestClient` instances against a single application context and claim multi-JVM testing. Start two independent server ports within the test process or run two separate application containers.

### Sticky Sessions

Sticky sessions can reduce node switches for requests, but they are not a requirement for Spring Session to share sessions. Tests must actively route requests to each node to prove the shared repository works.

### Race Conditions

Two requests concurrently reading and modifying an attribute can cause lost updates depending on save/flush mode and repository. Shared Redis does not automatically turn read-modify-write sequences into atomic operations. When data has business invariants, enforce atomicity at an appropriate database/Redis operation and test concurrency separately.

## 18. Testing Timeout and Expiration

Configure a short timeout in a test profile. After the session remains idle long enough:

- The repository no longer returns a valid session.
- WebFlux no longer restores the old `SecurityContext`.
- Protected requests require re-authentication.
- The old cookie cannot recreate the expired session.
- Physical cleanup may happen after the session becomes invalid.

Do not assert that a Redis key disappears at the exact millisecond after TTL. Test using eventual assertions with a reasonable timeout. Distinguish logical session expiration from physical key removal in Redis.

If tests use `ReactiveMapSessionRepository`, define your own cleanup and verification timing because the map repository does not provide the same expiration infrastructure as the Redis implementation.

## 19. Security and Operations

### Redis ACLs and Networking

The runtime account only needs permissions on the application's namespace and commands the repository actually executes. Never grant `+@all`, `CONFIG`, or `FLUSHALL`. Use TLS and private networks per infrastructure policy.

### Cookies

- Enable `HttpOnly` on session cookies.
- Enable `Secure` in HTTPS production.
- Choose `SameSite` matching frontend flows.
- Scope `Path` and `Domain` reasonably.
- Never write cookies or Session IDs to logs.

### Observability

Monitor:

- Redis connection errors and latency.
- Session create/read/save/delete failures.
- Active session count or aggregate memory usage.
- Expiration and cleanup behavior.
- Anomalous spikes in requests turning anonymous.
- Serialization errors.
- Connection pool saturation.

Never log session payloads or `SecurityContext`. Use non-sensitive correlation IDs.

### Graceful Degradation

If Redis is unavailable, the application needs an explicit policy. Never silently fall back to an in-memory repository in production if doing so creates inconsistent session domains across nodes. Normally, return controlled errors or apply a designed, tested resilience policy.

## 20. Common Mistakes

**Using `HttpSession` in WebFlux.**  
Use `WebSession` and `ServerWebExchange`.

**Using synchronous `SessionRepository`.**  
WebFlux requires `ReactiveSessionRepository`; never run blocking repositories on the event-loop.

**Enabling `@EnableRedisHttpSession`.**  
That is Servlet configuration. Use `@EnableRedisWebSession` or Boot reactive auto-configuration.

**Enabling `@EnableSpringWebSession` without providing a repository.**  
The annotation requires a single `ReactiveSessionRepository` bean.

**Using `ReactiveMapSessionRepository` for multiple instances.**  
The map lives inside one JVM heap, is not shared, and loses data on restart.

**Assuming `@EnableSpringWebSession` auto-configures TTL for every repository.**  
Expiration and cleanup depend on the implementation; custom repositories must handle them explicitly.

**Calling `block()` or `subscribe()` inside controllers.**  
This breaks reactive composition, can block the event-loop, or prevents the framework from managing lifecycle.

**Not forwarding cookies between requests in tests.**  
Subsequent requests will not restore the old session. Capture the response cookie and resend it explicitly.

**Testing only with `StepVerifier`.**  
`StepVerifier` does not prove HTTP cookies, `WebSessionManager`, or cross-request persistence.

**Not testing serializers.**  
Sessions might save successfully yet fail to reload after class changes.

**Confusing cookie timeout with server session timeout.**  
A cookie still existing does not mean the session is still valid; the server must check the repository.

**Mixing WebFlux and MVC starters.**  
Spring Boot may auto-configure MVC. Inspect the classpath and application type.

## 21. Practice Completion Checklist

### Project and Configuration

- `spring-boot-starter-webflux` is present.
- Spring Session Redis module/starter matches the Boot version.
- Spring Data Redis and `ReactiveRedisConnectionFactory` are present.
- Application starts in reactive mode.
- No unnecessary Servlet `HttpSession` configuration exists.
- `WebSessionManager` is created exactly once.
- Redis endpoint and namespace are configured.

### Session Lifecycle

- Create session and cookie.
- Set and read attributes across independent requests.
- Update attributes and verify persistence.
- Rotate Session ID and receive a new cookie.
- Invalidate and reject the old cookie.
- Timeout and expiration work properly.
- Serializer reads written data cleanly.

### Reactive Discipline

- Controllers return `Mono`/`Flux`.
- No `block()` calls on the request path.
- No manual `subscribe()` calls inside controllers.
- Repository I/O is non-blocking.
- Backend errors propagate as error signals.
- `StepVerifier` tests cover both success and error paths.

### Security and Cluster

- `SecurityContext` is saved in `WebSession` when using form login.
- `NoOp` repository is used only for stateless authentication.
- Logout invalidates the session.
- Two instances share Redis.
- Request to node A creates a session; node B reads it.
- Tested Redis unavailability and reconnection.
- Cookies, Session IDs, and `SecurityContext` are never logged.

## 22. Self-Check

1. Does WebFlux use `HttpSession` or `WebSession`?
2. What are the core methods of `ReactiveSessionRepository`?
3. What does `WebSessionManager` do?
4. Why does `@EnableSpringWebSession` require a `ReactiveSessionRepository` bean?
5. When should `ReactiveMapSessionRepository` be used?
6. Why is `ReactiveMapSessionRepository` unsuitable for multiple instances?
7. What components does `@EnableRedisWebSession` create?
8. Which annotation can Spring Boot auto-configuration replace?
9. Why shouldn't `@EnableRedisHttpSession` be used for WebFlux?
10. What type does `WebSession.changeSessionId()` return?
11. Why avoid calling `block()` in a controller?
12. What is `CookieWebSessionIdResolver` used for?
13. How does session timeout differ from cookie `Max-Age`?
14. Why are Testcontainers or real Redis needed for integration tests?
15. Which layers do `StepVerifier` and `WebTestClient` test?
16. How do you prove two nodes share the same session?
17. Why doesn't shared Redis automatically solve all race conditions?
18. If a custom repository uses blocking JDBC, what problems can occur?
19. Why shouldn't you automatically fall back to a map repository when Redis fails?
20. Which metrics/properties should be observed without exposing Session IDs?

### Suggested Answers

1. WebFlux uses `WebSession`.
2. `createSession`, `findById`, `save`, and `deleteById`.
3. Manages `WebSession` for `ServerWebExchange` using the underlying `ReactiveSessionRepository`.
4. The annotation requires a repository to construct `WebSessionManager`.
5. Unit tests, demos, or single-JVM local apps.
6. The map lives only in one node's heap, is not shared, and loses data on restart.
7. `WebSessionManager` backed by `ReactiveRedisSessionRepository` and `ReactiveRedisConnectionFactory`.
8. Boot's reactive Redis session auto-configuration can create `WebSessionManager`, replacing `@EnableRedisWebSession` when conditions match.
9. That annotation configures Servlet `HttpSession`.
10. `Mono<Void>`.
11. It can block the Netty event-loop and break the reactive pipeline.
12. Reading the Session ID from cookies and issuing new/expired cookies.
13. Server timeout determines session validity; cookie `Max-Age` controls how long the browser keeps the cookie.
14. Because real serialization, TTLs, connections, and repository behavior must be verified.
15. `StepVerifier` verifies reactive signals; `WebTestClient` tests HTTP, filter chains, cookies, and `WebSession` persistence.
16. Create on A, capture the cookie, and read on B via the same Redis.
17. Read-modify-write sequences can still race; atomic operations or concurrency control are needed for business invariants.
18. Blocking JDBC can stall the event-loop and degrade throughput.
19. Each node would create divergent local sessions, breaking consistency and causing authentication errors.
20. Latency, repository errors, aggregate session counts, expirations, serialization, and connection pools; never log Session IDs/cookies.

## Conclusion

To build Spring WebFlux with `ReactiveSessionRepository`, start with WebFlux and a reactive repository. For local experiments, `ReactiveMapSessionRepository` helps clarify `WebSessionManager` and lifecycle; for multi-instance production, use `ReactiveRedisSessionRepository` or another shared reactive implementation. `@EnableRedisWebSession` provides explicit configuration; Spring Boot reactive auto-configuration can replace the annotation when dependencies and conditions match.

Controllers should operate through `WebSession` and return `Mono`/`Flux`, avoiding `HttpSession`, synchronous `SessionRepository`, `block()`, or blocking JDBC on the event-loop. Testing must combine `StepVerifier` for the repository and reactive context, `WebTestClient` for cookies and HTTP lifecycles, real Redis for serialization/TTLs, and two-instance tests to prove session sharing. Consider the practice complete once creation, reading, ID rotation, invalidation, timeout, `SecurityContext`, and multi-node behavior are all verified against a real repository.

## Official Documentation

- [Spring Session WebSession integration](https://docs.spring.io/spring-session/reference/web-session.html)
- [Spring Session API: ReactiveSessionRepository](https://docs.spring.io/spring-session/reference/api.html)
- [Spring Session Redis configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Boot Spring Session](https://docs.spring.io/spring-boot/reference/web/spring-session.html)
- [Spring Boot Reactive Web Applications](https://docs.spring.io/spring-boot/reference/web/reactive.html)
- [Spring Framework WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html)
