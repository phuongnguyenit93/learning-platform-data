# ReactiveSessionRepository and Maintaining a Non-Blocking Pipeline

Spring Session can manage sessions in Spring WebFlux applications through `ReactiveSessionRepository`. This repository creates, loads, saves, and deletes `Session` instances using Reactor reactive types, primarily `Mono`. Each storage operation is represented as a publisher so WebFlux can compose it into the request processing pipeline without blocking the event-loop thread synchronously.

The core principle of reactive programming is keeping the entire I/O path non-blocking. Changing the return type from `Session` to `Mono<Session>` is not enough. If blocking JDBC, `Thread.sleep()`, `block()`, or a blocking HTTP client still runs inside the publisher, the event loop is still blocked. A proper reactive chain must start from a data source with a reactive API, compose steps using operators, and let the framework subscribe at the appropriate boundary.

In WebFlux applications, Spring Session integrates with Spring Framework's `WebSession`. Normally, controllers should work with `WebSession` through `ServerWebExchange` or framework-supported parameters; `WebSessionManager` and `WebSessionStore` coordinate with `ReactiveSessionRepository` to manage the lifecycle. Call `ReactiveSessionRepository` directly only when service-layer repository operations, custom implementations, or specialized workflows require it.

## 1. What Is ReactiveSessionRepository?

`ReactiveSessionRepository` is the contract for persisting `Session` instances in a reactive, non-blocking manner. It resides in the `org.springframework.session` package and uses the generic `S extends Session` to preserve the concrete `Session` type created by the implementation.

Four primary operations:

| Method | Return Type | Meaning |
|---|---|---|
| createSession() | Mono<S> | Creates a Session that can be saved by the repository |
| findById(String id) | Mono<S> | Looks up a session by ID; if missing, the publisher completes empty |
| save(S session) | Mono<Void> | Saves the session and signals completion when finished |
| deleteById(String id) | Mono<Void> | Deletes the session; if missing, may complete without doing anything |

Abbreviated signature template:

~~~java
public interface ReactiveSessionRepository<S extends Session> {
    Mono<S> createSession();
    Mono<S> findById(String id);
    Mono<Void> save(S session);
    Mono<Void> deleteById(String id);
}
~~~

`Mono` represents zero or one value. For `save` and `delete`, `Mono<Void>` signals completion or error rather than emitting a result object. Do not call `block()` to extract values from a `Mono` during a WebFlux request.

Repositories can optimize saves by tracking changed attributes. Therefore, a `Session` should be created via `createSession()` or loaded via `findById()` from that same repository. Do not manually instantiate an arbitrary `Session` implementation and pass it to another repository to save.

## 2. How Reactive Differs from the Synchronous API

With synchronous `SessionRepository`, calling `findById()` returns a `Session` once data is loaded or the thread finishes waiting on I/O. With `ReactiveSessionRepository`, `findById()` returns a `Mono<S>`; data may be emitted later when the I/O operation completes.

Synchronous flow:

    Request thread
        |
        v
    findById(id) -------- waits on Redis/DB
        |
        v
    Session
        |
        v
    Continue processing

Reactive flow:

    Request
        |
        v
    findById(id) creates Mono
        |
        v
    Attach operators to pipeline
        |
        v
    Reactive driver performs I/O
        |
        v
    Emit Session or complete empty
        |
        v
    Pipeline continues

Reactive does not mean every operation runs in parallel. `Mono` simply describes an asynchronous result. Operators such as `map`, `flatMap`, `then`, and `switchIfEmpty` define ordering and signal forwarding. A reactive chain can serialize dependent operations without tying up a waiting thread.

## 3. WebSession Is the Preferred Integration Layer in WebFlux

Spring WebFlux uses `WebSession`, not Servlet `HttpSession`, as the reactive request session abstraction. Spring Session provides `WebSession` integration to replace the default implementation with sessions stored via `ReactiveSessionRepository`.

Key components:

| Component | Responsibility |
|---|---|
| WebSession | Session API used by WebFlux handlers/controllers |
| WebSessionManager | Finds or creates a WebSession for a request |
| WebSessionStore | Strategy for loading and saving WebSession |
| SpringSessionWebSessionStore | Adapter connecting WebSession to ReactiveSessionRepository |
| ReactiveSessionRepository | Persists Session to Redis or another reactive repository |

In a request handler, obtain the session from `ServerWebExchange`:

~~~java
@GetMapping("/preferences")
public Mono<String> getTheme(ServerWebExchange exchange) {
    return exchange.getSession()
            .map(session -> {
                Object theme = session.getAttributes().get("theme");
                return theme == null ? "light" : theme.toString();
            });
}
~~~

Updating an attribute:

~~~java
@PostMapping("/preferences/theme")
public Mono<String> updateTheme(
        @RequestParam String theme,
        ServerWebExchange exchange) {

    return exchange.getSession()
            .map(session -> {
                session.getAttributes().put("theme", theme);
                return theme;
            });
}
~~~

`WebSessionManager` and `WebSessionStore` coordinate starting, modifying, and saving the session along the request lifecycle. Controllers do not need to call a synchronous `SessionRepository` themselves. For standard flows, use `WebSession` and let Spring WebFlux manage persistence.

## 4. Configuring WebFlux with Spring Session Redis

For Redis, Spring Session provides `ReactiveRedisSessionRepository` and the `@EnableRedisWebSession` annotation to configure `WebSessionManager` together with the reactive repository.

Example:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableRedisWebSession(
    maxInactiveIntervalInSeconds = 1800,
    redisNamespace = "catalog:prod:web-session"
)
public class SessionConfiguration {
}
~~~

This configuration assumes the application already has a compatible `ReactiveRedisConnectionFactory`, typically supplied via Spring Data Redis and Lettuce. `@EnableRedisWebSession` sets up `WebSession` integration for WebFlux using Redis for session storage.

Commonly configured attributes:

- `maxInactiveIntervalInSeconds`: maximum session inactivity time, in seconds.
- `redisNamespace`: namespace prefix for session keys.
- `flushMode`: when changes are written to Redis.

By default, `ReactiveRedisSessionRepository` persists changes when `save` is called. `FlushMode.IMMEDIATE` writes as early as possible whenever the session changes. Choose flush mode based on consistency requirements and write volume; do not view `IMMEDIATE` as a way to turn a blocking driver into a reactive one.

Use the same namespace and compatible settings across every instance of an application. Each environment should have its own namespace so dev, test, and production sessions never share data.

## 5. Configuring with EnableSpringWebSession and a Custom Repository

If you are not using the specialized Redis annotation, enable `@EnableSpringWebSession` and provide exactly one `ReactiveSessionRepository` bean.

Example using `ReactiveMapSessionRepository`:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableSpringWebSession
public class WebSessionConfiguration {

    @Bean
    ReactiveSessionRepository<MapSession> reactiveSessionRepository() {
        return new ReactiveMapSessionRepository(new ConcurrentHashMap<>());
    }
}
~~~

This configuration is useful for tests, demos, or simple applications. `ConcurrentHashMap` resides in the memory of a single JVM, not a store shared across multiple instances. When running multiple nodes, each node has its own session space and clients can lose their session when requests route to another node.

`@EnableSpringWebSession` requires a `ReactiveSessionRepository` in the `ApplicationContext` and creates the `WebSessionManager` bean. This general annotation does not automatically supply every expiration or cleanup mechanism; that depends on the specific repository. When using a self-written repository, explicitly define TTL, cleanup, events, and resource bounds.

Do not declare multiple indistinguishable reactive repositories in the same `ApplicationContext` expecting Spring to automatically pick the right one. If multiple beans exist, explicitly configure which bean is used and avoid creating competing `WebSessionManager` beans.

## 6. Direct ReactiveSessionRepository: Creating and Saving Sessions

In most WebFlux handlers, `WebSession` integration is the preferred choice. However, a service might need to create a dedicated session to execute a workflow or integrate with another component.

Example creating and saving a session before returning its ID:

~~~java
public class ReactiveWorkflowSessionService<S extends Session> {

    private final ReactiveSessionRepository<S> sessions;

