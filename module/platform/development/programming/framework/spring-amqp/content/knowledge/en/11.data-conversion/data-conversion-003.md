# SimpleMessageConverter for byte[], String, and Supported Objects

## 1. Why Does Message Conversion Matter?

In a **Spring AMQP** system connected to RabbitMQ, messages transmitted over AMQP 0-9-1 carry a **body as a byte array**, along with **properties/headers** describing the content and serving the protocol. However, application code typically wants to send a string, a byte array, or a Java object rather than manually encoding every message.

The `org.springframework.amqp.support.converter.SimpleMessageConverter` class provides simple conversion rules between a Java payload and an AMQP `Message`. It is the common default message converter on `RabbitTemplate`; when working with `@RabbitListener`, you need to understand both the AMQP-level converter and the step that maps the payload to method parameters.

This lesson belongs to the **Data Conversion** chapter of the **SPRING_AMQP** module, using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings. Understanding conversion is essential when diagnosing unreadable messages, designing retries/dead-lettering, confirming deliveries, and observing reliable asynchronous systems.

After this lesson, you will be able to:

1. Identify how `SimpleMessageConverter` handles `byte[]`, `String`, and Java objects implementing `Serializable`.
2. Distinguish `toMessage()` from `fromMessage()`, and the roles of `contentType`, `contentEncoding`, and body.
3. Explain why not every POJO is accepted by the default converter.
4. Use `RabbitTemplate.convertAndSend()`, `receiveAndConvert()`, and listeners to receive compatible messages.
5. Detect type mismatches, wrong charsets, missing classes, unsafe deserialization, and cross-language incompatibilities.
6. Recognize when to switch to a more interoperable data format such as JSON.

## 2. Where Does Message Conversion Sit?

On the publisher side, Spring uses `MessageConverter.toMessage` to construct a `Message` containing body bytes and metadata before sending to RabbitMQ. On the consumer side, `MessageConverter.fromMessage` reads the incoming message and decides which Java object to return.

```mermaid
flowchart LR
    O["Java payload<br/>String / byte[] / Serializable"] -->|"toMessage()"| M["AMQP Message<br/>body: byte[]<br/>properties"]
    M -->|"RabbitTemplate.publish"| EX["Exchange"]
    EX -->|"routing key + binding"| Q["Queue"]
    Q -->|"deliver"| R["AMQP Message"]
    R -->|"fromMessage()"| V["Java value<br/>String / byte[] / Object"]
    V --> L["@RabbitListener method"]
```

These are two steps **independent of routing**:

- Exchanges, queues, and bindings only determine where a message is routed.
- The converter determines how the body and metadata are represented as Java types.
- Consumer ACK/NACK determines whether a delivery is confirmed or needs reprocessing.
- Publisher confirms acknowledge the broker publish operation per AMQP; they do not prove the consumer decoded or processed the business payload successfully.

**Key takeaway:** RabbitMQ does not inherently know whether a body byte array represents a `String`, JSON, or a Java object. Clients need a shared convention for data format and headers to encode and decode consistently.

## 3. Which Types Does SimpleMessageConverter Support?

### 3.1. Outbound Path: Java Object → AMQP Message

`SimpleMessageConverter` accepts a Java value and builds the body bytes according to its type:

| Outbound payload | How the body is created | `contentType` typically set | Notes |
| --- | --- | --- | --- |
| `byte[]` | Preserves the bytes as-is | `application/octet-stream` | Does not interpret bytes as text |
| `String` | Encodes string into bytes using configured charset | `text/plain` | May set `contentEncoding` describing the charset |
| `Serializable` other than the two above | Java native serialization to bytes | `application/x-java-serialized-object` | Only works when receiver has compatible classes/runtime and security rules |
| Objects outside the types above | No default encoding path | No valid message | Converter throws an error; choose another converter or convert manually to a supported type |

Some simple types such as `Integer`, `Long`, `ArrayList`, or domain objects **may implement `Serializable`**. When sent via `SimpleMessageConverter`, they take the **Java serialization branch**, rather than automatically becoming numeric strings or JSON.

Distinguish these examples:

```java
rabbitTemplate.convertAndSend(EXCHANGE, KEY, 123);
// Integer implements Serializable -> Java serialized object

rabbitTemplate.convertAndSend(EXCHANGE, KEY, "123");
// String -> body is the bytes of text "123"

rabbitTemplate.convertAndSend(EXCHANGE, KEY, "123".getBytes(StandardCharsets.UTF_8));
// byte[] -> body is three bytes, binary metadata
```

