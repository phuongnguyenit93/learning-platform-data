# Fact Events, Notification Events, and Event-Carried Data

In event-driven architecture, an event describes something that happened in the system. However, deciding what business fact an event states and how much data it carries are two distinct design decisions. An event can simply notify consumers that an order changed so they query details themselves; or it can carry a snapshot of required data so consumers can process it without calling back to the originating service.

With Apache Kafka, these decisions affect event contracts, coupling between services, replayability, latency, consistency, and storage costs. This lesson belongs to the application design section of the KAFKA module and focuses on choosing between fact events, notification events, and event-carried data in Java/Spring Kafka systems.

## 1. Learning Objectives

After this lesson, you can:

- Explain an event as a business fact that occurred and distinguish events from commands.
- Differentiate the business semantics of a fact event from payload designs like notifications or event-carried state transfer.
- Choose minimal data, snapshot data, or delta data to carry in an event.
- Understand how payloads impact coupling, replay, consistency, privacy, retention, and throughput.
- Design envelopes, event IDs, aggregate IDs, versions, timestamps, and correlation metadata.
- Build evolvable event contracts with schema compatibility.
- Implement event publishing and consumption examples using Java/Spring Kafka.
- Avoid pitfalls such as emitting meaningless CRUD notifications, sending oversized payloads, or forcing consumers to make synchronous API calls for every event.

## 2. Events Are Facts That Happened

An event is a message describing something that happened at a point in time. Event names usually use the past tense or express an established state, for example:

- `OrderCreated`: an order has been created.
- `PaymentAuthorized`: a payment has been authorized.
- `InventoryReserved`: inventory has been reserved.
- `ShipmentDispatched`: a shipment has been handed over for delivery.
- `CustomerAddressChanged`: a customer's address has changed.

A good event has clear semantics. Readers can understand what occurred, which business entity was involved, and which issuing system is responsible for that fact.

Events differ from commands:

| Characteristic | Event | Command |
|---|---|---|
| Meaning | Describes something that already happened | Requests an action to happen |
| Timing | The occurrence is already established | The action may succeed or fail in the future |
| Naming | Past tense: `OrderCreated` | Imperative: `CreateOrder` |
| Recipients | Can have many independent consumers | Usually has a single responsible handler |
| Outcome | Cannot undo an event that happened; can emit compensating or new events | Handler returns accepted, rejected, or error |

For example, `ReserveInventory` is a command requesting stock reservation. After Inventory Service processes it successfully, it emits `InventoryReserved`. If stock is insufficient, it may return a rejection or emit an event such as `InventoryReservationRejected`, depending on the communication contract.

Do not name a command as though the action has already completed. Emitting `PaymentCompleted` before payment is confirmed can drive consumers into an invalid state.

## 3. Fact Events: Defining the Business Fact

A fact event expresses a meaningful fact within the business domain. It is typically tied to an aggregate or entity, carrying an identifier, timestamp, and version so consumers understand the event's position in the object's lifecycle.

Examples:

~~~text
OrderCreated
PaymentAuthorized
OrderCancelled
RefundIssued
~~~

These events do not merely state that a database record changed. They convey business semantics that multiple consumers can use for different purposes.

### 3.1. Fact Events Are Not Copies of Table Names and CRUD Operations

An event like `OrderRowUpdated` or `CustomerTableChanged` usually reflects database implementation details rather than business meaning. Consumers are forced to infer why the row changed and what the new state implies.

Comparison:

| CRUD-Oriented Event | Semantically Rich Fact Event |
|---|---|
| `orders_updated` | `OrderAddressChanged` |
| `payment_status_update` | `PaymentAuthorized` |
| `inventory_row_changed` | `InventoryReserved` |
| `customer_deleted` | `CustomerAccountClosed` |

Not every event emitted from CDC is wrong. CDC is useful for data synchronization or building read models. Yet when consumers need business meaning, translating change records into domain events makes contracts far clearer.

### 3.2. Fact Events Are Semantically Immutable

A published event should be treated as a historical fact. If an order is created and later cancelled, do not mutate `OrderCreated` into `OrderCancelled`. Emit a new `OrderCancelled` event to represent the new occurrence.

