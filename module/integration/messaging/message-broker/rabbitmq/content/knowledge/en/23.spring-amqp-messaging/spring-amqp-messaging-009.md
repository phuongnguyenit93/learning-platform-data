# Manual Acknowledgement from Listeners and Delivery Tag Handling

## Learning Objectives

In asynchronous messaging with RabbitMQ, a consumer may receive an `OrderCreated` event and fail while writing the invoice to the database. If the broker treats the message as finished the moment it is sent to the application, the event risks being lost. If the application requests reprocessing on every error without limits, it can create a tight redelivery loop. **Consumer acknowledgement** separates *receiving a delivery* from *completing business processing*.

This lesson belongs to the **Messaging with Spring AMQP** chapter, focusing on `@RabbitListener` and **manual acknowledgement** in Spring Boot applications connected to RabbitMQ via **AMQP 0-9-1**. Afterward, you can:

1. Compare Spring AMQP's `AcknowledgeMode.AUTO`, `MANUAL`, and `NONE`.
2. Receive `com.rabbitmq.client.Channel` and the message's **delivery tag** inside `@RabbitListener`.
3. Properly use `basicAck`, `basicNack`, `basicReject`, and the `multiple` and `requeue` parameters.
4. Ensure each delivery is settled on the **exact channel**, avoiding double acks and accidentally acking unfinished messages.
5. Design flows for success, invalid payloads, transient failures, DLQs, and connection drops.
6. Combine manual acks with **idempotency**, transactions, prefetch, and monitoring of `unacked` messages.

> **Protocol scope:** `Channel.basicAck` in this lesson is **consumer acknowledgement**, not publisher confirm. For Spring Boot 3.x and 4.0–4.1, RabbitMQ AMQP 0-9-1 uses `spring-boot-starter-amqp`; starting in Spring Boot 4.2, the matching starter is `spring-boot-starter-rabbitmq`. This lesson does not use the native RabbitMQ Stream client.

## 1. Why Do Consumers Need Manual Acknowledgement?

Suppose Billing Service listens on queue `billing.order-created.q`:

```mermaid
sequenceDiagram
    autonumber
    participant O as Order Publisher
    participant R as RabbitMQ
    participant C as Billing @RabbitListener
    participant D as Billing Database
    O->>R: Publish OrderCreated
    R->>C: basic.deliver (deliveryTag=7)
    Note over R,C: Message enters unacked state
    C->>D: Save invoice / write idempotent record
    D-->>C: Commit succeeds
    C->>R: basic.ack(tag=7, multiple=false)
    Note over R: Broker can remove delivery from queue
```

The broker cannot tell whether Java logic succeeded in saving the invoice, calling an API, or sending an email. With **manual ack**, Spring AMQP hands that decision to the application:

- **Success:** call `basicAck(deliveryTag, false)` once required operations complete.
- **Failure ending the current delivery:** call `basicReject(deliveryTag, false)` or `basicNack(deliveryTag, false, false)`; the message moves to the dead-letter exchange if the queue has a matching DLX, or otherwise may be discarded.
- **Wanting the broker to redeliver:** call `basicNack(deliveryTag, false, true)` or `basicReject(deliveryTag, true)`; guard against infinite retry loops.
- **No ack/nack sent yet:** the delivery stays **unacked** until settled, or until the channel/connection closes, causing the broker to return it to the queue for redelivery.

**Key takeaway:** manual ack lets the application pick the exact settlement moment, yet does not create an atomic transaction spanning RabbitMQ and the database. If the database commits and the connection drops before the ack reaches the broker, the message can still be redelivered.

## 2. Distinguishing Spring AMQP Acknowledgement Modes

Spring AMQP uses the `org.springframework.amqp.core.AcknowledgeMode` enum:

| Mode | Who Settles the Delivery? | When Is It Suitable? |
| --- | --- | --- |
| `AUTO` | **Spring's listener container** acks when the listener succeeds; handles exceptions per container/error-handler/requeue policy. | Fits most synchronous listeners wanting framework-managed ack/nack. **Not AMQP broker auto-ack.** |
| `MANUAL` | **Application code** is responsible for calling `basicAck`/`basicNack`/`basicReject` (or Spring-managed async ack). | When explicit control over ack after commit and error classification is required. |
| `NONE` | Consumer uses **broker auto-ack**; messages are considered delivered without waiting for app acks. | Only when losing messages on consumer crash after receipt is acceptable. |

