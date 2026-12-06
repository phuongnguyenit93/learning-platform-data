# Designing event ID, source, and occurrence time

An event must be able to answer three questions: **which event is this**, **where did the event originate**, and **when did the event occur**. These three pieces of information help consumers identify events, verify origin, eliminate duplicate deliveries, and process data chronologically.

In an Apache Kafka event streaming system, brokers store and distribute records, while the business meaning of an event is defined by the application. Kafka assigns partition and offset to a record; the producer and event contract must define event ID, source, and occurrence time. Do not use Kafka transport metadata to replace business identity and business time.

This lesson uses a scenario where Order Service emits `OrderCreated`, and then Payment, Inventory, and Reporting Services consume the event. Examples focus on how to construct a stable event, preserve its identity across retries or relays through Kafka, and distinguish business time from when Kafka received or the consumer processed the event.

## 1. Three identity and time attributes in an event

An event envelope typically contains the following fields:

| Field | Question answered | Example |
|---|---|---|
| `eventId` | Which event emission is this? | `f47ac10b-...` |
| `source` | Which system or bounded context produced the event? | `urn:acme:orders` |
| `eventType` | What happened according to the event? | `com.acme.orders.order-created.v1` |
| `occurredAt` | When did the business event occur? | `2026-11-20T10:15:30Z` |
| `subject` / `aggregateId` | Which entity does the event relate to? | `order-1042` |
| `correlationId` | Which workflow or request does the event belong to? | `req-7a91` |
| `causationId` | Which event or command directly caused this event? | `evt-previous` |

These fields serve different purposes. `eventId` identifies one emission; `eventType` classifies meaning; `source` indicates origin; `subject` points to the business entity. `correlationId` and `causationId` link events into a processing flow. Do not use a single field to replace all of them.

```mermaid
flowchart TD
    C[Create order command] --> E[OrderCreated]
    E --> P[PaymentAuthorized]
    E --> I[StockReserved]
    P --> S[OrderReadyForShipping]
    I --> S
    E -. shared correlationId .-> T[Track a workflow]
```

For example, `OrderCreated` and `StockReserved` are two distinct events and therefore must have distinct `eventId` values, even though both relate to `order-1042` and belong to a workflow sharing the same `correlationId`.

## 2. Event ID: identifying a single occurrence

### What must an Event ID represent?

An Event ID identifies one specific occurrence of an event. If Order Service emits `OrderCreated` for order `order-1042`, an ID is generated for that event. When a producer resends the same event due to a timeout or a relay restart, the retry must preserve the exact same ID.

This is essential for idempotent consumer processing. Kafka can redeliver records in several situations, such as when a consumer updates its database but crashes before committing the offset. An outbox relay may also re-emit a record if it does not receive a send acknowledgment. Consumers must recognize redeliveries of the same event via a stable ID.

Do not use `orderId` as `eventId`: a single order can emit `OrderCreated`, `PaymentAuthorized`, `StockReserved`, `OrderShipped`, and many other events. Do not use a timestamp as an ID because multiple events can share the same instant, clocks can drift, and time precision does not guarantee uniqueness. Also do not use Kafka offset as event ID because an offset is meaningful only within one partition of one topic and is only known after the record is written.

### Choosing an ID generation strategy

Several common options:

| Generation method | Advantages | Considerations |
|---|---|---|
| UUID v4 | Easy to generate independently across instances; extremely low collision probability | No natural chronological order |
| UUID v7 | Contains a time component; more convenient for sorting and storage | Requires library/runtime support; does not replace business sequence |
| ULID | Compact representation; roughly sortable by time | Requires consistent generation and handling of ties at the same millisecond |
| Database-assigned ID | Easy to manage within one database | Can collide or be hard to merge across independent emitters without namespacing |
| `aggregateId + version` | Useful when each aggregate version emits strictly one event | Safe only when the business model guarantees uniqueness of this pair |

