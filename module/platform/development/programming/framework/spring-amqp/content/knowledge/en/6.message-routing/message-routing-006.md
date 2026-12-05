# Multiple Bindings on One Queue and Multiple Queues for One Event

When building an asynchronous processing system with **RabbitMQ and Spring AMQP**, a single event such as `order.created` may concern multiple business domains: billing, notifications, and analytics. At the same time, a single domain such as billing may care about **multiple event types**. Both needs are solved by the **exchange – binding – queue** structure, without requiring the publisher to know individual consumer names.

In the **Message Routing** chapter, this lesson focuses on two common patterns:

- **One queue with multiple bindings:** funnels multiple event types into a single processing stream for one consumer group.
- **One event routed to multiple queues:** creates independent deliveries for multiple business domains, allowing each domain to manage consumption speed, failures, and message acknowledgements separately.

You will use `ExchangeBuilder`, `QueueBuilder`, `BindingBuilder`, `RabbitTemplate`, and `@RabbitListener` to build a complete example, then verify routing, acknowledgements, retries, and broker observability.

## 1. Recap: exchanges decide routes, queues hold messages

Producers use `RabbitTemplate` to publish **to an exchange** with a **routing key**. RabbitMQ compares the key against the exchange's **bindings** and places the message into matching queues. Consumers use `@RabbitListener` to receive messages from a queue, never listening directly to an exchange.

```mermaid
flowchart LR
    P["Publisher<br/>RabbitTemplate"] -->|"exchange + routing key"| E["Topic exchange<br/>orders.events"]
    E -->|"binding 1"| Q1["Queue A"]
    E -->|"binding 2"| Q2["Queue B"]
    E -->|"binding 3"| Q3["Queue C"]
    Q1 --> C1["Consumer A"]
    Q2 --> C2["Consumer B"]
    Q3 --> C3["Consumer C"]
```

A **binding** is a routing rule. An exchange can have many bindings; a queue can be bound to one or more exchanges, including multiple times to the **same exchange** using different binding keys.

These entities live inside **the connection's virtual host**. A binding cannot directly connect a queue in one vhost to an exchange in another vhost.

### 1.1. Exchange types to know

| Exchange type | How queues are selected | Suitable for |
| --- | --- | --- |
| **Direct** | Routing key matches binding key **exactly** | Explicit command or event types |
| **Topic** | Routing key matches binding key pattern using `*` and `#` | Grouping events by hierarchical topics |
| **Fanout** | Sends to **all bound queues**, ignoring routing key | Broadcasting a notice to multiple consumer groups |
| **Headers** | Matches headers against binding conditions | Metadata-based routing |

This lesson uses a **topic exchange** because it illustrates both exact and pattern-based binding keys. In a topic exchange, `*` matches **exactly one word** between dots; `#` matches **zero or more words**. For example, `order.*` matches `order.created` but not `order.payment.completed`, whereas `order.#` matches both.

## 2. Scenario A: multiple bindings on the same queue

Suppose the **Billing** service needs to handle two event types:

- `order.created`: prepare an invoice record.
- `order.payment.completed`: update payment status.

Billing can receive both message types through **one queue** named `orders.billing`. We create two bindings from `orders.events` to that same queue:

```mermaid
flowchart LR
    P["Publisher"] --> E["orders.events<br/>Topic exchange"]
    E -->|"order.created"| Q["orders.billing"]
    E -->|"order.payment.completed"| Q
    Q --> B["Billing consumer"]
```

The logical paths are:

```text
orders.events + routing key "order.created"
    → binding "order.created"
    → orders.billing

orders.events + routing key "order.payment.completed"
    → binding "order.payment.completed"
    → orders.billing
```

Bindings act as an **OR**: a message only needs to match one binding to have a route to the queue.

### 2.1. Declaring two bindings with Spring AMQP

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.core.ExchangeBuilder;

TopicExchange exchange = ExchangeBuilder
        .topicExchange("orders.events").durable(true).build();

Queue billingQueue = QueueBuilder
        .durable("orders.billing").build();

