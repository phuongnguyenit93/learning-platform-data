# Testing Retries

In the SPRING_MODULITH_APPLICATION_EVENTS module, application events enable modules to communicate via events and reduce direct coupling. When an event-processing listener encounters a transient failure, the application must be able to retry without losing track of the work or producing duplicate side effects. Retry tests must prove all three guarantees: errors are recorded properly, the event can be redelivered, and a succeeding retry does not apply the business action multiple times.

With Spring Modulith, the Event Publication Registry tracks publications to each listener. If a listener has not completed, the publication can remain in an incomplete state for the application to recover or resubmit according to policy. The registry provides tracking information and a redelivery mechanism; retry schedules, backoff, attempt limits, alerting, and final error handling still need to be designed at the application layer.

## 1. What needs to be tested?

A reliable retry strategy must verify the following behaviors:

- The listener is invoked when the application event is published.
- When the listener fails, the publication is not marked completed.
- The application can select eligible publications to resubmit.
- Redelivery invokes the listener with the same event and the same identifier.
- When the listener succeeds, the publication is marked completed.
- Repeated failures do not trigger an infinite retry loop beyond policy.
- Side effects are not duplicated when the same event is delivered multiple times.
- Pending publications still recover after an application restart when the registry uses durable persistence.

Distinguish retrying a dependency call inside a listener from retrying a Spring Modulith publication. Spring Retry or Resilience4j can retry an HTTP call within a single listener execution. The Event Publication Registry tracks delivery of the application event to the listener and allows resubmitting incomplete publications. Both mechanisms can be used together, yet an overall retry budget is needed to prevent total call counts from multiplying exponentially.

## 2. Publication lifecycle when a listener fails

For listeners managed by Spring Modulith, a publication is registered for the listener. When the listener completes, the publication is marked completed. If the listener throws an exception, the incomplete publication can be retained in the registry for recovery.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant R as Event Publication Registry
    participant L as Listener
    P->>R: Publish event and register publication
    R->>L: Deliver event initially
    L-->>R: Exception
    Note over R: Publication remains incomplete
    R->>L: Resubmit same publication
    L-->>R: Processing succeeds
    R->>R: Mark completed
~~~

Do not test retries solely by counting how many times a listener was called. Verify the publication state and business side effects. A listener can be invoked again while the event remains incomplete if subsequent attempts continue to fail.

## 3. Designing a testable listener

Example event with a stable identifier for tracking across deliveries:

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {
}
~~~

The listener calls a business gateway. In this example, the gateway may fail transiently on the first attempt:

~~~java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryListener {

    private final InventoryService inventory;

    InventoryListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        inventory.reserve(event.orderId(), event.eventId());
    }
}
~~~

Keeping listeners thin keeps tests focused on event coordination. Idempotency policies and interactions with external systems should live in services or gateways with explicit contracts.

## 4. Unit tests for idempotent behavior

Before testing the registry, test the business logic separately to ensure the same event ID does not cause duplicate side effects. The example below illustrates a service that records processed events in the same transaction as the projection update:

~~~java
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class InventoryService {

    private final ProcessedEventRepository processedEvents;
    private final InventoryRepository inventory;

    InventoryService(
            ProcessedEventRepository processedEvents,
            InventoryRepository inventory) {
        this.processedEvents = processedEvents;
        this.inventory = inventory;
    }

    @Transactional
    public void reserve(UUID orderId, UUID eventId) {
        if (processedEvents.existsById(eventId)) {
            return;
        }

        inventory.reserveFor(orderId);
        processedEvents.save(new ProcessedEvent(eventId));
    }
}
~~~

Service tests must verify that calling twice with the same event ID creates only one business update. In a real database, use a unique constraint on the event ID to protect against two concurrent executions; checking-then-writing without an atomic constraint can still suffer race conditions.

For side effects calling external APIs, database transactions cannot roll back remote operations. In those cases, pass a stable idempotency key to the target API or check the outcome before resending. A test asserting only an in-memory repository does not prove an external API prevents duplicates.

## 5. Integration test: fail first, succeed on resubmit

