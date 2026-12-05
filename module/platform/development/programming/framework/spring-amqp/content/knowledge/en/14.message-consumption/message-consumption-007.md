# Received Headers, Original Routing Key, and Queue Metadata

## Learning Objectives

In **SPRING_AMQP**, a publisher uses `RabbitTemplate` to send messages to a RabbitMQ exchange. The exchange applies routing keys and bindings to place messages into queues; `@RabbitListener` on the consumer receives and processes them. Beyond the payload, a consumer often needs to know **where the message came from**, **which routing key was used**, **which queue delivered it**, and **whether this is a redelivery**.

This lesson belongs to the **Message Consumption** chapter and focuses on metadata of a **received message**. After studying it, you can:

1. Distinguish **AMQP properties/application headers** from **delivery metadata** added by the broker/container on the receiving side.
2. Use `MessageProperties.getReceivedRoutingKey()`, `getReceivedExchange()`, `getConsumerQueue()`, `getConsumerTag()`, `getDeliveryTag()`, and `getRedelivered()` in the right context.
3. Read the corresponding values using `@Header(AmqpHeaders.*)` or `org.springframework.messaging.Message<T>` in `@RabbitListener`.
4. Explain why **a message's routing key differs from a binding key** and usually **differs from the queue name**; understand key exceptions when messages pass through a dead-letter exchange.
5. Analyze multiple queues, multiple consumers, listener containers, and preserving metadata for tracing, retries, dead-lettering, and manual acknowledgement.
6. Write and run a Spring Boot example to directly observe headers and queue metadata inside a consumer.

> **Scope:** Examples use Spring AMQP with RabbitMQ over AMQP 0-9-1. Exact field names and how headers map into `Spring Messaging` depend in part on the version/framework adapter. Do not assume every piece of metadata in a delivery was set by the publisher itself.

## 1. Payload and Metadata Are Two Separate Parts

Suppose Order Service emits an event:

```json
{"orderId":"ORD-42","status":"CREATED"}
```

Looking only at the payload, Billing Service knows the order ID, yet may not know:

- Was the message published with routing key `order.created` or `order.updated`?
- Did it arrive via queue `billing.orders` or `audit.orders`?
- Is this the first delivery or did the broker redeliver it?
- Is there a `correlationId` to link it to a request or business trace?

A message at the consumer is typically viewed in two groups:

```text
Received AMQP Message
├── Body (byte[])
│     └── {"orderId":"ORD-42","status":"CREATED"}
└── MessageProperties
      ├── Basic properties / application headers
      │     ├── messageId, correlationId, contentType, timestamp ...
      │     └── headers["tenantId"], headers["eventVersion"] ...
      └── Consumer-side received metadata
            ├── receivedExchange
            ├── receivedRoutingKey
            ├── consumerQueue
            ├── consumerTag
            ├── deliveryTag
            └── redelivered
```

**Not every listed field lives inside the `MessageProperties.getHeaders()` map.** For instance, `receivedRoutingKey` and `consumerQueue` have dedicated getters. They are metadata assembled by Spring AMQP for the delivery, not application headers sent by the publisher via `setHeader(...)`.

### Quick reference table

| Property | Primary Source | Meaning at the Consumer |
|---|---|---|
| `getBody()` | Publisher/converter | Raw bytes of the message content |
| `getMessageId()` | Optionally set by publisher | Application-defined message ID; not guaranteed unique |
| `getCorrelationId()` | Optionally set by publisher | Links requests, traces, or business workflows |
| `getHeaders()` | Application headers and certain broker metadata | Map of headers attached by producer or broker, e.g., `tenantId`, potentially `x-death` |
| `getReceivedExchange()` | Broker delivery metadata | Exchange reported on the current delivery |
| `getReceivedRoutingKey()` | Broker delivery metadata | Routing key reported on the current delivery |
| `getConsumerQueue()` | Listener container / Spring AMQP | **Actual queue name being read by the container** |
| `getConsumerTag()` | Assigned by broker at consumer registration, known by container | Identifies the consumer subscription on a channel |
| `getDeliveryTag()` | Assigned by broker per delivery | Tag used for ack/nack on **that exact consumer channel** |
| `getRedelivered()` | Flag set by broker on delivery | Indicates the message is marked as previously delivered |

Queue name, consumer tag, and delivery tag are **per-delivery receipt metadata**, not immutable properties of a message across all deliveries.

## 2. Original Routing Key, Binding Key, and Queue Name: Three Separate Concepts

### 2.1. Topic exchange example

Suppose an application publishes with:

```java
rabbitTemplate.convertAndSend(
        "orders.events",    // exchange
        "order.created",    // routing key
        "orderId=ORD-42"    // payload
);
```

