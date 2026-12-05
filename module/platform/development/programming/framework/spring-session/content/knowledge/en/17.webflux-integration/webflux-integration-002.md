# `WebSessionManager`, `WebSessionStore`, and Integration Points

Spring WebFlux manages sessions through the reactive `WebSession` API, which differs from the Servlet `HttpSession` API commonly used in Spring MVC. When integrating Spring Session into WebFlux, the three components to understand are `WebSessionManager`, which coordinates the session lifecycle for a request, `WebSessionStore`, which defines how sessions are created, retrieved, and removed, and Spring Session's reactive repository, which persists data to a shared store such as Redis.

This difference is not just an API rename. WebFlux processes requests in a reactive model, so loading and saving sessions must be represented with `Mono` without blocking the event loop. Spring Session provides an adapter to connect `ReactiveSessionRepository` to `WebSessionStore`, allowing the application to keep using `WebSession` while session data is shared across multiple instances.

## 1. Distinguishing WebFlux sessions from Servlet sessions

Spring MVC on Servlet uses `HttpSession`, `SessionRepositoryFilter`, and a synchronous `SessionRepository`. WebFlux uses `WebSession`, `WebSessionManager`, and `WebSessionStore`, with operations returning reactive types.

| Component | Servlet stack | WebFlux stack |
|---|---|---|
| Application session API | `HttpSession` | `WebSession` |
| Session coordinator | `SessionRepositoryFilter` | `WebSessionManager` |
| Web storage contract | `SessionRepository` | `WebSessionStore` |
| Spring Session repository | `SessionRepository<S>` | `ReactiveSessionRepository<S>` |
| ID resolver | `HttpSessionIdResolver` | `WebSessionIdResolver` |
| Processing model | Synchronous per Servlet request | Reactive, typically returning `Mono` |
| Redis integration | `@EnableRedisHttpSession` | `@EnableRedisWebSession` |

Do not configure `@EnableRedisHttpSession` for a pure WebFlux application. That annotation enables Servlet and `HttpSession` infrastructure. For WebFlux, use the corresponding reactive configuration and a repository implementing `ReactiveSessionRepository`.

```mermaid
flowchart TD
    C[WebFlux request] --> M[WebSessionManager]
    M --> ID[WebSessionIdResolver]
    ID -->|session ID| STORE[WebSessionStore]
    STORE --> ADAPTER[SpringSessionWebSessionStore]
    ADAPTER --> REPO[ReactiveSessionRepository]
    REPO --> REDIS[(Redis)]
    STORE --> WS[WebSession]
    WS --> APP[WebFlux handler / controller]
    APP --> WS
    WS --> STORE
```

WebFlux does not require the application to switch to a completely different business model for sessions. It changes the API and execution model so sessions can be loaded, updated, and saved without blocking the reactive processing stream.

## 2. What is `WebSession`?

`WebSession` is Spring WebFlux's abstraction for a session bound to a request. It provides an ID, an attribute map, creation/access timestamps, maximum idle time, and operations to save or terminate the session.

Commonly used operations:

- `getId()`: get the current session ID.
- `getAttributes()`: access the map of session attributes.
- `getCreationTime()` and `getLastAccessTime()`: retrieve session timing information.
- `getMaxIdleTime()` / `setMaxIdleTime(...)`: read or set the maximum idle interval.
- `isStarted()` and `isExpired()`: check lifecycle status.
- `save()`: save the session via the reactive API, returning `Mono<Void>`.
- `invalidate()`: invalidate the session, returning `Mono<Void>`.
- `changeSessionId()`: change the session identifier via the reactive API.

An application can receive `WebSession` in a handler or controller and manipulate attributes:

```java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

@RestController
class CartController {

    @PostMapping("/cart/start")
    Mono<String> start(WebSession session) {
        session.getAttributes().put("cart.reference", "cart-2048");
        session.getAttributes().put("cart.step", 1);
        return Mono.just("Cart context created");
    }
}
```

