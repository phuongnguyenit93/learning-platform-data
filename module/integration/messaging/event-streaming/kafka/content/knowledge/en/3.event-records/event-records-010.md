# Designing immutable events and distinguishing events from commands

## Objectives

In an event streaming system, a message can represent either a request to be processed or a fact that has already happened. These two meanings determine how the message is named, published, routed, stored, and processed. Confusing a command with an event can cause consumers to execute an action multiple times or interpret an unaccepted request as a completed fact.

After this lesson, you will be able to:

- Distinguish commands from events based on business meaning and time of emission.
- Design immutable events with stable identity and sufficiently contextualized payloads.
- Distinguish `eventId`, `aggregateVersion`, and Kafka `offset`.
- Choose an event key to preserve ordering of events belonging to the same aggregate within a partition.
- Design evolvable schemas and consumers capable of handling duplicate messages.
- Explain how to publish events after business changes are committed, including when applications use both a database and Kafka.

## 1. Starting from a business scenario

Suppose a store exposes an API accepting order creation requests. When a customer clicks the place-order button, the application receives a `CreateOrder` request. The system checks the customer, products, inventory, and business rules. Only when the operation succeeds is the order created and the system has an `OrderCreated` event to notify other components.

The two messages are related yet not interchangeable:

- `CreateOrder` expresses what the caller wants the system to perform.
- `OrderCreated` expresses the fact that an order was successfully created.

```mermaid
sequenceDiagram
    participant Client as Client application
    participant App as Order service
    participant DB as Database
    participant K as Kafka
    participant B as Billing service
    Client->>App: CreateOrder (command)
    App->>App: Validate business rules
    alt Request valid
        App->>DB: Save order and outbox event
        DB-->>App: Commit
        App->>K: OrderCreated (event)
        K-->>B: OrderCreated
        App-->>Client: Order created successfully
    else Request invalid
        App-->>Client: Reject command / return error
    end
```

If the shipping address is invalid or a product is out of stock, the command may be rejected. In that case, `OrderCreated` must not be emitted, because that event asserts the order exists. A rejection result can be returned directly to the caller; if business logic requires notifying other systems asynchronously, the application can emit a separate event describing the rejection.

## 2. Distinguishing commands and events

| Aspect | Command | Event |
|---|---|---|
| Meaning | Requests an action | Records a fact that already occurred |
| Naming | Imperative verb: `CreateOrder`, `CancelOrder` | Past tense event: `OrderCreated`, `OrderCancelled` |
| Timing | Before the action is decided or executed | After the fact has occurred |
| Outcome | Can succeed, fail, or be rejected | Cannot reject an already recorded fact; consumers may react or ignore |
| Recipient | Typically one responsible handler | Can have multiple independent subscribers |
| Purpose | Drive behavior of a component | Announce facts so components coordinate |
| Examples | `ReserveInventory`, `CapturePayment` | `InventoryReserved`, `PaymentCaptured` |

Naming should reflect semantics, not just JSON structure or transport technology. `CreateOrder` remains a command even if sent over Kafka. `OrderCreated` remains an event even if delivered via an HTTP webhook. Kafka does not turn a message into an event; the business contract defines the message's meaning.

A command can be sent over a synchronous API, a queue, or a Kafka topic. If using Kafka to distribute commands, design the consumer group as a competing-consumer worker group: instances in the same group share processing of each record. Do not create multiple independent groups for the same command unless each group is meant to repeat the same action. For events, multiple services typically use separate consumer groups so each service receives its own copy of the event stream and maintains independent state.

Both commands and events can be modeled as immutable objects in Java. The key difference lies in business semantics: a command asks the system to change state; an event confirms a change or occurrence that has already happened. Thus, a structurally immutable `CreateOrderCommand` object is still not an event.

## 3. What does an immutable event mean?

An event describes a fact at the moment it occurred. Once an event has been published to subscribers, the producer must not silently change its meaning or alter the old payload to reflect current state. Consumers may already have read the event, persisted a copy, sent emails, or generated reconciliation records based on the original content. If past content changes, systems no longer share a consistent business history.

For example, `OrderCreated` records an order created with a total amount of 500,000 VND. Later, the system discovers shipping fees were miscalculated. Do not mutate the `OrderCreated` record to 520,000 VND. Emit a new event, such as `OrderShippingFeeCorrected` or `OrderAmountAdjusted`, carrying the order ID, adjustment amount, reason, and reference to related data. History then captures both the original event and the correction.

