# ServerWebExchange.getSession and Reactive Processing Chains

In a Spring WebFlux application, sessions are accessed through `ServerWebExchange.getSession()`. This method returns a `Mono<WebSession>` instead of a synchronous `HttpSession` as in Servlet applications. This difference directly shapes how sessions are read, updated, saved, and terminated: every operation must remain inside the reactive chain so it executes at the right time, errors propagate to the proper place, and the response only completes after all required work has been processed.

Spring Session can store `WebSession` in a shared store such as Redis. As a result, multiple WebFlux instances can restore the same session using a session ID cookie or header. The reactive API avoids blocking event-loop threads when accessing the data store, provided the application adheres to the non-blocking model: do not call `block()`, do not manually call `subscribe()` in a way that detaches work from the request, and do not treat the session as a synchronous object that can be mutated arbitrarily from concurrent publishers.

## 1. How does WebSession in WebFlux differ from HttpSession?

Servlet applications use `HttpServletRequest.getSession()` to obtain an `HttpSession`. WebFlux applications use `ServerWebExchange.getSession()` to obtain a `WebSession` via a publisher.

| Servlet | WebFlux |
|---|---|
| `HttpServletRequest` | `ServerWebExchange` |
| `HttpSession` | `WebSession` |
| `request.getSession()` | `exchange.getSession()` returning `Mono<WebSession>` |
| `session.invalidate()` | `session.invalidate()` returning `Mono<Void>` |
| `setMaxInactiveInterval(int)` | `setMaxIdleTime(Duration)` |
| Servlet filter and `SessionRepositoryFilter` | `WebFilter`/`WebSessionManager` and reactive session repository |

`WebSession` is Spring WebFlux's abstraction. It provides the session ID, creation time, last accessed time, maximum idle time, attribute map, and lifecycle operations such as `start`, `save`, `invalidate`, and `changeSessionId`.

Spring Session integrates with WebFlux through reactive components. Repositories implement `ReactiveSessionRepository` to create, find, save, and delete sessions using return types such as `Mono` or `Flux`. WebFlux manages obtaining the session for the request and saving changes along with the response lifecycle. Controllers do not need to query Redis directly or parse cookies themselves.

## 2. Configuring Spring Session for WebFlux

