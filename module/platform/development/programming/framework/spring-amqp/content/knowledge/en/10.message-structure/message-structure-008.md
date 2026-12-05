# Delivery tag, redelivered, and consumer tag on the receiving side

In an asynchronous system built with RabbitMQ, a message may be published successfully yet the consumer encounters an error before acknowledging receipt. The broker can redeliver that message, sometimes on a different channel or to a different consumer. If the application misunderstands the values attached to a delivery, it may **ACK the wrong delivery**, repeat business side effects, or misdiagnose why a message appeared multiple times.

On the receiving side, three pieces of metadata to distinguish are **delivery tag**, **redelivered**, and **consumer tag**. They belong to **a broker's delivery of a message to a consumer**, rather than three permanent identifiers of the message content. This lesson belongs to the **Message Structure** chapter of the **SPRING_AMQP** module, combining `@RabbitListener`, `RabbitTemplate`, exchanges, queues, and bindings to explain these fields, ACK/NACK/requeue, deduplication, dead-lettering, transactions, and system observability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the scope of `deliveryTag` and use it to ACK/NACK **on the exact AMQP channel**.
2. Understand the practical meaning and limitations of the `redelivered` flag; avoid substituting it for idempotency.
3. Distinguish `consumerTag` from `deliveryTag`, `messageId`, `correlationId`, and listener IDs.
4. Read delivery metadata using `MessageProperties` in Spring AMQP.
5. Write a `@RabbitListener` using manual acknowledgement (`MANUAL`) and observe a NACK/requeue cycle.
6. Design an error-handling path combining bounded retries, dead-lettering, and durable business persistence.

## 2. Where do these three fields come from?

In the AMQP 0-9-1 protocol, when the broker pushes a message to a consumer, it sends a **`basic.deliver`** method containing fields such as *consumer tag*, *delivery tag*, and the *redelivered* flag, alongside the message's content/property frames. Spring AMQP receives them via the RabbitMQ client and places several fields into `MessageProperties` before invoking the listener.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer / RabbitTemplate
    participant E as Exchange
    participant Q as Queue
    participant C as Consumer / @RabbitListener
    P->>E: Publish message + properties
    E->>Q: Route per binding
    C->>Q: Register basic.consume
    Q-->>C: basic.deliver (consumerTag, deliveryTag, redelivered)
    C->>C: Read metadata and process business logic
    C-->>Q: basic.ack / basic.nack / basic.reject
~~~

To read this diagram accurately: a message has a **body** and **producer-set properties**, while `deliveryTag`, `redelivered`, and `consumerTag` describe **the delivery itself**. The same message being redelivered can keep the exact same body and `messageId` yet arrive with a different `deliveryTag`. When a consumer reconnects, `consumerTag` can change as well.

| Field | Protocol layer / creator | Scope and meaning | Access in Spring AMQP |
|---|---|---|---|
| **Delivery tag** | Assigned by broker on delivery over a channel | Sequence number identifying a **delivery on one channel**; used for ACK/NACK/reject | `message.getMessageProperties().getDeliveryTag()` |
| **Redelivered** | Set by broker on the delivery | Flag indicating the broker knows the message **was delivered previously** and is being redelivered | `message.getMessageProperties().isRedelivered()` |
| **Consumer tag** | Set when registering consumer (broker-generated or client-suggested) | Identifies the **consumer subscription on the channel**, not the message | `message.getMessageProperties().getConsumerTag()` |
| **Message ID** | Usually set by producer in AMQP properties | Application ID used to track the message; may be absent or duplicated | `message.getMessageProperties().getMessageId()` |
| **Correlation ID** | Usually set by producer/application | Links request–reply or a sequence of business steps | `message.getMessageProperties().getCorrelationId()` |
| **Consumer queue** | Attached by Spring AMQP from listener's queue | Shows which queue the listener received the message from | `message.getMessageProperties().getConsumerQueue()` |

**Never use `deliveryTag` as `eventId` in the database.** Delivery tag is scoped to a single channel; the same number can appear on another channel, and a redelivered event can receive a new tag.

## 3. Delivery tag: per-channel delivery sequence number

### 3.1. Each channel has its own tag sequence

When RabbitMQ delivers messages on a channel, it assigns **monotonically increasing delivery tags within that channel**. For example:

~~~text
Channel A:
  message M1 -> deliveryTag=1
  message M2 -> deliveryTag=2
  message M3 -> deliveryTag=3