This snippet updates attributes in the session. WebFlux manages when the session is committed and saved via `WebSessionManager`; in application code, you do not need to call the repository directly to save each attribute. For flows that need explicit control over save timing, you can use `session.save()` and chain that `Mono` into the reactive pipeline instead of calling it and discarding the result.

## 3. `WebSessionManager` coordinates requests

`WebSessionManager` is the contract WebFlux uses to obtain a `WebSession` for a `ServerWebExchange`. Its primary method is:

```java
Mono<WebSession> getSession(ServerWebExchange exchange);
```

The manager handles tasks at the HTTP boundary:

1. Reading the session ID from the request using `WebSessionIdResolver`.
2. Asking the store to look up the session by ID.
3. If no valid session exists, providing a new session when the application needs to create one.
4. Providing `WebSession` to handlers/controllers via argument resolution.
5. When the response completes, coordinating session saving or expiring the client-side ID when needed.

WebFlux includes `DefaultWebSessionManager` as its default implementation. It can be configured with a `WebSessionStore` and a `WebSessionIdResolver`. Without Spring Session, the default store may keep sessions in process memory. When sessions must be shared across multiple instances, replace it with a store backed by a shared repository.

The manager is the request coordinator; it does not define Redis or JDBC structures itself. Storage belongs to the store and repository.

## 4. `WebSessionStore` defines WebFlux-side storage operations

`WebSessionStore` is the storage contract used by `WebSessionManager`. Its core operations are expressed reactively:

| Method | Role |
|---|---|
| `createWebSession()` | Create a new `WebSession`, returning `Mono<WebSession>` |
| `retrieveSession(id)` | Find a session by ID, returning `Mono<WebSession>` |
| `removeSession(id)` | Delete a session by ID, returning `Mono<Void>` |

`WebSessionStore` works with the `WebSession` abstraction. It does not require controllers to know the concrete session type or how attributes are serialized. A store implementation can forward these operations to a Spring Session repository.

If you write your own `WebSessionStore`, you must properly handle ID generation, timeouts, attribute persistence, session deletion, and invalidation states. Do not merely implement the three methods to satisfy compilation; ensure correct behavior when a new session has not yet been saved, when a request completes, when a session expires, or when multiple requests access the same ID concurrently.

## 5. `ReactiveSessionRepository` is Spring Session's storage contract

Spring Session defines `ReactiveSessionRepository<S extends Session>` for stores with a reactive API. Typical operations include:

| Method | Return type | Role |
|---|---|---|
| `createSession()` | `Mono<S>` | Create a new session |
| `save(session)` | `Mono<Void>` | Save session state |
| `findById(id)` | `Mono<S>` | Find a session by ID; completes empty if absent |
| `deleteById(id)` | `Mono<Void>` | Delete a session by ID |

The difference from synchronous `SessionRepository` is that data store access operations are represented as publishers. Callers must subscribe through the reactive chain; nothing happens if a `Mono` is created and discarded.

Example illustrating repository operations at the infrastructure layer:

```java
import org.springframework.session.MapSession;
import org.springframework.session.ReactiveSessionRepository;
import reactor.core.publisher.Mono;

class SessionLookupService {
    private final ReactiveSessionRepository<MapSession> repository;

    SessionLookupService(ReactiveSessionRepository<MapSession> repository) {
        this.repository = repository;
    }

    Mono<MapSession> find(String sessionId) {
        return repository.findById(sessionId);
    }

    Mono<Void> remove(String sessionId) {
        return repository.deleteById(sessionId);
    }
}
```

The `MapSession` type here only illustrates the generic parameter; an actual Redis repository may use its own session type. In typical applications, controllers should use `WebSession`, while direct repository calls are meant for adapters, administrative tasks, or intentional infrastructure code.

## 6. The `SpringSessionWebSessionStore` adapter

Spring Session provides `SpringSessionWebSessionStore` to connect `ReactiveSessionRepository` to `WebSessionStore`. This adapter translates between the WebFlux API and Spring Session's session abstraction.

```mermaid
flowchart LR
    WM[WebSessionManager] --> WSS[WebSessionStore]
    WSS --> AD[SpringSessionWebSessionStore]
    AD --> R[ReactiveSessionRepository]
    R --> D[(Reactive data store)]
```

