# Functional Reactive Programming

## Consistency When One Change Triggers Multiple Updates

In the **REACTIVE_PROGRAMMING** module, we learn how to organize applications around asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. In real-world applications, a single business change often affects multiple parts of the system: updating order status, recalculating totals, adjusting inventory reservations, refreshing an admin dashboard, and emitting notifications. The challenge is ensuring that those updates all reflect a single source change and do not produce contradictory states.

Functional reactive thinking addresses this by representing changes as events, applying events to immutable state via a pure state-transition function, and generating projections from that same state version. In Reactor, `scan` can emit state after each event; stream-combining operators help coordinate subsequent updates. However, running multiple operators in a single pipeline does not automatically create a distributed transaction. We still must define transaction boundaries, ordering, error handling, deduplication, and recovery strategies when a dependent system fails.

### Learning Objectives

After this lesson, you will be able to:

- Explain why one business change needs to produce multiple consistent updates.
- Distinguish canonical state, derived state, and external side effects.
- Design a pure reducer to produce a new state version from an event.
- Use `scan` to emit new state and generate multiple projections from the same snapshot.
- Preserve update ordering with `concatMap`, versioning, and duplicate-event prevention rules.
- Identify version-skew risks when combining multiple streams with `combineLatest`.
- Distinguish consistency within a transaction from eventual consistency across services.
- Use transactions and a transactional outbox to coordinate data updates alongside emitted events.
- Test invariants and failure scenarios using `StepVerifier`.

## 1. One Change Can Trigger Multiple Updates

Consider an order whose item quantity changes. This change can affect:

- The item quantity in the order.
- Subtotal, tax, and total amount.
- Required inventory reservation.
- Free shipping eligibility.
- Information displayed on the order detail page.
- Aggregated metrics on the dashboard.
- Notification events for other systems.

If each part receives a separate command and updates independently, the system can fall into a state where one part is updated while another remains stale. For example, the UI displays the new total while the inventory system still reserves the old quantity; or a notification has already been sent while the transaction saving the order rolled back.

We need a clear concept of **a single business change**. That change should have an identifier, a version, and a deterministic state-transition point. From the same transition result, derived data is recomputed against the same version.

~~~mermaid
flowchart TD
    E[Event: QuantityChanged] --> R[Pure reducer]
    S[OrderState version N] --> R
    R --> N[OrderState version N+1]
    N --> P1[Billing projection]
    N --> P2[Inventory projection]
    N --> P3[Dashboard projection]
    N --> O[Outbox event]
~~~

The diagram illustrates a single input change applied once to the canonical state. All projections are produced from the same new snapshot. Consequently, derived calculations share the same version and underlying data.

## 2. Distinguishing Canonical State, Projections, and Side Effects

These three concepts must be clearly separated.

**Canonical state** is the authoritative business state of the aggregate—for example, an order with its quantity, price, tax rate, and current version. This is where the reducer applies events according to domain rules.

**Projection or read model** is data computed from canonical state to serve a specific read purpose. For instance, a billing projection contains subtotal and total; an inventory projection holds the quantity to reserve; a dashboard projection contains aggregated metrics. Projections can be recomputed from canonical state.

**External side effects** are actions such as sending HTTP requests, publishing messages, sending emails, or calling an inventory service. These actions have their own lifecycles, errors, and consistency properties. They are not pure reducer transformations.

| Category | Examples | Management Approach |
|---|---|---|
| Canonical state | Order quantity and version | Reducer, event log, or controlled state store |
| Projection | Total amount, reserved quantity, dashboard data | Derived from the same snapshot; carries a version for reconciliation |
| Side effect | Sending a stock reservation request, publishing notifications | Asynchronous publisher, bounded retry, idempotency, and outcome tracking |

Do not call external services inside a reducer. A reducer must be pure so that the same state and event always yield the same result. If a reducer both computes the total and calls the inventory service to reserve stock, its outcome depends on the network, timing, and external service state; replaying events may also execute side effects repeatedly.

## 3. Using One Event and One Reducer to Create a Consistent Snapshot

Suppose an order only needs to illustrate a quantity change. The event carries a version to detect out-of-order delivery or duplicates:

~~~java
sealed interface OrderEvent {
    String orderId();
    long version();
}

