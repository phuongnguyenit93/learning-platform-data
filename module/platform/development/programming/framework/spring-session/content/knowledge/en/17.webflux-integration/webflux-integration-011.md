# Error Handling, Reactive Chain Cancellation, and Limits of Session Saving

In a Spring WebFlux application, session operations are typically expressed using Reactor `Mono` and `Flux`. This approach lets the framework coordinate asynchronous I/O, yet also raises important questions: what happens when Redis is unreachable, when a session does not exist, when a client disconnects, or when a timeout cancels a publisher? Does a cancelled publisher guarantee that the session write has not happened? And does using `WebSession` make concurrent updates safe?

The answers depend on reactive signals, when the repository begins writing, and datastore guarantees. `ReactiveSessionRepository` expresses session operations asynchronously; it does not create business transactions, does not guarantee exactly-once execution, and does not serialize concurrent requests into a sequential queue. Applications must clearly distinguish `Mono.empty()` from `onError`, compose save operations into publishers, treat cancellation as a best-effort signal, and keep critical data in a transactional business store.

Within the scope of `SPRING_SESSION`, this lesson focuses on WebFlux with `WebSession`, `ReactiveSessionRepository`, and a shared store such as reactive Redis. The goal is categorized error handling, understanding cancellation, ensuring session save failures are observable, and recognizing session limits when multiple requests or multiple instances operate concurrently.

## 1. The reactive repository contract

Spring Session's reactive repository has the following general contract:

```java
public interface ReactiveSessionRepository<S extends Session> {
    Mono<S> createSession();
    Mono<Void> save(S session);
    Mono<S> findById(String id);
    Mono<Void> deleteById(String id);
}
```

Each method returns a publisher rather than immediately returning an executed result:

| Method | Result | Meaning |
|---|---|---|
| `createSession()` | `Mono<S>` | Emits the new session once creation finishes |
| `findById(id)` | `Mono<S>` | Emits the session if found; may complete empty if missing or no longer valid |
| `save(session)` | `Mono<Void>` | Completes when saving finishes per repository semantics |
| `deleteById(id)` | `Mono<Void>` | Completes when deletion finishes per repository semantics |

`Mono<Void>` normally emits no `onNext`; success is represented by `onComplete`. If the operation fails, the publisher emits `onError`. If the caller never subscribes or the publisher is cancelled before the operation starts, the operation may never run or never complete. Therefore, merely creating a publisher does not mean data has already been written to Redis.

For example, the following snippet only constructs a publisher:

```java
Mono<Void> saveOperation = repository.save(session);
```

Without chaining `saveOperation` into a subscribed pipeline, there is no guarantee the save executes. In a WebFlux controller, return the publisher to the framework or compose it with `flatMap`, `then`, and appropriate operators.

## 2. Distinguishing a missing session from a repository error

One of the most important rules is distinguishing two signals:

- `Mono.empty()`: no matching session to emit. This typically represents a non-existent session ID or a session expired by the repository.
- `Mono.error(exception)`: the operation could not complete due to an error, such as a Redis timeout, authentication error, deserialization failure, or implementation bug.

Do not convert all errors into `Mono.empty()`. If Redis is down and the application treats the result like a missing session, requests may fall into an anonymous flow or create new sessions. That hides infrastructure outages and can corrupt authentication behavior.

Example distinguishing the two cases:

```java
public Mono<MapSession> loadSession(String id) {
    return repository.findById(id)
            .switchIfEmpty(Mono.error(
                    new SessionNotFoundException("Session does not exist")));
}
```

`switchIfEmpty` runs only when the repository completes without emitting a session. If Redis emits a connection error, that error continues downstream and is not converted into `SessionNotFoundException`.

In real applications, not every endpoint needs to turn empty into an error. Guest-accessible endpoints can proceed without a session; endpoints requiring login should direct to re-authentication. Choose behavior per endpoint policy rather than applying a single fallback to every request.

## 3. Common error categories

