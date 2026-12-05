# Logging In or Updating Concurrently to Test Contention

When a browser sends multiple concurrent requests, or multiple instances handle logins for the same account simultaneously, those requests can read the same session state and write conflicting results. This is the race condition class of bugs. They can bypass session count limits, lose updates, overwrite attributes, or allow a revoked session to remain usable for a window of time.

Spring Session stores sessions in a repository such as Redis or JDBC so instances can share state. A shared store lets nodes see common data, but it does not automatically turn a read-modify-write sequence into an atomic operation. To test contention properly, you must generate genuinely concurrent requests, control their overlap deliberately, use a real repository, and assert invariants after all requests finish.

## 1. Common Types of Contention

In a Spring Session application, distinguish at least four categories:

| Category | Example | Consequence |
|---|---|---|
| Concurrent login | Two logins for the same principal on two nodes | Exceeding `maximumSessions` or both logins being accepted |
| Concurrent session update | Two requests reading and mutating one session | Lost updates or write-order-dependent state |
| Logout/update race | One request logs out while another updates the session | The stale request may re-save data or keep running |
| Session ID rotation race | Rotating ID after authentication while another request uses the old ID | Request failures, split sessions, or stale state remaining usable |

Not every race is a Spring Session bug. Sometimes the repository behaves per contract while business code assumes atomic updates that HTTP sessions do not provide. Tests must verify the application's invariants, not merely that requests return HTTP `200`.

## 2. Read-Modify-Write Is Not Automatically Atomic

Suppose a session holds a counter:

```java
Integer count = (Integer) session.getAttribute("count");
if (count == null) {
    count = 0;
}
session.setAttribute("count", count + 1);
```

Two requests can both read `0`, both compute `1`, and both write `1`. The final result is `1` even though two increments happened. That is a lost update.

Diagram:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Session repository
    A->>R: Read count = 0
    B->>R: Read count = 0
    A->>A: Calculate 1
    B->>B: Calculate 1
    A->>R: Save count = 1
    B->>R: Save count = 1
    Note over R: Final count = 1, not 2
```

A repository may guarantee each individual save command, but that does not mean the full read-modify-write cycle across two requests is serialized. Never use session attributes for exact counters, balances, payment quotas, or business data requiring atomic updates.

## 3. Why Does a Shared Session Store Still Have Races?

Shared Redis/JDBC lets multiple instances read from the same data source. However:
- Two requests can read the same version before either writes.
- A request can hold an old snapshot in memory throughout its processing lifecycle.
- Session persistence typically occurs when the request finishes or according to the flush mode.
- Two write operations can arrive at the store in a different order than the requests started.
- Repositories do not provide optimistic locking or compare-and-set for the entire session by default.

Thus, a shared store solves cross-node state sharing, not business locking. When atomic updates are needed, use transactions, optimistic locking, atomic operations, or an appropriate coordinator at the business data layer.

## 4. Designing Tests Around Invariants

Before writing a test, define what must always hold true once requests complete. For example:

- With a one-session limit: admitted sessions for a principal must not exceed one.
- With two independent updates: both attributes must be preserved if repository configuration and application contracts require merging.
- With the same attribute: the result must follow defined rules, or the test must demonstrate the lost update.
- After logout: new requests using the old session ID must not be authenticated.
- When the session ID rotates: the old ID must no longer be accepted per policy.
- One principal must never alter another principal's session.

Avoid asserting that request A always wins or request B always wins unless the system enforces an ordering rule. When no ordering is guaranteed, tests should check invariants, record counts, and eventual consistency rather than thread scheduling luck.

## 5. Distinguishing Sequential Tests from Concurrent Tests

A sequential test:

```java
clientA.updateSession();
clientB.updateSession();
assertFinalState();
```

only tests two back-to-back updates. It never creates the window where both requests read the same snapshot.

A concurrency test needs to:
1. Establish initial session state.
2. Launch at least two independent requests.
3. Synchronize them at a point after both have read the contested data.
4. Release both to proceed nearly simultaneously.
5. Wait for both to finish.
6. Read back from the repository via a new request or repository API.
7. Assert the invariants.

Never use `Thread.sleep` hoping two requests collide. Sleeps do not provide deterministic synchronization and make tests flaky under varying CI speeds.

## 6. Using `CountDownLatch` or `CyclicBarrier` Instead of Sleep

`CountDownLatch` and `CyclicBarrier` let you control when workers resume:

```java
CyclicBarrier barrier = new CyclicBarrier(2);