The broker has these bindings:

```mermaid
flowchart LR
    P["RabbitTemplate<br/>routing key: order.created"] --> E{"orders.events<br/>topic"}
    E -->|"binding key: order.created"| B[("billing.orders")]
    E -->|"binding key: order.*"| A[("audit.orders")]
    B --> BL["@RabbitListener Billing"]
    A --> AL["@RabbitListener Audit"]
```

Both consumers can observe the same exchange and routing key:

```text
receivedExchange   = orders.events
receivedRoutingKey = order.created
```

Yet they have **different `consumerQueue` values**:

```text
Billing consumer: consumerQueue = billing.orders
Audit consumer:   consumerQueue = audit.orders
```

**Conclusion:** Audit's binding key `order.*` is a **pattern used to select routes**, not the routing key sent by the publisher. And the routing key `order.created` is not the queue name `audit.orders` or `billing.orders`.

### 2.2. In what scope is the "original" routing key preserved?

For a normal publish to a direct/topic/fanout exchange, `receivedRoutingKey` is the key reported by the broker in the AMQP **delivery envelope**. It is usually the routing key used when the publisher called `RabbitTemplate.convertAndSend(...)`.

However, when a message goes through **dead-lettering**, the broker performs a re-routing step. If `x-dead-letter-routing-key` is configured, the routing key on the DLX publish can **differ** from the initial publish's routing key. When a consumer reads from a DLQ, `receivedRoutingKey` describes the **current delivery**, not necessarily the "original routing key of the entire journey."

If a workflow must strictly preserve the initial routing key, record an **explicitly named application header**, such as `originalRoutingKey`, right at the publisher or a trusted boundary layer:

```java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        "orderId=ORD-42",
        amqpMessage -> {
            amqpMessage.getMessageProperties().setHeader(
                    "originalRoutingKey", "order.created");
            return amqpMessage;
        });
```

The `originalRoutingKey` header here is an **application convention**, not a mandatory standard field created by RabbitMQ. Producer-supplied headers can also be untrustworthy if producers lie outside your trust boundary; verify sender authenticity before using them in security decisions.

### 2.3. Why can fanout still have a receivedRoutingKey?

`FanoutExchange` **ignores the routing key when matching bindings**, yet a publisher may still supply one. Received metadata can still contain that key, even though it **did not decide which queues were selected** at the fanout exchange.

Therefore, seeing a routing key on a message **does not prove** the exchange routed by that key. You must know the **exchange type**, bindings, and actual topology.

### 2.4. Special case: the default exchange

RabbitMQ has a default exchange named the **empty string `""`**. A declared queue automatically has a binding whose key equals the **queue name** on the default exchange.

```java
rabbitTemplate.convertAndSend(
        "",
        "billing.orders",
        "orderId=ORD-42"
);
```

On receipt, the consumer may see:

```text
receivedExchange   = ""
receivedRoutingKey = "billing.orders"
consumerQueue      = "billing.orders"
```

Here, routing key and queue name **happen to match because of the default exchange's rule**, not as a universal law for all exchanges. Do not generalize the default-exchange result to direct/topic/fanout exchanges.

## 3. Received Fields in `MessageProperties`

