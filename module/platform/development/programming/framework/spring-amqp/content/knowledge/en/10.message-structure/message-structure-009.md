# Distinguishing Spring AMQP Message from Spring Messaging Message<?>

## 1. Purpose and role of the two Message types

In the **SPRING_AMQP** module, applications use `RabbitTemplate` to send messages to RabbitMQ, `@RabbitListener` to receive messages from queues, and exchanges/bindings for routing. When reading documentation or writing Java code, you will encounter **two different classes sharing the name `Message`**:

- `org.springframework.amqp.core.Message`: represents an **AMQP message** with a `byte[]` body and metadata in `MessageProperties`.
- `org.springframework.messaging.Message<T>`: represents a **Spring Messaging application-layer message** with a payload of type `T` and headers in `MessageHeaders`.

These two types live in different packages, serve different purposes, and **are not directly interchangeable**. Confusing them easily leads to import errors, type mismatches, wrong assumptions about message converters, or misreading broker metadata.

After this lesson, you will be able to:

1. Identify both `Message` types accurately by package, methods, and the data they hold.
2. Distinguish **AMQP body**, **AMQP message properties**, **AMQP application headers**, **Spring Messaging payload**, and **Spring Messaging headers**.
3. Use `RabbitTemplate.send(...)`, `convertAndSend(...)`, and `@RabbitListener` with the right Message type.
4. Understand the two data conversion stages in a listener and the role of `MessageConverter`.
5. Retrieve routing keys, correlation IDs, delivery tags, and fields used for delivery confirmation, retries, or observability at the right layer.

> This lesson focuses on data structure and message conversion. Publisher confirms, consumer acknowledgements, retries, dead-lettering, and transactions use related metadata, but are designed in separate steps. Never infer delivery guarantees from the `Message` class type alone.

## 2. Big picture: which layers does a message pass through?

RabbitMQ receives and delivers messages via AMQP 0-9-1. On the Java side, Spring AMQP models messages at the protocol level; Spring Messaging provides a unified abstraction for handling payloads and headers.

```mermaid
flowchart TB
    A["Domain object or String in Java"] --> B["RabbitTemplate.convertAndSend(...)"]
    B --> C["AMQP Message<br/>byte[] body + MessageProperties"]
    C --> D{"Exchange → Queue<br/>RabbitMQ"}
    D --> E["AMQP Message received from broker"]
    E --> F["AMQP MessageConverter<br/>byte[] → payload object"]
    F --> G["Spring Messaging Message&lt;T&gt;<br/>payload + MessageHeaders"]
    G --> H["@RabbitListener<br/>Java parameter"]
```

This is the typical path for a **method-level listener annotated with `@RabbitListener`**. Alternatively, code can work directly with raw AMQP messages, bypassing body-to-object conversion in the handler:

```text
RabbitTemplate.send(exchange, routingKey, org.springframework.amqp.core.Message)
                                      │
                                      ▼
                                  RabbitMQ
                                      │
                                      ▼
@RabbitListener(org.springframework.amqp.core.Message rawMessage)
                                      │
                         manually read byte[] and MessageProperties
```

**Note:** Not every flow necessarily constructs the exact object sequence in the diagram. Listener adapters have their own conversion pipelines; code interacting directly with `Channel` or lower-level APIs may receive data differently.

## 3. Quick comparison of the two types

| Criterion | Spring AMQP `Message` | Spring Messaging `Message<T>` |
|---|---|---|
| Package | `org.springframework.amqp.core.Message` | `org.springframework.messaging.Message` |
| Java kind | Concrete class | Generic interface |
| Content | `byte[] body` | `T payload`: `String`, `byte[]`, DTO, etc. |
| Metadata | `MessageProperties` | `MessageHeaders` |
| Accessing body/payload | `getBody()` | `getPayload()` |
| Accessing metadata | `getMessageProperties()` | `getHeaders()` |
| Purpose | Close to the wire structure passing through RabbitMQ | Application-layer messaging API usable across Spring integrations |
| When publishing | Fits `RabbitTemplate.send(...)` | Can be built with `MessageBuilder`; requires appropriate adapter/converter if sent via RabbitTemplate |
| When consuming | Fits reading raw bytes and AMQP properties | Fits `@RabbitListener` working with converted payloads and mapped headers |
| Mutability | `MessageProperties` has setters; body is `byte[]` | `MessageHeaders` disallows direct mutation via the Map interface; usually build a new message with `MessageBuilder` |
| RabbitMQ-specific delivery info | Can include `deliveryTag`, `receivedExchange`, `receivedRoutingKey`, `redelivered` on receive | Only appears when the listener/header mapper maps them to headers, depending on context |

