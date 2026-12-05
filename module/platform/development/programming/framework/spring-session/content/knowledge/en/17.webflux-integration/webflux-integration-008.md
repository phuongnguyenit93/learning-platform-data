# Saving the Session Before the Response Is Committed

In Spring WebFlux, `WebSession` is manipulated in a reactive model. Session save operations typically return `Mono<Void>`, making persisting the session to the repository part of the asynchronous processing pipeline. If the response is committed before the save operation finishes, the client can receive a success response while session data has not yet been written or the session ID cookie has not been updated properly.

Spring Session integrates with WebFlux through `WebSessionManager`, `WebSessionStore`, and `ReactiveSessionRepository`. In standard request flows, WebFlux coordinates saving the session before committing the response. When an application needs to guarantee that a change has been saved before continuing to a specific processing step, include `WebSession.save()` in the reactive chain and emit the response only after that `Mono` completes.

## 1. Why does response commit timing matter?

In WebFlux, the response is not necessarily sent as soon as a controller returns an object. A handler returns a `Mono` or `Flux`; the framework subscribes to the publisher and writes the result to the response. A response is **committed** when the status/headers and the start of the body begin being sent to the client. Once committed, the application can no longer arbitrarily change status codes or headers, such as adding a new session ID cookie.

Sessions are also saved asynchronously. With reactive Spring Session, the repository typically writes the session to Redis or a reactive data store via a `Mono<Void>`. If the application kicks off a save operation without including that publisher in the response chain, the framework has no guarantee that saving will finish before the response commits.

Example with incorrect sequencing:

```java
return exchange.getSession().map(session -> {
    session.getAttributes().put("cartId", cartId);
    session.save().subscribe(); // Does not wait for the save to finish
    return "Cart updated";
});
```

`subscribe()` creates an independent subscription. The chain returned to WebFlux can complete immediately while the session write is still running or failing in the background. The client may receive the response before the new state is persisted. Errors from an independent subscription also do not flow naturally into the request's error-handling pipeline.

The rule to maintain is: **every asynchronous operation that must finish before the response must be composed into the publisher returned by the handler**.

## 2. Components managing WebSession

In a WebFlux application, the session API is `org.springframework.web.server.WebSession`, not Servlet's `HttpSession`.

| Component | Responsibility |
|---|---|
| `WebSession` | API to read/write attributes, inspect ID, set timeout, rotate ID, save, or invalidate the session |
| `WebSessionManager` | Finds or creates `WebSession` for the request and coordinates the session lifecycle with the response |
| `WebSessionStore` | Creates, restores, and saves `WebSession` |
| `ReactiveSessionRepository` | Reactive contract to create, find, save, and delete session data |
| `WebSessionIdResolver` | Reads the session ID from the request and sends the ID back to the client, usually via a cookie |

Spring Session provides reactive integration connecting `WebSession` to `ReactiveSessionRepository`. With Redis, the repository uses reactive connections; with other stores, a corresponding reactive implementation is needed. Controllers normally interact only with `WebSession` and do not call the repository directly.

Overview flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant W as WebSessionManager
    participant S as WebSession
    participant R as ReactiveSessionRepository
    participant D as Redis / reactive store
    participant H as Handler
    C->>W: Request with session ID
    W->>R: findById(id)
    R->>D: Read session
    D-->>R: Session data
    R-->>W: Corresponding WebSession
    W->>H: Pass request to handler
    H->>S: Update attributes
    H-->>W: Processing publisher completes
    W->>S: save() before response commit
    S->>R: save(session)
    R->>D: Write data
    D-->>R: Complete
    R-->>W: Mono completes
    W-->>C: Commit response and session ID if needed
```

The diagram shows the logical sequence. Adapter details, repository invocation timing, and cookie handling belong to the WebFlux/Spring Session implementation of the version in use.

## 3. How does WebFlux coordinate saving the session before commit?

`WebSessionManager` manages attaching the session to the request exchange and coordinating with the response lifecycle. In the standard integration flow, the framework registers session save handling during the pre-commit phase of the response. When the response is about to commit, saving the session is wired into the reactive chain; the response proceeds to commit only after the save callback finishes.

This matters in two ways:

1. **Session data:** attributes and metadata must be persisted via `ReactiveSessionRepository` before the request finishes.
2. **Client-side session ID:** if a new session was created or the ID was rotated, the resolver needs the opportunity to send the cookie/header containing the new ID before response headers are written.

For typical requests, applications do not need to call `save()` manually after every `setAttribute`. WebFlux/Spring Session manages saving the session in the response lifecycle. However, if code executes a business chain that must confirm persistence has completed before emitting a subsequent result, you can call `session.save()` explicitly and compose the result.

Do not confuse `save()` with `subscribe()`. `save()` returns a publisher describing the save operation; the operation executes only when the publisher is subscribed to. WebFlux subscribes to the publisher returned by the handler. Therefore, return the publisher composed with `save()` instead of subscribing manually inside the controller.

## 4. Calling WebSession.save() and awaiting completion

`WebSession.save()` returns `Mono<Void>`. You can use `then`, `thenReturn`, or `flatMap` to ensure the next step runs only after saving completes.

Example with a controller accepting `ServerWebExchange`:

```java
@RestController
class CartController {

