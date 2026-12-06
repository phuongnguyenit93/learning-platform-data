# Boundaries Between Data Change Events and Business Events

CDC (Change Data Capture) records changes occurring in a database, such as a row being inserted, updated, or deleted. A business event describes a meaningful fact in the business domain, such as an order having been paid or a shipping request having been confirmed.

Both types of data can travel over Kafka and both can be captured with Debezium, yet they do not carry the same meaning. A row change does not automatically become a business event. When consumers need to understand business intent, integration contracts, and event lifecycles, the application should explicitly create domain events. Transactional outbox allows saving domain events in the same transaction as data changes and then using CDC to forward those events to Kafka.

This article clarifies the boundary between CDC change records and business events, how to choose the right model, the role of the outbox, and requirements around schemas, ordering, duplicates, and replays.

## 1. Where Do CDC Change Records and Business Events Differ?

CDC answers the question: **what data changed in the database?**

A business event answers the question: **what happened in the business, and what do other systems need to know?**

Suppose an order is paid. The database might execute several changes:

- Update `orders.status` from `PENDING` to `PAID`.
- Insert a row into `payments`.
- Update `accounts.balance`.
- Insert a row into an audit table.
- Update `updated_at`.

CDC can emit one or more change records corresponding to those row changes. Those records describe data state and source metadata.

A business event might be a single event with clear meaning:

~~~json
{
  "eventId": "evt-901",
  "eventType": "OrderPaid",
  "aggregateId": "order-123",
  "occurredAt": "2026-11-20T10:15:30Z",
  "data": {
    "orderId": "order-123",
    "paymentId": "payment-456",
    "amount": 1250000,
    "currency": "VND"
  }
}
~~~

The `OrderPaid` event tells consumers that a business fact occurred. Consumers do not need to know how many tables the application updated to produce that fact.

| Criterion | CDC change record | Business event |
|---|---|---|
| Meaning | Row or source data change | Business fact/occurrence |
| Origin | Database log or CDC mechanism | Domain/application logic |
| Content | Before/after, operation, source metadata | Event type, aggregate, business payload |
| DB schema coupling | Usually high | Should be decoupled from storage schema |
| Purpose | Replication, data integration, caching, analytics | Cross-domain/service communication |
| Structural changes | Can appear during table migrations | Managed as an event contract |
| Semantics | Does not inherently convey business intent | Explicitly defined business semantics |

CDC can transport business events if the application writes events to an outbox table and Debezium captures that table. In that setup, CDC is the transport mechanism; the emitted records still carry the business event semantics defined by the application.

## 2. What Does CDC Record?

With log-based CDC, a connector reads the database transaction log or change log to detect changes. Debezium is a popular platform for this approach.

A change event typically contains:

- Operation: create, update, delete, or snapshot/read.
- Before: row state prior to the change if provided by the connector/database.
- After: row state after the change.
- Source metadata: database, schema, table, log position, transaction, or timestamp depending on connector.
- Timestamp metadata for when the change was captured.

Simplified Debezium envelope example for an update:

~~~json
{
  "before": {
    "id": 123,
    "status": "PENDING"
  },
  "after": {
    "id": 123,
    "status": "PAID"
  },
  "source": {
    "db": "commerce",
    "table": "orders",
    "lsn": 987654
  },
  "op": "u",
  "ts_ms": 1795169730000
}
~~~

Specific field names and envelope structure depend on connector, database, Debezium version, and converter settings. Common Debezium operation codes include:

| Operation | Meaning |
|---|---|
| `c` | Row created |
| `u` | Row updated |
| `d` | Row deleted |
| `r` | Row read during snapshot |

CDC can emit `r` records when a snapshot reads existing data. That does not mean the business just re-created the entity at snapshot time. If a consumer treats every snapshot record as `EntityCreated`, it may send emails or trigger side effects erroneously.

### 2.1. CDC Is Not Event Sourcing

CDC reflects changes to current database state. It is not automatically an event store containing a complete log of immutable business events.

For instance, the `orders` table stores only the latest state. An update from `PENDING` to `PAID` can be captured, yet the database does not necessarily keep all prior decisions such as:

- Who approved the payment?
- Why did the order change state?
- Which business rules were applied?
- What was the original business command?
- Did any validation or compensation steps take place?

If a table is overwritten repeatedly, CDC logs may hold changes while logs are retained, yet retention and snapshot policies do not turn it into a long-term business event store.

Event sourcing is a model that stores events as the source of truth for state. CDC can forward an event store or database to other systems, but the two concepts are not interchangeable.

## 3. Why Not Turn Every Row Update Into a Business Event?

A database change can be an internal implementation detail:

- Updating `updated_at` or `last_seen_at`.
- Incrementing a retry counter.
- Updating technical workflow state.
- Writing an internal audit row.
- Moving data between two tables during a refactor.
- Updating a cache or denormalized column.

Emitting each of those changes as a business event couples external consumers to internal database structure and forces them to understand details outside their contract.

For example, a consumer receives:

~~~json
{
  "table": "orders",
  "op": "u",
  "before": {"status": "PENDING"},
  "after": {"status": "PAID", "updated_at": "2026-11-20T10:15:30Z"}
}
~~~

The consumer has to infer that the status change means `OrderPaid`. It also must separate technical updates, corrections, snapshots, and unrelated changes.

Instead, the business producer emits:

~~~json
{
  "eventId": "evt-901",
  "eventType": "OrderPaid",
  "aggregateId": "order-123",
  "data": {
    "paymentId": "payment-456",
    "amount": 1250000,
    "currency": "VND"
  }
}
~~~

This contract conveys clear meaning without forcing consumers to know which tables were updated.

## 4. Where Should Business Events Be Created?

Business events should be created at the boundary where the application understands the business decision—typically the domain/application service handling a command.

For example, the `PayOrder` command can:

1. Verify the order is in a payable state.
2. Confirm the payment result.
3. Transition order status to `PAID`.
4. Create an `OrderPaid` event.
5. Persist both the changes and event in the same database transaction.

Avoid inferring `OrderPaid` solely from a row update if the application cannot distinguish which business flow produced that update.

### 4.1. Domain Events vs. Integration Events

These two terms are closely related yet differ in scope:

- **Domain event:** an internal event within the domain reflecting something meaningful in the domain model.
- **Integration event:** a publicly exposed contract for external services or systems to consume.

A domain event can be translated into an integration event. Not every internal domain event needs to be published to Kafka.

| Domain event | Potential published integration event |
|---|---|
| `PaymentMethodValidated` | Not necessarily published |
| `OrderPaid` | `OrderPaid` |
| `InventoryReservationAdjusted` | `InventoryReserved` |
| `InternalRiskScoreCalculated` | May publish only shareable outcomes |

Integration events should be designed stably, with schemas/versions, containing only data consumers are permitted to receive.

## 5. The Dual-Write Problem When Updating a Database and Sending to Kafka

A service often needs to update the database and then emit a business event. If those two operations run independently:

~~~mermaid
flowchart TD
    A["Process command"] --> B["Commit database"]
    B --> C["Publish Kafka event"]
    C --> D{"Publish succeeded?"}
    D -->|Yes| E["Complete"]
    D -->|No| F["Database changed<br/>but event not emitted"]
~~~

There are two failure windows:

**Database commits first, Kafka publish fails:** business data changed, yet consumers never receive the event.

**Kafka publishes first, database rolls back:** consumers already received an event for a change never committed in the database.

Calling both operations inside the same Spring `@Transactional` method does not automatically form an atomic transaction across the database and Kafka, unless using a specific transaction coordination mechanism with well-understood limits and commit order. For many systems, the simpler and more durable choice is the transactional outbox.

## 6. Transactional Outbox Establishes the Boundary Between Database and Events

The outbox pattern saves business events to a dedicated table in the same database transaction as business changes.

Flow:

1. Service handles the command.
2. Updates business tables.
3. Inserts the integration event into the outbox table.
4. Commits one database transaction.
5. CDC connector reads the outbox table from the transaction log.
6. Debezium Event Router transforms the outbox row into a Kafka record.
7. Consumers receive the business event.

