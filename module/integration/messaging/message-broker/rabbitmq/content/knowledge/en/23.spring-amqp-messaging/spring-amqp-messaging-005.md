# `@RabbitListener`, `@RabbitHandler`, and Input Data Mapping

## 1. Scenario and Objectives

When building asynchronous messaging systems with RabbitMQ, the publisher sends data as an AMQP message containing a `body`, `properties`, and `headers`. A Java consumer needs to turn those received bytes into data that business methods understand. With **Spring AMQP**, we typically use `@RabbitListener` to receive messages, `MessageConverter` to convert the payload, and—when a single listener handles multiple data types—`@RabbitHandler` to dispatch to the matching method.

For example, `Order Service` emits two events, `OrderCreated` and `OrderCancelled`; a consumer tracking order lifecycle needs to process them using two distinct methods. If one only thinks of `@RabbitListener` as "reading a queue," it is easy to confuse handler selection with broker routing or configure JSON converters inconsistently across services.

This lesson belongs to the **Messaging with Spring AMQP** chapter in the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. This knowledge connects directly to exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, and safe operations covered in the module objectives.

After this lesson, you can:

1. Use `@RabbitListener` at both **method** and **class** levels, and distinguish the role of `@RabbitHandler`.
2. Map `body`, routing key, and AMQP headers into Java parameters via `@Payload`, `@Header`, and `Message` types.
3. Configure a JSON converter to receive DTOs/records instead of raw byte arrays or JSON strings.
4. Understand handler dispatch based on the **converted payload type**, without confusing it with RabbitMQ routing keys.
5. Properly handle missing type headers, invalid schema payloads, converter errors, retries, and acknowledgements.

## 2. Path of a Message to a Listener Method

```mermaid
flowchart LR
    P[Publisher<br/>RabbitTemplate] -->|exchange + routing key| X{{RabbitMQ exchange}}
    X -->|binding| Q[(Queue)]
    Q --> LC[Spring listener container]
    LC --> M[AMQP Message<br/>body + properties + headers]
    M --> CV[MessageConverter]
    CV --> PL[Java payload]
    PL --> HM{Select handler}
    HM --> A[@RabbitListener method]
    HM --> B[@RabbitHandler method]
```

On the publisher side, `RabbitTemplate.convertAndSend(...)` typically performs two tasks: converting a Java object into an AMQP message via a converter, then sending it to an exchange with a routing key. **The broker uses exchanges and bindings to route messages into queues**; the broker knows nothing about the application's `@RabbitListener` or `@RabbitHandler`.

On the consumer side, a **listener container** (for example, `SimpleRabbitListenerContainerFactory` creating a `SimpleMessageListenerContainer`) receives deliveries, manages acknowledgements, and hands messages to the listener adapter. The converter and `argument resolver` turn the message into Java values. When `@RabbitListener` is placed on a class, Spring then looks for a `@RabbitHandler` matching the **payload type**.

| Component | Responsibility | Not Responsible For |
| --- | --- | --- |
| RabbitMQ exchange/binding | Selects target queues based on exchange, routing key, and binding. | Choosing a Java method. |
| `@RabbitListener` | Declares a consumption endpoint and connects it to a listener container. | Automatically creating full exchanges/bindings when specifying only `queues`. |
| `MessageConverter` | Converts payloads between bytes/text/JSON and Java objects as configured. | Guaranteeing JSON contents satisfy business validity. |
| `@RabbitHandler` | Selects a method in a class-level listener based on the converted payload type. | Replacing RabbitMQ routing mechanisms. |
| Listener container | Manages consumers, callback threads, prefetch, and ack/reject per config. | Guaranteeing exactly-once processing in the business system. |

## 3. How Method-Level and Class-Level `@RabbitListener` Differ

### 3.1. Method-Level: One Endpoint with One Clear Handler

```java
@Component
public class OrderCreatedListener {

    @RabbitListener(queues = "orders.created.q")
    public void onCreated(OrderCreated event) {
        System.out.println("Created order: " + event.orderId());
    }
}
```

