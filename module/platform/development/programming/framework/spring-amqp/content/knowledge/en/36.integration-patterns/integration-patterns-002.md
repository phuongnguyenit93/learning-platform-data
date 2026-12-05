# Pub/Sub for Domain Events with Dedicated Queues per Consumer Group in Spring AMQP

When an order is created, multiple components may need to know about the same event: the email service sends a notification, the search service updates its index, and the analytics service records metrics. If the order service calls all three services directly over HTTP, it must know about every consumer, depend on their availability, and becomes hard to extend as new requirements appear.

The **publish/subscribe (pub/sub)** pattern solves this by letting **the producer publish a domain event to an exchange**, while **each consumer group has its own queue** bound to that exchange. RabbitMQ copies the delivery path to each matching queue; consumers inside each group then independently process, ack, retry, and monitor their group's progress.

In the **Integration Patterns** chapter of **SPRING_AMQP**, this lesson builds an example with `RabbitTemplate`, `@RabbitListener`, `TopicExchange`, queues, and bindings for multiple groups. It also clarifies the limits of delivery guarantees, how to prevent duplicate processing, how to design independent retry/dead-letter handling, and how to deploy safely when adding or upgrading subscribers.

## 1. Domain Events and What Problem Pub/Sub Solves

A **domain event** represents something that *has already happened* in the business domain, such as `OrderCreated`, `PaymentCaptured`, or `ShipmentDispatched`. The producer emits the event to notify interested components, rather than directly commanding a specific consumer.

Example:

```json
{
  "eventId": "evt-8f40",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-2048",
  "customerId": "CUS-009",
  "occurredAt": "2026-11-26T08:00:00Z"
}
```

This is an **immutable event** carrying a stable ID to support tracing and duplicate handling. An event only contains data needed by the integration contract; it should not blindly dump entire entities or sensitive customer information.

### Events vs. Commands

| Criterion | Domain event | Command |
|---|---|---|
| Phrasing | "The order **was created**" | "Please **send an email** for the order" |
| Emitter | Knows the business fact, does not need to list subscribers | Has an action target and usually knows where it executes |
| Recipients | Potentially multiple independent groups | Usually one primary responsible group |
| Outcome | Each subscriber performs its own part of the work | May require a specific result or execution status |
| Routing | Exchange with multiple bound queues | Usually a single target queue or intentional RPC |

Not every event should be broadcast system-wide. Only publish when there is **clear business semantics**, consumers have a proper data contract, and access permissions are enforced.

## 2. Each Consumer Group Has **Its Own Queue**

Suppose there are three groups: `notification`, `search-index`, and `analytics`. All three care about `OrderCreated`; `analytics` also wants to receive `OrderPaid`.

```mermaid
flowchart TB
    P["Order Service — RabbitTemplate"]
    X{"Topic exchange: sales.domain.events"}
    NQ["queue: orders.notification.q"]
    SQ["queue: orders.search.q"]
    AQ["queue: orders.analytics.q"]
    N1["Notification worker 1"]
    N2["Notification worker 2"]
    S1["Search indexer"]
    A1["Analytics worker"]
    P -->|"sales.order.created.v1"| X
    X -->|"sales.order.created.v1"| NQ
    X -->|"sales.order.created.v1"| SQ
    X -->|"sales.order.*.v1"| AQ
    NQ --> N1
    NQ --> N2
    SQ --> S1
    AQ --> A1
```

RabbitMQ routes a message to **every queue with a matching binding**—it does not "split into thirds" so only one group receives it. For `OrderCreated`, the three queues receive three independent deliveries. Inside `orders.notification.q`, the two workers act as regular **competing consumers**: the broker delivers each message to one of the two workers.

### Rules of Thumb

- **Different functional groups → different queues.** Notification and Search should not compete on the same queue.
- **Multiple replicas of the same group → share one queue.** Two notification workers share work from `orders.notification.q`.
- **Each queue has its own backlog.** A slow Notification service does not force Search to wait for it to ack.
- **Each queue has its own error policy.** One group can retry and move to its DLQ without deciding for another group.
- **One queue is not a single Java consumer instance.** Multiple connections/containers/replicas can consume the same queue.

The term **consumer group** in this lesson refers to **a group of application instances sharing a queue**, not a native RabbitMQ AMQP 0-9-1 "consumer group" primitive like Kafka's group and offset mechanism. With classic/quorum queues, RabbitMQ manages deliveries/acks rather than providing a per-group replay offset like an event log.

### Common Mistake: One Queue for All Services

```text
Exchange -> queue orders.events
                |--> Email service
                |--> Search service
                |--> Analytics service
```

In this setup, the three services effectively become **competing consumers** on the same queue. An event may go only to Email while Search never sees it, defeating the pub/sub goal. The fix is to create **three distinct queues** and bind each queue to the exchange.