Because the simple class name collides, when a single Java file needs **both**, write a **fully qualified name** for at least one type or split them into separate classes:

```java
// Import only Spring AMQP Message:
import org.springframework.amqp.core.Message;

// When Spring Messaging Message is needed, use its fully qualified name:
org.springframework.messaging.Message<String> typedMessage;
```

Java **does not support import aliases** like `import ... as ...`. Having both `import org.springframework.amqp.core.Message;` and `import org.springframework.messaging.Message;` in the same file causes a simple-name collision on `Message`.

## 4. Spring AMQP Message: byte[] and MessageProperties

### 4.1. Structure

`org.springframework.amqp.core.Message` has two key components:

```text
AMQP Message
  ├── body: byte[]
  │     └── actual bytes transmitted
  └── messageProperties: MessageProperties
        ├── contentType / contentEncoding
        ├── messageId / correlationId / timestamp
        ├── deliveryMode / priority / expiration
        ├── headers: Map<String, Object>
        └── broker delivery details (if inbound message)
              ├── receivedExchange / receivedRoutingKey
              ├── deliveryTag
              └── redelivered
```

**Body is always bytes in AMQP `Message`.** Whether it holds JSON, UTF-8 text, or a binary format, calling `getBody()` returns `byte[]`. `contentType` and `contentEncoding` help the receiver interpret those bytes, but `Message` itself does not convert bytes into a DTO.

### 4.2. Building a raw message

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.MessageDeliveryMode;

MessageProperties properties = new MessageProperties();
properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
properties.setContentEncoding(StandardCharsets.UTF_8.name());
properties.setMessageId(UUID.randomUUID().toString());
properties.setCorrelationId("request-42");
properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
properties.setHeader("eventType", "order.created");

byte[] body = "{\"orderId\":\"42\"}"
        .getBytes(StandardCharsets.UTF_8);

Message raw = new Message(body, properties);
```

The example above builds a message whose body is a JSON string encoded into bytes. `setContentType(...JSON)` **only attaches metadata**; it does not validate JSON syntax, automatically serialize a Java object, or make the broker understand the `orderId` structure.

In production, if the body comes from a Java DTO, use a properly configured JSON converter instead of concatenating strings.

### 4.3. MessageProperties fields to distinguish

| Property | Role | Notes |
|---|---|---|
| `contentType` | Interprets media type, e.g., `application/json` or `text/plain` | Does not mean the payload is already deserialized. |
| `contentEncoding` | Indicates encoding, typically `UTF-8` for text | Missing or mismatched encoding easily causes garbled text. |
| `headers` | Key-value application headers | Custom headers distinct from standard AMQP basic properties. |
| `messageId` | ID optionally assigned by publisher/application | RabbitMQ does not enforce idempotency just because an ID exists. |
| `correlationId` | Links request/response or business traces | Requires clear conventions; not auto-populated in every flow. |
| `deliveryMode` | E.g., `PERSISTENT` on publish | Only one part of durability design; does not guarantee safe broker storage on its own. |
| `expiration` | Per-message TTL | Usually a millisecond string in AMQP properties. |
| `receivedExchange` | Exchange reported by broker on consumer side | Receive-time metadata; does not replace exchange name in publish calls. |
| `receivedRoutingKey` | Routing key received on consumer side | Can differ from the queue's binding key, as bindings perform pattern matching. |
| `deliveryTag` | Delivery identifier on the consumer channel | Must be paired with the exact channel for manual acknowledgement. |
| `redelivered` | Flag set by broker marking a redelivery | Not an accurate counter of business retry attempts. |

**Important observation:** `MessageProperties.headers` is **not the entirety** of `MessageProperties`. `contentType`, `deliveryMode`, and `correlationId` are separate AMQP properties; they may be mapped into Spring Messaging headers on receive, which does not mean they originally lived inside `MessageProperties.getHeaders()`.

### 4.4. `RabbitTemplate.send(...)` works with AMQP Message

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import java.nio.charset.StandardCharsets;

public class RawPublisher {
    private final RabbitTemplate rabbitTemplate;

    public RawPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish() {
        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setHeader("eventType", "invoice.created");

        Message message = new Message(
                "invoiceId=42".getBytes(StandardCharsets.UTF_8),
                props
        );

        rabbitTemplate.send(
                "demo.events", "invoice.created", message);
    }
}
```