This is the most common pattern: when queue `orders.created.q` has a delivery, the listener container invokes `onCreated` after the converter and argument resolver prepare the parameters. `OrderCreated` is the DTO/record shown in the full example later.

Typically, a method-level listener has **a single explicit target payload type**, helping the framework infer the type to deserialize from JSON even when the producer omits full class metadata, depending on the converter and configuration. Adding `@RabbitHandler` onto a method-level listener is unnecessary.

### 3.2. Class-Level: Multiple `@RabbitHandler`s on the Same Endpoint

```java
@Component
@RabbitListener(queues = "orders.lifecycle.q")
public class OrderLifecycleListener {

    @RabbitHandler
    public void onCreated(OrderCreated event) {
        System.out.println("Created: " + event.orderId());
    }

    @RabbitHandler
    public void onCancelled(OrderCancelled event) {
        System.out.println("Cancelled: " + event.orderId());
    }
}
```

Spring registers **a single listener endpoint** for the class and picks one of the `@RabbitHandler` methods based on the converted payload type. The types must be distinguishable: `OrderCreated` and `OrderCancelled` are two distinct Java types. If multiple handlers match or none match, dispatching can fail; you can declare a default handler, shown in Section 7.

> Important warning: two independent methods both annotated with `@RabbitListener(queues = "orders.lifecycle.q")` create **two competing consumers** on the same queue—it does not mean RabbitMQ classifies events and sends each type to its matching method. Use class-level `@RabbitListener` combined with `@RabbitHandler` when one endpoint needs to dispatch by payload type.

### Quick Comparison

| Criterion | Method-level `@RabbitListener` | Class-level `@RabbitListener` + `@RabbitHandler` |
| --- | --- | --- |
| Number of handlers | One method per endpoint. | Multiple methods sharing one endpoint. |
| Handler selection | Method is fixed when registering the endpoint. | Selected based on converted payload type. |
| JSON type inference | Usually straightforward since the method declares a target parameter type. | Requires special attention to type metadata / type mapping from the producer. |
| Best suited when | Queue carries a single message/schema type with a simple handler. | One queue carries multiple event types with distinct DTOs. |
| Common pitfall | JSON cannot be converted into the parameter type. | Missing/wrong type header, ambiguous or unmatched handler. |

## 4. Setting Up the Spring Boot Project and Converter

The hands-on example below assumes **Java 17+, Spring Boot 3.x, and Spring AMQP 3.x**. The project uses a Spring Boot parent or BOM to manage dependency versions. For other major versions, check the matching converter class names and APIs before copying code—especially changes related to Jackson.

### 4.1. Adding Dependencies

In `pom.xml`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
```

Or Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
```

The starter provides Spring Rabbit (`RabbitTemplate`, listener container, `RabbitAdmin`) and the RabbitMQ Java Client dependency for the AMQP 0-9-1 connection layer. There is no need to add a standalone `amqp-client` version when existing dependency management already provides it.

The example also declares `jackson-databind` to ensure the JSON mapping library is available for `Jackson2JsonMessageConverter` when the project only uses the AMQP starter (without Jackson pulled in from a web starter). With the Spring Boot BOM, the Jackson 2 version is managed to match the Spring Boot 3.x line in use.

### 4.2. Connecting to the Broker

In `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

The example requires a running RabbitMQ broker with matching exchanges/queues/bindings or a user authorized to declare them. `RABBITMQ_USERNAME` and `RABBITMQ_PASSWORD` must be supplied from the runtime environment; never commit secrets to source code. The unencrypted AMQP port is typically `5672`; TLS requires matching listener/certificate configuration (commonly on `5671`). Inside containers, `localhost` refers to the container running the app, not automatically another RabbitMQ container.

Here, `acknowledge-mode: auto` means **the Spring listener container automatically sends ack after the handler succeeds**. It *differs* from native `basicConsume(...)` with `autoAck=true`, where the broker considers the message handled before the application finishes. `prefetch` and `concurrency` bound consumption threads, without altering `@RabbitHandler` selection logic.

### 4.3. Configuring the JSON `MessageConverter`

Without a JSON converter configured, a typical Spring AMQP setup uses `SimpleMessageConverter`, which handles `String`, `byte[]`, or certain Java serialization cases depending on content type. To map JSON into records/DTOs, declare the appropriate converter:

```java
package example.orders;