## 3. Choosing Exchanges and Routing Keys

RabbitMQ supports several exchange types. For domain events, a **topic exchange** is often useful because subscribers can select by event name or event family.

| Exchange type | Routing | When it fits |
|---|---|---|
| `fanout` | Ignores routing key; sends to all bound queues | Every group always needs every event on the exchange |
| `direct` | Exact routing key match | Small event set, routing by specific keys |
| **`topic`** | Matches routing key against patterns with `*` and `#` | Many domain event types, groups subscribe selectively |
| `headers` | Matches on headers and binding arguments | Attribute-based rules, requires managing complexity |

Example routing key naming:

```text
sales.order.created.v1
sales.order.paid.v1
sales.order.cancelled.v1
```

In a topic exchange:

- `sales.order.created.v1` matches only order-created events version 1.
- `sales.order.*.v1` matches events with **a single token** in the event-type position, such as `created` and `paid`.
- `sales.order.#` matches zero or more remaining tokens according to RabbitMQ topic rules.

Tokens are separated by dots. Do not treat `*` as an arbitrary regex wildcard or stuff an entire JSON payload into the routing key. A routing key is a **routing contract**, not proof of tenant authentication.

### Recommended Topology

| Group | Main queue | Binding | Purpose |
|---|---|---|---|
| Notification | `orders.notification.q` | `sales.order.created.v1` | Send notification for new orders |
| Search | `orders.search.q` | `sales.order.created.v1` | Create search document |
| Analytics | `orders.analytics.q` | `sales.order.*.v1` | Aggregate V1 order events |

Each group gets a corresponding DLQ in the example. **Bindings must exist before the producer emits events** if all intended subscribers are expected to receive them from that point onward. Creating a new queue tomorrow will not make that queue retroactively receive events published today.

## 4. Spring AMQP Topology Example: Three Queues, Three Independent Groups

The example uses **Spring Boot 3.x, Java 17+, RabbitMQ, and Spring AMQP**. With Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

For clarity, a single `@Configuration` declares the entire topology. **In multi-service production**, move topology creation into a centrally managed job/IaC or grant declaration rights to the appropriate owners; do not force every producer/service to declare queues belonging to other groups.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DomainEventTopology {
    public static final String EXCHANGE = "sales.domain.events";
    public static final String CREATED = "sales.order.created.v1";
    public static final String ORDER_EVENTS_V1 = "sales.order.*.v1";

    public static final String NOTIFICATION_Q = "orders.notification.q";
    public static final String SEARCH_Q = "orders.search.q";
    public static final String ANALYTICS_Q = "orders.analytics.q";

    public static final String DLX = "sales.domain.events.dead";
    public static final String NOTIFICATION_DLQ = "orders.notification.dlq";
    public static final String SEARCH_DLQ = "orders.search.dlq";
    public static final String ANALYTICS_DLQ = "orders.analytics.dlq";

    @Bean
    public Declarables domainEventDeclarables() {
        TopicExchange events = new TopicExchange(EXCHANGE, true, false);
        DirectExchange deadExchange = new DirectExchange(DLX, true, false);

        Queue notification = QueueBuilder.durable(NOTIFICATION_Q)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("notification.failed")
                .build();
        Queue search = QueueBuilder.durable(SEARCH_Q)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("search.failed")
                .build();
        Queue analytics = QueueBuilder.durable(ANALYTICS_Q)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("analytics.failed")
                .build();

        Queue notificationDlq = QueueBuilder.durable(NOTIFICATION_DLQ)
                .build();
        Queue searchDlq = QueueBuilder.durable(SEARCH_DLQ).build();
        Queue analyticsDlq = QueueBuilder.durable(ANALYTICS_DLQ).build();

        Binding notificationBinding = BindingBuilder.bind(notification)
                .to(events).with(CREATED);
        Binding searchBinding = BindingBuilder.bind(search)
                .to(events).with(CREATED);
        Binding analyticsBinding = BindingBuilder.bind(analytics)
                .to(events).with(ORDER_EVENTS_V1);

        Binding notificationDead = BindingBuilder.bind(notificationDlq)
                .to(deadExchange).with("notification.failed");
        Binding searchDead = BindingBuilder.bind(searchDlq)
                .to(deadExchange).with("search.failed");
        Binding analyticsDead = BindingBuilder.bind(analyticsDlq)
                .to(deadExchange).with("analytics.failed");

        return new Declarables(
                events, deadExchange,
                notification, search, analytics,
                notificationDlq, searchDlq, analyticsDlq,
                notificationBinding, searchBinding, analyticsBinding,
                notificationDead, searchDead, analyticsDead);
    }
}
```

In this example, the three main queues are **durable** and both exchanges are **durable**. The system declares separate DLXs/DLQs or routing per group so a failed Search message is not mixed with a failed Notification message. Retention policies, quorum queues, TTL, delivery limits, and exact dead-letter mechanisms must be chosen based on real requirements.

**Deployment note:** configuring dead-lettering via queue arguments is easy to read in a demo, but when you want to change DLX settings without tearing down an existing queue, RabbitMQ policies may be preferable where appropriate. Changing incompatible arguments on an already declared queue can trigger `PRECONDITION_FAILED`; this is a topology migration problem, not an error to retry infinitely.

## 5. Event Contracts and JSON Conversion

Producers and subscribers may be deployed, upgraded, and even written in different languages. Therefore messages should use a **public, stable, versioned contract**, rather than serializing a raw JPA entity tied to Hibernate or internal database structure.

Example event type in a shared contract library or described by a schema:

```java
import java.time.Instant;

