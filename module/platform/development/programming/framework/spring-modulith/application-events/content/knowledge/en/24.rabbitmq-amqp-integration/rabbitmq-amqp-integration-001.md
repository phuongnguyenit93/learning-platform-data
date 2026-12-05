# Events and AMQP

Spring Modulith enables modules within the same application to exchange events via application events. When an event needs to be transferred to another process or system, a message broker establishes a new communication boundary. AMQP and RabbitMQ provide a model of exchanges, queues, bindings, and routing keys to route messages to the appropriate consumers.

Broker integration must keep two contracts distinct: an internal event reflects what happened in the business domain; an integration message is the data published to external systems. An adapter translates between these two contracts, selects the exchange and routing key, formats the payload, and handles delivery confirms, retries, and errors. If an event must be delivered reliably alongside the business transaction, an outbox or a durable externalization mechanism compatible with the deployed Spring Modulith version should be used.

This lesson introduces the AMQP model, how to design event contracts, configure RabbitMQ topology using Spring AMQP, build publishers and listeners, combine them with module boundaries, and operate resilient message flows.

## 1. AMQP in event-driven architecture

AMQP is a messaging protocol. RabbitMQ is commonly used with AMQP 0-9-1 and provides the following core components:

- **Producer** creates and publishes messages.
- **Exchange** receives messages from producers and decides how to route them.
- **Binding** links an exchange to a queue along with a routing rule.
- **Queue** stores messages waiting to be received by consumers.
- **Consumer** receives and processes messages.
- **Acknowledgement** confirms that a message has been processed according to the broker's semantics.

Producers typically send messages to an exchange rather than directly to a queue. The exchange uses the exchange type, routing key, and/or headers to select target queues. A message can be routed to one queue, multiple queues, or no queue, depending on the topology.

~~~mermaid
flowchart LR
    P[Producer / Spring Modulith adapter] -->|publish message| E[Exchange]
    E -->|binding + routing rule| Q1[Queue A]
    E -->|binding + routing rule| Q2[Queue B]
    Q1 --> C1[Consumer A]
    Q2 --> C2[Consumer B]
~~~

This decouples the producer from the specific list of consumers. The producer knows the message contract and exchange/routing convention; the topology determines which queues receive the message. When adding a new consumer, you can add a queue and binding without changing the producer if the event contract and routing convention are already stable.

## 2. Distinguishing application events and integration messages

In Spring Modulith, an application event is a communication mechanism between modules within the same application. An event typically describes a business event that has occurred, such as OrderPlaced or PaymentCaptured. The Event Publication Registry can track publications to each internal listener and support recovering incomplete publications.

An integration message is a contract published across process boundaries. It needs to be stable, versioned, and contain only the data that external consumers are permitted to use. You should not directly send JPA entities or internal classes whose structure changes with implementation details.

Example:

~~~java
public record OrderPlaced(
        UUID orderId,
        Instant occurredAt
) {}

public record OrderPlacedIntegrationV1(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        UUID correlationId
) {}
~~~

OrderPlaced can be an internal event used within a module or between modules. OrderPlacedIntegrationV1 is an external contract with a clearly defined event ID, correlation ID, and schema version.

An adapter converts from the internal event to the integration message:

~~~java
@Component
class OrderEventMapper {

    OrderPlacedIntegrationV1 toIntegrationEvent(
            OrderPlaced event,
            UUID eventId,
            UUID correlationId
    ) {
        return new OrderPlacedIntegrationV1(
                eventId,
                event.orderId(),
                event.occurredAt(),
                correlationId
        );
    }
}
~~~

In practice, the internal event may already contain eventId and correlationId. In that case, the adapter preserves these identifiers. Do not generate a new event ID on every retry or replay because consumers need a stable identifier to deduplicate.

## 3. Exchange, queue, binding, and routing key

### 3.1. Exchange types

RabbitMQ provides several common exchange types:

| Exchange type | Routing rule | Use case |
|---|---|---|
| Direct | Routing key must match the binding key exactly | Routing by event type or fixed destination |
| Topic | Routing key is matched by segments, supporting wildcards | Routing by domain, event type, or business area |
| Fanout | Broadcasts to all bound queues | Broadcasting notifications to multiple consumers without filtering by routing key |
| Headers | Matches on message headers and binding arguments | Routing based on metadata instead of routing key |

With a topic exchange, routing keys usually consist of dot-separated segments, for example:

- order.placed
- order.cancelled
- payment.captured
- inventory.reserved

The wildcard * matches exactly one segment; # matches zero or more segments. A binding of order.* receives order.placed and order.cancelled, but does not receive order.payment.failed. A binding of order.# can receive deeper routing keys.

