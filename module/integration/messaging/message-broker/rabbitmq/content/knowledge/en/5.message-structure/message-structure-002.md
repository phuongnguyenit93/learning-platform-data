# Standard Properties and Custom Headers in AMQP

## 1. Lesson Objectives

When a Java application sends data through RabbitMQ, what arrives at the consumer is not merely a JSON string or a byte array. An AMQP 0-9-1 message has a **body** and **properties** describing data format, expiration, identifiers, priority, and reply destination. Within properties, a **headers table** lets the application attach additional metadata aligned with the exchange contract.

Properly distinguishing **standard properties**, **custom headers**, **envelope/routing metadata**, and the **body** helps services interpret messages consistently and prevents misuse of attributes when designing exchanges, queues, bindings, routing, or request/reply flows. This also underpins publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, and observability.

In the **Message Structure** chapter of the RabbitMQ module, after this lesson you will be able to:

1. Identify which parts belong to `BasicProperties` and which exist only when the broker delivers the message.
2. State the purpose and usage conditions of properties such as `content_type`, `delivery_mode`, `message_id`, `correlation_id`, `reply_to`, `expiration`, and `priority`.
3. Distinguish standard metadata from key–value pairs in `headers`.
4. Set, publish, and read properties/headers using RabbitMQ Java Client and Spring AMQP.
5. Explain when a header affects a headers exchange and when it has no effect on routing at all.
6. Avoid confusing application metadata with RabbitMQ-managed data like `x-death` or delivery metadata like `redelivered`.
7. Propose a message structure that is extensible, verifiable, secure, and observable.

## 2. What Information Layers Make Up an AMQP Message?

Consider an order-created event:

~~~json
{
  "eventId": "evt-102",
  "orderId": "O-102",
  "totalAmount": 450000,
  "currency": "VND"
}
~~~

The JSON above is only the **payload/body**. When publishing, the publisher also chooses an exchange and routing key, and may attach `BasicProperties`.

~~~mermaid
flowchart TB
    P["Publisher Java / Spring AMQP"] --> PUB["basic.publish<br/>exchange = domain.events<br/>routing key = order.created"]
    PUB --> B
    PUB --> BP
    subgraph MSG["Message"]
      B["Body: UTF-8 bytes<br/>JSON orderId, totalAmount, ..."]
      BP["BasicProperties<br/>content_type, message_id,<br/>delivery_mode, correlation_id, ..."]
      HT["headers table<br/>schemaVersion=1<br/>source=order-service"]
      BP --> HT
    end
    B --> EX["Exchange + bindings"]
    BP --> EX
    EX --> Q["Queue"]
    Q --> D["Delivery to consumer<br/>delivery tag, redelivered,<br/>consumer tag, exchange, routing key"]
~~~

**Four concepts to keep separate:**

| Component | Example | Who Sets / Owns It? |
| --- | --- | --- |
| **Publish envelope** | Exchange `domain.events`, routing key `order.created`, `mandatory` flag | Supplied by the publisher on publish |
| **BasicProperties** | `content_type=application/json`, `message_id=evt-102`, `delivery_mode=2` | Primarily chosen by the publisher at publish time |
| **Custom headers** | `schemaVersion=1`, `source=order-service` | Placed by the publisher in `BasicProperties.headers` |
| **Body** | UTF-8 byte sequence containing JSON | Serialized by publisher and deserialized by consumer |
| **Delivery metadata** | `deliveryTag=7`, `redelivered=true`, `consumerTag=...` | Provided by broker/client when the message is delivered |

**Delivery metadata** belongs to a *single delivery*, not a `BasicProperties` field present on the message at publish time. For instance, `deliveryTag` is only meaningful within **the consumer channel that received that message**.

**Important:** RabbitMQ normally routes based on **exchange, routing key, and bindings**, not by reading the JSON body to pick a queue. With a `headers` exchange, the broker can inspect certain headers, which is a mechanism specific to that exchange type.

## 3. What Is `BasicProperties`?

AMQP 0-9-1 defines a set of **Basic content properties** for messages. In the RabbitMQ Java Client, these appear via `com.rabbitmq.client.AMQP.BasicProperties`; Spring AMQP represents commonly used fields via `org.springframework.amqp.core.MessageProperties`.

This is **protocol-level** metadata, though most values carry **application-convention semantics**. RabbitMQ does not auto-generate every ID or verify that JSON matches `content_type`.

### 3.1. Standard `BasicProperties` Fields