void waitUntilBothRequestsHaveRead() {
    try {
        barrier.await(5, TimeUnit.SECONDS);
    }
    catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Interrupted at race barrier", ex);
    }
    catch (BrokenBarrierException | TimeoutException ex) {
        throw new IllegalStateException("Race barrier failed", ex);
    }
}
```

In a test-only hook, call `waitUntilBothRequestsHaveRead()` after a request has read the session and before it writes. Once both request A and request B reach the barrier, both are released to write.

Always set a timeout on the barrier. If one request fails to arrive, the test must fail informatively rather than hanging forever. Never put these barriers or latches into production beans.

## 7. Building a Test-Only Endpoint to Reproduce Lost Updates

An endpoint enabled only in a test profile can read a counter, wait at a barrier, and write the incremented value:

```java
@RestController
@Profile("race-test")
class SessionRaceProbeController {

    private final CyclicBarrier barrier = new CyclicBarrier(2);

    @PostMapping("/_test/session/increment")
    ResponseEntity<Void> increment(HttpSession session) {
        Integer current = (Integer) session.getAttribute("count");
        if (current == null) {
            current = 0;
        }

        awaitBothRequests(barrier);
        session.setAttribute("count", current + 1);
        return ResponseEntity.noContent().build();
    }

    private static void awaitBothRequests(CyclicBarrier barrier) {
        try {
            barrier.await(5, TimeUnit.SECONDS);
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }
        catch (BrokenBarrierException | TimeoutException ex) {
            throw new IllegalStateException(ex);
        }
    }
}
```

This endpoint illustrates a Servlet test hook. It intentionally blocks two requests after reading the same value to expose lost updates. Never deploy this endpoint to production; barrier blocking belongs only on test servers and requires enough request worker threads so both requests can reach the wait point.

## 8. Sending Two Concurrent Requests with an HTTP Client

To exercise the real filter chain and cookies, boot the app with `@SpringBootTest(webEnvironment = RANDOM_PORT)` and send requests over an HTTP client. Two requests updating the same session must share the same cookie jar; two independent logins must use two separate cookie jars.

Example sending two requests for the same session:

```java
ExecutorService pool = Executors.newFixedThreadPool(2);

CompletableFuture<HttpResponse<String>> first =
        CompletableFuture.supplyAsync(
                () -> sendIncrement(clientWithSessionCookie), pool);

CompletableFuture<HttpResponse<String>> second =
        CompletableFuture.supplyAsync(
                () -> sendIncrement(clientWithSessionCookie), pool);

HttpResponse<String> responseA = first.get(10, TimeUnit.SECONDS);
HttpResponse<String> responseB = second.get(10, TimeUnit.SECONDS);

assertThat(responseA.statusCode()).isEqualTo(204);
assertThat(responseB.statusCode()).isEqualTo(204);

