# Contract Test Suite for Sessions, Expiration, Concurrency, and Store Failures

When implementing a custom Spring Session repository or swapping storage backends, a single test checking that a session saves is not enough. The repository must preserve the session lifecycle, inactivity timeouts, attribute updates, session deletion, concurrent request behavior, and error reporting when Redis/JDBC or serializers fail.

A contract test suite describes the behaviors every application implementation must satisfy. The same test suite can run against a mock repository, real Redis in Testcontainers, and a real JDBC database. That way, swapping backends or optimizing storage does not silently break behaviors that the application and Spring Security depend on.

## 1. Defining the Contract to Test

Spring Session provides these primary abstractions:

- `Session`: data and metadata of a session, including ID, creation time, last accessed time, maximum inactive interval, and attributes.
- `SessionRepository<S extends Session>`: creates, finds, saves, and deletes sessions.
- `FindByIndexNameSessionRepository`: extends session lookup by index, typically principal name.
- Implementations such as Redis or JDBC repositories: implement the contract on a concrete data store.

Basic `SessionRepository` operations:

| API | Role | What to Verify |
| --- | --- | --- |
| createSession() | Creates a new session object | Valid ID, initial metadata, and default timeout |
| save(session) | Saves new or updates existing session | Data is readable back and stored per policy |
| findById(id) | Finds session by ID | Returns session if valid; returns null if missing per repository contract |
| deleteById(id) | Deletes session by ID | Session is no longer found after operation completes |

The application contract should also specify:

- Are expired sessions treated as nonexistent immediately on read or only physically cleaned up later?
- Is deleting a nonexistent ID idempotent or does it raise an error?
- When two copies of a session are saved concurrently, what is the overwrite or conflict detection rule?
- When the backend is unreachable, which exception does the repository throw and how does the web layer respond?
- Which attribute types does the serializer support?
- Are principal index lookups, expiration events, or other additional capabilities required?

Not every operational detail is mandated identically across all implementations. Separate the shared `SessionRepository` contract from extra guarantees committed to by your project's custom repository.

## 2. Designing a Reusable Contract Test Suite

One approach is writing an abstract test suite. Each implementation supplies a repository factory and post-test cleanup mechanism; shared lifecycle tests are inherited.

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.session.MapSession;
import org.springframework.session.SessionRepository;

abstract class SessionRepositoryContractTest {

    protected SessionRepository<MapSession> repository;

    protected abstract SessionRepository<MapSession> createRepository();

    protected abstract void clearRepositoryData();

    @BeforeEach
    void setUpRepository() {
        repository = createRepository();
    }

    @AfterEach
    void cleanUpRepository() {
        clearRepositoryData();
    }

    @Test
    void savesAndFindsSessionById() {
        MapSession session = repository.createSession();
        session.setAttribute("cart-reference", "cart-42");
        String sessionId = session.getId();

        repository.save(session);

        MapSession loaded = repository.findById(sessionId);
        org.assertj.core.api.Assertions.assertThat(loaded).isNotNull();
        org.assertj.core.api.Assertions.assertThat(loaded.getId())
            .isEqualTo(sessionId);
        org.assertj.core.api.Assertions.assertThat(
            loaded.getAttribute("cart-reference"))
            .isEqualTo("cart-42");
    }
}
~~~

Concrete test subclasses for Redis or JDBC simply initialize the repository using an isolated test namespace/schema. Never share a namespace with a running application or other tests, as leftover data can make tests flaky.

If the repository needs a `DataSource`, `RedisConnectionFactory`, or serializer, the factory must use the same configuration production uses in critical respects. Do not test with a simple serializer and then deploy production with a different serializer lacking matching tests.

## 3. Testing Session Creation, Saving, and Reloading

The first test verifies the repository can create a session, store attributes, and restore data accurately. The example in the contract suite above exercises the create, save, and find cycle.

This example uses `MapSession`; actual generic types may differ if the custom repository uses its own session implementation. If `createSession()` returns another concrete type, adjust the factory and test types accordingly.

Beyond reading back a simple string, test the attribute types the application actually stores—for example, versioned DTOs, small collections, or `SecurityContext` if the repository is responsible for saving it. Do not put large ORM entities, request objects, or unstable object graphs into sessions merely to make tests look thorough.

