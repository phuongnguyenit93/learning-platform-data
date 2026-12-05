# Spring's AcknowledgeMode.NONE, AUTO, and MANUAL

## 1. Why must a consumer acknowledge messages?

In **SPRING_AMQP**, `RabbitTemplate` publishes messages to an exchange, RabbitMQ routes them into a queue via a binding, and `@RabbitListener` receives the data for asynchronous processing. After the broker **delivers a message to a consumer**, the crucial question is: **when is RabbitMQ allowed to consider that message finished and remove it from the pending acknowledgement state?**

RabbitMQ provides **consumer acknowledgement** so a consumer can confirm or reject a delivery. Spring AMQP encapsulates this mechanism into an enum:

```java
org.springframework.amqp.core.AcknowledgeMode
```

The enum has three values:

- **`NONE`**: no acknowledgement is sent from the consumer; the broker is instructed to treat the message as received as soon as it is delivered (RabbitMQ calls this **automatic acknowledgement / auto-ack**).
- **`AUTO`**: the **Spring listener container** automatically sends ACK when the listener completes normally, and handles failures via NACK/reject according to the error policy. This is the common default mode.
- **`MANUAL`**: **consumer code** is responsible for calling `Channel.basicAck(...)`, `basicNack(...)`, or `basicReject(...)` for the appropriate delivery.

This lesson belongs to the **Consumer Acknowledgments** chapter. After studying it, you will be able to:

1. Clearly distinguish **Spring AUTO** from **RabbitMQ auto-ack**.
2. Predict the number of `Ready` and `Unacked` messages in each mode.
3. Configure the ack mode using `application.yml`, a listener container factory, or `@RabbitListener(ackMode = "...")`.
4. Design success, transient error, and permanent error paths for a listener.
5. Practice manual ACK/NACK/reject with the right `deliveryTag` and `Channel`.
6. Coordinate acknowledgements with prefetch, concurrency, retry, dead-lettering, transactions, idempotency, and observability.

> **Design principle:** ACK should only reflect the success boundary defined by the system. **ACK does not make processing exactly-once**, and it cannot replace duplicate handling or failure handling between the database and RabbitMQ.

## 2. Lifecycle diagram of a delivery

RabbitMQ manages messages in a queue and pushes them to registered consumers. In a mode that **requires acknowledgement**, a message that has been delivered but not yet ACKed/NACKed remains in the **unacknowledged** state on the broker.

```mermaid
flowchart TD
    P["RabbitTemplate publish"] --> E{"Exchange / binding"}
    E --> Q[("Queue: Ready")]
    Q --> D{"Broker delivers to consumer"}
    D --> N["NONE / broker autoAck=true"]
    D --> U["AUTO or MANUAL / autoAck=false"]
    N --> REMOVE["Broker does not wait for ACK<br/>message is no longer protected by unacked state"]
    U --> W["Delivery is Unacked"]
    W --> A["basicAck"]
    W --> R["basicReject / basicNack"]
    W --> C["Channel/connection closes before ACK"]
    A --> DONE["Broker removes delivery from Unacked state"]
    R --> REQUEUE{"requeue = true?"}
    REQUEUE -->|"Yes"| Q
    REQUEUE -->|"No"| DLX["Dead-letter if validly configured<br/>otherwise may be discarded"]
    C --> Q
```

**Note:** This diagram is a generalized model. When a channel/connection closes while unacknowledged messages remain, the broker returns those deliveries to a deliverable state according to the queue's rules. With quorum queues, a delivery limit or other policies can change the outcome (for example, dead-lettering instead of continuing to redeliver).

### 2.1. What are `Ready` and `Unacked`?

| Queue metric | Meaning |
|---|---|
| **Ready** | Messages ready to be delivered by the broker to a consumer |
| **Unacked** | Messages delivered for which the broker is still waiting for consumer acknowledgement |
| **Total messages** | Total messages in the queue as reported by RabbitMQ; typically includes Ready and Unacked |

In `NONE`, the broker does not keep each delivery in `Unacked` waiting for the application to finish processing. In `AUTO` or `MANUAL`, `Unacked` can increase while a listener is actively processing.

These metrics change very quickly. If a listener finishes in a few milliseconds, you might not see `Unacked` rise in the Management UI even though ACK is working properly.

## 3. Comparing the three modes in one table

| Criterion | `AcknowledgeMode.NONE` | `AcknowledgeMode.AUTO` | `AcknowledgeMode.MANUAL` |
|---|---|---|---|
| Who is responsible for ACK? | **No one sends ACK**; the broker considers the delivery acknowledged upon sending | Spring's **listener container** | **Application code** (or a framework-supported async acknowledgement mechanism) |
| RabbitMQ consumer `autoAck` | `true` | `false` | `false` |
| After the listener method returns normally | No additional ACK | Container sends ACK per configuration | ACK/NACK/reject must be performed by code or an appropriate async mechanism |
| When the method throws an exception | Cannot recover merely by NACKing an already auto-acked delivery | Container handles the exception and decides reject/requeue per policy | Application must ensure a clear ACK/NACK/reject handling path |
| Do in-flight messages appear as `Unacked`? | Typically **no** | **May appear** | **May appear** |
| Can the broker redeliver after a consumer crash before ACK? | Does not rely on consumer acknowledgement | Yes, if the delivery has not been ACKed | Yes, if the delivery has not been ACKed |
| Per-message requeue control from application | No | Primarily via exceptions/container policy | Directly via `basicNack` / `basicReject` |
| Typical risk | Message loss when the consumer fails after broker delivery | Infinite requeue if error handling is poorly designed | Forgetting to ACK, ACKing on the wrong channel, double ACKing, filling up `Unacked` |
| Level of control | Low | Balanced, usually sufficient | High, but requires discipline |
| Suitable use cases | Ignorable telemetry, non-critical data | Most standard business applications | Conditional acknowledgement, custom protocols, or fine-grained control |

