# Reading Events from the Outbox

An outbox is where an application durably stores events that need to be forwarded after a business transaction completes. The component reading the outbox picks up pending records, forwards them to the destination, and updates their status so the system knows which events have been processed. This prevents losing events when the process stops between writing business data and sending messages.

In Spring Modulith, distinguish between an **application-built outbox** and the **Event Publication Registry**. An outbox typically serves to transfer events across process boundaries, such as from a database to a message broker. The Event Publication Registry tracks delivery of an application event to each transactional event listener within the application. The registry provides the ability to store incomplete publications and resubmit them when needed; it can satisfy durable event delivery between modules without manually querying internal storage tables. Both mechanisms share similar ideas but have different goals and operational contracts.

## 1. What Does the Outbox Store?

When a use case changes business state and emits an event, the application records both changes in the same transaction:

1. Save the business state, for example transitioning an order to `CONFIRMED`.
2. Insert an outbox record describing the `OrderConfirmed` event.
3. Commit the transaction.

If the transaction rolls back, neither the business change nor the outbox record exists. If the commit succeeds but the application stops before sending the event, the outbox record remains for the relay to read after startup.

An outbox record typically contains the following fields. Exact column names and data types depend on the database and application design.

| Field | Meaning |
| --- | --- |
| `event_id` | Unique, stable identifier of the event; used to detect duplicate messages. |
| `aggregate_type`, `aggregate_id` | Type and identifier of the business object that produced the event. |
| `event_type` | Event type name according to the published contract. |
| `payload` | Event content in an interchange format such as JSON. |
| `schema_version` | Payload structure version to support contract evolution. |
| `occurred_at` | Timestamp when the event occurred in the domain. |
| `status` | Forwarding status, such as `PENDING`, `PROCESSING`, `PUBLISHED`, or `FAILED`. |
| `attempts`, `next_attempt_at` | Attempt count and earliest timestamp allowed for the next retry. |
| `published_at`, `last_error` | Timestamp of successful delivery and the latest error details, if any. |

`event_id` should be generated once and remain unchanged across all retries. The payload should describe an event that occurred, such as `OrderConfirmed`, rather than just a command like `ConfirmOrder`. Do not store Java objects using serialization mechanisms tied to classes or runtime versions; a contract-driven format allows consumers to read data after application upgrades. Include only the data consumers genuinely need in the payload and apply sensitive-data protection rules.

## 2. Reading and Forwarding Flow

A relay reading an outbox typically performs four steps:

1. **Claim records:** select a batch of due events and mark them as owned by the current worker.
2. **Forward:** send the payload to the destination broker or adapter using `event_id` as the message key or idempotency key when supported by the protocol.
3. **Confirm:** mark `PUBLISHED` only after the destination acknowledges successful delivery.
4. **Schedule retry:** on transient errors, record the attempt count and next retry timestamp; on errors that cannot self-heal, transition to a state requiring intervention.

Claiming must prevent multiple workers from processing the same record concurrently. On databases supporting row locking, you can use `SELECT ... FOR UPDATE SKIP LOCKED` inside a short transaction. Another approach is a conditional status update checking the affected row count. Exact syntax depends on the database engine.

The SQL example below illustrates batched claiming; adapt syntax and locking strategy to your actual database:

```sql
BEGIN;

SELECT event_id
FROM outbox_event
WHERE status = 'PENDING'
  AND next_attempt_at <= CURRENT_TIMESTAMP
ORDER BY created_at, event_id
LIMIT 100
FOR UPDATE SKIP LOCKED;

-- Update the selected event_id rows to PROCESSING,
-- recording worker_id and lease expiration.

COMMIT;
```

Workers should keep the claim transaction short and make network calls after the transaction has committed. Holding database locks while waiting on the broker can allow a slow broker to lengthen lock durations, stall write transactions, and reduce concurrency.

The `PROCESSING` state needs a lease or ownership timeout. If a worker stops abruptly, a recovery process can return records with expired leases to the queue. Without this mechanism, claimed records could remain stuck indefinitely.

## 3. Writing Events in the Business Transaction

The following example illustrates a use case writing an order and an outbox event in the same transaction. `OutboxRepository` is an application-defined component; storage details do not depend on Spring Modulith's API.

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

```java
@Service
public class ConfirmOrderService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public ConfirmOrderService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm();
        orders.save(order);

        OrderConfirmed event = new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now()
        );

        outbox.append(OutboxRecord.pending(
                event.eventId(),
                "OrderConfirmed",
                1,
                event.orderId(),
                event
        ));
    }
}
```

