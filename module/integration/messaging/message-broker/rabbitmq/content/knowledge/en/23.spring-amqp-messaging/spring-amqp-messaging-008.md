# AcknowledgeMode NONE, AUTO, MANUAL, and What Each Mode Means

## Lesson Objectives

After this lesson, you can:

1. Explain what **consumer acknowledgement** is and why the broker needs to know when a delivery has been processed.
2. Distinguish `AcknowledgeMode.NONE`, `AUTO`, and `MANUAL` in a **Spring AMQP listener container**, especially avoiding confusing Spring's `AUTO` with RabbitMQ Java Client's `autoAck=true`.
3. Use `application.yml` and `@RabbitListener(ackMode = "...")` to select an ACK mode per consumer.
4. Properly handle success, exceptions, requeue, and dead-lettering via `basicAck`, `basicNack`, `basicReject`, or container-managed handling.
5. Design safe consumers with prefetch, retries, idempotency, and monitoring of `messages_unacknowledged`.

In the **Messaging with Spring AMQP** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, we build asynchronous messaging with RabbitMQ: producers send messages through exchanges, routing keys, and bindings; queues hold messages for Java/Spring consumers. Once a queue delivers a message, an important question arises: **when is RabbitMQ allowed to consider that message processed?**

`AcknowledgeMode` is the **Spring AMQP consumer-side setting** answering that question. It does not replace publisher confirms, topology, retries, or dead-letter queues.

## 1. ACK and the Lifecycle of a Message

In a standard AMQP 0-9-1 queue, the broker pushes deliveries to a consumer. When the consumer uses **protocol-level manual acknowledgement**, the message temporarily enters the `unacknowledged` state. RabbitMQ waits for one of these signals:

- `basic.ack`: the consumer confirms processing completed; the delivery finishes and the message can be removed from the queue.
- `basic.reject` or `basic.nack` with `requeue=false`: rejects without returning the message to the same queue; if a dead-letter exchange (DLX) is configured, the broker can route the message there.
- `basic.reject` or `basic.nack` with `requeue=true`: asks to put the message back into the queue for redelivery.
- Channel/connection closed **before ACK**: unacknowledged deliveries are normally returned to the queue by the broker, provided the queue and messages still exist.

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"Exchange"}
    E --> Q[("Queue<br/>ready")]
    Q -->|delivery| U["Consumer<br/>unacknowledged"]
    U -->|basic.ack| OK["Processing complete"]
    U -->|basic.nack/reject<br/>requeue=true| Q
    U -->|basic.nack/reject<br/>requeue=false| DLX{"Dead-letter exchange<br/>if configured"}
    DLX --> DQ[("DLQ")]
    U -->|channel/connection lost| Q
~~~

**Important exception:** if a consumer registers with AMQP's `autoAck=true`, RabbitMQ **considers the delivery acknowledged the moment it is sent to the consumer**, without waiting for the callback to finish. There is no unacknowledged window to re-queue from if processing fails.

In Spring AMQP, the three modes apply to `SimpleMessageListenerContainer` or `DirectMessageListenerContainer`. `RabbitTemplate` for publishing **does not have an `AcknowledgeMode`**; publisher confirms are a separate mechanism.

## 2. Comparing NONE, AUTO, and MANUAL

| Criterion | `NONE` | `AUTO` | `MANUAL` |
| --- | --- | --- | --- |
| Who is responsible for ACK? | Broker treats message as ACKed on delivery | Spring listener container | Listener code |
| AMQP consumer `autoAck` | `true` | `false` | `false` |
| Sends `basic.ack` after success? | No | Container sends it, potentially batched depending on config | Listener must call it |
| When listener throws an exception | Broker already considers message handled; not requeued via consumer NACK | Container applies exception/requeue/DLX policy | Listener must actively ACK/NACK; certain pre-listener errors remain framework-handled |
| Effect of `prefetch` | Standard unacked window does not apply | Caps unacked deliveries | Caps unacked deliveries |
| Application complexity | Lowest | Low, fits most scenarios | Highest, explicit control over every delivery |
| Best suited for | Expendable data, non-critical telemetry | Work queues/business events handled synchronously using Spring error handlers | Workflows needing ACK after a business commit, or special async processing |

### Naming Trap: Spring's `AUTO` Is Not RabbitMQ's Auto-Ack

This is the single most common source of confusion:

~~~text
Spring AcknowledgeMode.NONE   → AMQP basic.consume(autoAck=true)
Spring AcknowledgeMode.AUTO   → AMQP basic.consume(autoAck=false)
                                 container calls ACK after listener succeeds
Spring AcknowledgeMode.MANUAL → AMQP basic.consume(autoAck=false)
                                 application calls ACK/NACK explicitly
~~~

`AUTO` means **container-managed acknowledgement**: "auto" means **Spring sends the ACK automatically** once processing finishes. `NONE` is what corresponds to "automatic acknowledgements" in RabbitMQ terminology. The default mode for standard Spring listener containers is **`AUTO`**.

## 3. NONE Mode: Broker Does Not Wait for Processing Success

When `AcknowledgeMode.NONE` is chosen, the listener container registers the consumer with `autoAck=true`. RabbitMQ considers the message acknowledged as soon as the delivery is placed on the wire; the application must not and cannot call `basicAck` for that delivery.

~~~mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant L as Spring @RabbitListener (NONE)
    Q->>L: basic.deliver (autoAck=true)
    Note over Q: No longer waiting for consumer ACK
    L->>L: Process data
    alt processing succeeds
        L-->>L: Business outcome
    else exception or process dies
        L-->>L: Message may be lost; no automatic redelivery on processing failure
    end
~~~

The advantage is protocol simplicity with no unacked window to track. However, if the JVM crashes after the broker sends the delivery but before the application writes to the database, the message can be **lost** from a business standpoint.

**Do not choose `NONE`** for payments, orders, or mandatory tasks. It can fit certain notifications/metrics where losing individual items is acceptable. In this mode, `basicQos/prefetch` does not throttle an **unacked** window like the other two modes; manage ingestion rate and memory through other controls.

Additionally, `NONE` is incompatible with `channelTransacted=true`. The broker cannot use ACKs inside an AMQP transaction when the consumer is declared auto-ack.

## 4. AUTO Mode: Spring Container ACKs When Listener Succeeds

In `AcknowledgeMode.AUTO`, the broker waits for an ACK, yet **business code does not have to call `Channel.basicAck`**:

~~~java
@RabbitListener(queues = "orders.projection.q")
public void onOrderCreated(String orderId) {
    updateProjection(orderId);
    // Returns normally: listener container ACKs automatically.
}
~~~

The container acknowledges the message only when processing is considered successful; if the listener throws an exception, the container uses `defaultRequeueRejected`, the exception type, and `ErrorHandler` to decide reject/requeue. This is a good default for applications processing one message per synchronous method call.

~~~mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Spring Container (AUTO)
    participant B as Business Service
    Q->>C: Delivery (autoAck=false)
    C->>B: @RabbitListener(...)
    alt business succeeds
        B-->>C: Normal return
        C->>Q: basic.ack
    else business fails
        B--xC: Exception
        C->>Q: basic.reject/nack (requeue per policy)
    end
~~~

### 4.1. How Do Exceptions Affect ACKs?

| Situation | Typical Outcome in AUTO |
| --- | --- |
| Listener returns normally | Container ACKs upon completion (or groups ACKs per batching config). |
| Listener throws exception, `defaultRequeueRejected=true` | Message is normally rejected and **requeued**. |
| Listener throws exception, `defaultRequeueRejected=false` | Message is rejected **without requeue**; if queue has a DLX, it can enter the DLQ. |
| Listener throws `AmqpRejectAndDontRequeueException` | Forces no requeue, regardless of default setting. |
| Listener throws `ImmediateRequeueAmqpException` | Forces requeue, regardless of default policy. |
| Severe conversion/argument-binding exception before entering listener | Default `ConditionalRejectingErrorHandler` can treat it as fatal and reject without requeue to prevent infinite loops. |
| Listener catches exception, only logs it, and returns | Container sees a successful return and **ACKs**, even though business work failed. |

**Consequence:** never write code like this for work that must succeed:

~~~java
@RabbitListener(queues = "orders.projection.q")
void wrong(String body) {
    try {
        saveToDatabase(body);
    } catch (Exception ex) {
        log.error("DB error", ex);
        // WRONG: swallowing exception and returning -> container treats as success and ACKs.
    }
}
~~~

Let exceptions propagate to the container or explicitly represent failure in your workflow. When retries are needed, use a bounded retry interceptor with backoff and a DLQ/parking setup once retries run out; never let failing messages cycle back into the queue endlessly with `defaultRequeueRejected=true`.