Binding billingCreated = BindingBuilder
        .bind(billingQueue).to(exchange).with("order.created");

Binding billingPaid = BindingBuilder
        .bind(billingQueue).to(exchange).with("order.payment.completed");
```

The two `Binding` objects are distinct because they have two different binding keys, yet **their destination is the same `orders.billing`**. When both are declared on RabbitMQ, Billing can consume both event types from a single queue.

### 2.2. Do two matching bindings cause duplicate messages?

Suppose a queue is bound to the same topic exchange with two **overlapping** patterns:

```java
Binding exact = BindingBuilder.bind(billingQueue)
        .to(exchange).with("order.created");

Binding broad = BindingBuilder.bind(billingQueue)
        .to(exchange).with("order.#");
```

A message with routing key `order.created` matches **both** bindings. RabbitMQ still places **one copy** of that publish into that queue, because the broker deduplicates queue destinations when routing across multiple matching bindings.

> **Distinction:** This does not prevent duplicates caused by **two actual publishes**, publisher retries, or broker **redelivery** when a consumer has not ACKed. Applications still need idempotency if repeated processing corrupts results.

Even though it does not duplicate the message inside the same queue, the `order.#` binding causes the queue to receive all other `order.*` events as well. Therefore, an **overly broad binding pattern** can increase traffic or feed events into the queue that the consumer does not know how to process.

### 2.3. When to use multiple bindings on one queue?

It fits when the event types belong to **the same business group**, share the same consumption policies, and can be handled by the same set of consumers. Be cautious if one event type processes very slowly: a backlog of that type can increase latency for the others since they share the same queue.

## 3. Scenario B: multiple queues receiving the same event

When an `order.created` event must trigger **Billing**, **Notification**, and **Analytics**, each domain should have its own queue:

```mermaid
flowchart TB
    E["orders.events<br/>Topic exchange"]
    E -->|"order.created"| B["orders.billing"]
    E -->|"order.created"| N["orders.notifications"]
    E -->|"order.# (match)"| A["orders.analytics"]
    B --> C1["Billing"]
    N --> C2["Notification"]
    A --> C3["Analytics"]
```

A single publish of `order.created` routes to **three independent queues**. Each queue receives a copy of the message for its consumer group to process.

| Property | `orders.billing` | `orders.notifications` | `orders.analytics` |
| --- | --- | --- | --- |
| Responsibility | Invoicing | Email/notifications | Statistics |
| Interested bindings | `order.created`, `order.payment.completed` | `order.created`, `order.shipped` | `order.#` |
| Consumer | Billing | Notification | Analytics |
| Backlog | Separate | Separate | Separate |
| ACK / retry / DLQ | Managed independently | Managed independently | Managed independently |

If Notification is failing and stops ACKing, messages can remain in `orders.notifications` without **blocking Billing** from ACKing its copy in `orders.billing`. Broker resources (CPU, RAM, disk) are still shared, so an overloaded queue can affect shared infrastructure; the independence here refers to **message flow, backlog, and per-queue processing state**.

### 3.1. Do not confuse multiple queues with multiple consumers on one queue

The two setups produce very different semantics:

| Structure | What happens to one message | Goal |
| --- | --- | --- |
| **One queue – multiple consumers** | Typically only **one consumer** in the group receives and processes each delivery; the broker distributes work among competing consumers | Scale throughput of one workflow |
| **Multiple queues – separate consumer per queue** | **Every routed queue** receives a copy of the message; each domain can process independently | Distribute the same event to multiple business domains |
| **One queue – multiple bindings** | Queue accepts **message types** matching one or more rules; consumers still compete on the same queue | Aggregate related event types into one stream |

You cannot ensure all three services always receive `order.created` simply by putting `@RabbitListener(queues = "orders.billing")` on all three. When consuming the **same queue**, listeners compete for messages; to ensure all three domains receive every event, use **separate queues** bound to the exchange.

## 4. Complete example: both routing dimensions in one topology

We declare:

- **One topic exchange:** `orders.events`.
- **Three durable queues:** `orders.billing`, `orders.notifications`, `orders.analytics`.
- **Five bindings:** two for Billing; two for Notification; one for Analytics.

Expected routing table:

| Publish routing key | Billing | Notification | Analytics |
| --- | :---: | :---: | :---: |
| `order.created` | ✓ | ✓ | ✓ |
| `order.payment.completed` | ✓ | – | ✓ |
| `order.shipped` | – | ✓ | ✓ |
| `order.cancelled` | – | – | ✓ |
| `inventory.low` | – | – | – |

This table assumes no other bindings are declared on the exchange. It shows the **routing result set**, not the order in which consumers will process messages.

### 4.1. Spring @Configuration using the three builders

The following code uses a `Declarables` bean so Spring manages the exchange, queues, and bindings together. Spring Rabbit can use `RabbitAdmin` to declare them on the broker when a connection is established.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRoutingConfig {
    public static final String EXCHANGE = "orders.events";
    public static final String BILLING_QUEUE = "orders.billing";
    public static final String NOTIFICATION_QUEUE = "orders.notifications";
    public static final String ANALYTICS_QUEUE = "orders.analytics";

    @Bean
    public Declarables orderRoutingDeclarables() {
        TopicExchange exchange = ExchangeBuilder
                .topicExchange(EXCHANGE)
                .durable(true)
                .build();

        Queue billing = QueueBuilder.durable(BILLING_QUEUE).build();
        Queue notification = QueueBuilder.durable(NOTIFICATION_QUEUE).build();
        Queue analytics = QueueBuilder.durable(ANALYTICS_QUEUE).build();

        // Multiple bindings with the same destination: Billing
        Binding billingCreated = BindingBuilder
                .bind(billing).to(exchange).with("order.created");
        Binding billingPayment = BindingBuilder
                .bind(billing).to(exchange).with("order.payment.completed");

        // Multiple bindings with the same destination: Notification
        Binding notificationCreated = BindingBuilder
                .bind(notification).to(exchange).with("order.created");
        Binding notificationShipped = BindingBuilder
                .bind(notification).to(exchange).with("order.shipped");

        // Analytics receives the whole order.* event family
        Binding analyticsEvents = BindingBuilder
                .bind(analytics).to(exchange).with("order.#");

        return new Declarables(
                exchange,
                billing, notification, analytics,
                billingCreated, billingPayment,
                notificationCreated, notificationShipped,
                analyticsEvents);
    }
}
```

`Declarables` only holds resource definitions. If the broker does not have these resources yet, the application needs a declarer like `RabbitAdmin` and **appropriate permissions**. Spring Boot normally auto-configures the admin when using the Spring Rabbit starter and auto-configuration conditions are met.

### 4.2. Connecting to the right RabbitMQ and vhost

```yaml
# application.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
```

This example assumes the `/orders` vhost already exists and the user has declare, publish, and consume permissions on it. Never store real passwords in committed files; use secrets or environment variables.

**`acknowledge-mode: auto` is Spring listener container's AUTO mode**: the container sends ACK once the listener finishes successfully per its policy. Do not confuse it with protocol-level `autoAck=true`, which delivers without requiring consumer ACKs.

### 4.3. Publisher only knows the exchange and routing key

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void created(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderRoutingConfig.EXCHANGE, "order.created", orderId);
    }

    public void paymentCompleted(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderRoutingConfig.EXCHANGE, "order.payment.completed", orderId);
    }

    public void shipped(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderRoutingConfig.EXCHANGE, "order.shipped", orderId);
    }

    public void cancelled(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderRoutingConfig.EXCHANGE, "order.cancelled", orderId);
    }
}
```

The publisher **does not need to know** how many queues are subscribed. Adding Analytics with binding `order.#` requires no changes to the publisher emitting `order.created`. This is a major advantage of the exchange-based publish–subscribe model.

### 4.4. Three consumers observing independent deliveries

