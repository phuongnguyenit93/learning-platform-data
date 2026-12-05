# Adding Retry and Idempotency

In this hands-on exercise, we complete the `OrderPlaced` flow so the inventory module can recover from transient errors without reserving stock twice. The goal is to combine controlled retries with idempotency where business state is persisted. These two mechanisms solve different problems: retries increase the chance of completing work, while idempotency protects the system when the same event is delivered or processed multiple times.

We use Spring Modulith application events and `@ApplicationModuleListener`. When a listener fails, the exception must propagate so the publication is not marked complete. The Event Publication Registry can retain incomplete publications and enable recovery. When the listener runs again, inbox/deduplication ensures database side effects are not applied twice.

## 1. Exercise Goals and Architecture

The business flow to complete:

1. The `orders` module creates an order inside a transaction.
2. The `orders` module publishes `OrderPlaced` with a stable `eventId`.
3. After the source transaction commits, the `inventory` module's listener receives the event.
4. The listener records `eventId` in an inbox table and reserves stock in the same transaction.
5. If a dependency suffers a transient error, the listener transaction rolls back and the exception propagates.
6. The publication remains incomplete and can be resubmitted per recovery policy.
7. When the same event is redelivered, the inbox recognizes the duplicate and skips the already-committed side effect.

```mermaid
flowchart TD
    A[OrderManagement.placeOrder] --> B[Source transaction]
    B --> C[Save order]
    B --> D[Publish OrderPlaced with eventId]
    C --> E{Commit source transaction}
    D --> E
    E -->|Commit| F[Event Publication Registry]
    E -->|Rollback| X[No committed publication]
    F --> G[Inventory @ApplicationModuleListener]
    G --> H[Inventory transaction]
    H --> I[Insert inbox key if absent]
    I --> J{Inserted?}
    J -->|No: duplicate| K[Return successfully]
    J -->|Yes| L[Reserve inventory]
    L --> M{Processing result}
    M -->|Success| N[Commit inbox + reservation]
    M -->|Transient failure| O[Rollback + propagate exception]
    O --> P[Publication remains incomplete]
    P --> Q[Recovery/resubmit]
    Q --> G
```

After this exercise, an event can be redelivered without increasing the number of reservations created for that same event. Transient errors still have a chance to be retried, while data or permanent business errors are classified so they are not retried indefinitely.

## 2. Preparing an Event with a Stable Identity

Idempotency needs a stable key to identify the same logical operation. Use an `eventId` generated when the event is created and preserved across all retries.

```java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt) {
}
```

The source module creates the event within the business transaction:

```java
@Service
class OrderManagementImpl implements OrderManagement {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    public UUID placeOrder(PlaceOrder command) {
        Order order = orders.save(Order.create(command));

        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(),
                order.getId(),
                order.getVersion(),
                Instant.now());

        events.publishEvent(event);
        return order.getId();
    }
}
```

This example assumes `OrderManagementImpl` is a Spring-managed service and `placeOrder` runs in a transaction. The event is published inside the source transaction; after-commit listeners execute only when the transaction commits per listener semantics. If the transaction rolls back, the publication tied to it never becomes committed work.

Do not generate a new `eventId` inside the listener or on each retry. When resubmitting the same publication, the event ID must remain unchanged. When a business operation genuinely emits a new event, that event gets a new ID.

## 3. Distinguishing Retry and Idempotency

These two mechanisms frequently work together but cannot replace each other:

| Mechanism | Problem Solved | Problem NOT Solved |
| --- | --- | --- |
| Retry | Transient errors, dependency unavailability, timeouts. | Does not prevent repeated side effects on its own. |
| Idempotency | Reprocessing the same event without changing the business outcome further. | Does not retry a failed event on its own. |
| Event Publication Registry | Tracks publications to transactional listeners and incomplete publications. | Does not make consumer side effects idempotent on its own. |
| Inbox/deduplication | Records events processed by a consumer within the proper transaction. | Does not retry when listeners fail or processes crash. |

