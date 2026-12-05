# Verifying Creation, Deletion, and Expiration Events According to Repository Capabilities

Spring Session provides lifecycle events so applications can react when a session is created, deleted, or expired. These events can be used for audit logging, closing WebSockets, revoking subscriptions, updating metrics, or cleaning up auxiliary data. However, not every `SessionRepository` provides the same set of events, the same emission timing, or the same distribution scope. A proper integration test must verify what the configured repository actually guarantees, rather than assuming every session operation emits identical events.

This lesson focuses on three event types:

- `SessionCreatedEvent`: notifies that a session was created per repository semantics.
- `SessionDeletedEvent`: notifies that a session was explicitly deleted.
- `SessionExpiredEvent`: notifies that the repository detected and processed an expired session.

`SessionDeletedEvent` and `SessionExpiredEvent` are forms of session destruction; a shared listener can handle `SessionDestroyedEvent` when all termination types should be handled uniformly. Testing needs to establish whether events are emitted on the current node or distributed to other nodes, under what conditions events can be delayed/duplicated/lost, and whether the repository supports expiration events or only guarantees expired sessions can no longer be read.

## 1. Events Are Not Identical Across All Repositories

Spring Session provides session and event abstractions, but support level depends on the implementation, configuration, and version. A custom repository can save, find, and delete sessions without publishing any lifecycle events. Another repository can publish events within the Spring `ApplicationContext`. A Redis-based implementation can use keyspace notifications to detect expiration. JDBC can clean up expired rows via batch SQL without hydrating individual sessions to emit one event per row.

Therefore, before writing assertions, determine the actual capabilities:

| Capability | Questions to answer |
| --- | --- |
| Created event | Does the event fire when `createSession()` is called, on the first `save()`, or at another time? |
| Deleted event | Does `deleteById` or invalidation emit an event after successful deletion? |
| Expired event | Does the repository detect expiration via native TTL, keyspace notifications, a cleanup task, or something else? |
| Local delivery | Does a listener in the `ApplicationContext` performing the operation receive the event? |
| Distributed delivery | Do other nodes receive the event? |
| Delivery guarantee | Is delivery best effort, potentially duplicated, retried, or durably persisted? |
| Timing | Does the event fire synchronously, asynchronously, or delayed until a cleanup cycle? |

Do not infer capabilities from the repository's name or the fact that it uses shared Redis/JDBC. Document the exact implementation and configuration in the test profile. If a repository does not guarantee a given event, tests must not force it to emit that event; test the session semantics the repository supports and record the event capability as unsupported.

## 2. Distinguishing Events from Session State

An event is a notification about a change or a detected change. It does not replace checking session state in the repository.

| What to verify | Primary evidence |
| --- | --- |
| Session was created and saved | `findById(id)` reads back the session |
| Session was deleted | `findById(id)` no longer returns the session after deletion |
| Session expired | Repository no longer returns the session after the deadline |
| Created event emitted | Listener receives `SessionCreatedEvent` bound to the right ID |
| Deleted event emitted | Listener receives `SessionDeletedEvent` bound to the right ID |
| Expired event emitted | Listener receives `SessionExpiredEvent` bound to the right ID |

A test that only checks an event reached a listener without reading back from the repository can miss cases where the event fires at the wrong time, before storage commits, or for the wrong session. Conversely, a test confirming a session was deleted does not prove an event was published.

Verify both sides: repository state and the event stream. Events must correlate with the right session ID, operation type, and timing per contract.

## 3. Spring Session Lifecycle Events

Spring Session defines common events in the `org.springframework.session.events` package:

| Event | Meaning |
| --- | --- |
| `SessionCreatedEvent` | Session created per repository semantics |
| `SessionDeletedEvent` | Session explicitly deleted |
| `SessionExpiredEvent` | Session expired and detected/processed by the repository |
| `SessionDestroyedEvent` | Parent event used for handling all session termination types generically |

`SessionDestroyedEvent` is usually the right type when a listener needs to close auxiliary resources after any kind of termination. If you need to distinguish logout/revocation from idle expiration, handle the subtypes or record dedicated business audits.

Do not assume `SessionDeletedEvent` always means the user clicked logout. A session can be deleted by an administrator, business code, cleanup, or an invalidation call. If you need the actor, reason, and request ID, log an audit entry where the deletion command is issued rather than inferring it from a lifecycle event.