Immutability encompasses the following principles:

1. **Never rewrite published facts.** If business state changes later, emit a new event describing that change.
2. **Stable event identity.** An event retried or resent must retain the same `eventId`; do not mint a new ID just because the previous send lacked acknowledgment.
3. **Stable event semantics.** Do not repurpose `OrderCreated` for a different business process or change the meaning of existing fields without a compatibility strategy.
4. **Data describes the moment of occurrence.** Do not use old events as a live snapshot of current database state.
5. **Every correction leaves a trail.** Record adjustment, cancellation, or compensation events so subscribers can update their state.

### Event immutability and Kafka storage lifecycle

Kafka appends records sequentially to partition logs; applications do not update old records in place like updating a database row. Still, do not infer that every record is stored forever. Retention policies can delete old records by time or size. Compacted topics can keep only the latest value per key and drop older records for that key; tombstones can also mark key deletion in a compacted log.

Therefore, immutability is a commitment regarding event meaning and how producers publish data. It does not mean Kafka is an indefinite historical archive. If business requirements demand full history for auditing or state reconstruction, design retention, long-term storage, backups, and access controls appropriately.

Event streaming is also not automatically synonymous with event sourcing. In event streaming, events are typically emitted for system integration and building projections; topics can have finite retention or compaction. Event sourcing uses an event store as the source of truth to rebuild aggregate state, requiring complete history and well-defined replay rules. Clarify the goal before selecting storage policies.

## 4. Designing the event contract

An event contract needs to answer: what happened, to which business entity, when did it happen, which state version is it, and what data do subscribers need to react? Metadata can live in an envelope wrapping the business payload.

### 4.1. Commonly used fields

| Field | Role | Note |
|---|---|---|
| `eventId` | Unique identifier of the event | Keep unchanged on retry or replay of the same event |
| `eventType` | Event type name, e.g., `OrderCreated` | Use stable, business-meaningful names |
| `schemaVersion` | Contract structure version | Not the offset or aggregate version |
| `occurredAt` | Business occurrence time | Distinguish from when the broker recorded the record |
| `aggregateType` | Type of entity owning the event | E.g., `Order` or `Payment` |
| `aggregateId` | Aggregate identifier | Commonly used as Kafka record key |
| `aggregateVersion` | Incrementing version of aggregate after change | Helps detect missing, duplicate, or out-of-order aggregate events |
| `data` | Payload describing the event | Contains only data needed to understand the fact and fulfill the contract |

Example `OrderCreated` event in JSON:

```json
{
  "eventId": "b56d7f2a-3c73-4f75-9b47-cf81b0a46a19",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-20T08:15:30Z",
  "aggregateType": "Order",
  "aggregateId": "ORD-2026-001",
  "aggregateVersion": 1,
  "data": {
    "orderId": "ORD-2026-001",
    "customerId": "CUS-018",
    "currency": "VND",
    "totalAmount": 1250000
  }
}
```

`eventId` is the business identity of the event. `aggregateVersion` indicates the sequence of changes to an order. Kafka `offset` indicates the record's position within a specific partition. These three fields solve three distinct problems and cannot substitute for one another.

### 4.2. Event ID, aggregate version, and Kafka offset

| Value | Scope | Used to |
|---|---|---|
| `eventId` | Event identity across delivery attempts | Deduplicate, trace, and correlate the same event |
| `aggregateVersion` | One aggregate, e.g., one `orderId` | Validate aggregate change sequence and detect missing versions |
| `(topic, partition, offset)` | Position in a Kafka partition | Resume consumer, reread log, and locate records |

Suppose `OrderCreated` has `eventId=E-100`, written at `orders.events-2` offset `41`. When the producer resends the same event due to a lost acknowledgment, Kafka may write another record at offset `42` while the payload still carries `eventId=E-100`. Consumers use offset to track read progress, and use event ID to recognize that this is the same business event.

Offsets only increase within a single partition, not as a topic-wide sequence number. Never use offset as an event ID or compare offsets between two partitions to infer business order. Likewise, `occurredAt` can collide or drift due to machine clocks; timestamps do not replace version or offset.

### 4.3. Keys and event ordering

If events of the same order must be processed sequentially, use `aggregateId` as the record key. For example, `OrderCreated`, `OrderPaid`, and `OrderCancelled` for `ORD-2026-001` all use key `ORD-2026-001`. With a consistent partitioning strategy and stable partition count, records sharing the same key route to the same partition, where Kafka preserves append order.

