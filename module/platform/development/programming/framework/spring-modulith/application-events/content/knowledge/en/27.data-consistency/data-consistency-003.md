# Consistency boundary

In a Spring Modulith application, multiple modules participate in a business workflow, yet each module should own its own data and business rules. When one module changes state, other modules may need to know in order to update their data or continue the workflow. The key question is: which data must be consistent immediately within the same transaction, and which parts can be updated later after an event is published?

A **consistency boundary** is the scope within which a set of data changes must succeed together or roll back together to protect a business invariant. This boundary helps determine where strong consistency is required, where eventual consistency is acceptable, and which module is responsible for bringing data to a valid state.

In a modular architecture, consistency boundaries typically sit around the aggregates and transactions owned by a module. A module publishes events after business changes are committed; receiving modules update their own data in their own transactions. Consequently, the system can remain strongly consistent within each boundary and eventually consistent across boundaries through application events, publication persistence, retries, and orchestration workflows when needed.

## 1. What does a consistency boundary protect?

An invariant is a business condition that must always hold true. For example:

- Inventory quantity must not be negative.
- An order can be confirmed as paid only once.
- The order total must equal the sum of its line items according to pricing rules.
- A reservation can be released only if it exists and is still active.
- An account must not spend beyond its available balance under product rules.

If multiple records participate in an invariant, updating them must be protected by the same consistency mechanism. In a relational database, a transaction ensures operations inside the transaction commit or roll back together. Optimistic locking, row locking, unique constraints, and additional database constraints guard against concurrent updates.

A consistency boundary answers three questions:

1. **Which invariant must be preserved?** Describe it as a testable business rule.
2. **Who owns the invariant?** Identify the aggregate or module responsible for deciding valid state.
3. **Which changes must be atomic?** Identify the data and operations that must commit together so the invariant is not violated.

Without answering these three questions, placing `@Transactional` or publishing events is merely a technical choice lacking business grounding.

## 2. Distinguishing module boundary, aggregate boundary, and consistency boundary

These three boundaries are related but not synonymous:

| Boundary | Answers the question | Role |
|---|---|---|
| Module boundary | Which components are allowed to use the module's APIs and data? | Encapsulates responsibilities, protects dependencies and ownership |
| Aggregate boundary | Which entities/value objects are modified through an aggregate root? | Protects domain model invariants within a transaction |
| Consistency boundary | Which changes must commit together so business invariants hold? | Defines the scope of strong consistency |

A module can contain multiple aggregates, each with its own consistency boundary. A business operation within a module may update multiple aggregates in the same transaction if the invariant genuinely requires it and the database supports it. However, you should not assume all data in a module must always be updated in one large transaction.

In Spring Modulith, module boundaries express ownership and public APIs. Aggregate boundaries belong to domain design. Consistency boundaries are determined by invariants and how transactions execute. These boundaries should reinforce one another: a module owns the data it can protect, while other modules observe changes through APIs or event contracts.

## 3. Example: orders and inventory

Suppose an application has an `orders` module and an `inventory` module.

- `orders` owns orders, line items, pricing, and order confirmation status.
- `inventory` owns stock quantities, reservations, and stock-holding rules.
- When an order is created, `orders` needs to notify `inventory` to reserve stock.

Order invariants such as total amount and valid status must be protected in `orders`'s transaction. Inventory invariants such as not reserving beyond available quantity must be protected in `inventory`'s transaction.

Do not let the `orders` module directly update inventory tables just to create the illusion that both modules are immediately consistent. Doing so couples `orders` to `inventory`'s internal schema and rules; if one module changes how it manages inventory, the other module has to change as well.

Instead, the flow can work as follows:

```mermaid
sequenceDiagram
    participant O as Orders module
    participant DB1 as Orders database state
    participant E as Application events
    participant I as Inventory module
    participant DB2 as Inventory database state
    O->>DB1: Save new order
    O->>E: Publish OrderPlaced in transaction
    Note over O,DB1: Commit Orders transaction
    E-->>I: Deliver OrderPlaced after commit
    I->>DB2: Check and reserve stock
    I->>E: Publish InventoryReserved or InventoryRejected
    Note over I,DB2: Commit Inventory transaction
    E-->>O: Deliver reservation result
    O->>DB1: Update order status
```

During the interval between the two transactions, the order can be in the `PENDING_INVENTORY` state. This is an explicitly designed business state, not corrupt data. Upon receiving the outcome, `orders` transitions the order to `READY_FOR_PAYMENT` or `REJECTED`.

## 4. Strong consistency inside the boundary

Strong consistency in this context means that after a transaction commits, all changes belonging to the protected invariant have been recorded as an atomic unit under database semantics.

For example, the Inventory module reserving stock needs to:

1. Read or lock the available quantity.
2. Validate the requested quantity.
3. Decrement available quantity or increment reserved quantity.
4. Create a reservation linked to the order.
5. Commit all changes together.

If creating the reservation fails, the quantity update must also roll back. If two requests concurrently try to reserve the last item, database concurrency control must ensure only one request succeeds.

```java
@Service
class InventoryReservationService {

    private final InventoryRepository inventory;
    private final ReservationRepository reservations;
    private final ApplicationEventPublisher events;

    InventoryReservationService(
        InventoryRepository inventory,
        ReservationRepository reservations,
        ApplicationEventPublisher events
    ) {
        this.inventory = inventory;
        this.reservations = reservations;
        this.events = events;
    }

    @Transactional
    public void reserve(ReserveInventoryCommand command) {
        var stock = inventory.findForUpdate(command.productId())
            .orElseThrow();

        stock.reserve(command.quantity());

        var reservation = Reservation.create(
            command.reservationId(),
            command.orderId(),
            command.productId(),
            command.quantity()
        );
        reservations.save(reservation);

        events.publishEvent(new InventoryReserved(
            command.commandId(),
            command.orderId(),
            reservation.id()
        ));
    }
}
```

This is an illustrative example; the repository, command, and event are application-defined contracts. `findForUpdate` represents a locking approach appropriate for the database, not a standard Spring method. Another design could use optimistic locking or a conditional update statement.

The key point is that stock quantity and reservation are modified in the same transaction within the Inventory module. The event describing the result is published as a fact that occurred only when that transaction commits successfully.

## 5. Why not keep one transaction for the entire workflow?

A seemingly simple approach is to open a transaction when creating an order, call Inventory, Payment, and Shipping modules, and commit when everything finishes. This may work in small applications if all operations share the same database and transaction manager, but it creates coupling and operational limitations:

- Transactions can drag on while waiting on the network or external systems.
- Database connections and locks are held for long periods.
- One module can accidentally depend on another module's internal transaction.
- When participants are extracted into separate services, a local transaction cannot span all systems.
- A failure in the final step can roll back earlier changes even though they belong to different business responsibilities.

In a modular monolith, a cross-module transaction can still exist technically. However, use it only when the invariant truly needs that atomicity and business ownership is clearly designed. Do not use a shared transaction merely to avoid modeling pending states or failure handling.

If an invariant frequently requires data from two modules to commit together, that may signal poorly aligned module boundaries. Consider moving ownership of the invariant and related data into a single module or aggregate with clear responsibility.

## 6. Events create eventual consistency across boundaries

Events allow the module owning a change to announce what happened after commit. Receiving modules process the event in their own transactions. Because the two transactions occur at different times, data across modules may temporarily differ.

**Eventual consistency** means that if events are delivered and processed successfully, the related data models will converge to a consistent state according to business rules. It does not mean all data updates simultaneously or that delivery failures can be ignored.

For example, after `OrderPlaced` commits:

- Orders already knows the order exists and is awaiting stock reservation.
- Inventory has not yet received the event, so no reservation exists yet.
- When Inventory processes the event, it creates a reservation or rejects it.
- Orders receives the result and updates the order status.

The waiting period should be modeled with explicit states such as `PENDING_INVENTORY`, `INVENTORY_RESERVED`, or `INVENTORY_REJECTED`. Order-reading APIs must understand and return these states rather than assuming all data is synchronized the moment the create-order request returns.

## 7. Choosing when to publish events: after commit

If an event is emitted before the business transaction commits, a listener could observe a change that is later rolled back. That produces an event describing something that never happened.

Spring provides `@TransactionalEventListener` to bind a listener to a transaction phase. The default phase is `AFTER_COMMIT`. For example:

```java
@Component
class OrderProjectionListener {

    private final OrderSummaryRepository summaries;

    OrderProjectionListener(OrderSummaryRepository summaries) {
        this.summaries = summaries;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    void on(OrderPlaced event) {
        summaries.createPendingSummary(event.orderId());
    }
}
```

The listener above is triggered only when the transaction associated with the event commits. `REQUIRES_NEW` creates a separate transaction for updating the projection. If the listener does not start a new transaction, post-commit write operations no longer run inside the already-ended transaction; design the transaction boundary appropriately for the actual operations.

A plain `@EventListener` is invoked synchronously on the event-publishing thread. If an event is published inside a transaction, a plain listener may run before the transaction commits. Therefore, clearly distinguish synchronous listeners, transactional event listeners, and asynchronous listeners.

## 8. `@ApplicationModuleListener` in Spring Modulith

Spring Modulith provides `@ApplicationModuleListener` to express a listener at a module boundary. This annotation is designed for asynchronous event processing and a dedicated transaction under the corresponding Spring Modulith/Spring Framework semantics. In common versions, it combines async execution with an after-commit transactional event listener and `REQUIRES_NEW` propagation.

Example:

```java
@Component
class InventoryOrderListener {

    private final InventoryReservationService reservations;

    InventoryOrderListener(InventoryReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserve(event.toCommand());
    }
}
```

Verify the exact semantics of the Spring Modulith version you are using, as well as the executor and transaction manager configuration. Asynchronous means the caller does not wait for the listener to finish; it does not by itself guarantee the listener will always run if the process crashes abruptly. For reliable publication processing, durable persistence and an appropriate recovery mechanism are required.

## 9. Event Publication Registry and reliability

The Event Publication Registry tracks application event publications to managed listeners. With a suitable persistence implementation, the registry records publications and their completion status so the application can identify incomplete publications after errors or restarts.

The registry helps narrow the gap between when a business transaction commits and when a listener processes the event. When a listener has not finished, the application can recover the publication using supported mechanisms. This is especially important when events bridge consistency boundaries.

However, the registry does not create a distributed transaction spanning all modules and external systems. It does not make the Orders database and the Inventory database commit atomically together. Each listener still has its own local transaction; events may be redelivered, so consumers must be idempotent.

When using the registry, determine:

- Whether the persistence implementation survives restarts or is in-memory only.
- Which publications the registry tracks and which listeners participate in that lifecycle.
- What conditions cause a publication to be marked completed.
- How incomplete publications are recovered and how backlog is observed.
- How events that fail deserialization or listeners that fail repeatedly are handled.

Do not update internal registry tables directly to skip failing publications. Use public APIs and recovery mechanisms appropriate for the version in use.

## 10. Outbox when events must be written alongside business data

Another risk is that the application commits data but fails to record or send the event. For instance, Orders commits an order and then the process crashes before sending a message to the broker. In that case, the business data exists, but receiving modules never learn about it to continue.

Transactional outbox solves this by writing an event/outbox record in the same database transaction as the business change. A dispatcher reads unsent records and forwards them to the broker or receiving system.