## 4. Identifying Event Emission Timing

Event emission timing is part of the contract to test:

- For created events, a repository may emit when the session is first persisted, not necessarily when the object is constructed in memory.
- For deleted events, the event should reflect a deletion accepted under repository semantics. Never treat a failed delete request as a successful deletion.
- For expired events, the repository must detect that the session has expired. Setting a TTL today does not mean the expiration event fires at the moment the TTL is configured.
- With scheduled cleanup, events may be delayed until the next cleanup run.
- With Redis keyspace notifications, events depend on Redis emitting the notification and the listener receiving it.

Do not write tests requiring events to appear instantaneously if the implementation commits to asynchronous or periodic processing. Use bounded timeouts and set thresholds aligned with realistic SLAs/configurations.

## 5. Preparing Integration Tests with a Real Repository

Event tests must boot an application context containing the real repository and publisher. Example with Spring Boot:

```java
@SpringBootTest
class SessionLifecycleEventIntegrationTests {

    @Autowired
    ReactiveSessionRepository<? extends Session> repository;

    @Autowired
    SessionEventProbe eventProbe;
}
```

This is an illustrative skeleton; Servlet applications can use the synchronous `SessionRepository`, while WebFlux uses `ReactiveSessionRepository`. Pick the abstraction your module is testing. If the goal is verifying real Redis/JDBC, the test configuration must point to dedicated test storage rather than replacing the repository with a mock.

Before running tests, verify:

- The loaded repository bean is the intended implementation.
- Connections point to a Redis/database instance dedicated to tests.
- Namespaces or schemas are isolated.
- Event listeners are registered in the `ApplicationContext`.
- Keyspace notifications, cleanup schedulers, or message listeners are enabled if events depend on them.
- No test profile silently swaps the real repository for an in-memory implementation.

## 6. Collecting Events with a Listener in Tests

A probe can collect events by type and session ID. This works for both synchronous and asynchronous events if the test waits with a bounded timeout:

```java
record ObservedSessionEvent(String type, String sessionId) {
}

@TestConfiguration
static class EventProbeConfiguration {

    @Bean
    SessionEventProbe sessionEventProbe() {
        return new SessionEventProbe();
    }
}

class SessionEventProbe {

    private final Queue<ObservedSessionEvent> events =
            new ConcurrentLinkedQueue<>();

    @EventListener
    void onCreated(SessionCreatedEvent event) {
        events.add(new ObservedSessionEvent(
                "created", event.getSession().getId()));
    }

    @EventListener
    void onDestroyed(SessionDestroyedEvent event) {
        String type;
        if (event instanceof SessionExpiredEvent) {
            type = "expired";
        }
        else if (event instanceof SessionDeletedEvent) {
            type = "deleted";
        }
        else {
            type = "destroyed";
        }
        events.add(new ObservedSessionEvent(
                type, event.getSession().getId()));
    }

    boolean contains(String type, String sessionId) {
        return events.stream().anyMatch(event ->
                event.type().equals(type)
                        && event.sessionId().equals(sessionId));
    }

    void clear() {
        events.clear();
    }
}
```

This snippet uses Java `record` and Spring Session's event API. If the project targets an older Java version, replace the record with an immutable class. Match the event's `Session` accessor method to your library version.

The listener above registers only one handler for `SessionDestroyedEvent`, then classifies subtypes using `instanceof`. Do not register separate handlers for both the parent event and child events and accidentally double-count the same event.

You can use Spring Test's `@RecordApplicationEvents` if your version supports it. A custom probe is useful when awaiting async events, correlating session IDs, or observing events emitted after the test begins.

Do not log session IDs in CI output. The probe holds IDs in memory for assertions; logs should include only event types, synthetic correlation IDs, and event counts.

## 7. Awaiting Asynchronous Events with a Timeout

Some events fire on the same thread, while others arrive via a listener container, Redis Pub/Sub, or a broker. Never use a fixed `Thread.sleep` and assume the event has arrived.

With Awaitility:

```java
await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
                assertThat(eventProbe.contains("created", sessionId))
                        .isTrue());
```

