# Event destination

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events are the mechanism that allows Spring Modulith modules to communicate through business events, reducing direct dependencies and protecting business boundaries. A publisher publishes an event describing what happened; matching listeners receive and process the event within their own area of responsibility.

When designing an event flow, you need to clearly define the **destination**: which components need to receive the event, why they care about it, and what conditions determine whether it is processed. With Spring application events inside an application, the publisher typically does not specify an explicit target address in the publishEvent call. Spring locates registered listeners with a compatible event type; a single event can be delivered to multiple listeners. Therefore, an internal destination is usually a set of matching listeners rather than a single queue.

## 1. Destination in the application events model

An event represents a business fact, for example **OrderConfirmed**. The Order module publishes the event when an order is confirmed. The Inventory module can receive it to reserve stock, while the Notification module can receive it to send a notification. The publisher does not need to know how those two modules implement their handling.

| Component | Responsibility |
| --- | --- |
| Publisher | Publishes the event after the business operation that produced the event has been determined. |
| Event type | Describes the event and the data required by the receiving parties. |
| Listener | Subscribes to one or more event types and processes them within its module's scope. |
| Destination | A listener or group of listeners matching the event and delivery conditions. |
| Dispatcher | Spring's mechanism for locating and invoking registered listeners. |

The key point is that the publisher publishes a meaningful business event; it should not select the receiving module's implementation by directly calling that module's service. If the publisher has to know the listener class name, bean name, or how the receiving module updates its database, the modules have become tightly coupled.

## 2. How does Spring find target listeners?

Spring registers listener methods in the application context. When a publisher calls ApplicationEventPublisher.publishEvent, the dispatcher finds listeners that can accept the published event type. A listener declaring a specific parameter type can receive instances of that type and, according to Spring's type resolution rules, compatible subtypes.

For example, an **OrderConfirmed** event can be received by a listener declaring an OrderConfirmed parameter. If a listener accepts a more general event type that OrderConfirmed extends or implements, that listener may also match. Consequently, the choice of event type and inheritance hierarchy directly affects the scope of listeners invoked.

A simple publisher:

~~~java
public record OrderConfirmed(
    UUID orderId,
    Instant confirmedAt
) {}
~~~

~~~java
@Service
@RequiredArgsConstructor
class OrderService {

    private final ApplicationEventPublisher events;

    @Transactional
    public void confirm(UUID orderId) {
        // Update order status in the current transaction.
        // orders.markConfirmed(orderId);

        events.publishEvent(
            new OrderConfirmed(orderId, Instant.now())
        );
    }
}
~~~

The publishEvent call does not take a destination parameter. Spring uses the registered listeners to determine where to deliver the event. If there is no matching listener, the event is not automatically placed into a durable queue; the application must design storage and delivery mechanisms that match its durability requirements.

## 3. An event can have multiple destinations

An event often describes something that happened which multiple modules care about. For example, when an order is confirmed, Inventory needs to reserve stock and Notification needs to send a notification. Two independent listeners can both subscribe to OrderConfirmed:

~~~java
@Component
@RequiredArgsConstructor
class ReserveInventoryOnOrderConfirmed {

    private final InventoryService inventory;

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        inventory.reserveFor(event.orderId());
    }
}
~~~

~~~java
@Component
@RequiredArgsConstructor
class NotifyCustomerOnOrderConfirmed {

    private final NotificationService notifications;

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        notifications.sendOrderConfirmation(event.orderId());
    }
}
~~~

Event delivery flow:

~~~mermaid
flowchart TD
    O[OrderService] -->|publish OrderConfirmed| D[Spring event dispatcher]
    D --> I[Inventory listener]
    D --> N[Notification listener]
    I --> IR[Reserve inventory]
    N --> NR[Send notification]
~~~

The two listeners are two independent destinations. Inventory completing does not mean Notification has completed; a failure in one listener also does not automatically roll back effects already committed by another listener. If the business process requires waiting for both outcomes, you need an orchestration workflow or a state model tracking the outcomes, rather than assuming publishing means all listeners have finished.

## 4. Choosing an event type to determine the destination

The event type is the most important contract for Spring to locate listeners. Name it after the business fact that occurred, such as **OrderConfirmed**, **PaymentCaptured**, or **InventoryReserved**. An event should represent one clear occurrence, rather than bundling multiple unrelated meanings into a generic payload and forcing each listener to interpret it on its own.

When different groups of listeners need to react to different facts, publish separate event types. For example:

| Business fact | Suggested event type | Potentially interested listeners |
| --- | --- | --- |
| Order is confirmed | OrderConfirmed | Inventory, Notification, Analytics |
| Payment is captured | PaymentCaptured | Order, Accounting, Notification |
| Order is cancelled | OrderCancelled | Inventory, Payment, Notification |