    @PostMapping("/cart")
    Mono<ResponseEntity<Void>> updateCart(ServerWebExchange exchange) {
        return exchange.getSession()
                .flatMap(session -> {
                    session.getAttributes().put("cartId", "CART-204");
                    session.getAttributes().put("itemCount", 3);

                    return session.save()
                            .thenReturn(ResponseEntity.noContent().build());
                });
    }
}
```

In this example, two attributes are updated before calling `save()`. `thenReturn(...)` emits the `ResponseEntity` only after the save publisher completes. If the repository operation errors, the publisher errors and no success response is produced from the `thenReturn` branch.

Another example using a functional endpoint:

```java
public Mono<ServerResponse> updatePreferences(ServerRequest request) {
    return request.session()
            .flatMap(session -> {
                session.getAttributes().put("theme", "dark");
                session.getAttributes().put("locale", "vi-VN");

                return session.save()
                        .then(ServerResponse.noContent().build());
            });
}
```

This clearly expresses the order: obtain the session, update attributes, save, and then build the response. For ordinary requests, `WebSessionManager`'s automatic mechanism may already ensure saving before commit; calling `save()` explicitly is useful when code needs a clear completion boundary right inside the business chain.

## 5. Save only after completing all required changes

Calling `save()` before modifying attributes fails to save modifications that happen afterward. Example:

```java
return exchange.getSession()
        .flatMap(session -> session.save()
                .then(Mono.fromRunnable(() ->
                        session.getAttributes().put("theme", "dark")))
                .thenReturn("ok"));
```

Here, saving completes before the `theme` attribute is set. Without a subsequent save, the change may not be written as intended. The right order is to update state first, then save:

```java
return exchange.getSession()
        .flatMap(session -> {
            session.getAttributes().put("theme", "dark");
            return session.save().thenReturn("ok");
        });
```

If there are multiple session-update steps, batch them before a single save when appropriate. This avoids redundant writes and keeps the persistence boundary clear. However, if a step depends on the session having already been durably saved, place that step after `save()` in the reactive chain.

## 6. Do not use block() or detached subscriptions

WebFlux relies on a non-blocking model. Do not call `block()` to wait for the repository inside a request handler:

```java
// Avoid doing this in a WebFlux handler
session.save().block();
```

`block()` blocks the thread processing the request and can reduce scalability or cause deadlocks in certain scheduler contexts. Similarly, calling `subscribe()` inside a controller creates a processing flow detached from the main publisher.

Compose publishers instead:

| Goal | How to compose |
|---|---|
| Wait for save then return a value | `session.save().thenReturn(value)` |
| Wait for save then run another publisher | `session.save().then(nextPublisher)` |
| Get result from an operation after save | `session.save().then(nextMono)` |
| Run multiple independent operations and wait for all | `Mono.when(operationA, operationB)` when order-independent |

Do not use `Mono.when` to run interdependent operations concurrently on the same session. Session modifications should occur in a deterministic order, followed by saving.

## 7. Creating a new session and sending the session ID

A new `WebSession` can be created when a request calls `exchange.getSession()` or `request.session()`. Merely retrieving a session for reading may not yet require creating a persisted session. Once the application starts the session or adds attributes, the session becomes one that needs saving.

Example initializing login state after successful authentication:

```java
public Mono<ServerResponse> login(ServerRequest request) {
    return request.session()
            .flatMap(session -> {
                session.getAttributes().put("principal", "alice");
                session.getAttributes().put("authenticated", true);

                return session.save()
                        .then(ServerResponse.ok()
                                .bodyValue(Map.of("status", "authenticated")));
            });
}
```

In a real application, the principal must come from verified authentication rather than directly from a client-supplied value. This example only illustrates persisting session state.

Once the session is saved and the response commits, `WebSessionIdResolver` sends the session ID back to the client, typically via the `SESSION` cookie in Spring Session WebFlux's default configuration. The client sends the cookie back on the next request. If using a header-based resolver, the ID is exchanged via the corresponding header.

Note that calling `save()` persists session data; writing the ID cookie is part of the session manager/resolver integration with the response lifecycle. Do not write cookies manually if Spring Session already manages IDs, as doing so can create duplicate cookies or get out of sync with the repository.

## 8. Rotating the session ID and saving before returning the response

After successful authentication, the application may need to rotate the session ID to reduce session fixation risk. In WebFlux, `WebSession.changeSessionId()` returns a publisher; compose it into the reactive chain and sequence it properly with state updates:

```java
return exchange.getSession()
        .flatMap(session -> {
            session.getAttributes().put("principal", principalName);
            session.getAttributes().put("authenticated", true);

            return session.changeSessionId()
                    .then(session.save())
                    .thenReturn(ResponseEntity.noContent().build());
        });
