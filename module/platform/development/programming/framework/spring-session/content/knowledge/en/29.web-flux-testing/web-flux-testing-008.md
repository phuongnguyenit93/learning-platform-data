# Ensuring No Blocking Operations Run on the Event Loop

Spring WebFlux processes requests using a reactive pipeline. With Netty, many requests are served by a small pool of event-loop threads. If a piece of code invokes a blocking operation such as synchronous JDBC, `Thread.sleep()`, `Future.get()`, or `Mono.block()` directly on the event loop, that thread cannot serve other requests while waiting. The consequence can be widespread latency spikes, cascading timeouts, and throughput exhaustion even while CPU utilization remains low.

Spring Session in WebFlux uses `WebSession` and `ReactiveSessionRepository`. Session read/write operations must be composed into the reactive pipeline so I/O happens asynchronously. Storing an attribute in `WebSession`'s map is an in-memory synchronous operation; having the repository load or save the session is the part that may involve I/O. Do not call a synchronous Servlet/JDBC repository API from the event loop and assume wrapping the result in a `Mono` makes it non-blocking.

## 1. The Event Loop and Why Blocking Causes Severe Impact

WebFlux typically runs on a non-blocking runtime such as Reactor Netty. The event loop accepts socket events, dispatches requests, executes pipeline operators, and keeps serving multiple connections. An event-loop thread is not designed to sit idle waiting on a database, filesystem, or long-held lock.

Suppose an event-loop thread handles request A and invokes a JDBC query taking 500 ms. During those 500 ms, that thread cannot process other socket events assigned to it. If multiple requests perform blocking calls simultaneously, available event-loop threads drop rapidly and other requests pile up in queues.

```mermaid
flowchart TD
    A[Event-loop thread receives request] --> B[Runs reactive pipeline]
    B --> C{Calls blocking operation?}
    C -->|No| D[Registers async I/O]
    D --> E[Event loop continues handling other requests]
    E --> F[Callback resumes pipeline when I/O completes]
    C -->|Yes| G[Thread is held while waiting]
    G --> H[Other connections wait for event loop]
    H --> I[Latency and timeouts increase]
```

Notably, a single blocking operation can affect many unrelated requests because they share the same event loop. This is why an application can have just one slow endpoint yet see latency climb across the entire WebFlux API.

## 2. Operations to Avoid in Reactive Pipelines

The examples below commonly block if invoked directly on an event-loop thread:

- `Mono.block()`, `blockFirst()`, or `blockLast()`.
- `Future.get()`, `CompletableFuture.join()`, or waiting on `CountDownLatch.await()`.
- `Thread.sleep()`.
- Synchronous JDBC, blocking JPA/Hibernate, or imperative Spring Data repositories.
- Synchronous HTTP clients such as `RestTemplate` or blocking network libraries.
- Synchronous file reads/writes on large files or slow storage.
- Waiting on monitors/locks such as `synchronized` contention, `ReentrantLock.lock()`, or unbounded semaphores.
- Spawning an external process and waiting synchronously for its result.
- Synchronous logging or audit sinks that can block on network/file I/O.

Not every synchronous-looking method is equally dangerous. Operating on an object already in memory—such as calling `session.getAttribute()` or inserting a small value into `session.getAttributes()`—is normally a very brief synchronous operation. What must be avoided is waiting on external resources or holding an event-loop thread for an uncontrolled duration.

## 3. WebSession and ReactiveSessionRepository

In WebFlux, `WebSession` is the session API for reactive requests. `WebSessionManager` retrieves or creates sessions; `WebSessionStore` is the storage abstraction; Spring Session provides `SpringSessionWebSessionStore` to connect `ReactiveSessionRepository` to WebFlux.

Repository operations follow a reactive shape:

| Operation | Typical return type | Meaning |
|---|---|---|
| `createSession()` | `Mono<S>` | Creates a new session |
| `findById(id)` | `Mono<S>` | Looks up a session; publisher may complete empty if absent |
| `save(session)` | `Mono<Void>` | Saves the session and attributes |
| `deleteById(id)` | `Mono<Void>` | Deletes the session |
| `exchange.getSession()` | `Mono<WebSession>` | Obtains the session for the current exchange |
| `session.save()` | `Mono<Void>` | Requests saving the session via the `WebSession` API |

