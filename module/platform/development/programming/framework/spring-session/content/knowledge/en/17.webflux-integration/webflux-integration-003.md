# SpringSessionWebSessionStore and ReactiveSessionRepository

Spring WebFlux manages sessions through the `WebSession` API. When sessions need to be shared across multiple instances, Spring Session provides an integration layer to replace WebFlux's default storage with a shared repository. The two core components of this integration are `SpringSessionWebSessionStore` and `ReactiveSessionRepository`.

`ReactiveSessionRepository` is responsible for creating, finding, saving, and deleting `Session` objects reactively. `SpringSessionWebSessionStore` is the adapter connecting that repository to Spring WebFlux's `WebSessionStore` contract: it translates the `Session` objects managed by the repository into the `WebSession` used by WebFlux and controllers.

Thanks to this boundary, controllers continue working with `WebSession`, while Spring Session and the repository determine whether data is stored in Redis or another reactive store. The application does not need to manually read cookies, query Redis directly, or convert each session attribute in every handler.

## Objectives

After this lesson, you can:

- Distinguish `WebSession`, `Session`, `WebSessionStore`, and `ReactiveSessionRepository`.
- Explain the role of `SpringSessionWebSessionStore` in WebFlux integration.
- Understand the reactive contract of repository methods.
- Enable the integration using `@EnableSpringWebSession` or `@EnableRedisWebSession`.
- Distinguish an in-memory repository from a repository shared across multiple instances.
- Avoid calling blocking APIs in reactive processing flows.
- Test the session lifecycle using `WebTestClient` and a real repository.

## 1. Why does WebFlux need a separate integration?

Servlet applications typically use `HttpSession` and filters to replace the container's session. WebFlux uses a reactive model and the `WebSession` API, so Spring Session provides an integration mechanism tailored to this architecture.

The goal is for WebFlux to keep providing `WebSession` to handlers while session data is stored by a Spring Session repository. When the repository resides in a shared Redis instance, a request on instance A can create a session and a subsequent request on instance B can reload that session using the same session ID.

WebFlux does not need to know the Redis structure, key names, or how attributes are serialized. It only needs a `WebSessionManager` configured with an appropriate store.

## 2. Role of each component

| Component | Role | Key APIs |
|---|---|---|
| `WebSession` | Session API used by WebFlux handlers | Read/write attributes, inspect ID and timeout, invalidate |
| `Session` | Spring Session's web-framework-independent session model | ID, timestamps, timeout, and attributes |
| `WebSessionManager` | Coordinates resolving session IDs and obtaining sessions for requests | Create or retrieve `WebSession` |
| `WebSessionIdResolver` | Reads session IDs from requests and writes/clears IDs in responses | Cookie or header |
| `WebSessionStore` | Spring WebFlux SPI for creating, finding, updating access time, and removing `WebSession` | `createWebSession`, `retrieveSession`, `updateLastAccessTime`, `removeSession` |
| `SpringSessionWebSessionStore` | Adapter implementing `WebSessionStore` using Spring Session | Wraps `Session` as `WebSession` |
| `ReactiveSessionRepository` | Reactive storage contract for `Session` objects | `createSession`, `findById`, `save`, `deleteById` |

You can visualize the layers by dependency direction:

~~~text
WebFlux handler
      |
      v
   WebSession
      |
      v
WebSessionManager
      |
      v
SpringSessionWebSessionStore
      |
      v
ReactiveSessionRepository
      |
      v
Redis / Map / custom reactive repository
~~~

`SpringSessionWebSessionStore` is not a storage repository. It translates between the two APIs. `ReactiveSessionRepository` is the abstraction that actually performs operations against the data store.

## 3. What does SpringSessionWebSessionStore do?

`SpringSessionWebSessionStore<S extends Session>` resides in the package:

~~~java
org.springframework.session.web.server.session
~~~

This class implements `WebSessionStore` and accepts a `ReactiveSessionRepository<S>` in its constructor:

~~~java
SpringSessionWebSessionStore<S extends Session>
        implements WebSessionStore {

    public SpringSessionWebSessionStore(
            ReactiveSessionRepository<S> reactiveSessionRepository) {
        // The repository is used to load and save Sessions.
    }
}
~~~

