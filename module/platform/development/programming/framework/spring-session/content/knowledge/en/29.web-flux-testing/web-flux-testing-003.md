# StepVerifier for Session Creation, Reading, Saving, and Deletion

In Spring WebFlux, sessions are represented via `WebSession` and can be persisted with Spring Session through a `ReactiveSessionRepository` such as reactive Redis. Creation, lookup, save, and delete operations all return a Reactor `Mono`. Therefore, tests must verify emitted values, when publishers execute, post-save state, and behavior when the data store encounters errors.

`StepVerifier`, part of `reactor-test`, allows controlled subscription to a `Publisher`, asserting signals in order and confirming that the publisher completes or emits an error. For reactive Spring Session, `StepVerifier` is especially useful for verifying the repository's CRUD contract. It does not by itself prove that the HTTP handshake, cookies, or WebFlux filters work; those parts must be tested separately with `WebTestClient` and a real repository.

## 1. Distinguishing WebSession and HttpSession

Spring Session supports two different application models:

| Model | Session API | Repository |
|---|---|---|
| Servlet/MVC | `HttpSession` | `SessionRepository` |
| WebFlux/reactive | `WebSession` | `ReactiveSessionRepository` |

In WebFlux, requests are processed using the reactive model. The session API handlers typically use is `WebSession`. Do not bring `HttpSession` or `MockHttpSession` into a test to draw conclusions about a reactive session repository.

Spring Session can store reactive sessions in Redis. When using the WebFlux Redis configuration, `@EnableRedisWebSession` enables the corresponding reactive integration. An application can also use another reactive repository if the implementation fulfills the contract.

## 2. What Operations Does ReactiveSessionRepository Provide?

`ReactiveSessionRepository<S extends Session>` provides the core operations:

| Method | Return type | Meaning |
|---|---|---|
| `createSession()` | `Mono<S>` | Creates a new session object |
| `save(session)` | `Mono<Void>` | Saves the session and its changes |
| `findById(id)` | `Mono<S>` | Finds a session by ID; may complete empty |
| `deleteById(id)` | `Mono<Void>` | Deletes a session by ID |

`Mono<S>` emits at most one session. `Mono<Void>` represents an operation where only completion or error matters, emitting no data value.

An important point: `createSession()` creates a new session in the memory of the repository implementation; the application typically needs to call `save(session)` to persist it. Do not conclude a session exists in Redis/JDBC merely because `createSession()` emitted an object.

## 3. Adding reactor-test to the Project

With Gradle and Spring Boot dependency management:

```kotlin
dependencies {
    testImplementation("io.projectreactor:reactor-test")
}
```

With Maven:

```xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
```

Let Spring Boot dependency management or the BOM manage Reactor versions to avoid version mismatches between `reactor-core` and `reactor-test`. Tests typically combine this with JUnit Jupiter and AssertJ/JUnit assertions.

Main imports:

```java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;
```

## 4. How StepVerifier Observes a Publisher

A `StepVerifier` test typically has three parts:
1. Create the publisher to test.
2. Declare expected signals in order.
3. Call `verify()` or an equivalent method to start subscribing and wait for the result.

Simple publisher example:

```java
Mono<String> result = Mono.just("session-ready");

StepVerifier.create(result)
        .expectNext("session-ready")
        .verifyComplete();
```

`StepVerifier.create` does not execute the publisher until verification starts. `expectNext` checks the value, and `verifyComplete` requires the publisher to complete normally without emitting unexpected extra signals.

Do not call `block()` or `subscribe()` before `StepVerifier` to "grab the result" and then assert on it. Doing so can run the publisher twice or alter execution order, causing the test to stop checking the real reactive flow.

## 5. Testing Session Creation

The first test confirms that `createSession()` emits a session with an ID and appropriate initial state:

```java
@Test
void createsNewSession() {
    StepVerifier.create(repository.createSession())
            .assertNext(session -> {
                assertThat(session.getId()).isNotBlank();
                assertThat(session.getCreationTime()).isNotNull();
                assertThat(session.getMaxInactiveInterval())
                        .isNotNull();
            })
            .verifyComplete();
}
```

