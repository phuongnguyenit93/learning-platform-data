# Creating, Reading, Saving, and Deleting Sessions in a `Mono` Chain

With Spring Session reactive, the repository provides operations to create, find, save, and delete sessions as `Mono`. This allows a WebFlux application to combine session operations with other reactive queries without blocking the event loop. Each operation executes only when the publisher is subscribed to; therefore, how you compose `Mono` determines execution order, data propagation, and error handling.

The core APIs reside in `ReactiveSessionRepository<S extends Session>`:

- `createSession()` creates a new session and returns `Mono<S>`.
- `findById(id)` finds a session by ID and returns `Mono<S>`; if no valid session exists, the publisher completes empty.
- `save(session)` persists session state and returns `Mono<Void>`.
- `deleteById(id)` deletes a session and returns `Mono<Void>`.

In this lesson, operations are composed using `flatMap`, `map`, `then`, `switchIfEmpty`, and `onErrorResume`. Examples use reactive Redis as the store, though the publisher composition patterns apply to other reactive repositories as well. In a typical WebFlux application, controllers should prefer `WebSession`; calling the repository directly suits infrastructure services, administrative tasks, tests, or flows requiring explicit control over persistence operations.

## 1. Why Do Operations Return `Mono`?

`Mono<T>` represents an asynchronous result that can emit at most one item of type `T`, or complete without emitting anything. `Mono<Void>` represents an operation that only signals completion or error without returning data.

| API | Return Type | Meaning |
|---|---|---|
| `createSession()` | `Mono<S>` | A new session when creation succeeds |
| `findById(id)` | `Mono<S>` | The found session or `Mono.empty()` |
| `save(session)` | `Mono<Void>` | Completes when saving finishes, or emits an error |
| `deleteById(id)` | `Mono<Void>` | Completes when deletion finishes, or emits an error |

Publishers are typically lazy: calling `repository.save(session)` only builds an operation description. Redis access happens when the publisher is subscribed to, such as when WebFlux writes the response or when a test uses `StepVerifier`.

Therefore, the following code does not save the session:

```java
repository.save(session); // Creates a Mono, but nobody subscribes.
return Mono.just("Processed");
```

The session-saving publisher was discarded. You must return that publisher or chain it into the returned pipeline:

```java
return repository.save(session)
        .thenReturn("Session saved");
```

Do not call `subscribe()` manually in a service just to force an operation to run. Doing so detaches the operation from the request lifecycle, prevents the caller from awaiting the result, and makes error handling difficult. Let the framework or higher calling layer subscribe to the returned publisher.

## 2. Creating a Session with `createSession()`

`createSession()` creates a new session object with an ID and initial values provided by the implementation. At this stage, the session may not yet be written to Redis; durable persistence happens via `save(session)` per the repository contract.

Example creating a session containing a cart ID:

```java
import java.time.Duration;

import org.springframework.session.ReactiveSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class ReactiveSessionService<S extends Session> {
    private final ReactiveSessionRepository<S> repository;

    ReactiveSessionService(
            ReactiveSessionRepository<S> repository) {
        this.repository = repository;
    }

    Mono<String> createCheckoutSession(String cartId) {
        return repository.createSession()
                .flatMap(session -> {
                    session.setMaxInactiveInterval(Duration.ofMinutes(30));
                    session.setAttribute("checkout.cartId", cartId);
                    session.setAttribute("checkout.step", 1);
                    return repository.save(session)
                            .thenReturn(session.getId());
                });
    }
}
```

In this example, `flatMap` receives the created session, sets the timeout and attributes, and then waits for `save` to complete before emitting the session ID. `thenReturn` discards the `Void` result of the save operation and emits the generated ID.

Do not return the ID to the client before saving succeeds if the client will immediately use that ID to read the session. If `save` fails, the chain emits an error and does not emit the ID as a successful result.

### `map` or `flatMap`?

Use `map` when synchronously transforming one value into another. Use `flatMap` when the transformation function returns another publisher and you need to chain that publisher into the sequence.

```java
Mono<String> id = repository.createSession()
        .map(Session::getId);
```

The snippet above only extracts the ID from the session; it does not save the session. When you need to save before returning the ID, use `flatMap`:

```java
Mono<String> id = repository.createSession()
        .flatMap(session -> repository.save(session)
                .thenReturn(session.getId()));
```

## 3. Reading a Session with `findById()`

`findById(id)` returns the session if the repository finds a valid one. If the ID does not exist, or the session has expired or been deleted, the publisher normally completes empty rather than emitting `null`.

```java
Mono<SessionView> findSession(String sessionId) {
    return repository.findById(sessionId)
            .map(session -> new SessionView(
                    session.getId(),
                    session.getCreationTime(),
                    session.getLastAccessedTime(),
                    session.getAttribute("checkout.cartId")));
}
```

In the example, `map` runs only when the repository emits a session. If the repository returns `Mono.empty()`, the result is also `Mono.empty()`.

A DTO can be defined as follows:

```java
import java.time.Instant;

record SessionView(
        String sessionId,
        Instant createdAt,
        Instant lastAccessAt,
        String cartId) {
}
```

This DTO is an example for internal services. Do not expose real session IDs in public APIs without a clear need and explicit protection mechanisms; a session ID is a bearer credential granting access to the session. User-facing APIs should return selected metadata, not raw session attributes.

### Handling `Mono.empty()` with `switchIfEmpty`

If business logic needs to raise an error when a session is not found, use `switchIfEmpty`:

```java
Mono<SessionView> findRequiredSession(String sessionId) {
    return repository.findById(sessionId)
            .switchIfEmpty(Mono.error(
                    new SessionNotFoundException("Session not found")))
            .map(session -> new SessionView(
                    session.getId(),
                    session.getCreationTime(),
                    session.getLastAccessedTime(),
                    session.getAttribute("checkout.cartId")));
}
```

`switchIfEmpty` runs the alternative branch only when the publisher completes without emitting an item. It does not catch Redis connection errors; errors are handled by error operators such as `onErrorResume`.

If creating the fallback error is expensive or requires lazy evaluation, use `Mono.defer(...)` so the publisher is created only when that branch is actually taken.

## 4. Updating and Saving a Session with `save()`

Once a session is loaded, you can modify attributes and call `save(session)`. The repository persists the new state according to the implementation's semantics.

```java
Mono<Void> updateCheckoutStep(String sessionId, int nextStep) {
    return repository.findById(sessionId)
            .switchIfEmpty(Mono.error(
                    new SessionNotFoundException("Session no longer exists")))
            .flatMap(session -> {
                session.setAttribute("checkout.step", nextStep);
                return repository.save(session);
            });
}
```

The processing chain has three steps:

1. `findById` loads the session.
2. `flatMap` updates the attribute once the session is available.
3. `save` is subscribed to as part of the returned publisher; `Mono<Void>` completes only after the save operation finishes.

Do not use `map` to return `repository.save(session)`, as the result would be `Mono<Mono<Void>>`—a nested publisher. Use `flatMap` to flatten the publisher.

### Saving Attributes and Mutable Objects

If an attribute is a mutable object, understand how the repository and save mode detect changes. Example:

```java
CartState cart = session.getAttribute("cart");
cart.addItem(productId);
session.setAttribute("cart", cart);
return repository.save(session);
```

Re-setting the attribute after mutating the object makes the change explicit to mechanisms that track attribute-set operations. Better yet, keep sessions small: store `cartId` in the session and store cart details in the business database.

## 5. Deleting a Session with `deleteById()`

`deleteById(id)` deletes a session by ID at the repository layer and returns `Mono<Void>`. There is no result item to map; the caller cares whether the operation completes or emits an error.

```java
Mono<Void> deleteSession(String sessionId) {
    return repository.deleteById(sessionId);
}
```

You can chain an action after successful deletion using `then`:

```java
Mono<String> deleteAndConfirm(String sessionId) {
    return repository.deleteById(sessionId)
            .thenReturn("Session deletion requested");
}
```

The confirmation message should be emitted only after the deletion publisher completes. If Redis errors, the publisher emits an error and `thenReturn` does not run.

