# The `webSessionManager` Bean and Replacing the Session Store

In a Spring WebFlux application, session state is represented by `WebSession`. WebFlux does not use `HttpSession` and a Servlet `Filter` to manage sessions like MVC/Servlet applications do. Instead, WebFlux obtains a `WebSessionManager` to find or create a session for each `ServerWebExchange`. This manager uses `WebSessionStore` to interact with the session store and `WebSessionIdResolver` to read/write the session identifier via cookies or headers.

Spring Session integrates with WebFlux using `ReactiveSessionRepository`. The `SpringSessionWebSessionStore` adapter bridges between the reactive repository and Spring WebFlux's `WebSessionStore` contract. As a result, an application can swap out the session store while continuing to use the `WebSession` API in controllers, handlers, and Spring Security.

## 1. Components in WebSession management

The main components each have their own role:

| Component | Role |
|---|---|
| `WebSession` | WebFlux session API: ID, attributes, creation/access times, idle timeout, invalidate, and save |
| `WebSessionManager` | Finds or creates a `WebSession` for a `ServerWebExchange` |
| `DefaultWebSessionManager` | Default manager, coordinating the resolver and store |
| `WebSessionStore` | Storage contract used by the WebFlux manager to create, find, update, and delete `WebSession` |
| `SpringSessionWebSessionStore` | Spring Session adapter connecting `ReactiveSessionRepository` to `WebSessionStore` |
| `ReactiveSessionRepository` | Reactive API to create, find, save, and delete sessions in the data store |
| `WebSessionIdResolver` | Reads the session ID from the request and writes/clears the ID on the response |
| `CookieWebSessionIdResolver` | Resolver that uses cookies to transmit the session ID |

During request processing, WebFlux retrieves `WebSessionManager` from the application context. The manager calls the resolver to obtain the session ID, then uses the store to load the session. If no valid session exists, the manager can create a new session when the application needs one. When the response completes, changes are persisted via the store and repository following the `WebSession` lifecycle.

## 2. WebSessionManager is WebFlux's connection point

`WebSessionManager` has the core method `getSession(ServerWebExchange)`, returning `Mono<WebSession>`. Because the result is a `Mono`, obtaining the session stays inside the reactive pipeline and does not require blocking a thread waiting on a database or Redis.

```java
public interface WebSessionManager {
    Mono<WebSession> getSession(ServerWebExchange exchange);
}
```

The snippet above illustrates the API contract. `ServerWebExchange` represents the current request/response in WebFlux. Higher-level components such as controllers, `WebFilter`, or Spring Security can access the session through the exchange.

Example of a controller reading and updating an attribute:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

@RestController
class WebFluxSessionController {

    @PostMapping("/web/session/start")
    Mono<ResponseEntity<String>> start(ServerWebExchange exchange) {
        return exchange.getSession()
                .flatMap(session -> {
                    session.getAttributes().put("cartId", "CART-42");
                    return session.save()
                            .thenReturn(ResponseEntity.ok("Session saved"));
                });
    }

    @GetMapping("/web/session/cart")
    Mono<ResponseEntity<String>> cart(ServerWebExchange exchange) {
        return exchange.getSession()
                .map(session -> {
                    String cartId = session.getAttribute("cartId");
                    return cartId == null
                            ? ResponseEntity.<String>notFound().build()
                            : ResponseEntity.ok(cartId);
                });
    }
}
```

`exchange.getSession()` returns `Mono<WebSession>`. Calling `save()` explicitly in the example highlights the persistence point; WebFlux/Spring Session also manages saving the session along with the request/response lifecycle and session state. Keep repository operations inside the reactive chain, and do not call `block()` inside a controller or `WebFilter`.

## 3. ReactiveSessionRepository and SpringSessionWebSessionStore

`ReactiveSessionRepository<S extends Session>` is the reactive session storage abstraction. Key operations typically include:

| Method | Return type | Meaning |
|---|---|---|
| `createSession()` | `Mono<S>` | Create a new session |
| `findById(String id)` | `Mono<S>` | Find a session by ID; may be empty if missing/expired |
| `save(S session)` | `Mono<Void>` | Save the session or its changes |
| `deleteById(String id)` | `Mono<Void>` | Delete a session by ID |

This repository is not the imperative `SessionRepository` used for Servlet. `JdbcIndexedSessionRepository` implements a synchronous API; `ReactiveSessionRepository` requires operations that return reactive publishers. These two contracts are not directly interchangeable.

`SpringSessionWebSessionStore<S>` is the adapter provided by Spring Session. It accepts a `ReactiveSessionRepository<S>` and implements `WebSessionStore` so `DefaultWebSessionManager` can work with `WebSession`. With this adapter, the application does not need to write custom conversion code between `WebSession` and Spring Session's `Session`.

## 4. Letting Spring Session configure the default WebSessionManager

For applications wanting the standard integration, `@EnableSpringWebSession` enables Spring Session support for WebFlux. The application provides a `ReactiveSessionRepository` bean; Spring Session configuration creates the adapter and manager for WebFlux to use.

Example of an in-memory repository for development or testing:

```java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.MapReactiveSessionRepository;
import org.springframework.session.MapSession;
import org.springframework.session.ReactiveSessionRepository;
import org.springframework.session.config.annotation.web.server.EnableSpringWebSession;