UUID v4 is a simple, popular choice for many applications. UUID v7 or ULID can be helpful when roughly time-ordered IDs are desired. Regardless of choice, the system must treat the ID as immutable once the event is created. Time-based ID ordering is not absolute proof of business order because clocks across machines can drift.

Under the CloudEvents specification, the `(source, id)` pair uniquely identifies an event within that source's scope. You can use a globally unique UUID, or ensure IDs are unique per source and use `(source, id)` as the deduplication key. Pick one clear rule and apply it consistently across all consumers.

### Generate ID once and keep it unchanged on retry

A common mistake is generating a new ID every time the publish method is called. If the application retries the entire operation after a timeout, the same business action can produce two different event IDs. Consumers will view them as two independent events and may apply the business side effect twice.

Distinguish retrying **the same event** from a client resending **the same command**. When a relay retries publishing, it must reuse the stored event with its original ID. When a client resends a create-order command after receiving no response, Order Service needs a `commandId` or idempotency key to determine whether the command was already executed; if it succeeded, return the prior result instead of creating a new order and a new event. Idempotency at the command boundary and deduplication at the consumer are two distinct layers.

The proper workflow is to construct the event alongside the business state transition, persist the event or envelope in an outbox, and then relay that record to Kafka. When the relay retries, it resends the exact same payload, `eventId`, `source`, and `occurredAt`.

```mermaid
sequenceDiagram
    participant API as Order Service
    participant DB as Database + Outbox
    participant Relay as Outbox Relay
    participant K as Kafka
    API->>DB: Save order + eventId + occurredAt in one transaction
    DB-->>API: Commit
    Relay->>DB: Read unsent outbox
    Relay->>K: Publish event
    K-->>Relay: Acknowledge
    Note over Relay,K: On retry, reuse the same event ID and payload
```

The outbox does not eliminate all duplicate sends by itself. It guarantees that business data and the intent to emit an event are saved in the same database transaction; the relay can still send duplicates, so consumers still require idempotency.

## 3. Source: origin of the event

`source` identifies the context or system that produced the event. For example:

- `urn:acme:orders`: bounded context managing orders;
- `urn:acme:payments`: bounded context managing payments;
- `urn:acme:inventory`: bounded context managing inventory.

Source lets consumers know who owns the event, aids data investigation, and distinguishes two origins that might emit the same event type. Two systems could both emit `CustomerUpdated`, yet their semantics and data ownership differ.

### Source is not a topic or broker

A topic is a transport and storage destination for records, whereas source is where the event originates in business terms. For example, `OrderCreated` might be stored in topic `orders.events`, mirrored to another topic, or forwarded through a relay. Changing topics does not change the event's origin.

Similarly, `source` should generally not be a hostname, IP address, pod name, or container ID. Those values change across deployments and autoscaling, while the business origin remains Order Service. If you need to know exactly which instance sent a record to Kafka, record publisher/producer instance details in separate operational metadata, such as a `producer-instance` header, rather than confusing it with the event's `source`.

If a relay or Kafka Connect forwards an event, preserve the original `source`. You can add metadata showing where or when the event was relayed, but do not overwrite `source` with the relay's name as that destroys event provenance.

### Source in CloudEvents

CloudEvents is a common specification for describing events across systems. Several core attributes:

| CloudEvents attribute | Meaning |
|---|---|
| `specversion` | CloudEvents specification version |
| `id` | Event ID, unique within `source` scope |
| `source` | URI-reference identifying the producing context |
| `type` | Event type, usually a namespaced and versioned name |
| `subject` | Subject entity the event relates to, if applicable |
| `time` | Time the event occurred, if applicable |
| `data` | Business content of the event |

Example CloudEvent in JSON:

```json
{
  "specversion": "1.0",
  "id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
  "source": "urn:acme:orders",
  "type": "com.acme.orders.order-created.v1",
  "subject": "orders/order-1042",
  "time": "2026-11-20T10:15:30Z",
  "datacontenttype": "application/json",
  "data": {
    "orderId": "order-1042",
    "total": 1250000,
    "currency": "VND"
  }
}
```

In this example, `id` identifies the occurrence, `source` identifies Order Service, `type` indicates the event is `OrderCreated`, `subject` points to the related order, and `time` represents business time. `data` holds the business payload. The Kafka topic is still configured separately in producers/consumers.

A `source` field in JSON is merely data declared by the producer. It does not by itself prove the producer is genuinely that system. Combine client authentication, TLS, and Kafka ACLs to restrict which services may write to a topic; at high-trust boundaries, signatures or additional provenance verification mechanisms may be necessary.

## 4. Occurred time: when the business event happened

`occurredAt` or the `time` attribute in CloudEvents represents when the business event actually occurred per domain definition. For `OrderCreated`, that may be when the order transitioned to accepted state and the event was recorded in the same business transaction.

Use an absolute instant independent of machine time zones. In Java, `Instant` is suitable for representing UTC instants. When serializing to JSON, use ISO 8601/RFC 3339 format with a `Z` suffix or explicit offset, such as `2026-11-20T10:15:30Z`.

Avoid sending time strings like `20/11/2026 17:15` without a time zone. The same string can be interpreted differently across regions. If business logic needs local date/time such as store opening hours, store the time zone or local rule explicitly; that is a different concept from an event's instant.

### Distinguishing time milestones

An event passing through a system can have multiple timestamps:

| Milestone | Meaning | Example |
|---|---|---|
| `occurredAt` / CloudEvents `time` | Business event occurred | Order accepted at 10:15:30Z |
| `publishedAt` | Application or relay executed publish | Outbox relay sent at 10:15:31Z |
| Kafka record timestamp | Record timestamp metadata per Kafka config | `CreateTime` or `LogAppendTime` |
| `processedAt` | Consumer started or finished processing | Payment Service processed at 10:15:34Z |

Do not overwrite `occurredAt` with retry time or relay publish time. If you need to measure wait times, store `publishedAt` separately, read the Kafka record timestamp, and record `processedAt` on the consumer. From there you can analyze latency from business occurrence to Kafka receipt and to consumer processing.

Kafka record timestamp can be `CreateTime` sent by the producer or `LogAppendTime` attached by the broker on append, depending on `message.timestamp.type`. The `occurredAt` field in the payload does not automatically synchronize with the Kafka record timestamp. If you need event time for Kafka Streams or time-processing pipelines, configure a timestamp extractor aligned with the business time field.

### Clocks and precision

Machines in a distributed system can experience clock drift. Time synchronization via NTP or an equivalent service reduces skew, though it does not create a perfect global clock. System clocks can also jump or be adjusted; therefore, timestamps are not a reliable sequencing mechanism.

Java `Instant` can represent nanosecond precision, whereas Kafka record timestamps use milliseconds. Higher representation precision does not mean the underlying clock is actually accurate to that granularity. Choose precision suited to the domain and avoid comparing close timestamps as proof of absolute ordering.

For late-arriving or replayed events, `occurredAt` can be older than when the consumer receives the record. This is not necessarily an error. Analytics systems need late-event policies, watermarks, or appropriate processing windows instead of dropping every event with an older timestamp.

## 5. Distinguishing event ID from related IDs

The following IDs often appear together yet play distinct roles:

| ID | Purpose | Example |
|---|---|---|
| `eventId` | Identify a specific event | `evt-1001` |
| `aggregateId` / `subject` | Identify a business entity | `order-1042` |
| `correlationId` | Group activities belonging to a request or workflow | `checkout-88` |
| `causationId` | Point to the event/command that directly caused the current event | `evt-1001` |
| `traceId` | Track technical path across services and spans | `trace-abc` |
| `commandId` | Identify an action request sent to a service | `cmd-55` |
| `aggregateVersion` | Version or sequence number of an aggregate | `order-1042` version `7` |

