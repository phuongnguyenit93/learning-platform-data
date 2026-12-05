# Method-Level and Class-Level @RabbitListener

In Spring AMQP, `@RabbitListener` allows an application to register a consumer to receive messages asynchronously from RabbitMQ without writing a manual `basic.consume` loop. This annotation can be placed **on a method** or **on a class**; although the annotation name is the same, the way Spring selects the handler method differs significantly. When placed on a method, that method itself is the message entry point. When placed on a class, it is typically combined with `@RabbitHandler` on methods so Spring selects the handler based on the **converted payload type**.

This lesson belongs to the **Declarative Listeners** chapter in the **SPRING_AMQP** module. Building on the exchange, queue, binding, and `RabbitTemplate` model, we will configure a listener for order events, test receiving multiple data types, examine payload decoding, and control acknowledgment, concurrency, retry/dead-lettering, and system observability. The goal is to clearly understand when to use method-level vs. class-level listeners, avoid unintentionally registering multiple consumers, and handle messages reliably.

## 1. Two Annotation Placements Create Two Processing Models

| Criterion | `@RabbitListener` on a **method** | `@RabbitListener` on a **class** |
|---|---|---|
| Placement | Directly on the method that receives messages | On a Spring-managed class |
| Invoked handler | The annotated method itself | One of the methods annotated with `@RabbitHandler` |
| Handler selection | Endpoint determines the method upfront | Selects handler based on the **converted payload type** |
| Payload type | Target type can often be inferred from the method parameter, given an appropriate converter | Converter must produce a sufficiently specific payload type **before** Spring selects `@RabbitHandler` |
| Number of consumers/containers | Each listener annotation creates a separate endpoint/container | One endpoint from the class annotation, able to dispatch across multiple handlers |
| Best suited for | A single payload type or a clear processing contract on a queue | A single queue containing multiple payload types that the converter can distinguish |
| Receiving unconverted `org.springframework.amqp.core.Message` | Supported in the method signature | `@RabbitHandler` is intended for converted payloads; if raw `Message` is needed, put `@RabbitListener` on a method |

```mermaid
flowchart TB
    EX["Exchange<br/>learning.events"] --> Q1["Queue learning.orders.q"]
    EX --> Q2["Queue learning.mixed.q"]
    Q1 --> L1["@RabbitListener on method"]
    L1 --> M1["onOrder(String payload)"]
    Q2 --> L2["@RabbitListener on class"]
    L2 --> D{"What type is the<br/>converted payload?"}
    D -->|"String"| H1["@RabbitHandler onText"]
    D -->|"byte[]"| H2["@RabbitHandler onBinary"]
    D -->|"No match"| HD["@RabbitHandler(isDefault=true)"]
```

**Key distinction:** multiple `@RabbitListener` methods reading from **the same queue** become **competing consumers**, not a payload-based dispatch mechanism. If you want Spring to dispatch a message within **one endpoint** to multiple methods based on content type, use `@RabbitListener` at the **class** level combined with `@RabbitHandler`.

## 2. Preparing Spring Boot and Sample Topology

The application needs a running RabbitMQ instance, a successful connection, and the Spring RabbitMQ AMQP 0-9-1 dependency. With **Spring Boot 3.x**, the typical dependency is:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

With **Spring Boot 4.x**, use the corresponding RabbitMQ AMQP 0-9-1 starter (`spring-boot-starter-rabbitmq`). Do not mistakenly use the AMQP 1.0 starter for this `RabbitTemplate`/`@RabbitListener` practice.

```yaml
# application.yml — local development environment illustration
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
```

The default `guest` account is usually restricted by RabbitMQ to loopback connections only. Production environments should use dedicated accounts, secrets, least-privilege permissions, and TLS when needed.

We declare **one direct exchange and two separate queues** so we can run the method-level and class-level examples simultaneously without competing for deliveries:

```java
package com.example.listeners;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ListenerTopology {
    public static final String EXCHANGE = "learning.events";
    public static final String ORDER_QUEUE = "learning.orders.q";
    public static final String MIXED_QUEUE = "learning.mixed.q";
    public static final String ORDER_KEY = "order.created";
    public static final String MIXED_KEY = "demo.mixed";

    @Bean
    DirectExchange learningExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue orderQueue() {
        return new Queue(ORDER_QUEUE, true);
    }

    @Bean
    Queue mixedQueue() {
        return new Queue(MIXED_QUEUE, true);
    }

    @Bean
    Binding orderBinding(Queue orderQueue,
                         DirectExchange learningExchange) {
        return BindingBuilder.bind(orderQueue)
                .to(learningExchange).with(ORDER_KEY);
    }

    @Bean
    Binding mixedBinding(Queue mixedQueue,
                         DirectExchange learningExchange) {
        return BindingBuilder.bind(mixedQueue)
                .to(learningExchange).with(MIXED_KEY);
    }
}
```

