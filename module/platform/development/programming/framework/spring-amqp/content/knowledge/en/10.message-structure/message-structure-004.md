# Delivery mode and the meaning of persistent messages

Is a message successfully published to RabbitMQ guaranteed to survive a broker restart? The answer depends on the **message's delivery mode**, the **queue's durability**, the **storage mechanism of the queue type**, and how the producer receives confirmation from the broker. Simply seeing the word `persistent` in message properties is not enough to conclude that a message cannot be lost.

This lesson belongs to the **Message Structure** chapter of the **SPRING_AMQP** module. We will progress from the AMQP 0-9-1 `delivery_mode` property to how Spring AMQP represents it with `MessageDeliveryMode`; practice with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; and then place it in the broader picture of delivery confirmations, retries, dead-lettering, transactions, and observability to build reliable asynchronous processing.

After this lesson, you will be able to:

- Distinguish between `delivery_mode=1` (non-persistent) and `delivery_mode=2` (persistent) in AMQP 0-9-1.
- Specify and inspect `MessageDeliveryMode` when sending messages with `RabbitTemplate`.
- Explain why a **persistent message** sent to a **non-durable queue** can still be lost after a broker restart.
- Understand the relationship between delivery mode, durable queues, publisher confirms, and consumer ACKs.
- Identify scenarios where persistent messages can still be lost or processed twice.
- Choose configurations and verify them with realistic workloads instead of inferring from a single property.

> **Scope:** This content covers RabbitMQ over **AMQP 0-9-1** with Spring AMQP. Queue types such as classic, quorum, and RabbitMQ streams have different storage mechanisms; do not extrapolate all `delivery_mode` semantics of classic queues to every queue type. Examples use `spring-boot-starter-amqp` and `String` payloads for ease of observation.

## 1. Where does delivery mode live in a message?

An AMQP message has a **body** and a set of **properties/headers**. The body carries business data; properties carry metadata such as content type, message ID, correlation ID, expiration, priority, and **delivery mode**.

```mermaid
flowchart LR
    P[Spring producer] --> M["Message<br/>Properties: delivery_mode=2<br/>Body: order-123"]
    M --> X[Exchange]
    X -->|binding / routing key| Q[(Queue)]
    Q --> C[Spring listener]
```

| Component | Example | Role |
| --- | --- | --- |
| Body | `{"orderId":"O-123"}` | Event/job content. |
| `contentType` | `application/json` | Payload format hint so the receiver can convert it. |
| `messageId` | `6d1f…` | Message identifier for tracing or deduplication if used by the application. |
| `correlationId` | `req-42` | Associates the message with a corresponding business flow/request. |
| `deliveryMode` | `PERSISTENT` | Requests the broker to handle message durability per queue semantics. |
| Routing key | `order.created` | Publish argument for exchange routing; not a delivery mode property. |

At the AMQP 0-9-1 level, delivery mode is a property of **basic content properties**:

| AMQP `delivery_mode` | Spring AMQP `MessageDeliveryMode` | Meaning |
| --- | --- | --- |
| `1` | `NON_PERSISTENT` | The message does not request durability guarantees across restarts under persistent messaging semantics. |
| `2` | `PERSISTENT` | The message is marked for durable broker storage when supported by the queue type and configuration. |
| Unset | Depends on how the client/converter initializes the message | Never assume it is always persistent; inspect actual behavior. |

**Delivery mode is set per message at publish time**, not as a global property of an exchange, queue, or `@RabbitListener`. Two messages entering the same queue can be published with different delivery modes if the queue type supports it.

## 2. What does persistent mean, and what does it not mean?

For **classic queues**, this can be understood as:

- A **persistent message** is marked `delivery_mode=2` so RabbitMQ persists it to storage when routed to a durable queue.
- A **non-persistent message** does not carry the same guarantee of surviving a broker restart. The broker may still page transient messages to disk due to resource management; `NON_PERSISTENT` does not mean “never touches disk”.
- A **durable queue** keeps its definition across a broker restart, but `durable=true` does not automatically convert transient messages in that queue into persistent ones.

