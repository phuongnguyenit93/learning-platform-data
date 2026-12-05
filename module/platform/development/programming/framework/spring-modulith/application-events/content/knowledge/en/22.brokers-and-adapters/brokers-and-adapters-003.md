# Producer Adapter

A producer adapter is the component at the boundary between a Spring Modulith application's application events and a message broker. It receives an event to externalize, transforms the event into a message according to the integration contract, resolves the destination, sends the message via the broker client, and handles the send result.

The adapter lets business modules simply publish events that have occurred. A module does not need to know about Kafka topics, RabbitMQ exchanges, credentials, serializers, or broker retry mechanics. Those details belong to the integration layer and deployment configuration.

In Spring Modulith, the `@Externalized` annotation marks an event to be sent externally and provides a target identifier. The target is a routing key used by the integration to determine how to send the event. It does not by itself represent a specific Kafka topic, RabbitMQ queue, or consumer across all configurations. How a target maps to a destination depends on the integration and adapter the application uses.

## 1. Role and Boundaries of the Producer Adapter

The producer adapter is responsible for translating between two models:

- **Application event:** represents a business event inside the application, with data types and semantics owned by the producer.
- **Broker message:** a message in wire format, carrying payload, headers, destination, and metadata according to integration conventions.

A well-designed adapter keeps these responsibilities within clear boundaries:

| Responsibility | What the adapter must do |
|---|---|
| Event identification | Determine the event type and target identifier |
| Routing | Map the target to a topic, exchange, or destination |
| Mapping | Transform the event into an externally published payload |
| Serialization | Convert the payload into the agreed wire format |
| Metadata | Attach event ID, event type, schema version, correlation ID |
| Message sending | Invoke the broker client with the appropriate destination and headers |
| Acknowledgement | Determine when the broker has acknowledged the send per configuration |
| Failure and recovery | Classify errors and leave publications retryable when sending fails |
| Observability | Record logs, metrics, and traces at the send boundary |

An adapter should not contain business rules such as recalculating order totals, deciding order status, or mutating domain data. If business-meaningful transformation is needed, perform it in the module owning the data before publishing the event, or in a mapping step with a clearly governed contract.

## 2. Flow from Application Event to Broker

An externalization flow typically follows these steps:

~~~mermaid
flowchart TD
    A["Business module updates data"] --> B["Publish application event"]
    B --> C["Publication is recorded"]
    C --> D["Externalization listener / producer adapter"]
    D --> E["Map target and build message"]
    E --> F["Serialize payload and headers"]
    F --> G["Broker client sends message"]
    G --> H{"Broker acknowledged?"}
    H -->|Yes| I["Adapter completes publication handling"]
    H -->|No| J["Retain incomplete publication"]
    J --> K["Retry or handle failure"]
    K --> G
~~~

The business transaction and sending a message to the broker may sit on two separate resource boundaries. Committing data in the producer does not mean the broker has received the message; broker acknowledgement does not mean the consumer has finished processing the business logic.

Spring Modulith's Event Publication Registry helps track publications managed by the framework. With properly configured externalization, the registry supports detecting and recovering incomplete publications. The adapter must finish processing at the right moment according to the acknowledgement level defined by the integration so the registry does not mark completion prematurely.

## 3. Marking Events for Externalization

An event should describe a business occurrence and carry the data needed by consumers. For example:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders.order-paid")
public record OrderPaid(
    UUID eventId,
    String orderNumber,
    BigDecimal total,
    String currency,
    Instant occurredAt
) {}
~~~

The target identifier `orders.order-paid` describes the type of message being published. The producer does not need to declare individual consumers like billing-service or analytics-service in the event. Consumers register their own subscriptions on the broker side.

The publisher emits the event alongside the business transaction:

~~~java
@Service
class PaymentService {

    private final ApplicationEventPublisher events;

    PaymentService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    void confirmPayment(Order order, Payment payment) {
        order.markPaid(payment);

        events.publishEvent(new OrderPaid(
            payment.eventId(),
            order.getOrderNumber(),
            payment.amount(),
            payment.currency(),
            payment.confirmedAt()
        ));
    }
}
~~~

This example illustrates the event publication boundary. Transaction phase configuration, the publication registry, and the externalization adapter must be set up according to the integration in use. Do not assume that merely adding the annotation gives the application a broker connection, credentials, serializers, or destination resources.