In a Spring Boot application with Spring AMQP auto-configuration and an appropriate `RabbitAdmin`, `Exchange`, `Queue`, and `Binding` beans can be declared on the broker once a connection is established. Creating Java beans **does not guarantee on its own** that the topology exists on RabbitMQ. If a resource with the same name already exists with different attributes, the broker may reject it with `PRECONDITION_FAILED`.

## 3. Placing @RabbitListener on a Method

This is the most common approach: define a Spring bean and a method that receives payloads from a specific queue.

```java
package com.example.listeners;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedConsumer {

    @RabbitListener(
            id = "orderCreatedListener",
            queues = ListenerTopology.ORDER_QUEUE,
            concurrency = "1")
    public void onOrderCreated(
            String payload,
            @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {
        System.out.println("Received key=" + routingKey
                + ", payload=" + payload);
        // Real application: validate, process idempotently, and commit business state.
    }
}
```

**Meaning:**

1. `@Component` causes Spring to register the class as a bean; listener annotations only work when `@RabbitListener` processing infrastructure is enabled.
2. `queues` is the **queue name** to subscribe to, not the exchange. Messages only reach the queue if the broker has the matching topology/binding.
3. `id` identifies the listener endpoint for management and inspection in `RabbitListenerEndpointRegistry`.
4. `concurrency="1"` specifies one consumer in this endpoint's container, and does not lock the queue broker-wide. Another process can still register a consumer on the same queue.
5. The `String payload` parameter receives the body after the message conversion step. `@Header(AmqpHeaders.RECEIVED_ROUTING_KEY)` retrieves the delivery's routing key from Spring metadata.

To test, the publisher sends:

```java
package com.example.listeners;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class DemoPublisher {
    private final RabbitTemplate rabbitTemplate;

    public DemoPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendTextOrder() {
        rabbitTemplate.convertAndSend(
                ListenerTopology.EXCHANGE,
                ListenerTopology.ORDER_KEY,
                "orderId=1001;status=CREATED");
    }
}
```

Once the exchange and binding exist, the `learning.orders.q` queue receives the message, and `onOrderCreated` is invoked. If the consumer is stopped, messages can remain in the `ready` state in the queue for later processing. When the listener completes successfully, the listener container handles the ACK according to its configuration, typically `AcknowledgeMode.AUTO`.

### 3.1. What Parameters Can a Listener Method Accept?

Not just `String`. Spring AMQP supports several special parameter types:

| Parameter | When to Use |
|---|---|
| `@Payload OrderEvent event` | Receive a DTO after conversion, validate schema, or use `@Valid` if a suitable validator is configured. |
| `@Header("eventId") String eventId` | Read a custom header; you can set `required=false` if the header is optional. |
| `@Headers Map<String,Object> headers` | Read multiple headers, then validate required types/values. |
| `org.springframework.amqp.core.Message raw` | Need the raw byte body and full `MessageProperties`. |
| `org.springframework.amqp.core.MessageProperties properties` | Need received metadata such as `receivedRoutingKey`, `deliveryTag`, `redelivered`. |
| `com.rabbitmq.client.Channel channel` | Need manual ACK/NACK on the exact channel or channel-level operations. |
| `org.springframework.messaging.Message<?> converted` | Need the message after passing through the Spring Messaging conversion layer. |

Example reading payload and an optional header:

```java
@RabbitListener(queues = "learning.orders.q")
public void inspect(
        String payload,
        @Header(name = "eventId", required = false) String eventId) {
    System.out.println("eventId=" + eventId + ", body=" + payload);
}
```

**This `inspect` snippet is an alternative**, not meant to be registered alongside `OrderCreatedConsumer` if your goal is for **both to receive every message**. When both read from the same queue, RabbitMQ distributes deliveries between them rather than broadcasting a copy to each method.

### 3.2. Enabling Annotation-Driven Listeners

In Spring Boot with the Spring AMQP starter, the listener mechanism is auto-configured when conditions match. When configuring Spring Framework/AMQP manually, you can enable it with:

```java
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class RabbitListenerConfig {
}
```

The infrastructure uses a `RabbitListenerContainerFactory` to create a listener container for each endpoint. By convention, the default factory is named `rabbitListenerContainerFactory`; you can specify a different bean via the `containerFactory` attribute of `@RabbitListener`.

