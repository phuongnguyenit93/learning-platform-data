# Errors, Timeouts, Cancellation, and Whether a Session Was Persisted

In a Spring WebFlux application, session and repository operations typically return `Mono` or `Flux`. Results appear only when the publisher is subscribed to and completes. Consequently, a request may fail before the session is saved, time out while waiting on Redis/JDBC, or be canceled when the client closes the connection. These cases are not equivalent, nor do they prove the same underlying data state.

When testing, you must answer exact questions: does the session not exist, or is the repository unreachable? Did the publisher emit `onComplete`, or had it only started writing? Did a timeout propagate cancellation to the driver? Did the client disconnect before or after response commit? If a save operation timed out, was the data written on the server or not? Could a retried request create a duplicate session or overwrite attributes?

This lesson guides you in distinguishing errors, timeouts, and cancellations in WebFlux; checking the `WebSession` and `ReactiveSessionRepository` lifecycle; verifying whether data was persisted; building tests with `StepVerifier` and `WebTestClient`; and handling uncertain state when a write operation times out or is canceled.

## 1. Which Components Does a WebFlux Session Pass Through?

In WebFlux, a session is represented by `WebSession`. Spring Session can provide a `WebSessionManager`/`WebSessionStore` integrated with `ReactiveSessionRepository` to store data in a shared store such as Redis. Applications typically obtain the session via `ServerWebExchange` or a `WebSession` controller parameter.

Overview flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant W as WebFlux Handler
    participant M as WebSessionManager
    participant R as ReactiveSessionRepository
    participant S as Redis / Store

    C->>W: HTTP request + session cookie
    W->>M: getSession()
    M->>R: findById(id)
    R->>S: Read session
    S-->>R: Stored data
    R-->>M: WebSession
    M-->>W: WebSession
    W->>W: Update attributes
    W-->>M: Response commit
    M->>R: save(session)
    R->>S: Persist attributes + TTL
    S-->>R: Write acknowledged
    R-->>M: onComplete
    M-->>C: HTTP response + cookie
~~~

Each component has distinct responsibilities:

- `WebSession`: the session API used by handlers/controllers; holds ID, timestamps, and attributes.
- `WebSessionManager`: looks up or creates a session for an exchange and manages its per-request lifecycle.
- `WebSessionStore`: abstraction to create, find, and remove `WebSession`.
- `ReactiveSessionRepository`: reactive API to create, find, save, and delete `Session`.
- Session repository implementation: translates data to Redis, JDBC, or another backing store.
- Response commit: the moment WebFlux finalizes the response; session saving is normally coordinated with this phase.

In WebFlux, never call `block()` to wait for the repository. Doing so blocks the reactive pipeline thread and can stall the event loop.

## 2. Distinguishing Commonly Confused States

A common testing mistake is treating every missing-session scenario as the same state. At minimum, distinguish the following outcomes:

| State | Publisher/API | Meaning |
|---|---|---|
| Session exists | `Mono` emits `Session` | Valid session data is present |
| Session does not exist | `Mono.empty()` or API-level absent session result | ID not found, deleted, or expired |
| Repository error | `onError` | Unable to determine state due to infrastructure/data error |
| Timeout | `TimeoutException` or mapped timeout error | No result received within the time limit |
| Cancellation | `SignalType.CANCEL` | Subscriber no longer requests the result |
| Save complete | `Mono<Void>` emits `onComplete` | Repository confirms the save operation completed per contract |
| Save error | `onError` | Repository reports the save operation failed |
| Save outcome unknown | Timeout/cancel after write began | Uncertain whether the backend committed |

`Mono.empty()` is not a repository error. Likewise, `onError` does not mean the session does not exist. If code converts a Redis error into `Mono.empty()`, the application can mistake an outage for an unauthenticated user.

Example of clear branching:

~~~java
return repository.findById(sessionId)
    .switchIfEmpty(Mono.error(
        new SessionNotFoundException()
    ))
    .onErrorMap(
        RedisConnectionFailureException.class,
        error -> new SessionStoreUnavailableException(error)
    );
~~~

This is an illustrative example; exact exception classes depend on the driver and repository. Do not map every error to `SessionNotFoundException`. Map only well-defined errors, preserve the root cause, and let unexpected errors be handled at the appropriate layer.

## 3. WebSession Lifecycle and Save Timing