Example: `OrderCreated` has `eventId=evt-1001`, `aggregateId=order-1042`, `correlationId=checkout-88`. When Payment Service receives the event and emits `PaymentAuthorized`, the new event has `eventId=evt-2001`, `causationId=evt-1001`, and may keep `correlationId=checkout-88`. This makes it possible to recognize two distinct events belonging to the same workflow with a causal relationship.

`traceId` mainly serves technical tracing, whereas `correlationId` is a business workflow identifier. A system may map these two values to each other, but should not assume they always share the same lifecycle or scope.

## 6. Building an event envelope in Java/Spring Kafka

The following example uses a Java record to describe an event. `source` is a stable URI of the bounded context; `eventId` is generated once; `occurredAt` is obtained from `Clock` for testability:

```java
import java.net.URI;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

public record OrderCreatedEvent(
    String eventId,
    URI source,
    String eventType,
    Instant occurredAt,
    String orderId,
    long total,
    String currency,
    String correlationId,
    String causationId
) {}

public class OrderEventFactory {
    private final Clock clock;

    public OrderEventFactory(Clock clock) {
        this.clock = clock;
    }

    public OrderCreatedEvent create(
            String orderId,
            long total,
            String currency,
            String correlationId,
            String causationId) {
        return new OrderCreatedEvent(
            UUID.randomUUID().toString(),
            URI.create("urn:acme:orders"),
            "com.acme.orders.order-created.v1",
            Instant.now(clock),
            orderId,
            total,
            currency,
            correlationId,
            causationId
        );
    }
}
```

In this example, `total` uses `long` to keep the code concise; real monetary systems should choose an appropriate representation such as integers in minor units or `BigDecimal`, while explicitly specifying currency and scale.

The producer sends the event with `orderId` as the Kafka key so events of the same order are placed in the same partition:

```java
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, OrderCreatedEvent> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreatedEvent> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(OrderCreatedEvent event) {
        kafkaTemplate.send(
            "orders.events",
            event.orderId(),
            event
        );
    }
}
```

This publisher assumes the application has configured an appropriate serializer for `OrderCreatedEvent`. If you need to guarantee that the intent to emit an event is not lost when a database commit succeeds but Kafka publish fails, create the event and write to an outbox in the same database transaction; the relay reads the outbox and sends the stored event. Do not regenerate the ID or timestamp when the relay retries.

In applications using CloudEvents, you can use the CloudEvents SDK or a spec-compliant envelope to map `id`, `source`, `type`, `subject`, `time`, and `data`. Do not label a JSON envelope as CloudEvents if mandatory attributes are missing or formatted against the specification.

## 7. Consumer deduplication using event ID

A consumer can receive the same event multiple times due to retries, rebalances, or relay re-publishes. A common pattern is storing `(source, eventId)` in an inbox table with a unique constraint. Writing to the inbox and updating business state must occur within the same database transaction.

Example table schema:

```sql
CREATE TABLE processed_events (
    source      VARCHAR(300) NOT NULL,
    event_id    VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (source, event_id)
);
```

Conceptual processing flow:

1. Consumer receives the event and reads `source` and `eventId`.
2. Start a database transaction.
3. Attempt to insert `(source, eventId)` into the inbox.
4. If the pair already exists, treat this as a redelivery and do not repeat business side effects.
5. If the insert succeeds, apply business changes in the same transaction and commit.
6. Only after successful processing, commit the Kafka offset according to consumer policy.

If the inbox insert succeeds but the business update fails, the database transaction must roll back both. If the business update succeeds but the Kafka offset has not been committed, the record may be redelivered; the inbox detects the duplicate delivery. For calls to external systems such as payment gateways, a database transaction does not span HTTP calls; use provider idempotency keys, an outbox, or an appropriate recovery workflow.