## 4. Placing @RabbitListener on a Class with Multiple @RabbitHandler Methods

When a queue holds messages with **multiple payload types** and Spring can convert them into different Java types, you can place `@RabbitListener` **once on the class** and place `@RabbitHandler` on the receiving methods. Spring creates **one endpoint/listener container** for the class and picks the handler after the converter transforms the message into a payload.

In the earlier example, `learning.mixed.q` is reserved for the class-level listener. We use two data types that `SimpleMessageConverter` normally distinguishes: **text/plain → `String`** and **binary/octet-stream → `byte[]`**.

```java
package com.example.listeners;

import org.springframework.amqp.rabbit.annotation.RabbitHandler;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
@RabbitListener(
        id = "mixedPayloadListener",
        queues = ListenerTopology.MIXED_QUEUE)
public class MixedPayloadConsumer {

    @RabbitHandler
    public void onText(
            String payload,
            @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {
        System.out.println("TEXT key=" + routingKey + ": " + payload);
    }

    @RabbitHandler
    public void onBinary(byte[] payload) {
        System.out.println("BINARY length=" + payload.length);
    }

    @RabbitHandler(isDefault = true)
    public void onOther(Object payload) {
        // Fallback branch illustration only. A real system must have
        // an invalid-message handling mechanism: controlled logging, DLQ, alerts, etc.
        System.err.println("Unsupported payload type: "
                + payload.getClass().getName());
    }
}
```

**Handler selection mechanism:**

1. The container of the class-level `@RabbitListener` receives a message from `learning.mixed.q`.
2. `MessageConverter` processes the body + content type/type headers to produce **one Java payload**.
3. Spring looks for a `@RabbitHandler` whose payload parameter matches the **actual converted type**.
4. If no handler matches and `@RabbitHandler(isDefault = true)` is present, the default handler is invoked.
5. If multiple handlers match equally without a **single unique handler** being resolvable, or if no handler matches and there is no fallback, dispatching fails and enters the listener container's error handling flow.

Each handler must have **one identifiable payload parameter**, meaning an unannotated parameter or one annotated with `@Payload`. Other parameters like `@Header` are not primary criteria for handler selection. There should be **at most one default handler**.

### 4.1. Publishing Two Payload Types to the Same Queue

Add two methods to `DemoPublisher` or use `RabbitTemplate` directly:

```java
// A String is typically converted to text/plain by SimpleMessageConverter.
rabbitTemplate.convertAndSend(
        ListenerTopology.EXCHANGE,
        ListenerTopology.MIXED_KEY,
        "Hello from String");

// byte[] is typically kept as bytes with a binary content type.
rabbitTemplate.convertAndSend(
        ListenerTopology.EXCHANGE,
        ListenerTopology.MIXED_KEY,
        new byte[] { 1, 2, 3, 4 });
```

Both publications use the **same exchange/routing key**, so they land in the **same queue**. However, after conversion, the first payload is a `String` and the second is a `byte[]`; Spring invokes `onText` or `onBinary` respectively. **The broker does not invoke a specific method**: RabbitMQ only routes to the queue, while Spring dispatches based on the payload type.

```mermaid
sequenceDiagram
    participant Pub as RabbitTemplate
    participant MQ as RabbitMQ
    participant C as @RabbitListener on class
    participant Conv as MessageConverter
    Pub->>MQ: String "Hello" (text/plain)
    MQ->>C: delivery
    C->>Conv: Convert body to String
    Conv-->>C: String
    C->>C: @RabbitHandler onText(String)
    Pub->>MQ: byte[] (application/octet-stream)
    MQ->>C: delivery
    C->>Conv: Keep body as byte[]
    Conv-->>C: byte[]
    C->>C: @RabbitHandler onBinary(byte[])
```

In this example, `onOther(Object)` only logs for easy observation. In production, **do not silently ACK and discard unknown messages** like this: define a fallback policy (raise an error, route to DLQ, store samples for inspection, or reject without requeue) so business data is not lost.

### 4.2. Multiple `@RabbitHandler` Methods Do Not Mean Event-Based Routing

Suppose you write:

```java
@RabbitListener(queues = "learning.mixed.q")
public class IncorrectMultiHandler {
    @RabbitHandler
    public void created(String payload) { /* ... */ }

    @RabbitHandler
    public void cancelled(String payload) { /* ... */ }
}
```

**This declaration is invalid for dispatch logic**: both handlers accept `String`, so Spring cannot decide between `order.created` and `order.cancelled` based on routing key. It **does not use method names**, event names inside JSON, or routing key values to distinguish between two `@RabbitHandler` methods of the same type.

To fix this, choose one of two options:

- **Option A — single String handler:** one `@RabbitHandler` receives the payload, and the application reads `eventType`/routing key and forwards to the corresponding business service.
- **Option B — distinct DTOs:** the converter produces `OrderCreatedEvent` or `OrderCancelledEvent` specifically, and two `@RabbitHandler` methods accept those two classes. This is **Java type-based** dispatch, not key-based.

As a codebase grows to have more event types and dispatch depends heavily on routing keys, **multiple queues with explicit bindings** or **a single listener reading an event envelope** is usually simpler than forcing class-level handlers to infer intent from string payloads.

## 5. Class-Level Listeners and JSON DTOs: Key Converter Considerations

With JSON, extra care is required. A JSON `byte[]` like `{"orderId":1001}` does not automatically become `OrderCreatedEvent` just because the class has a `@RabbitHandler void created(OrderCreatedEvent event)` method. Spring needs a `MessageConverter` capable of determining the Java type **before selecting the handler**.

In a method-level listener, the JSON converter can often **infer the target type from the method parameter**. In a class-level multi-method listener, that cannot work the same way because **the method has not been selected yet** at conversion time. The converter needs another way to identify the type, such as trusted type metadata, configured class mappings, or an envelope/schema discriminator paired with a custom converter.

Example class-level structure to use **only after configuring an appropriate converter**:

```java
@Component
@RabbitListener(queues = "learning.orders.json.q")
public class TypedOrderEventsConsumer {

    @RabbitHandler
    public void created(OrderCreatedEvent event) {
        // Handle order created event.
    }

    @RabbitHandler
    public void cancelled(OrderCancelledEvent event) {
        // Handle order cancelled event.
    }
}
```

`OrderCreatedEvent`, `OrderCancelledEvent`, and the `learning.orders.json.q` queue here are **illustrative types/resources**: you must define the DTOs, create the queue/binding, and configure the converter before this can run. This code **is not sufficient on its own** to receive two JSON types just via annotations.

Depending on the Spring AMQP version, the Jackson-based JSON converter is named differently (for instance, `Jackson2JsonMessageConverter` in many Spring AMQP 3.x projects; `JacksonJsonMessageConverter` in newer lines). Do not blindly copy converter code across major versions without checking the API for your current version.

**Security:** if a converter relies on type headers supplied by the publisher (such as type-id), restrict the allowed packages/classes for deserialization and never trust type headers from untrusted sources. JSON payloads should also undergo schema and content validation after conversion. An unknown type, malformed JSON, or invalid type header can fail at conversion **before** your handler is ever called.

### 5.1. `@RabbitHandler(isDefault = true)` Does Not Rescue Conversion Errors

The fallback only handles cases where **a Java payload was produced after conversion** but did not match the primary handlers. If the converter throws an exception while reading bytes (corrupt JSON, invalid type header, deserialization failure), Spring handles the error in the listener container/error handler and **does not invoke the fallback**. Therefore, monitor conversion failures separately and configure appropriate reject/DLQ policies.

This is a fundamental difference from a method-level listener accepting a raw `org.springframework.amqp.core.Message`: when receiving a raw message, the application can inspect bytes/content type before attempting any deserialization.

## 6. `@RabbitListener` on Multiple Methods of the Same Class

Spring also allows a single class to have **multiple methods, each with its own `@RabbitListener`**, for example:

```java
@Component
public class TwoIndependentListeners {

    @RabbitListener(
            id = "ordersQueueEndpoint",
            queues = "learning.orders.q")
    public void onOrder(String payload) { /* ... */ }

    @RabbitListener(
            id = "auditQueueEndpoint",
            queues = "learning.audit.q")
    public void onAudit(String payload) { /* ... */ }
}
```

Here there are **two independent endpoints/listener containers**, not a class-level multi-method dispatcher. The `learning.audit.q` queue must be created and bound appropriately (this example only illustrates syntax).

If both methods specify `queues="learning.orders.q"`, they **compete** for messages from the same queue. Do not use this pattern when you want "both methods to process every message"; RabbitMQ delivers a given message to only one consumer at a time on the same queue. To have two processing groups receive the same event, create **two queues** bound to the same exchange, or design a fanout/topic topology as needed.

| Declaration Style | Typical Number of Endpoints | How Processing Logic Is Selected |
|---|---|---|
| Two methods each with `@RabbitListener` | Two independent endpoints | Broker routes delivery to a consumer; that endpoint's method runs |
| One `@RabbitListener` on class + two `@RabbitHandler` | One shared endpoint | Spring selects handler by converted payload type |
| One `@RabbitListener` method with `switch(eventType)` | One endpoint | Application explicitly dispatches by event type/routing key |

