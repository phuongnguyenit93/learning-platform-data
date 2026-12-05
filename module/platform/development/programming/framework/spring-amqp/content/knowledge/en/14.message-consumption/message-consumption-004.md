# MessageListener and ChannelAwareMessageListener

## 1. The Problem: Who Receives the Message and Who Acknowledges Processing?

In the **SPRING_AMQP** module, a producer typically uses `RabbitTemplate` to send work to RabbitMQ. The broker routes messages via **exchange → binding → queue**; the receiving side uses a consumer to execute business logic and acknowledge deliveries. In Spring, the most familiar approach is `@RabbitListener`, yet Spring AMQP also exposes lower-level listener APIs directly:

- **`MessageListener`:** receives an AMQP `Message`, suitable when you want to write custom logic for raw body/properties while letting the listener container manage acknowledgements.
- **`ChannelAwareMessageListener`:** receives both the `Message` **and** the RabbitMQ Java client `Channel` tied to the delivery, suitable when you need direct channel interaction, especially `basicAck`, `basicNack`, or `basicReject`.

Both listeners are normally registered with a **listener container**, such as `SimpleMessageListenerContainer`. They do not open connections or register consumers on their own unless managed by a container.

This lesson belongs to the **Message Consumption** chapter and focuses on the differences between the two callbacks, choosing acknowledgement modes, responsibility boundaries between framework and application, and reliable error handling.

### Objectives

After this lesson, you can:

1. Distinguish `MessageListener` and `ChannelAwareMessageListener` by method signature, input data, and channel control.
2. Explain how a listener container manages connections, consumers, conversion, prefetch, concurrency, and lifecycles.
3. Explain `AUTO`, `MANUAL`, and `NONE` without confusing them with RabbitMQ's `autoAck`.
4. Create two containers consuming from **two separate queues** to compare automatic handling vs. manual ACK.
5. Send test messages with `RabbitTemplate`, observe Ready/Unacked counts, errors, and DLQ behavior.
6. Avoid ACKing the wrong delivery tag, ACKing too early, infinite requeue loops, or swallowing business errors.
7. Decide when to prefer `@RabbitListener` over low-level callbacks.

## 2. Placing the Two Interfaces Side by Side

### 2.1. MessageListener

`MessageListener` lives in package:

```java
import org.springframework.amqp.core.MessageListener;
```

Typical callback signature:

```java
void onMessage(org.springframework.amqp.core.Message message);
```

Example:

```java
MessageListener listener = message -> {
    String body = new String(
            message.getBody(),
            java.nio.charset.StandardCharsets.UTF_8
    );
    System.out.println("MessageListener received: " + body);
};
```

The callback can read **body bytes** and **MessageProperties**. It does not receive a `Channel` argument to call `basicAck`/`basicNack` directly.

If the container is set to `AcknowledgeMode.AUTO`, the framework ACKs when the callback completes normally and handles errors when the callback throws an exception per configuration.

### 2.2. ChannelAwareMessageListener

`ChannelAwareMessageListener` is in package:

```java
import org.springframework.amqp.rabbit.listener.api.ChannelAwareMessageListener;
```

Callback signature:

```java
void onMessage(
    org.springframework.amqp.core.Message message,
    com.rabbitmq.client.Channel channel
) throws Exception;
```

Example:

```java
ChannelAwareMessageListener listener = (message, channel) -> {
    long tag = message.getMessageProperties().getDeliveryTag();

    String body = new String(
            message.getBody(),
            java.nio.charset.StandardCharsets.UTF_8
    );

    process(body);
    channel.basicAck(tag, false);
};
```

This is an **illustrative snippet**: `process(...)` must be defined, the container must use `AcknowledgeMode.MANUAL`, and exceptions must be handled so deliveries are never left unacknowledged.

The `channel` argument is the **RabbitMQ Java client channel tied to the delivery**. You can invoke ACK/NACK on it, but never close the channel yourself, store it for arbitrary later use, or share it across threads.

### 2.3. Comparison table

| Criterion | `MessageListener` | `ChannelAwareMessageListener` |
| --- | --- | --- |
| Role | Callback receiving an AMQP message | Callback receiving message and channel |
| Common import | `org.springframework.amqp.core.MessageListener` | `org.springframework.amqp.rabbit.listener.api.ChannelAwareMessageListener` |
| Method | `onMessage(Message)` | `onMessage(Message, Channel)` |
| Has `byte[] body` and properties | Yes | Yes |
| Receives `Channel` directly | No | **Yes** |
| Suitable ACK mode | **AUTO** when you want the container to ACK | **MANUAL** when controlling ACK/NACK yourself |
| Declares queues/bindings itself? | No | No |
| Creates AMQP consumers itself? | No; container manages them | No; container manages them |
| Proximity to RabbitMQ Java client | Lower | Higher |
| Misuse risk | Swallowing exceptions causing false ACK | Forgetting ACK, double-ACK, wrong delivery tag, requeue loops |
| Default choice for simple business logic | Usable; `@RabbitListener` is usually more convenient | Use only if you truly need the channel |