With Redis, a WebFlux application can enable reactive session configuration using `@EnableRedisWebSession`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
public class WebSessionConfiguration {
}
```

This example sets the maximum idle time to 1,800 seconds. The application still needs a valid Redis connection configuration, serializer, and appropriate security settings. With Spring Boot, auto-configuration can configure the session based on the dependencies and properties of the version in use; do not add explicit annotations if they create duplicate configuration alongside existing auto-configuration.

In WebFlux, you must use reactive dependencies and repositories compatible with the reactive stack. A WebFlux application should not use a synchronous Servlet repository and call `block()` on the event loop to simulate reactivity. Verify Spring Session, Spring Data Redis, and the Spring Boot BOM from the same release generation.

If you need to change cookies or how the session ID is transmitted, configure the corresponding WebFlux resolver. `WebSessionIdResolver` is the WebFlux-side abstraction; `CookieWebSessionIdResolver` uses cookies and can be configured with cookie name, path, `SameSite`, or appropriate attributes. Exact configuration APIs depend on the Spring Session version.

## 3. getSession() returns a lazy publisher

`ServerWebExchange.getSession()` returns `Mono<WebSession>`. A `Mono` describes a result that may arrive later; creating or restoring the session only executes when the publisher is subscribed to by the reactive runtime. In a standard WebFlux controller, the framework subscribes to the publisher returned from the handler to drive the request.

Example of reading a session:

```java
@GetMapping("/api/session")
public Mono<Map<String, Object>> readSession(ServerWebExchange exchange) {
    return exchange.getSession()
            .map(session -> {
                String cartId = session.getAttribute("cartId");
                return Map.of("cartId", cartId == null ? "" : cartId);
            });
}
```

The publisher is returned from the controller, so WebFlux can execute it within the request processing pipeline. You do not need to—and should not—call `subscribe()` in the controller.

The following snippet does not execute the session operation as the request expects:

```java
@GetMapping("/api/session/bad")
public Mono<Void> bad(ServerWebExchange exchange) {
    exchange.getSession()
            .doOnNext(session -> session.getAttributes().put("seen", true));

    return Mono.empty();
}
```

The `getSession()` publisher here is neither chained into the returned publisher nor subscribed to, so the operation may never run. Return the publisher itself or combine it with another publisher using `map`, `flatMap`, `then`, or another appropriate operator.

## 4. Creating a session and updating attributes

When you need to create or update session state, obtain `WebSession` and mutate attributes within the same reactive chain:

```java
@PostMapping("/api/session/cart")
public Mono<Map<String, Object>> rememberCart(
        ServerWebExchange exchange,
        @RequestBody CartRequest request) {

    return exchange.getSession()
            .map(session -> {
                session.getAttributes().put("cartId", request.cartId());
                return Map.of("saved", true);
            });
}
```

`getAttributes()` returns the attribute map of `WebSession`. When an attribute is added or modified, the session is marked as started according to the WebFlux session mechanism. `WebSessionManager`/Spring Session manages saving changes when the request completes and the response is committed in the exchange lifecycle.

If an endpoint only needs to read without modifying attributes, avoid starting sessions unnecessarily. Calling `getSession()` provides a `WebSession` for the request; a new session typically only becomes persisted and emits an identifier once it is started or has changes requiring persistence. Do not create a new session on every request just to read an optional value.

Another option is calling `session.start()` when intentionally creating an empty session, then letting the framework save the session during the response lifecycle. `start()` does not substitute for keeping the publisher containing the session in the processing chain, nor does it replace the repository.

## 5. Reading attributes without unintentionally creating a new session

`exchange.getSession()` is the primary API for accessing the request's `WebSession`. If no session ID is present or found, WebFlux may supply a new `WebSession` in an unstarted state. Therefore, reading an attribute does not mean a new session is guaranteed to be saved.

Example of handling an attribute that may not exist:

```java
@GetMapping("/api/session/cart")
public Mono<Map<String, Object>> cart(ServerWebExchange exchange) {
    return exchange.getSession()
            .map(session -> {
                String cartId = session.getAttribute("cartId");
                if (cartId == null) {
                    return Map.of("hasCart", false);
                }
                return Map.of("hasCart", true, "cartId", cartId);
            });
}
```

If an endpoint requires an authenticated principal, verify `Principal`/`SecurityContext` through Spring Security's reactive mechanism rather than merely checking an arbitrary session attribute. A session can exist without representing an authenticated user.

Do not pass `null` into `Map.of` because that factory does not accept null keys or values. Handle missing attributes explicitly to avoid a `NullPointerException` inside the reactive chain.

## 6. Combining asynchronous operations with flatMap

When a session operation must be combined with another reactive service, use `flatMap` to chain publishers in dependency order:

```java
@PostMapping("/api/checkout")
public Mono<CheckoutView> checkout(ServerWebExchange exchange,
                                   @RequestBody CheckoutRequest request) {
    return exchange.getSession()
            .flatMap(session ->
                    checkoutService.createOrder(request)
                            .map(order -> {
                                session.getAttributes().put(
                                        "lastOrderId", order.id());
                                return new CheckoutView(order.id(), "created");
                            })
            );
}
```

`checkoutService.createOrder` returns a publisher, so `flatMap` waits for that publisher to finish before creating the view and updating the session. Do not call `block()` to fetch the order synchronously. If the service fails, the error propagates through the chain and WebFlux can apply exception handling.

If the next operation simply needs to run after a publisher without needing its value, use `then`:

```java
return exchange.getSession()
        .flatMap(session -> cartService.loadCart(session))
        .then(ServerResponse.ok().build());
```

Choose `map` when the callback synchronously transforms one value into another; choose `flatMap` when the callback returns a publisher; choose `then` when you only care that the preceding publisher completes. Misusing `map` with a nested publisher easily produces `Mono<Mono<T>>` and prevents the chain from executing as intended.

## 7. Do not block or subscribe manually

In WebFlux, event-loop threads serve many requests. Calling `block()` in a controller or filter can block this thread, reducing concurrency and causing deadlocks or timeouts when a publisher needs the same scheduler to complete.

Do not write:

```java
WebSession session = exchange.getSession().block();
String cartId = session.getAttribute("cartId");
```

Instead, keep the operation in the chain:

```java
return exchange.getSession()
        .map(session -> session.getAttribute("cartId"));
```

Also avoid calling `subscribe()` manually:

```java
exchange.getSession().subscribe(session ->
        session.getAttributes().put("seen", true));