Avoid using a single event named OrderChanged for every change if listeners need to distinguish confirmation, cancellation, and shipping address updates. An overly generic event forces modules to depend on fields and branching rules outside their responsibility.

An event payload should contain stable data that is sufficient for the listener to perform its work. Prefer business identifiers such as orderId, paymentId, or reservationId; avoid passing entire entities managed by the publisher module to the receiving module. A listener can use the identifier to call the public API of the data-owning module if it needs additional details.

## 5. Filtering listeners by business condition

There are cases where multiple listeners receive the same event type but only process it when a certain condition holds. Spring supports conditions on @EventListener, for example:

~~~java
@Component
class PremiumOrderAuditListener {

    @EventListener(
        condition = "#event.priority() == T(com.example.Priority).HIGH"
    )
    void on(OrderSubmitted event) {
        // Record audit entry for high-priority orders.
    }
}
~~~

A listener condition should be simple, readable, and based on data already present in the event. If the condition represents an important business branch, it is often clearer for the publisher to emit a distinct event such as **HighPriorityOrderSubmitted**. This makes the event contract transparent and makes testing destinations straightforward.

Do not use listener conditions to replace business validation. For example, the Inventory listener must still verify that the reservation is valid before reserving stock; having an available=true field in the event does not guarantee that inventory state has not changed since the publisher created the event.

## 6. Destinations and module boundaries

In Spring Modulith, a listener should reside in the module that owns the business capability to be executed. Order publishes OrderConfirmed; Inventory provides the listener and service to reserve stock; Notification provides the listener and service to send notifications. The Order module does not need to import internal services of Inventory or Notification.

A responsibility structure can be visualized as follows:

~~~mermaid
flowchart LR
    subgraph Order
        P[OrderService]
        E[OrderConfirmed event]
    end
    subgraph Inventory
        IL[Inventory event listener]
        IS[InventoryService]
    end
    subgraph Notification
        NL[Notification event listener]
        NS[NotificationService]
    end
    P --> E
    E -. event .-> IL
    E -. event .-> NL
    IL --> IS
    NL --> NS
~~~

Shared event types need to live in a package/API that the participating modules are allowed to depend on according to the application structure. Avoid letting a receiving module import implementation classes or repositories of the publishing module. If an event is purely an internal detail of a single module, keep the event and listener within that module; do not turn every internal event into a cross-module contract.

A destination should also not be determined by having the publisher look up beans or call ApplicationContext.getBean by module name. That approach turns routing into a runtime dependency that is hard to test, hard to observe, and blurs module boundaries. Use explicitly declared listener mechanisms and intentional event APIs instead.

## 7. Event delivery timing and transactions

Choosing the right destination also depends on when the listener is invoked. A standard @EventListener is invoked by Spring's dispatch mechanism within the event publishing flow. If an event is published inside a transaction, a synchronous listener may run before the transaction commits. If the listener performs side effects based on committed data, you must choose an appropriate transactional listener.

With @TransactionalEventListener, you can declare a phase, such as TransactionPhase.AFTER_COMMIT, so that the listener only processes after the publishing transaction commits. If the transaction rolls back, an AFTER_COMMIT listener is not invoked for that transaction.

In Spring Modulith, @ApplicationModuleListener is the convenient choice for cross-module communication. This annotation combines asynchronous execution with a transactional event listener in the AFTER_COMMIT phase and a separate transaction for the listener's execution as configured by Spring Modulith. Because the listener can run asynchronously, the publisher should not assume the listener has finished when publishEvent returns.

| Declaration | Timing and characteristics | When appropriate |
| --- | --- | --- |
| @EventListener | Dispatched in Spring's event processing flow; not tied to transaction commit. | Synchronous reactions that do not depend on transaction commit. |
| @TransactionalEventListener(AFTER_COMMIT) | Executes after the publishing transaction commits. | Listeners that require committed business data. |
| @ApplicationModuleListener | Asynchronous, transactional, after-commit module listener as configured by Spring Modulith. | Cross-module communication that needs decoupled execution threads. |

Do not rely on execution order across multiple asynchronous listeners. If step B is only allowed to start after step A succeeds, have A publish a result event and have B listen to that event, or use a stateful orchestration mechanism. @Order does not turn independent asynchronous listeners into a confirmed-completion business chain.

## 8. Destinations and the Event Publication Registry

When an event has multiple transactional listeners, the Spring Modulith Event Publication Registry tracks a separate publication per listener. The registry records delivery to tracked listeners and marks a publication completed when the listener finishes successfully. If a listener fails, its corresponding publication may remain incomplete so the application can recover or resubmit it according to configuration.

This means one event with two destinations can have two independent publication records. Inventory's record may be completed while Notification's record remains incomplete. When monitoring backlog, inspect the target listener and the age of each publication, rather than only counting total published events.

