# Do Not Block Event-Loop Threads with a Synchronous Repository

Spring WebFlux processes requests in a reactive model, typically running on a small number of event-loop threads reused across many connections. Every I/O operation in the pipeline must yield control back to the event loop until a result arrives. If a synchronous session repository executes JDBC queries, blocking Redis calls, or network I/O directly on the event loop, that thread is held while waiting. Many concurrent requests can exhaust the event loop, drive up latency, and make the entire application unresponsive.

Spring Session WebFlux uses the `WebSession` and `ReactiveSessionRepository` model. A reactive repository returns `Mono` so read, write, and delete operations compose into the pipeline without blocking event-loop threads. When a synchronous repository must be integrated temporarily, isolate the blocking calls on a scheduler dedicated to blocking work and clearly understand the limits of that bridge.

## 1. How does the event loop in WebFlux work?

WebFlux typically uses Reactor Netty. Instead of spawning a dedicated thread per request, the server uses a pool of event-loop threads to receive socket data, handle I/O events, and resume ready pipelines.

A single event loop can serve many connections. When a pipeline invokes a non-blocking I/O API, that API registers the operation and returns immediately; the event loop is free to serve other connections. When data arrives, Reactor resumes the pipeline on an appropriate thread.

Overview flow:

```mermaid
flowchart LR
    A["Request A"] --> E["Event loop"]
    B["Request B"] --> E
    C["Request C"] --> E
    E --> N["Non-blocking I/O"]
    N --> W["Wait for events without holding the thread"]
    W --> E
    E --> R["Resume pipeline and response"]
```

This benefit holds only when operations inside the pipeline are non-blocking. A single blocking call can pin an event-loop thread while waiting on a database or network. During that time, the event loop cannot process the other connections assigned to it.

WebFlux does not automatically make every library non-blocking. If a controller returns `Mono` but performs synchronous JDBC inside it, the entire JDBC segment remains blocking.

## 2. Why do synchronous session repositories cause trouble?

A synchronous repository typically has methods returning results directly:

```java
Session createSession();
Session findById(String id);
void save(Session session);
void deleteById(String id);
```

These methods return only after the storage operation completes or fails. If called on the event loop, the thread waits for the duration of the query.

Unsafe example:

```java
@GetMapping("/profile")
Mono<Profile> profile(ServerWebExchange exchange) {
    return exchange.getSession()
            .map(webSession -> {
                // Blocking call inside a pipeline callback.
                Session session = blockingRepository.findById(
                        webSession.getId()
                );
                return profileFrom(session);
            });
}
```

This snippet also illustrates an architectural mistake: WebFlux already supplies `WebSession` via the session manager, so controllers should not manually look up a synchronous Servlet repository using the same ID. When you need session access, use the `WebSession` API. When you need a separate data store, integrate it with a reactive API.

Even a blocking call taking a few tens of milliseconds can have a huge impact under concurrent requests. Once the event loop is held, other requests may wait before even beginning processing, causing latency to climb with load.

## 3. Signs that the event loop is being blocked

Common symptoms include:

- Latency spikes sharply as concurrent requests increase, even when CPU is nowhere near saturation.
- Many unrelated requests slow down together when a single database query runs slowly.
- Thread dumps show threads named `reactor-http-nio-*` waiting inside a JDBC driver, socket read, or synchronous call.
- Warnings logged about blocking calls on non-blocking threads when BlockHound is active.
- Throughput drops abruptly after adding a synchronous Redis/JDBC call inside a filter or controller.
- Clustered timeouts and gateway errors occur whenever one dependency slows down.

Distinguish event-loop blocking from database overload. A slow database may be the initial trigger, but when synchronous operations run on the event loop, one slow query stalls processing for many other requests too.

Monitor connection pools, query durations, scheduler queues, active thread counts, and percentile latencies as well. Looking only at CPU or average request rate can miss event-loop starvation.

## 4. Spring Session WebFlux uses WebSession and a reactive repository

In Servlet, Spring Session replaces `HttpSession` through `SessionRepositoryFilter` and `SessionRepository`. In WebFlux, the model differs:

| Servlet | WebFlux |
|---|---|
| `HttpSession` | `WebSession` |
| `SessionRepository` | `ReactiveSessionRepository` |
| `SessionRepositoryFilter` | `WebSessionManager` / `WebSessionStore` |
| `HttpSessionIdResolver` | `WebSessionIdResolver` |
| Cookie or header resolver for Servlet | Cookie or header resolver for WebFlux |