return Mono.just("ok");
```

The subscribed publisher is detached from the response. The request may return before the session is updated or saved; exceptions may not reach the request's error handler; security and tracing contexts may not propagate properly. Return the composed publisher so the framework manages subscription and cancellation.

If you need to call a blocking library with no reactive API, isolate that operation on a suitable scheduler, such as `Schedulers.boundedElastic()`, and link the result back into the chain. Do not move the entire controller onto a blocking scheduler, and do not use `boundedElastic` to mask misusing a reactive repository.

## 8. Saving the session and response completion timing

In WebFlux, `WebSession` is managed according to the lifecycle of `ServerWebExchange`. The session manager and store can persist changes before the response commits, while the resolver emits or clears the session ID based on session state. This allows the response to include a new cookie/header when the session starts or rotates its ID.

In typical flows, the application only needs to update attributes inside the handler's publisher; it is unnecessary to manually call `session.save()` after every `put`. However, `WebSession.save()` returns `Mono<Void>` and can be used when there is a clear reason to force saving at a specific point. If called, that publisher must be chained:

```java
return exchange.getSession()
        .flatMap(session -> {
            session.getAttributes().put("workflow", "payment");
            return session.save()
                    .thenReturn(Map.of("saved", true));
        });
```

Do not call `session.save().subscribe()` detached. Manual saving and `WebSessionManager`'s automatic saving must be understood per repository/version; calling save repeatedly can generate extra I/O without making business operations atomic transactions.

Once the response has already begun committing or streaming its body, the application cannot arbitrarily add a new session ID header. Complete session creation/update operations before starting to stream or flush the response. With a long-lived `Flux` emitting data, do not defer session initialization to a callback that runs after the response has committed.

## 9. Ending a session with invalidate

`WebSession.invalidate()` returns `Mono<Void>`. This is an asynchronous operation, so it must be chained into the returned publisher. Example:

```java
@PostMapping("/api/logout")
public Mono<ResponseEntity<Void>> logout(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(WebSession::invalidate)
            .thenReturn(ResponseEntity.noContent().build());
}
```

When invalidation completes, the session is no longer accepted by the repository and the resolver can signal expiration to the client via cookie/header. If no prior session existed, WebFlux may still supply an unstarted `WebSession`; invalidation must be handled safely according to the implementation in use.

With Spring Security WebFlux, use the corresponding logout handler and security context repository. Do not only delete the client-side token; invalidate the session on the server so a copy of the old session ID cannot continue accessing the session.

Do not return a success response before the invalidate publisher completes. Calling `subscribe()` separately and returning `200` can let the client receive logout confirmation before the repository deletes the session or before errors are detected.

## 10. Changing the session ID and idle timeout

`WebSession` provides reactive methods for changing the identifier and retention. For example, `changeSessionId()` returns `Mono<Void>`:

```java
return exchange.getSession()
        .flatMap(session -> session.changeSessionId())
        .thenReturn(ResponseEntity.noContent().build());
```

In login flows, let Spring Security WebFlux's session fixation protection manage ID rotation. Do not generate UUIDs yourself or manually overwrite headers/cookies, as IDs must be managed by Spring Session and the repository.

`WebSession` idle timeout uses `Duration`:

```java
return exchange.getSession()
        .map(session -> {
            session.setMaxIdleTime(Duration.ofMinutes(15));
            return session.getMaxIdleTime();
        });
```

This is session timeout metadata. The reactive repository must store and enforce the corresponding duration. Cookie lifetime or how long the client retains a session ID header is a separate policy; a cookie still existing does not mean the server-side session is still valid.

## 11. Error handling in reactive chains

Errors when reading or writing a session can come from Redis, timeouts, serializers, incompatible data, or bugs in callback code. Because a publisher represents unfinished work, an error can be emitted after the controller has returned `Mono` but before the response is committed.

Errors can be handled at the handler or service level using reactive operators:

```java
return exchange.getSession()
        .flatMap(session -> session.save())
        .thenReturn(ResponseEntity.noContent().build())
        .onErrorMap(SessionStoreUnavailableException.class,
                ex -> new ResponseStatusException(
                        HttpStatus.SERVICE_UNAVAILABLE,
                        "Session store is unavailable", ex));