This is an abbreviated signature illustrating the relationship between the two abstractions, not the full framework class source code. In typical applications, you do not need to instantiate this adapter manually. Spring Session configuration connects the repository to WebFlux and registers `WebSessionManager`.

Store operations correspond to the session lifecycle:

| Store method | Responsibility |
|---|---|
| `createWebSession()` | Ask the repository to create a `Session`, then wrap it as a `WebSession` |
| `retrieveSession(sessionId)` | Find the `Session` by ID and adapt it to `WebSession`; empty result if no matching session exists |
| `updateLastAccessTime(session)` | Update the session's last accessed time and return the managed session |
| `removeSession(sessionId)` | Ask the repository to delete the session by ID |

The adapter must also preserve WebFlux semantics: save/retrieval operations are represented by `Mono`, without blocking the event loop waiting for database results.

## 4. ReactiveSessionRepository is the storage contract

`ReactiveSessionRepository<S extends Session>` belongs to the package:

~~~java
org.springframework.session
~~~

This interface defines four operations:

| Method | Return type | Meaning |
|---|---|---|
| `createSession()` | `Mono<S>` | Create a new `Session` object that can be saved by the repository |
| `findById(String id)` | `Mono<S>` | Find a session by ID; if absent, the publisher completes without emitting a value |
| `save(S session)` | `Mono<Void>` | Save a session created or loaded from that same repository |
| `deleteById(String id)` | `Mono<Void>` | Delete a session by ID; if not found, may complete without error |

`Mono` represents an asynchronous result of at most one element. A publisher normally performs work only when subscribed to through the framework's reactive chain. Therefore, do not call `block()` in a controller or handler to wait for the repository to finish.

A repository can optimize by returning a `Session` that tracks changes. When `save` is called, the implementation writes only the modified data instead of serializing and writing the entire session. Some implementations may persist changes immediately during updates, so `save` may have little extra work to do.

An important rule is to use the `Session` created or returned by the repository. Do not create an arbitrary `Session` object yourself and pass it to the repository if the implementation requires tracking internal metadata or changes.

## 5. Processing flow of a request

When a request carrying a session cookie arrives at WebFlux, the components collaborate as follows:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant M as WebSessionManager
    participant I as WebSessionIdResolver
    participant W as SpringSessionWebSessionStore
    participant R as ReactiveSessionRepository
    participant H as WebFlux Handler
    C->>M: Request with session cookie
    M->>I: Read session ID from request
    I-->>M: Session ID or no ID
    M->>W: retrieveSession(session ID)
    W->>R: findById(id)
    R-->>W: Session or empty result
    W-->>M: WebSession
    M-->>H: Provide WebSession for the request
    H->>H: Read/write attributes
    H-->>M: Complete reactive processing
    M->>W: Save changes or remove session
    W->>R: save(session) or deleteById(id)
    R-->>W: Complete Mono
    W-->>M: Complete store operation
    M->>I: Update or expire session ID if needed
    I-->>C: Response with Set-Cookie if needed
~~~

The diagram shows the conceptual flow. The exact timing of cookie emission, session start, and saving changes depends on `WebSession` state, the resolver, and the repository. A request does not necessarily create or save a new session if the handler does not use the session.

## 6. Enabling generic integration with @EnableSpringWebSession

If the application already has a `ReactiveSessionRepository`, you can use `@EnableSpringWebSession` to register `WebSessionManager` for WebFlux.

Example with an in-memory repository:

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
public class WebFluxSessionConfiguration {

    @Bean
    ReactiveSessionRepository<MapSession> reactiveSessionRepository() {
        return new ReactiveMapSessionRepository(
                new ConcurrentHashMap<>());
    }
}
~~~

`@EnableSpringWebSession` imports the WebFlux integration configuration. That configuration looks up a `ReactiveSessionRepository` bean and creates a `WebSessionManager` bean named `webSessionManager`. The manager uses `SpringSessionWebSessionStore` to adapt repository sessions into `WebSession`.