`assertNext` receives the session and runs synchronous assertions on that value. If an assertion throws, the test fails.

This test only checks creating the session object. To prove the repository persisted the session, you must call `save` and then `findById`.

## 6. Testing findById When the Session Does Not Exist

When a session is not found, the contract typically represents the result as `Mono.empty()`, completing without emitting a `Session`.

```java
@Test
void returnsEmptyWhenSessionDoesNotExist() {
    String unknownId = "missing-" + UUID.randomUUID();

    StepVerifier.create(repository.findById(unknownId))
            .verifyComplete();
}
```

`verifyComplete()` also confirms no value was emitted before completion. If the repository unexpectedly emits a session, the test fails.

Use a unique ID so the test does not depend on leftover data from a previous run. Do not use a fixed ID in a shared Redis instance if tests may run in parallel or repeatedly.

## 7. Testing Saving and Reading Back a Session

To verify `save`, create a session, add an attribute, save it, and then read it back by ID. Steps must be chained within the same reactive chain to guarantee ordering.

```java
private <S extends Session> Mono<Void> saveAndRead(
        ReactiveSessionRepository<S> repository) {

    return repository.createSession()
            .flatMap(session -> {
                String id = session.getId();
                session.setAttribute("probe", "saved-value");

                return repository.save(session)
                        .then(repository.findById(id))
                        .switchIfEmpty(Mono.error(
                                new AssertionError("Session was not found")))
                        .doOnNext(restored ->
                                assertThat(restored.getAttribute("probe"))
                                        .isEqualTo("saved-value"))
                        .then();
            });
}

@Test
void savesAndReadsSession() {
    StepVerifier.create(saveAndRead(repository))
            .verifyComplete();
}
```

`then` subscribes to the next publisher only after the preceding operation completes. Thus `findById` runs only after `save` completes.

`switchIfEmpty` turns a missing-session case into a clear test failure. If you omit this step, the chain could complete empty and pass even though the session was never saved.

## 8. Testing Updating a Saved Session

Save the session the first time, then modify an attribute and save it again. Read it back afterward to verify the new version:

```java
private <S extends Session> Mono<Void> updateAndVerify(
        ReactiveSessionRepository<S> repository) {

    return repository.createSession()
            .flatMap(session -> {
                String id = session.getId();
                session.setAttribute("state", "created");

                return repository.save(session)
                        .then(repository.findById(id))
                        .switchIfEmpty(Mono.error(
                                new AssertionError("Initial save missing")))
                        .flatMap(restored -> {
                            restored.setAttribute("state", "updated");
                            restored.setAttribute("revision", 2);

                            return repository.save(restored)
                                    .then(repository.findById(id))
                                    .switchIfEmpty(Mono.error(
                                            new AssertionError("Update missing")))
                                    .doOnNext(updated -> {
                                        assertThat(updated.getAttribute("state"))
                                                .isEqualTo("updated");
                                        assertThat(updated.getAttribute("revision"))
                                                .isEqualTo(2);
                                    })
                                    .then();
                        });
            });
}

@Test
void savesUpdatedSessionAttributes() {
    StepVerifier.create(updateAndVerify(repository))
            .verifyComplete();
}
```

Reading back after the second save lets the test verify the data written to the repository, rather than merely inspecting a mutable object still sitting on the heap. With real Redis/JDBC, this is part of integration testing.

## 9. Testing Session Deletion

Deleting a session must confirm two things:
- `deleteById` completes without error.
- Subsequent `findById` emits no session.

Example:

```java
private <S extends Session> Mono<Void> deleteAndVerify(
        ReactiveSessionRepository<S> repository) {

    return repository.createSession()
            .flatMap(session -> {
                String id = session.getId();
                session.setAttribute("probe", "to-delete");

                return repository.save(session)
                        .then(repository.deleteById(id))
                        .then(repository.findById(id))
                        .flatMap(remaining -> Mono.error(
                                new AssertionError(
                                        "Deleted session is still present")))
                        .then();
            }).then();
}

@Test
void deletesSession() {
    StepVerifier.create(deleteAndVerify(repository))
            .verifyComplete();
}
```

If `findById` returns `Mono.empty()`, the chain completes and the test passes. If the session still exists, `flatMap` produces an error and the test fails.

Do not only assert that `deleteById` completes. A completing publisher does not prove the data is gone if the test never reads it back.

## 10. Combining Full CRUD into One Lifecycle

A contract test can chain create, save, find, update, save again, find again, and delete within one publisher. This guarantees ordering and avoids calling `block()` between steps.

Logic flow:

```mermaid
flowchart TD
    A["createSession"] --> B["set initial attributes"]
    B --> C["save"]
    C --> D["findById"]
    D --> E{"Session found?"}
    E -->|No| X["Fail test"]
    E -->|Yes| F["assert saved values"]
    F --> G["update attributes"]
    G --> H["save again"]
    H --> I["findById"]
    I --> J["assert updated values"]
    J --> K["deleteById"]
    K --> L["findById"]
    L --> M{"Session absent?"}
    M -->|No| X
    M -->|Yes| N["Complete"]
```

Combined example:

```java
private <S extends Session> Mono<Void> crudLifecycle(
        ReactiveSessionRepository<S> repository) {

    return Mono.defer(() -> repository.createSession())
            .flatMap(session -> {
                String id = session.getId();
                session.setAttribute("status", "new");

                return repository.save(session)
                        .then(repository.findById(id))
                        .switchIfEmpty(Mono.error(
                                new AssertionError("Create/save not visible")))
                        .flatMap(saved -> {
                            assertThat(saved.getAttribute("status"))
                                    .isEqualTo("new");

                            saved.setAttribute("status", "updated");

                            return repository.save(saved)
                                    .then(repository.findById(id))
                                    .switchIfEmpty(Mono.error(
                                            new AssertionError("Update not visible")))
                                    .flatMap(updated -> {
                                        assertThat(updated.getAttribute("status"))
                                                .isEqualTo("updated");

                                        return repository.deleteById(id)
                                                .then(repository.findById(id))
                                                .flatMap(remaining -> Mono.error(
                                                        new AssertionError(
                                                                "Session still exists")))
                                                .then();
                                    });
                        });
            });
}

@Test
void supportsCompleteCrudLifecycle() {
    StepVerifier.create(crudLifecycle(repository))
            .verifyComplete();
}
```

`Mono.defer` creates a new session upon subscription. This is useful if the publisher may be re-subscribed in tests or shared helpers.

## 11. Why Chain Publishers Instead of Calling subscribe Manually?

Reactive publishers are typically lazy: creating a `Mono` does not mean the operation has run. Subscription triggers the execution pipeline.

Anti-pattern to avoid in tests:

```java
repository.createSession()
        .subscribe(session -> session.setAttribute("key", "value"));

StepVerifier.create(repository.findById(id))
        .verifyComplete();
```

This snippet has multiple issues:
- `subscribe` runs a detached pipeline.
- The test does not wait for creation/saving to finish.
- The `id` variable may not even be assigned yet.
- Errors in the subscribed pipeline may not be tied to the test's assertions.
- Execution order is not guaranteed.

Compose with `flatMap`, `then`, `map`, or `concatMap` according to the required semantics, and subscribe only once via `StepVerifier`.

## 12. Distinguishing Empty Completion from Emitting Null

Reactive Streams forbids `onNext(null)`. A publisher with no result represents it as `Mono.empty()`, not `Mono.just(null)`.

Commonly used assertions:
- `expectNext(value)`: requires the exact next value.
- `assertNext(consumer)`: runs assertions on the value.
- `expectNextMatches(predicate)`: checks a condition on the value.
- `expectComplete()`: requires normal completion.
- `expectError(...)`: requires an error signal.
- `verifyComplete()`: confirms completion with no unexpected extra signals.