Channel B:
  message N1 -> deliveryTag=1
  message N2 -> deliveryTag=2
~~~

Tag `1` on Channel A is **not** the same identifier as tag `1` on Channel B. When a connection/channel closes and unacknowledged messages are redelivered on a new channel, the broker assigns tags from the **new channel's sequence**. A message might carry `deliveryTag=8` on first delivery and `deliveryTag=1` on redelivery; this is completely normal.

In the RabbitMQ Java client, ACK/NACK operates on the **channel owning the delivery**:

~~~java
// channel is the com.rabbitmq.client.Channel for this exact delivery
channel.basicAck(deliveryTag, false);
channel.basicNack(deliveryTag, false, true);
channel.basicReject(deliveryTag, false);
~~~

Three distinct operations:

- `basicAck(tag, false)`: acknowledges **one delivery** with that tag.
- `basicNack(tag, false, true)`: negatively acknowledges the delivery and **requests requeue**; the broker may deliver it again.
- `basicReject(tag, false)`: rejects the delivery **without requeue**; the message may be dead-lettered if the queue has a matching DLX, or discarded.

### 3.2. The `multiple` flag changes ACK scope

`basicAck(tag, true)` acknowledges **all unacknowledged deliveries up to and including the specified tag on that same channel**, not just a single message.

| Call when tags 4, 5, 6 are unacked on the same channel | Effect |
|---|---|
| `basicAck(5, false)` | ACKs delivery tag 5 |
| `basicAck(5, true)` | ACKs all unacked deliveries with tag ≤ 5 on that channel, including 4 and 5 |
| `basicNack(6, false, true)` | NACKs delivery tag 6, requesting requeue |
| `basicNack(6, true, false)` | NACKs unacked deliveries up to tag 6 on that channel, without requeue |

In concurrent processing code, carelessly using `multiple=true` can ACK work that is **still in progress** on the same channel. For typical listeners, start with **`multiple=false`** to act on one specific delivery, unless the application explicitly implements batch ACKing.

### 3.3. ACKing the wrong tag or wrong channel

A delivery tag **must be ACKed/NACKed on the exact channel that received the delivery**. Sending an ACK for an invalid tag (for example, already ACKed or belonging to another channel) can cause RabbitMQ to close the channel with a protocol error such as **`PRECONDITION_FAILED - unknown delivery tag`**. Other unacked deliveries on the closed channel may be returned to the queue and redelivered by the broker.

Therefore:

1. Never persist `deliveryTag` to a database and try to ACK it later on a new connection/channel.
2. Never call ACK twice for the same delivery.
3. Never combine `acknowledge-mode: auto` with manually calling `basicAck` for the same delivery.
4. When offloading work asynchronously across threads, manage channel/consumer lifecycles very carefully; the simplest manual listener ACKs/NACKs directly inside the handler scope on the provided channel.

## 4. Redelivered: a redelivery hint, not an error counter

### 4.1. When does the broker mark `redelivered=true`?

The initial delivery normally carries `redelivered=false`. If a message was delivered but not acknowledged and the broker had to deliver it again, the flag is normally **`true`**. Common scenarios:

- The listener called `basicNack(tag, false, true)` or `basicReject(tag, true)` to **requeue**.
- The consumer lost its connection or its channel closed while deliveries remained unacked.
- The consumer was cancelled and unconfirmed messages returned to the queue.

~~~mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ queue
    participant C as Consumer
    Q-->>C: Deliver M (tag=1, redelivered=false)
    C-->>Q: basic.nack(1, requeue=true)
    Note over Q: Put M back into queue
    Q-->>C: Deliver M (tag=2, redelivered=true)
    C-->>Q: basic.ack(2)
~~~

These tag numbers illustrate the **same-channel** case; if the second delivery occurs on a different channel, the delivery tag can restart from 1. There is no guarantee that the tag increments by exactly 1 after requeue, since other messages may be delivered in between.

### 4.2. Why `redelivered` is not enough to prevent duplicate processing

`redelivered=true` suggests the message **might have been partially or fully processed by a previous consumer**, yet does not prove business logic ran. For instance, the broker may have sent the delivery and the connection dropped before the listener began executing.

Conversely, **`redelivered=false` does not guarantee the message has never caused a business side effect**:

- The producer resent the same event after a publisher confirm timeout.
- Two publications share the same `eventId` as two separate messages.
- The application retried by **publishing a new message** instead of requeuing the old delivery.
- The message passed through dead-lettering or an intermediate pipeline and emerged as a fresh delivery.

