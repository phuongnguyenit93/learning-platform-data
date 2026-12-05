# Bindings and Routing Keys

*Routing application events to queues with RabbitMQ and AMQP*

When a Spring Modulith application sends an application event out to RabbitMQ, the broker needs to know which queue will receive that message. RabbitMQ accomplishes this via **exchanges**, **bindings**, and **routing keys**. The producer sends a message to an exchange with a routing key; a binding connects an exchange to a queue and specifies which messages are routed into that queue.

These three components decouple event emission from consumption structure. The business module simply publishes a meaningful event; the AMQP adapter translates the event into a message; and RabbitMQ topology determines which queues receive the message. As a result, consumer groups can be added or routing changed without forcing business services to know individual queue names.

## 1. Roles of exchanges, bindings, and routing keys

In AMQP 0-9-1, producers publish messages to an exchange. Unlike a queue, an exchange does not store messages; it applies its exchange type and bindings to route messages to matching queues.

- **Exchange** is the entry point receiving messages from producers. The exchange type determines how routing keys or headers are evaluated.
- **Queue** stores messages waiting for consumers to receive and process.
- **Binding** is the link between an exchange and a queue, optionally with a binding key or binding conditions.
- **Routing key** is the string a producer attaches to a message when publishing. The exchange compares the routing key against bindings according to the exchange type's rules.
- **Binding key** is the value or pattern attached to a binding. With a direct exchange, it usually must match the routing key exactly; with a topic exchange, it is a pattern with wildcards.

For example, a producer sends `OrderCompleted` to exchange `orders.events` with routing key `orders.completed`. Both the billing queue and analytics queue can be bound with the same condition so each group receives an independent copy of the message.

```text
Producer
   |
   | message, routing key = orders.completed
   v
+--------------------------+
| Exchange: orders.events  |
+--------------------------+
       | binding: orders.completed
       +--------------------------> Queue: billing.order-completed
       |
       | binding: orders.completed
       +--------------------------> Queue: analytics.order-events
```

Bindings are declared on the broker or via management tools/configuration APIs. A producer does not automatically create a queue simply by setting a routing key; the exchange only routes to existing queues with matching bindings.

## 2. Direct exchange: exact match

A direct exchange forwards messages to queues whose binding key matches the routing key exactly. This is suitable when you want to route by a specific event type or destination.

Example:

| Routing key from producer | Queue binding key | Result |
|---|---|---|
| `orders.completed` | `orders.completed` | Match |
| `orders.cancelled` | `orders.completed` | No match |
| `orders.completed.eu` | `orders.completed` | No match |

An exchange can have multiple queues bound with the same key. In that case, the message is routed to all of those queues, each with its own consumption lifecycle. A direct exchange does not mean only one queue receives the message; it only defines exact matching.

## 3. Topic exchange: pattern-based routing

A topic exchange matches routing keys against pattern-based binding keys. Routing keys usually consist of dot-separated words, such as `orders.payment.failed`.

Two primary wildcards:

- `*` matches exactly one segment.
- `#` matches zero or more segments.

Example:

| Binding key | Routing key | Match? | Explanation |
|---|---|---|---|
| `orders.*` | `orders.completed` | Yes | `*` matches the `completed` segment |
| `orders.*` | `orders.payment.failed` | No | There are two segments after `orders` |
| `orders.#` | `orders.completed` | Yes | `#` matches one segment |
| `orders.#` | `orders.payment.failed` | Yes | `#` matches multiple segments |
| `*.completed` | `orders.completed` | Yes | Each wildcard matches one segment |
| `*.completed` | `eu.orders.completed` | No | There is an extra segment at the beginning |

Topic exchanges are well-suited when a system uses a hierarchical routing key convention. For example, `orders.completed`, `orders.cancelled`, `orders.payment.failed`; an audit queue can bind `orders.#`, while a billing queue binds only `orders.completed`.

Establish a consistent segment convention before creating bindings. If routing keys use dots inconsistently, patterns become hard to understand and may over-receive or miss messages. Do not put secrets or personal data into routing keys, as they often appear in management tools and broker logs.

## 4. Fanout and headers exchanges