**Terminology warning:** Spring's `AcknowledgeMode.AUTO` is **not** RabbitMQ's `autoAck=true`. The names look similar, yet their meanings are opposite on the key point: Spring AUTO **waits for the listener to finish** before sending ACK; RabbitMQ automatic acknowledgement **does not wait** for the listener's result.

## 4. `AcknowledgeMode.NONE` — the broker assumes receipt immediately

### 4.1. Mechanism

In `NONE` mode, Spring registers the consumer with RabbitMQ using `autoAck=true`. The broker does not require the consumer to send `basic.ack` after each delivery. From the broker's perspective, delivering the message means the message **is no longer retained to wait for a consumer acknowledgement**.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant L as @RabbitListener

    B->>L: Deliver message (autoAck=true)
    Note over B,L: Broker does not wait for ACK from listener
    L->>L: Execute business logic
    alt Success
        L-->>L: Complete
    else Consumer error/crash
        L--xL: Failure
        Note over B,L: No unacked delivery to recover automatically via NACK
    end
```

For example, a message used to update a real-time chart might be acceptable to lose if a consumer process shuts down abruptly. `NONE` mode can fit data that **has a reproducible source** or where **losing a few samples does not affect business correctness**.

### 4.2. What happens if the listener throws an exception?

`NONE` does not hold a pending unacknowledged delivery. If the handler throws an exception after the broker has delivered the message, the container **cannot turn an already auto-acked delivery into an unacked delivery to ask the broker to redeliver it automatically**. If you want to retry in the application, you must design your own mechanism; you cannot rely on `basicNack(tag, ..., true)` for an auto-acked message.

Example of an observation-only listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class EphemeralMetricsListener {

    @RabbitListener(
            queues = "demo.acks.metrics",
            ackMode = "NONE")
    public void consumeMetric(String text) {
        System.out.println("Metric: " + text);
    }
}
```

This code **assumes** the `demo.acks.metrics` queue already exists or is declared by a `Queue` bean. `ackMode` on the annotation requests NONE mode for that listener endpoint.

### 4.3. Limitations to remember

- `NONE` is unsuitable for payment flows, inventory updates, order processing, or any data that must not be lost.
- Spring AMQP does not allow combining `AcknowledgeMode.NONE` with `channelTransacted=true` in a listener container.
- **Prefetch based on unacknowledged deliveries** does not bound in-flight messages as desired for auto-ack; Spring AMQP documentation notes that `prefetchCount` is ignored in `NONE` mode.
- The broker's delivery rate can exceed the consumer's processing capacity; you must consider memory limits, backpressure, and concurrency at other layers.

## 5. `AcknowledgeMode.AUTO` — the container acknowledges after the listener

### 5.1. Default mode

`AUTO` is the common default mode of Spring AMQP listener containers. In this mode, the consumer is registered with `autoAck=false` on RabbitMQ, yet **application code does not need to call `Channel.basicAck(...)` itself**.

Typical flow:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Spring listener container
    participant H as @RabbitListener

    B->>C: Deliver message, consumer ack required
    Note over B,C: Message is in Unacked state
    C->>H: Invoke handler(payload)
    alt Handler returns normally
        H-->>C: Complete
        C->>B: basic.ack (per container configuration)
    else Handler throws exception
        H--xC: Exception
        C->>B: basic.reject/basic.nack per error policy
    end
```

The key point: `AUTO` means **the Spring container manages ACK automatically**, **not ACK before processing**. If the listener runs synchronously and the method throws an exception outward, the container detects the failure and has the opportunity to handle requeue/reject.

### 5.2. Successful listener

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    private final OrderService orderService;

    public OrderCreatedListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(
            queues = "demo.acks.orders",
            ackMode = "AUTO")
    public void onOrder(String orderId) {
        orderService.processOrder(orderId);
        // Do not call basicAck here: the container manages ACK.
    }
}
```

In this example, if `processOrder(...)` returns normally and no other configuration alters the processing lifecycle, the container treats the listener as successful and ACKs according to its policy.

**Do not assume ACK happens at the exact last line of the method:** Some listener containers support **batch acknowledgement** (for example `batchSize` with `SimpleMessageListenerContainer`, or equivalent configuration depending on the container type), so the actual ACK frame may be grouped in batches.

### 5.3. Failing listener and default requeue behavior

```java
@RabbitListener(
        queues = "demo.acks.orders",
        ackMode = "AUTO")
public void onOrder(String orderId) {
    if (orderId.isBlank()) {
        throw new IllegalArgumentException(
                "orderId must not be blank");
    }
    orderService.processOrder(orderId);
}
```

If an exception is thrown **out of** the listener, the container applies its error handling rules. Typically, `defaultRequeueRejected=true` causes many processing errors to be **requeued**, but **do not assume every exception is requeued**:

- Certain message conversion, handler signature, or condition exceptions are classified as **fatal** by the default error handler and may be rejected **without requeue**.
- `AmqpRejectAndDontRequeueException` lets you explicitly signal rejection without requeue.
- `ImmediateRequeueAmqpException` can request immediate requeue in an appropriate context.
- Retry advice, recoverers, transaction managers, and container types can also alter the final behavior.

