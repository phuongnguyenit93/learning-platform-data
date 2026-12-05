# Materialized Views

A materialized view is a way of storing precomputed results for faster querying. Instead of joining multiple tables, summing, or aggregating data from scratch on every read, the system prepares a read structure containing data already transformed for query needs. In a Spring Modulith architecture, application events can help update this structure after the business logic in the source module has committed.

For example, the `orders` module owns normalized order data. An operations screen needs to display customer name, payment status, shipping status, and total amount in a list. If every screen load queries multiple tables or calls multiple modules, queries can become slow and create coupling between modules. A materialized read model can pre-store the display data so it can be queried with a simple SQL statement.

## 1. What problem do materialized views solve?

Write models are typically normalized to protect consistency and business rules. Read models instead need to serve one or more specific queries. These two goals are different:

- The write model optimizes for valid state changes and invariant protection.
- The read model optimizes for searching, filtering, sorting, pagination, and displaying data.

When read data is assembled from multiple aggregates or multiple modules, a direct query may require multiple joins, computations, or cross-module calls. This increases latency and makes the reading module depend on the internal schemas of other modules.

A materialized view stores pre-prepared results. For example, a row in `order_summary` can hold `orderId`, `customerName`, `totalAmount`, `paymentStatus`, `shippingStatus`, and `lastUpdatedAt`. The list screen only needs to read this table instead of aggregating from multiple sources every time.

In return, the system must update the read model when source data changes and accept a degree of synchronization lag if updates occur asynchronously. Therefore, a materialized view is a design choice driven by query patterns and consistency requirements, not a full copy of every write table.

## 2. Distinguishing database materialized views and projection tables

The term materialized view is commonly used for two related but distinct implementations:

| Implementation | How data is updated | Considerations |
| --- | --- | --- |
| Database-managed materialized view | The database stores the result of a query and refreshes it via the DBMS mechanism, such as periodic or on-demand refresh. | Refresh mechanics, locking, data freshness, and concurrent refresh support depend on the database. |
| Application-managed projection table | Application events or a synchronization process updates a table designed specifically for querying. | The application must handle event ordering, duplicates, retries, rebuilds, and lag observability. |

In Spring Modulith, a common approach is using application events and transactional listeners to update a projection table. This table is often called a materialized read model. It is not automatically a native database materialized view, and Spring Modulith does not automatically create or refresh that table simply because a module emits events.

If you choose a native materialized view, rely on the capabilities and limits of the database engine in use. If you choose an application-managed projection table, design the listener and recovery workflow as part of the event delivery pipeline.

## 3. Where materialized views fit in Spring Modulith

Spring Modulith helps modules communicate via application events. The source module emits an event describing a business change that occurred; the module owning the read model receives the event and updates its read data.

```mermaid
flowchart LR
    W[Orders module<br/>Write model] -->|commit + publish OrderPlaced| E[Application event]
    E --> L[Read model listener]
    L --> P[(order_summary<br/>Projection table)]
    Q[Query service] --> P
    Q --> UI[Order list / dashboard]
```

A typical flow:

1. The `orders` module validates the command and saves changes to the write model within a transaction.
2. The source module emits `OrderPlaced` within that transaction.
3. After the transaction commits, the listener updates the projection table.
4. The query service reads the projection table to return data to the UI or API.

For listeners that need after-commit execution and tracked publications, `@ApplicationModuleListener` is an appropriate choice. This annotation provides an asynchronous listener and a separate transaction according to Spring Modulith's mechanism. The Event Publication Registry tracks publications to transactional listeners so the application knows which publications have completed and which remain incomplete.

The registry helps track event delivery; it does not define the read model structure, aggregation rules, or queries. The module owning the projection remains responsible for updating data accurately and idempotently.

## 4. Designing query-driven read models

Start from the questions the screen or API needs to answer, then design the projection table. For example, an order list page needs to:

- Filter by payment status and shipping status.
- Search by order ID or customer name.
- Sort by creation time or most recent update time.
- Display total amount and statuses without calling other modules individually.