For example: a listener calls the inventory service and times out. Without knowing whether the service already reserved stock, a retry could create a second reservation. Idempotency must be applied where the side effect happens, not only where the event is emitted.

## 4. Creating an Inbox Table for the Consumer

Create a table to store events already processed by a consumer. The primary key combines the consumer name and event ID so each consumer can process the same event independently.

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

The example above uses PostgreSQL data types. For other databases, use the corresponding UUID/timestamp types and insert syntax. The inbox table should live in the same database and transaction boundary as the business changes performed by the consumer.

`consumer_name` is the stable identifier of the logical consumer, such as `inventory-reservation`. Do not use pod names, hostnames, or per-startup UUIDs, as that causes the same event to appear unprocessed when the application runs on another instance.

If two listeners have independent business responsibilities, each listener uses its own consumer name. Do not share one inbox key across distinct consumers, because one consumer could accidentally block another.

## 5. Inserting into the Inbox Safely Under Concurrency

The `existsBy...` followed by `save` pattern has a race condition: two threads both observe absence and both proceed. A unique constraint is the last line of defense, yet you should use an atomic insert operation to determine which consumer claimed the event.

With PostgreSQL, you can use `INSERT ... ON CONFLICT DO NOTHING`:

```java
@Repository
interface ProcessedEventRepository extends Repository<ProcessedEvent, UUID> {

    @Modifying
    @Query(value = """
            INSERT INTO processed_event (consumer_name, event_id, processed_at)
            VALUES (:consumerName, :eventId, :processedAt)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """, nativeQuery = true)
    int insertIfAbsent(
            @Param("consumerName") String consumerName,
            @Param("eventId") UUID eventId,
            @Param("processedAt") Instant processedAt);
}
```

The method returns the number of inserted rows: `1` means the event is new to this consumer; `0` means the key already exists. This example targets PostgreSQL; for other databases, use equivalent upsert/insert-ignore syntax and verify concurrency semantics.

Do not rely solely on a read-before-insert check. Uniqueness enforced by the database is what protects two instances processing the same event concurrently.

## 6. Putting the Inbox and Side Effect in the Same Transaction

This is the most critical aspect of database-backed idempotency. The inbox marker and business change must commit or roll back together.

```java
@Service
class InventoryReservationProcessor {

    private static final String CONSUMER_NAME = "inventory-reservation";

    private final ProcessedEventRepository processedEvents;
    private final InventoryService inventory;

    InventoryReservationProcessor(
            ProcessedEventRepository processedEvents,
            InventoryService inventory) {
        this.processedEvents = processedEvents;
        this.inventory = inventory;
    }

    @Transactional
    public void process(OrderPlaced event) {
        int inserted = processedEvents.insertIfAbsent(
                CONSUMER_NAME,
                event.eventId(),
                Instant.now());

        if (inserted == 0) {
            return;
        }

        inventory.reserveFor(event.orderId());
    }
}
```

The listener invokes the processor:

```java
@Component
class InventoryOnOrderPlaced {

    private final InventoryReservationProcessor processor;

    InventoryOnOrderPlaced(InventoryReservationProcessor processor) {
        this.processor = processor;
    }

    @ApplicationModuleListener
    void onOrderPlaced(OrderPlaced event) {
        processor.process(event);
    }
}
```

Extracting the processor into a separate bean ensures `@Transactional` is applied via a Spring proxy. Placing a `@Transactional` method in the same bean and calling it internally via `this` may bypass the transaction proxy.

When `inventory.reserveFor(...)` succeeds, the inbox marker and reservation commit in the same transaction. When the method throws an exception, both changes roll back; a subsequent retry can insert the inbox key and execute again. If the event is redelivered after the transaction committed, the insert returns `0` and the listener completes successfully without reserving stock again.

An essential requirement: `InventoryService` must write inside the same transaction/database. If it calls an HTTP API or another database, the local transaction cannot roll back the external side effect; see the section on handling external side effects below.

## 7. Handling Business Errors and Technical Errors Differently

Not every exception should be retried. Classify errors before writing recovery logic:

