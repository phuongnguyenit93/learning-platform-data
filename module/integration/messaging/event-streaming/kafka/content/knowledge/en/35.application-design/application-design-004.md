# Building Read Models and Projections from Events

In an application using Apache Kafka, data emitted as events generally reflects how services record changes, which may not align with how user interfaces need to query it. An order list screen might need the customer's name, current status, total amount, and last updated timestamp in a single row. If every read request had to join numerous events or call multiple services, queries would be complex and struggle under high load.

A read model solves this by storing a data structure optimized for querying. A consumer reads events from Kafka, transforms them into the required shape, and updates the read model. That transformation process is called a *projection*. This lesson covers designing event flows, structuring read models, handling duplicates and out-of-order events, and operating and rebuilding projections in Java/Spring applications.

After this lesson, learners can:

- Explain the role of read models and projections in event-driven architecture, especially when applying CQRS.
- Design event contracts and partition keys to preserve event order where required.
- Build Java/Spring Kafka consumers that safely update read models upon event redelivery.
- Choose strategies for handling late events, errors, replays, and rebuilding read data.
- Monitor projection lag and assess the impact of eventual consistency on APIs.

## 1. What Are Read Models and Projections?

A **read model** is a data model structured around the query needs of one or more read paths. It may be a denormalized relational table, a document in a document database, a search index, or a state store. Read models typically hold pre-aggregated or pre-joined data so APIs can respond rapidly without reconstructing state from the full event history.

A **projection** is the logic that consumes one or more event types and creates or updates a read model. For example, `OrderPlaced` inserts an order row; `OrderPaid` updates status to `PAID`; `OrderShipped` records `SHIPPED` and the tracking code. A projection may update a single table or combine multiple event streams to populate a composite view.

In CQRS (*Command Query Responsibility Segregation*), the write path and read path are designed for distinct responsibilities:

- The write path accepts commands, enforces business rules, and mutates domain state.
- The read path queries read models prepared for user-facing questions.

These two paths do not have to use different database engines. In smaller systems, they can share one database using separate tables or schemas. When read throughput, search needs, or scaling characteristics diverge significantly, the read model can move to a better-suited data store.

A read model must not become a second source of truth. Authoritative business state belongs to the service owning the aggregate or write data. Read models are derived data; if lost or corrupted, the system must be able to rebuild them from the event stream or an authoritative data source.

## 2. High-Level Architecture Flow

A common flow in an ordering application looks like this:

```mermaid
flowchart LR
    A[Command API] --> B[Order Service]
    B --> C[(Write DB and Outbox)]
    C --> D[Outbox Publisher]
    D --> E[(Kafka: orders.events)]
    E --> F[Projection Consumer Group]
    F --> G[(Order Read DB)]
    G --> H[Query API]
```

When a user places an order, Order Service validates the command and persists the order state. The `OrderPlaced` event is published to the `orders.events` topic. A dedicated consumer group for the read model receives the event and transforms it into a row in the `order_summary` table. The Query API reads that table to return the order list.

Decoupling the publisher and projection consumer keeps the write path from waiting on read-model updates. In return, read data can trail write data by a short window. This property is **eventual consistency**, and must be accounted for in API, UI, and business design.

If a service writes to its database and sends directly to Kafka, scenarios can occur where the database commits while Kafka publishing fails, or Kafka receives the event while the database rolls back. This is the *dual-write problem*. The Outbox pattern writes business updates and an outbox record within the same database transaction; a publisher reads the outbox and sends events to Kafka. Because the publisher may retry when uncertain of a previous send, consumers still need deduplication.

## 3. Designing Event Contracts and Partition Keys

Projections depend on event semantics and structure. An event contract should supply enough information for consumers to process an event without calling back to the emitting service every time.

Example payload for `OrderPlaced`:

```json
{
  "eventId": "b2d40f6c-4c1b-4e6f-9f2c-8d1a42a80b21",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "aggregateId": "order-8472",
  "aggregateVersion": 1,
  "occurredAt": "2026-11-20T10:15:30Z",
  "payload": {
    "customerId": "customer-29",
    "currency": "VND",
    "totalAmount": 1250000
  }
}
```

Each field serves a specific role:

| Field | Purpose |
|---|---|
| `eventId` | Unique identifier of an event, used to recognize duplicate deliveries. |
| `eventType` | Indicates what the event describes. |
| `schemaVersion` | Payload structure version for schema compatibility. |
| `aggregateId` | Identifier of the business entity affected by the event. |
| `aggregateVersion` | Version number incrementing with each aggregate change, useful for detecting duplicates or out-of-order delivery. |
| `occurredAt` | Time the event occurred according to the emitter. |

Do not use `schemaVersion` in place of `aggregateVersion`: one schema version can span thousands of business changes to an aggregate. Likewise, `occurredAt` cannot be the sole mechanism for determining order because machine clocks can skew.

When sending events to Kafka, `aggregateId` is commonly used as the message key. Events for the same order therefore land in the same partition, where Kafka preserves record order. This ordering applies only within a single partition; Kafka does not guarantee global ordering across multiple partitions or topics.

A projection consumer group should have its own `group.id`, such as `order-summary-projection-v1`. Consumers in the same group split partitions among themselves. Another group can read the same topic independently to build a different read model, such as `customer-order-history`. Never share a group ID between two projections that both need every event, because Kafka distributes records among group members instead of broadcasting copies to each projection.

## 4. Designing Read Models Around Questions to Answer

Start from user queries rather than copying the write model's structure verbatim. Suppose an admin screen needs to display an order list with:

- Order ID and customer ID.
- Current status.
- Total amount and currency.
- Creation and last update timestamps.

A read table can be designed as:

```sql
CREATE TABLE order_summary (
    order_id           VARCHAR(64) PRIMARY KEY,
    customer_id        VARCHAR(64) NOT NULL,
    status             VARCHAR(24) NOT NULL,
    total_amount       DECIMAL(19, 2) NOT NULL,
    currency           CHAR(3) NOT NULL,
    created_at         TIMESTAMP NOT NULL,
    updated_at         TIMESTAMP NOT NULL,
    aggregate_version  BIGINT NOT NULL
);

CREATE INDEX idx_order_summary_customer_created
    ON order_summary (customer_id, created_at DESC);
```

The `order_id` primary key supports looking up and updating individual orders. The index supports querying customer history sorted by time. If screens frequently filter by status, consider an appropriate index after measuring real queries. Avoid indexing every column, since every projection write must maintain those indexes.

One projection can handle multiple event types to update the same read model:

| Event | Change in `order_summary` |
|---|---|
| `OrderPlaced` | Insert new row, status `CREATED`, record customer and total amount. |
| `OrderPaid` | Change status to `PAID`, update aggregate version. |
| `OrderShipped` | Change status to `SHIPPED`, update timestamp and version. |
| `OrderCancelled` | Change status to `CANCELLED`, update version. |

The projection must respect domain state-transition rules. For instance, an invalid payment event or a cancellation arriving after shipment should not silently overwrite current state. Clearly define which events are valid, which fields are complete in the contract, and when records should be routed to error handling for investigation.

## 5. Safely Updating Read Models in Java/Spring Kafka

With Kafka, a consumer can receive a record again if the process crashes after updating the database but before committing the offset. Projection handling must therefore tolerate *at-least-once delivery*. A standard technique uses `eventId` as a deduplication key recorded in the same database transaction as the read-model update.

Example event DTO:

```java
public record OrderPlaced(
    UUID eventId,
    String orderId,
    long aggregateVersion,
    Instant occurredAt,
    String customerId,
    BigDecimal totalAmount,
    String currency
) {}
```

Table tracking processed events:

```sql
CREATE TABLE processed_event (
    event_id       UUID PRIMARY KEY,
    processed_at   TIMESTAMP NOT NULL
);
```

The repository needs an insert-if-absent operation for `event_id`. In PostgreSQL, this can use `INSERT ... ON CONFLICT DO NOTHING` and return the number of inserted rows. If zero rows are inserted, the event was processed previously.

The projection update service can be structured as follows (repositories are provided by the application):

```java
@Service
public class OrderSummaryProjector {
    private final ProcessedEventRepository processedEvents;
    private final OrderSummaryRepository summaries;

    public OrderSummaryProjector(
            ProcessedEventRepository processedEvents,
            OrderSummaryRepository summaries) {
        this.processedEvents = processedEvents;
        this.summaries = summaries;
    }

    @Transactional
    public void onOrderPlaced(OrderPlaced event) {
        boolean firstDelivery = processedEvents.insertIfAbsent(event.eventId());
        if (!firstDelivery) {
            return;
        }

        summaries.createIfVersionIsNewer(
            event.orderId(),
            event.customerId(),
            "CREATED",
            event.totalAmount(),
            event.currency(),
            event.occurredAt(),
            event.aggregateVersion()
        );
    }
}
```