The 5-second timeout is illustrative. Choose a duration suited to your CI environment and repository SLA. If the event does not arrive, the assertion should fail with the event type, test fixture identifier, and implementation under test, without printing secret session IDs.

For events delayed by a cleanup schedule, use a longer deadline or trigger the cleanup task via a supported test hook. Do not raise timeouts indefinitely to mask an unconfigured event listener.

## 8. Testing `SessionCreatedEvent`

Created event tests must demonstrate:

1. The repository creates and saves a new session per contract.
2. The session can be read back by ID.
3. The created event is received by the listener if the repository commits to supporting it.
4. The event carries the right session ID.
5. Events are not emitted redundantly beyond published guarantees.

Example with a reactive repository:

```java
Mono<String> createAndPersistSession() {
    return repository.createSession()
            .flatMap(session -> {
                session.setAttribute("test-marker", "created");
                return repository.save(session)
                        .thenReturn(session.getId());
            });
}

@Test
void publishesCreatedEventForPersistedSession() {
    eventProbe.clear();

    String sessionId = createAndPersistSession().block();

    StepVerifier.create(repository.findById(sessionId))
            .assertNext(session ->
                    assertThat(session.getAttribute("test-marker"))
                            .isEqualTo("created"))
            .verifyComplete();

    await().atMost(Duration.ofSeconds(5))
            .untilAsserted(() ->
                    assertThat(eventProbe.contains("created", sessionId))
                            .isTrue());
}
```

This example calls `block()` at the test boundary to obtain the ID for subsequent assertions. In pure reactive tests, you can keep the entire flow in `Mono` using `StepVerifier`; never put `block()` into a production reactive chain.

Points to verify per repository:

- Does the created event fire on `createSession()` or when the session is first saved?
- Do repeated `save()` calls emit additional created events?
- If `save()` fails, does the repository avoid emitting a created event as if persistence succeeded?
- If a session is created but never persisted, does the implementation treat that as a created event?

Do not assert a specific timing unless the repository guarantees it. Document the supported trigger in the test name and documentation.

## 9. Testing `SessionDeletedEvent`

Deleted events typically relate to explicit removal operations such as `deleteById`, invalidation, or logout. Tests should verify both post-delete state and the corresponding event:

```java
@Test
void publishesDeletedEventAfterSuccessfulDelete() {
    String sessionId = createAndPersistSession().block();
    eventProbe.clear();

    repository.deleteById(sessionId).block();

    StepVerifier.create(repository.findById(sessionId))
            .verifyComplete();

    await().atMost(Duration.ofSeconds(5))
            .untilAsserted(() ->
                    assertThat(eventProbe.contains("deleted", sessionId))
                            .isTrue());
}
```

This is a reactive repository template. For synchronous repositories, call `deleteById` directly and verify `findById` returns `null`.

Additional cases:

- A successful delete must prevent the session from being read again.
- A failed delete must not be reported as a successful deletion.
- Deleting a nonexistent ID may not emit an event; follow the specific contract.
- Repeated deletes must be safe. Whether each call emits an event or only the first state transition does is an implementation decision that should be documented.
- HTTP logout must be tested through filter/security integration when proving the actual logout path invokes the right repository.

Do not merely clear the client cookie and conclude the session was deleted from storage. Cookie expiration is browser-side behavior; `SessionDeletedEvent` and repository state are server-side evidence.

## 10. Testing `SessionExpiredEvent`

Expired events are usually harder to test because the repository must detect expiration. Tests need to distinguish:

- The session has logically expired.
- The key/row was physically deleted.
- The expiration event was emitted.

Example with a repository allowing a short idle interval:

```java
@Test
void publishesExpiredEventWhenRepositorySupportsExpirationEvents() {
    String sessionId = createSessionWithShortIdleTimeout(
            Duration.ofSeconds(1)).block();

    await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() ->
                    assertThat(repository.findById(sessionId).hasElement()
                            .block()).isFalse());

    await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() ->
                    assertThat(eventProbe.contains("expired", sessionId))
                            .isTrue());
}
```

This is pseudocode for the session creation and polling helpers. In actual implementations, you can use a reactive polling helper to wait for `Mono.hasElement()` to complete without creating stray subscriptions. The key point is never treating the event as the sole evidence of expiration.