These three snippets may carry the same meaning to a human, yet they **do not share the same wire representation**. Depending on metadata, a consumer may receive `Integer`, `String`, or `byte[]`.

### 3.2. Inbound Path: AMQP Message → Java Value

The primary deciding metadata is the message's `contentType`:

| Incoming message metadata | Typical `SimpleMessageConverter.fromMessage` behavior | Result type |
| --- | --- | --- |
| `text/plain` and text content types recognized by converter | Decodes body into string using appropriate charset | `String` |
| `application/x-java-serialized-object` | Java deserialization, subject to version deserialization restrictions/protections | Restored Java object |
| `application/octet-stream` | Returns body bytes untouched | `byte[]` |
| `application/json` while still using SimpleMessageConverter | Does not automatically parse JSON into a POJO | Typically `byte[]` |
| Missing, unrecognized, or unmatched metadata | Keeps body as bytes | Typically `byte[]` |

**RabbitMQ never automatically turns `application/json` into a Java object just because the content looks like JSON.** If the producer sends JSON, the consumer needs a matching converter/decoder, such as a Jackson-based converter when using JSON with Spring AMQP.

Also never infer the received Java type solely from queue names or routing keys. A single queue may receive messages from multiple producers with different encodings.

### 3.3. How Does Message Body Differ from Properties?

An `org.springframework.amqp.core.Message` contains:

- `byte[] body`: the actual payload bytes transported.
- `MessageProperties`: content type, content encoding, headers, correlation/message ID, delivery mode, and other AMQP properties.

Example:

```text
Message
  body           = [79, 114, 100, 101, 114, 45, 49, 50, 51]  # Order-123
  contentType    = text/plain
  contentEncoding= UTF-8
  messageId      = 2a2e...  # if set by producer
  headers        = {eventType: "orders.created"}  # if set by producer
```

`MessageProperties` tells the receiver how to interpret the body, but the default converter **does not automatically generate `messageId`/`correlationId` or a business schema**. Those must be populated by the application when needed.

## 4. Case 1: `byte[]` Preserves Binary Data

`byte[]` fits when the application already has binary data from another source: thumbnails, documents, Protobuf payloads, compressed blobs, or bytes in a format decoded by downstream components.

### 4.1. Direct Conversion Without a Broker

```java
import java.util.Arrays;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.SimpleMessageConverter;

public class BytesConverterExample {
    public static void main(String[] args) {
        SimpleMessageConverter converter = new SimpleMessageConverter();

        byte[] payload = new byte[] {1, 2, 3, 4};
        Message message =
                converter.toMessage(payload, new MessageProperties());

        System.out.println(message.getMessageProperties().getContentType());
        // application/octet-stream

        Object restored = converter.fromMessage(message);
        byte[] received = (byte[]) restored;

        System.out.println(Arrays.equals(payload, received)); // true
    }
}
```

Never blindly apply `new String(bytes, UTF_8)` to arbitrary binary payloads: bytes that do not represent valid text can become replacement characters and lose data.

### 4.2. Using RabbitTemplate to Send Raw Bytes

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class RawPayloadPublisher {
    private final RabbitTemplate rabbitTemplate;

    public RawPayloadPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendBinary(byte[] payload) {
        rabbitTemplate.convertAndSend(
                "files.events", "files.thumbnail", payload);
    }

    public void sendUtf8AsRawBytes(String value) {
        rabbitTemplate.convertAndSend(
                "files.events",
                "files.thumbnail",
                value.getBytes(StandardCharsets.UTF_8));
    }
}
```

In the second method, even though `value` started as a `String`, the converter **receives `byte[]`** and records binary metadata. A consumer using `SimpleMessageConverter` will not automatically treat it as text. If you intend to send text, pass the `String` directly or explicitly standardize the payload format and metadata.

### 4.3. Inspecting Bytes in a Listener

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BinaryMessageListener {
    @RabbitListener(queues = "files.thumbnail.q")
    public void onBinary(Message message) {
        byte[] bytes = message.getBody();
        // Call the application's decoder and validate size/format.
        System.out.println("Received bytes: " + bytes.length);
    }
}
```

Receiving `Message` directly is useful when you need the bytes **independently of converter decisions** or need to inspect headers. The listener should enforce payload size limits and validate formats to avoid memory pressure or processing malicious data.