`send(exchange, routingKey, message)` accepts **`org.springframework.amqp.core.Message`**. The application takes responsibility for the constructed body bytes and properties. The `demo.events` exchange must exist with a matching binding, otherwise the message may reach no queue.

## 5. Spring Messaging Message<T>: payload and MessageHeaders

`org.springframework.messaging.Message<T>` is the Spring Messaging abstraction. It fits when handlers want to process **already-converted Java content** rather than raw AMQP bytes:

```java
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;

Message<String> message = MessageBuilder
        .withPayload("invoiceId=42")
        .setHeader("eventType", "invoice.created")
        .build();

String payload = message.getPayload();
String eventType = (String) message.getHeaders().get("eventType");
```

Here:

- The payload is `String`, not required to be `byte[]`.
- `getHeaders()` returns `MessageHeaders`, providing both application-set headers and framework-supplied headers depending on context.
- `MessageBuilder` constructs a message carrying payload and headers; **nothing has been published** to RabbitMQ yet.

### 5.1. Generic T does not automatically turn data into a DTO

`Message<OrderCreated>` in code expresses the expected Java type of the payload. For a payload from RabbitMQ to actually become an `OrderCreated`, the receiving layer must have an appropriate converter and properly resolve the target type.

```java
public record OrderCreated(String orderId, long createdAtEpochMillis) {
}

// Desired type in a listener once conversion is configured:
org.springframework.messaging.Message<OrderCreated>
```

Merely changing a method signature from `Message<String>` to `Message<OrderCreated>` **does not guarantee** JSON body deserialization. If the container still uses a converter supporting only Strings/bytes, the listener may receive the wrong type and fail on invocation.

### 5.2. MessageHeaders and modifying headers

`MessageHeaders` is designed as a header collection that cannot be mutated directly through the Map API. Do not write:

```java
// Wrong: do not mutate headers directly like this.
message.getHeaders().put("eventType", "changed");
```

Instead, build a **new message**:

```java
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;

Message<String> updated = MessageBuilder
        .fromMessage(message)
        .setHeader("eventType", "changed")
        .build();
```

This pattern replaces values in a new message without mutating the original. Also avoid letting mutable payloads (such as byte arrays or mutable DTOs) be altered unexpectedly after the message has been built.

## 6. Converting between bytes, objects, and Message<T>

### 6.1. When the publisher calls `convertAndSend(...)`

`RabbitTemplate.convertAndSend(...)` takes an **Object** and delegates to Spring AMQP's `MessageConverter` to produce an `org.springframework.amqp.core.Message` before sending.

```text
String / DTO / Object
       │
       ▼
RabbitTemplate.convertAndSend(...)
       │
       ▼
org.springframework.amqp.support.converter.MessageConverter
       │  toMessage(Object, MessageProperties)
       ▼
AMQP Message (byte[] body + MessageProperties)
       │
       ▼
RabbitMQ exchange → queue
```

Example:

```java
rabbitTemplate.convertAndSend(
        "demo.events",
        "invoice.created",
        "invoiceId=42"
);
```

By default in familiar setups, `SimpleMessageConverter` knows how to handle `String` and `byte[]`; for certain `Serializable` Java objects, it may use Java serialization depending on configuration/version. **Never use Java native deserialization for untrusted data**. For DTOs exchanged across services, JSON with an explicit schema/contract is usually much easier to manage.

If you want to modify content or headers on the **AMQP Message after conversion**, use a `MessagePostProcessor`:

```java
rabbitTemplate.convertAndSend(
        "demo.events",
        "invoice.created",
        "invoiceId=42",
        amqpMessage -> {
            amqpMessage.getMessageProperties()
                    .setHeader("eventType", "invoice.created");
            return amqpMessage;
        }
);
```

The `amqpMessage` parameter in this callback is a **Spring AMQP `Message`**, even though the input passed to `convertAndSend` was a `String`.

### 6.2. When the listener uses Spring Messaging Message<T>

A method annotated with `@RabbitListener` can accept `org.springframework.messaging.Message<T>`. In the typical execution path, the listener adapter:

1. Receives the AMQP `Message` with `byte[]` body and `MessageProperties` from the broker.
2. Uses the **AMQP `MessageConverter`** to convert the body into a Java payload per configuration.
3. Wraps the payload along with mapped headers in a **Spring Messaging `Message<?>`** to invoke the handler method.
4. May apply additional method argument conversion (`GenericMessageConverter` or custom converters) to match the declared parameter type.

```mermaid
flowchart LR
    A["AMQP Message<br/>byte[] + properties"] --> B["AMQP MessageConverter"]
    B --> C["Java Payload"]
    A --> D["Header mapping"]
    C --> E["Spring Messaging Message&lt;T&gt;"]
    D --> E
    E --> F["@RabbitListener method"]
```

This is why you can observe the same message in **two forms** across application layers. When working with a `@RabbitListener` taking `Message<T>`, know which converter processes the body, what the actual payload type is, and which headers get mapped.

### 6.3. Do not confuse the converter interfaces

| API | Namespace | Function |
|---|---|---|
| `org.springframework.amqp.support.converter.MessageConverter` | Spring AMQP | Converts Object ↔ **AMQP Message** (bytes + properties). |
| `org.springframework.messaging.converter.MessageConverter` | Spring Messaging | Converts payload/type of **Spring Messaging Message** for frameworks, methods, or messaging channels. |
| `org.springframework.amqp.support.converter.MessagingMessageConverter` | Bridge in Spring AMQP | Converts between **AMQP Message** and **Spring Messaging Message<?>** using an appropriate payload converter and header mapping. |

These three components have similar names yet **cannot be swapped by changing an import**. When configuring a JSON converter on `RabbitTemplate` or a listener container, verify the exact `MessageConverter` API expected by the bean or factory method.

### 6.4. JSON converters and data contracts

For JSON, applications typically configure a converter matching their **Spring AMQP version** (class names and APIs can differ across major versions). Then:

- The publisher serializes `OrderCreated` into JSON bytes and sets the appropriate media type.
- The listener deserializes JSON bytes into a DTO based on target class, type metadata, and converter settings.
- Headers like `__TypeId__` or similar type metadata may be used by some Jackson converters; they are converter implementation details, **not RabbitMQ rules**.

Never treat an externally supplied type header as safe authorization to deserialize arbitrary Java classes. Restrict permitted types, enforce schemas, validate payloads, and apply converter trust policies.

## 7. Using both Message types in @RabbitListener

### 7.1. Receiving AMQP Message to read raw body and delivery metadata

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RawInvoiceListener {

    @RabbitListener(queues = "demo.invoice.raw")
    public void receive(Message message) {
        String text = new String(
                message.getBody(), StandardCharsets.UTF_8);

        MessageProperties properties = message.getMessageProperties();

        System.out.println("rawBody=" + text);
        System.out.println("contentType=" + properties.getContentType());
        System.out.println("routingKey=" + properties.getReceivedRoutingKey());
        System.out.println("messageId=" + properties.getMessageId());
        System.out.println("deliveryTag=" + properties.getDeliveryTag());
        System.out.println("eventType=" + properties.getHeaders().get("eventType"));
    }
}
```

In this example, the handler receives a **raw AMQP message**. `getReceivedRoutingKey()` and `getDeliveryTag()` are supplied by the broker/adapter **when the message is received**, not publisher-chosen fields for selecting a queue.

Never treat `deliveryTag` as a business ID or global ID: delivery tags belong to a **consumer channel** and carry that scope. If manual acknowledgement is configured, you must acknowledge on the **exact channel** owning that delivery tag.

### 7.2. Receiving Spring Messaging Message<String> to process payload

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.Message;
import org.springframework.stereotype.Component;

@Component
public class TypedInvoiceListener {

    @RabbitListener(queues = "demo.invoice.typed")
    public void receive(Message<String> message) {
        String payload = message.getPayload();
        Object eventType = message.getHeaders().get("eventType");

        System.out.println("typedPayload=" + payload);
        System.out.println("eventType=" + eventType);
    }
}
```

If the publisher sends a `String` with the default converter handling `text/plain`, the payload is converted to a `String` matching the signature above. However, if the publisher sends bytes containing JSON and the listener lacks a JSON converter, declaring `Message<MyDto>` **will not automatically make the framework understand JSON**.

### 7.3. Receiving @Payload and @Header directly