```

This example shows both operations within the same publisher. Exact behavior when changing IDs and saving depends on the `WebSessionStore`/Spring Session implementation; test that the new ID is sent to the client and the old ID is no longer accepted per security policy.

Do not emit a success response before ID rotation/session saving completes if that response signals that login is complete. If ID rotation or saving fails, the flow must enter the error branch instead of reporting false success.

## 9. Invalidation and logout

Reactive logout is also an asynchronous operation. `WebSession.invalidate()` returns `Mono<Void>`, so you must wait for it to finish before returning the response:

```java
public Mono<ServerResponse> logout(ServerRequest request) {
    return request.session()
            .flatMap(session -> session.invalidate()
                    .then(ServerResponse.noContent().build()));
}
```

Invalidation asks the store/repository to revoke the session. The resolver coordinates clearing the client-side session ID during the response lifecycle. Deleting only the cookie without invalidating the server-side session can leave an exposed ID valid. Deleting only the session in the repository without expiring the cookie lets the browser keep sending the old ID; subsequent requests will not restore the old session and may create a new session if the application asks for one.

## 10. Error handling when saving a session

If Redis or the reactive repository is unreachable, `session.save()` can emit an error. When `save` is inside the response chain, the error propagates through the reactive pipeline and the application can handle it with `onErrorResume`, `onErrorMap`, or global error handling.

Example:

```java
return exchange.getSession()
        .flatMap(session -> {
            session.getAttributes().put("workflowStep", "confirmed");

            return session.save()
                    .thenReturn(ResponseEntity.noContent().build());
        })
        .onErrorResume(SessionRepositoryUnavailableException.class, ex ->
                Mono.just(ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                        .build()));