## 5. Case 2: `String` and Charsets

### 5.1. How Are Strings Encoded?

`SimpleMessageConverter` turns a `String` into a byte array using the converter's configured default charset (typically **UTF-8**) and sets metadata indicating text content, usually `text/plain` along with an appropriate `contentEncoding`.

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.SimpleMessageConverter;

public class StringConverterExample {
    public static void main(String[] args) {
        SimpleMessageConverter converter = new SimpleMessageConverter();

        String text = "Order created: 123";
        Message message =
                converter.toMessage(text, new MessageProperties());

        System.out.println(message.getMessageProperties().getContentType());
        // text/plain

        Object result = converter.fromMessage(message);
        System.out.println(result.equals(text)); // true
    }
}
```

**Charset issue:** Unicode strings such as `"Đơn hàng đã tạo"` can become corrupted if the producer writes bytes in UTF-8 while the consumer decodes with another charset. For messages originating outside Spring AMQP, confirm that `contentType` and `contentEncoding` **match the actual bytes**, especially when communicating across Java, Node.js, Python, and Go.

### 5.2. Using SimpleMessageConverter with Text Messages from Other Producers

Suppose a non-Java producer sends a message:

```text
body (UTF-8 bytes): "Hello"
contentType: text/plain
contentEncoding: UTF-8
```

`SimpleMessageConverter` has the metadata it needs to return a `String`.

If the same bytes arrive with `application/octet-stream` or a content type not recognized by the text branch, the converter returns `byte[]`. **A body that looks like text does not make the converter guess the charset.**

Depending on the Spring AMQP version, how charset is read from the `charset` parameter in `contentType` versus `contentEncoding` may vary; for reliable interoperability, standardize encoding explicitly and test on the actual client version.

### 5.3. Listener Receiving String

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PlainTextListener {
    @RabbitListener(queues = "notifications.text.q")
    public void receiveText(String text) {
        System.out.println("Text: " + text);
    }
}
```

If the incoming message was sent by a Spring producer as a proper `String` with a compatible `SimpleMessageConverter`, the listener receives text. If the producer sends a JSON body with a binary content type, the listener and argument conversion layer may not receive the expected value; do not assume a listener automatically accepts any `byte[]` as a `String`.

## 6. Case 3: `Serializable` Objects and Java Serialization

For payloads other than `byte[]` or `String`, `SimpleMessageConverter` can only send by default when the object implements `java.io.Serializable`. The converter uses **Java native serialization** and sets content type `application/x-java-serialized-object`.

### 6.1. Order Object Example

```java
package example.events;

import java.io.Serial;
import java.io.Serializable;

public class OrderCreatedEvent implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private final String orderId;
    private final long createdAtEpochMillis;

    public OrderCreatedEvent(String orderId, long createdAtEpochMillis) {
        this.orderId = orderId;
        this.createdAtEpochMillis = createdAtEpochMillis;
    }

    public String getOrderId() {
        return orderId;
    }

    public long getCreatedAtEpochMillis() {
        return createdAtEpochMillis;
    }
}
```

Direct conversion:

```java
import example.events.OrderCreatedEvent;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.SimpleMessageConverter;

public class SerializableConverterExample {
    public static void main(String[] args) {
        SimpleMessageConverter converter = new SimpleMessageConverter();

        OrderCreatedEvent event =
                new OrderCreatedEvent("order-123", System.currentTimeMillis());

        Message message =
                converter.toMessage(event, new MessageProperties());

        System.out.println(message.getMessageProperties().getContentType());
        // application/x-java-serialized-object

        Object restored = converter.fromMessage(message);
        OrderCreatedEvent copy = (OrderCreatedEvent) restored;
        System.out.println(copy.getOrderId());
    }
}
```

This snippet illustrates **the technical mechanism** in a controlled Java environment. It is **not a recommendation** to use Java native serialization for microservice communication or with untrusted systems.

### 6.2. Key Facts About Java Serialization