| AMQP 0-9-1 Property | Meaning and Usage | Important Notes |
| --- | --- | --- |
| `content_type` | Content media type such as `application/json`, `text/plain` | Broker does not automatically verify body format |
| `content_encoding` | Content encoding/transformation, e.g., `utf-8` or `gzip` per contract | Do not confuse charset with compression; consumers must handle consistently |
| `headers` | Extensible key–value metadata table | Not JSON body fields; value types obey AMQP field table rules |
| `delivery_mode` | `1` = non-persistent, `2` = persistent | Not a guarantee of exactly-once business processing |
| `priority` | Message priority | Takes effect only according to queue type capabilities/configuration |
| `correlation_id` | Matches request with reply or correlates a business flow | Application must set and maintain it |
| `reply_to` | Reply destination when using request/reply | Does not generate a reply automatically; meaningful only when responder handles it |
| `expiration` | Per-message TTL, as a **numeric string in milliseconds** | Expired messages do not turn into an exact-precision scheduler |
| `message_id` | Message ID | Broker does not generate a default unique ID or deduplicate automatically |
| `timestamp` | Timestamp provided by the publisher | Not automatically equal to broker receipt time |
| `type` | Message type name per application contract | No automatic schema validation on the broker |
| `user_id` | Property-level user identifier | RabbitMQ checks correlation against the authenticated user when set |
| `app_id` | Name or ID of the publishing application | Observability aid, not proof of trusted origin |
| `cluster_id` | Historical AMQP 0-9-1 field | Rarely used in modern RabbitMQ application design |

**Names in Java/Spring usually use camelCase:** `contentType`, `correlationId`, `messageId`, `replyTo`, `deliveryMode`; protocol discussions typically write `content_type`, `correlation_id`, `message_id`. Avoid creating duplicate fields with the same meaning unnecessarily.

Some properties **have no default set by the publisher**: for example, the Java Client sends `messageId=null` when unset, and the broker does not auto-populate a message UUID.

### 3.2. Grouping by Purpose

| Purpose | Typical Properties |
| --- | --- |
| Decode/read payload | `content_type`, `content_encoding`, `type` |
| Identification, tracing | `message_id`, `correlation_id`, `timestamp`, `app_id` |
| Request/reply | `reply_to`, `correlation_id` |
| Durability and lifecycle | `delivery_mode`, `expiration` |
| Processing priority | `priority` |
| Contract extension | `headers` |

In RabbitMQ, one property **can affect broker behavior** (such as TTL or persistent delivery), while another **mainly serves the application** (such as `type`, `app_id`). Read the concrete contract instead of assuming every field is interpreted by the broker.

## 4. Three Commonly Confused Properties: `content_type`, `type`, and `headers`

### 4.1. `content_type` States How to Interpret the Body

The publisher sends:

~~~text
content_type = application/json
content_encoding = utf-8
body = {"orderId":"O-102","totalAmount":450000}
~~~

The consumer understands this is JSON data encoded in UTF-8 characters. However, **RabbitMQ does not convert JSON into a Java object** for you. Parsing and schema checking are performed by a Java/Spring converter or consumer code.

If the body is protobuf, you can use a suitable media type such as `application/protobuf` per your system contract. Both services must agree on payload format and deserialization before exchanging messages.

### 4.2. `type` Describes the Message by Application Semantics

~~~text
type = order.created.v1
content_type = application/json
~~~

`type` tells the consumer the **message type**; `content_type` tells it the **format**. Two messages `order.created.v1` and `payment.succeeded.v1` may both carry `application/json` while having completely different schemas.

RabbitMQ does not automatically reject a message if `type` says `order.created.v1` while the body holds a different object. The consumer must validate.

### 4.3. `headers` Is the Custom Metadata Area

~~~text
headers:
  schemaVersion: 1
  source: "order-service"
  tenantCode: "tenant-a"
  traceId: "trace-93a7"
~~~

Headers suit metadata related to how a message is received or interpreted that is not necessarily core business data. For instance, `schemaVersion`, `source`, or trace IDs may be used uniformly across many services.

Conversely, `orderId`, `customerAddress`, or line items normally belong in the **body** because they are the business data the consumer processes. The exact boundary depends on the contract; avoid pushing the entire payload into headers.

### 4.4. Comparison Example

| Field to Transmit | Appropriate Location | Reason |
| --- | --- | --- |
| `orderId` | Body | Direct business data |
| `totalAmount` | Body | Part of order state |
| `content_type` | Standard property | Describes body format |
| `message_id` | Standard property | ID for application-side tracing/deduplication |
| `type` | Standard property | Event or command type |
| `schemaVersion` | Custom header or payload envelope field | Application-managed contract version |
| `correlation_id` | Standard property | Pairs request/reply or links a processing chain |
| `traceId` | Custom header | Traces requests across services |
| `reply_to` | Standard property when expecting replies | Address to send the result |
| `routing key` | Publish parameter, not in `BasicProperties` | Used by the exchange to pick routing |