public record OrderCreatedV1(
        String eventId,
        String orderId,
        String customerId,
        Instant occurredAt,
        int schemaVersion) {}
```

Example payload:

```json
{
  "eventId": "evt-8f40",
  "orderId": "ORD-2048",
  "customerId": "CUS-009",
  "occurredAt": "2026-11-26T08:00:00Z",
  "schemaVersion": 1
}
```

`eventId` identifies a single logical event occurrence for idempotency and tracing; `orderId` identifies the business aggregate. A single order can emit multiple distinct events and thus multiple `eventId`s.

### Message Converter

Spring AMQP provides `Jackson2JsonMessageConverter` (for example in the Spring AMQP 3.x API) to convert between Java objects and JSON. Services must agree on:

- Content type and JSON format.
- Field names, data types, timezone, and event version.
- Policies for new fields, missing fields, and compatible versions.
- Type metadata headers; never trust Java type headers from an untrusted source to deserialize arbitrary classes.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DomainEventJsonConfig {
    @Bean
    public MessageConverter domainEventMessageConverter(ObjectMapper mapper) {
        return new Jackson2JsonMessageConverter(mapper);
    }
}
```

Spring Boot normally provides an `ObjectMapper` configured with the Java Time Module, though you should still test `Instant` serialization/deserialization in a real environment. For non-Java services, rely solely on JSON schemas or compatible message contracts; do not depend on Java class names in headers for business routing.

## 6. Producer: Publish Once to the Exchange, Not to Each Queue

The producer only needs to know the **exchange and event routing key**, not the Notification or Search queues. This is what creates *loose coupling* between the event-emitting service and its consumer groups.

### Connection and Publisher Confirmations Configuration

Learning-environment configuration example:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`guest/guest` is only for local RabbitMQ defaults; real environments use secrets, dedicated users/vhosts, TLS, and appropriate `write` permissions. `publisher-confirm-type: correlated` enables per-publish confirmations when the connection factory and template are configured accordingly. `mandatory: true` lets the broker return a message that cannot be routed to **any queue** instead of silently dropping it under applicable conditions.

### Configuring `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DomainEventPublisherConfig {

    @Bean("domainEventTemplate")
    public RabbitTemplate domainEventTemplate(
            ConnectionFactory connectionFactory,
            MessageConverter domainEventMessageConverter) {

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(domainEventMessageConverter);
        template.setMandatory(true);

        template.setConfirmCallback((correlation, ack, cause) -> {
            // Demo: replace with metrics, outbox reconciliation, and bounded error handling.
            if (!ack) {
                System.err.println("Publish NACK: " + cause);
            }
        });
        template.setReturnsCallback(returned -> {
            // Do not log bodies containing PII; log eventId/correlation when available.
            System.err.println(
                    "Unroutable publish: " + returned.getReplyText());
        });
        return template;
    }
}
```

In projects with multiple `MessageConverter` beans, use `@Qualifier` or explicit bean names at injection points to avoid picking a converter that breaks the contract. The two callbacks here only show *where signals are received*, not a complete retry/outbox mechanism.

### Publishing `OrderCreatedV1`

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrderDomainEventPublisher {
    private final RabbitTemplate template;

    public OrderDomainEventPublisher(
            @Qualifier("domainEventTemplate") RabbitTemplate template) {
        this.template = template;
    }

    public void publishCreated(OrderCreatedV1 event) {
        if (event == null
                || event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.schemaVersion() != 1) {
            throw new IllegalArgumentException("Invalid event");
        }

        CorrelationData correlation = new CorrelationData(event.eventId());
        template.convertAndSend(
                DomainEventTopology.EXCHANGE,
                DomainEventTopology.CREATED,
                event,
                message -> {
                    message.getMessageProperties().setMessageId(
                            event.eventId());
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties().setHeader(
                            "eventType", "OrderCreated");
                    return message;
                },
                correlation);
    }
}
```