The adapter avoids having to write a custom bridge class for each application. `WebSessionManager` continues working with `WebSession`; the Spring Session repository continues working with `Session`. The adapter handles mapping operations and state between the two abstractions.

When manually configuring WebFlux with a reactive repository, you can configure the manager to use this store. The following example illustrates the wiring structure; the generic session type must match the actual repository implementation:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.MapSession;
import org.springframework.session.ReactiveSessionRepository;
import org.springframework.session.web.server.SpringSessionWebSessionStore;
import org.springframework.web.server.session.DefaultWebSessionManager;
import org.springframework.web.server.session.WebSessionManager;

@Configuration
class WebSessionConfiguration {

    @Bean
    WebSessionManager webSessionManager(
            ReactiveSessionRepository<MapSession> repository) {
        DefaultWebSessionManager manager = new DefaultWebSessionManager();
        manager.setSessionStore(new SpringSessionWebSessionStore<>(repository));
        return manager;
    }
}
```

This example illustrates how to wire the abstractions together; in a real application, the repository bean must be provided by the corresponding integration module and type `S` must match that repository's session type. If an annotation or auto-configuration already creates a `WebSessionManager` and store, do not declare a second conflicting manager.

## 7. Identifier resolver: `WebSessionIdResolver`

`WebSessionIdResolver` governs how session IDs are read from requests and emitted or expired in responses. This is the client-facing boundary, decoupled from where sessions are stored.

Resolver operations include:

- `resolveSessionIds(exchange)`: read the list of IDs from the request.
- `setSessionId(exchange, id)`: write the new ID to the response.
- `expireSession(exchange)`: instruct the client to delete or expire the ID.

WebFlux provides cookie-based resolvers such as `CookieWebSessionIdResolver` and header-based resolvers such as `HeaderWebSessionIdResolver`. For browsers, cookies are usually the right choice; for API clients that manage headers themselves, a header resolver is an option.

Example of configuring a cookie resolver:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class WebSessionIdConfiguration {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver = new CookieWebSessionIdResolver();
        resolver.addCookieInitializer(builder -> builder
                .name("APPSESSION")
                .path("/")
                .httpOnly(true)
                .secure(true)
                .sameSite("Lax"));
        return resolver;
    }
}
```

Cookie configuration APIs may vary across Spring Framework versions. In production, use HTTPS and configure `Secure`, `HttpOnly`, `SameSite`, domain, and path appropriately. If running behind a reverse proxy, only trust forwarded headers from trusted proxies.

The resolver does not store sessions and does not authenticate users. A session ID remains a credential that grants access to the session; never put it in URLs, logs, or analytics.

## 8. Enabling Spring Session for WebFlux with Redis