| Error Type | Example | Handling Strategy |
| --- | --- | --- |
| Transient | Database deadlock, connection reset, HTTP 503, recoverable timeout. | Roll back and retry with backoff. |
| Rate limit | HTTP 429, overloaded dependency. | Retry after delay, honoring `Retry-After` if provided. |
| Invalid data | Event missing `orderId`, unsupported schema. | Do not retry endlessly; quarantine and investigate. |
| Business rejection outcome | Insufficient stock, expired order. | Persist explicit business outcome and complete the listener if that is a valid outcome. |
| Programming bug | Unexpected null, violated invariant. | Report error, keep publication incomplete, and fix the code. |

If inventory is insufficient, that may be a valid business outcome rather than a technical error to retry. The processor can record a rejected reservation state and publish `InventoryReservationRejected` in the proper transaction. In that case, the listener completes because the business logic handled the rejection outcome.

When a transient error occurs, never catch the exception and return normally. Doing so can cause the framework to treat the listener as successful and mark the publication complete even though the side effect never happened.

## 8. Short Retries Within a Single Execution

Some transient errors can be retried a bounded number of times within the same listener invocation. You can use Spring Retry or Resilience4j depending on your project's stack.

A short-retry policy should define:

- Retry only classified transient exceptions.
- Cap the number of attempts, e.g., at most 3 attempts.
- Apply increasing backoff and jitter to avoid synchronized retries across instances.
- Set a timeout per dependency call.
- Do not retry validation errors or permanent business errors.
- After exhausting attempts, throw the final exception so the transaction rolls back and the publication remains incomplete.

Conceptual configuration example:

```text
maxAttempts = 3
initialBackoff = 200 ms
multiplier = 2.0
maxBackoff = 2 s
jitter = enabled
retryOn = TransientInventoryException, DependencyTimeoutException
notRetryOn = InvalidEventException, InventoryRuleViolation
```

These values are only starting points. Tune them to match dependency timeouts, SLAs, and rate limits. Total retry duration inside the listener must fit within transaction and executor timeouts.

Do not stack multiple retry layers without calculating total call counts. If the HTTP client retries 3 times, the listener retries 3 times, and publication recovery retries 5 times, one event can generate a flood of requests. Document the end-to-end retry budget.

## 9. Keeping the Publication Incomplete When Retries Are Exhausted

Once short retries are exhausted, the listener must throw the exception out of the method. With `@ApplicationModuleListener`, the exception indicates listener execution did not complete; the Event Publication Registry can retain the publication as incomplete according to the configured adapter.

```java
@ApplicationModuleListener
void onOrderPlaced(OrderPlaced event) {
    try {
        processor.process(event);
    } catch (TransientInventoryException ex) {
        log.warn("Inventory processing will require recovery", ex);
        throw ex;
    }
}
```

Do not convert the exception into a log message and return normally. Do not mark the inbox complete before business changes commit. When the processor uses a transaction as shown earlier, the exception rolls back both the inbox marker and inventory changes.

For publications to recover after an application restart, configure the Event Publication Registry with a persistent adapter. An in-memory registry is insufficient to guarantee recovery across process restarts.

## 10. Resubmitting Incomplete Publications

Spring Modulith provides the `IncompleteEventPublications` abstraction to access and resubmit incomplete publications. In versions providing the corresponding API, you can create a scheduled recovery job:

```java
import java.time.Duration;

import org.springframework.modulith.events.IncompleteEventPublications;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class IncompletePublicationRecovery {

    private final IncompleteEventPublications incompletePublications;

    IncompletePublicationRecovery(
            IncompleteEventPublications incompletePublications) {
        this.incompletePublications = incompletePublications;
    }

    @Scheduled(fixedDelayString = "${events.recovery.fixed-delay:60000}")
    void resubmitStalePublications() {
        incompletePublications
                .resubmitIncompletePublicationsOlderThan(Duration.ofMinutes(5));
    }
}
```