Integration tests should run an application context with the test configuration's real Event Publication Registry. The listener can use a test dependency with deterministic behavior: throwing an exception on the first attempt and succeeding on subsequent attempts.

Example test fixture:

~~~java
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.stereotype.Component;

@Component
class FlakyInventoryService {

    private final AtomicInteger attempts = new AtomicInteger();

    void reserve(UUID orderId) {
        if (attempts.incrementAndGet() == 1) {
            throw new IllegalStateException("Temporary inventory failure");
        }
    }

    int attempts() {
        return attempts.get();
    }
}
~~~

Test listener using this fixture:

~~~java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class RetryTestListener {

    private final FlakyInventoryService inventory;

    RetryTestListener(FlakyInventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        inventory.reserve(event.orderId());
    }
}
~~~

The test publishes a single event, waits for the first processing attempt to fail and the publication to appear in the incomplete list, then actively resubmits that publication and waits for the listener to succeed:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.EventPublicationRegistry;

@SpringBootTest
class EventRetryIntegrationTests {

    @Autowired ApplicationEventPublisher events;
    @Autowired EventPublicationRegistry publications;
    @Autowired FlakyInventoryService inventory;

    @Test
    void resubmitsIncompletePublication() {
        var event = new OrderConfirmed(
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.now());

        events.publishEvent(event);

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
                assertThat(inventory.attempts()).isEqualTo(1));

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
                assertThat(publications.findIncompletePublications())
                        .anyMatch(publication ->
                                publication.getEvent().equals(event)));

        publications.resubmitIncompletePublications(publication ->
                publication.getEvent().equals(event));

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
                assertThat(inventory.attempts()).isEqualTo(2));

        await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
                assertThat(publications.findIncompletePublications())
                        .noneMatch(publication ->
                                publication.getEvent().equals(event)));
    }
}
~~~

This is an integration test pattern illustrating the Event Publication Registry API; verify method signatures against the Spring Modulith version used in your project. Tests must ensure the listener actually runs asynchronously as configured and the registry uses the persistence adapter under test. If using an in-memory database or an adapter different from production, add suitable tests for the production persistence configuration.

Awaitility waits on concrete conditions with a timeout, avoiding fixed `Thread.sleep` calls. The timeout should be sufficient for CI environments while still bounding test duration if a listener hangs. If listeners can run concurrently or the test context is shared, fixtures must reset and isolate state between tests.

## 6. Testing retry policy and backoff

Resubmitting a publication is a redelivery operation; it does not define a retry schedule by itself. The application must decide when a publication is eligible for retry, how many attempts to allow, and how long to wait. You can test the policy separately with a fake clock or fake scheduler to avoid waiting in real time.

Example of a simple policy:

~~~java
import java.time.Duration;
import java.time.Instant;

record RetryPolicy(
        int maxAttempts,
        Duration initialDelay,
        Duration maxDelay,
        double multiplier) {

    Duration delayFor(int failedAttempts) {
        double factor = Math.pow(multiplier, Math.max(0, failedAttempts - 1));
        long delayMillis = Math.round(initialDelay.toMillis() * factor);
        return Duration.ofMillis(Math.min(delayMillis, maxDelay.toMillis()));
    }

    boolean isDue(Instant lastAttemptAt, int attempts, Instant now) {
        return attempts < maxAttempts
                && !now.isBefore(lastAttemptAt.plus(delayFor(attempts)));
    }
}
~~~

This is illustrative logic for testing timing policies, not a Spring Modulith API. Production requires capping maximum delay, considering jitter, persisting attempts/next-attempt timestamps if needed across restarts, and classifying exceptions before scheduling.

Policy tests should cover:

- No retry before the delay has elapsed.
- Retrying at the exact eligible time.
- Delay growing according to the multiplier without exceeding the configured cap.
- No retry once max attempts are exhausted.
- Non-retryable errors excluded from the resubmission schedule.
- Fake clocks or schedulers so tests do not depend on wall-clock time.

## 7. Testing repeated failures and retry limits

Do not test only the case where the first attempt fails and the second succeeds. Test scenarios where the listener continues failing across all attempts:

1. Publish an event and make the listener fail.
2. Resubmit according to policy until the limit is reached.
3. Verify the publication remains incomplete or transitions to the final error-handling state per design.
4. Verify no extra calls occur beyond the retry budget.
5. Verify alerts or quarantine records are created if required by policy.

Do not mark a publication completed just to stop retries when business processing has not succeeded. If automatic termination is needed, record a failed/quarantined state in a separate workflow or operational store and keep event traces for investigation.

## 8. Testing duplicate events and side effects

A publication may be resubmitted after the listener has already performed part of its side effects yet failed before marking completion. Therefore, tests must simulate a side effect occurring before the listener throws an exception.

For example: the service records a stock reservation successfully, then a subsequent dependency call fails. When the event is redelivered, the system must not create a second stock reservation. Tests should verify:

- The same event ID is used across all redeliveries.
- Processed event records or idempotency keys are persisted durably.
- Concurrent executions do not create duplicate side effects.
- When an external API times out after processing, retries use the same idempotency key.
- Retries do not overwrite or lose an already-succeeded result.

For databases, verify unique constraints and transaction boundaries. For external APIs, use a mock server to assert idempotency headers and simulate responses lost after side effects occurred.

## 9. Testing persistence and recovery after restart

The Event Publication Registry supports recovery across restarts only when publications are persisted durably per configuration. Persistence tests must verify:

1. Publish an event and cause the listener to fail so an incomplete publication is created.
2. Close the application context or restart the test application appropriately.
3. Restart with the same database and persistence adapter.
4. Verify the incomplete publication still exists.
5. Resubmit the publication and verify the listener completes.
6. Verify the completed publication is stored with the right status.

Run this test with a database type and adapter compatible with production. A test using only a mock registry cannot prove data is persisted and recovered across restarts.

## 10. Testing errors and exception classification

Retrying every exception may make tests pass while hiding a flawed policy. Create dedicated test cases:

| Scenario | Expectation |
| --- | --- |
| Timeout or connection reset | Retryable according to backoff and limits |
| HTTP 503 or 429 | Retry per policy, respecting `Retry-After` |
| HTTP 400 or invalid payload | Do not retry as-is; record data error |
| HTTP 401/403 | Do not retry continuously; alert on credential/ACL errors |
| Unrecoverable business error | Transition business state or quarantine |
| KMS/broker/database temporarily unavailable | Retry within the dependency layer's budget |

Tests must verify which exceptions are thrown, which are retried, and which are routed to final error handling. Avoid asserting only call counts without verifying exception types.

## 11. Observing retries in tests

Retries must leave enough trace information for investigation. Tests can verify that metrics or logs include stable attributes:

- Event ID and event type.
- Listener or publication target.
- Attempt number and exception category.
- Last attempt timestamp and next attempt timestamp if stored.
- Outcome: success, pending, or exhausted.

Do not put event ID, order ID, or correlation ID into metric tags with high cardinality. Use structured logs or traces to locate a specific event. For metrics, use stable tags such as listener, normalized event type, outcome, and exception class.

Check dashboards/alerts for growing backlogs, publications pending too long, retries exceeding thresholds, and terminal failures. Alerts should reflect business flow SLAs rather than firing on every individual retry.

## 12. Mistakes to avoid

- Testing only the listener method directly without testing the publication registry.
- Using fixed `Thread.sleep` calls for asynchronous tests.
- Assuming the Event Publication Registry retries automatically on a schedule without application configuration.
- Treating listener re-invocation as proof that side effects are not duplicated.
- Failing to check incomplete/completed publication status.
- Retrying every exception, including data errors and permanent business errors.
- Failing to test retries across restarts with a real persistence adapter.
- Using a mock registry and concluding production recovery has been verified.
- Marking publications completed just to remove them from the backlog when business processing did not succeed.

## Conclusion

Testing retries must verify the entire publication lifecycle: listener fails, publication remains incomplete, application resubmits according to policy, listener succeeds, and publication is marked completed. Combine unit tests for idempotency and backoff with integration tests using the Event Publication Registry, Awaitility, and an appropriate persistence adapter. Test repeated failures, duplicate events, non-retryable exceptions, and recovery after restarts to ensure retries are bounded, observable, and free of duplicate side effects.
