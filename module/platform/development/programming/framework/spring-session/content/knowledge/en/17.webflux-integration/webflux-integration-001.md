# WebSession and Differences from Servlet HttpSession

Spring Session can manage sessions for both Servlet applications and reactive applications using Spring WebFlux. Both stacks provide a session concept to retain data across multiple requests, but their APIs and lifecycles differ. Servlet uses `HttpSession` with synchronous operations; WebFlux uses `WebSession` and reactive publishers to coordinate loading, saving, changing IDs, or invalidating a session without blocking the event loop.

When using WebFlux, a request is represented by `ServerWebExchange`, and the session is accessed via `exchange.getSession()` returning `Mono<WebSession>`. Spring Session connects `WebSession` to a reactive repository such as Redis so that multiple instances can read the same state. Therefore, you cannot simply replace `HttpSession` with `WebSession` in Servlet code and expect every filter, security configuration, and repository to work the same way.

## 1. Two session models serving two web stacks

`HttpSession` belongs to the Servlet API. The Servlet container manages the session and provides a synchronous object for the request. Spring Session integrates into this stack using `SessionRepositoryFilter`, wrapping `HttpServletRequest` and `HttpServletResponse` to delegate `HttpSession` operations to a repository.

`WebSession` belongs to Spring WebFlux. It is accessed in a reactive request via `ServerWebExchange`. WebFlux uses `WebSessionManager` to find or create a session, and `WebSessionStore` as the underlying storage abstraction. Spring Session provides integration so the store uses a reactive repository, such as a reactive repository for Redis.

| Criterion | Servlet `HttpSession` | WebFlux `WebSession` |
| --- | --- | --- |
| Web stack | Spring MVC/Servlet | Spring WebFlux/reactive server |
| Request context | `HttpServletRequest` | `ServerWebExchange` |
| Obtaining the session | `request.getSession()` or `getSession(false)` | `exchange.getSession()` returning `Mono<WebSession>` |
| Operation style | Synchronous API | API with lifecycle operations returning reactive publishers |
| Reading/writing attributes | `getAttribute`, `setAttribute`, `removeAttribute` | `getAttributes()` returns a map; map changes are managed within the WebSession lifecycle |
| Changing session ID | `request.changeSessionId()` returns new ID | `webSession.changeSessionId()` returns `Mono<Void>` |
| Invalidation | Synchronous `session.invalidate()` | `webSession.invalidate()` returns `Mono<Void>` |
| Saving the session | Servlet/Spring Session saves per request and filter lifecycle | WebFlux saves via WebSession lifecycle and response commit; `save()` is reactive |
| Security integration | `SecurityContextRepository` and Servlet filter chain | `ServerSecurityContextRepository` and `SecurityWebFilterChain` |
| Spring Session integration | `SessionRepositoryFilter` | `WebSessionManager`/`WebSessionStore` with reactive repository |

The two APIs share the same goal, but they do not have the same types and are not drop-in replacements for each other. An application must choose the right Spring Session integration for the web stack it actually runs.

## 2. Lifecycle of WebSession

In WebFlux, a controller or filter obtains the session with `ServerWebExchange.getSession()`. The method returns `Mono<WebSession>` because finding or creating a session may require asynchronous repository access. Application code needs to compose this publisher with Reactor operators such as `map`, `flatMap`, or `switchIfEmpty` according to the proper types.

`WebSession` can be created lazily. Obtaining the session object does not necessarily mean a new record has already been written to the data store. The session starts when the application calls `start()` or adds an attribute; at that point, WebFlux can emit the session ID in the response and persist state according to the lifecycle. Exact behavior also depends on the configured `WebSessionManager`, `WebSessionStore`, and repository.

Commonly used methods of `WebSession`:

| Method | Purpose |
| --- | --- |
| `getId()` | Get the current session ID |
| `getAttributes()` | Get the map of session attributes |
| `getCreationTime()` | Time the session was created |
| `getLastAccessTime()` | Time of the most recent access |
| `getMaxIdleTime()` / `setMaxIdleTime(...)` | Read or change the idle timeout |
| `isStarted()` | Check whether the session has started |
| `isExpired()` | Check expiration status |
| `start()` | Start the session if not already started |
| `changeSessionId()` | Change the session identifier, returning `Mono<Void>` |
| `invalidate()` | Invalidate the session, returning `Mono<Void>` |
| `save()` | Save the session, returning `Mono<Void>` |