| Error category | Example | Meaning and response |
|---|---|---|
| Session not found | `Mono.empty()` from `findById` | Treat as non-existent or expired session |
| Datastore connectivity | Timeout, connection refused, DNS, or TLS handshake | Redis/JDBC unavailable; do not treat as normal logout |
| Datastore auth/permissions | `NOAUTH`, `WRONGPASS`, `NOPERM` | Wrong credentials or ACL; fix configuration and alert operations |
| Serialization | JSON mapping error, missing class, invalid payload | Incompatible or corrupted session data; classify separately |
| Reactor timeout | `TimeoutException` from the `timeout` operator | Caller stopped waiting; side-effect state may be indeterminate |
| Application error | Validation, bad cast, null, or business logic | Not a Redis error; handle per application rules |
| Cancellation | Client disconnect or downstream cancels subscription | Publisher receives cancel signal; I/O may have started or already finished |

Do not lump all categories above into a single exception handler returning `401`. `401` indicates an unauthenticated request or invalid application-level credentials. Redis unavailability should typically be handled as a temporary service error, such as `503`, or according to your system's resilience policy.

## 4. Handling errors with Reactor operators

Reactor provides several useful operators:

- `doOnError`: observe errors for logs/metrics; does not turn an error into success.
- `onErrorMap`: translate a technical error into an application-meaningful exception.
- `onErrorResume`: select a fallback publisher for an identified error type.
- `onErrorReturn`: return a fallback value for appropriate errors; use only when a default value is safely meaningful.
- `onErrorComplete`: turn an error into empty completion; easily hides bugs if overused.
- `switchIfEmpty`: handle completion without emitting an item; does not handle `onError`.

Example mapping a datastore connection error:

```java
public Mono<MapSession> findSession(String id) {
    return repository.findById(id)
            .doOnError(error -> metrics.recordSessionReadFailure())
            .onErrorMap(
                    RedisConnectionFailureException.class,
                    SessionStoreUnavailableException::new
            );
}
```

The constructor of `SessionStoreUnavailableException` should accept the root cause or be defined appropriately. When logging, never log cookies, full session IDs, session attributes, or Redis passwords. You can log error type, instance, operation, correlation ID, and processing duration.

Example of a bounded fallback:

```java
return repository.findById(id)
        .onErrorResume(SessionStoreUnavailableException.class,
                error -> Mono.error(
                        new ResponseStatusException(
                                HttpStatus.SERVICE_UNAVAILABLE,
                                "Session store is temporarily unavailable",
                                error)));
```

This snippet still emits an error so WebFlux produces an appropriate response. If an endpoint truly has a fallback mechanism, fall back only for error types and data evaluated as safe. For example, an endpoint reading UI preferences might use defaults when no session exists; that does not mean using defaults when the session store is unavailable.

## 5. Timeouts and retries

You can place a timeout on a repository operation:

```java
public Mono<MapSession> findSession(String id) {
    return repository.findById(id)
            .timeout(Duration.ofSeconds(2));
}
```

`timeout` caps how long downstream waits on the publisher. When time expires, Reactor emits a timeout error and cancels the upstream subscription per reactive mechanics. However, cancelling the subscription does not guarantee Redis aborted the command or avoided side effects. Configure timeouts on both the Redis client and driver according to their capabilities; Reactor's `timeout` does not replace network/client timeouts.

Retries can help for transient failures, but must be selective:

```java
return repository.findById(id)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                .filter(this::isTransientReadFailure));
```

This example illustrates bounded retries for reads only. `isTransientReadFailure` should match recoverable failures such as certain transient connection errors; never retry authentication, ACL, serialization, or programming errors.

For write operations, blind retries are riskier. If a timeout happens after Redis received and executed the command but before the client received the reply, the application does not know whether the operation committed. Retrying can repeat side effects. Simple session writes may be idempotent in terms of writing the same snapshot, yet that does not make an entire business sequence idempotent. For critical side effects, use idempotency keys, versioning, or re-read state before deciding to retry.

## 6. What kind of signal is cancellation?

In Reactive Streams, a subscriber can cancel a subscription via `cancel()`. Common situations include:

- The browser closes a tab or disconnects.
- A reverse proxy closes a request due to a timeout.
- A downstream publisher no longer needs the result.
- The `timeout` operator cancels upstream after exceeding its limit.
- A large stream is cancelled when the user navigates away.

When cancellation propagates upstream, publishers and resources can halt work if the implementation supports it. However, cancellation is a request to stop further processing, not a transaction rollback command. If Redis has already received a write command, the command may still finish even though the caller is no longer waiting for the result.

Consider three distinct points in time:

1. **Cancelled before the operation starts:** the publisher was not yet subscribed to or upstream had not dispatched the command; no change is written.
2. **Cancelled while I/O is in flight:** the client may try to cancel the request; server-side outcome may be indeterminate.
3. **Cancelled after the datastore has written:** data was saved even though the caller never received `onComplete`.

Therefore, do not conclude "the request was cancelled so the session definitely wasn't saved" or "the request was cancelled so data definitely was saved". When you must know the outcome of a critical operation, inspect state in the authoritative data source or use idempotency/versioning.

## 7. Observing cancellation with doOnCancel and doFinally

You can record cancellation for instrumentation:

```java
return repository.findById(sessionId)
        .doOnCancel(() -> metrics.recordSessionReadCancelled())
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                metrics.recordSessionPipelineCancelled();
            }
        });
```

`doOnCancel` runs when the subscription is cancelled. `doFinally` runs when the chain ends via complete, error, or cancel; inspect `SignalType` to distinguish them. These callbacks suit metrics, tracing, and small synchronous cleanup.

Do not use `doOnCancel` or `doFinally` to kick off a mandatory session save:

```java
// Do not use for a mandatory save:
source.doFinally(signal -> repository.save(session).subscribe());
```

The code above creates a detached subscription, disconnecting the save result from the request's response or error handling. The framework cannot wait on that publisher; errors can be lost and the process can finish before the write completes. Chain mandatory operations into the primary pipeline with `flatMap` or `then`.

If you need asynchronous resource management with cleanup, Reactor provides `usingWhen`. That mechanism fits resources with explicit lifecycles, but does not turn saving a session inside a cancellation callback into a guaranteed transaction.

## 8. When is WebSession saved?

In WebFlux, controllers normally receive `WebSession` and modify attributes. `WebSessionManager` manages obtaining the session for the request and coordinates saving the session along the response lifecycle, typically via a pre-commit step before the response is written out. Applications do not need to call `subscribe()` manually to save a session.

Controller example:

```java
@RestController
public class DraftController {

    private static final String DRAFT_ID = "app.draft.id";

    private final DraftService draftService;

    public DraftController(DraftService draftService) {
        this.draftService = draftService;
    }

    @PostMapping("/draft")
    public Mono<ResponseEntity<Void>> saveDraft(
            @RequestBody DraftRequest request,
            WebSession session) {

        return draftService.validateAndSave(request)
                .map(savedDraft -> {
                    session.getAttributes().put(DRAFT_ID, savedDraft.id());
                    return ResponseEntity.noContent().build();
                });
    }
}
```

This example only stores the draft reference ID in the session after the business service finishes. `WebSessionManager` and the session store coordinate persisting changes during the response lifecycle. If `validateAndSave` emits an error, the `map` step does not run, so the session never receives the new reference ID.

Saving the session at the commit phase has a consequence: persistence errors can surface later than when the controller mutated attributes. Depending on how the response commits and how the server handles errors, the error can cause response commit to fail. Once a response has partially committed or the client has disconnected, the application may no longer be able to send a clean error response to the client.

If there is a requirement to confirm the session was saved before proceeding to a specific step, `WebSession` provides `save()` returning `Mono<Void>` to request explicit saving when needed. Chain that publisher:

```java
return session.save()
        .thenReturn(ResponseEntity.noContent().build());
```

Use this only when the flow requires an explicit persistence boundary and you understand how `WebSessionManager` still participates at response completion. Never call `block()` or `subscribe()` to force a synchronous save.

## 9. Working directly with ReactiveSessionRepository

In certain background services or admin tools, you may operate on the repository by session ID without a request-bound `WebSession`. In that case, the caller must chain `save` into the reactive pipeline:

```java
public Mono<String> updateCartSession(
        String sessionId,
        String cartId) {
    return repository.findById(sessionId)
            .switchIfEmpty(Mono.error(
                    new SessionNotFoundException(sessionId)))
            .flatMap(session -> {
                session.setAttribute("app.cart.id", cartId);
                return repository.save(session)
                        .thenReturn(session.getId());
            });
}
```

In this example, `flatMap` chains the save operation; `thenReturn` emits the session ID only after `save` completes. If saving fails, the publisher terminates with an error. Do not write:

```java
repository.save(session).subscribe();
return Mono.just(session.getId());
```

The second snippet returns the ID before knowing whether the save succeeded, detaches errors from the caller's chain, and creates a race between the response and persistence.

When an application already uses standard `WebSession`, prefer letting the framework manage the session per request. Accessing the same session through both `WebSession` and the repository directly within a single request can create two diverging copies of state; if unavoidable, clearly define read/write ordering and avoid overwriting stale snapshots.

## 10. Errors occurring during response commit

A controller may complete the body-returning publisher while the session store still needs to save during response commit. Therefore, tests that only invoke a service or only check that a controller publisher emitted a value are insufficient to prove the session persisted.

Scenarios to consider:

- Controller mutates session and completes; repository save succeeds: response commits normally.
- Controller mutates session; repository save errors: response commit may fail or be handled by WebFlux error handling depending on timing.
- Response has already committed when an error occurs in a detached task: sent status/body cannot be changed; rely on logs/metrics and post-hoc recovery.
- Client disconnects before commit: session save may not have started or may be cancelled per lifecycle; do not assume the outcome.
- Client disconnects while save is running: datastore state may be unknown from the client's perspective.

Do not catch late persistence errors and return `200 OK` with default content. If the request must save the session to uphold authentication flows, treat save failures as real errors and observe them. Also never expose Redis details, SQL, or serialized data in responses.

## 11. Application-level WebFlux error handling

Errors can be handled inside the reactive chain or globally at the WebFlux layer. Example `@RestControllerAdvice`:

```java
@RestControllerAdvice
public class SessionErrorHandler {

    @ExceptionHandler(SessionStoreUnavailableException.class)
    public Mono<ResponseEntity<ApiError>> handleStoreUnavailable(
            SessionStoreUnavailableException error) {

        ApiError body = new ApiError(
                "SESSION_STORE_UNAVAILABLE",
                "Session service is temporarily unavailable"
        );

        return Mono.just(ResponseEntity
                .status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(body));
    }
}
```

`ApiError` is an application-defined DTO. An exception handler can produce a response only if the response has not yet committed and WebFlux can still write to it. If an error occurs after bytes have already been sent, the handler cannot recall them; rely on observability and idempotent business processing.

For missing-session errors, an endpoint can return `401 Unauthorized` or redirect to login per security policy. For datastore failures, consider `503 Service Unavailable`. For serialization errors, log separately and optionally revoke the corrupted session once the datastore is available. Never return internal exceptions, Redis hosts, or connection details to clients.

## 12. Cancellation is not transaction rollback

A reactive request may span multiple operations:

1. Reading the session.
2. Calling a business service.
3. Writing business data.
4. Mutating `WebSession`.
5. Committing the response and saving the session.

If the client disconnects mid-flight, cancellation can propagate through running publishers. However, operations across different systems do not automatically roll back together. For example, an orders database may have committed while the session save never ran or never received acknowledgment. Or Redis may have saved the session while the response never reached the browser.

Therefore:

- Do not put critical side effects in `doOnCancel` or `doFinally` assuming they will finish.
- Use transactions for business data inside a transactional database.
- Use idempotency keys for requests clients may retry after lost responses.
- When coordinating across multiple systems, consider outbox, saga, or compensating workflows rather than expecting cancellation rollback.
- For sessions, store reference IDs pointing to business state; do not use the session as the sole record of a transaction.

## 13. Concurrent updates and WebSession consistency limits