**Having `Channel` does not automatically make processing more reliable.** More control brings greater responsibility for manual delivery management.

## 3. Where Does the Listener Container Fit?

The two interfaces only describe **the method invoked** when a message arrives. To actually consume from the broker, Spring AMQP uses a listener container such as `SimpleMessageListenerContainer` or `DirectMessageListenerContainer`.

```mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] --> E["Exchange<br/>demo.raw.events"]
    E -->|"routingKey=demo.auto"| QA["Queue<br/>demo.raw.auto.q"]
    E -->|"routingKey=demo.manual"| QM["Queue<br/>demo.raw.manual.q"]
    QA --> CA["SimpleMessageListenerContainer<br/>AUTO"]
    QM --> CM["SimpleMessageListenerContainer<br/>MANUAL"]
    CA --> ML["MessageListener<br/>onMessage(Message)"]
    CM --> CML["ChannelAwareMessageListener<br/>onMessage(Message, Channel)"]
    CML -.->|"basicAck / basicNack"| QM
    CA -.->|"container manages ACK"| QA
```

A container is typically responsible for:

1. Creating and managing consumers through `ConnectionFactory`.
2. Registering target queues to consume from with the broker.
3. Coordinating threads and consumer counts.
4. Applying prefetch, acknowledge mode, and error handlers.
5. Receiving deliveries and invoking the listener callback.
6. Managing ACK/NACK in automatic modes or delegating to your code in MANUAL mode.
7. Recovering consumers/connections on errors according to framework capabilities and settings.

You do **not** write your own `basicConsume` loop when using a container. If you create `Channel`s and consumers manually outside Spring, you take on everything the container already manages.

**Queue names must match:** both listeners subscribe to a **queue**, never directly to an exchange. Producers normally publish to **exchange + routing key**; bindings determine the destination queue.

## 4. What Does a Raw Message Contain?

Both interfaces here work directly with:

```java
org.springframework.amqp.core.Message
```

This object contains:

- `getBody()`: `byte[]` holding the actual received payload.
- `getMessageProperties()`: metadata such as content type, headers, message ID, routing/consumer queue, delivery tag, and redelivery info supplied by the broker.

Example:

```java
MessageProperties properties = message.getMessageProperties();

byte[] body = message.getBody();
long deliveryTag = properties.getDeliveryTag();
String messageId = properties.getMessageId();
String contentType = properties.getContentType();
String consumerQueue = properties.getConsumerQueue();
```

### Message ID vs. delivery tag

| Field | Meaning | Scope of Use |
| --- | --- | --- |
| `messageId` | Message metadata optionally set by publisher | Tracing and business idempotency; may be absent |
| `correlationId` | Links message to another request/transaction/event | Logging, tracing, request/reply |
| `deliveryTag` | Delivery identifier on a RabbitMQ **channel** | ACK/NACK **that exact delivery on the same channel** |
| `consumerQueue` | Queue from which the consumer is receiving | Topology diagnostics and metrics |
| `redelivered` | Flag marking a delivery the broker considers redelivered | Debugging aid, not a deduplication ID |
| `contentType` | Body format hint | Choosing converters and safe decoding |

**A delivery tag is not a global message ID.** It is meaningful only on the channel carrying that delivery. Do not save tags to a DB as idempotency keys, do not use a tag from one channel to ACK on another, and do not assume a tag stays identical when redelivered after a connection drop.

### Raw listeners and JSON conversion

In `MessageListener`/`ChannelAwareMessageListener`, the body is typically read directly via `message.getBody()`. For JSON, decode appropriately:

```java
String json = new String(
    message.getBody(),
    java.nio.charset.StandardCharsets.UTF_8
);
// Afterward, ObjectMapper can be used to parse JSON into a DTO.
```

Do not assume bytes are always a UTF-8 string: if the publisher sends Protobuf, Avro, images, or another binary format, use the matching codec and inspect `contentType`/message contracts.

Conversely, `@RabbitListener` can receive DTOs directly thanks to `MessageConverter` and parameter binding:

```java
@RabbitListener(queues = "orders.work.q")
public void handle(OrderCreatedEvent event) {
    // Spring converts the payload before invoking the method.
}
```

The snippet above requires an appropriate DTO and JSON converter. Payload conversion **does not create an ACK before processing finishes**; ACK timing is governed by the container and acknowledge mode.

## 5. Three Acknowledge Modes to Distinguish

Spring AMQP listener containers support these key acknowledgement modes:

| Mode | Who sends ACK? | Suitable Scenario | Risk |
| --- | --- | --- | --- |
| `AcknowledgeMode.AUTO` | **Listener container** sends ACK after callback succeeds; handles errors via reject/nack per config | Normal synchronous listeners | Swallowing exceptions tricks the container into ACKing |
| `AcknowledgeMode.MANUAL` | **Consumer code** sends ACK/NACK/reject via channel | Need exact control over delivery confirmation | Forgetting ACK, double ACK, ACKing too early |
| `AcknowledgeMode.NONE` | Uses no-consumer-ACK mode (broker `autoAck`) | Only when message loss on consumer error is acceptable | Message may be considered delivered before business processing |