Example of rejecting without requeue when data is definitely invalid:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "demo.acks.orders", ackMode = "AUTO")
public void handle(String payload) {
    if (!payload.startsWith("ORDER:")) {
        throw new AmqpRejectAndDontRequeueException(
                "Unsupported message format");
    }
    // Normal business processing.
}
```

This snippet only illustrates how to report an error in a listener; do not place it on the same queue with competing listeners when testing unless intentional.

**If the queue has a dead-letter exchange (DLX) configured:** a message rejected/NACKed with `requeue=false` can be routed to the DLX and its target queue. Without a valid DLX/binding, it may be discarded. Dead-lettering is **not** a feature automatically enabled merely by using `AUTO`.

### 5.4. A subtle trap: swallowing exceptions

```java
// Wrong if business errors must be visible to the broker.
@RabbitListener(queues = "demo.acks.orders", ackMode = "AUTO")
public void handleSilently(String payload) {
    try {
        orderService.processOrder(payload);
    } catch (Exception ex) {
        log.error("Processing failed", ex);
        // The method still returns normally!
    }
}
```

With `AUTO`, the container **has no idea an error was swallowed by your code**, because the method finished normally. The message may be **ACKed as if processed successfully**. If you want an error to trigger retry/requeue/reject:

- Rethrow an appropriate exception so the container handles it; or
- Explicitly route the message into a clearly designed recovery workflow before returning normally.

This is one of the common reasons a queue empties out while business data was never updated.

## 6. `AcknowledgeMode.MANUAL` — the application decides per delivery

### 6.1. Three operations of the RabbitMQ Java client

In `MANUAL` mode, application code can use the `com.rabbitmq.client.Channel` received alongside the delivery:

| Operation | Syntax | Meaning |
|---|---|---|
| **ACK** | `channel.basicAck(tag, false)` | Confirm that the corresponding delivery has been processed |
| **NACK, requeue** | `channel.basicNack(tag, false, true)` | Reject the delivery and allow the broker to requeue it for delivery |
| **NACK, no requeue** | `channel.basicNack(tag, false, false)` | Reject; dead-letter if a valid DLX exists, otherwise may be discarded |
| **Reject, no requeue** | `channel.basicReject(tag, false)` | Reject **a single** delivery; no requeue |
| **Reject, requeue** | `channel.basicReject(tag, true)` | Reject **a single** delivery and allow redelivery |

`tag` is the `deliveryTag` from the broker-delivered message. **The delivery tag is scoped to a channel**, not a broker-wide unique ID. You must ACK/NACK/reject on the **exact channel** that received that message.

### 6.2. `multiple=false` vs `multiple=true`

Both `basicAck` and `basicNack` take a `multiple` parameter:

```java
channel.basicAck(tag, false); // Only the delivery with this tag.
channel.basicAck(tag, true);  // Pending deliveries up to this tag on the channel.
```

When `multiple=true`, RabbitMQ processes **all unacknowledged deliveries with a tag less than or equal to the specified tag** on that channel. For example, if a channel has tags `7`, `8`, `9` awaiting ACK, calling `basicAck(9, true)` can ACK all three.

This is a useful optimization when you **intentionally process in ordered batches**, but dangerous if tasks are dispatched to concurrent workers: ACKing tag `9` before `7` finishes can mistakenly mark `7` as successful.

**Recommendation for one-message-per-handler examples:** use `multiple=false` and only ACK after the work has completed.

### 6.3. Manual ACK after business work

Standalone example:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualOrderListener {

    private final OrderService orderService;

    public ManualOrderListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(
            queues = "demo.acks.manual",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        try {
            orderService.processOrder(orderId);
        } catch (IllegalArgumentException permanentError) {
            // Permanently invalid payload: do not return to the main queue.
            channel.basicReject(tag, false);
            return;
        } catch (RuntimeException processingError) {
            // Illustrates policy of routing to DLX instead of infinite requeue.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK is OUTSIDE the business try block so we do not accidentally
        // NACK the same tag if the ACK call itself throws IOException.
        channel.basicAck(tag, false);
    }
}
```

**Prerequisites:** The queue must exist. The snippet above sets `ackMode="MANUAL"` directly on the annotation; in Spring AMQP versions supporting this attribute, it overrides the mode configured on the listener container factory for that endpoint.

**Why not simply ACK in `finally`?** Because `finally` executes even when business processing fails. ACKing in `finally` can drop an unprocessed message. Instead, define **an explicit branch for each outcome**.

**Why catch business exceptions before ACK?** If `channel.basicAck(...)` throws an error because the channel/connection closed, **you cannot know for sure** whether the broker already recorded the ACK. Automatically calling `basicNack` with the same tag afterward could cause a double-ack/unknown-delivery-tag error. Transport errors must be handled with an appropriate strategy while accepting the possibility of redelivery.

### 6.4. What happens if manual mode forgets to ACK?

```java
@RabbitListener(queues = "demo.acks.manual", ackMode = "MANUAL")
public void forgetToAck(String payload) {
    System.out.println(payload);
    // Neither ACK, NACK, nor reject is sent.
}
```

The container **does not automatically ACK just because the method returned normally**. Deliveries remain `Unacked`; once the prefetch limit is reached, the broker stops dispatching new deliveries to that consumer until existing deliveries are acknowledged or the channel/connection state changes.

When the channel/connection closes, unacknowledged messages can generally be redelivered. If an application leaves many messages hanging, the queue can appear stalled even though the handler logged "received".

### 6.5. MANUAL does not mean immediately requeuing every error

`basicNack(tag, false, true)` asks the broker to requeue. If the message keeps getting delivered to the same consumer and the error persists, you can create a **tight retry loop**, spiking CPU, network, and logs without resolving the issue.

For transient errors (downstream service down), consider:

- In-application retries with a **retry limit and backoff**.
- Dead-lettering to a clearly designed delay/retry mechanism.
- Pausing or throttling the consumer when a dependency is unavailable.
- Using idempotency and a business event ID to tolerate redelivery.

For permanent data errors, rejecting/NACKing with `requeue=false` to a DLX is usually better than infinite requeue.

## 7. Configuring acknowledge mode in Spring Boot

### 7.1. Dependency

With Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Use Spring Boot's BOM or dependency management to select a compatible Spring AMQP version. The Java examples below rely on `@RabbitListener`, `AcknowledgeMode`, and the standard RabbitMQ Java client APIs found in modern Spring AMQP releases.