Basic assertions:

- The ID after saving remains queryable.
- Attributes retain exact names and values.
- Data types deserialize properly.
- Other sessions are not overwritten.
- A random ID never saved returns not-found.

## 4. Testing Updating and Removing Attributes

A repository does not only save a session the first time. It must also persist changes on subsequent requests:

~~~java
@Test
void updatesAndRemovesAttributes() {
    MapSession session = repository.createSession();
    session.setAttribute("step", "shipping");
    session.setAttribute("temporary-note", "draft");
    repository.save(session);

    MapSession loaded = repository.findById(session.getId());
    loaded.setAttribute("step", "payment");
    loaded.removeAttribute("temporary-note");
    repository.save(loaded);

    MapSession reloaded = repository.findById(session.getId());
    assertThat(reloaded).isNotNull();
    assertThat(reloaded.getAttribute("step")).isEqualTo("payment");
    assertThat(reloaded.getAttribute("temporary-note")).isNull();
}
~~~

Real tests should verify that a removed attribute does not reappear after the repository saves and reloads.

If the implementation has a `SaveMode` that only writes modified attributes, tests should include:

- Adding a new attribute.
- Replacing an existing attribute value.
- Removing an attribute.
- Reading a session without making any changes.
- Updating an attribute inside a mutable object and saving in the way the application commits to.

Do not assume mutations inside every mutable object are detected automatically. Some save modes may require calling `setAttribute()` again for the repository to recognize an attribute needs updating.

## 5. Testing Metadata and Timeouts

Sessions carry critical metadata beyond attributes:

- `creationTime`: creation timestamp.
- `lastAccessedTime`: most recent access timestamp.
- `maxInactiveInterval`: maximum inactivity duration.

Tests must verify these fields survive the save/find round trip:

~~~java
import java.time.Duration;
import java.time.Instant;

@Test
void persistsSessionMetadata() {
    MapSession session = repository.createSession();
    Instant accessedAt = Instant.now();
    Duration timeout = Duration.ofMinutes(12);

    session.setLastAccessedTime(accessedAt);
    session.setMaxInactiveInterval(timeout);
    repository.save(session);

    MapSession loaded = repository.findById(session.getId());
    assertThat(loaded).isNotNull();
    assertThat(loaded.getCreationTime()).isEqualTo(session.getCreationTime());
    assertThat(loaded.getLastAccessedTime()).isEqualTo(accessedAt);
    assertThat(loaded.getMaxInactiveInterval()).isEqualTo(timeout);
}
~~~

Timeout units and return types depend on the Spring Session version; modern APIs use `Duration`. For older versions, use the signatures provided by your project's dependency. The test's goal is verifying the repository preserves the timeout value accurately, not forcing every version onto identical syntax.

Do not check the timeout value only on the freshly created object. Read it back from the repository after saving to prove metadata was durably persisted.

## 6. Testing Expiration Without Depending on Exact Timing

A session expires once the idle timeout has elapsed per repository semantics. A test can set a short timeout and wait until `findById()` no longer returns the session:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;

@Test
void expiredSessionIsNoLongerReturned() {
    MapSession session = repository.createSession();
    session.setAttribute("owner", "user-17");
    session.setMaxInactiveInterval(Duration.ofMillis(150));
    String id = session.getId();
    repository.save(session);

    await()
        .pollInterval(Duration.ofMillis(25))
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
            assertThat(repository.findById(id)).isNull()
        );
}
~~~

Test timeouts should be short enough to run fast without sitting too close to scheduler jitter, Redis expiration notifications, or database cleanup latency. Use a clear wait ceiling so tests never hang indefinitely.

Distinguish logical expiration from physical cleanup:

- The repository must not return an expired session as valid if the application contract requires immediate expiration on read.
- Redis may delete keys via TTL and may clean up auxiliary keys via its own mechanism.
- JDBC may mark/check expiration before a cleanup task physically deletes records.
- Expiration events may fire asynchronously or depend on configuration.

Therefore, tests should verify how the API views the session after expiration. If you need to verify Redis keys or JDBC rows were physically deleted, write dedicated backend-specific tests rather than mixing them into the shared contract.

## 7. Testing lastAccessedTime Updates

With Spring Session, `lastAccessedTime` is typically updated when a request using the session passes through the filter. Repository contract tests can verify persisting an explicitly updated timestamp:

~~~java
import java.time.Instant;

@Test
void savesUpdatedLastAccessedTime() {
    MapSession session = repository.createSession();
    repository.save(session);

    MapSession loaded = repository.findById(session.getId());
    Instant later = loaded.getLastAccessedTime().plusSeconds(30);
    loaded.setLastAccessedTime(later);
    repository.save(loaded);

    MapSession reloaded = repository.findById(session.getId());
    assertThat(reloaded.getLastAccessedTime()).isEqualTo(later);
}
~~~

This tests that the repository saves metadata. A separate integration test should send HTTP requests through `SessionRepositoryFilter` to confirm real accesses refresh last accessed time per configuration. Calling `findById()` directly in tests does not necessarily simulate the full request lifecycle.

## 8. Testing Delete and Idempotent Behavior

After deleting a session, subsequent reads must no longer find it:

~~~java
@Test
void deletedSessionCannotBeFound() {
    MapSession session = repository.createSession();
    String id = session.getId();
    repository.save(session);

    repository.deleteById(id);

    assertThat(repository.findById(id)).isNull();
}
~~~

Explicitly define behavior when deleting a nonexistent ID. Many implementations treat delete as idempotent and do nothing when no record exists, but if a custom repository adopts a different policy, document and test it according to that policy.

Additional checks:

- Deleting one session does not affect other sessions.
- Deleting twice does not break the repository when the contract requires idempotency.
- Deleting an expired session does not recreate it.
- Logout deletes the backend session and the resolver handles the cookie/header.
- Deleting a session from Node A prevents Node B from loading it on the next request.

## 9. Testing Multiple Independent Sessions

A common custom repository bug is colliding keys, overwriting records, or sharing mutable state between two sessions. Create two sessions with distinct attributes and verify they remain independent:

~~~java
@Test
void keepsDifferentSessionsIsolated() {
    MapSession first = repository.createSession();
    MapSession second = repository.createSession();
    first.setAttribute("owner", "user-A");
    second.setAttribute("owner", "user-B");

    repository.save(first);
    repository.save(second);

    assertThat(repository.findById(first.getId())
        .getAttribute("owner")).isEqualTo("user-A");
    assertThat(repository.findById(second.getId())
        .getAttribute("owner")).isEqualTo("user-B");
}
~~~

Verify the two IDs differ and updating one session does not alter the other. For multi-tenant or multi-application repositories, extend tests to confirm namespaces/schemas and principal indexes never bleed data across scopes.

## 10. Testing Concurrency Across Different Sessions

Many requests often operate on different sessions simultaneously. The repository must handle concurrency without letting Session A's data overwrite Session B.

A basic concurrency test can:

1. Create a set of sessions with distinct IDs.
2. Use an `ExecutorService` to run save/find/delete operations in parallel.
3. Use a latch or barrier so threads start nearly simultaneously.
4. Verify each ID reads back only its own data.
5. Confirm no serialization exceptions or structural data corruption occur.

Sketch example:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(8);
CountDownLatch start = new CountDownLatch(1);

List<Future<?>> tasks = sessions.stream()
    .map(session -> pool.submit(() -> {
        start.await();
        repository.save(session);
        return null;
    }))
    .toList();

start.countDown();
for (Future<?> task : tasks) {
    task.get(5, TimeUnit.SECONDS);
}
pool.shutdown();
~~~

This is an illustrative skeleton; create session fixtures and shut down the executor in a `finally` block. Never share a single mutable `Session` object across multiple threads unless the implementation and API provide explicit thread-safety guarantees. Each worker should operate on its own session copy loaded from the repository.

## 11. Testing Concurrency on the Same Session

A harder scenario occurs when two requests load the same session, each modifies an attribute, and both save:

~~~text
Request A: findById(S) -> state version 1
Request B: findById(S) -> state version 1
Request A: setAttribute("cart", cart-A); save
Request B: setAttribute("locale", "en"); save
~~~

If the repository overwrites the entire record, B's save can wipe out A's cart update. If the repository writes per-attribute or uses versioning/optimistic locking, outcomes differ.

`SessionRepository` does not automatically define a universal business merge policy across all custom repositories. Therefore, select and document one of these policies:

- Last write wins: the final save replaces prior state; simple, though updates can be lost.
- Attribute-level merge: changes to independent attributes are merged; requires accurately tracking which attributes changed.
- Optimistic locking: each record carries a version; saving with a stale version is rejected and the caller reloads/handles the conflict.
- Serialization/locking: serialize operations per session ID; raises consistency at the cost of potential throughput reduction.

Do not write tests requiring every change from every request to survive if the repository has not committed to merging or locking. Tests must reflect the chosen policy and prove the implementation honors that policy.

## 12. Testing Save/Delete Races

An important security scenario is an active request running while a user logs out or an administrator revokes the session:

~~~text
Request A: findById(S)
Admin:     deleteById(S)
Request A: save(S)
~~~

If A's save runs after delete, the session could be recreated depending on how the repository handles it. Never assume `deleteById()` automatically prevents requests that already loaded the session from writing back data.

Define the expected outcome:

- If deletion requires strict revocation, a save from an old session copy must not resurrect the session.
- If the repository cannot guarantee this alone, use versions/revocation markers or check account status before letting requests finalize.
- If last-write-wins is accepted, recognize that logout is not an atomic revocation against in-flight requests.

Write latch-controlled race tests to force exact save/delete interleavings and verify behavior. Do not rely on randomized multi-run tests; they may never reproduce the exact failing interleaving.

## 13. Testing Backend Failures: Distinguishing Missing from Unreachable

A repository must distinguish two scenarios:

- Session ID does not exist or has expired: return not-found per contract, typically `null`.
- Redis/database unreachable or query timed out: throw a storage error so the application can handle it as an infrastructure failure.

Never convert connection errors into `null`. If Redis is down and `findById()` pretends sessions do not exist, the application may log users out en masse while masking the backend outage. Worse, creating new sessions or falling back unsafely can cause security defects.

Failure tests should cover:

- Backend unavailable during `findById()`.
- Backend unavailable during `save()`.
- Backend unavailable during `deleteById()`.
- Read or write timeouts.
- Exhausted JDBC connection pool.
- Redis authentication/TLS failures.
- Transaction rollbacks or deadlocks.
- Serialization/deserialization failures.

With the synchronous `SessionRepository` API, errors are usually thrown as runtime exceptions from the data access/client layer. Never catch all exceptions and return an empty session. If the application defines its own exception hierarchy, preserve the underlying cause for observability and classification.

## 14. Testing Serialization and Invalid Data

Redis/JDBC repositories typically must serialize session attributes. A serializer contract should specify:

- Supported data types.
- Data remains readable after application restarts.
- Data written by the previous version can be read by the new version during rolling deployments.
- Unsupported or incompatible attributes produce diagnosable errors.
- Serialization failures never leave half-written session records or corrupt indexes.

Tests should use small DTOs, explicit versions, and types the application genuinely needs. If the serializer only supports `Serializable`, tests should confirm stored classes satisfy that requirement. Do not use native Java serialization for untrusted data without evaluating deserialization risks.

A negative test can intentionally store an unsupported type. The expected result is that the error is caught, not silently reported as a successful save while data becomes unreadable. Also verify whether prior record state remains consistent after the error.

## 15. Testing Transactions and JDBC Consistency

For JDBC repositories, tests must cover:

- Saving the session and attributes inside a transaction per implementation mechanics.
- Rollback when part of a write fails.
- Preventing session metadata and attribute rows from diverging.
- Deleting a session cleans up related data per schema.
- Cleanup jobs never delete still-valid sessions.
- Indexes and queries perform at expected data scale.
- Connection pool timeouts surface as errors rather than pretending sessions do not exist.

If the repository uses Spring's transaction manager, verify transaction boundaries during requests behave as intended. Do not assume a controller's business transaction automatically spans every session filter operation; filter ordering and transaction boundaries can differ.

For Redis, transaction semantics and atomicity differ from JDBC. If a custom repository issues multiple commands to write a session, document intermediate observable states and how mid-flight command failures are handled.

## 16. Testing Expiration Events and Cleanup

If the repository emits `SessionExpiredEvent` or `SessionDeletedEvent`, test:

- Corresponding events fire in the right situations.
- Listeners receive needed data without exposing credentials.
- Listener handling is idempotent because events can be retried or duplicated in some architectures.
- Auxiliary cleanup never accidentally deletes another session.
- Listener failures do not corrupt interpretation of primary session state.