In a typical request, WebFlux manages saving the session along with the lifecycle and response commit. Most controllers do not need to call `save()` manually after every attribute modification. Call `save()` explicitly only when you understand the lifecycle and have a specific need; do not use it to substitute for properly returning a publisher or to force a synchronous write onto the event loop.

## 3. Obtaining and updating WebSession in a controller

Example of a reactive controller reading cart state from the session:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

@RestController
class CartController {

    @GetMapping("/api/cart")
    Mono<ResponseEntity<CartState>> getCart(ServerWebExchange exchange) {
        return exchange.getSession()
                .map(session -> {
                    CartState cart = (CartState) session.getAttributes()
                            .get("cartState");
                    if (cart == null) {
                        cart = new CartState();
                    }
                    return ResponseEntity.ok(cart);
                });
    }
}
```

The code above only reads an attribute and returns a DTO. If a request does not need to create session state, do not write an attribute just to check whether a session exists. Creating unnecessary sessions can increase the number of anonymous sessions and data in the store.

Example of updating an attribute:

```java
@PostMapping("/api/cart/items")
Mono<ResponseEntity<Void>> addItem(
        @RequestBody AddCartItem command,
        ServerWebExchange exchange) {

    return exchange.getSession()
            .map(session -> {
                CartState current = (CartState) session.getAttributes()
                        .getOrDefault("cartState", new CartState());
                CartState updated = current.add(command.productId());
                session.getAttributes().put("cartState", updated);
                return ResponseEntity.noContent().build();
            });
}
```

This example assumes `CartState` is a small, serialization-safe DTO with an `add` method returning the new state. Do not store ORM entities, request objects, or open resources in `WebSession`. If the cart has business value, re-verify prices and inventory from the database at checkout; data in the session is only navigation state or temporary selections.

Another approach is accepting `WebSession` directly as a method argument in a WebFlux controller if handler method configuration supports this type. Using `ServerWebExchange` clearly illustrates the source of the session and is useful when the controller also needs request/response information.

## 4. Lifecycle operations are all inside the reactive pipeline

An important difference is that operations that mutate the `WebSession` lifecycle can return `Mono<Void>`. You must compose this publisher into the pipeline so the framework knows when the operation completes.

Example of rotating the ID after a custom authentication step:

```java
Mono<Void> rotateSessionId(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(WebSession::changeSessionId);
}
```

After the publisher completes, the response lifecycle handles the new ID according to the configured `WebSessionIdResolver`. In built-in Spring Security flows, session fixation protection is integrated per security configuration; do not rotate the ID again if the security handler has already done so.

Example of invalidating a session:

```java
Mono<Void> invalidateCurrentSession(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(WebSession::invalidate);
}
```

Do not call `invalidate()` and discard the publisher, because the reactive operation may not be executed. Also do not call `.block()` to wait inside a controller or `WebFilter`. Return the publisher to WebFlux so the framework manages subscription, errors, and completion.

## 5. Cookies and how session IDs are exchanged in WebFlux

WebFlux uses `WebSessionIdResolver` to read the session ID from the request and write the ID to the response. The default resolver typically uses cookies via `CookieWebSessionIdResolver`. This is a WebFlux abstraction; it differs from `HttpSessionIdResolver` or `DefaultCookieSerializer` commonly seen in Spring Session Servlet integration.

Example of customizing the cookie resolver:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class WebSessionCookieConfiguration {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
                new CookieWebSessionIdResolver();
        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(builder -> builder
                .httpOnly(true)
                .secure(true)
                .sameSite("Lax"));
        return resolver;
    }
}
```

This example sets the cookie with `HttpOnly`, `Secure`, and `SameSite=Lax`. In production, `Secure` fits HTTPS. If TLS terminates at a reverse proxy, the application must recognize the correct scheme or set an explicit secure cookie policy; forwarded headers should only be trusted when the edge proxy rewrites them and the backend accepts requests only from trusted proxies.