A table can be designed as follows:

```sql
CREATE TABLE order_summary (
    order_id UUID PRIMARY KEY,
    customer_name VARCHAR(200) NOT NULL,
    total_amount DECIMAL(19, 2) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    payment_status VARCHAR(30) NOT NULL,
    shipping_status VARCHAR(30) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    last_updated_at TIMESTAMP NOT NULL
);

CREATE INDEX idx_order_summary_payment_created
    ON order_summary (payment_status, created_at DESC);

CREATE INDEX idx_order_summary_shipping_created
    ON order_summary (shipping_status, created_at DESC);
```

This is an illustrative schema; UUID, timestamp types, and index syntax should be adjusted for your application's database. Include in the projection only the fields needed for queries. If a field is not used for filtering, sorting, or display, consider whether storing it is actually necessary.

Projections can denormalize data from multiple modules. For instance, `customerName` could come from a customer event or a snapshot of the name at order placement. Define the semantics clearly: name at order placement or the customer's current name. If semantics are unclear, the projection may display data that is type-valid but business-incorrect.

Indexes should be based on actual queries. Indexing every column increases write cost and storage size. Measure common queries, pagination, and data distribution before adding indexes.

## 5. Publishing events with sufficient data for projections

An event should be an immutable DTO carrying the data needed for the listener to update the read model without accessing entities managed in the source transaction.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        String customerName,
        BigDecimal totalAmount,
        String currencyCode,
        Instant occurredAt) {
}
```

The source module emits the event after creating the order:

```java
@Transactional
public UUID placeOrder(OrderRequest request) {
    Order order = orders.save(Order.create(request));

    events.publishEvent(new OrderPlaced(
            UUID.randomUUID(),
            order.getId(),
            order.getVersion(),
            order.getCustomerNameAtPlacement(),
            order.totalAmount(),
            order.currencyCode(),
            clock.instant()));

    return order.getId();
}
```

`Order`, `OrderRepository`, `OrderRequest`, and `clock` are illustrative application components. In a real system, the event ID should be generated once per logical emission and kept stable across retries or externalization. Do not generate a new event ID each time the same event is resent.

The payload must carry enough data for the listener to update the projection. If the listener must call back into the source module to load the entity, the read model will depend on current state rather than the event snapshot. That approach can lose historical semantics or introduce additional coupling. Only query the source when business rules genuinely require current state and module boundaries allow it.

## 6. Updating projections with transactional listeners

The module owning the read model registers a listener to update the projection table after commit:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderSummaryProjection {

    private final OrderSummaryRepository summaries;

    OrderSummaryProjection(OrderSummaryRepository summaries) {
        this.summaries = summaries;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        summaries.createFrom(event);
    }
}
```

The example shows the listener belonging to the module that owns the projection. `OrderSummaryRepository.createFrom` is an application-defined method for persisting read data. It must execute inside the listener's transaction so projection changes are atomic.

When the source transaction rolls back, events and publications registered within that transaction are not committed as pending deliveries. When the source transaction commits, the listener runs via the after-commit mechanism. If the listener fails before the publication is marked complete, the registry can retain the incomplete status for reprocessing according to the application's configuration and recovery workflow.

Do not assume every plain `@EventListener` has the same guarantees as `@ApplicationModuleListener`. Choose the appropriate listener type and verify the transaction configuration, persistence adapter, and Spring Modulith version in use.

## 7. Idempotency and handling duplicate events

A listener can be invoked again if the process stops after updating the projection but before the registry records the publication as complete. Therefore, read model updates must be idempotent: processing the same event multiple times still produces the same correct result.

One approach is storing the processed event ID in the same transaction as the projection changes:

```sql
CREATE TABLE projection_processed_event (
    projection_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (projection_name, event_id)
);
```

Inside the listener transaction, the application records the event ID, updates the projection, and commits both together. If the event is redelivered, the unique constraint indicates the event was already applied. Handle duplicate keys in a way that never marks the transaction successful if the projection was not properly updated.

