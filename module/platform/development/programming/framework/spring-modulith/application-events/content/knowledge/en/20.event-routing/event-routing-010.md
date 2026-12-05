# Verifying the event path

In Spring Modulith, an application event is typically emitted by the module that owns the business operation and delivered to one or more listeners in interested modules. Verifying the event path means confirming that the entire chain works properly: the publisher creates the right event inside a transaction, Spring locates the right listeners, listeners execute at the right time, the Event Publication Registry records delivery outcomes, and the system leaves enough trace data to investigate when a stage fails.

The event path expresses how modules communicate through an event contract. The publishing module does not need to call the receiving module's service directly; the receiving module simply listens for the event type it cares about. This organization reduces runtime coupling and protects business boundaries. The scope here is application events inside the same Spring Modulith application. Forwarding events to a message broker or external system is a separate integration stage that must be configured and observed independently.

## 1. Looking at the end-to-end path

An internal event flow typically consists of these steps:

1. A use case in the source module modifies business state.
2. The publisher emits an event describing what happened.
3. Spring locates listeners with a compatible event type and registers corresponding publications.
4. Transactional listeners are invoked at the configured phase; with `@ApplicationModuleListener`, handling executes asynchronously after commit according to Spring Modulith's mechanism.
5. Each listener performs its business logic inside its own transaction and completes its publication upon success.
6. If a listener fails, the incomplete publication can be detected and recovered per the application's configuration, version, and operational policy.

```mermaid
flowchart TD
    A[Use case in source module] --> B[Commit business change]
    B --> C[ApplicationEventPublisher emits event]
    C --> D[Spring locates matching listeners]
    D --> E[Event Publication Registry tracks publication]
    E --> F[Receiving module listener]
    F --> G{Processing and commit succeeded?}
    G -->|Yes| H[Publication marked completed]
    G -->|No| I[Publication remains incomplete]
    I --> J[Observe and recover per policy]
    J --> F
```

The diagram shows the conceptual flow. Exact details of publication registration, transactions, and recovery depend on listener type, Event Publication Registry configuration, and the Spring Modulith version in use.

## 2. Publishing events from the owning business module

A publisher should emit an event describing what happened, carrying immutable data sufficient for listeners to understand the business meaning. For example, after an order is confirmed, the Order module publishes `OrderConfirmed`:

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

The use case publishes the event through `ApplicationEventPublisher` within the transaction that updates the order:

```java
@Service
public class ConfirmOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public ConfirmOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm();
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now()
        ));
    }
}
```

Publishing the event inside the transaction ties transactional listeners to the commit outcome of the use case. If the transaction rolls back, `AFTER_COMMIT` listeners do not run as though the business operation succeeded. Never publish an event confirming a state before that state is durably saved.

`ApplicationEventPublisher` only emits application events within the current process. Calling `publishEvent` does not automatically send messages over the network or convert the event into a broker message. If external delivery is needed, configure appropriate externalization or an outbox/integration adapter.

## 3. Identifying which listeners receive the event

Spring selects listeners based on the event type declared on the listener method. Each module can define its own listener per responsibility:

```java
@Component
public class InventoryEventListener {

    private final InventoryService inventory;

    public InventoryEventListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        inventory.reserveFor(event.orderId());
    }
}
```

```java
@Component
public class BillingEventListener {

    private final BillingService billing;

    public BillingEventListener(BillingService billing) {
        this.billing = billing;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        billing.createInvoiceFor(event.orderId());
    }
}
```

When `OrderConfirmed` is published, both matching listeners receive independent publications. Inventory and Billing do not need to know about each other; both depend solely on the `OrderConfirmed` contract published by the source module. One event can produce multiple publications, one per listener.

`@ApplicationModuleListener` is the standard choice for cross-module communication in Spring Modulith. This annotation combines asynchronous execution with a transactional event listener via the framework's mechanism. By the transactional event listener default, execution attaches to the `AFTER_COMMIT` transaction phase; the listener runs in its own transaction as configured by the annotation. That ensures the listener only executes after changes from the source module have committed.

A plain `@EventListener` method can run synchronously as soon as the event is published. If a listener must run only after commit, use an appropriate transactional event listener mechanism instead of assuming all listeners wait for the transaction to finish.

## 4. Choosing a routing strategy

The event path should be explicit in the contract and listener structure. Three patterns are common:

| Routing approach | When appropriate | What to verify |
|---|---|---|
| By event type | Receiving modules all care about a single business event. | The right event type is published; all required listeners subscribe to that exact type. |
| By distinct event types | Flows have different business meanings or handling policies. | Publisher emits the exact event type; consumers do not over-infer from payloads. |
| By business condition in listener | A listener handles only a subset of events based on clear data. | Condition is readable and testable; skipping is treated as a valid outcome. |

For instance, if domestic orders and international orders follow completely different fulfillment rules, you can publish two separate events such as `DomesticOrderConfirmed` and `InternationalOrderConfirmed`. If the difference is a minor attribute and the same listener owns the decision, the listener can check that attribute before calling the corresponding service.

```java
@ApplicationModuleListener
public void on(OrderConfirmed event) {
    if (!event.requiresInventoryReservation()) {
        return;
    }

    inventory.reserveFor(event.orderId());
}
```

In this example, the listener still receives the publication. Skipping is an intentional business decision and the listener returns normally, so the publication is considered handled. Never use `return` to hide errors or unhandled conditions; if the event should be retried, let the error propagate to the publication management mechanism.

Avoid turning a generic event into a payload full of ambiguous flags that force every listener to decode whether it should run. If multiple modules share a complex routing rule, clarify the rule in the contract or split events by business meaning. Never make the source module depend directly on class names or services of receiving modules.

## 5. Preserving module boundaries in the event path

An event is part of the communication contract between modules. The source module owns the event's definition and publish timing; receiving modules own their reactions. These rules keep the path manageable:

- Expose events through an API that other modules are permitted to use. Never require consumers to access internal packages or repositories of the source module.
- Use immutable, business-meaningful data sufficient for listeners to fulfill their responsibilities.
- Never embed persistence-context-managed entities or pass mutable aggregates across modules directly.
- Never have the source module call consumer services to ask whether an event has been processed. Publication delivery status belongs to the registry and operational observability.
- Name events after what happened, e.g., `OrderConfirmed`, rather than commands like `ConfirmOrder`.
- When evolving event structures, consider backward compatibility, payload versioning, and currently deployed listeners.

You can use Spring Modulith's module structure verification to check that module dependencies remain valid:

```java
class ModuleStructureTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

This test validates module structure and dependency rules according to Spring Modulith configuration. It does not prove that events were published, listeners were invoked, or publications completed. Test event behavior separately for each critical flow.

## 6. Verifying the role of the Event Publication Registry

The Event Publication Registry tracks event delivery to transactional listeners. For each publication, the registry records the associated listener and completion status. When the listener finishes successfully, the publication is marked completed. When a listener fails or the process stops before completion, the incomplete publication can be queried and recovered per the configured mechanism.

The registry helps answer questions such as:

- Which listeners received the event?
- Which listeners still have incomplete publications?
- Are any publications lingering beyond operational thresholds?
- After fixing a bug, which publications need to be resubmitted?

The registry is not a custom router for mapping events to arbitrary URLs or queues. Internal listener selection relies on Spring's event listener mechanism; the registry tracks the corresponding publication lifecycle. Nor does the registry replace detailed business audit logs if the application needs to record error codes, attempt counts, durations, operators, or compensation reasons.

When inspecting the registry, use public APIs such as `EventPublicationRegistry` and management mechanisms supported by your Spring Modulith version. Do not depend directly on internal table names or execute manual SQL updates to force publications complete. Doing so can corrupt the state the framework relies on for recovery.

A failing listener must allow the error to surface to the transactional listener mechanism. Catching an exception and returning normally makes the framework treat the publication as completed even though business work failed. Only catch an error when the application has handled it as a valid outcome and can justify that decision clearly.

## 7. Distinguishing internal routing and sending events externally

Routing application events within an application and sending messages to external systems are two distinct stages.

| Need | Common mechanism |
|---|---|
| Order module notifies Inventory and Billing in the same app | `ApplicationEventPublisher` and Spring Modulith listeners. |
| Track whether internal listeners have processed an event | Event Publication Registry. |
| Send events to a broker or another system | Event externalization, outbox/relay, or integration adapters. |
| Ensure external consumers handle duplicate messages safely | Stable message IDs, inbox/idempotency, and consumer retry policies. |

If the application externalizes events, explicitly define which events may leave the process, their destinations, payload contracts, and retry responsibilities. `@Externalized` is one mechanism Spring Modulith supports for marking events to externalize; adapter and destination configuration depend on the broker, library version, and application setup. An internal module successfully receiving an application event does not by itself prove a broker or external consumer received the message.

When multiple stages exist, observe each stage with the same `event_id` or correlation ID. For example: the publisher creates `OrderConfirmed`, Inventory completes its internal publication, the externalizer sends the message to the broker, and the external consumer records receipt. Each stage can have its own state and retries; do not collapse them into a single "event succeeded" status.

## 8. Testing the event path

A good test verifies the publisher, matching listeners, business effects, and event delivery status together. For the `OrderConfirmed` flow, organize cases such as:

1. When the order confirmation use case commits, the event is published with the right `orderId` and `eventId`.
2. When the source transaction rolls back, after-commit listeners perform no business side effects.
3. The Inventory listener receives the event and creates a reservation for the right order.
4. The Billing listener receives the same event and creates an invoice exactly once under the idempotency policy.
5. Unrelated listeners produce no unintended side effects.
6. When a listener throws an exception, its publication remains incomplete and can be discovered for recovery.
7. When a publication is resubmitted, the listener handles redelivery safely without creating duplicate reservations or invoices.
8. If the event is externalized, separately test message creation, broker acknowledgement, and external consumer handling.

`@ApplicationModuleTest` can boot a module together with related modules per Spring Modulith's test modes. Spring Modulith's Scenario API supports describing event publication and awaiting expected outcomes or states, making it well suited for testing asynchronous behavior without arbitrary `sleep` calls. Use the exact Scenario API provided by the test support for your library version.

Alongside behavioral tests, run `ApplicationModules.of(Application.class).verify()` to catch rule-violating dependencies. Both test types complement each other: one verifies module structure, while the other verifies the event path and its effects.

## 9. Observing and diagnosing misrouted events

When a listener does not run as expected, inspect the following points in order:

| Symptom | What to check |
|---|---|
| No event was published | Use case branch, transaction rollback, placement of `publishEvent`, and actual event type. |
| Event published but listener not invoked | Whether the listener bean is registered, parameter type matches, filter condition excludes the event, and transaction phase triggered. |
| Listener ran before source data committed | Whether a plain synchronous listener was used instead of a transactional listener. |
| Listener ran but publication stays incomplete | Exception, rollback inside listener, commit failure, or registry update failure. |
| Listener ran multiple times | Publication retried, multiple listeners handling it, or extra retry layers at client/broker. Check idempotency and config. |
| Another module called an internal service directly | Review event contracts and module dependency rules. |
| External consumer did not receive message | Check externalization, adapter, broker, routing destination, and send acknowledgements separately. |

Logs should include `event_id`, event type, source module, listener ID, correlation/trace ID, and processing timestamps. For each listener, log start time, completion time, and sanitized errors. Never include full payloads or sensitive data in logs.

Metrics to track include incomplete publication count, age of the oldest publication, latency from source commit to listener completion, error rate per listener, and resubmission counts. For externalized events, add broker/consumer backlog and lag metrics. Avoid using event IDs as high-cardinality metric labels; keep those IDs in logs and traces for correlation.

## 10. Checklist for validating an event path

- [ ] The publisher belongs to the business-owning module and emits the event once changes are ready to commit.
- [ ] The event is named after what happened, has a stable ID, and carries an immutable payload.
- [ ] Matching listeners are discovered by Spring and registered for the exact event type.
- [ ] Listeners requiring post-commit execution use an appropriate transactional event listener or `@ApplicationModuleListener`.
- [ ] Each listener has a clear responsibility and handles redelivery safely.
- [ ] The Event Publication Registry tracks publications and has a procedure to detect incomplete publications.
- [ ] Listener failures surface to the publication management mechanism when processing genuinely fails.
- [ ] Module rules are verified using `ApplicationModules.verify()`.
- [ ] Tests verify publisher, listeners, transaction rollback, retries, and business effects.
- [ ] Internal routing and externalization have separate observability, retries, and identifiers for each stage.

Verifying the event path means verifying a communication contract from the moment a business operation emits an event until every listener fulfills its responsibility. When publishers, event types, listeners, transaction phases, the registry, and observability are well defined, modules collaborate without depending directly on each other's internal services, while operators can pinpoint exactly which stage an event stopped at and how to recover it.