The listener receives the event and delegates to the projector:

```java
@Component
public class OrderEventsListener {
    private final OrderSummaryProjector projector;

    public OrderEventsListener(OrderSummaryProjector projector) {
        this.projector = projector;
    }

    @KafkaListener(
        topics = "orders.events",
        groupId = "order-summary-projection-v1"
    )
    public void onOrderPlaced(OrderPlaced event) {
        projector.onOrderPlaced(event);
    }
}
```

This example illustrates a single event type. In real applications, configure deserializers, type mappings, or event envelopes to resolve payloads to the proper types, and register handlers for all event types the projection supports. Never assume Kafka automatically infers Java types from JSON.

Crucially, inserting into `processed_event` and updating `order_summary` must run in the same database transaction. If updating the read model fails, the transaction rolls back the processed marker too; Kafka can redeliver and the consumer retries. If the database commits while the Kafka offset does not, redelivery sees `eventId` already exists and avoids applying the change a second time.

`@Transactional` here manages the database transaction. It does not create an atomic transaction spanning both the database and Kafka. If using a Kafka transaction manager or Kafka exactly-once mode, understand the scope of those guarantees. When writing to an external database, idempotent design remains foundational for surviving retries and crashes.

## 6. Controlling Order and Late Events

Kafka preserves record order within each partition. To keep changes for an order ordered, the producer must send them under the same `orderId` key, and the projection must process records sequentially per partition. Offloading listener work to an asynchronous thread pool for parallel database writes can undo the ordering Kafka provided.

Persist `aggregateVersion` on the read model and apply changes only if the incoming version is newer than the current version. For example, a conditional update:

```sql
UPDATE order_summary
SET status = :status,
    updated_at = :occurredAt,
    aggregate_version = :incomingVersion
WHERE order_id = :orderId
  AND aggregate_version < :incomingVersion;
```

This guard prevents stale versions from overwriting newer state. However, it does not cover every case by itself. If the read model is at version 4 and receives version 6, version 5 may have been skipped. For projections requiring every state transition, detect version gaps and retry, buffer the event, or invoke recovery. If newer events carry a complete state snapshot, applying the latest version without replaying intermediate steps may work, provided it matches event semantics.

Increasing a topic's partition count can change key-to-partition mapping. Under some configurations, newer events for an aggregate can land in a different partition while older events are still being processed. Partition expansion must therefore be planned alongside ordering requirements, producer publishing behavior, and consumer version checks.

## 7. Rebuilding Projections and Versioning

Read models may require rebuilding when schemas change, projection logic is fixed, data becomes corrupted, or a new view is introduced. A controlled rebuild typically follows these steps:

1. Create a new read model or table, such as `order_summary_v2`.
2. Create a new consumer group, such as `order-summary-projection-v2`, with an appropriate starting offset.
3. Replay events from the retained source to populate the new read model.
4. Compare record counts, aggregate states, and business metrics between the old and new versions.
5. Switch the Query API to the new read model once validated, then retire the old version according to deployment procedures.

Rebuild feasibility depends on topic retention policies. Time- or size-bounded retention topics may have pruned older events; compacted topics retain only the latest record per key and may lack full transition histories. When rebuilding from scratch is required, ensure the event source retains sufficient history long enough, or combine snapshots with subsequent events.

When only partial replay is needed, identify the exact offset range, partitions, and aggregates. Truncating a read table while the consumer group still holds offsets at the end of the topic causes the consumer to skip old events. Conversely, resetting offsets without preparing the read model can create duplicates or inconsistent state. Plan both target data state and offsets before any rebuild.

## 8. Organizing Multiple Projections and Technology Choices

One event topic can feed multiple independent read models. For example:

| Projection | Consumer Group | Read Model | Supported Queries |
|---|---|---|---|
| Order summary | `order-summary-v1` | `order_summary` | Admin order listing. |
| Customer history | `customer-history-v1` | `customer_order_history` | Orders per customer. |
| Revenue report | `revenue-report-v1` | Revenue aggregate table | Daily and regional revenue totals. |

