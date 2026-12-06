# Creating a Publisher with BasicProperties and UTF-8 Data

## Lesson Objectives

In the module on building asynchronous messaging systems with RabbitMQ using the **RabbitMQ Java Client** (AMQP 0-9-1), a publisher is responsible for converting a business event into binary data, attaching metadata, and sending it to an **exchange** with a **routing key**. After this lesson, you will be able to:

- Create a connection, channel, and Java publisher for a specific exchange/queue/binding.
- Convert Vietnamese strings or JSON into `byte[]` using `StandardCharsets.UTF_8`, and decode them accordingly on the consumer side.
- Build `AMQP.BasicProperties` using `Builder` to declare `contentType`, `contentEncoding`, `deliveryMode`, `messageId`, and other metadata.
- Distinguish between calling `basicPublish` and having proof that the broker received the message; apply basic publisher confirms.
- Distinguish between **message durability**, **successful routing**, **successful consumer processing**, and **duplicate processing protection**.

> This lesson uses the **RabbitMQ Java Client over AMQP 0-9-1**, with `com.rabbitmq.client.Channel` and `AMQP.BasicProperties`. This is a different API from `Producer` in the RabbitMQ Stream Java Client. Examples use standard exchanges and queues and do not require RabbitMQ Streams.

## 1. What Does a Publisher Send?

RabbitMQ receives a **body as a byte array** along with message properties. The broker uses **exchange + routing key + bindings** to route the message, while the consumer reads the body and properties to process it in the right format.

```mermaid
flowchart LR
    A["Java String: JSON / Vietnamese text"] --> B["getBytes(UTF-8)"]
    C["AMQP.BasicProperties: contentType, contentEncoding, messageId, deliveryMode"] --> D["basicPublish"]
    B --> D
    D --> E["Exchange: orders.events"]
    E -->|"routing key: orders.created"| F["Queue: orders.created.q"]
    F --> G["Consumer: new String(body, UTF-8)"]
```

Suppose a checkout service emits an event when an order is created:

```json
{
  "orderId": "DH-42",
  "description": "Đơn hàng đã được tạo",
  "eventType": "OrderCreated"
}
```

Java handles this payload as a `String`. However, `Channel.basicPublish(...)` takes `byte[]` as its final parameter, so an explicit encoding must be chosen. `UTF-8` is the appropriate choice for JSON, multilingual text, accented characters, and emojis.

## 2. Environment Setup

Minimum prerequisites:

1. **JDK 11+** and a Java project with the RabbitMQ Java Client dependency `com.rabbitmq:amqp-client`. For example, Maven using a 5.x version compatible with your application:

   ```xml
   <dependency>
       <groupId>com.rabbitmq</groupId>
       <artifactId>amqp-client</artifactId>
       <version>5.37.0</version>
   </dependency>
   ```

2. A RabbitMQ broker running on the development machine, defaulting to `localhost:5672`. The default `guest/guest` account typically works only over loopback; use dedicated credentials, vhost, and TLS according to your deployment environment.
3. Account permissions allowing exchange/queue creation and publishing to the target exchange.

Dedicated resource names for this lesson's examples:

| Resource | Value | Role |
| --- | --- | --- |
| Exchange | `orders.events` | `direct` and `durable=true`; receives messages from the publisher |
| Routing key | `orders.created` | Routing key of the event |
| Queue | `orders.created.q` | `durable=true`; where consumers read messages |
| Binding | `orders.events` → `orders.created.q` | Binds the queue to the exchange with routing key `orders.created` |

When using existing names, the **exchange type and declaration parameters** must match the existing configuration; mismatched declarations are rejected by the broker with an error equivalent to `PRECONDITION_FAILED`.

## 3. Encoding UTF-8 Data Properly