A listener can accept `org.springframework.amqp.core.Message` directly to inspect the body and all AMQP properties:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RawDeliveryInspector {

    @RabbitListener(queues = "billing.orders")
    public void inspect(Message message) {
        MessageProperties props = message.getMessageProperties();

        String body = new String(
                message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
                "body=%s exchange=%s key=%s queue=%s%n",
                body,
                props.getReceivedExchange(),
                props.getReceivedRoutingKey(),
                props.getConsumerQueue());

        System.out.printf(
                "consumerTag=%s deliveryTag=%d redelivered=%s%n",
                props.getConsumerTag(),
                props.getDeliveryTag(),
                props.getRedelivered());
    }
}
```

**Distinguish two identically named classes:** `org.springframework.amqp.core.Message` has `getBody()` and `getMessageProperties()`. `org.springframework.messaging.Message<T>` has `getPayload()` and `getHeaders()`. If using both in one Java file, fully qualify at least one class name.

### 3.1. `receivedExchange`

`MessageProperties.getReceivedExchange()` returns the exchange name recorded in RabbitMQ's delivery metadata. For a normal direct publish, it is the exchange the publisher targeted. For the default exchange, the value may be an empty string.

**Do not** treat this field as a full history of every exchange the message traversed in complex topologies. With exchange-to-exchange bindings, alternate exchanges, or dead-lettering, a message may pass through multiple routing steps. Delivery metadata **does not contain a multi-hop route map**. If tracing is needed, attach an event ID, correlation ID, and log at service boundaries.

### 3.2. `receivedRoutingKey`

`MessageProperties.getReceivedRoutingKey()` reports the routing key attached to the **current delivery**. Along a normal publish path, it preserves the key supplied by the publisher:

```text
Publisher routing key = order.created
Topic binding key     = order.*
Received routing key  = order.created
```

Do not use `getReceivedRoutingKey()` to figure out **which** binding matched, because a message can match multiple bindings and reach the same queue through multiple paths. The broker does not include the full set of matched bindings as a standard delivery field.

### 3.3. `consumerQueue`

`MessageProperties.getConsumerQueue()` tells you **the queue name from which the listener container is consuming**. This is determined by the application/adapter upon receiving a delivery; the `basic.deliver` protocol frame does not carry a separate "consumerQueue" field the way it carries exchange and routing key.

This value is especially useful when:

- One listener container consumes from **multiple queues**.
- The same handler processes messages from multiple streams and needs per-queue logging/metrics.
- You have a primary queue, retry queue, and DLQ, and need to know which consumer code is executing for.

Do not use the queue name to infer the **producer** or **first exchange**. A single queue can be bound to multiple exchanges or receive messages from many sources.

### 3.4. `consumerTag`

`getConsumerTag()` is the tag representing a consumer registration, assigned or confirmed by RabbitMQ when the client subscribes. One queue can have **multiple consumer tags** if multiple consumers read from it concurrently.

Consumer tags help distinguish connections/consumers in logs or operational debugging, but they **can change when a container restarts or recreates consumers**. Never use a tag as a business event ID, idempotency key, or order-partitioning key.

### 3.5. `deliveryTag`

`getDeliveryTag()` is the sequential delivery number scoped to a **consumer channel**. When manual acknowledgement is enabled, you pass this tag to `channel.basicAck(...)`, `basicNack(...)`, or `basicReject(...)` on the **exact channel that received the delivery**.

```text
Channel A: deliveryTag=1, 2, 3, ...
Channel B: deliveryTag=1, 2, 3, ...
```

Two channels can hold delivery tag `1` simultaneously. Thus, **`deliveryTag` is not broker-wide unique**, is not a message ID, and is unsuitable for storing as a message identifier in a database.

### 3.6. `redelivered`

`getRedelivered()` reflects the `redelivered` flag on the delivery sent by the broker. When `true`, the message is marked as having been previously delivered and may now be redelivered following a requeue, consumer/channel failure, or matching redelivery condition.

When `false`, you **cannot conclude with certainty** that the event is brand-new in business terms. A publisher might have sent the same event multiple times as **separate publishes**. Nor is the redelivered flag a retry counter.

## 4. How Do Application Headers Differ from Received Metadata?

When publishing, an application can attach headers:

```java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        "orderId=ORD-42",
        amqpMessage -> {
            var props = amqpMessage.getMessageProperties();
            props.setMessageId("event-42");
            props.setCorrelationId("trace-abc");
            props.setHeader("tenantId", "tenant-7");
            props.setHeader("eventVersion", 1);
            return amqpMessage;
        });
```

When a consumer receives `org.springframework.amqp.core.Message`:

```java
MessageProperties props = message.getMessageProperties();

String messageId = props.getMessageId();
String correlationId = props.getCorrelationId();
Object tenant = props.getHeaders().get("tenantId");

String receivedKey = props.getReceivedRoutingKey();
String actualQueue = props.getConsumerQueue();
```

These fields belong to **different layers**:

| Data | Where to Read on AMQP Message | Who Typically Sets It? |
|---|---|---|
| `messageId` | `getMessageId()` | Publisher or message converter/application |
| `correlationId` | `getCorrelationId()` | Publisher/application |
| `tenantId` | `getHeaders().get("tenantId")` | Application header from publisher |
| `receivedRoutingKey` | `getReceivedRoutingKey()` | Provided by broker in delivery metadata, mapped by Spring AMQP |
| `receivedExchange` | `getReceivedExchange()` | Provided by broker in delivery metadata |
| `consumerQueue` | `getConsumerQueue()` | Listener container knowing the subscribed queue |
| `deliveryTag` | `getDeliveryTag()` | Assigned by broker per delivery channel |

For instance, `tenantId` is custom application data and should be validated. `deliveryTag` can change when a message is redelivered. `messageId` may stay intact across redeliveries, yet can also be omitted or duplicated by publishers; for idempotency, design a sufficiently reliable **business event ID**.

## 5. Reading Headers with `@Header(AmqpHeaders.*)`

When you do not want a raw `Message`, an annotated listener can declare header parameters directly. Spring AMQP provides constants in `org.springframework.amqp.support.AmqpHeaders` to avoid hardcoding header names.

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
public class HeaderBasedConsumer {

    @RabbitListener(queues = "billing.orders")
    public void handle(
            @Payload String payload,
            @Header(AmqpHeaders.RECEIVED_EXCHANGE) String exchange,
            @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey,
            @Header(AmqpHeaders.CONSUMER_QUEUE) String consumerQueue,
            @Header(AmqpHeaders.CONSUMER_TAG) String consumerTag,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag,
            @Header(value = "tenantId", required = false) String tenantId) {

        System.out.printf(
                "payload=%s exchange=%s key=%s queue=%s%n",
                payload, exchange, routingKey, consumerQueue);

        System.out.printf(
                "consumer=%s tag=%d tenant=%s%n",
                consumerTag, deliveryTag, tenantId);
    }
}
```