You do not always need to pass the entire `Message<?>` into the method. `@RabbitListener` also supports declaring just the parts you need:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
public class InvoicePayloadListener {

    @RabbitListener(queues = "demo.invoice.payload")
    public void receive(
            @Payload String payload,
            @Header("eventType") String eventType) {
        System.out.printf(
                "event=%s payload=%s%n", eventType, payload);
    }
}
```

`@Header("eventType")` requires the header to be present and convertible to `String`. If the producer omits the header or sends an incompatible type, method invocation can fail. For optional headers, use `@Header(value = "eventType", required = false)` and handle empty/`null` values.

### 7.4. When Channel is needed for manual ack

A handler can also declare RabbitMQ Java Client's `Channel` to perform acknowledgements under manual acknowledgement configuration:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualAckInvoiceListener {

    @RabbitListener(
        queues = "demo.invoice.manual",
        containerFactory = "manualAckContainerFactory")
    public void receive(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        // Only ack after business processing succeeds.
        process(message.getBody());
        channel.basicAck(tag, false);
    }

    private void process(byte[] body) {
        // Processing logic and data validation.
    }
}
```

The snippet above **assumes** you created a listener container factory bean named `manualAckContainerFactory` configured with `AcknowledgeMode.MANUAL`. Without that container factory configured, the example will not work. In Spring AMQP's `AUTO` mode, the container normally acks after the handler completes; never send `basicAck` manually if the container is already managing acks under another mode.

This is also why **AMQP `Message`** is often chosen when full broker metadata is needed. With Spring Messaging `Message<T>`, some fields may be mapped into `MessageHeaders`, but code should not assume every AMQP field appears under the exact same Java name.

## 8. Spring Boot example: two receiving paths for the same content type

The following minimal example creates **two separate queues**:

- Queue `demo.invoice.raw` consumed with `org.springframework.amqp.core.Message`.
- Queue `demo.invoice.typed` consumed with `org.springframework.messaging.Message<String>`.

Two independent queues let us compare reading body and headers; if multiple listeners read **the same queue**, they compete for messages rather than each receiving a copy.

### 8.1. Dependencies and connection settings

A Spring Boot project with the `spring-boot-starter-amqp` dependency. With Gradle Groovy DSL:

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

Rely on Spring Boot dependency management to select compatible versions. `application.yml` configuration for local RabbitMQ:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

`guest/guest` is strictly for local testing; production environments require dedicated credentials and secret protection.

If using Docker and no broker is running yet, you can launch a RabbitMQ instance with the management plugin:

```bash
docker run -d --name rabbitmq-message-types \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

### 8.2. Declaring topology

File `MessageStructureApplication.java`:

```java
package com.example.messagetypes;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class MessageStructureApplication {

    public static final String RAW_QUEUE = "demo.invoice.raw";
    public static final String TYPED_QUEUE = "demo.invoice.typed";

    public static void main(String[] args) {
        SpringApplication.run(MessageStructureApplication.class, args);
    }

    @Bean
    Queue rawQueue() {
        return QueueBuilder.durable(RAW_QUEUE).build();
    }

    @Bean
    Queue typedQueue() {
        return QueueBuilder.durable(TYPED_QUEUE).build();
    }
}
```

An auto-configured Spring AMQP `RabbitAdmin` in standard Spring Boot apps will declare these queues once the RabbitMQ connection is established, unless disabled. Both queues bind to the **default exchange** `""` by queue name.

### 8.3. Publisher sending one raw message and one converted message

File `DemoPublisher.java`:

```java
package com.example.messagetypes;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoPublisher {

    private final RabbitTemplate rabbitTemplate;

    public DemoPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendBoth() {
        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setMessageId(UUID.randomUUID().toString());
        props.setHeader("eventType", "invoice.created");

        Message raw = new Message(
                "invoiceId=42".getBytes(StandardCharsets.UTF_8), props);

        rabbitTemplate.send(
                "", MessageStructureApplication.RAW_QUEUE, raw);

        rabbitTemplate.convertAndSend(
                "",
                MessageStructureApplication.TYPED_QUEUE,
                "invoiceId=42",
                amqpMessage -> {
                    amqpMessage.getMessageProperties().setHeader(
                            "eventType", "invoice.created");
                    return amqpMessage;
                });
    }
}
```

**Key difference:** Calling `send(...)` passes `raw`, an AMQP `Message` whose body bytes we prepared ourselves. Calling `convertAndSend(...)` passes a `String` and uses the AMQP converter to build a `Message` before publishing; `MessagePostProcessor` then adds the header onto the AMQP `Message`.

### 8.4. Two listeners to observe the difference

File `MessageTypeListeners.java`:

```java
package com.example.messagetypes;