## 5. Data Types and Naming Conventions in Headers

### 5.1. Headers Are an AMQP Field Table, Not Arbitrary JSON

In the Java Client, custom headers are provided via `Map<String, Object>`. The AMQP field table protocol supports a defined set of types such as:

- Strings via AMQP's `longstr` type.
- Booleans; supported integer and floating-point/decimal types.
- Byte arrays, timestamps.
- Nested arrays/lists and tables/maps within the type limits supported by the library.
- Null values per field-table representation support.

**Do not put arbitrary Java objects directly into `headers`.** For example, `LocalDateTime`, JPA entities, or custom objects typically must be converted into types the Java Client understands (ISO-8601 strings, integers, byte arrays, or valid field tables).

When **reading back**, some AMQP long strings may be returned by the Java Client as `LongString` rather than a regular Java `String`. Do not cast every header to `String` or `Integer` unless the contract agrees on exact types and converters.

~~~java
Map<String, Object> headers = Map.of(
    "schemaVersion", 1,
    "source", "order-service",
    "traceId", "trace-93a7"
);
~~~

For timestamp metadata, if business-meaningful datetimes with high precision are needed, specify an explicit format such as ISO-8601 in the body or a string header. The AMQP `timestamp` property has one-second resolution and usually suits message-level metadata.

### 5.2. Naming Conventions

A simple, consistent contract:

| Group | Suggestion |
| --- | --- |
| Schema version | `schemaVersion` or `schema-version`, consistent across the system |
| Source service | `sourceService` |
| Tracing | `traceId` or standard trace-context headers if the system uses OpenTelemetry |
| Tenant | `tenantCode` if needed for logical routing/authorization checks |
| Processing options | `processingMode`, `businessRegion` when clearly contracted |

Notes:

1. Pick **one** naming style (camelCase or kebab-case) and apply it consistently; keys are strings, so case differences easily break consumer reads.
2. Headers should not carry secrets, access tokens, passwords, unnecessary personal data, or entire business objects.
3. Bound the number and size of headers; large headers increase network traffic, memory usage, and message transfer overhead.
4. Separate application-defined header names from library/broker-managed ones. Avoid overwriting `x-death`, `x-delivery-count`, or `__TypeId__` unless you understand their semantics.
5. A header is **not inherently trustworthy** simply because it is named `sourceService` or `tenantCode`. Consumers must verify permissions and contracts, especially in multi-tenant systems.

### 5.3. Prefer Standard Properties Before Inventing Equivalent Headers

Do not add custom headers like the following unless there is a clear compatibility reason:

~~~text
headers:
  messageId: "evt-102"
  replyTo: "reply.q"
  ttl: 30000
  priority: 5
~~~

AMQP already has `message_id`, `reply_to`, `expiration`, and `priority`. RabbitMQ does **not** automatically act on these four example custom headers to provide those features. Placing values into standard properties lets the broker and libraries apply the built-in mechanisms properly.

## 6. Properties Directly Affecting Durability, TTL, and Priority

### 6.1. `delivery_mode`: Persistent Does Not Mean Exactly-Once

AMQP 0-9-1 defines two commonly used values:

| Value | Meaning |
| --- | --- |
| `1` | Non-persistent message |
| `2` | Persistent message |

A persistent message entering a durable queue is generally suitable when data must survive restarts. However, **merely setting `delivery_mode=2` does not guarantee end-to-end safety**:

- The queue must be configured with appropriate durability, and durability mechanisms vary by queue type.
- The publisher should use **publisher confirms** to track whether the broker confirmed the publish.
- The consumer should acknowledge at the proper time while handling redeliveries.
- The application still needs **idempotency**; a persistent message does not mean business logic runs only once.

Quorum queues and classic queues store data differently. Queue type selection, policies, replication setup, and cluster health all affect data safety; `delivery_mode` cannot replace that design.

### 6.2. `expiration`: Per-Message TTL

Example:

~~~text
expiration = "30000"
~~~

This is a **string containing milliseconds**, meaning a 30-second TTL. When TTL expires before the message is consumed according to queue mechanics, the broker may discard the message or dead-letter it **if an appropriate DLX is configured**.

Avoid three misconceptions:

1. `expiration` is a **per-message** property; queue TTL (`message-ttl`/`x-message-ttl`) is a **queue/policy-level** setting.
2. Message TTL **is not a scheduler** guaranteeing the consumer receives the message precisely 30 seconds later; expiry detection and removal also depend on how the queue operates.
3. Without an appropriate DLX, expired messages may simply be dropped rather than appearing in a "retry queue."

Do not substitute TTL for caller-side request/reply timeouts: the requester still needs to bound wait time and handle indeterminate outcomes.

### 6.3. `priority`: Conditional, Not a Global Preemption Command

Example:

~~~text
priority = 5
~~~

This value does **not** guarantee processing ahead of every `priority=1` message. The queue must support and be configured for priority; ordering is also affected by messages already delivered to consumers, prefetch settings, and how queue types support priorities in a given version.

Do not set `priority` assuming the publisher can force consumers to handle urgent messages immediately. Verify behavior with the **exact queue type** and realistic load.

## 7. Correlation ID, Message ID, Reply-To, and Tracing

### 7.1. Distinguishing Identifiers

| Metadata | Role | Example |
| --- | --- | --- |
| `message_id` | Identifies a message published by the producer | `evt-7a12` |
| `correlation_id` | Pairs a reply with a request or links a business chain | `req-903` |
| Custom `traceId` | Traces a flow across services | `trace-d9c8` |
| `orderId` in body | Identifies a business entity | `O-102` |

These IDs **may be related** but are not synonymous. `message_id` supports auditing or duplicate prevention *if the application implements tracking*. `correlation_id` helps a reply waiter match the right result. One trace ID can span multiple messages belonging to the same execution.

RabbitMQ **does not automatically enforce exactly-once processing** just because a message carries `message_id`.

### 7.2. Request/Reply Example

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant R as RabbitMQ
    participant I as Inventory Service
    O->>R: LookupInventory<br/>message_id=req-903<br/>correlation_id=req-903<br/>reply_to=order.reply
    R->>I: Deliver request
    I->>R: Reply result<br/>correlation_id=req-903
    R-->>O: Deliver to order.reply
    Note over O: Match reply by correlation_id
~~~

The requester can set `reply_to` to a reply queue or use RabbitMQ/Spring's **Direct Reply-To** mechanism. The responder must publish the reply to that destination and preserve `correlation_id` per contract.

**Important:**

- `reply_to` **does not auto-generate a reply**, nor verify processing succeeded.
- `correlation_id` **is not** a publisher confirm or consumer ack.
- Replies may arrive late after timeout or be lost depending on the reply mechanism; the requester must handle missing answers.
- Direct Reply-To optimizes lightweight replies but provides at-most-once semantics for replies; do not use it if durable replies are required without assessing the risk.

### 7.3. System Tracing

Upon receiving a message, a consumer can log:

~~~text
messageId=evt-7a12
correlationId=req-903
traceId=trace-d9c8
type=order.created.v1
routingKey=order.created
consumer=order-audit
~~~

**Avoid logging entire bodies or headers** if they contain sensitive data. Structured metadata supports observing publishers/consumers, dead-lettering, and retries without exposing payloads.

## 8. Routing Key Is Not a Header, Though Headers Exchanges Are an Important Exception

### 8.1. Direct, Topic, and Fanout Exchanges

For direct/topic exchanges, routing relies on the routing key and binding keys/patterns; for fanout exchanges, the routing key is typically ignored.

~~~text
basic.publish(exchange="domain.events", routingKey="order.created")
properties.headers = {
  "schemaVersion": 1,
  "source": "order-service"
}
~~~

In this example, **changing `schemaVersion` does not alter the message's route** through a topic exchange bound with `order.created`. RabbitMQ does not use that header to choose queues on a topic exchange.

### 8.2. Headers Exchanges Evaluate Fields in the Headers Table

A headers exchange allows bindings based on a set of headers instead of a routing key. For example, a consumer interested only in PDF invoices:

~~~text
Exchange: documents.headers (type=headers)

Queue: billing.pdf
Binding arguments:
  x-match = all
  documentType = "invoice"
  format = "pdf"

Message properties.headers:
  documentType = "invoice"
  format = "pdf"
  schemaVersion = 1
~~~

To route into `billing.pdf`, the condition headers above must match as specified by `x-match=all`. With `x-match=any`, matching any one condition suffices. `x-match` belongs to **binding arguments**, while `documentType`/`format` are headers **on the message**.

In Java Client:

~~~java
Map<String, Object> bindingArgs = new HashMap<>();
bindingArgs.put("x-match", "all");
bindingArgs.put("documentType", "invoice");
bindingArgs.put("format", "pdf");