Exact signatures may vary by version, but the principle is that a reactive repository returns `Mono`/`Flux` instead of waiting on I/O and returning synchronous results.

In Spring Session, reactive Redis is a common choice for WebFlux. The reactive repository uses a Redis client supporting non-blocking I/O. WebFlux configuration must use the reactive integration, such as `@EnableRedisWebSession` depending on version, not `@EnableRedisHttpSession` meant for Servlets.

`JdbcIndexedSessionRepository` is a synchronous repository for Servlet sessions; it does not implement `ReactiveSessionRepository`. Do not inject that JDBC repository into WebFlux and call it from a controller or `WebFilter`. If a relational database is required in WebFlux, use a supported reactive solution or a custom repository based on R2DBC.

## 4. Keep All Session Operations Inside the Reactive Chain

A controller should compose session operations into publishers rather than subscribing manually or blocking for results.

Example reading an attribute and loading cart data via a reactive service:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CartController {

    private final ReactiveCartService cartService;

    CartController(ReactiveCartService cartService) {
        this.cartService = cartService;
    }

    @GetMapping("/cart")
    Mono<CartView> cart(ServerWebExchange exchange) {
        return exchange.getSession()
                .flatMap(session ->
                        Mono.justOrEmpty(session.<String>getAttribute("cartId")))
                .flatMap(cartService::findById);
    }
}
```

`exchange.getSession()` returns `Mono<WebSession>`. `flatMap` chains the result to the next reactive operation. `Mono.justOrEmpty` converts a nullable attribute into an empty publisher. `cartService.findById` must be a reactive API if it accesses an external data store.

To return a specific response when `cartId` is missing, you can use `switchIfEmpty`:

```java
return exchange.getSession()
        .flatMap(session ->
                Mono.justOrEmpty(session.<String>getAttribute("cartId")))
        .flatMap(cartService::findById)
        .switchIfEmpty(Mono.error(new CartNotFoundException()));
```

Do not call `.block()` to grab `cartId` and continue processing. Chaining the pipeline lets Reactor manage subscription, cancellation, errors, and backpressure according to the reactive model.

## 5. Updating Sessions Without Blocking

The `WebSession` attributes map is manipulated synchronously in memory. When you need to persist changes, chain `session.save()` into the publisher and return that publisher to WebFlux.

```java
@PostMapping("/cart")
Mono<CartView> updateCart(ServerWebExchange exchange,
                         @RequestBody CartRequest request) {
    return exchange.getSession()
            .flatMap(session -> {
                session.getAttributes().put("cartId", request.cartId());
                return session.save()
                        .then(cartService.findById(request.cartId()));
            });
}
```

This example assumes `cartService.findById` returns `Mono<CartView>`. `session.save()` also returns `Mono<Void>`, so `then(...)` runs the next operation only after the session-saving publisher completes. If saving fails, the error propagates down the pipeline and the controller does not proceed as if the data had been saved.

In many applications, WebFlux/Spring Session manages saving `WebSession` automatically along the request lifecycle. Call `save()` explicitly only when you need to guarantee save ordering before a dependent operation or when required by an API/version. Never call `save().block()`.

## 6. Do Not Manually Subscribe Inside Controllers or WebFilters

A common mistake is creating a publisher and calling `subscribe()` inside a request handler:

```java
// Avoid
exchange.getSession().subscribe(session -> {
    session.getAttributes().put("lastAction", "VIEW_CART");
});

return Mono.just(ResponseEntity.ok().build());
```

This code detaches the session operation from the pipeline returned to WebFlux. The response can complete before the session is updated; errors from the detached subscription are not reflected properly in the response; and cancellation and request context are no longer coordinated together.

Return the publisher instead:

```java
return exchange.getSession()
        .doOnNext(session ->
                session.getAttributes().put("lastAction", "VIEW_CART"))
        .flatMap(WebSession::save)
        .thenReturn(ResponseEntity.ok().build());
