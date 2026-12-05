# basicAck, basicNack, and basicReject

Suppose a consumer receives an order event from RabbitMQ. Upon receipt, it must read the data, write to the database, and decide: **confirm it was processed**, **request redelivery**, or **remove the delivery from the queue for error handling**? In the AMQP 0-9-1 protocol, the three key operations are `basicAck`, `basicNack`, and `basicReject`.

With **Spring AMQP**, the `@RabbitListener` container can ACK automatically after the listener succeeds (`AcknowledgeMode.AUTO`), or the application can call commands directly on `com.rabbitmq.client.Channel` (`MANUAL`). This choice directly affects message loss risk, duplicate handling, retries, and dead-lettering.

This lesson belongs to the **Consumer Acknowledgments** chapter of the **SPRING_AMQP** module. We will use `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings to practice, while distinguishing consumer ACK from publisher confirms, transactions, and business outcomes to build reliable asynchronous processing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe the lifecycle of an **unacknowledged delivery (Unacked)** and the meaning of `deliveryTag`.
2. Accurately explain the `multiple` parameter on `basicAck`/`basicNack` and `requeue` on `basicNack`/`basicReject`.
3. Choose the right command when a listener succeeds, hits a transient error, or receives an unrecoverable bad message.
4. Distinguish `AcknowledgeMode.AUTO`, `MANUAL`, and `NONE` in Spring AMQP.
5. Write a manual-ACK `@RabbitListener` with three branches: ACK, NACK + requeue, and Reject + dead-letter.
6. Avoid double ACKing, ACKing on the wrong channel, infinite requeue loops, and confusing broker–producer ACK with consumer–broker ACK.
7. Observe Ready/Unacked/DLQ in RabbitMQ Management and design appropriate retry/idempotency strategies.

## 2. Why does consumer acknowledgment exist?

When a producer publishes to an exchange, RabbitMQ routes the message through a binding into the matching queue. The broker delivers the message to a consumer; when using **manual acknowledgment** at the RabbitMQ level, the broker holds the delivery in the **unacknowledged** state until it receives an ACK, NACK/reject, or the associated channel/connection ceases to exist.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as RabbitTemplate / Producer
    participant X as Exchange + Binding
    participant Q as RabbitMQ Queue
    participant L as @RabbitListener / Consumer
    P->>X: basic.publish(message)
    X->>Q: Route into queue
    Q-->>L: basic.deliver(tag=7)
    Note over Q,L: Delivery is in Unacked state
    L->>L: Validate and execute business logic
    L-->>Q: basic.ack(tag=7)
    Note over Q,L: Broker completes delivery after ACK
~~~

If the listener **does not ACK** because it is taking a long time to process, the message remains in the **Unacked** state. If the channel or connection closes while the delivery is unacknowledged, the broker can **return the message to the queue and redeliver it**. Thus, the standard mechanism leads to **at-least-once delivery**, and the application must be prepared for duplicate processing.

**Consumer ACK does not automatically confirm a database transaction.** The broker only knows the consumer sent an acknowledgment command for the delivery. If the application ACKs first, then writes to the database and crashes, the message can be lost from a business perspective. The safe practice is typically **process, commit business state durably, then ACK**, combined with idempotency when a delivery is redelivered.

## 3. `deliveryTag`: ACKing the right delivery on the right channel

When the broker delivers a message on an AMQP channel, it assigns an **incrementing delivery tag scoped to that channel**. For example:

~~~text
Consumer channel A: tag 1, 2, 3, ...
Consumer channel B: tag 1, 2, 3, ...
~~~

`deliveryTag=1` on channel A does not have the same meaning as `deliveryTag=1` on channel B. The same event redelivered after a consumer loses connection can receive a different tag, or even start again from 1 on a new channel.

In Spring AMQP:

~~~java
@RabbitListener(queues = "orders.created", ackMode = "MANUAL")
public void receive(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    // Use the channel of this exact message delivery to ACK/NACK.
    channel.basicAck(tag, false);
}
~~~

In the code above, `Message` is `org.springframework.amqp.core.Message`, `Channel` is `com.rabbitmq.client.Channel`, and `IOException` is `java.io.IOException`. The `orders.created` queue must already exist or be declared via topology; the example only illustrates retrieving the tag.

### Why not store delivery tag as an event ID?

| Identifier | Scope | Stable across redelivery/reconnect? | Purpose |
|---|---|---|---|
| `deliveryTag` | **One channel** on consumer side | No | ACK/NACK the specific delivery |
| `consumerTag` | Consumer subscription on channel | Should not be assumed | Trace which consumer received it |
| `messageId` | Property typically set by producer | May stay the same on broker redelivery; not guaranteed if producer publishes a fresh copy | Trace payload/message |
| `eventId` | Business key defined by application | **Must stay stable across retries of the same event** | Idempotency, reconciliation, and logging |

**ACKing with a nonexistent tag, an already-ACKed tag, or a tag belonging to another channel** can make RabbitMQ close the channel with a protocol error such as `PRECONDITION_FAILED - unknown delivery tag`. When the channel closes, other unacknowledged deliveries on that channel can be redelivered by the broker.

## 4. Three core commands: syntax and semantics

Here is the direct RabbitMQ Java client API:

~~~java
channel.basicAck(deliveryTag, multiple);
channel.basicNack(deliveryTag, multiple, requeue);
channel.basicReject(deliveryTag, requeue);
~~~

| Command | Meaning | Has `multiple`? | Has `requeue`? |
|---|---|---|---|
| **`basicAck`** | Consumer confirms delivery is complete | Yes | No |
| **`basicNack`** | Consumer rejects one or more deliveries | Yes | Yes |
| **`basicReject`** | Consumer rejects a single delivery | **No** | Yes |

**`basicNack` is RabbitMQ's extension for negative acknowledgment**, supporting batch rejection; `basicReject` corresponds to the AMQP 0-9-1 reject method and applies to a single delivery only.

### 4.1. `basicAck(deliveryTag, multiple)`

Confirms that the specified delivery (or deliveries) is complete on the consumer side.

~~~java
// ACK exactly one delivery:
channel.basicAck(deliveryTag, false);

// ACK all UNACKED deliveries on the same channel with tag <= deliveryTag:
channel.basicAck(deliveryTag, true);
~~~

Setting `multiple=false` targets **a single tag**. Setting `multiple=true` targets **every unacknowledged delivery with a tag less than or equal to the given tag on the same channel**. This is not an "ACK the N most recent messages" operation, and it never spans across channels.

For example, channel A has delivery tags 5, 6, 7, and 8 currently **Unacked**:

| Call | Effect on channel A |
|---|---|
| `basicAck(7, false)` | ACKs tag 7; tags 5, 6, 8 remain unacked |
| `basicAck(7, true)` | ACKs all Unacked tags ≤ 7, i.e., 5, 6, 7 |
| `basicAck(8, false)` | ACKs only tag 8 |

Do not use `multiple=true` when a listener processes multiple deliveries **concurrently and unfinished** on the same channel: a batch ACK can mistakenly confirm work that is still running.

### 4.2. `basicNack(deliveryTag, multiple, requeue)`

Notifies the broker that the consumer **did not complete** one or more deliveries, while specifying whether to place them back in the queue.

~~~java
// Reject one delivery and request redelivery:
channel.basicNack(deliveryTag, false, true);

// Reject one delivery, DO NOT return to queue:
channel.basicNack(deliveryTag, false, false);

// Reject all unacked deliveries up to this tag on the same channel:
channel.basicNack(deliveryTag, true, false);
~~~

If `requeue=true`, the broker attempts to return the message to the queue for delivery to an eligible consumer (which may be **the very same consumer that just NACKed**). Exact ordering after requeue depends on queue state and concurrency; do not assume the message is always placed at the tail of the queue or always routed to a different consumer.

If `requeue=false`, the broker removes the delivery from the active processing path; when the queue has a **dead-letter exchange (DLX)** configured with valid routing, the message can be dead-lettered; otherwise, it may be dropped.

### 4.3. `basicReject(deliveryTag, requeue)`

`basicReject` rejects **exactly one delivery**, with no `multiple` parameter:

~~~java
// Permanent data error: reject, do not requeue.
channel.basicReject(deliveryTag, false);

// Reject and request returning to the queue.
channel.basicReject(deliveryTag, true);
~~~

For a single delivery and the same `requeue` value, `basicNack(tag, false, requeue)` and `basicReject(tag, requeue)` generally produce the same broker behavior. The key difference is that **`basicNack` can apply to a group via `multiple=true`**, whereas `basicReject` cannot.

**Do not think "errors always use `basicReject` and retries always use `basicNack`."** Both NACK and Reject can request requeue or not, depending on the parameter. Choose the operation based on how many deliveries need settling and your business goal.

## 5. ACK/NACK/Reject decision table

| Situation | Suggested command | Meaning / notes |
|---|---|---|
| Processing succeeded and appropriate business result committed | `basicAck(tag, false)` | Broker can finalize the delivery |
| Message fails schema validation, missing required fields, unprocessable | `basicReject(tag, false)` | If DLX exists, routes to DLQ for investigation |
| Single delivery hit a transient error and policy permits requeue | `basicNack(tag, false, true)` | Risks immediate redelivery and tight hot loop; **must bound retries** |
| Single delivery should move to dead-letter instead of requeue | `basicNack(tag, false, false)` | DLX/binding must be properly declared |
| Rejecting multiple unacked deliveries on **the same channel** | `basicNack(tag, true, false)` | Use only when you strictly control the entire tag range |
| Processing individual deliveries across multiple workers/threads | ACK/NACK each tag with `multiple=false` | Never accidentally ACK other unfinished tasks |
| Consumer hasn't finished and connection drops | Cannot guarantee ACK was sent | Broker can redeliver; duplicate handling required |

**ACK/NACK commands sent from the client do not share a transaction with the database.** If the network drops right during ACK, the producer/consumer cannot know whether the broker received the signal. Therefore, design event handling to be safely repeatable.

## 6. How do `requeue=true`, redelivery, and DLX differ?

~~~mermaid
flowchart TD
    Q["Queue has message"] --> D["Broker delivers to consumer"]
    D --> H{"Processing outcome?"}
    H -->|Success| A["basicAck(tag, false)"]
    H -->|Temporary retry| N["basicNack(tag, false, true)"]
    H -->|Permanent error| R["basicReject(tag, false)"]
    N --> Q
    R --> DL{"Queue has valid DLX?"}
    DL -->|Yes| DLQ["DLX routes to DLQ"]
    DL -->|No| DROP["Message may be dropped"]
~~~

### 6.1. Redelivery does not mean "processed once"

When the broker redelivers a message, the `redelivered` metadata flag is typically `true`. That means the broker knows **the message was delivered before**, but **does not prove** business logic finished. For example, the broker delivered the message and the connection died before the listener even started.

Conversely, `redelivered=false` **does not prove the business event is new**. A producer might publish two separate messages with the same `eventId` after a publisher confirm timeout. Therefore, **`redelivered` does not replace idempotency**, nor is it a retry counter.

### 6.2. Hot requeue is a common design flaw

Suppose a listener consistently fails reaching the DB and calls `basicNack(tag, false, true)`. The broker can redeliver immediately, the consumer NACKs again, creating a loop:

~~~text
deliver → error → NACK requeue=true
        → deliver → error → NACK requeue=true
        → deliver → ...
~~~

The result is spiking CPU, connections, and logs while business work makes no progress. For transient errors, use **bounded retries with backoff**, such as via Spring Retry, delay queues/TTL+DLX, a managed retry worker, or an appropriate queue policy. After the retry threshold, move to a DLQ/alert or manual intervention.

RabbitMQ **quorum queues** have delivery-limit mechanisms and dedicated metadata, though that depends on queue type and broker policy; **do not rely on the `redelivered` flag to count attempts**. The `x-death` header mainly tracks dead-letter events, not in-place `basicNack(..., requeue=true)` attempts.

### 6.3. DLX only works after a message has entered a queue

When a message in a queue is rejected/NACKed with `requeue=false`, expires via TTL, or hits a matching dead-letter condition, the queue can forward the message to a **DLX**. The DLX then routes by routing key/binding to a DLQ if configured appropriately.

**Publisher return differs from DLX:** a producer publishing to an exchange that matches no bindings can receive a `basic.return` when `mandatory` is enabled; the message does not automatically "enter the consumer's DLQ" if it never reached the source queue.

## 7. Spring AMQP: AUTO, MANUAL, and NONE

Spring AMQP offers three `AcknowledgeMode` values:

| Spring mode | Behavior | When to consider |
|---|---|---|
| **`AUTO`** | Listener container **automatically ACKs** when handler completes normally; handles errors via error handler/requeue/reject | Suitable for most synchronous consumers |
| **`MANUAL`** | Application explicitly calls `basicAck`/`basicNack`/`basicReject` on the `Channel` passed into the listener | Need explicit control over ACK per business outcome |
| **`NONE`** | Equivalent to RabbitMQ consumer `autoAck`: broker does not wait for manual ACK | Only when losing messages on consumer errors is acceptable |

**Spring `AUTO` is not RabbitMQ `autoAck=true`.** Spring's AUTO means the container manages ACK after processing; RabbitMQ's autoAck means the broker **does not hold the delivery waiting for consumer confirmation**.

### 7.1. In Spring Boot

Common configuration:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
~~~

In `AUTO`, **do not also call `channel.basicAck`** for the same delivery: the container may ACK a second time, causing `unknown delivery tag`. On handler errors, `default-requeue-rejected`, special exceptions, error handlers, and retry interceptors influence reject/requeue decisions; not every exception is treated identically.

### 7.2. In `MANUAL`

Selected via container factory configuration or directly on the annotation:

~~~java
@RabbitListener(queues = "orders.created", ackMode = "MANUAL")
public void receive(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();

    // Execute business logic; on success:
    channel.basicAck(tag, false);
}
~~~

Every execution path must reach a valid settlement decision. **Forgetting ACK/NACK** can leave the delivery in the Unacked state while the channel remains open, and eventually trigger redelivery after the channel/connection closes. Avoid both ACKing before commit and duplicate ACKs.

### 7.3. In `NONE`

The broker does not wait for consumer confirmation. The system can reduce ACK overhead, yet if the process loses connection after the broker delivers the message and before the database commits, the message is already gone from the queue. Do not use `NONE` for critical business flows without another mechanism compensating for that risk.

## 8. Complete lab: practicing all three commands

The lab uses **Spring Boot 3.x / Spring AMQP 3.x, Java 17+**, a direct exchange, a work queue, and a DLQ. The `MANUAL` listener performs:

- Messages starting with `ORD-`: simulate successful processing, then **ACK**.
- Messages starting with `RETRY-`: **NACK + requeue once in demo memory**, then ACK on redelivery.
- Messages starting with `BAD-` or missing `messageId`: **Reject without requeue**, so the message is dead-lettered.

In-memory state is only for observing redelivery effects; **it is not a durable retry policy**. Production requires bounded, durably tracked/controlled retries and idempotency.

### 8.1. Start RabbitMQ

If you don't have a local broker running, use:

~~~bash
docker run -d --name rabbitmq-ack-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab -e RABBITMQ_DEFAULT_PASS=lab123456 rabbitmq:4-management
~~~

RabbitMQ Management is typically at `http://localhost:15672`. The `lab/lab123456` credentials are **for learning environments only**; never use defaults in real deployments. If those ports are occupied, use an existing broker or adjust ports. In production, manage credentials via secrets, restrict vhost permissions, and enable TLS as required.