`ReactiveSessionRepository` provides asynchronous operations, typically shaped as:

```java
Mono<S> createSession();
Mono<S> findById(String id);
Mono<Void> save(S session);
Mono<Void> deleteById(String id);
```

`WebSession` is the abstraction used by WebFlux handlers. `SpringSessionWebSessionStore` connects WebFlux's session manager to Spring Session's reactive repository. The session ID is resolved via `WebSessionIdResolver`, such as a cookie resolver or header resolver.

Do not use `SessionRepositoryFilter` or `HttpSession` to configure sessions for WebFlux. Those are Servlet stack APIs. Likewise, `@EnableJdbcHttpSession` is a synchronous Servlet/JDBC configuration; it does not magically become a reactive repository just because controllers return `Mono`.

## 5. Using reactive Redis for WebFlux

Spring Session provides reactive Redis integration for WebFlux. Reactive configuration uses `@EnableRedisWebSession` together with `ReactiveRedisConnectionFactory`. With Lettuce, a connection factory may support both synchronous and reactive Redis APIs, but the WebFlux integration must use the reactive interface.

Configuration example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;
import org.springframework.data.redis.connection.ReactiveRedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;
import org.springframework.context.annotation.Bean;

@Configuration(proxyBeanMethods = false)
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
public class ReactiveSessionConfiguration {

    @Bean
    ReactiveRedisConnectionFactory reactiveRedisConnectionFactory() {
        return new LettuceConnectionFactory("localhost", 6379);
    }
}
```

This example illustrates reactive Spring Session Redis configuration; in real applications, host, port, password, TLS, and timeouts must come from environment configuration or a secret store. Use Spring Session and Spring Data Redis versions compatible with your project's Spring Boot version.

With Spring Boot auto-configuration, you can configure the Redis connection via properties and let Boot set up the appropriate components. When using explicit `@EnableRedisWebSession` configuration, avoid enabling another session configuration that also creates a repository or `WebSession` manager.

Reactive Redis expresses network operations as publishers. That does not mean everything in the pipeline automatically becomes non-blocking: custom serializers, callbacks, or application code can still invoke blocking libraries. Inspect the entire request path.

## 6. Accessing WebSession reactively

In WebFlux, `ServerWebExchange.getSession()` returns `Mono<WebSession>`. Applications should compose attribute reads and updates into the pipeline.

Example reading an attribute:

```java
@GetMapping("/cart")
Mono<CartView> cart(ServerWebExchange exchange) {
    return exchange.getSession()
            .map(session -> session.getAttribute("cartId"))
            .flatMap(cartService::findCart);
}
```

Example updating an attribute:

```java
@PostMapping("/cart")
Mono<Void> rememberCart(
        ServerWebExchange exchange,
        @RequestBody CartRequest request) {

    return exchange.getSession()
            .doOnNext(session ->
                    session.getAttributes().put("cartId", request.cartId()))
            .then();
}
```

`getAttributes()` returns the in-memory session attribute map for the current session. Accessing that map is a local operation; initial session lookup and persisting changes are managed by the WebFlux session infrastructure.

Ordinarily, the WebFlux session manager saves changes along with the response lifecycle. When you need to explicitly request saving before another processing step, call `WebSession.save()` and compose the returned publisher into the pipeline:

```java
return exchange.getSession()
        .flatMap(session -> {
            session.getAttributes().put("workflowStep", "confirmed");
            return session.save();
        });
