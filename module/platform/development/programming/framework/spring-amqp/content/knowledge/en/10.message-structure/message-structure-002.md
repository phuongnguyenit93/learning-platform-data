# MessageBuilder and MessagePropertiesBuilder in Spring AMQP

An `order.created` event sent through RabbitMQ typically consists of **business content** and **message descriptive metadata**. The content may be a string, JSON, or a byte sequence; the descriptive part specifies the data type, event identifier, correlation ID, priority, time-to-live, and application-defined headers. If you focus only on the payload and ignore metadata, the system may decode with the wrong encoding, struggle to trace errors, or process duplicates during retries.

In the **Message Structure** chapter, Spring AMQP provides two convenient tools:

- **`MessageBuilder`:** builds a `Message` object consisting of **`byte[] body`** and **`MessageProperties`**.
- **`MessagePropertiesBuilder`:** builds a standalone `MessageProperties` object, useful when standardizing metadata or reusing property configurations across different messages.

This lesson guides you through using these builders when publishing with `RabbitTemplate`, receiving with `@RabbitListener`, combining exchanges/queues/bindings, and observing messages. Metadata is part of reliable asynchronous processing design alongside publisher confirms, consumer acknowledgements, retries, dead-lettering, and transactions.

After this lesson, you will be able to build messages with consistent body and metadata; know which properties affect the broker and which serve only the application; and verify them on the consumer side.

## 1. What does a Spring AMQP Message contain?

An `org.springframework.amqp.core.Message` object in Spring AMQP has two main components:

```mermaid
flowchart LR
    APP["Java Application"] --> M["Spring AMQP Message"]
    M --> BODY["byte[] body<br/>Payload"]
    M --> PROPS["MessageProperties"]
    PROPS --> STD["Standard properties<br/>contentType, messageId,<br/>deliveryMode, expiration..."]
    PROPS --> HEAD["headers<br/>eventType, traceId, schemaVersion..."]
    M --> SEND["RabbitTemplate.send(...)"]
    SEND --> EX["Exchange and routing key"]
    EX --> Q["RabbitMQ Queue"]
```

Example design of an event:

| Part | Illustrative value | Purpose |
| --- | --- | --- |
| `body` | UTF-8 byte sequence of `ORD-1001` | Business data |
| `contentType` | `text/plain` | Data type hint for consumer/converter |
| `contentEncoding` | `UTF-8` | Body decoding convention |
| `messageId` | `evt-order-1001-created` | Message/event identifier for tracking and deduplication |
| `type` | `order.created` | Application-level content classification |
| `headers["schemaVersion"]` | `1` | Supports data contract versioning |
| `deliveryMode` | `PERSISTENT` | Requests the broker to store the message persistently per applicable mechanism |
| `routingKey` on publish | `order.created` | Selects bindings to route to a queue |

**Important distinction:** the routing key used in `RabbitTemplate.send(exchange, routingKey, message)` is a **publish parameter**, not an arbitrary header that the broker reads to route. The consumer can obtain the *received routing key* in `MessageProperties` after the broker delivers the message.

### 1.1. The body is bytes; it does not carry a Java type on its own

Over AMQP 0-9-1 on the wire, the message body is raw byte data. Spring can convert a Java object into bytes via a `MessageConverter`, whereas `MessageBuilder` works directly with `byte[]`. Therefore:

- Strings must be encoded explicitly, for example with `StandardCharsets.UTF_8`.
- JSON should be produced by a real serializer rather than ad-hoc string concatenation in production applications.
- The consumer must agree on body decoding with the publisher; `contentType` and `contentEncoding` are only metadata and **do not automatically turn wrongly encoded bytes into valid data**.

## 2. MessageBuilder: building body and properties in one fluent call

`MessageBuilder` is used when you already have the payload `byte[]` and want to configure metadata in the same expression.

### 2.1. Basic example

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;

public class OrderMessages {