```java
import java.nio.charset.StandardCharsets;

String json = "{\"orderId\":\"DH-42\","
        + "\"description\":\"Đơn hàng đã được tạo\","
        + "\"eventType\":\"OrderCreated\"}";

byte[] payload = json.getBytes(StandardCharsets.UTF_8);
String decoded = new String(payload, StandardCharsets.UTF_8);

System.out.println(decoded);
System.out.println("Number of UTF-16 code units: " + json.length());
System.out.println("Number of UTF-8 bytes: " + payload.length);
```

**Why write `StandardCharsets.UTF_8` explicitly?** Because a Java `String` is an in-memory text representation, whereas RabbitMQ transmits bytes. Calling `getBytes()` or `new String(bytes)` without specifying a charset uses the Java runtime's default charset, making behavior dependent on runtime version and configuration. Using UTF-8 explicitly keeps producer and consumer aligned, even across different machines.

A few notes:

- The number of UTF-8 bytes **may differ** from `String.length()`. For example, characters like `Đ`, `ơ`, or emojis do not necessarily occupy one byte.
- Do not use `new String(payload)` when the consumer expects UTF-8; use `new String(payload, StandardCharsets.UTF_8)`.
- `contentEncoding("utf-8")` is **metadata** informing the consumer how to interpret the body. It **does not automatically convert a string into UTF-8 bytes**. The actual encoding happens in `getBytes(StandardCharsets.UTF_8)`.
- For JSON in real applications, use Jackson or another JSON library to serialize objects and then obtain UTF-8 bytes; manual string concatenation here only serves to focus on the publisher API.

## 4. BasicProperties: Metadata for Each Message

The `AMQP.BasicProperties` object contains metadata sent alongside **each message**. Use `new AMQP.BasicProperties.Builder()...build()` to construct it:

```java
import com.rabbitmq.client.AMQP;
import java.util.Date;
import java.util.Map;
import java.util.UUID;

String eventId = UUID.randomUUID().toString();

AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
    .contentType("application/json")
    .contentEncoding("utf-8")
    .deliveryMode(2)
    .messageId(eventId)
    .type("OrderCreated")
    .timestamp(new Date())
    .headers(Map.of(
        "schema-version", 1,
        "producer", "checkout-service"
    ))
    .build();
```

| Property | Illustrative Value | Meaning and Limitations |
| --- | --- | --- |
| `contentType` | `application/json` | Declares data format so the consumer chooses how to parse; broker does not validate JSON syntax. |
| `contentEncoding` | `utf-8` | Describes body encoding; consumer must decode using the matching charset. |
| `deliveryMode` | `2` | Marks message as **persistent**; `1` is transient. Only one condition for durable storage. |
| `messageId` | UUID or durable event ID | Helps with tracing/deduplication at the **application level**; standard RabbitMQ AMQP queues do not automatically deduplicate by this field. |
| `type` | `OrderCreated` | Event type label; does not change exchange type or routing. |
| `timestamp` | Message creation time | Sent by the producer; not necessarily the time the broker accepted it. |
| `headers` | `schema-version`, `producer` | AMQP table metadata, usable for schema versioning, observability, and routing via a **headers exchange** if appropriate. |
| `correlationId` | A tracing ID | Connects steps in a workflow or request-response flow. |
| `replyTo` | Reply queue name | Useful in RPC over messaging; requires dedicated response and timeout handling. |
| `expiration` | `"60000"` | Message TTL (string representing milliseconds); can be combined with queue TTL policies. |

For a new message, assign a new `messageId`. When retrying the **same logical event** due to a lost confirm, keep the same business event ID or idempotency key so the consumer can detect duplicate events. Generating a new UUID on every retry defeats this capability.

**Distinction:** `BasicProperties.headers` are AMQP message headers. They are not environment variables, not HTTP headers, and do not automatically become routing keys in `direct` or `topic` exchanges. Avoid placing passwords, access tokens, or sensitive personal data in metadata.

## 5. Complete Java Example: Creating a Publisher

The following code can be placed in `Utf8OrderPublisher.java`. It declares the practice topology, builds a Vietnamese payload, attaches `BasicProperties`, and waits for publisher confirm after sending.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.Map;
import java.util.UUID;