record QuantityChanged(
    String orderId,
    long version,
    int quantity
) implements OrderEvent {}
~~~

Order state is represented by an immutable record:

~~~java
record OrderState(
    String orderId,
    long version,
    int quantity,
    BigDecimal unitPrice,
    BigDecimal taxRate,
    BigDecimal subtotal,
    BigDecimal tax,
    BigDecimal total
) {
    static OrderState initial(
        String orderId,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal taxRate
    ) {
        return calculate(
            orderId, 0, quantity, unitPrice, taxRate
        );
    }

    OrderState apply(OrderEvent event) {
        if (!orderId.equals(event.orderId())) {
            throw new IllegalArgumentException("Event belongs to another order");
        }

        if (event.version() != version + 1) {
            throw new EventSequenceException(
                "Expected version " + (version + 1)
                    + " but received " + event.version()
            );
        }

        if (event instanceof QuantityChanged changed) {
            if (changed.quantity() <= 0) {
                throw new InvalidOrderEventException(
                    "Quantity must be positive"
                );
            }

            return calculate(
                orderId,
                changed.version(),
                changed.quantity(),
                unitPrice,
                taxRate
            );
        }

        throw new IllegalArgumentException("Unsupported order event");
    }

    private static OrderState calculate(
        String orderId,
        long version,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal taxRate
    ) {
        BigDecimal subtotal = unitPrice
            .multiply(BigDecimal.valueOf(quantity))
            .setScale(2, RoundingMode.HALF_UP);

        BigDecimal tax = subtotal
            .multiply(taxRate)
            .setScale(2, RoundingMode.HALF_UP);

        BigDecimal total = subtotal.add(tax);

        return new OrderState(
            orderId, version, quantity, unitPrice, taxRate,
            subtotal, tax, total
        );
    }
}
~~~

The example uses `BigDecimal` for currency to avoid binary floating-point precision errors from `double`. The reducer validates aggregate ID, version, and quantity before creating a new record. Subtotal, tax, and total are computed in the same function from the same quantity and unit price.

If quantity changes from 2 to 3, a new snapshot with an incremented version is created and all derived values are recomputed simultaneously. There is no point during the pure computation where subtotal is updated while total still holds a value from the old version.

In a real application, rules such as currency-specific rounding, discounts, shipping fees, address-based tax, and pricing policies must be added. The goal of the example is to demonstrate one principle: **one transition produces one complete snapshot**.

## 4. Emitting State After Each Event with scan

Suppose the event store returns an order's events in exact version order:

~~~java
Flux<OrderEvent> events =
    eventStore.readForOrder(orderId);

OrderState initial =
    OrderState.initial(
        orderId,
        1,
        new BigDecimal("25.00"),
        new BigDecimal("0.08")
    );

Flux<OrderState> states =
    events
        .scan(initial, OrderState::apply)
        .skip(1);
~~~

`scan` emits the initial seed and then emits the new state after each event. `skip(1)` drops the seed if downstream only needs subsequent changes. If the UI needs to display the initial state immediately, do not skip the seed or emit the initial snapshot separately per the API contract.

Suppose the event log has two events:

| Version | Event | Quantity | Subtotal | Tax (8%) | Total |
|---:|---|---:|---:|---:|---:|
| 0 | Initial snapshot | 1 | 25.00 | 2.00 | 27.00 |
| 1 | QuantityChanged(2) | 2 | 50.00 | 4.00 | 54.00 |
| 2 | QuantityChanged(3) | 3 | 75.00 | 6.00 | 81.00 |

Projections are generated from the same `OrderState`:

~~~java
record BillingView(
    String orderId,
    long version,
    BigDecimal subtotal,
    BigDecimal tax,
    BigDecimal total
) {}

record StockRequirement(
    String orderId,
    long version,
    int quantity
) {}

record DashboardView(
    String orderId,
    long version,
    BigDecimal total,
    boolean qualifiesForFreeShipping
) {}

record OrderUpdate(
    long version,
    BillingView billing,
    StockRequirement stock,
    DashboardView dashboard
) {}
~~~

A composite projection function can create all views at once:

~~~java
OrderUpdate project(OrderState state) {
    return new OrderUpdate(
        state.version(),
        new BillingView(
            state.orderId(),
            state.version(),
            state.subtotal(),
            state.tax(),
            state.total()
        ),
        new StockRequirement(
            state.orderId(),
            state.version(),
            state.quantity()
        ),
        new DashboardView(
            state.orderId(),
            state.version(),
            state.total(),
            state.total().compareTo(new BigDecimal("100.00")) >= 0
        )
    );
}

Flux<OrderUpdate> updates =
    states.map(this::project);
~~~

Every `OrderUpdate` carries the same version across all projections. Downstream can persist or emit this update bundle as a single logical unit. If any projection has a different version, out-of-sync data can be detected instead of silently mixing values from different points in time.

## 5. Avoiding Unintended Multiple Subscriptions

A cold source typically re-executes for each subscription. If we create separate derived streams and subscribe independently:

~~~java
Flux<OrderState> states =
    eventStore.readForOrder(orderId)
        .scan(initial, OrderState::apply);

states.map(this::toBillingView)
    .subscribe(billingRepository::update);

states.map(this::toStockRequirement)
    .subscribe(stockRepository::update);
~~~

Two subscriptions can cause the event store to be read twice and the reducer to run twice. If the source performs I/O or has side effects, work may be duplicated. The two branches can also progress differently due to schedulers, errors, or cancellation, causing projections to fall out of step.

If multiple branches genuinely need to share a single execution, use an explicit sharing construct or create a single envelope like `OrderUpdate` above and pass it to a coordinator component. `share()` can share an upstream subscription among active Subscribers, but it does not durably persist data, does not guarantee late Subscribers receive history, and does not create a transaction across branches.

A design that is usually easier to control is:

1. Subscribe to the event source once at the component owning the aggregate.
2. Apply the reducer once to produce the new snapshot.
3. Construct a single versioned envelope containing the required projections.
4. Persist related projections in the same transaction if they reside in the same transactional store.
5. Publish outbox events after the transaction commits.

This clarifies who owns the subscription, who owns the state, and what point confirms that changes have been persisted.

## 6. Keeping Projections at the Same Version

Each projection should carry the version of the canonical state that produced it. Versioning enables consumers to detect:

- A projection processing an older update than the one already stored.
- A missing version.
- A redelivered event.
- Two workers attempting to write the same aggregate concurrently.
- Update branches falling out of sync.

For example, when saving a projection, only accept newer versions:

~~~sql
UPDATE order_billing_view
SET version = :version,
    subtotal = :subtotal,
    tax = :tax,
    total = :total
WHERE order_id = :orderId
  AND version < :version;
~~~

This illustrates a conditional update. Check the affected row count and handle conflicts according to policy. If the new version is not the next expected version, it may be necessary to reject it and replay missing events rather than skipping gaps.

A projection can be updated multiple times from the same version if the operation is idempotent. However, if a consumer applies a delta such as "increase quantity by 1", redelivering the same message can increase quantity twice. Prefer snapshot/version-based updates or store processed event IDs for deduplication.

## 7. Serializing Updates for the Same Aggregate

When events for the same order arrive consecutively, concurrent processing can cause overwrites or out-of-order application. For instance, event version 2 finishes before version 1 and the projection stores version 2, after which version 1 overwrites the newer data if there is no version check.

Use `concatMap` to serialize updates within a subscription:

~~~java
Mono<Void> processOrderEvents(String orderId) {
    return eventStore.readForOrder(orderId)
        .scan(initialState(orderId), OrderState::apply)
        .skip(1)
        .map(this::project)
        .concatMap(update -> persistUpdate(update))
        .then();
}
~~~

`concatMap` waits for the Publisher persisting one update to complete before processing the next update. This is the right choice when update ordering for the same aggregate is mandatory.

If multiple independent aggregates need to be processed in parallel, partition by aggregate ID and serialize within each group:

~~~java
Flux<Void> processing =
    allEvents
        .groupBy(OrderEvent::orderId)
        .flatMap(group ->
            group.concatMap(event -> processOne(event)),
                16
        );
~~~

This example only illustrates the principle: events for the same order flow sequentially through a single group, while up to a bounded number of groups can be processed concurrently. With `groupBy`, manage group count, consumption rate, and source lifecycle; do not use it indiscriminately for unbounded cardinality.