### 2.1. Queue durability × message delivery mode matrix

| Queue | Message | Expectation on broker restart |
| --- | --- | --- |
| **Non-durable** | `NON_PERSISTENT` | The queue disappears; the message is no longer available. |
| **Non-durable** | `PERSISTENT` | The queue still disappears; the persistent flag cannot save the message when the queue is deleted. |
| **Durable** | `NON_PERSISTENT` | The queue definition survives, but transient messages should not be expected to survive a restart. |
| **Durable** | `PERSISTENT` | The foundational combination for messages to be recovered after a restart **per queue/broker guarantees**, not an absolute promise across every failure mode. |

This matrix is the foundational model for classic queues. With **quorum queues**, the broker uses its own storage/replication mechanism, and `delivery_mode=1` should not be used as a guaranteed way to avoid disk writes. With **streams**, the model is an append-only log with retention and replay; classic queue `delivery_mode` does not fully describe stream semantics.

### 2.2. Exchange and binding durability also matter

For a publisher to send messages to the right queue **after** recovery:

1. The exchange is declared with appropriate durability attributes.
2. The target queue survives the restart or is properly redeclared before the producer starts publishing.
3. The binding connecting the exchange to the queue remains valid or is properly redeclared.
4. Messages are routed to the queue and satisfy the storage requirements of that queue type.

Calling `RabbitTemplate.convertAndSend("orders.x", "order.created", body)` does not automatically create exchanges, queues, and bindings. Spring AMQP can use `RabbitAdmin` to declare resources from corresponding beans, but this depends on connections, permissions, and configuration.

### 2.3. Persistent does not mean “never lost”

Several critical scenarios:

- **Publisher receives no explicit confirmation:** the application may send and lose connection before knowing whether the broker accepted and stored the message.
- **Exchange routing fails:** a persistent message still reaches no queue if the routing key/binding is wrong and there is no fallback route.
- **Queue node or disk fails:** a classic queue residing on a single node has no automatic replicas on other nodes; the persistent flag cannot recover lost disk data.
- **TTL, max-length, dead-lettering, or admin deletes the queue:** persistent messages can still expire, be evicted, move elsewhere, or be lost when the queue is deleted.
- **Consumer receives but fails to finish processing:** the message must still go through ACK/NACK/requeue; persistence does not guarantee the correctness of business side effects.

**In summary, persistent is a condition at the message storage layer**, not an end-to-end guarantee of “zero loss, zero duplicates, and exactly-once processing”.

## 3. Setting delivery mode with Spring AMQP

In Spring AMQP, `MessageDeliveryMode` is an enum in `org.springframework.amqp.core`:

```java
import org.springframework.amqp.core.MessageDeliveryMode;

MessageDeliveryMode persistent = MessageDeliveryMode.PERSISTENT;
MessageDeliveryMode transientMode = MessageDeliveryMode.NON_PERSISTENT;
```

Spring AMQP applications commonly produce persistent messages by default when using `RabbitTemplate` and the default converter; however, **do not rely blindly on defaults across every converter, library, and configuration**. When durability is part of the communication contract, set delivery mode explicitly and verify the behavior in broker/integration tests.

### 3.1. `convertAndSend` with `MessagePostProcessor`

Most commonly, you send an object and adjust properties before publishing:

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events.x",
                "order.created",
                orderId,
                message -> {
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties().setMessageId(orderId);
                    return message;
                });
    }
}
```

`MessagePostProcessor` receives the `org.springframework.amqp.core.Message` built by the converter and allows adjusting properties before handing it to the RabbitMQ client. Using the business ID as `messageId` here is purely illustrative; production systems need to distinguish the **event/message** ID from the **business entity** ID when an order emits multiple events.

If a business event is purely ephemeral, it can be sent non-persistently:

```java
rabbitTemplate.convertAndSend(
        "telemetry.x", "ui.heartbeat", "online",
        message -> {
            message.getMessageProperties()
                    .setDeliveryMode(MessageDeliveryMode.NON_PERSISTENT);
            return message;
        });