### 7.2. Global configuration for the Simple listener container

`src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        default-requeue-rejected: false
```

Explanation:

- `spring.rabbitmq.listener.type=simple` selects Spring Boot's **SimpleRabbitListenerContainerFactory**.
- `listener.simple.acknowledge-mode=auto` instructs the Spring container to manage ACKs for listeners by default.
- `prefetch=10` limits how many unacknowledged deliveries can be outstanding per consumer under the corresponding QoS setting; the actual effective value also depends on batch/container settings.
- `concurrency=2` creates two concurrent consumers under the `SimpleMessageListenerContainer` configuration.
- `default-requeue-rejected=false` stops many processing errors from being requeued by default; **it does not mean every error goes to a DLQ** if the queue has no DLX configured.

**Do not copy `default-requeue-rejected=false` into production without verifying retry/DLQ.** While it prevents infinite poison-message loops, it can also lose data if there is no path to store or observe failures.

For the **direct** factory type, use the corresponding configuration branch:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        acknowledge-mode: auto
        prefetch: 10
```

Do not assume `listener.simple.*` and `listener.direct.*` apply simultaneously. Know which listener container type your application selects.

**The `guest/guest` account** is only for local broker labs; real operational environments must use dedicated credentials, secret management, TLS, and proper virtual host configuration.

### 7.3. Overriding per `@RabbitListener`

If most listeners use AUTO but one queue needs MANUAL:

```java
@RabbitListener(queues = "demo.acks.auto", ackMode = "AUTO")
public void handleAuto(String message) {
    // Container ACKs after the method completes.
}

@RabbitListener(queues = "demo.acks.manual", ackMode = "MANUAL")
public void handleManual(
        org.springframework.amqp.core.Message message,
        com.rabbitmq.client.Channel channel) throws java.io.IOException {

    long tag = message.getMessageProperties().getDeliveryTag();
    // Execute business logic ...
    channel.basicAck(tag, false);
}
```

These two methods **illustrate endpoint configuration**; place them inside one or two valid Spring beans, and ensure the queues are declared. `ackMode` on `@RabbitListener` explicitly specifies the mode for a single endpoint; you do not need three separate application contexts for the three modes.

If major parts of a system have different retry, concurrency, or connection policies, defining a **dedicated container factory per queue group** can be cleaner than relying on one global mode.

### 7.4. Configuring via a Java listener container factory

Example:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualListenerFactoryConfig {

    @Bean
    SimpleRabbitListenerContainerFactory manualListenerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer bootConfigurer) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        bootConfigurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

Listener usage:

```java
@RabbitListener(
        queues = "demo.acks.manual",
        containerFactory = "manualListenerFactory")