### 8.2. Maven dependencies

In a Spring Boot project with parent/BOM version management:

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

The application has a `@SpringBootApplication` class in a package enclosing the `@Configuration`, `@RestController`, and `@Component` classes below. Spring Boot auto-configures `RabbitTemplate` and listener container factories in standard setups. There is no need to manually create a `ConnectionFactory` just for this lab.

### 8.3. `application.yml`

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
      type: simple
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        acknowledge-mode: manual
~~~

**`concurrency=1` and `prefetch=1`** make the initial delivery, requeue, and subsequent delivery easy to follow in logs. In real systems, concurrency and prefetch must be chosen based on load, latency, downstream capacity, and ordering guarantees; not every app should set them to 1.

### 8.4. Exchange, queue, binding, and DLQ

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AckLabTopology {

    @Bean
    DirectExchange ackEventsExchange() {
        return new DirectExchange("demo.ack.events", true, false);
    }

    @Bean
    DirectExchange ackDeadLetterExchange() {
        return new DirectExchange("demo.ack.dlx", true, false);
    }

    @Bean
    Queue ackWorkQueue() {
        return QueueBuilder.durable("demo.ack.work")
                .deadLetterExchange("demo.ack.dlx")
                .deadLetterRoutingKey("demo.ack.dead")
                .build();
    }

    @Bean
    Queue ackDeadLetterQueue() {
        return QueueBuilder.durable("demo.ack.dlq").build();
    }

    @Bean
    Binding ackWorkBinding(Queue ackWorkQueue,
                           DirectExchange ackEventsExchange) {
        return BindingBuilder.bind(ackWorkQueue)
                .to(ackEventsExchange)
                .with("order.created");
    }

    @Bean
    Binding ackDeadLetterBinding(Queue ackDeadLetterQueue,
                                 DirectExchange ackDeadLetterExchange) {
        return BindingBuilder.bind(ackDeadLetterQueue)
                .to(ackDeadLetterExchange)
                .with("demo.ack.dead");
    }
}
~~~

