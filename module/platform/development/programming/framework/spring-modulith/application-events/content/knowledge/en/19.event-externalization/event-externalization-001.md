# What is Event Externalization

In the SPRING_MODULITH_APPLICATION_EVENTS module, application events allow Spring Modulith modules to communicate with each other without directly depending on each other's implementations. Event externalization extends that communication beyond the application boundary: an event raised inside the application can be converted into a message for another system to receive and process.

For example, the Orders module confirms an order. Internal modules can receive `OrderConfirmed` to update workflows within the same application; at the same time, inventory, shipping, or analytics systems can receive a corresponding integration event via a message broker. The publisher only publishes an event describing what happened, while each receiver decides independently how to react.

## 1. What is event externalization?

Event externalization is the process of taking an application event across the application boundary so that another system or service can consume it. Instead of calling the API of each target system, the application publishes a message to integration infrastructure such as a message broker. Independent consumers subscribe to the message and process it as needed.

In Spring Modulith, you can mark an event type for externalization using the `@Externalized` annotation and configure the appropriate externalization mechanism and integration. For example:

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        int schemaVersion) {
}
~~~

In this example, `orders` is the logical target of the event. The externalization configuration and integration adapter determine which destination in the messaging infrastructure that target maps to. The target name does not necessarily have to match the topic or queue name; the mapping depends on the integration in use.

The annotation describes the intent to externalize an event. For the message to actually be sent, the application still needs an appropriate externalization mechanism, destination, connection, and serializer configured. Adding the annotation alone does not automatically create a broker, topic, or subscription.

## 2. Why externalize events?

Externalization is useful when a business event needs to notify multiple independent systems. For example:

- When an order is confirmed, the inventory system creates a stock reservation request.
- When payment is completed, the shipping system starts preparing the delivery.
- When a customer updates their information, the analytics system updates reporting data.
- When an account is created, the notification system sends a welcome email.

This approach reduces runtime coupling between systems. The Orders module does not need to know what technology the inventory system uses, what endpoint address it has, or whether it is currently online. It publishes the event according to an agreed contract; the messaging infrastructure takes care of delivering the message to consumers.

Externalization also allows receivers to scale and evolve independently. You can add a new consumer for reporting without modifying the order confirmation flow, as long as the event contract still meets that consumer's needs.

## 3. Distinguishing application events, integration events, and event sourcing

These three concepts are related but serve different purposes:

| Concept | Scope and Purpose |
| --- | --- |
| Application event | Notifies that something happened within the application; typically used for communication between modules in the same process |
| Integration event | A message contract published across the application boundary so other systems can understand and process it |
| Event sourcing | A way of storing state as a sequence of events serving as the primary data source to rebuild state |

Externalization is a way of moving an event outside the application; by itself, it does not turn a system into an event-sourced system. A standard CRUD application can still externalize integration events without storing the entire change history as its primary data source.

Internal application events may contain data types or implementation details tailored to modules within the application. Integration events need to be more stable because consumers have independent deployment lifecycles. Therefore, it is generally better to map a domain/application event to an integration event with a clear contract rather than exposing every internal object to the broker.

## 4. The externalization flow in an application

A common flow can unfold as follows:

~~~mermaid
flowchart LR
    A[Business module] --> B[Publish application event]
    B --> C[Event publication tracking]
    C --> D[Externalization listener]
    D --> E[Message broker]
    E --> F[External system consumer]
~~~

1. The business module changes state and publishes an application event within the business processing context.
2. The event publication mechanism tracks publications to the listeners that need to handle them, including the externalization listener when configured.
3. The externalization listener converts the event into a message according to the configured target, mapping, and serialization.
4. The integration adapter sends the message to the broker or target system.
5. The consumer receives the message, validates the contract, and executes its own business logic.

Transaction boundaries must be designed carefully. If a message is sent before the business transaction commits, a consumer might observe a change that was never successfully persisted. For flows that require consistency, configure publications so externalization only occurs after commit and use an appropriate persistent publication storage mechanism. The Spring Modulith Event Publication Registry can track publication processing state; persistence and transaction configuration determine recoverability when the application stops unexpectedly.

Completion of the externalization listener usually only indicates that the listener's send operation completed according to the adapter. That does not mean the final consumer has successfully processed the business logic. Broker acknowledgment state and consumer processing state are two separate stages; if end-to-end business confirmation is required, you must design a separate acknowledgement or reply event.

## 5. Designing integration event contracts

External consumers may be written in different languages and technologies. Therefore, the payload should represent a stable data contract that does not depend on the publisher's internal classes.

An integration event should consider the following fields:

| Field | Meaning |
| --- | --- |
| `eventId` | Unique identifier so consumers can detect duplicate messages |
| `eventType` | Event type name according to the published contract |
| `schemaVersion` | Version of the payload structure |
| `occurredAt` | Timestamp when the business event occurred |
| `aggregateId` | Identifier of the related business object, such as `orderId` |
| `correlationId` | Links operations belonging to the same business flow |
| `payload` | Minimum data the consumer needs to process the event |

Not every event needs these exact fields; choose them based on the actual contract. What matters is that the identifiers, semantics, and payload interpretation are agreed upon between publisher and consumer.

Prefer events that describe a business fact that has already occurred, typically named in the past tense such as `OrderConfirmed` or `PaymentCaptured`. Avoid turning an event into a command instructing a consumer to perform a specific action. An event states that something happened; the consumer decides independently whether to react.

The payload should be small and contain enough data for the consumer. If you only send an ID and require the consumer to call back to the publisher's API for all details, runtime coupling can return. Conversely, sending an entire internal entity exposes implementation details and makes changing the model difficult.

## 6. Example of publishing an event for externalization

The following example illustrates a business module publishing an application event when confirming an order. The event type is already annotated with `@Externalized`; the externalization configuration and adapter map the `orders` target to the environment's messaging infrastructure:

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

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                orderId,
                Instant.now(),
                1));
    }
}
~~~

This snippet focuses on publishing the event. The repository, model, and externalization configuration are part of the actual application. In production, ensure that event publication is properly coordinated with the transaction and persisted durably if business requirements cannot tolerate losing messages when the process stops.

## 7. Reliability, retries, and deduplication

Do not assume a message is delivered exactly once. When a send succeeds but the application fails before recording publication completion, a retry may send the same event again. A consumer may also receive a duplicate message due to broker retry mechanisms or network issues.

Therefore, consumers should be idempotent: processing the same `eventId` multiple times must not apply the business effect repeatedly. A common approach is to store processed event IDs in the same transaction as the consumer's business state change. If the ID already exists, the consumer can skip the duplicate delivery.

The Event Publication Registry helps track publications to listeners and supports reprocessing incomplete publications when the application is configured with appropriate persistence. Retries need limits, backoff intervals, and a final failure-handling mechanism. Messages that fail persistently should be monitored and routed to an investigation workflow or a dead-letter destination appropriate for the broker.

Externalization does not automatically guarantee global ordering. If per-order ordering is important, choose a stable partition key or routing key based on the aggregate ID, and ensure the consumer processes them sequentially within the required scope. If two events can arrive out of order, the consumer should check the aggregate's version or sequence before applying changes.

## 8. Security and schema evolution

An integration event is data leaving the application boundary. Before publishing, consider:

- Do not include passwords, tokens, system secrets, or unnecessary personal data in the payload.
- Use TLS and appropriate authentication for broker connections; restrict publish and subscribe permissions per destination.
- Define retention, access permissions, and data deletion processes on both the broker and consuming systems.
- Have a schema compatibility strategy: prefer backward-compatible additive changes, manage versions, and communicate breaking contract changes.
- Avoid reusing an event name for a different business meaning once consumers depend on it.

When changing a payload, consider consumers still running older versions. You can roll out consumers that accept both the old and new schemas first, and then upgrade the publisher; for incompatible changes, publish a new event type or version with a clear migration plan.

## 9. Testing and observability

Testing externalization should span multiple layers:

1. Mapping tests: verify the business event is transformed into the target and payload matching the contract.
2. Transaction tests: verify the message is only externalized at the right point relative to the business commit.
3. Adapter tests: verify the serializer, destination, and headers are configured properly.
4. Failure tests: simulate broker unavailability, timeouts, and retries; verify publications can still be recovered.
5. Consumer tests: send the same event ID repeatedly and verify the business logic is not applied twice.

Monitor the number of pending publications, the age of the oldest publication, retry counts, send errors, send latency, and the count of messages routed to dead-letter destinations. Use event IDs and correlation IDs to trace a flow across publisher, broker, and consumer. Logs should not contain the full payload if the payload includes sensitive data.

## 10. When should you externalize?

Externalize when a business event needs to be consumed by multiple independent systems, when you want to reduce synchronous coupling between systems, or when consumers can process asynchronously at their own pace.

You do not need to externalize every application event. Events that only serve an internal listener, contain implementation details, or change frequently should likely stay within the application boundary. Every integration event creates a contract that the publisher must maintain and consumers must understand; only publish events that are meaningful outside that boundary.

## Conclusion

Event externalization moves events from inside an application to external systems through an integration event contract and messaging infrastructure. Spring Modulith provides the means to mark and organize externalization, while adapters and environment configuration handle delivery to concrete destinations. Achieving reliable event delivery requires coordinating transactions, publication tracking, retries, idempotency, versioning, security, and end-to-end observability.