Another option is updating the projection in a set-state style from snapshot events. For example, `OrderPlaced` can insert or update the same row with deterministic values. However, operations that increment counters or add amounts like `total = total + event.amount` are not idempotent without a deduplication key.

## 8. Event ordering and aggregate version

If a projection receives multiple events for the same aggregate, they can arrive duplicated or out of order due to retries, asynchronous execution, or delivery reordering. Include an aggregate version or sequence in events so the projection can detect stale and missing events.

Example event sequence:

| Aggregate version | Event | Read model change |
| --- | --- | --- |
| 1 | `OrderPlaced` | Insert order row with initial status. |
| 2 | `PaymentCaptured` | Update `payment_status`. |
| 3 | `OrderShipped` | Update `shipping_status`. |

When events are full snapshots and each event describes the entire state to store, the projection can ignore events with a version older than the current version. When events describe deltas or mandatory transitions, skipping an intermediate version can corrupt the result; the projection must detect the gap and wait, retry, or investigate.

A conditional update can use PostgreSQL-style SQL:

```sql
INSERT INTO order_summary (
    order_id, customer_name, total_amount, currency_code,
    payment_status, shipping_status, aggregate_version,
    created_at, last_updated_at
)
VALUES (
    :orderId, :customerName, :totalAmount, :currencyCode,
    'PENDING', 'NOT_SHIPPED', :version,
    :createdAt, :updatedAt
)
ON CONFLICT (order_id) DO UPDATE
SET customer_name = EXCLUDED.customer_name,
    total_amount = EXCLUDED.total_amount,
    currency_code = EXCLUDED.currency_code,
    aggregate_version = EXCLUDED.aggregate_version,
    last_updated_at = EXCLUDED.last_updated_at
WHERE order_summary.aggregate_version < EXCLUDED.aggregate_version;
```

This is illustrative PostgreSQL syntax for a version-conditional update, not portable SQL. For delta events, the repository must verify the next expected version atomically and avoid applying version 3 while version 2 is still missing if both are required.

If a projection only subscribes to a subset of an aggregate's events, versions observed by the projection will not necessarily increment consecutively. Choose a projection-specific sequence or design gap logic based on the subset of events actually required; do not mechanically enforce `currentVersion + 1`.

## 9. Updating and deleting data in read models

A projection is typically updated by multiple event types:

- `OrderPlaced` creates a new row.
- `PaymentCaptured` updates payment status.
- `PaymentRefunded` updates refund information.
- `OrderShipped` updates shipping status.
- `OrderCancelled` updates order status.

For partial-update events, the repository should modify only the fields owned by that event. Avoid overwriting the entire row with incomplete data, which resets fields managed by other events to null or defaults.

When an aggregate is deleted, decide whether the projection deletes the row, keeps a tombstone, or displays a deleted status. With physical deletion, a retried old event could recreate the deleted row. A tombstone can retain the aggregate ID, last version, and deletion timestamp to block late stale events.

If projection data is used for audits or historical reporting, do not delete it merely because the write model removed a record. Define retention and data-hiding rules individually for each read model.

## 10. Query services reading from materialized views

Query services should return data from the projection tailored to reader needs and avoid placing write business logic on the read path.

```java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class OrderQueryService {

    private final OrderSummaryRepository summaries;

    OrderQueryService(OrderSummaryRepository summaries) {
        this.summaries = summaries;
    }

    OrderSummaryView getOrder(UUID orderId) {
        return summaries.findViewByOrderId(orderId)
                .orElseThrow(() -> new OrderSummaryNotFoundException(orderId));
    }
}
```

`OrderSummaryView` can be a Spring Data projection DTO or an application-defined read type. The query service does not need to load the full aggregate if the screen only needs a handful of materialized fields.

For large lists, use stable pagination, sort by indexed columns, and add a unique tie-breaker such as `order_id`. Avoid deep offset pagination if data grows rapidly; keyset pagination may be more suitable. Filters and indexes must align with actual queries.