Processing flow:

~~~text
RabbitTemplate -> demo.ack.events (direct)
                  -> [routing key = order.created]
                  -> demo.ack.work
                       ├─ ACK                -> delivery completes
                       ├─ NACK requeue=true  -> returns to demo.ack.work
                       └─ REJECT requeue=false
                            -> demo.ack.dlx
                            -> demo.ack.dlq
~~~

Spring Boot normally declares exchange/queue/binding beans via `RabbitAdmin` when a connection and appropriate auto-declaration are active. If the queue already exists with different DLX arguments, RabbitMQ may report `PRECONDITION_FAILED - inequivalent arg`; never delete queues containing live data just to make a sample run.

### 8.5. `RabbitTemplate` producer: setting a stable `messageId`

~~~java
import java.util.Map;
import java.util.UUID;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab/ack")
public class AckLabPublisher {

    private final RabbitTemplate rabbitTemplate;

    public AckLabPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @PostMapping("/send")
    public ResponseEntity<Map<String, String>> send(
            @RequestParam(defaultValue = "ORD-1001") String orderId) {

        String eventId = UUID.randomUUID().toString();

        rabbitTemplate.convertAndSend(
                "demo.ack.events",
                "order.created",
                orderId,
                message -> {
                    var properties = message.getMessageProperties();
                    properties.setMessageId(eventId);
                    properties.setHeader("eventId", eventId);
                    properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                });

        return ResponseEntity.accepted().body(
                Map.of("eventId", eventId, "orderId", orderId));
    }
}
~~~

