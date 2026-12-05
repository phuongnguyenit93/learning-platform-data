# Event identifier

## What is an event identifier?

An event identifier (event ID) is the unique identifier for a single occurrence of a business event. It enables producers, brokers, consumers, and operations systems to recognize the same event across recording, transmission, retries, replays, and processing.

For example, when an order is confirmed, the Orders module emits `OrderConfirmed` with a UUID as its event ID. If the message is resent because the producer did not receive a broker acknowledgement, the retry still carries the same event ID. The consumer can recognize that this is the same event and avoid applying the business effect a second time.

An event ID identifies **the event that occurred**, not an individual message transmission. A single event may be sent multiple times, appear across multiple consumers, or be replayed days later while retaining the same event ID.

~~~mermaid
flowchart LR
    A[Business transaction] --> B[Create event with stable event ID]
    B --> C[Persist event / publication]
    C --> D[Publish attempt 1]
    C --> E[Publish retry]
    D --> F[Consumer]
    E --> F
    F --> G{Event ID already processed?}
    G -->|Yes| H[Skip duplicate effect]
    G -->|No| I[Apply effect and record ID atomically]
~~~

If each retry generated a new ID, consumers could not recognize that those deliveries represent the same event. Therefore, an event ID must be created once at the time the event is created and preserved across all redeliveries.

## Distinguishing event ID from other identifiers

A message can carry several types of IDs. Each answers a different question:

| Identifier | Question | Example |
|---|---|---|
| Event ID | Which specific event is this? | One occurrence of OrderConfirmed |
| Message/record ID | Which infrastructure record or delivery is this? | Kafka topic-partition-offset or broker-assigned ID |
| Aggregate ID | Which business entity does the event belong to? | orderId |
| Aggregate version | Which state sequence number of the aggregate is this? | orderVersion = 12 |
| Correlation ID | Which request flow or workflow does the event belong to? | A checkout workflow |
| Causation ID | Which action or message caused this event? | ID of the preceding command or event |
| Command/request ID | Which business change request is this? | A client submission of ConfirmOrder |
| Publication ID | Which listener delivery is the registry tracking? | Internal publication record |

Do not use these IDs interchangeably:

- Two different events for the same order share the same aggregate ID, yet must have distinct event IDs.
- A single event can be sent multiple times with different broker offsets while keeping one event ID.
- A correlation ID can be shared by many events in the same workflow.
- Aggregate version represents business ordering; an event ID does not by itself tell which event is newer.
- Spring Modulith's Event Publication Registry tracks publications per listener. The registry record's internal ID is not inherently the business event ID.

An event may pass through multiple brokers or adapters. The event ID should reside in the data contract or consistently propagated metadata so consumers across different technologies recognize the same event.

## Where should the event ID be created?

Create the event ID where the business event is formed, once the application determines which event actually occurred. The ID must be generated exactly once and persisted with the event or outbox/publication record before sending begins.

Example with a Java record:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    long aggregateVersion,
    Instant occurredAt
) {
    public static OrderConfirmed create(
            UUID orderId,
            long aggregateVersion,
            Instant occurredAt) {
        return new OrderConfirmed(
            UUID.randomUUID(),
            orderId,
            aggregateVersion,
            occurredAt
        );
    }
}
~~~

The publisher emits the event inside the business transaction:

~~~java
@Service
@RequiredArgsConstructor
public class OrderConfirmationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm();

        events.publishEvent(OrderConfirmed.create(
            order.getId(),
            order.getVersion(),
            clock.instant()
        ));
    }
}
~~~

In this example, the UUID is generated once when creating `OrderConfirmed`. If the event is durably stored or the publication is resent, the payload must preserve that same event ID.

Do not generate the event ID inside a listener or on every `KafkaTemplate.send` call. Those locations can be re-executed and accidentally generate different IDs for the same event.

If a single transaction produces multiple distinct business events, each event needs its own event ID, even when they share the same aggregate and correlation ID.