## 4. Mapping Targets to Destinations

Target identifiers must be mapped stably and controllably. For example:

| Target identifier | Example destination | Notes |
|---|---|---|
| orders.order-paid | Kafka topic `orders.order-paid` | Independent consumers use separate groups |
| orders.order-cancelled | Kafka topic `orders.order-cancelled` | Different events can have separate retention |
| orders.order-paid | AMQP exchange `orders.events`, routing key `order.paid` | Queue subscriptions are bound on the broker side |

These are illustrative conventions, not mandatory automatic mappings for every adapter. One integration may use the target as a topic name; another may use a configuration table to map the target to an exchange and routing key.

Mappings should be managed centrally per environment. For example, the business target stays the same across development, staging, and production, while the destination, broker endpoints, and credentials vary by deployment configuration.

A mapping configuration should explicitly handle:

- Non-existent or unconfigured targets.
- Targets pointing to the wrong environment's destination.
- Destinations not yet provisioned or missing producer publish permissions.
- One target needing to route to multiple destinations.
- Destination renames during migrations.
- Targets with differing retention, partitioning, or access control requirements.

Never silently route an unknown target to a default destination. Doing so can send events to the wrong place and make issues hard to detect. Fail fast when configuration is missing or record configuration errors in an observable way.

## 5. Creating the Message Envelope and Headers

The payload holds business data; headers hold metadata for routing, tracing, and processing. A shared envelope can be used so consumers read events with a consistent structure.

Illustrative JSON example:

~~~json
{
  "eventId": "9ac78a4c-4b9f-4a9c-9b1f-73c2d4e2f5a1",
  "eventType": "orders.order-paid",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T10:15:30Z",
  "correlationId": "checkout-7f21",
  "payload": {
    "orderNumber": "ORD-2026-00421",
    "total": "125000.50",
    "currency": "VND"
  }
}
~~~

Some metadata can be placed in broker headers instead of the body. Producer and consumer must agree on their placement; avoid having the same field carry two different values in headers and payload.

| Metadata | Purpose |
|---|---|
| eventId | Identify the event and support idempotency |
| eventType | Identify the event type |
| schemaVersion | Select schema or decoding rules |
| occurredAt | Business timestamp when the event occurred |
| correlationId | Link logs and traces across systems |
| contentType | Indicate payload format |
| producer | Identify the publishing application, if required by contract |

Never put credentials, access tokens, or secret data into headers. Headers are commonly logged, displayed in broker management tools, or copied across multiple systems.

## 6. Mapping and Serialization

The adapter should transform the event into a stable published payload. Avoid directly serializing JPA entities or internal object graphs. Use dedicated DTOs and explicit mappings to control fields, numeric types, date/time formats, enums, and schema versions.

Example DTO:

~~~java
public record OrderPaidPayload(
    UUID eventId,
    String orderNumber,
    String total,
    String currency,
    Instant occurredAt
) {}
~~~

Mapping from event to payload:

~~~java
OrderPaidPayload toPayload(OrderPaid event) {
    return new OrderPaidPayload(
        event.eventId(),
        event.orderNumber(),
        event.total().toPlainString(),
        event.currency(),
        event.occurredAt()
    );
}
~~~

In the example, `total` is converted to a decimal string to prevent consumers in other languages from interpreting JSON numbers with imprecise floating-point values. If the organization chooses another type, publish the precision, scale, and parsing rules in the contract.

The serializer must align with consumers on:

- JSON, Avro, Protobuf, or another wire format.
- Date/time and timezone rules.
- Decimals, large integers, and enums.
- Nulls, omitted fields, and defaults.
- Field names and schema compatibility policies.
- Maximum size and payload depth limits.

Spring Boot may manage a shared `ObjectMapper`, but the adapter must actually use that configuration. A serializer instantiated separately in an adapter or test might not apply the same Java Time module, naming strategy, or null handling as the runtime configuration.

## 7. Sending Messages and Handling Acknowledgements

The producer adapter needs to know exactly what the broker client acknowledges. Depending on the technology, the result may indicate that the request was dispatched, the broker received it, the partition persisted the record, or the exchange routed the message. Durability, replication, publisher confirms, and delivery mode settings determine the actual guarantee level.