public final class Utf8OrderPublisher {

    private static final String EXCHANGE = "orders.events";
    private static final String QUEUE = "orders.created.q";
    private static final String ROUTING_KEY = "orders.created";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        // Localhost demo uses the client's default login credentials.
        // Production environments: read URI/credentials/TLS from secure configuration.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Declare topology; use identical parameters on restarts.
            channel.exchangeDeclare(EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

            // 1. Payload is a JSON string containing Vietnamese text.
            String json = "{\"orderId\":\"DH-42\","
                    + "\"description\":\"Đơn hàng đã được tạo\","
                    + "\"eventType\":\"OrderCreated\"}";

            // 2. Explicitly encode body as UTF-8.
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            // 3. Attach data type and traceability information.
            String eventId = UUID.randomUUID().toString();
            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("utf-8")
                    .deliveryMode(2)
                    .messageId(eventId)
                    .type("OrderCreated")
                    .timestamp(new Date())
                    .headers(Map.of(
                            "schema-version", 1,
                            "producer", "checkout-service"))
                    .build();

            // 4. Enable publisher confirms on this channel.
            channel.confirmSelect();

            // 5. Publish: exchange + routing key + properties + byte[].
            // Binding was declared above, so the example uses the 4-argument overload.
            channel.basicPublish(EXCHANGE, ROUTING_KEY, props, body);

            // 6. Wait for RabbitMQ to confirm the publish (5-second timeout).
            channel.waitForConfirmsOrDie(5_000);

            System.out.printf(
                    "Confirmed by broker: messageId=%s, bytes=%d%n",
                    eventId, body.length);
        }
    }
}
```

### Step-by-Step Explanation

**1. `ConnectionFactory` and `Connection`.** `ConnectionFactory` configures address/connection settings; `newConnection()` opens the TCP/AMQP connection. `Connection` is relatively expensive, so applications normally reuse it; the example uses `try-with-resources` so the command-line program closes resources when finished.

**2. `Channel`.** A channel is a logical AMQP session for declaring queues/exchanges and sending messages. Do not let multiple threads call `basicPublish` concurrently on the **same Channel**; use a separate channel per thread or design a sequential publisher with proper confirm management.

**3. Exchange/queue/binding.** A `direct` exchange routes on exact routing key matches. `durable=true` on the exchange and queue means the topology survives restarts; it does not mean every message automatically persists forever.

**4. `byte[]` + `BasicProperties`.** The body holds UTF-8 bytes; metadata tells the consumer it is UTF-8 encoded JSON while marking the message persistent. Each logical event should have its own `messageId`.

**5. `basicPublish(...)`.** Sends a `basic.publish` frame to the exchange. It does not block until a consumer receives the message, and normal return of the method is **not** enough to conclude the broker stored it successfully.

**6. `confirmSelect()` + `waitForConfirmsOrDie(...)`.** Enables publisher confirms on the channel and waits for broker acknowledgement. On timeout, exception, or connection loss, the state may be **indeterminate**: the message might already have reached the broker. Design retries and idempotency appropriately instead of blindly re-sending with a new event ID.

## 6. How Does the Consumer Decode the Payload?

To verify end-to-end transmission, a consumer can read from the declared queue. The snippet below illustrates processing **one** message; it assumes a `Connection` and `Channel` have been created for the consumer and the `orders.created.q` queue exists:

```java
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