Choose the exchange type based on the routing rules that consumers need. Do not create a separate exchange for each consumer if consumers only need to filter different event types within the same domain.

### 3.2. Queues and bindings

A queue is where messages wait for consumers. Queues can be durable or transient. For business messages that must survive restarts, a durable queue along with persistent messages and appropriate broker durability configuration are typically required.

A binding defines how messages from an exchange enter a queue. An exchange can bind to multiple queues; a queue can also bind from multiple exchanges. When a message matches multiple bindings, the queue receives messages according to RabbitMQ's topology and semantics.

A routing key is not a Kafka partition key. RabbitMQ uses exchanges and bindings to route messages to queues; parallel consumer processing, ordering, and redelivery depend on queue type, consumer concurrency, prefetch, and acknowledgement.

### 3.3. Order topology example

A topic exchange can route order events to an inventory queue and a notification queue:

~~~text
Exchange: business.events (topic)

Queue: inventory.order-events
Binding: order.placed

Queue: notification.order-events
Binding: order.#

Producer:
exchange = business.events
routingKey = order.placed
~~~

When OrderPlaced is published, both queues receive a copy of the message according to their respective bindings. The inventory consumer reserves stock; the notification consumer sends a confirmation to the customer. Each queue has its own state, retries, and acknowledgements. One failing consumer does not prevent the other consumer from continuing to process messages received in its queue.

## 4. Declaring topology with Spring AMQP

Spring AMQP provides abstractions such as Exchange, Queue, Binding, RabbitTemplate, and @RabbitListener. With Spring Boot, topology beans can be declared in the application configuration so that RabbitAdmin automatically declares them on the broker upon connection.

Example:

~~~java
@Configuration
class OrderRabbitTopology {

    @Bean
    TopicExchange businessEventsExchange() {
        return new TopicExchange(
                "business.events",
                true,
                false
        );
    }

    @Bean
    Queue inventoryOrderEventsQueue() {
        return QueueBuilder
                .durable("inventory.order-events")
                .build();
    }

    @Bean
    Queue notificationOrderEventsQueue() {
        return QueueBuilder
                .durable("notification.order-events")
                .build();
    }

    @Bean
    Binding inventoryOrderBinding(
            Queue inventoryOrderEventsQueue,
            TopicExchange businessEventsExchange
    ) {
        return BindingBuilder
                .bind(inventoryOrderEventsQueue)
                .to(businessEventsExchange)
                .with("order.placed");
    }

    @Bean
    Binding notificationOrderBinding(
            Queue notificationOrderEventsQueue,
            TopicExchange businessEventsExchange
    ) {
        return BindingBuilder
                .bind(notificationOrderEventsQueue)
                .to(businessEventsExchange)
                .with("order.#");
    }
}
~~~

This example illustrates two queues sharing one exchange. In a real application, you should give beans clear names and separate topology by bounded context or adapter to avoid relying on generic bean names like queue/exchange when multiple modules exist.

Topology must be managed consistently across environments. If a queue already exists with different parameters, the broker may reject re-declaration. Changes such as queue type, durability, or arguments require a planned migration; do not arbitrarily delete production queues just to let the application re-declare them.

## 5. Message format and event contract

A message must have sufficient payload and metadata for consumers to understand, validate, and trace it.

Useful fields:

| Field | Purpose |
|---|---|
| eventId | Stable identifier for deduplication |
| eventType | Event type, e.g., OrderPlaced |
| schemaVersion | Payload structure version |
| occurredAt | Timestamp when the event occurred |
| aggregateId | Identifier of the business object |
| correlationId | Links steps of a workflow |
| causationId | Event/command that led to the current event |
| tenantId | Business partitioning if the system is multi-tenant |

Metadata can be placed in a payload envelope or in AMQP message headers. Choose a consistent convention and document which fields are required. Do not force consumers to guess the event type from the queue name or JSON structure.

Example JSON payload:

~~~json
{
  "eventId": "6f0f0d90-93b5-4a61-a6d8-2d8b9fcd1b8d",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T10:00:00Z",
  "aggregateId": "8c1f7b1b-5b70-4f6a-a5d4-6fca2f5c8d77",
  "correlationId": "a8c7b9d0-9a8e-4a17-bc11-9a7a4b2d6e31",
  "payload": {
    "orderId": "8c1f7b1b-5b70-4f6a-a5d4-6fca2f5c8d77"
  }
}
~~~

Do not include secrets, tokens, unnecessary personal data, or the entire aggregate in a message. Consumers need enough data to fulfill the contract; other data can be queried via controlled APIs if the architecture allows.

