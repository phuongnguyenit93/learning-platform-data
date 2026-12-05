# Updating Projections

A projection is a data structure optimized for a specific read pattern. In an event-driven architecture, a projection is updated by receiving events describing business changes and applying them to a read model. This organization allows the reading module to query data according to its needs without directly accessing the entities or internal repositories of the module owning the domain logic.

With Spring Modulith, application events establish communication boundaries between modules within the same application. One module publishes an event after a business change; the module owning the projection registers a listener to update its read data. The listener must handle transactions, duplicates, ordering, and failures explicitly because the read model can lag behind the data source and must be recoverable.

This lesson covers how to design projections, implement listeners that update read models, maintain consistency when events are redelivered or arrive out of order, rebuild projections, and test the update flow.

## 1. Projections and read models

A write model is designed to protect business rules and manage aggregate state. A read model is designed to answer queries quickly, often aggregating data from one or more sources.

For example, the Order module owns the order aggregate. An admin screen needs to display a list of orders with customer name, line-item count, total amount, and payment status. Instead of having the screen directly query multiple aggregates and other modules, the system can maintain an order_summary projection:

~~~text
OrderPlaced       ─┐
OrderLineAdded     ├──> OrderSummaryProjection
OrderPaid         ─┤
OrderCancelled    ─┘             |
                                v
                         order_summary
                                |
                                v
                         Query / REST API
~~~

A read model can be a relational table, document, cache, or search index. What matters is that it has a defined data source and update rules. Projections can often be recreated from event history or canonical data sources if the storage design allows it.

A projection does not have to be a full copy of an aggregate. Store only the fields needed for queries. If there are multiple distinct query patterns, you can create multiple independent projections instead of one giant table serving every screen.

## 2. Projection update flow with Spring Modulith

In a Spring Modulith application, the source module publishes an application event after a business change. The reading module registers a listener to receive that event. Module boundaries mean the source module does not need to know where the projection is stored or how it is queried.

Example flow:

~~~mermaid
sequenceDiagram
    participant O as Order module
    participant DB as Database
    participant R as Publication Registry
    participant P as Projection listener
    participant Q as Query API

    O->>DB: Save Order changes
    O->>R: Publish OrderPlaced
    R->>DB: Record publication in same transaction
    DB-->>O: Commit
    R->>P: Deliver event after commit
    P->>DB: Update order_summary
    P-->>R: Listener complete
    R->>DB: Mark publication complete
    Q->>DB: Read order_summary
    DB-->>Q: Read model
~~~

Spring Modulith's Event Publication Registry can track publications per listener and help recover incomplete publications when configured with appropriate persistence. When a listener finishes successfully, the publication is marked complete; a failed listener can be resubmitted.

The publication registry does not replace the projection store. The registry tracks event delivery to listeners; the projection store holds the read data built by listeners. The two serve different lifecycles and purposes.

### 2.1. Designing events around business changes

Events should describe something that has happened, such as OrderPlaced, OrderPaid, or OrderCancelled. Avoid naming events after query operations or commands like GetOrderSummary.

An event needs a stable identifier and enough data for the projection to update without reading back mutable state from the aggregate. Example:

~~~java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        long orderVersion,
        UUID customerId,
        String customerName,
        BigDecimal total,
        Instant occurredAt
) {}
~~~

Whether to include customerName in the event or send only customerId depends on the business contract. If the projection needs the name at the time of order placement, the event should carry a snapshot with that meaning. If the name must always reflect the current value, the projection must also receive customer profile update events or query a controlled data source.

Events are contracts between modules. Publish only necessary data, use immutable types, and avoid relying on JPA entities or lazy associations.

### 2.2. Publishing inside the business transaction

The event must be published in the same transaction as the business change so listeners do not process a change that rolled back. With a properly configured publication registry, the publication record also participates in this transaction.

~~~java
@Service
@RequiredArgsConstructor
class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        Order order = Order.place(command);

        orders.save(order);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.getId(),
                order.version(),
                command.customerId(),
                command.customerName(),
                order.total(),
                clock.instant()
        ));

        return order.getId();
    }
}
~~~

The method must actually execute inside a Spring-managed transaction. Keep transaction proxies and self-invocation in mind when designing service call paths.

## 3. Listeners that update projections

A listener in the module owning the read model can use @ApplicationModuleListener to receive events after the source transaction commits. This annotation supports asynchronous execution and a dedicated transaction for the listener according to Spring Modulith semantics.

Example:

~~~java
@Component
@RequiredArgsConstructor
class OrderSummaryProjectionListener {