**Design rule:** treat `redelivered` as diagnostic metadata, **not a deduplication key** and not a retry counter. Consumers need **idempotency** keyed by a durably stored `eventId`/business key, typically inside the body or producer-controlled message properties.

### 4.3. What if you need to know how many times a message was retried?

The `redelivered` flag is purely boolean; it **does not hold a delivery count**. If bounded retries are required, use a dedicated mechanism:

- Bounded retries inside the application/Spring Retry, persisting or emitting appropriate metadata.
- Non-requeuing NACK or dead-lettering once retry budget is exhausted.
- When messages flow through a DLX, inspect dead-letter history metadata such as `x-death` if present; **`x-death` is not equivalent to the count of `basic.nack(..., requeue=true)` calls**.
- For queue types/policies with broker delivery counters, check the **queue-type and version-specific** metadata and settings instead of inferring counts from `redelivered`.

Unbounded requeue NACKs can create a **tight hot loop**, spiking CPU, network traffic, and logs with no forward business progress.

## 5. Consumer tag: identifying a consumer subscription

A consumer receives messages after the client sends `basic.consume` to the broker. Upon registration, the consumer is assigned a **consumer tag**. The broker can generate a tag automatically if the client does not propose one; the tag is used in `basic.deliver` and operations like cancelling a consumer (`basic.cancel`).

~~~text
Queue orders.created
  Channel A:
    Consumer tag = ctag-A
    Delivery tag = 1, 2, 3, ...

  Channel B:
    Consumer tag = ctag-B
    Delivery tag = 1, 2, 3, ...
~~~

| Question | Does consumer tag answer it? |
|---|---|
| Which **consumer subscription** received the message? | **Yes** |
| Which delivery needs to be ACKed? | No; use the **delivery tag on that same channel** |
| Is the message a new event or a duplicate? | No; use **event ID/idempotency** |
| Which queue is the consumer reading from? | Also inspect **consumer queue** |
| Does consumer tag stay the same after reconnect? | **Do not assume so**; subscriptions can be recreated with a new tag |

A single `@RabbitListener` with `concurrency > 1` can spawn multiple physical consumers, each with its own tag. **The listener method/container ID is not the same as the consumer tag**. Consumer tag scope is tied to a subscription on a channel; do not use it as a global business identifier or long-term storage key.

In logs, combining **consumer tag + queue + connection/channel + timestamp** helps trace which instance/consumer handled a delivery. However, to trace the same event across producer, exchange, DLQ, and another consumer, you still need an application-level `eventId` or correlation ID.

## 6. Accessing metadata in Spring AMQP

### 6.1. Reading from `MessageProperties`

Spring AMQP commonly passes an `org.springframework.amqp.core.Message` to listeners. Extract receive-side fields as follows:

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DeliveryMetadataListener {

    @RabbitListener(queues = "orders.created")
    public void receive(Message message) {
        MessageProperties p = message.getMessageProperties();

        long deliveryTag = p.getDeliveryTag();
        boolean redelivered = Boolean.TRUE.equals(p.isRedelivered());
        String consumerTag = p.getConsumerTag();
        String consumerQueue = p.getConsumerQueue();
        String messageId = p.getMessageId();

        System.out.printf(
                "tag=%d, redelivered=%s, consumer=%s, queue=%s, messageId=%s%n",
                deliveryTag, redelivered, consumerTag, consumerQueue, messageId);

        // Process business logic; container in AUTO mode can ACK after
        // the listener completes normally.
    }
}
~~~

This example is **observation-only** and does not call `basicAck` manually. When the listener container is in Spring AMQP's **`AUTO` mode**, the container typically ACKs after the method completes without errors. Note that this `AUTO` differs from RabbitMQ client's `autoAck=true` (which ACKs immediately on delivery).

### 6.2. Reading via `@Header`

When a listener uses Spring Messaging argument resolution, metadata can be accessed via `AmqpHeaders` constants:

~~~java
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;

@RabbitListener(queues = "orders.created")
public void handle(
        String body,
        @Header(AmqpHeaders.DELIVERY_TAG) long tag,
        @Header(AmqpHeaders.REDELIVERED) boolean redelivered,
        @Header(AmqpHeaders.CONSUMER_TAG) String consumerTag) {
    // These headers hold delivery metadata provided by listener mapping.
}
~~~