### 4.2. AUTO and Asynchronous Work

If a listener launches a `CompletableFuture`/worker thread and **returns immediately**, Spring can ACK before the actual work completes if the listener is implemented as a regular synchronous method. That breaks guarantees when DB writes or downstream calls define success.

Spring AMQP supports recognized async return types that defer ACKs until task completion (version-dependent); ensure container settings match, or use `MANUAL` and ACK only when the task finishes. Never spawn a raw `Thread` and assume AUTO will wait for it.

## 5. MANUAL Mode: Listener Decides ACK/NACK

`AcknowledgeMode.MANUAL` instructs the container **not to auto-ACK after the method returns**. The listener receives `Channel` and the `deliveryTag` to settle the delivery explicitly:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;

@RabbitListener(queues = "orders.payment.q", ackMode = "MANUAL")
public void onPayment(
        String payload,
        Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {

    processPayment(payload);
    channel.basicAck(tag, false); // ACK only after successful processing
}
~~~

`deliveryTag` is a **per-channel** identifier. `false` is the `multiple` flag: ACK only the delivery with this exact tag. Passing `multiple=true` acknowledges all **pending unacked** deliveries with tags less than or equal to this tag on the same channel; avoid it when deliveries execute concurrently, as it can prematurely ACK incomplete messages.

### 5.1. Three Essential Commands

~~~java
// Complete a single delivery:
channel.basicAck(tag, false);

// Reject, DO NOT return to the same queue.
// If queue has a matching DLX, broker dead-letters the message.
channel.basicReject(tag, false);

// Reject and ask to return to the queue for redelivery.
channel.basicNack(tag, false, true);

// NACK without requeue: typically used for unprocessable errors.
channel.basicNack(tag, false, false);
~~~

| Command | Key Argument | Meaning |
| --- | --- | --- |
| `basicAck(tag, false)` | `multiple=false` | Finished processing this delivery. |
| `basicReject(tag, true)` | `requeue=true` | Reject one delivery and put it back on the queue. |
| `basicReject(tag, false)` | `requeue=false` | Reject one delivery; may route to DLX. |
| `basicNack(tag, false, true)` | `multiple=false`, `requeue=true` | Reject and allow redelivery of one delivery. |
| `basicNack(tag, false, false)` | `multiple=false`, `requeue=false` | Reject without returning to queue. |
| `basicNack(tag, true, false)` | `multiple=true` | Reject **multiple** pending deliveries on the same channel up to this tag. |

**Important:** `basicAck` is not a DB transaction commit. If the database commits and the network fails before the broker receives the ACK, the message can be redelivered over a new connection. Idempotency by `eventId` or business key is needed in both AUTO and MANUAL.

### 5.2. What If You Forget to ACK in MANUAL?

When the listener runs successfully but **sends neither ACK nor NACK**, RabbitMQ keeps the delivery in `unacknowledged`. Once total unacked hits the consumer's `prefetch` limit, the broker stops pushing new messages to that consumer. When the channel/connection closes, unacked messages are normally requeued and may be redelivered.

However, **do not assume every exception in MANUAL always leaves messages unacked**. Errors occurring **before the method is invoked** (such as severe message conversion failures) can still be rejected without requeue by Spring's `ConditionalRejectingErrorHandler` even in MANUAL mode. This is partly governed by the error handler's `rejectManual` setting. Observe actual error behavior rather than assuming MANUAL disables all Spring error handling.

### 5.3. Never ACK the Same Tag Twice

ACKing/NACKing a non-existent or already-settled delivery tag usually causes the broker to close the channel with `PRECONDITION_FAILED - unknown delivery tag`. Common causes include:

- Calling `basicAck` and then calling `basicNack` for the same tag in a `finally` block.
- Two threads ACKing the same delivery.
- Holding a tag from an old channel and ACKing on a new channel after reconnect.
- Calling `multiple=true` without certainty that all prior deliveries completed.

Do not share `Channel` across threads to emit frames arbitrarily. For async processing, use Spring-supported async listener return types or carefully synchronize on the right channel and manage delivery lifecycles tightly.

## 6. Spring Boot Example: Three ACK Modes on Three Separate Queues

To compare all three modes in one app, we create **three independent queues**. Separate queues prevent consumers with different modes from competing on the same queue and obscuring behavior.

The example uses **Spring Boot 3.x / Spring AMQP 3.x**, Java 17+, and RabbitMQ AMQP 0-9-1 at `localhost:5672`. Dependency needed:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

### 6.1. `application.yml` Configuration

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 1
        default-requeue-rejected: false
~~~

The app sets `AUTO` as default, while individual `@RabbitListener`s below **override** it with `ackMode="NONE"` or `ackMode="MANUAL"`. Setting `default-requeue-rejected=false` keeps the lab free of infinite requeue loops: failures in AUTO are rejected and go to the DLQ if topology is configured correctly.

In production, use dedicated accounts and secrets; `guest/guest` is typically restricted to loopback and should only be used for labs.

### 6.2. Declaring Topology

Create `AckTopology.java` in package `com.example.acklab`:

~~~java
package com.example.acklab;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class AckTopology {

    static final String EXCHANGE = "ack.lab.exchange";
    static final String DLX = "ack.lab.dlx";
    static final String NONE_QUEUE = "ack.lab.none.q";
    static final String AUTO_QUEUE = "ack.lab.auto.q";
    static final String MANUAL_QUEUE = "ack.lab.manual.q";
    static final String AUTO_DLQ = "ack.lab.auto.dlq";
    static final String MANUAL_DLQ = "ack.lab.manual.dlq";

    @Bean
    Declarables ackTopology() {
        DirectExchange exchange = new DirectExchange(EXCHANGE, true, false);
        DirectExchange deadLetter = new DirectExchange(DLX, true, false);

        Queue none = QueueBuilder.durable(NONE_QUEUE).build();
        Queue auto = QueueBuilder.durable(AUTO_QUEUE)
            .deadLetterExchange(DLX)
            .deadLetterRoutingKey("auto.failed")
            .build();
        Queue manual = QueueBuilder.durable(MANUAL_QUEUE)
            .deadLetterExchange(DLX)
            .deadLetterRoutingKey("manual.failed")
            .build();
        Queue autoDlq = QueueBuilder.durable(AUTO_DLQ).build();
        Queue manualDlq = QueueBuilder.durable(MANUAL_DLQ).build();

        return new Declarables(
            exchange, deadLetter,
            none, auto, manual, autoDlq, manualDlq,
            BindingBuilder.bind(none).to(exchange).with("none"),
            BindingBuilder.bind(auto).to(exchange).with("auto"),
            BindingBuilder.bind(manual).to(exchange).with("manual"),
            BindingBuilder.bind(autoDlq).to(deadLetter).with("auto.failed"),
            BindingBuilder.bind(manualDlq).to(deadLetter).with("manual.failed")
        );
    }
}
~~~

These queues are durable classic queues per standard vhost defaults. Quorum queues can be used in real apps needing replication/delivery-limit; changing the type of an **existing** queue requires proper migration. Note that declaring DLX arguments directly on queues is handy for labs, whereas production often manages them via **RabbitMQ policies** so they can change without redeclaring queues with conflicting arguments.

### 6.3. Listeners Demonstrating All Three Modes

Create `AckConsumers.java`:

~~~java
package com.example.acklab;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class AckConsumers {

    // NONE corresponds to broker autoAck=true.
    @RabbitListener(queues = AckTopology.NONE_QUEUE, ackMode = "NONE")
    public void consumeNone(String body) {
        System.out.println("[NONE] Received: " + body);
        if (body.endsWith(":fail")) {
            throw new IllegalStateException("NONE demo failure");
        }
        // Do not call basicAck; broker already treated delivery as acknowledged.
    }

    // AUTO: Spring container decides ACK/NACK.
    @RabbitListener(queues = AckTopology.AUTO_QUEUE, ackMode = "AUTO")
    public void consumeAuto(String body) {
        System.out.println("[AUTO] Received: " + body);
        if (body.endsWith(":fail")) {
            // default-requeue-rejected=false -> reject without requeue,
            // RabbitMQ routes to ack.lab.auto.dlq if DLX works.
            throw new IllegalArgumentException("AUTO demo failure");
        }
        // Returns cleanly -> container ACKs.
    }

    // MANUAL: application classifies outcome and decides explicitly.
    @RabbitListener(queues = AckTopology.MANUAL_QUEUE, ackMode = "MANUAL")
    public void consumeManual(
            String body,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {

        System.out.println("[MANUAL] Received: " + body);

        if (body.endsWith(":reject")) {
            // Unprocessable error: no requeue, send to DLQ if configured.
            channel.basicReject(deliveryTag, false);
            return;
        }

        // In this lab, avoid sending :retry to prevent rapid looping.
        if (body.endsWith(":retry")) {
            // Illustrates requesting redelivery: production must bound
            // retries via retry/delay/parking mechanisms.
            channel.basicNack(deliveryTag, false, true);
            return;
        }

        // Replace with real business logic: validate, write DB, call service...
        System.out.println("[MANUAL] Processed: " + body);
        channel.basicAck(deliveryTag, false);
    }
}
~~~

The MANUAL example avoids catching `IOException` from `basicAck` and then calling `basicNack` on the same delivery: after an ACK send failure, frame/connection state is uncertain, and NACKing the old tag can fail the channel. Real logic must decide ACK/NACK from the **business outcome** before emitting the settlement frame.

### 6.4. Application and Sample Message Publisher

Create `AckDemoApplication.java`:

~~~java
package com.example.acklab;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class AckDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(AckDemoApplication.class, args);
    }

    @Bean
    CommandLineRunner sampleMessages(RabbitTemplate template) {
        return args -> {
            template.convertAndSend(AckTopology.EXCHANGE, "none", "none:ok");
            template.convertAndSend(AckTopology.EXCHANGE, "none", "none:fail");

            template.convertAndSend(AckTopology.EXCHANGE, "auto", "auto:ok");
            template.convertAndSend(AckTopology.EXCHANGE, "auto", "auto:fail");

            template.convertAndSend(AckTopology.EXCHANGE, "manual", "manual:ok");
            template.convertAndSend(
                AckTopology.EXCHANGE, "manual", "manual:reject"
            );
        };
    }
}
~~~

