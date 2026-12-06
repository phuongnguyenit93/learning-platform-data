# Structure of JMS Message Headers, Properties, and Body

> **Chapter:** Message Design  
> **Context:** Apache ActiveMQ Classic/Artemis, Java producers and consumers using JMS/Jakarta Messaging to exchange messages via queues/topics. This lesson focuses on **the structure and data contract of an individual message**, without going deep into routing configuration, acknowledgments, or DLQs.

## 1. A message is organized into three parts

When sending an `OrderCreated` event, an application needs to describe **where it is sent**, **what metadata helps the broker/client process it**, and **what the actual business data is**. In JMS, a `Message` object has three information regions:

```text
JMS Message
├── Headers (standardized JMS fields)
│   ├── JMSMessageID, JMSTimestamp, JMSDestination
│   ├── JMSDeliveryMode, JMSPriority, JMSExpiration, JMSDeliveryTime
│   └── JMSCorrelationID, JMSReplyTo, JMSType, JMSRedelivered
├── Properties (named metadata with simple value types)
│   ├── eventType = "OrderCreated"          (String)
│   ├── schemaVersion = 2                   (int)
│   ├── region = "VN"                       (String)
│   └── JMSXDeliveryCount = 1               (supplied by provider)
└── Body (payload)
    └── TextMessage: {"eventId":"evt-1001","orderId":"O-1001",...}
```

- **Headers** have standard JMS semantics. Some are specified by the producer, while others are assigned by the **JMS provider** when sending or delivering the message.
- **Properties** are *name → typed value* pairs, convenient for filtering messages using a **message selector** and passing lightweight metadata between producer/consumer.
- **Body** contains the business content: text, bytes, map, stream, serializable Java object, or no body.

For example, `JMSMessageID` is an identifier assigned by the provider for a send operation; `eventId` inside the JSON is the **business event** identifier managed by the application. Both IDs can appear together, but **they do not replace each other**.

## 2. Headers: meaning, origin, and when values are populated

JMS header names are uppercase by standard; you cannot invent a new header merely by naming a variable `JMSFoo`. Application-specific metadata must reside in **properties** or the **body**.

| Header | Primary function | Who typically decides? | Reading notes |
| --- | --- | --- | --- |
| `JMSDestination` | Destination to which the message was sent | Set by provider on `send` | It is a `Destination`, not necessarily a queue name string |
| `JMSDeliveryMode` | `PERSISTENT` or `NON_PERSISTENT` | Chosen by producer; set on message by provider | Indicates delivery mode only; does not replace durability testing |
| `JMSExpiration` | Expiration time (epoch milliseconds) | Computed by provider from TTL on send | `0` means no JMS expiration |
| `JMSPriority` | Priority from `0` to `9` | Chosen by producer; defaults to `4` | Broker is not required to always deliver in strict priority order |
| `JMSMessageID` | Provider-generated message identifier | Provider on send | Can be `null` if ID generation is intentionally disabled |
| `JMSTimestamp` | Time the provider sent the message (epoch milliseconds) | Provider on send | Not necessarily the time the business event was created |
| `JMSCorrelationID` | Associates a message with an application-level request/transaction | Sending application | Commonly used for request–reply; not an automatic matching mechanism |
| `JMSReplyTo` | Destination where the receiving application should send a response | Sending application | Provider does not automatically create or send a reply |
| `JMSType` | Application-convention message classification string | Sending application | Does not automatically enforce schema, routing, or Java type |
| `JMSRedelivered` | Message was likely delivered previously | Provider during delivery | A redelivery indicator, not a processing-attempt identifier |
| `JMSDeliveryTime` | Earliest time the message is eligible for delivery (JMS 2.0+) | Computed by provider from delivery delay on send | Does not guarantee delivery at that exact millisecond |

### 2.1. Application-set headers vs. provider-managed headers

Headers that applications typically **set directly** before `send`:

```java
// message is a jakarta.jms.TextMessage that has already been created.
message.setJMSCorrelationID("request-42");
message.setJMSType("OrderCreated");
// If a request–reply mechanism is used:
// message.setJMSReplyTo(replyQueue);
```

Fields configured via **producer configuration**, rather than arbitrarily calling header setters:

```java
context.createProducer()
       .setDeliveryMode(DeliveryMode.PERSISTENT)
       .setPriority(7)
       .setTimeToLive(60_000L)
       .setDeliveryDelay(2_000L)
       .send(queue, message);
```

This example uses `JMSProducer` from JMS 2.0+/Jakarta Messaging. It instructs the provider to send as persistent, with priority `7`, TTL `60 seconds`, and delivery delay `2 seconds`. The provider computes headers such as `JMSTimestamp`, `JMSExpiration`, and `JMSDeliveryTime` when executing `send`.

**Do not set `JMSMessageID` manually to act as a business identifier.** If you need tracking across retries, use `eventId` or `idempotencyKey` in the body/properties. A resent business message can receive a **new `JMSMessageID`**.

### 2.2. Distinguishing the three timestamps

Suppose a producer sends at **12:00:00**, with a **2-second** delay and a **60-second** TTL:

| Field | Illustrative value | Meaning |
| --- | --- | --- |
| `JMSTimestamp` | 12:00:00 | Send timestamp assigned by the provider |
| `JMSDeliveryTime` | 12:00:02 | Message should not be delivered before this time |
| `JMSExpiration` | 12:01:00 | Message is no longer valid for delivery after this deadline |

This is an idealized example to distinguish the fields, **not a millisecond-accurate scheduling guarantee**. If you set TTL shorter than the delivery delay, the message can expire before being delivered. The time a business event occurred can be earlier than `JMSTimestamp`, so you can record `occurredAt` in the body.

When the message arrives at the consumer, `JMSRedelivered` and the `JMSXDeliveryCount` property (if supplied by the provider per specification/version) reflect broker delivery history, not whether the consumer already committed the external business operation.

### 2.3. Headers are not arbitrary content

Do not put JSON or sensitive data into `JMSType`, `JMSCorrelationID`, or queue names just for debugging convenience. Headers have standard semantics and may appear in logging/management tools. Your application contract should clearly define:

- **`eventId`:** ID of the business event (stable across retries).
- **`JMSCorrelationID`:** ID linking a request–reply chain or trace according to an agreed convention.
- **`JMSMessageID`:** Broker message ID used for observability and diagnostics, not as the default business key.

## 3. Properties: typed, named, filterable metadata

Properties are accessed via `Message.set<Type>Property` and `get<Type>Property`:

```java
message.setStringProperty("eventType", "OrderCreated");
message.setIntProperty("schemaVersion", 2);
message.setStringProperty("region", "VN");
message.setBooleanProperty("requiresReview", false);
message.setLongProperty("amountVnd", 125_000L);
```

JMS properties support primitive value types: `boolean`, `byte`, `short`, `int`, `long`, `float`, `double`, and `String`. `setObjectProperty` only accepts the corresponding wrapper types or `String` supported by the specification; do not use it to stuff arbitrary `List`, `Map`, `BigDecimal`, DTOs, or byte arrays. Complex data belongs in the **body**.

Important rules:

1. Property names follow JMS selector identifier rules (Java identifier style) and must avoid reserved keywords/names. Prefer simple names such as `eventType`, `schemaVersion`, `tenantId`.
2. Case sensitivity: `region` and `Region` are two different names.
3. A non-existent property differs from an empty value. Use `message.propertyExists("region")` before handling optional fields.
4. Typed getters only allow specific JMS-permitted type conversions. For example, a string property `"12"` should not be used in place of `int 12` in a selector contract.
5. Do not use properties to hold an entire JSON payload. Large metadata adds unnecessary serialization, indexing/filtering, and network transmission overhead.
6. Names starting with `JMSX` are reserved for JMS-defined properties; `JMS_<provider>` and certain special names belong to the provider scope. Applications should not hijack those names for custom data.