This is an **alternative pattern** to reading `MessageProperties` directly; do not declare two listeners on the same queue simultaneously if you want every message handled by a single handler. When manual ACK is needed, accept `com.rabbitmq.client.Channel` as a parameter and configure `MANUAL`.

## 7. Hands-on Lab: NACK once, then ACK

The following example demonstrates how a message changes `redelivered` and `deliveryTag` across two deliveries. It uses a **manual acknowledgement** listener, a `RabbitTemplate` producer, and a topology with a dead-letter queue so you can extend the lab for error handling.

### 7.1. Preparing RabbitMQ and Spring Boot

If you do not have a local broker yet, one way to launch RabbitMQ with the Management plugin is:

~~~bash
docker run -d --name rabbitmq-delivery-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab -e RABBITMQ_DEFAULT_PASS=lab123456 rabbitmq:4-management
~~~

Open `http://localhost:15672` with credentials **lab / lab123456**. These credentials are strictly for local learning environments, never public systems. If a broker is already running on these ports, use the existing broker with matching connection settings.

In a Spring Boot application using Maven dependency management, add:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

`src/main/resources/application.yml`:

~~~yaml
server:
  port: 8080

spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab123456
    listener:
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
~~~

**`prefetch: 1`** keeps at most one unacked delivery per consumer in the lab for easy observation. The listener below declares `ackMode = "MANUAL"` explicitly, so the listener itself performs ACK/NACK.

### 7.2. Creating exchange, queue, and binding

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DeliveryLabTopology {

    @Bean
    DirectExchange deliveryExchange() {
        return new DirectExchange("demo.delivery.events", true, false);
    }

    @Bean
    DirectExchange deliveryDlx() {
        return new DirectExchange("demo.delivery.dlx", true, false);
    }

    @Bean
    Queue deliveryQueue() {
        return QueueBuilder.durable("demo.delivery.work")
                .deadLetterExchange("demo.delivery.dlx")
                .deadLetterRoutingKey("demo.delivery.dead")
                .build();
    }

    @Bean
    Queue deliveryDlq() {
        return QueueBuilder.durable("demo.delivery.dlq").build();
    }

    @Bean
    Binding deliveryBinding(Queue deliveryQueue,
                            DirectExchange deliveryExchange) {
        return BindingBuilder.bind(deliveryQueue)
                .to(deliveryExchange)
                .with("demo.delivery.created");
    }

    @Bean
    Binding deadBinding(Queue deliveryDlq,
                        DirectExchange deliveryDlx) {
        return BindingBuilder.bind(deliveryDlq)
                .to(deliveryDlx)
                .with("demo.delivery.dead");
    }
}
~~~

These beans create the flow:

~~~text
RabbitTemplate
    -> demo.delivery.events (direct exchange)
    -> routing key: demo.delivery.created
    -> demo.delivery.work (queue)
    -> @RabbitListener

When rejected without requeue:
    -> demo.delivery.dlx
    -> routing key: demo.delivery.dead
    -> demo.delivery.dlq
~~~

### 7.3. Producer attaching `messageId`

An HTTP endpoint to generate a new event and publish it:

~~~java
import java.util.Map;
import java.util.UUID;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab/delivery")
public class DeliveryLabPublisher {
    private final RabbitTemplate rabbitTemplate;

    public DeliveryLabPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @PostMapping("/send")
    public ResponseEntity<Map<String, String>> send(
            @RequestParam(defaultValue = "ORD-1001") String orderId) {
        String eventId = UUID.randomUUID().toString();

        rabbitTemplate.convertAndSend(
                "demo.delivery.events",
                "demo.delivery.created",
                orderId,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties()
                            .setHeader("eventId", eventId);
                    return message;
                });

        return ResponseEntity.accepted()
                .body(Map.of("eventId", eventId, "orderId", orderId));
    }
}
~~~

`messageId` and `eventId` are **set by the application**, unlike `deliveryTag` which is **assigned by the broker upon delivery**. HTTP `202 Accepted` from this endpoint only means the application-side publish call completed without throwing an immediate exception; it does not replace **publisher confirms** or prove the consumer completed business processing.

### 7.4. Listener using `MANUAL` to trigger redelivery