- The entire object graph must be serializable; a single non-serializable field can cause serialization to fail (unless marked transient or handled appropriately).
- The consumer must have a compatible class and class-loading setup; missing classes or structural mismatches can cause `ClassNotFoundException`, `InvalidClassException`, or other deserialization errors.
- `serialVersionUID` helps verify class serialization compatibility; **it is not a complete business schema versioning mechanism**.
- Java-serialized payloads **are not JSON**, cannot be read natively by Python/Node.js applications, and tie the wire format to the Java ecosystem.
- Java deserialization of untrusted data carries security risks, including gadget chain execution from classes on the classpath. Avoid using it with messages from untrusted sources; apply deserialization restrictions and keep libraries updated when forced to use it.

### 6.3. Allowed-List and Data Source Controls

Spring AMQP versions provide mechanisms to restrict classes allowed for deserialization in Java-serialization converters, such as configuring **allowed-list patterns** depending on the API/version. Conceptual example:

```text
Only deserialize classes belonging to the controlled domain
  example.events.*
Do not allow public sources to send unauthenticated Java-serialized payloads
Enforce message size limits, publish permissions, and audit classpath dependencies
```

Do not assume an allowed-list alone guarantees complete deserialization safety: safety also depends on the allowed class list, library dependencies on the classpath, producer permissions, authentication, and runtime patch levels.

**Recommendation for new deployments:** use JSON with a converter supporting safe schema/type mapping, or a contract-based format like Avro/Protobuf when requirements fit; never use Java serialization merely to avoid configuring a converter.

### 6.4. POJO Not Implementing Serializable

An ordinary Java class:

```java
public final class OrderDraft {
    private final String orderId;

    public OrderDraft(String orderId) {
        this.orderId = orderId;
    }

    public String getOrderId() {
        return orderId;
    }
}
```

If this class neither implements `Serializable` nor is `String`/`byte[]`, the following call has no default conversion branch:

```java
rabbitTemplate.convertAndSend(
        "orders.events", "orders.created", new OrderDraft("order-123"));
```

The converter will throw a payload conversion error (the exact exception type/message depends on the version). **Do not mechanically add `implements Serializable`** when the goal is microservice interoperability: choose an explicitly designed message format such as JSON.

## 7. Usage in Spring Boot with RabbitTemplate and @RabbitListener

### 7.1. Dependency and Connection

Maven example with Spring Boot:

```xml
<!-- Spring Boot BOM manages compatible versions -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Example `application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

In standard configurations, `RabbitTemplate` defaults to `SimpleMessageConverter`. If the application registers another `MessageConverter` bean or defines a custom factory/template, the active converter may differ. **Do not rely on default assumptions when debugging production messages; verify the actual beans and listener containers in use.**

RabbitMQ's default `guest` account typically restricts connections to localhost. In deployed environments, create dedicated users/vhosts and grant appropriate permissions.

### 7.2. Declaring a Simple Topology

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "billing.orders";
    public static final String KEY = "orders.created";

    @Bean
    TopicExchange orderEventsExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue billingOrdersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding billingOrdersBinding(
            TopicExchange orderEventsExchange,
            Queue billingOrdersQueue) {
        return BindingBuilder.bind(billingOrdersQueue)
                .to(orderEventsExchange)
                .with(KEY);
    }
}
```

When `RabbitAdmin` is properly configured and the broker permits declarations, Spring can create the exchange, queue, and binding from those beans. Declarations enable routing, but **they do not alter how `SimpleMessageConverter` encodes the body**.

### 7.3. RabbitTemplate: `send` vs. `convertAndSend`

The two API groups serve different purposes:

| API | Input | Does the converter participate? |
| --- | --- | --- |
| `send(exchange, routingKey, Message)` | Pre-built AMQP `Message` (body bytes + properties) | No need to convert an Object into a Message again |
| `convertAndSend(exchange, routingKey, Object)` | Java object (`String`, `byte[]`, `Serializable`...) | Yes, template calls `MessageConverter.toMessage()` |
| `receive(queue)` | Fetches AMQP Message from queue | Returns raw `Message` |
| `receiveAndConvert(queue)` | Fetches message then converts | Yes, calls `MessageConverter.fromMessage()` |
| `@RabbitListener` | Container receives AMQP message | Has an AMQP conversion layer and a parameter-mapping layer depending on listener setup |

An example sending different payload forms:

```java
package example.messaging;