`flatMapSequential` can emit results in source order while inner Publishers run concurrently. However, if inner Publishers write to the same projection, reordering emitted results afterward does not undo side effects that already executed in parallel. When the write operation itself must be sequential, use `concatMap` or a lock/version mechanism at the store.

## 8. combineLatest Can Produce Mixed Snapshots

When derived values are emitted from multiple separate streams, `combineLatest` produces a result whenever any source emits, using the latest values from the remaining sources. This is useful when sources are independent and we want to combine their latest states. However, if the streams represent multiple projections of the same change, they may update at slightly different times.

Example:

~~~java
Flux.combineLatest(
    billingUpdates,
    stockUpdates,
    dashboardUpdates,
    (billing, stock, dashboard) ->
        new CombinedView(billing, stock, dashboard)
);
~~~

Suppose billing has emitted version 8, stock is still at version 7, and dashboard is at version 8. `combineLatest` can produce a `CombinedView` containing data from multiple versions. This is not an operator bug; it is its semantics. The operator does not know that the sources belong to the same business transaction.

If a consistent snapshot is needed, emit a single envelope created from the same `OrderState`, or verify versions before accepting the result:

~~~java
Mono<CombinedView> combineSameVersion(
    BillingView billing,
    StockRequirement stock,
    DashboardView dashboard
) {
    boolean sameVersion =
        billing.version() == stock.version()
            && stock.version() == dashboard.version();

    if (!sameVersion) {
        return Mono.error(new InconsistentProjectionVersionException());
    }

    return Mono.just(new CombinedView(billing, stock, dashboard));
}
~~~

Another option is to keep projections in one snapshot table or read them under an appropriate transaction isolation level. Do not use `zip` as a substitute for versioning and assume that the n-th element of each stream belongs to the same change; emission rates and element counts may differ.

## 9. Transactions Guarantee Consistency Within the Same Data Store

If projections and the outbox reside in the same database supporting transactions, they can be saved within the same transaction. When one write step fails, the entire transaction rolls back; when it commits successfully, all related data takes effect together.

Example with Spring's `TransactionalOperator`:

~~~java
Mono<Void> persistUpdate(OrderUpdate update) {
    return transactionalOperator.transactional(
        billingRepository.save(update.billing())
            .then(stockRepository.save(update.stock()))
            .then(dashboardRepository.save(update.dashboard()))
            .then(outboxRepository.append(
                OrderUpdated.from(update)
            ))
    );
}
~~~

Operations are chained with `then`, so they execute sequentially within the same transactional Publisher. The example assumes the repositories participate in the same transaction manager and transactional resource. If the repositories use different databases or transaction managers, this snippet does not automatically create a distributed transaction.

A transaction guarantees commit/rollback for records within the same boundary. It does not make an HTTP request to an inventory service or an external email part of the database transaction. Do not invoke an external service and expect a database rollback to undo remote side effects.

## 10. Transactional Outbox for Updates That Must Be Published Externally

A common scenario is saving order state and then publishing `OrderUpdated` to a broker. If the application writes to the database successfully and crashes before sending the message, consumers never learn that the change occurred. If it sends the message first and the database rolls back, consumers may process an uncommitted change.

The transactional outbox bridges this gap by writing an outbox record in the same transaction as the canonical state and related projections:

~~~mermaid
sequenceDiagram
    participant A as Reactor pipeline
    participant DB as Database transaction
    participant O as Outbox worker
    participant B as Message broker
    participant C as Consumer
    A->>DB: Save state + projections + outbox
    DB-->>A: Commit
    O->>DB: Read unsent outbox records
    O->>B: Publish OrderUpdated
    B-->>O: Acknowledge
    O->>DB: Mark outbox as sent
    B->>C: Deliver message
    C->>DB: Idempotently update projection
~~~

The worker reads the outbox and sends messages after the transaction commits. If the worker sends successfully but crashes before marking the record sent, the message may be sent again. Therefore, consumers need idempotency via event ID or version. An outbox typically provides at-least-once delivery; it does not automatically guarantee exactly-once across all systems.

The key point is that the state change and the intent to publish the event are committed together. Publishing to the broker is an asynchronous step that can be retried and observed separately.

## 11. Eventual Consistency Across Multiple Services

