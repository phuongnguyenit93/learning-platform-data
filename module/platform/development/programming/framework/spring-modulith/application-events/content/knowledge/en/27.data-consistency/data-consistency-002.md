# Eventual consistency

In a Spring Modulith application, modules can communicate via application events instead of directly calling each other's implementations. When a module publishes an event and a listener processes it asynchronously after the source transaction commits, the data in the receiving module is updated after some time. During that interval, the two modules may see different states. This is eventual consistency.

Eventual consistency reduces runtime coupling and allows different parts of the application to process work at their own pace. In return, the design must account for latency, potentially stale reads, duplicate handling, event ordering, and recovery when a listener fails.

## 1. What is eventual consistency?

Eventual consistency is a model in which replicas or read models are updated asynchronously. If no new changes occur and pending events are processed successfully, the related data models will converge to a state reflecting the same business truth.

For example, the Orders module confirms an order in its database and publishes `OrderConfirmed`. The Inventory module receives the event and updates the reserved quantity. Immediately after Orders commits, the order is already in the CONFIRMED state, while Inventory may not have updated yet. Moments later the listener finishes and both datasets reach a consistent state.

~~~mermaid
sequenceDiagram
    participant O as Orders
    participant DB as Orders DB
    participant E as Application event
    participant I as Inventory listener
    participant IDB as Inventory DB
    O->>DB: Save CONFIRMED status
    DB-->>O: Commit
    O->>E: Publish OrderConfirmed
    E-->>I: Deliver event asynchronously
    I->>IDB: Update inventory
    IDB-->>I: Commit
~~~

The key point is that the order confirmation command does not have to wait for Inventory to finish before committing. Therefore, eventual consistency does not promise that every module sees new data immediately or within a fixed deadline. Latency depends on load, scheduling, listener failures, database connections, and recovery capability.

## 2. Why choose eventual consistency?

Eventual consistency fits when a business change needs to notify multiple other parts of the system, without requiring all of them to update together in a synchronous transaction.

- Reduces direct coupling: the publishing module does not need to know which listeners exist or how they store data.
- Reduces response time: the primary use case can complete as soon as its transaction commits.
- Improves scalability: listeners can process asynchronously and scale their own resources.
- Isolates failures: a failure in one listener does not necessarily roll back the already-committed business transaction.
- Supports multiple read models: different listeners can build projections tailored to their own query needs.

In return, the system must accept and manage the window during which data has not yet converged. If a decision requires the latest data immediately within the same use case, place that invariant in the module that owns the data and check it synchronously at the appropriate business boundary.

## 3. Event flow in Spring Modulith

Spring Modulith provides a way to organize application events across modules. The module owning the business action publishes an event describing what happened. Consuming modules register listeners and handle events according to their responsibilities.

For example, Orders publishes an event when an order is confirmed:

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt) {
}
~~~

The use case updates the order status and publishes the event within the same transaction:

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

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
    public void confirm(UUID orderId) {
        Order order = orders.findRequired(orderId);
        order.confirm();

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.id(),
                order.version(),
                Instant.now()));
    }
}
~~~

The Inventory module handles the event using `@ApplicationModuleListener`:

~~~java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderConfirmed {

    private final InventoryProjectionService projections;

    InventoryOnOrderConfirmed(InventoryProjectionService projections) {
        this.projections = projections;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        projections.apply(event);
    }
}
~~~

`@ApplicationModuleListener` is designed for asynchronous application event handling after the publishing transaction commits and provides a separate transaction for the listener according to Spring Modulith's configuration. Because the Orders transaction has already committed before the listener processes the event, an error in Inventory cannot roll back the order confirmation. The listener must have its own retry and recovery strategy.

Place event contracts at the appropriate module boundary and publish only the data consumers need. The publishing module should not depend on internal repository or entity classes of the receiving module.

## 4. Lag and stale reads

There is a delay between the time an event is published and the time the listener commits. During that window, the receiving module's read model may not yet reflect the latest change.

For example: the order confirmation API returns CONFIRMED, while the inventory screen still displays the quantity prior to the listener processing `OrderConfirmed`. This is not necessarily a bug if the screen's contract allows delayed data.

The application must define acceptable latency per flow. A summary screen may tolerate a few seconds; an inventory reservation decision may need a synchronous check in the Inventory module before confirming the result to the customer.

Common concepts:

| Concept | Meaning | Common handling |
| --- | --- | --- |
| Eventual consistency | Data will converge once pending updates are processed | Monitor lag and backlog |
| Stale read | Readers see data older than the source state | Display last updated time or syncing status |
| Read-your-writes | Users see changes caused by their own recent operation | Return results from the write source or wait for the projection to reach the required version |
| Monotonic read | Consecutive reads never go backward to an older version | Attach versions and route reads consistently |

Do not promise an absolute convergence time if the system lacks a corresponding SLA and measurement mechanism. Define targets such as p95/p99 latency, maximum backlog duration, and how the application responds when thresholds are exceeded.

## 5. Designing the experience while data is not yet synchronized

APIs and UIs should clearly express the difference between committed business state and projection state.

For example, after confirming an order, the API can return:

~~~json
{
  "orderId": "...",
  "status": "CONFIRMED",
  "projectionStatus": "PENDING"
}
~~~

`projectionStatus` is an example of a synchronization status the application can provide if business requirements call for it. Not every API needs this field; include it in the contract only when clients need to know that dependent data is awaiting update.

Several ways to support read-your-writes:

- Return the newly committed state directly from the module that owns the data instead of immediately reading an asynchronous projection.
- Provide an endpoint to query processing status or when the projection was last updated.
- Include the aggregate version in responses and projections; the client can wait until the projection reaches the minimum version.
- Use polling, server-sent events, or WebSockets to notify when the projection has caught up.
- For critical queries, read from the authoritative source rather than a lagging read model.

Do not force a synchronous request to wait indefinitely on an asynchronous listener. If a client must wait, set a clear timeout and provide an appropriate response when the projection is not yet ready.

## 6. Placing invariants at the right boundary

Eventual consistency is not suitable for enforcing every business rule. Distinguish invariants that must hold immediately from derived data that can be updated later.

| Requirement | Where to enforce |
| --- | --- |
| An order must not be confirmed if payment is invalid | The use case/module owning the confirmation rule, checked inside the appropriate transaction |
| Dashboard metrics update after an order changes | Projection listener, accepting bounded delay |
| A coupon code must not be used beyond its allowed limit | The module owning coupons using an appropriate synchronous/atomic mechanism |
| Revenue summary reports update after transactions commit | Asynchronous read model or aggregation pipeline |

If two modules both need to make decisions on an invariant, identify which module owns the decision and provide a clear API or business workflow. Do not rely on a potentially stale projection to allow two concurrent transactions to consume the same resource.

## 7. Idempotency and handling duplicate events

Asynchronous listeners can be invoked again when the application recovers incomplete publications or when retries occur. Therefore, never assume an event is processed only once.

Payloads should carry a stable `eventId`. The listener can store the processed ID in the same transaction as the projection update:

~~~java
@Transactional
public void apply(OrderConfirmed event) {
    if (processedEvents.existsById(event.eventId())) {
        return;
    }

    projectionRepository.updateFrom(event);
    processedEvents.save(new ProcessedEvent(event.eventId()));
}
~~~

This is a conceptual example. Duplicate checking, projection updating, and recording the event must be atomic. A unique constraint on `eventId` helps handle concurrent duplicate deliveries. If a listener calls an external system, a database transaction cannot roll back remote side effects; an idempotency key on the target system or an appropriate outbox workflow is required.

If the event includes the aggregate version, the projection can ignore older events or detect version gaps. However, merely ignoring events with a lower version is insufficient if the current event depends on a missing version. For delta events, handle gaps in order; for events carrying a full snapshot, you can apply the latest snapshot by version.

## 8. Event Publication Registry and recovery

The Spring Modulith Event Publication Registry tracks event publications to listeners. When a publication is registered, the registry stores its processing state; once the listener completes, the publication is marked completed. If the listener fails, the publication can remain incomplete so the system can detect and recover it according to configuration.

To improve reliability across application stops or restarts, configure the registry with durable persistence suitable for the environment. Persisting the registry in the same transaction that publishes the event helps avoid situations where the business change commits without recording the publication, within the scope of supported configuration and transaction managers.

The registry is not a general-purpose event store. It tracks event delivery status to listeners; completed publications can be purged according to retention policies. If you need long-term business history or full event replay, design a dedicated event store, audit log, or outbox/archive.

Retries should distinguish transient errors from permanent data or logic errors. You can retry with backoff for infrastructure errors; for invalid events or listener bugs, trigger alerts and an investigation workflow. Monitor incomplete publications and the age of the oldest pending publication so errors do not go unnoticed.

## 9. Event ordering and concurrent updates

Eventual consistency does not automatically guarantee that events are processed in order across all listeners. If `OrderConfirmed` and `OrderCancelled` are processed concurrently, listeners may finish in a different order from the publish order.