```

`doOnNext` is suitable for short, non-blocking synchronous side effects. If a side effect needs to call a reactive API, use `flatMap` or `then` to compose that publisher into the main flow. Never use `subscribe()` to "fire and forget" work that must finish before the response is sent.

## 7. Distinguishing map, flatMap, doOnNext, and then

Choosing the right operator keeps code clear while preserving non-blocking behavior.

| Operator | Use when | Avoid using to |
|---|---|---|
| `map` | Synchronously transforming an in-memory value | Call JDBC or wait on blocking APIs |
| `flatMap` | Chaining another `Mono`/`Flux`-returning operation | Create a publisher and discard it without returning |
| `doOnNext` | Short synchronous side effects like metrics or updating a local object | Run async I/O or work that must be awaited |
| `then` | Waiting for the prior publisher to complete before switching to the next | Block a thread to obtain results |
| `switchIfEmpty` | Handling a publisher that emits no value | Replace checks for serialization/backend errors |
| `onErrorResume` | Turning an error into an intentional fallback | Mask all errors and return fake data |

Incorrect example:

```java
return exchange.getSession()
        .map(session -> blockingJdbcRepository.load(session.getId()));
```

`map` does not make JDBC reactive. `load` still executes on whichever thread runs the operator, which may be the event loop.

Correct example when the service is already reactive:

```java
return exchange.getSession()
        .flatMap(session -> reactiveRepository.load(session.getId()));
```

## 8. Avoiding Blocking APIs in Request-Handling Code

Remove patterns like the following from controllers, `WebFilter`s, reactive security filters, and callbacks executing on the event loop:

```java
// Blocks until Mono emits a value.
Cart cart = cartService.findById(cartId).block();

// Blocks until Future completes.
User user = userFuture.get();

// Halts the current thread.
Thread.sleep(1000);

// Synchronous JDBC.
Order order = jdbcTemplate.queryForObject(sql, mapper, id);
```

Replace them with the corresponding reactive APIs:

```java
return cartService.findById(cartId)
        .flatMap(cart -> userService.findById(cart.ownerId())
                .map(user -> new CartView(cart, user)));
```

If an API only exposes `CompletionStage`/`CompletableFuture` and genuinely performs asynchronous I/O, you can convert it to a `Mono`:

```java
return Mono.defer(() -> Mono.fromFuture(userClient.fetchAsync(userId)));
```

`Mono.fromFuture` integrates future completion into the pipeline. `defer` creates the future only upon subscription, avoiding calling the client prematurely when building the publisher. Never call `future.get()` or `join()` to wait on a future.

## 9. When Legacy Blocking Libraries Are Unavoidable

Some systems cannot immediately replace JDBC, legacy SDKs, or blocking file libraries. In those cases, isolate blocking operations from the event loop using `Schedulers.boundedElastic()`.

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Order> loadOrder(String orderId) {
    return Mono.fromCallable(() -> legacyJdbcRepository.findById(orderId))
            .subscribeOn(Schedulers.boundedElastic());
}
```

`Mono.fromCallable` defers invocation until subscription. `subscribeOn(boundedElastic())` shifts execution of the source and blocking work onto a scheduler built for blocking tasks.

Do not write this:

```java
// Wrong: the blocking call runs immediately when creating the Mono.
return Mono.just(legacyJdbcRepository.findById(orderId))
        .subscribeOn(Schedulers.boundedElastic());
```

In the wrong example, `findById` already ran before Reactor could shift subscription onto another scheduler. `Mono.just` merely wraps an already-computed value.

### 9.1. Limits When Using boundedElastic

`boundedElastic` is an isolation boundary for blocking operations; it does not turn JDBC or legacy SDKs into non-blocking code. It has bounded threads and queues; if blocking workload grows excessively, tasks can queue up or be rejected.

When using it:

- Set timeouts at the client/database layer so a task cannot hold a thread indefinitely.
- Cap concurrency and connection pool sizes accordingly.
- Monitor queue depth, active thread count, task latency, and rejected execution errors.
- Do not create a new scheduler per request.
- Do not move the entire pipeline onto `boundedElastic` if most operations are already reactive.
- Plan to replace blocking APIs with R2DBC/reactive clients or genuinely asynchronous services.

Do not use `Schedulers.parallel()` for blocking JDBC. The `parallel` scheduler is intended for short CPU-bound tasks; blocking its workers starves other computational work.

## 10. Do Not Use JDBC SessionRepository in WebFlux

Spring Session has two distinct API families:

| API | Environment | Nature |
|---|---|---|
| `SessionRepository<S>` | Servlet | Imperative, e.g., `JdbcIndexedSessionRepository` |
| `ReactiveSessionRepository<S>` | WebFlux | Reactive, operations return `Mono` |
| `MapSessionRepository` | Typically Servlet/in-memory tests | Imperative API and in-process data |
| Reactive Redis session repository | WebFlux | Reactive I/O to Redis |

`JdbcIndexedSessionRepository` executes synchronous JDBC. It is not a reactive repository and cannot be passed directly into `SpringSessionWebSessionStore`. If a WebFlux application needs to store sessions in a relational database, use a supported reactive repository or build an R2DBC-based implementation with clear expiration, concurrency, and cleanup semantics.

Do not do this:

```java
return Mono.fromCallable(() -> jdbcSessionRepository.findById(id));
```

This is still wrapping a blocking operation; if used in WebFlux, it would have to be offloaded to `boundedElastic` with full awareness of its limits. It does not turn `JdbcIndexedSessionRepository` into a `ReactiveSessionRepository`, nor does it guarantee `WebSession`/Spring Session contract compliance.

## 11. Do Not Block in WebFilter and Reactive Spring Security

A `WebFilter` may need to read the session to inspect state or attach metadata to the exchange. Return a publisher from the filter chain:

```java
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

class SessionAuditWebFilter implements WebFilter {

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
        if (!exchange.getRequest().getPath().value().startsWith("/account/")) {
            return chain.filter(exchange);
        }

        return exchange.getSession()
                .doOnNext(session -> {
                    // Only reads local metadata/attributes; do not call blocking services.
                    exchange.getAttributes().put("sessionPresent", !session.isExpired());
                })
                .then(chain.filter(exchange));
    }
}
```

This example only illustrates chaining publishers; an audit filter should not call `getSession()` on every request if doing so triggers unnecessary sessions. For security requirements, use a reactive `SecurityContextRepository` and appropriate Spring Security WebFlux components, not Servlet's `HttpSessionSecurityContextRepository` in a reactive stack.

Inside reactive security filters, never call `block()` to fetch the principal or session. Use `ReactiveSecurityContextHolder`, `Mono`, and `flatMap` per the reactive contract. Context propagates via Reactor Context; never assume one thread's `ThreadLocal` is present in callbacks running on another thread.

## 12. Handling Errors and Timeouts Without Blocking

Reactive pipelines should express errors through `onError` signals rather than catching exceptions and sleeping/waiting to retry. For session repositories:

- Redis/database connection timeouts must be configured on the client with upper bounds.
- Retries apply only to transient errors and operations that are safe to retry.
- Do not retry session writes indefinitely because doing so holds requests and causes cascading load.
- Use `onErrorResume` only for defined fallbacks, such as returning `503` when the session store is unavailable.
- Do not silently turn deserialization errors into empty sessions; that causes hard-to-diagnose authentication loss.
- Request cancellation should propagate to I/O publishers if supported by the client.

Example controlled fallback:

```java
return exchange.getSession()
        .flatMap(session -> session.save())
        .thenReturn(ResponseEntity.noContent().build())
        .onErrorResume(SessionStoreUnavailableException.class,
                ex -> Mono.just(ResponseEntity.status(503).build()));
```