    private final OrderSummaryProjectionRepository projections;

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        OrderSummary summary = OrderSummary.from(event);
        projections.insert(summary);
    }
}
~~~

For subsequent update events, the listener applies the corresponding change:

~~~java
@ApplicationModuleListener
void on(OrderPaid event) {
    projections.markPaid(
            event.orderId(),
            event.orderVersion(),
            event.paidAt()
    );
}
~~~

If using @TransactionalEventListener(phase = AFTER_COMMIT) instead of @ApplicationModuleListener, explicitly configure asynchronous execution and a separate transaction if the projection needs a transaction. Do not assume a listener has a transaction just because it runs after commit.

### 3.1. Keeping projection update transactions short

A single event handling invocation should update the projection and record the processed event within the same database transaction. Avoid long network calls inside the projection transaction. If the projection needs data from another system, consider including the needed data in the event or creating an enrichment step with its own timeout and retry logic.

For example, the repository can use a database-appropriate upsert statement to create or update a projection row. With JPA, you can read the projection entity and update it; at higher volumes, JDBC batching or an upsert statement may be more efficient.

Choose the write strategy based on concurrency and performance requirements. Crucially, the projection update and the checkpoint/idempotency record must commit together.

## 4. Idempotency: safely handling duplicate events

Events can be delivered multiple times. A listener might complete its projection transaction and then the application stops before the publication is marked complete; upon recovery, the event can be resubmitted. A broker/outbox can also redeliver messages after a timeout.

If a listener accumulates values without deduplication, the same event could double-count totals or quantities.

An inbox/processed-event table can store processed event IDs:

~~~sql
CREATE TABLE projection_processed_event (
    projection_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (projection_name, event_id)
);
~~~

The listener registers the event ID before applying the projection:

~~~java
@Transactional
public void apply(OrderPlaced event) {
    boolean firstDelivery = processedEvents.tryRegister(
            "order-summary",
            event.eventId()
    );

    if (!firstDelivery) {
        return;
    }

    projections.insert(OrderSummary.from(event));
}
~~~

tryRegister must rely on a unique constraint and an atomic insert operation. If the event ID already exists, the listener skips the side effect. Recording the event ID and updating the projection must occur in the same transaction:

- If the transaction rolls back, both the event ID and the projection update roll back together.
- If the transaction commits, any redelivery sees the event ID and does not apply it again.

Do not split deduplication recording into an independent transaction. If the dedupe record commits first while the projection update rolls back, the event will be skipped on the next delivery even though the projection was never updated.

If there are multiple projections, each projection needs its own dedupe namespace. The same event can be applied once to order-summary and once to customer-order-count.

## 5. Event ordering and aggregate version

Idempotency prevents duplicate processing, but it does not automatically solve out-of-order events. For instance, OrderPaid can arrive before OrderPlaced due to asynchronous listeners, retries, or multiple event delivery paths.

If the projection needs to apply the full sequence of changes, events should carry a monotonically increasing aggregate version or sequence. The projection stores the last applied version:

~~~text
order_id | status | total | version
---------+--------+-------+--------
A-101    | PAID   | 120.0 | 4
~~~

When receiving an event:

- event.version <= projection.version: stale or duplicate event; ignore per policy.
- event.version == projection.version + 1: safe to apply next.
- event.version > projection.version + 1: gap detected; do not apply the event until the missing range is resolved.

Example:

~~~java
@Transactional
public void apply(OrderEvent event) {
    OrderSummary summary = projections.findForUpdate(event.orderId())
            .orElseGet(() -> OrderSummary.empty(event.orderId()));

    if (event.orderVersion() <= summary.version()) {
        return;
    }

    if (event.orderVersion() != summary.version() + 1) {
        throw new ProjectionVersionGapException(
                event.orderId(),
                summary.version(),
                event.orderVersion()
        );
    }

    summary.apply(event);
    projections.save(summary);
}
~~~

The example assumes every version emits an event to the projection. If the projection only consumes a filtered subset of events, the aggregate's sequence can have legitimate gaps. In that case, you need a projection-specific sequence or a version rule aligned with the consumed event set.

Do not use timestamps as the sole ordering key when the aggregate has a reliable version. Two events can share the same timestamp; clocks across nodes can skew.

### 5.1. Handling event gaps

When a gap is detected, there are several options:

- Let the listener fail in a controlled way so the publication is retried after the missing event is processed.
- Store the event in a per-aggregate waiting inbox, then apply it once the sequence is complete.
- Re-read the missing event from a historical storage source.
- Rebuild the affected aggregate's projection from snapshots/event history.