This call emits **one publish** to `sales.domain.events`. If all three bindings match and the queues exist, RabbitMQ distributes the message to all three queues. The producer does not loop three times to send directly to `orders.notification.q`, `orders.search.q`, and `orders.analytics.q`.

**Important note on durability:** durable exchanges/queues and persistent messages help support durability, but do not mean message loss is impossible in all scenarios. You need publisher confirms, appropriate broker topology/queue types, reliable storage infrastructure, and verified recovery procedures.

## 7. Consumer: Each Group Reads Its Own Queue

Each group deploys its own service, or in a demo you can register separate listeners. All use the `OrderCreatedV1` contract while deciding their own business side effects.

### Listener Factory Using JSON

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class DomainEventListenerConfig {

    @Bean("domainEventListenerFactory")
    public SimpleRabbitListenerContainerFactory domainEventListenerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            MessageConverter domainEventMessageConverter) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setMessageConverter(domainEventMessageConverter);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

`AcknowledgeMode.AUTO` means the container handles acknowledgements based on listener completion. `setDefaultRequeueRejected(false)` in the demo prevents messages rejected due to listener errors from requeuing by default so they can be dead-lettered via the configured DLX. **It does not configure three retries**, does not prove the DLQ always receives messages, and does not replace a production error policy.

### Notification Consumer

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationEventListener {

    @RabbitListener(
            id = "notification-orders-v1",
            queues = DomainEventTopology.NOTIFICATION_Q,
            containerFactory = "domainEventListenerFactory")
    public void onOrderCreated(OrderCreatedV1 event) {
        // Production: idempotency + email outbox/provider idempotency key.
        System.out.println("Send email for " + event.orderId());
    }
}
```

### Search Consumer

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SearchEventListener {

    @RabbitListener(
            id = "search-orders-v1",
            queues = DomainEventTopology.SEARCH_Q,
            containerFactory = "domainEventListenerFactory")
    public void onOrderCreated(OrderCreatedV1 event) {
        // Production: idempotent document upsert by orderId/version.
        System.out.println("Index order " + event.orderId());
    }
}
```

The two classes above are **two separate Java files**. When deployed as two microservices, the Notification service only needs the Notification listener and queue, and the Search service only needs the Search listener and queue. A demo can place both in one application to show two queues receiving events independently.

### Analytics Receiving Multiple Event Types

In the topology, `orders.analytics.q` matches `sales.order.*.v1`, so it can receive `OrderCreatedV1`, `OrderPaidV1`, and other events matching the pattern. **Do not use a method accepting only `OrderCreatedV1` to read the Analytics queue if it can receive multiple event types.**

You can choose one of two approaches:

1. Use `@RabbitListener` on one queue with a method that classifies the payload by `eventType`/schema/version using an appropriate converter, then dispatches to the right handler.
2. Create **a separate queue per event type** if processing contracts differ significantly or require isolated error policies, throughput, and schemas.

If using multi-method `@RabbitHandler`, configure type mapping and method dispatch properly; avoid assuming RabbitMQ infers Java classes from routing keys. **Topic bindings select queues; converting JSON to DTOs remains the application's responsibility**.

## 8. Each Group Retries, Acks, and Dead-Letters Independently

Suppose `OrderCreated` arrives at both Notification and Search. Notification sends the email successfully and acks; Search hits an Elasticsearch failure and cannot process it.

```mermaid
sequenceDiagram
    participant P as Order producer
    participant X as RabbitMQ topic exchange
    participant N as Notification queue
    participant S as Search queue
    participant AN as Notification worker
    participant AS as Search worker
    participant D as Search DLQ
    P->>X: OrderCreated(evt-8f40)
    X->>N: Copy for Notification
    X->>S: Copy for Search
    N->>AN: Delivery
    S->>AS: Delivery
    AN-->>N: ACK after processing
    AS-->>S: Reject without requeue (after retry policy)
    S->>D: Dead-letter per DLX/binding
```

**Notification's ack does not delete the delivery in Search's queue.** Search remains solely responsible for its own queue, retries, business checkpoints, and DLQ. This is the core property that makes pub/sub suitable for multiple independent consumer groups.

### Do Not Confuse "Multiple Queues" with "One System-Wide Transaction"

A publish may be accepted by the broker and routed to multiple queues, yet:

- Notification may finish in a few milliseconds.
- Search may lag by minutes due to downstream errors.
- Analytics may be offline and accumulating backlog.

There is **no single consumer ack** representing "all subscribers succeeded." If a workflow requires all steps to complete before returning a result, you need a **process manager/saga/tracking state** or another coordination model; do not use pure pub/sub and treat publish success as full business completion.

### Per-Group Retry Strategy

A simple policy:

| Group | Transient error | Unrecoverable error | Observable signals |
|---|---|---|---|
| Notification | Bounded email API retry; avoid duplicate sends | DLQ / manual follow-up task | attempts, provider response, DLQ |
| Search | Retry timeout/index unavailable | Quarantine malformed schema event; replay after fix | indexing lag, retry, DLQ |
| Analytics | Backoff when data warehouse is busy | Quarantine invalid events | queue lag, poison records |

Never use unbounded `basicNack(requeue=true)` for all errors. A poison message can create a continuous loop, burning resources and backing up the queue. You can use a Spring Retry interceptor and recoverer, a delayed retry topology, or a policy suited to your queue/broker type. The final outcome when retries exhaust must be explicitly defined.

## 9. Publisher Confirms and Returns: What You Know vs. What You Don't

One-to-many pub/sub makes it very easy to misunderstand publish confirmations:

| Signal | Tells you | Does not tell you |
|---|---|---|
| `RabbitTemplate.convertAndSend()` returns | The Java send call completed at the API level | Broker persisted it durably / consumers processed it |
| Publisher confirm `ack` | Broker confirmed handling the publish per confirm semantics | Every subscriber finished processing |
| Publisher confirm `nack` | Broker did not confirm publish success | Whether retrying is strictly safe without idempotency |
| Mandatory returned message | Message could not route to **any queue** under applicable conditions | That one specific group missed it while others received it |
| Consumer ack on queue A | Delivery on queue A was acknowledged | Whether queue B has acked or not |

**Major trap:** if Notification and Search are bound properly, but the Analytics binding is missing, publishing `OrderCreated` will still route to the **first two queues**. In that case `mandatory` typically **does not return the message**, because at least one queue matched. A publisher confirm `ack` also does not warn that "Analytics was missed."

Therefore, when an event has a **mandatory set of subscribers**, producer confirms and returned messages **do not replace topology checks, queue/binding health checks, and per-group processing verification**.

### What Does a Lost Confirm Mean?

If the broker received the publish but the connection dropped before the producer saw the confirm, the producer cannot know whether the publish actually succeeded. Retrying can create duplicates; Notification, Search, and Analytics must all tolerate duplicate deliveries. **Never assume "confirm timeout means the broker didn't receive it" as an excuse to skip idempotency.**

## 10. Combining Transactional Outbox and Inbox to Prevent Lost/Duplicate Events

There is a classic failure gap:

```text
1. OrderService commits DB: ORD-2048 created.
2. OrderService prepares to publish OrderCreated.
3. Process crashes before RabbitTemplate sends the message.
=> DB has the order, but subscribers never hear about it.
```

Reversing the order—sending the event before committing the DB—is equally dangerous:

```text
1. RabbitMQ receives OrderCreated.
2. DB transaction creating the order rolls back.
=> Subscribers receive an event for an order that does not exist.
```

A **transactional outbox** solves this by writing the order and the event record inside **the same database transaction**. A separate process reads the outbox, publishes, and updates status based on confirms/reconciliation.

```mermaid
flowchart LR
    API["Create order request"] --> DB["DB transaction"]
    DB --> O["orders table"]
    DB --> OB["outbox_events table"]
    OB --> PUB["Outbox publisher"]
    PUB --> R["RabbitMQ topic exchange"]
    R --> N["Notification inbox + business"]
    R --> S["Search inbox + business"]
    R --> A["Analytics inbox + business"]
```

An outbox guarantees **event publishing intent is not lost once the DB transaction commits** if the relay is operated and recovered properly. Still, the relay may publish **duplicates** when confirms are ambiguous or a crash occurs after publishing before marking the outbox done. Hence **idempotent consumers** are mandatory.

### Per-Group Inbox / Deduplication

Each group records a processing marker keyed by **`(consumer_group, event_id)`**. Example PostgreSQL DDL:

```sql
CREATE TABLE consumer_inbox (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);
```

Processing principle:

1. Start the subscriber's data transaction.
2. Try inserting `(notification, evt-8f40)`; if it already exists, skip the previously applied effect.
3. If not processed yet, update business state and insert the inbox record **in the same transaction**.
4. Commit the transaction; afterward the listener lets the container ack the delivery.

When sending emails or calling external APIs, you cannot naturally combine a local database transaction with an external system. In that case, use an **internal outbox for side effects**, provider idempotency keys, or reconciliation to avoid repeating external actions on duplicate messages. **An inbox alone does not guarantee exactly-once execution against external APIs.**

Never record the inbox marker in a separate transaction and perform business logic unprotected afterward: crashing between the two steps would cause replays to be skipped even though the business change never completed.

### `eventId` and `orderId` Serve Different Purposes

- `eventId` deduplicates one logical event occurrence.
- `orderId` identifies the entity/aggregate. One order has distinct `OrderCreated`, `OrderPaid`, and `OrderCancelled` events.
- `correlationId`/`traceId` serves end-to-end business flow observability; do not use it instead of event ID for deduplication if one trace spans multiple events.