Keep data ownership clear: the module owning the projection can expose a query API or a stable read interface. Other modules should not access the projection's internal tables directly if doing so creates coupling to the storage schema.

## 11. Eventual consistency and read experience

Because listeners typically run after commit and asynchronously, the write model may already be updated while the read model has not yet received the event. This is eventual consistency. Latency can be just a few milliseconds under normal conditions, but it can grow when listeners slow down, databases are busy, or publications require retries.

For example, a user creates an order and immediately loads the detail page. If the page reads from `order_summary`, the row may not exist yet. Decide the product behavior:

- Return data from the write request so the UI immediately displays the order ID and newly created details.
- Return a `processing` or `projection_pending` status until the read model is ready.
- Allow temporary queries against the authoritative source for screens requiring read-after-write.
- Poll or subscribe to projection status if the experience needs automatic updates.

Do not assume queries immediately following a command always see projection data. If reading the written version must be guaranteed, return the aggregate version from the command and allow the query service to wait up to a clear timeout until the projection reaches that version. When the timeout expires, return a pending status or appropriate fallback without blocking requests indefinitely.

## 12. Rebuilding and backfilling materialized views

Projections can become incorrect due to bugs, changing aggregation rules, or needing new fields. The system needs a way to rebuild the read model.

There are two common sources:

- **Authoritative data source:** read the write model or domain tables and recreate the projection from current snapshots. This suits read models representing current state, though it cannot reconstruct deleted history if the source does not retain it.
- **Durably stored event log:** replay events in the required order to build the projection. This can reconstruct richer history, but requires events to be retained long enough, old schemas to remain readable, and controlled replay execution.

The Spring Modulith Event Publication Registry is a mechanism for tracking publication delivery status to listeners; it should not be assumed by default to be an event store retaining the entire history of completed events for rebuilding projections. If full history replay is needed, maintain a clearly designed event log/outbox/archive source.

A safe rebuild process can use a shadow table:

```mermaid
flowchart TD
    A[Choose watermark W] --> B[Create new projection table]
    B --> C[Backfill snapshot or replay up to W]
    C --> D[Emit/read changes after W]
    D --> E[Compare counts and sample data]
    E --> F{New projection valid?}
    F -->|No| G[Investigate and continue rebuild]
    G --> D
    F -->|Yes| H[Switch queries to new projection]
    H --> I[Keep old table during rollback window]
```

The watermark defines the boundary between snapshot data and events to replay. If backfill and live events lack a consistent cutover point, a change can be missed or applied twice. Design a way to capture changes during backfill and use event IDs/versions for deduplication.

## 13. Migrations when projection structure changes

When adding fields or changing aggregation logic, schema migrations and backfills of historical data may be needed. Avoid altering the live queried structure directly while listeners and APIs still run under old assumptions.

An expand-contract sequence:

1. Add new columns or tables in a way compatible with existing code.
2. Update the listener to write new data while maintaining legacy fields during the transition period.
3. Backfill existing data in bounded batches that can resume after failures.
4. Compare projection data against the authoritative source and verify critical queries.
5. Switch the query service to the new structure.
6. Stop writing to and drop the old structure once the rollback window has passed.

If a read model is used by multiple modules or applications, its schema is a contract that must be managed. Prefer a stable query API rather than letting consumers depend directly on physical tables.

## 14. Testing materialized views

Tests must verify both how projections are updated and how they are queried:

- **Commit:** when a command commits, events are registered and listeners can update the projection after commit.
- **Rollback:** when the source transaction rolls back, the projection is not updated by events from that transaction.
- **Projection mapping:** each event creates or updates the correct fields in the read model.
- **Duplicate:** processing the same event multiple times does not produce duplicate results.
- **Out-of-order:** stale events or version gaps are detected according to the chosen policy.
- **Partial update:** an event updating one field does not accidentally wipe data managed by another event.
- **Delete/tombstone:** deletion events prevent late stale events from recreating invalid data.
- **Query contract:** filters, sorting, pagination, and access control return accurate results.
- **Rebuild:** a new projection is built from snapshots/event logs and can cut over without missing changes.
- **Failure recovery:** listener failures do not falsely mark publications complete and can be recovered.