Meaning:

- `@Payload String` is the payload converted by the listener container's converter.
- `@Header(AmqpHeaders.RECEIVED_ROUTING_KEY)` reads the Spring Messaging header mapped by the adapter from AMQP delivery metadata.
- `@Header(AmqpHeaders.CONSUMER_QUEUE)` is the queue name **being read by the listener**, not a user-supplied header.
- `tenantId` is an optional application header; if the producer did not send it, the parameter may be `null` because `required=false`.

If a required header is absent or cannot be converted to the declared Java type, method invocation may fail. For handlers used across varied consumers/containers, check your adapter's header mapping and choose nullable types/checks carefully.

### Constants are preferred over raw string literals

| `AmqpHeaders` Constant | Desired Data |
|---|---|
| `RECEIVED_EXCHANGE` | Exchange received from broker |
| `RECEIVED_ROUTING_KEY` | Routing key in the delivery |
| `CONSUMER_QUEUE` | Queue the listener container is consuming from |
| `CONSUMER_TAG` | Consumer subscription tag |
| `DELIVERY_TAG` | Delivery tag on the consumer channel |
| `REDELIVERED` | Redelivery flag |

These constants make code self-documenting and avoid confusing an application header named `routingKey` with the broker's **received routing key**. Depending on Spring AMQP version, other headers like `RECEIVED_USER_ID`, `RECEIVED_DELAY`, or protocol metadata may also be mapped where applicable.

## 6. Using `org.springframework.messaging.Message<T>` to Read Headers

An `@RabbitListener` can also accept `org.springframework.messaging.Message<T>`:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.Message;
import org.springframework.stereotype.Component;

@Component
public class SpringMessagingConsumer {

    @RabbitListener(queues = "audit.orders")
    public void onMessage(Message<String> message) {
        String payload = message.getPayload();

        Object exchange =
                message.getHeaders().get(AmqpHeaders.RECEIVED_EXCHANGE);
        Object routingKey =
                message.getHeaders().get(AmqpHeaders.RECEIVED_ROUTING_KEY);
        Object queue =
                message.getHeaders().get(AmqpHeaders.CONSUMER_QUEUE);

        System.out.printf(
                "payload=%s exchange=%s key=%s queue=%s%n",
                payload, exchange, routingKey, queue);
    }
}
```

This is a **Spring Messaging Message**: payload has type `String`, and `getHeaders()` returns `MessageHeaders`. It differs from **Spring AMQP Message**, which has `getBody()` and `getMessageProperties()`.

In this typed listener snippet, ensure the container's converter converts the body into `String`. If the publisher sends JSON for a DTO and the application lacks a suitable converter, merely declaring `Message<OrderEvent>` **does not automatically perform deserialization**.

**Rule for choosing the parameter type:**

- Choose `org.springframework.amqp.core.Message` when you need **raw bytes** and all AMQP metadata directly on properties.
- Choose `org.springframework.messaging.Message<T>` or `@Payload + @Header` when the handler prefers a **converted payload** and adapter-mapped Spring Messaging headers.
- If manual acknowledgement is required, you can also accept RabbitMQ Java Client's `Channel` and read `deliveryTag` from the raw message or matching header, provided the listener container uses **MANUAL ack mode**.

## 7. Spring Boot Example: One Event, Two Queues, Two Ways to Read Metadata

### 7.1. Preparing dependencies and broker

A Spring Boot project needs `spring-boot-starter-amqp`. With Gradle Groovy DSL:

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

Spring Boot's parent/BOM or dependency management handles compatible versions. If you do not yet have a local RabbitMQ broker and have Docker installed, you can run:

```bash
docker run -d --name rabbitmq-received-metadata-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Example `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
```

The `guest/guest` credentials are only for local development; in production use proper authentication and transport protection.

### 7.2. Declaring topic exchange, two queues, and bindings

Example file `ReceivedMetadataTopology.java`, in package `com.example.received`:

```java
package com.example.received;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ReceivedMetadataTopology {

    public static final String EXCHANGE = "demo.order.events";
    public static final String BILLING_QUEUE = "demo.billing.orders";
    public static final String AUDIT_QUEUE = "demo.audit.orders";

    @Bean
    TopicExchange orderEventsExchange() {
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
    Binding billingBinding(
            @Qualifier("billingQueue") Queue queue,
            @Qualifier("orderEventsExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("order.created");
    }

    @Bean
    Binding auditBinding(
            @Qualifier("auditQueue") Queue queue,
            @Qualifier("orderEventsExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("order.*");
    }
}
```

When Spring Boot auto-configures `RabbitAdmin` and connects, eligible exchange, queue, and binding beans are declared on the broker. If you disabled auto-declaration or configured a separate admin, ensure the topology actually exists on RabbitMQ.

### 7.3. Publisher with application headers

File `OrderPublisher.java`:

```java
package com.example.received;

import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        String eventId = UUID.randomUUID().toString();
        String routingKey = "order.created";

        rabbitTemplate.convertAndSend(
                ReceivedMetadataTopology.EXCHANGE,
                routingKey,
                "orderId=" + orderId,
                message -> {
                    var props = message.getMessageProperties();
                    props.setMessageId(eventId);
                    props.setCorrelationId("trace-" + orderId);
                    props.setHeader("tenantId", "tenant-demo");
                    props.setHeader("originalRoutingKey", routingKey);
                    return message;
                });
    }
}
```

Here `tenantId` and `originalRoutingKey` are **application headers**, while `receivedRoutingKey` will be populated from broker/adapter delivery data when delivered to consumers.

### 7.4. Billing consumer reading raw `Message`

File `BillingListener.java`:

```java
package com.example.received;

import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(queues = ReceivedMetadataTopology.BILLING_QUEUE)
    public void onBilling(Message message) {
        MessageProperties props = message.getMessageProperties();

        String body = new String(
                message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
                "[BILLING] body=%s exchange=%s key=%s queue=%s%n",
                body,
                props.getReceivedExchange(),
                props.getReceivedRoutingKey(),
                props.getConsumerQueue());

        System.out.printf(
                "[BILLING] msgId=%s correlation=%s tenant=%s redelivered=%s%n",
                props.getMessageId(),
                props.getCorrelationId(),
                props.getHeaders().get("tenantId"),
                props.getRedelivered());
    }
}
```

### 7.5. Audit consumer using `@Header(AmqpHeaders.*)`

File `AuditListener.java`:

```java
package com.example.received;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
public class AuditListener {

    @RabbitListener(queues = ReceivedMetadataTopology.AUDIT_QUEUE)
    public void onAudit(
            @Payload String payload,
            @Header(AmqpHeaders.RECEIVED_EXCHANGE) String exchange,
            @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey,
            @Header(AmqpHeaders.CONSUMER_QUEUE) String queue,
            @Header(value = "tenantId", required = false) String tenantId) {

        System.out.printf(
                "[AUDIT] payload=%s exchange=%s key=%s queue=%s tenant=%s%n",
                payload, exchange, routingKey, queue, tenantId);
    }
}
```

The two listeners do not compete on the same queue: they read **two different queues**, and both queues have bindings matching routing key `order.created`. Therefore, each queue can receive a copy of the event.

### 7.6. Running and comparing output

File `ReceivedMetadataApplication.java`:

```java
package com.example.received;

import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableRabbit
public class ReceivedMetadataApplication {

    public static void main(String[] args) {
        SpringApplication.run(ReceivedMetadataApplication.class, args);
    }

    @Bean
    ApplicationRunner publishOnce(OrderPublisher publisher) {
        return args -> publisher.publishCreated("ORD-42");
    }
}
```

Run the application with your project's build tool:

```bash
./mvnw spring-boot:run
# Or:
./gradlew bootRun
```

Expected output (log order is **not guaranteed**):

```text
[BILLING] body=orderId=ORD-42 exchange=demo.order.events key=order.created queue=demo.billing.orders
[BILLING] msgId=... correlation=trace-ORD-42 tenant=tenant-demo redelivered=false
[AUDIT] payload=orderId=ORD-42 exchange=demo.order.events key=order.created queue=demo.audit.orders tenant=tenant-demo
```

Key observation:

| Value | Billing | Audit |
|---|---|---|
| `receivedExchange` | `demo.order.events` | `demo.order.events` |
| `receivedRoutingKey` | `order.created` | `order.created` |
| `consumerQueue` | `demo.billing.orders` | `demo.audit.orders` |
| Binding key | `order.created` | `order.*` |
| Application header `tenantId` | `tenant-demo` | `tenant-demo` |