This example follows the API Spring Modulith provides in versions with `IncompleteEventPublications`; use your project's exact dependency version and verify the method signature. Enable scheduling via the appropriate Spring configuration. Pick an age threshold larger than normal processing time to avoid resubmitting a listener that is still running.

Resubmission does not create a new business event. It reprocesses an existing publication, so the event ID stays the same and listeners must be idempotent. Do not invoke resubmission repeatedly with an overly short age threshold, as that can cause overlapping concurrent executions.

## 11. Backoff, Limits, and Multiple Instances

A simple periodic resubmission task typically uses a fixed age threshold. If you need per-publication exponential backoff, maximum attempt caps, or quarantine after a threshold, add durable retry metadata owned by the application or a dedicated recovery coordinator.

Recovery design must answer:

- Which publications are old enough to retry?
- How many times has one been retried and when is the next attempt allowed?
- Which errors move a publication to a state requiring operator intervention?
- Can multiple application instances resubmit the same publication concurrently?
- How do you prevent an in-flight event from being resubmitted again?
- Who is authorized to trigger manual resubmission?

If the application runs multiple replicas, do not assume a `@Scheduled` task runs on only one instance. Use a distributed lock, leader election, or a dedicated recovery worker with durable claim/lease semantics. Even if duplicate resubmissions happen, idempotency remains the final safeguard; still, avoiding unnecessary concurrency reduces load and lowers race-condition risks on external dependencies.

The registry does not necessarily track attempt counts or exponential schedules tailored to application needs. If you need those attributes, store them in a dedicated recovery table keyed by a stable publication/event identifier with clear synchronization rules.

## 12. Handling Side Effects Outside the Database

An inbox transaction protects only side effects within the same database transaction. If a listener calls a payment provider, sends an email, or invokes an HTTP service, the local transaction cannot roll back that external side effect upon failure.

Example failure window:

1. The listener sends a reservation request to an external system.
2. The external system reserves stock successfully.
3. The response times out before reaching the listener.
4. The local transaction rolls back and the publication is retried.
5. The listener sends the reservation request again.

To handle this, pass a stable idempotency key to the target API:

```java
inventoryClient.reserve(
        event.orderId(),
        event.eventId().toString());
```

The target API must store the idempotency key and return the previous result when receiving a duplicate request. If the API does not support idempotency, use an operation ID, check status before retrying, or run reconciliation to determine whether the operation succeeded.

Another approach is writing a command/outbox record to the local database inside the listener's transaction, then having a separate worker dispatch the command externally. The worker uses retries and an idempotency key; dispatch status is tracked independently. Never mark an event as successfully processed if a mandatory external side effect has not yet been durably saved to an outbox or recoverable workflow.

## 13. Testing Duplicate Delivery

The most important test for idempotency sends the same event twice and verifies the side effect occurs only once.

```java
@Test
void processesTheSameEventOnlyOnce() {
    OrderPlaced event = TestEvents.orderPlaced();

    processor.process(event);
    processor.process(event);

    assertThat(inventoryRepository.reservationCountFor(event.orderId()))
            .isEqualTo(1);
    assertThat(processedEvents.exists("inventory-reservation", event.eventId()))
            .isTrue();
}
```

This illustrates testing the processor within the same transaction/database. Integration tests should use a database compatible with the chosen inbox SQL syntax and assert both the reservation and the inbox row. For concurrent delivery, add a concurrency test where two threads submit an event with the same ID simultaneously.

Do not merely verify with mocks that a listener method ran once. What must be guaranteed is that durable side effects are not duplicated even when the listener executes multiple times.

## 14. Testing Rollback and Retry

The rollback test verifies that no inbox marker exists if the side effect fails in the same transaction:

```java
@Test
void rollsBackInboxMarkerWhenReservationFails() {
    OrderPlaced event = TestEvents.orderPlaced();
    inventoryService.failNextReservation();

    assertThatThrownBy(() -> processor.process(event))
            .isInstanceOf(TransientInventoryException.class);

    assertThat(processedEvents.exists("inventory-reservation", event.eventId()))
            .isFalse();
    assertThat(inventoryRepository.reservationCountFor(event.orderId()))
            .isZero();
}
```