**Fanout exchange** ignores routing keys and sends messages to every queue bound to the exchange. This model works well when all subscribed queues need the same notification, such as cache invalidation events or configuration updates.

**Headers exchange** inspects message headers instead of routing keys. Bindings can require all conditions to match (`x-match=all`) or just one condition (`x-match=any`). This model is useful when routing is based on structured metadata, though it is usually more complex than a topic exchange if you only need topic-based classification.

| Exchange type | Primary rule | When to use |
|---|---|---|
| Direct | Routing key equals binding key | Exact destination or event type names |
| Topic | Routing key matches `*` and `#` patterns | Hierarchical topics and multiple receiver groups |
| Fanout | Sends to all bound queues | Broadcasting notifications to all subscribers |
| Headers | Matches headers by conditions | Routing by multi-attribute metadata |

RabbitMQ also has an unnamed default exchange (`""`). This is a built-in direct exchange provided by the broker; every queue automatically has a binding whose routing key equals the queue name itself. Producers can publish to the default exchange using the queue name as the routing key to send directly to that queue. This is convenient for simple cases, though it makes producers aware of queue names and reduces decoupling between producers and topology.

## 5. Declaring topology with Spring AMQP

In Spring AMQP, exchanges, queues, and bindings can be declared as beans. The following example creates a topic exchange `orders.events`, a billing queue, and an audit queue:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersAmqpTopology {

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingOrderCompletedQueue() {
        return QueueBuilder.durable("billing.order-completed").build();
    }

    @Bean
    Queue auditOrdersQueue() {
        return QueueBuilder.durable("audit.orders").build();
    }

    @Bean
    Binding billingOrderCompletedBinding(
            Queue billingOrderCompletedQueue,
            TopicExchange ordersExchange) {
        return BindingBuilder.bind(billingOrderCompletedQueue)
            .to(ordersExchange)
            .with("orders.completed");
    }

    @Bean
    Binding auditOrdersBinding(
            Queue auditOrdersQueue,
            TopicExchange ordersExchange) {
        return BindingBuilder.bind(auditOrdersQueue)
            .to(ordersExchange)
            .with("orders.#");
    }
}
```

When topology is declared via Spring AMQP, configured components can be declared on the broker upon application startup, depending on `RabbitAdmin` configuration and the environment. Ensure the connection account has permissions to declare exchanges, queues, and bindings; in production environments, topology may also be managed via separate infrastructure workflows.

The two queues in the example are durable. Durability of queues and exchanges helps topology components survive broker restarts, but does not automatically guarantee every message is persisted. Producers must still configure appropriate message delivery modes, the broker must confirm publishes per desired semantics, and consumers must acknowledge at the right time.

## 6. Sending messages with routing keys

Spring AMQP provides `RabbitTemplate` to publish messages. The following example sends a payload to a chosen exchange and routing key:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderEventSender {

    private final RabbitTemplate rabbitTemplate;

    OrderEventSender(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void send(OrderCompleted event) {
        rabbitTemplate.convertAndSend(
            "orders.events",
            "orders.completed",
            event
        );
    }
}
```

`convertAndSend` uses the message converter configured on `RabbitTemplate` to convert the object into a message. For JSON, configure the corresponding converter and align schemas between producers and consumers. Include event ID, event type, content type, schema version, and correlation metadata in the payload or headers per the chosen contract.

The example above illustrates Spring AMQP directly. In a Spring Modulith application, business services typically emit application events and mark events for externalization with `@Externalized`; the AMQP adapter handles publishing. Configure integration so the externalization target maps to the desired exchange and routing key. Do not call `RabbitTemplate` directly inside business services if the goal is to keep the emitting module independent of RabbitMQ.

## 7. Consumers receiving messages from queues