```mermaid
flowchart TD
    A[Orders transaction] --> B[Update order]
    A --> C[Insert outbox event]
    B --> D[Commit]
    C --> D
    D --> E[Outbox dispatcher]
    E --> F[Broker or module listener]
    F --> G[Mark published]
```

If the transaction rolls back, both the order update and the outbox row roll back. If the transaction commits, the dispatcher can send the event afterward, even if the application restarts. The dispatcher must support safe claiming, retries, duplicate delivery handling, and marking publications based on confirmed results.

The Event Publication Registry and outbox serve related purposes but are not always the same mechanism. The registry tracks publications to listeners within Spring Modulith; an outbox is typically a pattern for storing intent to publish to a broker or external system. Use the supported persistence/integration mechanisms properly and avoid creating two overlapping retry layers without clear rules.

## 11. Consistency boundary and data ownership

A module should be the sole owner of the data it manages. Other modules should not directly update its internal tables or entities to force synchronized state.

For example:

| Data | Owner | How other modules interact |
|---|---|---|
| Orders, order status | Orders | Public API or events from Orders |
| Inventory, reservations | Inventory | Commands/APIs requesting stock reservation and outcome events |
| Payments, refunds | Payments | Payment commands/APIs and outcome events |
| Shipments, tracking | Shipping | Shipment creation requests and update events |

This ownership clarifies where invariants are checked. If Payments needs to know whether an order is valid, it should receive that information or call the appropriate public contract; it should not query the `orders` table directly to infer internal rules.

A module can expose a query API to other modules if authoritative data reads are needed. However, query access does not imply write permission. For queries needing low latency or when you want to avoid calling the owning module every time, you can maintain a dedicated projection/read model, accept eventual consistency, and clearly expose the last-updated timestamp.

## 12. Read models and consistency lag

A read model is a data structure optimized for queries, which can be built from events emitted by the data-owning module. A read model is usually not the authoritative source of data; it can lag behind the write model.

For example, a Reporting module maintains an order summary view by listening to `OrderPlaced`, `OrderCompleted`, and `OrderCancelled`. If events arrive late, the report may not yet reflect the latest state. The API or UI should clearly define the level of freshness users can expect.

You can monitor consistency lag using:

- Time elapsed from `occurredAt` to when the projection updates.
- Age of the oldest pending event.
- Number of incomplete publications.
- Number of retried events or events transitioned to an error state.
- Discrepancies between source record counts and projection counts during reconciliation.

If an operation needs the latest data to enforce an invariant, do not use a potentially lagging projection as the sole source of decision. Call the owning module or make the decision inside the authoritative consistency boundary.

## 13. Error handling across boundaries

Events may fail to process due to transient errors, data errors, or code bugs. Each boundary needs its own policy:

| Error type | Example | Handling |
|---|---|---|
| Transient | Database timeout, temporarily overloaded executor | Retry with backoff and limits |
| Contract error | Consumer cannot parse schema version | Compatibility mapping, quarantine, or deploy updated consumer |
| Business error | Out of stock, payment declined | Emit business outcome event and transition process to the appropriate branch |
| Programming error | Unexpected null, invariant violation | Log, alert, and fix code; do not retry indefinitely |
| Stuck publication | Listener fails to complete across multiple attempts | Inspect registry, investigate, and recover in a controlled manner |

Do not turn business errors into technical exceptions for continuous retries. For example, out-of-stock is a valid business outcome; Inventory should publish `InventoryRejected` with a reason code rather than throwing an exception that causes the listener to loop indefinitely.

If an event was already processed in the receiving module but the sender failed to record the outcome, the event may be redelivered. Therefore, consumers must handle duplicates safely. If an event cannot be processed after the configured number of retries, move it to a state requiring intervention and provide a replay workflow once the root cause is fixed.

## 14. Idempotency at each consistency boundary

Idempotency ensures that processing the same event or command multiple times does not produce duplicate business effects. This is essential because event publication, broker delivery, and recovery typically follow at-least-once semantics.

