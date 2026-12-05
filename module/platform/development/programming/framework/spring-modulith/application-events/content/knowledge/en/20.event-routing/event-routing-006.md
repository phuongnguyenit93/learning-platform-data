# Routing by event type

In the SPRING_MODULITH_APPLICATION_EVENTS module, application events allow modules to exchange information through events describing what has happened. When an application has many event types and many listeners, the system must determine which listener receives which event type, as well as which events are sent to external systems. Routing by event type clarifies each listener's responsibility and keeps business flows extensible.

Routing can happen at two boundaries. Inside the application, Spring dispatches events to listeners with matching parameter types. When externalizing, Spring Modulith and integration adapters forward events to configured targets or destinations so a broker can deliver them to consumers. These two layers are related, yet they have different configurations and goals.

## 1. What is routing by event type?

Routing by event type is the practice of selecting where processing happens based on the type or meaning of the event. For example, `OrderConfirmed` can be routed to a listener that updates inventory and a listener that creates a fulfillment request; `PaymentCaptured` can be routed to a listener that issues a receipt and a listener that performs reconciliation.

In Spring application events, a listener declares the event type it is interested in. Spring locates listeners capable of accepting that type and invokes them when the event is published. Thus, a single event can be delivered to multiple listeners. The publisher simply announces the event; the publisher does not need to call each listener directly.

| Event type | Internal listener | Processing intent |
| --- | --- | --- |
| `OrderConfirmed` | Inventory listener | Update stock reservation demand |
| `OrderConfirmed` | Fulfillment listener | Initiate delivery workflow |
| `PaymentCaptured` | Receipt listener | Generate payment receipt |
| `PaymentCaptured` | Accounting listener | Record reconciliation data |

Routing by event type does not mean picking strictly one single listener. If multiple listeners declare the same event type, all matching listeners can be invoked via the event multicaster mechanism.

## 2. Internal routing via listener parameter types

For example, the Orders module publishes an event after confirming an order:

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID orderId,
        Instant occurredAt) {
}
~~~

The publisher emits the event via `ApplicationEventPublisher`:

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService {

    private final ApplicationEventPublisher events;

    OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void confirm(UUID orderId) {
        // Change order status inside the transaction.
        events.publishEvent(new OrderConfirmed(orderId, Instant.now()));
    }
}
~~~

Listeners receive the exact event type they declare:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderConfirmed {

    @EventListener
    void reserveStock(OrderConfirmed event) {
        // Create or update stock reservation request for event.orderId().
    }
}

@Component
class FulfillmentOnOrderConfirmed {

    @EventListener
    void startFulfillment(OrderConfirmed event) {
        // Initialize fulfillment workflow for event.orderId().
    }
}
~~~

Both listeners receive `OrderConfirmed`, yet each listener owns an independent business reaction. When adding a new listener, the publisher does not need to know that listener exists. This reduces coupling between the publishing module and consuming modules.

Spring can also dispatch events to listeners accepting a supertype or interface that the event implements. When explicit routing is needed, design event types with clear specific meanings and avoid writing a listener that accepts `Object` or an overly broad supertype only to branch with `if/else` per event type.

## 3. Choosing event types by business meaning

Each event type should describe a business fact that occurred, typically named in the past tense such as `OrderConfirmed`, `PaymentCaptured`, or `ShipmentDispatched`. The event name should answer what happened without being coupled to a listener's technical action.

Avoid creating a generic event like `BusinessEvent` with a string `type` field if variants have different payloads and semantics. With that design, listeners often have to inspect a discriminator and cast payloads; mismatched names or structures only surface at runtime.

If events carry different meanings and data, use separate types:

~~~java
public record OrderConfirmed(UUID orderId) { }

public record PaymentCaptured(UUID paymentId, UUID orderId) { }

public record ShipmentDispatched(UUID shipmentId, UUID orderId) { }
~~~

If events genuinely share a common contract, an interface or supertype can be used to create a shared listener. Only do this when the listener handles the exact same semantics and does not need to branch by concrete subtype.

## 4. Distinguishing listener routing and broker routing

Internal routing decides which listeners inside the application receive an application event. Externalization routing decides which destination an event is sent to and which external consumers subscribe to that destination.

| Routing layer | Selection mechanism | Example |
| --- | --- | --- |
| Inside the application | Event type and listener parameter type | `OrderConfirmed` to Inventory listener and Fulfillment listener |
| Externalization | Target declared on the event and integration adapter mapping | Order integration event to destination `orders` |
| Broker to consumer | Topic, queue, subscription, routing key, or partition key depending on broker | Warehouse consumer subscribes to the order destination |

In Spring Modulith, events to externalize can be marked with `@Externalized`. The target in the annotation expresses the logical externalization destination; integration adapters and environment configuration map that target to an actual destination. The target name is not automatically a topic or queue name across every broker.