```

**Note:** Non-persistent does not guarantee “faster” performance for every queue or workload. On quorum queues, the broker may still persist entries per its protocol; only benchmarking reveals the real impact.

### 3.2. Building a `Message` directly and calling `send`

When you need explicit control over body, content type, and delivery mode:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public void sendRaw(RabbitTemplate template) {
    MessageProperties properties = new MessageProperties();
    properties.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
    properties.setContentEncoding("UTF-8");
    properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
    properties.setMessageId("event-001");

    Message message = new Message(
            "order-created:O-123".getBytes(StandardCharsets.UTF_8),
            properties);

    template.send("orders.events.x", "order.created", message);
}
```

Note that `Message` here is **Spring AMQP Message**, not `org.springframework.messaging.Message`. The two abstractions serve different purposes; avoid importing the wrong one.

### 3.3. Declaring a matching exchange, queue, and binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderMessageTopology {
    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.events.x", true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable("orders.audit.q")
                .withArgument("x-queue-type", "classic")
                .build();
    }

    @Bean
    Binding ordersBinding(
            @Qualifier("ordersQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("order.created");
    }
}
```

`new DirectExchange("orders.events.x", true, false)` declares a durable, non-auto-delete exchange. `orders.audit.q` is a **durable classic queue**. When this configuration is declared successfully and the producer sends `PERSISTENT` messages, you have the basic foundation to expect messages to survive a broker restart, within the limitations noted earlier.

> If the queue already exists as a quorum queue or with different arguments, changing code to `classic` can trigger `PRECONDITION_FAILED`. Test with a new queue name rather than changing queue type on a queue that already holds a backlog.

## 4. How does the consumer observe delivery mode?

A Spring AMQP consumer receives messages from a queue using `@RabbitListener`. The listener does not decide how the message was previously stored: delivery mode is decided by the **producer at publish time**, combined with how the **broker stores the message**.

Example receiving a raw AMQP message:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderAuditListener {
    @RabbitListener(queues = "orders.audit.q")
    public void onMessage(Message message) {
        var props = message.getMessageProperties();
        MessageDeliveryMode received = props.getReceivedDeliveryMode();
        String body = new String(
                message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
                "id=%s, receivedDeliveryMode=%s, body=%s%n",
                props.getMessageId(), received, body);

        // After idempotency check, process and persist business state.
    }
}
```

Spring AMQP distinguishes the **outgoing** property `getDeliveryMode()` from the **received** property `getReceivedDeliveryMode()`. When inspecting the delivery mode of a received message, use `getReceivedDeliveryMode()`. Do not infer it from the default value of a newly instantiated `MessageProperties` on the sending side.

**Do not reset delivery mode in a listener expecting the message in the queue to be upgraded to persistent.** By the time the consumer receives the message, broker storage and delivery have already occurred. If the consumer wants to emit a new downstream message (such as a processing result or forwarding to another queue), it must set the delivery mode on that **new publish**.

### 4.1. `@RabbitListener` receiving payload only

If the listener only needs the payload:

```java
@RabbitListener(queues = "orders.audit.q")
public void onOrder(String orderId) {
    // Process content; container will ACK per acknowledge mode.
}
```

Receiving a `String` does not mean the message lacked properties; the converter extracted the body to pass to the method. When you need to inspect delivery mode metadata, switch to receiving `Message` or use Spring AMQP's appropriate header/API bindings.

## 5. Three confirmation layers often confused with persistence

To achieve reliable delivery, distinguish the following mechanisms:

| Mechanism | Who sends and who receives? | What question does it answer? | What does it NOT guarantee? |
| --- | --- | --- | --- |
| **Persistent delivery mode** | Producer sets property, broker acts on storage. | Was the message requested to be stored durably? | Whether the broker received it or finished processing. |
| **Publisher confirm** | Broker responds to publisher. | Has the broker handled the publish up to the queue type's confirmation point? | Whether the consumer finished business processing. |
| **Publisher return** | Broker returns an unroutable message when `mandatory` and conditions apply. | Was the message unroutable? | Whether every subscriber received and processed it. |
| **Consumer ACK** | Consumer/container confirms to broker. | Has this delivery been acknowledged by the consumer so the broker can remove it per queue semantics? | Whether external side effects were exactly-once. |
| **Business acknowledgement** | Business system records status/notification. | Is the work complete per the business contract? | Does not replace AMQP-layer confirmations. |