Kafka only guarantees order within one partition. It creates no global ordering across multiple partitions. If the partition count increases, the key-to-partition mapping can change; evaluate ordering impact when scaling topics with strict ordering requirements. Consumers should inspect `aggregateVersion` when business order is critical rather than relying solely on timestamps.

### 4.4. Meaningful payload without bloat

An event should contain the data subscribers need to understand the fact without calling back to the producer for every field. For instance, `PaymentCaptured` should include `paymentId`, `orderId`, amount, currency, and transaction reference. However, do not attach the entire customer profile, cart history, and unrelated data merely because they happen to sit in memory.

Avoid two extremes:

- Events carrying only an ID, forcing every consumer to synchronously call the emitting service to fetch missing data. This creates runtime coupling and makes replay difficult when the source service changes or goes down.
- Events embedding an entire database entity or a large object tightly coupled to the service's internal structure. This leaks implementation details, bloats payloads, and makes database changes break subscribers.

Publish the necessary business facts, use IDs to link to related entities, and limit sensitive data. If an event contains personal information, clearly define usage purpose, retention duration, access permissions, and deletion/anonymization requirements.

## 5. Representing commands and events in Java

Java `record` is well suited for modeling message contracts because components are explicitly declared with no setters. However, records are only shallowly immutable: if a component references a mutable `List`, callers can still modify the list contents. Copy collections in the constructor and prefer immutable types.

The following example uses Java 17 or newer:

```java
import java.util.List;
import java.util.Objects;
import java.util.UUID;
import java.time.Instant;

public record OrderLine(
        String productId,
        int quantity,
        long unitPriceVnd
) {
    public OrderLine {
        Objects.requireNonNull(productId, "productId");
        if (quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}

// Command: request to create an order.
public record CreateOrderCommand(
        UUID commandId,
        String orderId,
        String customerId,
        List<OrderLine> lines
) {
    public CreateOrderCommand {
        Objects.requireNonNull(commandId, "commandId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must have at least one line");
        }
    }
}

// Event payload: confirms an order has been created.
public record OrderCreated(
        String orderId,
        String customerId,
        List<OrderLine> lines,
        long totalAmountVnd
) {
    public OrderCreated {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        lines = List.copyOf(lines);
        if (totalAmountVnd < 0) {
            throw new IllegalArgumentException("totalAmountVnd must not be negative");
        }
    }
}

// Envelope holding shared metadata across event types.
public record EventEnvelope<T>(
        UUID eventId,
        String eventType,
        int schemaVersion,
        Instant occurredAt,
        String aggregateType,
        String aggregateId,
        long aggregateVersion,
        T data
) {
    public EventEnvelope {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(eventType, "eventType");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(aggregateType, "aggregateType");
        Objects.requireNonNull(aggregateId, "aggregateId");
        Objects.requireNonNull(data, "data");
        if (schemaVersion < 1 || aggregateVersion < 1) {
            throw new IllegalArgumentException("Versions must be positive");
        }
    }
}
```

`CreateOrderCommand` includes `commandId` so the application can recognize duplicate requests. `OrderCreated` describes the business outcome. Both types can share `OrderLine`, but avoid sharing a single generic class with `status`, `action`, or `isCommand` fields to represent every message intent.

The handler processes the command and creates the event after validating business rules. Condensed example:

```java
public OrderCreated handle(CreateOrderCommand command) {
    // In a real application, verify orderId does not yet exist,
    // customer permissions, and business rules here.
    long total = command.lines().stream()
            .mapToLong(line -> Math.multiplyExact(
                    line.unitPriceVnd(), line.quantity()))
            .reduce(0L, Math::addExact);

    return new OrderCreated(
            command.orderId(),
            command.customerId(),
            command.lines(),
            total
    );
}
```

This snippet illustrates translating a request into an event. In a real application, the handler must also persist aggregate state, guard against duplicate `commandId`, and publish the event only when business changes are committed. `aggregateVersion` in the envelope must come from the aggregate's actual post-commit version, not a hardcoded constant across all events.

## 6. Publishing events to Kafka with Spring Kafka

Suppose the application has constructed `EventEnvelope<OrderCreated>` after successful processing. You can serialize the envelope to JSON and send it to topic `orders.events`. Use `aggregateId` as the key so events for the same order go to the same partition.