The example assumes `orders` and `outbox` participate in the same transaction manager and the same database transaction. If the two writes do not share a transaction boundary, the outbox's atomicity guarantee no longer holds; a different coordination design is then required.

The relay can be invoked periodically by a scheduler or run continuously via polling. Separate fetching records from dispatching them to make swapping destination adapters and testing easier:

```java
public interface OutboxDispatcher {
    void dispatch(OutboxRecord record);
}
```

```java
@Component
public class OutboxRelay {

    private final OutboxRepository outbox;
    private final OutboxDispatcher dispatcher;

    public OutboxRelay(
            OutboxRepository outbox,
            OutboxDispatcher dispatcher) {
        this.outbox = outbox;
        this.dispatcher = dispatcher;
    }

    public void publishBatch() {
        List<OutboxRecord> batch = outbox.claimBatch(100);

        for (OutboxRecord record : batch) {
            try {
                dispatcher.dispatch(record);
                outbox.markPublished(record.eventId(), Instant.now());
            } catch (TransientDispatchException exception) {
                outbox.scheduleRetry(
                        record.eventId(),
                        exception.getMessage(),
                        Instant.now()
                );
            }
        }
    }
}
```

This is an illustrative skeleton: `claimBatch`, `markPublished`, and `scheduleRetry` must be implemented with appropriate transactions, leases, retry counters, and error policies. In a production system, do not catch every exception and retry forever. Transient failures such as timeouts can be retried; contract errors such as invalid payloads should be routed to an explicit error-handling workflow.

## 4. Reading Publications in Spring Modulith

For application events delivered to modules within the same application, Spring Modulith provides the Event Publication Registry. The registry tracks publications per eligible listener, stores publication state, and records when a listener finishes. Thus, if a listener fails or the process stops before a publication is marked completed, incomplete publications can be detected and re-sent according to the application's configuration, version, and operational policy.

A module listener can be declared with `@ApplicationModuleListener`:

```java
@Component
public class InventoryEventListener {

    private final InventoryService inventory;

    public InventoryEventListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        inventory.reserveFor(event.orderId());
    }
}
```

`@ApplicationModuleListener` is the idiomatic choice for listeners following the Spring Modulith model; this annotation sets up asynchronous execution and transaction handling for the listener according to the framework's mechanism. Ensure the listener can be safely re-executed, because a failure after doing partial work may cause the publication to be re-sent.

When inspecting incomplete publications, you can use the `EventPublicationRegistry` API rather than coupling directly to the storage adapter's table structure:

```java
@Component
public class PublicationInspector {

    private final EventPublicationRegistry registry;

    public PublicationInspector(EventPublicationRegistry registry) {
        this.registry = registry;
    }

    public Collection<EventPublication> findIncomplete() {
        return registry.findIncompletePublications();
    }
}
```

The snippet above illustrates retrieving the list of incomplete publications. Reading detailed attributes, filtering, resubmitting, and storage configuration must follow the API of the Spring Modulith version used by the application. Do not directly update registry records via SQL to force completion or erase errors; doing so can break recoverability and bypass framework rules.

The registry and a custom outbox address two different scopes:

| Need | Suitable approach |
| --- | --- |
| Deliver application events to transactional listeners across modules in the same application | Use the Spring Modulith Event Publication Registry and listeners following framework conventions. |
| Transfer events from the database to a broker or external system | Use an outbox and relay, or a dedicated integration providing the same atomicity guarantee. |
| Inspect unfinished internal publications | Use the registry API and observability tools configured for the application. |
| Read, claim, distribute, and manage message lifecycle under a custom contract | Use an application-owned outbox repository/relay. |

If both flows are needed, define the boundary clearly: which application events are delivered internally, which events are recorded as integration messages for external delivery, and which component owns retries at each leg. Avoid having both a listener and a relay send the same event to the same destination without deduplication rules.

## 5. Queries for Operations and Diagnostics

For a custom outbox, a read-only query can help inspect the queue:

```sql
SELECT event_id,
       event_type,
       aggregate_id,
       status,
       attempts,
       next_attempt_at,
       created_at,
       published_at,
       last_error
FROM outbox_event
WHERE status IN ('PENDING', 'PROCESSING', 'FAILED')
ORDER BY created_at, event_id;
```

This query is an example for a self-designed outbox schema, not a guarantee of table or column names for the Event Publication Registry. When using a Spring Modulith adapter, consult the documentation for that exact adapter and version to see how to inspect data. Do not use direct update/delete statements to replace the publication management API.