`eventId` and `messageId` trace a business event; they are **not** `deliveryTag`. `RabbitTemplate.convertAndSend` returning and HTTP `202 Accepted` are **not** publisher confirms or consumer ACKs. To know whether the broker confirmed publication and a queue accepted it, configure publisher confirms/returns separately on the producer.

### 8.6. `MANUAL` consumer: ACK, NACK, Reject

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
public class AckLabListener {

    private static final Logger log =
            LoggerFactory.getLogger(AckLabListener.class);

    // FOR LAB ONLY: lost on restart; do not use as a production retry store.
    private final Set<String> retrySeen = ConcurrentHashMap.newKeySet();

    @RabbitListener(queues = "demo.ack.work", ackMode = "MANUAL")
    public void receive(Message message, Channel channel) throws IOException {
        MessageProperties p = message.getMessageProperties();
        long tag = p.getDeliveryTag();
        String eventId = p.getMessageId();
        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        log.info(
                "RECEIVED eventId={} orderId={} tag={} redelivered={} consumer={}",
                eventId, orderId, tag, p.isRedelivered(), p.getConsumerTag());

        // Branch 1: permanent error message -> do not requeue, route to DLQ.
        if (eventId == null || eventId.isBlank()
                || orderId.isBlank() || orderId.startsWith("BAD-")) {
            log.warn("REJECT eventId={}, tag={}", eventId, tag);
            channel.basicReject(tag, false);
            return;
        }

        // Branch 2: demonstrate a one-time transient error, then allow retry.
        if (orderId.startsWith("RETRY-") && retrySeen.add(eventId)) {
            log.warn("NACK + REQUEUE eventId={}, tag={}", eventId, tag);
            channel.basicNack(tag, false, true);
            return;
        }

        // Branch 3: simulate completed business logic.
        // Production: idempotent processing + durable DB commit before ACK.
        log.info("ACK eventId={}, tag={}", eventId, tag);
        channel.basicAck(tag, false);
    }
}
~~~