Then invoke the same event again once the dependency recovers:

```java
@Test
void retriesTheSameEventAfterTransientFailure() {
    OrderPlaced event = TestEvents.orderPlaced();
    inventoryService.failNextReservation();

    assertThatThrownBy(() -> processor.process(event))
            .isInstanceOf(TransientInventoryException.class);

    processor.process(event);

    assertThat(inventoryRepository.reservationCountFor(event.orderId()))
            .isEqualTo(1);
    assertThat(processedEvents.exists("inventory-reservation", event.eventId()))
            .isTrue();
}
```

These two tests illustrate transaction behavior. In an integration test with `@ApplicationModuleListener`, verify that the source transaction committed, the listener failed leaving the publication incomplete, and recovery resubmitted the same publication until the listener completed. Do not use `Thread.sleep`; use `Scenario`, latches, or Awaitility with bounded timeouts to wait for state.

## 15. Testing Race Conditions

Two instances can receive the same event nearly simultaneously due to retries, redeliveries, or overlapping recovery jobs. Unique constraints and insert-if-absent must protect that scenario.

A concurrency test should:

1. Create an event with a fixed `eventId`.
2. Have two threads or two independent transactions invoke the processor concurrently.
3. Wait for both to finish.
4. Assert only one inbox row exists.
5. Assert only one business reservation exists.

Do not wrap both threads in one outer test transaction if that changes how the database locks or commits. Let each worker run its own independent transaction and use a barrier/latch to synchronize a near-simultaneous start.

## 16. Testing Recovery After Restart

To verify true recovery capability, test with a persistent registry and a listener that can be restarted:

- Publish an event in the source transaction and verify commit.
- Make the listener fail after starting execution.
- Verify the publication remains incomplete in the registry.
- Stop and restart the application context or process via the test harness.
- Trigger recovery/resubmission past the age threshold.
- Verify the listener reprocesses the same event ID.
- Verify the inbox and final side effect produce only one outcome.

This test differs from a unit test calling the processor twice. It verifies registry persistence, transaction boundaries, and the recovery mechanism together. Use Testcontainers or a real database matching the application's registry adapter.

## 17. Managing Inbox Retention

The inbox cannot grow unbounded forever. Yet deleting records too early can allow an old event to replay and re-execute its side effect.

Retention must account for:

- Broker and retry/DLT retention periods.
- The window during which operators may resubmit publications.
- Archive and event history retention.
- Projection replay or backup restore windows.
- Audit and business data retention regulations.
- How stale events are identified once inbox records are archived.

You can partition the inbox by time or move old records to an archive. Delete records only after every possible replay window has closed or when another deduplication ledger still guards old event IDs.

If an event triggers financial or irreversible side effects, retain idempotency keys as long as required by business rules and target-system contracts, not merely topic retention.

## 18. Observing Retries and Idempotency

Add logs and metrics to see which events are retrying, which listeners are failing, and how duplicates are handled.

Useful log fields:

- `eventId`, `eventType`, `aggregateId`.
- `consumerName` or `listenerId`.
- `publicationId` if provided by the framework/adapter.
- `attempt` or `recoveryRunId` when reliable data is available.
- `outcome`: `SUCCEEDED`, `DUPLICATE`, `RETRY_PENDING`, `QUARANTINED`.
- `errorCategory`, `exceptionType`, and `durationMs`.

Metrics can include:

| Metric | Meaning |
| --- | --- |
| `event_listener_success_total` | Count of successful listener executions. |
| `event_listener_failure_total` | Count of failed listener executions. |
| `event_listener_duplicate_total` | Count of events recognized by the inbox as already processed. |
| `event_publication_incomplete` | Count of incomplete publications. |
| `event_publication_oldest_age` | Age of the oldest incomplete publication. |
| `event_recovery_resubmitted_total` | Count of publications requested for resubmission. |
| `event_retry_exhausted_total` | Count of short-retry budgets exhausted. |