## Choosing an ID format

The ID format should satisfy uniqueness scope, cross-system transportability, and storage overhead requirements.

| Generation approach | Characteristics | When to consider |
|---|---|---|
| UUID v4 | Random, easy to generate independently, no central allocator needed | Common default choice for event IDs |
| UUID v7 | Includes timestamp component, supports approximate creation-time sorting | When locality or approximate time ordering is desired and library support exists |
| ULID | Time-sortable format, string-representable | When the system has standardized on ULIDs |
| Centralized sequence | Monotonically increasing from an allocator | When global ordering is required and dependency on an allocator is acceptable |

With UUID v4, collision probability is negligible in normal usage, though a unique constraint should still be placed wherever event IDs are stored to catch data corruption or ID generation bugs.

Time-ordered IDs such as UUID v7 or ULID allow approximate sorting by creation time, but they do not replace aggregate versions or business sequences. Clock skew and concurrent events can still cause ID ordering not to reflect causality.

Avoid using a globally incrementing sequence solely for event IDs if it introduces a bottleneck or requires an unnecessary centralized sequence service.

## Uniqueness scope and immutability rules

Before choosing a format, define the scope within which an event ID is unique:

- System-wide.
- Per tenant.
- Per producer or bounded context.
- Per event type.
- Per aggregate.

If an ID is unique only within a producer or tenant, the deduplication key must include the corresponding namespace. For example, use the pair `producerId + eventId` or `tenantId + eventId`.

In multi-producer systems, random UUIDs generally allow independent generation without coordination. If using local IDs like `000123`, prepend a stable namespace to prevent two producers from generating the same ID.

An event ID must be immutable after the event is created. Do not change the ID when:

- Resending due to a timeout.
- Retrying after a broker error.
- Routing through a retry topic.
- Replaying from a dead-letter topic.
- Deserializing and re-serializing.
- Passing the payload through an adapter or integration layer.

If business content needs to be corrected, emit a new event with a new event ID and reference the old event via `causationId`, `supersedesEventId`, or appropriate metadata. Never mutate the payload of an already-published event while keeping the same ID, because consumers may already have processed the earlier version of the content.

## Storing event IDs alongside durable data

When a system uses a transactional outbox, the event ID should be stored in the same record as the payload. A unique constraint protects uniqueness within the chosen scope.

Conceptual schema example:

~~~sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(150) NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP NOT NULL,
    published_at TIMESTAMP NULL
);
~~~

The publisher creates the event and writes to the outbox in the same transaction as the business changes. A relay can resend unpublished records after timeouts or restarts without generating a new event ID.

If using Spring Modulith's Event Publication Registry, the registry tracks publications of application events to managed listeners. Keep the business event ID inside the payload itself or contract metadata, and verify how the adapter propagates it to the message broker. Never assume every adapter automatically maps an `eventId` field to a Kafka header with a specific name.

## Propagating the event ID across a broker

The event ID must survive serialization to reach the consumer. Two common approaches exist:

- Place the event ID in the payload/envelope.
- Place the event ID in a broker message header or metadata.

An illustrative envelope:

~~~json
{
  "eventId": "9f8d8c24-5d75-4a93-8c3b-9d0f7b6b1f12",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "aggregateId": "b6d2dca1-2d88-4e7b-8d12-7d6e4e7c8f30",
  "aggregateVersion": 12,
  "occurredAt": "2026-11-25T10:15:30Z",
  "correlationId": "checkout-7a4c",
  "payload": {
    "orderNumber": "ORD-2026-0042"
  }
}
~~~

This envelope is an example of an application-designed contract, not a default structure of Spring Modulith or Kafka. If you place the ID in both payload and headers, designate one canonical source and verify they match.

Headers are useful when brokers or middleware need routing, tracing, or observability without deserializing the payload. Payloads are useful because the event ID stays intact when messages are exported, stored in files, or moved across another transport.