**Read the example's constraints carefully:**

- `@RabbitListener(ackMode = "MANUAL")` requires the **application** to decide ACK/NACK. There is no auto-ACK after the listener returns on the normal branch.
- `basicAck(tag, false)`, `basicNack(tag, false, true)`, and `basicReject(tag, false)` use **the tag of the delivery currently being processed** and the **channel passed into the listener**.
- The `retrySeen` set only simulates **a single requeue**. Across multiple JVMs/consumers, restarts, or duplicate events, this logic **does not control retries system-wide** and can grow unbounded in memory. Never reuse this mechanism in production.
- If calling ACK/NACK throws `IOException` due to a broken channel/connection, do not guess whether the broker received the command; avoid re-ACKing on another channel. The delivery may be redelivered.
- This code only simulates successful work via logs. Never ACK before real business work is recorded; if external processing can throw exceptions, enforce a clear error handling and settlement policy.

## 9. Running tests and comparing results

### 9.1. Successful processing: `basicAck`

~~~bash
curl -X POST "http://localhost:8080/lab/ack/send?orderId=ORD-1001"
~~~

Expected log (ID/tag values are illustrative):

~~~text
RECEIVED eventId=e-1 orderId=ORD-1001 tag=1 redelivered=false
ACK eventId=e-1 tag=1
~~~

Result: `demo.ack.work` no longer holds that delivery in Unacked once the broker receives the ACK. No message moves to `demo.ack.dlq` because the listener did not reject.

### 9.2. NACK + requeue: `basicNack`

~~~bash
curl -X POST "http://localhost:8080/lab/ack/send?orderId=RETRY-1002"
~~~

Similar log:

~~~text
RECEIVED eventId=e-2 orderId=RETRY-1002 tag=2 redelivered=false
NACK + REQUEUE eventId=e-2 tag=2
RECEIVED eventId=e-2 orderId=RETRY-1002 tag=3 redelivered=true
ACK eventId=e-2 tag=3
~~~

Key observations:

1. `eventId` remains the same value because this is **the same message being redelivered**.
2. The second `deliveryTag` **differs from the first** on the same channel; if the channel changes, the tag sequence can restart.
3. `redelivered=true` shows the broker is redelivering, though it does not prove business data was written.
4. You must ACK with the **current delivery's tag**, not the old tag from the first delivery.

### 9.3. Reject without requeue: `basicReject`

~~~bash
curl -X POST "http://localhost:8080/lab/ack/send?orderId=BAD-1003"
~~~

Log:

~~~text
RECEIVED eventId=e-3 orderId=BAD-1003 tag=4 redelivered=false
REJECT eventId=e-3 tag=4
~~~

If the DLX/binding is valid, the broker dead-letters the message into `demo.ack.dlq`. Do not attach an automatic consumer to the DLQ in this lab: that lets you open **RabbitMQ Management → Queues and Streams → demo.ack.dlq** and inspect the message waiting for investigation.