```mermaid
sequenceDiagram
    participant P as Spring publisher
    participant X as RabbitMQ exchange
    participant Q as Durable queue
    participant C as Consumer
    participant DB as Business DB
    P->>X: basic.publish + delivery_mode=2
    X->>Q: Route + broker stores per queue semantics
    Q-->>P: Publisher confirm
    Q->>C: basic.deliver
    C->>DB: Execute business logic
    DB-->>C: Commit succeeded
    C-->>Q: basic.ack
    Note over P,Q: Confirm does not mean consumer ACK
    Note over C,DB: ACK can be lost after DB commit
```

### 5.1. Why do publisher confirms matter?

If a producer simply calls:

```java
rabbitTemplate.convertAndSend(
        "orders.events.x", "order.created", "O-123");
```

the method returning does not mean the broker stored the message durably. A connection failure can occur between the moment the publish is written and the moment the broker accepts it. The producer must explicitly detect failures and handle uncertain outcomes.

Spring Boot commonly supports:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

- `publisher-confirm-type: correlated` enables publisher confirms linked to publish/correlation data.
- `publisher-returns: true` enables receiving returned messages from the broker.
- `mandatory: true` instructs the broker to return unroutable messages when no matching queue exists, instead of silently dropping them by default.

The application must also **register confirm/return handlers** or await the `CorrelationData` future to decide how to react. Merely declaring properties does not automatically create retries, producer-side persistence, or business error handling.

Example centralizing callback registration:

```java
import jakarta.annotation.PostConstruct;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class PublishFeedback {
    private final RabbitTemplate rabbitTemplate;

    PublishFeedback(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @PostConstruct
    void register() {
        rabbitTemplate.setConfirmCallback((correlationData, ack, cause) -> {
            if (!ack) {
                System.err.println("Broker NACK: " + cause);
                // Record failure event, perform controlled retry, or alert.
            }
        });

        rabbitTemplate.setReturnsCallback(returned -> {
            System.err.println(
                    "Unroutable message: " + returned.getReplyText());
            // Verify exchange/routing key/binding.
        });
    }
}
```

A single `RabbitTemplate` can only hold one confirm/return callback per its callback model; do not let multiple independent components overwrite each other's callbacks. In production systems, manage correlation IDs, metrics, retry policies, and publisher state in one clear place. `jakarta.annotation.PostConstruct` is the namespace for modern Spring Boot lines; legacy versions must use the matching package.

**Persistent + publisher confirm** strengthens reliability between producer and broker: for a durable message routed into a supporting queue, a confirm reflects that the broker accepted/stored it per its mechanism. It still does not replace replication, backups, or consumer error handling.

### 5.2. What happens when publishing with no matching queue?

Suppose a message has `delivery_mode=2`, but the producer uses routing key `order.cretaed` (a typo) while the binding is `order.created`.

```mermaid
flowchart LR
    P[Persistent publish] --> X[Exchange]
    X -->|No matching binding| U[Unroutable]
    U -->|mandatory=true| R[Returned message]
    U -->|mandatory=false, no alternate route| D[Reaches no queue]
```

The persistent flag **does not fix routing errors**. You must validate exchanges, bindings, routing keys, and configure `mandatory`/returns or an alternate exchange as needed. A broker can confirm a publish as accepted even when it did not route to your intended queue; never use confirms as sole proof of delivery to a subscriber.

### 5.3. ACK and duplicate message handling

Consumer scenario:

1. Receives a persistent message with `messageId=E-1001`.
2. Updates the database successfully.
3. Process crashes **before ACK reaches the broker**.
4. The broker still holds the unacknowledged delivery and can redeliver the message.
5. Another consumer receives `E-1001` again and risks applying the update a second time.