`ReactiveMapSessionRepository` stores sessions in a `Map`. This is useful for tests or single-process examples. Data lives in JVM memory, is lost on restart, and is not shared across multiple instances. Do not use this repository as the shared session store for a production cluster.

The generic annotation does not automatically create all session expiration infrastructure. Cleanup and expiration depend on the repository implementation. When using a custom or in-memory repository, the application must understand how expired sessions are detected and cleaned up.

## 7. Using Redis for sessions shared across multiple instances

For WebFlux applications needing shared sessions, you can use `@EnableRedisWebSession`. This annotation configures a Redis-backed reactive repository and registers `WebSessionManager` for WebFlux.

Configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.ReactiveRedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration(proxyBeanMethods = false)
@EnableRedisWebSession
public class RedisWebFluxSessionConfiguration {

    @Bean
    ReactiveRedisConnectionFactory redisConnectionFactory() {
        return new LettuceConnectionFactory();
    }
}
~~~

This example uses Lettuce and default connection settings. In a real application, configure host, port, TLS, authentication, database, timeouts, and connection pooling per environment. When Spring Boot already auto-configures `ReactiveRedisConnectionFactory`, do not create a second bean unless you need to change how connections are established.

Dependencies must include Spring WebFlux, Spring Session Data Redis, and reactive Spring Data Redis components compatible with your project's Spring Boot/Spring Session version. Use Spring Boot's dependency management to keep library versions aligned.

`@EnableRedisWebSession` automatically configures the repository and `webSessionManager`. Do not simultaneously declare `@EnableSpringWebSession` alongside a Redis repository without a clear custom configuration; both annotations aim to configure `WebSessionManager` and can create competing beans.

When multiple instances connect to a shared Redis instance, a session created on instance A can be reloaded by instance B. All nodes must agree on the Redis namespace, serializer, timeout, resolver, and cookie security policy.

## 8. Using WebSession in reactive handlers

WebFlux controllers typically obtain the session via `ServerWebExchange.getSession()`. This method returns `Mono<WebSession>`, so operations on the session must stay within the reactive chain:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class PreferenceController {

    @GetMapping("/preferences")
    public Mono<String> preferences(ServerWebExchange exchange) {
        return exchange.getSession()
                .map(session -> {
                    String theme = session.getAttribute("theme");
                    if (theme == null) {
                        theme = "light";
                    }

                    session.getAttributes().put("theme", theme);
                    return "Theme: " + theme;
                });
    }
}
~~~

This example reads and writes a small attribute. Saving `WebSession` is coordinated by WebFlux/Spring Session along with the request lifecycle; controllers do not need to call `ReactiveSessionRepository.save` themselves.

To invalidate a session:

~~~java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.server.WebSession;

@PostMapping("/logout")
public Mono<Void> logout(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(WebSession::invalidate);
}
~~~

In a Spring Security application, use the configured logout flow to clear `SecurityContext` and run associated handlers. The example above only illustrates the `WebSession` invalidation operation.

Do not call `block()` or manually call `subscribe()` inside a controller:

~~~java
// Avoid in WebFlux handlers:
WebSession session = exchange.getSession().block();
~~~

`block()` can block the event loop and reduce concurrency. Manually calling `subscribe()` also detaches work from the request lifecycle, making it hard for the framework to track errors and completion. Return `Mono` or `Flux` so the framework coordinates subscription.

## 9. Session ID resolvers and cookies

`ReactiveSessionRepository` does not read cookies itself. Extracting the session ID from requests and emitting the ID back to clients is the responsibility of `WebSessionIdResolver`, typically a cookie resolver in web applications.

`WebSessionManager` coordinates the resolver with the store:

1. The resolver reads the ID from a cookie or header.
2. The manager asks the store to find the session by ID.
3. If not found or no ID is present, the manager can create a new session when a handler needs one.
4. When a session starts or its ID changes, the resolver emits the appropriate cookie.
5. When a session is invalidated, the resolver emits an expired cookie.

You can provide a `WebSessionIdResolver` bean to customize the cookie name and security attributes. Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Bean
WebSessionIdResolver webSessionIdResolver() {
    CookieWebSessionIdResolver resolver =
            new CookieWebSessionIdResolver();
    resolver.setCookieName("APPSESSION");
    resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .httpOnly(true)
            .secure(true)
            .sameSite("Lax"));
    return resolver;
}
~~~