Reactive does not mean requests sharing a session execute sequentially. Two concurrent requests can load two separate snapshots of the same session ID:

1. A and B both read `app.cart.count = 1`.
2. A computes and writes `2`.
3. B also computes and writes `2`.
4. B saves after A and overwrites with `2`.

If business logic expected `3`, a lost update has occurred. Similarly, one request may remove an attribute while another saves a stale snapshot and recreates it.

`ReactiveSessionRepository.save` does not by default provide optimistic locking or compare-and-set across the whole session. Redis executes individual commands atomically, yet a multi-command read-modify-write sequence still races unless the repository provides explicit coordination. `flatMap`, `concatMap`, or a single scheduler do not serialize requests across multiple instances.

Mitigations:

- For low-impact UI preferences, accept last-write-wins if that is an explicit policy.
- For carts, quotas, counters, or payment states, use a business database with transactions, version columns, or atomic operations.
- If the repository supports versioning/compare-and-set, follow its exact contract and test conflict/retry handling.
- Avoid storing large mutable objects; create immutable DTOs or replace attributes with fresh values.
- Never retry a write with side effects without verifying whether the prior operation already committed.

If distributed per-session locking is truly required, design leases, expirations, dead-node handling, and deadlock avoidance. Distributed locks should not be added merely to paper over an unsuitable business data model.

## 14. Sessions should hold only small, temporary state

Sessions fit information that maintains user experience across requests, such as:

- Reference IDs for drafts or carts.
- UI or locale preferences.
- State of an in-progress multi-step wizard.
- Small, short-lived data needed by the next request.

Sessions are not suitable as the sole source of truth for:

- Orders, payment transactions, or financial ledgers.
- Counters requiring exact accuracy under concurrent requests.
- Quotas or balances requiring strict non-overshoot guarantees.
- Access permissions requiring immediate revocation upon account lock.
- Large payloads or object graphs spanning many classes/libraries.

Keep critical state in the business store; the session holds only reference IDs. If a session expires or is lost during a datastore incident, business data remains intact and can be re-checked with proper authorization.

## 15. Testing errors and cancellation

Tests must distinguish values, errors, empty completion, and cancellation. For repository/service publishers, Reactor's `StepVerifier` can verify these signals:

```java
StepVerifier.create(repository.findById("missing"))
        .verifyComplete();

StepVerifier.create(repository.findById("bad-store"))
        .expectError(SessionStoreUnavailableException.class)
        .verify();

StepVerifier.create(service.updateCartSession("S1", "CART-9"))
        .expectNext("S1")
        .verifyComplete();
```

These examples assume the repository/service test doubles are configured to return the corresponding publishers. `verifyComplete()` on an empty publisher verifies zero items and normal completion; it differs from `expectError`.

You can test cancellation:

```java
StepVerifier.create(longRunningOperation())
        .thenCancel()
        .verify();
```

Tests should use a publisher capable of observing cancellation to verify upstream receives the signal. This does not prove a real Redis command rolled back. To test datastore behavior, run integration tests against real Redis, inspect state after cancellation, and account for the fact that an already-dispatched operation may finish.

### 15.1. Test matrix to include

| Case | How to test | Expected outcome |
|---|---|---|
| Session does not exist | Repository returns `Mono.empty()` | Endpoint treats request as having no session |
| Redis unavailable | Repository emits connection error | Does not silently become empty or anonymous |
| Authentication/ACL failure | Use invalid credentials in test | Config error is classified, not retried infinitely |
| Read timeout | Set short timeout or slow down datastore | Timeout is returned/recorded per policy |
| Write timeout | Delay save response | Verify actual state; do not assume write did not happen |
| Cancel before save | Cancel publisher before commit | Verify save did not start if not yet subscribed |
| Cancel during save | Cancel while I/O is in flight | Inspect Redis state and account for client-side indeterminacy |
| Save fails at response commit | Make repository error when saving `WebSession` | Response commit/error handling reflects failure if still possible |
| Not subscribed | Create save publisher without chaining | Confirm no assumption that save ran |
| Read retry | Simulate transient failure then success | Bounded retries with backoff |
| Write retry | Simulate timeout after command may have committed | No duplicate side effects; use idempotency or state verification |
| Two concurrent requests | Same session ID, updating same attribute | Conflicts handled per chosen policy |
| Multiple instances | Requests A and B hitting two nodes | Shared repository, without assuming automatic serialization |