channel.exchangeDeclare("documents.headers", BuiltinExchangeType.HEADERS, true);
channel.queueDeclare("billing.pdf", true, false, false, null);
channel.queueBind("billing.pdf", "documents.headers", "", bindingArgs);
~~~

This mechanism is useful when routing on multiple attributes, provided **header data types** match consistently. For example, an integer `schemaVersion` of `1` may not match a string `"1"` in the binding. Do not choose a headers exchange merely to attach extra metadata; most event-publishing problems can use topic exchanges alongside custom headers.

## 9. Java Client: Creating and Reading Complete `BasicProperties`

The following example uses the RabbitMQ Java Client to send a JSON event. To focus on message structure, the code creates a test exchange/queue, publishes, and fetches the message via `basicGet`. This is a **single-flow smoke test**, not how continuous production consumption is done.

### 9.1. Standalone Java Program Example

Requires Java 17 or higher (the example uses a Java text block) and a `com.rabbitmq:amqp-client` dependency compatible with the project's RabbitMQ broker. Before running, set `RABBITMQ_USER` and `RABBITMQ_PASSWORD` matching the lab user, with the broker at `localhost:5672`.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public class BasicPropertiesExample {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Can dat RABBITMQ_USER va RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection = factory.newConnection("metadata-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "demo.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                "demo.order.audit", true, false, false, null);
            channel.queueBind(
                "demo.order.audit", "demo.events", "order.created");

            Map<String, Object> customHeaders = new HashMap<>();
            customHeaders.put("schemaVersion", 1);
            customHeaders.put("source", "order-service");
            customHeaders.put("traceId", "trace-93a7");

            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("utf-8")
                    .deliveryMode(2)
                    .type("order.created.v1")
                    .messageId(UUID.randomUUID().toString())
                    .timestamp(new Date())
                    .appId("order-service")
                    .headers(customHeaders)
                    .build();

            String json = """
                {"eventId":"evt-102","orderId":"O-102",
                 "totalAmount":450000,"currency":"VND"}
                """;
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            channel.confirmSelect();
            channel.basicPublish(
                "demo.events", "order.created", properties, body);
            channel.waitForConfirmsOrDie(5_000);

            // basicGet works well for illustration; production consumers
            // typically use basicConsume and callbacks.
            GetResponse delivery = channel.basicGet(
                "demo.order.audit", false);

            if (delivery == null) {
                throw new IllegalStateException("Chua thay message trong queue");
            }

            try {
                AMQP.BasicProperties received = delivery.getProps();
                Map<String, Object> h = received.getHeaders();

                System.out.println("type = " + received.getType());
                System.out.println("contentType = " + received.getContentType());
                System.out.println("messageId = " + received.getMessageId());
                System.out.println("schemaVersion = " +
                    (h == null ? null : h.get("schemaVersion")));
                System.out.println("exchange = " +
                    delivery.getEnvelope().getExchange());
                System.out.println("routingKey = " +
                    delivery.getEnvelope().getRoutingKey());
                System.out.println("body = " +
                    new String(delivery.getBody(), StandardCharsets.UTF_8));

                // In production, validate the body and complete business processing before ack.
                channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
            } catch (RuntimeException ex) {
                channel.basicNack(
                    delivery.getEnvelope().getDeliveryTag(), false, false);
                throw ex;
            }
        }
    }
}
~~~

Here, `basicPublish` passes **exchange** and **routing key** as separate arguments; `BasicProperties.Builder` only constructs content properties. `schemaVersion`, `source`, and `traceId` reside in the `headers` map.

The program uses a single channel sequentially on one thread, which is fine for an example. When multiple publisher threads are needed, do not share the same `Channel` casually, as that can cause frame interleaving errors.

### 9.2. Reading Data by Clear Groups

| Source in Java Client | Example Fields |
| --- | --- |
| `delivery.getProps()` | `getContentType()`, `getMessageId()`, `getCorrelationId()`, `getHeaders()` |
| `delivery.getBody()` | Payload byte array |
| `delivery.getEnvelope()` | `getExchange()`, `getRoutingKey()`, `getDeliveryTag()`, `isRedeliver()` |
| `Delivery.getConsumerTag()` | Available only on the `Delivery` object in consumer callbacks; `GetResponse` from `basicGet` has no consumer tag |

**Note on `basicGet`:** This call polls for a single message. It suits quick checks or diagnostic tools; for continuous processing with good throughput, use `basicConsume` and consumer callbacks or a listener container.

