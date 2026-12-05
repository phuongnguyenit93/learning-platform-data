# Testing Logical Expiration Timestamps and Backend TTL Across Different Mechanisms

In a Spring WebFlux application using Spring Session, you must distinguish between when a session expires according to framework logic and when session data is physically removed from Redis or a database. These two moments are related but do not necessarily coincide. A session can already be logically expired while its Redis key or database row still remains; conversely, data can be removed early by administrative action or a storage failure before its logical time has elapsed.

Proper tests must verify both layers: the repository does not restore an expired session, and the backend enforces TTL/cleanup according to the configured policy. With WebFlux, use a reactive repository and test via `WebTestClient`/`StepVerifier`. Never use Reactor virtual time to conclude that a Redis server's TTL has elapsed: the virtual scheduler does not advance the JVM clock or the datastore's clock.

## 1. Two Concepts: Logical Expiration and Physical TTL

Logical expiration is the rule determining that a session is no longer valid for restoration. With an idle timeout, the expiration timestamp is usually computed from the most recent access:

~~~text
expiresAt = lastAccessTime + maxIdleTime
expired   = now >= expiresAt
~~~

Physical TTL/cleanup is the backend mechanism for deleting expired data or making keys/rows no longer discoverable. Redis applies TTLs on keys; a database may store `expiresAt` and run batch cleanup; an in-memory store may check timestamps only on read without a separate TTL engine.

| Layer | Question | Example |
| --- | --- | --- |
| Logical expiration | Can this request still restore the session? | If expired, the repository does not return the session |
| Backend TTL | How long does data physically remain in the store? | Redis key TTL expires; database job deletes expired rows |
| HTTP/WebFlux lifecycle | When does the client receive a new cookie/identifier or get rejected? | `WebSession` is saved on response completion; old session is not restored |

Do not use key disappearance as a substitute for verifying logical expiration. Likewise, do not treat a row still existing as proof the session is still valid.

## 2. Idle Timeout Differs from Absolute Lifetime

Spring Session typically manages inactivity through max inactive interval / max idle time. Each time a valid session is accessed, last access time can be updated according to the `WebSession` lifecycle. If the user remains active, the idle timeout is recalculated from the latest access.

Absolute lifetime is a limit on total duration since the session was created or authenticated, even when the user stays continuously active. This is an additional application-layer policy when business rules require it; do not infer absolute lifetime from idle timeout.

Example:

- Session is created at 09:00, idle timeout is 30 minutes.
- A valid request at 09:20 refreshes last access time.
- With no further activity, the session logically expires around 09:50.
- If the system also enforces an 8-hour absolute lifetime, the session must still end at 17:00 even if the user keeps sending requests.

When testing, specify whether you are testing idle timeout or absolute lifetime. A test that merely waits past max idle time does not prove an absolute lifetime is enforced.

## 3. WebSession and ReactiveSessionRepository

In WebFlux, controllers and filters work with `WebSession` instead of Servlet `HttpSession`. You can obtain the session via `ServerWebExchange`:

~~~java
@RestController
class SessionProbeController {

    @GetMapping("/probe")
    Mono<Map<String, Object>> probe(ServerWebExchange exchange) {
        return exchange.getSession().map(session -> {
            session.getAttributes().putIfAbsent("visits", 0);
            int visits = (Integer) session.getAttributes().get("visits") + 1;
            session.getAttributes().put("visits", visits);

            return Map.of(
                    "visits", visits,
                    "lastAccessTime", session.getLastAccessTime(),
                    "maxIdleTime", session.getMaxIdleTime(),
                    "expired", session.isExpired()
            );
        });
    }
}
~~~

This snippet illustrates `WebSession` properties; real applications need imports and error handling matching the Spring Framework version in use. Never return session IDs in response bodies or logs. Modifying attributes marks the session as needing saving; the WebFlux session lifecycle persists it via `WebSessionStore`/repository when the response finishes.