### Comparison table

| Message | Listener command | `demo.ack.work` | `demo.ack.dlq` |
|---|---|---|---|
| `ORD-1001` | `basicAck(tag,false)` | Delivery completed | Does not contain this message |
| `RETRY-1002`, attempt 1 | `basicNack(tag,false,true)` | Returned to queue for redelivery | Not sent to DLQ just by NACK requeue |
| `RETRY-1002`, attempt 2 | `basicAck(tag2,false)` | New delivery completed | Does not contain this message |
| `BAD-1003` | `basicReject(tag,false)` | Removed from active processing path | Appears here if DLX/binding is valid |

In Windows PowerShell, use `curl.exe` instead of the `curl` alias if the syntax above does not work.

**Log lines are illustrative, not fixed tag numbers.** RabbitMQ may assign higher tags or change consumer/channel after reconnects. When a listener ACKs quickly, Management might show `Ready=0, Unacked=0` before you look; logs containing `eventId` provide more reliable tracing.

## 10. The `multiple` parameter and the batch ACK trap

### 10.1. Deliveries on the same channel

Suppose a channel has three unacknowledged deliveries: 10, 11, and 12. Work for tags 10 and 12 is complete, while tag 11 is still updating the database.

~~~text
Channel X:
  tag=10 -> DONE
  tag=11 -> IN_PROGRESS
  tag=12 -> DONE
~~~

If you call:

~~~java
channel.basicAck(12, true);
~~~

The broker will ACK **all unacknowledged deliveries with tag ≤ 12**, including tag 11 **even though business processing hasn't finished**. If the process crashes immediately afterward, message tag 11 will not be redelivered despite uncommitted work.

Instead:

~~~java
channel.basicAck(10, false);
channel.basicAck(12, false);
// Only after tag 11 genuinely completes:
channel.basicAck(11, false);
~~~

This is why **`multiple=false`** is the simple, safe starting choice—especially when concurrent processing or async/batch workflows leave multiple deliveries in flight. Only use `multiple=true` when you know for certain that **all unacknowledged deliveries up to that tag have finished** on the same channel.

### 10.2. Batch `basicNack` has an even broader impact

~~~java
channel.basicNack(12, true, false);
~~~

This rejects **every unacknowledged delivery with tag ≤ 12** on the channel, and `requeue=false` can send multiple messages at once to dead-letter/discard. If you only intend to reject tag 12:

~~~java
channel.basicNack(12, false, false);
~~~

`basicReject` does **not** support batch behavior. What matters isn't choosing a shorter call, but knowing **exactly which deliveries are affected**.

## 11. Production failure paths: bounded retries, idempotency, transactions

### 11.1. Classify errors instead of blindly requeuing

| Error category | Example | Typically appropriate handling |
|---|---|---|
| **Permanent data error** | Malformed JSON, missing ID, unsupported schema version | Reject without requeue → DLQ/inspection |
| **Transient infrastructure error** | DB timeout, brief downstream outage | Bounded retry with backoff; after threshold, move to DLQ/alert |
| **Uncertain business outcome** | Database committed yet consumer connection dropped before ACK | Redelivery may occur; consumer must be idempotent |
| **Topology/publish error** | Misconfigured exchange/binding prevented publication from reaching queue | Handle on producer via publisher returns/confirms; not consumer NACK |
| **Unrecoverable logic error** | Impossible business rule violation | Record appropriate business state, reject or ACK per design contract |

You cannot apply a single policy to every exception. Validation errors should not retry infinitely; transient DB errors may need a delayed retry instead of immediate rejection.

### 11.2. A safe ordered business processing pattern

~~~text
1. Receive delivery and read eventId
2. Validate schema, version, required fields
3. Check whether eventId was already processed (idempotency store)
4. Execute business transaction and durably record eventId
5. After transaction commits, call basicAck(tag, false)

On unrecoverable data error:
  -> basicReject(tag, false), DLQ if configured

On transient infrastructure error:
  -> bounded retry/backoff per design
  -> only NACK requeue=true when it will not create a tight hot loop
~~~

**There is no automatic atomic transaction spanning the database and consumer ACK.** If the transaction commits yet the ACK is lost, the broker can redeliver. Your idempotency mechanism must detect that `eventId` was already processed and ACK the new delivery without repeating side effects.

If the consumer also publishes downstream events, evaluate the **transactional outbox** pattern to avoid committing DB state while failing to publish the next event. `basicAck` does not automatically trigger publisher confirms for `RabbitTemplate`, and AMQP transactions do not automatically wrap database transactions.

### 11.3. Async listeners: never ACK while background work is unfinished

Incorrect pattern:

~~~java
@RabbitListener(queues = "orders.created")
public void receive(String orderId) {
    CompletableFuture.runAsync(() -> processOrder(orderId));
    // Listener returns; container in AUTO mode can ACK before
    // processOrder() actually finishes.
}
~~~