Consumers can construct current state by applying fact events sequentially. This makes replay and auditing easier to reason about, provided events have stable schemas and suitable historical processing logic.

Semantic immutability does not mean no payload field can ever be corrected in any storage system. It means not altering the interpretation of an already published event. When erroneous data is discovered, design correction events, compensating events, or audited adjustment workflows.

### 3.3. One Event Can Serve Many Consumers

Suppose Order Service emits `OrderCreated`. Consumers might:

- Inventory Service reserves stock.
- Payment Service initiates the payment workflow.
- Notification Service sends a confirmation email.
- Analytics Service updates sales metrics.
- Fraud Detection evaluates risk.

Each consumer group reads the topic independently. The producer does not need to know how each consumer uses the event. What matters is that the event contract accurately expresses the fact and supplies enough data for supported consumers.

~~~mermaid
flowchart LR
    O["Order Service"] --> E[("Topic: order-events")]
    E --> I["Inventory group"]
    E --> P["Payment group"]
    E --> N["Notification group"]
    E --> A["Analytics group"]
    I --> IDB[("Inventory DB")]
    P --> PDB[("Payment DB")]
    N --> Mail["Email provider"]
    A --> WH[("Data warehouse")]
~~~

## 4. Notification Events: Telling Consumers Something Happened

A notification event is an event design carrying a small amount of data, primarily notifying consumers that an event occurred and supplying the identifier or reference needed to fetch details from the authoritative source.

For example, Order Service emits a notification:

~~~json
{
  "eventId": "evt-7f2a",
  "eventType": "OrderCreated",
  "aggregateId": "ORD-900",
  "occurredAt": "2026-11-20T09:30:00Z",
  "aggregateVersion": 1
}
~~~

Upon receiving the notification, a consumer calls Order Service or reads an appropriate query API to retrieve order details.

A notification event can still be a fact event. The difference lies in payload design: the event carries business meaning, while detailed data remains at the source and consumers fetch it when needed.

### 4.1. Notification Event Processing Flow

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant K as Kafka
    participant C as Inventory Service
    participant API as Order Query API
    participant DB as Order Database

    O->>DB: Commit order
    O->>K: Publish OrderCreated notification
    K-->>C: Deliver notification
    C->>API: GET /orders/ORD-900
    API->>DB: Read order details
    DB-->>API: Order snapshot
    API-->>C: Return details
    C->>C: Process inventory reservation
~~~

Consumers receive detailed data only after calling the source. This works well when payloads are large, data is sensitive, or consumers only occasionally need full details.

### 4.2. Advantages

- Small payloads reduce Kafka storage and bandwidth usage.
- Detailed source data stays within the owning service.
- Avoids copying excessive personal or sensitive data across multiple topics.
- Consumers fetch only the fields they need.
- Changes to detailed fields do not automatically require modifying the event contract.

### 4.3. Limitations and Risks

Notification events introduce runtime dependencies on the producer's API or data source:

- Consumers must have access permissions and handle authentication/authorization.
- The producer service can become overloaded when many consumers query simultaneously.
- A slow or unavailable API stalls consumers even while Kafka remains healthy.
- Consumers might receive the notification and query too early, before data propagates to a read replica or read model.
- When replaying old events, the API typically returns current state rather than the snapshot at the time the event occurred.
- Multiple consumers can trigger a fan-out request storm against the source.

That final point about replay is critical. If a consumer processes a three-month-old `OrderAddressChanged` event and calls the API for the order, the API may return today's address. Consumers cannot reconstruct historical point-in-time state solely from minimal notifications.

### 4.4. When Are Notification Events Appropriate?

Choose notification events when:

- Consumers only need to know a change occurred and usually want the latest state.
- Detailed data is large or sensitive and should not be replicated across many topics.
- The source exposes a stable, adequately provisioned API with clear access controls.
- Replay does not require reconstructing exact historical snapshots.
- Consumers can tolerate latency and failures when calling the source.

If consumers need exact history or must operate independently when the producer service is down, minimal notifications may fall short.

## 5. Event-Carried State Transfer: Carrying Needed Data with the Event

Event-carried state transfer is an event design that includes a snapshot or enough data for consumers to update their own state without calling back to the producer on every event.

Example of `OrderCreated` carrying necessary fields:

~~~json
{
  "eventId": "evt-7f2a",
  "eventType": "OrderCreated",
  "occurredAt": "2026-11-20T09:30:00Z",
  "aggregate": {
    "type": "Order",
    "id": "ORD-900",
    "version": 1
  },
  "data": {
    "customerId": "CUS-102",
    "currency": "VND",
    "totalAmount": 1250000,
    "items": [
      {
        "productId": "SKU-01",
        "quantity": 2,
        "unitPrice": 500000
      },
      {
        "productId": "SKU-07",
        "quantity": 1,
        "unitPrice": 250000
      }
    ],
    "shippingAddress": {
      "provinceCode": "79",
      "districtCode": "760",
      "addressLine": "..."
    }
  }
}
~~~

Consumers can use this snapshot to build a read model or start a workflow without calling Order Service for individual fields.

### 5.1. Advantages

- Consumers have minimal runtime dependence on producer APIs during processing.
- Data can be replayed to rebuild projections if payloads contain sufficient information.
- Reduces synchronous requests between services.
- Consumers can maintain local read models tailored to their own query patterns.
- Kafka serves as a change distribution channel, decoupling producer and consumer availability in time.

### 5.2. Limitations and Risks

- Larger payloads increase network traffic, disk usage, replication traffic, and retention costs.
- Data is copied across multiple consumers or topics; access control and sensitive data governance are required.
- Schemas become long-lived contracts between the producer and many consumers.
- Consumers must understand snapshots/versions and handle late or out-of-order events.
- Carrying unnecessary fields can couple consumers to internal producer changes.
- A snapshot is not automatically the current source of truth; it describes state as of when the event was created.

### 5.3. When Is Event-Carried Data Appropriate?

Choose event-carried state transfer when:

- Consumers must process independently without calling back to the producer.
- Multiple consumers need the same core dataset.
- Replay is needed to rebuild projections or caches.
- Source APIs may be unavailable while consumers are processing.
- Payload sizes are manageable and the data is permitted to be shared.

Never dump an entire object graph or database entity simply because a serializer can turn it into JSON. Select fields based on consumer needs and published business contracts.

## 6. Distinguishing Three Dimensions: Fact, Notification Style, and Carried Data

Fact events, notification events, and event-carried state transfer are not three mutually exclusive categories on the same axis.

- **Fact event** answers: what business fact occurred?
- **Notification event** answers: what do consumers need to learn happened so they can fetch data themselves?
- **Event-carried state transfer** answers: what data does the event carry so consumers can process on their own?

A fact event can be implemented as either a notification or event-carried state transfer. Keeping this clear prevents confusing event semantics with payload size.

| Design | Semantics | Payload | What Do Consumers Typically Do? |
|---|---|---|---|
| Notification-style fact event | Business fact occurred | ID, event type, version, timestamp, and reference | Call API or data source to fetch details |
| State-carrying fact event | Business fact occurred | Snapshot or sufficient data for consumers | Process directly and update read models |
| Technical change notification | A row or resource changed | Primary key, operation, change metadata | Query source or apply change record |
| Semantically rich domain event | A business transition occurred | Data defined by business contract | React according to business meaning |

There is no rule stating event-carried state must contain the entire aggregate state. You can carry a curated partial snapshot as long as the contract clearly defines what those fields mean.

## 7. Choosing Which Data to Carry in an Event

Start from known consumers and supported use cases. Never start by serializing an entire database entity.

### 7.1. Identity and Metadata

Events typically need common envelope fields:

| Field | Purpose |
|---|---|
| `eventId` | Unique identifier of one event emission, supporting deduplication and tracing |
| `eventType` | Event type name, e.g., `OrderCreated` |
| `occurredAt` | Time the event occurred according to the source clock |
| `aggregateId` | Identifier of the associated business entity |
| `aggregateVersion` | Version or sequence number of the aggregate after the change |
| `producer` or `source` | Service emitting the event |
| `correlationId` | Links the event to a broader request or business flow |
| `causationId` | References the command/event that led to the current event |
| `traceparent` | Trace context for distributed tracing correlation |

Not every event requires every field. Define an organization-wide envelope standard and avoid redundant or unused metadata.

### 7.2. Business Data

Carry only fields meaningful to consumers or required to interpret the fact.

