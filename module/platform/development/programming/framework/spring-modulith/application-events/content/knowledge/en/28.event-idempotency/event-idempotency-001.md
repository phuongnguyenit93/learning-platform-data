# Idempotent handler

*Designing safe event handlers when an application event is delivered multiple times*

In a Spring Modulith application, a listener typically processes an application event after the publishing module's business transaction commits. The listener may update a read model, create a business record, or call another system. However, when timeouts, restarts, retries, or resubmissions occur, the same event can arrive at the listener multiple times.

An **idempotent handler** is an event handler that can receive the same event multiple times while producing a final business outcome equivalent to processing that event once. This is a critical property when building reliable event delivery: publishers and listeners can retry, while consumers protect data and side effects from being duplicated.

Idempotency does not mean ignoring every event with identical content. Two distinct events may describe the same aggregate while representing two valid state changes. A handler must accurately identify each event emission using a stable identifier and record processing markers scoped by consumer.

## 1. Why can an event be delivered multiple times?

In an asynchronous system, sending a message and recording the result typically do not occur within a single end-to-end transaction. Several common scenarios include:

- The listener has updated data, but the process stops before the publication is marked completed.
- The broker has received the message, but the producer times out before receiving confirmation and resends it.
- The consumer finishes processing, but loses connection before the acknowledgement is recorded by the broker.
- Spring Modulith resubmits an incomplete publication after the underlying failure cause is resolved.
- The consumer restarts or re-reads messages because the offset has not been committed.

For example, a listener receives `PaymentCaptured` and records the payment. The database transaction commits, but the application stops before the publication registry updates the completion status. When the publication is redelivered, the listener may be invoked again. If the handler simply adds the amount to the payment total, the order will be credited twice.

Therefore, you should never assume an event is delivered strictly once. Practical designs generally accept at-least-once delivery and make consumers resilient to receiving duplicates.

## 2. The idempotency key must represent a single event emission

To recognize a redelivery, the event needs a stable identifier, such as `eventId`:

```java
import java.time.Instant;
import java.util.UUID;

public record PaymentCaptured(
    UUID eventId,
    UUID paymentId,
    UUID orderId,
    long amountInCents,
    Instant occurredAt
) {}
```

`eventId` is generated at the point where the event is emitted and preserved across all retries, serializations, republishing, or resubmissions. The handler must not generate a new ID each time it receives a message, because doing so would make the same event look like a new event.

Distinguish between identifier types:

| Identifier | Meaning | Use as deduplication key? |
|---|---|---|
| `eventId` | A specific event emission | Usually the best choice |
| `aggregateId` | The aggregate the event refers to | Insufficient, because an aggregate has many valid events |
| `paymentId` or `orderId` | Business entity identifier | Only when business rules define a single action for that entity |
| `correlationId` | Groups messages belonging to the same business flow | No, because a single flow may contain many different events |

For example, an order may receive `OrderPlaced`, `OrderPaid`, and `OrderShipped`. Using `orderId` as a unique key would cause the handler to mistake different events for duplicates. `eventId` distinguishes individual emissions, while `orderId` helps validate ordering and aggregate state.

If the same business request can be retried from an API and produce multiple distinct event IDs, an idempotency key is also needed at the command boundary, such as a client-supplied `requestId`. This is a separate layer of protection from consumer-side event deduplication.

## 3. Inbox pattern: recording processed events

A common implementation is to create an inbox or `processed_event` table to record events already applied by a consumer. The primary key should include both the consumer name and the event ID, since multiple independent consumers may need to process the same event.

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

When the handler receives an event, it performs two actions within the same transaction:

1. Claim processing rights for the event ID in the inbox using an atomic insert operation.
2. If the insert succeeds, update the read model or business data.

If the event ID already exists for that consumer, the handler exits without repeating side effects. If updating the projection fails, the transaction rolls back both the projection data and the inbox marker, allowing a subsequent redelivery to process it.