public void receive(
        org.springframework.amqp.core.Message message,
        com.rabbitmq.client.Channel channel) throws java.io.IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    // After successful processing:
    channel.basicAck(tag, false);
}
```

This is **an alternative** to setting `ackMode="MANUAL"` on the annotation; you do not need to declare both. Use `SimpleRabbitListenerContainerFactoryConfigurer` to inherit appropriate Spring Boot defaults before changing the ack mode/prefetch for the target listener group.

### 7.5. When are transactional channels allowed?

`AcknowledgeMode.NONE` is **incompatible** with `channelTransacted=true`. `AUTO` and `MANUAL` can be used with transactional channels, but when a channel is transactional, **ACKs are also bound to the AMQP transaction commit**; transaction manager and rollback configurations affect the actual timing and outcome.

Do not treat enabling `channelTransacted=true` as guaranteeing an atomic transaction between **RabbitMQ and the database**. When consistency between database writes and event publishing/consumption is required, evaluate transaction boundaries, idempotency, and patterns such as the **transactional outbox**.

## 8. Complete Spring Boot example: AUTO and MANUAL on two queues

This example creates:

- Queue `demo.acks.auto` using `AcknowledgeMode.AUTO`.
- Queue `demo.acks.manual` using `AcknowledgeMode.MANUAL` and a DLX to retain rejected messages.
- DLX `demo.acks.dlx` and queue `demo.acks.dead` to receive messages rejected without requeue.

Do not attach an AUTO consumer and a MANUAL consumer to **the same queue** in a test, as they become competing consumers and obscure observations of ack mode behavior.

### 8.1. Topology

File `DemoQueues.java` in package `com.example.consumeracks`:

```java
package com.example.consumeracks;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DemoQueues {

    public static final String AUTO_QUEUE = "demo.acks.auto";
    public static final String MANUAL_QUEUE = "demo.acks.manual";
    public static final String DLX = "demo.acks.dlx";
    public static final String DEAD_QUEUE = "demo.acks.dead";

    @Bean
    Queue autoQueue() {
        return QueueBuilder.durable(AUTO_QUEUE).build();
    }

    @Bean
    Queue manualQueue() {
        return QueueBuilder.durable(MANUAL_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("rejected")
                .build();
    }

    @Bean
    DirectExchange deadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue demoDeadQueue() {
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    Binding deadLetterBinding(
            @Qualifier("demoDeadQueue") Queue deadQueue,
            @Qualifier("deadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(deadQueue)
                .to(exchange).with("rejected");
    }
}
```

These beans can be declared by Spring AMQP's `RabbitAdmin` when Spring Boot opens a connection to the broker, provided auto-declaration is enabled and the user has permissions to create resources. The AUTO queue does not need a DLX for the success example; the MANUAL queue has its own DLX to observe the effect of `requeue=false`.

### 8.2. Business service

File `DemoWorkService.java`:

```java
package com.example.consumeracks;

import org.springframework.stereotype.Service;

@Service
public class DemoWorkService {

    public void process(String payload) {
        if (payload.startsWith("INVALID:")) {
            throw new IllegalArgumentException(
                    "Payload is permanently invalid");
        }

        if (payload.startsWith("FAIL:")) {
            throw new IllegalStateException(
                    "Simulated processing failure");
        }

        System.out.println("PROCESSED: " + payload);
    }
}
```

`INVALID:` illustrates a permanent data error. `FAIL:` simulates a processing failure to observe the failure branch. In a real application, error classification should be driven by business logic rather than simple string prefixes.

### 8.3. AUTO listener

File `DemoAutoListener.java`:

```java
package com.example.consumeracks;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DemoAutoListener {

    private final DemoWorkService service;

    public DemoAutoListener(DemoWorkService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = DemoQueues.AUTO_QUEUE,
            ackMode = "AUTO")
    public void onMessage(String payload) {
        service.process(payload);
        // AUTO: do not call Channel.basicAck().
    }
}
```

Successful messages cause the listener to return normally. The container manages the ACK. **In the initial startup demo, only send successful messages to the AUTO queue** to avoid simulated errors causing continuous requeues before an error policy is configured.

### 8.4. MANUAL listener

File `DemoManualListener.java`:

```java
package com.example.consumeracks;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DemoManualListener {

    private final DemoWorkService service;

    public DemoManualListener(DemoWorkService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = DemoQueues.MANUAL_QUEUE,
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String payload = new String(
                message.getBody(), StandardCharsets.UTF_8);

        try {
            service.process(payload);
        } catch (IllegalArgumentException invalid) {
            channel.basicReject(tag, false);
            System.err.println("REJECTED: " + payload);
            return;
        } catch (RuntimeException failed) {
            // Demo: send to DLX on error instead of retrying infinitely.
            channel.basicNack(tag, false, false);
            System.err.println("NACKED: " + payload);
            return;
        }

        channel.basicAck(tag, false);
        System.out.println("ACKED: " + payload);
    }
}
```

Explanation:

- `MessageProperties.deliveryTag` is obtained from the broker-assigned delivery.
- `Channel` is passed into the method by the framework and corresponds to the consumer channel that received the message.
- On success, the code calls `basicAck(tag, false)`.
- For invalid data, `basicReject(tag, false)` rejects **without requeue**.
- For other errors, this example also uses `basicNack(tag, false, false)` to send the message to the lab's DLX, avoiding an infinite retry loop.
- In production, transient errors may need a **bounded retry policy/backoff** rather than going straight to a DLQ. Decide based on business SLAs.

**Limitation:** This code explicitly handles exceptions thrown from `service.process(...)`. Exceptions occurring **before the listener method is invoked** (such as message conversion or argument binding) or exceptions from the ACK/NACK call itself are still governed by the listener container's error handling. Do not treat this snippet as an exhaustive production error handler.

### 8.5. Publisher to send test messages

File `DemoPublisher.java`:

```java
package com.example.consumeracks;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoPublisher {

    private final RabbitTemplate rabbitTemplate;

    public DemoPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishDemo() {
        rabbitTemplate.convertAndSend(
                "", DemoQueues.AUTO_QUEUE, "ORDER:AUTO-1");
        rabbitTemplate.convertAndSend(
                "", DemoQueues.MANUAL_QUEUE, "ORDER:MANUAL-1");
        rabbitTemplate.convertAndSend(
                "", DemoQueues.MANUAL_QUEUE, "INVALID:MANUAL-2");
        rabbitTemplate.convertAndSend(
                "", DemoQueues.MANUAL_QUEUE, "FAIL:MANUAL-3");
    }
}
```

This uses the **default exchange** named `""`: declared queues have an implicit binding matching their queue name. We do not need a custom exchange for the publisher, while the DLX is used when messages on the MANUAL queue are rejected.

### 8.6. Spring Boot application

File `ConsumerAcksApplication.java`:

```java
package com.example.consumeracks;

import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableRabbit
public class ConsumerAcksApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConsumerAcksApplication.class, args);
    }

    @Bean
    ApplicationRunner publishOnce(DemoPublisher publisher) {
        return args -> publisher.publishDemo();
    }
}
```

The example can run with this connection configuration:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

AUTO mode in YAML serves as the default for listeners without overrides; the MANUAL listener specifies `ackMode="MANUAL"`, which overrides it. A project should pick **one** consistent configuration style for the same purpose to keep things easy to follow.

If Docker is installed and no local broker is running, you can start one with:

```bash
docker run -d --name rabbitmq-consumer-acks-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Start the application using the project wrapper:

```bash
./mvnw spring-boot:run
# Or:
./gradlew bootRun
```

Expected log output (order may vary):

```text
PROCESSED: ORDER:AUTO-1
PROCESSED: ORDER:MANUAL-1
ACKED: ORDER:MANUAL-1
REJECTED: INVALID:MANUAL-2
NACKED: FAIL:MANUAL-3
```

In RabbitMQ Management at `http://localhost:15672`, you can observe `demo.acks.dead` holding the messages rejected without requeue from the MANUAL queue, provided the topology is fully declared and no other consumer is reading from the DLQ.

### 8.7. A test case for `NONE` with separate topology

To observe NONE, create a `demo.acks.metrics` queue in the lab and register `EphemeralMetricsListener` from section 4. Send a message to this queue while the listener is active:

```java
rabbitTemplate.convertAndSend(
        "", "demo.acks.metrics", "cpu=0.42");
```

Verify that the broker does not wait for a message ACK after sending it to the consumer. To avoid confusing results, do not reuse `demo.acks.auto` or `demo.acks.manual` to attach a NONE listener concurrently; those consumers would compete for messages instead of isolating the three policies.

## 9. Prefetch, concurrency, and Unacked message flow

### 9.1. Prefetch controls how many deliveries await ACK

When the broker requires consumer acknowledgements, prefetch/QoS limits how many unacknowledged deliveries can be outstanding for a consumer according to RabbitMQ semantics. For example, setting prefetch to `3`:

```text
Consumer C (prefetch=3)
  deliveryTag=1 → Unacked
  deliveryTag=2 → Unacked
  deliveryTag=3 → Unacked

The broker pauses delivering the fourth message to consumer C
until an appropriate ACK/NACK frees a slot.
```

With `AUTO`, the number of in-flight unacknowledged deliveries depends on listener speed and how the container operates. With `MANUAL`, if you forget to ACK, these slots are never freed and the system appears to "hang".

In `NONE`, the broker does not wait for consumer ACKs, so prefetch based on **unacked deliveries** does not take effect as it does in AUTO/MANUAL.

### 9.2. Concurrency differs from prefetch

| Setting | Role |
|---|---|
| `concurrency` or consumer count | How many consumers process concurrently |
| `prefetch` | How many unacknowledged deliveries each consumer can hold under QoS |
| `acknowledge-mode` | Who sends ACK/NACK/reject and when |
| `batchSize` / `messagesPerAck` | When supported, the container can group acknowledgements into batches |

For example, 4 consumers with a prefetch of 10 means the broker can have **many unacked deliveries across all consumers combined**, not that the entire application processes strictly 10 messages at a time.

Do not set prefetch too high when individual messages are large or slow to process: messages can pile up in consumer memory and hurt fairness across consumers. If strict ordering is required, you must also consider consumer count, requeues, retries, and queue policies.

### 9.3. NACK requeue can affect ordering

When a message is requeued, the broker may place it back at a position affected by concurrency and queue type; **you must not assume final processing strictly follows the original publish order**. If business logic requires per-key ordering, you must design partitioning/serial processing or sequence/version checks beyond just choosing an ack mode.

## 10. Consumer crash, redelivery, and duplicate handling

In `AUTO` or `MANUAL`, if a consumer dies **before the broker records the ACK**, the message typically becomes eligible for redelivery to another consumer or back to the same service upon restart.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C1 as Consumer 1
    participant DB as Database
    participant C2 as Consumer 2

    Q->>C1: Deliver event-42
    C1->>DB: Update business data
    DB-->>C1: Commit succeeded
    C1--xQ: Crash before basicAck
    Note over Q: Unacked delivery<br/>may be returned to the queue
    Q->>C2: Redeliver event-42
    C2->>DB: Check idempotency for event-42
    DB-->>C2: Already processed; skip side effect
    C2->>Q: basicAck
```

This is the classic **at-least-once processing** scenario: the business operation may have **already succeeded**, yet the ACK was lost due to a network failure or crash. The broker redelivers the message, leading to **duplicate processing** if the code lacks an idempotency mechanism.

Mitigation steps:

1. The publisher attaches a **stable event ID** such as `messageId` or an application header with a clear contract.
2. The consumer checks the event ID against a **processed-events table** or a reliable idempotency store.
3. If updating business data and recording the processed ID in the same database, use a single **DB transaction** to guarantee internal consistency.
4. After the DB transaction commits, ACK the message.
5. If a crash occurs right before ACK, the new consumer sees the already-processed ID and ACKs without repeating side effects.

**Do not use `deliveryTag` as an idempotency key:** the tag is scoped to a single channel and can differ across redeliveries.

### 10.1. The redelivered flag cannot detect every duplicate

`MessageProperties.getRedelivered()` indicates that the broker flagged the message as having been redelivered. However, a publisher might send **two distinct messages carrying the same business event ID**; both can arrive with `redelivered=false` on their first delivery.

Therefore, idempotency should rely on the **event ID**, not on the redelivered flag or delivery sequence numbers.

### 10.2. ACK does not mean a multi-system transaction

Between a database and RabbitMQ:

```text
DB commit succeeds → connection drops before ACK → message redelivers.
ACK sent too early → DB commit fails → message is gone from queue.
```

No ACK option alone makes these two operations atomic. Combine **idempotency, transaction boundaries, the outbox/inbox pattern, and state observability** when business logic requires reliable processing.

## 11. Distinguishing consumer ACK from publisher confirms

In RabbitMQ, both mechanisms use the `basic.ack` frame name in different contexts, yet they are **not directly related**:

| Aspect | Publisher confirm | Consumer acknowledgement |
|---|---|---|
| Who acknowledges? | RabbitMQ broker → publisher | Consumer → RabbitMQ broker |
| What is acknowledged? | The broker processed the publish under confirms | The consumer completed (or rejected) the delivery per policy |
| Common Spring APIs | `CachingConnectionFactory.ConfirmType.CORRELATED`, `RabbitTemplate.ConfirmCallback` | `AcknowledgeMode.AUTO/MANUAL/NONE`, `Channel.basicAck/basicNack` |
| Relationship to queues | A publish can be confirmed even if unroutable, unless returns are enabled | The message has already been delivered from a queue |
| Proves consumer-side business success? | No | Consumer ACK reflects the consumer's acknowledgement flow; the broker itself does not verify DB side effects |

Publisher confirms pair with publisher returns to verify publishing and routing. Consumer acknowledgements pair with retry, DLX, prefetch, and idempotent processing to govern **delivery and consumption**. Both sets of mechanisms are needed to build a reliable asynchronous system.

## 12. Common pitfalls and troubleshooting

| Symptom / misconception | Possible cause | Resolution |
|---|---|---|
| "Spring AUTO means RabbitMQ auto-ACKs immediately upon send" | Confusing Spring container AUTO with broker autoAck | Remember `AUTO` = container ACKs after processing; `NONE` = broker autoAck |
| Queue shows no `Unacked` while listener is working | `NONE` mode or very fast processing | Check actual ack mode and listener latency |
| MANUAL listener logs success but queue stops delivering | Forgot `basicAck`; prefetch reached | Ensure every path settles the delivery, monitor `Unacked` |
| `PRECONDITION_FAILED: unknown delivery tag` | ACKing wrong channel, double ACKing, or improper `multiple=true` | Use the right channel, tag, and `multiple=false` per message |
| AUTO listener swallows exception and returns | Container treats method as successful and ACKs | Rethrow exception or route error into an explicit recovery workflow |
| Message redelivered excessively | Infinite requeue on unrecoverable error | Classify errors, cap retries, configure DLX |
| Message dropped when `requeue=false` | Queue has no valid DLX/binding | Declare DLX and DLQ, verify permissions and policies |
| Consumer errors out without retrying in AUTO | Error handler treats exception as fatal or policy disables requeue | Check exception type, `ConditionalRejectingErrorHandler`, retry advice |
| Combining NONE with `channelTransacted=true` fails | Incompatible modes | Choose AUTO/MANUAL or disable transactional channels |
| NACK with `requeue=true` doesn't immediately return to same consumer | Broker scheduling, multiple consumers, queue policies | Do not rely on ordering or redelivery to the exact same instance |
| Spawning a new thread to ACK the same tag | Channel accessed from wrong thread or already closed | Keep processing/ACK within the same lifecycle; use framework-supported async listener APIs |
| Using AUTO while manually calling `basicAck` | Conflicting ACK ownership between container and application | Choose MANUAL if ACKing yourself, or remove the manual `basicAck` call |
| Large `prefetch` piles messages at consumer | Too many Unacked deliveries | Tune prefetch/concurrency for memory and latency |
| Broker confirms ACK yet consumer hasn't processed | Confusing publisher confirm with consumer ACK | Monitor publisher and consumer pipelines separately |

### 12.1. Why you shouldn't arbitrarily ACK from another thread

When offloading work to a thread pool, code might hold onto a `Channel` and call `basicAck(...)` from another worker. However, a RabbitMQ Java client channel maintains protocol state and must not be shared concurrently across threads arbitrarily. In particular, `multiple=true` under concurrent processing can easily ACK unfinished messages by mistake.

If async processing is required, use **an async listener style supported by Spring AMQP**, configure the appropriate ack mode (typically MANUAL per async reply guidelines), and verify how completion/failure is ACKed/NACKed by the framework. Do not simply submit a `Runnable` to an executor and return immediately in `AUTO`, as the container may ACK before the worker finishes.

### 12.2. Conversion failures before entering the listener

`@RabbitListener` uses a message converter to turn bytes into a Java payload. If conversion fails **before the method is invoked**, the handler code (including any MANUAL try/catch block) **does not run**. In that case, the listener container and error handler decide reject/requeue according to the version and policy. Configure and test scenarios like malformed JSON, wrong type headers, or missing DTOs rather than only catching exceptions inside the method.

## 13. Observing ACK/NACK on RabbitMQ

### 13.1. RabbitMQ Management

If using a RabbitMQ image with Management, visit `http://localhost:15672`. During testing:

1. Locate the queue consumed by your listener.
2. Compare `Ready` and `Unacked` before, during, and after processing.
3. Inspect consumer count, the DLQ queue, and deliver/ack/redeliver rates (exact labels depend on Management version).
4. Watch Java logs: processing start, completion, ACK, NACK, and failure reasons.
5. When testing failures, use a dedicated queue; avoid injecting failing messages into production queues that lack bounded retries.

### 13.2. CLI

In environments with `rabbitmqctl`:

```bash
rabbitmqctl list_queues -p / name consumers messages_ready messages_unacknowledged
```

To compare all three ack modes, use **three independent queues**, one consumer per queue, with the same processing duration (for instance, an intentional wait in a lab):

| Mode | While listener is processing slowly | After listener completes |
|---|---|---|
| `NONE` | Deliveries generally do not appear in `Unacked` | No additional consumer ACK |
| `AUTO` | Deliveries can appear in `Unacked` | Container ACKs after handler finishes successfully |
| `MANUAL` | Deliveries stay in `Unacked` until code settles them | After `basicAck` / reject / NACK, state updates accordingly |

**Warning about "Get messages" in Management UI:** Fetching messages through the UI can itself trigger delivery/ack/requeue depending on the chosen option. To accurately observe ACK behavior, favor test queues, consumer logs, and broker metrics; avoid accidentally pulling messages in the UI and thinking the listener processed them.

### 13.3. Suggested metrics

| Suggested metric | Meaning |
|---|---|
| `consumer_processing_success_total` | Handler completed successfully |
| `consumer_processing_failure_total` | Classified business/conversion errors |
| `consumer_ack_total` | Number of acknowledgements issued by app/container per observability design |
| `consumer_nack_total` | Number of rejected deliveries |
| `consumer_redelivered_total` | Number of deliveries with the redelivered flag set |
| `consumer_processing_duration` | Message processing duration |
| `queue_messages_unacknowledged` | Backlog of delivered but unacknowledged messages |

These are **suggested metric names**—do not assume Spring AMQP or RabbitMQ exports these exact names by default. You can implement them with Micrometer and your monitoring stack using cardinality-controlled tags. Never log message bodies or headers containing sensitive data.

## 14. Choosing an ack mode for real-world requirements

### 14.1. Decision tree

```mermaid
flowchart TD
    START["Does losing a message hurt the business?"] -->|"No, droppable"| N["Consider NONE<br/>check overload and reproducibility"]
    START -->|"Yes"| C{"Does the app need per-delivery<br/>control over ACK/NACK?"}
    C -->|"No"| A["AUTO<br/>container ACKs after processing"]
    C -->|"Yes"| M["MANUAL<br/>explicit ACK/NACK/reject"]
    A --> R["Add retry/DLX<br/>idempotency/observability"]
    M --> R
```