```java
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;
    private final ObjectMapper objectMapper;

    public OrderEventPublisher(
            KafkaTemplate<String, String> kafkaTemplate,
            ObjectMapper objectMapper
    ) {
        this.kafkaTemplate = kafkaTemplate;
        this.objectMapper = objectMapper;
    }

    public void publish(EventEnvelope<OrderCreated> event)
            throws JsonProcessingException {
        String json = objectMapper.writeValueAsString(event);

        kafkaTemplate.send(
                "orders.events",
                event.aggregateId(),
                json
        );
    }
}
```

This example assumes the producer has configured key/value serializers compatible with `String`. In real applications, monitor asynchronous send results, log errors with correlation/event IDs, and maintain a clear retry policy. When retrying the same event, resend the exact same `eventId` and payload.

### Avoiding dual-write bugs with Transactional Outbox

A common mistake is writing an order to the database and then sending an event to Kafka as two independent operations. If the database commits successfully but the application stops before sending to Kafka, the order exists while subscribers never receive the event. If Kafka sends first and the database rolls back, subscribers receive notification of an order that was never created.

Transactional Outbox closes this gap by writing business state and an outbox row in the same database transaction:

1. The transaction saves the order and the event to be published in an outbox table.
2. A publisher reads unsent outbox rows and publishes them to Kafka.
3. After Kafka acknowledges, the publisher marks the outbox row as sent.
4. If the publisher stops after Kafka receives the event but before updating outbox status, the event may be resent. Consumers still need idempotency based on `eventId`.

The outbox guarantees that business changes and emission intent are atomically persisted in the database. It does not by itself turn the entire flow into end-to-end exactly-once; producers and consumers must still handle retries, duplicates, and step failures.

## 7. Handling events on the consumer

A single event can interest multiple services. For example, upon receiving `OrderCreated`:

- Billing service prepares accounts receivable.
- Notification service sends a confirmation email.
- Analytics service updates order metrics.
- Fulfillment service begins shipment preparation.

Each service uses a separate consumer group when it needs to receive the entire stream. Instances within the same group share partitions to scale processing capacity. One service having processed an event does not mean other services have processed it.

Consumers should be designed idempotently. A common pattern is saving the processed `eventId` in the same transaction as updating the projection:

```java
@KafkaListener(topics = "orders.events", groupId = "billing-projection")
public void onOrderCreated(String json) throws JsonProcessingException {
    EventEnvelope<OrderCreated> event = objectMapper.readValue(
            json,
            new TypeReference<EventEnvelope<OrderCreated>>() {}
    );

    transactionTemplate.executeWithoutResult(status -> {
        if (processedEventRepository.existsById(event.eventId())) {
            return; // This event was already applied previously.
        }

        billingProjection.apply(event.data());
        processedEventRepository.save(event.eventId());
    });
}
```

In this example, updating the projection and saving the processed `eventId` must reside in the same database transaction. If you only save the processed marker before updating the projection, a failure between the two steps can lose the business effect. If you update the projection first without recording the marker, redelivery can apply the effect a second time. Configure acknowledgment/offset commit so records are acknowledged only after successful processing; on failure, retry or route errors to a dead-letter topic per system policy.

For per-aggregate events, consumers can inspect `aggregateVersion`:

- Version equals next expected version: apply the event.
- Version is less than or equal to the already applied version: event may be a duplicate or late arrival; check `eventId` and replay policy.
- Version skips ahead: a prior event may be missing; pause that aggregate, retry, backfill, or raise an alert depending on business requirements.

Not every consumer needs to store projection versions, but streams requiring strict business ordering should have a way to detect gaps and handle out-of-order events.

## 8. Evolving schemas while keeping contracts stable

Events are consumed by multiple services, so schema changes must be managed like public API changes. A new producer version may be deployed while older consumers are still running or not yet upgraded.

Common principles:

- Prefer adding optional fields with default values or clear handling rules.
- Never change the meaning of existing fields or alter data types in a way older consumers cannot read.
- When removing fields, follow a compatibility deprecation path: mark deprecated, monitor subscribers, and only remove in an appropriate version.
- Never reuse an old field name for a new meaning.
- Manage schemas using JSON Schema, Avro, or Protobuf, and use a Schema Registry if centralized compatibility enforcement is needed.
- Distinguish `schemaVersion` from `aggregateVersion`: schema version describes message structure; aggregate version describes change sequence of a business entity.