`WebSession` is typically created when the application requests a new session. Merely calling `getSession()` does not necessarily mean a session has been persisted immediately. A session can be created lazily and treated as started only when the application adds an attribute or calls `start()`.

Example handler updating the session:

~~~java
@GetMapping("/cart/visit")
Mono<String> visit(WebSession session) {
    session.getAttributes().put("cart.visited", true);
    return Mono.just("ok");
}
~~~

In standard Spring Session WebFlux configurations, `WebSessionManager` coordinates saving the session with response commit. When the session has been modified and started, it is saved per integration policy. Applications should not assume every call to `getSession()` creates a durable record.

If explicit control is required in a special flow, `WebSession` offers a `save()` API returning `Mono<Void>`. Compose this publisher into the pipeline instead of calling `block()`:

~~~java
return exchange.getSession()
    .flatMap(session -> {
        session.getAttributes().put("workflow.step", "confirmed");
        return session.save().thenReturn("saved");
    });
~~~

Do not call `save()` arbitrarily in every controller. Understand whether the session manager already saves on response commit, and avoid creating two competing save flows for the same session. Check exact APIs and behaviors against your project's Spring Framework/Spring Session version.

## 4. When Can a Session Be Considered Persisted?

In reactive APIs, calling `repository.save(session)` only builds a publisher. It does not prove data has been written. Execution begins when the publisher is subscribed to.

With `ReactiveSessionRepository`, the save operation normally has the form `Mono<Void>`:

~~~java
Mono<Void> save = repository.save(session);
~~~

At variable declaration time, you cannot conclude the repository has received the command. Only once the publisher is subscribed to and emits `onComplete` has the operation completed under the repository's contract.

Milestones to distinguish:

1. The application modifies `WebSession` attributes.
2. The session manager decides saving is needed.
3. The save publisher is constructed.
4. The publisher is subscribed to.
5. The command is dispatched to storage.
6. Storage acknowledges the write.
7. The publisher emits `onComplete`.
8. The response commits or completes in integration order.

Depending on the implementation, several steps may reside in the same publisher or transaction. Tests must verify the real observation point rather than merely checking that code called `save()`.

If the response already returned 200 before the repository finished writing, the next request may fail to find the session. Therefore, integration must ensure saving is composed into the response lifecycle and save errors are never ignored.

## 5. onComplete, onError, and cancel in Reactor

Reactor distinguishes three key terminations:

- `onComplete`: the publisher completes normally.
- `onError`: the publisher terminates with an error.
- `cancel`: the subscriber cancels the subscription; this is an upstream control signal, not a terminal signal like `onComplete`/`onError`.

You can observe these with `doFinally`:

~~~java
Mono<Void> save = repository.save(session)
    .doFinally(signal -> {
        switch (signal) {
            case ON_COMPLETE -> metrics.recordSaveCompleted();
            case ON_ERROR -> metrics.recordSaveFailed();
            case CANCEL -> metrics.recordSaveCancelled();
            default -> metrics.recordOtherSignal();
        }
    });
~~~

Do not record session IDs or cookies in logs or metrics. Use operation type, repository, application version, and outcome as low-cardinality tags.

`doOnSuccess` on `Mono<Void>` is invoked upon successful completion with a `null` value; this is not a session object. For save operations, `doOnSuccess` must only be interpreted as the publisher completing normally, not returning a `Session`.

## 6. Cancellation Is Not a Rollback

When a client closes the connection or an upstream timeout fires, Reactor can propagate cancellation to the upstream publisher. A reactive driver may attempt to cancel a pending query or command. However, cancellation does not guarantee the write operation on storage was rolled back.

Example:

~~~text
Application sends SET/UPDATE command
        |
        v
Redis/Database receives command
        |
        +---- storage already committed ---- ACK response on its way back
        |
        +---- client cancel / timeout
~~~

When the client cancels, the application may miss the ACK even though the backend finished writing. Conversely, the command may not have been processed yet. From the application's viewpoint, the outcome may be indeterminate.

Therefore:

- Do not infer "canceled means the data was definitely not saved."
- Do not infer "the publisher started means the data was definitely saved."
- Do not blindly retry a non-idempotent operation.
- If you must know the final state, re-read from the repository via a fresh request/operation.
- For business operations, use an idempotency key or version to handle retries.