Each time the app starts, `CommandLineRunner` **publishes six new messages**. When repeating the lab, use a test vhost or deliberately purge lab data before comparing counts. The sample publisher is minimal and omits publisher confirms/mandatory returns; add them in real systems to verify broker receipt and routing.

### 6.5. Expected Outcomes

Running the application in a clean lab vhost:

| Message | ACK Mode | Typical Result |
| --- | --- | --- |
| `none:ok` | NONE | Handler runs; broker does not wait for ACK. |
| `none:fail` | NONE | Handler throws; broker already considered message ACKed, so it does not enter DLQ from this error. |
| `auto:ok` | AUTO | Handler returns normally; container ACKs. |
| `auto:fail` | AUTO | Handler throws; with requeue=false, container rejects and message enters `ack.lab.auto.dlq`. |
| `manual:ok` | MANUAL | Listener calls `basicAck(tag, false)`. |
| `manual:reject` | MANUAL | Listener calls `basicReject(tag, false)`; message enters `ack.lab.manual.dlq`. |

Depending on startup timing, execution order and log lines may vary. Ready/unacked counts can change quickly; also inspect DLQ depths and stop publishers/consumers when verifying static state.

## 7. Prefetch, Concurrency, and ACK Batching

With AUTO and MANUAL, the broker grants an unacknowledged delivery "window." Example:

~~~text
prefetch = 3

Broker -> Consumer: message A (unacked=1)
Broker -> Consumer: message B (unacked=2)
Broker -> Consumer: message C (unacked=3)
Broker: pauses new deliveries to this consumer

Consumer -> Broker: basicAck(A)
Broker -> Consumer: message D (one slot freed)
~~~

If using `MANUAL` and forgetting to ACK, `messages_unacknowledged` can climb to `prefetch` and consumer throughput drops to 0. With `AUTO`, the container ACKs upon processing completion and may **group multiple ACKs** via `batchSize` or `messagesPerAck` (depending on container type), rather than sending a frame immediately after every method return.

| Parameter | Effect |
| --- | --- |
| `spring.rabbitmq.listener.simple.prefetch` | Unacked deliveries per consumer; tune for payload size and processing speed. |
| `spring.rabbitmq.listener.simple.concurrency` | Parallel consumers; can raise throughput while affecting processing order. |
| `batchSize` (Simple container) | Can batch ACKs/transactions by message count or combine with batching modes. |
| `messagesPerAck` (Direct container) | Can ACK multiple messages after reaching count or hitting `ackTimeout`. |
| `basicAck(tag, true)` | ACKs multiple deliveries on the **same channel** up to tag; safe only if all prior deliveries in range finished. |