For learning and verification, you can place all three listeners in **the same test application**. In real microservices systems, they typically live in separate services with independent deployments:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventConsumers {

    @RabbitListener(queues = OrderRoutingConfig.BILLING_QUEUE)
    public void billing(String orderId) {
        System.out.println("[Billing] " + orderId);
    }

    @RabbitListener(queues = OrderRoutingConfig.NOTIFICATION_QUEUE)
    public void notification(String orderId) {
        System.out.println("[Notification] " + orderId);
    }

    @RabbitListener(queues = OrderRoutingConfig.ANALYTICS_QUEUE)
    public void analytics(String orderId) {
        System.out.println("[Analytics] " + orderId);
    }
}
```

This snippet uses a `String` message body for simplicity. To identify the **event type** in a consumer when a queue receives multiple routing keys, you can read the received routing key from headers:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.amqp.support.AmqpHeaders;

@RabbitListener(queues = OrderRoutingConfig.BILLING_QUEUE)
public void billingEvent(
        String orderId,
        @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {

    switch (routingKey) {
        case "order.created":
            System.out.println("Create invoice for " + orderId);
            break;
        case "order.payment.completed":
            System.out.println("Mark invoice paid: " + orderId);
            break;
        default:
            throw new IllegalArgumentException(
                    "Unexpected routing key: " + routingKey);
    }
}
```

This is an **alternative** to the simpler `billing(...)` method shown earlier. Register only **one listener for Billing** while testing; otherwise two listeners on the same queue will compete for messages.

In production, replace the bare `orderId` string with a payload containing **event ID, event type, schema version, and business data**, and prepare idempotent handling.

## 5. Commonly confused routing semantics

### 5.1. Multiple bindings do not create multiple copies in the same queue

One publish of `order.created` via a topic exchange may match both `order.created` and `order.#` for the same queue. The broker routes **once per destination queue**, so that queue gets only one copy from that single publish.

However, three separate queues (`orders.billing`, `orders.notifications`, `orders.analytics`) will receive **three deliveries**. Each copy is ACKed, retried, or dead-lettered according to its own queue's state.

### 5.2. One queue does not broadcast copies to all consumers

If you run two Billing instances consuming `orders.billing`, those instances are **competing consumers**. The broker distributes deliveries among them based on consumer state, prefetch, and scheduling; **never assume every instance receives a copy**.

If you want both Billing and Notification to receive `order.created`, they must have **different queues**, each bound to the exchange.

### 5.3. Bindings can over-match due to overly broad patterns

An `order.#` binding accepts more events than `order.created`. It matches `order.cancelled`, `order.payment.completed`, and future expanded routing keys. Consumers may encounter unexpected messages if there is no clear classification/versioning strategy.

Conversely, an overly narrow binding keeps events out of the queue even though both exchange and queue exist. Draw up a **routing key and target queue table** before writing builders, then verify with sample messages.

### 5.4. Fanout and topic are not drop-in replacements

If *every* queue always needs *every* message from the same exchange, **fanout** can be simpler. If each queue needs different subsets like Billing/Notification/Analytics, **topic** is usually a better fit because binding keys express those filters.

### 5.5. The publisher does not know if a queue is missing

When publishing `order.created`, if only `orders.billing` exists with a matching binding, the message can still route to Billing. A **publisher confirm ACK** does not verify that expected queues like Notification and Analytics also received it. Even `mandatory=true` and publisher returns only detect when a message **routed to no queue at all**, rather than verifying a complete set of expected queues.

To ensure the topology has all intended consumers, validate queue/binding definitions at deployment time and monitor metrics instead of relying solely on publisher confirms.

## 6. ACK, retries, and dead-lettering per queue

Suppose a single publish of `order.created` has been routed to all three queues:

1. Billing processes successfully and ACKs the message in `orders.billing`.
2. Notification hits a network error and has not ACKed yet. The delivery can be redelivered to Notification per container/broker configuration.
3. Analytics processes successfully and ACKs the message in `orders.analytics`.

Billing's ACK **does not remove** the messages in Notification or Analytics, because each queue holds its own delivery. Conversely, when Notification requeues or sends its message to a dead-letter exchange, Billing's copy is not replayed by that mechanism.