import java.nio.charset.StandardCharsets;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MessageTypeListeners {

    @RabbitListener(queues = MessageStructureApplication.RAW_QUEUE)
    public void receiveRaw(
            org.springframework.amqp.core.Message message) {

        String decoded = new String(
                message.getBody(), StandardCharsets.UTF_8);
        var properties = message.getMessageProperties();

        System.out.printf(
                "RAW: body=%s, messageId=%s, routingKey=%s, eventType=%s%n",
                decoded,
                properties.getMessageId(),
                properties.getReceivedRoutingKey(),
                properties.getHeaders().get("eventType"));
    }

    @RabbitListener(queues = MessageStructureApplication.TYPED_QUEUE)
    public void receiveTyped(
            org.springframework.messaging.Message<String> message) {

        System.out.printf(
                "TYPED: payload=%s, eventType=%s%n",
                message.getPayload(),
                message.getHeaders().get("eventType"));
    }
}
```

Place `DemoPublisher` and `MessageTypeListeners` under the application's root package so Spring scans them. To trigger the demo once at startup, add an `ApplicationRunner` bean inside `MessageStructureApplication`:

```java
@Bean
org.springframework.boot.ApplicationRunner sendDemo(DemoPublisher publisher) {
    return args -> publisher.sendBoth();
}
```

Insert this method **inside the `MessageStructureApplication` class** (not outside it), then start the application. Expected output (ordering may vary):

```text
RAW: body=invoiceId=42, messageId=..., routingKey=demo.invoice.raw, eventType=invoice.created
TYPED: payload=invoiceId=42, eventType=invoice.created
```

The raw listener log shows the publisher-assigned message ID and the broker-reported routing key on receipt. The typed listener receives the `String` payload and mapped header; in apps with multiple consumers or queued backlogs, log order is not a business ordering guarantee.

## 9. Common errors when mixing the two Message types

| Situation | Cause | How to fix |
|---|---|---|
| Java reports ambiguous or duplicate `Message` import | Importing both `org.springframework.amqp.core.Message` and `org.springframework.messaging.Message` | Keep one import and use the fully qualified name for the other. |
| Calling `getPayload()` on AMQP `Message` | AMQP `Message` only has `getBody()` | Use `getBody()`, or switch to Spring Messaging `Message<T>` when a payload is desired. |
| Calling `getBody()` on Spring Messaging `Message<String>` | Spring Messaging interface only has `getPayload()` | Use `getPayload()`. |
| Treating `getHeaders()` as containing every AMQP basic property | AMQP has dedicated properties; adapters control mapping | Use `getMessageProperties()` on raw messages or read the exact mapped header names. |
| Using `Message<OrderCreated>` yet payload remains bytes/string | No matching converter configured | Configure a JSON converter and check type mapping for your Spring AMQP version. |
| Calling `RabbitTemplate.send(..., springMessagingMessage)` | `send` expects an **AMQP `Message`** | Use `convertAndSend` with a suitable payload or adapter/converter for Spring Messaging Message. |
| Reading JSON body with `new String(...)` and casting to DTO | A JSON string is not a Java DTO | Deserialize via JSON converter and validate the data contract. |
| Calling `message.getHeaders().put(...)` | Spring Messaging headers disallow direct mutation | Create a new message with `MessageBuilder`. |
| Using `deliveryTag` as a business ID | Tag is scoped to a single consumer channel | Use `messageId`/business key for idempotency; pair tag with its channel when ACKing. |
| Treating `redelivered=true` as exactly N retries | It is not an exact retry counter | Use retry state/DLQ headers/metrics and idempotent design. |
| Assuming `contentType=application/json` guarantees valid payload | Content type is just metadata | Validate JSON/schema and do not trust arbitrary type headers. |
| Having two listeners read the same queue expecting both to receive every message | Consumers on the same queue normally compete for messages | Declare two bound queues if each branch must receive its own copy. |

## 10. Reasoning Exercises

### Exercise 1. Identify the type from its methods

For each snippet below, identify which Message type is being used:

```java
// A
message.getBody();
message.getMessageProperties().getReceivedRoutingKey();