For example, `PaymentAuthorized` might carry:

~~~json
{
  "eventId": "evt-pay-884",
  "eventType": "PaymentAuthorized",
  "occurredAt": "2026-11-20T09:32:10Z",
  "aggregateId": "PAY-884",
  "aggregateVersion": 3,
  "data": {
    "orderId": "ORD-900",
    "authorizedAmount": 1250000,
    "currency": "VND",
    "paymentMethodType": "CARD",
    "authorizationReference": "AUTH-73A"
  }
}
~~~

Consumers may need `orderId`, amount, and `currency` to update projections. They do not need full card numbers, CVVs, secret tokens, or complete customer profiles. Never put sensitive payment data into events merely for one consumer's convenience.

### 7.3. Snapshot vs. Delta Events

Two common data shapes exist:

- **Snapshot event:** carries state or partial state as of when the event occurred.
- **Delta event:** carries the change that took place, such as `quantityChangedBy=-2` or `shippingAddressChanged`.

Snapshot example:

~~~json
{
  "eventType": "InventoryLevelChanged",
  "aggregateId": "SKU-01",
  "aggregateVersion": 18,
  "data": {
    "availableQuantity": 42,
    "reservedQuantity": 8
  }
}
~~~

Delta example:

~~~json
{
  "eventType": "InventoryReserved",
  "aggregateId": "SKU-01",
  "aggregateVersion": 18,
  "data": {
    "reservationId": "RSV-31",
    "orderId": "ORD-900",
    "quantity": 2
  }
}
~~~

Snapshots are convenient for consumers wanting the latest state and updating projections directly. Deltas are rich in business semantics and support reconstructing change sequences, though consumers must handle ordering strictly and start from a valid initial state.

An `InventoryReserved` event is a business fact. It can carry the reserved quantity delta, or also include an inventory snapshot after the change. Make explicit which fields represent the fact and which represent reference state at emission time.

## 8. Designing Envelopes and Event Contracts

An event contract should separate shared metadata from the business payload. This gives services a uniform way to inspect messages while allowing payloads to vary per event type.

JSON envelope example:

~~~json
{
  "specVersion": "1.0",
  "eventId": "evt-7f2a",
  "eventType": "OrderCreated",
  "source": "order-service",
  "occurredAt": "2026-11-20T09:30:00Z",
  "aggregate": {
    "type": "Order",
    "id": "ORD-900",
    "version": 1
  },
  "correlationId": "req-5c10",
  "causationId": "cmd-4b22",
  "data": {
    "customerId": "CUS-102",
    "currency": "VND",
    "totalAmount": 1250000
  }
}
~~~

Metadata can live in the JSON payload or in Kafka record headers for certain technical fields. Whichever you choose, standardize it clearly so consumers never have to guess. The Kafka key should normally hold the partitioning identifier, such as `aggregateId`, when per-aggregate ordering is needed.

### 8.1. Event ID and Deduplication

`eventId` identifies a single event emission. Consumers can record processed event IDs in an inbox or deduplication table within the same transaction as business updates.

Do not use `aggregateId` alone as an event ID because a single aggregate emits many events. Nor should you rely solely on a payload hash: two distinct business occurrences can have identical payloads.

When a producer retries the same batch within a producer session, Kafka idempotence prevents protocol-level retry duplicates. Event IDs remain essential when events are re-emitted across new producer sessions, ingested from external sources, or deduplicated at the business layer.

### 8.2. Aggregate Version and Ordering

`aggregateVersion` or a business sequence number helps consumers track ordering and detect missing or late events.

Example:

~~~text
Order ORD-900
  version 1: OrderCreated
  version 2: PaymentAuthorized
  version 3: OrderPacked
  version 4: OrderShipped
~~~

Producers should use `aggregateId` as the Kafka key so an aggregate's events map consistently to one partition. Consumers can check expected versions before applying events.

Version does not replace the Kafka offset. An offset is a record's position in a partition; `aggregateVersion` is the change order of a business entity. One partition holds events for many aggregates, each with its own version sequence.

### 8.3. Timestamps

`occurredAt` should reflect when the business event happened at the source. The Kafka record timestamp can be producer-supplied `CreateTime` or broker-assigned `LogAppendTime`, depending on topic/broker configuration.