`deleteById` is a repository-layer operation. When handling a WebFlux request and wanting to end the current session while expiring the cookie/header, use `WebSession.invalidate()` so `WebSessionManager` and `WebSessionIdResolver` handle both server state and client identifiers. Deleting directly from the repository does not automatically clear cookies on the response.

## 6. Chaining Multiple Operations in Order

Reactive chains express asynchronous ordering without blocking threads. For example, creating a session, saving it, and reading it back:

```java
Mono<SessionView> createThenRead(String cartId) {
    return repository.createSession()
            .flatMap(session -> {
                session.setAttribute("checkout.cartId", cartId);
                return repository.save(session)
                        .then(repository.findById(session.getId()));
            })
            .map(session -> new SessionView(
                    session.getId(),
                    session.getCreationTime(),
                    session.getLastAccessedTime(),
                    session.getAttribute("checkout.cartId")));
}
```

`then(...)` waits for the previous operation to complete before subscribing to the next publisher. If `save` errors, `findById` does not run. If `findById` completes empty, the whole chain is empty as well.

Commonly used operators:

| Operator | When to Use |
|---|---|
| `map` | Synchronously transform a value |
| `flatMap` | Transform a value into a publisher and flatten/chain it |
| `then(next)` | Discard the previous value, wait for completion, then run the next publisher |
| `thenReturn(value)` | Discard the previous value, then emit a fixed value upon completion |
| `switchIfEmpty(alternative)` | Switch to an alternative publisher when no item is emitted |
| `defaultIfEmpty(value)` | Provide a default value when the publisher is empty |
| `onErrorResume(...)` | Convert an error into a fallback publisher |
| `doOnNext(...)` | Observe emitted items with a short synchronous side effect |
| `doOnError(...)` | Observe errors, e.g., recording metrics |
| `doFinally(...)` | Observe termination due to completion, error, or cancellation |

Do not use `then` if you need to keep the session value for subsequent operations; use `flatMap` or keep the value in scope inside the lambda. Do not use `map` for a function that returns `Mono`.

## 7. Handling Redis Errors in a `Mono` Chain

Connection, timeout, Redis authentication, or serialization errors travel along the publisher's error channel. If not handled locally, errors propagate to the WebFlux controller or global error handler.

You can observe errors while preserving error propagation:

```java
Mono<Void> saveWithMetrics(Session session) {
    return repository.save(session)
            .doOnError(error -> metrics.counter("session.save.failure").increment());
}
```

`doOnError` only observes the error; it does not turn the error into a success. To translate an infrastructure failure into a domain error, use `onErrorMap` or selective `onErrorResume`.

```java
Mono<SessionView> loadSession(String sessionId) {
    return repository.findById(sessionId)
            .map(this::toView)
            .onErrorMap(RedisConnectionFailureException.class,
                    error -> new SessionStoreUnavailableException(
                            "Session store temporarily unavailable", error));
}
```

Do not turn every Redis error into `Mono.empty()`. Doing so tricks the application into mistaking infrastructure errors for missing sessions, potentially creating new sessions and losing login context without appropriate feedback.

### Selective Retries

Transient errors can be retried if the operation is safe to repeat and the retry policy is bounded:

```java
Mono<Void> saveWithRetry(Session session) {
    return repository.save(session)
            .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                    .maxBackoff(Duration.ofSeconds(1)));
}
```

This is an illustrative example; import and configure `Retry` according to your Reactor version. Never retry infinitely. Retries add load while Redis is already failing and can amplify incidents. Evaluate overall timeouts, backoff, jitter, circuit breakers, and retry limits carefully.

For `save`, evaluate whether the repository and serialization are safe to repeat. In a multi-operation chain, retrying the whole chain could create another session if a previous write succeeded on Redis but the response was lost. Place retry boundaries around the right operations and use idempotency IDs/keys when business logic must avoid duplicates.

## 8. Conditional Session Creation and Avoiding Duplicates

A flow may look up a session by ID and create a new one if not found. Use `switchIfEmpty`:

```java
Mono<String> getOrCreate(String sessionId) {
    return repository.findById(sessionId)
            .map(Session::getId)
            .switchIfEmpty(Mono.defer(() ->
                    repository.createSession()
                            .flatMap(session -> repository.save(session)
                                    .thenReturn(session.getId()))));
}
```

