# Projections from Events

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable Spring Modulith modules to communicate via business events, reducing direct dependencies and protecting domain boundaries. An application can use those events to build **projections**: data organized specifically for the reading, searching, reporting, or display needs of a use case.

Projections are typically part of a **read model** in a CQRS architecture. When business state changes, the module that owns the data publishes an event describing the change. A listener receives the event and updates the appropriate read structure. As a result, a screen or query API does not need to join multiple domain tables on every read, and the module building the read model does not need to access the publishing module's internal repositories directly.

## 1. What are projections and read models?

A projection is the result of transforming one or more events into structured data for querying. A read model is a data model optimized for the questions the application needs to answer. A projection can be a table row, a document, a search record, or an aggregated structure.

For example, an Order module owns orders and publishes events such as OrderPlaced, OrderConfirmed, and OrderCancelled. A read model for an order list page might hold orderId, customerId, status, total amount, and last updated timestamp. Upon receiving an event, a listener updates the projection so the list API reads directly from that structure.

| Concept | Responsibility |
| --- | --- |
| Write model | The model and rules used to perform business state changes. |
| Domain/application event | Describes a business event that occurred and the data needed by consumers. |
| Projection | Transforms events into a data representation suitable for querying. |
| Read model | The data structure and API serving one or more read needs. |
| Projector | The listener or component that processes events to update a projection. |

A single event can update multiple different projections. OrderPlaced can update a customer's order list, daily revenue metrics, and a read model serving an operations screen. Each projection has its own purpose, structure, and update cadence.

## 2. Why build read models from events?

In a modular system, each module owns its own data and business rules. A composite screen may require data from Order, Customer, and Payment. If the query API calls the internal repositories of all three modules directly, it creates coupling to their storage schemas and makes module boundaries harder to change.

Instead, each module publishes events with stable semantics. A query module or component receives those events and maintains its own read model. The read API only queries the read model.

Common benefits:

- Queries are optimized for a specific screen or use case.
- Fewer joins or synchronous cross-module calls on the read path.
- The query module can choose its own data structure without changing the write model.
- A single event can feed multiple independent projections.
- Read models can be rebuilt from a durable event source or appropriate snapshot data.

In return, because read models are updated asynchronously, they can lag behind the write model. This is eventual consistency. APIs and UIs must accept or surface that delay rather than assuming read data changes instantaneously in the same write transaction.

## 3. Flow from event to projection

Suppose Order publishes OrderConfirmed after the order confirmation transaction commits. The OrderSummary module listens for the event and updates the order list projection.

~~~mermaid
sequenceDiagram
    participant O as Order module
    participant R as Event Publication Registry
    participant L as OrderSummary listener
    participant P as Projection database
    participant Q as Query API

    O->>O: Update order
    O->>R: Publish OrderConfirmed in transaction
    O->>O: Commit transaction
    R-->>L: Deliver event after commit
    L->>P: Upsert read model in separate transaction
    P-->>L: Commit projection
    L->>R: Mark listener complete
    Q->>P: Read order list
    P-->>Q: Return projection
~~~

The diagram illustrates that updating the write model and updating the read model belong to two separate transactions. The Event Publication Registry can track publications to internal transactional listeners; it does not combine those two transactions into a single database transaction.

If the listener fails before the projection commits, processing can be recovered according to the configured publication mechanism. If the projection commits successfully but the process stops before the publication is marked complete, the event may be redelivered. Therefore, a projector must handle duplicates safely.

## 4. Designing events with sufficient data for projections

A projector can only update a read model when the event carries enough information or can retrieve additional data via a public API. Identify which fields the projection needs to display and design the event contract accordingly.

Example:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    UUID customerId,
    BigDecimal total,
    String currency,
    long aggregateVersion,
    Instant occurredAt
) {}
~~~

Meaningful fields:

| Field | Why it is needed |
| --- | --- |
| eventId | Identifies the event to prevent duplicate processing. |
| orderId | Key of the entity in the projection. |
| customerId | Supports querying orders by customer. |
| total and currency | Provides display data without reading internal Order tables. |
| aggregateVersion | Detects stale or out-of-order events if the version increases monotonically. |
| occurredAt | Timestamp when the business event occurred, for display and investigation. |

Avoid putting the entire write-model entity or object graph into an event. Overly large payloads containing lazy relationships or internal fields couple consumers to the publisher's implementation. Publish a stable DTO containing only the data consumers are permitted to use.

If an event carries only orderId and the projector must call an Order API to load the full current state, the read model can still work, but it introduces coupling and extra query load. This approach fits when payloads are large or data changes are sensitive; consider snapshot events, public query APIs, and how to handle cases where state has advanced past the event being processed.

## 5. Updating projections in Spring Modulith

The OrderSummary module can register a listener for OrderConfirmed. The listener forwards the event to a service that owns the transaction for updating the read model:

~~~java
@Component
@RequiredArgsConstructor
class OrderSummaryProjector {

    private final OrderSummaryProjectionService projections;

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        projections.apply(event);
    }
}
~~~

The service updating the projection:

~~~java
@Service
@RequiredArgsConstructor
class OrderSummaryProjectionService {

    private final OrderSummaryRepository repository;

    @Transactional
    public void apply(OrderConfirmed event) {
        repository.upsert(
            event.orderId(),
            event.customerId(),
            event.total(),
            event.currency(),
            event.aggregateVersion(),
            event.occurredAt()
        );
    }
}
~~~

The code illustrates responsibility boundaries; the upsert method is an illustrative repository API and must be implemented appropriately for the chosen database. When using @ApplicationModuleListener, Spring Modulith provides an asynchronous listener and a transaction handled according to the annotation's mechanism. If using @TransactionalEventListener directly, choose the appropriate phase, typically AFTER_COMMIT, and configure a transaction for the read-model update.

The repository should update the projection row by a stable key, typically orderId. If the row does not exist yet, insert it; if it already exists, update it according to version rules. Do not let two projectors write to the same read model without clearly defining ownership and coordination mechanisms.

## 6. Idempotency and duplicate events

The Event Publication Registry can resubmit incomplete publications. In addition, events may be replayed from a broker or storage source. A projector must be safe when receiving the same event multiple times.

There are two common approaches:

1. **Idempotent upsert:** applying the same event multiple times yields the exact same projection state.
2. **Inbox/deduplication:** store processed eventId values and update the projection in the same transaction; a unique constraint prevents the event from being applied again.

For example, if OrderConfirmed simply sets the projection status to CONFIRMED and writes total, re-running the same event may cause no further change. However, if the projector accumulates revenue using an increment statement, re-running it will corrupt the numbers. For cumulative aggregations, you need to store applied eventId values or use an aggregation strategy that can be recomputed.

~~~sql
CREATE TABLE processed_projection_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

Within the same transaction, the projector inserts eventId into the inbox table and updates the projection. If the insert violates the unique constraint, the event was already applied earlier; the projector can finish as a successful processing attempt. Do not write to the inbox in a separate transaction before updating the projection, because a crash between the two operations can lose the read model update while marking the event as processed.

## 7. Event ordering and stale updates

An aggregate may emit multiple consecutive events: OrderPlaced, OrderConfirmed, then OrderShipped. Asynchronous listeners or retry mechanisms can cause events to arrive out of the expected order. If the projector simply overwrites in arrival order, an older event can revert the read model to a previous state.

Include a monotonically increasing aggregateVersion or sequence in the event. The projection stores the latest applied version. When receiving an event:

- If the new version is greater than the stored version and does not violate business rules, apply the change.
- If the version equals the already processed version, check for duplicates by eventId or the idempotency policy.
- If the version is less than the stored version, ignore it as a stale event or record it for investigation.
- If a missing version is detected in a stream requiring strict ordering, mark the projection as needing resynchronization rather than silently skipping the gap.

Not every projection requires strict ordering. A read model that only stores the timestamp of the latest event can use a conditional update based on version. A projection computing totals or sequential state transitions may need gap detection and sequential processing per aggregate key.

## 8. Eventual consistency and query experience

After the write model commits, a listener may need additional time to update the projection. During that window, the write command returns success while querying the read model still shows the old state. The API should clearly define this behavior.

Several options:

- Return the resource ID and processing status so the client can query again later.
- Return a pending status or projectionVersion if the use case needs progress tracking.
- Use a read-your-writes fallback: immediately after writing, return data from the write model or data in the command response instead of waiting for the projection.
- Display the read model's last updated timestamp so users understand the data may lag.

Do not add a fixed delay and assume the projection has definitely updated. Latency depends on load, listeners, the database, and retries. If you must wait for a projection, use a signal or condition with a clear timeout, never infinite polling.

## 9. Multiple projections from the same event

A single event can serve multiple read models with different purposes. For example, OrderConfirmed can update:

| Projection | Optimized for the question |
| --- | --- |
| CustomerOrderList | Which orders does the customer have and what is their current status? |
| DailySalesSummary | What is the revenue by day and currency? |
| OperationsOrderBoard | Which orders need follow-up by operations staff? |
| OrderSearchDocument | Which orders match a given search filter? |

Each projection should have its own projector and storage contract. If one projector fails, the other projections can still update independently. Do not lump all read models into a single giant listener because each use case may have different update rules, speeds, and recovery policies.

When a projection depends on multiple event types, define how data is combined. For example, CustomerOrderList may need OrderConfirmed and PaymentCaptured. If the two events arrive out of order, the projector must handle intermediate states, retain required information, or only expose the combined state once all conditions are met.

## 10. Deletions, cancellations, and data that no longer exists