Persistent **does not provide exactly-once processing**. To mitigate redeliveries, consumers need idempotency keyed by event/job ID, unique constraints, business state checks, and database transactions where appropriate.

### 5.4. RabbitMQ transactions and databases

Spring AMQP provides transaction support for RabbitMQ channels and can coordinate with Spring transaction management depending on configuration, yet there is **no default atomic distributed transaction** between broker and database. If you need to persist order data and publish a related event consistently, evaluate **transactional outbox**, idempotent consumers, or other consistency patterns; the persistent flag does not solve the dual-write problem.

## 6. Queue types can change practical semantics

Not every queue type interprets delivery mode the exact same way.

| Queue type | Durability characteristics | What to note |
| --- | --- | --- |
| **Classic queue** | Queue data lives on a single node; for durable queues, persistent messages are stored using the broker's persistent store. | Can lose availability or data if the node/disk holding the queue fails. |
| **Quorum queue** | Replicated queue via quorum with its own log/persistence mechanism. | Do not use `NON_PERSISTENT` to assume zero disk writes; inspect quorum, replica count, and publisher confirms. |
| **Stream** | Data stored as a log with retention and offset/replay. | Retention, replication, and offsets matter more than the simple classic `delivery_mode` view. |

For systems requiring node-level fault tolerance at the queue layer, merely setting `durable=true` or `delivery_mode=2` does not turn a classic queue into a replicated queue. Choose the right queue type; if migrating from classic to quorum, plan to **create a new queue and migrate the backlog**. Do not change `x-queue-type` on an existing queue expecting data to convert automatically.

### 6.1. A persistent message can still be dead-lettered

Delivery mode does not exempt a message from TTL, queue max-length limits, or rejections:

```java
@Bean
Queue limitedAuditQueue() {
    return QueueBuilder.durable("orders.audit.limited.q")
            .withArgument("x-queue-type", "classic")
            .ttl(300_000)
            .deadLetterExchange("orders.dlx")
            .build();
}
```

If the message is not processed within the queue's TTL, the broker may dead-letter it (if a valid DLX exists) or drop it. **Persistent does not mean stored forever**. In production, prefer broker policies for TTL and DLX when dynamic updates are needed, rather than always hardcoding `x-*` arguments in `QueueBuilder`.

This snippet is an **alternative configuration example**; do not declare the same name `orders.audit.q` with conflicting attributes in the same system.

## 7. When to choose persistent vs. non-persistent?

Choosing delivery mode should stem from **acceptable data loss tolerance** and how the system recovers work, rather than trying to shave latency blindly.

| Use case | Initial choice | Rationale and conditions |
| --- | --- | --- |
| Order processing command | `PERSISTENT` to a durable queue; consider quorum | Must not lose commands on broker restart; requires confirms, idempotency, and proper HA. |
| Invoice generation job | `PERSISTENT` to a durable queue | Critical side effect; requires bounded retries, DLQ, and business state tracking. |
| Transactional email sending | Usually `PERSISTENT` | Backlog recovery needed, while still guarding against duplicate emails. |
| Resendable telemetry heartbeat | Can be `NON_PERSISTENT` if queue type and architecture fit | Losing a few heartbeats is acceptable; current signal matters most. |
| Short-lived UI state with another source of truth | Can be `NON_PERSISTENT` | Data can be reconstructed; needs TTL or replacement strategy on loss. |
| Audit events kept long-term for replay | Does not rely on delivery mode alone; consider streams/event stores | Needs retention, offsets, schemas, and historical replay strategy. |

For critical business data, choosing `PERSISTENT` is typically the **starting point**, followed by evaluating queue type, replication, publish confirms, deduplication, and backups. For droppable telemetry, choosing `NON_PERSISTENT` does not eliminate the need for alerts: growing backlogs, dead consumers, or broker flow control still affect the system.

### 7.1. Do not equate persistent with low throughput

Persisting messages can impact disk I/O and broker publish-confirm latency. However, actual performance also depends on batching, message size, network, queue configuration, publisher confirms, consumer throughput, and broker resources.

