# Exchange, Queue, Binding, and Routing Key in AMQP 0.9.1

## Lesson Objectives

When integrating RabbitMQ with **Spring AMQP**, an application typically uses `RabbitTemplate` to publish messages and `@RabbitListener` to process them asynchronously. To route messages correctly, you need to understand the four components of the **AMQP 0.9.1 model**: **exchange**, **queue**, **binding**, and **routing key**. This is the foundation for building event flows, decoupling services, and adding confirmation, retry, dead-letter, and observability mechanisms in subsequent steps.

After this lesson, you will be able to:

- Explain how a message travels from a publisher to a consumer through an exchange and a queue.
- Distinguish between the routing key on a message and the binding key in a routing configuration.
- Choose the right `direct`, `topic`, `fanout`, or `headers` exchange based on business requirements.
- Declare a topology consisting of exchanges, queues, and bindings using Spring AMQP and verify the message path.
- Identify cases where messages do not reach a queue and understand the limits of each delivery guarantee mechanism.

> **Scope:** This lesson covers AMQP **0.9.1** and RabbitMQ's implementation of this protocol. Do not confuse the concepts and APIs below with AMQP 1.0, which has a different model.

## 1. Where Does a Message Go?

In AMQP 0.9.1, a publisher **sends messages to an exchange**, not directly into any queue. The exchange decides which queues will receive the message based on the exchange type, the routing key, and the bindings. Consumers receive messages from a queue.

```mermaid
flowchart LR
    P["Publisher<br/>RabbitTemplate"] -->|"basic.publish<br/>exchange + routing key"| E{"Exchange"}
    E -->|"binding A matches"| Q1[("Queue A")]
    E -->|"binding B matches"| Q2[("Queue B")]
    Q1 --> C1["Consumer A<br/>@RabbitListener"]
    Q2 --> C2["Consumer B<br/>@RabbitListener"]
```

A single publish command can lead to different outcomes:

- **No queue matches:** the message is not placed into any queue; what happens next depends on `mandatory`, an alternate exchange, or related configuration.
- **One queue matches:** the message is routed to that queue to wait for a consumer.
- **Multiple queues match:** each matched queue receives its own copy; consumers of different queues can process the same event.

If a queue has multiple bindings that all match the same message, RabbitMQ still places **only one copy into that queue**. Conversely, if multiple consumers read from **one queue**, they normally share the messages following the *competing consumers* model: each delivery of a message goes to only one consumer at a time, with the possibility of redelivery if processing fails.

## 2. Four Core Components

| Component | Who creates or uses it? | Role |
|---|---|---|
| **Exchange** | Declared by the application or administrator; chosen by the publisher when sending | Receives messages and applies routing rules to queues. A typical exchange is not where messages are stored while waiting to be processed. |
| **Queue** | Declared by the application or administrator; subscribed to by consumers | Holds routed messages until they are delivered/processed according to the broker's policy. |
| **Binding** | Declared to connect an exchange to a queue | A rule determining whether a queue should receive messages from an exchange. A queue can have multiple bindings, including from multiple exchanges. |
| **Routing key** | Set by the publisher on each `basic.publish` | A string used by the exchange when routing (how it is used depends on the exchange type). |

### Exchange: Where the Route Is Decided

An exchange has a **name** and a **type** (such as `direct` or `topic`). The application sends a message with an exchange name and a routing key; the broker processes the message according to the bindings on that exchange.

For example, the publisher calls:

```java
rabbitTemplate.convertAndSend(
    "orders.events",   // exchange name
    "order.created",   // routing key for this publish
    "orderId=42"       // message payload
);
```

This code **does not specify a destination queue**. Which queue receives `orderId=42` depends on the bindings on the `orders.events` exchange.

### Queue: Where Consumers Read Messages

A queue has a name and configuration properties, for example:

- **Durable:** the queue definition survives a broker restart. This **does not automatically guarantee** that all messages in the queue remain intact after a crash; you also need to consider message persistence, storage mechanisms, and publisher confirms.
- **Exclusive:** a queue bound to a single connection; typically used for temporary needs and deleted when the owning connection closes.
- **Auto-delete:** the queue can be deleted after the last consumer unsubscribes, provided the queue has had at least one consumer.
- **Arguments:** additional parameters such as dead-letter exchange, TTL, or queue type, depending on RabbitMQ capabilities.

Two consumers listening on `billing.orders` **does not mean each consumer receives every message**. If you want two independent business processes to both receive an event, use **two separate queues**, each with an appropriate binding.

### Binding: The Rule Connecting Exchange and Queue

