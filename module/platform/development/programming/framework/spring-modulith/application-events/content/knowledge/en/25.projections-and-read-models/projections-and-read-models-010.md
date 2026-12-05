# Module-Scoped Projections

*Organizing read models around data ownership and Spring Modulith module boundaries*

In a Spring Modulith application, each module should own its data and business rules. When another module needs information for querying, reporting, or searching, reading the source module's data tables or internal repositories directly creates coupling to that module's implementation. **Module-scoped projections** solve this problem by having the consuming module build its own read model from application events emitted by the module owning the data.

The source module continues managing aggregates and write transactions. It emits events describing business events that occurred. Consuming modules receive events and update read models under their own ownership. This organization keeps data boundaries clear, allows each module to optimize queries for its own needs, and reduces dependencies between modules.

## 1. Why should a projection belong to the consuming module?

Suppose the application has `orders`, `customers`, and `reporting` modules. The `orders` module manages orders and payment statuses. The `reporting` module needs to display daily revenue totals and order counts by status. If `reporting` directly queries `orders` tables or uses `orders` internal repositories, the source module's storage schema becomes an implicit contract.

When `orders` changes how it stores aggregates, alters schemas, or splits tables, `reporting` can break even though reporting rules have not changed. Instead, `orders` emits events like `OrderCompleted`; `reporting` receives the event and updates its own summary table. The `reporting` module depends only on the semantics of the event contract.

| Responsibility | Owning module | Example |
|---|---|---|
| Canonical business data and write rules | `orders` | Order aggregate, payment status |
| Events describing committed changes | `orders` | `OrderCompleted`, `OrderCancelled` |
| Read model for reporting | `reporting` | Daily revenue totals, order counts by status |
| Read model for search | `search` | Search documents for orders by customer |
| Query API for read model | Consuming module | `ReportingQueryService`, `OrderSearchQuery` |

Read models are derived data. They do not become the canonical data source for the source module's write rules. When order status needs to change, business commands must still go through the API or use cases of `orders`.

## 2. Distinguishing internal projections and cross-module projections

Projections can be used within the module owning the data or built inside another module:

- **Internal projection:** a module uses its own events or data to create read structures tailored to queries. The module controls both the source and the read model.
- **Cross-module projection:** a consuming module receives events from a source module and builds its own projection. The consuming module knows only the event contract and never accesses the source's internal repositories or entities.

For example, `orders` can create an internal `OrderListView` to display an order list. `reporting` can receive `OrderCompleted` and build `DailyRevenueView`. The two projections serve different purposes and have independent deployment lifecycles.

Avoid creating a single centralized read model containing every table and rule from all modules. Such a model easily becomes a point of cross-cutting coupling, requiring multi-team coordination for every change. Let each consuming module own the projection tailored to its query needs; if a UI needs to combine data from multiple modules, aggregate at the query layer or use appropriate API composition.

## 3. Designing event contracts from the source module

Cross-module events are communication contracts. They should describe a business event that occurred, with stable names and data, without exposing internal storage structures.

Example event published by the `orders` module:

```java
package com.acme.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderCompleted(
    UUID eventId,
    UUID orderId,
    UUID customerId,
    BigDecimal total,
    Instant occurredAt,
    int schemaVersion
) {}
```

Fields serve clear purposes:

- `eventId` identifies the event emission for idempotency and tracing.
- `orderId` and `customerId` are stable business identifiers.
- `total` is the value needed by consumers; currency and scale rules must be agreed upon if multiple currencies are supported.
- `occurredAt` indicates when the business event occurred, not when the consumer received it.
- `schemaVersion` helps consumers recognize contract versions when transformation is needed.

Do not include JPA entities, lazy relationships, repositories, internal status objects, or whole aggregates in events. Consumers should not need to know `orders` persistence packages or table structures. Emit only necessary fields permitted for sharing; sensitive data should be minimized or replaced with reference identifiers.

Event names should describe what happened (`OrderCompleted`) rather than asking another module to do something (`CreateInvoice`). Commands and events carry different meanings: a command requests an action; an event records a fact that has occurred.

## 4. Publishing events in the data-owning module

The source module updates the aggregate and publishes the event within the same business transaction. With Spring, `ApplicationEventPublisher` can be used:

```java
package com.acme.orders;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class CompleteOrder {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    CompleteOrder(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    void complete(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.complete();

        events.publishEvent(new OrderCompleted(
            UUID.randomUUID(),
            order.getId(),
            order.getCustomerId(),
            order.getTotal(),
            clock.instant(),
            1
        ));
    }
}
```

The event is published inside the transaction updating the order. If the transaction rolls back, the business change and corresponding publication are not considered committed. With Spring Modulith transactional listeners, processing typically runs after commit according to listener configuration.

The event type must reside in the contract surface that consuming modules are permitted to depend on. The source module does not need to expose repositories or entities just so consumers can build read models. Package organization and named interfaces depend on the application's module layout, while keeping the event API small and intentional.

## 5. Consumers building their own module's read model

The `reporting` module defines its own projection and listener. The read model table is owned by `reporting`; it can be optimized for reporting queries without altering the schema of `orders`.

```java
package com.acme.reporting;

import com.acme.orders.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderCompletedProjectionListener {

    private final DailyRevenueProjection projection;

    OrderCompletedProjectionListener(DailyRevenueProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        projection.apply(event);
    }
}
```

`@ApplicationModuleListener` is the common choice for listeners running asynchronously after commit in a separate transaction. The listener calls only `reporting` projection components; it never accesses `OrderRepository` or `orders` entities.

The projection can update a summary table:

```java
@Transactional
public void apply(OrderCompleted event) {
    if (processedEvents.existsById(event.eventId())) {
        return;
    }

    dailyRevenue.add(
        event.occurredAt().atZone(ZoneOffset.UTC).toLocalDate(),
        event.total()
    );
    processedEvents.save(new ProcessedEvent(event.eventId()));
}
```

The example assumes `dailyRevenue` and `processedEvents` are stored in the same database and transaction. Use a unique constraint on the event ID to guard against two workers processing a duplicate concurrently. If updating the read model fails, the transaction rolls back so the listener can be retried according to the configured mechanism.

## 6. Preserving module boundaries when querying

Consuming modules should query the read models they own. For example, `reporting` exposes `ReportingQueryService` reading `DailyRevenueView`; `search` exposes `OrderSearchQuery` reading `search`'s search index. Other modules call published query APIs instead of accessing internal repositories or data tables.

Principles that help preserve boundaries:

- Do not import entities, repositories, or internal persistence adapters of the source module.
- Do not create foreign keys or direct joins across tables owned by different modules as a default communication mechanism.
- Use business IDs in events so consumers can reference needed data.
- If a consumer needs extra data, evaluate whether the event contract should carry that field or whether the source module should expose a public query API.
- Do not let consumers update the source module's tables directly; business changes must go through the owning module's commands/APIs.

These boundaries do not forbid every synchronous query. Some cases require immediate responses or data unsuitable for replication; in those cases, use the source module's public API. Event-driven projections fit when consumers need dedicated read data, accept consistency lag, and want to reduce runtime coupling.

## 7. Eventual consistency and query experience

Cross-module projections are typically updated after the source module's transaction commits. Because listeners can run asynchronously, the order completion command may return before reporting or search reflects the latest change. This is **eventual consistency**.

Applications must reflect this in API contracts and UIs:

- An order detail page can read canonical status from `orders` if the latest result is needed immediately after a command.
- A reporting dashboard can tolerate a few seconds of delay and show the timestamp of when data was last updated.
- Search might temporarily miss a newly created order; the UI can show a pending indicator or re-query after an interval.
- If read-your-writes confirmation is required, the command can return a version or event ID so clients can wait until the projection catches up to that point.

Do not assume publishing an event means all projections have updated. Define acceptable lag limits, how projection lag is detected, and behavior when a consumer stops operating.

## 8. Idempotency, ordering, and corrections

A listener may receive an event again if processing fails or the process stops before the publication is recorded as complete. Projections must be idempotent so duplicate events do not double-count revenue or create duplicate records.

Common techniques:

- Store applied `eventId` values in an inbox table with a unique constraint.
- Update the read model and record the event marker in the same transaction.
- Use aggregate sequences or versions to detect missing or out-of-order events when the projection depends on order.
- Use idempotent updates such as versioned state upserts instead of uncontrolled value increments.
- For corrective events, emit compensating or adjustment events with distinct identifiers; never silently edit previously published history.