### 9.3. When Should `correlationId`, `replyTo`, or `expiration` Be Added?

Add them only when the corresponding requirement genuinely exists:

~~~java
AMQP.BasicProperties requestProperties =
    new AMQP.BasicProperties.Builder()
        .contentType("application/json")
        .correlationId("req-903")
        .replyTo("order.reply")
        .expiration("30000")
        .headers(Map.of("schemaVersion", 1))
        .build();
~~~

`replyTo` specifies the reply destination, `correlationId` correlates the pair, and `expiration` can bound lifetime in the queue. **Do not** use `expiration` as a substitute for caller timeouts and missing-reply handling.

## 10. Spring AMQP: Setting `MessageProperties` and Reading in a Listener

Spring AMQP provides `org.springframework.amqp.core.Message`, containing:

- `byte[] body`: the payload.
- `MessageProperties messageProperties`: properties in Spring's model, including the headers map and received delivery metadata.

`RabbitTemplate` handles publishing; listener containers and `@RabbitListener` handle receiving/acking per configuration.

### 10.1. Publishing with Explicit Metadata

In a Spring Boot project with `spring-boot-starter-amqp`, use:

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.UUID;

@Service
class OrderEventPublisher {
    private final RabbitTemplate rabbit;

    OrderEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publishCreated(String json) {
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setType("order.created.v1");
        props.setMessageId(UUID.randomUUID().toString());
        props.setTimestamp(new Date());
        props.setAppId("order-service");
        props.setHeader("schemaVersion", 1);
        props.setHeader("source", "order-service");

        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), props);

        rabbit.send("demo.events", "order.created", message);
    }
}
~~~

In the example, `demo.events` must exist and be bound to an appropriate queue. Spring AMQP can declare topology via `Exchange`, `Queue`, and `Binding` beans or `RabbitAdmin` depending on configuration.

If you use `RabbitTemplate.convertAndSend(...)` with a **message converter**, the converter may construct the body and set content type/headers for serialization itself. Avoid manually assigning inconsistent schema metadata while letting a converter overwrite or emit conflicting metadata.

**Distinguishing the two APIs:**

- `send(...)` accepts a `Message` that already has `byte[]` and `MessageProperties`.
- `convertAndSend(...)` accepts an object and normally performs conversion before sending.

### 10.2. Receiving Messages and Reading Metadata

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;

@Component
class OrderAuditListener {
    @RabbitListener(queues = "demo.order.audit")
    public void receive(Message message) {
        MessageProperties p = message.getMessageProperties();

        String type = p.getType();
        Object version = p.getHeaders().get("schemaVersion");
        String key = p.getReceivedRoutingKey();
        String body = new String(
            message.getBody(), StandardCharsets.UTF_8);

        if (!"order.created.v1".equals(type)) {
            throw new IllegalArgumentException("Unknown message type: " + type);
        }

        System.out.println("type=" + type +
            ", version=" + version +
            ", routingKey=" + key);
        System.out.println("payload=" + body);
        // Real systems must parse, validate schema, and run business logic.
    }
}
~~~

Spring's `MessageProperties` has **`received...`** fields such as `receivedExchange` or `receivedRoutingKey` to hold broker-supplied metadata at delivery time. They differ from `BasicProperties` fields chosen by the publisher.

**Do not assume** every Java header always retains its exact original type after passing through converters or other frameworks. Sender and receiver must agree on schema, type conversions, and required fields.

### 10.3. Converter-Managed Header: `__TypeId__`

When using Spring AMQP's built-in JSON converters, headers such as `__TypeId__` (and related type headers) may be used to infer the target object type during deserialization.

This differs from the AMQP Basic property `type` and from an application-chosen custom header like `schemaVersion`. Two applications **do not necessarily share the same Java classes**; when integrating across languages or multiple services, prefer explicit schemas/data contracts rather than relying entirely on the sender's Java class names.

Do not configure deserialization to trust arbitrary classes/type headers from untrusted sources. Restrict allowed/trusted types and validate payloads per contract to avoid unsafe deserialization risks.

## 11. RabbitMQ-Managed Headers: Dead-Lettering and Redelivery

### 11.1. `x-death` Is Dead-Letter History Metadata

When a message is **dead-lettered**, RabbitMQ may attach or update `x-death` along with related metadata. This metadata describes the message's dead-lettering events, typically including queue, reason, and counts per matching entry.

Conceptual **illustrative shape** (not verbatim wire-format JSON):

~~~json
{
  "x-death": [
    {
      "queue": "payment.commands",
      "reason": "rejected",
      "count": 2
    }
  ]
}
~~~