A binding is a directed link from an exchange to a queue. For a `direct` or `topic` exchange, a binding usually carries a **binding key**:

```text
orders.events (topic)
  ├── binding key: order.created ──> billing.orders
  ├── binding key: order.#       ──> audit.orders
  └── binding key: order.shipped ──> shipping.orders
```

A **binding key** is the condition configured on the link; a **routing key** is the value the publisher sends along with the message. They are not the same field. With a `topic` exchange, a binding key can contain wildcards; the message's routing key is usually specific words.

### Routing Key: The Routing Label of a Publish

For example, `order.created`, `order.shipped`, `payment.failed`. A routing key:

- Is chosen by the **publisher** at publish time, not set by `@RabbitListener`.
- Is case-sensitive: `order.created` is different from `Order.Created`.
- Is not a queue name, except in the special case of the **default exchange**.
- May be ignored by some exchange types, such as `fanout`.

## 3. Exchange Types and Binding Matching

| Exchange type | Routing rule | Suitable scenarios |
|---|---|---|
| **Direct** | The routing key must **exactly equal** the binding key. | Dispatching by task code or fixed event type. |
| **Topic** | The routing key is matched against a binding key pattern with `*` and `#`. | Publishing events by group, business domain, and topic hierarchy. |
| **Fanout** | Sends to **every queue bound** to the exchange; ignores the routing key. | Broadcasting notifications to multiple independent systems. |
| **Headers** | Matches message headers against binding arguments such as `x-match=all` or `x-match=any`; the routing key is not decisive. | Rules based on metadata rather than a single routing string. |

### Direct Exchange

Suppose the `payments.direct` exchange has two bindings:

```text
payments.direct ── "payment.succeeded" ──> receipts.queue
                └─ "payment.failed"    ──> alerts.queue
```

A message with routing key `payment.failed` goes to `alerts.queue`, not `receipts.queue`. `payment.*` **does not act as a wildcard** in a direct exchange; it is just an ordinary string. If two queues have the binding key `payment.failed`, both queues receive a copy.

### Topic Exchange

A topic exchange splits routing keys by dots (`.`). A binding key has two wildcards:

- `*`: matches **exactly one word** between dots.
- `#`: matches **zero or more words**.

Examples:

| Binding key | Routing key | Matches? | Explanation |
|---|---|---|---|
| `order.*` | `order.created` | Yes | `*` matches the single word `created`. |
| `order.*` | `order.created.eu` | No | There are two words after `order`. |
| `order.#` | `order.created.eu` | Yes | `#` matches multiple words. |
| `*.failed` | `payment.failed` | Yes | Matches any domain ending in `failed` with two words. |
| `*.failed` | `payment.card.failed` | No | Has three words, exceeding the two-word pattern. |
| `order.created` | `order.shipped` | No | Not an exact match. |

You should establish a consistent naming convention such as `<domain>.<action>` or `<domain>.<entity>.<action>`. For example, if a team chooses `order.created`, bindings must match that convention; `orders.created` is a different routing key.

### Fanout and Headers Exchanges

`fanout` is suitable when all bound queues need to receive notifications, such as cache invalidation updates across separate services. Publishing with the routing key `cache.invalidated` does not make fanout filter by that key.

`headers` is suitable for rules such as `format=pdf` **and** `region=apac`. A binding can require `x-match=all` (all conditions must match) or `x-match=any` (at least one condition must match). A headers exchange is less common than a topic exchange in business event design; only choose it when you genuinely need to filter on multiple header attributes.

### Default Exchange: A Common Source of Confusion

RabbitMQ has a **default exchange**, which is a direct exchange identified by the empty string `""`. When a queue is declared, RabbitMQ automatically creates a binding from the default exchange to the queue with a binding key **equal to the queue name**.

```java
// Send to the "billing.orders" queue through the default exchange.
rabbitTemplate.convertAndSend("", "billing.orders", "orderId=42");
```

This call looks like sending directly to a queue, yet it still goes through an exchange. If you publish to the `orders.events` exchange, the routing key `billing.orders` **does not automatically** route to the queue of the same name; an appropriate binding must exist.

## 4. Analyzing an Order Topology

An ordering system wants:

1. The billing service to receive **order created** events.
2. The audit service to receive **all order-related events**.
3. The shipping service to receive **order shipped** events.

We choose the `orders.events` topic exchange with the following topology:

```mermaid
flowchart LR
    P["Order Service"] --> E{"orders.events<br/>(topic)"}
    E -->|"order.created"| B[("billing.orders")]
    E -->|"order.#"| A[("audit.orders")]
    E -->|"order.shipped"| S[("shipping.orders")]
    B --> BC["Billing consumer"]
    A --> AC["Audit consumer"]
    S --> SC["Shipping consumer"]
```

With the bindings above, the expected routing results are:

| Published routing key | `billing.orders` | `audit.orders` | `shipping.orders` |
|---|:---:|:---:|:---:|
| `order.created` | Receives | Receives | — |
| `order.shipped` | — | Receives | Receives |
| `order.cancelled` | — | Receives | — |
| `inventory.updated` | — | — | — |

On the `order.created` row, **one publish** produces two copies routed to **two queues**. The billing consumer processes its copy without blocking the audit consumer. Meanwhile, if billing scales up to three instances reading `billing.orders`, those three instances share the load of the **same queue**, rather than receiving three copies of the event.

## 5. Declaring Exchanges, Queues, and Bindings with Spring AMQP

The following example uses Spring Boot with the `spring-boot-starter-amqp` dependency and a RabbitMQ broker running at `localhost:5672`. The code snippets belong to the same Spring Boot application; each class is placed in its own corresponding Java file.

**Gradle dependency** (add to the application's `dependencies` section):

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

**Connection configuration** (e.g., `application.yml` for a local environment):

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

The `guest/guest` credentials are usually only suitable for testing on a local machine; use appropriate accounts and configuration in real deployments.

### Step 1: Declare the Topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingConfig {
    public static final String EXCHANGE = "orders.events";
    public static final String BILLING_QUEUE = "billing.orders";
    public static final String AUDIT_QUEUE = "audit.orders";
    public static final String SHIPPING_QUEUE = "shipping.orders";

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable(BILLING_QUEUE).build();
    }

    @Bean
    Queue auditQueue() {
        return QueueBuilder.durable(AUDIT_QUEUE).build();
    }

    @Bean
    Queue shippingQueue() {
        return QueueBuilder.durable(SHIPPING_QUEUE).build();
    }

    @Bean
    Binding billingBinding(@Qualifier("billingQueue") Queue billingQueue,
                           TopicExchange ordersExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersExchange).with("order.created");
    }

    @Bean
    Binding auditBinding(@Qualifier("auditQueue") Queue auditQueue,
                         TopicExchange ordersExchange) {
        return BindingBuilder.bind(auditQueue)
                .to(ordersExchange).with("order.#");
    }

    @Bean
    Binding shippingBinding(@Qualifier("shippingQueue") Queue shippingQueue,
                            TopicExchange ordersExchange) {
        return BindingBuilder.bind(shippingQueue)
                .to(ordersExchange).with("order.shipped");
    }
}
```

Spring AMQP provides `Exchange`, `Queue`, and `Binding` beans. In a standard Spring Boot application, `RabbitAdmin` automatically declares these beans on the broker once a connection is established. The `true` argument in `TopicExchange(EXCHANGE, true, false)` means the exchange is durable; `false` means it is not auto-delete.

Because there are three beans of type `Queue`, the example uses `@Qualifier` to explicitly specify which queue is injected into each binding. If you rename a `@Bean` method, update the corresponding name in `@Qualifier`.

### Step 2: Publisher Sends Events

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void orderCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderMessagingConfig.EXCHANGE,
                "order.created",
                "orderId=" + orderId);
    }

    public void orderShipped(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderMessagingConfig.EXCHANGE,
                "order.shipped",
                "orderId=" + orderId);
    }
}
```

Here the payload is a `String` to focus on routing; when using objects/JSON in a real application, configure a message converter and a data contract between the publisher and consumer.

### Step 3: Consumer Reads from Queues

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumers {
    @RabbitListener(queues = OrderMessagingConfig.BILLING_QUEUE)
    public void handleBilling(String payload) {
        System.out.println("Billing: " + payload);
    }

    @RabbitListener(queues = OrderMessagingConfig.AUDIT_QUEUE)
    public void handleAudit(String payload) {
        System.out.println("Audit: " + payload);
    }

    @RabbitListener(queues = OrderMessagingConfig.SHIPPING_QUEUE)
    public void handleShipping(String payload) {
        System.out.println("Shipping: " + payload);
    }
}
```

If you call `orderCreated("42")`, the console is expected to show **Billing** and **Audit** (order is not guaranteed). If you call `orderShipped("42")`, the console is expected to show **Audit** and **Shipping**. Nothing in `@RabbitListener` causes it to receive messages from outside the specified queue.

### Step 4: Observe in RabbitMQ

You can run a test broker with Docker:

```bash
docker run -d --name rabbitmq-amqp \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Open the management UI at `http://localhost:15672` to verify:

1. **Exchanges:** `orders.events` exists with type `topic`.
2. **Queues and Streams:** the three queues `billing.orders`, `audit.orders`, and `shipping.orders` exist.
3. **Bindings:** each queue is bound to the exchange with `order.created`, `order.#`, and `order.shipped` respectively.
4. **Publish message:** publish from the `orders.events` exchange with routing key `order.created` to observe message counts entering the queues or consumer logs. If consumers are active, messages may be processed immediately, so the `Ready` count quickly drops to 0.

In RabbitMQ, redeclaring an exchange or queue with the same name and incompatible properties can raise a `PRECONDITION_FAILED` error. For example, do not change an existing durable queue to non-durable simply by editing Java code; design topology changes in a controlled manner.

## 6. Common Mental Traps and Reliability Connections

| Situation | Correct understanding and how to check |
|---|---|
| Published a message, but consumer does not receive it | Verify **exchange name**, **exchange type**, **routing key**, **binding**, **queue name**, and whether the consumer is actually reading that queue. |
| Used `order.*` expecting to receive `order.created.eu` | `*` only matches one word; consider `order.#` if you actually want to match sub-branches as well. |
| Created two `@RabbitListener` methods on the same queue to broadcast an event to two services | Listeners compete for messages from **one queue**. If both services should receive every event, declare two separate queues with two bindings. |
| Sent to an existing exchange with no matching binding | The broker may accept the publish even though it cannot route to any queue. Use unroutable detection mechanisms like `mandatory`/returned messages or design an appropriate alternate exchange. |
| Thinking a durable queue means processing is already guaranteed | Durable protects the queue definition. Reliability also involves persistent messages, publisher confirms, consumer acknowledgements, retry/DLX, and duplicate handling. |
| Confusing publisher confirm with consumer acknowledgement | **Publisher confirm** is the broker's response regarding publishing; **consumer acknowledgement** is the response regarding delivery/processing on the consumer side. They are independent. |

Regarding message delivery paths, clearly separate **three questions**:

1. **Was it routed to a queue?** Check exchange, binding, and routing key; consider `mandatory` together with publisher returns when you need to detect unroutable messages.
2. **How did the broker accept/store the message?** Check publisher confirms, durable topology, persistent delivery mode, and queue type; do not infer data durability solely from a successful `convertAndSend` call.
3. **Did the consumer process it successfully?** Check the listener container's acknowledgement mode, retry/requeue, dead-letter handling, and business idempotency.

By default, many Spring AMQP listener configurations use the **container** acknowledgement mode (`AcknowledgeMode.AUTO`): the framework sends an acknowledgement after the listener method completes successfully. This is **different** from AMQP `autoAck`/`noAck`, where the broker considers a message acknowledged immediately upon delivery. If the listener throws an exception, the actual reject/requeue/retry behavior depends on container configuration and error handling policies; do not assume a message is always automatically moved to a dead-letter queue.

## 7. Self-Check Exercise

Suppose a topic exchange named `notifications.events` has the following bindings:

```text
notifications.events
  ├─ "user.created"  ──> welcome.email
  ├─ "user.#"        ──> audit.user
  └─ "*.failed"      ──> alerts.failure
```

Predict the destination queues for the following routing keys before checking the answers:

| Routing key | Queues receiving the message |
|---|---|
| `user.created` | `welcome.email`, `audit.user` |
| `user.deleted` | `audit.user` |
| `payment.failed` | `alerts.failure` |
| `user.login.failed` | `audit.user`; does **not** match `*.failed` because it has three words |
| `inventory.updated` | No queue matches |

Try adding a `user.*` binding to the `alerts.failure` queue. Now `user.created` will be routed to all three queues, while `user.login.failed` still does not match the new binding because it has three words. If you need all `user` events to go into a queue, use `user.#` instead of `user.*`.

## Key Takeaways

- **Publisher → exchange → (binding) → queue → consumer** is the core flow of AMQP 0.9.1.
- A **routing key** accompanies a publish; a **binding key** is the condition registered between an exchange and a queue.
- **Direct** matches exactly; **topic** supports `*`/`#`; **fanout** broadcasts to all bound queues; **headers** evaluates metadata.
- **Each routed queue receives its own copy**; multiple consumers on the same queue share the workload.
- Correct routing is only the first step. For reliable asynchronous processing with Spring AMQP, continue controlling publisher confirms, consumer acknowledgements, retries, dead-lettering, and observability.