Critically important:

> **Spring AMQP's `AUTO` is not the same as RabbitMQ Java client's `autoAck=true`.**

In Spring `AUTO`, the container waits for the callback to complete before acknowledging. In Spring `NONE`, the broker does not wait for manual ACKs to consider a delivery settled.

### When AUTO hits an exception

Suppose a `MessageListener`:

```java
MessageListener listener = message -> {
    String body = new String(
        message.getBody(),
        StandardCharsets.UTF_8
    );

    orderService.process(body); // May throw RuntimeException.
};
```

When `process(...)` returns normally, the container ACKs the delivery. When it throws an exception, the container applies error handling, `defaultRequeueRejected`, retry advice, and DLX if configured.

If code is written as:

```java
try {
    orderService.process(body);
} catch (Exception ex) {
    log.error("Processing error", ex);
    // Does not rethrow and has no failure-reporting mechanism.
}
```

then the method returns normally and the container may **ACK a message that failed processing**. This is a common source of silent business data loss.

### When MANUAL forgets to ACK

With manual acknowledgement, if the callback finishes without calling `basicAck`, `basicNack`, or `basicReject`, the delivery can remain in **Unacked** state on the open channel. When the connection/channel closes, the broker normally makes unacknowledged deliveries eligible for redelivery.

A large Unacked backlog can fill prefetch and stop the consumer from receiving new messages. Therefore, MANUAL code must ensure **every delivery is settled exactly once** along the intended execution path.

## 6. Essential Channel APIs

When using `ChannelAwareMessageListener` in MANUAL mode, the basic operations are:

```java
long tag = message.getMessageProperties().getDeliveryTag();

// Acknowledge this exact delivery.
channel.basicAck(tag, false);

// Reject delivery and ask broker to requeue.
channel.basicNack(tag, false, true);

// Reject delivery, do not requeue.
channel.basicNack(tag, false, false);

// Or reject a single delivery, do not requeue.
channel.basicReject(tag, false);
```

**These are mutually exclusive alternatives**, not four calls run sequentially on the same delivery.

The two booleans commonly seen in `basicNack(deliveryTag, multiple, requeue)`:

- `multiple=false`: applies only to **this delivery tag**.
- `multiple=true`: batch ACKs/NACKs all unacknowledged deliveries **up to that tag on the same channel**. Only use when you are certain of ordering and ownership of all affected deliveries.
- `requeue=true`: broker may redeliver the message; for non-recoverable errors, this easily causes a hot loop.
- `requeue=false`: broker does not return it to the original queue; the message can be **dead-lettered** if a suitable DLX is configured, otherwise it may be dropped.

`basicReject(tag, requeue)` lacks the `multiple` flag, so it always applies to a single delivery.

**Severe mistake:** ACKing the same delivery tag twice or ACKing an invalid tag can cause the broker to close the channel with `PRECONDITION_FAILED - unknown delivery tag`.

### Container-managed Channel

The `Channel` argument comes from the consumer receiving the delivery. Never:

- Call `channel.close()` arbitrarily from a listener.
- Share the channel across arbitrary threads.
- Store the channel in a static variable to ACK other deliveries.
- Keep a delivery tag to ACK after channel recovery or connection change.
- ACK before critical side effects and assume the broker will recover if the DB fails.

If long-running asynchronous processing is required, design integration using Spring AMQP-supported async listeners/containers or an explicit workflow, rather than passing channels loosely across threads.

## 7. Spring Boot Demo: Comparing Two Listeners on Two Queues

We will build a Spring Boot project with:

- **One direct exchange:** `demo.raw.events`.
- **Two work queues:** `demo.raw.auto.q` and `demo.raw.manual.q`.
- **Two distinct routing keys:** `demo.auto` and `demo.manual`.
- **One dead-letter exchange and DLQ:** `demo.raw.dlx` → `demo.raw.dead.q`.
- **Two listener containers:** one `AUTO` using `MessageListener`, one `MANUAL` using `ChannelAwareMessageListener`.

We choose **two separate queues** for independent testing; if two consumers read from **the same queue**, RabbitMQ distributes messages across competing consumers, so both are not guaranteed to see the same messages.

### 7.1. Prerequisites

Requirements:

- JDK 17+.
- Compatible Spring Boot and Spring AMQP starter.
- Local Docker/RabbitMQ or an equivalent broker.
- Maven or Maven Wrapper.

You can run RabbitMQ locally:

```bash
docker run -d --name rabbitmq-raw-listener-demo \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

If RabbitMQ already occupies `5672` and `15672`, do not start a second container. RabbitMQ Management UI is at `http://localhost:15672`; `guest/guest` is only for default local brokers.

Add the Maven dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

For Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