Do not silently skip a gap and continue. The projection might look valid while holding an incorrect state.

## 6. Updating projections under concurrency

Multiple listeners or multiple application instances may update a projection concurrently. If two transactions both read version 3 and both write version 4, one update can overwrite the other.

Several strategies:

**Optimistic locking:** store the version and use @Version or a version-conditional update. If an update fails due to a conflict, retry after re-reading.

**Pessimistic locking:** lock the projection row per aggregate when applying an event. This serializes updates, though it can reduce throughput and requires avoiding long transactions.

**Atomic update:** use an update/upsert statement with a version condition in the database. Example:

~~~sql
UPDATE order_summary
SET status = :status,
    version = :new_version
WHERE order_id = :order_id
  AND version = :expected_version;
~~~

If the updated row count is 0, distinguish between the projection not existing yet, a stale event, or a version gap. Never treat every 0-row update as success.

**Partitioning/serialization by aggregate:** if the transport supports ordering keys, events for the same aggregate can be processed sequentially. However, internal asynchronous application listeners do not automatically provide broker-style partitioning guarantees; you still need version checks or locking at the projection.

Choose a strategy based on aggregate volume, event rate, and consistency requirements. Never lock the entire table just to guarantee ordering for a single aggregate.

## 7. Projections and eventual consistency

With asynchronous listeners, the source transaction can commit before the projection is updated. During that interval, queries read the older model. This is eventual consistency.

APIs and UIs must reflect this. If a user just created an order and immediately queries the list, the projection might not yet contain the new order. Some ways to handle this:

- Return confirmation data from the command response rather than relying on the read model immediately.
- Return a pending status or projection version so the client can refresh.
- Use a correlation ID or aggregate version so a query waits until the projection catches up to a required milestone.
- For selected critical queries, read the write model directly in a controlled manner while waiting.

Do not turn every query into a synchronous wait for the projection; that defeats the benefits of asynchronous processing and can create heavy load.

A read model should publish its expected latency and have a metric measuring the time from event occurredAt to projection updatedAt. When latency exceeds the threshold, alert.

## 8. Projections for multiple query patterns

A single aggregate can feed multiple read models:

- order_summary for order lists and statuses.
- order_detail for the detail screen.
- customer_order_stats for order counts and total spending.
- daily_sales for daily reporting.

Each projection has its own schema and listener tailored to a specific query. This avoids a multipurpose table with excessive joins and complex conditions.

Do not let the source module know which projections exist. The source module simply publishes events with a stable contract. Reading modules independently register listeners and own their read data.

When a projection needs data from multiple modules, it can combine events from those sources. Clearly define how to handle events that arrive asynchronously and source data that changes independently. For example, an order projection containing customer names must decide whether to preserve the name at placement time or always show the latest name.

## 9. Rebuilding and versioning projections

A projection may need to be rebuilt when schemas change, calculation logic has a bug, or data becomes corrupted. Rebuilding from event history should be executed as a dedicated process.

A safe approach is creating a new projection generation:

1. Create a new projection table or namespace, e.g., order_summary_v2.
2. Pick a consistent sequence point or snapshot baseline.
3. Read historical events from that point in the required order.
4. Apply events to the new generation with its own dedupe/checkpoint tracking.
5. Monitor event counts, sequence gaps, and errors.
6. Catch up newly generated events arriving after the snapshot point.
7. Verify invariants and cut queries over to the new generation.
8. Retain the old generation for the defined rollback period.

Do not share the old generation's processed-event table if that causes all historical events to be treated as already processed. Each generation needs its own idempotency/checkpoint namespace.

If the source is the Event Publication Registry, remember that the registry does not by default retain the complete history of completed events. Use an event store, outbox archive, or appropriate snapshot/history source. Before rebuilding, verify source data retention and schema versions.

## 10. Retries and listener recovery

When a listener fails due to temporary database unavailability or dependency timeouts, the publication may remain incomplete. Spring Modulith provides IncompleteEventPublications to query and resubmit incomplete publications according to the API of the version in use.

Do not resubmit indefinitely without classifying errors. Transient failures can be retried with backoff; schema errors or invalid data require quarantine and investigation. Listeners must be idempotent so retries do not duplicate results.

For projection events externalized through a broker, consumers need bounded retries, dead-letter/quarantine handling, and an appropriate replay mechanism. Failed events should record event ID, aggregate ID, version, projection name, and failure reason for tracing.

