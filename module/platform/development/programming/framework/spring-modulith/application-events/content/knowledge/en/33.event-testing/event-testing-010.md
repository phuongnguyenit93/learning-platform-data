# Testing Failures

Application events enable Spring Modulith modules to communicate through business events, yet processing flows can fail at many points: the event-publishing transaction rolls back, an after-commit listener throws an exception, a publication is resent, the database times out, or a consumer processes a message without committing its offset. Happy-path testing only proves the normal flow works; failure testing shows whether the system preserves data, recovers properly, and avoids duplicate side effects.

**Failure testing** must intentionally inject failures at exact system boundaries, verify post-failure state, and prove subsequent recovery does not corrupt business logic. The goal is to test observable behavior: transactions, publications, retries, inboxes, projections, offsets, and alerts.

## 1. Identify potential failure points

An event typically traverses multiple steps. Each step has its own failure mode and recovery mechanism:

~~~text
Business transaction
       |
       v
Publish application event
       |
       v
Commit transaction
       |
       v
Event Publication Registry
       |
       v
Listener / externalization
       |
       v
Database / Kafka / HTTP dependency
       |
       v
Consumer / projection
~~~

Failure categories to test:

| Failure point | Scenario | What to verify |
|---|---|---|
| Source transaction | Exception before commit | No business changes or events delivered as if committed |
| Listener | Exception during post-commit processing | Publication is not falsely marked complete |
| Persistence | Database timeout or deadlock | Transaction rolls back and can retry |
| External service | Timeout after request may have reached target | No duplicate side effects on retry |
| Message broker | Broker unavailable or send timeout | Publication remains recoverable |
| Consumer | Process stops before committing offset | Message can be redelivered and handled idempotently |
| Schema | Payload fails to deserialize | Event is quarantined or dead-lettered per policy |
| Ordering | Newer event version arrives before older version | Projection state does not regress |
| Runtime | Process restarts mid-flow | Durable state allows resumption |

Do not mock every dependency and conclude the event flow is reliable. Unit tests fit checking policies and logic branches; integration tests must verify real transactions, database constraints, publication states, and broker behavior.

## 2. Testing that events are processed only after commit

For after-commit listeners, events must not produce side effects if the source transaction rolls back. This is one of the most critical tests for business boundaries.

A scenario to verify:

1. Start a business transaction.
2. Publish an application event.
3. Explicitly roll back the transaction.
4. Verify the after-commit listener produces no side effects.
5. Execute a transaction that commits successfully.
6. Verify the listener executes after commit.

Illustrative test example with Spring Test:

~~~java
@SpringBootTest
class OrderEventTransactionTest {

    @Autowired
    private OrderService orderService;

    @Autowired
    private OrderProjectionRepository projectionRepository;

    @Test
    void rolledBackTransactionDoesNotUpdateProjection() {
        assertThrows(
            IllegalStateException.class,
            () -> orderService.placeOrderAndFail()
        );

        assertFalse(
            projectionRepository.existsByOrderId(TEST_ORDER_ID)
        );
    }
}
~~~

This example assumes placeOrderAndFail publishes an event and then throws an exception within the same transaction. Verify that the transaction genuinely rolls back and the listener is configured for after-commit semantics. If the test method itself carries a transaction, the test transaction can alter commit timing; actively control transactions in tests so you do not mistakenly inspect an unfinished transaction.

In addition to rollbacks, test the case where the transaction commits while the listener runs asynchronously. Do not assert immediately after the method call if the listener runs on another executor. Use Awaitility or an appropriate test synchronization mechanism to wait for the final condition with a bounded timeout.

## 3. Testing exceptions in listeners

A failing listener must behave according to policy. If an exception propagates out of a listener and the publication is tracked by the registry, the publication can remain incomplete for recovery. If the listener catches the exception and returns normally, the registry may treat that execution as succeeded.

Example of a listener that lets errors propagate so tracking notices them:

~~~java
@Component
class PaymentProjectionListener {

    private final PaymentProjection projection;