Cancellation can usually only stop work that can still be stopped. It cannot undo a command already committed at an external system.

## 7. Request Timeouts and Repository Timeouts

Timeouts can occur at multiple layers:

| Layer | Example | What to check |
|---|---|---|
| Client | Browser/API caller stops waiting | Whether the request is closed or retried |
| Gateway/proxy | Request timeout | Whether the proxy closes the connection before the app does |
| WebFlux pipeline | `Mono.timeout(...)` | Which publisher gets canceled |
| Redis/database driver | Command/query timeout | Whether the backend may already have executed the command |
| Connection pool | Cannot acquire connection | Whether pool wait is excessive |
| Application deadline | Overall processing time exhausted | Whether child operations inherit the deadline |

Setting an overall request timeout alongside a dedicated repository timeout can help, provided conflicting configurations are avoided. Repository timeouts should align with SLAs and the remaining request budget.

Example:

~~~java
Duration repositoryTimeout = Duration.ofSeconds(2);

return repository.findById(sessionId)
    .timeout(repositoryTimeout)
    .onErrorMap(
        TimeoutException.class,
        error -> new SessionStoreTimeoutException(error)
    );
~~~

Timeout only bounds how long this layer waits on the publisher. It does not set the session TTL, alter `maxInactiveInterval`, or prove a storage operation rolled back.

## 8. Do Not Turn Timeouts into Session Misses

Dangerous code pattern:

~~~java
return repository.findById(id)
    .timeout(Duration.ofSeconds(1))
    .onErrorResume(error -> Mono.empty());
~~~

This snippet turns every error into an absent session. When Redis disconnects or a query times out, the application can treat the user as anonymous and keep creating new sessions. That hinders diagnosis and can produce unwanted security behavior.

Separate the cases:

~~~java
return repository.findById(id)
    .switchIfEmpty(Mono.defer(() -> handleMissingSession(id)))
    .onErrorMap(
        TimeoutException.class,
        SessionStoreTimeoutException::new
    );
~~~

Only `switchIfEmpty` handles the case where the repository genuinely emits no session. `onErrorMap` translates timeout errors into a distinct business/infrastructure exception. Depending on design, repository errors can return 503 instead of 401 or 404.

Do not return an empty session when the repository is unavailable. If a session cannot be verified, operations requiring authentication should fail closed.

## 9. Retries: Repeat Only When Semantics Allow

Retries can help survive transient network glitches, but retrying a save is not always safe. If the first request already committed while its ACK was lost, a retry could overwrite newer state with a stale snapshot or trigger duplicate side effects.

Before retrying, ask:

- Is the operation idempotent?
- Does the written data have a stable identifier?
- Is there versioning or compare-and-set?
- Could a retry overwrite a newer update?
- Are there side effects outside the repository?
- Does retry duration fit inside the request deadline?

Example bounded retry for an idempotent read:

~~~java
return repository.findById(id)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isTransientStoreFailure)
    );
~~~

Do not apply retries broadly to all exceptions. Never retry serialization, validation, or session invalidation errors as if they were transient network glitches.

For saves, favor idempotent writes keyed by session ID and version. If a repository only writes full-session snapshots, retrying an old snapshot can clobber newer data. Clarify semantics before enabling retries.

## 10. TTL and Timeout Are Different Concepts

A session's max idle interval and a publisher timeout serve different purposes:

- Max inactive interval: maximum inactivity period for the session.
- Repository TTL: how long storage retains the key/record per session policy.
- Request timeout: time limit for processing an HTTP request.
- Repository operation timeout: time limit waiting on a single read/write command.
- Client timeout: time limit the client waits for a response.

Do not set the session max idle interval equal to the repository operation timeout. Also never use `Mono.timeout` as a substitute for session TTL.

For example, a session has a 30-minute idle interval while Redis `GET` timeout is 2 seconds. If `GET` takes 3 seconds, the request may fail even though the session is still valid. Conversely, `GET` may complete quickly while the session is logically expired and must be rejected.

When testing expiration, use repository TTL or the session's clock/expiry mechanism. When testing timeouts, use a slow publisher or a controlled slow backend.

## 11. Errors During Session Save and HTTP Responses

If a repository save fails during response commit, the application must handle the error instead of returning a success response as if the session had been saved.

Principles:

- Do not issue a new cookie pointing to a session that failed to persist.
- Do not swallow save errors with `onErrorResume` returning `Mono.empty()` if the response requires a session.
- Map store unavailable/timeout errors to appropriate errors.
- Avoid leaking stack traces, session IDs, or attribute contents in responses.
- Record save error, timeout, and cancellation metrics separately.
- Determine whether the response may already have started committing.

Once response headers are committed, the application cannot change the status code or the `Set-Cookie` header already sent. Therefore, save errors occurring after commit may need to be handled via logs, metrics, and recovery strategies; do not assume 503 can always be returned.

Tests should inspect both save ordering and response commit. An error before commit can map to HTTP 5xx; an error after commit cannot revise an already-sent response.

## 12. WebSession Invalidation and Deletion

`WebSession.invalidate()` returns `Mono<Void>`. You must subscribe to/compose this publisher into the pipeline; calling the method and ignoring the publisher can leave the operation unexecuted in reactive APIs.

Example:

~~~java
return exchange.getSession()
    .flatMap(session ->
        session.invalidate()
            .then(Mono.just(ResponseEntity.noContent().build()))
    );
~~~

This shows how to compose the publisher. In real applications, logout is typically integrated with Spring Security and `WebSessionManager`; do not build an endpoint replacing security logout without accounting for CSRF, `SecurityContext`, and cookie deletion.

If invalidation times out or is canceled, deletion status may be unknown. Do not assert that the session definitely still exists or was definitely deleted. When confirmation is needed, perform a fresh lookup with the old ID once the repository recovers, while ensuring the response does not re-issue the old ID.

Deleting the cookie on the client and deleting the session in the repository are two distinct actions. Both need testing.

## 13. WebSession.save() and Explicit Persistence State

`WebSession` has a `save()` method returning `Mono<Void>`. It can be used to request saving the session in a specialized reactive flow. The publisher must be composed into the chain:

~~~java
Mono<Void> persist(WebSession session) {
    session.getAttributes().put("checkout.state", "ready");
    return session.save();
}
~~~

How to call it:

~~~java
return exchange.getSession()
    .flatMap(session -> persist(session))
    .thenReturn("ok");
~~~

Do not write:

~~~java
exchange.getSession()
    .doOnNext(session -> session.save()); // Wrong: save publisher is discarded
~~~

`doOnNext` only runs a synchronous callback and does not subscribe to the publisher returned by `session.save()`. The save publisher is dropped, so there is no guarantee data is written.

Use `flatMap`, `then`, or appropriate composition. In reactive pipelines, all I/O must be chained into the final publisher.

## 14. Measuring and Observing the Save Lifecycle

For diagnostics, track distinct metrics for:

- `createSession` repository calls.
- `findById` hits/misses.
- Completed saves.
- Failed saves.
- Timeouts.
- Cancellations.
- Read/write latency.
- Expired and deleted sessions.
- Serialization errors.
- Failed response commits.

Never use session IDs as metric tags because of high cardinality and credential exposure. Logs should contain only request correlation ID, operation name, repository type, error class, and node/version.

Use `doFinally` to measure publisher termination, but do not treat `doFinally(CANCEL)` as proof the backend did not write. When you must know data state, rely on read-after-write or appropriate storage-side acknowledgements.

## 15. Testing the Repository with StepVerifier

`StepVerifier` lets you assert publisher signals over time and in order.

With `ReactiveSessionRepository`, `createSession` returns a publisher. Compose creation, updating, saving, and reloading into one reactive chain:

~~~java
StepVerifier.create(
    repository.createSession()
        .flatMap(session -> {
            session.setAttribute("app.marker", "persisted");
            return repository.save(session).thenReturn(session);
        })
        .flatMap(session -> repository.findById(session.getId()))
)
.assertNext(stored ->
    assertThat(stored.getAttribute("app.marker"))
        .isEqualTo("persisted")
)
.verifyComplete();
~~~

Do not call `block()` in tests when the goal is verifying reactive semantics. `StepVerifier` subscribes to the publisher and verifies completion signals.

## 16. Testing Errors and Timeouts in a Controlled Way

Use fake repositories or controllable publishers to produce deterministic errors:

~~~java
Mono<Session> delayedLookup =
        Mono.<Session>never()
            .timeout(Duration.ofMillis(100));

StepVerifier.create(delayedLookup)
    .expectError(TimeoutException.class)
    .verify();