import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate template;

    public OrdersPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void sendText(String eventId) {
        template.convertAndSend(
                OrdersTopology.EXCHANGE, OrdersTopology.KEY, eventId);
    }

    public void sendRawBytes(byte[] bytes) {
        template.convertAndSend(
                OrdersTopology.EXCHANGE, OrdersTopology.KEY, bytes);
    }

    public void sendPreparedText(String eventId) {
        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
        properties.setContentEncoding("UTF-8");
        Message message = new Message(
                eventId.getBytes(StandardCharsets.UTF_8), properties);

        template.send(OrdersTopology.EXCHANGE, OrdersTopology.KEY, message);
    }
}
```

`sendPreparedText()` constructs the body and properties directly and calls `send`, so **`SimpleMessageConverter` does not participate on the outbound side** here. Yet a consumer using `SimpleMessageConverter` can still convert the `Message` back to `String` because the metadata was set appropriately.

### 7.4. Typed Listener Consumption

```java
package example.messaging;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListeners {
    // Example: queue with a contract to receive only text messages.
    @RabbitListener(queues = "billing.text.orders")
    public void onText(String eventId) {
        System.out.println("Received text event: " + eventId);
    }

    // Example: queue with a contract to receive binary data.
    @RabbitListener(queues = "billing.binary.orders")
    public void onBinary(Message message) {
        byte[] bytes = message.getBody();
        System.out.println("Binary payload bytes: " + bytes.length);
    }
}
```

These are **two separate example queues** illustrating contracts per payload type; they must be declared and bound separately before running. Do not blindly point these listeners at `billing.orders` from section 7.2 without matching queue names.

If you must use the single `billing.orders` queue with multiple formats, the listener should accept `Message` or a uniformly structured event envelope, read metadata to classify, and convert in a controlled manner. Avoid placing a `String` handler on a queue carrying a mix of Java-serialized objects and raw binary data.

## 8. Conversion in @RabbitListener Can Have Two Layers

Distinguish between:

1. **AMQP message conversion**: converts `org.springframework.amqp.core.Message` (body + properties) into a Java payload. `SimpleMessageConverter` participates here if configured.
2. **Method-argument conversion**: the listener infrastructure maps the payload to the `@RabbitListener` parameter type, potentially using another converter/handler. This belongs to Spring Messaging and the listener adapter.

```mermaid
flowchart TD
    Q["RabbitMQ Queue"] --> RAW["AMQP Message<br/>body + properties"]
    RAW --> CONV["AMQP MessageConverter<br/>SimpleMessageConverter"]
    CONV --> PAY["Java Payload<br/>byte[] / String / Serializable"]
    PAY --> ARG["Listener argument conversion<br/>method signature"]
    ARG --> LIST["@RabbitListener handler"]
```

For instance, the AMQP-level converter may return `byte[]` when `contentType=application/json`. Whether the listener receives a converted DTO or throws an error **depends on the actual listener converter configuration**; not all behavior can be attributed solely to `SimpleMessageConverter`.

If you need to receive JSON POJOs, configure an appropriate JSON converter and test end-to-end with a real producer. Class/converter names may vary across Spring AMQP versions, such as variants of Jackson-based converters; do not mix API examples from two major versions without checking your running release.

## 9. What Happens to JSON Content Under SimpleMessageConverter?

Suppose another producer sends:

```text
contentType: application/json
body (UTF-8):
{"eventId":"evt-12","orderId":"ord-45","type":"orders.created"}
```

When `SimpleMessageConverter.fromMessage` receives this message, there is **no built-in JSON-to-POJO branch**. Typically, it returns **`byte[]`**. Merely changing `contentType` to `text/plain` allows reading it as a string, yet **still does not convert the JSON into a Java DTO**.

### 9.1. Explicit Application-Side Conversion with Jackson

An illustrative approach when intentionally receiving raw bytes is using a JSON reader after verifying `contentType`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;

public class JsonBodyDecoder {
    private final ObjectMapper mapper = new ObjectMapper();

    public OrderCreatedPayload decode(Message message) throws Exception {
        String contentType =
                message.getMessageProperties().getContentType();

        if (contentType == null ||
                !contentType.toLowerCase().startsWith("application/json")) {
            throw new IllegalArgumentException("Expected JSON contentType");
        }

        return mapper.readValue(
                message.getBody(), OrderCreatedPayload.class);
    }

    public static class OrderCreatedPayload {
        public String eventId;
        public String orderId;
        public String type;
    }
}
```

This snippet requires the appropriate Jackson dependency and is structured as a **standalone decoder**; simply having Jackson on the classpath does not make `SimpleMessageConverter` parse JSON automatically.