Do not include `eventId`, `orderId`, or correlation IDs in metric labels due to high cardinality. Use logs to query individual events and metrics to track trends by event type, listener, or consumer name.

## 19. Runbook for Incomplete Publications

When the dashboard reports publications remaining incomplete too long:

1. Filter by listener/event type and publication age.
2. Search logs by event ID to identify the most recent exception.
3. Classify the error as transient, invalid data, or business failure.
4. Check dependency health, database connections, rate limits, and executor queues.
5. Confirm whether the inbox marker and side effect share the same transaction.
6. For transient errors, wait for backoff or trigger resubmission per procedure.
7. For permanent errors, quarantine and fix the data or code before resubmitting.
8. After recovery, confirm the publication completed, the inbox has one key, and the side effect occurred only once.

Do not mass-resubmit while the dependency is still overloaded. That can cause a retry storm and grow the backlog. Cap concurrency and monitor error rates after recovery begins.

## 20. Common Implementation Mistakes

- Generating a new event ID on each retry.
- Checking the inbox only with `SELECT` before inserting without a unique constraint.
- Writing the inbox in a separate transaction before the side effect, leaving the marker when business logic rolls back.
- Writing the side effect first and recording the inbox in a second transaction, causing duplicates on crashes.
- Catching exceptions without rethrowing, falsely marking publications complete.
- Retrying all exceptions including schema errors or permanent business violations.
- Retrying infinitely with no backoff and no concurrency limit.
- Using a consumer name containing a pod ID, breaking idempotency across instances.
- Assuming a local database transaction can roll back an already-sent HTTP call or email.
- Resubmitting a publication too early while the previous listener execution may still be running.
- Purging inbox records before the replay window expires.
- Treating the Event Publication Registry as storage for all historical events.

## 21. Exercise Implementation Plan

Proceed in order so each step can be verified:

1. Add a stable `eventId` to `OrderPlaced`.
2. Create the `processed_event` table with a unique key on consumer and event ID.
3. Write an insert-if-absent repository tailored to the database.
4. Create a `@Transactional` processor that records the inbox row and reserves stock in the same transaction.
5. Create an `@ApplicationModuleListener` that delegates to the processor.
6. Classify transient/permanent exceptions and configure bounded short retries if needed.
7. Ensure the final exception propagates when the listener fails to complete.
8. Configure a persistent Event Publication Registry.
9. Create a recovery job that resubmits incomplete publications per age threshold and operational policy.
10. Add idempotency keys for external APIs if the listener has external side effects.
11. Write tests for duplicates, rollbacks, successful retries, concurrency, and post-restart recovery.
12. Add logging, metrics, retention, and a runbook.

## Completion Checklist

- [ ] Events carry an `eventId` stable across retries.
- [ ] Inbox key combines consumer identity and event ID.
- [ ] Database enforces a unique constraint guarding concurrent duplicates.
- [ ] Inbox marker and local side effect commit in the same transaction.
- [ ] Duplicates are treated as successful without repeating side effects.
- [ ] Transient errors are retried with bounds, backoff, and jitter.
- [ ] Permanent errors are classified, quarantined, or handled as business outcomes.
- [ ] Listeners do not swallow exceptions when publications are incomplete.
- [ ] Event Publication Registry has persistence when cross-restart recovery is needed.
- [ ] Recovery does not resubmit in-flight publications and bounds concurrency.
- [ ] External APIs use idempotency keys or reconciliation mechanisms.
- [ ] Tests cover duplicates, rollbacks, retries, race conditions, and restarts.
- [ ] Inbox retention is no shorter than the supported replay window.
- [ ] Metrics, logs, and runbooks help operators handle incomplete publications.

When classified retries are combined with inbox idempotency, the system can resume processing events after transient failures without duplicating database side effects. The Event Publication Registry supports tracking and recovering publications; transactions and idempotency protect business outcomes when events are redelivered. Together, they provide a practical foundation for building reliable Spring Modulith workflows across restarts, duplicates, and dependency outages.