This snippet illustrates an **anti-pattern**, not production code. If async processing is required, choose an async listener/acknowledgment mechanism supported by your Spring AMQP version or manage `MANUAL` carefully, tracking future completion, errors, timeouts, and channel lifecycle. Never hold onto a `Channel` and arbitrarily ACK from multiple threads, as RabbitMQ Java client channels are not safe for uncontrolled concurrent sharing.

### 11.4. Producer confirms differ from consumer ACKs

| Side | Signal | What does it prove? |
|---|---|---|
| Producer → broker | Publisher confirm ACK/NACK | Broker confirmed publication at the publisher confirm protocol level |
| Broker → producer | Publisher return | With appropriate mandatory flag, publication routed to zero queues |
| Consumer → broker | `basicAck`/`basicNack`/`basicReject` | Consumer confirmed/rejected **the delivery** |
| Business service / database | Business status | Business work completed or requires follow-up |

Specifically, a publisher can receive a **confirm ACK while the message is returned** when no queue matches. That is completely different from consumer `basicNack`, because a consumer can only NACK **a delivery already handed to it by the broker**.

## 12. Observing via RabbitMQ Management and logs

In Management (usually at `http://localhost:15672` if the plugin is enabled), open `demo.ack.work` and `demo.ack.dlq`:

| Metric | How to read it | What not to assume |
|---|---|---|
| **Ready** | Messages waiting to be delivered to consumers | Not necessarily total unfinished work |
| **Unacked** | Deliveries sent by broker without a final ACK/NACK/reject | Does not prove each task is running on CPU; could be buffered or waiting on I/O |
| **Consumers** | Active consumers subscribed to the queue | Does not guarantee all listeners are succeeding |
| **Deliver / Ack rate** | Message delivery / ACK rates | Does not directly measure business transactions |
| **Redeliver rate** | Rate of redeliveries | Does not distinguish network drops from intentional retries |
| **DLQ Ready** | Messages awaiting investigation in DLQ | Cannot assume every error lands here |

Include these fields in application logs:

~~~text
timestamp, eventId, orderId, consumerTag, deliveryTag,
redelivered, queue, ackAction, exceptionClass, processingLatency
~~~

`deliveryTag` **is not globally unique**; to trace a delivery, pair it with channel/connection or session info. To trace the same event across producer, retries, and consumers, use `eventId` as the primary key.

**Inspecting the DLQ:** messages rejected without requeue may carry the dead-letter history header `x-death`. This header records reasons, source queue, and corresponding dead-letter counts; it is **not a count of `basicNack(..., requeue=true)` calls on the same queue**.

### If Unacked keeps rising

Check in order:

1. Is a `MANUAL` listener forgetting to ACK/NACK on an exception branch?
2. Is blocking I/O or a database transaction hung?
3. Are `prefetch` and concurrency too high for downstream capacity?
4. Are consumers dying or reconnecting, causing redeliveries?
5. Is improper `multiple=true`/cross-channel access closing channels and creating a recovery loop?

Raising concurrency will not fix congestion if the bottleneck sits in the database or a downstream API. Measure throughput, processing time, and errors before tuning.

## 13. Common issues

| Symptom | Possible cause | Remediation |
|---|---|---|
| Message stays **Unacked** for a long time | Forgot ACK in MANUAL; hung handler | Add ACK/NACK on every path; inspect thread dumps and timeouts |
| Channel closed with `unknown delivery tag` | Duplicate ACK, stale tag, cross-channel ACK, mixing AUTO + manual | Use current delivery's tag/channel and ACK once |
| Message redelivered rapidly many times | Repeated `basicNack(..., requeue=true)` or error handler requeue | Bounded retries with backoff; avoid hot loops |
| Bad data vanishes, DLQ stays empty | Rejected without requeue when no valid DLX/binding exists | Declare and verify DLX/DLQ; monitor errors |
| Failed message stays in main queue instead of DLQ | NACKed/Rejected with `requeue=true` | Switch to `requeue=false` when intending to dead-letter |
| Messages lost after listener started | Using broker `NONE`/autoAck or ACKing before commit | Use AUTO/MANUAL appropriately and ACK after work finishes |
| Message ACKed yet business logic ran twice | Committed, ACK lost, delivery redelivered | Idempotency via event ID, transactions, and DB constraints |
| `multiple=true` caused data loss | ACKed concurrent in-flight deliveries prematurely | Prefer `multiple=false` or tightly controlled batch ACKs |
| Message failed after publisher confirm ACK | Confirm only covers publish; consumer can still fail | Monitor consumer errors, queues, DLQ, and business state separately |
| Message never entered queue even though `RabbitTemplate` didn't error | Wrong exchange/routing key/binding, mandatory/returns disabled | Check topology and publisher returns/confirms; do not try to fix with consumer ACK |
| ACK failed on connection loss | Uncertain whether broker received the ACK | Do not re-ACK on a new channel; support redelivery and idempotency |