**How to benchmark properly:** run two workloads with identical payload sizes, publish rates, and consumer counts; vary only delivery mode on a **queue type with comparable semantics**; observe throughput, p95 latency, disk I/O, memory alarms, and ready/unacked counts. Do not extrapolate quorum/stream behavior solely from classic queue benchmarks.

## 8. Designing a safer publish flow

A reliable publish flow must answer three questions:

1. **Before publish:** Where is the source record of the message? If the publisher crashes before sending, is there a way to replay it?
2. **During publish:** Is the message marked persistent? Are the exchange/binding/queue correct? Did the broker confirm? Was the message returned?
3. **After publish:** If the consumer fails, times out, or processes duplicates, how do you detect and recover without executing side effects twice?

```mermaid
flowchart TD
    A[Receive business request] --> B[Persist state / outbox if needed]
    B --> C[Publish PERSISTENT message]
    C --> D{Broker confirm?}
    D -->|NACK or unknown| E[Log error, check state, controlled retry]
    D -->|ACK| F{Returned message?}
    F -->|Yes| G[Inspect routing/binding/queue]
    F -->|No| H[Consumer processes idempotently]
    H --> I{Succeeded?}
    I -->|Yes| J[ACK and save business state]
    I -->|No| K[Bounded retry or DLQ]
```

This diagram is a **conceptual** flow, not a strict callback ordering in every asynchronous scenario. With publisher confirms/returns, code must correlate return results and confirms for each publish. A broker confirm ACK does not mean the listener has received the message. The “unknown” branch must also account for the possibility that the broker **already** accepted the message before the connection dropped; retries can create duplicate messages.

### 8.1. Setting message ID and correlation ID for tracing

```java
rabbitTemplate.convertAndSend(
        "orders.events.x", "order.created", "O-123",
        message -> {
            var props = message.getMessageProperties();
            props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
            props.setMessageId("order-created-O-123-v1");
            props.setCorrelationId("checkout-request-42");
            return message;
        });
```

These ID values are illustrative only. In production, IDs must be unique per **event/job occurrence**, not one shared ID across every event of the same entity. RabbitMQ does not automatically deduplicate messages just because `messageId` is identical; idempotency must be implemented in the application and/or state store.

### 8.2. Sizing retention time according to business needs

Persistent does not turn a queue into infinite storage. Messages can linger longer than they are useful, causing huge backlogs and exhausting resources.

Examples:

- An “order created” event for ledger updates: may need retention until processed, with recovery mechanisms when overdue.
- An OTP delivery command valid for only a few minutes: even if published persistently, it still needs a short, sensible TTL; sending an OTP hours later is useless.
- Audit logs retained for months: consider an event store or stream rather than using a work queue as processed history storage.

TTL, max-length, DLX, and policies should reflect the **business value** of messages. Pay special attention when changing TTL or overflow settings on queues with an existing backlog: persistent messages can still expire or be dropped under the new policy.

## 9. Hands-on: comparing persistent and non-persistent

The exercises below require a **dedicated test RabbitMQ instance**, such as an isolated vhost and two queues strictly for lab use. Never test restarts or queue deletions on queues holding production business data.

### 9.1. Preparing the topology