Service example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PaymentProjectionHandler {

    private static final String CONSUMER = "payment-projection";

    private final ProcessedEventInbox inbox;
    private final PaymentReadModel readModel;

    PaymentProjectionHandler(
            ProcessedEventInbox inbox,
            PaymentReadModel readModel) {
        this.inbox = inbox;
        this.readModel = readModel;
    }

    @Transactional
    public void handle(PaymentCaptured event) {
        boolean firstDelivery = inbox.claim(CONSUMER, event.eventId());
        if (!firstDelivery) {
            return;
        }

        readModel.markCaptured(
            event.paymentId(),
            event.orderId(),
            event.amountInCents(),
            event.occurredAt()
        );
    }
}
```

`ProcessedEventInbox.claim` is an application abstraction. Its implementation should use an atomic insert operation protected by a unique constraint, such as `INSERT ... ON CONFLICT DO NOTHING` in PostgreSQL or the equivalent syntax for your database engine. Do not simply call `existsById()` followed by `save()` as two separate operations: two workers can both check and see no existing record, and both execute the side effect.

The inbox and read model must participate in the same database transaction. If the inbox resides in a different database from the projection, writing to both places is no longer atomic; in that case, a separate coordination workflow must be designed.

## 4. Combining with Spring Modulith listeners

For listeners that process events after commit, you can use `@ApplicationModuleListener`:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaymentProjectionListener {

    private final PaymentProjectionHandler handler;

    PaymentProjectionListener(PaymentProjectionHandler handler) {
        this.handler = handler;
    }

    @ApplicationModuleListener
    void on(PaymentCaptured event) {
        handler.handle(event);
    }
}
```

`@ApplicationModuleListener` is the typical choice for asynchronous listeners executed after the publisher transaction commits and within their own transaction. When the handler throws an exception, the publication processing mechanism can keep the publication in an incomplete state for retry or resubmission according to configuration. If the handler catches an exception and swallows it, the framework may consider the invocation successful; only catch an error when you can handle it or have transitioned it to an explicitly tracked state.

The Spring Modulith event publication registry tracks publication delivery per listener. The registry helps detect incomplete publications and recover delivery. It does not automatically make side effects inside the handler idempotent. An inbox is still needed to protect read models or business operations when the same event is invoked again.

## 5. Handling concurrent duplicates

Checking for duplicates solely with a read-before-write query is unsafe when multiple workers run concurrently. Two workers may both read the "unprocessed" state and then both update the projection. A unique constraint on `(consumer_name, event_id)` is the final line of defense at the database level.

Design the `claim` operation so that only one transaction can claim processing rights for an event ID. Competing transactions must wait or receive an unsuccessful insert result according to database semantics. Once the claim succeeds, the handler updates the read model in the same transaction. If the transaction rolls back, the claim also rolls back; another worker or the next retry can reprocess it.

If you use JPA and let the unique constraint throw an exception, note that the transaction may already be marked rollback-only. Do not catch `DataIntegrityViolationException` inside the same transaction and continue updating the projection. Instead, use an insert-if-absent operation with an explicit result or handle conflicts at the appropriate transaction boundary.

## 6. Idempotency with external side effects

The inbox pattern provides strong protection when the inbox and updated data reside in the same database transaction. It cannot form an atomic transaction with an external service such as a payment gateway, email provider, or shipping API.

Example handler calling a refund API:

```java
paymentGateway.refund(
    paymentId,
    amount,
    event.eventId().toString()
);
```

If the target API supports an idempotency key, pass the stable `eventId` so the target system recognizes retries as the same request. Verify how long the provider retains keys, what the key scope is, and how it responds when receiving a previously used key.

If the target service does not support idempotency, you cannot guarantee at-most-once invocation merely by writing to the inbox before or after the call:

- Writing to the inbox first and then calling the API: if the application stops before the call, the event is treated as processed even though the side effect never occurred.
- Calling the API first and then writing to the inbox: if the API succeeds but the application stops before writing to the inbox, a retry may call the API again.

Options include using a target API that supports idempotency keys, creating a command/outbox table to coordinate outgoing requests, persisting step-by-step state, and reconciling ambiguous outcomes. For critical side effects such as charging or refunding money, you should be able to query status by request ID before deciding to call again.

## 7. Idempotent updates and version checks

Not every handler needs an inbox table. Some update operations are naturally idempotent if the same event always produces the same final state.

For example, instead of incrementing a counter each time `OrderCompleted` arrives, you can update state conditioned on version:

```sql
UPDATE order_read_model
SET status = 'COMPLETED', version = :eventVersion
WHERE order_id = :orderId
  AND version < :eventVersion;
```

The statement applies the state only if the event has a newer version. A redelivered older event cannot overwrite a newer state. However, this approach only works when `eventVersion` has a clear ordering and the update is defined in terms of the desired state.

For cumulative additions such as total revenue, adding `amount` on every delivery is not idempotent. You must store applied event IDs or design the projection to recompute from uniquely identified transactions. Idempotency also does not automatically solve out-of-order events; use sequence/version numbers to detect gaps or stale events.

## 8. Scope and retention of idempotency markers