    public static Message orderCreated(String orderId, String eventId) {
        byte[] body = orderId.getBytes(StandardCharsets.UTF_8);

        return MessageBuilder.withBody(body)
                .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
                .setContentEncoding(StandardCharsets.UTF_8.name())
                .setMessageId(eventId)
                .setType("order.created")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setHeader("schemaVersion", 1)
                .setHeader("producer", "order-service")
                .build();
    }
}
```

What happens step by step:

1. `withBody(byte[])` accepts the message content.
2. The `set...` methods populate metadata in `MessageProperties`.
3. `setHeader(name, value)` adds application-defined headers.
4. `build()` returns a `Message` ready for `RabbitTemplate.send(...)`.

`build()` **does not send the message** and **does not declare any queue/exchange**. It only constructs the object on the Java side.

### 2.2. Why use `withClonedBody`?

A `byte[]` can be mutated after creation. If code holds a reference to the same byte array and modifies it while the message is being prepared or sent, the content may no longer match what was intended.

`MessageBuilder` provides **`withClonedBody(byte[])`** to copy the array when constructing the message. For example:

```java
byte[] reusableBuffer = "ORD-1001"
        .getBytes(StandardCharsets.UTF_8);

Message safeMessage = MessageBuilder
        .withClonedBody(reusableBuffer)
        .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
        .setContentEncoding("UTF-8")
        .build();

// Modifying reusableBuffer later does not change the cloned body.
reusableBuffer[0] = (byte) 'X';
```

Cloning incurs extra memory allocation/copying overhead; it is only needed when the input array might continue to be modified. In examples where `String.getBytes(...)` creates a fresh byte array that is not mutated afterward, `withBody(...)` is usually clear enough.

Additionally, the API provides ways to initialize from an existing `Message` such as `fromMessage(...)` and cloning variants to build a new message based on an existing one. When writing retry or forwarding logic, be clear about **sharing references with the original versus cloning** to avoid unintended mutations; do not change metadata as a way to “refresh” an event ID and break deduplication.

### 2.3. Useful fields on the builder

| Common method | Property set | Role |
| --- | --- | --- |
| `setContentType(...)` | `contentType` | Data format such as text, JSON, binary, etc. |
| `setContentEncoding(...)` | `contentEncoding` | Encoding convention, typically UTF-8 for text |
| `setMessageId(...)` | `messageId` | Message identifier assigned by the publisher |
| `setCorrelationId(...)` | `correlationId` | Links request–reply, traces, or business workflows |
| `setType(...)` | `type` | Identifies the event kind |
| `setReplyTo(...)` | `replyTo` | Specifies where to send responses in request–reply |
| `setDeliveryMode(...)` | `deliveryMode` | `PERSISTENT` or `NON_PERSISTENT` |
| `setExpiration(...)` | `expiration` | Message TTL represented as a string of milliseconds |
| `setPriority(...)` | `priority` | Priority hint when the queue supports it |
| `setHeader(k, v)` | `headers` | Application-specific metadata |

Not all metadata affects the broker. For example, `messageId` and `schemaVersion` usually serve business logic, whereas `expiration` and `deliveryMode` affect broker storage and delivery policies.

## 3. MessagePropertiesBuilder: building metadata separately

When you want to build `MessageProperties` first and combine it with the payload later, use `MessagePropertiesBuilder`.

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.MessagePropertiesBuilder;

public class OrderMessageFactory {

    public static Message create(String orderId, String eventId) {
        MessageProperties properties = MessagePropertiesBuilder.newInstance()
                .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
                .setContentEncoding("UTF-8")
                .setMessageId(eventId)
                .setType("order.created")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setHeader("schemaVersion", 1)
                .setHeader("producer", "order-service")
                .build();

        byte[] body = orderId.getBytes(StandardCharsets.UTF_8);
        return new Message(body, properties);
    }
}
```