At the reactive Spring Session layer, `ReactiveSessionRepository` provides reactive operations such as creating, saving, finding, and deleting sessions. When looking up a missing ID or an expired session, the repository must emit `Mono.empty()` per contract rather than returning an invalid session. Connection or deserialization errors must emit reactive errors, never be turned into a fake `Mono.empty()`.

`ReactiveSessionRepository` and Servlet `SessionRepository` are two different contracts. Do not take a blocking repository and invoke it directly on WebFlux's event loop. If using a backend without a reactive implementation, evaluate an appropriate adapter or offload blocking operations to a dedicated scheduler; never let blocking JDBC occupy the event loop.

## 4. Timestamps to Observe

A TTL test should observe the following values:

- creation time: when the session was created.
- last access time: the latest recorded access timestamp.
- max idle time: the maximum inactivity duration.
- logical `expiresAt`: timestamp derived from last access and max idle time.
- remaining backend TTL: how long the backend expects to keep the key/record before deletion.
- cleanup time: when data is actually purged from the backend.

Not every repository stores a separate `expiresAt` or exposes backend TTL through Spring Session APIs. Some values must be derived in tests or observed via backend tools. Separate data measurable from public APIs from implementation-dependent internal data.

| Point in time | `lastAccessTime` | `maxIdleTime` | Logical expiry | Backend TTL |
| --- | --- | --- | --- | --- |
| Session created | 10:00:00 | 5 minutes | 10:05:00 | roughly 300 seconds |
| Next request | 10:02:00 | 5 minutes | 10:07:00 | refreshed per repository |
| After 10:07:00 | 10:02:00 | 5 minutes | Expired | May still exist briefly |
| After cleanup | 10:02:00 | 5 minutes | Expired | Key/row deleted |

These timestamps are illustrative only. Save timing, TTL refresh, timer precision, and cleanup depend on the repository, backend, and version.

## 5. Configuring Timeouts for WebFlux Sessions

With Spring Boot, session timeout is usually configured with Spring Session properties appropriate to the version:

~~~yaml
spring:
  session:
    timeout: 5m
    redis:
      namespace: webflux:test-sessions
~~~

This example uses a short timeout in a test profile to reduce test execution time. Check property metadata for your Spring Boot version; do not enable multiple conflicting repository configurations simultaneously.

With reactive Redis sessions, the application must use the appropriate Redis configuration and a Spring Session-supported reactive repository. If using the Redis `WebSession` configuration annotation for your version, verify the actual repository and `WebSessionStore` beans in the application context. Do not look only at the property file and assume the repository is active.

In tests, configure a timeout that is short yet long enough for the first request to complete before expiry measurement begins. For example, 2–5 seconds may fit integration tests; logic tests can use controllable timestamps so they do not have to wait in real time.

## 6. Testing Logical Expiration Without Waiting for Real TTL

Logical expiration should be tested independently of physical deletion mechanisms. With a custom reactive repository, you can inject a `Clock` so tests control time. The repository computes `isExpired` against the supplied `Clock`, stores session metadata, and returns `Mono.empty()` when the session has expired.

Conceptual test example:

~~~java
StepVerifier.create(repository.findById(sessionId))
        .expectNextCount(0)
        .verifyComplete();
~~~

Before the assertion, the test must create or save a session whose `lastAccessTime` precedes the current time by more than `maxInactiveInterval`. The test should also include an active-session case to prove the repository does not return empty prematurely.

For implementations using system time directly, you can build a session fixture with an older timestamp or use an appropriate test hook. Do not assume every Spring Session implementation allows injecting a `Clock`. If clock injection is unavailable, avoid mutating private fields or relying on reflection into internals; use supported session timestamps or bounded real-time tests.

When using `StepVerifier.withVirtualTime`, only tasks scheduled on Reactor's virtual scheduler are controlled. `Instant.now()`, `Clock.systemUTC()`, Redis internal timers, and TTLs on a Redis server do not advance with virtual time. Therefore, virtual time suits testing reactive retries/delays, but is insufficient to prove a backend key's TTL has expired.

## 7. Testing Real Redis TTL