For `findById`, tests for non-existent sessions should use `verifyComplete` without `expectNext`. For sessions that must exist after saving, use `assertNext` or `expectNextMatches` before `verifyComplete`.

## 13. Testing Errors from the Repository

If the datastore fails, the publisher may emit `onError`. `StepVerifier` allows verifying that errors propagate properly:

```java
@Test
void propagatesRepositoryFailure() {
    Mono<Session> failing = Mono.error(
            new IllegalStateException("session store unavailable"));

    StepVerifier.create(failing)
            .expectErrorMatches(error ->
                    error instanceof IllegalStateException
                    && error.getMessage().contains("unavailable"))
            .verify(Duration.ofSeconds(3));
}
```

The example above tests Reactor behavior when a publisher errors. To test a real repository, write an integration test that can control a datastore outage or mock the repository at the service boundary and confirm the service handles errors properly.

Do not couple too tightly to internal Redis/JDBC exception messages if they can vary by driver. Usually check the error type at the application abstraction level or verify the error is translated into an appropriate response.

## 14. Testing Signal Order and Count

`StepVerifier` can verify that a publisher emits the exact expected number of signals:

```java
StepVerifier.create(repository.createSession())
        .expectNextCount(1)
        .verifyComplete();
```

This approach suits cases where you only care that one session was emitted. If you need to inspect the ID, timestamps, or attributes, use `assertNext`.

For a `Flux` with multiple sessions, you can use:
- `expectNextCount(n)` to check the element count.
- `expectNextSequence(values)` to check a sequence.
- `recordWith` and `consumeRecordedWith` to collect and assert a set of values.
- `thenRequest(n)` to control demand.

`ReactiveSessionRepository` CRUD methods mostly return `Mono`, while multi-session queries or event streams may return `Flux` and require separate backpressure testing.

## 15. Testing Lazy Execution and Demand

`StepVerifier` lets you start with zero initial demand:

```java
StepVerifier.create(repository.createSession(), 0)
        .thenRequest(1)
        .assertNext(session ->
                assertThat(session.getId()).isNotBlank())
        .verifyComplete();
```

This verifies the publisher emits a value only after the subscriber requests it. With `Mono`, an operation normally emits at most one value, yet demand testing can still confirm the reactive contract.

Do not infer that a repository performs I/O only after demand if an implementation prepares resources before subscription. What to check is that the publisher obeys Reactive Streams and never emits `onNext` beyond demand.

## 16. Cancellation and Test Timeouts

A publisher can be canceled when a client disconnects or a request times out. `StepVerifier` supports:

```java
StepVerifier.create(repository.findById(sessionId))
        .thenCancel()
        .verify(Duration.ofSeconds(3));
```

Cancellation verifies the subscription is canceled; it does not mean the operation rolled back or the session was deleted. For write commands, if a client cancels after a command has already been dispatched to Redis/database, commit results can depend on timing and implementation.

For CRUD operations, set a timeout so tests do not hang forever:
```java
StepVerifier.create(repository.save(session))
        .expectComplete()
        .verify(Duration.ofSeconds(5));
```

If a test times out, inspect the connection pool, Redis/database availability, schedulers, and publisher chain. Do not increase timeouts excessively to mask hangs.

## 17. Testing WebSession at the WebFlux Layer

`ReactiveSessionRepository` tests the persistence abstraction. If you want to test how WebFlux creates a `WebSession` and binds it to an HTTP cookie, test at the WebFlux layer using `WebTestClient`.

A test-only endpoint can write and read an attribute:

```java
@RestController
class SessionProbeController {

    @PostMapping("/probe/session")
    Mono<String> write(WebSession session) {
        session.getAttributes().put("probe", "reactive-value");
        return Mono.just("written");
    }

    @GetMapping("/probe/session")
    Mono<String> read(WebSession session) {
        return Mono.justOrEmpty(
                (String) session.getAttributes().get("probe"));
    }
}
```