If updates span multiple independent services—such as order, inventory, payment, and notification—it is generally not possible to place everything into a single ACID transaction. In such cases, the system requires an eventual consistency model and a coordinating workflow such as a saga.

For example, changing an order's quantity may require adjusting inventory. The order system persists the change and an outbox record; the inventory consumer receives the message, checks the version, updates the reservation, and emits the outcome. If inventory rejects due to insufficient stock, the workflow can emit a failure event and transition the order to an attention-needed state.

A saga must define:

- Steps and intermediate states.
- Success/failure events for each step.
- Timeouts and bounded retries.
- Idempotency keys for messages and commands.
- Compensating actions if business rules require them.
- Reconciliation when it is unknown whether an external system executed an action.

A compensating action is not a technical rollback. For example, if inventory was reserved, the compensating step may issue a release-reservation command. It is a new business operation and can also fail.

In Reactor, each asynchronous step can be chained with `flatMap` or `concatMap`; errors can be classified using `onErrorResume`, timeouts, and retries. However, eventual consistency comes from state machines, durable storage, message IDs, versions, and recovery policies—not from operators alone.

## 12. Backpressure and Burst Updates

If an aggregate receives events faster than projections can be computed or written to the database, update queues can grow. Backpressure regulates Reactive Streams sources when the source supports demand, while hot sources or broker adapters need dedicated buffer/ack policies.

Several options:

- Limit concurrent writes using `concatMap` or bounded concurrency.
- Coalesce changes only if business rules allow it and the final outcome is equivalent.
- Persist events durably so workers can resume reading upon recovery.
- Set queue bounds and overflow behavior.
- Monitor queue depth, oldest event age, projection lag, and retry counts.

Do not drop intermediate events arbitrarily. If every event is an auditable transaction, keeping only the final state loses history. If events are merely display state updates, they can be coalesced into the latest snapshot. The decision depends on data semantics.

## 13. Handling Errors Without Emitting Half-Baked State

A transition should be computed completely before emitting a new snapshot. If a reducer throws an exception due to a wrong version or invalid data, do not update a few projections and skip the rest.

For writing multiple projections in the same database, transactions roll back if any write fails. Across multiple services, record workflow state and let the saga continue or compensate.

Do not place `onErrorResume(error -> Mono.empty())` at the end of a pipeline just to keep a job running. Doing so can silently lose an update without a trace. If an event is rejected, convert it into a business result with an error code, route it to quarantine or a DLQ, and preserve version metadata for investigation.

Retry is only appropriate when errors are likely transient and the operation is safe to repeat. For projection updates, use version or event ID to prevent duplicate writes. For external side effects, use a stable idempotency key across retry attempts.

## 14. Testing Consistency with StepVerifier

Test the pure reducer first to verify that one event produces a complete snapshot:

~~~java
@Test
void quantityChangeUpdatesAllDerivedAmountsTogether() {
    OrderState initial = OrderState.initial(
        "order-1",
        1,
        new BigDecimal("25.00"),
        new BigDecimal("0.08")
    );

    OrderState next = initial.apply(
        new QuantityChanged("order-1", 1, 3)
    );

    assertThat(next.version()).isEqualTo(1);
    assertThat(next.quantity()).isEqualTo(3);
    assertThat(next.subtotal()).isEqualByComparingTo("75.00");
    assertThat(next.tax()).isEqualByComparingTo("6.00");
    assertThat(next.total()).isEqualByComparingTo("81.00");
}
~~~

Then test the pipeline emitting snapshots event by event:

~~~java
Flux<OrderState> states =
    Flux.just(
        new QuantityChanged("order-1", 1, 2),
        new QuantityChanged("order-1", 2, 3)
    )
    .scan(initial, OrderState::apply)
    .skip(1);

StepVerifier.create(states)
    .assertNext(state -> {
        assertThat(state.version()).isEqualTo(1);
        assertThat(state.quantity()).isEqualTo(2);
        assertThat(state.total()).isEqualByComparingTo("54.00");
    })
    .assertNext(state -> {
        assertThat(state.version()).isEqualTo(2);
        assertThat(state.quantity()).isEqualTo(3);
        assertThat(state.total()).isEqualByComparingTo("81.00");
    })
    .verifyComplete();
~~~

The projection envelope can be tested to verify that every view shares the same version:

~~~java
StepVerifier.create(states.map(this::project))
    .assertNext(update -> {
        assertThat(update.billing().version()).isEqualTo(update.version());
        assertThat(update.stock().version()).isEqualTo(update.version());
        assertThat(update.dashboard().version()).isEqualTo(update.version());
    })
    .thenConsumeWhile(update ->
        update.billing().version() == update.stock().version()
            && update.stock().version() == update.dashboard().version()
    )
    .verifyComplete();
~~~

Integration tests should cover:

- Writing one projection fails; verify the transaction rolls back all projections and the outbox within the same transaction.
- The same event ID is delivered twice; verify the consumer does not apply it twice.
- A version is missing or arrives out of order; verify the event is rejected or routed to retry/replay.
- The outbox worker resends a message; verify the consumer is idempotent.
- A dependent service times out; verify workflow state transitions to the appropriate branch.
- A Subscriber cancels; verify the source is stopped or lifecycle resources are released per contract.
- Two consecutive changes to the same aggregate; verify updates are not applied out of order.

Tests using `StepVerifier` verify reactive signals; transaction rollbacks, database atomicity, and outbox delivery additionally require integration tests with a real transaction manager and store or equivalent test environment.

## 15. Common Misconceptions

- **A pipeline with multiple branches automatically makes updates atomic:** Reactor coordinates signals; data atomicity requires store transactions or an appropriate distributed protocol.
- **A reducer can update a database and call HTTP:** reducers should be pure; I/O and side effects belong in a separate step.
- **Every projection can be computed independently:** if they must reflect the same change together, generate them from the same snapshot with the same version.
- **`combineLatest` guarantees sources share the same version:** it combines the latest values, which can produce mixed snapshots when branches update at different times.
- **`share()` guarantees every consumer receives all events:** share only shares a subscription within the Publisher's scope; it does not provide retention, durable replay, or exactly-once delivery.
- **`flatMapSequential` guarantees side effects occur sequentially:** it orders emitted outputs while inner Publishers can still run concurrently and write data in a different order.
- **One successful publish means the consumer has updated:** broker acknowledgement and consumer projection commit are distinct milestones.
- **Outbox guarantees exactly-once:** outbox typically supports at-least-once delivery; consumers still require idempotency.
- **Retries solve every update error:** retrying invalid data or non-idempotent commands can worsen state.
- **Snapshots replace the event log:** snapshots speed up recovery; an event log is still required if business rules demand history and auditing.

## 16. Practice Exercise

An order changes its quantity from 2 to 4. This change needs to update the total amount, inventory reservation requirement, and dashboard, while also publishing `OrderQuantityChanged` to the inventory service.

Design the workflow:

1. Which fields must the input event carry to detect duplicates and out-of-order delivery?
2. Which fields should the reducer include in the new snapshot?
3. From what data should the projections be built to ensure matching versions?
4. If the three projections reside in the same database, within what boundary will you save them and the outbox?
5. If the inventory service receives the message twice, how do you prevent reserving stock twice?
6. If the dashboard updates slower than billing, can `combineLatest` be used directly? What must be checked?
7. If inventory rejects due to insufficient stock after the order has been updated, what state or compensating action does the saga need?
8. Propose tests for rollback, retry, outbox redelivery, and non-contiguous versions.

**Hint:** include aggregate ID, event ID, and version on the event. Produce an immutable snapshot with a pure reducer, then construct an envelope containing the billing, stock requirement, and dashboard projections with the same version. Save the projections together with the outbox in one transaction if they share a transactional resource. The worker publishes the outbox with a stable event ID; the inventory consumer handles it idempotently. If inventory rejects, record the outcome and coordinate order state via a saga instead of assuming the initial database transaction can roll back a remote service.

## Conclusion

When a single change triggers multiple updates, consistency starts with an identified, versioned event, a pure reducer creating an immutable snapshot, and projections derived from that same snapshot. Reactor `scan` emits state event by event; `concatMap` serializes dependent updates; versioning and idempotency detect duplicate or out-of-order events. Transactions protect records within the same transactional store, while the transactional outbox and sagas coordinate changes across multiple services with eventual consistency. Test values, versions, errors, rollbacks, cancellations, and message redeliveries so that related updates verifiably reflect a single business change.
