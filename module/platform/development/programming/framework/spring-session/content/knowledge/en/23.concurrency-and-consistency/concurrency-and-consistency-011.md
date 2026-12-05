# Testing Failure-Inducing Execution Schedules Instead of Just Adding Threads

A valuable concurrency test does more than spawn many threads and hope a bug appears. With Spring Session, many bugs occur only when requests read the same session, pause at specific points, and then write or delete in a particular order. Without controlling that ordering, a test can run thousands of times and still miss lost updates, attribute overwrites, sessions resurrected after logout, or expiration inconsistencies.

The reliable testing approach is specifying an **execution schedule**: which request reads first, which modifies data, which operation is paused, when writes are allowed, and which invariant the final state must satisfy. Use barriers, latches, test hooks, or a test repository wrapper to force requests through the exact sequence. Then assert against state reloaded from the repository, not merely objects in request memory.

## 1. Why Isn't Increasing Thread Count Enough?

Suppose a session holds `cartCount = 0`. Two requests A and B both read the session. Each increments the count by one and saves. The execution schedule might be:

1. A reads `cartCount = 0`.
2. B reads `cartCount = 0`.
3. A computes the new value `1`.
4. B also computes the new value `1`.
5. A saves `1`.
6. B saves `1`.

Both requests finish successfully, yet the final value is `1` instead of `2`. This is a *lost update*. Running the test with 100 threads does not guarantee two requests read the same snapshot before either finishes writing. The scheduler might happen to run A completely before B on every run.

A good test must force both A and B to read the stale value before allowing either to save. That reproduces the failure condition reliably rather than depending on OS scheduling luck.

## 2. Distinguishing Concurrent Load from Execution Schedules

These two concepts serve different purposes:

| Technique | Question Answered | Weakness If Used Alone |
|---|---|---|
| Increasing thread/request count | How much load can the system sustain? | Does not guarantee a specific race condition occurs |
| Repeating tests many times | Does a failure show up randomly? | Flaky results, hard to reproduce and diagnose |
| Schedule control via latch/barrier | Does a specific failure-inducing order trigger? | Requires knowing where to synchronize in the flow |
| Fault injection / delay hooks | How does the system react when an op is slow or fails? | Hooks must sit at the right boundary and run only in tests |
| Multi-instance testing | Is state consistent across nodes? | Requires a shared repository environment close to production |

Load tests remain useful for measuring throughput, latency, and resource limits. However, to prove a concurrency invariant, you must first control read–modify–write or delete–save ordering.

## 3. Synchronization Points to Observe in Spring Session

In Servlet applications, requests typically flow through `SessionRepositoryFilter`, read the session from `SessionRepository`, mutate `HttpSession`, and save changes per `SaveMode` and `FlushMode`. In WebFlux, the corresponding steps happen via `WebSession`, `ReactiveSessionRepository`, and the reactive chain.

High-value points for test hooks:

- After the repository loads the session, before the handler reads or modifies attributes.
- After reading an attribute, before computing the new value.
- After modifying attributes, before `save()` or flush.
- Before and after `deleteById()` or `invalidate()`.
- Before `changeSessionId()` completes and before the response sends the new cookie.
- Before the repository updates last-access time/expiry or cleanup deletes expired sessions.
- Before response commit, when session changes still need to be persisted.

There is no need to pollute production code with test hooks if you can use a repository decorator, test service, or business-layer latch. If hooks are needed inside the application, hide them behind a small abstraction and ensure that configuration is enabled only in tests.

## 4. A/B Schedule Causing a Lost Update on the Same Attribute

This is the most fundamental schedule to include in a session test suite:

```mermaid
sequenceDiagram
    participant A as Request A
    participant R as SessionRepository
    participant B as Request B
    A->>R: findById(sessionId)
    R-->>A: cartCount = 0
    B->>R: findById(sessionId)
    R-->>B: cartCount = 0
    Note over A,B: Barrier: both have read the stale snapshot
    A->>A: Compute cartCount = 1
    B->>B: Compute cartCount = 1
    A->>R: setAttribute + save(1)
    B->>R: setAttribute + save(1)
    R-->>A: Completed
    R-->>B: Completed
    Note over R: Final value may be 1, not 2
```