The test client must retain the cookie issued after `POST` and send it back on `GET`. `WebTestClient` verifies HTTP/WebFlux session integration; `StepVerifier` can be used separately for repository publishers or response body streams. Do not expose a production probe endpoint capable of writing arbitrary session data.

## 18. Configuring Reactive Redis for Integration Tests

With reactive Redis in Spring Session, applications typically enable `@EnableRedisWebSession` and provide a `ReactiveRedisConnectionFactory`. Testcontainers can launch a real Redis instance to test the repository.

Example test configuration skeleton:

```java
@Testcontainers
@SpringBootTest
class ReactiveRedisSessionRepositoryIT {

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

    @Autowired
    ReactiveSessionRepository<? extends Session> repository;
}
```

Property names may vary by Spring Boot version. Use the exact reactive Redis configuration for your project's version and confirm the injected bean is the expected reactive repository, not a map/in-memory repository.

When writing a generic helper accepting `ReactiveSessionRepository<S>`, you can pass a repository with a concrete session type without unsafe casts. Do not call `block()` to retrieve repository results in reactive tests.

## 19. Testing TTL and Expiration Time

Sessions have `maxInactiveInterval` and `lastAccessedTime`. When using Redis, the repository may rely on TTL and expiration notification/cleanup mechanisms. `StepVerifier` does not make Redis's clock run faster.

`StepVerifier.withVirtualTime` only controls the virtual scheduler used by a publisher. It does not advance time on a Redis server or database. Therefore, virtual time alone cannot prove a Redis key's TTL has expired.

For real TTLs:
1. Use a real Redis/JDBC repository.
2. Configure a short timeout in the test profile.
3. Create and save a session.
4. Poll the repository with a bounded deadline or wait for a controlled duration.
5. Confirm `findById` completes empty after the session expires.
6. Verify events/cleanup separately if the application depends on them.

Virtual time suits timeout logic implemented by the application itself on Reactor schedulers; it does not replace datastore expiration testing.

## 20. Testing Deletion and Idempotency

After `deleteById(id)` completes, the next read must not find the session. A test may invoke delete a second time if the repository contract and application expect repeated deletes to be safe.

Do not assume every delete operation has identical semantics across all datastores. Check the public contract of the repository implementation in use. If deleting a non-existent session is treated as a no-op, a test can verify the second delete completes; if the application needs different behavior, check it at the service layer.

Do not confuse delete idempotency with concurrent processing: one request may read a session before another request deletes it. If operations must not be allowed after logout, check session/revocation in the processing flow and test races separately.

## 21. Cleaning Up Test Data and Avoiding Test Interdependence

Shared session store tests need unique IDs and namespaces. Some principles:
- Use UUIDs or test-specific identifiers.
- Delete created sessions in `doFinally` or `usingWhen` when appropriate.
- Do not call `FLUSHDB` on a shared Redis instance.
- Do not share a fixed session ID across parallel tests.
- Do not depend on test execution order.
- Ensure cleanup still runs when assertions fail.
- If a test is canceled, have independent cleanup or short TTLs for fixtures.

Example cleanup in a reactive flow:

```java
Mono<Void> testFlow =
        repository.createSession()
                .flatMap(session -> {
                    String id = session.getId();
                    session.setAttribute("probe", "value");

                    return repository.save(session)
                            .then(repository.findById(id))
                            .then(repository.deleteById(id));
                });

StepVerifier.create(testFlow)
        .verifyComplete();
```

In complex tests, retain the ID for cleanup inside `doFinally` or use `usingWhen` to guarantee resource cleanup handles complete, error, and cancel signals. Avoid fire-and-forget cleanup via `subscribe()`.

## 22. Common Pitfalls When Using StepVerifier