Do not use timestamps as the sole proof of ordering. Clocks across machines can skew; two events from different producers may have timestamps that do not match append order. When per-aggregate ordering is required, rely on partition ordering and version/sequence numbers.

## 9. Schema Governance and Event Evolution

An event contract is an interface between producers and consumers. A payload change can affect many services deployed at different times.

Key principles:

- New fields should have defaults or defined handling rules when absent.
- Avoid changing the meaning or data type of fields currently used by consumers.
- Do not remove fields immediately after producers stop populating them; older consumers may still expect them.
- Explicitly define nullability, defaults, enums, and units of measure.
- Use versioning strategically; avoid creating a new version for every minor addition when the schema format supports compatibility.
- Test producers against both old and new consumers before rollout.
- Enforce schema compatibility with Schema Registry or an equivalent contract-checking tool.

JSON is readable and convenient early on. Avro, Protobuf, or JSON Schema fit well when explicit schemas, compatibility checks, and serialization efficiency matter. The choice depends on your ecosystem, tooling, and schema governance model.

### 9.1. Schema Evolution Example

Initial version of `OrderCreated`:

~~~json
{
  "eventType": "OrderCreated",
  "data": {
    "orderId": "ORD-900",
    "totalAmount": 1250000
  }
}
~~~

Later, the producer adds `currency`:

~~~json
{
  "eventType": "OrderCreated",
  "data": {
    "orderId": "ORD-900",
    "totalAmount": 1250000,
    "currency": "VND"
  }
}
~~~

Older consumers must continue working when `currency` is absent. If consumers default all amounts to VND, document that rule in the contract or supply a safe default. If currency cannot be determined safely, plan a migration rather than guessing silently.

## 10. Sensitive Data, Security, and Privacy

Events are retained according to retention policies, read by multiple consumer groups, and replicated across brokers. Consequently, data inside events can exist in more places than data inside the source database.

Before adding a field, ask:

- Which consumers genuinely need this field?
- Is the field personal data, payment data, a secret, or restricted data?
- Can a reference ID be used instead of full details?
- Does the topic have proper ACLs, TLS, authentication, and auditing?
- Does the retention policy comply with data storage and deletion obligations?
- If personal data must be deleted or corrected, how are copies in Kafka, archives, and downstream stores handled?

Never put passwords, access tokens, secret keys, CVVs, or authentication credentials into events. For personal data, publish the minimum required fields and evaluate retention, deletion, masking, or tokenization duties. Retention or compaction alone does not automatically satisfy every data erasure requirement.

A notification event containing an ID can reduce data duplication, provided consumers querying the API are authenticated and authorized to view only their permitted scope. An ID does not replace authorization.

## 11. Choosing Notification vs. Event-Carried Data

Use these questions to guide payload design:

| Question | Favors Notification | Favors Event-Carried Data |
|---|---|---|
| Do consumers only need the latest state? | Often fits well | Not strictly required |
| Do consumers need an exact snapshot at event time? | Hard if API only returns current state | Better fit |
| Could the data source experience outages? | Consumers depend on source API | Consumers can proceed from payload |
| Does payload hold sensitive or very large data? | Advantageous since only reference is sent | Requires filtering fields and risk review |
| Do many consumers need the same core data? | Can cause high request load on producer | Reduces repetitive queries |
| Is replay needed to rebuild projections? | Hard if historical state is gone | Fits well if event has enough data |
| Does data change frequently? | Consumers can fetch current version | Requires snapshot/delta and version rules |
| Must consumers process independently of producer? | Dependent on API at processing time | Less runtime coupling |

A middle-ground design often works best: events carry identifiers, version, timestamp, and a core set of needed business fields; consumers query the API only when supplemental data is required. This selective payload avoids extremes of bare notifications or full snapshots.

## 12. Implementing Events in Java/Spring Kafka

Suppose Order Service emits `OrderCreated` and Inventory Service consumes it to build a projection or start stock reservation.

### 12.1. Defining the Event DTO

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record OrderCreated(
    String eventId,
    String orderId,
    long aggregateVersion,
    Instant occurredAt,
    String customerId,
    String currency,
    BigDecimal totalAmount,
    List<OrderItem> items
) {
    public record OrderItem(
        String productId,
        int quantity,
        BigDecimal unitPrice
    ) {}
}
~~~