For after-commit listeners, tests wrapped in a transaction that rolls back may not trigger listeners as in production. Create explicit transaction boundaries and confirm the source transaction genuinely commits before inspecting the projection.

## 15. Observing projection freshness and health

A read model can query fast while serving stale data. Therefore, observe both query performance and projection freshness.

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Projection lag | Time elapsed from when an event occurred until the projection updates. |
| Age of oldest unprocessed event | Detects stuck publications. |
| Incomplete publications per listener | Measures backlog requiring processing or investigation. |
| Listener processing duration/error rate | Identifies slow or failing listeners. |
| Projection row count and version watermark | Detects missing data or rebuilds falling behind. |
| Query latency and rows scanned | Evaluates whether the read model actually serves queries efficiently. |
| Rebuild duration and mismatch count | Tracks quality and progress of projection regeneration. |

Logs should carry event ID, aggregate ID, aggregate version, projection name, and correlation ID to link commands, publications, and queries. Avoid logging full payloads when metadata alone is sufficient for investigation.

You can expose a `projectionUpdatedAt` field or watermark so UIs and operators know how current the read data is. Do not use timestamps alone to confirm all events have been applied; versions or sequences are more reliable when detecting gaps.

## 16. When should you use materialized views?

Materialized views fit when one or more read queries are expensive, the source data structure does not match display needs, or data must be aggregated across multiple modules while keeping ownership boundaries clear.

They may be unnecessary when current queries are simple, data is small, or read requirements must always reflect the latest state in the same transaction. Each projection adds another structure to synchronize, monitor, migrate, and rebuild. Measure current queries and define consistency requirements before adding more read models.

Do not use projections as the canonical data source for write commands. If a user needs to change order status, the command must go through the module owning the aggregate and check invariants against the write model. Read models exist solely for reading and can be rebuilt from authoritative sources.

## Common mistakes

- Treating an application-updated projection table as a native database materialized view.
- Putting managed JPA entities or aggregates into event payloads.
- Updating projections with additions or counter increments without idempotency.
- Assuming events always arrive in order and are never redelivered.
- Using the Event Publication Registry as an event store to replay full history.
- Lacking a rebuild procedure when projections become wrong or need schema changes.
- Failing to handle eventual consistency on screens reading immediately after writes.
- Allowing other modules to access internal projection tables directly and couple to projection schemas.
- Deleting projection rows without tombstones/versions to block late stale events.
- Monitoring only query latency while ignoring projection lag and publication backlog.

## Design and operations checklist

- [ ] Read model is designed from actual queries and contains only required data.
- [ ] Choice between native database materialized view and application-managed projection table is explicitly made.
- [ ] Module owning the projection and query API is identified.
- [ ] Event DTOs are immutable, contain sufficient data, and carry appropriate event IDs/aggregate versions.
- [ ] After-commit listener is configured with the appropriate transactional mechanism.
- [ ] Projection updates are idempotent and handle duplicates/out-of-order events per policy.
- [ ] Multi-field updates are saved within a consistent transaction.
- [ ] Eventual consistency and read-after-write behavior are defined for UIs/APIs.
- [ ] Authoritative source and backfill/rebuild procedure with clear watermarks exist.
- [ ] Projection migrations have an expand-contract strategy and rollback capability.
- [ ] Tests cover commit, rollback, duplicates, ordering, queries, and recovery.
- [ ] Metrics cover projection lag, backlog, listener errors, and query performance.

Materialized views turn business data into read structures tailored to query demands. When projections are updated via after-commit application events with idempotency, version control, and clear rebuild procedures, modules can serve fast queries while preserving write-model ownership and domain boundaries.