In a real application, exceptions may be wrapped by drivers or repositories. Map errors at the service/repository layer with clear exception types instead of swallowing every `Throwable`. Response types in the example should align with the controller's generic return type.

## 13. Event Listeners and Background Tasks

A listener may be invoked when the repository emits session events or when the application processes business events. If the listener runs on the event loop or inside a reactive callback, do not invoke blocking APIs directly.

If a listener needs to perform reactive I/O, compose its publisher into a processing mechanism with a clear lifecycle. Avoid firing detached subscriptions without tracking errors, retries, or shutdown. If a listener is a synchronous Spring `@EventListener`, returning a `Mono` does not automatically guarantee the publisher is subscribed; use reactive event handling or an intentional adapter/scheduler.

For event transport, consider:

- Message listeners can process duplicates; handlers must be idempotent.
- Retries need backoff and limits.
- If events must be processed durably, use a broker with proper delivery/ack semantics rather than in-memory events.
- Do not block message-receiving threads with synchronous database calls.
- Do not use `Thread.sleep()` to delay retries; use reactive retry/backoff operators or schedulers.

## 14. Testing to Detect Blocking Operations

Functional tests alone can pass even when code still blocks the event loop. Add detection tools and tests running against the real reactive runtime.

### 14.1. BlockHound

BlockHound instruments certain blocking APIs and throws an error when they are called on threads marked non-blocking. It can be installed in the test suite:

```java
import org.junit.jupiter.api.BeforeAll;
import reactor.blockhound.BlockHound;

class ReactiveBlockingTests {

    @BeforeAll
    static void installBlockHound() {
        BlockHound.install();
    }
}
```

Then run service/controller tests on the scheduler or WebFlux runtime used by the application. If a pipeline accidentally calls `Thread.sleep`, `block()`, or another BlockHound-detected blocking API on a non-blocking thread, the test can fail.

BlockHound may require compatibility configuration with the JDK, agent, or runtime libraries. Some libraries have internal blocking segments permitted by official integrations. Allowlist only cases you thoroughly understand; never allowlist an entire application package just to make tests pass.

### 14.2. StepVerifier

`StepVerifier` verifies that publishers emit expected values, complete, or error as intended:

```java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

class SessionServiceTests {

    @Test
    void readsSessionStateReactively() {
        StepVerifier.create(sessionService.loadCart("session-123"))
                .expectNextMatches(cart -> cart.id().equals("CART-42"))
                .verifyComplete();
    }
}
```

This test assumes `loadCart` returns a publisher and the repository test double also returns reactive types. Combine with BlockHound to detect blocking calls in the pipeline, because `StepVerifier` alone does not prove there is no blocking.

### 14.3. WebTestClient and Integration Tests

`WebTestClient` tests requests/responses through the WebFlux stack. For reactive Spring Session, integration tests should:

1. Start a Redis test instance or real reactive repository.
2. Send a request that creates a session and saves an attribute.
3. Capture the session cookie from the response.
4. Send a subsequent request with the cookie and confirm the attribute is restored.
5. Send requests across another instance if production runs multiple nodes.
6. Temporarily make the backend slow or unavailable and verify timeouts/errors are returned properly without holding the event loop.
7. Enable BlockHound in a test profile and exercise commonly used session endpoints.

Do not rely solely on imperative `MapSessionRepository` to test WebFlux reactive flows. Choose a repository implementing `ReactiveSessionRepository` and matching the backend used in production.

## 15. Observing the Event Loop and Schedulers

To spot blocking in production/staging, monitor:

| Metric | Signal to watch |
|---|---|
| Event-loop thread utilization/latency | Event loop unusually busy or slow callback processing |
| Request latency percentiles | P95/P99 rising even when the backend is not overloaded |
| `boundedElastic` queue/active threads | Blocking workload exceeding isolation capacity |
| Redis/R2DBC latency | Slow reactive I/O or pool/connection issues |
| Timeout/cancel counts | Requests expiring or clients disconnecting before I/O completes |
| Thread dumps | Event-loop threads stuck in JDBC, `sleep`, monitor waits, or `Future.get` |
| BlockHound reports | Blocking calls appearing on non-blocking threads in tests |