The result has the exact same meaning as the `MessageBuilder` example in section 2: a `Message` with body and properties. The difference lies mainly in **code organization**.

| Scenario | Convenient builder |
| --- | --- |
| You have the body and want to build the complete message in one chain | `MessageBuilder` |
| You need a helper that constructs standard metadata from domain data | `MessagePropertiesBuilder` |
| Adding metadata to an existing message | Use a builder initialized from the old message/properties, watching out for cloning |
| Using `RabbitTemplate.convertAndSend(...)` with a Java object | Usually let the converter build `Message`, customizing via `MessagePostProcessor` when needed |

You will also find APIs like `MessagePropertiesBuilder.fromProperties(...)` and `fromClonedProperties(...)`. When recreating metadata from an existing object, choose between **reusing** and **cloning** intentionally; in particular, avoid mutating a shared `MessageProperties` instance across concurrent threads.

> **Note on mutability:** `MessageProperties` and its `headers` map are mutable objects. Do not create a shared instance and treat it like a mutable singleton for thousands of concurrent messages. Creating properties per message, or cloning before editing, makes code easier to reason about.

## 4. Body, properties, and headers: who reads which values?

Metadata is generally divided into **standard AMQP fields** and **application headers**.

### 4.1. Typical AMQP fields

| Field | Practical meaning | Notes |
| --- | --- | --- |
| `contentType` | Body type: `text/plain`, `application/json`, ... | Consumer/converter must understand the format |
| `contentEncoding` | How the body is encoded | Must match the actual bytes |
| `deliveryMode` | Choice of persistent or non-persistent | Does not automatically guarantee “exactly-once” or zero message loss |
| `messageId` | Identifier assigned by publisher | RabbitMQ does not automatically deduplicate by messageId |
| `correlationId` | Ties together messages belonging to the same flow | Useful for RPC and tracing |
| `replyTo` | Destination for responses | Does not automatically create a response consumer |
| `expiration` | TTL in milliseconds as a string | Expiration may result in dropping or dead-lettering depending on the queue |
| `priority` | Priority level if supported by the queue | Does not behave identically across all queue types |

### 4.2. Application headers

Application-set headers help consumers understand the schema and handle errors:

```java
Message message = MessageBuilder
        .withBody("ORD-1001".getBytes(StandardCharsets.UTF_8))
        .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
        .setHeader("eventType", "order.created")
        .setHeader("schemaVersion", 2)
        .setHeader("tenant", "tenant-a")
        .build();
```

A useful design rule is to **use small metadata values with stable types**:

- Use `schemaVersion` to tell consumers how to read newer payload versions.
- Use event ID / correlation ID for tracing and duplicate handling.
- Avoid putting access tokens, passwords, or sensitive data into headers without appropriate protection.
- Avoid storing arbitrary Java objects in headers; AMQP 0-9-1 only supports compatible field table value types. Complex Java objects should be normalized into strings/numbers/bytes or placed in the body according to the schema.

**Do not confuse message headers with queue arguments**: `x-queue-type`, `x-dead-letter-exchange`, or queue limits are set when declaring the **queue**; putting a header with a similar name on a message does not change the queue's type or DLX.

### 4.3. Properties received back from the broker

When a consumer receives a message, `MessageProperties` can also carry information **added during delivery**, such as received exchange, received routing key, delivery tag, and the redelivered flag. This is observational data on the receiving side.

Do not try to “simulate” broker delivery properties by setting a `receivedRoutingKey` header on the publisher. Actual routing is determined by the exchange/binding and publish parameters. Inside the listener, you can read:

```java
MessageProperties props = receivedMessage.getMessageProperties();

String eventId = props.getMessageId();
String routingKey = props.getReceivedRoutingKey();
boolean redelivered = props.isRedelivered();
Object version = props.getHeaders().get("schemaVersion");
```

`redelivered=true` helps recognize a possible redelivery, but it is not the sole reliable mechanism for determining **whether the event has already been processed by business logic**. You need idempotency keyed by event ID or business key.