For WebFlux endpoints, use `WebTestClient` to inspect responses and cookies. To test real client disconnects, test at the server/container level or with an HTTP tool that closes connections; mock controller tests do not fully simulate network behavior.

## 16. Operational observability

To separate session issues from datastore issues, track separately:

- Counts of `findById` returning empty versus emitting errors.
- Redis connection, timeout, ACL, TLS, and serialization errors.
- Latencies of `createSession`, `save`, `findById`, and `deleteById`.
- Cancelled publisher counts and cancellation stage in the request lifecycle.
- Timeout and retry rates; retries that still ultimately fail.
- Whether errors occurred before response commit or during commit if observable.
- Abnormal spikes in newly created sessions after datastore errors.
- Update conflicts or version errors in the business store.

Never use session IDs, cookies, or sensitive principals as metric labels. That creates high cardinality and risks exposing credentials. Use operation name, error category, application version, datastore cluster, or non-sensitive correlation IDs.

When Redis loses connectivity, avoid thundering-herd retries from every instance. Use bounded backoff, circuit breakers where appropriate, properly sized connection pools, and error-rate alerting. Distinguish sustained datastore outages from isolated single-request timeouts.

## 17. Common errors and fixes

| Symptom | Possible cause | Fix |
|---|---|---|
| Redis outage treated as missing session | Overly broad `onErrorResume` returning `Mono.empty()` | Handle empty separately; preserve infrastructure errors as errors |
| Session save never runs | Publisher created without subscribing/chaining | Return the publisher or compose with `flatMap`/`then` |
| Response succeeds before save finishes | Calling `subscribe()` detached | Chain save into response pipeline or let `WebSessionManager` commit |
| Timeout followed by retry repeats action | Unknown whether prior write committed | Use idempotency, versioning, or state checks |
| `doFinally` fails to save session | Callback does not await async publisher | Never put mandatory persistence inside finally/cancel hooks |
| Client disconnects yet data is saved | Redis received command before cancellation | Expected possible state; design operations to be idempotent |
| Client disconnects and session changes are lost | Request cancelled before commit/save stage | Do not treat session as sole store for critical data |
| Two requests on same session overwrite each other | Reactivity does not lock sessions automatically | Use versioning/transactions in the business store |
| Save error surfaces after controller | Save occurs during response commit | Run integration tests and monitor commit errors |
| Handler cannot turn response into error | Response already committed or client disconnected | Log/record metrics; sent bytes cannot be recalled |

## 18. Workflow for designing reactive session flows

When writing services or controllers using `WebSession`, follow this order:

1. Decide whether a missing session is empty or should become a business error at the endpoint.
2. Classify repository errors: connectivity, auth, timeout, serialization, and application errors.
3. Compose asynchronous operations with `flatMap`, `then` and return the publisher to WebFlux; never call `subscribe()` or `block()` manually.
4. Update the session only after required business steps succeed.
5. Understand when `WebSessionManager` commits the session and test save failures at that stage.
6. Set client/repository timeouts and retry only transient errors, being especially careful with writes.
7. Treat cancellation as a best-effort signal; never treat it as a rollback.
8. Use `doOnCancel`/`doFinally` for observability, never for mandatory persistence.
9. Place critical data in a business store with transactions, idempotency, or versioning.
10. Test empty, error, timeout, cancellation, concurrent requests, and multiple instances against a real datastore.

Reactive sessions help WebFlux coordinate asynchronous I/O and maintain user state across requests. Still, errors, timeouts, and cancellation can occur at different stages of saving. By properly distinguishing empty from errors, chaining persistence into managed pipelines, avoiding treating cancellation as rollback, and keeping business data in a store with appropriate consistency guarantees, an application handles sessions far more reliably when clients disconnect, Redis experiences trouble, or multiple instances serve the same user.