With `SaveMode.ON_SET_ATTRIBUTE`, both requests call `setAttribute("cartCount", ...)`, so the repository may write the same attribute in save order. The later write can overwrite the other request's value. `ON_SET_ATTRIBUTE` avoids rewriting unchanged attributes; it does not provide atomic addition and does not solve lost updates on the same attribute.

Example test helper using `CountDownLatch` to force both requests to read before saving:

```java
static <S extends Session> Callable<Void> incrementFromSnapshot(
        SessionRepository<S> repository,
        String sessionId,
        CountDownLatch bothRead,
        CountDownLatch allowSave) {

    return () -> {
        S session = repository.findById(sessionId);
        Integer current = session.getAttribute("cartCount");

        // Signal that this request has finished reading the snapshot.
        bothRead.countDown();

        // Wait for the test coordinator to let both requests proceed.
        if (!allowSave.await(5, TimeUnit.SECONDS)) {
            throw new TimeoutException("Did not receive signal allowing save");
        }

        session.setAttribute("cartCount", current + 1);
        repository.save(session);
        return null;
    };
}
```

Test coordination block:

```java
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch allowSave = new CountDownLatch(1);

Future<Void> a = pool.submit(incrementFromSnapshot(
        repository, sessionId, bothRead, allowSave));
Future<Void> b = pool.submit(incrementFromSnapshot(
        repository, sessionId, bothRead, allowSave));

assertTrue(bothRead.await(5, TimeUnit.SECONDS));
allowSave.countDown();

a.get(5, TimeUnit.SECONDS);
b.get(5, TimeUnit.SECONDS);

S finalSession = repository.findById(sessionId);
assertEquals(1, (Integer) finalSession.getAttribute("cartCount"));
```

This illustrates a test for a repository configured to return the same type `S`; in a real test, initialize the session with `cartCount = 0`, create a thread pool with two workers, and clean up the executor in `finally`. The test deliberately demonstrates the lost update of unsynchronized read–modify–write. If the application implements lost-update protection, replace the final assertion with the invariant promised by that mechanism—for instance, expecting `2` or expecting one request to receive a conflict and retry.

`CountDownLatch.await()` blocks two test worker threads, not the event loop or production request threads. Place timeouts on every barrier so tests fail clearly instead of hanging indefinitely.

## 5. Schedule Updating Two Different Attributes

Another schedule checks whether two requests updating two distinct attributes overwrite each other:

1. A and B both load the session containing `theme = light`, `locale = vi-VN`.
2. A changes only `theme = dark`.
3. B changes only `locale = en-US`.
4. Both save.
5. A third request reloads the session.

The business expectation may be that both changes coexist. However, actual behavior depends on `SaveMode`, how the repository tracks dirty attributes, and the implementation's update statements. With `ON_SET_ATTRIBUTE`, the repository typically only needs to write attributes that were set; with `ALWAYS`, the repository may write all attributes in the snapshot. When two stale snapshots save interleaved, an implementation may overwrite the other change if it writes the entire attribute map.

Do not deduce behavior from the `SaveMode` name alone. Run the same schedule test across each mode the application may deploy:

| SaveMode | What to Observe |
|---|---|
| `ON_SET_ATTRIBUTE` | A and B only write attributes they set; verify whether both independent updates survive |
| `ON_GET_ATTRIBUTE` | Read attributes may also be written; check whether stale snapshots overwrite newer values |
| `ALWAYS` | All attributes are saved; check whether a stale snapshot overwrites the other request's update |

This tests the behavior of your specific repository and version rather than asserting every implementation shares the same write semantics. If results differ between Redis and JDBC, record that as a difference to handle in design or configuration.

## 6. Schedule Where remove Competes with set

Two requests can operate on the same attribute in opposite directions:

- A reads `cart`, then updates `cart` with a new list.
- B reads the same snapshot and calls `removeAttribute("cart")`.

If A saves before B, the attribute may be removed. If B saves before A, the attribute may reappear. Both outcomes can be "last writer wins" depending on the repository and save policy. If business rules demand that logout, sensitive data deletion, or permission revocation never be undone by an old request writing back, a stronger invariant than ordinary save ordering is required.