```

Do not call `subscribe()` manually in a controller to trigger saving the session. Return the publisher so the framework manages subscription, errors, request cancellation, and response commit timing.

## 7. Do not call block() in the pipeline

A common but dangerous pattern is calling `block()` to extract a value from a publisher:

```java
@GetMapping("/account")
Mono<Account> account(ServerWebExchange exchange) {
    WebSession session = exchange.getSession().block(); // Do not use
    String accountId = session.getAttribute("accountId");
    return accountService.findById(accountId);
}
```

`block()` waits synchronously for the result on the current thread. If the current thread is an event loop, it is blocked. In some cases Reactor detects this and throws an error when blocking on a non-blocking thread; in other cases, the thread remains pinned and causes stalls.

Keep data inside the pipeline using `map`, `flatMap`, `zip`, and appropriate operators:

```java
@GetMapping("/account")
Mono<Account> account(ServerWebExchange exchange) {
    return exchange.getSession()
            .map(session -> session.getAttribute("accountId"))
            .flatMap(accountService::findById);
}
```

Also avoid equivalent synchronous waits such as `blockFirst()`, `blockLast()`, `Future.get()`, or `join()` on the event-loop path. Do not spawn a detached subscription with `subscribe()` in a controller and return the response before work finishes; that severs the link to the request lifecycle and error handling.

## 8. When is an adapter for a synchronous repository needed?

Sometimes an existing system already has a synchronous repository that cannot be replaced immediately. You can build an adapter implementing `ReactiveSessionRepository` and offload each blocking operation to a scheduler dedicated to blocking work.

This is a transitional workaround, not a way to turn a synchronous driver into a reactive driver. A thread pool still blocks waiting on I/O—it merely avoids occupying event-loop threads. Scheduler thread counts and queues are bounded; if the database slows down or traffic exceeds capacity, queues still grow and requests still time out.

The adapter must ensure:
- The synchronous repository is never invoked before the publisher is subscribed to.
- Every blocking call executes on a scheduler designated for blocking work.
- Synchronous exceptions are propagated as publisher error signals.
- No manual subscriptions are created inside the adapter.
- Concurrency and queue limits match the connection pool.
- The scheduler has a managed lifecycle and is disposed when the application shuts down.

## 9. Example adapter using boundedElastic

Suppose an existing synchronous `SessionRepository<S>` needs a temporary bridge:

```java
final class BlockingSessionRepositoryAdapter<S extends Session>
        implements ReactiveSessionRepository<S> {

    private final SessionRepository<S> delegate;
    private final Scheduler blockingScheduler;

    BlockingSessionRepositoryAdapter(
            SessionRepository<S> delegate,
            Scheduler blockingScheduler) {
        this.delegate = delegate;
        this.blockingScheduler = blockingScheduler;
    }

    @Override
    public Mono<S> createSession() {
        return Mono.fromCallable(delegate::createSession)
                .subscribeOn(blockingScheduler);
    }

    @Override
    public Mono<S> findById(String id) {
        return Mono.fromCallable(() -> delegate.findById(id))
                .subscribeOn(blockingScheduler);
    }

    @Override
    public Mono<Void> save(S session) {
        return Mono.fromRunnable(() -> delegate.save(session))
                .subscribeOn(blockingScheduler)
                .then();
    }

    @Override
    public Mono<Void> deleteById(String id) {
        return Mono.fromRunnable(() -> delegate.deleteById(id))
                .subscribeOn(blockingScheduler)
                .then();
    }
}
```

This example assumes a Spring Session version with reactive repository signatures matching the API above. Verify the actual interface in your project's version when implementing an adapter.

You can create a bounded scheduler:

```java
@Bean(destroyMethod = "dispose")
Scheduler sessionBlockingScheduler() {
    return Schedulers.newBoundedElastic(
            12,
            2000,
            "session-blocking"
    );
}
```

These numbers are examples, not optimal defaults. `threadCap` limits concurrent executing threads; `queuedTaskCap` limits queued tasks per Reactor configuration. Size them according to connection pools, query times, replica counts, and real load. Do not set the thread pool many times larger than the database connection limit without good reason.

## 10. Why must subscribeOn be placed in the right spot?

In the adapter, `Mono.fromCallable` or `Mono.fromRunnable` defers the blocking call until subscription. `subscribeOn(blockingScheduler)` moves source execution onto the chosen scheduler.

Correct approach:

```java
Mono.fromCallable(() -> blockingRepository.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
```

Incorrect approach:

```java
Mono.just(blockingRepository.findById(id))
        .publishOn(Schedulers.boundedElastic());
```

In the incorrect example, `blockingRepository.findById(id)` is invoked immediately when constructing `Mono.just`, on the current thread. `publishOn` only switches downstream operators to another scheduler; it does not move a call that has already happened.

A similar mistake is calling a blocking method inside an expression evaluated before the publisher is constructed. Place the call inside `fromCallable` or `fromRunnable`, then apply `subscribeOn`.

## 11. BoundedElastic is only a bridge, not a complete reactive solution

Using `boundedElastic` keeps the event loop from waiting on JDBC, yet limitations remain:

- Every query still occupies a worker thread for the entire duration of I/O.
- Worker threads and queues are finite; under overload, tasks must wait or get rejected.
- The database connection pool has its own limits; adding threads does not make the database faster.
- `ThreadLocal` transaction or security contexts may not automatically cross scheduler boundaries.
- Request cancellation does not necessarily abort an in-flight JDBC query.
- The adapter does not provide true backpressure to the database system the way a genuine reactive driver does.
- If the synchronous repository is also called from filters, listeners, or services outside the adapter, the event loop can still be blocked.

If JDBC must remain in place long term, treat it as an isolated, monitored blocking zone. For high-throughput workloads, consider migrating the session store to reactive Redis or building a repository on a suitable reactive driver.

## 12. Do not use inappropriate schedulers

Do not offload JDBC tasks to `Schedulers.parallel()` or `Schedulers.immediate()`. The `parallel` scheduler is designed for short CPU-bound tasks, not I/O calls that can wait for a long time. Pinning parallel workers while waiting on a database can starve compute workers.

`Schedulers.boundedElastic()` is the standard Reactor choice for isolating blocking I/O. For applications with dedicated session traffic, a separate bounded elastic scheduler lets you observe queues and cap resources independently.

Do not create a new scheduler per request. Create one shared scheduler in the application context, give it a recognizable name, configure bounds, and dispose it on application shutdown.

## 13. Transactions and context propagation

JDBC transactions are typically bound to threads via Spring's synchronous transaction manager mechanism. When an adapter shifts an operation to another scheduler, a transaction open on the event-loop thread does not automatically move onto the worker thread.

This means:
- Do not assume a JDBC transaction opened in a controller spans a session repository operation running on `boundedElastic`.
- Do not call blocking JDBC inside a reactive transaction and expect an R2DBC transaction manager to manage it.
- If the blocking segment needs a transaction, establish an appropriate transaction boundary inside the blocking zone, typically via a service proxy executing on the worker thread.
- Do not treat session transactions as cross-store business transactions.

Reactive transaction managers rely on Reactor Context instead of traditional `ThreadLocal`. Across scheduler switches, Reactor Context continues flowing with the subscription, whereas `ThreadLocal`-based APIs require explicit context propagation configuration when needed. Test security contexts, tracing, and transactions across scheduler boundaries.

## 14. Reactive repositories and JDBC storage

`spring-session-jdbc` provides a synchronous JDBC repository for Servlet `HttpSession`. It does not become non-blocking when called from a WebFlux handler. If an application needs native WebFlux, use a compatible `ReactiveSessionRepository` implementation.

If sessions must reside in a relational database:
- Use a `boundedElastic` adapter as a transitional measure with explicit load limits.
- Or build a reactive implementation on R2DBC if schema, transactions, and session semantics are designed to support it.
- Or place a dedicated session service behind a reactive/non-blocking protocol.
- Do not assume Spring Session JDBC comes with an R2DBC adapter just because both speak SQL.

A reactive implementation must handle create, find, save, delete, timeouts, serialization, and race conditions. Ensure operations preserve consistent semantics when multiple requests update the same session concurrently.

## 15. Do not call blocking Redis in WebFlux

Spring Data Redis includes both synchronous and reactive APIs. The same application may contain both `RedisConnectionFactory` and `ReactiveRedisConnectionFactory` beans, yet calling synchronous `RedisTemplate` on the event loop is still blocking.

If writing custom Redis access code in WebFlux:
- Use `ReactiveRedisTemplate` or the corresponding reactive API.
- Compose results with `Mono` and `Flux`.
- Never call `RedisTemplate.opsForValue().get()` inside an event-loop callback.
- Never use `block()` to convert a publisher into a synchronous result.

When using reactive Spring Session Redis, let the repository and `WebSession` integration manage session operations. Do not reach into the repository's internal key structures to mutate sessions directly, as key layout, serialization, and expiration are implementation details that can change.

## 16. Integrating with Spring Security WebFlux

Spring Security WebFlux works with `SecurityWebFilterChain` and a reactive security context. If storing the security context in `WebSession`, reading and writing the session must remain within the reactive pipeline.

Do not call `SecurityContextRepository.load()` assuming synchronous execution. Use Spring Security WebFlux's reactive APIs and ensure the session repository is configured properly before the security filter chain.

When diagnosing slow requests after login, inspect all of:
- Session and security context load time.
- Authentication time or identity provider calls.
- Blocking calls inside custom `WebFilter` instances or authentication managers.
- Session save operations when the response completes.
- Schedulers and connection pools of the session store.

A reactive session repository cannot compensate for a custom security filter calling JDBC or a synchronous HTTP client on the event loop.

## 17. Handling timeouts, errors, and request cancellation

A reactive repository should emit errors into the publisher so the pipeline can handle them with `onErrorResume`, `retryWhen`, or a `WebExceptionHandler`. Do not swallow errors by returning an empty session in all cases, because a session store connection failure is different from a non-existent session ID.

Distinguish:
- Session ID not found or expired: request proceeds as having no session.
- Redis/JDBC timeout: session store failed to respond in time; return an appropriate error and observe the incident.
- Serialization error: session data cannot be restored; diagnose serializer version and payload.
- Request cancelled: do not spawn detached subscriptions to keep writing sessions outside the request lifecycle unless business requirements explicitly demand it with dedicated handling.

Retries should apply only to transient failures, with bounded attempts and backoff. Overly broad retries can amplify load on an already strained data store. For writes, assess idempotency and the risk of a request succeeding on the store while the response is lost.

## 18. Testing to detect blocking calls

### BlockHound

BlockHound can detect certain blocking calls on threads marked non-blocking during tests. Test configuration must be compatible with your Reactor and JDK versions:

```java
@BeforeAll
static void installBlockHound() {
    BlockHound.install();
}
```

When BlockHound detects JDBC or a blocking API on the event loop, the test fails with thread and stack trace details. Certain libraries or JDK internals may require specific integrations or allowlists; do not add overly broad allowlists just to make tests pass.

### WebTestClient and StepVerifier

Use `WebTestClient` to test WebFlux endpoints and `StepVerifier` to test repository publishers:

```java
StepVerifier.create(reactiveSessionRepository.findById(sessionId))
        .expectNextMatches(session -> session.getId().equals(sessionId))
        .verifyComplete();
```

Beyond functional tests, also:
- Record thread names at repository access points.
- Confirm any blocking adapter executes on `session-blocking-*` threads, never `reactor-http-nio-*`.
- Generate concurrent load and measure p95/p99 latency.
- Inject artificial datastore slowdown in tests to verify the event loop keeps serving independent requests.
- Inspect scheduler queues, connection pools, and timeout behavior.
- Test request cancellation while the repository has an operation in flight.

Tests should not merely assert HTTP 200. They need to prove blocking work is isolated and resource usage remains bounded when the datastore slows down.

## 19. Operational observability

Metrics to monitor include:
- Event-loop pending tasks, event-loop latency, and request processing duration.
- BlockHound failures in tests or blocking warnings from monitoring agents.
- Active workers and queue depth of `boundedElastic`.
- Connection pool active/idle/pending counts and acquire timeouts.
- Redis command latency or JDBC query latency.
- Repository error, timeout, and retry rates.
- Session size, serialization time, and save frequency.
- Session restoration failures after rolling deployments.

When the event loop slows down, collect thread stack traces before increasing event-loop thread counts. Increasing event-loop threads may partially mask symptoms without fixing the blocking call. When `boundedElastic` queues grow, inspect slow queries and the database pool before raising the thread cap.

## 20. Safe selection workflow

Before integrating a session repository into WebFlux:

1. Identify whether the application runs Servlet or WebFlux.
2. Use `WebSession` and `ReactiveSessionRepository` for WebFlux.
3. Prefer stores with reactive APIs, such as reactive Redis.
4. Never call a synchronous `SessionRepository` on the event loop.
5. If an adapter is required, wrap each call in `fromCallable` or `fromRunnable` with `subscribeOn(boundedElastic)`.
6. Cap the scheduler according to datastore capacity and connection pool limits.
7. Never use `block()`, `Future.get()`, or manual subscriptions in the request pipeline.
8. Test with BlockHound, `WebTestClient`, and concurrent load.
9. Monitor event-loop latency, scheduler queues, and datastore latency after deployment.

WebFlux preserves non-blocking throughput only when the entire request path honors the reactive model. A synchronous session repository can stall the event loop even when controllers return `Mono`. Prefer `ReactiveSessionRepository` with a reactive store; if you must bridge from a blocking repository, isolate it on a bounded `boundedElastic` scheduler with clear limits, testing, and monitoring.