A consumer can record processed events in an Inbox table:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(200) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

The consumer writes to the Inbox and updates business data in the same transaction. If the event ID already exists, the consumer skips the duplicate effect. If it does not exist, the consumer executes the business logic and commits both.

Idempotency is also needed on participants receiving commands. For example, `ReserveInventoryCommand` might be resent after a timeout; Inventory needs a stable command ID or reservation ID so it does not reserve the same stock twice.

Do not rely solely on event IDs to protect invariants. The database still needs unique constraints, optimistic locking, or appropriate conditional updates. Event deduplication protects processing attempts, while invariants and constraints protect data across all possible write paths.

## 15. Ordering and consistency across events

Events emitted from the same aggregate may need to be processed in order. For instance, `OrderPlaced` must be applied before `OrderCancelled`. However, when asynchronous listeners, multiple workers, retries, or broker partitions are involved, global processing order is not automatically guaranteed.

Common measures:

- Attach `aggregateId` and a monotonically increasing sequence to events.
- Use aggregate ID as the partition/routing key if the broker supports per-partition ordering.
- Have consumers check the sequence before updating projections or process state.
- Hold later events in a pending state if an earlier event is missing.
- Design transitions to reject or handle stale/duplicate events explicitly.

Global ordering is not necessary for every event. Define the exact invariant scope: per aggregate, per order, per account, or per tenant. Overly broad ordering reduces parallelism and creates bottlenecks.

## 16. When invariants cross module boundaries

Sometimes a business rule appears to require data from multiple modules. For example, confirming an order requires knowing both payment status and inventory reservation status.

First, examine which module owns that invariant. One module may own the final decision and receive outcomes from other participants. In that case, a process manager or coordinating aggregate stores the required state and confirms the order only when all conditions are met.

If there cannot be a single owner for an immediate decision, accept a multi-step workflow with eventual consistency and define intermediate states. A Saga/process manager can coordinate:

1. Receive `OrderPlaced`.
2. Request Inventory to reserve stock.
3. Wait for `InventoryReserved`.
4. Request Payments to authorize payment.
5. Wait for `PaymentAuthorized`.
6. Confirm the order or run compensation if any step fails.

Do not use distributed transactions/XA as the default choice to enforce invariants across independent systems. Distributed transactions may have valid uses, but they increase coupling, require resource manager support, and impact availability. With event-driven architecture, local transactions combined with a process manager and compensation are usually easier to scale and operate.

## 17. Reading data during eventual consistency

An order-creation API can return `PENDING_INVENTORY` immediately after the Orders transaction commits. Clients should not infer that inventory has been reserved simply because the order was created.

Ways to design the read experience:

- Return progress status and allow clients to re-query by order ID.
- Provide a workflow status or event processing status endpoint.
- Use notifications when the status advances to the next step.
- Display the last-updated timestamp for read models that may lag.
- For operations requiring an immediate decision, call the owning module instead of relying on a stale projection.

Do not hide consistency lag by returning `COMPLETED` prematurely. Accurate intermediate states help users and integrating systems understand what has been confirmed and what is still pending.

## 18. Testing consistency boundaries

Tests should verify invariants inside boundaries as well as communication behavior across boundaries.

| Scenario | What to verify |
|---|---|
| Transaction succeeds | All changes belonging to the invariant commit together |
| Transaction rolls back | No partial changes or events describing uncommitted outcomes remain |
| Two concurrent requests | Invariants still hold via locking/constraints/versioning |
| Event published after commit | Listeners never observe rolled-back data |
| Listener fails | Publication remains recoverable according to persistence configuration |
| Event redelivered | Consumer is idempotent with no duplicated effects |
| Out-of-order events | State machine or projection detects and handles them properly |
| Lagging read model | API reflects status and freshness accurately |
| Other module accesses data | Uses only public APIs/contracts, never writes owner data directly |
| Cross-module workflow fails | Saga/process manager executes failure branch or compensation |