| Mechanism | Actual scope | What to design |
| --- | --- | --- |
| Consumer ACK/NACK | Delivery on **one queue** | ACK only after logic succeeds; decide requeue behavior |
| Listener retry | Listener/container processing loop | Backoff, retry limit, error classification |
| Dead-letter exchange (DLX) | Policy/configuration of the **source queue generating dead letters** | DLX, binding, error queue, loop prevention |
| Prefetch/concurrency | Delivery dispatch to a queue's consumers | Load throttling and resource tuning |
| Publisher confirm | Publisher sending a message to the broker | Handle ACK/NACK or unknown outcomes |
| Idempotency | **Business logic** of each consumer | Prevent duplicate writes on redelivery or publisher retry |

For example, Billing may need short retries and a dedicated DLQ to avoid creating duplicate invoices. Notification may use longer backoff when an email provider fails. Analytics may process in batches. **Separating queues lets each domain have its own policy.**

### 6.1. Two kinds of duplication to distinguish

- **Intentional routing fan-out:** one publish to three queues produces three deliveries for **three distinct business domains**.
- **Unwanted duplicate deliveries:** the same business domain receives the same event multiple times due to publisher retries, consumer redelivery, or recovery replays. Requires a stable event ID and deduplication/idempotency.

Even though exchange routing does not place two copies into **one queue** due to overlapping bindings, that does not mean *exactly-once end-to-end*. RabbitMQ/Spring AMQP delivery confirmations, retries, and transactions do not automatically form an atomic transaction with a database; when you must guarantee event publishing after a DB commit, consider a transactional outbox.

## 7. Hands-on verification with RabbitMQ and Spring AMQP

### 7.1. Checking topology after the application connects

In a test environment with broker admin access, select the right vhost (e.g., `/orders`) and run:

```bash
# Check exchange types
rabbitmqctl list_exchanges -p /orders name type

# Check the three queues along with consumer count and pending messages
rabbitmqctl list_queues -p /orders name messages_ready messages_unacknowledged consumers

# Check the five bindings and routing keys
rabbitmqctl list_bindings -p /orders source_name destination_name routing_key
```

Look for the `orders.events` exchange, the three queues, and the **five bindings** described by your configuration. These admin CLI commands are separate from the application publishing/consuming over AMQP.

### 7.2. Sending events and verifying against the routing table

In your test application, invoke in turn:

```java
orderEventPublisher.created("ORD-1001");
orderEventPublisher.paymentCompleted("ORD-1002");
orderEventPublisher.shipped("ORD-1003");
orderEventPublisher.cancelled("ORD-1004");
```

When listeners are running and ACKing normally, expected logs:

| Event sent | Listeners that should receive |
| --- | --- |
| `created("ORD-1001")` | Billing, Notification, Analytics |
| `paymentCompleted("ORD-1002")` | Billing, Analytics |
| `shipped("ORD-1003")` | Notification, Analytics |
| `cancelled("ORD-1004")` | Analytics |

Log line order need not match table order due to asynchronous processing. If listeners consume continuously, pending messages may drop to **0** right after publishing; that does not mean routing failed. You can pause consumers in a test environment to observe queue depth, then resume them to verify delivery.

### 7.3. Testing overlapping bindings and missing bindings

**Testing overlapping bindings:** add binding `order.#` to `orders.billing` alongside `order.created`, then publish one `order.created` message with no consumers running. The Billing queue grows by **only one message** for that publish (assuming no other traffic, TTL, or active consumers). Note that the new binding also causes Billing to receive other `order.*` routing keys.

**Testing missing bindings:** delete **only the binding** `order.shipped` for `orders.notifications` in your test environment while keeping `order.#` to Analytics. Publish `order.shipped`: Analytics receives it, while Notification has no route. The publisher can still receive a confirm ACK because the message routed to Analytics.

In live production environments, altering bindings/queues can disrupt business operations. Run topology modification experiments in an isolated vhost and restore definitions before wrapping up.

### 7.4. Testing multiple consumers on one queue