GetResponse response = channel.basicGet("orders.created.q", false);
if (response != null) {
    String encoding = response.getProps().getContentEncoding();
    String contentType = response.getProps().getContentType();

    if (!"utf-8".equalsIgnoreCase(encoding)) {
        throw new IllegalArgumentException(
            "Unsupported contentEncoding: " + encoding);
    }
    if (!"application/json".equalsIgnoreCase(contentType)) {
        throw new IllegalArgumentException(
            "Unsupported contentType: " + contentType);
    }

    String receivedJson =
        new String(response.getBody(), StandardCharsets.UTF_8);

    System.out.println("messageId = " + response.getProps().getMessageId());
    System.out.println("payload = " + receivedJson);

    // Demo: ack after reading and printing successfully.
    // Production: ack after business processing succeeds.
    channel.basicAck(response.getEnvelope().getDeliveryTag(), false);
}
```

In production applications, parse JSON with a reliable library, validate the schema, handle business errors, and send consumer acknowledgement only after required state has been safely persisted. Decoding with the wrong charset can turn Vietnamese characters into replacement glyphs like `` or garbled strings. The `contentEncoding` field helps verify the contract between both sides, though it does not replace clear schema/serialization conventions.

## 7. Guarantees a Publisher Must Understand Correctly

| Mechanism | Main Guarantee / Meaning | What Must **Not** Be Inferred |
| --- | --- | --- |
| `deliveryMode(2)` | Marks the message persistent. With an appropriate queue, the broker uses durable storage mechanisms. | Does not by itself guarantee the message is safely stored when `basicPublish` returns. |
| `durable=true` queue/exchange | Preserves topology configuration across restarts. | Does not turn transient messages into persistent ones. |
| Publisher confirms | Broker sends ACK/NACK for the publish according to the target queue/destination's confirmation semantics. | Does not guarantee the consumer received, acked, or completed business processing. |
| `mandatory=true` and `basic.return` | Indicates a message was **unroutable** to any queue if no matching destination exists. | A publisher confirm ACK can still arrive after `basic.return`; ACK does not replace routing checks. |
| `messageId` | Application-assigned message identifier for tracing or custom deduplication. | Standard RabbitMQ AMQP queues do not automatically deduplicate by `messageId`. |
| Consumer acknowledgements | Consumer notifies the broker that it processed the delivery so the broker can release the message. | Does not automatically provide exactly-once semantics for databases or external APIs. |

### What If the Routing Key Does Not Match?

In the main example, the producer declared the binding so `orders.created` has a target queue. However, if the application sends an unbound routing key with `mandatory=false` (the default for the 4-argument overload), the message can be dropped when no target queue matches.

To detect **unroutable** messages, set `mandatory=true` and register a **return listener**:

```java
channel.addReturnListener(returned -> {
    System.err.printf(
        "Unroutable: replyCode=%d, replyText=%s, exchange=%s, key=%s%n",
        returned.getReplyCode(),
        returned.getReplyText(),
        returned.getExchange(),
        returned.getRoutingKey());
    // Route the message to a separate retry/DLQ store per application design.
});