Spring AMQP's `AUTO` typically corresponds to **AMQP 0-9-1 manual ack handled by the container**, so never confuse it with `NONE`. If you pick `MANUAL` and the listener sends neither ack nor nack while keeping the channel open, `unacked` messages will climb up to the prefetch cap and the consumer can stall.

There are two ways to enable `MANUAL`:

**Per-listener** (Spring AMQP supports `ackMode` on the annotation):

```java
@RabbitListener(queues = "billing.order-created.q", ackMode = "MANUAL")
public void consume(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    // Business processing...
    channel.basicAck(tag, false);
}
```

**On a listener container factory** for a group of listeners sharing a policy:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManualAckListenerConfig {
    @Bean("manualAckContainerFactory")
    SimpleRabbitListenerContainerFactory manualAckContainerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        factory.setConcurrentConsumers(2);
        return factory;
    }
}
```

Then specify `@RabbitListener(containerFactory = "manualAckContainerFactory", ...)` on the target consumers. If your project relies on Spring Boot auto-configured defaults (converters, retry advice, observation, etc.), when **building a custom factory** inspect and apply those settings accordingly. Avoid accidentally stripping away working defaults just to change the acknowledgement mode.

The main example below uses a dedicated factory to isolate manual ack listeners from others. In small apps, setting `ackMode = "MANUAL"` directly on the annotation is equally valid.

## 3. What Is a Delivery Tag?

Whenever RabbitMQ sends a delivery to a consumer using manual ack, the broker attaches a **delivery tag**. The RabbitMQ Java Client represents it as a positive `long`, monotonically increasing per delivery **on that channel**.

Crucially: **a delivery tag is scoped strictly to a single channel**. It is not a business ID, stream offset, or global message ID. Two separate channels can both receive tags `1`, `2`, ...; upon reconnecting and opening a new channel, the sequence restarts on the new channel.

```text
Connection A
  Channel #1: deliveryTag = 1, 2, 3, 4, ...
  Channel #2: deliveryTag = 1, 2, 3, 4, ...

Connection B
  Channel #1: deliveryTag = 1, 2, 3, 4, ...

ACK on Channel A/#1, tag=2
  -> Affects only the unacked delivery on Channel A/#1.
  -> Does not settle tag=2 on Channel A/#2 or Connection B.
```

RabbitMQ requires ack/nack/reject **on the exact channel that received the delivery**. Using another channel, or sending a second ack for an already-settled tag, usually causes the broker to close the channel with `PRECONDITION_FAILED - unknown delivery tag ...`.

### Getting the Delivery Tag in `@RabbitListener`

**Option 1 — From the raw Spring AMQP `Message`**:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import java.io.IOException;

@RabbitListener(queues = "billing.order-created.q", ackMode = "MANUAL")
public void consume(Message message, Channel channel) throws IOException {
    long deliveryTag = message.getMessageProperties().getDeliveryTag();
    channel.basicAck(deliveryTag, false);
}
```

`Message` here is `org.springframework.amqp.core.Message`, containing the `byte[]` payload and `MessageProperties`. Do not confuse it with `org.springframework.messaging.Message<?>` or `com.rabbitmq.client.Delivery` from the raw RabbitMQ Java Client.

**Option 2 — Direct injection via AMQP header**:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import java.io.IOException;

