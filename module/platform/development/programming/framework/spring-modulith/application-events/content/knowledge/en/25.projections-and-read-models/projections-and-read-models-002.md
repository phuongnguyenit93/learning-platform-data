# Read Models

## Objectives

In a Spring Modulith application, business modules typically organize data around aggregates to protect rules and write consistency. However, the read requirements of a screen, report, or API can differ substantially from how data is organized for writes. An order management page might need customer name, payment status, shipment status, and total amount in a single query, even though that data belongs to multiple modules.

A **read model** is a data structure optimized for a specific query need or group of query needs. It can be built from application events emitted by modules. The module owning the write data still controls aggregates and business rules; the read module/side receives events to update projections for querying.

After this lesson, you will be able to:

- Distinguish between write models and read models in a modular application.
- Design projections from application events while keeping module boundaries clear.
- Understand eventual consistency, update lag, and how to surface status to users.
- Make projections idempotent and handle duplicate and out-of-order events.
- Design queries, rebuilds/replays, testing, and observability for read models.

## 1. Why do we need read models?

Write models are typically designed to protect business rules. An `Order` aggregate may store order status, line items, and related invariants. When querying an order list, users instead need to filter by status, date range, customer name, shipment status, and total amount. If every request must call multiple modules sequentially and merge the data, the API easily incurs excessive queries, runtime coupling, and pagination difficulties.

Read models solve this by creating a pre-prepared read structure. For example, an `order_overview` projection might contain:

- Order ID and creation timestamp.
- Customer name or code appropriate for display permissions.
- Total amount and currency.
- Order, payment, and shipment statuses.
- Line-item count or selected summary information.

When a module emits events such as `OrderPlaced`, `PaymentCaptured`, or `ShipmentDispatched`, the read side receives the events and updates the projection. Read requests only need to query a single table/view optimized for that screen.

A read model is not an arbitrary copy of the entire database. Each projection should have a clear query purpose, minimal data fields, and a single module responsible for building, updating, verifying, and operating it.

## 2. Write models and read models

The two models serve two different kinds of work:

| Aspect | Write model | Read model |
| --- | --- | --- |
| Goal | Protect rules and perform business state changes. | Answer queries quickly and conveniently for users. |
| Structure | Aggregates, entities, value objects, and domain relationships. | Flat tables, denormalized views, documents, or specialized projections. |
| Primary operations | Commands and write transactions. | Queries and projection updates from events. |
| Rules | Enforce invariants and modification permissions. | Optimize filtering, sorting, pagination, and aggregation. |
| Consistency | Typically protected within the write transaction. | Typically eventually consistent with the write model. |
| Owner | Module owning the business domain and aggregates. | Module/query component owning the corresponding projection. |

Separating read models does not mean every query needs its own database. You can start with a projection table in the same database, then separate schemas, datasources, or storage when read load and operational requirements demand it. What matters is that data ownership and update flows are clear.

### When should you create a projection?

Read models are useful when:

- A screen needs combined data from multiple modules.
- Queries need filtering/sorting across multiple attributes or stable pagination.
- Reports require frequent aggregations and computing them per request is too expensive.
- Source data has a normalized structure suitable for writes but unsuitable for queries.
- A defined and clearly communicated update lag is acceptable.

Do not create projections just to duplicate every table. Simple, low-load queries that can be served well by existing APIs/repositories do not yet need an extra data pipeline to maintain.

## 3. Building read models from application events

Suppose the Order module owns the `Order` aggregate. When an order is confirmed, the module emits an application event describing what happened. A projection listener receives the event and updates the read table.

```java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String orderNumber,
        UUID customerId,
        long totalAmountMinor,
        String currency,
        Instant occurredAt,
        long aggregateVersion) {}
```

The Order module publishes the event within the business transaction:

```java
@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void place(PlaceOrder command) {
        Order order = Order.place(command);
        orders.save(order);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.getId(),
                order.getOrderNumber(),
                order.getCustomerId(),
                order.getTotalAmountMinor(),
                order.getCurrency(),
                Instant.now(),
                order.getVersion()));
    }
}
```