Do not use the event ID as the Kafka message key solely for deduplication. Kafka keys typically govern partitioning and key-level ordering; a unique event ID per event will scatter events for the same aggregate across different partitions. If you need events for the same aggregate on one partition, use the aggregate ID as the Kafka key and keep the event ID separately in the payload/header.

## Event ID and consumer-side idempotency

At-least-once delivery permits brokers or adapters to redeliver messages when it is uncertain whether a previous attempt completed. Consumers therefore need to recognize an already-processed event.

A `processed_event` table can record event identifiers per consumer:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The key includes `consumer_name` and `event_id` because multiple independent consumers may need to process the same event. Both Fulfillment and Notification are allowed to process `OrderConfirmed` once according to each consumer's own state.

If a consumer hosts multiple projection handlers with independent lifecycles, choose consumer names or handler scopes granular enough that each processing stream has its own deduplication key.

### Recording the ID and business changes in the same transaction

To avoid race conditions, do not simply check `existsByEventId()` and then process. Two instances could both check and see no record, and both execute the side effect. Use a unique constraint or atomic insert operation to claim processing rights, then record the ID and update the read/write model in the same transaction.

The example below uses PostgreSQL syntax:

~~~java
@Transactional
public void on(OrderConfirmed event) {
    int inserted = jdbcTemplate.update("""
        INSERT INTO processed_event (
            consumer_name,
            event_id,
            processed_at
        )
        VALUES (?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT DO NOTHING
        """,
        "fulfillment-order-confirmed",
        event.eventId()
    );

    if (inserted == 0) {
        return; // This event has already been processed by the consumer.
    }

    shipmentRepository.prepareShipment(
        event.orderId(),
        event.aggregateVersion()
    );
}
~~~

If the insert succeeds, the consumer proceeds with the business update. If the update fails and the transaction rolls back, the `processed_event` record also rolls back, allowing a redelivery to retry processing. If the event was already processed and the previous transaction committed, the unique constraint prevents the duplicate delivery from applying the effect again.

The SQL snippet is a PostgreSQL example. For other databases, use an equivalent insert-if-absent, upsert, or claim mechanism backed by a unique constraint. Do not catch a duplicate key exception and continue in the same transaction if the database/ORM has already marked the transaction rollback-only.

Do not record `processed_event` in an independent transaction before updating business state. If the process stops after recording the marker but before updating the read model, redeliveries will be skipped and the data will never be updated.

## When a consumer calls external systems

A consumer's database transaction cannot atomically encompass an HTTP API or external system that does not participate in the same transaction.

For example, suppose a listener executes:

1. Record the processed event ID in the database.
2. Call the shipment creation API.
3. Mark completion.

If the shipment creation API succeeds but the process stops before recording completion, a retry may call the API again. Conversely, if `processed_event` is recorded first and then the API fails, the consumer may skip the event and never retry.

Ways to handle this:

- Pass the event ID or a stable idempotency key to the target API if supported.
- Write a command/outbox record for the external task in the same transaction as `processed_event`.
- Use a workflow state machine storing states `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, and `FAILED`.
- Enforce a unique business key in the target system, such as allowing only one shipment per order ID.
- Use bounded retries and reconciliation workflows to resolve uncertain states.

The event ID helps retry attempts identify the same event, yet the target system still needs deduplication if the side effect falls outside the consumer's transaction.

## Event ID does not replace aggregate version

Event ID answers "which event is this?"; aggregate version answers "which business version does this event belong to?".

Example:

| Event ID | Aggregate ID | Version | Meaning |
|---|---|---:|---|
| E-101 | ORDER-42 | 10 | OrderPlaced |
| E-102 | ORDER-42 | 11 | OrderConfirmed |
| E-103 | ORDER-42 | 12 | OrderCancelled |

These events have separate IDs but belong to the same aggregate. If `E-103` is processed before `E-102`, the consumer cannot determine from the event ID which state is newer. A version or sequence is needed to detect stale, out-of-order, or missing events.

A snapshot projection might apply an event only when its version is greater than the current version. An incremental projection might require the exact next version to avoid skipping deltas. Exact rules depend on event semantics.

Never sort events by random UUID and treat that as business order.

## Distinguishing retry, replay, and new events

These operations have different event ID rules:

| Scenario | Event ID |
|---|---|
| Producer resends after missing broker acknowledgement | Keep unchanged |
| Consumer receives the same record again after an error | Keep unchanged |
| Replay record from DLT after fixing consumer | Keep unchanged |
| Rebuild projection from event history | Keep each original event's ID |
| Emit a new business event due to a new action | Generate new ID |
| Emit a correction event replacing an earlier erroneous event | Generate new ID and reference the corrected event |
| Resend the same command request after client timeout | Use a stable command/request idempotency key; event IDs follow the recorded business outcome |

A replay is not a new business event. You may attach `replayAttemptId`, `replayedAt`, or operator metadata to observe the replay without altering the original event ID.

If a client resends a command after a timeout, the command ID helps the server recognize the same request. One command may produce zero or many events; thus command IDs and event IDs have distinct lifecycles.

## Detecting duplicate IDs with different payloads

The same event ID carrying a different payload is a serious anomaly: the producer may be misusing IDs, data may have been mutated after emission, or an adapter may have corrupted content.

You can store a hash of the canonicalized payload:

- When the event ID already exists and the hash matches, it is likely a valid duplicate delivery.
- When the event ID already exists but the hash differs, log an integrity error and route to investigation.
- Never silently overwrite an older payload with a new payload under the same ID.

Hashing is useful only when serialization and canonicalization are deterministic. Two JSON documents with different field orders represent identical data yet produce different hashes if raw bytes are hashed directly. Canonicalize the schema/payload before hashing or compare meaningful fields.

Do not use a payload hash as the event ID by default. Two independent business events can have identical payloads while still being two separate occurrences.

## Retention of processed events

`processed_event` records must be retained long enough to cover the window during which messages can be redelivered or replayed.

When deciding retention, consider:

- Retention of Kafka topics and retry/DLT topics.
- How long a consumer might stay offline.
- Operational replay windows.
- Backfill or projection rebuild policies.
- Audit and data archival requirements.
- Options to prune or archive processed events while preserving the deduplication invariant.

If `processed_event` is purged after 7 days while the DLT permits replays after 30 days, old events could be reapplied. For financial workflows or irreversible actions, you may need to keep deduplication keys longer or rely additionally on unique business constraints.

Deduplication tables can grow large. You can partition by time, archive, or compact keys according to policy. Do not delete records purely based on age without accounting for every replay path.

## Event ID in Spring Modulith

In Spring Modulith, application events are published via `ApplicationEventPublisher` and can be handled by internal listeners or externalization adapters. When an application needs idempotency across multiple listeners or brokers, the event contract should carry a stable event ID.

The Event Publication Registry tracks publications per listener and completion status. The registry may store a separate publication record for each listener; that publication record manages event delivery lifecycle. The event ID inside the payload remains the shared business identifier across consumers and external systems.

With `@ApplicationModuleListener`, listeners can be re-invoked through recovery/resubmission mechanisms depending on configuration. Keep the event ID on the event so listeners recognize the same emission when reprocessing.

When externalizing events to Kafka, RabbitMQ, or other systems, verify that the adapter serializes the event ID into the payload or forwards it in headers per the agreed contract. If a consumer transforms an envelope, preserve the event ID across every mapping step.

## Security and privacy

An event ID is typically not a secret and should not be used as an authentication or authorization mechanism. Knowing an event ID must not allow a user to access payloads or business state.

Nevertheless, event IDs can appear in logs, traces, dashboards, URLs, or support tools. Avoid embedding personal data, account numbers, emails, or sensitive information inside the ID. Use random UUIDs or opaque identifiers rather than meaningful IDs containing data.

Restrict read access to event payloads and deduplication tables by role. Do not log full sensitive payloads solely to investigate duplicates; event ID, event type, consumer, and processing outcome are usually sufficient for tracing.

## Testing event identifiers and idempotency

Tests should verify that IDs are created, propagated, and used properly across the full lifecycle:

| Scenario | What to verify |
|---|---|
| Creating a new event | Non-null event ID, unique within scope |
| Same command emits two distinct events | Each event has its own ID |
| Publish retry | Event ID remains unchanged |
| Consumer retry | Processed-event constraint prevents duplicate side effect |
| Two independent consumers | Each consumer can process the same event once |
| Two instances receive concurrently | Only one transaction acquires the deduplication key |
| Consumer rollback | Processed record rolls back alongside business changes |
| Replay from DLT | Preserves original event ID and attaches separate replay metadata |
| Same ID, different payload | Detects integrity error |
| Out-of-order events | Aggregate version handles ordering independently of event ID |
| Retention expiration | Replay policy does not cause duplicate effects |
| Command resent after timeout | Command idempotency prevents unintended duplicate business records/events |

Integration tests should use a real database or equivalent container to verify unique constraints and transactions. Mocking repositories does not prove that two concurrent consumers cannot process the same event simultaneously.

For concurrency tests, run two competing transactions on the same event ID and verify only one applies the effect. Also test the case where the winning transaction rolls back so a subsequent attempt can succeed.

## Observing event IDs in production

Event ID is the correlation key linking logs and traces across publisher, broker, and consumer. Record:

- Event ID.
- Event type and schema version.
- Producer/module emitting the event.
- Aggregate ID and aggregate version.
- Correlation ID and causation ID if present.
- Consumer or handler name.
- Outcome: processed, duplicate skipped, retrying, or failed.
- Broker topic/partition/offset when available.
- Emission, receipt, and processing timestamps.

Use event ID in logs and traces, but avoid using it as a metric label because ID cardinality is virtually unbounded and causes high-cardinality issues. Group metrics by event type, producer, consumer, outcome, and error.

Useful metrics include:

- Duplicate event delivery rate.
- Count of duplicates skipped.
- Count of event ID collisions with differing payloads.
- Unexpected unique constraint error count.
- Age of incomplete publications.
- Event success rate after retries.
- `processed_event` record count and storage size.

When investigating a business flow, locate the event ID in publisher logs and trace that same ID through registry records, broker metadata, and consumer logs. If each adapter replaces the event ID or fails to propagate it, traces break; standardize the metadata contract.

## Event ID design checklist

When designing a new event contract, determine:

1. In what scope is the event ID unique: system-wide, tenant, or producer?
2. Which format fits best: UUID v4, UUID v7, ULID, or sequence?
3. When is the ID generated, and where is it durably stored with the event?
4. Do retries, replays, and adapter transfers preserve the ID?
5. Which key and unique constraint does consumer deduplication use?
6. Are recording the event ID and applying business changes in the same transaction?
7. When calling external systems, where is the idempotency key passed?
8. Does `processed_event` retention cover every replay window?
9. Can logs, traces, and dashboards connect every hop using the event ID?

The event identifier is the foundation for recognizing an event across multiple transmissions and processing attempts. When an ID is generated once, persisted durably, preserved across retries/replays, and paired with atomic consumer deduplication, the system can handle at-least-once delivery without duplicating business effects.

## References

- Spring Modulith Reference — Application Events and Event Publication Registry: https://docs.spring.io/spring-modulith/reference/events.html
- Apache Kafka Documentation — Message Delivery Semantics: https://kafka.apache.org/documentation/#semantics
- RFC 9562 — Universally Unique IDentifiers (UUIDs): https://www.rfc-editor.org/rfc/rfc9562
- PostgreSQL Documentation — INSERT and ON CONFLICT: https://www.postgresql.org/docs/current/sql-insert.html