## 5. Complete Spring AMQP Example: publishing and consuming a message

We use a topic exchange `orders.events`, queue `orders.created`, and binding key `order.created`.

### 5.1. Declaring topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {

    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    public TopicExchange orderExchange() {
        return ExchangeBuilder.topicExchange(EXCHANGE)
                .durable(true)
                .build();
    }

    @Bean
    public Queue orderQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding orderBinding(Queue orderQueue, TopicExchange orderExchange) {
        return BindingBuilder.bind(orderQueue)
                .to(orderExchange)
                .with(ROUTING_KEY);
    }
}
```

When the application uses an appropriate `RabbitAdmin` configuration, Spring can declare these three beans on the broker. The exchange/queue/binding reside in the **connection's virtual host**. The RabbitMQ user must have the corresponding permissions to declare and send/receive.

### 5.2. Connection configuration

```yaml
# application.yml, illustrating Spring Rabbit configuration
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/orders}
```

In production, manage credentials via secrets or environment variables, and avoid committing real passwords to the repository.

### 5.3. Publisher using MessageBuilder and send

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    // eventId must remain stable across retries of the same event.
    public void created(String orderId, String eventId) {
        Message message = MessageBuilder
                .withBody(orderId.getBytes(StandardCharsets.UTF_8))
                .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
                .setContentEncoding("UTF-8")
                .setMessageId(eventId)
                .setType("order.created")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setHeader("schemaVersion", 1)
                .build();

        rabbitTemplate.send(
                OrderTopology.EXCHANGE,
                OrderTopology.ROUTING_KEY,
                message);
    }
}
```

Here, `send(...)` receives a **fully constructed `Message`**. The publisher decides the exchange/routing key via the arguments to `send`. Adding `setType("order.created")` to properties does not make RabbitMQ automatically route by the `type` field when using a topic exchange.

### 5.4. Consumer reading body and properties

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedConsumer {

    @RabbitListener(queues = OrderTopology.QUEUE)
    public void onMessage(Message message) {
        byte[] body = message.getBody();
        MessageProperties props = message.getMessageProperties();

        String orderId = new String(body, StandardCharsets.UTF_8);
        String eventId = props.getMessageId();
        String routingKey = props.getReceivedRoutingKey();
        Object schemaVersion = props.getHeaders().get("schemaVersion");

        System.out.printf(
                "eventId=%s routingKey=%s version=%s orderId=%s%n",
                eventId, routingKey, schemaVersion, orderId);

        // Production app: check idempotency and execute business logic
        // before the listener completes successfully.
    }
}
```

In the default example, if the listener container is in Spring AMQP's **AUTO** mode, it sends the consumer acknowledgement after the handler method finishes successfully. This is not done by `MessageBuilder` and does not mean the publisher received a confirm.

An event that is not properly ACKed can be redelivered. **`messageId` is only an identifier; RabbitMQ does not automatically filter duplicates by this field**. The consumer needs to store processed event ID states or use data constraints to achieve idempotency.

## 6. Distinguishing send(...) from convertAndSend(...)

Two common ways to publish via `RabbitTemplate`:

| API | Input | Who builds the byte body and message properties? |
| --- | --- | --- |
| `send(exchange, routingKey, Message)` | `Message` object | Built directly by the application, optionally using `MessageBuilder` |
| `convertAndSend(exchange, routingKey, Object)` | Java object | The configured `MessageConverter` converts the object into a `Message` |
| `convertAndSend(..., MessagePostProcessor)` | Object plus post-conversion message processing | Converter creates the message; post-processor adjusts headers/properties before sending |

Example when you only want to add metadata to a `String` payload:

```java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        "ORD-1001",
        message -> {
            message.getMessageProperties().setMessageId("evt-1001");
            message.getMessageProperties().setHeader("schemaVersion", 1);
            return message;
        });