pool.shutdownNow();
```

`clientWithSessionCookie` is an HTTP client holding the cookie from the initial session-creation request. Both `CompletableFuture` tasks launch independently; the server-side barrier is the synchronization point guaranteeing both requests read before writing.

In real tests, use `try/finally` to close the executor and await futures with timeouts. Never share a single `MockHttpSession` across two requests, as doing so can bypass the repository and fail to reflect two independent session resolutions.

## 9. Initializing the Session and Cookie Before Running the Race

Before sending concurrent requests:
1. Send a session-initialization request via a test-only endpoint.
2. Receive `Set-Cookie` from the response.
3. Retain the cookie in the HTTP client.
4. Confirm the session exists in the repository if the test inspects the store.
5. Only then dispatch the two concurrent requests.

Cookies must come from a real response. Never craft session IDs manually, as resolvers may encode IDs or use custom cookie names/paths. If the app uses CSRF, `POST` requests must carry valid CSRF tokens; never disable CSRF globally just to simplify a race test.

## 10. Testing Two Concurrent Logins for the Same Principal

A common scenario is limiting concurrent sessions per account. With `maximumSessions(1)`, the app can:
- Reject the new login when the limit is reached.
- Or allow the new session and mark the older session expired, depending on `maxSessionsPreventsLogin`.

Concurrency tests must verify the actual policy once both logins complete. Do not assert only that both responses are `2xx`; read session state and try accessing a protected endpoint with each cookie.

When the limit is one:
- Reject-new policy: at most one login succeeds; the existing session stays usable.
- Replace-old policy: one session survives per policy; the displaced session must be rejected on its next request.
- With two truly simultaneous logins, which one survives can depend on admission order if the system has no atomic coordinator.

## 11. Why Can `maximumSessions` Race?

Session-control flows typically read the principal's active sessions, count them, and decide whether to permit login. If two nodes both read before either session is registered, both can see the same stale state.

`SpringSessionBackedSessionRegistry` lets nodes query sessions from the shared `FindByIndexNameSessionRepository`. However, the registry does not automatically provide an atomic transaction spanning lookup, admission, and saving the new session.

If a hard cap is required, test it and consider adding centralized per-principal admission control, such as a database row lock/unique constraint or a Redis Lua script. The mechanism must also handle crashes, timeouts, orphaned reservations, and session ID rotation.

## 12. Synchronizing Two Logins at the Admission Point

To reproduce the race deterministically, you can wrap `SessionRegistry` or the admission service in a test-only decorator. The decorator snapshots existing sessions for each login, then waits for both logins at a barrier before returning.

Concept:

```java
List<SessionInformation> snapshot =
        delegate.getAllSessions(principal, false);

barrier.await(5, TimeUnit.SECONDS);