The read side can listen using `@ApplicationModuleListener`:

```java
@Component
class OrderOverviewProjection {

    private final OrderOverviewRepository repository;

    OrderOverviewProjection(OrderOverviewRepository repository) {
        this.repository = repository;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        repository.insertPlaced(
                event.orderId(),
                event.orderNumber(),
                event.customerId(),
                event.totalAmountMinor(),
                event.currency(),
                event.occurredAt(),
                event.aggregateVersion());
    }
}
```

The example omits the repository implementation and duplicate handling to focus on the flow. `@ApplicationModuleListener` provides an asynchronous after-commit listener model in Spring Modulith. The Event Publication Registry can track publications to listeners and record listener completion; incomplete publications can be resubmitted according to the configured application mechanism.

Projection processing typically runs in the listener's own transaction. If the projection update fails, the incomplete publication can be retried. If the update succeeds but the process stops before the registry records completion, the listener may receive the event again. Therefore, projections must handle duplicates safely.

## 4. Designing projection structures

A read model should reflect the questions it needs to answer. For example, an order list screen might use a flat table:

```sql
CREATE TABLE order_overview (
    order_id              UUID PRIMARY KEY,
    order_number          VARCHAR(80) NOT NULL,
    customer_id           UUID NOT NULL,
    customer_display_name VARCHAR(200),
    total_amount_minor    BIGINT NOT NULL,
    currency              CHAR(3) NOT NULL,
    order_status          VARCHAR(30) NOT NULL,
    payment_status        VARCHAR(30),
    shipment_status       VARCHAR(30),
    placed_at             TIMESTAMP WITH TIME ZONE NOT NULL,
    aggregate_version     BIGINT NOT NULL,
    updated_at            TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE INDEX ix_order_overview_status_placed
    ON order_overview (order_status, placed_at DESC);

CREATE INDEX ix_order_overview_customer
    ON order_overview (customer_id, placed_at DESC);
```

The fields above are only examples. If the screen does not need the customer name, do not copy that field into the projection. If the customer name needs to change according to events from the Customer module, the projection must receive the corresponding update event or query via an appropriate API. Every field stored in a projection brings synchronization responsibility and data policy obligations.

### Intentional denormalization

Denormalization reduces joins and cross-module calls at read time. However, it raises several questions:

- Which module is the source of truth for each field?
- Which event updates that field?
- What happens if events arrive as duplicates or out of order?
- How does the projection react when source data is deleted or anonymized?
- During a rebuild, from which source can the full data be retrieved?

Document the data source and updating event for each important field. Do not turn the projection into a place for directly editing business data; business changes must go through the owning module's commands/APIs.

### One projection or multiple projections?

There can be multiple read models for the same write model:

- `order_overview` serves the list screen.
- `order_detail` serves the detail page.
- `daily_order_metrics` serves the summary dashboard.

Each projection can choose its own fields, indexes, and update strategy. Avoid a single giant table serving every query if that makes the schema hard to understand and updates overly complex.

## 5. Eventual consistency and user experience

With asynchronous listeners, the order write transaction may commit before the projection is updated. During that window, read model queries may not yet see the new order or may still display the old status. This is eventual consistency.

```mermaid
sequenceDiagram
    participant U as User/API
    participant O as Order module
    participant DB as Write database
    participant R as Event Publication Registry
    participant P as Projection listener
    participant Q as Read database

    U->>O: Place order
    O->>DB: Save order + publish event
    DB-->>O: Commit
    O-->>U: Order accepted
    R->>P: Deliver OrderPlaced
    P->>Q: Update order_overview
    Q-->>P: Commit projection
    P-->>R: Listener completed
```

Latency depends on load, schedulers, retries, and read-side availability. Do not assume the event listener finishes immediately before the API returns a response.

### Choosing how commands respond

If a user creates an order and immediately opens the detail page, the read model might not be updated yet. There are several ways to handle this:

- Return minimal data from the command response (e.g., order ID and just-committed status), without forcing the client to re-read the projection immediately.
- Allow querying the read model after a short interval and display a syncing state if the data is not visible yet.
- For flows requiring read-your-writes, return a projection version/checkpoint and allow the query to wait up to a short timeout until the read side reaches that version.
- For operations requiring immediate business decisions, read the owning module's write model/API instead of relying on an eventually consistent projection.

Do not turn every query into a projection wait operation. A slow projection must not cause commands to hold transactions or threads waiting indefinitely.

### Measuring projection lag

You can measure the time from `occurredAt` to when the projection records the event, keeping in mind that clocks across machines may skew. Another approach is measuring from when the consumer starts processing until projection commit, combined with consumer lag and the age of incomplete publications.

Set SLOs according to screen needs. An operations dashboard might tolerate a few seconds; an inventory decision flow may require stronger consistency and should not rely on a lagging read model.

## 6. Idempotency and handling out-of-order events

A projection listener may receive the same event again when the listener has updated the read database but the registry has not yet recorded the publication as complete. If you accumulate amounts or increment counters without duplicate protection, read data will become incorrect.

### Storing applied event IDs

One approach is storing an inbox/checkpoint for the projection:

```sql
CREATE TABLE projection_processed_event (
    projection_name VARCHAR(160) NOT NULL,
    event_id        UUID NOT NULL,
    processed_at    TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (projection_name, event_id)
);
```

Write to the inbox and update the projection in the same transaction:

```text
BEGIN
    INSERT projection_processed_event(projection_name, event_id)
    if event_id already exists:
        COMMIT and skip duplicate
    if it is a new event:
        update projection
COMMIT
```

The unique constraint is the guard against two workers applying the same event concurrently. Do not write `processed_event` in a transaction independent of the projection update; if one side commits while the other rolls back, the system can lose or doubly apply events.

### Using aggregate version to detect ordering

Suppose `OrderPlaced` has version 1, `PaymentCaptured` has version 2, and `OrderCancelled` has version 3. If the projection receives version 3 before version 2, an unchecked update could overwrite the newer status with older data when version 2 arrives later.

You can apply a version condition when updating:

```sql
UPDATE order_overview
SET order_status = :orderStatus,
    aggregate_version = :incomingVersion,
    updated_at = :now
WHERE order_id = :orderId
  AND aggregate_version < :incomingVersion;
```

This condition prevents an older version event from overwriting newer state. However, it only works when versions increase monotonically per aggregate and each event carries a snapshot/delta sufficient to apply independently. If events are order-dependent deltas, skipping a version can lose a change. In that case, you need to detect version gaps and wait, retry, or reload source state via a permitted API.

Do not use timestamps as an absolute ordering if multiple events can share a timestamp or clocks are unsynchronized. Source-owned aggregate versions/sequences are usually more reliable.

### Snapshot-style and delta-style projection updates

- **Snapshot events** contain enough state to overwrite the aggregate's projection up to a version. Older snapshots can be ignored if a newer version already exists.
- **Delta events** contain only the change (e.g., `QuantityIncreased` +2). They must be processed in order and protected against duplicates; skipping a delta can corrupt the projection.

Clearly define the semantics of each event. Never treat a delta as a snapshot or vice versa.

## 7. Querying read models

Read models should have a query API tailored to user needs rather than letting controllers access projection tables directly in multiple places.

Example query service:

```java
public record OrderOverviewItem(
        UUID orderId,
        String orderNumber,
        String customerDisplayName,
        long totalAmountMinor,
        String currency,
        String orderStatus,
        String paymentStatus,
        Instant placedAt) {}

@Service
class OrderOverviewQueries {

    private final OrderOverviewRepository repository;

    OrderOverviewQueries(OrderOverviewRepository repository) {
        this.repository = repository;
    }

    Page<OrderOverviewItem> search(
            OrderSearchCriteria criteria,
            Pageable pageable) {
        return repository.search(criteria, pageable);
    }
}
```