With WebFlux and Redis, use Spring Session's reactive integration. Traditional Java configuration typically uses `@EnableRedisWebSession`; Servlet configuration uses `@EnableRedisHttpSession`, which is a different model.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
class RedisWebSessionConfiguration {
    // RedisConnectionFactory is provided by Spring Data Redis.
}
```

The annotation enables the reactive Redis repository and corresponding WebFlux infrastructure according to the Spring Session version. The application needs the Redis integration dependency, Spring Data Redis, and a suitable Redis client. When using Spring Boot, reactive auto-configuration can provide part of the infrastructure; verify the exact conditions and properties for the Boot version in use.

Do not mix Servlet and WebFlux Redis configurations in the same application without a clear architecture. An application having both `DispatcherServlet` and WebFlux may have multiple application contexts and two kinds of session APIs; clearly determine which requests use which stack and avoid registering duplicate filters/managers.

### Timeout and namespace

You can configure the maximum inactive interval and Redis namespace to separate applications/environments. Boot property names or annotation attributes depend on the version. Every instance of the same application must use the same namespace and compatible configuration to share sessions.

Server-side session TTL and client-side cookie expiration are two separate concepts. A cookie that still exists does not guarantee the session still exists in Redis; requests carrying an expired ID are treated as having no valid session.

## 9. Integration point with Spring Security WebFlux

Spring Security WebFlux works with `WebFilter` and a reactive security context. When `SecurityContext` needs to be stored in the session, the security repository mechanism must use the same `WebSession` that WebFlux manages.

`WebSessionServerSecurityContextRepository` is one option for storing `SecurityContext` in `WebSession`. Therefore, properly configuring `WebSessionManager`, the store, and the resolver directly affects the ability to preserve login state across requests.

Points to verify:

- WebFlux session infrastructure is configured before processing secured requests.
- `WebSessionManager` uses a store backed by the shared reactive repository.
- The security context repository saves into the right `WebSession`.
- Logout invalidates the session and clears the security context as configured.
- The cookie/header resolver issues and expires IDs properly.
- Multiple instances share the same Redis instance and namespace.

Avoid storing a separate copy of `SecurityContext` in an ad-hoc cache alongside `WebSession`; that easily creates two inconsistent sources of authentication state. If using stateless token authentication, explicitly decide whether `WebSession` is needed at all.

## 10. Reactive means not blocking the event loop

WebFlux is designed to handle many concurrent requests with a limited number of threads. If a session operation calls synchronous JDBC or a blocking Redis client directly on the event loop, a request can block other requests and increase latency across the entire application.

Principles to uphold:

- Use `ReactiveSessionRepository` and a reactive driver when an appropriate integration is available.
- Do not call `block()` in reactive controllers, handlers, or filters.
- Do not call `Thread.sleep()` or blocking JDBC directly on the event loop.
- Do not manually subscribe inside a service and drop the publisher from the returned chain.
- Chain save/delete operations onto `Mono`/`Flux` so the framework manages subscription and errors.
- If a blocking API must be called, isolate it on a suitable scheduler such as `boundedElastic` and carefully evaluate load limits; this is a bridge, not a way to turn a blocking store into a truly reactive one.

Spring Session JDBC is a synchronous integration based on JDBC `DataSource`; do not assume it automatically provides a `ReactiveSessionRepository` for WebFlux. If end-to-end reactive WebFlux is required, choose a supported reactive repository or build a proper adapter for a reactive data store. Do not place `JdbcTemplate` directly inside a `WebSessionStore` and invoke it on the event loop.

## 11. Saving and invalidating sessions in a reactive chain

In a WebFlux controller, attribute modifications can be made directly on `WebSession`, while `save()` and `invalidate()` return publishers. When performing logout, return the publisher so WebFlux handles the lifecycle properly:

```java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

@RestController
class ReactiveLogoutController {

    @PostMapping("/api/logout")
    Mono<Void> logout(WebSession session) {
        return session.invalidate();
    }
}
```

Do not call `session.invalidate()` and ignore the returned `Mono<Void>`; without a subscription, the reactive operation may never execute. In a Spring Security application, use the configured logout flow to clear `SecurityContext`, invalidate the session, and handle cookies/headers consistently.

If you need to save early before completing the response, chain `session.save()`:

```java
return session.save()
        .then(Mono.just("Session saved"));