```

This is an illustrative example; specific exceptions depend on the repository and the application's error translation layer. Do not convert every error into `401 Unauthorized` or treat Redis errors as a missing session. If the repository is unreachable, the application cannot yet determine whether the session is valid.

`onErrorResume` can provide a fallback, but only use it when the fallback fits the business contract. For example, an endpoint reading UI state might return default content in an acceptable scenario; an endpoint requiring authentication must not create an empty session and proceed as an authenticated user.

Use `doOnError` to record non-sensitive logs/metrics; never log session IDs, cookies, or personal attributes. Let errors continue to the error handler when a failure response is needed. Avoid swallowing errors with `onErrorComplete()` if saving the session is a required precondition for the request.

## 12. Reactive context and security

Spring Security WebFlux stores and retrieves `SecurityContext` using the reactive context model. When handling the principal, use reactive APIs such as `ReactiveSecurityContextHolder` or the `Principal` method argument supported by WebFlux, rather than relying on `ThreadLocal`-based `SecurityContextHolder` as in Servlet applications.

Example of retrieving the principal from the reactive context:

```java
return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName);
```

A reactive pipeline can switch threads or schedulers. Do not assume a single fixed thread owns the session or security context. Keep operations within the same reactive chain so context propagation is managed by the framework.

A session ID remains a bearer credential. Protect cookies/headers with HTTPS, configure the resolver properly, restrict CORS, protect against XSS/CSRF based on how clients transmit identifiers, and never log the ID. If using cookies for browsers, consider `HttpOnly`, `Secure`, and `SameSite`; if using headers, the client must protect that value itself.

## 13. Concurrent requests and mutable session attributes

Reactive does not mean a session is accessed by only one request at a time. Two requests carrying the same session ID can execute concurrently on different event loops or different instances. `WebSession`'s attribute map does not automatically provide business transactions or object merging.

For example, two requests both read `cart`, each mutates the object in its own memory and saves. The later write can overwrite the earlier request's snapshot. `flatMap` within each request only coordinates that request's publisher chain; it does not lock the session cluster-wide.

For data requiring consistency such as item quantities, balances, limits, or order statuses, store the data in a business store with transactions/atomic updates and keep only reference IDs in the session. Avoid using large mutable objects as the source of truth. If multiple operations must coordinate, design optimistic locking, versioning, or an appropriate atomic update mechanism.

## 14. Streaming and long-lived processing chains

WebFlux supports `Flux` and streaming responses. Once a response starts sending data, headers may already be committed. If a session needs to be created, have its ID rotated, or have metadata updated before streaming starts, complete that operation before returning the long-lived body publisher.

Example of processing order:

```java
@GetMapping(value = "/api/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
public Mono<ResponseEntity<Flux<ServerSentEvent<String>>>> events(
        ServerWebExchange exchange) {

    return exchange.getSession()
            .map(session -> {
                session.getAttributes().put("streamStarted", true);
                Flux<ServerSentEvent<String>> body = eventService.events()
                        .map(value -> ServerSentEvent.builder(value).build());
                return ResponseEntity.ok().body(body);
            });
}
```

This example shows updating the session before the body stream is consumed. In a real application, inspect the response commit lifecycle and session persistence under your active configuration. Do not call `getSession()` from event-emitting callbacks after the stream has started.

For long-running streams, do not hold a database transaction open for the entire stream duration. The session should only provide the information needed to authenticate and start the stream; long-lived state should reside in an appropriate service or data store.

## 15. Cookie/header configuration and CORS in WebFlux

WebFlux uses `WebSessionIdResolver` to resolve session IDs. A cookie resolver fits browsers; a header resolver may fit API clients that actively manage identifiers. Resolver configuration must be consistent across all instances, and gateways must forward headers/cookies.

If a frontend on a different origin uses a custom header, CORS must allow that request header and expose the response header so JavaScript can read it. If using cross-origin cookies, configure credentials, explicit origins, and appropriate `SameSite`/`Secure` attributes. Do not enable wildcard CORS alongside credentials.

Session IDs must not be passed in URLs. Logs at ingress, gateways, WebFlux access logging, and tracing must mask cookie/header values. Clients must clear the identifier upon receiving an expiration signal from the resolver or after a successful logout.

## 16. Testing the getSession chain and reactive repository

Tests need to verify that publishers are actually subscribed to through the request lifecycle and that sessions are saved/restored properly:

| Test case | How to run | What to verify |
|---|---|---|
| Read session | Send a request with a session ID | `getSession()` restores the expected attributes |
| Create session | Send a request that sets a new attribute | Session starts/saves and response emits an identifier |
| Lazy publisher | Call `getSession()` without chaining in an isolated test | Operation is not expected to run if publisher is not subscribed |
| Update attribute | Use `map`/`flatMap` and read on the next request | Saved attribute is restored |
| Non-blocking | Run under load and inspect event-loop threads | No blocking calls in the request path |
| Logout | Call `invalidate()` and await publisher completion | Session is deleted and identifier is expired |
| Repository error | Simulate a Redis timeout | Error propagates through the chain and maps to the right status |
| Streaming | Update session before the body begins | Headers/session state are ready before response commit |
| Concurrent requests | Two requests updating the same attribute concurrently | Race behavior is characterized and business rules enforced |
| Multiple instances | Create session on A, read on B | Shared reactive repository restores the session |

Example with `WebTestClient`:

```java
EntityExchangeResult<byte[]> created = webTestClient.post()
        .uri("/api/session/cart")
        .bodyValue(new CartRequest("cart-123"))
        .exchange()
        .expectStatus().isOk()
        .expectHeader().exists("Set-Cookie")
        .expectBody()
        .returnResult();
```

The test must extract the session cookie from the response, send it back in the next request, and verify the attribute is restored. Cookie names may vary by resolver. To test real Redis behavior, use integration tests with a test Redis instance and two application contexts/instances pointing to the same store. Mocking the repository does not prove TTL, serialization, or session sharing.

For reactive pipelines, use `StepVerifier` for pure services/publishers when verifying ordering, completion, and error signals. Use `WebTestClient` to test the HTTP lifecycle, cookies/headers, and response commit. Do not merely call `subscribe()` in a test and immediately assert state, as the asynchronous operation may not have finished yet.

## 17. Common errors

| Symptom | Possible cause | How to inspect |
|---|---|---|
| Session not created or attribute not saved | `getSession()` publisher not chained or never subscribed | Return the publisher from the controller and use `map`/`flatMap` |
| Controller returns success before session updates | Calling `subscribe()` detached from the request | Compose session work into the returned publisher |
| Event loop is blocked | Calling `block()`, synchronous JDBC, or blocking libraries on the event loop | Use a reactive repository or isolate blocking work on an appropriate scheduler |
| Next request does not see attributes | Session not started/saved, response did not emit identifier, or repository save failed | Inspect response cookies/headers, lifecycle, and repository logs |
| Logout returns before session is deleted | `invalidate()` subscribed separately | Chain `Mono<Void>` invalidation into the response pipeline |
| Redis error returns 401 | Infrastructure exception mapped to missing session | Distinguish repository unavailable from non-existent session |
| Cookie/header not updated | Wrong resolver, CORS/gateway stripping header, or response already committed | Check resolver, CORS, proxy, and response lifecycle |
| Two requests overwrite session attributes | Concurrent updates on different snapshots | Move critical data to a business store with atomic updates |
| `SecurityContext` lost inside callbacks | Using `ThreadLocal` or detaching subscription from the reactive chain | Use reactive security context and keep the pipeline continuous |

## 18. Implementation principles

- Use `ServerWebExchange.getSession()` and work with `WebSession`; do not use `HttpSession` in WebFlux handlers.
- Treat `Mono<WebSession>` as a lazy publisher; chain it into the return pipeline from controllers/handlers.
- Use `map` for synchronous transformations, `flatMap` for nested publishers, and `then` when only awaiting completion.
- Do not call `block()` or manually call `subscribe()` in the request path.
- Let `WebSessionManager`/Spring Session manage saves along the response lifecycle; only call `save()` explicitly when needed and always chain the publisher.
- Chain `invalidate()` before returning a logout response.
- Use reactive repositories and dependencies compatible with WebFlux; do not wrap synchronous repositories with `block()` on the event loop.
- Distinguish repository errors from missing sessions; do not turn every error into an empty session.
- Handle concurrent requests at the business data layer; reactivity does not automatically provide distributed session locking.
- Test with `WebTestClient`, `StepVerifier`, and a real backend for cookies/headers, TTL, logout, streaming, and multiple instances.

`ServerWebExchange.getSession()` is the reactive entry point for obtaining `WebSession` in WebFlux. When the publisher is properly chained into the processing pipeline, an application can read and update attributes, let WebFlux/Spring Session persist changes along the response lifecycle, and restore the session on subsequent requests or other instances. Keeping all operations inside the reactive pipeline avoids blocking the event loop, propagates errors properly, and guarantees that logout, updates, and identifier emission complete in the right order.