Create two distinctly named classic queues: `lab.delivery.durable.q` (durable) and `lab.delivery.temporary.q` (non-durable), along with a durable direct exchange for test publishing:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DeliveryModeLabConfig {
    @Bean
    DirectExchange deliveryLabExchange() {
        return new DirectExchange("lab.delivery.x", true, false);
    }

    @Bean
    Queue durableLabQueue() {
        return QueueBuilder.durable("lab.delivery.durable.q")
                .withArgument("x-queue-type", "classic")
                .build();
    }

    @Bean
    Queue temporaryLabQueue() {
        return QueueBuilder.nonDurable("lab.delivery.temporary.q")
                .withArgument("x-queue-type", "classic")
                .build();
    }

    @Bean
    Binding durableLabBinding(
            @Qualifier("durableLabQueue") Queue queue,
            @Qualifier("deliveryLabExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with("durable");
    }

    @Bean
    Binding temporaryLabBinding(
            @Qualifier("temporaryLabQueue") Queue queue,
            @Qualifier("deliveryLabExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with("temporary");
    }
}
```

**Lab design note:** if active listeners are automatically consuming these two queues, stop them before testing a broker restart. If consumers have already ACKed the messages, an empty queue after restart is expected and does not test persistent vs. transient survival.

### 9.2. Publisher sending messages with explicit delivery modes

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DeliveryModeLabPublisher {
    private final RabbitTemplate template;

    public DeliveryModeLabPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void send(String routingKey, String text,
                     MessageDeliveryMode mode) {
        template.convertAndSend(
                "lab.delivery.x", routingKey, text,
                message -> {
                    message.getMessageProperties().setDeliveryMode(mode);
                    return message;
                });
    }
}
```

Call `send(...)` to create four cases:

| Case | Routing key | Mode | Intent |
| --- | --- | --- | --- |
| A | `durable` | `PERSISTENT` | Persistent in a durable queue. |
| B | `durable` | `NON_PERSISTENT` | Transient in a durable queue. |
| C | `temporary` | `PERSISTENT` | Persistent in a non-durable queue. |
| D | `temporary` | `NON_PERSISTENT` | Transient in a non-durable queue. |

Before testing a restart, use the RabbitMQ Management UI to confirm both queues exist, each holds **two ready messages**, and no consumer is attached. If not, check routing keys, bindings, and confirm/return callbacks first.

### 9.3. Controlled restart of the test broker

In a test environment (never production), perform a **clean broker restart** after all publishes have been fully confirmed:

1. Record the ready/unacked counts and queue names.
2. Wait for publisher confirms on the sent messages to rule out messages that never reached the broker.
3. Stop or restart RabbitMQ using the method supported by your test environment.
4. Once the broker is ready, inspect the queues and messages again.

Expected results for classic queues:

| Case | After clean broker restart |
| --- | --- |
| A — durable + persistent | The message **is expected** to remain in the queue if confirmed by the broker and storage is healthy. |
| B — durable + non-persistent | The queue remains, but transient messages are not guaranteed to survive; in a typical test they are gone. |
| C — non-durable + persistent | The non-durable queue disappears; the message is no longer in the queue after restart. |
| D — non-durable + non-persistent | Both queue and message disappear. |

**Note on automatic queue redeclaration:** If the Spring Boot application stays running, `RabbitAdmin` may automatically recreate `lab.delivery.temporary.q` once the broker reconnects. You may see the queue reappear **empty**, rather than surviving across the restart. Distinguish between the broker **recovering a queue** and the **application redeclaring a queue**.

A clean restart test does not prove the system survives **total node/volume loss** or partitions. That is a separate scenario involving replication/quorum and broker operations.

### 9.4. Testing redelivery without restarting the broker

Send a persistent message to a durable queue; let a consumer receive it without ACKing, then close the consumer connection before processing completes. Observe the message being redelivered to another consumer or upon reconnection, depending on requeue/recovery configuration.

This scenario verifies **consumer acknowledgement and redelivery**, not delivery mode itself. A transient message can also be redelivered while the broker stays up; **redelivery and persistence are two independent dimensions**.

### 9.5. Testing routing errors

Publish a `PERSISTENT` message with routing key `missing-binding` to `lab.delivery.x`, with `mandatory` + publisher returns enabled. Inspect the returned message and corresponding confirm. This demonstrates that setting delivery mode 2 does not help a message find a queue when bindings are misconfigured.

## 10. Common misconceptions

| Statement or symptom | More accurate explanation |
| --- | --- |
| “Once a queue is durable, every message is persistent.” | Queue durability and message delivery mode are independent properties, especially for classic queues. |
| “A persistent message survives restart in any queue.” | Non-durable queues vanish across restarts; messages cannot survive if their queue disappears. |
| “Setting `delivery_mode=2` gives exactly-once.” | Persistent only addresses storage; lost ACKs and retries can still cause duplicate processing. |
| “When `convertAndSend` returns, the broker has written to disk.” | Publisher confirms are required, along with understanding queue/broker semantics. |
| “A publisher confirm ACK proves the listener processed successfully.” | Broker confirm is neither a consumer ACK nor business confirmation. |
| “Persistent messages never expire.” | TTL, max-length, and dead-letter policies still apply. |
| “In a Spring listener, `getDeliveryMode()` is always the publish mode.” | When receiving a message, inspect `getReceivedDeliveryMode()`. |
| “Non-persistent definitely never uses disk.” | The broker may page transient messages to disk for resource management; lack of durability guarantees is the real difference. |
| “A RabbitMQ cluster means classic queues are replicated.” | Classic queues do not automatically replicate data to other nodes; evaluate quorum queues for HA. |
| “Retrying publish when no confirm arrives cannot create duplicates.” | The broker may have already accepted the publish while the confirm was lost; retries require idempotency. |

## 11. Design and operations checklist

Before taking a critical message flow into production, verify:

1. **Payload contract:** message ID, schema/content type, version, and correlation ID are clearly defined; backward-compatible reading is supported.
2. **Delivery mode:** publisher explicitly sets `PERSISTENT` for durability-critical flows instead of relying ambiguously on converter defaults.
3. **Broker topology:** exchanges, queues, bindings, routing keys, queue types, and durability are declared consistently; changes to existing queue attributes follow controlled migrations.
4. **Publisher feedback:** appropriate publisher confirms are enabled; NACKs, returned messages, and uncertain outcomes are handled with bounded retries.
5. **Consumer behavior:** ACKs happen at the right time; error handling, idempotency, retries, DLQs, and timeouts are tested.
6. **Message retention:** TTL, max-length, overflow, and DLX match business needs to prevent unexpected message drops.
7. **HA and recovery:** node loss, disk loss, and cluster partition risks are evaluated; classic/quorum/stream is chosen based on fault tolerance and resource budget.
8. **Observability:** dashboards track publishes/confirms/returns, ready/unacked counts, consumer counts, redeliveries, DLQs, processing latency, and memory/disk alarms.
9. **Failure testing:** test broker restarts, consumer crashes before ACK, lost publisher confirms, misrouting, and controlled replays/retries.

### Review Questions

1. In AMQP 0-9-1, how do `delivery_mode=1` and `delivery_mode=2` differ?
2. Why is durable queue + transient message not equivalent to durable queue + persistent message?
3. Is sending a persistent message into a non-durable queue enough to preserve data across a restart?
4. In Spring AMQP, which API sets delivery mode when calling `convertAndSend(...)`?
5. On the consumer side, why should you inspect `getReceivedDeliveryMode()`?
6. How do publisher confirms differ from consumer ACKs, and what risk does each control?
7. Why can a persistent message still be removed by TTL or max-length?
8. If the database commits but the consumer crashes before ACK, what must reprocessing account for?
9. Why does a RabbitMQ cluster not automatically mean a classic queue has replicas on multiple nodes?
10. When sending to an exchange with no matching binding, can delivery mode recover the message?

## 12. References

- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `RabbitTemplate`, `Message`, `MessageProperties`, and `MessagePostProcessor`.
- [Spring AMQP — RabbitTemplate Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html#template-confirms): publish confirms, callbacks, and unroutable message returns.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): durability, publisher confirms, consumer ACKs, and failure recovery.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirmations on both sides of the message flow.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue durability, queue types, and queue lifecycle.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic queue storage and availability.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicated queues and storage semantics.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL and queue expiration.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): routing dead-lettered messages.

**Key takeaway:** `MessageDeliveryMode.PERSISTENT` instructs the broker to treat the message as durable data according to queue semantics. For classic queues, **durable queue plus persistent message** forms the baseline; higher reliability also requires **publisher confirms, routing verification, consumer ACKs, idempotency, retries, dead-lettering, HA, and monitoring**. The persistent flag alone does not provide exactly-once guarantees or immunity from all forms of data loss.