## 11. Schema Evolution and Compatibility Across Subscribers

Pub/sub lets you add subscribers without modifying the producer, but it also creates many dependents on the **event contract**. If a producer changes a field or its semantics unannounced, one group can fail while others keep running.

### Key Principles

- **Version schemas explicitly** in the payload and/or routing key, such as `sales.order.created.v1`.
- **Add fields compatibly** when old consumers tolerate unknown fields; verify actual converter settings.
- **Never change the meaning of an existing field** while keeping the same name.
- **Never remove or change the type of required fields** while old consumers remain active.
- **Never emit internal domain entities** with lazy relationships or secret fields in public events.
- **Maintain contract tests** for the producer and each consumer: valid payloads, new fields, unsupported versions, and malformed data.

When a breaking change is unavoidable, one clear approach:

```text
sales.order.created.v1 -> queue for subscribers still running V1
sales.order.created.v2 -> queue for new subscribers accepting V2
```

During migration, the producer can perform controlled dual-publishing or use a translation adapter, though **both carry the risk of sending duplicate logical events**. Subscribers must clearly identify which version they consume and use `eventId`/version so business logic is never applied twice.

### Ordering Across Events

RabbitMQ does not automatically guarantee **final business processing** order across groups. Even within a single group, multiple competing consumers, requeues, or retries can cause completion order to differ from publish order.

If Search needs `OrderCreated` before `OrderPaid` to build an index, evaluate:

- Producer publish order and broker routing to the **same queue**.
- Consumer concurrency/prefetch settings.
- Aggregate version/sequence numbers, handling out-of-order/late events, and idempotent upserts.
- Partitioning strategies or serialization per `orderId` if strict ordering is required.

Never treat "one queue per group" as a guarantee that all side effects finish in order across all failure states.

## 12. Adding a New Subscriber: Prepare the Queue Before Publishing Events

A key property of RabbitMQ queue-based pub/sub: **a new group only receives messages published and routed after its queue and binding exist**. A durable queue cannot "go back in time" to fetch events published before it was created.

### Steps to Add a Fraud Detection Group

1. Identify required event/routing keys, schema versions, and data access permissions.
2. Provision `orders.fraud.q` with its matching binding and configure DLQ/error policies.
3. Test publishing a sample event **without side effects** to prove the binding works.
4. Deploy the fraud consumer with an account granted only `read` on its queue and other required permissions.
5. Monitor consumer count, ready/unacked, retries, and DLQ.
6. If history prior to subscription is needed, build a **separate backfill** from the database, event store, or RabbitMQ Streams; do not expect classic/quorum queues to replay history.

If the producer starts sending events **before the new queue is bound**, those events are not retroactively queued for Fraud. When a consumer is temporarily offline while the queue already exists and is durably configured, the broker can retain messages until the consumer returns—**unless** TTL, max-length, retention/limits, or other faults remove them.

### Rolling Deployments and Removing Subscriptions

When renaming a queue or changing routing patterns, avoid deleting the old queue before draining its backlog and confirming the new subscriber is active. Deleting a queue with ready/unacked messages can lose pending work. Use an **expand → migrate → contract** strategy to support old and new versions simultaneously.

If a group no longer wants events, decide whether its queue backlog should be drained, archived, moved, or intentionally purged; **do not simply remove the `@RabbitListener` bean and assume the system stopped buffering messages**.

## 13. Authorization and Data Protection Across Groups

Pub/sub multiplies event reach across multiple queues. Therefore, permission and data design must accompany the architecture:

| Component | Typical least privilege | Notes |
|---|---|---|
| Order producer | `write` on `sales.domain.events` | Does not need `read` on subscriber queues |
| Notification | `read` on `orders.notification.q` | Must not read Search's queue unnecessarily |
| Search | `read` on `orders.search.q` | Dedicated credentials; do not share secrets across groups |
| Analytics | `read` on `orders.analytics.q` | Receives only data it is genuinely authorized to store/access |
| Topology provisioner | `configure` and required binding permissions | Managed via IaC/pipeline, separate from runtime |

In RabbitMQ, `configure`/`write`/`read` permissions are granted **by vhost and resource name**, not based on `customerId` inside JSON payloads. A message sent to a topic exchange can reach any matching bound queue permitted by topology and permissions.

If events contain PII, minimize payloads, restrict receiving groups, and consider dedicated events for authorized consumers. Separate vhosts/users isolate logical access, but **do not automatically isolate CPU/disk** when multiple groups share a broker/cluster.

### Never Rely on Queue Names as Your Only Security Mechanism

A user granted `.*` regex permissions on a vhost may access far more queues than intended. Do not assume a listener *voluntarily* subscribing only to its own queue provides protection. Use dedicated credentials, narrow permissions, and test access-denied cases.