Redis supports expiration on keys. When a session is saved, the repository sets a TTL corresponding to remaining lifetime; when a session is refreshed, TTL can be updated per repository lifecycle. Once TTL reaches 0, Redis makes the key inaccessible, though physical deletion does not necessarily occur at an exact millisecond because Redis expiration combines lazy access checks and background sampling.

Ways to test:

1. Use the repository API to verify the session is no longer restored after logical expiry.
2. In dedicated tests, inspect the TTL/remaining TTL of keys created by the exact repository version.
3. Poll key or repository state with a deadline instead of asserting at a single exact instant.
4. Confirm TTL refreshes after a valid request if repository semantics require it.
5. Confirm a logged-out session is not restored even if the client still holds the old cookie.

Redis provides `TTL` in seconds and `PTTL` in milliseconds. Negative values can indicate either a missing key or a key with no expiration, depending on the return value. Distinguish those cases when writing tests. Do not assume TTL equals `maxIdleTime` to the exact second at every moment because elapsed time, flush timing, and auxiliary keys can alter the number.

Do not hard-code Spring Session's internal key structures in business code. If a test must inspect `PTTL`, isolate key queries to the exact implementation/version under test and document it as a backend-dependent integration test. Primary assertions should still rely on `ReactiveSessionRepository`/`WebSession` APIs.

## 8. Testing Cleanup in Backends with Scanning Mechanisms

Not every backend has a TTL engine like Redis. A relational-database repository may store `expiresAt` in a row and run scheduled cleanup. A custom repository may check expiration only during `findById` and delete in batches. An in-memory repository may not purge immediately on expiration and instead only refuse restoration.

Therefore, separate two assertions:

- Not restored: `findById` or `WebSession` retrieval returns no session after logical expiry.
- Physically cleaned up: the record/key has been deleted after TTL or cleanup.

With databases, cleanup may run every minute or in batches; a row still remaining after expiry does not mean the repository is allowed to return the session. Check that lookup queries/contracts filter out expired rows even before the cleanup job runs.

With WebFlux, do not assume the blocking Spring Session JDBC repository is a reactive backend. If using R2DBC/a custom reactive store, test `expiresAt` storage, expiry queries, and the cleanup scheduler separately. If JDBC must be called, never run blocking calls directly on the event loop.

## 9. Testing HTTP Cookie Round-Trip with WebTestClient

To test across the entire WebFlux session lifecycle, use `WebTestClient` to send a session-creating request, capture the cookie from the response, and resend that cookie on the next request. Configure an explicit cookie name in tests to avoid relying on defaults.

WebFlux cookie resolver example:

~~~java
@Bean
WebSessionIdResolver webSessionIdResolver() {
    CookieWebSessionIdResolver resolver = new CookieWebSessionIdResolver();
    resolver.setCookieName("SESSION");
    return resolver;
}
~~~

Conceptual test example:

~~~java
EntityExchangeResult<Map> created = webTestClient.post()
        .uri("/probe/create")
        .exchange()
        .expectStatus().isOk()
        .expectBody(Map.class)
        .returnResult();

ResponseCookie cookie =
        created.getResponseCookies().getFirst("SESSION");

assertThat(cookie).isNotNull();

webTestClient.get()
        .uri("/probe/read")
        .cookie("SESSION", cookie.getValue())
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.sessionPresent").isEqualTo(true);
~~~

This is an illustrative example; endpoints and response DTOs depend on the application. Never print cookie values to logs. If a resolver or test client manages a cookie jar automatically, explicitly verify whether the cookie was resent; avoid tests passing only because a client holds hidden state unbeknownst to the test.

## 10. Testing lastAccessTime and TTL Refresh

A session may be accessed without the backend immediately recording the new timestamp at the moment the controller calls `getSession()`. Saving may occur at response completion or according to flush mode/repository behavior. Tests should wait for the request to complete before reading the session back from the repository or sending the next request.

Scenario:

1. Create a session with a short max idle time.
2. Record the initial `lastAccessTime`.
3. Send a valid request using the session before it expires.
4. Wait for the response to complete.
5. Read the session from the repository and confirm `lastAccessTime`/expiration updated per semantics.
6. Send no further requests and wait past the new idle timeout.
7. Confirm the session is no longer restored.

Do not use health-check requests or background polling to keep a session alive when the goal is testing idle timeout. Even a read-only session request may count as activity depending on integration; control every request carrying a session cookie in tests.

## 11. TTL Refresh Tests Differ by Backend

Backends can implement TTL differently:

| Backend | Logical check | Physical expiration/cleanup | What to test |
| --- | --- | --- | --- |
| Reactive Redis repository | Checks session metadata and expiration state | Redis key TTL/expiration; may include auxiliary keys and events | TTL is set/refreshed, session is not returned after expiry, key eventually disappears |
| Custom reactive relational repository | Queries `expiresAt`/`maxInactiveInterval` before emitting session | Scheduled delete or database TTL feature if present | Query filters out expired rows immediately, cleanup batch runs properly and does not delete recently refreshed rows |
| In-memory reactive test store | Checks timestamp in object | May have no physical TTL engine | Repository rejects expired sessions; do not assert physical deletion |
| Custom distributed cache | Based on metadata and version | Cache TTL or custom cleanup | TTL lag, stale replicas, invalidation, and races between refresh/delete |

Do not compare raw TTL seconds across backends as a rigid contract. What matters are the semantics: never return expired sessions, refresh on valid activity, and achieve eventual cleanup within designed bounds.

## 12. Virtual Time, Clock, and Schedulers

Three time sources are commonly confused:

- The JVM clock, such as `Instant.now()` or `Clock.systemUTC()`.
- Reactor's scheduler, which can be swapped for a virtual scheduler in tests.
- The backend's clock/expiration engine, such as Redis server TTL or database `CURRENT_TIMESTAMP`.

Controlling one source does not automatically control the other two. If a custom repository accepts a `Clock` via its constructor, unit tests can advance the clock to test logical expiration without waiting in real time. Yet if the repository writes a TTL to Redis, the Redis server still counts real time. If a test uses a virtual scheduler to run a cleanup job, the scheduler may trigger the job early while Redis TTL has not elapsed yet.

Good test design:

- Unit-test expiry logic with a controllable fake `Clock`.
- Use Reactor virtual time for pipeline timeouts/retries/backoffs.
- Use real Redis/database in integration tests to measure real TTL and cleanup.
- Use deadlines and bounded polling for eventual behavior.
- Do not use a single test to assert both logical clock and backend TTL.

## 13. Defining Time Boundaries and Margins

Backend TTLs usually have their own resolution and cleanup schedules. If the session timeout is 2 seconds, a test should not assert that at exactly 2000 ms the key has vanished. Variance can arise from:

- Session save occurring later than when the controller created the session.
- Backend TTL granularity.
- Network round-trip between app and datastore.
- Clock skew between JVM and backend.
- Event-loop scheduling and response commit timing.
- Redis expiration cycles or database cleanup intervals.

Verify logical expiry at the defined boundary, then verify physical deletion within an allowable window—such as within a few seconds past expiration. The exact window must fit the backend and configuration rather than applying one universal number to all systems.

## 14. Testing Logout and Session Deletion Before TTL

Logout is an explicit deletion path, not waiting for TTL. When a session is invalidated, the repository must delete it or mark it invalid; subsequent requests using the old cookie must not restore that session.

Tests should:

1. Create a session and keep the cookie.
2. Send logout through the WebFlux endpoint/security handler.
3. Verify the response handles the cookie per resolver policy.
4. Send a subsequent request with the old cookie.
5. Verify the session is no longer restored.
6. If the backend has TTL/auxiliary keys, verify they are cleaned up per repository semantics.

Do not assert only that the client cookie was cleared. A browser might still send an old cookie from another tab or test client; server-side invalidation must render the old ID invalid. With custom stores, deletion must be idempotent and handle races with concurrent saves.