```

`MessagePostProcessor` lets you attach metadata after the converter builds the body. It is helpful when you do not want to call `getBytes(...)` manually, or when a JSON converter is already configured. Even so, the application still needs to align **serializer, contentType, encoding, and schema** with the consumer.

Do not pass a `Message` object into `convertAndSend(...)` assuming Spring will always preserve the body/properties identically to `send(...)`. If you already have a wire-ready `Message`, calling `send(...)` is the clearer choice.

### 6.1. JSON messages

When an application sends JSON, the body content may look like:

```json
{
  "eventId": "evt-1001",
  "orderId": "ORD-1001",
  "amount": 150000,
  "currency": "VND"
}
```

The publisher can serialize the event object with the project's JSON library and then use:

```java
Message jsonMessage = MessageBuilder
        .withBody(jsonBytes) // byte[] produced by JSON serializer
        .setContentType(MessageProperties.CONTENT_TYPE_JSON)
        .setContentEncoding("UTF-8")
        .setMessageId(eventId)
        .setType("order.created")
        .setHeader("schemaVersion", 1)
        .build();

rabbitTemplate.send("orders.events", "order.created", jsonMessage);
```

This is a **partial snippet**: `jsonBytes` and `eventId` must be declared by actual code. You should not send Java serialization data just because both publisher and consumer are written in Java; JSON or a clearly schema-defined format usually makes cross-service communication and backward-compatible upgrades easier.

## 7. Which metadata affects reliability?

Attaching proper metadata aids observability and orchestration, but it does not automatically guarantee once-only message processing.

### 7.1. Persistent does not equal exactly-once

`MessageDeliveryMode.PERSISTENT` requests storing the message with the broker's persistent semantics, but reducing data loss risk also requires considering **durable queues or appropriate queue types**, broker health, publisher confirms, ACKs, and recovery policies.

```mermaid
flowchart LR
    PUB["Publisher"] -->|"send Message<br/>deliveryMode=PERSISTENT"| EX["Exchange"]
    EX --> Q["Durable queue"]
    Q --> CON["Consumer"]
    EX -. "Publisher confirm" .-> PUB
    CON -. "Consumer ACK" .-> Q