| Symptom | Possible cause | How to check |
|---|---|---|
| Test passes but session is not in store | Called only `createSession`, never `save` | Save then read back by ID |
| Test hangs | Publisher never completes or datastore is unresponsive | Use `verify(Duration)` and check connections |
| Test reads object but no data remains after restart | Using in-memory repository or checking only the newly created object | Use real Redis/JDBC and a fresh instance |
| Test always sees old session | Using a fixed ID or missing cleanup | Use UUIDs and delete fixtures |
| `findById` emits empty right after save | Save not chained before read, wrong namespace, or store not ready | Chain with `then` and inspect the repository |
| TTL test uses virtual time but Redis key remains | Virtual scheduler does not control Redis clock | Test TTL against real datastore |
| Errors do not surface in test | Detached `subscribe()` outside `StepVerifier` | Chain publishers into the verified chain |
| Delete passes but session remains | Only asserted delete completion | Read back and require empty completion |

## 23. Test Tool Selection Matrix

| Goal | Suitable tool |
|---|---|
| Create/save/find/delete repository publishers | `StepVerifier` |
| Verify attributes after save | `StepVerifier` + `findById` |
| Verify empty/error/complete | `StepVerifier` |
| Verify demand/cancel | `StepVerifier` with request/cancel |
| Verify WebFlux `WebSession` and cookies | `WebTestClient` |
| Verify reactive Redis persistence | `StepVerifier` + Redis Testcontainers |
| Verify sessions across two instances | Two contexts/instances + shared Redis |
| Verify sessions across restart | External store + new instance startup |
| Verify Redis TTL | Real Redis + polling/deadline |
| Verify authorization | `WebTestClient` + Spring Security test support |

`StepVerifier` does not replace `WebTestClient`. One checks reactive signals at the abstraction level, while the other checks WebFlux requests/responses. Combining both tools helps pinpoint whether a bug sits in the repository, the filter/session adapter, or HTTP cookies.

## 24. Workflow for Writing Repository Contract Tests

A practical workflow:
1. Inject the right `ReactiveSessionRepository` implementation.
2. Build CRUD publishers in a single chain without calling `block`.
3. Use `StepVerifier` to confirm create emits a session.
4. Set attributes and call save.
5. Read back by ID and assert values.
6. Update the session, save again, and read again.
7. Delete the session and confirm `findById` completes empty.
8. Verify errors and timeouts.
9. Use Redis Testcontainers or the corresponding real repository.
10. Use `WebTestClient` to verify `WebSession`/cookies at the HTTP layer.
11. Use a fresh instance/process if cross-JVM persistence must be proven.
12. Clean up fixtures without deleting data belonging to other tests.

Shared contract tests across multiple repository implementations are recommended. The same assertion suite can run against reactive Redis and another repository to catch any implementation that fails expected behavior.

## 25. Pre-Conclusion Checklist for Reactive CRUD

- Tests use `reactor-test` matching the Reactor version.
- Publishers are subscribed to by `StepVerifier`.
- No `block()` or detached `subscribe()` calls appear in tests.
- `createSession` is distinguished from `save`.
- After saving, the session is read back via `findById`.
- Attribute values are asserted on the restored session.
- Updates are saved and read back.
- Deletion is confirmed by a subsequent `findById`.
- Empty and error cases are tested separately.
- Timeouts are set on `verify` to avoid hanging tests.
- TTL uses a real store, not just virtual time.
- Tests use unique IDs and safe cleanup.
- The repository is the real reactive implementation under test, not a fake map.
- `WebSession`/cookies are tested separately with `WebTestClient`.
- Independent instances or processes are used when proving persistence outside the JVM.

`StepVerifier` provides an ordered, controlled way to test Spring Session reactive CRUD publishers. A reliable test must create a session, save it, read it back from the repository, update it, save it again, delete it, and confirm no data remains. Use `StepVerifier` for the `ReactiveSessionRepository` contract, `WebTestClient` for WebFlux `WebSession` and cookies, and a real Redis/JDBC test store for persistence. Virtual time does not advance datastore TTLs; and `createSession` emitting an object does not mean the session has been saved.