If a login flow requires cross-site cookies, you may need `SameSite=None` and `Secure`, while also evaluating CSRF, CORS, credentials, and the callback flow. Do not change `SameSite` just to work around a cookie not being sent without checking domain, path, HTTPS, and browser policies.

Do not place session IDs in URLs or logs. A session ID is a bearer credential; anyone holding a valid ID can be recognized as the session owner. The cookie carries only the identifier; session data resides in the reactive repository.

## 6. WebSessionManager, WebSessionStore, and reactive repositories

WebFlux uses `WebSessionManager` to provide sessions for `ServerWebExchange`. The manager uses `WebSessionStore` to create, find, and manage sessions. When integrating Spring Session, the store connects to a `ReactiveSessionRepository` so data is stored outside a single instance's memory.

`ReactiveSessionRepository` provides publisher-based operations, typically including:

| Operation | Return type |
| --- | --- |
| Create session | `Mono<S>` |
| Find by ID | `Mono<S>` |
| Save session | `Mono<Void>` |
| Delete by ID | `Mono<Void>` |

A reactive repository keeps WebFlux from waiting synchronously when accessing the session store. With Redis, use the corresponding reactive implementation and configure all instances to connect to the same data store, with the same namespace and compatible serializer.

Spring Session can be enabled for WebFlux using support configuration such as `@EnableRedisWebSession` or the corresponding auto-configuration for your Spring Boot version. The exact configuration depends on the dependencies and versions in use. Before declaring your own `WebSessionManager` or store, check the existing auto-configuration to avoid creating two managers or two repositories for the same application.

Do not use `SessionRepositoryFilter` in WebFlux. That filter integrates Servlet `HttpSession`. In WebFlux, connecting the session store is handled via `WebSessionManager`/`WebSessionStore` and the corresponding reactive components.

## 7. Why can't a blocking JDBC repository be used as a reactive repository?

JDBC is a blocking API: executing a query typically holds a thread until the database returns a result. WebFlux is designed not to block the event loop when performing I/O. If you call JDBC directly in a reactive controller, a slow query can hold up the event loop and degrade the ability to handle many concurrent requests.

Traditional Spring Session JDBC provides a blocking repository for Servlet `HttpSession`. It does not automatically become a `ReactiveSessionRepository` just by being called from WebFlux. Wrapping a blocking call in `Mono.just(repository.findById(id))` still runs the query immediately before the publisher is even created, so the event loop is still blocked.

If a blocking integration is unavoidable, the work must be isolated on an appropriate scheduler, such as `Schedulers.boundedElastic()`, with bounded concurrency. However, this wrapper only offloads the blocking operation to a thread pool; it does not turn JDBC into reactive I/O and still requires evaluating load, pool size, backpressure, and timeouts. For the core WebFlux session store, prefer a supported reactive repository.

Example illustrating how to isolate a blocking call outside session integration:

```java
Mono<Result> callLegacyBlockingService() {
    return Mono.fromCallable(legacyService::load)
            .subscribeOn(Schedulers.boundedElastic());
}
```

Do not use this example to wrap all of Spring Session JDBC into a `WebSession` store yourself without fully designing creation, saving, deletion, timeouts, and synchronization. A custom adapter must uphold the reactive contract, error handling, transactions, and concurrency; merely switching threads is not enough.

## 8. Where does Spring Security store authentication state?

Servlet Spring Security and WebFlux Spring Security have their own filter chains and security context repositories.

| Servlet | WebFlux |
| --- | --- |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `FilterChainProxy` and Servlet filters | `WebFilter` and `WebFilterChain` |
| `SecurityContextRepository` | `ServerSecurityContextRepository` |
| `HttpSessionSecurityContextRepository` | `WebSessionServerSecurityContextRepository` |
| `HttpSession` | `WebSession` |

In a session-based login mechanism, WebFlux Spring Security can store the `SecurityContext` in `WebSession` through `WebSessionServerSecurityContextRepository`. Subsequent requests restore the context from the session. Stateless configurations can use a repository that does not store context in `WebSession`, such as `NoOpServerSecurityContextRepository`, if authentication is supplied per request by another mechanism.

Example of WebFlux security configuration:

```java
@Bean
SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
    return http
            .authorizeExchange(exchange -> exchange
                    .pathMatchers("/public/**", "/login").permitAll()
                    .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
}
```

This example uses WebFlux security defaults; do not declare a Servlet `SecurityFilterChain` for the same reactive application. If you need to customize where the context is stored, configure the appropriate `ServerSecurityContextRepository` and verify behavior across subsequent requests.

CSRF protection in WebFlux can also use `WebSession` to store tokens under default configuration. As a result, a public request can still cause a session to be created when a security component needs to persist state. `permitAll()` only permits access to the endpoint; it does not guarantee that the request will not create a `WebSession`.

## 9. Differences in filters, interceptors, and request context

Servlet uses `Filter` and Spring MVC `HandlerInterceptor`. WebFlux uses `WebFilter` and `HandlerFilterFunction` or corresponding WebFlux components. You cannot put a Servlet `OncePerRequestFilter` into the reactive filter chain and expect it to run properly. Nor can you obtain `HttpServletRequest` in a WebFlux controller.

If you need to inspect the session before the controller, write a `WebFilter` and compose `exchange.getSession()` in the reactive chain. If you need the authenticated principal, obtain it from the reactive security context rather than the `ThreadLocal`-based `SecurityContextHolder`.

Example skeleton of a `WebFilter` reading a session attribute:

```java
public class SessionMarkerWebFilter implements WebFilter {

    @Override
    public Mono<Void> filter(ServerWebExchange exchange,
                             WebFilterChain chain) {
        return exchange.getSession()
                .doOnNext(session -> {
                    Object marker = session.getAttributes().get("marker");
                    exchange.getAttributes().put("sessionMarker", marker);
                })
                .then(chain.filter(exchange));
    }
}
```

This snippet illustrates reading the session before invoking the chain. If an endpoint does not need a session, calling `getSession()` on every request can create unnecessary sessions; only use it when genuinely needed. If a filter needs authentication data, place the logic at the right point in the security filter/web filter lifecycle instead of assuming the principal is already available everywhere.

## 10. Reactive pipelines and common blocking mistakes

In WebFlux, `Mono` and `Flux` describe reactive computations. Calling a method that returns a publisher without composing the publisher into the chain can cause the operation never to execute. Conversely, calling `.block()` on the event loop turns non-blocking processing into synchronous waiting.

Common mistakes:

- Calling `.block()` on `exchange.getSession()` in a controller.
- Calling a blocking JDBC repository directly inside `map` or `flatMap` running on the event loop.
- Manually calling `subscribe()` in a controller and returning the response before the session operation finishes.
- Using `ThreadLocal` or `SecurityContextHolder` as if a request always stayed on the same thread.
- Retaining `ServerWebExchange`, the request body, or open resources in the session for use in later requests.
- Ignoring the publisher returned by `invalidate()` or `changeSessionId()`.

Instead of subscribing manually, return the publisher:

```java
@PostMapping("/logout")
Mono<Void> logout(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(WebSession::invalidate);
}
```

Spring WebFlux subscribes and manages completion/errors when handling the response. For repository errors, use `onErrorMap`, `onErrorResume`, or a centralized handler to translate errors appropriately. Do not turn every Redis error into "no session", because a connection failure is different from a non-existent session ID.

## 11. Expiration, concurrency, and multiple instances

`WebSession` has an idle timeout. The reactive repository must maintain metadata and expire sessions according to configuration. A cookie still present in the browser does not mean the server-side session is still valid. When a session expires or is invalidated, subsequent requests must be treated as having no valid session.

Multiple reactive requests from the same browser can run concurrently and be handled by different threads or different instances. Do not assume `WebSession` is a transaction or a synchronization lock for all operations on attributes. Two requests can read the same stale snapshot and write competing updates.

Recommendations:

- Keep session attributes small, preferring immutable DTOs.
- Do not use mutable collections in the session as a transactional store when concurrent requests occur.
- Critical data such as orders, inventory, and permissions must be verified in the database/service.
- Use a reactive repository and the same namespace across all instances.
- Rotate the session ID after authentication and invalidate it on logout.
- Test requests to another instance using the same cookie.

## 12. Testing WebSession and differences from HttpSession