For order-dependent projections:

- Attach the aggregate ID and version/sequence to the event.
- Conditionally update the projection based on the already-applied version.
- Detect missing versions and wait, retry, or fetch a fresh snapshot from the authoritative source.
- Partition processing by aggregate key if the infrastructure supports it and per-aggregate ordering is required.
- Avoid assuming global ordering across modules or partitions.

If listeners process in parallel, ensure updates for the same aggregate do not overwrite newer data with older data. Optimistic locking, conditional update statements, or per-key sequential queues can be used depending on the data model.

## 10. Eventual consistency across services

Within a single application, application events can update other modules via listeners. When events cross process boundaries to other services, integration events and a transport such as Kafka or RabbitMQ are needed.

An externalization flow typically includes:

1. The business module modifies data and publishes an event within a transaction.
2. Spring Modulith tracks the publication of the externalization listener.
3. An adapter transforms the event into a message and sends it to the broker.
4. The receiving service's consumer reads the message and updates its own database/read model.

At the broker boundary, also consider publisher confirms or send results, retries, consumer offsets/acknowledgements, schema compatibility, and idempotency. The publishing application's registry tracks the externalization listener; it does not prove that a consumer in another service has completed its business work. If end-to-end confirmation is needed, design an acknowledgement event or dedicated workflow state.

Do not assume the publishing service's database transaction and the receiving service's database transaction form a single atomic transaction. For multi-step workflows requiring compensation, use a Saga/process manager; when database writes and messages must stay consistent, use an outbox or an appropriate durable publication mechanism.

## 11. Testing eventual consistency

Tests should verify both the source state and the state after listeners complete:

1. Invoke the use case and confirm the source transaction has committed.
2. Verify the event was published with the expected data and version.
3. Wait for the listener to process using a timeout-bounded condition rather than a fixed sleep.
4. Read the projection and verify it converges to the expected result.
5. Deliver the same event multiple times and verify side effects are not duplicated.
6. Cause the listener to fail, and verify the publication remains tracked and can be recovered.
7. Send events out of order or with missing versions to verify ordering rules.
8. Verify the read path returns stale data or PENDING status according to contract during the waiting window.

With Spring Modulith, module tests should verify that events are published and the receiving module's listeners process them correctly. Use test synchronization mechanisms or Awaitility to wait for specific conditions. Avoid testing asynchronous behavior with fixed-duration sleeps because execution time varies by machine and load.

## 12. Observability and operations

Eventual consistency works well only when lag and backlog are visible. Track these metrics:

| Metric | Meaning |
| --- | --- |
| Event processing lag | Time elapsed from when an event is emitted to when the listener completes |
| Pending publications | Number of incomplete publications in the registry |
| Oldest pending age | Age of the oldest pending publication |
| Listener success/failure | Success and failure rates per listener |
| Retry count | Number of retries by error category |
| Projection version lag | Version difference between the source and read model |
| Rebuild/catch-up progress | Progress when a projection is rebuilt or catching up to live events |

Logs should include event ID, event type, aggregate ID, aggregate version, correlation ID, listener, and emission/processing timestamps. Avoid logging full payloads if they contain sensitive data.

Set alerts based on each flow's SLA. For instance, a dashboard may tolerate a few seconds of projection lag, whereas a payment workflow may require much earlier alerting. When backlog grows, identify whether a listener is slow, a dependency is failing, workers lack resources, or there is a poison event; do not simply increase concurrency without considering ordering and database limits.

## 13. Pitfalls to avoid

- Assuming an asynchronous listener has finished as soon as the publisher returns.
- Using a potentially stale read model to enforce an invariant that must hold immediately.
- Treating the Event Publication Registry as an event store retaining full history.
- Failing to design idempotency and duplicate event handling.
- Failing to monitor pending publication age or projection lag.
- Allowing multiple listeners to update the same data without clear ownership.
- Retrying a permanent data or logic error indefinitely.
- Assuming events are processed in exact publish order when listeners run concurrently.
- Treating listener completion as proof that external consumers have completed their business work.

## Conclusion

Eventual consistency allows Spring Modulith modules to update data asynchronously through application events and reduces direct coupling. To make this model reliable, place invariants in the right module, accept and measure latency, design for read-your-writes, handle duplicate and out-of-order events with versions, and configure the Event Publication Registry with durable persistence and proper retry workflows. When events traverse a broker, observe externalization and consumer processing separately. This enables the system to converge to a consistent state while remaining resilient when a listener or dependency encounters failures.