Not every repository emits `SessionExpiredEvent`. If an implementation only guarantees `findById` does not return the session after the deadline and a cleanup job removes data, tests should verify those two capabilities instead of demanding an unsupported event.

## 11. Redis: Keyspace Notifications and Expiration Events

Some Spring Session Redis repositories, especially implementations with index and event support, rely on Redis keyspace notifications to detect expired or deleted keys. Therefore, expiration events depend on Redis configuration and the listener container.

Items to verify:

- Redis permits and enables the keyspace/keyevent notification group required by your Spring Session version.
- `RedisMessageListenerContainer` or the corresponding listener component has started.
- The application subscribes to the correct channel and database/namespace.
- Managed Redis does not block the required notification configuration.
- Notifications reach an instance running the listener.
- If the repository uses shadow/phantom keys to retain metadata for events, auxiliary key TTLs and cleanup are configured properly.

In some setups, a notification setting like `Egx` is used to enable keyevent notifications for generic/expired events. Do not copy this value blindly without checking the documentation for your deployed Spring Session and Redis versions; exact requirements depend on the implementation.

Redis expiration does not necessarily emit notifications at the exact instant TTL hits `0`. Redis may process expiration afterward, and the event listener may receive it even later. Tests must use polling with a timeout rather than expecting immediate delivery.

If notifications are disabled, sessions can still expire and become unreadable, while event listeners will not receive `SessionExpiredEvent`. That is the distinction between session semantics and event capabilities.

## 12. JDBC: Row Cleanup and Event Emission Capabilities

With JDBC, the repository can store expiration timestamps in the session table and use a cleanup task to delete expired rows. A batch SQL statement deleting many rows may not load every session into memory; therefore, the implementation does not necessarily have enough data to emit a `SessionExpiredEvent` per row.

When testing JDBC:

1. Create a session with a controllable expiration time.
2. Confirm the session is readable before the deadline.
3. Advance past the deadline or use a supporting test fixture/clock.
4. Confirm the repository rejects the expired session.
5. Run the cleanup task using the real mechanism.
6. Confirm expired rows are cleaned up.
7. Assert `SessionExpiredEvent` only if that specific repository guarantees publishing it.

If business requirements demand an event for every expired session while the current JDBC repository only runs batch deletes without publishing events, add a deliberate mechanism: query candidates before deletion, publish events post-commit, or write to an outbox in the same transaction. You cannot infer that an event was emitted solely because a row disappeared.

With custom JDBC repositories, inspect transaction boundaries. If an event is published before transaction commit and the transaction rolls back, consumers could process an expiration that never happened. If published after commit and the process crashes before publishing, the event can be lost. A transactional outbox is an option when durable delivery is required.

## 13. Local Events vs. Distributed Events

Spring's `ApplicationEventPublisher` dispatches events within the current `ApplicationContext`. This does not automatically broadcast events to other JVMs.

Example:

- Node A handles logout and deletes the session.
- A emits `SessionDeletedEvent` within A's context.
- A local listener on A receives the event.
- A listener on B does not automatically receive the event merely because B uses the same Redis or database.

Some repositories have mechanisms to send messages via Redis or a broker so other nodes receive events as well. Never assume that capability exists across every implementation.

If the application needs to close WebSockets or revoke resources residing on another node, test that specifically:

1. Start two application contexts, A and B.
2. Ensure both contexts use the same repository and event configuration.
3. Create the session through A.
4. Delete the session through B.
5. Verify the event reaches the right listener/node per published guarantees.
6. Test duplicates, retries, and node disconnects.

If only local events exist, the test must document that local scope. If distributed events are required, add a broker, outbox, or command routing; shared storage does not replace an event bus.

## 14. Events Can Be Delayed, Duplicated, or Lost

Event pipelines are subject to several failure modes:

- Redis keyspace notifications are disabled or the listener disconnects.
- A scheduled cleanup task runs periodically and emits events late.
- A process crashes after storage commit but before publishing.
- Broker retries cause consumers to receive duplicates.
- A node loses network connectivity while subscribed.
- Two workers process the same expiration candidate.

Tests should establish the actual guarantees:

| Guarantee | How to test |
| --- | --- |
| Best-effort local | Confirm local listeners receive events under normal conditions; no durable delivery promised |
| At-least-once | Simulate retries/duplicates and verify consumers are idempotent |
| Durable outbox | Crash/restart the publisher and confirm outbox records are resent |
| Distributed broadcast | Both nodes receive the event under the supported topology |
| No event support | Verify state/cleanup semantics; do not require lifecycle events |

Do not assert exactly-once semantics just because a single test run showed no duplicates. End-to-end exactly-once requires coordination across storage, broker, and consumer; typically consumers still need to be idempotent.

## 15. Verifying Events Target the Right Session

In parallel test runs, many sessions are created and deleted simultaneously. Checking only the total event count can allow an event from session A to make session B's test pass by accident.

Each test should:

- Generate its own unique session ID.
- Write a non-sensitive marker to identify the fixture when needed.
- Filter events by session ID.
- Avoid real principals or fixed session IDs.
- Clean up fixtures during teardown.
- Use a dedicated test namespace if the repository supports it.

If an event carries a session snapshot, read only the fields you need, such as the ID or marker. Do not assert the entire attribute map unless the repository commits to preserving full snapshots in events.

An event for one session must never cause a listener to delete resources belonging to another session. With an event broker, use appropriate event keys or partition keys so consumers route accurately.

## 16. Testing That Events Are Not Emitted When Operations Fail

In addition to the happy path, test failure paths:

- Saving a session fails: do not emit a created event as if persistence succeeded, if the contract specifies post-persistence events.
- Deleting fails: do not emit a deleted event indicating removal.
- Cleanup transaction rolls back: do not emit an expired event confirming a row was deleted.
- Listener/broker fails: separate publish failures from storage failures; do not roll back the session if storage already committed unless they share a transaction.

To inject failures, use storage-layer test doubles, a fault proxy, or a dedicated test database/Redis. Never shut down a shared Redis instance or inject faults into non-test environments.

If an event is published before commit by design, document the semantics clearly and test whether consumers can observe uncommitted state. For events representing completed state, publishing post-commit or using an outbox is usually easier to reason about.

## 17. Event Listeners Must Be Idempotent

Listeners can receive duplicate events or events arriving after the resource has already been cleaned up. For example, two notifications might report the same session expiring, or logout might remove a session before a WebSocket disconnect event arrives.

Listeners should:

- Tolerate the session/resource no longer existing.
- Handle the same event multiple times without causing business errors.
- Never delete resources belonging to another session.
- Use an idempotency key if events travel through a broker.
- Record cleanup errors for retry according to policy.
- Avoid holding long locks while calling external services.

Do not rely on an event listener as the sole place executing a critical side effect without retries or reconciliation. If a lost event can leak resources, add periodic cleanup or an outbox.

## 18. Do Not Confuse Lifecycle Events with Business Audits

Lifecycle events answer "the session was created/deleted/expired according to the repository." They do not necessarily answer:

- Who requested deleting the session?
- Why was the session revoked?
- Did the user log out themselves or did an admin revoke it?
- Which request triggered the change?
- Was the deletion tied to a password change, account lock, or fraud detection?

When auditing is required, write a dedicated business audit record at the corresponding use case, including actor, reason, timestamp, and correlation ID. Lifecycle events can trigger an audit consumer, but you should not try to infer actor/reason from an event carrying only the session.

Never put the entire `SecurityContext`, access tokens, refresh tokens, or sensitive session attributes into events. Emit only the minimal metadata consumers need.

## 19. Testing with Spring Test `ApplicationEvents`

Spring Test supports recording application events in supported versions:

```java
@SpringBootTest
@RecordApplicationEvents
class SessionEventTests {

    @Autowired
    ApplicationEvents applicationEvents;

    @Test
    void recordsCreatedEvent() {
        // Create and persist a session using the real repository.

        long count = applicationEvents
                .stream(SessionCreatedEvent.class)
                .count();

        assertThat(count).isGreaterThanOrEqualTo(1);
    }
}
```

This pattern applies when your Spring Test version supports `@RecordApplicationEvents`. Filter events by session ID or fixture marker so other tests sharing the context do not inflate the count. If events arrive asynchronously after the test method finishes, the recorder may not capture them as expected; in that case, use a listener probe with a timeout and explicit lifecycle synchronization.