**Do not treat prefetch as a retry system.** Prefetch bounds unacked in-flight deliveries, not reprocessing attempts. Retries require backoff, attempt caps, DLX/quorum delivery limits, and idempotency.

When strict ordering is critical, consider `concurrency=1`, low prefetch, and how redeliveries affect observed order. With multiple consumers, completion order need not match publish order.

## 8. Choosing a Mode by Business Use Case

### Case A: Order Events Updating a Database

Choose `AUTO` when the listener executes synchronously, throws clearly on failure, and has bounded retries/DLQ and idempotency. You avoid passing `Channel` into business code. Ensure DB transactions commit **before the listener returns**; if an async background thread continues after return, AUTO can ACK prematurely.

### Case B: Processing with Multiple Outcomes Needing Explicit ACK

Choose `MANUAL` when you must distinguish outcomes explicitly:

- Success → `basicAck(tag, false)`.
- Invalid payload unfixable by retry → `basicReject(tag, false)`.
- Transient outage → route into **bounded retry with backoff**, not immediate infinite `requeue=true`.

With MANUAL, structure control paths so **every delivery ends with exactly one final settlement**. Never swallow exceptions or leave a branch without an ACK/NACK.

### Case C: Expendable Telemetry

`NONE` reduces ACK overhead when losing occasional messages is acceptable. Yet if telemetry must still be complete for auditing or SLA reporting, NONE is unsuitable. Do not pick it solely for speed without measuring cost and risk.

## 9. Errors, Redelivery, and Idempotency

### 9.1. Infinite Requeue Loops

If `AUTO` uses `defaultRequeueRejected=true` (the container default) and the listener always throws, a message can redeliver non-stop. Similarly, `MANUAL` calling `basicNack(tag, false, true)` on every error creates a tight loop spiking CPU, logs, and broker load.

Safer design:

1. Separate **transient** errors (dependency timeouts, DB locks) from **permanent** errors (invalid schema, validation failure).
2. Use bounded retries with exponential backoff and jitter, or proper delay queues/policies.
3. On exhaustion, route to a DLQ/parking queue with metadata for investigation.
4. Ensure consumers are **idempotent** on redelivery, e.g., recording `eventId` in a processed table with a unique constraint.

### 9.2. Connection Loss After Writing to the Database

~~~mermaid
sequenceDiagram
    participant Broker as RabbitMQ
    participant L as Spring Consumer (AUTO or MANUAL)
    participant DB as Database
    Broker->>L: OrderPaid(eventId=evt-88)
    L->>DB: Commit payment successfully
    DB-->>L: COMMIT OK
    Note over L,Broker: TCP drops before ACK reaches broker
    Broker->>Broker: Requeue unacked delivery
    Broker->>L: Redelivery eventId=evt-88
    L->>DB: Check if eventId already processed
    DB-->>L: Exists → skip duplicate write
    L->>Broker: ACK after verifying state
~~~

RabbitMQ ACK and database commit occur on **two separate systems**. In either AUTO or MANUAL, if the DB commits and the ACK is lost, the broker can redeliver. Idempotency is what prevents unintended duplicate business effects; an ACK mode alone **cannot deliver end-to-end exactly-once**.

### 9.3. When Is MANUAL Not Better?

MANUAL offers fine-grained control, along with more failure surfaces: missing ACKs, double ACKs, wrong-channel ACKs, NACK loops, and unacked leaks. If your only goal is "ACK after synchronous method completion," AUTO already provides that. Step up to MANUAL only when logic genuinely needs explicit settlement control inside the listener.

### 9.4. Publisher Confirms Are Not Consumer ACKs

Two signals often share the name `basic.ack` but operate at different scopes:

| Mechanism | Who Emits It? | Meaning |
| --- | --- | --- |
| Publisher confirms | RabbitMQ → publisher | Broker confirms the publish per target queue semantics. |
| Consumer acknowledgements | Consumer → RabbitMQ | Consumer completes handling of a delivery. |

A publisher ACK does not guarantee the consumer wrote to the database. A consumer ACK does not replace checking publisher confirms/mandatory returns. All reliability stages must work together.

## 10. Observability and Troubleshooting

### 10.1. Checking on the Broker

In the RabbitMQ Management UI, inspect `Ready`, `Unacked`, `Consumers`, and message rates per queue. Or use the CLI in a lab vhost:

~~~bash
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
~~~

Interpreting common observations:

| Observation | Possible Cause | Resolution |
| --- | --- | --- |
| `messages_unacknowledged` hits exact prefetch and processed count stalls | MANUAL missing ACK/NACK or blocked handler | Audit all return/exception paths, DB timeouts, thread dumps. |
| NONE queue shows zero unacked while handler logs errors | Broker treated message as ACKed on dispatch | Switch to AUTO or MANUAL if data must be processed reliably. |
| AUTO loops on same message and CPU climbs | `defaultRequeueRejected=true`, listener keeps throwing | Cap retries, route to DLQ, classify errors. |
| Failing message never reaches DLQ | Missing DLX/binding or rejected with `requeue=true` | Verify queue arguments, routing keys, and `requeue` flag. |
| MANUAL reports `unknown delivery tag` | Duplicate ACK/NACK, wrong tag/channel, or ACK after reconnect | Settle once on the exact delivery channel. |
| AUTO listener logs "success" but DB lacks row | Exception caught and swallowed, or async work runs past return | Ensure transactions finish before return and propagate errors. |
| Duplicate messages after broker reconnect | Lost ACK, unacked deliveries redelivered | Idempotent handler by `eventId`; do not rely on `redelivered` alone. |
| Startup fails with NONE + transaction | `NONE` is incompatible with `channelTransacted=true` | Change ACK mode or transaction configuration as needed. |

### 10.2. Metrics to Monitor

- `messages_ready`, `messages_unacknowledged`, consumer count, ACK and reject/nack throughput.
- Listener exception rate by error class and retry/redelivery counts.
- DLQ message count, oldest message age, p95/p99 processing duration.
- Connection/channel shutdown counts, current prefetch/concurrency.
- Business event ID/correlation ID to distinguish **duplicate deliveries** from **duplicate business effects**.

Never log sensitive message bodies in production merely to trace ACKs; log event IDs, routing keys, queue names, and error codes instead.

## 11. Hands-On Practice

1. Run the three-queue app from Section 6 against a lab RabbitMQ and inspect console output for the six sample messages.
2. Check `ack.lab.auto.dlq` and `ack.lab.manual.dlq`: each should contain one rejected message. `none:fail` is not moved to a DLQ solely from the listener throwing in NONE mode.
3. Flip `default-requeue-rejected` from `false` to `true` **only in a test vhost**, and send `auto:fail`. Observe continuous redelivery; once confirmed, stop the lab and revert the setting.
4. Temporarily remove `channel.basicAck(deliveryTag, false)` in a dedicated test branch of the MANUAL handler and send more than `prefetch=10` `manual:ok` messages. Watch `messages_unacknowledged` climb to the cap and stop receiving more; revert immediately afterward.
5. Modify the AUTO handler to catch and swallow exceptions in the test environment to prove **returning normally causes an ACK**, even when simulated business logic fails.
6. Test `basicNack(tag, false, false)` and `basicReject(tag, false)` on a queue with a DLX. Check DLQ message counts while avoiding infinite requeue loops.
7. Simulate a crash after DB commit and before ACK via an integration test, adding an `eventId` key for idempotency. Verify redelivery behavior and final state.

**Completion criteria:** accurately explain how `NONE`, `AUTO`, and `MANUAL` differ in settlement timing; use `basicAck/basicNack/basicReject` properly; explain `defaultRequeueRejected` effects and duplicate or message-loss scenarios.

## 12. References

- [Spring AMQP – Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `AcknowledgeMode.NONE/AUTO/MANUAL`, `prefetch`, `defaultRequeueRejected`, and batching.
- [Spring AMQP – Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@RabbitListener(ackMode="MANUAL")` and delivery tags.
- [Spring AMQP – Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): requeue, `AmqpRejectAndDontRequeueException`, `ImmediateRequeueAmqpException`, and retries.
- [Spring AMQP – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, fatal conversion errors, and `rejectManual`.
- [Spring AMQP – Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): combining async execution with ACKs.
- [Spring Boot – Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.listener.simple.*` settings.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.nack`, `basic.reject`, requeue, prefetch, and publisher vs. consumer confirms.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter conditions and DLQ routing.

> **Takeaway:** In Spring AMQP, **NONE = broker auto-ack**, **AUTO = Spring ACKs when listener succeeds**, **MANUAL = listener code ACKs/NACKs explicitly**. Timely ACKs reduce message loss, while bounded retries, DLQs, and idempotency keep systems safe when failures occur.