## 15. Distinguishing Datastore Errors from Expired Sessions

If Redis or the database is unreachable, the repository cannot conclude whether a session expired or does not exist. In reactive flows, errors should be emitted as `onError`, never arbitrarily converted to `Mono.empty()`.

| Scenario | Repository result |
| --- | --- |
| Valid session | `Mono` emits session |
| Non-existent ID | `Mono.empty()` |
| Expired session | `Mono.empty()` |
| Redis timeout/connection failure | `Mono` emits error |
| Database unavailable | `Mono` emits error |
| Payload deserialization error | `Mono` emits data error per policy |

If `onErrorResume(error -> Mono.empty())` is used too broadly, the application turns infrastructure failures into mass session misses. That treats users as anonymous and masks outages. Fall back only when the error is classified and policy permits it.

## 16. Testing Expiration Events and Cleanup Events

Some backends emit events when keys expire or are deleted. Events are helpful for updating indexes, closing auxiliary resources, or observing the lifecycle, yet they should not be the sole mechanism ensuring expired sessions are not restored.

Redis keyspace notifications rely on Pub/Sub and can be missed when a subscriber disconnects. Tests must distinguish:

- Repository lookups returning empty after logical expiry.
- Events being emitted and received by consumers under normal conditions.
- Subscriber reconnection after an outage.
- Cleanup/reconciliation still completing if an event is missed.

With scheduled database cleanup, events may be emitted by the application after a job deletes rows; semantics differ from Redis keyspace notifications. Do not assume every backend emits events at the exact same moment or exactly once.

## 17. Recommended Test Matrix

| Test | Controlled clock | Backend | Assertion |
| --- | --- | --- | --- |
| Active session | Fake clock or current timestamp | In-memory/custom repo | `findById` emits session |
| Logically expired session | Fake clock | In-memory/custom repo | `findById` empty |
| Non-existent ID | No time control needed | Any repo | `findById` empty |
| Redis backend TTL | Real time | Redis Testcontainers | Key/session eventually disappears within deadline |
| TTL refresh | Real time and HTTP request | Redis | Valid activity updates last access/TTL per semantics |
| DB expiry query | Fixed timestamp | Reactive relational store | Query excludes expired rows before cleanup |
| DB cleanup job | Scheduler/job test | Reactive relational store | Rows deleted in batches |
| Logout before TTL | No need to wait for TTL | Redis/DB | Old cookie does not restore session |
| Store outage | Fault injection | Redis/DB | `onError`, not fake `Mono.empty` |
| Expiry event | Event listener | Supporting backend | Event observed; lookup still right if event lags |

Each test should have one primary goal. Do not pack TTL measurement, login, CORS, failover, and serialization into one long integration test, as failures become hard to diagnose.

## 18. Example Testing a Reactive Repository with StepVerifier

Given a reactive repository test fixture, `StepVerifier` asserts `Mono` signals:

~~~java
@Test
void missingSessionCompletesEmpty() {
    StepVerifier.create(repository.findById("unknown-id"))
            .verifyComplete();
}

@Test
void storeFailureIsNotConvertedToEmpty() {
    StepVerifier.create(repository.findById("any-id"))
            .expectError()
            .verify();
}
~~~

The first example verifies a non-existent ID produces `Mono.empty()`. The second requires a test double or datastore fault injection configured to emit an error; you cannot expect an error if the repository is operating normally. Use `expectErrorSatisfies` when verifying a concrete exception class.

For expired sessions, create a fixture with `lastAccessTime` and `maxInactiveInterval` past the threshold relative to the repository's clock, save the fixture, and verify `findById` completes empty. If the repository checks expiry only inside the `WebSession` adapter, test via `WebSessionStore`/`WebTestClient` rather than assuming the direct repository has identical wrapper semantics.

## 19. Avoiding Flaky Tests

Common pitfalls:

- Using a 100 ms timeout while slow CI machines prevent saving before the session expires.
- Using a fixed `Thread.sleep` and asserting keys must disappear at that exact instant.
- Using `StepVerifier.withVirtualTime` while expecting Redis TTL to advance.
- Sending background requests that accidentally refresh `lastAccessTime`.
- Using an automatic cookie jar so the test loses track of which request carries cookies.
- Reading a backend replica instead of primary and concluding TTL did not refresh.
- Parallel tests sharing a Redis namespace and deleting each other's sessions.

Solutions:

- Use a separate namespace per test run or test class.
- Set setup timeouts wide enough; use fake clocks only for logic.
- Use bounded-deadline polling for physical expiration.
- Disable unrelated background pollers in the test profile.
- Use dedicated test IDs/correlation IDs; never log real session IDs.
- Clean up test data via repository APIs after tests.
- Distinguish setup errors, logical expiry, backend TTL, and event delivery.

## 20. Observing Production

Monitor logical session lifecycle and backend storage separately:

**WebFlux/Spring Session**

- Counts of created, restored, missed, and expired sessions.
- Latency of reactive create/save/find/delete operations.
- Unusual spikes in new session creation after session misses.
- Serialization/deserialization errors and `WebSessionStore` errors.
- Logout success rate and repository errors.

**Backend**

- Redis key TTL/expired key rate, memory, evictions, replication lag, and event listener health.
- Database expired row counts, cleanup batch duration, index/query latency, and connection pool health.
- Lag between logical expiry and physical cleanup.
- Datastore errors tracked separately from session misses.

Never put session IDs or cookies into metric labels. Use repository type, node ID, error class, and protected correlation IDs.

## 21. Testing Workflow from Logic to Backend

1. Determine whether the timeout under test is idle timeout or absolute lifetime.
2. Identify which `WebSessionStore` and `ReactiveSessionRepository` WebFlux uses.
3. Write unit tests for logical expiry using controllable timestamps/`Clock`.
4. Verify `findById` returns `Mono.empty()` for non-existent IDs and expired sessions.
5. Verify datastore failures emit `onError` instead of turning into misses.
6. Use `WebTestClient` to create a session, capture the cookie, and resend requests to verify round-trip behavior.
7. Use real Redis or a real reactive backend to verify TTL/cleanup.
8. Poll physical deletion within a deadline instead of asserting an exact absolute instant.
9. Test `lastAccessTime` refresh, logout, and stale cookies.
10. Test expiry events separately from the lookup contract.
11. Run tests under load and watch for clock skew, lag, retries, and event delays.

## 22. Checklist

- [ ] Distinguish logical expiration from physical TTL/cleanup.
- [ ] Define idle timeout and absolute lifetime separately.
- [ ] Use `WebSession`/`ReactiveSessionRepository` matching the reactive stack.
- [ ] Never run blocking JDBC directly on the WebFlux event loop.
- [ ] Verify `lastAccessTime`, `maxIdleTime`, and expiration timestamps.
- [ ] Logically expired/missing sessions return empty; datastore failures emit errors.
- [ ] Do not rely solely on physical TTL or cleanup jobs.
- [ ] Never use Reactor virtual time to conclude Redis/database clocks advanced.
- [ ] Test Redis TTL against a real backend with a margin-aware deadline.
- [ ] Database queries filter out expired rows even before cleanup runs.
- [ ] Refresh and cleanup never mistakenly delete newly updated sessions.
- [ ] Logout prevents old cookies/session IDs from restoring sessions.
- [ ] Expiration events are tested separately with fallback plans for missed events.
- [ ] Tests isolate namespaces and never log session credentials.

Testing logical expiration timestamps and backend TTL requires two independent assertion layers. Logical expiration decides whether the repository may return a session; physical TTL/cleanup decides how long data remains in the backend. With WebFlux, use a controllable `Clock`/timestamps and `StepVerifier` for reactive logic, `WebTestClient` for cookie/session round-trips, and real Redis or a reactive store to test physical TTL. Separating these layers keeps tests accurate, avoids timing flakiness, and catches cases where expired data is still restored or the backend fails to purge data as expected.