Query criteria should have reasonable bounds, whitelist sortable fields, use stable pagination, and enforce authorization. Do not allow clients to pass arbitrary column names into SQL. If projection data contains fields from multiple modules, visibility permissions must be determined by the application's security rules, not merely by the fact that the fields are already present in the table.

### Pagination and indexing

For large lists, use indexes matching common filter/sort predicates. Offset pagination is easy to implement but can be slow at large offsets and results can shift when data changes. Keyset/cursor pagination based on a stable sort key pair (e.g., `placed_at` and `order_id`) may be better suited for large data streams.

Do not index every field. Indexes increase projection update cost; base them on actual queries and measure with the database execution plan.

## 8. Rebuilding and replaying projections

A projection can become incorrect due to mapper bugs, aggregation rule changes, or schema migrations. A rebuild plan is needed.

Rebuild sources can be:

- An event log/event store actively maintained by the application.
- A Kafka topic with sufficiently long retention or a replayable archive stream.
- Authoritative data from the owning module, via an API/export designed for rebuilding.
- Snapshots combined with an event log from a checkpoint.

**The Event Publication Registry is not an event store.** The registry tracks publication status to listeners and supports replaying incomplete publications according to the configured mechanism; it does not by default retain the complete history of completed events to rebuild projections from scratch. If a full rebuild is needed, you must have a historical source or a way to re-read authoritative data.

### Controlled rebuilds

A rebuild process can consist of:

1. Define the new projection/schema version and authoritative data source.
2. Create a new table or projection generation without deleting the read model currently serving users.
3. Read events/data by checkpoint and apply them in the required order.
4. Record processed event IDs/versions so replays do not create duplicates.
5. Monitor record counts, aggregations, errors, and lag against the active projection.
6. Catch up events generated during the rebuild using a checkpoint/watermark.
7. Switch the query service to the new projection once verification checks pass.
8. Keep the old projection for an appropriate rollback window before cleaning it up.

For large projections, blue-green or shadow rebuilds avoid serving incomplete data. Account for events arriving during snapshot/replay; without a consistent checkpoint, the new projection may miss or doubly apply changes.

### Changing projection logic

When changing how a field is computed, document the projection logic version. If the same events are replayed with new logic, results may differ from the old projection. Generation switching should include metric verification and rollback capability. Do not manually edit rows in a production projection without a way to reproduce the same change from the authoritative data source.

## 9. Module boundaries and data ownership

Spring Modulith helps modules communicate through application events and public APIs. A read model can belong to a Query/Reporting module or to a business module serving its own queries. Wherever it lives, clear ownership must be defined.

Principles:

- The source module emits events describing committed changes; do not let other modules read its internal tables directly to build projections.
- The projection listener depends only on the public event contract and the read-side repository.
- Query controllers call the query API of the module owning the projection.
- Other modules do not update the projection table directly; changes must go through the responsible listener/projection service.
- If a projection needs data from multiple sources, each source module emits events with sufficient contract data or provides an authorized public API.

Do not emit overly granular events tied to individual persistence operations like `OrderRowUpdated`. Events should describe meaningful business changes and carry enough information for consumers to update projections. At the same time, avoid turning events into a dump of the entire aggregate if doing so exposes data or tightly couples consumers to internal structures.

## 10. Testing read models

Tests should confirm that the projection accurately reflects event sequences, handles duplicates/out-of-order events, and can recover from failures.

| Scenario | What to verify |
| --- | --- |
| Creation event | Projection has the right ID, status, amount, and version. |
| Update event | Only relevant fields change; unrelated data is preserved. |
| Duplicate event | An already-processed event ID does not modify the projection a second time. |
| Late stale event | An older version does not overwrite a newer snapshot; gapped deltas follow policy. |
| Projection update rollback | Inbox and projection roll back together so the event can be retried. |
| Listener failure | Incomplete publication can be retried/resubmitted as configured. |
| Rebuild | New projection matches authoritative data/chosen checkpoint. |
| Access control | Queries only return fields and records the user is authorized to view. |
| Pagination | Stable ordering, with no duplicates/missing records under defined conditions. |