In the RabbitMQ Java Client, `x-death` is normally represented as an AMQP field table/list structure, not a JSON string as shown above. Exact metadata details can vary across RabbitMQ versions, queue types, and dead-letter conditions.

**Do not manually increment or overwrite `x-death`** as a reliable retry counter. For complex retries, design application/policy-managed retry counts with bounds and backoff; verify DLX policies and behavior on your actual queue type.

### 11.2. `x-delivery-count` and the `redelivered` Flag

With **quorum queues**, RabbitMQ can attach `x-delivery-count` to indicate how many times a message has been redelivered in applicable scenarios. This metadata supports delivery-limit management, distinct from `x-death`, which tracks dead-letter history.

The `redelivered` flag belongs to the **delivery envelope**, not to custom message headers. It tells the consumer the message **may** have been delivered previously, though it does not prove whether prior business processing succeeded.

### 11.3. DLX, Retries, and Processing Flow

~~~mermaid
flowchart LR
    P["Publisher"] --> Q["Work Queue"]
    Q --> C["Consumer"]
    C -->|"ack on success"| OK["Completed"]
    C -->|"nack/reject, requeue=false"| DX["Dead-letter exchange (if configured)"]
    DX --> DQ["Dead-letter queue"]
    DQ --> AUDIT["Inspect / remediate / controlled retry"]
~~~

If a queue lacks an appropriate DLX configuration, a message rejected with `requeue=false` may be dropped. If you attach a custom `retryCount` header, the broker does not automatically read that value to delay, retry, or dead-letter. **The application must enforce its own retry policy** or use corresponding queue/policy mechanisms.

Properties like `expiration` or headers can shape how you *design* retries, but they do not replace consumer acknowledgements, error handling, and DLQ monitoring.

## 12. Building a Safe and Extensible Message Contract

A suggested contract for the `OrderCreated` event:

| Data Layer | Field | Rule |
| --- | --- | --- |
| Publish | Exchange `domain.events` | Topic exchange for business events |
| Publish | Routing key `order.created` | Declared in the routing contract |
| Property | `content_type=application/json` | Standardizes body parsing |
| Property | `delivery_mode=2` | When persistent delivery is needed with an appropriate queue |
| Property | `message_id=evt-102` | Stable across retries of the same logical message |
| Property | `type=order.created.v1` | Meaningful message type name |
| Property | `timestamp` | Timestamp provided by publisher |
| Header | `schemaVersion=1` | Consistent integer type and compatibility rules |
| Header | `source=order-service` | For observability, not a substitute for authentication |
| Header | `traceId=trace-93a7` | Links logs/spans across services |
| Body | `eventId`, `orderId`, `totalAmount` | Validated business data |

### 12.1. Versioning Rules

When a schema changes:

1. Prefer **backward-compatible** changes if older consumers must remain running.
2. Maintain version information in a consistent location, whether `type` or header `schemaVersion`; define their relationship clearly if both are used.
3. Consumers should reject or route unsupported versions to a controlled error flow.
4. Across multiple languages, never require receivers to know the sender's Java class names.
5. Never silently alter the meaning of `order.created.v1`.

### 12.2. Size and Performance Rules

Custom headers live in message metadata, incurring network transfer, serialization, and storage costs. Long headers reduce batching efficiency and increase memory pressure.

- Keep headers **short and purposeful**.
- Do not split the body into hundreds of separate headers.
- Avoid putting tokens, long stack traces, or large binary files in headers.
- For large payloads, consider storing content in object storage and publishing a controlled reference when architecture allows.
- Enforce policies for message size limits, prefetch, concurrency, and preventing unbounded queue accumulation.

### 12.3. Security Rules

`BasicProperties` and headers are neither digital signatures nor identity proofs. Any principal permitted to publish can set `source`, `app_id`, `type`, or a custom `tenantCode`.

Therefore:

- Authenticate and authorize RabbitMQ per **vhost, exchange, and queue** with dedicated service/user accounts.
- When transport security is required, use TLS; standard AMQP does not encrypt bodies or headers by itself.
- Never trust a `tenantCode` header for authorization without verifying identity and data ownership.
- Define a schema/field allowlist and drop or reject invalid metadata.
- Avoid uncontrolled `__TypeId__` usage that loads and instantiates arbitrary Java objects.
- For sensitive data, restrict read permissions on Management UI, DLQs, and logs.