### 3.1. Standard extended properties and provider properties

Besides application properties, JMS defines the **`JMSX...`** group:

| Property | Purpose | Notes |
| --- | --- | --- |
| `JMSXDeliveryCount` | Counts how many times the message was delivered | JMS 2.0+ standardizes requiring providers to supply it; observes delivery count, not a business ID |
| `JMSXGroupID` | Groups related messages to support message grouping | How groups are pinned to consumers and rebalanced depends on the provider |
| `JMSXGroupSeq` | Sequence number/signal within a group | Group-termination conventions may have provider-specific extensions |
| `JMSXUserID` | Producer identity information depending on capability/provider | Should not treat this optional value as standalone authentication proof |

In ActiveMQ Classic/Artemis, `JMSXGroupID` is commonly used when you want the same group of work to be processed by one consumer in relative order. This is a broker dispatch mechanism, not a Java object serialization feature.

Certain broker-specific property names, such as scheduling or duplicate-detection properties, **are not part of the portable JMS contract**. When using them, document the Classic/Artemis version and protocol; do not expect another JMS provider to understand them.

### 3.2. Message selectors only read headers/properties, never parse the body

A consumer can ask the broker to deliver only messages with matching metadata:

```sql
eventType = 'OrderCreated'
AND schemaVersion >= 2
AND region = 'VN'
```

Creating a selector in JMS:

```java
String selector =
        "eventType = 'OrderCreated' AND schemaVersion >= 2 AND region = 'VN'";
JMSConsumer consumer = context.createConsumer(queue, selector);
```

Key points:

- A selector uses an SQL-like syntax subset with comparisons, `AND`/`OR`/`NOT`, `IS NULL`, `IN`, `LIKE`, etc., but it is **not an SQL query executed on a database**.
- Selectors operate on **properties** and JMS-allowed headers; they do not automatically parse JSON inside a `TextMessage`. If filtering by `region` is needed, the producer must set a `region` property or the architecture must include a dedicated classification step.
- Comparisons are **type-sensitive**: `schemaVersion = 2` compares numbers; `schemaVersion = '2'` compares strings and does not match.
- An unset property evaluates to `NULL` in a selector expression, causing expressions like `region = 'VN'` not to match; use `IS NULL` when catching missing fields.
- A selector only filters **delivery** to a consumer. On a queue, non-matching messages may **remain waiting** for other consumers, leading to a backlog. A selector is not an ACL or a tenant-authorization mechanism.

When filtering requirements are complex or traffic is high, measure actual latency: many selectors on a single queue can create evaluation overhead and be harder to operate than cleanly separated queues/routing.

## 4. Body: choosing the message type based on the data contract

JMS supports the following message types; your choice affects how Java reads/writes data and compatibility between producers and consumers.

| Type | Body contains | When to use | Risks/considerations |
| --- | --- | --- | --- |
| `TextMessage` | `String` | JSON, XML, schema-defined text | JMS does not validate JSON/schema/encoding on the wire |
| `BytesMessage` | Byte sequence and sequentially written/read primitives | Protobuf, binary Avro, file chunks, custom codecs | Both ends must agree on codec, version, and decoding |
| `MapMessage` | Map of name → primitive, `String`, `byte[]` | Small, simply structured payloads within the JMS ecosystem | Not JSON; types and cross-protocol compatibility may differ |
| `StreamMessage` | Ordered sequence of primitive/`String` values | Legacy stream-based formats | Must know exact read order/types; poorly suited for evolving schemas |
| `ObjectMessage` | Java `Serializable` object | Fully controlled legacy Java systems | Java deserialization poses security risks and class/version coupling; avoid for external integrations |
| `Message` | No body | Signals/triggers where only metadata matters | Must define clear meaning to avoid ambiguous "empty messages" |