When a projection needs to reprocess an event that previously completed, that is a historical replay rather than resubmitting an incomplete publication. Use the right storage source and a dedicated replay flow.

## 11. Observing projection health

A well-operated projection needs to report how far it has caught up and whether any events were missed.

Metrics to include:

- Counts of events received, applied, skipped as duplicates, and failed.
- Projection lag: time from event occurredAt until the projection updates.
- Aggregate version gaps and count of events awaiting sequence completion.
- Incomplete publications per listener.
- Retry counts, quarantined event counts, and age of the oldest failed event.
- Processing duration by projection/event type.
- Rebuild progress by generation, batch, and checkpoint.

Logs should include eventId, aggregateId, aggregateVersion, projectionName, correlationId, and generation. Avoid logging full payloads or sensitive data. When errors happen, it must be possible to identify which event failed to apply and which projection was affected.

Dashboards should distinguish between received events, applied events, deduplicated events, and pending events. Total broker-acknowledged messages cannot substitute for the count of events committed by the projection.

## 12. Testing projection updates

Unit tests are useful for verifying event-to-read-model mapping and calculation rules. Integration tests should check transactions, unique constraints, versions, persistence, and recovery.

| Scenario | What to verify |
|---|---|
| Valid OrderPlaced | Projection is created with the right data |
| Subsequent OrderPaid | Status and version are updated |
| Same event delivered twice | Projection changes only once |
| Two events for same aggregate arrive out of order | Gap is detected and does not corrupt the projection |
| Two concurrent update events | Optimistic/pessimistic locking prevents lost updates |
| Projection transaction rolls back | Dedupe record and projection update roll back together |
| Listener throws exception | Publication remains incomplete and is recoverable |
| Application restart | Durable publication/checkpoint allows continuation |
| New projection generation | Can rebuild independently of the old generation |
| Old event schema | Mapper/upcaster handles or rejects cleanly |
| Late-arriving event | Projection applies per version or defined policy |
| Rebuild in progress | Queries still use the stable generation until cutover |

If a test method opens its own transaction and rolls back at the end, AFTER_COMMIT listeners may not run. Explicitly commit transactions in tests or use an appropriate test harness to verify the commit phase properly. For asynchronous listeners, wait for completion conditions using latch/Awaitility or controlled synchronization, never fixed sleeps.

An important integration test is proving that the projection update and the processed event record commit together or roll back together. That is the requirement for deduplication to genuinely protect read data.

## 13. Common design mistakes

**Letting the query module read the source module's repository directly.** This increases coupling and can cross module boundaries. Create a read model owned by the reading module.

**Using entities as event payloads.** Entities have lazy associations and unstable persistence structures. Use immutable event DTOs.

**Treating listener completion as broker acknowledgement.** Internal publications and out-of-process messages are two different boundaries.

**Lacking idempotency.** Retries or resubmissions can accumulate data multiple times. Use an event ID with a unique constraint in the same transaction.

**Not checking versions.** Out-of-order events can overwrite newer state. Store the aggregate version and handle gaps explicitly.

**Swallowing exceptions and letting publications complete.** The registry may never know the projection was not updated. Only catch errors when handled successfully or transitioned to a tracked failure state.

**Rebuilding directly over a projection serving live queries.** Users can read half-old, half-new data. Use a new generation and a controlled cutover.

**Using the registry as an event store.** The publication registry exists to track listener delivery, not by default as a complete event history. Maintain a proper historical source for long-term replay.

**Not measuring projection lag.** The system can silently fall behind on updates. Monitor lag, gaps, and incomplete publications.

## 14. Projection design workflow

When adding a new read model in a Spring Modulith module, follow these steps:

1. Identify the query and the minimum data to return.
2. Choose the business events that serve as the update source.
3. Design the event contract with appropriate event ID, aggregate ID, and version.
4. Place the projection in the module owning the query.
5. Publish events within the business transaction and configure after-commit listeners.
6. Update the projection along with dedupe/checkpoints in a single transaction.
7. Define policies for ordering, concurrency, and event gaps.
8. Design eventual consistency behavior and how APIs reflect projection lag.
9. Prepare the history source and rebuild/replay procedure.
10. Test duplicates, rollbacks, restarts, concurrency, and cutovers.

Projections are read data built from business events. With Spring Modulith, application events allow source and reading modules to communicate via stable contracts; the Event Publication Registry helps track incomplete listeners. When listeners are idempotent, validate versions, update read models transactionally, and have a dedicated rebuild procedure, projections can recover from failures and serve queries without tightly coupling modules together.