## 13. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Consumer cannot parse JSON | `content_type` or encoding mismatches body; schema changed | Inspect body bytes, charset, converter, version |
| Message arrives at wrong queue | Wrong exchange/routing key/binding | Check publish envelope and topology; custom headers do not alter topic/direct routing |
| No reply received for request | Wrong `reply_to` or `correlation_id`; consumer timeout | Check reply queue, correlation matching, and wait timeout |
| Message still delivered despite `priority` | Queue lacks priority support/config as expected or message was already prefetched | Inspect queue type, policy, and prefetch |
| Message disappears after TTL | `expiration` elapsed; missing or misconfigured DLX | Check TTL, dead-letter policy, DLQ |
| `message_id` set yet consumer still sees duplicates | Broker does not automatically deduplicate by ID | Implement inbox/idempotency at the consumer |
| Header `schemaVersion` fails type cast | One side sent integer, other expected string, or converter changed type | Log received runtime type, standardize schema |
| Broker does not route by `tenantCode` | Using topic/direct exchange or missing matching headers binding | Check exchange type, `x-match`, and header values |
| See `x-death` but no `retryCount` header | `x-death` is added by dead-lettering; `retryCount` is an app convention | Separate broker metadata from app metadata |
| RabbitMQ confirms publish yet consumer does not process | Confirm is publisher-side only, not a business acknowledgement | Inspect listener, queue, ack/nack, DLQ |

An effective diagnostic principle: read in order **publish target → properties → headers → body → delivery envelope → consumer state**. This avoids blaming headers when the real culprit is a binding or an acknowledgement bug.

## 14. Verification Lab and Self-Review Questions

### 14.1. Lab Exercise

You have RabbitMQ running via Docker or Docker Compose with the Management Plugin, plus a Java or Spring AMQP application. Do the following:

1. Create topic exchange `demo.events`, durable queue `demo.order.audit`, and binding `order.created`.
2. Publish JSON message `{"orderId":"O-102"}` with `content_type=application/json`, `type=order.created.v1`, `delivery_mode=2`, a unique `message_id`, and custom header `schemaVersion=1`.
3. Open the queue in the Management UI and inspect properties, headers, body, and routing key. Record which fields belong to `BasicProperties` and which belong to the delivery.
4. Consume via `basicGet` or Spring `@RabbitListener`, print `getMessageId()`, `getType()`, `getHeaders()`, and routing key. Ack after successful processing.
5. Publish again with `schemaVersion=2` while keeping the same routing key. Confirm the **topic exchange** still routes by binding; the consumer itself must evaluate schema support.
6. Test a separate headers exchange with `x-match=all`, `documentType=invoice`, and `format=pdf`; publish a message missing one of the two headers and compare the outcome.
7. Create a test queue with TTL/DLX if you want to observe `expiration` and dead-letter metadata. Do not test on production queues.

**Completion criteria:** you can explain how values in `BasicProperties`, the headers table, and the envelope differ, and explain why `message_id`, `correlation_id`, `expiration`, and `priority` are not equivalent to custom headers with matching names.

### 14.2. Self-Check Questions

1. Is `routingKey` a field of `AMQP.BasicProperties`? Why or why not?
2. Is `headers` a standard property or an independent set of custom properties?
3. For a consumer to decode UTF-8 JSON properly, which details should be agreed upon?
4. When is `correlation_id` more necessary than `message_id`?
5. If you set `headers["ttl"] = 30000`, does the broker automatically expire the message?
6. Why does `delivery_mode=2` still require publisher confirms, consumer acks, and idempotency?
7. Does `schemaVersion` replace Spring JSON converter's `__TypeId__`? What different purposes do they serve?
8. Why are `x-death` and `redelivered` not the same piece of information?
9. Does a message carrying `type=payment.completed.v1` guarantee a valid body?
10. How would you design metadata when an event must be processed by multiple services across multiple programming languages?

## 15. Conclusion

In AMQP 0-9-1, **`BasicProperties`** provides standard attributes; **`headers`** is a field table inside `BasicProperties` for extending metadata; the **body** carries the payload; and the **exchange/routing key and delivery envelope** describe the routing path or a specific message delivery.

Prefer standard properties whenever a built-in semantic fits: `content_type`, `delivery_mode`, `message_id`, `correlation_id`, `reply_to`, `expiration`, and `priority`. Use `headers` for application-contract metadata, standardizing types, size, naming, and versioning. When integrating RabbitMQ with Java Client or Spring AMQP, handling metadata properly enables clean routing design, easier debugging, and reliable mechanisms like confirms, acks, retries, dead-lettering, and quorum queues.

### References

- [RabbitMQ — AMQP 0-9-1 Model](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Message TTL](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