~~~

This example tests the `timeout` operator; it does not prove real Redis/JDBC times out properly. To test drivers, write integration tests with a real backend or a test proxy capable of injecting delays/network faults.

Testing storage errors:

~~~java
Mono<Session> failedLookup =
        Mono.error(new IllegalStateException("store unavailable"));

StepVerifier.create(failedLookup)
    .expectError(IllegalStateException.class)
    .verify();
~~~

Do not include sensitive data in messages. In real tests, verify exception types and mappings rather than depending on driver-specific message strings.

Test these cases separately:
- Empty result for a non-existent ID.
- `onError` for store unavailable.
- Timeout for an incomplete publisher.
- Serialization failure for malformed payloads.
- Cancellation when the subscriber stops waiting.
- Bounded retries for transient errors.

## 17. Testing Cancellation and Upstream Cancellation Propagation

Cancellation should be tested using a publisher whose `onCancel` can be observed:

~~~java
AtomicBoolean cancelled = new AtomicBoolean();

Mono<Void> pendingSave = Mono.<Void>never()
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(pendingSave)
    .thenCancel()
    .verify();

assertThat(cancelled).isTrue();
~~~

This test confirms cancellation propagates to the publisher under test. It does not prove storage did not write data. To test a real repository, verify whether the driver cancels pending commands and inspect the final state in storage.

When testing request cancellation through WebFlux, you can cancel `WebTestClient` subscriptions or use a test server that closes connections. Observe:

- Does the handler publisher receive cancel?
- Does the repository publisher receive cancel?
- Has the response committed yet?
- Was the cookie sent?
- Does storage end up holding the session or not?

Do not use a single `thenCancel()` test on `Mono.never()` to conclude the entire production request lifecycle has been tested.

## 18. Testing WebFlux with WebTestClient

`WebTestClient` tests WebFlux endpoints and responses. A test endpoint can update the session:

~~~java
@RestController
class SessionProbeController {

    @GetMapping("/test/session")
    Mono<String> createSession(WebSession session) {
        session.getAttributes().put("test.marker", "stored");
        return Mono.just("ok");
    }
}
~~~

Test:

~~~java
@SpringBootTest
@AutoConfigureWebTestClient
class WebSessionIntegrationTest {

    @Autowired
    WebTestClient client;

    @Test
    void createsSessionCookie() {
        client.get()
            .uri("/test/session")
            .exchange()
            .expectStatus().isOk()
            .expectCookie().exists("SESSION");
    }
}
~~~

The cookie name `SESSION` is only an example; use the actual `CookieSerializer` name. If the endpoint does not cause the session to start, it may not issue a cookie. In tests, add an attribute to create a meaningful change.

`WebTestClient` verifies responses and cookies, but does not by itself prove the repository saved attributes. Add a read-after-write via the repository or call a second endpoint with the received cookie to confirm the session is restored.

## 19. Verifying Persisted Data After the Response

One end-to-end verification approach reuses the cookie from the first response on the second request:

~~~java
EntityExchangeResult<String> first = client.get()
    .uri("/test/session")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class)
    .returnResult();

ResponseCookie cookie =
    first.getResponseCookies().getFirst("SESSION");

assertThat(cookie).isNotNull();

client.get()
    .uri("/test/session/read")
    .cookie("SESSION", cookie.getValue())
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class)
    .isEqualTo("stored");
~~~

This example assumes `/test/session/read` reads `test.marker` from `WebSession`. Never log or print cookie values. The cookie name must match the actual configuration.

The second request proves the session is restored across the HTTP lifecycle. If you need to verify concrete storage, read via `ReactiveSessionRepository` or administrative APIs in the test context. Do not query internal keys by hard-coding Redis key structures when the repository abstraction already provides a verification API.

## 20. Testing Save Errors Before and After Response Commit

Create two distinct scenarios:

**Save fails before response commit**

- Handler modifies the session.
- Repository `save` emits `onError` before response commit finishes.
- Confirm the response does not report success if the session is required for the operation.
- Confirm no new cookie is issued pointing to a session that failed to save.
- Confirm the error is mapped and metrics increment.

**Save fails after response commit**

- Response headers/body have already been sent.
- The backend or a cleanup task reports an error afterward.
- Already-sent status/headers cannot be changed.
- Log the error, alert, and verify storage state per recovery procedures.