In Spring applications, it is usually better to register a **JSON message converter** on `RabbitTemplate` and the listener container rather than writing manual decoders per method. When both sides agree on a JSON contract, the code becomes easier to maintain and interoperate with non-Java producers.

### 9.2. Which Converter Should You Choose?

| Need | Approach |
| --- | --- |
| Sending plain text, IDs, or small String commands | `SimpleMessageConverter` with `String` |
| Sending pre-encoded opaque payloads | `SimpleMessageConverter` with `byte[]`, plus an explicit binary contract |
| Debugging Java serialized objects in a controlled internal env | `Serializable` + `SimpleMessageConverter`, weighing security and compatibility risks |
| Exchanging POJOs across Java services or multiple languages | A JSON converter or a schema-based codec |
| Messages with evolving schemas and long-term replay | Versioned contract with clear schema evolution compatibility; avoid Java native serialization |

## 10. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `convertAndSend` fails on a POJO | Object is not `String`/`byte[]`/`Serializable`; converter cannot encode it | Use a JSON converter or explicit encoding; check template's converter |
| Listener expects `String` but sees `byte[]` | Content type not recognized as text; producer sent raw bytes | Check `contentType`/`contentEncoding`, producer and listener contracts |
| Vietnamese text/diacritics corrupted | Producer and consumer use different charsets | Standardize on UTF-8, inspect encoding headers and raw bytes |
| Java object fails to deserialize | Missing class, incompatible `serialVersionUID`/class version, class policy block | Avoid cross-service native serialization; check exception and contract version |
| `application/json` yet returns `byte[]` | `SimpleMessageConverter` does not parse JSON | Use a JSON converter or corresponding decoder |
| Same queue sometimes gets `String` and sometimes `Serializable` | Producer mixes formats | Standardize event format, `contentType`, and schema; avoid single-type handler |
| Converter error occurs before listener method | Failure in AMQP conversion or argument resolution | Check listener error handler, converter config, reject/requeue/DLQ; log metadata |
| Retrying the same message fails conversion every time | Permanently broken payload/type/headers | Fix producer/schema, route unrecoverable errors to appropriate handling |
| Consumer receives Java object from untrusted source | Uncontrolled deserialization | Block or restrict Java deserialization; prefer safer data formats |
| Publisher confirm ACKs yet consumer fails to process | Confirm only verifies publish, not conversion or handler success | Monitor consumer, conversion errors, ack/nack, and DLQ |

### 10.1. Distinguishing Conversion Failure from Routing Failure

```mermaid
flowchart TD
    P["RabbitTemplate convertAndSend"] --> PRE{"toMessage succeeds?"}
    PRE -->|No| ERR["Publisher-side error<br/>not published yet"]
    PRE -->|Yes| EX["Exchange / binding routes message"]
    EX --> ROUTE{"Destination queue exists?"}
    ROUTE -->|No| RET["Unroutable:<br/>returns / alternate exchange"]
    ROUTE -->|Yes| Q["Queue receives body + properties"]
    Q --> CV{"Listener converts successfully?"}
    CV -->|No| FAIL["Conversion/argument error<br/>error handler, requeue/DLQ"]
    CV -->|Yes| BIZ["Run business handler"]
    BIZ --> ACK["Ack per listener policy"]
```

Errors in `toMessage()` occur **before publishing**. Errors in `fromMessage()` or listener argument conversion occur **after the broker has routed and delivered the message to the consumer**. The two scenarios require different handling.

Never conclude a message failed to reach a listener due to a wrong binding if the broker recorded delivery while the converter threw an exception before invoking the listener method.

### 10.2. How Conversion Failures Relate to Ack, Retry, and Dead-Lettering

In Spring AMQP, conversion or argument-binding errors can be raised before the `@RabbitListener` method runs. The listener error handler/container decides reject/requeue behavior based on configuration and exception type. Some conversion exceptions are treated as fatal/non-recoverable by default error handlers, though **exact details vary across versions and setups**; never rely on an assumed automatic behavior without testing.

For consistent error handling:

1. Distinguish transient errors (database, network) from permanent format errors.
2. Do not infinitely retry messages with wrong content types or missing classes.
3. Configure reject without requeue/DLX or quarantine unfixable messages.
4. When using a DLQ, verify the DLX, routing key, target queue, and retention limits.
5. Log `messageId`, `contentType`, `contentEncoding`, routing key, and error code; avoid logging full sensitive payloads.
6. Keep event IDs stable to prevent duplicate side effects upon redelivery/replay.