This configuration snippet can be placed alongside your Spring Session WebFlux configuration. In local environments running plain HTTP, the `Secure` attribute needs to be adjusted per profile; production must use HTTPS and `Secure` cookies. `SameSite` should match how frontend/backend communicate, while still maintaining proper CSRF protection.

## 10. Reactive means the repository is non-blocking

The name `ReactiveSessionRepository` does not merely mean its methods return `Mono`. Implementations must perform I/O in a manner compatible with the reactive model so as not to block the WebFlux event loop.

Available implementations include:

- `ReactiveMapSessionRepository`: stores sessions in a `Map`, useful for tests and single-process apps.
- `ReactiveRedisSessionRepository`: stores sessions via reactive Spring Data Redis.
- `ReactiveRedisIndexedSessionRepository`: reactive Redis repository adding principal-based indexing in supported versions.

No standard blocking JDBC repository becomes reactive simply by changing its return type to `Mono`. If an application needs reactive SQL, consider R2DBC and a compatible `ReactiveSessionRepository` implementation. If calling a blocking API is unavoidable, isolate the work on an appropriate scheduler and carefully evaluate load, connection pools, cancellation, and timeouts; do not run blocking JDBC directly on the event loop.

Incorrect example:

~~~java
public Mono<MySession> findById(String id) {
    // Blocking JDBC runs immediately on the calling thread.
    MySession session = jdbcTemplate.queryForObject(...);
    return Mono.just(session);
}
~~~

`Mono.just` does not make the JDBC operation above asynchronous. The SQL statement has already executed before `Mono` is returned.

## 11. Requirements when implementing a custom ReactiveSessionRepository

Write a custom repository only when built-in implementations do not meet storage requirements. An implementation must ensure:

- `createSession()` generates a unique ID and returns a `Session` that can be saved by that same repository.
- `findById()` returns an empty `Mono` when the ID does not exist or the session has expired according to policy.
- `save()` persists metadata and attributes, updating access time and expiration appropriately.
- `deleteById()` deletes the session and related auxiliary data.
- I/O operations do not block the event loop.
- Storage errors are emitted as error signals, not swallowed or silently turned into an empty session.
- Attribute changes are handled safely when multiple requests access the session concurrently.
- Serialization is versioned and compatible across instances.

`createSession()` should create an object capable of tracking changes so the repository can write deltas if appropriate. This reduces the data that must be serialized and updated, especially when sessions hold many attributes.

The repository must also clearly define how expiration is handled. The base interface does not automatically define a cleanup scheduler for all implementations. Redis has TTL and its own expiration mechanism; in-memory or custom store repositories must provide their own way to detect and purge expired sessions.

## 12. Timeouts and session lifecycle

`Session` provides creation time, last accessed time, and maximum inactive interval. `SpringSessionWebSessionStore` translates those values to `WebSession` semantics.

When a request uses a session, the last accessed time must be updated. Once a session exceeds its inactivity interval, the repository should no longer return it as an active session. Physical deletion may occur immediately or through cleanup/TTL depending on the implementation.

Do not confuse:

- Cookie lifetime: how long the browser keeps the session ID cookie.
- Session inactivity timeout: the idle period before the session expires on the server.
- Cleanup schedule: when the repository purges expired data from storage.

These three milestones are related but not identical. A cookie still being present does not prove the session in the repository is still valid.

## 13. Integration testing WebFlux and the repository

Test through HTTP to verify the entire path from cookie to repository, rather than calling only a single repository method directly.

Basic scenarios:

| Scenario | Expected result |
|---|---|
| First request without a session cookie | Handler obtains a new session when needed; response emits a session ID |
| Subsequent request sending a valid cookie | WebFlux reloads the same session and reads previous attributes |
| Handler modifies attributes | Next request reads the updated value |
| Invalidate session | Repository deletes or invalidates the session; response expires the cookie |
| Resending the old cookie | Repository does not return the deleted/expired session |
| Session exceeds timeout | New request cannot use the expired session |
| Two instances sharing Redis | Session created on instance A is readable on instance B |
| Redis unavailable | Request receives an error per policy; error is observable and not silently turned into a new session |