In Spring Modulith, module integration tests can verify event publications and module interactions. Testing registry persistence requires an appropriate persistence implementation. Transaction and concurrency tests should run against a database matching the target environment, because mocks cannot verify row locks, isolation, or unique constraints.

## 19. Checking module boundaries in Spring Modulith

Spring Modulith supports describing module structure and verifying dependencies between modules. Architecture checks help detect modules accessing internal packages or introducing inappropriate circular dependencies.

An architecture test can use `ApplicationModules`:

```java
class ModularityTests {

    @Test
    void moduleBoundariesAreRespected() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

This is an example using the common Spring Modulith API; packages and application type initialization must match your project structure. Checking module dependencies does not by itself prove consistency boundaries are right. The development team must still define invariants, owners, transaction scopes, and event contracts through domain design and business tests.

## 20. Observing consistency and publications

A system with eventual consistency must measure lag and pending work. Monitor:

- Number of pending and incomplete event publications.
- Age of the oldest unprocessed event.
- Time from publishing module commit to listener completion.
- Retry counts, deserialization errors, and publications requiring intervention.
- Duplicate, stale, or out-of-order event counts.
- Number of processes/sagas waiting on participants or past deadline.
- Read model update lag and reconciliation discrepancies.

Logs and traces should include `eventId`, aggregate/business ID, publishing module, receiving listener, correlation ID, commit timestamp, and processing timestamp. Avoid logging sensitive payloads or using per-entity IDs as high-cardinality metric labels.

When investigating a data inconsistency, trace these milestones: did the source transaction commit, was the publication recorded, did the listener receive it, did the consumer transaction commit, and were any events retried or moved to an error state? This helps distinguish lost events, listener errors, projection lag, and business errors.

## 21. Choosing the right consistency boundary

Several principles help choose boundaries:

1. Place invariants together with the authoritative data and behavior that protect them.
2. Keep transactions short and include only changes requiring atomicity.
3. Prevent other modules from writing directly to the owner's internal data.
4. Use events to announce committed facts and allow other modules to update their own state.
5. Accept eventual consistency when the business can model pending states and asynchronous outcomes.
6. Use a process manager/Saga when workflows involve multiple steps, timeouts, failure branches, or compensation.
7. Ensure durable event delivery, idempotent consumers, and observability.
8. If a cross-module invariant continually demands atomicity, revisit ownership and module boundaries before widening transactions.

## 22. Design checklist

- [ ] Business invariants are clearly described and testable.
- [ ] The module/aggregate owning each invariant is identified.
- [ ] Data requiring atomicity sits inside a transaction boundary with a clear owner.
- [ ] Locking, versioning, and database constraints protect concurrent updates.
- [ ] Events represent only committed changes.
- [ ] Listeners have appropriate transaction boundaries and do not depend on already-ended transactions.
- [ ] Event Publication Registry or outbox is durably configured when needed.
- [ ] Consumers are idempotent and have retry/recovery policies.
- [ ] Event ordering is defined according to the exact invariant scope.
- [ ] Intermediate states and consistency lag are clearly exposed through APIs.
- [ ] Read models are not used as the decision source for invariants if they can lag.
- [ ] Cross-module workflows have a process manager/Saga and compensation where needed.
- [ ] Module boundaries are verified with architectural tests.
- [ ] Metrics, logs, traces, and procedures for stuck publications are in place.

Consistency boundaries define where data must be changed atomically to protect business invariants. In Spring Modulith, the module owning a boundary executes a local transaction and publishes events after commit; receiving modules update their data in their own transactions. Combining clear module boundaries, the Event Publication Registry or outbox, idempotency, and process managers enables the system to preserve strong consistency where needed and eventual consistency in flows that can tolerate asynchronous processing.