## 11. Security and Interoperability

### 11.1. Why Is Java Deserialization Risky?

Java native serialization can reconstruct an arbitrary object graph from bytes. That process may trigger logic on classes present on the classpath, creating security risks if bytes are attacker-controlled. Therefore, **never deserialize arbitrary Java objects from queues with untrusted producers**, even when the application thinks it is merely "receiving a DTO."

Apply these practices:

- Authenticate producers and enforce fine-grained write permissions per exchange/routing key.
- Reject Java serialization formats when interacting with untrusted sources.
- For legacy cases where receiving them is unavoidable, restrict allowed classes and verify the allowed-list configuration for your Spring AMQP version.
- Enforce body size limits, monitor converter exceptions, and keep runtime/dependencies patched.
- For new business events, prefer JSON/Avro/Protobuf with schema validation and explicit versioning policies.

### 11.2. Treat Message Format as a Formal Contract

Instead of merely agreeing that "the producer sends an Object," document explicitly:

```yaml
eventType: orders.created
schemaVersion: 1
contentType: application/json
contentEncoding: UTF-8
bodySchema:
  eventId: string
  orderId: string
  occurredAt: ISO-8601 string
```

This is an **example data contract**, not automatic `SimpleMessageConverter` configuration. If choosing JSON, use an actual JSON converter/codec and test compatibility whenever adding or removing fields.

Systems with multiple consumers also need to handle multiple versions of an event contract; falling back to Java serialization to "save mapping effort" makes upgrading producers and consumers much harder.

## 12. Testing Conversion Without RabbitMQ

You can write simple unit tests that invoke the converter directly. The goal is to verify the **converted payload value** and metadata, not routing or broker behavior.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.SimpleMessageConverter;

class SimpleMessageConverterTest {
    private final SimpleMessageConverter converter =
            new SimpleMessageConverter();

    @Test
    void stringRoundTrip() {
        String original = "Order 42";
        Message message =
                converter.toMessage(original, new MessageProperties());

        assertEquals("text/plain",
                message.getMessageProperties().getContentType());
        assertEquals(original, converter.fromMessage(message));
    }

    @Test
    void bytesRoundTrip() {
        byte[] original = new byte[] {1, 2, 3};
        Message message =
                converter.toMessage(original, new MessageProperties());

        assertEquals("application/octet-stream",
                message.getMessageProperties().getContentType());
        assertArrayEquals(original, (byte[]) converter.fromMessage(message));
    }

    @Test
    void jsonContentTypeIsNotParsedAutomatically() {
        MessageProperties properties = new MessageProperties();
        properties.setContentType("application/json");
        byte[] raw = "{\"orderId\":\"42\"}"
                .getBytes(StandardCharsets.UTF_8);

        Message message = new Message(raw, properties);
        assertInstanceOf(byte[].class, converter.fromMessage(message));
    }
}
```

Note when implementing real code: the `jsonContentTypeIsNotParsedAutomatically` example uses a properly escaped Java JSON string (see snippet). This test requires no broker and cleanly demonstrates that `SimpleMessageConverter` **does not parse JSON**.

### 12.1. Integration Testing with Local/Test RabbitMQ

After unit tests verify converter behavior, use a test broker to exercise the full path:

1. Declare exchange `orders.events`, queue `billing.orders`, and binding `orders.created`.
2. Send a `String` via `RabbitTemplate.convertAndSend`; verify metadata and received payload in the listener.
3. Send non-UTF-8 `byte[]` data; have the listener accept raw `Message` and verify bytes arrive unmodified.
4. Send a Java `Serializable` object in a safe environment with matching consumer classes; observe compatibility constraints and deserialization handling.
5. Send JSON bytes with `application/json` while keeping `SimpleMessageConverter`; verify the AMQP receiver gets `byte[]` rather than a DTO.
6. Switch to an appropriate JSON converter and retest; do not merely change `contentType`.
7. Publish a message with a mismatched content type in the lab; observe the listener error handler, nack/requeue, DLQ, and logs.
8. Observe publisher confirms separately from listener processing results.

Never test Java deserialization with untrusted payloads or intentionally send malformed messages to production queues.

## 13. Practical Notes When Using RabbitTemplate

### 13.1. `MessagePostProcessor` Does Not Replace a Converter

`RabbitTemplate` provides overloads to adjust a `Message` after conversion, for example setting message IDs or headers:

```java
rabbitTemplate.convertAndSend(
        OrdersTopology.EXCHANGE,
        OrdersTopology.KEY,
        "order-123",
        message -> {
            message.getMessageProperties().setMessageId("evt-123");
            message.getMessageProperties()
                    .setHeader("eventType", "orders.created");
            return message;
        });