Start a second instance with a listener on `orders.billing` (with proper configuration/permissions), then publish several `order.created` messages. Observe the Billing instances **sharing the workload**, rather than each instance receiving every message. Actual distribution depends on processing speed, prefetch, and ACK timing, so do not assume an exact 50/50 split.

## 8. Common errors and how to investigate

| Symptom | Likely cause | How to inspect |
| --- | --- | --- |
| None of the three listeners receive anything | Published to wrong exchange or vhost; exchange does not exist | Check connection, exchange name, vhost, publish logs |
| Only Analytics receives `order.created` | Missing exact binding for Billing/Notification | Run `list_bindings`; verify builders were declared by admin |
| Billing receives out-of-scope events | `order.#` binding or overly broad pattern present | Inspect all bindings targeting Billing |
| One message is handled by multiple **services**, mistaken for duplicates | Services use **different queues** | Verify each service receives a valid delivery via its own queue |
| One domain processes the same event twice | Publisher retry, consumer redelivery, or multiple publishes | Use event ID, inspect deliveries, and make business logic idempotent |
| Two instances on the same queue do not both get all messages | Competing consumers | Use separate queues if each domain needs its own copy |
| Notification errors cause backlog growth | ACK/retry failing in Notification | Check `messages_unacknowledged`, retry/DLX, consumer error logs |
| Binding declaration fails with `ACCESS_REFUSED` | User lacks required permissions on exchange/queue | Check vhost permissions; avoid overly broad grants |
| Queue declaration fails with `PRECONDITION_FAILED` | Same queue name with different attributes than existing queue | Compare durable/type/arguments and plan migration |
| No publisher return even though an expected queue is missing | Message still routed to another queue | Verify all expected bindings; do not treat returns as topology completeness checks |

When investigating, separate three stages: **publish to exchange**, **routing to queue**, and **consumer processing then ACK**. Each stage has different observability tools and failure modes.

## 9. Design principles when scaling the system

### Choose queues along business boundaries

Each independent domain should have its own queue when it needs separate deployment schedules, scaling, latency tolerances, or retry policies. Crowding too many unrelated workflows into one queue forces them to compete for consumer capacity and complicates backlog control.

### Define bindings according to the event contract

Use meaningful keys such as `order.created`, `order.payment.completed`, and `order.shipped`. Exact bindings prevent receiving unrelated events; topic wildcards subscribe to broader event families, but consumers must understand accompanying payload types and versions.

### Do not rely on consumer count to create subscriptions

One queue with multiple listeners is merely **multiple workers of the same subscription**. To add an independent subscriber, create a new queue and binding. Avoid switching to fanout just to patch bad binding keys when event filtering is actually required.

### Prepare for independent failures and duplicates

ACK results, retries, DLX, and progress tracking are independent per queue; publisher confirms do not certify all consumers finished. Use per-queue metrics such as `messages_ready`, `messages_unacknowledged`, consumer count, publish/deliver/ack rates, and DLQ depth for visibility.

## 10. Takeaways

**Multiple bindings on one queue** expand **the set of event types a consumer group receives**; multiple bindings matching the same message do not create duplicate copies inside one queue. **Multiple queues for one event** create **independent deliveries** so multiple domains can process concurrently.

With Spring AMQP, declare topology using `ExchangeBuilder`, `QueueBuilder`, and `BindingBuilder`, confirm `RabbitAdmin` created them in the right vhost, and verify with `RabbitTemplate` and `@RabbitListener`. For reliable asynchronous processing, pair accurate routing with **publisher confirms/returns, consumer acknowledgements, retries, dead-lettering, idempotency, and system observability**.

### References

- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Publish/Subscribe with Spring AMQP](https://www.rabbitmq.com/tutorials/tutorial-three-spring-amqp)
- [RabbitMQ — Routing with Spring AMQP](https://www.rabbitmq.com/tutorials/tutorial-four-spring-amqp)
- [RabbitMQ — Topics with Spring AMQP](https://www.rabbitmq.com/tutorials/tutorial-five-spring-amqp)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP Reference — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP Reference — Annotation-driven listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