return snapshot;
```

If both logins receive an empty snapshot, the test faithfully reproduces the check-then-act window. Place the hook right at the check before registering the new session; placing it after admission fails to test the intended race.

This is a test seam, not a production policy change. When testing against a real `SpringSessionBackedSessionRegistry`, the delegate must still read the shared repository to reflect multi-node behavior.

## 13. Two Independent Instances Sharing Redis/JDBC

To test cluster-level races, run two independent application instances pointing to one session store:
- Same Redis namespace or JDBC schema/table.
- Same cookie name, resolver, and serializer.
- Same Spring Security configuration.
- Same principal index if using `SpringSessionBackedSessionRegistry`.
- Same `maximumSessions` policy and admission service.

You can run two separate Spring Boot processes/containers or two independent contexts if the goal is solely testing the shared repository. When proving cross-JVM behavior, run separate processes; two contexts inside one JVM do not establish a process boundary.

Send one login request to A and the other to B. Afterward, inspect sessions from both nodes and verify invariants do not rely on load balancer behavior.

## 14. Testing Updates to Two Different Attributes

Two requests on the same session might update two distinct keys, such as `lastViewedProduct` and `preferredTab`. Tests must determine whether the repository and `SaveMode` preserve both updates.

Some repository/configuration combinations persist only attributes marked dirty; others may write multiple or all attributes from the request snapshot. Therefore, outcomes depend on the implementation, save mode, flush mode, and write timing.

Tests should:
1. Initialize the session with two baseline attributes.
2. Request A reads the session, waits at the barrier, and updates key A.
3. Request B reads the same snapshot, waits at the barrier, and updates key B.
4. Wait for both responses to finish.
5. Read the session fresh from the repository.
6. Assert both values if configuration/contracts require merging.

Do not assume every repository merges attributes independently. Test against the real Redis/JDBC implementation and document the exact configuration used.

## 15. Testing Two Requests Updating the Same Attribute

If both requests update the same key, define the expected outcome. For example, both requests read `count=0` and both write `count=1`.

Without versioning or atomic increments, the final result may be `1`. Do not write a test expecting `2` merely because two requests ran. Tests should either prove the lost update or verify that a lost-update prevention mechanism actually works.

If the application requires exact increments:
- Move the counter to a database with `UPDATE counter SET value = value + 1`.
- Use optimistic locking with a version column.
- Use atomic increments in Redis.
- Use transactions/locks keyed by business identifier.

Sessions can hold UI state, but should not serve as the source of truth for counters requiring exactness.

## 16. How Do `SaveMode` and `FlushMode` Affect Outcomes?

Spring Session repositories offer options affecting how session changes are written:

- `SaveMode` governs which attributes are considered needing persistence.
- `FlushMode` governs when changes are flushed down to the repository.

In Redis repositories, `ON_SET_ATTRIBUTE` focuses on attributes set via `setAttribute`; `ALWAYS` may persist broader session state. `FlushMode.ON_SAVE` typically writes when the request/session saves; immediate flush mode can write earlier.

These modes shift the race window and overwrite risk, but do not create atomic read-modify-write transactions. Whenever changing modes, rerun concurrent update tests against the real repository. Never treat `FlushMode.IMMEDIATE` as a substitute for locking or optimistic locking.

## 17. Logout Concurrent with an Update Request

An important race:
1. Request A resolves the session and begins processing.
2. Request B logs out, invalidates the session, and deletes the repository record.
3. Request A keeps modifying its old session snapshot.
4. Request A finishes and may attempt to save state.

The final outcome depends on the filter, repository, save timing, and how invalidation is implemented. Do not assume an in-flight request stops immediately the instant another request logs out.

Tests should:
- Create a session and capture its cookie.
- Use a barrier so request A holds the session after resolution.
- Issue logout through request B.
- Allow A to resume and finish.
- Send a third request using the old cookie.
- Confirm the new request is not authenticated.
- Confirm the repository no longer holds a valid session per policy.

If business rules require immediate revocation, you may need a revocation marker or version check on every sensitive request. Clearing the cookie in the logout response alone is not enough.

## 18. Session Fixation and Session ID Rotation Under Contention

Spring Security can rotate the session ID after authentication to prevent session fixation. When multiple requests carry the old cookie simultaneously:
- One request may rotate the ID.
- Another request still carries the old ID.
- Cookie headers from concurrent responses may reach the browser in a different order than server processing.
- The client might end up storing a final cookie that does not match the ID the app intended to keep.

Tests should verify:
- Login creates/rotates IDs per the configured strategy.
- The new cookie is issued properly.
- The old ID is no longer accepted per policy.
- In-flight requests carrying the old ID behave deterministically.
- Concurrent login responses do not leave the cookie jar in an invalid state.

Use an HTTP client with its own cookie jar per login flow. Never share one cookie jar across two accounts or two clients when testing concurrent logins, as cookie updates will contaminate the test.

## 19. Configuring Integration Tests with Redis Testcontainers

For Redis, use a real container to verify serialization, repository saves, and session lookups:

```java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ConcurrentSessionIntegrationTest {

    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
                    .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                () -> redis.getMappedPort(6379));
    }
}
```

Property names depend on your Spring Boot version. Verify the context loads `RedisIndexedSessionRepository` or the intended repository rather than a map repository. For Spring Session Redis, keep session namespace and serializer identical to production.

To test multiple nodes, both applications must connect to that same Redis container. A single context cannot catch configuration differences between two nodes.

## 20. Configuring Integration Tests with JDBC

For JDBC, use the production-matching database via Testcontainers. Check:
- Spring Session schema matches the dependency version.
- `JdbcIndexedSessionRepository` or the actual configured repository is active.
- Instances that must share sessions use the same schema/tables.
- Transaction manager and `DataSource` are properly wired.
- SQL does not route session reads to a lagging replica.
- Attribute serialization is compatible.
- Cleanup tasks do not delete sessions during race tests.

H2 can help for quick checks, but if production runs PostgreSQL/MySQL, run concurrency integration tests on the corresponding DBMS to verify real locking, isolation levels, and SQL semantics.

## 21. Avoiding Fake Concurrency Tests with Mocks

The following approaches do not prove repository race behavior:
- Mocking `SessionRepository` to return a single static object.
- Passing the same `MockHttpSession` to multiple requests.
- Calling a service twice sequentially.
- Using `Thread.sleep` and hoping requests overlap.
- Using an in-memory local map when production uses Redis/JDBC.
- Asserting response status codes without inspecting the final state.

Mocks suit testing service error handling or branching logic. Race integration tests need a real repository, independent requests, and a synchronization barrier after reading state.

## 22. Reusable Race Test Structure

A helper can dispatch two requests and await both:

```java
<T> List<T> runConcurrently(
        Callable<T> first,
        Callable<T> second) throws Exception {

    ExecutorService executor = Executors.newFixedThreadPool(2);
    try {
        Future<T> a = executor.submit(first);
        Future<T> b = executor.submit(second);

        return List.of(
                a.get(10, TimeUnit.SECONDS),
                b.get(10, TimeUnit.SECONDS)
        );
    }
    finally {
        executor.shutdownNow();
    }
}
```

This helper only starts tasks in parallel; it does not guarantee both requests read the same snapshot. To force a deterministic race, you still need a barrier/latch right after reading and before writing. Set timeouts on both the barrier and the futures so tests fail fast on deadlocks.

If a test runs multiple rounds, create a fresh barrier per round or reset it properly. Never share a broken barrier across parallel tests.

## 23. Assertions After the Race Completes

Once both requests finish, read the state back via a third request or fresh repository lookup. Never use the session object from thread A or B as the final source of truth because those are local snapshots.

Assertions you may need:
- Session count per principal.
- Which session IDs remain valid.
- Which attributes exist and their final values.
- Whether the session remained invalidated after logout.
- Which cookies were issued and which cookie the client holds.
- Whether orphaned sessions or stuck admission reservations were left behind.
- Whether requests for other principals were affected.

When write order is unspecified, assert the valid set of outcomes or invariants. Never assert that a specific thread must win solely because that scheduling order happened often on your dev machine.

## 24. Multi-Round Testing and Stability

Race conditions can manifest intermittently. Barrier-based tests raise reproducibility, yet you should still:
- Run multiple iterations with fresh fixture data.
- Run alongside other tests in parallel to expose shared state.
- Run on CI with different CPU counts and speeds from dev machines.
- Record timeouts, deadlocks, and final outcomes.
- Keep enough logs to identify the node, test principal, masked session ID, and request correlation ID.
- Avoid sharing one Redis database across unisolated pipelines.

If a test must run hundreds of rounds, set a total time cap and use a per-run namespace. Do not crank iteration counts infinitely to compensate for missing synchronization.

## 25. Distinguishing Session Contention from Business Data Contention

The session repository is not a database transaction spanning the entire request. If two requests concurrently update an order, shopping cart, or quota, resolve contention where the authoritative data lives.

Example optimistic locking on a business entity:

```java
@Entity
class Cart {
    @Id
    private UUID id;