```

`MessagePostProcessor` can adjust metadata or the body before publishing, but it does not replace the role of a dedicated converter. Setting a JSON header on a Java-serialized body **breaks the contract** even if the broker accepts the bytes.

### 13.2. Which Converter Is Actually Used?

You can configure the converter on a manually constructed template:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.SimpleMessageConverter;

public RabbitTemplate createTemplate(ConnectionFactory connectionFactory) {
    RabbitTemplate template = new RabbitTemplate(connectionFactory);
    template.setMessageConverter(new SimpleMessageConverter());
    return template;
}
```

This snippet illustrates the API; there is no need to create an extra `RabbitTemplate` bean if Spring Boot already auto-configures one. For `@RabbitListener`, inspect the converter configured on the listener container/factory and the argument resolution layer; **setting a converter on one template does not automatically ensure every listener uses it**.

### 13.3. Message Format Does Not Guarantee Delivery

Even when String/binary/Serializable conversion succeeds:

- The broker might fail to route the message to a queue; configure proper bindings and publisher returns/alternate exchanges as needed.
- Publishing can yield an uncertain outcome if the connection drops; publisher confirms, outbox patterns, and controlled retries address this.
- A listener may receive a message again if it crashes before acking; handle idempotently.
- A message can remain unreadable due to incompatible converters even while the broker and queue are healthy.
- Retry and DLX configurations must separate unfixable data errors from transient infrastructure errors; otherwise a poison message loop emerges.

## 14. Checklist and Self-Assessment Questions

### Implementation Checklist

- [ ] Every queue has an explicit contract for `contentType`, charset, payload type, and schema version.
- [ ] Publishers know whether they call `send` or `convertAndSend` and which converter is actually active.
- [ ] Use `String` for text; `byte[]` for truly opaque binary bytes; avoid Java serialization across services unless strictly controlled.
- [ ] Do not expect `SimpleMessageConverter` to parse JSON automatically or handle non-`Serializable` POJOs.
- [ ] Listeners have a strategy to handle malformed payloads before the business method is invoked.
- [ ] Log relevant metadata without logging sensitive payloads.
- [ ] Configure publisher confirms/returns, ACK/NACK, and DLQ matching reliability requirements.
- [ ] Verify consumer idempotency against redelivered messages.
- [ ] Cross-language communication uses standard formats with schemas/versions.
- [ ] Both converter unit tests and end-to-end integration tests with broker, producer, and consumer have been executed.

### Self-Assessment Questions

1. Why can `convertAndSend(..., "123")`, `convertAndSend(..., 123)`, and `convertAndSend(..., new byte[] {49,50,51})` produce three different wire formats?
2. What will `SimpleMessageConverter` do with `application/json` containing valid JSON? Why?
3. What happens when a POJO that does not implement `Serializable` is sent through the default converter?
4. Which problem does `serialVersionUID` solve, and which problems does it **not** solve when multiple services read Java-serialized events?
5. Why shouldn't you arbitrarily apply `new String(bytes)` to decode an `application/octet-stream` message?
6. If a listener receives a raw `Message`, what else must the application rely on to verify the body's format?
7. A producer sends UTF-8 while the consumer reads with a different charset. What are the symptoms and diagnostic steps?
8. The converter fails before the listener method is invoked: should that message be retried infinitely? How should the DLQ/error handler be designed?
9. Why does a publisher confirm ACK not mean the consumer deserialized the message successfully?
10. When should you prefer a JSON converter over Java native serialization even when both producer and consumer are written in Java?

**Remember:** `SimpleMessageConverter` has three main outbound branches: **`byte[]` keeps raw bytes, `String` encodes to text, and `Serializable` uses Java native serialization**. On the inbound side, `contentType` and charset dictate decoding; JSON does not magically become a DTO. For a reliable Spring AMQP system, establish a shared data contract, choose the right converter, safeguard deserialization, and pair conversion with proper routing, publisher confirms, ACK/NACK, retry/dead-lettering, and observability.