@Configuration
@EnableSpringWebSession
class InMemoryWebSessionConfiguration {

    @Bean
    ReactiveSessionRepository<MapSession> reactiveSessionRepository() {
        return new MapReactiveSessionRepository(new ConcurrentHashMap<>());
    }
}
```

The in-memory repository is suitable for demonstrating the API, simple testing, or running a single instance. Data is not shared across processes and can be lost when the application restarts. Do not use this repository as the shared session store for multi-instance production.

When using `@EnableSpringWebSession`, let Spring Session's configuration provide the default `WebSessionManager`. Only declare your own manager when you need to change how sessions are managed and have verified how the default bean is registered in the version you are using.

## 5. Replacing the session store with reactive Redis

For WebFlux applications that need to share sessions across multiple instances, Redis is a common choice. Spring Session Data Redis provides dedicated reactive integration for WebFlux via `@EnableRedisWebSession` and `ReactiveRedisSessionRepository`.

Basic configuration example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
class RedisWebSessionConfiguration {
    // RedisConnectionFactory/reactive Redis infrastructure is configured in the context.
}
```

The annotation for WebFlux resides in the `org.springframework.session.data.redis.config.annotation.web.server` package. Do not confuse it with `@EnableRedisHttpSession` for Servlet. The reactive configuration creates the appropriate repository and integrates with the `WebSession` manager. The timeout in this example is 30 minutes measured as idle timeout.

With Spring Boot, you can configure the Redis connection and session timeout using properties supported by your Boot version:

```yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
  session:
    timeout: 30m
    redis:
      namespace: storefront:web-sessions
```

Check the property metadata of your exact Spring Boot/Spring Session version. Property names and auto-configuration mechanisms can vary across releases. Verify that the application is creating the reactive repository and corresponding `WebSession` manager, not a Servlet repository.

## 6. Declaring a custom webSessionManager bean when replacing the store

If you need direct control over `WebSessionStore` or the resolver, you can create a `DefaultWebSessionManager` and set the `SpringSessionWebSessionStore` adapter on it. In this case, the application context should have only one manager used by WebFlux. Do not simultaneously register a default manager from an annotation and a custom manager without a clear replacement mechanism.

The following example illustrates wiring the manager with a reactive repository:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.ReactiveSessionRepository;
import org.springframework.session.Session;
import org.springframework.session.web.server.SpringSessionWebSessionStore;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.DefaultWebSessionManager;
import org.springframework.web.server.session.WebSessionManager;

@Configuration
class CustomWebSessionManagerConfiguration {

    @Bean
    WebSessionManager webSessionManager(
            ReactiveSessionRepository<? extends Session> repository) {
        return createManager(repository);
    }

    private static <S extends Session> WebSessionManager createManager(
            ReactiveSessionRepository<S> repository) {
        SpringSessionWebSessionStore<S> store =
                new SpringSessionWebSessionStore<>(repository);

        DefaultWebSessionManager manager = new DefaultWebSessionManager();
        manager.setSessionStore(store);

        CookieWebSessionIdResolver resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(cookie -> cookie
                .path("/")
                .httpOnly(true)
                .secure(true)
                .sameSite("Lax"));
        manager.setSessionIdResolver(resolver);

        return manager;
    }
}
```

This is a manual configuration for cases where the application owns the `WebSessionManager` bean itself. The `ReactiveSessionRepository` bean must be provided separately. You can use an in-memory repository in test environments or a reactive Redis repository in production. If using `@EnableRedisWebSession` or `@EnableSpringWebSession` which already registers a manager, follow the customization/override mechanism documented for your exact version rather than adding a second manager.

`secure(true)` is appropriate when the application runs over HTTPS. In a local HTTP environment, use a separate development profile configuration; do not downgrade production configuration just for testing convenience. If running behind a reverse proxy, configure forwarded headers and trusted proxies so the HTTPS scheme is recognized accurately.

## 7. Replacing the cookie resolver with a header resolver

`WebSessionIdResolver` is independent of the repository. You can keep the Redis repository unchanged while switching how the session ID is transmitted from cookies to headers. Example header resolver:

```java
import org.springframework.web.server.session.HeaderWebSessionIdResolver;