```

The exception name in the example is an application-level exception used to standardize errors; real repositories may emit different exceptions, so map according to your stack. Do not catch all errors and return `200 OK` as if the session saved successfully.

When an error occurs before commit, the application can still typically return an appropriate status such as `503 Service Unavailable`. If the response has already committed or body streaming has begun, status/headers can no longer be changed; the error can terminate the stream abnormally. This is why essential save operations must precede body emission.

Do not retry save operations infinitely. Retries should be bounded, use backoff, and consider idempotency. If the error is due to serialization or invalid data, retrying the connection will not resolve the root cause.

## 11. Streaming responses and detached asynchronous operations

With streaming responses using `Flux`, the body can be sent incrementally and the response typically commits as the first chunk is written. If the session must be updated before the stream begins, save before returning the body publisher:

```java
public Mono<ServerResponse> streamReport(ServerRequest request) {
    return request.session()
            .flatMap(session -> {
                session.getAttributes().put("reportStarted", true);

                return session.save()
                        .then(ServerResponse.ok()
                                .contentType(MediaType.TEXT_EVENT_STREAM)
                                .body(reportEvents(), ReportEvent.class));
            });
}
```

If session updates happen inside a callback outside the response publisher, such as an independent `subscribe()`, the framework cannot guarantee that callback finishes before commit. Put all required changes into the main reactive chain before constructing the streaming response.

Do not hold onto a `WebSession` and keep mutating it from background tasks after the response has ended, unless the application has a dedicated storage design and explicit lifecycle management. A session is bound to a request and response; long-running background work should pass required data to a service/job with its own persistence mechanism.

## 12. When to register beforeCommit yourself

Spring WebFlux provides `ServerHttpResponse.beforeCommit(...)` to register a reactive callback running before the response commits. The integrated session manager typically already uses the response lifecycle to save the session and update the session ID. Therefore, ordinary controllers do not need to register extra callbacks to save `WebSession`.

A `beforeCommit` callback can be useful for a custom infrastructure integration needing additional pre-commit work. When used, the callback must return a `Mono<Void>` describing the work to complete; do not call `subscribe()` inside the callback. The callback must also be registered before the response commits. Do not register a callback too late after the body has started writing.

Avoid registering the same save operation twice if the session manager already performs it. Duplicate writes can increase I/O, obscure update ordering, and mask design flaws. Before adding a manual callback, clarify who owns saving the session in the current configuration.

## 13. Common scenarios

| Scenario | Required behavior | How to handle |
|---|---|---|
| Adding attributes then returning a normal response | Session is saved before response commit per default integration | Let `WebSessionManager` manage it; do not subscribe manually |
| Needing save finished before a subsequent step | Next step runs only after save | Use `session.save().then(...)` |
| Calling `save().subscribe()` in a handler | Save runs independently; response does not wait | Compose the publisher into the returned chain |
| Calling `block()` in WebFlux | Blocks the reactive processing thread | Use `flatMap`, `then`, `thenReturn` |
| Save fails when Redis is unavailable | Reactive chain emits an error | Map errors before commit; do not return false success |
| Modifying session after response committed | Cookies/headers and response can no longer be changed | Complete changes and save before starting the response |
| Modifying session from a background task after request | Outside request lifecycle | Use dedicated persistence/jobs or lifecycle-managed tasks |
| Streaming response needs saved state | Body does not start before save | Compose save before `ServerResponse.body(...)` |

## 14. Testing save ordering and response commit

Tests should verify actual execution order, not merely that the controller called `save()`:

1. Send a request that creates or updates `WebSession`.
2. Observe calls to `ReactiveSessionRepository.save()` and confirm it is subscribed to.
3. Use a simulated repository with artificial delay to prove the response does not commit before save completes.
4. Confirm the response emits a success status only after saving completes.
5. Make the repository emit an error and confirm the response enters the error branch before commit.
6. Verify the new cookie/session ID appears in the response when a session is created or its ID rotates.
7. Send a follow-up request with the received ID and confirm attributes are restored.
8. Test logout: repository deletes the session and response expires the client-side ID.
9. With streaming responses, confirm save completes before the body publisher begins emitting data.
10. Run integration tests with a real reactive store and multiple instances if deployed in a distributed system.

In unit tests, you can use `StepVerifier` to verify publisher completion and side-effect ordering. In integration tests, inspect data through the repository after the response to prove state was genuinely persisted, rather than checking the object only within the same request.

## 15. Diagnosing common errors

| Symptom | Possible cause | How to inspect |
|---|---|---|
| Client receives response but attribute is missing on next request | Save ran detached or session was not saved | Check for manual `subscribe()`, flush lifecycle, and repository saves |
| Response waits a long time before committing | Repository is slow or save is retrying | Measure repository latency, timeouts, and connection pools |
| No session ID cookie | Session not started, resolver/cookie config issue, or response already committed | Check session lifecycle, resolver, and `Set-Cookie` header |
| Save fails but API still returns 200 | Error swallowed or save publisher not in the response chain | Check `onErrorResume` and sequencing |
| Session lost when switching instances | Different repository/namespace or incompatible serializer across instances | Compare reactive repositories and configurations across instances |
| Streaming response misses the last update | Change happened after the body started emitting | Save before creating or subscribing to the body publisher |
| Logout still leaves session usable | Only deleted cookie or did not wait for `invalidate()` | Compose `invalidate` and verify the repository deleted the session |

During investigation, log a correlation ID, repository operation type, save duration, and error class. Never log intact session IDs or cookies. Distinguish connection errors, timeouts, serialization errors, and session logic errors; each requires different handling.

## 16. Workflow for writing safe handlers

When a WebFlux handler needs to update the session and return a response, you can follow this sequence:

1. Obtain `WebSession` from `ServerWebExchange` or `ServerRequest`.
2. Authenticate and check authorization before setting sensitive state.
3. Perform all necessary attribute modifications.
4. If an explicit save boundary is needed before the next step, call `session.save()`.
5. Compose the save publisher with the response-creating publisher via `then`, `thenReturn`, or `flatMap`.
6. Let `WebSessionManager` and the resolver finish saving during the response lifecycle and emit the appropriate ID/cookie.
7. Handle repository errors before response commit; do not turn errors into false success.
8. Test the response, cookies, and state restored on the subsequent request.

In normal flows, WebFlux/Spring Session integration automatically coordinates saving the session before commit. Call `save()` explicitly when you must guarantee a specific step runs only after the repository finishes writing. Either way, the publisher must be composed into the reactive chain; never block or create detached subscriptions. That keeps session data, session IDs, and responses following a controllable order.