@RabbitListener(queues = "billing.order-created.q", ackMode = "MANUAL")
public void consume(
        String payload,
        Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
        throws IOException {

    // Process payload...
    channel.basicAck(deliveryTag, false);
}
```

With `@Header`, Spring pulls the delivery tag from message metadata. For listeners converting payloads into Java objects, **the converter can fail before the listener method runs**; that handling belongs to the listener error handler/container and must be configured and tested separately rather than expecting a `try/catch` inside the listener to catch it.

In addition to the tag, you can read `message.getMessageProperties().isRedelivered()` to inspect the envelope's redelivery flag. This flag reflects broker delivery history and **does not prove** whether business side effects already ran; never substitute it for an idempotency key.

## 4. Three Methods That Decide Delivery Fate

### `basicAck` — Confirm Successful Processing

```java
channel.basicAck(deliveryTag, false);
```

The second parameter is `multiple`:

- `false`: ack **only the single delivery** matching `deliveryTag`.
- `true`: ack **all unacked deliveries with tags less than or equal to `deliveryTag` on the same channel**.

For standard `@RabbitListener` methods, default to `multiple=false`. This prevents accidentally acking other deliveries still being processed.

### `basicReject` — Reject a Single Delivery

```java
channel.basicReject(deliveryTag, false);
```

The second parameter is `requeue`:

- `true`: ask RabbitMQ to return the delivery to the queue for redelivery.
- `false`: reject without requeuing; if the queue has a matching DLX, the message is dead-lettered, otherwise usually dropped.

`basicReject` settles **only one** delivery and has no `multiple` parameter.

### `basicNack` — Reject One or More Deliveries

```java
channel.basicNack(deliveryTag, false, false);
```

The parameter order is **`(deliveryTag, multiple, requeue)`**:

| Call | Meaning |
| --- | --- |
| `basicNack(tag, false, true)` | Reject **one** delivery and request requeue. |
| `basicNack(tag, false, false)` | Reject **one** delivery without requeue; dead-lettered if configured. |
| `basicNack(tag, true, false)` | Reject **all unacked deliveries up to this tag** on the same channel without requeue. |

**Never pass `basicNack(tag, true, ...)` just to "nack the current message."** With multiple in-flight messages, `multiple=true` affects earlier deliveries on that channel.

### Common Decision Matrix

| Business Outcome | Typical Appropriate Action | Rationale |
| --- | --- | --- |
| Processing succeeded and state committed | `basicAck(tag, false)` | Settle current delivery |
| Event already processed, verified by idempotency key | `basicAck(tag, false)` | Skip duplicate side effects |
| Invalid payload / unsupported version | `basicReject(tag, false)` | Route to DLQ for investigation if DLX exists |
| Downstream failure, system has DLQ and retry/backoff workflow | `basicNack(tag, false, false)` | Route to error path without tight immediate loops |
| Brief transient error with controlled requeue | `basicNack(tag, false, true)` | Return to queue; requires limits/pauses to prevent redelivery storms |
| Connection dropped before ACK | Cannot assume ACK reached broker | Delivery may redeliver; handle idempotently |

## 5. Spring Boot Example: Configuring Queue and DLQ

We use three primary resources:

```text
orders.events (direct exchange)
    | routing key: order.created
    v
billing.order-created.q (durable queue, DLX=billing.errors)
    | basic.reject(..., false) or basic.nack(..., false, false)
    v
billing.errors (direct exchange)
    | routing key: billing.failed
    v
billing.order-created.dlq (durable queue)
```

Spring AMQP topology example:

```java
package com.example.billing;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BillingMessagingTopology {
    public static final String EVENTS_EXCHANGE = "orders.events";
    public static final String QUEUE = "billing.order-created.q";
    public static final String ROUTING_KEY = "order.created";
    public static final String DLX = "billing.errors";
    public static final String DLQ = "billing.order-created.dlq";
    public static final String FAILED_KEY = "billing.failed";

    @Bean
    DirectExchange ordersEventsExchange() {
        return new DirectExchange(EVENTS_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange billingDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(FAILED_KEY)
                .build();
    }

    @Bean
    Queue billingDeadLetterQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding billingEventsBinding(
            Queue billingQueue, DirectExchange ordersEventsExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersEventsExchange).with(ROUTING_KEY);
    }

    @Bean
    Binding billingDlqBinding(
            Queue billingDeadLetterQueue,
            DirectExchange billingDeadLetterExchange) {
        return BindingBuilder.bind(billingDeadLetterQueue)
                .to(billingDeadLetterExchange).with(FAILED_KEY);
    }
}
```

When `RabbitAdmin` is configured by Spring Boot with sufficient permissions, it declares these topology beans on the broker. Pre-existing queues must have compatible arguments; changing `x-dead-letter-exchange` on an existing queue by redeclaring it triggers `PRECONDITION_FAILED`. Production systems should consider managing dead-lettering via **policies** when operational updates without code changes or separated admin permissions are needed; never treat a DLX as unconditional permanent storage.

**Meaning of the example:** a message settled with `nack(..., requeue=false)` moves to `billing.order-created.dlq` per configuration. Without a DLX and target binding, messages rejected without requeue risk being dropped; even with a DLX, if the target is unavailable, durability guarantees must still be analyzed separately. A DLQ aids investigation/replay but does not decide when business logic should retry.

## 6. Manual Ack Listener Example Classifying Outcomes

The code below:

- Receives the **exact `Channel`** supplied by the listener container.
- Reads the tag from `MessageProperties`.
- Rejects without requeue when payloads lack `messageId` or have a blank body.
- Nacks without requeue when business processing fails; with Section 5 topology, the broker moves the message to the DLQ.
- Acks **after** `billingService.process(...)` returns cleanly.
- Never calls ack/nack **twice** for the same tag.

```java
package com.example.billing;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

@Component
public class BillingOrderListener {
    private final BillingService billingService;

    public BillingOrderListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(
            queues = BillingMessagingTopology.QUEUE,
            containerFactory = "manualAckContainerFactory")
    public void onOrderCreated(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();
        String payload = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // Validate data before invoking business logic.
        if (eventId == null || eventId.isBlank()
                || payload.isBlank()) {
            System.err.println("Invalid message, reject tag=" + tag);
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Real implementation must include transactions and idempotency.
            billingService.process(eventId, payload);
        } catch (Exception businessError) {
            System.err.println("Processing failed, nack tag="
                    + tag + ": " + businessError);
            // With Section 5 DLX: move to DLQ for inspection/replay.
            channel.basicNack(tag, false, false);
            return;
        }

        // Ack only after business processing succeeds.
        channel.basicAck(tag, false);
        System.out.println("ACK tag=" + tag + ", eventId=" + eventId);
    }
}
```

Here `BillingService` is an application-implemented business service (schema validation, DB write, idempotency). `process(eventId, payload)` must return **only after the required transaction has committed**; if it merely kicks off an async job and returns immediately, `basicAck` runs too early. Perform database operations in a separate `@Transactional` Spring service so it returns upon commit.

Example interface clarifying the contract:

```java
package com.example.billing;

public interface BillingService {
    // Returns after business logic completes or after recognizing
    // an eventId already processed idempotently.
    void process(String eventId, String payload);
}
```

To run the full lab, provide a bean implementing `BillingService`; specific business persistence depends on your system, so no database schema is prescribed here. If integrating JDBC/JPA, add the corresponding Spring Boot JDBC/JPA starter and an inbox/idempotency table with a **unique constraint** on the event ID.

### Why Never Put `basicAck` in `finally`?

The following example is **wrong** because failed messages still get acknowledged as successful:

```java
try {
    billingService.process(eventId, payload);
} finally {
    channel.basicAck(tag, false); // WRONG if business logic fails
}
```

Never ack before the transaction:

```java
channel.basicAck(tag, false); // WRONG timing
billingService.process(eventId, payload);
```

If the service throws after `basicAck`, the broker may have already deleted the delivery so it won't be retried. Conversely, if `basicAck` throws `IOException` after the database committed, **do not conclude the broker definitely missed the ACK**. The state is indeterminate due to the network error: rely on idempotency upon redelivery rather than trying to re-ack on a broken channel.

### When to Use `requeue=true`?

`channel.basicNack(tag, false, true)` helps when an error is genuinely transient and the system guards against tight loops—for example by pausing the consumer, capping attempts, introducing delays, or using broker policies. **Requeue does not mean "wait 5 seconds."** RabbitMQ can redeliver immediately to the same or another consumer, forming a tight failure loop burning CPU, bandwidth, and I/O.

A clearer option when investigation is needed is `basicNack(tag, false, false)` to a DLQ and running retries/replays through a controlled workflow. Quorum queues also offer delivery-limit and dedicated dead-lettering behavior; do not assume identical redelivery counts across all queue types.

## 7. Delivery Tag, Multiple, and Prefetch Under Concurrency

One channel can hold multiple unacknowledged deliveries. Suppose a channel receives deliveries with tags 21, 22, 23, 24:

| Command on Same Channel | Outcome |
| --- | --- |
| `basicAck(24, false)` | Acks only tag 24; 21–23 remain unacked |
| `basicAck(24, true)` | Acks all **unacked tags ≤ 24** |
| `basicNack(23, false, true)` | Requeues only delivery 23 |
| `basicNack(23, true, false)` | Nacks all unacked tags ≤ 23; routes to dead-letter if DLX exists |
| `basicReject(22, false)` | Rejects only delivery 22; no `multiple` option |

**Danger of `multiple=true`:** if tag 23 finishes before tag 22, calling `basicAck(23, true)` acks tag 22 even though tag 22 is still running. If tag 22 later tries to nack or ack, the broker can close the channel for `unknown delivery tag`.

For listeners settling messages individually, **always start with `multiple=false`**. Only use multi-ack when the application explicitly owns and coordinates all unacked deliveries on the **same channel**, guaranteeing all prior ones are complete before sending the frame.

### Prefetch Caps In-Flight Deliveries, Not Retry Attempts

In the sample factory with `setPrefetchCount(10)`, RabbitMQ delivers up to the active QoS limit of unacked deliveries per consumer. With `concurrentConsumers=2`, the container runs two parallel consumers, each with its own channel and delivery tags. Never mix tags across channels or store a global `lastDeliveryTag`.

In RabbitMQ, `prefetch=0` means **unbounded** at the AMQP 0-9-1 API level, though queue types may impose their own limits. If consumers do heavy work or process large messages, overly high prefetch increases memory usage and `unacked` counts. If prefetch is too low, throughput can drop.

### Never Use Delivery Tag as an Idempotency Key

`deliveryTag=5` today and `deliveryTag=5` after a reconnect can be two completely different deliveries. If `OrderCreated` is redelivered, the next tag can **differ** from the earlier one. Therefore:

- Use a stable **business event ID** or `messageId` as the idempotency key.
- Use delivery tags solely to **settle the current delivery**.
- Keep the exact same business ID when the producer retries **the same logical event**.

## 8. Database Transactions, Connection Loss, and Idempotency

Manual ack lets you choose timing, yet a gap remains between the two systems:

```mermaid
sequenceDiagram
    autonumber
    participant B as Billing Listener
    participant DB as Database
    participant R as RabbitMQ
    B->>DB: INSERT inbox(eventId) + UPDATE billing
    DB-->>B: COMMIT succeeds
    Note over B,R: Connection drops before basic.ack reaches broker
    R-->>B: Redelivery of same event (possibly new tag)
    B->>DB: Check eventId via unique constraint
    DB-->>B: Already processed: skip duplicate invoice
    B->>R: basic.ack(new tag, false)
```

**One way to implement the inbox pattern:**

1. Producer supplies a stable `eventId` in payload/header.
2. Consumer starts a database transaction.
3. Attempt to insert `eventId` into a `processed_event` table with a **unique constraint**; two consumers receiving the same event cannot both insert the same ID.
4. If the ID has not been processed, update the invoice in the **same transaction** and commit; if already present, skip side effects.
5. Only after the transaction commits, send `basicAck` for that delivery.

Do not use a "`SELECT` to check existence, then `INSERT`" pattern without a unique constraint: two consumers can both read "not found" and process concurrently. Likewise, never record `eventId` in a **separate** transaction from the invoice update if that allows marking an event processed without applying the business change.

> For external APIs lacking database transactions (email, payments, HTTP), pass an idempotency key to the target system or use outbox and reconciliation. Manual ack **does not guarantee exactly-once across RabbitMQ and all external side effects**.

### When a Listener Crashes Before Acking

If a process crashes, a channel closes, or a connection drops while messages are unacked, RabbitMQ requeues unconfirmed deliveries once it detects the failure. Another consumer can then pick them up. `redelivered=true` may appear, though it is not reliable proof of whether the DB committed; checking the event ID remains the right approach.

## 9. Failure Modes to Control

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Queue `messages_unacknowledged` climbs steadily | Manual listener forgot ack/nack on a branch; handler hung | Audit all return paths, business timeouts, prefetch |
| Channel closed with `PRECONDITION_FAILED - unknown delivery tag` | Double ack/nack, wrong channel, or unsafe `multiple=true` | Ack once per tag on the right channel, `multiple=false` |
| Message loops back immediately after failure | `basicNack(..., requeue=true)` without backoff | Route to bounded retry/DLQ or pause consumer |
| Message disappears after `basicReject(tag, false)` | Queue lacks matching DLX/route | Configure and test DLX/DLQ, verify policies |
| DB updated yet message still redelivered | Ack lost on channel/network error after commit | Durable inbox/idempotency; ack new delivery after verifying |
| Listener method never entered despite incoming messages | Converter/validation failed prior to invocation | Inspect container error handler; test poison-message handling |
| Multiple replicas double-process one business event | Redelivery or producer sent duplicates | Unique event ID, transactions, and idempotency |
| Only one consumer active, low throughput | Low prefetch/concurrency or slow processing logic | Profile latency, increase concurrency/prefetch within resource limits |
| Consumer suddenly stops receiving new messages | Prefetch saturated by unacked deliveries | Inspect unacked counts, unhandled exceptions, and ack paths |
| Ack throws `IOException` | Channel/connection broken; ACK state indeterminate | Abandon broken channel; monitor recovery/redelivery |

### Special Cases: Error Handlers and Async Listeners

With `AcknowledgeMode.MANUAL`, **do not assume** throwing an exception from a listener automatically yields the exact `basicNack` you want; behavior depends on the container, error handler, and exception type. The lab uses explicit `try/catch` branching inside the listener to make every decision clear. Errors occurring **before method invocation** (payload conversion, argument binding) must follow dedicated error-handler policies.

Spring AMQP also supports `@RabbitListener` returning `CompletableFuture` or `Mono` in applicable versions. In that case, the framework manages **ack/nack on async completion** in manual mode. When using that feature, **do not also call `basicAck` manually** for the same delivery; avoid mixing two acknowledgement ownership mechanisms on one listener.

### Consumer Acknowledgement vs. Publisher Confirm

| Mechanism | Who Sends It? | Destination | What Does It Confirm? |
| --- | --- | --- | --- |
| Publisher confirm | RabbitMQ → publisher | Producer channel | Broker accepted/processed publish per target queue confirm semantics |
| Consumer ack (`basicAck`) | Consumer → RabbitMQ | Consumer channel | Application signals delivery can be considered processed |
| Basic return with mandatory | RabbitMQ → publisher | Producer channel | Message could not be routed to any queue under mandatory rules |

They are independent: the publisher can receive its confirm **before the consumer processes anything**, and the consumer still must ack/nack. Never treat publish sequence numbers as consumer delivery tags.

## 10. Hands-On Practice

Prepare a lab RabbitMQ, queue `billing.order-created.q`, DLQ `billing.order-created.dlq`, and the topology beans from Section 5. Use the Spring Boot starter matching your version, configure `spring.rabbitmq.host`, port, user/vhost, and sufficient permissions to declare topology in the test environment.

**Lab 1 — Successful manual ack.** Send a UTF-8 message with `messageId=evt-1001` and a valid payload; provide a simple `BillingService` bean in the lab. Verify `ACK tag=...` logs and `messages_unacknowledged` returning to 0.

**Lab 2 — Missing ack.** Temporarily remove `basicAck` in the lab branch and set `prefetch=1`. Send two messages; verify the first stays unacked and that consumer stops receiving the next one. Restart the consumer; observe redelivery of the unacked message. Revert the code afterward.

**Lab 3 — Rejecting invalid payloads.** Send a message missing `messageId` or with a blank body. Verify `basicReject(tag, false)`, main queue decrease, and DLQ receipt when topology/DLX is properly configured.

**Lab 4 — Business failure.** Make `BillingService.process(...)` throw an exception. Verify the listener sends `basicNack(tag, false, false)` and the message enters the DLQ; contrast with `requeue=true`.

**Lab 5 — Requeue loop in lab.** Intentionally use `basicNack(tag, false, true)` on a persistently failing consumer, send **only one** message, and observe rapid redeliveries briefly. Stop immediately after observing and switch to a DLQ/backoff policy. Never do this in production.

**Lab 6 — Per-channel delivery tags.** Run two separate consumers/connections and log tags seen by each. Explain why equal tag numbers do not denote the same message.

**Lab 7 — Crash after DB commit.** Simulate recording the inbox row and invoice cleanly, then terminating the app before ack. Restart and verify the new delivery is handled via the idempotency key without creating a duplicate invoice.

**Lab 8 — Hazardous multi-ack.** Using the tag 21–24 example from Section 7, analyze what happens if tag 24 completes before tag 22 and code calls `basicAck(24, true)`. Do not intentionally break a real environment with double-ack channel errors.

### Expected Outcome Table

| Scenario | Listener Action | Outcome to Verify |
| --- | --- | --- |
| DB write succeeds | `basicAck(tag, false)` | Delivery settled on broker |
| Message lacks ID | `basicReject(tag, false)` | With active DLX, message enters DLQ |
| Business error, route to DLQ | `basicNack(tag, false, false)` | Does not immediately return to source queue; check DLQ |
| Nack with requeue=true | `basicNack(tag, false, true)` | Rapid redelivery possible; must be bounded |
| Process dies before ack | No valid ack | Delivery may redeliver after channel closes |
| Ack tag on different channel | Protocol violation | Can trigger `unknown delivery tag` and close channel |
| Ack an already-acked tag | Double acknowledgement | Can trigger `unknown delivery tag` |

## 11. Production Deployment Checklist

- [ ] Explicitly select `MANUAL` at factory or listener level, understanding differences from Spring `AUTO` and `NONE`.
- [ ] Every delivery ends with exactly one outcome: ack, nack, reject, or policy-driven error handling.
- [ ] Ack/nack/reject using the right tag and **right channel**, defaulting to `multiple=false`.
- [ ] Persist business state safely **before acking**; never ack inside `finally`.
- [ ] Use stable event IDs, unique constraints/inbox tables, and idempotent side effects.
- [ ] Configure DLX/DLQ or poison-message handling; never silently drop with `requeue=false`.
- [ ] Avoid unbounded `requeue=true` loops; use bounded retries/backoff and failure thresholds.
- [ ] Monitor queue depth, unacked counts, redeliveries, DLQs, processing durations, and channel errors.
- [ ] Size prefetch/concurrency to load; never use delivery tags as business IDs.
- [ ] Test converter failures, pre-invocation exceptions, crashes after commit, and disconnects prior to ack.

## Self-Check Questions

1. Why is Spring AMQP's `AcknowledgeMode.AUTO` not equivalent to RabbitMQ's `autoAck=true`?
2. Why is delivery tag `5` on channel A different from delivery tag `5` on channel B?
3. What happens if you call `basicAck(tag, true)` while an earlier tag is still in flight?
4. When should you pick `basicReject(tag, false)` over `basicNack(tag, false, true)`?
5. Without a DLX, where can a message nacked with `requeue=false` end up?
6. Why does committing to the database and then acking still risk duplicate side effects after a crash?
7. Why aren't `isRedelivered()` or delivery tags enough to tell if an event was already processed?
8. How do prefetch and `unacked` message counts relate?
9. When message conversion fails before calling the listener, does a `try/catch` inside the listener run?
10. Does a publisher confirm replace consumer acks? Why or why not?

## References

- [Spring AMQP — Enable Listener Endpoint Annotations: Manual Ack and Delivery Tags](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html)
- [Spring AMQP — Handling Exceptions and Manual Acknowledgements](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html)
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html)
- [Spring AMQP — Asynchronous Consumer, Prefetch, and Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Configuration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