    public ReactiveWorkflowSessionService(ReactiveSessionRepository<S> sessions) {
        this.sessions = sessions;
    }

    public Mono<String> createSession(String workflowId) {
        return this.sessions.createSession()
                .flatMap(session -> {
                    session.setAttribute("workflow.id", workflowId);
                    session.setMaxInactiveInterval(Duration.ofMinutes(20));

                    return this.sessions.save(session)
                            .thenReturn(session.getId());
                });
    }
}
~~~

Ordered execution pipeline:

1. `createSession()` emits a `Session`.
2. `flatMap` receives the `Session` and sets attributes.
3. `save(session)` performs persistence.
4. `thenReturn` emits the session ID only after `save` completes.

If `save` fails, the `Mono` errors and the session ID is never emitted as a success result. This expresses a save boundary before handing off to a worker or another publisher.

Do not call `subscribe()` inside the service to force `save` to run. The caller must receive the `Mono` and compose it into its own pipeline.

## 7. Loading Sessions and Handling Missing Sessions

`findById()` returns `Mono<S>`. When a session does not exist or has expired, the publisher completes without emitting a `Session`. In Reactor, `null` cannot be emitted as a `Mono` element; handle empty completion with `switchIfEmpty`.

Example:

~~~java
public Mono<WorkflowState> loadWorkflow(String sessionId) {
    return this.sessions.findById(sessionId)
            .switchIfEmpty(Mono.error(
                    new SessionNotFoundException(sessionId)))
            .map(session -> new WorkflowState(
                    session.getId(),
                    session.getAttribute("workflow.id"),
                    session.getAttribute("workflow.status")
            ));
}
~~~

Do not call `block()` to check the result. Let errors propagate through the pipeline to `WebExceptionHandler`, controller advice, or the corresponding error handling layer.

If business rules permit missing sessions, use a default value:

~~~java
return sessions.findById(sessionId)
        .map(session -> session.getAttribute("theme"))
        .defaultIfEmpty("light");
~~~

Do not automatically create a new session with the old ID when `findById()` completes empty. The session may have been logged out, expired, or revoked; recreating authentication state from an old ID can violate security policy.

## 8. Updating and Saving in a Reactive Chain

When interacting directly with the repository, every required step must stay in the same pipeline. Example:

~~~java
public Mono<Void> updateStatus(String sessionId, String status) {
    return sessions.findById(sessionId)
            .switchIfEmpty(Mono.error(
                    new SessionNotFoundException(sessionId)))
            .flatMap(session -> {
                session.setAttribute("workflow.status", status);
                return sessions.save(session);
            });
}
~~~

`flatMap` is used because the callback returns `Mono<Void>`. Using `map` would produce `Mono<Mono<Void>>` and the inner save would not be composed into the outer pipeline.

To return a value after saving:

~~~java
public Mono<String> updateAndReturn(String sessionId, String status) {
    return sessions.findById(sessionId)
            .switchIfEmpty(Mono.error(
                    new SessionNotFoundException(sessionId)))
            .flatMap(session -> {
                session.setAttribute("workflow.status", status);
                return sessions.save(session)
                        .thenReturn(status);
            });
}
~~~

`thenReturn` ignores the value from the preceding publisher and emits `status` once that publisher completes. This is a common pattern for sequencing a write before returning a value or running the next step.

## 9. Deleting Sessions in a Non-Blocking Manner

`deleteById()` returns `Mono<Void>`. Return that publisher to the caller or chain the next step using `then`.

~~~java
public Mono<Void> revokeSession(String sessionId) {
    return sessions.deleteById(sessionId);
}
~~~

If you need to return a response after deletion:

~~~java
public Mono<ServerResponse> logout(String sessionId) {
    return sessions.deleteById(sessionId)
            .then(ServerResponse.noContent().build());
}
~~~

Do not call `deleteById(sessionId).block()` in a controller. Also do not assume deletion has finished the moment `deleteById()` returns; the method returns a publisher describing the work, and execution completes only when the pipeline is subscribed.

If you need to revoke the current request's `WebSession`, prefer `WebSession.invalidate()` and let `WebSession` integration handle the repository and cookie. Use `deleteById` directly when you already have a session ID and a service owns repository management.