**Identical routing key yet different `consumerQueue`** is the key pattern to recognize in multi-queue publish-subscribe topologies. Additionally, a single queue can have multiple consumers; in that case, `consumerTag` distinguishes which specific consumer handled a delivery.

## 8. Reading Metadata When One Listener Consumes Multiple Queues

In practice, a single method can be registered to consume from multiple queues:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
public class MultiQueueListener {

    @RabbitListener(queues = {
            "demo.operations.high",
            "demo.operations.normal"
    })
    public void onMessage(
            @Payload String payload,
            @Header(AmqpHeaders.CONSUMER_QUEUE) String queue,
            @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {

        System.out.printf(
                "queue=%s routingKey=%s payload=%s%n",
                queue, routingKey, payload);
    }
}
```

This is a **standalone** example; both queues `demo.operations.high` and `demo.operations.normal` must be created and bound beforehand. `consumerQueue` provides the actual queue of receipt, aiding logging/metrics or queue-aware routing logic.

Avoid making business logic **entirely dependent on queue names** if topology can vary across environments. For durable domain logic, event types/schema versions and validated application headers are usually better signals. Queue names are valuable for **tracing and operations**, yet remain deployment details.

### Multiple consumers on the same queue

Suppose two instances of `BillingListener` read the same queue `demo.billing.orders`:

```text
                       +--> Consumer instance 1 (tag A)
demo.billing.orders ---|
                       +--> Consumer instance 2 (tag B)
```

Under competing consumers, each delivery is normally sent to **one consumer** at a time, not duplicated to both instances. `consumerQueue` will be identical, while `consumerTag` and `deliveryTag` per channel/consumer can differ.

If **two services must both receive a copy**, create **two queues** and bind both to the appropriate exchange, rather than attaching two listeners to one queue expecting both to get every event.

## 9. Delivery Tag, Redelivery, and Manual Acknowledgement

Received metadata is not just for logging. When an application chooses **manual acknowledgement**, `deliveryTag` plays a direct role in telling the broker a delivery has been processed.

### 9.1. Manual ack example

A **separate** example on queue `demo.orders.manual` with a listener container configured for manual ack:

```java
import java.io.IOException;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualAckListener {

    @RabbitListener(
            queues = "demo.orders.manual",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        // Before acking: execute business logic idempotently.
        process(message.getBody());

        // Tag is valid only on the channel that delivered this message.
        channel.basicAck(tag, false);
    }

    private void process(byte[] body) {
        // Illustrative example: validate, update business state ...
    }
}
```

Queue `demo.orders.manual` must exist before the listener registers. This example uses Spring AMQP's `ackMode = "MANUAL"` annotation attribute; verify your version if your system configures annotations/container factories differently.

**Production requires proper error handling:** if `process(...)` throws an exception before `basicAck`, the application must decide whether to requeue/reject/nack based on error type and retry policy. Never casually ack an unprocessed message just to drain backlog.

### 9.2. DeliveryTag is not messageId

| Characteristic | `deliveryTag` | `messageId` |
|---|---|---|
| Assigned by whom? | Broker per delivery on a channel | Typically set by publisher/app |
| Scope of uniqueness | Within a specific **channel** | Application convention |
| Changes on redelivery over another channel? | Can change | Can remain the same |
| Used for manual ack? | **Yes** | No |
| Used as a business idempotency key? | **No** | Possible, if designed to be unique and trustworthy |

For idempotent processing, use a **stable event ID or business key** alongside a processing tracking mechanism. Never use `deliveryTag` or `consumerTag`, as those are delivery-attempt details.

### 9.3. `redelivered` is not a retry count

`getRedelivered()` reports the broker-set flag. It **does not record how many times the listener failed**, nor does it distinguish in-memory retries prior to returning a message to the broker. When you need to cap retry attempts, use retry policies, dead-letter metadata, application attempt counters, or suitable tracking metadata.

Example:

```text
redelivered=false:
  May be the first delivery of a publish,
  but does not rule out the publisher having sent duplicate eventIds.

redelivered=true:
  Broker marked the message as previously delivered;
  does not tell you how many times prior processing failed.
```

## 10. When a Message Passes Through a Dead-Letter Exchange

In flows with retries and dead-lettering, asking **"what is the original routing key?"** requires clarifying **which publish attempt** you mean.

Suppose:

1. Order Service publishes `order.created` to exchange `orders.events`.
2. Queue `orders.processing` has dead-letter exchange `orders.dlx`.
3. The queue also sets `x-dead-letter-routing-key=orders.failed`.
4. When dead-lettered, RabbitMQ re-routes via `orders.dlx` with key `orders.failed`.
5. The DLQ consumer receives the message.

```mermaid
flowchart LR
    P["Publisher<br/>key=order.created"] --> E{"orders.events"}
    E --> Q[("orders.processing")]
    Q -->|"reject / TTL / matching reason"| D{"orders.dlx<br/>key=orders.failed"}
    D --> DLQ[("orders.failed.queue")]
    DLQ --> C["@RabbitListener DLQ"]
```

When the main consumer first receives it, `receivedRoutingKey` is typically `order.created`. When the **DLQ consumer** receives it via dead-letter republishing with a reconfigured routing key, `receivedRoutingKey` can be `orders.failed`.

Depending on RabbitMQ version and scenario, dead-lettered messages may carry headers such as `x-death`, `x-first-death-*`, or `x-last-death-*` describing dead-letter events. These **do not replace** application-managed event IDs and source routing keys when tracing across multiple retry hops.

### Why shouldn't you rely on `x-death` to reconstruct full history?

- The broker may aggregate dead-letter entries by queue/reason rather than keeping one record per event.
- A message can traverse multiple queues/DLXs.
- Dead-letter headers are broker metadata, not a business schema guaranteed intact by every messaging hop.
- When an app explicitly republishes a new message, it can alter or lose earlier metadata.

Best practice is to **separate two layers of metadata**:

| Group | Examples | Role |
|---|---|---|
| Per-delivery metadata | `receivedExchange`, `receivedRoutingKey`, `consumerQueue`, `deliveryTag` | Answers "where and how is this message currently being received?" |
| Cross-lifecycle business metadata | `eventId`, `originalRoutingKey`, `correlationId`, `eventVersion` | Answers "which event is this, where did it originate, and which workflow does it belong to?" |

If producers are untrusted, validate business metadata and avoid relying blindly on self-declared headers for authorization decisions.

## 11. Observing in RabbitMQ Management and Application Logs

You can open RabbitMQ Management at `http://localhost:15672` when running an image with Management enabled and ports mapped as shown.

1. Go to **Exchanges**, find `demo.order.events`, and inspect bindings from the exchange to both queues. Here you will see `order.created` and `order.*` as **binding keys**.
2. Go to **Queues and Streams**, confirm `demo.billing.orders` and `demo.audit.orders` exist, have consumers, and receive messages.
3. Check consumer count, `Ready`, and `Unacked` counts. If listeners process quickly, `Ready` may stay at 0 even though messages published cleanly.
4. Compare against application logs showing `receivedRoutingKey`, `consumerQueue`, and `messageId`.
5. When testing redelivery, use a dedicated test queue with controlled acknowledgement mode/requeue policy. Never intentionally create infinite requeue loops in production.

### Which fields should you log?

Example structured log:

```text
eventId=event-42
correlationId=trace-ORD-42
receivedExchange=demo.order.events
receivedRoutingKey=order.created
consumerQueue=demo.billing.orders
consumerTag=...
redelivered=false
processingStatus=SUCCESS
```

If logging `deliveryTag` to debug manual acks, include matching channel/consumer identification; tags are **not globally unique**. Never use routing keys or queue names as unbounded-cardinality metric labels if they embed dynamic IDs such as user IDs or order IDs.

**Do not log raw payloads or all headers** when they contain personal data, tokens, or sensitive internal details. Application headers are untrusted inputs and not inherently safe to log.

## 12. Common Mistakes Reading Consumer-Side Metadata

| Symptom / Misconception | Cause | How to Handle |
|---|---|---|
| Log shows `receivedRoutingKey=order.created` even though audit binding is `order.*` | Received key is the message's key, not the binding pattern | Inspect broker topology to see binding keys |
| Assuming `receivedRoutingKey` always equals queue name | Only coincidental in some cases, notably the default exchange | Read `consumerQueue` for the actual queue |
| `receivedExchange=""` | Publisher sent through the default exchange | Empty string is a valid exchange name, not necessarily missing data |
| `consumerQueue` not found in `MessageProperties.getHeaders()` | It is received/container metadata with its own getter | Use `getConsumerQueue()` or `AmqpHeaders.CONSUMER_QUEUE` |
| Reading `@Header("routingKey")` returns missing value | Typo in header name or confusion with application headers | Use `AmqpHeaders.RECEIVED_ROUTING_KEY` |
| After DLQ, received routing key differs from initial key | DLX can overwrite the routing key | Attach `originalRoutingKey`/event ID separately if tracing is needed |
| Storing `deliveryTag` as a permanent database ID | Tag is scoped to a consumer channel | Use a business event ID/idempotency key |
| Two consumers on one queue do not both get every message | Competing consumers split deliveries | Create separate queues if each service needs copies |
| `redelivered=false` yet business logic processes duplicate | Publisher sent the same event multiple times or app republished | Base idempotency on event ID, not only the redelivery flag |
| Switching `Message<String>` to `Message<OrderDto>` fails | Missing JSON converter/type mapping | Check converter and payload schema |
| Required `@Header` fails because header is absent | Producer omitted header or adapter did not map it | Use `required=false` if appropriate, or fix config/contract |
| `basicAck` reports unknown delivery tag | Wrong channel, double ack, or invalid tag | Ack the right tag on the receiving channel with clear ack ownership |
| Guessing the original producer from queue name alone | A queue can receive from many exchanges/publishers | Use verified event IDs, correlation, and application metadata |

## 13. Reasoning Exercises and Self-Check

### Exercise 1. One routing key, two bindings

Publisher:

```java
rabbitTemplate.convertAndSend(
        "shop.events", "order.created", "orderId=99");
```

Bindings:

```text
shop.events (topic)
  ├── key order.created --> billing.orders
  └── key order.*       --> audit.orders
```

**Question:** What values will the Audit consumer receive for `receivedRoutingKey` and `consumerQueue`?

**Answer:** `receivedRoutingKey = "order.created"`; `consumerQueue = "audit.orders"`. `order.*` is the binding pattern, not the original routing key.

### Exercise 2. Default exchange

A publisher sends `convertAndSend("", "reports.ready", payload)`; the listener reads queue `reports.ready`. Why do the routing key and queue name match?

**Answer:** The default exchange uses an implicit binding matching the **queue name**. This is specific to the default exchange, not because `getConsumerQueue()` always equals `getReceivedRoutingKey()`.

### Exercise 3. Tags and idempotency

A message with `messageId="event-123"` is first delivered with `deliveryTag=7`. After an error, it is redelivered on another channel with `deliveryTag=2`. Which key should detect duplicate events?

**Answer:** Use a **stable business event ID**, such as `event-123` if the system enforces reliable ID generation/validation. `deliveryTag` does not persist across channels and is unfit as an idempotency key.

### Exercise 4. Routing keys in a DLQ

A message originally had routing key `payment.failed`, while the main queue sets `x-dead-letter-routing-key="payments.retry"`. What `receivedRoutingKey` might the DLQ consumer see?

**Answer:** Likely `payments.retry` per the DLX re-routing configuration. If the original `payment.failed` key is needed, preserve it via an explicit metadata/trace contract rather than assuming `receivedRoutingKey` always retains the first publish's value.

### Exercise 5. Two listeners on the same queue

Two instances both use `@RabbitListener(queues = "billing.orders")`. Does every message go to both instances?

**Answer:** No. Consumers on the same queue **compete for deliveries**; the broker sends each delivery to one consumer at a time. To give each branch a copy, use separate queues and appropriate bindings.

### Exercise 6. Distinguishing two headers

The producer explicitly sets:

```java
message.getMessageProperties().setHeader(
        "originalRoutingKey", "order.created");
```

On receipt, the listener reads `AmqpHeaders.RECEIVED_ROUTING_KEY` and the application header `originalRoutingKey`. Must these two values always be equal?

**Answer:** No. Along a normal publish path they may match. After dead-lettering or republishing with a new key, the received routing key can change while the application header stays preserved per app/broker policy. Application headers must also be treated as input data requiring validation.

### Exercise 7. Manual ack

A listener gets `deliveryTag=5` on channel A, yet code calls `basicAck(5, false)` on channel B. What is wrong?

**Answer:** Delivery tags are scoped to a **channel**, so ACKing on another channel is invalid. The broker may close the channel with a protocol error such as unknown delivery tag, depending on tag state on channel B. You must ACK on the exact channel that received the delivery.

## 14. Key Takeaways

- **`receivedRoutingKey` is the routing key reported for the current delivery**; in normal publishing it is the routing key sent by the publisher, **not the binding key** and not the queue name by default.
- **`consumerQueue` is the actual queue being read by the listener container**. It is especially useful when one consumer handles multiple queues, for logging/metrics, or for distinguishing primary queues from retry/DLQ queues.
- `receivedExchange`, `consumerTag`, `deliveryTag`, and `redelivered` describe **receipt/delivery metadata**; never use them as replacements for business event IDs or idempotency keys.
- Use **`MessageProperties` on Spring AMQP `Message`** or **`@Header(AmqpHeaders.*)` / Spring Messaging `Message<T>`** to access metadata at the proper layer.
- **Dead-lettering can change the routing key of subsequent deliveries.** When tracing an event's journey across exchanges and queues, design explicit, verifiable `eventId`, `originalRoutingKey`, and `correlationId` metadata.
- This metadata aids routing diagnostics, consumer acknowledgements, retries, dead-lettering, and system observability; by itself, it **does not guarantee exactly-once processing**, transactions, or message durability.
