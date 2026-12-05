# Exchanges in RabbitMQ and Spring Modulith

In AMQP, a producer sends messages to an **exchange**. The exchange receives the message, reads the routing key and declared bindings, and routes the message to one or more matching queues. Consumers read messages from queues; they do not read directly from exchanges. Thus, the exchange is the entry point of the routing flow, while the queue is where messages are stored awaiting consumer processing.

When using Spring Modulith to externalize application events via RabbitMQ, the target value in `@Externalized` specifies the exchange, while the routing key part determines how the exchange selects queues. Understanding these two concepts clearly helps design AMQP topologies around bounded contexts, distribute an event to the right consumer groups, and avoid situations where the producer publishes successfully but messages never reach any queue.

## 1. Where does the exchange sit in the AMQP model?

An AMQP topology typically has four components:

- **Producer:** the application that creates and sends messages.
- **Exchange:** receives messages and applies routing rules.
- **Binding:** a rule connecting an exchange to a queue (or another exchange), optionally containing a binding key and arguments.
- **Queue:** stores routed messages for consumers to receive and process.

```mermaid
flowchart LR
    P[Producer / Spring Modulith] -->|publish message + routing key| X[Exchange]
    X -->|binding key: order.completed| Q1[Shipping queue]
    X -->|binding pattern: order.#| Q2[Analytics queue]
    X -->|binding key: order.completed| Q3[Billing queue]
    Q1 --> C1[Shipping consumer]
    Q2 --> C2[Analytics consumer]
    Q3 --> C3[Billing consumer]
```

For example, the order module publishes an `OrderCompleted` event to the `orders.events` exchange with routing key `order.completed`. The shipping queue and billing queue can both bind to the exchange with key `order.completed`, so each queue receives a copy of the message. An analytics queue can bind with pattern `order.#` to receive multiple types of order-related events.

An exchange is not where consumers pull messages from, and the exchange itself does not act as a message store. If no binding matches, a message can become unroutable. Durable storage resides in the queue and messages published with the appropriate delivery mode, according to broker configuration.

## 2. Bindings and routing keys

A binding is a rule connecting an exchange to a receiving target. For queue bindings, this rule tells RabbitMQ which messages are delivered to the queue. A binding can include:

- Source exchange name.
- Target queue or exchange name.
- Binding key (if the exchange type uses routing keys).
- Arguments (for example, conditions for a headers exchange).

A routing key is the value the producer attaches to a message when publishing. A binding key is the value or pattern declared on the binding. The exchange compares the two values according to the exchange type's algorithm.

Example with a direct exchange:

| Component | Value |
| --- | --- |
| Exchange | `orders.direct` |
| Queue | `shipping.order-completed` |
| Binding key | `order.completed` |
| Message routing key | `order.completed` |
| Result | Message is routed to the queue |

If the producer sends routing key `order.cancelled`, the binding above does not match. If multiple queues share the same binding key, a direct exchange can route the message to all matching queues, not just a single queue.

## 3. Four common exchange types

RabbitMQ provides four standard commonly used exchange types: `direct`, `topic`, `fanout`, and `headers`. The exchange type determines how bindings are used for routing.

### Direct exchange

A direct exchange routes a message when the message's routing key matches the queue's binding key exactly. This is suitable when you want to route by event name or a fixed task group.

Example:

```text
Exchange: orders.direct

Queue shipping.order-completed
  binding key: order.completed

Queue billing.order-completed
  binding key: order.completed

Queue order-cancelled
  binding key: order.cancelled
```

Messages with routing key `order.completed` will go to the first two queues. Messages with key `order.cancelled` will go to the third queue. If multiple queues bind with the same key, each queue receives its own copy.

### Topic exchange

A topic exchange matches routing keys by dot-separated (`.`) segments. Binding keys can use two wildcards:

- `*` matches exactly one segment.
- `#` matches zero or more segments.

Example with exchange `orders.events`:

| Queue | Binding pattern | Messages received |
| --- | --- | --- |
| `shipping.events` | `order.completed` | Only `order.completed` |
| `order.lifecycle` | `order.*` | `order.created`, `order.completed`, `order.cancelled` |
| `all.order.events` | `order.#` | `order`, `order.completed`, `order.item.added` |
| `all.completed` | `#.completed` | Keys ending with the `completed` segment |