The DTO contains only fields published under the event contract. Never use a JPA entity directly as a payload, since entities may carry lazy relations, internal fields, sensitive attributes, or structures tied to database schema changes.

### 12.2. Publishing Events with KafkaTemplate

~~~java
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreated> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(OrderCreated event) {
        kafkaTemplate.send(
            "order-events",
            event.orderId(),
            event
        );
    }
}
~~~

Using `orderId` as the key routes events of the same order to the same partition under the default partitioner, assuming partition count and partitioning rules do not change. Configure an appropriate serializer for the DTO, such as a JSON serializer or one backed by Schema Registry.

In systems requiring consistency between the database and Kafka, do not merely call `publish` after commit and assume both operations always succeed together. Consider transactional outbox or CDC to prevent lost events if the database commits while publishing fails.

### 12.3. Consumer Handling Event-Carried Data

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryOrderListener {

    @KafkaListener(
        topics = "order-events",
        groupId = "inventory-projection"
    )
    public void onOrderCreated(OrderCreated event) {
        // Validate event version and required fields.
        // Apply the event idempotently to the inventory projection.
    }
}
~~~

Consumers should check `eventId`, `aggregateVersion`, and required fields. When updating the database, persist the processed-event marker and projection update in the same database transaction so redelivery is safe.

### 12.4. Consumer Handling Notification Events

If the payload contains only `orderId`, the consumer can query an API:

~~~java
import java.time.Instant;

public record OrderCreatedNotification(
    String eventId,
    String orderId,
    long aggregateVersion,
    Instant occurredAt
) {}
~~~

The consumer calls the Order Query API using a client configured with timeouts, authentication, and bounded retries. On transient API failures, the consumer applies an appropriate retry policy. Do not leave a partition blocked indefinitely because a downstream API is down; a retry topic or controlled error-handling flow may be needed while respecting business ordering requirements.

If consumers need historical state at a specific version, the API must support versioned queries or the event must carry a snapshot. An endpoint returning only current state cannot support accurate historical replay.

## 13. Outbox, CDC, and When Fact Events Are Emitted

A fact event must reflect a change established in the authoritative business store. If Order Service updates its database and publishes to Kafka in two independent steps, several failures can happen:

- Database commit succeeds, but the application crashes before publishing.
- Kafka publish succeeds, but the database transaction rolls back.
- The application misses an ACK and retries, leaving delivery state ambiguous.

Transactional outbox writes business changes and events to publish in the same database transaction. A relay or CDC connector reads the outbox and publishes events to Kafka.

~~~mermaid
flowchart LR
    S["Order Service"] --> TX["Database transaction"]
    TX --> O[("Orders table")]
    TX --> B[("Outbox table")]
    B --> R["Outbox relay / CDC"]
    R --> K[("Kafka topic")]
    K --> C["Consumer groups"]
~~~

Outbox ensures events are recorded atomically with the database business transaction. However, the relay may re-emit the same outbox record upon retry or restart. Consumers still need idempotency and stable event IDs.

`occurredAt` should reflect when the business event was established according to domain rules. When the relay publishes to Kafka can be later; avoid conflating publish time with business occurrence time when the two concepts differ.

## 14. Common Design Mistakes

- **Emitting only `EntityUpdated`:** consumers cannot tell what happened in business terms. Use meaningful event names or explicitly publish the change type.
- **Sending entire database entities:** payloads easily leak internal fields, unwanted relationships, or sensitive data. Define DTOs from the event contract.
- **ID-only notifications when historical replay is required:** the current API may no longer return state at event time. Consider snapshots or versioned query APIs.
- **Oversized payloads:** drives up bandwidth, replication, and retention costs. Carry only necessary data; store large files or objects in object storage and emit controlled references.
- **Using events as commands:** event names state something happened when only a request was intended. Separate commands from fact events.
- **Missing event IDs:** consumers struggle to deduplicate when relays or producers re-emit events.
- **Missing version or ordering rules:** consumers struggle to detect missing, duplicate, or late events.
- **Incompatible schema changes:** older consumers can break if producers roll out first. Govern schemas and run compatibility tests.
- **Assuming Kafka exactly-once protects external side effects:** external databases or APIs still require their own idempotency or transaction boundaries.
- **Putting secrets into topics:** retention, replicas, and multiple consumers expose sensitive data wider than expected.