`Mono.defer` guarantees creation is initialized only when the `findById` branch is empty. Even if `repository.createSession()` is already lazy, `defer` makes the boundary explicit and helps when constructing the publisher has side effects or work that should run only upon subscription.

However, `getOrCreate` is not an atomic operation. Two concurrent requests may both fail to find the ID and both create new sessions. If business rules require strictly one session per key, you need synchronization or unique constraints/atomic operations in the data store. Never assume a `Mono` chain automatically guarantees atomicity across concurrent requests or multiple instances.

## 9. Distinguishing `Mono.empty()`, `Mono<Void>`, and Errors

These three states have different meanings:

| State | Example | Interpretation |
|---|---|---|
| Has item | `Mono<Session>` emits a session | Session was found or created |
| Empty | `findById` returns `Mono.empty()` | No matching session exists |
| Completes without value | `save`/`deleteById` returns `Mono<Void>` | Operation completed successfully |
| Error | Redis timeout or deserialization error | Operation did not complete normally |

`Mono<Void>` never emits an item yet still completes successfully. Therefore, do not use `switchIfEmpty` after `save()` to conclude that saving failed; a `Void` publisher completing without emitting a value is normal behavior.

Correct example:

```java
return repository.save(session)
        .then(Mono.just("saved"));
```

Semantically wrong example:

```java
return repository.save(session)
        .switchIfEmpty(Mono.error(new IllegalStateException("Save failed")));
```

`switchIfEmpty` is not how you detect errors from `save`; real errors are transmitted through the error signal.

## 10. Do Not Block with `block()` or Manual `subscribe()`

In WebFlux, do not use `block()` to fetch a session synchronously:

```java
// Do not do this in a reactive controller/service.
Session session = repository.findById(sessionId).block();
```

`block()` waits on the current thread and can block the event loop, reducing concurrency or throwing an exception when called on threads that disallow blocking. Instead, continue the chain:

```java
return repository.findById(sessionId)
        .map(this::toView);
```

Similarly, do not do this:

```java
repository.deleteById(sessionId).subscribe();
return Mono.just("Logged out");
```

This returns the response before deletion completes and detaches errors from the request. Chain the operation instead:

```java
return repository.deleteById(sessionId)
        .thenReturn("Logged out");
```

For `WebSession`-based logout, use `session.invalidate()` and return that `Mono<Void>` to WebFlux/Spring Security so cookies or header IDs are handled together with the session lifecycle.

## 11. Impact on Cookies and `WebSession`

The repository only knows about session IDs and stored data. It does not directly issue or expire cookies. In a WebFlux application, `WebSessionManager` and `WebSessionIdResolver` manage ID exchange with the client.

Therefore:

- Creating a session directly with `ReactiveSessionRepository` does not automatically emit `Set-Cookie`.
- `deleteById(id)` deletes server-side data, but does not automatically delete a cookie sitting in the browser.
- `WebSession.invalidate()` is a web-session-layer operation; the manager/resolver can expire the client-side ID in the response.
- If using a header resolver, the client must stop sending the old header ID after logout.

If an administrative service deletes another device's session, that device's browser may still hold the cookie. Subsequent requests sending the old ID will not find a session in the repository and must be treated as having no valid session. Never log full session IDs or send another user's ID to an admin UI.

## 12. Concurrency and Update Ordering

Each `Mono` describes a chain of operations, but it does not turn multiple requests into a single transaction. Two requests sharing the same session can load two snapshots, modify attributes, and save in different orders.

For example, request A reads `counter = 4` and request B also reads `counter = 4`; A writes 5 and B writes 5. The final result is 5 instead of 6. This is a lost update. How to handle it depends on requirements:

- Avoid using sessions for counters or business data that require atomic updates.
- Store authoritative data in a database with transactions or optimistic locking.
- Use atomic store operations when appropriate and when semantics can be guaranteed.
- Keep session operations simple, infrequent, and attributes small.
- Test concurrent requests, logout racing with updates, and requests hitting multiple instances.