### 5.1. JSON message converter

Spring AMQP can use a message converter to convert Java objects to JSON and vice versa. Example configuring a Jackson converter:

~~~java
@Configuration
class RabbitMessageConfiguration {

    @Bean
    MessageConverter rabbitMessageConverter(
            ObjectMapper objectMapper
    ) {
        return new Jackson2JsonMessageConverter(objectMapper);
    }
}
~~~

Producers and consumers need to agree on content type, type metadata, and class mapping. In a multi-service environment, avoid requiring consumers to deserialize a Java class located in the producer's package. Use independent DTOs/contracts and configure type mappings or converters according to the published schema.

Class names, Java packages, and internal entity structures should not become mandatory contracts for external systems. When changing a schema, add versioning and a backward-compatibility strategy; do not silently change the type or meaning of fields currently used by consumers.

## 6. Publishing messages with RabbitTemplate

RabbitTemplate is the common abstraction for sending messages to an exchange with a routing key.

~~~java
@Component
@RequiredArgsConstructor
class RabbitOrderEventPublisher {

    private final RabbitTemplate rabbitTemplate;

    public void publish(OrderPlacedIntegrationV1 event) {
        rabbitTemplate.convertAndSend(
                "business.events",
                "order.placed",
                event,
                message -> {
                    MessageProperties properties =
                            message.getMessageProperties();

                    properties.setMessageId(
                            event.eventId().toString()
                    );
                    properties.setContentType(
                            MessageProperties.CONTENT_TYPE_JSON
                    );
                    properties.setHeader("schemaVersion", 1);
                    properties.setHeader(
                            "correlationId",
                            event.correlationId().toString()
                    );

                    return message;
                }
        );
    }
}
~~~

Message ID and correlation headers aid observability and deduplication. If metadata is already placed in the envelope, some fields can be duplicated in AMQP headers for routing, tracing, or broker tooling; they must be kept in sync.

Calling convertAndSend does not by itself prove the broker has stored the message. For critical flows, publisher confirms must be configured and confirm results handled. If mandatory publishing and publisher returns are enabled, the application can also detect messages that were not routed to any queue. Confirm ACKs and returned messages are two signals that must be evaluated together: the broker can confirm a publish while the message was not routed as intended.

## 7. Receiving messages with @RabbitListener

Consumers can use @RabbitListener to register a method to receive messages from a queue:

~~~java
@Component
@RequiredArgsConstructor
class InventoryOrderEventsListener {

    private final InventoryApplicationService inventory;

    @RabbitListener(queues = "inventory.order-events")
    public void on(OrderPlacedIntegrationV1 event) {
        inventory.reserveFor(
                event.orderId(),
                event.eventId()
        );
    }
}
~~~

The listener container manages message reception and acknowledgement according to configuration. With the AUTO mode commonly used in Spring AMQP, the container acks when the listener finishes normally; exceptions are handled according to the error handler and retry/requeue policy. You must understand the actual configuration rather than assuming every exception sends the message to a dead-letter queue.

Consumer business logic should reside in a service with transactions and idempotency:

~~~java
@Service
@RequiredArgsConstructor
class InventoryApplicationService {

    private final ProcessedEventRepository processedEvents;
    private final InventoryRepository inventory;

    @Transactional
    public void reserveFor(UUID orderId, UUID eventId) {
        boolean firstDelivery = processedEvents.tryRegister(
                "inventory",
                eventId
        );

        if (!firstDelivery) {
            return;
        }

        inventory.reserveFor(orderId);
    }
}
~~~

Registering the event ID must rely on a unique constraint and occur in the same transaction as the inventory update. If the listener is invoked again after the DB has committed but before the broker received the ack, the redelivery will be deduplicated.

## 8. Combining Spring Modulith internal events with RabbitMQ

### 8.1. Keeping module boundaries

Business modules should not depend directly on RabbitTemplate or RabbitMQ queue names. A module publishes an application event; an adapter at the integration layer converts the event into an external message.

~~~mermaid
flowchart LR
    A[Order module] --> B[OrderPlaced application event]
    B --> C[Internal module listeners]
    B --> D[Integration adapter]
    D --> E[AMQP message]
    E --> F[RabbitMQ exchange]
    F --> G[Consumer queues]
~~~

This organization keeps business modules focused on domain events and allows replacing the broker without changing business logic. The adapter is responsible for event mapping, routing keys, headers, serialization, and transport error handling.

### 8.2. Direct sending after commit and its limitations