Expiration events may depend on Redis keyspace notifications, schedulers, JDBC cleanup jobs, or implementation-specific mechanisms. Do not assume every backend emits events at the exact same time or in the same way. The shared contract should verify the session is no longer valid; event tests should be backend-specific.

## 17. Testing Through SessionRepositoryFilter and HTTP

Repository contract tests verify the storage API. However, real applications also rely on filters, cookie/header resolvers, and Spring Security. Add an integration test layer sending HTTP requests:

1. Send a request that creates a session or logs in.
2. Extract the session ID cookie/header from the response.
3. Send a follow-up request carrying the same identifier.
4. Verify the controller reads the attribute/principal.
5. Send logout and confirm the repository no longer holds the session.
6. Resend the old cookie/header and confirm protected requests are rejected.
7. With multiple instances, send the next request to a different instance.

Use `MockMvc` or `WebTestClient` depending on Servlet/WebFlux, ensuring repository and filter wiring matches production. Tests calling the repository directly do not prove cookies are issued or cleared correctly.

## 18. Running the Same Contract Suite Across Multiple Backends

A test hierarchy can use an abstract base class and concrete subclasses:

~~~java
class JdbcSessionRepositoryContractTest
        extends SessionRepositoryContractTest {
    // createRepository() returns a JDBC repository using a dedicated test database.
    // clearRepositoryData() cleans only the test's tables/session namespace.
}

class RedisSessionRepositoryContractTest
        extends SessionRepositoryContractTest {
    // createRepository() returns a Redis repository using a dedicated test namespace.
    // clearRepositoryData() deletes only keys belonging to the test namespace.
}
~~~

Never let the contract suite wipe an entire Redis database or production tables. Each test run needs its own namespace/schema and bounded cleanup. When running in parallel on CI, each worker must have isolated data.

If backends have distinct semantics, keep the shared contract focused on mandatory invariants and add dedicated tests for:

- Redis TTL, keyspace notifications, failover, and serialization.
- JDBC schema, transactions, cleanup queries, indexes, and connection pools.
- Custom repository versioning, locking, or merge policies.

## 19. Minimum Test Matrix

| Category | Mandatory Test Cases |
| --- | --- |
| Lifecycle | Create, save, find, update, remove attribute, delete |
| Identity | Unique IDs, isolated sessions, lookup of nonexistent ID |
| Metadata | Creation time, last accessed time, max inactive interval |
| Expiration | Logical expiration, TTL/backend cleanup, timeout changes |
| Concurrency | Multiple sessions, multiple writers on same session, save/delete races |
| Storage errors | Connection failure, timeout, pool exhaustion, transaction/command failure |
| Serialization | Round-trip, compatibility, unsupported type, corrupt payload |
| Security | Logout, stale ID, principal/tenant isolation, no fail-open |
| Integration | Filter, cookie/header resolver, Spring Security, multiple instances |
| Operations | Restart, failover, cleanup, metrics, and log redaction |

## 20. Guidelines for Implementing a Contract Test Suite

- Use one shared contract suite across every repository implementation.
- Test create/save/find/delete and attribute round trips.
- Test metadata, idle timeouts, and expiration with bounded wait times.
- Separate logical expiration tests from physical key/row cleanup tests.
- Explicitly define concurrency policies; never assume `SessionRepository` provides merging or optimistic locking by default.
- Test save/delete races if logout must strictly revoke sessions.
- Distinguish missing sessions from backend unavailability.
- Never swallow Redis/JDBC errors or turn store failures into not-found results.
- Test serializers and transactions/atomicity per backend.
- Run tests against real Redis/JDBC in isolated environments.
- Add integration tests through the filter, resolver, and Spring Security.
- Use small, deterministic test fixtures free of production credentials.

A contract test suite helps a custom `SessionRepository` maintain identical behavior across backend changes and version upgrades. Lifecycle tests verify sessions are saved and restored properly; expiration tests verify timeouts; concurrency tests pin down update policies; failure tests ensure store outages are reported clearly. Combining a shared contract suite with backend-specific Redis/JDBC tests and HTTP filter integration tests lets the application change implementations while keeping session correctness under control in multi-instance operations.