HeaderWebSessionIdResolver resolver =
        new HeaderWebSessionIdResolver("X-SESSION-ID");
manager.setSessionIdResolver(resolver);
```

A header resolver can suit certain API clients that do not use a cookie jar. However, the session ID remains a bearer credential; protect the header over HTTPS, do not log the header in access logs, and do not place the ID in URLs. Consider CSRF based on how browsers send credentials: automatically attached cookies have different risk characteristics than headers explicitly set by a client.

With a cookie resolver, configure `HttpOnly`, `Secure`, `SameSite`, `Path`, and domain according to your architecture. Session ID cookies should not be readable by JavaScript without a specific requirement.

## 8. Changing the session store does not mean changing the WebSession API

The strength of `WebSessionManager` and `WebSessionStore` is decoupling the session API from the backend. Controllers continue using `WebSession`; the repository can change from in-memory to Redis or another reactive implementation.

| Change | Component to change |
|---|---|
| From in-memory to reactive Redis | `ReactiveSessionRepository` and Redis configuration; manager can stay the same if the adapter does not change |
| Changing cookie name or cookie attributes | `WebSessionIdResolver` |
| Using headers instead of cookies | `WebSessionIdResolver` |
| Customizing how sessions are created/found | `WebSessionManager` or `WebSessionStore` |
| Using a custom session format | `ReactiveSessionRepository` and backend serializer |
| Changing controller APIs | Usually unnecessary if still using `WebSession` |

Do not rewrite controllers to call Redis directly when only the session backend needs to change. Doing so couples the application to the storage layout and makes switching repositories difficult later.

## 9. JDBC limitations in WebFlux

Standard Spring Session JDBC uses `JdbcIndexedSessionRepository`, a synchronous repository designed for Servlet sessions. It does not implement `ReactiveSessionRepository` and cannot be plugged directly into `SpringSessionWebSessionStore`.

If a WebFlux application needs to store sessions in a relational database, choose a solution with a reactive API, such as a custom `ReactiveSessionRepository` built on R2DBC. Do not call blocking JDBC directly on event-loop threads, do not use `.block()` in WebFlux, and do not assume wrapping a JDBC call in `Mono.fromCallable()` turns a synchronous driver into a non-blocking one.

In transitional cases where JDBC must be used, blocking work must be isolated off the event loop using a suitable scheduler such as `boundedElastic`, with bounded concurrency and connection pools. This only isolates blocking; it does not make JDBC a reactive driver and requires carefully evaluating throughput, timeouts, and thread pressure. For new systems, prefer a truly reactive repository.

## 10. Integration with reactive Spring Security

Spring Security WebFlux uses a reactive `SecurityContextRepository` to save and restore `SecurityContext`. When security policy stores the context in `WebSession`, the commonly used repository is `WebSessionServerSecurityContextRepository`.

When `WebSessionManager` is configured properly, Spring Security and controllers access `WebSession` through the same management flow. In a multi-instance environment, a shared Redis repository allows requests routed to another node to still restore the context.

Do not use `HttpSessionSecurityContextRepository` or Servlet `SecurityContextPersistenceFilter` in a purely reactive WebFlux application. Use reactive Spring Security configuration and verify a session creation policy appropriate for the application.

If using stateless bearer tokens, the application may not need to create a `WebSession` for that request. Avoid accidentally calling `exchange.getSession()` in logging or tracing filters when unnecessary, as doing so can initialize a session and emit unwanted cookies depending on how sessions are used.

## 11. Session ID rotation, timeout, and invalidation

`WebSession` provides operations such as `changeSessionId()`, `setMaxIdleTime(Duration)`, and `invalidate()`. These are reactive APIs; save/delete operations must be wired into the pipeline.

Example of terminating a session:

```java
Mono<Void> logout(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(WebSession::invalidate);
}
```

In a Spring Security application, use a reactive logout handler to clear `SecurityContext`, the session, and cookies according to security configuration. Do not merely delete the cookie on the client while leaving the session in the repository, and do not merely delete the server session while forgetting to handle the cookie resolver.

`WebSession` idle timeout is normally stored with the session and enforced when the repository processes requests. It does not replace an absolute timeout. If you need to cap total login duration, store an authentication timestamp and check it on every protected request.

## 12. Multiple instances sharing a reactive repository

For sessions to be shared when a load balancer routes requests across instances, all nodes must agree on:

- The same Redis deployment or shared reactive repository.
- The same namespace, serializer, and session attribute format.
- The same cookie name, path, domain, `SameSite`, and how the resolver reads IDs.
- The same idle timeout, absolute timeout, and authentication policy.
- The same Spring Session/Spring Security version or data compatibility during rolling deployments.

An in-memory repository only keeps data inside a single process, so it cannot be shared across nodes. Sticky sessions at the load balancer do not replace a shared store either: when a node restarts or fails over, in-memory data can be lost.

Do not let one node use a reactive Redis repository while another node uses an in-memory repository or a different namespace. A user could log in successfully on node A yet be treated as having no session on node B.

## 13. Testing WebSessionManager and replacing the session store

Tests should verify both the WebFlux API and the backend repository. You can use `WebTestClient` to inspect cookies and sequential requests, alongside a test Redis instance for real integration testing.

Key scenarios:

1. **Create session:** send a request that sets an attribute and confirm the response issues a session ID cookie per the resolver.
2. **Read session back:** send a subsequent request with the same cookie and confirm the attribute is restored.
3. **Swap repository:** write via a request and confirm the repository receives the proper create/save/find/delete operations.
4. **Cookie policy:** verify `HttpOnly`, `Secure`, `SameSite`, `Path`, and cookie name.
5. **Header resolver:** if using headers, verify requests read the ID and responses emit the ID in the right header.
6. **Invalidate:** log out, confirm the session is deleted, and confirm the cookie/header is handled appropriately.
7. **Idle timeout:** configure a short timeout and confirm the session is no longer accepted after the inactivity period.
8. **Multiple instances:** create a session via node A, send the cookie to node B, and confirm data is shared.
9. **Spring Security:** verify `SecurityContext` and principal are restored across subsequent reactive requests.
10. **Non-blocking:** verify there are no `.block()` calls or blocking JDBC on event-loop threads.

With a custom repository, you can use test doubles to verify that reactive methods are invoked properly. However, test doubles do not verify TTL, serialization, or sharing. Integration tests with Redis/R2DBC/the actual database are required before deployment.

## 14. Common errors and how to resolve them

| Symptom | Possible cause | How to check |
|---|---|---|
| Every request creates a new session | Cookie not sent back, mismatched resolvers, or repository cannot find ID | Inspect `Set-Cookie`, request cookie/header, and namespace |
| Duplicate `WebSessionManager` bean | Combining auto-config annotation with a custom manager | Inspect beans by type/name; keep only one manager used by WebFlux |
| Session exists on node A but not on B | Using an in-memory repository, different namespace, or different serializer | Compare repository and configuration across nodes |
| Type error when using repository | Injecting imperative `SessionRepository` instead of `ReactiveSessionRepository` | Check generic types and the implementation being created |
| WebFlux slows down or stalls the event loop | Calling `.block()` or using blocking JDBC on the event loop | Inspect thread dumps, BlockHound/tests, and reactive chains |
| Cookie does not appear behind HTTPS proxy | Scheme not recognized or wrong resolver/cookie policy | Check forwarded headers, proxy trust, and `Secure` |
| Spring Security does not preserve login | Using Servlet security repository or wrong session manager | Check reactive `SecurityContextRepository` and `WebSessionManager` |
| Logout happens but old ID is still sent | Cookie path/domain mismatch on deletion or session not invalidated | Check logout handler, repository, and response cookies |

During investigation, log a request correlation ID, instance name, repository type, and session lookup outcome. Never log session IDs, cookie values, `SecurityContext`, or full session attributes.

## 15. Implementation principles

- WebFlux uses `WebSession` and `WebSessionManager`; Servlet uses `HttpSession` and `SessionRepositoryFilter`.
- `WebSessionManager` coordinates `WebSessionIdResolver` and `WebSessionStore` to find/create sessions.
- `SpringSessionWebSessionStore` connects `ReactiveSessionRepository` to WebFlux `WebSessionStore`.
- Use `@EnableSpringWebSession` for generic reactive integration or `@EnableRedisWebSession` for reactive Redis per supported version.
- When declaring a custom `webSessionManager` bean, ensure WebFlux uses only one manager and that the repository provided is the right reactive type.
- Synchronous `JdbcIndexedSessionRepository` is not a reactive repository; use R2DBC or a custom reactive repository if relational storage is needed in WebFlux.
- Keep session operations inside the reactive pipeline; do not block the event loop with `.block()` or blocking JDBC.
- Align repository, cookie resolver, serializer, and timeout across all instances.
- Test cookies, read/write, invalidation, timeout, Spring Security, and cross-node reads using `WebTestClient` against the real backend.