You can use @ApplicationModuleListener to invoke the adapter after the business transaction commits. However, invoking a listener after commit does not automatically create an atomic commit between the database and RabbitMQ. If the application stops after the DB commit but before publishing, the message may not be sent. If RabbitTemplate returns before the publisher confirm completes, the listener may be considered complete before the broker confirms.

For best-effort notifications, this limitation may be acceptable with added metrics/alerts. For integration events that must not be lost, use a transactional outbox or an externalization mechanism with persistence/retry supported by the Spring Modulith version in use.

### 8.3. Writing to the outbox in the same business transaction

In a transactional outbox, the service writes aggregate data and the outbox record in the same transaction. The outbox record stores the payload, exchange, and routing key to send.

~~~java
@Transactional
public UUID place(PlaceOrderCommand command) {
    Order order = orders.place(command);

    OrderPlacedIntegrationV1 event =
            new OrderPlacedIntegrationV1(
                    UUID.randomUUID(),
                    order.getId(),
                    clock.instant(),
                    command.correlationId()
            );

    ordersRepository.save(order);

    outbox.append(
            event.eventId(),
            "business.events",
            "order.placed",
            event
    );

    events.publishEvent(
            new OrderPlaced(order.getId(), event.occurredAt())
    );

    return order.getId();
}
~~~

The outbox repository must use the same database transaction manager as the business data. When the transaction rolls back, both the aggregate and the outbox record roll back. When it commits, the relay can send the record even if the process stops afterward.

The relay claims records in a short transaction, sends to RabbitMQ outside the transaction, waits for the publisher confirm, and checks for returned messages if mandatory routing is enabled. Only after a successful confirm and no routing error does the relay mark the record SENT. If the outcome is unknown or the relay stops before updating to SENT, the record may be re-sent; consumers must be idempotent.

Spring Modulith has a mechanism to track internal publications via the Event Publication Registry. Some versions and configurations provide the ability to externalize events through the corresponding integration module. When choosing a built-in externalization mechanism, verify the artifact, API, persistence, and confirm semantics of the exact version; do not assume that listener completion means the broker has processed the message.

## 9. Reliability: durability, confirms, and acknowledgements

RabbitMQ reliability depends on multiple layers:

- Exchange and queue topology are declared properly.
- Queues have appropriate durability.
- Messages are published with persistent delivery mode when needed.
- The broker is configured with appropriate replication, such as quorum queues for HA requirements.
- Producers use publisher confirms and detect unroutable messages.
- Consumers send acknowledgements after successful processing.
- Consumers are idempotent to tolerate redelivery.

A durable queue does not automatically make messages persistent. Persistent messages also do not replace publisher confirms. A publisher confirm does not prove the consumer has processed the message. A consumer ack does not guarantee that side effects outside the database transaction have completed.

For critical messages, evaluate these properties together. Actual durability depends on queue type, replica count, quorum health, and broker configuration; it cannot be inferred from a single durable flag alone.

## 10. Retries, dead-lettering, and poison messages

Consumer errors are typically divided into two groups:

- Transient errors: database timeouts, dependent service pauses, rate limits. Can be retried with backoff.
- Permanent errors: invalid payload, unsupported schema, data violating the contract. Should be quarantined or dead-lettered for investigation.

RabbitMQ supports dead-letter exchanges (DLX) to route rejected messages, messages whose TTL expired, or messages exceeding certain queue conditions to another destination for handling. A DLX can be declared via queue arguments or broker policies. Policies are often more convenient operationally because they can be changed without modifying queue declaration code.

A controlled retry flow:

1. The listener fails and the container applies the retry policy.
2. Retries occur with backoff and a maximum attempt limit.
3. If it still fails, the message is dead-lettered or moved to quarantine.
4. Operators inspect the event ID, last error, and schema version.
5. After fixing the root cause, replay messages within the approved scope.

Avoid infinite immediate requeue. Failing messages can loop continuously, hogging workers and impacting healthy messages. Dead-letter queues should be monitored as part of the business flow.

## 11. Ordering and concurrency in RabbitMQ

RabbitMQ does not have partitions the way Kafka does. A queue can have multiple consumers; when prefetch is greater than one or asynchronous processing is used, the business completion order may differ from the delivery order.

If per-aggregate ordering is needed, you can:

- Use a dedicated queue for the flow requiring ordering and a single consumer processing sequentially.
- Use routing keys and exchanges to split queues by business group, if the number of groups is clearly managed.
- Use an aggregate version/sequence on the consumer to detect stale or missing events.
- Limit prefetch and concurrency in line with ordering requirements.
- Use a per-aggregate serialization mechanism at the application layer.

Do not use a single queue with high concurrency and assume all events for the same aggregate will complete in order. You must check delivery order, redelivery, consumer concurrency, and transaction commits.