The following listener deliberately **NACKs and requeues the first delivery** for each `messageId`, then ACKs on the subsequent delivery. The in-memory `Set` is purely for demonstration and **is not a production-safe retry/idempotency mechanism**.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import com.rabbitmq.client.Channel;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DeliveryLabListener {
    private static final Logger log =
            LoggerFactory.getLogger(DeliveryLabListener.class);

    // Demo-only: lost on restart; never use for real deduplication.
    private final Set<String> seenOnce = ConcurrentHashMap.newKeySet();

    @RabbitListener(queues = "demo.delivery.work", ackMode = "MANUAL")
    public void receive(Message message, Channel channel) throws IOException {
        MessageProperties properties = message.getMessageProperties();
        long deliveryTag = properties.getDeliveryTag();
        boolean redelivered =
                Boolean.TRUE.equals(properties.isRedelivered());
        String consumerTag = properties.getConsumerTag();
        String messageId = properties.getMessageId();
        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        log.info(
                "RECEIVED orderId={}, messageId={}, deliveryTag={}, "
                        + "redelivered={}, consumerTag={}",
                orderId, messageId, deliveryTag, redelivered, consumerTag);

        if (messageId != null && seenOnce.add(messageId)) {
            log.warn("Demo: First NACK + requeue for {}", messageId);
            channel.basicNack(deliveryTag, false, true);
            return;
        }

        // Only simulating processing here; in production, perform
        // idempotent business work and persist state before ACKing.
        log.info("Demo: completed {}, ACK deliveryTag={}",
                messageId, deliveryTag);
        channel.basicAck(deliveryTag, false);
    }
}
~~~

Note for clean observation: run **only one listener** consuming `demo.delivery.work` with `concurrency=1, prefetch=1`. If you leave another listener reading the same queue, RabbitMQ can route deliveries to that consumer and the log output will diverge from expectations.

### 7.5. Sending and observing

Start RabbitMQ and the application, then run:

~~~bash
curl -X POST "http://localhost:8080/lab/delivery/send?orderId=ORD-1001"
~~~

In Windows PowerShell, use `curl.exe` if the `curl` alias is incompatible with the sample syntax.

Expected log output will look **similar to**:

~~~text
RECEIVED orderId=ORD-1001, messageId=E-1,
         deliveryTag=1, redelivered=false, consumerTag=ctag-A
Demo: First NACK + requeue for E-1

RECEIVED orderId=ORD-1001, messageId=E-1,
         deliveryTag=2, redelivered=true, consumerTag=ctag-A
Demo: completed E-1, ACK deliveryTag=2
~~~

`E-1`, `ctag-A`, and the delivery tags are **illustrative placeholders**, not literal output. Actual `eventId/messageId` values are UUIDs; delivery tags can differ if the channel received earlier messages, and consumer tags are typically generated by the broker/container.

Comparison:

| Property | First delivery | Redelivery on same channel |
|---|---|---|
| Body / `messageId` | Unchanged | Usually unchanged |
| `deliveryTag` | A number on the channel | A **new** delivery number on the channel |
| `redelivered` | Usually `false` | `true` when broker redelivers |
| `consumerTag` | Tag of receiving consumer | May stay the same on same consumer; may differ if routed to another consumer |
| ACK/NACK to send | NACK the first delivery's tag | ACK the **redelivery's tag** |

In RabbitMQ Management, open **Queues and Streams → demo.delivery.work**. With fast listeners, the `Ready` and `Unacked` columns can drop back to 0 before the UI refreshes; **logs with `messageId` and delivery metadata** are more reliable for this experiment. Management shows queues, consumers, and connections, not a historical audit log of every `basic.deliver`.

## 8. Differences between ACK, NACK, reject, and AUTO

| Behavior | Command / configuration | What can the broker do next? |
|---|---|---|
| Processed successfully | `basicAck(tag, false)` | Removes delivery from unacked state; will not redeliver for this ACK |
| Temporary error, request redelivery | `basicNack(tag, false, true)` | Returns message to queue; may deliver to same or another consumer |
| Unprocessable error, do not requeue | `basicReject(tag, false)` | Dead-letters if matching DLX exists, otherwise drops message |
| NACK multiple deliveries without requeue | `basicNack(tag, true, false)` | Affects all unacked deliveries up through that tag on the channel |
| `@RabbitListener` Spring `AUTO` mode | Container ACKs when listener succeeds | Handler does not call `basicAck` directly |
| `@RabbitListener` `MANUAL` mode | Application ACKs/NACKs on exact channel/tag | Forgetting to confirm leaves message Unacked until another recovery event occurs |