Do not treat calling a send function or putting a message into the client's internal buffer as proof that the broker received the message. If the client sends asynchronously, the adapter must await completion or use the async mechanism supported by the integration and publication registry. Only return success after reaching the chosen acknowledgement milestone.

An illustrative port for a custom adapter:

~~~java
public interface BrokerPublisher {
    PublishReceipt publish(OutboundMessage message);
}

public record OutboundMessage(
    String destination,
    String key,
    Map<String, String> headers,
    byte[] payload
) {}

public record PublishReceipt(
    String brokerMessageId,
    Instant acknowledgedAt
) {}
~~~

This is an illustrative application-layer interface, not a Spring Modulith API. A concrete adapter may use `KafkaTemplate`, `AmqpTemplate`, or the corresponding client. What matters is that the returned outcome reflects genuine broker acknowledgement per configuration, and send failures propagate back to the publication flow for recovery.

With Kafka, define producer acknowledgements, idempotence, retries, partition keys, and replication policies. With RabbitMQ, define publisher confirms, exchange durability, message persistence, routing, and unroutable message behavior. Do not apply a generic "send succeeded" concept across all brokers while ignoring their differences.

## 8. Partition Keys and Message Ordering

If events related to the same aggregate must be processed in order, the producer must select an appropriate key. With Kafka, the record key is typically used to choose a partition. Events with the same key are usually written to the same partition and preserve ordering within that partition.

For example, using order ID as the key:

~~~text
key = orderId
value = serialized OrderPaid payload
~~~

Do not use event ID as the partition key if the goal is to group events for the same order onto one partition; distinct event IDs may scatter them across partitions.

Ordering is not guaranteed globally across multiple partitions. If consumers process concurrently or retry, business completion order can also differ from broker delivery order. When order matters, define the aggregate key, version or sequence number, and rules for detecting late-arriving events.

With AMQP, ordering depends on queues, consumer concurrency, redeliveries, and broker configuration. Multiple consumers reading from the same queue can process concurrently. If per-aggregate ordering is required, consider keyed queues or partitioning and appropriately bounded concurrency.

## 9. Reliability: Publication Registry, Retries, and Duplicates

Database transactions and brokers typically do not participate in the same distributed transaction. The following situations can occur:

- The producer commits data but the process stops before sending the message.
- The broker receives the message but the connection drops before the producer receives the acknowledgement.
- The producer retries after a timeout even though the broker already received the earlier message.
- The adapter returns success prematurely when the client had only buffered the message.
- The broker rejects the message due to destination, quota, or permission issues.

Spring Modulith's Event Publication Registry stores publication state and finds incomplete publications for recovery. For externalization, configure suitable durable storage and ensure the listener/adapter only completes a publication after reaching the defined send milestone.

A timeout does not prove the broker did not receive the message. Therefore, retries can create duplicates. Producers should keep event IDs stable; consumers need idempotency to process the same event multiple times without producing duplicate side effects.

Retry policies should distinguish between error types:

| Error | Handling approach |
|---|---|
| Timeout or transient connection failure | Retry with backoff and jitter |
| Broker overload or throttling | Reduce send rate, retry according to policy |
| Invalid credentials or publish permissions | Alert and fix configuration before retrying |
| Destination does not exist | Treat as configuration error, do not retry indefinitely |
| Payload fails to serialize | Quarantine the event and handle contract error |
| Message exceeds size limit | Fix payload or use object storage reference |

Never swallow exceptions and return normally. If an adapter reports success when the broker has not received the message, the publication registry may mark it completed and the application loses the ability to recover that work.

## 10. Transaction Boundaries and Event Emission Order

Events are usually published within the business update transaction. Ensure events reflect committed state. Spring Modulith's Event Publication Registry supports tracking publications in the framework-managed transaction flow; the choice of transaction phase and persistence implementation must fit the application architecture.

Avoid sending messages directly from the middle of an uncommitted transaction assuming the database and broker will roll back together. If the broker receives the message while the database rolls back, consumers may observe an event that never actually occurred.

Likewise, avoid building your own in-memory queue for post-commit sending if recovery across process shutdowns is required. An in-memory task can be lost when the application restarts. Use a durable publication registry or an outbox pattern designed and tested for that requirement.

If the application needs atomicity between data updates and recording work to be sent, the publication record must be written within the appropriate transaction boundary. Sending to the broker afterward is a separate, retryable step. This mechanism reduces the risk of losing track of events, though it does not turn the entire journey to the consumer into an atomic transaction.