### 4.1. `TextMessage` with JSON: the easiest contract to manage

```java
TextMessage event = context.createTextMessage(
    "{\"eventId\":\"evt-1001\","
    + "\"orderId\":\"O-1001\","
    + "\"totalVnd\":125000,"
    + "\"occurredAt\":\"2026-11-17T07:00:00Z\"}"
);
event.setStringProperty("contentType", "application/json");
event.setIntProperty("schemaVersion", 2);
```

Here `contentType` is an **application-defined property**, not a mandatory standard JMS header. JMS does not parse JSON automatically; the consumer must use a JSON library and validate the schema. Do not place data such as account numbers, tokens, or secrets into properties solely for filtering.

Define the meaning of `occurredAt` in JSON and distinguish it from `JMSTimestamp`: the business timestamp may be generated before sending to the broker begins, for example when saving to a transaction log or outbox.

### 4.2. `BytesMessage` when the payload has a dedicated codec

```java
byte[] encoded = encodeOrderEvent(); // Example: Protobuf serialization.

BytesMessage binary = context.createBytesMessage();
binary.writeBytes(encoded);
binary.setStringProperty("contentType", "application/x-protobuf");
binary.setIntProperty("schemaVersion", 3);
```

On the consumer side:

```java
if (message instanceof BytesMessage) {
    BytesMessage bytesMessage = (BytesMessage) message;
    long length = bytesMessage.getBodyLength();

    if (length < 0 || length > 1_000_000) {
        throw new IllegalArgumentException("Unexpected binary payload size");
    }

    byte[] data = new byte[(int) length];
    int read = bytesMessage.readBytes(data);
    if (read != data.length) {
        throw new IllegalStateException("Incomplete binary payload");
    }

    // OrderEvent parsed = decodeProtobuf(data);
}
```

`readBytes` reads from the current stream position. In real applications, enforce message-size limits, codec checks, malformed-data handling, and out-of-memory protection; for large messages, consider passing an object-storage URI and checksum instead of pushing unbounded blobs through the broker.

### 4.3. `MapMessage` and `ObjectMessage` differ fundamentally

```java
MapMessage map = context.createMapMessage();
map.setString("orderId", "O-1001");
map.setLong("totalVnd", 125_000L);
map.setBoolean("paid", false);
```

`MapMessage` defines a set of fields with simple types; **it does not instantiate a Java DTO** on the consumer. Conversely, `ObjectMessage` directly involves Java `Serializable` and Java's serialize/deserialize mechanism. Because of deserialization risks, package/class changes, and classloader issues, avoid `ObjectMessage` for messages from untrusted sources. ActiveMQ Classic/Artemis provide policies and options to control trusted/allowlisted classes depending on version; never disable those protections just to deserialize an old object.

### 4.4. Body and properties after receiving

With many providers, a received message has its body/properties in a **read-only** state per JMS. Calling setters on this data can throw `MessageNotWriteableException`. JMS provides:

- `clearBody()`: clears the body and makes it writable again according to the message type.
- `clearProperties()`: clears properties and allows resetting them.
- Neither method **should be understood as clearing all standard headers** or automatically creating a new business message.

In systems that perform forwarding/enrichment, the cleaner approach is usually to **create a new message** and explicitly copy intended fields so you do not accidentally carry over routing, reply-to, correlation, or provider-specific information.

## 5. Practical example: Artemis Jakarta JMS producer/consumer

Assume an **Artemis** broker is listening on `tcp://localhost:61616`, has a queue `orders.events`, and an account is granted send/consume permissions. If auto-create is disabled on the broker, an operator must configure the queue beforehand.