Test schedules should force both orderings:

1. A sets, then B removes.
2. B removes, then A sets from its stale snapshot.

After each schedule, reload the session from the repository and assert state per policy. Never check only `getAttribute()` on A's or B's object, because those two objects may be independent snapshots.

## 7. Schedule Where invalidate Competes with an Old Request's save

A sensitive scenario occurs when Request A has loaded the session and holds the object in memory while Request B performs logout:

1. A calls `findById` and gets a valid `SecurityContext`.
2. A pauses before saving a change.
3. B calls `invalidate()` or `deleteById(sessionId)`.
4. The repository deletes the session.
5. A resumes and calls `save()` on its stale snapshot.
6. A new request reuses the old session ID.

The key invariant to verify is that a revoked session must never become a valid authenticated session again. How a stale save behaves after a delete depends on the repository, how the implementation distinguishes new vs. existing sessions, and how attributes are persisted. Never assume Redis and JDBC handle this race identically.

Tests must enforce the order `A: read → pause`, `B: invalidate → complete`, `A: save`, then reload using the old ID. If the repository can recreate keys or rows in a way that revives the session, address it in the design—for example, using a revocation generation/epoch, checking revocation status at sensitive save points, or adding suitable locking/synchronization. Do not rely solely on deleting cookies on the client, because A can still write from its already loaded object.

If the application requires logout to take effect immediately across all operations, define rules for in-flight requests as well. Invalidating the session typically stops new requests from restoring the session; it does not automatically yank the `SecurityContext` already loaded into memory by Request A.

## 8. Schedule Where Expiration Competes with a Renewal Request

Sessions time out based on inactivity. A request can update `lastAccessedTime` and extend the TTL right as cleanup or expiration processes the old session.

Schedule to test:

1. Create a session with a short timeout.
2. Advance time near the expiration threshold or use a test clock if supported by the implementation.
3. Request A starts reading the session and prepares to update an attribute.
4. Cleanup/expiration processes the session key or row.
5. A saves and updates last-access/expiry.
6. Request C uses the old session ID to inspect the outcome.

Invariants to establish:

- A session expired under policy must not be restored simply because the physical key still lingers during a grace period.
- Whether a valid request started before expiry is allowed to renew must match repository and application semantics.
- Cleanup must not mistakenly delete a freshly renewed session if the implementation promises to preserve it.
- Expiration events may arrive after the exact TTL boundary; tests should not demand event delivery at an exact millisecond.

With Redis, inspect expiration markers, session hashes, and sorted sets if the indexed repository uses them. With JDBC, inspect `EXPIRY_TIME`, cleanup queries, and transactions/locking. Do not use `Thread.sleep(1000)` as the primary synchronization mechanism; use controlled short timeouts, polling until a condition is observed, or a test clock if available.

## 9. Schedule Where changeSessionId Competes with Concurrent Requests

After login, Spring Security can rotate the session ID to mitigate session fixation. If two requests use the old ID during rotation, verify:

- Can a request that started before rotation complete normally?
- Does a new request after rotation restore the session using the new ID?
- Is the old ID rejected outside permitted policy?
- Do two cookies arriving in reverse order cause the browser to retain the old ID?
- Can a request using an old snapshot overwrite metadata or attributes of the rotated session?

To reproduce, have A execute login and rotate the ID, holding its response before the client updates its cookie; concurrently, have B send a request with the old cookie. Then flip response completion ordering to inspect the client's final cookie. Verify behavior against your session fixation protection policy and resolver implementation.

Do not merely assert that the new ID differs from the old ID. Verify the old ID cannot restore authenticated state per policy, the new ID retains all required attributes, and the final cookie held by the client is the valid ID.

## 10. Request Schedules Across Two Application Instances

Tests inside a single application context can miss configuration drift across nodes. For multi-instance systems, spin up at least two application instances sharing Redis or JDBC:

1. A and B connect to the same session store.
2. A login request hits A and creates the session.
3. A session read request hits B.
4. A and B concurrently modify the same session following a defined schedule.
5. Subsequent requests read via A and then B to confirm identical final state.
6. Logout hits A.
7. A request with the old cookie hits B and must be rejected or treated as anonymous.