// B
message.getPayload();
message.getHeaders().get("eventType");
```

**Answer:** A is **Spring AMQP `Message`**; B is **Spring Messaging `Message<T>`**.

### Exercise 2. Is generic T alone enough to deserialize JSON?

The publisher sends body bytes containing `{"orderId":"42"}` with content type `application/json`. The listener declares:

```java
public void onMessage(
        org.springframework.messaging.Message<OrderCreated> message) {
    // ...
}
```

**Question:** Is changing the generic type parameter to `OrderCreated` enough?

**Answer:** **No.** You need a JSON-capable converter and a mechanism to resolve the target type for the listener signature / type mapping; also verify against your Spring AMQP version and listener container configuration.

### Exercise 3. How do these two publish calls differ?

```java
rabbitTemplate.send("", "orders.queue", amqpMessage);
rabbitTemplate.convertAndSend("", "orders.queue", orderCreated);
```

**Answer:** `send` takes an AMQP `Message` already carrying bytes and properties; `convertAndSend` takes a Java object and asks the AMQP converter to build an AMQP `Message` before sending. Both can route via the default exchange `""` if the routing key matches the queue name.

### Exercise 4. Where does the eventType header live?

The publisher executes:

```java
message.getMessageProperties().setHeader("eventType", "order.created");
```

The raw consumer reads `message.getMessageProperties().getHeaders().get("eventType")`, while the typed consumer reads `message.getHeaders().get("eventType")`.

**Answer:** Both reads can return `order.created` **if header mapping is configured to carry this header across the adapter**. Never assume every AMQP property automatically appears in `MessageHeaders` under its exact Java field name.

### Exercise 5. Which type to choose for manual ack?

**Answer:** You can choose **raw AMQP `Message`** to access `getMessageProperties().getDeliveryTag()` and declare `Channel` in the handler when the container uses `AcknowledgeMode.MANUAL`. Spring Messaging headers can also expose delivery tags via the adapter, but for learning manual ack, raw AMQP Message clearly shows delivery metadata and channel scope.

## 11. Selection checklist in real projects

| Need | Usually appropriate choice |
|---|---|
| Direct control over body bytes, content type, and AMQP properties | `org.springframework.amqp.core.Message` |
| Handling DTO/String and headers at the business layer | `org.springframework.messaging.Message<T>` or `@Payload T` |
| Manually constructing bytes and properties when publishing | `RabbitTemplate.send(..., AMQP Message)` |
| Passing a DTO through a converter when publishing | `RabbitTemplate.convertAndSend(..., DTO)` |
| Adding AMQP headers after conversion | `MessagePostProcessor` inside `convertAndSend` |
| Exchanging JSON across multiple services | Choose an explicit JSON converter/schema/data contract |
| Handling delivery tag, redelivery, and manual ack | Inspect raw AMQP properties, `Channel`, and listener ack settings |
| Modifying Spring Messaging headers | `MessageBuilder.fromMessage(...).setHeader(...).build()` |

Before moving to production, define clearly where **messageId**, **correlationId**, **contentType**, schema version, and trace headers live. Ensure you do not log full sensitive payloads/headers, validate untrusted inputs, and monitor delivery outcomes using confirms, acknowledgements, and appropriate retry/DLX flows.

## Key Takeaways

- **Spring AMQP `Message` = `byte[] body` + `MessageProperties`**; it stays close to the RabbitMQ protocol and is used by `RabbitTemplate.send(...)`.
- **Spring Messaging `Message<T>` = `T payload` + `MessageHeaders`**; it fits application-layer processing in `@RabbitListener`.
- `RabbitTemplate.convertAndSend(...)` uses an **AMQP MessageConverter** to build an AMQP `Message` from an object; annotated listeners run conversion and header mapping to supply payloads and Spring Messaging headers.
- Generic `Message<T>` **does not guarantee deserialization on its own**; converter, content type, schema, and type resolution must be configured properly.
- AMQP properties, application headers, and Spring Messaging headers are related concepts yet **not identical**. Use the right API so you do not confuse routing keys, delivery tags, or correlation IDs.
- Understanding message structure is the foundation for reliable asynchronous processing with RabbitTemplate, `@RabbitListener`, exchange/queue/binding routing, delivery confirmations, retries, dead-lettering, transactions, and observability.