Example unit test for a mapper/projection handler:

```java
@Test
void appliesOrderPlacedToOverview() {
    OrderPlaced event = new OrderPlaced(
            eventId,
            orderId,
            "ORD-1001",
            customerId,
            125000L,
            "VND",
            occurredAt,
            1L);

    projection.on(event);

    verify(repository).insertPlaced(
            orderId,
            "ORD-1001",
            customerId,
            125000L,
            "VND",
            occurredAt,
            1L);
}
```

Unit tests verify mapping and handler decisions. Integration tests should run against real transactions/databases or Testcontainers when testing unique constraints, upserts, locking, and rollbacks. Tests for after-commit listeners must explicitly commit transactions; default test transaction rollbacks may prevent listeners from firing as expected.

## 11. Observing and operating

Read models should be monitored like a data pipeline. Useful metrics include:

- Number of pending or incomplete publications per projection listener.
- Age of the oldest unapplied event and latency from event to projection commit.
- Counts of processed events, duplicates, errors, retries, and resubmissions.
- Counts of events skipped due to stale versions or held back due to missing versions.
- Projection size, update rate, query duration, and query error rate.
- Rebuild status, checkpoint/watermark, and divergence between projection generations.

Logs should include `event_id`, `aggregate_id`, `aggregate_version`, `projection_name`, `listener_id`, and correlation ID. Avoid logging sensitive payloads. Dashboards should distinguish between a projection lagging due to backlog, a projection failing due to handler errors, and slow queries caused by indexes/SQL.

Set alerts based on read SLOs. For example, if a new order must appear on screen within 5 seconds, alert when unapplied event age exceeds that threshold. If a projection is used for end-of-day reporting, you can monitor checkpoints on a schedule rather than alerting per second.

## 12. Common design mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Using a read model to enforce invariants needing strong consistency | Eventually consistent data can lead to wrong decisions. | Move the decision back to the module owning the write model. |
| Copying too many fields | Projection becomes hard to update, increasing sensitive data exposure and coupling. | Only keep fields serving identified queries. |
| Not guarding against duplicates | Retries cause double accumulation or repeated updates. | Inbox/event ID in the same projection transaction. |
| Not handling out-of-order events | Old data overwrites newer data. | Aggregate version/sequence and a policy for gaps. |
| Treating the Event Publication Registry as an event store | Cannot rebuild completed history. | Use an authoritative event/data source with appropriate retention. |
| Rebuilding directly on the live serving table | Users see empty or inconsistent data. | Use generation/shadow projections and controlled cutovers. |
| Another module writes directly to the projection | Breaks ownership and complicates tracing. | Update through the owner's projection handler/API. |
| Not measuring read-side lag | Users see stale data without operations noticing. | Monitor backlog, event age, and projection lag. |

## 13. Adoption workflow

When building a read model in a Spring Modulith module:

1. Identify the screens/queries and SLOs to serve.
2. Choose the module owning the projection and define the query API.
3. Define public events from the write model along with the fields the projection needs to receive.
4. Design tables/documents/indexes matching actual filters, sorts, and pagination.
5. Build a listener/projection handler that updates the read side after commit.
6. Record the inbox/event ID and aggregate version in the same transaction as the projection update.
7. Define how to handle eventual consistency, duplicates, out-of-order events, and listener failures.
8. Select the authoritative source, checkpoints, and rebuild/replay procedure.
9. Test mapping, transactions, concurrency, queries, access control, and rebuilds.
10. Monitor projection lag, publication status, query latency, and data discrepancies.

Read models separate how data is organized for reading from how data is protected for writing. When projections are built from application events with clear contracts, idempotent updates, and rebuild capability, Spring Modulith modules can serve queries efficiently while preserving business ownership and module boundaries.