If two nodes use different serializers, different namespaces, or incompatible principal class versions, failures can masquerade as race conditions. Therefore, multi-node tests should validate both configuration alignment and repository results.

In tests, launch two Spring application contexts on separate ports sharing the same Testcontainers Redis/database. Routing requests directly to each port makes it explicit which node handles each request. A randomized load balancer makes schedules hard to reproduce and failures hard to diagnose.

## 11. Controlling Schedules with Latches and Barriers

Suitable Java primitives for coordinating tests:

| Tool | Usage in Tests |
|---|---|
| `CountDownLatch` | Wait for N requests to reach a point, then release them together |
| `CyclicBarrier` | Force a group of workers to meet at a boundary before proceeding |
| `Phaser` | Coordinate multiple phases across read, write, and verify rounds |
| `Semaphore` | Bound how many workers enter a section |
| `CompletableFuture`/`Future` | Collect results and exceptions from parallel requests |
| Test repository decorator | Pause before/after `findById`, `save`, or `deleteById` |
| Fault injection | Slow down, time out, or fail an operation to test recovery |

Every wait must have a timeout. If a barrier is never released because an earlier request threw an error, the test should fail with a clear error instead of hanging the build. Shut down thread pools in `finally` and ensure tests do not leak workers into subsequent tests.

Never put `CountDownLatch.await()` in production controllers or on the Reactor event loop. For WebFlux, use `Sinks.One`, `Mono.delay`, `StepVerifier`, or a test scheduler to coordinate publishers without blocking the event loop. Latches in tests are appropriate only when blocking dedicated test worker threads.

## 12. Example Repository Decorator to Create Pause Points

When you do not want to add test hooks to services, wrap the repository with a decorator in tests. The idea is letting the test pause right after a specific read:

```java
final class PausingSessionRepository<S extends Session>
        implements SessionRepository<S> {

    private final SessionRepository<S> delegate;
    private final CountDownLatch afterFind;
    private final CountDownLatch continueFind;

    PausingSessionRepository(
            SessionRepository<S> delegate,
            CountDownLatch afterFind,
            CountDownLatch continueFind) {
        this.delegate = delegate;
        this.afterFind = afterFind;
        this.continueFind = continueFind;
    }

    @Override
    public S findById(String id) {
        S session = this.delegate.findById(id);
        this.afterFind.countDown();
        try {
            if (!this.continueFind.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Test schedule timed out");
            }
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Test worker interrupted", ex);
        }
        return session;
    }

    @Override
    public S createSession() {
        return this.delegate.createSession();
    }

    @Override
    public void save(S session) {
        this.delegate.save(session);
    }

    @Override
    public void deleteById(String id) {
        this.delegate.deleteById(id);
    }
}
```

This is a skeleton for a synchronous `SessionRepository`; in real tests, implement all interface methods required by your Spring Session version. For `ReactiveSessionRepository`, the decorator must preserve `Mono` return types and introduce pauses using reactive operators without blocking. Also scope pauses to the exact target session ID and invocation count so final verification lookups do not block unintentionally.

## 13. Testing Reactive Flows Without Blocking the Event Loop

With WebFlux, session operations return publishers. Do not convert them to blocking calls just to simplify test control. You can use `Sinks.One<Void>` as a signal:

```java
Sinks.One<Void> allowSave = Sinks.one();
Sinks.One<Void> bothLoaded = Sinks.one();
AtomicInteger loaded = new AtomicInteger();

Mono<Void> request = exchange.getSession()
        .flatMap(session -> {
            if (loaded.incrementAndGet() == 2) {
                bothLoaded.tryEmitEmpty();
            }

            return allowSave.asMono()
                    .then(Mono.defer(() -> {
                        session.getAttributes().put("state", "updated");
                        return session.save();
                    }));
        });
```

This illustrates the signaling mechanism; to run two independent requests, the test subscribes to two request publishers and coordinates via `StepVerifier` or the WebFlux test harness. Never call `.block()` on the event loop. When awaiting in the test thread, use `StepVerifier` with timeouts or run assertions on an appropriate scheduler/test client.