## 14. Performance and Impact of a Slow Subscriber

Splitting queues isolates processing progress, yet queues can still share broker resources. If Analytics stops for several days:

- `orders.analytics.q` accumulates a backlog (unless bounded/expired).
- Notification and Search can still continue acking their own queues.
- However, shared RabbitMQ memory, disk, network, and I/O can still feel pressure from the Analytics backlog.

For each group, tune settings appropriately:

- **Consumer concurrency:** multiple replicas sharing a queue to increase throughput if downstream has headroom.
- **Prefetch:** caps unacked deliveries; do not turn a synchronous listener into unbounded parallel tasks.
- **Retry/backoff:** prevents downstream failures from causing busy loops/requeue storms.
- **Queue limits, TTL, DLQ:** chosen according to explicit data-loss policies and retention requirements.
- **Quorum queue / classic queue:** chosen based on verified availability, durability, and throughput needs.

For example, if Notification processes slowly at 200 ms/message with four synchronous consumers, ideal throughput is roughly:

\[
\frac{4}{0.2\;\text{seconds}} \approx 20\;\text{messages/second}
\]

If the producer emits 100 `OrderCreated`/second, Notification's backlog will grow even though Search is very fast. **Increasing prefetch** will not magically raise business logic capacity from 20 to 100 messages/second; you must scale processing capacity, optimize downstream calls, or apply rate limiting as needed.

When events are large, fanning out to many queues also multiplies the data the broker must store and transfer. Only bind groups that genuinely need the events, and avoid embedding large files when an access-controlled URL/reference suffices.

## 15. Observing the System at the **Per-Group Level**

A broker-wide total message chart can hide the fact that Notification is healthy while Analytics has stopped consuming.

| Signal | Track per group/queue | Failure indicator |
|---|---|---|
| `messages_ready` | Each subscription queue | Backlog growing continuously |
| `messages_unacknowledged` | Each queue/consumer | Slow processing, forgotten manual ack, or prefetch too high |
| Consumer count | Each queue | Drops to 0 when the service should be active |
| Publisher confirms | Exchange / producer | Nacks, timeouts, connection errors |
| Mandatory returns | Producer | No matching queue at all; **does not** detect single missing groups |
| Listener success/failure | Listener/consumer group | Rising schema or downstream errors |
| DLQ depth | Each group's DLQ | Poison events needing investigation |
| Processing latency | `@RabbitListener` or business timer | External system slowing down |
| Business outcome | Email sent, index updated, analytics recorded | Messages acked but business effects missing |

For correlation, emit structured logs with `eventId`, `eventType`, `schemaVersion`, `consumerGroup`, `queue`, and `correlationId`/trace context where appropriate. Do not put `eventId` or `orderId` into **metric labels** because that creates huge cardinality; keep them in access-controlled logs/traces with sensitive fields masked.

### Runbook: "Search Doesn't Show New Orders"

1. Verify the producer published to the right exchange `sales.domain.events` and key `sales.order.created.v1`.
2. Check the exchange, queue `orders.search.q`, and matching binding in the **right vhost**.
3. Inspect publisher confirms/returns, remembering that confirm `ack` **does not prove Search received it**.
4. Check `messages_ready`, `unacked`, consumer count, and Search listener status.
5. Inspect exceptions, retries, DLQ `orders.search.dlq`, and schema/JSON converter errors.
6. If messages were acked yet the index is missing, inspect idempotency logic, transactions, and downstream Elasticsearch.
7. When replay is required, identify where historical data still resides; do not bulk-replay into production without assessing duplicate impact.

## 16. Testing Pub/Sub: Must Verify **All Three Queues**

Unit tests on the producer can check `convertAndSend` arguments; `TestRabbitTemplate` can invoke listeners directly by queue name. Yet **neither proves** a real broker routes a single publish to multiple queues via exchanges and bindings.

To test pub/sub properly, you need **integration tests with a real RabbitMQ**, such as Testcontainers or an isolated test broker:

| Scenario | Expected outcome |
|---|---|
| Publish one `OrderCreatedV1` | Notification, Search, Analytics each get a delivery from their own queue |
| Publish one `OrderPaidV1` | Only groups with matching bindings, such as Analytics, receive it |
| Run two Notification replicas | Both replicas **share** work on `orders.notification.q`; not one copy per replica |
| Stop Search listener | Notification keeps processing; Search queue buffers backlog per policy |
| Search throws error and rejects without requeue | Search DLQ receives the message via DLX; Notification is unaffected by Search's error |
| Missing Analytics binding | Test detects Analytics got no message, even if confirms/mandatory reported no error |
| Retry after lost confirm | Idempotent consumer prevents duplicate business side effects for the same `eventId` |
| Crash after DB commit before consumer ack | Redelivery is handled safely via inbox/transaction |
| Producer commits DB then crashes before publish | Outbox relay recovers event emission |
| Unsupported V2 event | Subscriber rejects/quarantines per policy instead of mis-deserializing as V1 |
| Use Notification credentials to read Search queue | Broker denies access when permissions are properly scoped |
| Add a new subscription queue | Only receives events routed after queue/binding exist; no automatic replay |