If a projection performs accumulations, define how `OrderCancelled`, refunds, or price adjustments are handled. You cannot simply add `OrderCompleted` and ignore subsequent lifecycle events. Read models must reflect the full business lifecycle they are meant to display.

## 9. Multiple consumers and multiple read models

A single event can serve multiple modules, each building its own projection. Example:

```mermaid
flowchart TD
    A[orders module] -->|OrderCompleted| B[Application event]
    B --> C[reporting module]
    B --> D[search module]
    B --> E[customer-history module]
    C --> F[(Daily revenue read model)]
    D --> G[(Order search index)]
    E --> H[(Customer activity view)]
```

Independent consumers have their own progress and failure policies. A failure in the `reporting` listener should not prevent the `search` module from updating its projection. Spring Modulith's Event Publication Registry tracks publications per listener, allowing completion and failure status to be observed per consumer.

Avoid having a single orchestrating listener call multiple modules directly and update every read model in one large transaction. Each consuming module should own its own projection, limiting failure blast radius and enabling independent scaling.

## 10. Event versioning and read model evolution

Event contracts must remain compatible while producers and consumers deploy on different schedules. When adding fields, clearly define nullability and default values. When making incompatible semantic or type changes, release a new schema/event version and maintain readers for older versions during the transition window.

Projections also have their own versions. When changing aggregation logic, rebuilding the read model from an event source may be necessary. Creating a new generation with dedicated checkpoints lets you reconstruct data without overwriting the projection currently serving queries. Switch queries to the new generation only after replaying up to an appropriate position and reconciling business invariants.

The publication registry tracks event delivery to listeners; it is not by default an event store retaining complete history indefinitely. If you need to rebuild over months or years, establish a replayable historical source such as an event store, broker retention, archives, or snapshots paired with remaining events.

## 11. Testing module-scoped projections

Tests should verify business behavior, read models, and dependency boundaries:

1. **Producer contract:** the source module emits events with the right ID, data, and schema version when business changes commit.
2. **Transaction rollback:** if the source transaction rolls back, consumers do not update projections from uncommitted changes.
3. **Projection update:** the consuming module's listener updates the read model accurately per the event.
4. **Idempotency:** sending the same event multiple times causes no double accumulation or duplicate records.
5. **Out of order:** out-of-order events are handled per sequence/version or chosen policy.
6. **Eventual consistency:** verify projections update after commit and APIs reflect pending state when needed.
7. **Consumer isolation:** failure in one projection does not drop publications for other independent listeners.
8. **Module boundary:** the consuming module does not depend on internal repositories, entities, or persistence packages of the source module.
9. **Rebuild:** a new generation can replay from historical sources and reach a consistent state.

Spring Modulith provides module-structure verification tools to detect invalid dependencies. Alongside structural checks, run listener integration tests with real transactions and persistence to confirm publications and projections update properly.

## 12. Observing projections and operations

Each consuming module should monitor the health of its projections. Useful metrics include:

- Processed event counts and incomplete publications per listener.
- Lag from `occurredAt` until the read model is updated.
- Duplicate event IDs, sequence gaps, schema-error events, and retry counts.
- Latest checkpoint timestamp, projection version, and active generation.
- Read-model record counts and invariants such as total orders, total amounts, or valid statuses.

Logs should include consumer module, projection name, event ID, aggregate ID, event type, schema version, and correlation ID. Avoid logging full payloads if they contain sensitive data. Alert when pending publication backlogs grow, projections stop advancing, or lag exceeds business thresholds.

When a listener fails, determine the root cause before resubmitting. Transient errors can be retried; schema or business-data errors require compatibility fixes or reconciliation. After recovery, inspect the read model and event publication state to ensure the projection has caught up.

## 13. Key takeaways

- The source module owns aggregates and emits events describing committed facts.
- Consuming modules own their read models and update them from event contracts.
- Never access entities, repositories, or internal tables of another module to build projections.
- Cross-module projections are typically eventually consistent; define lag bounds and query behavior when data has not caught up yet.
- Listeners must be idempotent, with rules for ordering and corrective events.
- The publication registry tracks per-listener delivery; historical replay sources must be designed separately.
- Test projections, transactions, consumer isolation, and module boundaries together.

When each module owns read models tailored to its queries and communicates solely through stable event contracts, Spring Modulith helps organize projections without leaking internal data. The Event Publication Registry, idempotency, and lag observability help read models maintain consistency under asynchronous processing.