If a request loaded the session before another request deleted it, the in-flight request may still hold its in-memory copy of the session. Repository deletion does not cancel an executing request. For sensitive actions, verify authorization state at the moment the business action executes.

## 13. Testing `Mono` Chains with StepVerifier

Reactor's `StepVerifier` lets you test publishers without calling `block()` in application code. You can verify create, read, save, and delete scenarios with a test repository or a Redis Testcontainer.

Example testing creation and saving order:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

class ReactiveSessionServiceTest {

    @Test
    void createsAndPersistsSession() {
        StepVerifier.create(service.createCheckoutSession("cart-2048"))
                .assertNext(id -> assertThat(id).isNotBlank())
                .verifyComplete();
    }
}
```

This snippet assumes `service` is configured with a test repository. `assertNext` verifies the publisher emits an ID; `verifyComplete` verifies the chain completes. If `save` emits an error, the test fails instead of receiving the ID successfully.

Scenarios to test:

1. `createSession` generates a new ID and `save` completes before the ID is returned.
2. `findById` finds the saved session.
3. `findById` with a nonexistent ID returns `Mono.empty()` or a business error per the service contract.
4. Updating an attribute and saving lets subsequent reads observe the new value.
5. `deleteById` completes and subsequent reads no longer find the session.
6. Redis errors propagate or are translated according to the defined policy.
7. Retries are bounded and do not create unexpected duplicate sessions.
8. Publishers are never dropped or subscribed to manually out of band.
9. Concurrent requests on the same session do not lose critical updates.

With real Redis, use a dedicated database or namespace for tests. Never run `FLUSHDB` or `FLUSHALL` on a shared Redis instance. Timeout tests should await conditions with reasonable margins, because expiration is not necessarily processed at the exact millisecond the TTL hits 0.

## 14. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Session is not saved | Created `Mono` from `save` without returning/chaining the publisher | Return `Mono<Void>` or use `then`/`flatMap` |
| `Mono<Mono<Void>>` | Used `map` with a function returning a publisher | Switch to `flatMap` |
| Missing session turns into a Redis error | Misused `switchIfEmpty` or caught errors too broadly | Separate empty signals from error signals cleanly |
| Save treated as empty and throws error | Applied `switchIfEmpty` to `Mono<Void>` | Use `then` to confirm completion |
| Logout returns response before deletion finishes | Called `subscribe()` manually and returned response immediately | Chain delete/invalidate into the returned publisher |
| Requests stall | Called `block()` or used blocking JDBC on the event loop | Use reactive chains and reactive clients |
| Redis errors yet app creates a new session | `onErrorResume` turns all errors into empty | Fall back only for clearly identified errors |
| Session overwritten under concurrent requests | Non-atomic read-modify-save | Move critical data to a store with concurrency control |
| Cookie remains after `deleteById` | Repository does not manage response cookies | Use `WebSession.invalidate()` for current requests or handle resolver/client separately |

## 15. Checklist for Building a Reactive Session Service

- Inject `ReactiveSessionRepository` with the right implementation and session type.
- Create sessions with `createSession()`, setting timeouts and attributes before saving.
- Chain `save()` into the publisher and emit results only after saving completes.
- Use `findById()` and handle `Mono.empty()` separately from error signals.
- Use `flatMap` when the next step returns a publisher; use `map` for synchronous transformations.
- Use `then`/`thenReturn` for `Mono<Void>` operations.
- Use `deleteById()` for repository-layer deletion; use `WebSession.invalidate()` when client IDs must also be handled.
- Never call `block()` or manual `subscribe()` on the request-processing path.
- Apply bounded timeouts, retries, backoff, and Redis error handling without masking infrastructure failures as missing sessions.
- Test empty, error, create/read/save/delete, concurrency, and multi-instance cases with `StepVerifier` and integration tests.

In Spring Session reactive, creating, reading, saving, and deleting sessions are all asynchronous operations. Composing them properly with `map`, `flatMap`, `then`, and `switchIfEmpty` preserves ordering and propagates errors consistently without blocking the event loop. Clearly distinguishing `Mono.empty()`, `Mono<Void>`, and error signals, while letting publishers be subscribed to within the proper request lifecycle, is the foundation for reliable Redis session management in WebFlux applications.