```

Publisher confirms (broker confirming a publish) and consumer ACKs (consumer confirming a delivery was processed) belong to **two different feedback directions**. `MessageBuilder` does not replace either mechanism.

### 7.2. messageId, correlationId, and idempotency

| Goal | Common property | What the application must do |
| --- | --- | --- |
| Identify a business event | `messageId` or event ID in payload | Keep ID stable across publisher retries; deduplicate at the consumer |
| Link multiple messages in a flow | `correlationId` | Attach and propagate across processing steps; observe in traces |
| Request–reply | `replyTo` and `correlationId` | Create a reply destination, track timeouts, and match responses |
| Schema control | `type`, `schemaVersion` | Validate payload type and version |

**Scenario:** a consumer writes an invoice to the database but loses the connection before sending ACK. The broker may redeliver the message. If the consumer checks `messageId` or the processed business key within an appropriate DB transaction, it can avoid creating a duplicate invoice.

A boundary to keep in mind: an AMQP transaction does not automatically form an atomic transaction with a database. For business flows that need to emit events after a DB commit, consider the **transactional outbox** pattern and idempotent consumers.

### 7.3. TTL and priority have limitations

`expiration` expresses a single message's TTL as a **string of milliseconds** in AMQP 0-9-1. Expiration can cause a message to be discarded or routed to a dead-letter exchange when the queue is configured accordingly. TTL does not mean RabbitMQ will execute business logic at the exact configured time.

`priority` only matters when the queue type and broker configuration support priorities; you cannot set arbitrary priorities and expect every queue type to reorder messages immediately.

Headers such as `x-death` may be added by RabbitMQ upon dead-lettering. You should not manually spoof broker history by setting that header from the publisher if you want to observe retries/DLX accurately.

## 8. Hands-on: inspecting messages and properties through RabbitMQ

After declaring the `orders.events` → `orders.created` topology and running the application, perform the following:

1. Send a message using `OrderPublisher.created("ORD-1001", "evt-1001")`.
2. Observe the listener logs: `eventId=evt-1001`, `routingKey=order.created`, `version=1`, and `orderId=ORD-1001`.
3. Inspect the RabbitMQ Management UI in the right virtual host. When a consumer is running continuously, the queue may drain to 0 immediately; to observe queued messages, pause the consumer in a **test environment**.
4. Change the `schemaVersion` header to `2` in a test with a supporting consumer; verify the consumer code receives the new value.
5. Try using a routing key that does not match the binding. Even if the body and `type` are still `order.created`, the message will not enter the queue if the broker has no matching route.

Some CLI inspection commands, run with an admin account on the broker:

```bash
rabbitmqctl list_exchanges -p /orders name type
rabbitmqctl list_queues -p /orders name messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /orders source_name destination_name routing_key
```

### 8.1. Common pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Consumer receives garbled text | Publisher/consumer disagree on UTF-8 | Check bytes, `contentEncoding`, and decoding logic |
| Consumer reports JSON conversion error | Incompatible `contentType`, converter, or schema | Align message converter and payload structure |
| Header is missing | Publisher did not set header, converter/post-processor altered message, or wrong key read | Log metadata on publisher/consumer and verify key name |
| `messageId` is empty | Publisher did not actively set an ID | Assign an event ID when creating the message; do not assume the broker auto-generates it |
| Message does not reach queue despite correct `type` | Mismatched routing key/binding/exchange/vhost | Check `send(...)` arguments and topology |
| Message processed twice | Publisher retry or broker redelivery | Implement idempotent processing based on event ID; monitor ACK/retry |
| Expired message does not go to DLQ | Queue lacks a proper DLX or binding to DLQ is missing | Verify queue arguments, policies, DLX, and DLQ |
| `priority` does not change ordering | Queue type does not support it or queue not configured for priority | Check RabbitMQ documentation and queue configuration |
| Metadata mutated unexpectedly | Sharing a mutable byte array or `MessageProperties` across threads | Create/clone message/properties per appropriate lifecycle |

## 9. Message design principles for large systems

When multiple services exchange events, agree on a **message contract**:

- **Payload:** format (JSON, protobuf...), schema/version, required fields, and how older versions are handled.
- **Message ID:** stable per **logical event**, even if the publisher must retry. Do not generate a new ID on every resend of the same event if consumers use that ID to deduplicate.
- **Correlation ID:** tied to the processing flow or request, helping connect logs/traces across services.
- **Content type and encoding:** accurately reflect the bytes; avoid relying on the JVM's default charset.
- **Headers:** standardized keys, simple and small values; never cram sensitive data or large payloads into headers.
- **Delivery properties:** choose persistent, expiration, and priority according to queue type and real operational requirements.
- **Observability and errors:** combine publisher confirms/returns, ACK/NACK, retry/DLX, and event IDs; never substitute metadata for delivery confirmations.

**Key takeaway:** `MessageBuilder` helps build a **complete message** when you have both body and metadata; `MessagePropertiesBuilder` helps build **standalone metadata** and combine it with a body later. Both create data on the Java side. Routing still depends on exchanges and bindings, while reliability in asynchronous processing comes from publisher confirms, consumer acknowledgements, retries, dead-lettering, proper business transactions, and system observability.

### References

- [Spring AMQP Reference — Messages](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring AMQP Reference — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP Reference — Annotation-driven listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP API — MessageBuilder](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/core/MessageBuilder.html)
- [Spring AMQP API — MessagePropertiesBuilder](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/core/MessagePropertiesBuilder.html)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Time-to-Live](https://www.rabbitmq.com/docs/ttl)