## 12. Observability and operations

Useful metrics:

**Producer and relay**
- Number of published messages, publisher confirm ACK/NACKs, and timeouts.
- Number of returned messages due to being unroutable.
- Age of the oldest PENDING outbox record.
- Retry counts and SENT/FAILED record counts.

**RabbitMQ**
- Queue depth, publish/ack rates, and unacked messages.
- Consumer count, consumer capacity, and channel errors.
- Redelivery rate, dead-letter rate, and queue availability.
- Memory/disk alarms, connection and channel churn.

**Consumer**
- Number of received, successfully processed, deduplicated, and failed events.
- Processing duration by event type.
- Number of in-flight messages and redelivery counts.
- Number of events quarantined due to schema or business errors.

Logs should include eventId, aggregateId, eventType, schemaVersion, exchange, routingKey, queue, correlationId, and consumer name. Do not log sensitive payloads. Use the correlation ID to link logs across the source module, relay, broker adapter, and consumer.

Set alerts on the oldest message age, continuously growing queue depth, confirm NACK/timeouts, redelivery rate, and DLQ growth. A queue with few messages where an old message goes unprocessed can indicate a more serious issue than a large queue that is steadily draining.

## 13. AMQP integration testing

Unit tests can verify mappers, routing keys, and envelope construction logic. Integration tests with RabbitMQ should verify topology, converters, routing, and acknowledgements.

| Scenario | What to verify |
|---|---|
| Publish valid event | Message reaches the right queue according to bindings |
| Unmatched routing key | Message is returned or handled according to unroutable policy |
| Consumer succeeds | Listener finishes and message is acked per configuration |
| Consumer throws exception | Retry/requeue/DLX behaves according to policy |
| Un-deserializable message | Quarantined or dead-lettered, not retried infinitely |
| Producer timeout after broker receipt | Retry does not create duplicate side effects |
| Relay stops after confirm, before marking SENT | Message can be resent and consumer deduplicates |
| Queue/binding changes | Topology is declared/migrated properly |
| Consumer restart | Unacked messages are redelivered |
| Older event schema version | Consumer supports or rejects in a controlled manner |
| Two consumers on the same queue | Concurrency and ordering match requirements |

Tests must verify actual failure windows. Merely mocking RabbitTemplate and verifying convertAndSend was called does not prove the broker received, routed properly, or the consumer acked.

## 14. Common design pitfalls

**Business modules depending on RabbitTemplate.** Domain logic becomes coupled to the broker and topology. Use application events and adapters at the integration boundary.

**Sending entities directly as payloads.** Consumers become coupled to internal persistence structures. Use versioned integration DTOs.

**Using routing keys like partition keys.** RabbitMQ routes through exchanges/bindings; ordering depends on queues and consumers. Understand the broker's semantics accurately.

**Treating convertAndSend as a successful publish.** Publisher confirms and handling returned messages when routing is mandatory are required.

**Treating a publisher confirm as a consumer ack.** A confirm only verifies the broker handled the publish per its semantics. Consumers need separate acknowledgements.

**Sending directly after commit for events that must not be lost.** Events can be lost in the post-commit window. Use an outbox or durable externalization.

**Acking before committing side effects.** The message may be removed from the queue even if the database rolls back. Commit business changes before acking.

**Infinite retries without backoff.** Poison messages can clog the queue. Use bounded retries and DLX.

**Non-idempotent consumers.** Redelivery is normal behavior. Deduplicate by event ID in the same transaction as the side effect.

## 15. Workflow for designing an AMQP adapter

When integrating a Spring Modulith module with RabbitMQ, follow this sequence:

1. Identify the business event and an independent integration contract.
2. Identify the required consumers, exchanges, queues, and bindings.
3. Choose the exchange type and routing convention based on routing needs.
4. Declare durable topology and an appropriate message converter.
5. Write the publish adapter, adding event ID, schema version, and correlation metadata.
6. Configure publisher confirms, mandatory returns, and send error handling.
7. Write the listener with clear transactions and idempotency.
8. Choose retry, dead-letter, and replay procedures.
9. If the event must not be lost, write to an outbox in the same transaction and only mark SENT after confirm.
10. Test routing, acks, redelivery, duplicates, and restarts with RabbitMQ.

Spring Modulith manages module boundaries and internal publications; Spring AMQP provides abstractions for communicating with RabbitMQ. The adapter connects the two layers with a clear integration contract. When topology, publisher confirms, consumer acknowledgements, outbox, and idempotency are designed together, events can cross process boundaries with resilience and observability aligned to business requirements.