Consumers subscribe to listen to a specific queue. Example:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BillingOrderConsumer {

    private final BillingService billingService;

    BillingOrderConsumer(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(queues = "billing.order-completed")
    void on(OrderCompleted event) {
        billingService.createInvoice(event.orderId());
    }
}
```

A queue can have multiple consumers competing to receive messages. RabbitMQ distributes messages to consumers based on load state and prefetch; an unacknowledged message can be redelivered if a channel or connection closes. If each business group needs its own copy, create a separate queue for that group and bind each queue to the exchange. Do not let multiple business groups share a single queue if all of them must receive every event.

## 8. Unsuccessful routing: mandatory, returns, and alternate exchanges

A message published to an exchange that matches no binding is called unroutable. By default, RabbitMQ may discard unrouted messages. Therefore, producers need a policy to detect and handle this scenario.

With the `mandatory` flag, the broker returns unroutable messages via the publisher return mechanism. Applications can configure a callback on `RabbitTemplate` to log, alert, or redirect handling. Publisher confirms and publisher returns address two distinct concerns:

- **Publisher confirm** indicates the broker processed the publish according to confirm mechanics; it does not prove the message entered the intended queue.
- **Publisher return** notifies that a mandatory message was not routed to any queue.

An alternate exchange can be configured as a fallback destination for messages that fail to match bindings on the primary exchange. The alternate exchange also needs appropriate bindings and a receiving queue; it does not replace monitoring and handling failed messages.

When designing a fallback, determine who is responsible for reviewing messages, retention duration, and how to replay them after fixing topology. Never silently drop messages just because of a typo in a routing key or an undeclared queue.

## 9. Durability, acknowledgements, retries, and dead-lettering

Proper routing is only part of reliable event delivery. You must coordinate topology durability, message persistence, publisher confirms, consumer acknowledgements, and retry policies.

- **Durable exchanges and queues:** topology survives broker restarts.
- **Persistent messages:** messages are marked for durable storage by the broker per broker configuration and semantics.
- **Publisher confirms:** producers receive confirmation that the broker processed the publish.
- **Consumer acknowledgement:** consumers report that a message was processed; only ack after business side effects have committed in the appropriate transaction.
- **Prefetch:** limits the number of unacknowledged messages the broker delivers ahead to a consumer, helping control load.
- **Dead-letter exchange (DLX):** receives messages rejected without requeue, expired by TTL, or exceeding queue limits per configuration.

Retries can be performed in the consumer, via retry queues with TTL and dead-letter routing, or through another application retry mechanism. Choose a policy with backoff, attempt limits, and alerts; avoid continuous requeuing without delay as it can create a hot loop.

RabbitMQ can redeliver messages in certain failure scenarios. Consumers must be idempotent. Save the processed `eventId` in the same transaction updating business data and use a unique constraint to prevent two workers from applying the same event concurrently. When calling external systems, pass an idempotency key or use a reconciliation process.

## 10. Connecting routing with Spring Modulith

In Spring Modulith, internal events describe business occurrences; `@Externalized` marks events that need to be forwarded externally and supplies a target identifier. The AMQP adapter connects that target to the RabbitMQ configuration.

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.completed")
public record OrderCompleted(
    UUID eventId,
    UUID orderId,
    Instant completedAt
) {}
```

The `orders.completed` target is the logical identifier for event externalization. How the target maps to an exchange, routing key, or destination depends on the integration module and application configuration. Do not assume the target string is always an exchange name or routing key; verify the contract of the Spring Modulith AMQP version in use or write an explicit adapter if custom mapping is needed.

The event publication registry tracks publications for the externalization target. If the business transaction rolls back, the corresponding publication is not treated as a committed event to deliver. After commit, the adapter performs the publish; when sending fails, incomplete publications can be detected for retry or resubmission per application policy. If the broker received the message before the application recorded the result, a retry may produce a duplicate; consumers must handle duplicates safely.

Overall flow:

```mermaid
flowchart LR
    A[Business module] -->|publish event in transaction| B[(Database and publication registry)]
    B -->|after commit| C[Spring Modulith AMQP adapter]
    C -->|exchange + routing key| D[(RabbitMQ exchange)]
    D -->|binding| E[Billing queue]
    D -->|binding| F[Audit queue]
    E --> G[Billing consumer]
    F --> H[Audit consumer]
```

## 11. Routing key and queue naming conventions

Routing keys should describe the event topic, typically following a hierarchical structure such as `<domain>.<aggregate>.<event>`. For example, `orders.order.completed`, `orders.payment.failed`, or `customers.profile.updated`. Queue names should describe consumption purpose, such as `billing.order-completed`, `analytics.order-events`.

Maintain consistency across:

| Component | Example | Role |
|---|---|---|
| Event type | `OrderCompleted` | Business contract |
| Logical target | `orders.completed` | Externalization target in the application |
| Exchange | `orders.events` | Message entry point |
| Routing key | `orders.order.completed` | Message topic for binding matching |
| Binding key | `orders.order.*` | Pattern subscribed by the queue |
| Queue | `billing.order-completed` | Queue for the billing consumer |

Do not include every consumer's queue name in the event class. Adding a new queue should be a topology change; producers should simply keep emitting events against a stable contract. If the logical target is used directly as a routing key, document that convention explicitly and test the mapping.

## 12. Testing bindings and routing

Tests must confirm messages reach the right queues, unmatched messages are detected, and delivery errors can recover. Recommended test cases:

1. **Direct binding:** exact routing key match delivers the message to the queue; other keys do not match.
2. **Topic binding:** verify `*` matches one segment and `#` matches zero or more segments.
3. **Fanout/header:** confirm fanout sends to all bound queues or headers exchange applies conditions properly.
4. **Multiple queues:** a single event routes to all independent queues per expected bindings.
5. **Unroutable:** enable mandatory and verify publisher returns are handled; test alternate exchange if used.
6. **Durability and redelivery:** restart the broker or disconnect the consumer to verify unacked messages are redelivered per configuration.
7. **Retry and DLX:** processing errors are retried with limits and messages exhausting retries move to the dead-letter destination.
8. **Idempotency:** sending the same event ID multiple times applies business side effects only once.
9. **Spring Modulith:** transaction rollbacks do not externalize events; failed publications can be retried/resubmitted.

Unit tests can verify routing key generation rules and target mapping. Integration tests against a compatible RabbitMQ broker must verify exchanges, queues, bindings, converters, confirms/returns, acknowledgements, and dead-lettering. Mocking `RabbitTemplate` does not prove real topology is declared properly.

## 13. Observability and troubleshooting

When a consumer does not receive events, trace along the path:

1. Did the business transaction commit and did the registry record the publication?
2. Did the adapter select the right exchange and routing key?
3. Does the exchange exist and have the correct type?
4. Does the queue exist and does the binding key match the routing key?
5. Was the message returned as unroutable or forwarded to an alternate exchange?
6. Does the queue have ready or unacknowledged messages? Is the consumer connected, authorized, and listening on the right queue?
7. Was the message rejected, requeued, or dead-lettered due to deserialization or business errors?

Monitor queue depth, ready messages, unacknowledged messages, redeliveries, consumer count, publish/ack rates, publisher returns, dead-letter count, and oldest message age. Attach event ID, correlation ID, and trace ID to link logs from the emitting module to consumers. Do not log full payloads if they contain sensitive data.

Do not purge queues or delete bindings as a first-response fix. Before modifying topology, identify which messages are affected and how to recover them. When replaying messages, preserve event IDs so consumers recognize duplicates.

## 14. Key takeaways

- Producers publish to an exchange with a routing key; bindings connect exchanges to queues and define matching rules.
- Direct exchanges match exactly, topic exchanges use `*` and `#`, fanout sends to all bound queues, and headers exchanges inspect metadata.
- One event can be routed to multiple independent queues; one queue can have multiple competing consumers.
- Spring AMQP can declare topology using `Exchange`, `Queue`, `Binding` and send messages via `RabbitTemplate`.
- Spring Modulith `@Externalized` declares a logical target; the AMQP adapter maps the target according to application configuration.
- Durability, publisher confirms, mandatory returns, acknowledgements, retries, and DLX must be designed together.
- Consumers must be idempotent because redelivery and resubmission can produce duplicate messages.

When routing key conventions are clear, bindings reflect consumer groups accurately, and the AMQP adapter keeps business modules independent of RabbitMQ, a Spring Modulith application can scale event delivery across multiple queues with reliable observability and recovery.