Projections must reflect lifecycle changes, not just creation events. When an order is cancelled, OrderCancelled can transition the projection status to CANCELLED. When data needs to be deleted, decide whether the projection uses a tombstone, physical deletion, or keeps a hidden record according to business and legal policies.

If an event only notifies that an entity was deleted without carrying an identifying key, the projector may not know which row to delete. Deletion events should include a stable identifier and the information needed to update the projection. If the projection is stored in a search index or cache, provide a corresponding deletion mechanism and retry logic when the target system is unavailable.

Do not delete a projection solely because a late event arrived. Use aggregateVersion or timestamps with clear rules to prevent an old event from recreating validly deleted data.

## 11. Rebuilding and backfilling projections

A read model may need to be rebuilt when query structures change, projector bugs are fixed, or new fields are added. It can be rebuilt from event history if the application has a durable, complete, and replayable event source. It can also be backfilled from the write model via an API/export exposed publicly by the owning module.

The Spring Modulith Event Publication Registry is a registry that tracks event delivery status to listeners; it should not be treated as an event store holding complete business history for replaying projections from scratch. Completed publications may be purged by retention policies, and the registry is not designed to replace a full event log.

A controlled rebuild process typically consists of:

1. Create a new projection table/index or a new versioned namespace.
2. Choose a complete data source: event store, snapshot combined with event log, or backfill API.
3. Run the projector in order and save the processed checkpoint/sequence.
4. During backfill, handle newly arriving events with a catch-up mechanism to avoid gaps.
5. Compare counts, aggregates, and sample records against the business source.
6. Switch queries to the new projection after passing verification checks.
7. Keep a rollback option or delete the old projection after a stabilization period.

If the replay source does not guarantee ordering or can redeliver duplicates, the projector still needs idempotency and version checks. Do not use the publication registry as the sole backfill source.

## 12. Testing projections

Unit tests for a projector should verify creation, update, cancellation events, and duplicate handling. Integration tests should check transactions, event dispatch, and persistence to catch bugs that only appear with asynchronous listeners or when a transaction rolls back.

Scenarios to cover:

| Scenario | What to verify |
| --- | --- |
| Creation event | Projection is created with the correct data. |
| Update event | Projection changes according to the use case rules. |
| Duplicate event | No double accumulation or second side effect occurs. |
| Late stale event | Version guard prevents the projection from rolling back state. |
| Event with missing data | Projector handles the error gracefully and records diagnostics. |
| Listener transaction rollback | Projection is not partially written; publication remains recoverable. |
| Multiple projectors | Each read model is updated independently according to its contract. |
| Deletion or cancellation | Projection is hidden, deleted, or transitioned according to policy. |
| Rebuild/backfill | Rebuild output matches the data source under the chosen invariants. |
| Restart/retry | Checkpoints and idempotency prevent lost or doubly applied data. |

For aggregated read models, check both totals and business invariants. For example, daily revenue must equal the sum of valid transactions in the test dataset, not merely verifying that an event invoked the repository.

## 13. Observing and operating read models

A projection can lag even while Kafka or the publisher is operating normally. Monitoring each projector individually helps pinpoint the exact bottleneck.

Useful signals include:

- Lag from occurredAt or publication time until the projection is updated.
- Count of incomplete publications per listener and age of the oldest publication.
- Exception rate, retries, and detected duplicates.
- Counts of events applied, skipped due to stale version, or flagged as needing resynchronization.
- Timestamp and latest version/checkpoint of the projection.
- Row or document count in the read model and invariant check results.

Logs should include eventId, aggregateId, aggregateVersion, projectionName, and correlationId. These fields help correlate listener errors with projection records. Avoid logging full payloads or sensitive data.

When investigating a projection that is not updating, check whether the event was published, the status of the publication to the listener, whether the listener was invoked, whether the projector threw an exception, whether the transaction committed, whether the version guard skipped the event, and whether the query API is reading the right projection/index.

## 14. Checklist for designing projections from events

- The read model serves one or more clearly defined read use cases.
- The event contract contains identifiers and sufficient data to update the projection.
- The projection is owned by a module/query component with clear responsibility.
- The projector updates the read model within a local transaction.
- Upsert or an inbox ensures duplicate events are handled safely.
- Aggregate version or sequence protects the projection from stale and out-of-order events.
- APIs and UIs accept eventual consistency or have a clear read-your-writes strategy.
- Different projections have their own projectors and appropriate recovery policies.
- Cancellation/deletion events include identifiers and read-model update rules.
- Rebuilds use a full history source or backfill; do not treat the Publication Registry as an event store.
- Integration tests cover commit, rollback, duplicates, ordering, retries, and rebuilds.
- Dashboards track lag, errors, and checkpoints for each projection.

Projections from events decouple the business write model from the data structures serving queries. When events have stable contracts, projectors are idempotent, ordering is controlled, and read models have a clear rebuild strategy, modules can deliver fast read experiences while preserving data ownership boundaries and the resilience of application-event communication.