For example, the initial version of `OrderCreated` has `orderId`, `customerId`, and `totalAmount`. A later version adds an optional `salesChannel`. Older consumers can ignore the new field; newer consumers can handle a missing value using an agreed default. If `totalAmount` were changed from a VND integer to a free-form currency string without migration, consumers could misparse or miscalculate.

One event type should describe one meaningful fact. Do not use a single `OrderUpdated` name for all unrelated changes if subscribers need to know precisely what happened. Specific names like `OrderAddressChanged`, `OrderItemAdded`, or `OrderCancelled` help consumers react accurately and make contracts easier to understand.

## 9. Common design mistakes

| Mistake | Consequence | Better design |
|---|---|---|
| Emitting `OrderCreated` immediately upon receiving `CreateOrder` | Subscribers assume the order exists even though the command may fail | Emit the event only after order creation succeeds and commits |
| Using command names as event names | Consumers cannot tell whether a message is a request or a fact | Name commands imperatively, events as past facts |
| Editing old event payloads when data changes | Subscribers hold inconsistent histories | Emit a new adjustment or compensating event |
| Using Kafka offset as event ID | Retries get new offsets, failing duplicate detection | Use a stable `eventId` and reserve offset for read position |
| Using timestamps to guarantee aggregate order | Clock skew or identical timestamps | Use aggregate key, partition order, and `aggregateVersion` |
| Letting every service process the same command across multiple groups | A single request may be executed multiple times | Route commands to one logical handler; use events to fan out outcomes |
| Assuming consumers receive messages only once | Retries/rebalances cause duplicate business effects | Use idempotency keys and persist processed markers atomically with data updates |
| Events carry only IDs and force consumers to call back to producer | Increases coupling, availability dependency, and hinders replay | Include essential business data in the payload |
| Events embed entire internal database entities | Bloated contracts, leaked DB model, hard to evolve | Publish small, stable payloads in business terms |
| Treating topics as permanent historical archives | Retention or compaction can drop old records | Design storage and archiving policies per replay/audit needs |

## 10. Checklist before publishing an event

Before putting an event contract into use, check:

- [ ] Event name describes a fact that already happened and follows consistent naming.
- [ ] Event is emitted only after the corresponding business change succeeds.
- [ ] `eventId` is unique, stable across retries, and usable for deduplication.
- [ ] Payload provides enough context for subscribers without copying the whole database entity.
- [ ] `occurredAt`, `aggregateId`, and `aggregateVersion` have clear semantics and generation rules.
- [ ] Kafka key matches ordering requirements; events of the same aggregate route consistently.
- [ ] Schema has compatibility rules and consumers handle optional fields.
- [ ] Producer has retries/observability; consumer has idempotency and error handling.
- [ ] Retention/compaction policies align with replay, audit, and storage requirements.
- [ ] Sensitive data is minimized and protected per system requirements.

## 11. Self-check questions

1. Why is `CreateOrder` a command whereas `OrderCreated` is an event even if both messages contain the same `orderId`?
2. If a command is rejected due to out-of-stock inventory, which event must not be emitted? When is a separate rejection event needed?
3. Why should a published event's payload not be mutated? Describe how to record an adjustment to an order's total amount.
4. How do `eventId`, `aggregateVersion`, and Kafka `offset` differ in scope and purpose?
5. Why does using `aggregateId` as the Kafka key preserve ordering for events of the same aggregate? What ordering does Kafka not guarantee?
6. Why might a Java `record` containing a `List` not be immutable? How does `List.copyOf` help solve this?
7. If a database commit succeeds but the producer stops before publishing the event, how does Transactional Outbox bridge that gap?
8. Why should a consumer persist the processed `eventId` marker in the same transaction as updating its projection?
9. How do retention and log compaction affect using a topic as long-term event history?
10. How can an event contract add new fields while minimizing the risk of breaking older consumers?

## References

- [Apache Kafka — Documentation](https://kafka.apache.org/documentation/): concepts of records, topics, partitions, keys, offsets, consumer groups, and log compaction.
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/): producer/consumer configuration, `KafkaTemplate`, listeners, acknowledgments, and error handling.
- [CloudEvents Specification](https://github.com/cloudevents/spec): reference for standardizing metadata such as event ID, source, type, subject, and time in event envelopes.

> This lesson focuses on designing event contracts in Kafka systems. Examples omit authentication, authorization, serializer configuration, and database implementation details to highlight the boundary between commands, events, and published data.