## 14. Practice exercises

**Exercise A — Compare the three commands.** Run the lab and send three events: `ORD-1001`, `RETRY-1002`, and `BAD-1003`. Record `eventId`, `deliveryTag`, `redelivered`, the ACK/NACK/Reject action, and queue/DLQ states. Explain why only `BAD-1003` enters the DLQ in the lab setup.

**Exercise B — Analyze `multiple`.** Suppose a channel has unacked tags 1, 2, and 3, where tag 2 is still processing. Compare `basicAck(3, true)` and `basicAck(3, false)`. Question: which call would mistakenly confirm tag 2? Do not test accidental ACKs on a broker holding real data.

**Exercise C — Missing DLX.** In another lab setup, create a queue with no DLX and reject a message with `requeue=false`. Observe whether the message remains in the queue; state why DLQs and alerts are necessary for poison messages.

**Exercise D — Hot requeue.** Sketch a scenario where the DB always times out. What happens if every attempt calls `basicNack(tag, false, true)`? Design an alternative with max retries, backoff, and a clean DLQ exit.

**Exercise E — Restart after business commit.** Allow an event to be written to the DB successfully without ACKing, then simulate consumer disconnection in the lab. When the broker redelivers, check the processed `eventId` and decide whether to repeat side effects. Distinguish `redelivered` from an idempotency key.

**Exercise F — AUTO vs. MANUAL.** Switch an isolated test listener to `AUTO`, remove manual ACK calls, and test both a successful handler and a throwing handler. Document container behavior and design retry/DLQ. Never run two competing test listeners on the same queue if you want clean observations of one handler.

## 15. Self-check questions

**Question 1.** How does `basicAck(deliveryTag, false)` differ from `basicAck(deliveryTag, true)`?

**Answer:** `false` ACKs only the delivery with that exact tag; `true` ACKs all **unacknowledged** deliveries with a tag less than or equal to the specified tag on **the same channel**.

**Question 2.** How are `basicNack(tag, false, false)` and `basicReject(tag, false)` similar and different?

**Answer:** Both reject **a single delivery** **without requesting requeue**; the message can go to a DLX/DLQ if properly configured. `basicNack` also offers a `multiple` option for batch rejection, whereas `basicReject` does not.

**Question 3.** To ask RabbitMQ to redeliver a single message, what do you use?

**Answer:** Both `basicNack(tag, false, true)` and `basicReject(tag, true)` can request requeuing a single delivery. You must cap attempts, as the message can be redelivered immediately.

**Question 4.** When a listener uses Spring `AUTO`, should you call `basicAck` at the end of the method?

**Answer:** No. The container manages ACK when the listener succeeds. Manually ACKing the same delivery again can cause double-ack/unknown delivery tag errors.

**Question 5.** Does `redelivered=true` prove a previous attempt committed to the database?

**Answer:** No. It only indicates the broker is redelivering a message that was delivered before. You need idempotency and durable business state to know which side effects occurred.

**Question 6.** The producer received a publisher confirm ACK—does that mean the consumer should call `basicAck` right away without processing?

**Answer:** No. Publisher confirms and consumer acknowledgments are two independent flows. The consumer only ACKs once its own completion criteria are met.

**Question 7.** Why might a message rejected via `basicReject(tag, false)` sometimes not appear in the DLQ?

**Answer:** The queue may lack a DLX configuration, the DLX may not exist, the binding/routing key may mismatch, or there may be broker permission/policy issues. `requeue=false` does not create a DLQ by itself.

**Question 8.** Should you save `deliveryTag` so another worker can ACK it the next day?

**Answer:** No. A tag is valid only on the current delivery's channel. For long-term tracking, persist `eventId`/business state and use the new delivery tag if the message is redelivered.

## 16. Key takeaways

- **`basicAck(tag, multiple)`** confirms deliveries; with `multiple=true`, it ACKs every unacked delivery with tag ≤ the given tag **on the same channel**.
- **`basicNack(tag, multiple, requeue)`** rejects one or more deliveries. **`basicReject(tag, requeue)`** rejects strictly one delivery. `requeue=false` can dead-letter when a valid DLX exists; `requeue=true` can redeliver.
- **`deliveryTag` belongs to the delivery's channel, not the business message identity.** ACK the right tag, on the right channel, exactly once; for parallel work, prefer `multiple=false`.
- **Spring `AUTO` differs from `NONE`; `MANUAL` requires the application to manage ACK/NACK.** Avoid ACKing before commit, double ACKing, and leaving Unacked deliveries stranded.
- **Reliable delivery requires more than these three commands:** proper exchange/queue/binding topology, publisher confirms/returns, bounded retries, DLQ, idempotency, transaction/outbox patterns, and monitoring Ready/Unacked alongside business state.