Inbox keys must be scoped by consumer. `payment-projection` and `customer-history-projection` may both process `PaymentCaptured`; one consumer's processing marker must not block the other consumer.

Inbox retention must be at least as long as the window during which the system allows retries, resubmissions, or event replays. If the broker retains messages for 30 days but the inbox only retains records for 7 days, a replay after day 8 can apply the side effect a second time. For financial operations or irreversible actions, idempotency markers may need to be retained long-term alongside audit records.

If you need to clean up the inbox, determine:

- Maximum retention period of the broker or event source.
- Time window during which retries/resubmissions can occur.
- Whether historical replay or projection rebuild procedures exist.
- Whether a consumer can be redeployed from an older snapshot.
- Whether processing markers are needed for audit or business reconciliation.

Do not delete inbox markers solely based on record age if the corresponding message can still be redelivered.

## 9. Retries, permanent failures, and resubmission

Idempotency makes retries safer, but it does not replace a retry policy. Classify errors:

- **Transient errors:** timeouts, connection drops, or temporarily unavailable dependencies. Can be retried with backoff, jitter, and a maximum attempt limit.
- **Data/contract errors:** missing required fields, incompatible schemas, or malformed events. Fix the data or add version support before reprocessing.
- **Business errors:** the aggregate state does not allow the action. Route to business handling or reconciliation rather than retrying indefinitely.

With Spring Modulith, incomplete publications can be resubmitted after fixing the root cause. Before resubmitting, identify which listener failed and confirm the handler can safely receive the event again. If partial side effects already occurred before the failure, check the inbox or target system state so impacts are not duplicated.

Do not catch exceptions and mark an event successful merely to avoid retries. Doing so causes the publication registry to lose track of incomplete work and can leave read models missing data.

## 10. Observing an idempotent handler

Handlers should emit sufficient metadata for investigation without logging sensitive full payloads. Useful metrics include:

- Events received, events skipped as duplicates, and duplicate rate per consumer.
- Successful executions, errors, retries, and incomplete publications.
- Unique constraint conflict counts when multiple workers receive the same event concurrently.
- Processing duration, latency from `occurredAt` to completion, and overdue events.
- External API call outcomes, idempotency key reuse counts, and requests requiring reconciliation.

Logs should include `consumerName`, `eventId`, `aggregateId`, `eventType`, correlation ID, and retry reason. Do not log tokens, payment details, or full payloads unnecessarily. Alert when duplicates spike unexpectedly, the inbox grows rapidly, or an event experiences prolonged retries.

## 11. Testing an idempotent handler

Tests must verify both data outcomes and behavior under duplicate processing. Scenarios to cover:

1. **Single delivery:** a new event is applied and an inbox marker is recorded.
2. **Sequential redelivery:** a second delivery with the same event ID produces no additional side effect.
3. **Concurrent delivery:** two workers processing the same event ID result in only one worker performing the business update.
4. **Rollback:** if updating the projection fails, both the inbox marker and projection changes roll back so a retry can process it.
5. **Different events for the same aggregate:** two distinct event IDs for the same aggregate are both processed in business order.
6. **Stale event:** a lower version does not overwrite a newer read model.
7. **External API:** a timeout after the target service succeeded does not duplicate side effects when an idempotency key is used.
8. **Retention:** a replay within the supported retention window is still recognized as a duplicate.
9. **Publication retry:** a listener throwing an exception leaves an incomplete publication, and resubmission does not duplicate committed effects.

For concurrency tests, use a real database with unique constraints and real transactions matching the runtime environment. Mocking repositories does not prove that race conditions are prevented. For external APIs, simulate the scenario where a timeout occurs after the target system has already executed the side effect.

## 12. Key takeaways

- Events can be redelivered due to timeouts, restarts, retries, acknowledgements, or resubmissions.
- Use a stable `eventId` to identify a single emission; do not use aggregate ID or correlation ID alone as the deduplication key.
- An inbox with a unique constraint on consumer and event ID prevents duplicate processing in the same transaction as the read model.
- `@ApplicationModuleListener` and the event publication registry support listener delivery, tracking, and recovery; handlers must still guarantee idempotency themselves.
- External side effects require idempotency keys on the target system or dedicated state tracking and reconciliation workflows.
- Retain idempotency markers long enough for retries and replays; test sequential duplicates, concurrent duplicates, and mid-flight failures.

When event handlers use stable identifiers, record processing markers atomically with business data, and coordinate controlled retries, a Spring Modulith application can tolerate multiple event deliveries without duplicating side effects. This forms the foundation for publishers, listeners, and the event publication registry to work together for reliable inter-module communication.