Independent projections can have different speeds, schemas, and release cadences. One failing projection does not halt others as long as each uses a separate consumer group and infrastructure has adequate capacity.

With standard Java/Spring Kafka consumers, teams explicitly write business logic and database updates. When continuous transformations, stream joins, windowing, or stateful aggregations are needed, Kafka Streams may fit better, offering stream/table abstractions, state stores, and time-based processing. For connector-driven movement between Kafka and external systems, Kafka Connect handles ingest or sink pipelines. Connectors do not replace projections with complex business rules; select tools according to transformation complexity and domain responsibility.

## 9. Eventual Consistency in APIs

After an order creation command succeeds, it takes some time for the event to reach the projection and update the read model. If an API immediately queries the read model, the newly created order might not appear yet.

Depending on product requirements, several patterns help:

- Return the newly written state or data in the command response, letting the UI refresh once the read model catches up.
- Return an `eventId` or aggregate version so clients can poll or check update progress when confirmation is needed.
- Use bounded waiting only when immediate read-after-write is genuinely necessary; enforce timeouts and avoid polling storms.
- For critical queries, define acceptable lag budgets and behavior when a projection has not yet reached the desired version.

Never assume a write-database commit means every read model is instantly current. APIs should make clear whether state is pending, confirmed, or ready to query.

## 10. Retries, Data Errors, and Observability

Long-running projections require explicit error-handling policies. Transient errors such as lost database connections can be retried with backoff. Unparseable payloads or contract violations may belong in a dead-letter topic (DLT) alongside topic, partition, offset, and failure details for investigation.

Improper retries can break ordering. If version 2 moves to a retry topic while version 3 continues processing, the read model sees version 3 first. An `aggregateVersion` check prevents stale overwrites, yet the application still needs a policy for gaps and replaying failed records. When strict order is mandatory, align retry strategy and partitioning rather than simply raising retry counts.

Metrics to monitor include:

- Consumer lag by partition and lag growth or drain rate.
- Events processed per second, median processing time, and high percentiles.
- Retry counts, DLT volume, and common error classes.
- Elapsed time from `occurredAt` until the read model is updated.
- Database latency, error rate, active connections, and transaction duration.
- Events skipped due to duplicate `eventId` or stale version.

Low lag does not guarantee an accurate read model: a consumer can drain a topic while dropping events due to mapping or logic errors. Supplement Kafka metrics with business invariant checks and periodic sampling comparisons between write sources and read models.

## 11. Complete Order Processing Flow Example

Suppose a user places order `order-8472`:

1. Order Service receives the `PlaceOrder` command, validates the cart, and saves the order in status `CREATED`.
2. In the same transaction, the service writes an `OrderPlaced` record to the outbox.
3. Outbox Publisher sends the event to topic `orders.events` with key `order-8472`.
4. Consumer group `order-summary-projection-v1` receives the event, checks `eventId`, and inserts a row into `order_summary`.
5. The Query API reads `order_summary` to render the admin order list.
6. Upon payment completion, the service emits `OrderPaid` with the same key and next `aggregateVersion`. The projection updates status to `PAID`.
7. If the consumer crashes after committing to the database but before committing the Kafka offset, Kafka redelivers the event. `processed_event` detects `eventId` already exists, preventing a second application to the read model.

This flow shows the read model updating asynchronously while remaining resilient to consumer restarts. Consistent keys, unique event IDs, aggregate versions, and database transactions make projection behavior predictable across retries.

## 12. Questions to Answer During Design

Before deploying a projection, the engineering team should align on:

1. Which exact queries does the read model serve, at what read frequency, and with what maximum acceptable lag?
2. Which service owns the event and authoritative data? Does the contract carry enough data for independent projection?
3. What is the Kafka key and ordering scope? Is `aggregateVersion` verified?
4. How does the projection deduplicate via `eventId`? Are the processed marker and read update committed in the same transaction?
5. How are failed or out-of-order events retried, buffered, or routed to a DLT?
6. Can the projection be rebuilt from current event sources? Are retention, compaction, and snapshots sufficient?
7. Which metrics confirm the projection is updating accurately and within latency targets?

Good design clarifies the source of truth, event contracts, update semantics, and recovery paths. When these decisions are settled up front, read models can evolve independently around query requirements while staying synchronized with Kafka event streams.