With `WebTestClient`, you can issue two parallel requests via two subscriptions, yet forcing both to read the same snapshot still requires a repository/service hook. Sending two concurrent requests alone does not guarantee both read the session before one saves.

## 14. Testing SaveMode and FlushMode Policies

`SaveMode` determines which attributes are written; `FlushMode` determines when changes are pushed down to the repository. Together they affect write counts and whether a stale snapshot overwrites data.

Schedules to include:

- A and B edit the same attribute; both call `setAttribute` and save.
- A and B edit two different attributes.
- A calls `removeAttribute`; B calls `setAttribute` on the same key.
- A reads a mutable attribute and mutates it internally; B updates another attribute.
- A saves under `FlushMode.IMMEDIATE`, B saves on request completion if the application supports differing profiles/configs in tests.

Run tests under the exact policy used in production. Whenever `SaveMode` or `FlushMode` changes, rerun relevant schedules because write scope and timing change. Never use `ALWAYS` as a race fix; writing all attributes can raise write load and give stale snapshots more chances to overwrite unrelated changes.

## 15. Define Invariants Before Writing Tests

Every test schedule needs a concrete expected outcome. Asserting only "no exceptions thrown" does not prove consistency.

Examples of invariants to define:

| Business Case | Invariant |
|---|---|
| Concurrent counter increments | Both increments are applied, or one request clearly receives a conflict for caller retry |
| Two independent preferences | Both updates survive if business rules require merging |
| Logout | An invalidated session cannot restore `SecurityContext` via new requests on any node |
| Removing sensitive attribute | A stale request must not write the attribute back once revocation takes effect |
| Expired session | An expired ID cannot access resources even if the physical key remains in a grace period |
| Session ID rotation | Old ID is invalid per policy; new ID preserves required attributes |
| Multi-instance | All instances observe the same final state from the shared repository |

Some business flows accept last-write-wins. When so, document clearly which order wins and test those exact semantics. Not every session update requires merging or strong transactions; requirements must stem from the business domain.

## 16. When Stronger Consistency Mechanisms Are Needed

Spring Session is a session state store, not a general-purpose transaction manager for all business updates. When two requests modify a value requiring strict accuracy, you may need:

- **Optimistic locking:** store a version and accept updates only if the version has not changed; conflicting requests reload and retry or return a conflict.
- **Pessimistic locking:** lock rows or resources during read–modify–write if the database and lock duration are suitable.
- **Atomic operations:** use conditional increments/updates at the datastore if supported by the repository/domain.
- **Single-writer/queue:** serialize updates per session or aggregate key.
- **Dedicated business storage:** move carts, balances, inventory, or transaction state into a business database with proper transactions and constraints.

Never add distributed locks merely to paper over an unclear update design. Locks also require timeouts, fencing/tokens, dead-node handling, and retry policies. For critical data, database transactions and optimistic versions are usually easier to verify than synchronizing the entire session.

## 17. Never Use sleep to Control Races

This test pattern is unreliable:

```java
Thread.sleep(100);
```

Sleep merely waits an arbitrary duration; it never proves the other request has read the session or reached the checkpoint. On a slow machine, the request might not have started yet; on a fast machine, it might already have blown past the checkpoint.

Replace sleeps with meaningful signals:

- `bothRead.await(...)`: both requests have finished reading the snapshot.
- `saveStarted.await(...)`: request reached right before the save call.
- `deleteCompleted.await(...)`: invalidation finished.
- `responseCommitted` or a test exchange hook: response has committed.

When testing expiration times, use a test clock or bounded polling for an observable condition. Never assume `sleep(timeout)` means Redis cleanup or scheduled jobs finish right afterward.

## 18. Minimum Schedule Suite for Spring Session

A focused regression test suite can cover:

| ID | Execution Schedule | Bug to Catch |
|---|---|---|
| C1 | Two requests read the same attribute and both write | Lost update |
| C2 | Two requests write two different attributes from stale snapshots | Unintended overwrite due to save policy |
| C3 | One request sets, another removes the same attribute | Final state depends on write order |
| C4 | A reads, B invalidates, A saves stale snapshot | Does session resurrect after logout? |
| C5 | Request touches session concurrently with cleanup/expiry | Are renewal and expiration consistent? |
| C6 | One request rotates session ID while another still uses old ID | Do old ID/new cookie follow policy? |
| C7 | Two nodes update the same session concurrently | Does shared repository show one consistent final state? |
| C8 | Save is slow or fails before response commit | Does response report success when session wasn't saved? |
| C9 | Request mutates mutable attribute without re-setting | Does dirty tracking miss the change? |
| C10 | Two requests log out/revoke concurrently | Is repeated deletion safe and idempotent? |

Each test should record the coordinated schedule, repository configuration, `SaveMode`/`FlushMode`, Spring Session version, and database/Redis version. On failure, test logs should print event milestones and request IDs rather than raw session IDs.

## 19. Separate Unit Tests, Repository Integration Tests, and Multi-Node Tests

You do not need to run every schedule end-to-end if you layer tests cleanly:

1. **Unit tests:** test merge logic, version checks, or service updates using latches/barriers.
2. **Repository integration tests:** test real Redis/JDBC behavior when two snapshots save concurrently, invalidate races save, and expiry cleanup runs.
3. **Web integration tests:** verify filters, cookies, response commits, and session IDs through real requests.
4. **Multi-node tests:** verify two application contexts sharing the same store, serializer, and configuration.
5. **Load/stress tests:** measure throughput, latency, and error probabilities under load once concrete schedules are covered by regression tests.

Use Testcontainers or a production-like test environment for Redis/databases. H2 can help for simple JDBC logic tests, but it cannot substitute for the production database when testing locking, transaction isolation, BLOB types, and cleanup queries.

## 20. Diagnosing Failed Concurrency Tests

When a schedule test fails, record milestones in chronological order:

- Start and end of Request A/B.
- Masked or hashed session ID used in the test.
- `findById` result and attribute values right after reading.
- `setAttribute`, `removeAttribute`, `invalidate`, and `changeSessionId` calls.
- Start and completion timestamps of repository `save`/`delete`.
- `SaveMode`, `FlushMode`, repository type, and handling instance.
- Final value reloaded from the repository.

Do not log only in-memory object state prior to saving. Reload via a fresh operation or fresh request to confirm what was actually persisted. With Redis, inspect keys and TTLs in the test environment; with JDBC, inspect session/attribute rows and transactions. Avoid full keyspace scans or table scans in production when investigating races.

Common failure categories:

| Symptom | Possible Cause |
|---|---|
| Test fails only after many runs | Schedule isn't controlled; depends on thread scheduler |
| Both requests succeed yet only one change survives | Lost update or last-write-wins |
| Other attributes also revert to old values | Save policy wrote a broader snapshot than expected |
| Session reappears after invalidate | Stale save ran after delete and repository allowed recreation |
| Fails only on Redis or only on JDBC | Differences in implementation, transactions, or serialization |
| Fails only across two nodes | Mismatched namespace, serializer, repository, or configuration |
| Test hangs | Barrier wasn't released, missing timeout, or leaked workers |

## 21. Workflow for Writing a Schedule Test

1. Pick one business invariant, e.g., "two increments must not be lost" or "logout must not resurrect a session."
2. Identify operations to interleave: read, set, save, delete, expire, or change ID.
3. Place hooks before/after the operations to pause.
4. Use latches/barriers to hold requests at exact checkpoints before releasing.
5. Run both opposing orderings whenever write order can change the outcome.
6. Wait for all publishers/futures to finish with finite timeouts.
7. Reload the session using a fresh repository call or fresh request.
8. Assert the invariant, not merely the absence of exceptions.
9. Repeat across production repository, `SaveMode`/`FlushMode`, and topology.
10. Keep the schedule as a regression test so the bug never returns.

Concurrency testing for Spring Session is effective when it proves a specific execution schedule leads to a right or wrong outcome. Thread counts only generate load; barriers, latches, and hooks reproduce the exact failure-inducing order. Test same-attribute updates, different-attribute updates, remove/set, invalidate/save, expiry/touch, ID rotation, and cross-instance requests. When repository semantics cannot enforce an invariant, move critical updates to synchronization or a business store with explicit transactions.