**Classify errors before requeuing.** For transient network glitches, bounded retries with delay make sense; for invalid payloads, repeatedly NACKing with requeue causes an infinite loop. Production systems need retry policies, backoff, dead-letter queues, alerts, and controlled inspection/replay workflows.

A pattern separating three clear outcomes:

~~~java
@RabbitListener(queues = "orders.created", ackMode = "MANUAL")
public void handle(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();

    try {
        orderService.processIdempotently(message);
    } catch (TemporaryProcessingException e) {
        // Illustrative; production needs bounded retries and backoff.
        channel.basicNack(tag, false, true);
        return;
    } catch (InvalidMessageException e) {
        // Do not requeue; if queue defines a DLX, message can go to DLQ.
        channel.basicReject(tag, false);
        return;
    }

    // Only ACK after business side effects are durably recorded.
    channel.basicAck(tag, false);
}
~~~

This is an **algorithmic pattern**, where `orderService` and both exception classes are application-defined. If another exception occurs or ACK/NACK fails due to a closed channel, the application/container needs its own error strategy; never silently swallow exceptions and treat the message as completed.

## 9. Redelivery, retry, dead-lettering, and business duplicates

Compare three scenarios side by side:

| Scenario | Observable on delivery | What else to track |
|---|---|---|
| Consumer NACKs with `requeue=true` | May receive same message with `redelivered=true`; new tag | Failure count, retry timing, logs, and business state |
| Consumer rejects without requeue and queue has DLX | Message may move to DLQ; DLQ delivery is a separate delivery | Dead-letter history header `x-death`, source queue, error reason |
| Producer resends same `eventId` after confirm timeout | May be a new message; first delivery has `redelivered=false` | Idempotency by `eventId` and outbox/publisher confirm state |

**Never assume `redelivered=true` means business logic already ran once.** The broker only knows it delivered the message; it does not know whether the database committed. Likewise, **`redelivered=false` does not mean the message is a brand-new business event**: the producer may have republished the same event.

Inventory reservation example:

1. Consumer receives `eventId=E-42`, executes `INSERT reservation`, and commits the database.
2. Consumer loses connection before the broker receives ACK.
3. Broker redelivers `E-42` with a new delivery tag, likely `redelivered=true`.
4. Without deduplication, the order could reserve inventory twice.

An idempotent design typically puts a **unique constraint** on `eventId`/business key in the database and checks state transitions inside the same transaction. Upon receiving an already-completed event, the consumer can ACK the new delivery without repeating side effects. The `redelivered` flag remains helpful for logging, not as a substitute for data constraints.

### Publisher confirms do not use consumer delivery tags

`RabbitTemplate` on the producer can use **publisher confirms** to receive ACK/NACK from the broker per publication, such as via `CorrelationData`. That mechanism uses sequence numbers/confirm tracking on the **publisher channel**. It is **not the `deliveryTag` of a message delivered to a consumer**. Same word “ACK”, two completely different sides:

- **Publisher confirm ACK:** broker confirms the producer's publication; does not mean a `@RabbitListener` ran.
- **Consumer basic.ack:** consumer confirms a specific delivery on its channel; does not prove the producer received a confirm or that all business effects succeeded.

If a message fails to match any exchange/binding into a queue, publisher confirm may still ACK the publication even though the message went unrouted; combine with **mandatory publisher returns** when needed. When a message lands in a DLQ due to processing failure, monitor the DLQ rather than assuming the initial publish failed.

## 10. Observing and diagnosing in RabbitMQ Management

When RabbitMQ Management is enabled, you typically see sections for **Connections**, **Channels**, **Exchanges**, **Queues and Streams/Queues**, and **Consumers** (sometimes embedded in the queue details page depending on version).

| Symptom | What to inspect | Common mistake |
|---|---|---|
| `Ready` grows and `Consumers=0` | Is the listener connected to the right vhost/queue? | Listener not running, wrong queue name, wrong connection settings |
| `Unacked` stays stuck high | Is the listener ACKing/NACKing on the right channel/tag? | Forgot to ACK in `MANUAL`, hung processing, slow processing |
| Channel repeatedly closes with `unknown delivery tag` | Protocol error logs, `multiple` usage, double ACKs | Wrong tag/channel ACK, duplicate ACK, mixing `AUTO` and `MANUAL` |
| `redelivered=true` appears frequently | Exceptions, requeues, dropped channels/connections | Continuous transient errors, unbounded NACK loop |
| Messages arrive in DLQ | DLX binding, `x-death` header, application errors | Poison messages, non-requeue rejects, TTL expiry, or queue policy |
| Different consumer tag on each startup | Is listener/container recreating subscriptions? | Reconnects, restarts, concurrency changes |
| Same `eventId` processed twice | Idempotency records and per-message logs | Duplicate producer publish or consumer redelivery |