If you want different handlers to run **by routing key** while keeping a single listener container, reading `AmqpHeaders.RECEIVED_ROUTING_KEY` inside a single method-level listener can be clearer than creating multiple handlers that all take `String`.

## 7. Selecting Queues and Declaring Topology Directly on Annotations

The `queues` attribute of `@RabbitListener` specifies queue names **that already exist or will be declared by another mechanism**. When you want to describe a queue right next to the listener, Spring AMQP also supports `queuesToDeclare` and `bindings`.

| Attribute | Function | When to Use |
|---|---|---|
| `queues = "learning.orders.q"` | Subscribe to a specifically named queue. | Topology managed via Spring beans or separate provisioning. |
| `queues = {"q1", "q2"}` | One endpoint subscribes to multiple queues. | One method handles a shared schema without needing broker-level queue dispatch. |
| `queuesToDeclare = @Queue(...)` | Declares a queue described directly on the annotation. | Demos or simple topologies; ensure you understand how default exchange/binding works. |
| `bindings = @QueueBinding(...)` | Declares queue, exchange, and binding alongside the listener. | When you want a complete route defined right at the consumer site. |
| `containerFactory` | Selects a listener container factory with desired settings. | When custom connection factory, conversion, retry, or prefetch is needed. |

Example of **one endpoint with topology placed directly on the method**:

```java
package com.example.listeners;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.annotation.QueueBinding;
import org.springframework.amqp.rabbit.annotation.Queue;
import org.springframework.amqp.rabbit.annotation.Exchange;
import org.springframework.stereotype.Component;

@Component
public class DeclaredOrderConsumer {

    @RabbitListener(
            bindings = @QueueBinding(
                    value = @Queue(value = "learning.declared.orders.q",
                                   durable = "true"),
                    exchange = @Exchange(value = "learning.declared.events",
                                         type = "direct",
                                         durable = "true"),
                    key = "order.created"))
    public void receive(String payload) {
        System.out.println("Inline declaration received: " + payload);
    }
}
```

**Import note:** `org.springframework.amqp.rabbit.annotation.Queue` is the annotation describing a queue, **distinct** from `org.springframework.amqp.core.Queue`, which is a Spring bean. Likewise, `@Exchange` and `@QueueBinding` here are **annotations**. The snippet above is a standalone example, **not** a request to add the same queue names to the topology from Section 2.

If you only need a queue and routing via RabbitMQ's **default exchange**:

```java
@RabbitListener(
        queuesToDeclare = @Queue(
                value = "learning.default.exchange.q",
                durable = "true"))
public void consume(String payload) {
    System.out.println(payload);
}
```

When publishing via the empty-named default exchange `""`, the routing key is the **queue name** `learning.default.exchange.q`. Configuring `queuesToDeclare` does not automatically create a binding to a custom exchange like `learning.events`; for that route, add `@QueueBinding` or a corresponding binding bean.

**Avoid randomly mixing multiple declaration sources for the same resource:** Spring beans, listener annotations, and infrastructure scripts can all issue declare commands. RabbitMQ requires queues/exchanges with the same name to have equivalent properties; differing `durable`, queue type, or arguments can trigger `PRECONDITION_FAILED`. For production, maintain a unified topology management strategy with clear permissions.

## 8. Configuring Listener Containers: Concurrency, Startup, ACK, and Factory

The annotation only describes the endpoint; the actual listener container is created by a `RabbitListenerContainerFactory`. In Spring AMQP, the two common container types are:

- `SimpleRabbitListenerContainerFactory` → creates `SimpleMessageListenerContainer`.
- `DirectRabbitListenerContainerFactory` → creates `DirectMessageListenerContainer`.

The two types differ in threading model and how they interpret concurrency. To get started with a single listener, Spring Boot's defaults are usually enough. When you need custom prefetch, ACK modes, or isolated queue groups, create a dedicated factory.

```java
package com.example.listeners;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ListenerContainerConfig {

    @Bean("ordersListenerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

To use this factory on **an endpoint**:

```java
@RabbitListener(
        id = "orderProcessingEndpoint",
        queues = "learning.orders.q",
        containerFactory = "ordersListenerFactory",
        concurrency = "2-4")