The registry helps track event delivery reliability; it does not choose destinations on behalf of the Spring dispatcher, nor does it guarantee that all side effects outside the listener execute exactly-once. Listeners still need to be idempotent to tolerate redelivery after failures or restarts.

For recovery to work after a process stops, you must configure a persistent publication repository appropriate for your storage platform and transaction manager. An in-memory-only store cannot retain incomplete publications after process loss. Exact repository APIs and configuration depend on the Spring Modulith version in use.

## 9. Internal destinations and routing to external systems

The destination of an internal application event is a listener in the application context. Routing an event to a broker, message topic, or another system is a separate externalization step that introduces integration contracts and adapter configuration.

Do not confuse having multiple internal listeners with having published an event to Kafka, AMQP, or an external system. An event may be handled strictly within the application. If it needs to be sent externally, clearly define the integration destination, payload format, versioning rules, security, and retry behavior at the externalization boundary. Only expose events that serve as integration contracts; do not broadcast every internal event.

If an event both has internal listeners and is externalized, define each delivery flow and operational responsibility separately. The Event Publication Registry for internal transactional listeners and the externalization mechanism may have different states, adapters, and retry policies. Avoid having two places simultaneously responsible for retrying the same message without coordination rules.

## 10. Testing event destinations

Testing destinations must prove that the right listeners are called, unrelated listeners are not called, and transaction boundaries are respected. You can use unit tests for handler logic and integration tests to verify event dispatch, transactions, and the publication registry against the application configuration.

Scenarios to verify:

| Scenario | What to verify |
| --- | --- |
| Specific event type | Only listeners with a compatible type are invoked. |
| Multiple matching listeners | All expected destinations receive the event. |
| Listener condition | The listener only executes when the business condition is satisfied. |
| Event type with no listeners | No unexpected side effects; the application does not assume the event is durably persisted. |
| Transaction commit | The AFTER_COMMIT listener is invoked after the transaction commits. |
| Transaction rollback | The AFTER_COMMIT listener does not process the event from a rolled-back transaction. |
| Asynchronous listener | The publisher does not assume synchronous completion; tests wait for results using proper synchronization. |
| Single listener failure | That listener's publication is tracked individually and can be recovered per configuration. |
| Event redelivery | The listener is idempotent and does not duplicate side effects. |
| Module boundaries | The receiving module depends only on the exposed event contract/API. |

In multi-destination tests, verify each listener's outcome independently. Do not just assert that the publisher called publishEvent, because that does not prove which listeners received or finished processing the event.

## 11. Observing and investigating destinations

When an event does not produce the expected outcome, you need to locate the event type, event ID, expected listener, and corresponding publication state. Logs from both publisher and listener should share a correlation ID or business key to connect the steps. For events with multiple destinations, include the module name or listener ID in logs to identify which destination processed it.

Useful operational signals include the count of incomplete publications per listener, age of the oldest publication, listener processing duration, exception rate by event type, number of resubmissions, and latency from publish to completion. Alerts should tie to business thresholds, such as a stock-reservation listener having a backlog older than the allowed window.

When investigating, check in this order: whether the publisher emitted the right event type; whether the listener is registered in the application context; whether the parameter type is compatible; whether a listener condition filtered the event out; whether the transaction committed; whether the listener was invoked and threw an exception; and what state the publication registry recorded. Tracing in this order distinguishes routing issues from business processing errors.

Avoid logging full payloads or sensitive data. Use event IDs, business keys, listener IDs, and sanitized error details for controlled operator troubleshooting.

## 12. Destination design checklist

- The event describes a clear business fact and has a stable name.
- The publisher publishes the event via ApplicationEventPublisher without looking up or calling the receiving module's implementation directly.
- The destination is determined by listeners registered for a compatible event type.
- Multiple listeners are treated as independent destinations; one listener succeeding does not imply all succeeded.
- Listeners reside in the module that owns the business capability to be executed.
- Payloads carry sufficient business identifiers and do not expose unnecessary internal entities.
- Listener conditions remain simple; significant business branches are expressed via appropriate event types.
- Listeners requiring committed data use an appropriate transactional listener, typically @ApplicationModuleListener or @TransactionalEventListener.
- Execution order across asynchronous listeners is not relied upon to orchestrate workflows.
- The Event Publication Registry is configured with a persistent store when recovery across restarts is needed.
- Externalization is designed separately with clear integration destinations and payload contracts.
- Integration tests verify each destination, transaction, failure, and retry; logs allow tracing an event to its listeners.

Clear destination design lets the publisher simply announce business events while each module registers its own listeners and handles its share of responsibility. Combining meaningful event types, module boundaries, appropriate transactions, the publication registry, and per-listener observability makes application event routing understandable and reliable.