Illustrative Maven dependency (use a managed version compatible with your project's broker):

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.50.0</version>
</dependency>
```

These examples use `jakarta.jms`; if using Classic 5.x with `javax.jms`, replace the artifact with the corresponding `activemq-client` and update imports to match the API—the header/properties/body concepts remain the same.

### 5.1. Producer: explicitly configuring headers, properties, and body

File `OrderEventProducer.java`:

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class OrderEventProducer {
    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(required("ARTEMIS_URL"));

        try (JMSContext context = factory.createContext(
                required("ARTEMIS_USER"),
                required("ARTEMIS_PASSWORD"))) {

            Queue queue = context.createQueue("orders.events");

            String json = "{\"eventId\":\"evt-1001\","
                    + "\"orderId\":\"O-1001\","
                    + "\"totalVnd\":125000,"
                    + "\"occurredAt\":\"2026-11-17T07:00:00Z\"}";

            TextMessage message = context.createTextMessage(json);
            message.setJMSType("OrderCreated");
            message.setJMSCorrelationID("trace-42");

            message.setStringProperty("eventType", "OrderCreated");
            message.setIntProperty("schemaVersion", 2);
            message.setStringProperty("region", "VN");
            message.setStringProperty("contentType", "application/json");

            context.createProducer()
                   .setDeliveryMode(DeliveryMode.PERSISTENT)
                   .setPriority(4)
                   .setTimeToLive(60_000L)
                   .send(queue, message);

            // The provider typically populates generated headers after send.
            System.out.println("Message ID: " + message.getJMSMessageID());
            System.out.println("Timestamp: " + message.getJMSTimestamp());
            System.out.println("Expiration: " + message.getJMSExpiration());
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + key);
        }
        return value;
    }
}
```

Example environment configuration:

```text
ARTEMIS_URL=tcp://localhost:61616
ARTEMIS_USER=orders_app
ARTEMIS_PASSWORD=<secret provided by environment>
```

The code demonstrates three distinct tasks: `TextMessage` creates the JSON **body**, `set...Property` calls create filterable metadata, and `setDeliveryMode`/`setPriority`/`setTimeToLive` control **headers/behavior on send**. `JMSType` carries an application-chosen label and does not make Artemis automatically validate the JSON against `OrderCreated`.

### 5.2. Consumer: filtering by properties, reading headers and body

File `OrderEventConsumer.java`:

```java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class OrderEventConsumer {
    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(required("ARTEMIS_URL"));

        try (JMSContext context = factory.createContext(
                required("ARTEMIS_USER"),
                required("ARTEMIS_PASSWORD"))) {

            Queue queue = context.createQueue("orders.events");
            String selector = "eventType = 'OrderCreated'"
                    + " AND schemaVersion >= 2"
                    + " AND region = 'VN'";

            JMSConsumer consumer = context.createConsumer(queue, selector);
            Message received = consumer.receive(5_000L);

            if (received == null) {
                System.out.println("No matching event within 5 seconds");
                return;
            }
            if (!(received instanceof TextMessage)) {
                throw new IllegalArgumentException(
                        "Expected TextMessage, got " + received.getClass());
            }

            TextMessage text = (TextMessage) received;
            String eventType = received.getStringProperty("eventType");
            int version = received.getIntProperty("schemaVersion");

            System.out.println("JMSMessageID: " + received.getJMSMessageID());
            System.out.println("JMSCorrelationID: "
                    + received.getJMSCorrelationID());
            System.out.println("JMSType: " + received.getJMSType());
            System.out.println("JMSRedelivered: " + received.getJMSRedelivered());

            if (received.propertyExists("JMSXDeliveryCount")) {
                System.out.println("Delivery count: "
                        + received.getIntProperty("JMSXDeliveryCount"));
            }

            System.out.println("Event type: " + eventType);
            System.out.println("Schema version: " + version);
            System.out.println("JSON body: " + text.getText());

            // Next practical steps: parse JSON, validate schema, and
            // check eventId before updating business data.
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + key);
        }
        return value;
    }
}
```

Here the default `AUTO_ACKNOWLEDGE` keeps the focus on message structure; real applications must design proper error handling and commit/ack semantics. Do not assume "consumer received nothing" means a connection failure: a non-matching selector also causes `receive(timeout)` to return `null`.

**Design note:** Because both `JMSType="OrderCreated"` and property `eventType="OrderCreated"` are present, the two values can easily drift if set independently. Choose one consistent convention for the contract and test consistency; only maintain both when a specific integration requires it.

## 6. Durable message contracts across versions

When producers and consumers are deployed independently, message fields form an **API contract**. Recommended contract example:

```json
{
  "eventId": "evt-1001",
  "orderId": "O-1001",
  "totalVnd": 125000,
  "occurredAt": "2026-11-17T07:00:00Z"
}
```

| Region | Field | Purpose | Recommended convention |
| --- | --- | --- | --- |
| Header | `JMSMessageID` | Broker-level diagnostics/tracing | Assigned by provider; do not use as business ID |
| Header | `JMSCorrelationID` | Correlating requests/traces | Clearly defined (e.g., `trace-42`) |
| Property | `eventType` | Selector and event-type identification | Stable enum/string |
| Property | `schemaVersion` | Routing/decoding with the right schema | **Integer**, incremented when the contract changes |
| Property | `region` | Filtering messages by region | Standardized string with a defined value list |
| Property | `contentType` | Codec hint | `application/json` or an agreed MIME type |
| Body | `eventId` | Business-level deduplication | Stable ID across producer retries |
| Body | `orderId`, `totalVnd` | Business data | Enforce type, unit, and validation constraints |
| Body | `occurredAt` | Time the event occurred | UTC ISO 8601 standard |

Schema evolution principles:

1. Never silently change the meaning or type of a published field. For example, `totalVnd` is an **integer VND amount**—do not change it to decimal USD while keeping the old name.
2. When adding optional fields, define default values in the consumer and handle older-version messages.
3. For breaking changes, increment `schemaVersion` and provide multi-version consumers/codecs during the transition period.
4. Never rely on JSON object field order or specific Java DTO types as part of a cross-service contract.
5. Do not treat `JMSTimestamp` or `JMSMessageID` as the sole source of truth; business data may be replayed from an outbox or migrated to another broker.

### 6.1. What belongs in properties vs. body

A sound rule of thumb:

- **Properties:** small, stable fields usable for consumer selection, routing, or observability; e.g., `eventType`, `schemaVersion`, `region`.
- **Body:** data needed to execute business logic; e.g., item list, shipping address, monetary amounts, event timestamp.
- **Standard headers:** use strictly according to JMS semantics; never override them with an incompatible custom convention.

Do not place personal data or secrets in metadata just because management tools display it easily. For the body as well, control access, retention duration, and logging.

## 7. Common message-design mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Consumer selector misses messages | `schemaVersion` sent as `String` while selector compares numerically, or wrong property case | Use typed setters consistently and check `propertyExists` |
| JMS ID changes after retry | `JMSMessageID` is a per-send ID | Use a stable business `eventId` for deduplication |
| Message shows JSON body, yet selector `orderId = ...` fails to filter | `orderId` only exists inside the body | Put filterable metadata in typed properties, or redesign routing |
| JSON parsing fails | Two sides disagree on schema/fields/version | Use `schemaVersion`, schema validation, and contract tests |
| Message expires before worker reads it | Short TTL; delivery delay or long backlog | Tune TTL according to business requirements and measured latency |
| Wrong message types appear in topic/queue | `JMSType`/`eventType` does not automatically control routing in every provider | Check destination/routing configuration and specific rules |
| Consumer fails reading `ObjectMessage` | Class version mismatch, missing class, or trusted-class policy | Switch to a schema-based format; strictly control deserialization |
| Custom property stops working after switching providers | Relied on Classic/Artemis-specific extended properties | Separate portable JMS properties from provider extensions |
| Forwarding a message carries over stale metadata | Reused received message without explicitly selecting headers/properties | Create a new message and copy fields intentionally |

## 8. Hands-on verification exercises

**Setup:** a test Artemis broker, queue `orders.events`, the two Java programs from Section 5, and an account with send/consume permissions. Capture both producer/consumer logs and the fields shown in the broker console.

1. **Inspect the three parts:** run the producer then the consumer; distinguish `JMSMessageID`/`JMSTimestamp` in headers, `schemaVersion`/`region` in properties, and `eventId`/`orderId` in the body.
2. **Change property type:** modify the producer to `setStringProperty("schemaVersion", "2")` while keeping selector `schemaVersion >= 2`; observe the non-matching message or provider behavior per type semantics. Restore `setIntProperty` afterward.
3. **Test selector filtering:** change `region` to `SG` in the producer; the consumer filtering on `VN` will not receive it. Inspect the queue backlog to see that the message can still remain there.
4. **Test TTL:** set a very short TTL, stop the consumer long enough, then restart it; compare the outcome and `JMSExpiration`. Try a delivery delay greater than TTL to see that a message can expire before becoming eligible for delivery.
5. **Test versioning:** send one `schemaVersion=1` message and one `schemaVersion=2` message; use two different selectors and observe each receiving the right version.
6. **Compare JMS ID vs. event ID:** resend the same JSON `eventId` in a new JMS message; verify that the provider-generated IDs differ, illustrating the role of an idempotency key.
7. **Test body type:** replace `TextMessage` with `MapMessage`, then run the consumer expecting `TextMessage` to see why the contract type must be explicit.

**Self-check questions:**

- **Do `JMSMessageID` and `eventId` serve the same purpose?** No; one is assigned by the provider, the other is defined by the business domain.
- **Can a selector filter a JSON field that only exists in a `TextMessage` body?** Not directly under standard JMS selectors.
- **What does `JMSExpiration=0` mean?** No JMS expiration time.
- **Does `JMSReplyTo` make the broker send a reply automatically?** No; the responder must send the reply itself.
- **Does `JMSDeliveryTime` mean the broker is required to deliver at that exact second?** No; it is the earliest time eligible for delivery.
- **Is `setObjectProperty("x", new OrderDto())` a valid way to send a JMS object?** No; properties do not support arbitrary DTOs. `ObjectMessage` body has its own mechanism but should be avoided for new integrations.
- **Is using `MapMessage` equivalent to sending JSON?** No; `MapMessage` is a JMS-defined body with its own data types.

## 9. JMS Message design checklist

- [ ] Clearly separated standard headers, property metadata, and payload body.
- [ ] Not using `JMSMessageID` as the sole business ID for retry/dedup.
- [ ] Defined types, units, and meanings for properties and body fields.
- [ ] Filterable properties use simple types, stable names, and contain no secrets.
- [ ] Selectors account for missing fields, type mismatches, and backlog impact.
- [ ] Selected `TextMessage`/`BytesMessage`/`MapMessage` based on actual codecs and consumers.
- [ ] Included `schemaVersion` and a strategy for reading older messages during contract changes.
- [ ] TTL, priority, and delivery delay reflect business intent, not arbitrary values.
- [ ] Verified received data through the broker, including provider-generated headers.
- [ ] Identified any extended properties dependent on ActiveMQ Classic/Artemis.

## References

1. [Jakarta Messaging 3.1 — JMS Message, headers, properties, and body specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html).
2. [Jakarta Messaging 3.1 API — `Message`](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/message).
3. [Jakarta Messaging 3.1 API — `TextMessage`](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/textmessage).
4. [Apache ActiveMQ Artemis — Using JMS](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html).
5. [Apache ActiveMQ Classic — Message Features](https://activemq.apache.org/components/classic/documentation/message-features).