channel.confirmSelect();
channel.basicPublish(EXCHANGE, "orders.unknown", true, props, body);
channel.waitForConfirmsOrDie(5_000);
```

The example intentionally uses `orders.unknown` to demonstrate **basic.return**. When no binding matches, RabbitMQ sends the return before the confirm ACK for the unroutable message. The application must treat a return as a routing failure, **even if it receives a confirm ACK**. When publishing many messages concurrently, correlate returns/confirms with business outcomes safely; merely logging inside the callback suffices for a lab, not as a production retry strategy.

Do not treat `mandatory` as a catch-all solution against data loss: it does not detect consumer or downstream failures. Publishing to a **non-existent exchange** causes the broker to close the channel with a protocol error, which is distinct from sending to an existing exchange with a non-matching routing key.

## 8. Common Errors

| Symptom | Common Cause | How to Resolve |
| --- | --- | --- |
| Consumer displays Vietnamese text incorrectly | Producer called `getBytes()` without charset; consumer used a different charset | Use `UTF_8` on both sides and set `contentEncoding="utf-8"` |
| Body is JSON but consumer handles it as plain text or vice versa | Missing or wrong `contentType` | Set `application/json`, agree on schema, and validate the contract |
| Publish raises no error but queue has no messages | Wrong exchange/routing key/binding; `mandatory=false` | Check topology and use `mandatory` + return listener when needed |
| Broker restart loses messages | Non-durable queue, non-persistent message, or not waiting for confirms | Verify topology, `deliveryMode(2)`, and publisher confirms |
| After retry, consumer processes twice | Confirm was lost and producer republished; consumer lacks idempotency | Reuse business event ID and implement idempotent processing in consumer |
| `PRECONDITION_FAILED` on declare | Redeclaring queue/exchange with same name but different type/parameters | Align topology definitions; do not silently alter parameters of existing resources |
| Publisher encounters unclear error when closing connection | Sent and closed too quickly before confirmation | Wait appropriately for confirms; handle timeouts and unknown states |
| Connection error using `guest` from another machine | Default account is typically restricted to loopback | Create a user/vhost with permissions and configure TLS properly for the environment |

### Avoid Misusing Metadata

- `messageId` belongs to message content; it is **not** the `deliveryTag` used for consumer acks, nor is it the publisher confirm sequence number.
- `timestamp` in properties may come from an inaccurate producer clock. If a reliable receipt timestamp is required, record it separately at the receiving side.
- `headers` support AMQP field table data types; do not insert arbitrary Java objects or large payloads.
- `contentType="application/json"` does not validate payloads; malformed JSON can still be transmitted intact by the broker.
- Configuring `deliveryMode(2)` and publisher confirms improves publish safety, but does **not** replace the outbox pattern, controlled retries, and idempotent consumers for critical business transactions.

## 9. Hands-On Exercises and Completion Criteria

**Exercise 1 – Basic UTF-8.** Change `description` to `"Giao hàng đến Đà Nẵng – ưu tiên 🎁"`, send it again using `getBytes(StandardCharsets.UTF_8)`, and read it with the consumer. Require the string to be restored intact.

**Exercise 2 – Exploring BasicProperties.** Create two messages with different `messageId` values and `headers["schema-version"]` set to 1 and 2, respectively. The consumer must read both metadata and body and print the difference clearly.

**Exercise 3 – Wrong Routing Key.** Use the overload `basicPublish(exchange, routingKey, true, properties, body)` with an unbound routing key. Register a return listener; explain why you can receive `basic.return` and still receive a publisher ACK.

**Exercise 4 – Simulating Lost Confirms.** Reduce the confirm timeout or simulate a connection drop after sending. Explain why an exception/timeout is insufficient proof that the message did not enter the queue; retry with the **same event ID** and observe that the consumer must protect against duplicate processing.

**Exercise 5 – Verifying Persistent Messages.** Compare `deliveryMode(1)` and `deliveryMode(2)` on a durable queue in a test environment. Explain the conditions for durability and the role of publisher confirms. Do not test by restarting a production broker.

You complete the lesson when you can explain four independent aspects: **how the body is encoded**, **how metadata describes the body**, **where the message is routed**, and **what the publisher knows when it receives or does not receive a confirm**.

## Self-Check Questions

1. Why can setting `contentEncoding("utf-8")` while calling `getBytes()` still corrupt data?
2. How do `contentType` and `type` in `AMQP.BasicProperties` differ in purpose?
3. Does `deliveryMode(2)` cause a non-durable queue to preserve messages across restarts? Why or why not?
4. Why does a publisher still need confirms after calling `basicPublish` successfully?
5. When `mandatory=true`, under what condition does the broker send `basic.return`? Can a publisher ACK be received at the same time?
6. Why does an application's `messageId` not guarantee an order is processed only once?
7. How do `new String(bytes, UTF_8)` and `new String(bytes)` differ in deployment behavior?

## References

- [RabbitMQ — Java Client API Guide (Publishing Messages, Channels)](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Reliable Publishing with Publisher Confirms (Java Tutorial 7)](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [RabbitMQ — Work Queues (Java Tutorial 2): Message Persistence](https://www.rabbitmq.com/tutorials/tutorial-two-java)
- [RabbitMQ Java Client Javadoc — AMQP.BasicProperties](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/AMQP.BasicProperties.html)
- [RabbitMQ Java Client Javadoc — Channel](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html)