public void process(String payload) {
    // Process and commit business logic before the method completes.
}
```

`concurrency="2-4"` applies to **simple containers**: scaling from 2 to 4 consumers dynamically; it **overrides** the factory's corresponding concurrency setting for this endpoint. With a **direct container**, the concurrency value represents the number of consumers **per queue** and only accepts a single integer, not a range string like `"2-4"`. Therefore, choose values matching the **exact container type** rather than copying blindly. The method above is also an alternative to previous endpoints on the same queue—do not register it alongside older examples if testing handlers individually.

### 8.1. How Do AUTO, MANUAL, and NONE Differ?

| Ack Mode | Principle | Key Things to Remember |
|---|---|---|
| `AUTO` | The container normally ACKs when the listener succeeds; on failure, the container applies the configured reject/requeue policy. | **Not** RabbitMQ `autoAck=true`; real broker acknowledgements are still used. |
| `MANUAL` | Handler code explicitly invokes `basicAck` or `basicNack`/`basicReject` on the right channel. | Must handle every success/failure path to avoid leaving messages unacked indefinitely. |
| `NONE` | Uses broker-level no-ack/auto-ack: deliveries are considered acknowledged as soon as they are sent. | Risks losing messages if a consumer dies before finishing processing. |

Example of **method-level manual acknowledgement**:

```java
package com.example.listeners;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class ManualAckConsumer {

    @RabbitListener(
            queues = "learning.manual.ack.q",
            ackMode = "MANUAL")
    public void receive(
            String payload,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {
        try {
            processBusiness(payload);
        } catch (IllegalArgumentException invalidMessage) {
            // Example non-retryable error: tell broker not to requeue.
            channel.basicReject(tag, false);
            return;
        } catch (Exception transientFailure) {
            // Must limit retries and configure a DLQ to avoid infinite loops.
            channel.basicNack(tag, false, true);
            return;
        }
        // Only ACK after business processing and commit succeed.
        // Place outside the business try/catch so ACK I/O errors do not trigger NACK.
        channel.basicAck(tag, false);
    }

    private void processBusiness(String payload) {
        // Replace with a business service; illustration without real DB impact.
        if (payload.isBlank()) {
            throw new IllegalArgumentException("Empty payload");
        }
    }
}
```

The `learning.manual.ack.q` queue in this example must be declared before running. `basicAck(tag, false)` confirms a single delivery; `basicNack(tag, false, true)` requests a requeue; `basicReject(tag, false)` rejects without requeuing (messages can route to a DLX if configured). `deliveryTag` is valid **on the receiving channel**, not as a global ID or event ID.

This example illustrates the concept. In real production systems, avoid catching overly broad exceptions that mask root causes, handle failures when the ACK/NACK call itself fails, cap retry counts, separate permanent errors from transient ones, and enforce idempotency. If business state commits to the DB but the connection drops before ACK, RabbitMQ may redeliver the message; ACK alone does not guarantee exactly-once processing.

### 8.2. Retry and Dead-Letter Policies Do Not Arise Automatically from Annotations

When a listener throws an exception under `AUTO`, the container applies its configured error handler, requeue, and retry behavior. If `defaultRequeueRejected=true` (often the default) and errors remain unhandled, messages can be requeued repeatedly, causing a hot loop. Building a reliable flow requires:

1. Classifying retryable errors vs. unprocessable data errors.
2. Capping retry attempts with reasonable backoff.
3. Setting up a DLX/DLQ or failure route when recovery is impossible.
4. Recording logs/metrics by `eventId`, queue, consumer, and attempt count.
5. Applying idempotency when processing touches a database or external APIs.

Class-level or method-level `@RabbitListener` **does not enable** these retry/DLQ policies automatically. Those policies belong to the container factory, error handler, and RabbitMQ topology.

## 9. Managing Listener Endpoints and Observing Running Applications

Using the `id` of `@RabbitListener`, you can look up the corresponding container in `RabbitListenerEndpointRegistry`. This is useful when pausing a listener for maintenance, controlling startup order, or inspecting container status.

```java
package com.example.listeners;

import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Component;

@Component
public class ListenerOperations {
    private final RabbitListenerEndpointRegistry registry;

    public ListenerOperations(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void stopOrderListener() {
        var container = registry.getListenerContainer("orderCreatedListener");
        if (container != null) {
            container.stop();
        }
    }

    public void startOrderListener() {
        var container = registry.getListenerContainer("orderCreatedListener");
        if (container != null) {
            container.start();
        }
    }
}
```

**Note:** stopping a listener only **stops receiving new deliveries from the queue** (and takes time to finish/cancel in-flight deliveries per container configuration); it does not delete the queue or purge messages waiting on the broker. This is an operational action with real impact; production apps require access controls and coordination when pausing/resuming.

If you do not want an endpoint to start immediately at application startup, you can set:

```java
@RabbitListener(
        id = "controlledOrderListener",
        queues = "learning.orders.q",
        autoStartup = "false")
public void handle(String payload) {
    // Only runs after the corresponding container is started.
}
```

This is an **alternative endpoint** to the previous examples registered on the same queue. When `registry.getListenerContainer("controlledOrderListener").start()` is called, the container begins registering its consumer. Setting `autoStartup=false` does not guarantee **no other consumers** exist on the queue if another endpoint or replica is active.

### 9.1. What Should Be Observed

| Metric / Info Group | Purpose |
|---|---|
| Listener ID, queue name, consumer tag, container state | Identify which endpoint is active and which queue it is reading from. |
| `messages_ready`, `messages_unacknowledged`, consumer count | Distinguish backlog, delivered-but-unacked messages, and active consumer count. |
| Deliver/ack/nack/redelivery rates | Detect slow processing, retry loops, and connection drops. |
| Conversion/dispatch exceptions | Separate malformed schemas, unmatched handlers, and business errors. |
| DLQ depth and dead-lettered message count | Confirm whether unprocessable messages are routed to the failure path. |
| Tracing/correlation ID or `eventId` | Correlate publisher/consumer logs and investigate redelivered messages. |

Do not log full message bodies, personal data, or all headers in production. Use an allowlist of approved fields, mask sensitive values, and retain `eventId`/queue/routing key for reconciliation.

## 10. Common Pitfalls with Method-Level and Class-Level `@RabbitListener`

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No method is invoked | Class is not a Spring bean, annotation infrastructure is not enabled, or container has not started. | Check `@Component`, component scan, `@EnableRabbit`/Boot auto-configuration, `autoStartup`, and listener ID. |
| Listener reports queue does not exist | Wrong `queues` name, queue not provisioned, or wrong virtual host. | Check `RabbitAdmin`, broker/vhost, queue name, and user permissions. |
| A message runs only one of two method-level listeners | Two endpoints consume the same queue and act as **competing consumers**. | Use two queues if both groups need copies, or use a single processing/dispatch method. |
| `@RabbitListener` on class, but `@RabbitHandler` does not run | Converter produced a different type than handlers expect, no matching handler, or conversion failed. | Check content type/type mapping, converter, and consider `@RabbitHandler(isDefault=true)` if appropriate. |
| Two `@RabbitHandler` methods both take `String` causing dispatch failure | Spring does not pick by routing key/method name, so multiple handlers match the type. | Keep only one String handler, or switch to distinct DTO classes with a proper converter. |
| JSON arrives as `byte[]` instead of reaching DTO handler | JSON converter not configured, or class-level lacks sufficient type metadata to select DTO. | Configure converter/schema mapping; do not expect Spring to guess multiple DTOs by method. |
| Class-level fallback handler does not receive malformed JSON | Converter fails **before** producing a Java payload. | Monitor conversion errors and configure error handler/DLQ; fallback does not replace error policy. |
| `@RabbitListener(concurrency="2-4")` fails or behaves unexpectedly | Using a direct container, which does not parse range syntax like a simple container. | Check container type; for direct containers, use an integer for consumers-per-queue. |
| Messages loop endlessly in the queue | Listener throws exceptions and container continuously requeues without a retry limit. | Classify errors, limit retries, configure `defaultRequeueRejected`, and set up a DLQ. |
| `messages_unacknowledged` climbs continuously | Manual ACK missed a branch, or consumer is blocked. | Verify ACK/NACK on the right channel, processing latency, and connection health. |
| DB updated twice even though previous delivery was ACKed | DB committed, then ACK was lost on connection failure; broker redelivered. | Use business IDs and idempotent transactions; do not treat ACK as exactly-once. |
| Message published to the right exchange, but listener does not receive it | Wrong binding/routing key, message routed elsewhere, or consumer not active. | Check bindings, queue ready/unacked counts, consumer count, and publisher returns. |

A helpful diagnostic rule: first verify **whether the message reached the queue**, then check **whether the listener container has active consumers**, and finally inspect **conversion/dispatch/ACK**. If the publisher sends to an exchange with no matching binding, changing `@RabbitHandler` will never fix broker routing.

## 11. Hands-On Practice

**Exercise 1 — A method-level endpoint.** Use `ListenerTopology` and `OrderCreatedConsumer` from Sections 2–3. Publish three strings `orderId=1001`, `orderId=1002`, and `orderId=1003` with routing key `order.created`. Verify `onOrderCreated` receives all messages and inspect `AmqpHeaders.RECEIVED_ROUTING_KEY` in the logs.

**Exercise 2 — A class-level endpoint with two payload types.** Use `MixedPayloadConsumer`, publish a `String` and a `byte[]` using the same routing key `demo.mixed`. Predict which handler runs. Change the content type or converter in a test environment to observe the impact on the **converted payload type**.

**Exercise 3 — Simulating an ambiguous handler.** Define two `@RabbitHandler` methods both accepting `String` inside a class-level listener **in a test environment only**. Observe the dispatch/initialization error depending on the handler resolution behavior. Fix it using a single String handler or two distinct DTO types; explain why the routing key does not automatically select the handler.

**Exercise 4 — Multi-method with JSON.** Define two DTOs `OrderCreatedEvent` and `OrderCancelledEvent`. Configure a JSON converter supporting trusted type mapping, send both event types with complete type information, and verify the class-level `@RabbitHandler` invokes the right method. Send a schema-invalid payload and compare a **conversion** error against a **no matching handler** error.

**Exercise 5 — Two method-level listeners on the same queue.** Register two separate methods listening to `learning.orders.q`, each logging its endpoint name. Publish multiple messages and observe how deliveries are split. Then switch to two queues with bindings so both groups receive their own events. Do not infer from the first few messages that RabbitMQ guarantees a fixed round-robin schedule under all conditions.

**Exercise 6 — Inline binding.** Use `@QueueBinding` to declare a new queue `learning.declared.orders.q`, exchange `learning.declared.events`, and key `order.created`. Publish one message with the matching key and one with a mismatched key; verify the queue receives according to the binding, not because the annotation sits on a method.

**Exercise 7 — ACK, redelivery, and idempotency.** Using the manual ACK listener in Section 8, process an event with a stable `eventId` and simulate a consumer disconnect before `basicAck`. Observe how the broker can redeliver the message, then use an idempotency table or unique key in a test DB so business logic is not applied twice.

**Exercise 8 — Lifecycle and metrics.** Set `autoStartup=false` on a dedicated endpoint, inspect its state in `RabbitListenerEndpointRegistry`, then `start()` and `stop()` it. Observe consumer count, `messages_ready`, and `messages_unacknowledged` in the RabbitMQ Management UI.

## 12. Self-Assessment

1. **What does `@RabbitListener` on a method mean?** Spring creates an endpoint for that method and invokes it when messages arrive from the configured queue.
2. **Does `@RabbitListener` on a class automatically call every method?** No. It usually requires `@RabbitHandler` to dispatch based on the converted payload type.
3. **If two `@RabbitHandler` methods accept `String`, will Spring choose based on the routing key?** No. There must be a single handler for that type, or you must dispatch manually by event/routing key.
4. **At the class level, can the JSON converter infer DTO types from each handler like at the method level?** Not in the same way, because the payload must be converted before the handler is chosen.
5. **Will `@RabbitHandler(isDefault=true)` always receive malformed JSON?** No. If the converter fails before producing a payload, the fallback does not run.
6. **Do two `@RabbitListener` methods on the same queue make both receive a copy of each message?** No. They compete for deliveries on the same queue.
7. **Does `@RabbitListener(queues=...)` automatically create the exchange and binding?** No. To declare them alongside the listener, use `bindings=@QueueBinding(...)` or topology beans.
8. **Does `concurrency="2-4"` mean the same thing on simple and direct containers?** No. Direct containers use an integer for consumers-per-queue.
9. **Is `AcknowledgeMode.AUTO` the same as broker no-ack?** No. The container normally ACKs after the listener succeeds; `NONE` is the mode that requires no consumer ACK.
10. **Can a manual `deliveryTag` be ACKed on a different channel?** No. A delivery tag belongs to the receiving channel and must be ACKed/NACKed on that exact channel.
11. **Does stopping a container delete the queue?** Not just from stopping the container; the queue has its own lifecycle based on broker properties.
12. **Does a listener completing execution guarantee exactly-once business processing?** No. If a connection drops around the ACK, redelivery can still occur; idempotency is required.

**Key takeaway:** `@RabbitListener` **on a method** suits a single defined processing flow and can accept raw messages or converted payloads. `@RabbitListener` **on a class** pairs with `@RabbitHandler` to select handlers by **converted payload type**, not routing key. In both cases, RabbitMQ still routes via **exchange → binding → queue**, while Spring manages the **listener container, conversion, dispatch, ACK, and consumer lifecycle**. Separating these layers clearly is the foundation for building retries, DLQs, and reliable asynchronous messaging.

### References

- Spring AMQP — [Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html).
- Spring AMQP — [Multi-method Listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/method-selection.html).
- Spring AMQP — [Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html).
- Spring AMQP — [Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html).
- Spring AMQP — [Annotated Endpoint Method Signature](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable-signature.html).
- RabbitMQ — [Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).