### JUnit/Testcontainers Example: Assertion Principles

Integration tests must ensure **the topology is declared before publishing**. One plan:

```text
Given:
  RabbitMQ test container is running
  topic exchange sales.domain.events exists
  3 queues and 3 bindings per the example topology
  test listeners or test consumers reading each queue separately

When:
  RabbitTemplate publishes OrderCreatedV1(eventId="evt-test-1")

Then:
  Notification receives evt-test-1
  Search receives evt-test-1
  Analytics receives evt-test-1
  No requirement that all three receive at the exact same instant

And:
  When Search fails, Notification's outcome is not rolled back
```

If using `RabbitTemplate.receive(...)` to pull messages directly in tests, **do not simultaneously let real listeners consume that same queue**, or they will compete and create flaky tests. With real listeners, record outcomes into a dedicated test recorder/latch and wait via Awaitility or a countdown latch with timeout.

Never assert only "producer didn't throw an exception": the test must prove each subscribed group receives the event and **unsubscribed groups do not**.

## 17. Architecture Choices and Deployment Checklist

| Need | Recommended pattern | Things to watch |
|---|---|---|
| One event, multiple independent processing groups | **Topic/fanout exchange + dedicated queue per group** | Ensure queues/bindings exist before publishing |
| Multiple replicas of the same function | **One shared queue, multiple competing consumers** | No separate copy per replica |
| A task only one worker should handle | Work queue / command queue | Do not fan out if multiple groups shouldn't receive it |
| New group needs to replay months-old events | Event store/RabbitMQ Streams + consumer offset or backfill | New classic/quorum queues have no past history |
| Multiple steps must complete in a stateful workflow | Saga/process manager, tracking/idempotency | Pure pub/sub provides no cross-group transaction |
| DB commit and event emission must stay coupled | Transactional outbox + confirms | Relay can duplicate; subscribers must deduplicate |
| Very low latency with many subscribers | Benchmark throughput, queue types, broker capacity | Fanout increases broker storage/transfer volume |

### Pre-Production Checklist

- [ ] Events describe a past fact, carry `eventId`, contract version, and minimal required data.
- [ ] Exchanges/routing keys are stably defined; group subscriptions have explicit bindings.
- [ ] **Each business group has its own queue**; replicas of the same group share one queue.
- [ ] Queues, bindings, and DLQs are provisioned before producers emit events that must be delivered.
- [ ] Publisher confirms and returns are configured, with handling for uncertain outcomes on connection loss.
- [ ] Each listener has bounded retry/backoff, dead-letter policies, and proper idempotency.
- [ ] An outbox or equivalent mechanism exists if DB commit and event emission intent cannot diverge.
- [ ] Vhost/resource permissions, TLS, and sensitive-data minimization are applied per service.
- [ ] Metrics cover queue backlog, unacked, consumer count, errors, DLQ, and business outcomes per group.
- [ ] Tested against real RabbitMQ for multi-binding routing, offline subscribers, duplicates, and rollbacks.

### Self-Check Questions

1. Why do three services consuming the same queue **not** form pub/sub for three groups?
2. What happens when two Notification replicas subscribe to `orders.notification.q`?
3. With a topic exchange, which events does the binding `sales.order.*.v1` match, and when should you use `fanout`?
4. Can publisher confirm `ack` or `mandatory` detect a missing binding for one group while other groups still receive the event?
5. If Search fails and rejects a message to its DLQ, is Notification's delivery affected?
6. Why doesn't a subscriber created today automatically receive events published yesterday?
7. When a producer commits its DB and crashes before publishing, which pattern preserves event emission intent? Why must consumers still be idempotent?
8. Is an `eventId` inbox alone enough to prevent duplicate emails sent via an external system?
9. When strict ordering is needed between `OrderCreated` and `OrderPaid`, what else must be considered beyond having a dedicated queue?

**Takeaway:** **Publish an event once to an exchange, give each group its own queue, and have replicas of a group share that queue.** Exchanges/bindings determine which groups receive an event; acks/retries/DLQs belong independently to each queue; publisher confirms do not mean all subscribers finished processing. In Spring AMQP, design `RabbitTemplate`, `@RabbitListener`, queues/bindings, event contracts, outbox, idempotency, and observability along those exact boundaries to scale asynchronous systems safely, flexibly, and reliably.