Inbox retention must match the system's replay window. If Kafka retains events for 30 days while the inbox only keeps 7 days, a replay after 10 days could reapply business actions. For financial or non-repeatable effects, keep deduplication records long enough or enforce additional domain state checks.

## 8. Ordering: timestamps do not replace sequences

Absolute ordering cannot be inferred solely from `occurredAt`. Two services can have clock skew; two events can share the same timestamp; an earlier event can reach Kafka later due to retries or network conditions.

Kafka guarantees ordering within a single partition. If per-order ordering is needed, use `orderId` as the key and keep consumer processing sequential. To detect missing or out-of-order events, add `aggregateVersion` or an aggregate-issued sequence:

| Event | Aggregate | Version | Meaning |
|---|---|---:|---|
| `OrderCreated` | `order-1042` | 1 | Order created |
| `AddressChanged` | `order-1042` | 2 | Shipping address changed |
| `PaymentAuthorized` | `order-1042` | 3 | Payment authorized |

The consumer can check the next expected version. If it receives version 3 while currently at version 1, it knows version 2 is missing or delayed and can wait, retry, or request resynchronization per business rules. Version assignment must be consistent during aggregate updates, typically via optimistic locking or an equivalent transactional mechanism.

Timestamps remain useful for analytics, SLAs, and event-time windows, but business sequences or partition offsets are better suited for controlling order. An offset only represents append order within a partition and cannot replace aggregate version across the whole system.

## 9. Validating and protecting event metadata

Before publishing or processing an event, validate the contract:

- `eventId` is non-empty with acceptable format and length;
- `source` is a valid URI-reference per system convention and belongs to an allowed producer;
- `eventType` belongs to the published event catalog with a clear version;
- `occurredAt` parses as an instant and adheres to clock-skew policy;
- `subject` or `aggregateId` matches the payload;
- `correlationId` and `causationId` preserve proper relationships when present;
- payload is schema-compatible and contains no secrets or unnecessary personal data.

Do not reject an event merely because `occurredAt` is older than the consumer's current clock. It may be a valid late event or replay. If a timestamp lies too far in the future, alert or route to an inspection stream per clock-skew policy, while accounting for differences between clocks and business time.

`source` in the payload is not proof of authentication. Grant topic write permissions to the proper service principal, enable TLS and client authentication, and scope ACLs by topic and environment. If a producer can spoof another system's `source`, consumers cannot trust origin solely from the JSON field.

## 10. Common design mistakes

- **Generating a new event ID on each retry:** consumers cannot recognize two sends as the same event. Generate the ID once and persist it with the event/outbox.
- **Using aggregate ID as event ID:** an aggregate emits many events over its lifecycle. Use a distinct ID for each emission.
- **Using timestamp as ID:** timestamps do not guarantee uniqueness and clocks can drift across machines.
- **Using Kafka offset as event ID:** offsets are assigned only after writing and only have meaning within one topic-partition.
- **Using topic name as source:** a topic is a transport destination; source is the business origin.
- **Setting pod ID as source:** source changes across deployments and autoscaling, making provenance unstable.
- **Overwriting source during relay:** loses information about the original system that created the event.
- **Overwriting occurredAt on retry:** corrupts business time and renders latency measurements meaningless.
- **Using correlation ID for deduplication:** multiple valid events in the same workflow share a correlation ID.
- **Using timestamps to establish ordering:** partition keys and/or aggregate sequences are required for ordering guarantees.
- **Trusting self-declared source from producers:** client authentication and ACLs are needed to control who can write to a topic.

Good design keeps `eventId` immutable across all send attempts, maintains a stable `source` tied to business origin, and records `occurredAt` when the event actually happened. Combining these three fields with correlation/causation IDs, aggregate sequences, outbox, and inbox enables services to trace flows, prevent duplicate processing, and handle late-arriving events in a controlled manner.