Conceptual test example with `WebTestClient`:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class WebSessionIntegrationTests {

    @Autowired
    WebTestClient client;

    @Test
    void sessionAttributeIsAvailableOnNextRequest() {
        EntityExchangeResult<String> first = client.get()
                .uri("/preferences")
                .exchange()
                .expectStatus().isOk()
                .expectHeader().exists("Set-Cookie")
                .expectBody(String.class)
                .returnResult();

        String setCookie = first.getResponseHeaders()
                .getFirst("Set-Cookie");

        // Extract the cookie pair per test policy, then send it back in the next request.
        client.get()
                .uri("/preferences")
                .header("Cookie", extractCookiePair(setCookie))
                .exchange()
                .expectStatus().isOk();
    }
}
~~~

This is an illustrative skeleton; `extractCookiePair` is a test helper you need to implement to strip `Path`, `HttpOnly`, and `SameSite` attributes from the `Set-Cookie` header. In real tests, you can use an HTTP client's cookie store or an appropriate `WebTestClient` builder to manage cookies.

When using Redis, run tests against a test Redis instance rather than only mocking `ReactiveSessionRepository`. Mocks verify that the handler invokes the right API, but do not prove TTL, serialization, cookies, or session sharing across two instances.

## 14. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `@EnableSpringWebSession` reports missing repository | No `ReactiveSessionRepository` bean or bean has the wrong type | Provide exactly one reactive repository |
| Every request creates a new session | Cookie resolver cannot read ID or repository cannot find session | Check cookies, resolver, namespace, and repository |
| WebFlux app slows down or hangs | Calling `block()` or performing blocking JDBC on the event loop | Keep chains reactive; use an appropriate reactive repository |
| Session exists on only one instance | Using `ReactiveMapSessionRepository` inside each JVM | Use a shared repository such as reactive Redis |
| Data does not appear to be saved | Publisher is not chained into the lifecycle or session changes are not committed as expected | Return `Mono` from the handler and test subsequent requests |
| Cookie is emitted but subsequent request cannot use it | Mismatched cookie path/domain/SameSite/Secure or session already expired | Inspect `Set-Cookie`, request `Cookie`, and server TTL |
| Session expired but data still remains | Repository cleanup or TTL has not physically purged it yet | Distinguish session validity from physical cleanup |
| Redis error treated as a new session | Error signal swallowed and replaced with `Mono.empty()` improperly | Distinguish "not found" from connection errors; surface storage errors clearly |

## 15. Implementation checklist

- [ ] The application uses Spring WebFlux and the `WebSession` API.
- [ ] There is exactly one `ReactiveSessionRepository` suitable for the environment.
- [ ] `SpringSessionWebSessionStore` is understood as the adapter between the repository and `WebSessionStore`.
- [ ] `WebSessionManager` is registered via `@EnableSpringWebSession` or `@EnableRedisWebSession`.
- [ ] Multiple competing session manager configurations are not created simultaneously.
- [ ] The repository performs I/O reactively without blocking the event loop.
- [ ] All instances share the same repository, namespace, serializer, and timeout.
- [ ] Cookie resolver is configured properly for HTTPS, path, domain, and SameSite.
- [ ] Timeouts and cleanup are implemented according to the repository's capabilities.
- [ ] Tests cover creating, reading, updating, invalidating, and expiring sessions.
- [ ] Integration tests cover Redis and multiple instances if running in a cluster.
- [ ] Logs do not record session IDs, cookies, or sensitive attributes.

`ReactiveSessionRepository` is the reactive storage contract for `Session` objects; `SpringSessionWebSessionStore` adapts that contract into `WebSessionStore` for WebFlux to use. `@EnableSpringWebSession` connects an application-provided reactive repository, while `@EnableRedisWebSession` configures reactive Redis integration. Choose a repository matching your session-sharing requirements, keep I/O non-blocking, and test the entire cookie-session lifecycle in a production-like environment.