import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JsonMessagingConfiguration {
    @Bean
    public MessageConverter amqpMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
```

In a typical Spring Boot 3.x setup, an eligible `MessageConverter` bean is applied by auto-configuration to `RabbitTemplate` and the default listener container. If you create custom `RabbitTemplate` or `RabbitListenerContainerFactory` instances, or have multiple converters, attach the converter explicitly on **both the sending and receiving sides**. Do not assume any converter automatically applies to all manually created listeners.

`Jackson2JsonMessageConverter` produces/reads JSON and related content properties; for objects published through this converter, type metadata (typically the `__TypeId__` header) may be included to help consumers determine the target type, especially in class-level listeners. If the producer lives in another service, align on schema and type mapping; avoid relying on the producer's Java package names as a long-term inter-service contract.

## 5. Building a Complete Example with Two Order Events

We use a **topic exchange** and two queues to clearly see the difference between **broker routing** and **JVM handler dispatch**:

```mermaid
flowchart LR
    P[DemoEventPublisher] -->|orders.created| EX{{orders.events.x}}
    P -->|orders.cancelled| EX
    EX -->|orders.created| Q1[(orders.created.q)]
    EX -->|orders.*| Q2[(orders.lifecycle.q)]
    Q1 --> M[@RabbitListener method<br/>OrderCreatedListener]
    Q2 --> H[@RabbitListener class<br/>OrderLifecycleListener]
    H --> HC[@RabbitHandler OrderCreated]
    H --> HX[@RabbitHandler OrderCancelled]
```

Message `orders.created` enters **both queues** because it matches both bindings; message `orders.cancelled` goes only to `orders.lifecycle.q`. These are two delivery copies across two separate queues, not the same message being competed over by two listeners on one queue.

### 5.1. Defining Data Records

Create `src/main/java/example/orders/OrderCreated.java`:

```java
package example.orders;

public record OrderCreated(
        String eventId,
        String orderId,
        long totalCents
) { }
```

Create `src/main/java/example/orders/OrderCancelled.java`:

```java
package example.orders;

public record OrderCancelled(
        String eventId,
        String orderId,
        String reason
) { }
```

These records work with Jackson 2 in the assumed version. Use `eventId` as a key for **idempotency** when messages are redelivered; the example demonstrates mapping only and does not implement a processed-event store. `totalCents` represents money in the smallest unit to avoid floating-point rounding in the example.

### 5.2. Declaring the Exchange, Queues, and Bindings

Create `src/main/java/example/orders/OrdersTopology.java`:

```java
package example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {
    public static final String EXCHANGE = "orders.events.x";
    public static final String CREATED_QUEUE = "orders.created.q";
    public static final String LIFECYCLE_QUEUE = "orders.lifecycle.q";

    @Bean
    public TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue createdQueue() {
        return QueueBuilder.durable(CREATED_QUEUE).build();
    }

    @Bean
    public Queue lifecycleQueue() {
        return QueueBuilder.durable(LIFECYCLE_QUEUE).build();
    }

    @Bean
    public Binding createdBinding(
            @Qualifier("createdQueue") Queue queue,
            @Qualifier("ordersExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("orders.created");
    }

    @Bean
    public Binding lifecycleBinding(
            @Qualifier("lifecycleQueue") Queue queue,
            @Qualifier("ordersExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("orders.*");
    }
}
```

`orders.*` is a **topic exchange** binding key: `*` matches exactly one dot-separated word, so it matches `orders.created` and `orders.cancelled` but not `orders.created.email`. Under standard Spring Boot configuration with `RabbitAdmin` auto-declaration, `TopicExchange`, `Queue`, and `Binding` beans can be declared on the broker when the first connection opens. In production, topology ownership may belong to infrastructure; in that case, pre-provision it and disable unintended auto-declaration.

### 5.3. Method-Level Listener: Mapping Directly to `OrderCreated`

Create `src/main/java/example/orders/OrderCreatedListener.java`:

```java
package example.orders;

import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    @RabbitListener(queues = OrdersTopology.CREATED_QUEUE)
    public void handle(
            @Payload OrderCreated event,
            @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {
        System.out.printf("Method listener: %s, order=%s, total=%d%n",
                routingKey, event.orderId(), event.totalCents());
    }
}
```

`@Payload` requests the converted payload, while `@Header` extracts metadata from the message. Here `routingKey` reveals the delivery's routing key, while `OrderCreated` holds the JSON data converted to the record. A method-level listener can declare multiple header parameters, but **should have only one primary payload** so the argument resolver unambiguously infers the target type.

### 5.4. Class-Level Listener: Dispatching with `@RabbitHandler`

Create `src/main/java/example/orders/OrderLifecycleListener.java`:

```java
package example.orders;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitHandler;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
@RabbitListener(queues = OrdersTopology.LIFECYCLE_QUEUE)
public class OrderLifecycleListener {

    @RabbitHandler
    public void onCreated(OrderCreated event) {
        System.out.println("Lifecycle: created order " + event.orderId());
    }

    @RabbitHandler
    public void onCancelled(OrderCancelled event) {
        System.out.println("Lifecycle: cancelled order " + event.orderId());
    }

    @RabbitHandler(isDefault = true)
    public void onUnknown(Object payload) {
        // Runs only when payload was converted but matched no specific handler.
        throw new AmqpRejectAndDontRequeueException(
                "Unsupported event payload: " + payload.getClass().getName());
    }
}
```

`onCreated` is selected when the converter produces `OrderCreated`, and `onCancelled` when it produces `OrderCancelled`. `@RabbitHandler(isDefault = true)` provides a fallback handler if the converted payload matches neither specific type. The fallback intentionally **does not requeue** unsupported messages to avoid an infinite loop; routing them to a dead-letter queue requires configuring a matching DLX/binding. This is a demonstration policy, not a universal default for every business case.

**Note:** If JSON syntax is invalid or the converter fails to instantiate an object, the error can occur **before any `@RabbitHandler` is called**, including the default handler. The fallback does not replace converter error handling in the listener container.

### 5.5. Publisher Sending Both Event Types

Create `src/main/java/example/orders/DemoEventPublisher.java`:

```java
package example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public DemoEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishDemo() {
        rabbitTemplate.convertAndSend(
                OrdersTopology.EXCHANGE,
                "orders.created",
                new OrderCreated("evt-001", "order-101", 150_000L));

        rabbitTemplate.convertAndSend(
                OrdersTopology.EXCHANGE,
                "orders.cancelled",
                new OrderCancelled("evt-002", "order-102", "customer-request"));
    }
}
```

Create the entry point `src/main/java/example/orders/OrderMessagingApplication.java`:

```java
package example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderMessagingApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderMessagingApplication.class, args);
    }
}
```

The application **does not automatically invoke** `publishDemo()` on startup. Trigger it from a dev-only endpoint, integration test, or controlled test action; avoid emitting sample events into production on every restart/deployment.

When run against a live broker with properly declared topology, logs may resemble:

```text
Method listener: orders.created, order=order-101, total=150000
Lifecycle: created order order-101
Lifecycle: cancelled order order-102
```

Ordering across the two consumers/queues **is not guaranteed** to match the log order above. Each queue and consumer runs at its own pace. If the producer lacks a compatible JSON converter contract, the class-level listener may fail to resolve the type and invoke the fallback instead of the two specific handlers.

## 6. Input Data Mapping: Payload and Metadata

A listener method is not limited to receiving a DTO. Spring AMQP supports accessing AMQP metadata, Spring messages, and raw messages. In the examples below, treat them as **alternative method signatures**; do not register all of them on the same queue if you want to test each case individually.

| Parameter Form | Example | When to Use |
| --- | --- | --- |
| DTO/record | `OrderCreated event` | Business processing against an explicit schema. |
| `@Payload` | `@Payload OrderCreated event` | Clarifies which parameter represents the primary data. |
| `@Header` | `@Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String key` | Reads routing key, content type, or supported headers. |
| `@Headers` | `@Headers Map<String, Object> headers` | Inspects multiple Spring-mapped headers at once. |
| Spring `Message<T>` | `org.springframework.messaging.Message<OrderCreated>` | Needs both typed Java payload and headers via Spring Messaging API. |
| AMQP `Message` | `org.springframework.amqp.core.Message` | Needs raw body bytes/properties for diagnostics or custom decoding. |
| Native `Channel` | `com.rabbitmq.client.Channel` | Low-level operations, especially for manual acknowledgement. |

### Example Reading an Optional Header

```java
@RabbitListener(queues = OrdersTopology.CREATED_QUEUE)
public void receiveWithHeaders(
        @Payload OrderCreated event,
        @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey,
        @Header(name = "x-trace-id", required = false) String traceId) {
    System.out.println(event.orderId() + " / " + routingKey + " / " + traceId);
}
```

Remember to import `org.springframework.messaging.handler.annotation.Header`, `Payload`, and `org.springframework.amqp.support.AmqpHeaders`. The `x-trace-id` header is not added by RabbitMQ automatically; if the publisher omits it, the parameter will be `null` because `required=false`.

**Do not register** `receiveWithHeaders` and `OrderCreatedListener.handle` simultaneously on `orders.created.q` if your goal is to observe both receiving the same message: they become **competing consumers** on the same queue, so each message is delivered to one consumer rather than broadcast to both. To have both receive copies, create independent queues and bindings.

### Using Raw Message When Inspecting Format

```java
@RabbitListener(queues = "debug.raw.q")
public void inspect(org.springframework.amqp.core.Message message) {
    String contentType = message.getMessageProperties().getContentType();
    byte[] rawBody = message.getBody();
    System.out.println("contentType=" + contentType + ", bytes=" + rawBody.length);
}
```

This illustrates the handler signature; queue `debug.raw.q` must be declared in the vhost before running. In production processing, never print full sensitive payloads to logs. Decode JSON only according to the agreed charset/content type and validate contents before using the data.

## 7. JSON Types, `__TypeId__`, and How `@RabbitHandler` Is Selected

An AMQP message carries **bytes**—there is no actual "Java object" inside the broker. With JSON, the body might look like:

```json
{
  "eventId": "evt-001",
  "orderId": "order-101",
  "totalCents": 150000
}
```

Spring needs to know the target Java class to map JSON fields into `OrderCreated`. There are two key situations:

1. **Method-level `@RabbitListener`:** the method declares parameter `OrderCreated`. The converter and listener adapter can usually infer the target type from the method signature; depending on the converter, this inference takes precedence over type headers.
2. **Class-level `@RabbitListener` with multiple `@RabbitHandler`s:** when conversion runs, the framework does not yet know whether the final handler takes `OrderCreated` or `OrderCancelled`. Therefore it generally relies on type metadata in the message (such as `__TypeId__`) or a configured type mapping mechanism; only after converting into one of the two Java types does method selection occur.

When `RabbitTemplate` and the listener share the default JSON converter inside **one Java application** as shown above, type metadata usually aligns. However, across two microservices, DTO packages may differ or the producer may not write Java class headers. If a class-level listener receives a `Map` instead of `OrderCreated`, it cannot guess the handler solely from the `orders.created` routing key.

### Designing Contracts for Multi-Service Integration

| Design Approach | Benefits | What Must Be Agreed Upon |
| --- | --- | --- |
| One queue / one event type with method-level listener | Easy DTO inference, clean code. | JSON schema, version, content type, retry/DLQ. |
| One queue carrying multiple types, class-level + type header | Handlers split cleanly by DTO, fewer `if` statements. | Stable type ID mappings on both publisher and consumer, converters, schema versions. |
| Single event envelope with `eventType`, `version`, `data` | Independent of Java class names across languages/services. | How `data` is decoded, version checks, and application-level dispatch. |

In multi-service systems, prefer stable **logical type IDs** (e.g., `order.created.v1`) with matching type/class mappers configured on each side, rather than letting `__TypeId__` carry the producer's internal Java class name as an integration contract. When event schemas change, establish backward-compatibility and versioning policies. For data from untrusted sources, restrict allowed packages/types for deserialization and avoid uncontrolled Java native serialization.

**Distinguish two kinds of "routing":** `routing key` determines the queue at the broker; `@RabbitHandler` selects a method within the same listener based on the **converted payload type**. These two mechanisms are independent. If events differ only in an `eventType` field while both convert into the same `EventEnvelope` class, `@RabbitHandler` cannot distinguish them by the value of `eventType`; you need explicit dispatch logic or distinct DTOs/type mappers.

## 8. Mapping Errors, Acknowledgements, and Retries

A successful message consumption flow passes three steps: **converting the payload**, **selecting the right handler**, and **succeeding in business execution**. Each stage has distinct failure modes and responses.

| Failure Stage | Examples | Handling Approach |
| --- | --- | --- |
| Conversion | Malformed JSON, wrong content type, missing type metadata, untrusted type. | Inspect converter exceptions and listener container error handler; verify schema/converter/headers. |
| Handler selection | No `@RabbitHandler` accepts the payload type, or multiple methods match. | Design unambiguous handler signatures, explicit type mappings, and a default handler if appropriate. |
| Business execution | Transient database error, downstream API timeout. | Retry with bounded backoff, prevent duplicates, route to DLQ once exhausted. |
| Permanently invalid data | Missing required field, unsupported event version. | Reject without requeue per policy; route to DLQ for investigation if DLX is configured. |

### Understanding Spring's `acknowledge-mode: auto`

- With a listener container in **AUTO** mode, if the handler succeeds, the container normally sends `basicAck` to the broker.
- If the handler throws an exception, the container handles reject/nack and decides whether to requeue based on configuration (`defaultRequeueRejected`, error handler, retry advice, etc.). **Do not assume every exception automatically gets backoff retry or goes to a DLQ**.
- Certain conversion errors are treated by Spring Rabbit's default error handler as non-recoverable and may be rejected without requeuing; exact behavior depends on version and error handler configuration. Without a matching DLX, rejected messages may not be retained for inspection.
- If business logic commits data but the connection drops before the broker receives the ack, the message can be redelivered. Thus handlers need **idempotency**, typically keyed by `eventId` or a business key.

When switching to **MANUAL acknowledgement**, the handler must accept the delivery tag and `Channel`, call `basicAck` only after successful processing, and perform controlled `basicNack`/`basicReject` on failure. Never manually ack on `Channel` when the listener container is already in AUTO mode, as this can cause double acks. In particular, when multiple jobs run concurrently on a channel, never casually call `basicAck(tag, true)` as it can ack unprocessed deliveries.

### Is `@RabbitHandler(isDefault = true)` a Dead-Letter Handler?

No. The default handler is selected only when **a payload has already been converted** and no specific handler matches. It does not fix malformed JSON or configure a DLX by itself. In the example, `AmqpRejectAndDontRequeueException` requests no requeue; the broker only dead-letters the message if the queue has a configured dead-letter exchange/route or an appropriate dead-lettering setup.

## 9. Observability and Practical Troubleshooting

| Symptom | Common Causes | What to Check |
| --- | --- | --- |
| Listener receives `byte[]` or `String` instead of DTO | Missing JSON converter or incorrect content type. | `MessageConverter` bean on template/container, `contentType`, actual payload. |
| `@RabbitHandler` fails to match a method | Payload converted to `Map`/another type, missing `__TypeId__`, mismatched method signature. | Type headers, type mapping, handler signatures, conversion logs. |
| Two `@RabbitListener`s on same queue, only one receives | Competing consumers; broker distributes each delivery. | Consumer count and bindings; use separate queues if each service needs a copy. |
| Routing key is right but queue has no messages | Missing binding or wrong exchange; consumer drains immediately on arrival. | Exchange/queue/binding on the right vhost, `ready`/`unacked`, returns. |
| Failing message loops repeatedly | Consumer exception with unbounded requeue. | Retry/backoff policy, `defaultRequeueRejected`, DLX, logs. |
| Unknown message disappears after default handler rejects | No DLX configured or no queue bound to DLX. | DLX/bindings, dropped/dead-letter metrics, queue config. |
| Works in dev, fails with another service | Incompatible schema or type header class names. | Producer/consumer converters, logical type mapping, schema version. |
| Queue `unacked` grows high | Slow handler, inappropriate prefetch/concurrency, saturated downstream. | Handler latency, prefetch, consumer count, DB/API, broker metrics. |

Log `eventId`, message ID (if present), routing key, consumer tag, event type, and exception class; avoid logging full payloads if data may be sensitive. To confirm the broker accepted a publish, you need **publisher confirms**; a listener logging a message does not by itself prove an entire multi-system workflow succeeded when external transactions are involved.

## 10. Step-by-Step Practice

1. Prepare a test broker/vhost and an account with proper permissions; configure `application.yml`, dependencies, and the JSON converter. Run `OrderMessagingApplication`.
2. Verify that `orders.events.x`, both queues, and both bindings exist in the right vhost; if topology is pre-provisioned by infrastructure, avoid enabling unplanned `RabbitAdmin` auto-declaration.
3. Invoke `DemoEventPublisher.publishDemo()` from an integration test or dev endpoint. Observe **one** log entry from `OrderCreatedListener` and **two** log entries from `OrderLifecycleListener` (for a single send of the two events, with no retries/duplicates).
4. In a separate test environment, try removing the converter or sending JSON without a type header: observe the difference between the method-level listener and class-level `@RabbitHandler`, noting any conversion/dispatch errors.
5. Add an `x-trace-id` header to a sample message and read it using `@Header(name = "x-trace-id", required = false)` to understand metadata binding.
6. Make `onCancelled` intentionally throw an exception in an isolated environment. Observe ack/nack, requeue, and DLX behavior under your actual config; ensure no infinite error loop is created.

### Self-Check Questions

1. When a single queue has two method-level `@RabbitListener`s, does RabbitMQ automatically classify by Java type to deliver to the matching method?
2. Does `@RabbitHandler` choose a method based on routing key or payload type? How does the converter influence that selection?
3. Why is a method-level listener with an explicit DTO generally easier for JSON conversion than a class-level listener with multiple DTOs?
4. What is the difference between `org.springframework.messaging.Message<T>` and `org.springframework.amqp.core.Message`?
5. Can `@RabbitHandler(isDefault = true)` catch syntactically invalid JSON before conversion?
6. Why does Spring Rabbit's `acknowledge-mode: auto` differ from the native RabbitMQ Java Client's `autoAck=true`?
7. For microservices across multiple languages sharing events, why shouldn't you rely long-term on Java class names in `__TypeId__`?
8. When a consumer has already persisted data successfully but the broker has not received the ack yet, what mechanism prevents duplicate processing upon redelivery?

**Completion criteria:** implement a method-level `@RabbitListener` receiving an `OrderCreated` record, a class-level listener with two `@RabbitHandler`s for `OrderCreated` and `OrderCancelled`, configure the JSON converter in the proper place, read payloads/headers, and explain why conversion errors, handler selection failures, and business errors must be handled differently. This forms the foundation for building reliable consumers with acknowledgements, retries, dead-lettering, and quorum queues in RabbitMQ systems using Spring AMQP.