For events distributed via a broker, `ApplicationEvents` only records events published inside the context watched by the recorder. It does not prove messages reached another node. Use broker/consumer integration tests for that scope.

## 20. Test Matrix by Repository

Do not apply the exact same set of assertions to every repository. Tailor tests to capabilities:

| Repository/configuration | Created | Deleted | Expired | Additional areas to test |
| --- | --- | --- | --- | --- |
| Custom in-memory repository | Per implementation | Per implementation | Only if an expiration detector exists | Clock and cleanup semantics |
| Redis repository with event support | Per implementation | Per implementation | May depend on keyspace notifications | Redis config, listener container, event delay |
| JDBC repository using batch cleanup | Per implementation | Per implementation | May not emit per-session events | Cleanup SQL, transactions, outbox if needed |
| Custom repository with outbox | Per outbox contract | Per outbox contract | Per expiration worker | Retries, duplicates, crash recovery |

This table is an analytical framework, not a claim that every implementation of a given type shares identical capabilities. Verify the actual API/version/configuration and document the results in the test suite.

## 21. Common Testing Pitfalls

- **Assuming every repository emits all three events:** a repository abstraction does not mean every implementation ships the same event publisher.
- **Checking only event counts:** an event may belong to a different session.
- **Ignoring repository state:** an event may have fired before commit or for the wrong operation.
- **Using fixed sleeps:** async events or scheduled cleanup can arrive later.
- **Confusing local events with distributed events:** listeners on another node do not automatically receive local application events.
- **Assuming Redis TTL fires events immediately:** expiration notifications can lag and depend on configuration.
- **Assuming JDBC batch deletes emit per-row events:** bulk delete statements do not automatically generate business events.
- **Asserting events when the repository does not support them:** tests end up reflecting false assumptions rather than the contract.
- **Skipping failure-path tests:** events may still fire despite a save/delete rollback.
- **Ignoring duplicates:** listeners may execute side effects multiple times.
- **Logging session IDs:** leaks sensitive identifiers in CI output.
- **Sharing session fixtures across parallel tests:** another test's events make assertions pass erroneously.

## 22. Pre-Merge Checklist

- [ ] Identified the actual repository implementation and version.
- [ ] Documented which created, deleted, and expired events the repository supports.
- [ ] Identified the trigger and emission timing for each event.
- [ ] Tests use dedicated real test storage when verifying Redis/JDBC.
- [ ] Event probes filter by the exact session ID.
- [ ] Created tests confirm the session persisted and can be read back.
- [ ] Deleted tests confirm the session is unreadable after deletion.
- [ ] Expired tests confirm the session is invalid after the deadline.
- [ ] Expired events are asserted only when the repository actually guarantees support.
- [ ] Redis keyspace notifications/listeners are configured if required by the implementation.
- [ ] JDBC cleanup and event publication are tested separately.
- [ ] Asynchronous events are awaited with a bounded timeout.
- [ ] Failure and rollback paths are tested to ensure false success events are not emitted.
- [ ] Duplicate/idempotency tests exist if delivery can repeat.
- [ ] Local vs. distributed events are distinguished and tested within guaranteed scope.
- [ ] Session IDs, cookies, tokens, and full session attributes are never logged.

## 23. Knowledge Self-Check

You have mastered this lesson if you can answer:

- Why can you not assume every `SessionRepository` emits `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`?
- Which cases does `SessionDestroyedEvent` consolidate?
- Why must event tests verify both repository state and the session ID inside the event?
- At what points in the create/save lifecycle might a created event fire?
- Why might Redis expiration notifications arrive late or not arrive at all?
- Why does JDBC batch cleanup not imply per-session expiration events?
- How does `ApplicationEventPublisher` differ from a distributed event bus?
- When is an outbox needed to guarantee events are not lost after commit?
- Why must event listeners be idempotent?
- How do you test a repository that does not support expiration events while still verifying sessions expire properly?

Testing lifecycle events must start from the repository's actual capabilities. Verify session state independently of events, correlate events by session ID, await asynchronous events with timeouts, and test created, deleted, and expired flows separately. Redis may require keyspace notifications; JDBC cleanup may delete rows without emitting per-session events; local application events do not automatically distribute to other nodes. Only advertise and test guarantees that the implementation, configuration, and infrastructure actually provide.