Topic exchanges fit well when there are many event types following a hierarchical naming convention. For example, `order.completed`, `order.cancelled`, `payment.authorized`, and `payment.failed`. Consumers can subscribe to a broad pattern or a specific event without the producer needing to know the list of consumers.

### Fanout exchange

A fanout exchange ignores the routing key and sends a copy of the message to every queue bound to the exchange. It is suitable for broadcasting, such as sending an event to audit, analytics, and notification systems simultaneously.

```text
Exchange: platform.events (fanout)

Queue audit.events       <- receives every message
Queue analytics.events   <- receives every message
Queue notification.events <- receives every message
```

A fanout exchange does not filter by event type. If each consumer only needs a small subset of events, consider a topic exchange or splitting exchanges by bounded context to avoid sending excessive unnecessary messages.

### Headers exchange

A headers exchange routes based on message headers and binding arguments rather than routing keys. A binding can declare headers to match and an `x-match` mode:

- `all`: every declared header must match.
- `any`: only one declared header needs to match.

For example, a queue only receives messages with `event-category=order` and `region=apac`. A headers exchange is useful when routing conditions are based on metadata; if you only need to classify by event name, direct or topic exchanges are usually easier to read.

### Choosing an exchange type

| Need | Exchange type to consider | Reason |
| --- | --- | --- |
| Routing by exact key | Direct | Simple rules, easy to inspect |
| Routing by event group and wildcards | Topic | Supports segment-based patterns |
| Broadcasting the same message to all independent consumers | Fanout | Broadcasts, ignores routing key |
| Routing based on header metadata | Headers | Conditions based on headers and `x-match` |

No exchange type creates queues automatically. Producers and consumers still need to agree on topology, bindings, and broker storage policies.

## 4. Default exchange

RabbitMQ has a special default exchange with an empty name (`""`) and type `direct`. When a queue is created, RabbitMQ automatically binds that queue to the default exchange using the queue name as the routing key. Therefore, a producer can publish directly to a queue by sending to the empty exchange and setting the routing key to the queue name.

AMQP example:

```text
exchange    = ""
routing key = "shipping.order-completed"
```

The message is routed to queue `shipping.order-completed` via the default binding. This mechanism is convenient for sending to a specific queue, but it does not replace named exchange topologies when flexible routing to multiple queues is needed. For event integration, a named exchange usually expresses boundaries and routing rules more clearly.

## 5. What properties do exchanges and queues have?

When declaring an exchange, important properties include:

- **Name:** unique name within a virtual host.
- **Type:** `direct`, `topic`, `fanout`, `headers`, or an exchange type provided by a plugin.
- **Durable:** whether the exchange is preserved across broker restarts.
- **Auto-delete:** whether the exchange is deleted when the last binding is removed.
- **Internal:** the exchange is only used for internal routing from another exchange and does not accept direct publishes from clients.
- **Arguments:** extended parameters such as alternate exchange or exchange-type-specific features.

Queues have their own properties such as durable, exclusive, auto-delete, TTL, length limits, dead-letter exchange, and queue type. It is important to distinguish the durability of each component:

| Configuration | Meaning |
| --- | --- |
| Durable exchange | Exchange metadata survives broker restarts |
| Durable queue | Queue is recovered after broker restarts |
| Persistent message | Message is published with persistent delivery mode so the broker can store it durably per queue policy |
| Replicated/quorum queue | Queue has replication and fault tolerance according to the queue type's semantics |

A durable exchange does not store messages. For messages to survive restarts, you need an appropriate queue and to publish persistent messages; for high availability requirements, choose the appropriate queue type and replication policy. End-to-end durability also depends on acknowledgements, publisher confirms, broker storage, and consumer acknowledgements.

## 6. Declaring exchanges, queues, and bindings with Spring AMQP

Spring AMQP provides the `Exchange`, `Queue`, and `Binding` abstractions. You can declare them as Spring beans so that `RabbitAdmin` automatically creates the topology on the broker when a connection is established.

Example using a topic exchange:

```java
@Configuration
class OrderRabbitTopology {

    @Bean
    TopicExchange orderEventsExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue shippingOrderEventsQueue() {
        return QueueBuilder.durable("shipping.order-events").build();
    }

    @Bean
    Binding shippingOrderCompletedBinding(
            Queue shippingOrderEventsQueue,
            TopicExchange orderEventsExchange
    ) {
        return BindingBuilder
                .bind(shippingOrderEventsQueue)
                .to(orderEventsExchange)
                .with("order.completed");
    }
}
```

In this example, the `orders.events` exchange is durable and not auto-delete. The `shipping.order-events` queue is durable. The binding only routes messages with routing key `order.completed` to that queue.

When there are multiple queues or bindings, you can declare separate beans or group `Declarable` objects into `Declarables`. Example:

```java
@Configuration
class OrderEventBindings {

    @Bean
    Declarables orderEventTopology() {
        TopicExchange exchange = new TopicExchange("orders.events", true, false);

        Queue shipping = QueueBuilder.durable("shipping.order-events").build();
        Queue analytics = QueueBuilder.durable("analytics.order-events").build();

        return new Declarables(
                exchange,
                shipping,
                analytics,
                BindingBuilder.bind(shipping).to(exchange).with("order.completed"),
                BindingBuilder.bind(analytics).to(exchange).with("order.#")
        );
    }
}
```

When `RabbitAdmin` is configured and auto-declaration is enabled, topology beans are declared on the broker upon connection establishment, including connection recovery attempts per Spring AMQP's mechanism. In multi-broker environments or where topology is managed by operations teams, clearly configure which admin is allowed to declare which objects.

### Declaring topology outside the application

It is not mandatory for the application to create exchanges and queues itself. Some organizations manage topology using Terraform, Ansible, Helm, RabbitMQ definitions, or separate operational pipelines. In that case, the application only needs to know the agreed-upon exchange name and routing keys; declaration permissions can be restricted to prevent applications from accidentally altering shared topology.

What matters is that exchanges, queues, and bindings exist before producers publish events and consumers start receiving messages. Topology should be managed as part of the integration contract, with versioning and safe change procedures.

## 7. Externalizing events to an exchange with Spring Modulith

Spring Modulith supports externalization over AMQP via the `spring-modulith-events-amqp` artifact, using Spring AMQP to interact with the broker. The application needs to declare the Spring Rabbit dependency matching the environment, such as `spring-boot-starter-amqp` in a Spring Boot application using RabbitMQ.

Dependency example:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-events-amqp</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Manage the Spring Modulith version through a BOM compatible with the project's Spring Boot version. Specific dependencies must match the version line in use.