In some integrations, session saving is composed into response commit so a save failure can fail the commit before data reaches the client. However, do not generalize this to every custom filter or side effect. Test against your application's actual `WebSessionManager`, repository, and response pipeline.

## 21. Uncertain State After a Save Timeout

This is the trickiest scenario:

1. Application dispatches save.
2. Redis/database receives the command.
3. Storage may already have committed.
4. The ACK is delayed or lost.
5. `Mono.timeout` emits an error and cancels upstream.
6. The application does not know whether the backend completed the save.

Do not report "not saved" based solely on `TimeoutException`. Likewise, do not report "saved" merely because the command was dispatched.

Handling strategy:

- Record the outcome as unknown/indeterminate in telemetry.
- Do not issue a new cookie if the integration cannot confirm commit.
- Perform a read-after-write using a stable ID after storage recovers.
- If the session was newly created and the ID was never emitted, consider cleaning up orphaned records when safe to determine.
- Use idempotent operations for retries.
- Use versioning to detect overwriting with stale snapshots.
- Bound timeouts and retries to the request deadline.
- Do not repeat business side effects alongside session saves.

For an operation that only stores session attributes, reading back the ID can clarify final state. When a save spans multiple keys or transactions, verify all invariants rather than just the primary key.

## 22. Do Not Use onErrorResume to Pretend Saving Succeeded

Dangerous pattern:

~~~java
return repository.save(session)
    .onErrorResume(error -> Mono.empty())
    .thenReturn("ok");
~~~

This turns a save failure into normal completion. The handler can return 200 even though the session was never saved. Subsequent requests bring a cookie, yet the repository finds no data.

If you want to return a meaningful error:

~~~java
return repository.save(session)
    .timeout(Duration.ofSeconds(2))
    .thenReturn("saved")
    .onErrorMap(
        error -> new SessionPersistenceException(error)
    );
~~~

Avoid overly broad mappings if you need to distinguish timeouts, serialization, authentication, and connection failures. Prefer an exception hierarchy or internal error codes for classification.

Use a fallback only when that fallback genuinely satisfies the contract. For example, a public endpoint needing no session may proceed without creating one; an endpoint required to persist login state must never silently ignore repository failures.

## 23. Testing Expiration and Last Access

Session idle expiration differs from request timeouts. Expiration tests must verify that the repository rejects sessions after `maxIdleInterval` and storage TTL updates with activity.

Cases:

- Create a session with a short idle timeout.
- Save the session and verify TTL is set.
- Read the session and update last access per policy.
- Verify TTL refreshes when qualifying activity occurs.
- Do not refresh TTL when a request merely constructs a publisher without subscribing.
- Verify an expired session is rejected even if the physical key still exists.
- Verify a repository timeout does not cause a valid session to be treated as expired.

If the repository supports clock injection, use a controllable `Clock` to manage time. Otherwise, use a short test TTL against a real backend with bounded polling instead of long fixed sleeps.

## 24. Testing Multiple Requests and Multiple Instances

In multi-node systems, two requests can update the same session concurrently. Reactivity does not automatically solve lost updates.

A scenario:

~~~mermaid
sequenceDiagram
    participant A as Request A / Node 1
    participant R as Shared Repository
    participant B as Request B / Node 2
    A->>R: Read snapshot S1
    B->>R: Read snapshot S1
    A->>A: Update attribute A
    B->>B: Update attribute B
    A->>R: Save snapshot S2
    B->>R: Save snapshot S3
    Note over R: The later snapshot can overwrite prior data
~~~

Tests should coordinate read/write ordering using latches or controllable publishers. Do not rely on accidental timing.

Verify:
- Node A creates a session; node B reads it.
- Node B updates it; node A reloads and sees post-commit data.
- Two requests modifying an attribute behave according to policy.
- A timeout on node A does not cause node B to infer the wrong state.
- Logout/invalidation on one node takes effect on other nodes.
- Redis/JDBC outages are distinguished from session misses.
- Serializer, namespace, and TTL match across nodes.

## 25. Testcontainers and Real Storage Failures

Fake repositories are useful for checking signals, yet they do not simulate every Redis/JDBC failure. Maintain integration tests using a real backend, such as Redis Testcontainers or the matching database container.

Fault injection scenarios:

- Pause the container.
- Block connections or inject high latency.
- Exhaust/close the connection pool.
- Supply an undeserializable payload.
- Make storage error on save.
- Drop the network after the request sends a write command.
- Restore storage and check whether the session exists.

Do not use `Mono.delay` as a stand-in for every Redis timeout test. Slow publishers test operators; Testcontainers/fault injection tests drivers, connection pools, and backends.

## 26. Mapping Errors to HTTP

Depending on error type and endpoint, different HTTP statuses may be appropriate:

| Case | Typical HTTP behavior to consider |
|---|---|
| Session missing/expired | 401 or redirect to login per application |
| User lacks permissions | 403 |
| Repository unavailable | 503 Service Unavailable |
| Repository timeout | 503 or appropriate gateway error |
| Corrupted session payload | 5xx, alert, and safe revocation policy |
| Client cancel | No useful response can be sent if connection is closed |
| Invalid request validation | 400/422 depending on API |

Do not return 401 for a Redis outage as if the user had logged out. That causes false logouts and hides infrastructure failures. Never return 200 when a required session save fails.

In WebFlux, you can use `@RestControllerAdvice` or a centralized error handler to map exceptions. Never include exception messages, session IDs, or attribute contents in responses.

## 27. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Subsequent request misses session | Save publisher discarded or response commit didn't await save | Compose `save` into the pipeline and test read-after-write |
| Timeout treated as session miss | `onErrorResume` turns all errors into empty | Distinguish empty from `onError` |
| Client closes connection yet session exists | Storage committed before cancellation | Verify final state; cancellation is not rollback |
| Retries leave inconsistent state | Non-idempotent write or stale snapshot | Versioning/CAS and conditional retries |
| Handler returns 200 yet session is lost | Save error swallowed and success returned | Let errors reach the error handler |
| Cancellation test passes yet storage still wrote | Test only verified publisher cancellation | Add integration tests against a real backend |
| Session expires despite long request timeout | TTL/`maxIdleTime` too short or not refreshed | Check last access and repository TTL |
| Redis outage returns 401 | Store error converted to empty | Map store unavailable separately |
| Logout incomplete | Invalidate publisher not composed | Use `flatMap`/`then` and check the repository |
| WebFlux stalls | Calling `block()` or using a blocking driver on the event loop | Use a reactive driver; never block |
| Response cookie issued yet lookup misses | Cookie issued before save completed or node config mismatch | Check commit ordering and cookie/repository config |

## 28. Pre-Release Testing Checklist

- Distinguish session miss, expiry, storage error, and timeout.
- Never convert repository errors into `Mono.empty()`.
- Every save/invalidate publisher is composed into the pipeline.
- Confirm `save` emits `onComplete` before treating the operation as successful.
- Verify cancellation propagates upstream.
- Never treat cancellation as a rollback.
- Include tests for save timeouts with uncertain backend state.
- Include read-after-write checks to confirm the session persisted.
- Never issue a new session cookie when a save fails before response commit.
- Test the `WebSession` lifecycle via `WebTestClient`.
- Test `ReactiveSessionRepository` using `StepVerifier`.
- Test TTL and last-access separately from request timeouts.
- Apply retries only to transient errors and idempotent operations.
- Never call `block()` in reactive pipelines.
- Test real storage using Testcontainers/fault injection.
- Test multiple nodes and concurrent requests.
- Map Redis/JDBC errors to an appropriate 503 instead of a false logout.
- Logs/metrics contain no session IDs, cookies, or sensitive attributes.
- Test reports do not print credentials when assertions fail.

In WebFlux, session persistence is confirmed only when the save publisher completes per contract; constructing a publisher or dispatching a command is not enough. Timeouts and cancellations can occur after the backend has already received or even committed the command, leaving the write outcome indeterminate. Separate session misses from storage errors, compose every save/invalidate operation into the reactive chain, test with `StepVerifier` and `WebTestClient`, and use a real repository to inspect post-timeout/post-cancel state. For retryable writes, enforce idempotency or versioning to avoid duplicate writes and lost updates.

## References

- [Spring Session — WebFlux Integration](https://docs.spring.io/spring-session/reference/web-session.html)
- [Spring Session — ReactiveSessionRepository API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/ReactiveSessionRepository.html)
- [Spring Framework — WebSession API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html)
- [Spring Framework — WebFlux Testing](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
- [Reactor — Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Reactor — Handling Errors](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)