When logging in consumers, include key fields:

~~~text
time, eventId/messageId, queue, consumerTag, deliveryTag,
redelivered, businessKey, processingResult, ackAction, exceptionType
~~~

Include **correlation ID / trace ID** to connect producer, broker, and downstream services. Never use `deliveryTag` alone as a system-wide search key: to distinguish deliveries safely in logs, pair it with **channel/connection or session ID**, and to reconcile business events rely on `eventId`.

Management does not store historical logs of every ACKed message. A snapshot showing `Ready=0, Unacked=0` only tells you the queue holds no messages in those two states at that instant; **it does not prove every business task succeeded**.

## 11. Hands-on Exercises

**Exercise A — Observe redelivery on the same consumer.** Using the `DeliveryLabListener` example, send one event and capture two `RECEIVED` lines sharing the same `messageId`. Compare `deliveryTag` and `redelivered` between the two deliveries. Explain why the ACK must use the second delivery's tag.

**Exercise B — Consumer reconnect.** Send a message to a queue and intentionally stop the listener before ACKing in an isolated lab. Restart the listener and observe `consumerTag` and `deliveryTag` on the redelivery. Why can't you use the pre-reconnect tag to ACK on the new channel?

**Exercise C — Switch NACK to non-requeue reject.** In a copy of the lab, replace `basicNack(tag, false, true)` with `basicReject(tag, false)`. The message should appear in `demo.delivery.dlq` when DLX/bindings are configured properly. Compare with the requeue loop and inspect dead-letter metadata if present.

**Exercise D — Two consumers on the same queue.** Increase concurrency to 2, send multiple events, and observe different consumer tags. Does one message appear in both listeners simultaneously? Are delivery tags unique across the entire broker? Note the difference between **load-sharing one queue** and **fan-out to multiple queues**.

## 12. Self-Check Questions

**Question 1.** Two channels both receive a delivery with `deliveryTag=1`. Do these two tags identify the same message?

No. Delivery tags are meaningful **only per channel**; two channels can both assign tag 1 to two independent deliveries.

**Question 2.** Does `redelivered=false` prove the message was never processed by business logic before?

No. A producer may have sent a duplicate copy of the same event, or an intermediate pipeline may have republished a new message. You must rely on business IDs and idempotency.

**Question 3.** Is `consumerTag` the same as `messageId`?

No. Consumer tag identifies a **consumer subscription**, whereas message ID is an application-assigned property identifying the message.

**Question 4.** In `MANUAL` mode, forgetting to ACK leaves the message in what state?

It remains in the **Unacked** state while the connection/channel and delivery remain open; when the channel/connection closes, the broker can return unacked messages to the queue for redelivery.

**Question 5.** Why is `basicAck(tag, true)` dangerous when multiple tasks run concurrently on the same channel?

Because `multiple=true` can ACK **every unacked delivery up through that tag** on the channel, including tasks still in progress.

**Question 6.** A consumer hits a permanent invalid-message error; should it keep calling `basicNack(tag, false, true)`?

No. Infinite requeues can cause a hot loop. Use bounded retries, backoff, and a DLQ or another controlled error-handling strategy.

## 13. Key Takeaways

- **`deliveryTag`** identifies a **delivery on a specific channel**; use it to ACK/NACK/reject with the **matching tag and channel**. It is not a message ID or event ID.
- **`redelivered`** only signals that the broker is **redelivering**; it does not tell you whether processing succeeded or how many retries happened, and it does not replace idempotency.
- **`consumerTag`** identifies a **consumer subscription** and can change across reconnects/restarts; useful for logs and diagnostics rather than business keys.
- With **`@RabbitListener`**, distinguish Spring's `AUTO` mode from `MANUAL`. Deliveries must be confirmed consistently; retry/requeue, dead-lettering, and durable persistence must be designed together.
- Reliable systems still require **publisher confirms/returns, transaction control, idempotency, bounded retries, and queue/channel monitoring** alongside per-delivery metadata.