    @Version
    private long version;

    private int itemCount;
}
```

When two transactions update the same version concurrently, one transaction receives an optimistic locking failure and can retry or return a conflict per business rules. The session holds only `cartId` to reference the cart.

Never put `@Version` on a session DTO expecting Spring Session to enforce optimistic locking automatically. Versioning must be enforced by a business repository/database supporting conditional updates.

## 26. Matrix of Scenarios to Test

| Scenario | How to force contention | What to verify |
|---|---|---|
| Two logins for same principal | Two clients, two nodes, barrier at admission | Limit not exceeded per policy |
| Two requests incrementing same counter | Same cookie, barrier after read | Lost update detected or atomic store used |
| Two requests editing two different keys | Same cookie, barrier after read | Merge/overwrite matches actual `SaveMode` |
| Logout and update | One request holds snapshot, the other invalidates | New requests with old cookie are rejected |
| Session ID rotation | Concurrent logins or stale request during rotation | Old/new cookie/ID handling matches policy |
| Two different principals | Run in parallel | No cross-user data leakage |
| Slow or failing Redis/JDBC | Controlled fault injection | Error handling, timeouts, and no false authorization |
| Node crashes mid-save | Stop instance at test hook point | Repository and cleanup recover cleanly |

## 27. Diagnosing Common Failures

| Symptom | Possible cause | Where to investigate |
|---|---|---|
| Both logins accepted | Non-atomic check-then-act | Synchronize at admission and inspect final session count |
| Counter incremented twice but rose by one | Lost update | Barrier after read; move to atomic updates in domain store |
| Attribute A vanishes after B saves | Save mode writes broad snapshot or stale state | Check repository, `SaveMode`, and `FlushMode` |
| Session revives after logout | Stale request re-saved or lagging replica/state | Check repository read path and revocation policy |
| Flaky pass/fail results | Using sleep or thread-order-dependent assertions | Use barriers and assert invariants |
| Test deadlocks | Barrier missing a participant or server thread pool too small | Add barrier timeouts and raise test server threads |
| Wrong final cookie | Shared cookie jar or concurrent rotation responses | Separate clients and inspect `Set-Cookie` |
| Fails only in CI | Different timing, connection pool, or topology | Run multi-round tests and capture node/request traces |

Never log raw session IDs, cookies, credentials, or full `SecurityContext` objects. Use masked IDs, correlation IDs, and dedicated test principals.

## 28. Workflow for Implementing Race Tests

1. Define invariants and login/update/logout policies.
2. Pick a repository implementation matching production.
3. Create the session fixture and cookie over HTTP.
4. Use two independent requests/clients.
5. Place a barrier after the contested read step.
6. Execute requests concurrently using a bounded executor.
7. Await results with timeouts.
8. Read final state from the repository or a fresh request.
9. Assert invariants rather than relying on which thread wins.
10. Repeat against real Redis/JDBC and multiple instances if needed.
11. Verify cleanup, timeouts, store failures, and node crashes.
12. When a race is confirmed, fix it at the right layer: admission coordinator or business data transaction.

## 29. Pre-Release Checklist

- Tests use a real repository or explicitly document mock limitations.
- Requests execute concurrently, not sequentially.
- A barrier/latch sits right after read and before write/admission.
- `Thread.sleep` is never used for synchronization.
- Login tests use a separate cookie jar per client.
- Update tests use the same cookie when contesting the same session.
- Tests set timeouts on barriers, futures, and HTTP calls.
- Session ID rotation and logout are covered.
- Redis/JDBC namespace/schema and serializer match production.
- Multi-node tests share a real backing store.
- `SaveMode`/`FlushMode` settings are explicitly documented.
- Final outcomes are read back from the repository or a fresh request.
- Invariants are defined upfront and assertions do not rely on thread ordering.
- Business data requiring atomic updates lives in a store with proper transactions/locking.
- Test cleanup is safe and never deletes another test's data.

Contention testing for Spring Session must create two genuinely overlapping operations on the same principal or session. Use independent HTTP clients, post-read barriers/latches, a real Redis/JDBC repository, and assertions on the final persisted state. `SpringSessionBackedSessionRegistry` lets nodes see shared sessions but does not automatically serialize all admissions; likewise, a session repository does not turn read-modify-write into a business transaction. When strict login limits or exact updates are required, add an atomic admission coordinator or move updates into a database/service with appropriate locking and versioning.