## 11. Security and Producer Configuration Control

A producer adapter often has permission to publish to one or more destinations. Grant least-privilege permissions per target and environment. Do not share credentials between producers and consumers unless necessary.

Configurations to manage outside source code:

- Broker bootstrap servers or endpoints.
- Credentials, certificates, and truststores.
- Destinations, routing keys, and partition policies.
- Timeouts, retries, batch sizes, and buffer limits.
- Serialization formats and schema registry endpoints.
- TLS, authentication, and authorization.
- Message size limits and compression.

Never write secrets in source code, event payloads, broker headers, or logs. Do not log full payloads if they contain personal data, payment details, or business secrets. Misconfiguring a destination can route data to an unauthorized environment or consumer, so validate mappings at application startup.

## 12. Observing the Producer Adapter

The producer needs to answer: which events are waiting to be sent, which targets are failing, how many messages has the broker acknowledged, and which publications are retrying?

Useful metrics:

- Count of externalization publications created and completed.
- Count of incomplete publications and age of the oldest publication.
- Publish success/failure rate by target.
- Latency from event receipt to broker acknowledgement.
- Retry counts, timeouts, and serialization errors.
- Count of messages rejected by the broker or unroutable.
- Payload sizes and compression ratios, if applicable.

Structured logs should include event ID, event type, target, destination, broker message ID, correlation ID, attempt number, and exception type. Do not put full payloads or secrets into logs.

Traces should separate the mapping/serialization span from the publish span to distinguish adapter failures from broker latency. Alerts should be based on incomplete publication age, error rates, and event criticality—not merely exception counts.

## 13. Testing the Producer Adapter

Tests should cover mapping, serialization, routing, and broker failure behavior. You can use a fake publisher for mapping unit tests, but integration tests with a broker or compatible environment are needed to verify acknowledgements and real configuration.

Scenarios to verify:

- Events with valid targets map to the expected destinations.
- Events map to payloads with fields and data types matching the contract.
- Event ID, correlation ID, and schema version are propagated accurately.
- Serializer uses the actual runtime configuration.
- Producer recognizes successful broker acknowledgements.
- Broker timeouts or publish rejections leave publications incomplete.
- Retries do not alter the event ID or business payload.
- Messages carry the right key to preserve per-aggregate order if required.
- Missing destinations or incomplete mappings raise observable errors.
- Oversized or invalid payloads are handled according to policy.
- Application restarts do not lose durably persisted incomplete publications.

An important test is simulating a scenario where the broker received the message but the producer lost the acknowledgement. On retry, the broker may receive a second copy. This test demonstrates why consumers need idempotency and why the producer cannot promise end-to-end exactly-once delivery based solely on a single send attempt.

## 14. Common Design Mistakes

**Letting business modules call the broker client directly.** This couples modules to transport, credentials, and routing. Publish application events and let the adapter handle external communication.

**Treating the target identifier as always being a topic or queue name.** Mapping depends on the integration. Manage mappings explicitly and validate configuration at startup.

**Marking a publication completed right after an async send call.** The client may not have received acknowledgement yet. Await the result or use an async mechanism with explicit completion state.

**Swallowing exceptions inside the adapter.** The registry may mistakenly assume the message was sent. Propagate failures back to the recovery flow.

**Retrying every error indefinitely.** Configuration errors and invalid payloads do not resolve themselves. Classify errors, bound retries, and quarantine unrecoverable cases.

**Using event ID as the key when per-aggregate ordering is needed.** Events for the same order may land on different partitions. Choose the business aggregate ID as the key.

**Treating broker acknowledgement as consumer completion.** The producer only knows the confirmation level from the broker. Consumers need their own acknowledgement and observability mechanisms.

**Serializing internal entities.** Payloads become brittle and may expose unnecessary data. Map to contract DTOs instead.

## Conclusion

A producer adapter turns application events into broker messages according to a stable integration contract. It handles target mapping, payload and metadata creation, serialization, message dispatch, acknowledgement handling, and leaving incomplete publications recoverable when needed.

When the adapter maintains clear boundaries, destination configuration is controlled, acknowledgements reflect genuine broker guarantees, and event IDs stay stable across retries, a Spring Modulith application can externalize events reliably without business modules coupling directly to messaging technologies.