    PaymentProjectionListener(PaymentProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(PaymentCaptured event) {
        projection.apply(event);
    }
}
~~~

A unit test can mock the service to throw an error and verify the exception propagates:

~~~java
@Test
void listenerPropagatesFailure() {
    PaymentProjection projection = mock(PaymentProjection.class);
    PaymentProjectionListener listener =
        new PaymentProjectionListener(projection);

    PaymentCaptured event = samplePaymentCaptured();

    doThrow(new TransientDataAccessException("temporary") {})
        .when(projection)
        .apply(event);

    assertThrows(
        TransientDataAccessException.class,
        () -> listener.on(event)
    );
}
~~~

This is a unit test for listener behavior. It does not prove the Event Publication Registry persists incomplete state; an integration test running with an application context and a real persistent registry is required.

Also test error branches that are intentionally skipped. If policy allows skipping, verify that the skip decision is audited and the listener returns normally only after that recording succeeds.

## 4. Testing the Event Publication Registry

The Event Publication Registry tracks event publications to listeners. Failure tests must verify key states:

- A publication is created when an event is published in the right transaction flow.
- When a listener succeeds, the publication is marked completed.
- When a listener fails, the publication remains identifiable as incomplete.
- Resubmitting an incomplete publication can trigger the listener again.
- Completed publications are not reprocessed unintentionally.
- Publication state survives restarts when the registry uses durable persistence.

You can use the **IncompleteEventPublications** abstraction to query or trigger resubmission of older incomplete publications, depending on the API of the Spring Modulith version in use. Do not assume a successful resubmit call return means the listener has finished; asynchronous listeners may complete afterward.

An integration test should intentionally make the listener fail on the first attempt and succeed on the next. After the first attempt, assert the publication is incomplete. After resubmitting, wait for the listener to complete and then verify the publication status is marked completed.

The registry is not a full event store. Tests should verify the publication lifecycle without assuming the registry retains the entire history of completed events for full replay from the beginning.

## 5. Testing retries and backoff

Retry policies should be tested independently of wall-clock time. Use a controllable Clock or scheduler abstraction to test when retries become due.

Scenarios to cover:

| Scenario | Expected outcome |
|---|---|
| Transient failure on first attempt | Retry is scheduled |
| Before nextAttemptAt | Not resubmitted |
| Retry time reached | Publication is claimed and retried |
| Repeated failures | Delay increases per policy without exceeding max delay |
| Multiple workers running | A publication is claimed by only one worker at a time |
| Max attempts exhausted | Moved to quarantine/manual review and alert emitted |
| Permanent error | Not retried infinitely |
| Retry succeeds | Publication completes and retry state is closed |

Example policy test with a fixed clock:

~~~java
@Test
void retryIsNotDueBeforeScheduledTime() {
    Instant now = Instant.parse("2026-11-25T10:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);

    RetryState state = new RetryState(
        PUBLICATION_ID,
        1,
        now.plusSeconds(30)
    );

    assertFalse(state.isDue(clock.instant()));
}
~~~

This example assumes RetryState is an application-defined model. For backoff with jitter, inject a randomness source or separate the base calculation from randomization so tests produce deterministic results. Do not use long Thread.sleep calls in tests as they slow down the suite and cause flakiness.

## 6. Testing duplicates and idempotency

Messages can be redelivered after timeouts, restarts, or when a consumer finishes processing without committing its offset. Tests must prove the same event does not produce business effects twice.

An inbox table commonly uses a unique constraint by consumer and event ID:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Scenarios to test:

1. Send the event initially and verify the projection updates.
2. Resend the same event ID and verify no additional effect is created.
3. Send an event with a different ID for the same aggregate and verify the new event is processed.
4. Force the projection update to fail after the inbox insert and verify the transaction rolls back both.
5. Send the same event concurrently from two workers and verify only one transaction applies the effect.
6. Replay an old event after a time window and verify deduplication retention policies still protect the data.

Do not merely mock a repository to simulate an exists-check. Race conditions are reliably tested only against a real database or Testcontainers with corresponding unique constraints and transactions.

## 7. Testing out-of-order events and version gaps

If a projection depends on per-aggregate event ordering, construct version scenarios:

~~~text
Current projection version: 5

Receive version 7
Receive version 6
Receive version 7 again
Receive version 4
~~~

Verify:

- Version 7 is not applied as a delta while version 6 is still missing.
- Once version 6 is processed, the system can proceed to version 7.
- Redelivered version 7 produces no duplicate effects.
- Stale version 4 does not overwrite the current projection.
- Gaps are not retried infinitely without an alert or deadline.

With full snapshot events, policy may allow applying the latest version without every preceding delta. Tests must reflect actual snapshot/delta semantics; do not apply identical expectations to both types.

If using Kafka, send events with the same aggregate key and verify they are processed according to partition/ordering policies. Tests should also simulate rebalances or consumer restarts when flows depend on offsets.

## 8. Testing database and transaction errors

Database errors typically include deadlocks, lock timeouts, connection losses, constraint violations, and transaction rollbacks. Distinguish transient retryable errors from data errors that should not be retried.

Critical scenarios:

- Database disconnects before writing the projection.
- Deadlock occurs when multiple transactions update the same aggregate.
- Unique constraint catches a duplicate event.
- Projection update fails after inbox insert.
- Process stops before commit.
- Transaction commits successfully yet the application loses connection before receiving the result.

For errors after commit where the response is lost, application-side state can be ambiguous. On retry, idempotency must prevent duplicate side effects. Tests must verify the final state in the database rather than only checking which exception was thrown.

Do not simulate every error with a generic RuntimeException. Use specific exceptions or fault injection at the exact boundary to ensure policies classify them accurately.

## 9. Testing Kafka producer and consumer failures

With Kafka, test producer and consumer separately:

**Producer:**

- Broker unavailable during send.
- Send timeout or acknowledgement failure.
- Producer retries and idempotence per configuration.
- Broker persisted the record yet the application stopped before the registry recorded listener completion.
- Publication is resubmitted and the consumer receives a duplicate.

**Consumer:**

- Deserialization failure.
- Listener exception before database write.
- Listener exception after partial processing.
- Process stops after database commit but before offset commit.
- DLT send failure.
- Retry topics altering record ordering.

When a consumer sends a record to a dead-letter topic, commit the original offset only after the failed record has been durably stored per policy. If sending to the DLT fails, never acknowledge the original record as though processing succeeded.

Use a test Kafka broker or Testcontainers to verify headers, keys, partitions, offsets, and acknowledgements. A mocked KafkaTemplate cannot prove the broker actually persisted records.

## 10. Testing timeouts and uncertain outcomes

A timeout does not necessarily mean the external operation failed. The request may have reached the target service and executed while the response was lost on the return path.

For example, a producer calls a payment-creation API. The client times out, yet the payment service already recorded the transaction. Retrying with a new request could create a second payment.

Tests must simulate:

1. Target service receives the request and applies the side effect.
2. Response is delayed or dropped before reaching the client.
3. Producer/consumer observes a timeout.
4. Retry reuses the same idempotency key or queries transaction status.
5. Verify only one business transaction was created.

If there is no idempotency key or status-inquiry API, policy must route the event to reconciliation/manual review rather than blindly retrying or compensating immediately.

## 11. Testing process restarts and recovery

A reliable event system must recover after stopping at various points:

| Stop point | State to verify after restart |
|---|---|
| Before source transaction commits | No event is treated as successfully emitted |
| After commit, before listener | Publication can be recovered |
| Inside listener before projection transaction commits | Transaction rolls back and event can be retried |
| After projection commits, before publication completes | Redelivery creates no duplicate side effects |
| After claiming retry, before resubmitting | Lease expires so another worker can take over |
| After writing DLT, before committing Kafka offset | Redelivery creates no duplicate error records or side effects |

Integration tests can boot an application context, perform partial work, close the context, and restart against the same database/container. Use real persistence for the registry, inbox, and retry state. Do not simulate restarts merely by instantiating new objects in the same JVM if that fails to reproduce loss of process state.

## 12. Testing observability and failure auditing

When failures occur, the system must leave enough trail for investigation:

- Event ID and publication ID.
- Event type and listener ID.
- Aggregate ID/version if applicable.
- Current attempt and next attempt time.
- Error category and policy action.
- Trace ID, correlation ID, and causation ID.
- Kafka topic/partition/offset if applicable.
- Quarantine/DLT reference when errors are routed there.

Tests must verify that logs or telemetry contain required fields while excluding tokens, credentials, or sensitive payloads. Do not use event IDs or trace IDs as metric labels due to high cardinality; put them in logs or traces.

Metrics to track:

| Metric | Purpose |
|---|---|
| listener_failure_total | Detect frequently failing listeners |
| publication_incomplete | Track incomplete publications |
| publication_oldest_age | Detect stuck events |
| retry_attempt_total | Track retry frequency |
| retry_exhausted_total | Detect events exhausting their retry budget |
| quarantine_total | Track events needing intervention |
| duplicate_event_total | Track redeliveries |
| event_processing_duration | Track processing latency |

Tests should verify metrics increment properly on error, retry, and quarantine branches. For tracing, verify traces or logs preserve event ID/correlation ID across producer and consumer as designed.

## 13. Organizing failure tests by layer

An effective test strategy has multiple layers:

| Test layer | Tools/methods | Scope |
|---|---|---|
| Unit test | JUnit, Mockito, fake Clock | Error classification, backoff, retry policy, listener exceptions |
| Spring integration test | Application context, transaction manager, test event capture | After-commit, listener wiring, publication lifecycle |
| Database integration test | Real database or Testcontainers | Unique constraints, inbox atomicity, deadlocks, upserts |
| Broker integration test | Kafka Testcontainers or test broker | Producer acknowledgements, consumer offsets, DLT, redelivery |
| Recovery test | Restart context/process keeping persistence | Registry, retry state, leases, and replay |
| Contract test | Payload/schema fixtures | Deserialization, schema compatibility, and event metadata |

You do not need to run every test type for every small change. Choose layers matching the changed boundary, yet critical flows need at least one integration test proving persistence and recovery behavior.

Asynchronous tests should use Awaitility or polling with bounded timeouts. Avoid fixed sleeps because CI execution times can differ from development machines. Tests must clean up data and use isolated topics so they do not depend on execution order.

## 14. Avoiding flaky tests and false positives

Common testing mistakes:

- Asserting immediately after publishing even though the listener runs asynchronously.
- Using a test transaction that prevents after-commit callbacks from ever running within the expected test window.
- Only verifying a method was called without checking database state.
- Mocking the Event Publication Registry and concluding persistence/restart works.
- Using fixed sleeps to wait for consumers.
- Sharing topics or consumer groups across tests, causing interference.
- Catching exceptions in listener tests without checking publication state.
- Testing duplicates with repository mocks instead of real unique constraints.
- Using system clock time directly, making retry tests non-deterministic.

To reduce flakiness, use test fixtures with fixed event IDs, dedicated topics/groups, fake clocks, explicit timeouts, and observable termination conditions. When testing brokers, wait for the consumer to receive the exact event ID rather than waiting an arbitrary duration.

## 15. Failure testing checklist

Before considering an event flow resilient, confirm:

- Transaction rollbacks produce no post-commit side effects.
- Listener exceptions are not swallowed when publications need retries.
- Completed and incomplete publications are reflected accurately in the registry.
- Retries enforce backoff, max attempts, deadlines, and exhausted behavior.
- Duplicate events produce no duplicate side effects.
- Out-of-order events or version gaps are handled per semantics.
- Database rollbacks keep inbox and projection consistent.
- Timeouts with ambiguous outcomes use idempotency or reconciliation.
- Kafka offsets commit only after processing or durable failure storage.
- DLT send failures do not lose the original record.
- Process restarts can resume persisted publications/retries.
- Logs, metrics, and traces carry sufficient identifiers without leaking sensitive data.
- Async tests do not rely on fixed sleeps and are not flaky.

Failure testing proves the system can withstand breakdowns between steps—where a transaction committed yet the listener has not run, a broker received a message yet the producer has not recorded the outcome, or a consumer updated the database yet has not committed its offset. By testing these boundaries with fault injection, real persistence, and assertions on final state, a Spring Modulith application can recover without losing events or duplicating business effects.