Mark the event to externalize and specify the exchange and routing key using the `$target::$key` syntax in `@Externalized`:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders.events::order.completed")
public record OrderCompleted(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

With AMQP integration:

- `orders.events` is the routing target, used as the exchange name.
- `order.completed` is the routing key sent to the exchange.
- Bindings on the exchange decide which queues receive the message.

The publisher simply emits an application event:

```java
@Service
class OrderApplicationService {

    private final ApplicationEventPublisher events;
    private final OrderRepository orders;

    OrderApplicationService(
            ApplicationEventPublisher events,
            OrderRepository orders
    ) {
        this.events = events;
        this.orders = orders;
    }

    @Transactional
    public void complete(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.complete();

        events.publishEvent(new OrderCompleted(
                UUID.randomUUID(),
                order.getId(),
                Instant.now()
        ));
    }
}
```

In this example, Spring Modulith externalizes the event to exchange `orders.events` with routing key `order.completed`. The shipping queue receives the message because the binding matches. The analytics queue with binding `order.#` also receives that message. The producer does not need to know specific queues or the list of consumers.

The `$target::$key` value is Spring Modulith's routing configuration syntax. Both target and key can be expressed using SpEL against the event instance when dynamic routing is required. Example:

```java
@Externalized("orders.events::#{#this.orderType}")
public record OrderCompleted(
        UUID orderId,
        String orderType
) {}
```

Dynamic routing keys should be constrained to a valid set of values. Avoid taking arbitrary strings directly from external input as routing keys if doing so could send messages to unintended queues or create too many topology branches.

## 8. Exchanges and consumer responsibility boundaries

An exchange can route the same message to multiple queues. Each queue is an independent storage stream with its own consumers, processing speed, and retry policy.

For example, `OrderCompleted` is routed to:

- Shipping queue to create a shipment request.
- Billing queue to generate an invoice.
- Analytics queue to update metrics.

Three consumers can process the same event at different times. The producer does not need to wait for all three consumers to finish. If one consumer stops, messages in its queue can wait according to durability and retention policies, while the other consumers continue processing.

This is why you should use a separate queue for each independent consumer group. If multiple instances of the same consumer read from one queue, the broker typically distributes messages among instances according to the queue's consumer mechanism. If multiple independent systems bind to the same queue, they may compete for messages and each message is only processed by one consumer per queue distribution mechanics; this is not broadcasting.

To ensure each system receives a copy of the event, create a separate queue and bind each queue to the exchange. A fanout exchange or a topic/direct exchange with multiple matching bindings will route one copy to each queue.

## 9. Messages not routed to any queue

A message can be published to a valid exchange without matching any binding. In that case, the message is **unroutable**. This is a topology or routing error, distinct from a broker connection error.

Common causes:

- The producer uses the wrong exchange name.
- The routing key does not match any binding key or pattern.
- The queue has not been created or the binding has not been declared yet.
- The producer and consumer are connected to different virtual hosts.
- Topology changes have not been deployed in sync.

RabbitMQ can handle unroutable messages in various ways depending on publish flags and topology. If the producer does not request handling for unroutable messages, the message may be dropped. You can use publisher returns/mandatory publishing to receive notifications when a message is not routed to any queue, or configure an alternate exchange to forward unmatched messages to a fallback exchange.

### Alternate exchange

An alternate exchange is a fallback exchange configured on the primary exchange. When the primary exchange cannot route a message to a suitable destination, RabbitMQ tries to route the message through the alternate exchange. This approach is useful for collecting messages without matching bindings or supporting topology changes.

Topology example:

```text
orders.events (topic)
  alternate-exchange: orders.unrouted
  binding: order.completed -> shipping.order-events

orders.unrouted (fanout)
  binding: all -> orders.unrouted.messages
```

An alternate exchange handles unroutable situations at the exchange level. It differs from a dead-letter exchange (DLX), which is typically configured on a queue to receive messages dead-lettered due to rejection, TTL expiration, or queue limit violations. Both mechanisms can coexist, solving different scenarios.

## 10. Durability, publisher confirms, and acknowledgements

For events to pass reliably through the broker, you must consider the producer, exchange, queue, and consumer.

- **Durable exchange:** preserves exchange metadata across restarts.
- **Durable queue:** preserves queue declarations across restarts.
- **Persistent message:** marks messages to be stored durably per broker semantics.
- **Publisher confirm:** the producer receives confirmation from the broker about the publish operation per the AMQP mechanism.
- **Consumer acknowledgement:** the consumer confirms the message has been processed so the broker can remove it from the queue per the corresponding semantics.

A publisher confirm does not mean the consumer has processed the message successfully. A consumer acknowledgement also does not replace a publisher confirm. The two signals sit at two different stages.

With Spring Modulith, the Event Publication Registry tracks externalization and allows resubmitting incomplete publications via the corresponding API. This helps recover when broker interaction fails. You must configure a persistent registry and verify the adapter, publisher confirms, and transaction behavior of the version in use. Do not assume the `@Externalized` annotation creates exactly-once delivery across the database, broker, and consumer.

When the broker has received a message but the producer loses connection before receiving the confirm, the producer may resend it. Consumers therefore need to be idempotent, for example recording `eventId` in an inbox table with a unique constraint in the same transaction as internal business state changes.

## 11. Testing exchange topology

Testing that a publisher method was called does not prove messages reach the right queue. You must verify topology and routing against a real broker or an isolated integration environment.

Scenarios to verify:

| Scenario | Expected result |
| --- | --- |
| Direct exchange, matching key | Message reaches the queue whose binding key equals the routing key |
| Direct exchange, non-matching key | Message does not reach that queue; unroutable mechanism is observed per config |
| Topic exchange, `order.*` | Receives `order.created` and `order.completed`, not `order.item.added` |
| Topic exchange, `order.#` | Receives routing keys starting with `order` per segment rules |
| Fanout exchange | Every bound queue receives a copy |
| Headers exchange | Only queues whose binding arguments match `x-match` receive the message |
| Multiple queues | Each independent queue receives a copy according to its binding |
| Exchange does not exist | Publish is rejected per protocol; error is observed |
| Queue/binding not yet created | Message may be unroutable; warnings and alternate exchange/return work if configured |
| Broker restart | Durable topology is declared/restored per configuration |
| Duplicate consumer processing | Idempotency prevents duplicate business side effects |

You can use Testcontainers or a broker integration environment to verify real exchanges, queues, bindings, and listeners. Unit tests with mocks are only suited for verifying routing key construction logic or event selection, not for verifying the broker's routing algorithm.

## 12. Observing exchanges and topology

When operating RabbitMQ, you should monitor:

- List of exchanges, exchange types, durability, and arguments.
- Binding counts and routing keys/patterns of each exchange.
- Queue depth, consumer count, and message publish/deliver/ack rates.
- Unroutable message counts and publisher return results.
- Message counts routed via alternate exchanges or dead-letter exchanges.
- Connection/channel errors and topology declaration failures.
- Incomplete publications in the application's Event Publication Registry.

The RabbitMQ Management UI and broker metrics help inspect exchanges, queues, bindings, and message flows. Application logs should include event type, `eventId`, exchange, routing key, and correlation ID. Do not log credentials or full payloads containing sensitive data.

A warning sign to watch for is when the producer publishes successfully but queue depth does not increase. In that case, check bindings and routing keys, not just connection status. If exchange declaration fails because an exchange with the same name already exists with incompatible type or properties, align the topology rather than repeatedly restarting the producer.

## 13. Common design pitfalls

| Pitfall | Consequence | Resolution |
| --- | --- | --- |
| Thinking exchanges store messages | Confusion over why messages are not retained when no queue exists | Use queues to store messages; exchanges only route |
| Publishing to an exchange without creating bindings | Messages reach no consumer | Declare and test bindings |
| Using a direct exchange while expecting wildcards | Routing keys fail to match patterns | Choose a topic exchange when `*` or `#` is needed |
| Using fanout when filtering by event type is needed | Consumers receive many unnecessary messages | Choose topic/direct or separate exchanges |
| Multiple independent consumers sharing one queue expecting broadcast | Consumers compete for messages | Create a separate queue for each consumer group |
| Only declaring a durable exchange | Messages can still be lost because queues/messages are not durable | Configure durable queues, persistent messages, and appropriate confirms |
| Not handling unroutable messages | Messages may be dropped without the producer noticing | Mandatory/returns or alternate exchange |
| Allowing applications to declare topology uncontrollably | Conflicting declarations or unintended changes to shared topology | Manage topology intentionally with proper permissions |
| Changing exchange type or durability on an existing exchange | Broker rejects incompatible declaration | Perform a planned topology migration |
| Treating publisher confirm as consumer acknowledgement | Misunderstanding processing state on the receiving system | Track producer confirms and consumer acks separately |

## 14. Workflow for designing an event exchange

When designing a Spring Modulith externalization flow via RabbitMQ, follow this sequence:

1. Identify the bounded context and consumer groups that need to receive the event.
2. Choose a named exchange representing the integration scope, e.g., `orders.events`.
3. Select the exchange type based on routing needs: direct, topic, fanout, or headers.
4. Establish routing key conventions by event name or business group, e.g., `order.completed`.
5. Create a dedicated queue for each independent consumer group.
6. Declare bindings and define unroutable/alternate exchange policies.
7. Annotate the event with `@Externalized("exchange::routing-key")`.
8. Configure `spring-modulith-events-amqp`, Spring Rabbit, and appropriate broker connections.
9. Choose durability, publisher confirms, queue type, message persistence, and consumer acknowledgement per requirements.
10. Test routing, restarts, unmatched bindings, retries, and consumer idempotency.
11. Monitor queue depth, unroutable rate, incomplete publications, and topology errors.

Exchanges are the routing hub of RabbitMQ. When exchange types, routing keys, and bindings are clearly designed, Spring Modulith can externalize application events to the right exchange without the publisher needing to know specific queues or consumers. Each consumer maintains its own queue and processing lifecycle, enabling systems to receive the same event independently, scalably, and operationally cleanly.

## References

- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring AMQP – AMQP Abstractions](https://docs.spring.io/spring-amqp/reference/4.2/amqp/abstractions.html)
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ – AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ – Alternate Exchanges](https://www.rabbitmq.com/docs/ae)