Example declaring two integration events with separate targets:

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmedIntegrationEvent(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {
}

@Externalized("payments")
public record PaymentCapturedIntegrationEvent(
        UUID eventId,
        UUID paymentId,
        UUID orderId,
        Instant occurredAt) {
}
~~~

`OrderConfirmedIntegrationEvent` is sent to target `orders`; `PaymentCapturedIntegrationEvent` is sent to target `payments`. The application's adapter configuration determines which concrete destinations these two targets correspond to.

Merely adding `@Externalized` is not enough to send messages. The application needs a compatible integration, destination configuration, broker connectivity, serialization, and publish permissions.

## 5. Translating application events into integration events

Internal application events typically reflect the model and needs of modules within the same application. Integration events are contracts published to external systems, so they must be more stable and independent of internal implementations.

One way to organize this is creating both the application event and integration event within the same business use case. Both are published while the transaction is still open; the externalization mechanism handles publications according to Spring Modulith's transaction configuration:

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderApplicationService {

    private final ApplicationEventPublisher events;
    private final OrderRepository orders;

    OrderApplicationService(
            ApplicationEventPublisher events,
            OrderRepository orders) {
        this.events = events;
        this.orders = orders;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.getRequired(orderId);
        order.confirm();
        Instant confirmedAt = Instant.now();

        events.publishEvent(new OrderConfirmed(orderId, confirmedAt));
        events.publishEvent(new OrderConfirmedIntegrationEvent(
                UUID.randomUUID(),
                orderId,
                confirmedAt));
    }
}
~~~

This example illustrates the boundary between internal events and external contracts. Both events are published inside the same transaction as the order change, so a transaction rollback will not leave a successful publication for an uncommitted change when persistence is properly configured. In real applications, pick identifier sources and timestamps appropriate to the domain; `eventId` is generated when constructing the integration event and must remain unchanged across retries of that same publication.

The Event Publication Registry supports tracking listener publications and recovering incomplete publications when persistence is appropriately configured. Distinguish when the externalization listener completes from when the final consumer finishes business processing: those are two separate delivery stages.

## 6. Attribute-based routing and routing keys

Event type usually determines the logical destination, while attributes of the event can be used to choose a partition or routing key. For instance, all events related to the same order can use `orderId` as the partition key so the broker keeps them in the same partition. This supports per-key ordering when the broker and consumers are configured accordingly.

Avoid creating a new destination per entity or per user unless there is a clear operational need. Doing so can proliferate topics or queues, complicating subscription management, retention, and access control.

Distinguish three decisions:

- **Event type:** which contract the event belongs to, e.g., `OrderConfirmed`.
- **Destination:** which channel receiving systems consume messages from, e.g., the destination for order events.
- **Routing/partition key:** which key routes or partitions the message, e.g., `orderId`.

Support for routing keys, partition keys, or target expressions depends on the broker and integration adapter. Configure according to what the adapter supports; do not assume every integration treats targets identically.

## 7. Avoiding ambiguous routing and duplicate handling

Clear routing relies on several conventions:

- One event type represents one concrete business fact.
- Listeners only subscribe to event types they are genuinely responsible for handling.
- Do not let multiple listeners perform the same side effect without a coordination mechanism.
- Separate integration events from internal objects when external contracts need stability.
- Name targets and destinations after the business domain with consistent conventions across modules.

An event can be delivered more than once due to retries or failures between sending and marking completion. Listeners and consumers must be idempotent. You can use `eventId` to record processed events in the same transaction as business changes; when receiving the same ID again, the consumer skips applying the side effect a second time.

If event ordering matters, use a stable partitioning key and validate aggregate versions or sequences at the consumer. Routing to the right destination alone does not guarantee processing order or once-only delivery.

## 8. Testing routing

Tests should prove that events reach the right set of listeners and do not trigger unintended flows:

1. Publish `OrderConfirmed` and verify listeners responsible for orders are invoked.
2. Publish `PaymentCaptured` and verify only payment-specific listeners are invoked.
3. Verify an event with multiple listeners is processed by all expected listeners.
4. Verify unrelated event types cause no side effects.
5. Verify application events map to the right integration events and targets.
6. Test retries, duplicate events, broker failures, and publication recovery.

For externalization, test the adapter or broker test environment to confirm targets map to the right destinations, payloads serialize properly, and consumers receive the expected contract. Unit testing listeners does not substitute for testing integration configuration.

## 9. Observing routing in production

When an event does not reach the right place, you need to trace its entire path. Record event type, event ID, target, destination, correlation ID, and publish/send/receive timestamps at appropriate points. Avoid logging full payloads if they contain sensitive data.

Monitor pending publication counts, age of the oldest publication, errors per listener or target, retry counts, latency from publish to send, and counts of messages moved to dead-letter queues. If a target stops receiving messages, these metrics pinpoint whether the fault lies in the publisher, publication tracking, adapter, broker, or consumer.

## Conclusion

Routing by event type starts with designing meaningful event types and letting listeners declare the exact types they process. When sending events outside the application, separate application events from integration events, assign clear targets, and configure adapters to map targets to destinations. Combining explicit routing with sound routing keys, transactions, publication tracking, retries, idempotency, and observability ensures reliable event delivery as the system evolves.