~~~mermaid
flowchart TD
    A["Command: PayOrder"] --> B["BEGIN DB transaction"]
    B --> C["Update orders"]
    B --> D["Insert OrderPaid into outbox"]
    C --> E["COMMIT DB"]
    D --> E
    E --> F["Database transaction log"]
    F --> G["Debezium CDC"]
    G --> H["Outbox Event Router"]
    H --> I["Kafka topic: order events"]
    I --> J["Downstream consumers"]
~~~

If the transaction rolls back, both the business table change and the outbox row roll back. If it commits, both exist for CDC to read.

Outbox solves dual-write between the database and Kafka by placing event creation inside the same database transaction. It does not guarantee strictly once-only publishing: the connector may re-emit records after restarts or offset recovery. Consumers still require idempotency.

## 7. Designing the Outbox Table

An outbox table typically has these columns:

| Column | Purpose |
|---|---|
| `id` | Unique, stable event ID |
| `aggregatetype` | Aggregate type, e.g., `Order` |
| `aggregateid` | Aggregate ID, usually used as Kafka key |
| `type` | Integration event name, e.g., `OrderPaid` |
| `payload` | Event body |
| `timestamp` | Event creation timestamp |
| `headers` (optional) | Extra metadata such as correlation ID |

PostgreSQL example:

~~~sql
CREATE TABLE outbox_event (
    id            UUID PRIMARY KEY,
    aggregatetype VARCHAR(100) NOT NULL,
    aggregateid   VARCHAR(200) NOT NULL,
    type          VARCHAR(200) NOT NULL,
    payload       JSONB NOT NULL,
    timestamp     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_outbox_event_timestamp
    ON outbox_event (timestamp);
~~~

`aggregateid` should remain stable and serve as the key if events for the same aggregate need to land in the same Kafka partition. `id` is event identity and should not change if the event is republished.

You can add `headers` or correlation/trace columns depending on contracts and Event Router configuration. Avoid storing secrets or unnecessary personal data in the outbox because data may remain in logs and Kafka longer than the row's lifecycle.

### 7.1. Inserting Outbox in the Business Transaction

Java service example with Spring:

~~~java
@Service
public class OrderApplicationService {

    private final OrderRepository orderRepository;
    private final OutboxRepository outboxRepository;

    public OrderApplicationService(
            OrderRepository orderRepository,
            OutboxRepository outboxRepository) {
        this.orderRepository = orderRepository;
        this.outboxRepository = outboxRepository;
    }

    @Transactional
    public void markOrderPaid(
            UUID orderId,
            UUID paymentId,
            BigDecimal amount) {

        Order order = orderRepository.findById(orderId)
            .orElseThrow();

        order.markPaid(paymentId);
        orderRepository.save(order);

        OrderPaid event = new OrderPaid(
            UUID.randomUUID(),
            order.getId(),
            paymentId,
            amount,
            "VND",
            Instant.now()
        );

        outboxRepository.insert(
            event.eventId(),
            "Order",
            order.getId().toString(),
            "OrderPaid",
            event
        );
    }
}
~~~

This snippet illustrates the transaction boundary. In production implementations, ensure the event ID is generated once per command/event and saved to the outbox. If commands carry an idempotency key, prevent a resent command from generating two business events.

If the transaction fails to commit, both the order update and outbox insert must roll back. If the commit succeeds and the process then stops, Debezium can still read the outbox row from the transaction log.

## 8. Debezium and Outbox Event Router

Debezium can capture changes on the outbox table. Outbox Event Router is a Single Message Transform (SMT) that converts outbox rows into Kafka records with appropriate keys, values, topics, and headers.

Conceptual connector configuration:

~~~properties
transforms=outbox
transforms.outbox.type=io.debezium.transforms.outbox.EventRouter

transforms.outbox.table.field.event.id=id
transforms.outbox.table.field.event.key=aggregateid
transforms.outbox.table.field.event.type=type
transforms.outbox.table.field.event.payload=payload
transforms.outbox.table.field.event.timestamp=timestamp
transforms.outbox.route.by.field=aggregatetype
~~~

Property and class names must match the deployed Debezium version. The connector config must also define database connectivity, publication/slot or corresponding log mechanism, table include list, converters, and security.

With routing by aggregate type, events for aggregate type `Order` can be routed to topics per Event Router rules. Verify topic naming and key/value serialization in a test environment before deploying.

### 8.1. Why Use Event Router Instead of Emitting Raw CDC of the Outbox?

Without the SMT, consumers would receive a CDC envelope describing an insert into `outbox_event`, including `before`, `after`, `source`, and operation.

Event Router extracts the meaningful fields:

- Event ID.
- Aggregate ID as the message key.
- Event type.
- Payload.
- Timestamp and headers if configured.

Consumers receive the integration event directly without having to understand the outbox row layout or internal CDC envelopes.

### 8.2. Keep Consumers Independent of the Outbox Schema

The outbox table is an implementation detail of the producer. Consumers should depend on the published event contract, not on:

- Outbox table names.
- Database column names.
- Database engines.
- Transaction log structures.
- How Debezium stores source offsets.

If the outbox schema changes, the producer can adjust mappings without forcing every consumer to change.

## 9. Direct CDC vs. Outbox: When to Use Each?

Direct CDC fits when the goal is data synchronization or building change feeds for a data platform.

Examples:

- Syncing a customer table to a search index.
- Streaming inventory changes into a data lake.
- Updating caches or read models from row changes.
- Replicating data between two databases.
- Analyzing change history via source metadata.

Outbox fits when publishing business events to other services:

- `OrderPaid`.
- `ShipmentDispatched`.
- `CustomerEmailChanged`.
- `InventoryReserved`.
- `PaymentRefunded`.

| Need | Direct CDC | Outbox + CDC |
|---|---|---|
| Row/table synchronization | Well suited | Unnecessary if purely replicating |
| Stable domain contracts | Must build a separate translation layer | Better suited |
| Capturing business intent | Not automatic | Application explicitly defines events |
| Database schema coupling | Higher | Consumers decoupled from DB schema |
| Events atomic with business updates | Does not guarantee domain semantics | Outbox row written in same DB transaction |
| Data lake/warehouse ingestion | Very well suited | Usable if storing business events |
| Service-to-service integration | Possible, though needs mapping | Typically the cleaner choice |

Both streams can run side by side: direct CDC for analytics/replication, and outbox for integration events. Avoid forcing a business-table CDC stream to act as the integration contract for every consumer.

## 10. Transaction Boundaries and Event Ordering

The outbox row is inserted in the same database transaction as the business change. That guarantees both changes commit or roll back together in the database.

However, do not assume every record emitted to Kafka forms a single Kafka transaction or that consumers across all topics see them simultaneously. Connectors, topic routing, partitioning, and consumer isolation affect how records are observed.

To maintain per-aggregate ordering:

- Use `aggregateid` as the Kafka key.
- Route events for the same aggregate into the same partition.
- Attach monotonically increasing aggregate versions or sequences.
- Consumers verify versions when updating read models.
- Avoid arbitrarily increasing partitions if stable key-to-partition mapping must hold.

Example:

~~~json
{
  "eventId": "evt-902",
  "eventType": "OrderShipped",
  "aggregateId": "order-123",
  "aggregateVersion": 9,
  "occurredAt": "2026-11-20T11:00:00Z",
  "data": {
    "shipmentId": "shipment-789"
  }
}
~~~

If a consumer receives version 9 while holding version 7, version 8 may be delayed or failed. The consumer should retry, buffer pending events, or reconcile from the source depending on business requirements. Never rely solely on timestamps to deduce absolute order.

## 11. Delivery Semantics, Duplicates, and Idempotency

Outbox prevents losing events due to dual writes, yet CDC delivery must generally be designed for at-least-once. Connector restarts, offset recovery, or log reprocessing can cause an event to be republished.

Therefore:

- Keep `id` stable for the same outbox event.
- Consumers persist processed event IDs if they perform side effects.
- Write inbox/dedup keys in the same database transaction as side effects.
- Use upserts or appropriate unique constraints.
- Never mint a new event ID when re-driving the same event.
- Preserve keys, aggregate IDs, and versions across retries/DLTs.

A simple inbox table:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The consumer begins a transaction, inserts the event ID, executes side effects only if the insert succeeds, and commits the database transaction. Only afterward does it commit the Kafka offset. If the process crashes after DB commit and before offset commit, the event can be redelivered while the inbox prevents repeating side effects.

Do not call this end-to-end exactly-once across the database and Kafka. The inbox yields idempotent effect at the database boundary; Kafka offsets and database transactions remain two separate systems.

## 12. Outbox Snapshots, Deletes, and Cleanup

A CDC connector may run a snapshot on initialization or during recovery. For an outbox, avoid letting snapshots of old rows be misinterpreted as new events that re-trigger side effects.

Decisions to clarify:

- Should the outbox table be snapshotted, or should only new inserts be captured?
- When the connector first starts, how are historical rows handled?
- Are snapshot records flagged or already-published rows filtered?
- How long are outbox rows retained?
- When deleting outbox rows, how are deletes/tombstones handled?
- Is archiving required for audits or replays?

Some systems keep outbox rows for a period and then clean up. Cleanup must align with CDC progress and retention policies. Deleting rows too early can forfeit replayability if the connector has not captured them; keeping them too long bloats the table and snapshots.

Never manually delete or truncate the outbox table before understanding connector offsets, snapshot modes, and log retention. Build a cleanup job gated by watermarks/checkpoints and test recovery.

## 13. Business Event Schemas and Versioning

A business event is a public contract between producers and consumers. Event schemas should not shift arbitrarily alongside database table schemas.

An envelope typically includes:

| Field | Purpose |
|---|---|
| `eventId` | Unique, stable ID |
| `eventType` | Business event name |
| `aggregateType` | Aggregate type |
| `aggregateId` | Aggregate identifier and Kafka key |
| `aggregateVersion` | Business order/version |
| `occurredAt` | Business occurrence timestamp |
| `schemaVersion` | Payload contract version |
| `correlationId` | Links request/flow |
| `causationId` | Event/command that caused current event |
| `data` | Business payload |

When evolving contracts:

- Add optional/default fields when appropriate.
- Keep field meanings stable.
- Never change units of measurement without explicit versioning.
- Use Schema Registry compatibility policies if schemas are centrally managed.
- Emit correction/compensation events instead of mutating already-published history.
- Keep internal technical columns out of payloads unless consumers need them.

Database CDC schemas and event schemas have separate lifecycles. A migration adding a column need not create a new business event; conversely, a single business event can aggregate data from multiple tables.

## 14. Security and Sensitive Data

CDC can capture every column in a row, including details downstream consumers do not need. Outbox allows choosing explicit payloads, yet payloads can still contain personal data or secrets.

Principles:

- Emit only fields consumers need.
- Never put passwords, tokens, secrets, or credentials into events.
- Classify PII and apply masking/tokenization where appropriate.
- Enforce ACLs per topic and consumer group.
- Protect database replication credentials and Kafka credentials.
- Set retention and access controls in line with data governance policies.
- Watch out for stack traces, source metadata, or payloads appearing in logs.

Events published to Kafka can persist across replicas, backups, consumers, and data lakes. Do not treat deleting a database row as erasing every published copy of an event.

## 15. When to Choose Direct CDC, When to Choose Outbox?

Use these guiding questions:

**Do consumers need row changes or business facts?**

- If row synchronization is needed, direct CDC is usually simpler and appropriate.
- If they need to know `OrderPaid` or `ShipmentDispatched`, emit explicit business events.

**Is the database schema treated as an integration contract?**

- If not, avoid coupling consumers directly to table schemas.
- Use an outbox to decouple event contracts from storage layout.

**Does one business transaction update multiple tables?**

- If consumers need one event representing the entire business decision, emit one domain/integration event in the outbox.
- If the data platform needs to observe every row mutation, direct CDC may fit.

**How does historical data need to be replayed?**

- CDC replays depend on log retention, snapshots, and source offsets.
- Business event replays depend on topic retention, schema evolution, and outbox/archive retention policies.

**Are both needed?**

Many architectures use direct CDC for data integration and an outbox for service integration. Both streams serve distinct goals and can coexist.

## 16. Process for Deploying Outbox with Debezium

A controlled rollout process:

1. Identify which business events to publish and which consumers will use them.
2. Design event contracts decoupled from the database schema.
3. Create the outbox table with event ID, aggregate type/ID, event type, and payload.
4. Write business updates and outbox rows in the same database transaction.
5. Configure database logging/CDC connector with proper privileges and retention.
6. Capture only the outbox table or apply explicit filters.
7. Configure Outbox Event Router to map keys, topics, types, payloads, and headers.
8. Verify topic routing, serializers, keys, and schemas.
9. Test connector restarts, snapshots, duplicates, and cleanup.
10. Build idempotent consumers using inboxes/dedup.
11. Monitor source lag, outbox backlog, connector task status, and consumer lag.
12. Clean up outbox rows only once CDC has captured past a safe watermark.

Never copy Debezium configurations from another connector/database without verifying plugins, versions, database privileges, log positions, and SMT properties. Specific database settings and snapshot behaviors depend on the exact connector.

## 17. Observability and Troubleshooting

Metrics and states to monitor:

- CDC source lag and read log position.
- Connector/task state.
- Count of outbox rows awaiting capture.
- Age of the oldest uncaptured outbox row.
- Kafka produce errors and retries.
- Record rates per topic.
- Consumer lag.
- Duplicate event counts on consumers.
- DLT/retry rates.
- Database transaction latency and outbox insert failures.

| Symptom | Possible cause | What to check |
|---|---|---|
| Business update succeeded but no event appeared | Outbox insert not in same transaction or connector not capturing table | Check transaction and table include list |
| Raw CDC exists but no routed event | SMT not applied or wrong mapping | Check Event Router config and connector logs |
| Duplicate events | Connector restart/replay or reprocessed offsets | Use event IDs and inbox |
| Events go to wrong topic | Wrong route field or aggregate type | Check outbox rows and routing config |
| Consumer receives CDC envelope payload | Event Router missing or SMT did not match table | Check transforms and table routing |
| Snapshot causes duplicate side effects | Consumer treats snapshot rows as new events | Distinguish snapshots from live changes; control snapshot policy |
| Outbox table grows continuously | Cleanup not running or CDC stalled | Check watermarks, connector lag, and cleanup job |
| Per-aggregate ordering broken | Unstable keys, multiple partitions, or version gaps | Check Kafka keys and `aggregateVersion` |
| Lost events during cleanup | Rows deleted before connector capture | Coordinate cleanup with CDC checkpoints |
| Consumers coupled to DB schema | Raw table changes emitted as integration contract | Switch to event contracts/outbox or a mapping layer |

## 18. Checklist for Designing the CDC and Business Event Boundary

- [ ] Determined whether consumers need row-level changes or business facts.
- [ ] Avoided treating every insert/update/delete as a business event.
- [ ] Snapshot records are not mistaken for newly occurring business actions.
- [ ] Business events are created where business decisions are understood.
- [ ] Integration events carry stable event IDs, event types, and aggregate IDs.
- [ ] Event contracts are decoupled from internal storage schemas.
- [ ] Business updates and outbox inserts share the same DB transaction.
- [ ] Debezium captures the proper outbox table.
- [ ] Event Router maps keys, types, payloads, and topics accurately.
- [ ] Consumers are idempotent and tolerate duplicate events.
- [ ] Per-aggregate ordering is supported via keys/versions.
- [ ] Snapshots, deletes, tombstones, and cleanup follow clear policies.
- [ ] Outbox cleanup never runs ahead of a safe CDC checkpoint.
- [ ] Schema evolution and replays have been tested.
- [ ] PII, secrets, ACLs, and retention are controlled.
- [ ] Metrics cover CDC lag, outbox backlog, task failures, and consumer lag.

CDC and business events serve two different goals. CDC reports which rows changed in the database; business events report which business facts occurred and what other systems need to know. When domain-level integration is required, the transactional outbox lets applications emit explicit events inside the same transaction as business data while Debezium handles transport through Kafka. This separation keeps consumers independent of database schemas while still requiring event IDs, idempotency, ordering, and replay policies to handle duplicates and safe recovery.