Useful operational metrics include:

- Count of `PENDING`, `PROCESSING`, and `FAILED` events.
- Age of the oldest waiting event, because a small count can still hide a stuck event.
- Read rate, publish success rate, and latency from `occurred_at` to `published_at`.
- Retry counts, failure rate by event type, and number of events moved to dead-letter.
- Expired lease count or how often workers have to reclaim records.

Logs should include `event_id`, `aggregate_id`, `event_type`, worker, attempt number, and correlation/trace ID. Do not log full payloads if they contain sensitive data or are very large.

## 6. Ensuring Correct Processing Under Failures

An outbox typically provides **at-least-once** delivery. A common scenario is that the relay sends a message successfully, but the process stops before updating `PUBLISHED`. On restart, the relay sends the same message again. You cannot assume single delivery if sending to the broker and updating the database are not in the same atomic transaction.

Consumers must therefore be idempotent. One approach is storing processed `event_id` values in an inbox table with a unique constraint while performing business changes and recording the inbox entry in the same transaction:

```java
@Transactional
public void handle(OrderConfirmed event) {
    if (inboxRepository.existsByEventId(event.eventId())) {
        return;
    }

    inventory.reserveFor(event.orderId());
    inboxRepository.record(event.eventId());
}
```

In production implementations, ensure checking and writing to the inbox do not create a race condition between two concurrent consumers; a database unique constraint is an essential safeguard. If business processing fails, the transaction must roll back both the business change and the inbox record so redelivery can retry.

Other operational principles:

- **Bounded retries:** use exponential backoff and jitter to avoid many workers retrying simultaneously. Classify transient errors versus non-recoverable errors.
- **Dead-letter and redrive:** retain enough error details for investigation; allow fixing the cause and then replaying in a controlled way. Never silently drop failed events.
- **Ordering:** if per-aggregate ordering matters, store a sequence/version on the aggregate and allow processing only in order within each aggregate. `ORDER BY created_at` combined with multiple workers does not guarantee completion order.
- **Leases:** set a processing timeout and a mechanism to reclaim expired leases so a dead worker does not hold an event forever.
- **Batching:** choose a batch size suited to broker limits, payload sizes, and processing time; overly large batches increase resource hold time and complicate recovery.
- **Retention:** define how long published events are retained, how data is cleaned up, and auditing requirements. Do not delete pending records or records under investigation.
- **Payload contracts:** include `schema_version`, backward-compatibility rules, and a strategy for handling unsupported event types.

## 7. Testing the Outbox Reading Flow

Tests should focus on transaction boundaries and failure scenarios that could drop or duplicate events:

1. When the use case commits, both business state and the outbox record exist.
2. When the use case rolls back, no outbox record exists for the uncommitted change.
3. Two workers reading concurrently do not claim the same record during the same lease.
4. When the destination confirms success, the record transitions to `PUBLISHED`.
5. When the destination times out or the worker stops after sending, the record can be retried and the consumer produces no duplicate side effects.
6. When a lease expires, the record can be picked up by another worker.
7. When a payload violates the schema or encounters a non-retryable error, the record enters an observable error-handling state.
8. With Spring Modulith, verify that completed listeners are recorded by the registry and incomplete publications can be recovered per application configuration.

Integration tests against a real database or Testcontainers are valuable for row locking, transactions, and claim queries because these behaviors can differ across databases. Unit tests remain suitable for verifying retry policies, error classification, and payload mapping.

## 8. Implementation Checklist

- [ ] Write business state and outbox records in the same transaction.
- [ ] Give each event a stable ID, clear event type, and payload version.
- [ ] Claim with locks or conditional updates to prevent worker contention.
- [ ] Keep claim transactions short; send externally after the claim commits.
- [ ] Use leases to reclaim abandoned records.
- [ ] Confirm publication only after the destination responds with success.
- [ ] Make consumers idempotent using event IDs and appropriate storage constraints.
- [ ] Implement retries, dead-lettering, redrive, and logs for investigation.
- [ ] Track metrics for backlog, event age, latency, and failures.
- [ ] Clearly separate responsibilities between a custom outbox and Spring Modulith's Event Publication Registry.

Reading events from an outbox is a stateful workflow: selecting the right records, claiming safely, forwarding, confirming, and recovering on errors. Combining clear transaction boundaries, idempotent consumers, and backlog observability lets an application deliver events more reliably while keeping modules dependent on event contracts rather than each other's implementation details.