## 10. Mono Is a Work Description, Not an Already Computed Result

A common mistake is creating a `Mono` and assuming the work has already run:

~~~java
Mono<String> sessionId = sessions.createSession()
        .map(Session::getId);
~~~

Here `sessionId` is a publisher. It is not yet a `String` and cannot be used immediately as an ID.

The right way is composing the publisher into the pipeline:

~~~java
return sessions.createSession()
        .flatMap(session -> sessions.save(session)
                .thenReturn(session.getId()));
~~~

WebFlux subscribes to the publisher returned by a controller or handler. For services, callers continue composing the publisher. Never call a detached `subscribe()` just to trigger work, because doing so detaches execution from the request and loses coordination of ordering, errors, cancellation, and context.

## 11. Never Use block(), subscribe(), or Synchronous Waits on the Event Loop

The following patterns destroy reactive benefits:

~~~java
// Do not use in a WebFlux request
Session session = sessions.findById(id).block();
sessions.save(session).block();
~~~

`block()` holds the thread until a result arrives. On an event-loop thread, a call like this can stall or starve many other requests sharing that event loop.

Nor should you call `subscribe()` inside a service:

~~~java
// Do not use to save a session and return a response immediately
sessions.save(session).subscribe();
return Mono.just("saved");
~~~

The response may be returned before the save finishes. Persistence errors also fall outside the request pipeline.

Never call `Thread.sleep()`, `Future.get()`, `CompletableFuture.join()`, or other blocking I/O on the event loop. Use appropriate reactive operators and return the publisher to the framework.

## 12. Avoid Creating Publishers from Already-Executed Blocking Calls

The following code is still blocking:

~~~java
return Mono.just(jdbcRepository.findById(id));
~~~

The JDBC call executes before `Mono.just` is even constructed. Wrapping an already-executed call in a publisher cannot make it non-blocking.

If calling a legacy blocking API is unavoidable during a transition phase, isolate it on `boundedElastic`:

~~~java
return Mono.fromCallable(() -> jdbcRepository.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
~~~

This is a compatibility measure, not a true reactive repository. A `boundedElastic` thread is still occupied while JDBC waits. Bound concurrency, set timeouts, and monitor queues. For sessions in WebFlux, prefer a `ReactiveSessionRepository` with a non-blocking driver instead of wrapping blocking JDBC around every request.

## 13. JDBC SessionRepository Does Not Become Reactive by Wrapping in Mono

`JdbcIndexedSessionRepository` uses `JdbcOperations` and implements synchronous `SessionRepository`. It is not a `ReactiveSessionRepository`. You cannot pass this bean into `@EnableSpringWebSession` or expect WebFlux to magically make JDBC operations non-blocking.

If the application needs a reactive session store, use an implementation supporting `ReactiveSessionRepository`, such as `ReactiveRedisSessionRepository`. `ReactiveMapSessionRepository` is suited for tests or where a non-blocking `Map` is provided; `ConcurrentHashMap` only shares within a single JVM.

If the system must store sessions in JDBC, you can keep using the Servlet stack with `SessionRepositoryFilter` or isolate JDBC operations onto `boundedElastic` in WebFlux as a transitional solution. Document concurrency limits clearly and accept that JDBC I/O remains blocking.

Never run `JdbcTemplate`, JPA `EntityManager`, or JDBC transactions on the event loop. Never stuff a blocking `SessionRepository` into a fake reactive adapter merely to satisfy the `Mono` return type.

## 14. Reactive Redis Data Source

`ReactiveRedisSessionRepository` uses Spring Data `ReactiveRedisOperations`. Because the driver returns publishers, the repository composes Redis operations into the Reactor pipeline without forcing event-loop threads to wait synchronously.

Production configuration typically requires:

- `ReactiveRedisConnectionFactory`, commonly using Lettuce.
- Dedicated namespaces per application and environment.
- Serialization compatible across instances.
- Appropriate timeout and connection settings.
- TTL and cleanup policies.
- Monitoring for latency, connection errors, and Redis memory usage.

`@EnableRedisWebSession` can configure both the repository and `WebSessionManager`. If constructing `ReactiveRedisSessionRepository` manually, configure `ReactiveRedisTemplate` with a serialization context matching the types stored in session attributes.

Do not use synchronous `RedisTemplate` inside a reactive session service merely because it points at the same Redis server. `RedisTemplate` and `ReactiveRedisTemplate` are distinct APIs; using the wrong template injects blocking I/O onto the event loop.

## 15. FlushMode and Persistence Timing

`ReactiveRedisSessionRepository` tracks changes on `Session` and can write only modified attributes. `FlushMode` determines when changes are pushed to Redis:

- `ON_SAVE`: default, writes when repository `save` is invoked.
- `IMMEDIATE`: writes as early as possible when changes are made.

Verify exact enum names and configuration options against your Spring Session version. With `WebSession` integration, the framework manages the save lifecycle. With code calling the repository directly, chain `save()` into the pipeline and emit handoff results only after the publisher completes.

`IMMEDIATE` can increase write operations and alter latency. It does not turn a sequence of operations into an atomic transaction, nor does it replace error handling or concurrent update control.

## 16. Mono.defer and Operation Creation Timing

`Mono.defer` defers creating the inner publisher until subscription time. This is useful when reading context or creating per-subscription operations.

Example:

~~~java
public Mono<String> createForRequest(String workflowId) {
    return Mono.defer(() -> sessions.createSession())
            .flatMap(session -> {
                session.setAttribute("workflow.id", workflowId);
                return sessions.save(session)
                        .thenReturn(session.getId());
            });
}
~~~

Not every method needs to be wrapped in `defer`. If a repository method already returns a cold publisher properly, call it directly. Use `defer` when constructing the publisher has synchronous side effects, depends on subscription-time data, or must guarantee each subscription creates a distinct operation.

Avoid placing blocking calls inside `defer` thinking `defer` makes them non-blocking. `defer` only delays invocation timing; it does not switch schedulers.

## 17. Handling Errors via Reactive Signals

In a reactive pipeline, errors propagate as terminal signals. Handle errors where sufficient business context exists.

Example mapping repository errors:

~~~java
public Mono<String> saveWorkflow(MapSession session) {
    return sessions.save(session)
            .thenReturn(session.getId())
            .onErrorMap(error ->
                    new SessionPersistenceException(
                            "Cannot persist workflow session", error));
}
~~~

Common operators:

| Operator | Purpose |
|---|---|
| doOnError | Observe or log errors; does not replace the error |
| onErrorMap | Transform exception type |
| onErrorResume | Switch to a fallback publisher on error |
| retryWhen | Retry per policy on appropriate errors |
| switchIfEmpty | Handle a publisher completing empty |
| timeout | Bound maximum wait time for a publisher |

Do not use `onErrorResume` to turn every session save error into a success result. If a session was not saved, never return the session ID as if it were persisted. Retry only safe transient errors; avoid retrying schema, serialization, or Redis authentication errors.

## 18. Retries and Idempotency

A save operation may have reached Redis before the client timed out. If retrying, the application must know whether the operation can be safely repeated.

Principles:

- Distinguish errors before sending a command from timeouts with ambiguous outcomes.
- Never retry indefinitely.
- Use backoff and jitter when the store is temporarily unavailable.
- Do not create a brand-new session on every retry if the goal is saving the same session.
- Use a workflow ID or idempotency key for business operations.
- Do not use the session ID as an idempotency key for every kind of command.
- Record metrics for retry counts and retry success rates.

If a publisher is re-subscribed, operations placed inside it will re-execute. Use `Mono.defer` and deliberate `Session` creation placement so retries do not accidentally mint multiple new sessions.

## 19. Cancellation and Client Disconnects

WebFlux supports cancellation when a subscriber is no longer interested in the result, such as when a client closes the connection or an upstream timeout cancels the pipeline. Cancellation can propagate down to publishers and drivers to stop work when supported.

However, cancellation is not rollback. A Redis command may already have been sent and executed before cancellation arrives. Therefore:

- Do not rely on cancellation to reverse a completed save.
- Do not publish downstream work before required saves complete.
- Make repeatable side effects idempotent.
- Handle ambiguous state after timeouts.
- Avoid placing side effects in `doOnNext` when strict completion ordering is required.

If you need to save a session and then publish a task, compose them sequentially:

~~~java
return sessions.save(session)
        .then(taskPublisher.publish(task))
        .thenReturn(session.getId());
~~~

When `save` fails, the task publisher does not run. When the client cancels the request, the pipeline may cancel; if work must continue independently of the client, move it to a durable workflow/outbox instead of tying job lifecycle to the HTTP request.

## 20. flatMap, concatMap, and Concurrency Bounds

`flatMap` allows inner publishers to run concurrently. This helps when processing many independent sessions, but should not be used to run order-dependent steps on the same session in parallel.

Batch processing example:

~~~java
Flux<String> savedIds = Flux.fromIterable(workflowIds)
        .flatMap(id -> createAndSaveSession(id), 16);
~~~

The parameter `16` bounds the number of simultaneously active inner publishers. If order must be preserved or each step depends on the previous one, use `concatMap`:

~~~java
return Flux.fromIterable(workflowIds)
        .concatMap(this::createAndSaveSession);
~~~

Never leave `flatMap` concurrency unbounded on large batches. It can flood Redis with requests, exhaust connection pools, and inflate memory holding pending publishers. Pick concurrency bounds based on store capacity and real measurements.

## 21. Mutable Session and Concurrent Updates

`Session` is a mutable object. Being reactive does not make that object immutable or thread-safe. Never share the same `Session` instance across multiple parallel pipelines that mutate attributes simultaneously.

Dangerous example:

~~~java
Mono<Void> first = updateCart(session);
Mono<Void> second = updatePreferences(session);

return Mono.when(first, second);
~~~

If both pipelines mutate and save the same `Session`, write ordering and dirty state become unpredictable. Serialize mutations or design independent attributes with an appropriate versioning mechanism.

`ReactiveSessionRepository` does not automatically provide a uniform compare-and-set contract across all implementations. To prevent lost updates, use atomic operations, optimistic versioning, or transactional business stores. Never use sessions as distributed counters or the source of truth for balances, orders, and inventory.

## 22. Reactor Context and Reactive Security

Reactive pipelines can switch threads between operators. Do not rely on `ThreadLocal` or imperative `SecurityContextHolder` to carry principals across steps.

In Spring Security WebFlux, use the reactive security context and framework integration APIs. When reading the principal inside a service, compose `ReactiveSecurityContextHolder` into the pipeline or receive the principal from the controller in a supported way.

Do not store session IDs or cookies inside the Reactor `Context` unnecessarily. `Context` is not a secret vault and can be observed by operators or logging code. Never log the entire context.

Session authentication and repository lookup are separate concerns: finding a `Session` does not prove the user is authorized to access a workflow or tenant. Always enforce authorization at the business layer.

## 23. Customizing ReactiveSessionRepository

When a custom repository is needed, the implementation must uphold the reactive contract and keep I/O operations non-blocking.

A conceptual skeleton:

~~~java
public final class CustomReactiveSessionRepository
        implements ReactiveSessionRepository<CustomSession> {

    @Override
    public Mono<CustomSession> createSession() {
        return Mono.fromSupplier(CustomSession::new);
    }

    @Override
    public Mono<CustomSession> findById(String id) {
        return reactiveStore.find(id);
    }

    @Override
    public Mono<Void> save(CustomSession session) {
        return reactiveStore.put(session.getId(), session);
    }

    @Override
    public Mono<Void> deleteById(String id) {
        return reactiveStore.delete(id);
    }
}
~~~

`reactiveStore` in this example represents an adapter with a genuinely reactive API. Never substitute JDBC, synchronous `Files` APIs, or blocking `RedisTemplate`.

A production implementation must also address:

- Sufficiently random, unpredictable IDs.
- Stable serialization and attribute type controls.
- TTL and expiration.
- Payload and attribute count limits.
- Delta updates where appropriate.
- Behavior when `findById` finds nothing.
- Idempotent delete per contract.
- Connection errors and retries.
- Metrics observability and cleanup.
- Consistency when multiple instances access the store concurrently.

Sessions passed to `save()` should be sessions created or loaded by that same repository. Change tracking reduces write volume and avoids rewriting entire objects unnecessarily.

## 24. Expiration and Cleanup in Reactive Repositories

`ReactiveSessionRepository` only defines the `Session` management API; not every implementation provides the same expiration and cleanup mechanism.

The reactive Redis repository can rely on Redis TTL plus repository logic to avoid returning expired sessions. `ReactiveMapSessionRepository` does not automatically turn `ConcurrentHashMap` into a distributed store or provide complete production cleanup. For a self-written repository, define:

- Where TTL is stored and updated.
- How `findById` handles expired sessions.
- Whether cleanup runs on a schedule or on access.
- Whether cleanup can contend with saves or refreshes.
- Whether expiration events are emitted.
- How auxiliary data and indexes are cleaned up.

`@EnableSpringWebSession` does not automatically configure expiration infrastructure for an arbitrary custom repository. Read implementation documentation and test real TTL behavior. Do not rely on keys being physically deleted on time to enforce authorization; the repository must reject expired sessions under its own logic.

## 25. Distinguishing the WebSession Save Lifecycle from Direct Saves

When controllers use `WebSession`, WebFlux and `WebSessionManager` manage the persistence lifecycle. Accessing `exchange.getSession()` returns `Mono<WebSession>`; when attributes change or the session starts, the integration saves according to configured lifecycle rules.

When a service calls `ReactiveSessionRepository` directly, the service is responsible for composing `save()` into the pipeline. Do not confuse the two models:

| Scenario | Approach |
|---|---|
| Controller needs to store theme, locale, or UI state | Use `WebSession` |
| Controller needs to log out the current session | Use `WebSession.invalidate()` and Spring Security logout integration |
| Service needs a dedicated session for a workflow | Use `ReactiveSessionRepository.createSession()` then `save()` |
| Worker needs to load a session by ID | Use `findById()` in a reactive pipeline |
| Application needs to integrate a custom store | Implement `ReactiveSessionRepository` and wire `WebSession` integration |

Do not try to call the repository's `save()` method on a `WebSession`. `WebSession` and `Session` are two distinct abstractions; `WebSessionStore` is the adapter managing the translation.

## 26. Testing with StepVerifier and WebTestClient

Testing reactive code requires proper subscription and signal verification. Reactor provides `StepVerifier` to test `Mono`/`Flux` without blocking inside application code.

Example testing a session-creation service:

~~~java
StepVerifier.create(service.createSession("wf-100"))
        .expectNextMatches(id -> id != null && !id.isBlank())
        .verifyComplete();
~~~

Scenarios to test:

1. `createSession` emits a `Session`.
2. `save` completes before the service emits the session ID.
3. `findById` emits the `Session` when it exists.
4. `findById` completes empty when no session exists.
5. `switchIfEmpty` converts missing sessions into a business error.
6. `deleteById` completes both when the session exists and when it does not.
7. A `save` error fails the pipeline without emitting a success result.
8. Retries apply only to selected transient errors.
9. Cancellation does not run task publishing before `save`.
10. Two pipelines do not mutate the same mutable `Session` concurrently.
11. TTL is tested against real Redis or a compatible container.
12. `WebSession` is saved and restored via `WebTestClient`.
13. Logout invalidates the session and subsequent requests are unauthenticated.
14. Multiple instances read the same session from shared Redis.
15. No `block()`, `Thread.sleep()`, or blocking JDBC exists on the event-loop path.

Use mock repositories to verify operator ordering; use Redis integration tests to verify serialization, TTL, and persistence. `WebTestClient` is well-suited for verifying reactive HTTP behavior and cookie/session lifecycles.

## 27. Troubleshooting Common Issues

| Symptom | Possible Cause | What to Check |
|---|---|---|
| WebFlux request hangs reading session | `block()` or blocking driver on the event loop | Search for `block`, JDBC, `RedisTemplate`, and blocking clients |
| Session is not saved | `save` Mono not composed or publisher unsubscribed at framework boundary | Check return chain and `flatMap`/`then` |
| Response returns before save completes | Detached `subscribe()` called and a different `Mono` returned | Chain `save` via `then` or `flatMap` |
| `findById` misses newly created session | Save incomplete, mismatched namespace, or TTL expired | Check ordering, namespace, and timeouts |
| `Mono<Mono<Void>>` | Used `map` when callback returned a publisher | Use `flatMap` |
| Missing session unhandled | Ignored `Mono.empty` | Use `switchIfEmpty`/`defaultIfEmpty` |
| Redis error causes entire request to retry endlessly | Overly broad or unbounded retry policy | Classify errors, add backoff and retry limits |
| Higher load overwhelms Redis | `flatMap` concurrency too high or flushing too often | Bound concurrency, measure writes and latency |
| Session attributes lose updates | Multiple pipelines mutate same object or lost updates | Serialize mutations, version, or use store atomics |
| JDBC running in reactive controller | Used `JdbcIndexedSessionRepository` as a reactive store | Switch to a reactive store or isolate blocking |
| Sessions never expire in custom repository | TTL/cleanup not implemented | Add expiration semantics and integration tests |

When investigating, track subscription times, completion times, schedulers, driver errors, and repository latencies. Never write raw session IDs or cookies to logs.

## 28. Non-Blocking Pipeline Implementation Workflow

Before taking `ReactiveSessionRepository` to production:

1. Confirm the application genuinely uses Spring WebFlux and `WebSession`.
2. Choose a `ReactiveSessionRepository` backed by a non-blocking I/O driver.
3. Prefer `WebSession` integration for controllers and handlers.
4. Call the repository directly only when explicit service-level lifecycle control is needed.
5. Compose create/find/save/delete with appropriate `flatMap`, `map`, `then`, and `switchIfEmpty`.
6. Never call `block()`, detached `subscribe()`, `Thread.sleep()`, or `Future.get()` on the request path.
7. Never use `JdbcIndexedSessionRepository` or blocking `RedisTemplate` on the event loop.
8. If temporarily forced to call a legacy blocking API, isolate it on `boundedElastic` with bounded concurrency.
9. Configure TTL, namespace, serializer, and cleanup per implementation.
10. Bound `flatMap` concurrency during batch processing.
11. Never share a mutable `Session` across concurrent pipelines.
12. Handle cancellation, timeouts, retries, and idempotency.
13. Test with `StepVerifier`, `WebTestClient`, and Redis integration tests.
14. Measure repository latency, connection pools, Redis memory, and persistence errors.
15. Test multiple instances to confirm every node shares the same store and namespace.

## Conclusion

`ReactiveSessionRepository` provides `createSession`, `findById`, `save`, and `deleteById` returning `Mono` so Spring Session can work with WebFlux without blocking the event loop. In web applications, use `WebSession` integration so `WebSessionManager` and `WebSessionStore` coordinate the lifecycle; call the repository directly only when services need explicit control over saving. Pipelines must compose publishers using `flatMap`, `then`, `switchIfEmpty`, and suitable operators without calling `block` or detached `subscribe`. Drivers must be genuinely reactive: wrapping blocking JDBC in a `Mono` does not make I/O non-blocking. Configure TTL and cleanup per repository, bound concurrency, avoid concurrent mutations on the same mutable `Session`, and test cancellation, errors, serialization, and persistence against real Redis before multi-instance deployment.

## References

- Spring Session API Documentation: https://docs.spring.io/spring-session/reference/api.html
- ReactiveSessionRepository Javadoc: https://docs.spring.io/spring-session/docs/current/api/org/springframework/session/ReactiveSessionRepository.html
- Spring Session WebSession Integration: https://docs.spring.io/spring-session/reference/web-session.html
- Spring Session Reactive Redis Repository: https://docs.spring.io/spring-session/reference/api.html
- Spring Framework WebFlux Reference: https://docs.spring.io/spring-framework/reference/web/webflux.html
- Project Reactor Reference Guide: https://projectreactor.io/docs/core/release/reference/