| Scenario | Starting choice | Rationale |
|---|---|---|
| Real-time stats where samples can be dropped | `NONE` when message loss is explicitly acceptable | Reduces acknowledgement overhead, though unsuitable for critical data |
| Order processing, sending emails, updating records | `AUTO` | Clean listener code; container manages ACK after processing |
| Classifying error codes and routing individual messages to requeue/DLX | `MANUAL` | Allows explicit ACK/NACK/reject decisions in code |
| Batch processing requiring ACK optimization | `AUTO` with container batch config or controlled `MANUAL` | Needs lifecycle testing to avoid unintended `multiple=true` effects |
| Long-running or async tasks | Evaluate `AUTO`/`MANUAL` with the specific async API | Prevents ACKing before the actual work finishes |
| Payments or business flows where events must never be lost | `AUTO`/`MANUAL` + idempotency and retry/DLX | Ack mode alone does not guarantee exactly-once |

**General guideline:** Start with **AUTO** unless there is a specific requirement; switch to **MANUAL** only when you have a clear reason to control acknowledgements in code. `NONE` is an explicit decision to accept message loss, not a "faster AUTO that is just as reliable."

## 15. Self-check exercises

### Question 1. Does `AcknowledgeMode.AUTO` mean the same as `autoAck=true` in RabbitMQ?

**Answer:** No. Spring `AUTO` instructs the **listener container to send ACK automatically** after the handler finishes successfully according to the container's mechanism; the broker still requires acknowledgement. RabbitMQ `autoAck=true` corresponds to Spring `NONE`.

### Question 2. If a consumer dies while processing a message in `NONE`, does the broker retain it for automatic redelivery?

**Answer:** Not via consumer acknowledgement. The broker was told to auto-ack upon delivery; the listener crashing after delivery does not leave an `Unacked` delivery to NACK/requeue automatically.

### Question 3. An `AUTO` listener catches an exception, logs it, and returns normally. Does the broker know business processing failed?

**Answer:** No. The container sees the method complete and may ACK. To let the container detect the failure, rethrow an exception or handle the error through an explicit recovery mechanism before finishing.

### Question 4. A `MANUAL` listener finishes processing but forgets `basicAck`. What can happen?

**Answer:** The message remains `Unacked`; once prefetch is reached, the consumer can stop receiving new deliveries. When the channel/connection closes, unacknowledged messages are generally redelivered per broker policy.

### Question 5. What does `basicAck(tag, true)` mean?

**Answer:** It ACKs all unacknowledged deliveries with a tag **less than or equal to the specified tag** on the **same channel**, not just the current delivery. Under concurrent processing, this can be a severe bug if earlier deliveries are still in progress.

### Question 6. Will `basicNack(tag, false, false)` automatically move a message to a DLQ?

**Answer:** Only if the queue has a **valid DLX/binding** and the broker can route the dead-lettered message. Without that path, the message may be discarded.

### Question 7. Why is `basicNack(tag, false, true)` dangerous for unfixable data errors?

**Answer:** The message can be requeued and redelivered continuously, creating a **retry loop**. Classify permanent errors, cap retries, and use dead-lettering where appropriate.

### Question 8. Can `NONE` be combined with `channelTransacted=true`?

**Answer:** No. Spring AMQP treats these two settings as incompatible.

### Question 9. The broker sees ACK, yet the database wasn't updated because the consumer ACKed too early. Is this a publisher confirm issue?

**Answer:** No. This is a **consumer acknowledgement and side-effect ordering** issue. Publisher confirms only cover publish confirmation from the broker; they do not verify consumer DB commits.

### Question 10. Do AUTO or MANUAL automatically prevent duplicates when a consumer crashes after DB commit but before ACK?

**Answer:** No. The message can still be redelivered. You need a **business event ID and idempotency**, along with an appropriate transaction strategy.

### Extended practice

1. With a dedicated AUTO queue, send a message that processes successfully and note `Ready/Unacked` in Management.
2. With a dedicated MANUAL queue, send one message that gets ACKed and one with `requeue=false`; observe them in the main queue and the DLQ.
3. In a lab, temporarily remove `basicAck` from the MANUAL listener; set `prefetch=1` and verify why the next delivery is withheld while the previous message remains unacked.
4. Simulate slow processing with `Thread.sleep(...)` in a test environment only, and compare NONE against AUTO/MANUAL while processing is in flight.
5. Add a business event ID and an idempotency table/record; simulate a crash between DB commit and ACK to prove redelivery occurs without repeating side effects.

## 16. References

- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): defines `NONE`, `AUTO`, `MANUAL`, `prefetchCount`, and batch acknowledgement.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): declares `@RabbitListener`, `ackMode`, and method parameter mapping.
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): acknowledgement during async processing and error propagation notes.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.nack`, `basic.reject`, `deliveryTag`, prefetch, and differences from publisher confirms.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer subscriptions, auto-ack, prefetch, and delivery management.

## Key Takeaways

- **`NONE`** = RabbitMQ `autoAck=true`: does not wait for consumer acknowledgement; messages can be lost if the consumer fails after delivery.
- **`AUTO`** = Spring container automatically ACKs/NACKs based on the listener outcome and error policy; this is the default choice and **not** RabbitMQ auto-ack.
- **`MANUAL`** = the application explicitly calls `basicAck`, `basicNack`, or `basicReject` on the **exact channel and delivery tag**; never ACK in `finally` when processing can fail.
- **`requeue=true`** can create an infinite loop on permanently failing messages; **`requeue=false`** only routes to a DLQ when a DLX is properly configured and bound.
- **Prefetch** bounds unacknowledged deliveries in AUTO/MANUAL; forgetting to ACK leaves messages stuck in `Unacked` and can halt delivery to the consumer.
- **ACK does not mean exactly-once**. Combine idempotency, retry/dead-letter policies, transaction boundaries, publisher confirms/returns, and monitoring to build reliable asynchronous processing.