## 15. Pre-Publish Event Design Checklist

Before creating a topic or deploying a producer, verify:

- [ ] Event names describe a business fact that happened.
- [ ] Events are clearly distinguished from commands and technical change notifications.
- [ ] Consumers and supported use cases are identified.
- [ ] Payload style is chosen: notification, snapshot, delta, or hybrid.
- [ ] Only necessary fields are included, free of secrets or unnecessary sensitive data.
- [ ] A stable event ID and appropriate aggregate ID are defined.
- [ ] `aggregateVersion`/sequence is defined if ordering checks are needed.
- [ ] Timestamps and correlation/trace metadata are included appropriately.
- [ ] Kafka key aligns with business ordering scope.
- [ ] Schema, defaults, nullability, and evolution rules are defined.
- [ ] Retention, replay, ACLs, and access permissions are set.
- [ ] Outbox/CDC is designed when consistency between database and Kafka is required.
- [ ] Consumers handle duplicates, stale events, and downstream failures safely.
- [ ] New producers are tested with existing consumers and vice versa.

## 16. Synthesis Scenario

An Order Service emits an event when an order is created. Inventory Service needs `orderId`, item list, and quantities to reserve stock. Notification Service needs only `orderId` and `customerId` to send a confirmation email. Analytics Service needs total amount, currency, and timestamp to update reports.

You can evaluate three approaches:

**Option A: one rich event for all consumers.**

`OrderCreated` contains `orderId`, `customerId`, `items`, `totalAmount`, `currency`, and `occurredAt`. Inventory and Analytics use it directly. Notification uses a subset. This eliminates API queries, though access control and filtering sensitive fields remain necessary.

**Option B: minimal notification plus detail API.**

The event carries only `eventId`, `orderId`, `version`, and timestamp. All three consumers call the Order API for what they need. This shrinks payloads but increases API coupling, request volume, and historical replay complexity.

**Option C: selective payload defined by the event contract.**

The event includes `orderId`, `customerId`, `items`, `totalAmount`, `currency`, `version`, and timestamp, while omitting full addresses or sensitive payment details. Consumers handle primary use cases without API calls, querying the source only for genuinely supplemental data.

In many systems, Option C strikes the right balance between consumer autonomy and data governance. The final choice depends on data ownership, consumer count, replay requirements, payload size, and security policies.

## 17. Self-Check

**Question 1.** What question does a fact event answer?

**Answer:** It describes what business fact occurred, such as `OrderCreated` or `PaymentAuthorized`.

**Question 2.** How does a notification event differ from event-carried state transfer?

**Answer:** A notification primarily signals a change and provides a reference so consumers fetch details themselves. Event-carried state transfer includes a snapshot or enough data for consumers to process without calling the producer on each event.

**Question 3.** Must a fact event always be a notification event?

**Answer:** No. Fact event refers to semantics; it can be implemented with either a notification payload or a data-carrying payload.

**Question 4.** Why should you avoid serializing JPA entities directly as event payloads?

**Answer:** Entities can expose lazy relationships, internal fields, sensitive data, and database-coupled structures. Dedicated DTOs keep event contracts controlled and schemas evolvable.

**Question 5.** When do minimal notifications make replay difficult?

**Answer:** When consumers must reconstruct state as of the event's occurrence, yet the API returns only current state or historical data is gone. Snapshots, sufficient deltas, or versioned query APIs are needed in such cases.

**Question 6.** Do event ID and aggregate version mean the same thing?

**Answer:** No. Event ID identifies a single event emission; aggregate version indicates the sequential change revision of an aggregate.

**Question 7.** Why must event-carried data be governed for privacy?

**Answer:** Events persist across retention windows, replicate across brokers, and are read by many consumers. Sensitive fields spread wider, requiring payload minimization, ACLs, and proper retention/deletion policies.

---

Start every design by asking "what business fact occurred?", then decide whether consumers only need a notification of that fact or accompanying data to act independently. Separating event semantics from payload strategy keeps Kafka event contracts stable, replayable, and aligned with each service's data ownership boundaries.