```

Only save early when there is a reason. Saving a session multiple times within a single request can increase I/O; understand the flush/save behavior of the chosen repository.

## 12. Concurrent requests and consistency limits

A single `WebSession` can be used by multiple concurrent requests, such as two browser tabs sending requests at the same time. Each request may load its own copy of the session, modify attributes, and save. A reactive repository does not automatically turn the entire read-modify-write sequence into an atomic transaction.

For example, two requests both read `cart.quantity = 1`; one increments it to 2 and the other increments it to 3. If both write the full state, the final value can depend on save order. This is a session data concurrency issue that is not solved merely by using `Mono`.

To reduce risk:

- Do not store critical transactional data or counters requiring atomic updates in the session.
- Put authoritative data into a business database with appropriate transactions, optimistic locking, or atomic operations.
- Keep session attributes small and separate rarely changing fields if the repository supports granular updates.
- Test multiple concurrent requests sharing a session, logout racing with update requests, and session ID rotation.
- Define behavior when a session is deleted while another request is mid-flight.

If a request has already loaded a session before another request invalidates it, the in-flight request may still hold an in-memory copy of the data. Invalidation does not cancel threads/requests that have already started. For sensitive operations, verify authentication status and permissions at the moment the business action executes.

## 13. Testing WebFlux sessions

Tests need to exercise the WebFlux stack, not just unit-test the repository. `WebTestClient` can send requests, retain cookies, and verify session state across multiple calls.

An integration test suite should cover:

1. Sending an initial request without a session ID and setting an attribute.
2. Verifying the response emits the session ID cookie or header according to the resolver.
3. Sending a subsequent request with the same ID and verifying the attribute is reloaded.
4. Sending a request updating the attribute and confirming the next request reads the change.
5. Calling logout/invalidate and verifying the old ID does not restore the session.
6. Verifying `WebSessionIdResolver` expires the cookie/header with the proper scope.
7. Creating a session on instance A and reading it on instance B backed by the same repository.
8. Testing Redis timeouts, connection drops, and repository latency.
9. Sending concurrent requests sharing the same session to observe update behavior.
10. Confirming there are no blocking calls on the event loop in the session handling path.

Example guide using `WebTestClient`:

```java
import static org.springframework.test.web.reactive.server.WebTestClient.bindToApplicationContext;

import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

class WebSessionIntegrationTest {
    WebTestClient client(ApplicationContext context) {
        return bindToApplicationContext(context)
                .configureClient()
                .build();
    }
}
```

This snippet only illustrates creating the client; real tests must configure the application context, test endpoints, and a cookie jar or pass cookies from one response to the next request. With Redis, use a dedicated test instance and separate namespace to avoid affecting non-test data.

## 14. Common integration pitfalls

| Symptom | Possible cause | How to check |
|---|---|---|
| New session on every request | Cookie/header not sent back, misconfigured resolver, or unshared manager/store | Inspect `Set-Cookie`, request cookies, and `WebSessionIdResolver` |
| Cannot inject `WebSession` | Application is running on Servlet stack or WebFlux configuration is incomplete | Check web application type and WebFlux context |
| Repository type mismatch with reactive API | Using synchronous `SessionRepository` instead of `ReactiveSessionRepository` | Check the injected repository interface |
| Requests stalling across the board | Blocking JDBC/client call on the event loop | Search for `block()`, `JdbcTemplate`, or blocking I/O in reactive chains |
| Login does not persist across requests | Security context repository and `WebSessionManager` do not use the same session | Check Spring Security WebFlux configuration |
| Logout happens but cookie is still sent | Resolver does not expire the cookie properly or frontend retains old header | Inspect response and client-side ID clearing mechanism |
| Another instance cannot see session | Different Redis/namespace/serialization settings | Compare configuration across all instances |
| Attribute updates are lost | Concurrent requests overwriting or save publisher not chained | Check concurrency and reactive chains |

## 15. Checklist for selecting and configuring integration points

- Application genuinely uses WebFlux and the `WebSession` API.
- A `WebSessionManager` is configured with an appropriate `WebSessionStore`.
- The store uses `SpringSessionWebSessionStore` or a compatible implementation.
- The repository implements `ReactiveSessionRepository` and uses a non-blocking client.
- `@EnableRedisWebSession` is used for WebFlux Redis; do not confuse it with the Servlet annotation.
- `WebSessionIdResolver` is configured with the right cookie/header, domain, path, and security attributes.
- Spring Security WebFlux stores `SecurityContext` in the right `WebSession` if using session-based authentication.
- All instances share the same repository, namespace, serialization, and timeout.
- Creation, reading, updating, logout, expiration, concurrency, and failover are tested.
- No blocking I/O or `block()` calls are made on the event loop.

`WebSessionManager` coordinates how WebFlux obtains and terminates sessions; `WebSessionStore` provides session creation, lookup, and removal operations; `SpringSessionWebSessionStore` connects the store to Spring Session's `ReactiveSessionRepository`. When these components are configured consistently with the resolver and Spring Security WebFlux, an application can maintain shared session state across multiple instances while preserving reactive processing without blocking the event loop.