Thread names can help identify event loops, but you should not rely solely on thread name strings as a correctness check. Combine BlockHound, tracing, metrics, and thread dumps. Never place session IDs or cookies into metric labels.

## 16. Common Anti-Patterns and Fixes

| Anti-pattern | Why it is problematic | Fix |
|---|---|---|
| `exchange.getSession().block()` | Blocks the event loop waiting for session | Return `Mono` and chain with `flatMap` |
| Calling JDBC inside `map` | JDBC runs on the current thread | Use a reactive driver/repository or isolate with `fromCallable` + `boundedElastic` |
| `Mono.just(blockingCall())` | Blocking call executes before the publisher is subscribed to | Use `Mono.fromCallable` and `subscribeOn` |
| `future.get()`/`join()` | Blocks the current thread | Use `Mono.fromFuture` for truly async APIs |
| `Thread.sleep()` for retry | Holds threads and stalls the event loop | Use bounded reactive retry/backoff |
| Calling `subscribe()` in a controller | Detaches work from the request lifecycle | Return the publisher from the controller |
| Using `Schedulers.parallel()` for JDBC | Blocks CPU-bound workers | Use `boundedElastic` temporarily or switch to reactive I/O |
| Using `JdbcIndexedSessionRepository` directly in WebFlux | Imperative repository fails the reactive contract | Use an appropriate `ReactiveSessionRepository` |
| Offloading all code to `boundedElastic` | Increases thread/queue pressure and masks blocking | Offload only the exact legacy blocking segment |
| Catching all errors and returning an empty session | Masks backend/serialization failures | Map errors intentionally, log safely, and return an appropriate status |

## 17. Review Checklist for a WebFlux Session Flow

When auditing an endpoint that uses sessions, follow this sequence:

1. Determine whether the endpoint truly needs to create/read `WebSession`; avoid creating sessions in filters merely to log.
2. Check whether the injected repository implements `ReactiveSessionRepository`.
3. Trace every call in controllers, services, `WebFilter`s, and security filters; look for `block`, `get`, `join`, `sleep`, JDBC/JPA, and synchronous clients.
4. Ensure publishers from `exchange.getSession()`, repositories, and services are chained via `flatMap`/`then` and returned.
5. If an unavoidable blocking API remains, wrap only that call in `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` with timeouts and concurrency caps.
6. Never call `subscribe()` manually for work that must finish before the response.
7. Run BlockHound with `StepVerifier`/`WebTestClient` across login, session read, update, logout, and backend failure scenarios.
8. Monitor event-loop latency, scheduler queues, repository latency, and timeouts in staging.
9. Test multiple instances if the session store is shared.
10. Remove blocking adapters once a matching reactive client/repository is available.

## 18. Key Principles to Remember

- The WebFlux event loop must stay ready to process events; never use it to wait on databases, files, locks, or futures.
- `WebSession` and `ReactiveSessionRepository` provide reactive APIs; chain operations with `flatMap` and `then`, and return publishers.
- Reading/writing attributes in the local map can be synchronous; repository I/O must be non-blocking.
- Do not call `block`, `blockFirst`, `blockLast`, `Future.get`, `join`, or `Thread.sleep` inside reactive request flows.
- Do not call detached `subscribe()` inside controllers/`WebFilter`s for work belonging to the request lifecycle.
- Use appropriate reactive Redis/R2DBC clients; `JdbcIndexedSessionRepository` is an imperative Servlet repository, not a reactive repository.
- When a blocking API cannot yet be removed, use `Mono.fromCallable` with `subscribeOn(Schedulers.boundedElastic())`, timeouts, and concurrency caps.
- Do not use `Mono.just(blockingCall())` or `Schedulers.parallel()` for blocking I/O.
- Use BlockHound, `StepVerifier`, `WebTestClient`, metrics, and thread dumps to detect blocking.
- Backend errors must be propagated and handled intentionally; never mask them with empty sessions or silent local fallbacks.