WebFlux testing should use `WebTestClient` or integration tests with a reactive server. `MockMvc` targets Servlet/MVC and does not fully verify the `WebSession` lifecycle.

| Scenario | What to verify |
| --- | --- |
| First request without a cookie | WebFlux does not create a session if no component needs to start one |
| Writing an attribute | Session starts, response emits the ID per resolver, and repository persists the data |
| Subsequent request sending the cookie | `WebSession` restores the attribute accurately |
| Rotating the session ID | New ID is sent to the client; old ID is no longer used for the authenticated session |
| Invalidate | Session is revoked and cookie/ID is handled according to the resolver |
| Idle timeout | Expired session is not restored as a valid session |
| Spring Security login | `SecurityContext` is restored on subsequent requests per configured repository |
| Two instances | Session created on instance A can be read on instance B |
| Redis timeout | Infrastructure errors are handled separately from missing sessions |
| Non-blocking behavior | No `.block()` calls or JDBC I/O on the event loop |

With a reactive Redis repository, use a real Redis instance or Testcontainers to verify save/read/delete and TTL. When testing multiple instances, send the cookie received from instance A's response to instance B. Test logging out on A and then sending the old cookie to B to confirm revocation is shared.

For security, test through the actual login flow instead of only using a mock principal if you need to verify `SecurityContext` persistence in `WebSession`. Inspect both cookie attributes and response commit to ensure the session ID is sent properly.

## 13. Common errors and how to diagnose them

**WebFlux code cannot find `HttpSession`.** This is a web stack difference. Use `ServerWebExchange.getSession()` and `WebSession`; do not try to obtain a Servlet request in a reactive controller.

**An attribute was added, but the next request does not see it.** Check whether the publisher from `exchange.getSession()` was composed and completed, whether the attribute was placed in the map properly, whether `WebSession` was saved on response commit, whether the cookie ID was sent back, and whether the repository uses the same namespace across instances.

**The cookie is not issued or the browser does not send it back.** Check whether the session has started, whether the resolver is configured, whether `Set-Cookie` has the right name/path/domain/SameSite/Secure values, and whether the application recognizes HTTPS behind a proxy.

**The event loop is blocked.** Look for `.block()`, blocking JDBC/JPA calls, or synchronous I/O libraries in the reactive chain. Use reactive APIs; if a legacy blocking service must be used, isolate it on an appropriate scheduler and control concurrency.

**Login succeeds, but the next request becomes anonymous.** Check `ServerSecurityContextRepository`, `WebSession` persistence, cookies, and that requests go through the same repository. Verify that the security chain is a WebFlux chain, not a Servlet chain.

**Logout returns a response, but the session still works.** Ensure the `invalidate()` publisher is returned and completes; check that the shared repository deletes the session and the resolver handles the cookie ID. Try sending the old cookie to another instance.

**Session data gets overwritten when multiple requests run concurrently.** Check for mutable attributes and races between requests. Move critical state to a transactional database or use atomic updates at the data layer.

## 14. Selection and integration workflow

1. Confirm whether the application runs Servlet or WebFlux; do not infer it merely from having a WebFlux dependency in the build.
2. For Servlet, use `HttpSession`, `SessionRepositoryFilter`, and an appropriate repository; for WebFlux, use `WebSession`, `WebSessionManager`/`WebSessionStore`, and a reactive repository.
3. Configure a cookie/session ID resolver matching the stack and HTTPS/proxy setup.
4. If using Spring Security, configure the right `SecurityFilterChain` or `SecurityWebFilterChain` along with its corresponding security context repository.
5. Do not call blocking JDBC directly on the event loop and do not use `.block()` in the request pipeline.
6. Keep session attributes small, serializable, and independent of requests, transactions, or open resources.
7. Test login, attribute persistence, ID rotation, logout, timeout, multiple instances, and repository failures using stack-appropriate testing tools.

`HttpSession` and `WebSession` solve the same need to persist state across requests, but they reflect two different processing models. Servlet provides a synchronous API integrated via filters; WebFlux provides a reactive session managed via exchange, manager, and reactive store. When choosing the right repository, resolver, security integration, and publisher handling, Spring Session can store shared sessions for reactive applications without blocking the event loop or relying on a single instance's memory.