Configure `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: raw-listeners-demo
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

This assumes the app runs **directly on the host machine** while RabbitMQ in Docker exposes localhost. Inside Docker Compose, the app must connect using RabbitMQ's **service name** rather than `localhost` inside the container.

### 7.2. Code structure

```text
src/main/java/com/example/rawlisteners/
├── RawListenerDemoApplication.java
├── RabbitTopology.java
├── RawListenersConfig.java
└── DemoPublisher.java
```

All classes share package `com.example.rawlisteners`.

### 7.3. Declaring exchange, queues, bindings, and DLQ

Create `RabbitTopology.java`:

```java
package com.example.rawlisteners;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitTopology {

    public static final String EXCHANGE = "demo.raw.events";
    public static final String AUTO_QUEUE = "demo.raw.auto.q";
    public static final String MANUAL_QUEUE = "demo.raw.manual.q";
    public static final String AUTO_KEY = "demo.auto";
    public static final String MANUAL_KEY = "demo.manual";

    public static final String DLX = "demo.raw.dlx";
    public static final String DLQ = "demo.raw.dead.q";
    public static final String DEAD_KEY = "demo.failed";

    @Bean
    DirectExchange demoExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    DirectExchange deadExchange() {
        return new DirectExchange(DLX);
    }

    @Bean
    Queue autoQueue() {
        return QueueBuilder.durable(AUTO_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Queue manualQueue() {
        return QueueBuilder.durable(MANUAL_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Queue deadQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding autoBinding(
            @Qualifier("autoQueue") Queue queue,
            @Qualifier("demoExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(AUTO_KEY);
    }

    @Bean
    Binding manualBinding(
            @Qualifier("manualQueue") Queue queue,
            @Qualifier("demoExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(MANUAL_KEY);
    }

    @Bean
    Binding deadBinding(
            @Qualifier("deadQueue") Queue queue,
            @Qualifier("deadExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DEAD_KEY);
    }
}
```

All three queues are durable so the demo can observe backlogs across restarts. This **is not a guarantee that messages survive every failure**; delivery mode, publisher confirms, queue type, and infrastructure also matter.

DLX/DLQ lets you inspect unprocessable messages in the lab. In production, RabbitMQ **policies** are often more convenient than hardcoding `x-dead-letter-exchange`, allowing config updates without redeclaring queues. If a queue with the same name already exists with different arguments, RabbitMQ may return `PRECONDITION_FAILED`; use fresh names for labs or clean up test topologies intentionally.

### 7.4. MessageListener with an AUTO container

Create `RawListenersConfig.java`, implementing the first container first:

```java
package com.example.rawlisteners;

import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.MessageListener;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.amqp.rabbit.listener.api.ChannelAwareMessageListener;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RawListenersConfig {

    @Bean
    SimpleMessageListenerContainer autoContainer(
            ConnectionFactory connectionFactory) {

        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);

        container.setQueueNames(RabbitTopology.AUTO_QUEUE);
        container.setAcknowledgeMode(AcknowledgeMode.AUTO);
        container.setConcurrentConsumers(1);
        container.setPrefetchCount(10);

        // On exception: do not requeue infinitely; use the queue's DLX.
        container.setDefaultRequeueRejected(false);

        MessageListener listener = message -> {
            String payload = new String(
                    message.getBody(),
                    StandardCharsets.UTF_8
            );

            System.out.println("[AUTO] received: " + payload);

            if (payload.startsWith("bad:")) {
                throw new IllegalArgumentException(
                        "Invalid payload: " + payload
                );
            }

            // Replace with actual synchronous business logic.
            System.out.println("[AUTO] completed: " + payload);
        };

        container.setMessageListener(listener);
        return container;
    }

    // Add manualContainer(...) in the next section.
}
```

**This is the first part of the same `RawListenersConfig` class**, not two separate classes with the same name. When assembling the project, add the method from the next section inside this class and remove the placeholder comment.

What happens to a message:

1. Container receives an AMQP delivery from `demo.raw.auto.q`.
2. Callback `onMessage(Message)` decodes body bytes to a String.
3. For valid payloads, the callback completes; the container **ACKs**.
4. For payloads starting with `bad:`, the callback throws an exception.
5. Because `defaultRequeueRejected=false` and the queue has a DLX, the failed message is **rejected without requeue** and can route to `demo.raw.dead.q`.

Depending on version and error handler settings, callback errors are logged; this lab example applies no retry advice. In real applications, distinguish transient failures from malformed data to avoid sending transient errors straight to the DLQ when reasonable retries could succeed.

### 7.5. ChannelAwareMessageListener with a MANUAL container

Add the following method **inside the same `RawListenersConfig`**:

```java
@Bean
SimpleMessageListenerContainer manualContainer(
        ConnectionFactory connectionFactory) {

    SimpleMessageListenerContainer container =
            new SimpleMessageListenerContainer(connectionFactory);

    container.setQueueNames(RabbitTopology.MANUAL_QUEUE);
    container.setAcknowledgeMode(AcknowledgeMode.MANUAL);
    container.setConcurrentConsumers(1);
    container.setPrefetchCount(10);

    ChannelAwareMessageListener listener = (message, channel) -> {
        long tag = message.getMessageProperties().getDeliveryTag();

        String payload = new String(
                message.getBody(),
                StandardCharsets.UTF_8
        );

        System.out.println(
                "[MANUAL] received tag=" + tag + " payload=" + payload
        );

        if (payload.startsWith("bad:")) {
            System.err.println("[MANUAL] reject: " + payload);
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Replace with actual synchronous business logic.
            System.out.println("[MANUAL] completed: " + payload);

            // Mark success after business logic completes.
            channel.basicAck(tag, false);
        } catch (RuntimeException processingError) {
            System.err.println(
                "[MANUAL] processing failed: "
                    + processingError.getMessage()
            );
            channel.basicNack(tag, false, false);
        }
    };

    container.setMessageListener(listener);
    return container;
}
```

Why the code is structured this way:

- `AcknowledgeMode.MANUAL` is required so your code takes responsibility for ACK/NACK.
- `getDeliveryTag()` retrieves the exact tag of the current delivery.
- `basicReject(tag, false)` handles invalid payloads without requeuing.
- `basicAck(tag, false)` runs **only after business steps succeed**.
- `basicNack(tag, false, false)` in the RuntimeException branch rejects without requeuing; the queue has a DLX to collect failed messages.

**Distinguish exceptions during ACK:** `channel.basicAck` and `basicNack` can throw `IOException`. The example does not try to ACK or NACK again after a channel failure; it lets the exception propagate so the framework can recover the connection/channel. Whenever it is uncertain whether the broker received an ACK, the delivery may be redelivered; the application still needs idempotency.

**Never catch all exceptions and still ACK success.** Doing so makes the broker discard unfinished work. Likewise, never blindly call `basicNack(..., true)` infinitely on every error, as a poison message will immediately loop endlessly.

### 7.6. Publisher using RabbitTemplate to send test messages

Create `DemoPublisher.java`:

```java
package com.example.rawlisteners;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoPublisher {

    private final RabbitTemplate rabbitTemplate;

    public DemoPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishSamples() {
        send(RabbitTopology.AUTO_KEY, "auto:job-101");
        send(RabbitTopology.AUTO_KEY, "bad:auto-job-102");

        send(RabbitTopology.MANUAL_KEY, "manual:job-201");
        send(RabbitTopology.MANUAL_KEY, "bad:manual-job-202");
    }

    private void send(String routingKey, String payload) {
        rabbitTemplate.convertAndSend(
                RabbitTopology.EXCHANGE,
                routingKey,
                payload
        );

        System.out.println(
                "[PUBLISH] key=" + routingKey + " payload=" + payload
        );
    }
}
```

This example uses **String payloads**, matching Spring Boot's default converter. The producer does not need to know whether the consumer is a `MessageListener` or `ChannelAwareMessageListener`; it simply sends messages to the exchange and routing key.

The publish call returning does not mean the consumer has processed it, nor does it prove the broker confirmed persistence. In reliability-focused lessons, enable publisher confirms and check publisher returns for unroutable messages.

### 7.7. Startup and sample publishing

Create `RawListenerDemoApplication.java`:

```java
package com.example.rawlisteners;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class RawListenerDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(RawListenerDemoApplication.class, args);
    }

    @Bean
    ApplicationRunner runDemo(DemoPublisher publisher) {
        return args -> publisher.publishSamples();
    }
}
```

Spring Boot discovers `@Configuration` and `@Bean` definitions in the package, creates the containers, declares queues, and then `ApplicationRunner` sends four messages once the app is ready.

Run:

```bash
./mvnw spring-boot:run
```

On Windows PowerShell:

```powershell
.\mvnw.cmd spring-boot:run
```

Illustrative log **showing semantics**, without guaranteeing strict ordering across threads:

```text
[PUBLISH] key=demo.auto payload=auto:job-101
[PUBLISH] key=demo.auto payload=bad:auto-job-102
[PUBLISH] key=demo.manual payload=manual:job-201
[PUBLISH] key=demo.manual payload=bad:manual-job-202

[AUTO] received: auto:job-101
[AUTO] completed: auto:job-101
[AUTO] received: bad:auto-job-102
... IllegalArgumentException from AUTO listener ...

[MANUAL] received tag=... payload=manual:job-201
[MANUAL] completed: manual:job-201
[MANUAL] received tag=... payload=bad:manual-job-202
[MANUAL] reject: bad:manual-job-202
```

Expected state after deliveries are processed and dead-lettered:

| Queue | Valid Message | `bad:...` Message | Expected State |
| --- | --- | --- | --- |
| `demo.raw.auto.q` | ACKed by container | Exception → rejected without requeue | No ready/unacked messages left after processing |
| `demo.raw.manual.q` | `basicAck` called by code | `basicReject(..., false)` called by code | No ready/unacked messages left after processing |
| `demo.raw.dead.q` | Receives no valid messages | Receives two failed messages if DLX/binding work | **2 ready messages** when no DLQ consumer is running |

Each app restart causes `ApplicationRunner` to send **four new messages**. Repeated runs can accumulate multiple `bad:...` messages in the DLQ. Before comparing counts, start with a clean broker or distinguish each batch.

In the Management UI `http://localhost:15672`, inspect `Queues and Streams`, Ready, Unacked, Consumers, and the DLQ. If messages are processed rapidly, Ready on both work queues will usually be 0; that does not mean the publisher failed to send.

## 8. How Does @RabbitListener Differ from Those Two Interfaces?

`@RabbitListener` is generally the **higher-level and more concise** choice for business processing:

```java
@Component
public class OrderConsumer {

    @RabbitListener(queues = "orders.work.q")
    public void onOrder(String orderId) {
        orderService.process(orderId);
    }
}
```

Spring creates the listener adapter/container, converts the payload into method parameters, and manages lifecycles via the listener factory. You do not manually instantiate `SimpleMessageListenerContainer` in every service.

### Comparing the three consumption styles

| Criterion | `@RabbitListener` | `MessageListener` | `ChannelAwareMessageListener` |
| --- | --- | --- | --- |
| Abstraction level | High: business method | Low: raw AMQP Message | Low: raw Message + Channel |
| Declaration | Annotation on method/bean | Register callback with container | Register callback with container |
| Auto-binds DTO/headers to params | Usually yes, via converter | Manual handling of raw body/properties | Manual handling of raw body/properties |
| ACK control | Container AUTO, or MANUAL if configured | Typically container AUTO | Has Channel, typically MANUAL |
| Requires Spring container | Yes, Spring creates/manages it | Yes | Yes |
| Best fit | Most standard business workflows | Adapters, middleware, raw payload handling | Manual ACK/NACK, low-level RabbitMQ integration |

### Can @RabbitListener receive Channel?

Yes. When MANUAL mode is needed, an annotation-driven method can also accept `Channel`:

```java
@RabbitListener(queues = "orders.manual.q", ackMode = "MANUAL")
public void onOrder(
        org.springframework.amqp.core.Message message,
        com.rabbitmq.client.Channel channel) throws java.io.IOException {

    long tag = message.getMessageProperties().getDeliveryTag();

    // Process body and ensure side effects succeed.
    channel.basicAck(tag, false);
}
```

This is a minimal snippet; add error/reject handling in real apps. **Do not run this snippet alongside a raw consumer on the exact same `orders.manual.q` queue** if your goal is comparing both receiving the same message: they will become competing consumers.

Thus, **you do not have to switch to `ChannelAwareMessageListener` solely to use manual ACK**; `@RabbitListener` remains a solid option when annotation-driven methods fit your needs.

### When should you truly use a raw listener?

Consider `MessageListener` or `ChannelAwareMessageListener` if:

- Writing a shared library or generic consumer adapter rather than a specific business method.
- Needing to process raw `MessageProperties`/bodies prior to conversion.
- Programmatically configuring containers and registering dynamically created callbacks.
- Needing direct `Channel` interaction for specialized ACK/NACK logic.

If you simply need to handle `OrderCreatedEvent`, validate, write to DB, and ACK on success, properly configured `@RabbitListener` is usually easier to read, test, and requires less boilerplate.

## 9. Processing Order, Prefetch, and Concurrency

A listener container typically exposes several operational tuning options, e.g.:

```java
container.setConcurrentConsumers(2);
container.setMaxConcurrentConsumers(4);
container.setPrefetchCount(20);
```

Meaning:

- **Concurrent consumers:** number of consumers running in parallel to increase processing capacity.
- **Prefetch:** number of deliveries the broker can dispatch to a consumer/channel before being ACKed per QoS settings.
- **High concurrency and prefetch:** improve throughput for certain workloads, but leave more messages in **Unacked** state.

For example, with 2 consumers and prefetch 20, many unacknowledged deliveries may sit spread across consumers. Do not interpret a low Ready count as "no backlog," since messages may currently be **Unacked**.

### Is ordering preserved?

A queue stores and dispatches messages per broker rules, yet **processing completion order** can change due to:

- Multiple competing consumers.
- Varying processing durations per message.
- NACK/requeue/redelivery.
- Prefetching multiple messages at once.

If business rules require strict ordering per order/customer, design partition keys, single active consumers, or serialization strategies suited to the queue type and SLA. Do not treat manual ACK as a mechanism that automatically enforces global ordering.

### When increasing concurrency

Monitor:

- Queue Ready/Unacked counts.
- Delivery/ACK rates and processing latency.
- Redelivery/retry counts.
- CPU, threads, DB connection pools, downstream APIs.
- DLQ depth and message age.

Increasing consumer counts will not solve bottlenecks if the database or an external API is the limiting factor.

## 10. Layered Error Handling: Reject, Retry, and DLQ

### 10.1. Unprocessable data errors

For example, a message body missing required fields or violating a schema: retrying the exact same payload hundreds of times is rarely helpful.

With `MessageListener`/AUTO:

1. Callback throws an exception.
2. Container/error handler applies reject/requeue policy.
3. If rejected without requeue and the queue has a DLX, the message can move to the DLQ.

With `ChannelAwareMessageListener`/MANUAL:

1. Callback identifies an unrecoverable error.
2. Calls `basicReject(tag, false)` or `basicNack(tag, false, false)`.
3. RabbitMQ dead-letters the message if an appropriate DLX exists on the queue.

**A DLQ is not created automatically merely by calling NACK.** You need a DLX, binding, and target queue; without them, non-requeued messages can be dropped from the system.

### 10.2. Transient errors

Examples: temporary DB connection errors, payment gateway 503s, rate limiting:

- Bounded retries with backoff are usually preferable to immediate permanent rejection.
- Avoid looping `basicNack(tag, false, true)` immediately forever, which causes a hot requeue loop.
- Consider retry advice, delayed retries, TTL/dead-letter retry topologies, or an appropriate scheduler.
- After exhausting attempts, route the message to a DLQ/quarantine and raise alerts.

With quorum queues, also understand delivery limits and poison-message handling for your broker version. Do not rely solely on the `redelivered` flag as an exact retry counter.

### 10.3. Conversion errors can happen before the listener

With `@RabbitListener` receiving a DTO, the converter can fail **before the business method is ever invoked**. With raw listeners, you typically deserialize inside the callback yourself, so parse errors arise directly in that code.

Ensure **container-level** error handling and a DLQ strategy cover both conversion errors and business failures. Writing `try/catch` inside an `@RabbitListener` method alone will not catch failures happening before method invocation.

## 11. Two Confirmation Boundaries: Publisher Confirm and Consumer ACK

A common mistake is assuming broker publish confirmation means the listener finished processing.

```mermaid
sequenceDiagram
    participant P as Producer / RabbitTemplate
    participant B as RabbitMQ Broker
    participant L as Consumer / Listener
    P->>B: Publish event
    B-->>P: Publisher confirm (if enabled)
    B->>L: Deliver message
    L->>L: Process business logic
    L-->>B: Consumer ACK or NACK
```

**Publisher confirms** answer whether the broker handled the publish per confirm rules. **Consumer ACKs** answer whether the broker received delivery confirmation from the consumer. ACKing after a successful DB write is an application code choice, not an automatic RabbitMQ guarantee.

Scenario table:

| Scenario | Publisher Side | Consumer Side |
| --- | --- | --- |
| Broker accepts publish, consumer offline | May receive confirm ACK | Not delivered/ACKed yet; message sits in queue |
| Consumer succeeds | Confirm may have happened earlier | Container AUTO or code MANUAL ACK |
| Consumer throws exception | Does not retroactively turn prior confirm into NACK | May retry/requeue/DLQ per policy |
| Consumer writes DB then crashes before ACK | Publisher may already be confirmed | Message may be redelivered |
| Producer loses connection before confirm | Publish outcome may be uncertain | Consumer may still have processed or be processing it |

Therefore, if a system must guarantee "process a payment command exactly once in business terms," you must use **idempotency keys/DB transactions**, not merely choose an ACK mode.

### Transaction boundaries

Suppose a listener performs:

```text
1. Receive PaymentRequested(paymentId)
2. Write DB transaction
3. Send ACK to RabbitMQ
```

If the DB commits successfully but the connection drops **before step 3**, the message can redeliver and execute again. Consumer code must verify whether `paymentId` is already completed using transactions/unique constraints before triggering new side effects.

Similarly, a producer using `@Transactional` to both save to a DB and publish via `RabbitTemplate` does not automatically create an atomic distributed transaction between the DB and RabbitMQ. For DB-to-broker consistency, consider a **transactional outbox** and idempotent consumers.

## 12. Hands-On Verification: How Does Changing the ACK Mode Affect Behavior?

### Experiment A — AUTO succeeds

1. Run the demo app.
2. Send `auto:job-101`.
3. Observe log `[AUTO] completed`.
4. Inspect Ready/Unacked counts and delivery/ACK rates on `demo.raw.auto.q`.

**Conclusion:** the AUTO container acknowledges after the callback finishes normally. No `basicAck` appears in `MessageListener` code.

### Experiment B — AUTO fails and routes to DLQ

1. Send `bad:auto-job-102`.
2. `MessageListener` callback throws `IllegalArgumentException`.
3. With `defaultRequeueRejected=false` and an active DLX, the message is rejected without requeue and can arrive in `demo.raw.dead.q`.
4. Inspect `x-death`/reason and routing in the DLQ as needed.

**Conclusion:** the error handler and container configuration determine how exceptions are handled; AUTO callbacks do not call NACK themselves.

### Experiment C — MANUAL succeeds

1. Send `manual:job-201`.
2. Callback receives `Channel` and delivery tag.
3. After processing, code calls `basicAck(tag, false)`.
4. Ready/Unacked drop once the broker receives the ACK.

**Conclusion:** the application directly bears responsibility for acknowledging.

### Experiment D — MANUAL reject

1. Send `bad:manual-job-202`.
2. Listener identifies invalid payload.
3. Code calls `basicReject(tag, false)`.
4. If DLX/binding are configured properly, the DLQ receives the message.

**Conclusion:** manual NACK/reject has no hidden magic: rejecting without requeue and without a DLX can drop the message.

### Experiment E — Forgetting to ACK

On a **dedicated test queue**, temporarily omit `basicAck` in the success branch while keeping MANUAL mode:

1. Publish several jobs.
2. Observe `messages_unacknowledged` climbing.
3. Once prefetch is reached, the consumer may stop receiving additional messages.
4. Stop the consumer/channel and observe redelivery behavior upon restart.

**Conclusion:** manual ACK makes you responsible for every code branch; forgetting to ACK is not the same as reporting failure.

### Experiment F — ACKing too early

In the lab, try ACKing **before** a business step that may throw an exception. If the post-ACK step fails, RabbitMQ already considers the delivery settled and will not redeliver due to the subsequent exception.

**Conclusion:** the sequence *side effects succeed → ACK* is an essential design requirement, combined with idempotency to handle duplicates when an ACK is lost.

## 13. Troubleshooting

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| No callbacks are ever invoked | Container not started, wrong queue, broker disconnected, missing topology | Check container beans, RabbitAdmin, queue/consumer counts, and connection logs |
| Same message does not appear on both listeners | Two listeners consuming the same queue compete | Use two separate queues if both need copies |
| `MessageListener` has no `Channel` to ACK manually | Callback only receives `Message` | Use `ChannelAwareMessageListener` or `@RabbitListener` with `Channel` and MANUAL |
| AUTO listener fails yet message disappears | Exception swallowed so callback returned normally, or reject without requeue configured | Never swallow errors; configure retry/DLX and test |
| MANUAL listener stops receiving new messages | Deliveries left unacknowledged, saturating Unacked/prefetch | Ensure every branch ends with an appropriate ACK/NACK decision |
| `PRECONDITION_FAILED - unknown delivery tag` | Double ACK, wrong tag, ACKing on another channel | ACK only once, on the right channel, `multiple=false` unless batching |
| Message redelivered after DB was already written | Crash/connection drop before ACK | Idempotency keyed by business ID and transactions |
| Failed message keeps coming back continuously | Unbounded `requeue=true` | Bounded retries with backoff, DLQ/quarantine |
| Rejected without requeue yet DLQ is empty | Wrong or undeclared DLX/binding/target queue | Check topology, x-death, permissions, and broker logs |
| Message decodes as garbled characters | Reading bytes with wrong encoding or payload is actually binary | Inspect content type, charset, and converter |
| Raising concurrency does not improve throughput | Downstream DB/API or network is the bottleneck | Measure latency, pools, Ready/Unacked, and contention |
| Logs show completion yet broker still shows Unacked | Missing ACK, ACK error, dropped channel, or async code | Inspect channel, ACK mode, and timing of side effects |

## 14. Project Listener Selection Checklist

Before choosing `MessageListener`, `ChannelAwareMessageListener`, or `@RabbitListener`, answer:

1. **Do you truly need raw `Message`?** If you only need a business DTO, `@RabbitListener` is usually cleaner.
2. **Do you truly need `Channel`?** If manual ACK/NACK is required, pick ChannelAware or annotation-driven MANUAL.
3. **After which step do you ACK?** After DB commit, after API success, or merely after receiving the request?
4. **What if the connection drops before ACK?** Does the consumer have an idempotency key and deduplication?
5. **What about poison messages?** Will parse/schema errors retry bounded times and go to DLQ, or loop forever?
6. **Does the DLQ actually work?** Have exchange, binding, target queue, retention, and alerts been tested?
7. **Does the queue have competing consumers?** If two services need fan-out, does each service have its own queue?
8. **Have prefetch and concurrency been measured?** Is there excessive Unacked, out-of-order processing, or downstream overload?
9. **Are logs and metrics sufficient?** Record message ID, queue, routing key, delivery tag, redelivery, ACK/NACK, errors, and processing time.
10. **Have you distinguished confirms from ACKs?** Publisher confirms do not prove consumer completion.

## 15. Summary

`MessageListener` and `ChannelAwareMessageListener` are both **callbacks for receiving AMQP messages** managed by a listener container, differing in their level of control over the RabbitMQ channel:

```text
MessageListener:
    onMessage(Message)
    → process body/properties
    → container AUTO acknowledges on success

ChannelAwareMessageListener:
    onMessage(Message, Channel)
    → process body/properties
    → code calls MANUAL basicAck/basicNack/basicReject

@RabbitListener:
    → high-level annotation-driven option
    → supports parameter conversion, AUTO, and MANUAL when configured
```

**Selection rule:** prefer `@RabbitListener` for normal business logic; use `MessageListener` when you need a raw callback while letting the container manage ACKs; use `ChannelAwareMessageListener` when you need **`Channel`** and take explicit responsibility for ACK/NACK.

To build **reliable** asynchronous processing with Spring AMQP and RabbitMQ, pair your listener model with proper exchanges/queues/bindings, publisher confirms/returns, acknowledgements, bounded retries, dead-lettering, transactions/outboxes, idempotency, and observability. **ACKing at the right time and handling redeliveries safely matter far more than whether your listener API is "low-level" or "high-level."**

### Official References

- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
