# TextMessage, BytesMessage, MapMessage, StreamMessage, and ObjectMessage

> **Chapter:** Message Design  
> **Context:** ActiveMQ Classic and ActiveMQ Artemis; Java producers/consumers using JMS.  
> **Focus:** Choosing the right **body type** based on data shape, read/write mechanics, schema evolution capability, and cross-application compatibility.

## 1. All are JMS Messages, but their bodies differ vastly

JMS defines a base `Message` type and several subtypes representing **data inside the body**. Choosing the wrong type forces producers and consumers to rely on implicit assumptions: field order, data types, Java libraries, or how the provider serializes data. When two systems evolve independently, those assumptions easily become production failures.

| JMS Type | What does the body hold? | Typical read API | Best suited for | Key limitations |
|---|---|---|---|---|
| **TextMessage** | A `String` (can be JSON, XML, or plain text) | `getText()` | JSON events, easily observable data, cross-language integration | Must **explicitly** define and validate schema/format |
| **BytesMessage** | Byte sequence; API supports sequential primitive reads/writes | `readBytes(...)`, `readInt()` | Protobuf, Avro, binary payloads, custom formats | Consumer must know encoding, framing, and version |
| **MapMessage** | Set of field name → value pairs of JMS-supported types | `getString("orderId")` | Flat record-style messages with many named fields | Not a general JSON object; limited types and nested structures |
| **StreamMessage** | Sequence of typed values in write order | `readString()`, `readLong()` | Fixed positional protocols, legacy integration | Reordering or adding fields easily breaks consumers |
| **ObjectMessage** | Serialized representation of a `Serializable` Java object | `getObject()` | Legacy Java systems sharing tightly controlled DTOs | Java class/version coupling, Java deserialization risks; **not recommended for new designs** |

Do not confuse **BytesMessage** with requiring "every byte represents a file or binary blob," or **TextMessage** with "the broker understands JSON." The broker mainly transfers and stores messages; **the business meaning of the body is a contract between producer and consumer**.

### 1.1. The body is not a header or message property

All five types inherit the **header** and **properties** sections of `Message`. For example:

```java
message.setJMSCorrelationID("request-789");
message.setStringProperty("eventType", "OrderCreated");
message.setIntProperty("schemaVersion", 2);
message.setStringProperty("contentType", "application/json");
```

- `JMSCorrelationID` is a standard header for correlating request/reply or business flows.
- `eventType`, `schemaVersion`, and `contentType` here are **application properties we set ourselves**; `contentType` is not a standard JMS header that makes the broker parse JSON automatically.
- **Message selectors** typically operate on headers/properties per JMS selector semantics and do **not** automatically query JSON content inside a `TextMessage`.
- Properties only support a standard set of types such as boolean, byte, short, int, long, float, double, and String; do not put an arbitrary Java object into a property.

If you need to filter by `tenant` or `eventType` at the broker, provide normalized properties while keeping full business data in the body. Avoid maintaining two conflicting values for the same meaning.

## 2. TextMessage: convenient for schema-based event contracts

`TextMessage` stores a string, allowing you to send JSON/XML or another text format. It does **not** guarantee that the body is valid JSON or enforce JSON Schema; the consumer must deserialize and validate it.

### 2.1. Sending and reading JSON

```java
// Session, producer, and consumer were created earlier.
String json = "{"
        + "\"schemaVersion\":2,"
        + "\"eventId\":\"evt-100\","
        + "\"eventType\":\"OrderCreated\","
        + "\"orderId\":\"O-100\","
        + "\"amountMinor\":129900,"
        + "\"currency\":\"VND\""
        + "}";

TextMessage outgoing = session.createTextMessage(json);
outgoing.setStringProperty("contentType", "application/json");
outgoing.setIntProperty("schemaVersion", 2);
outgoing.setStringProperty("eventType", "OrderCreated");
producer.send(outgoing);

// Receiving side:
Message incoming = consumer.receive(5000);
if (!(incoming instanceof TextMessage)) {
    throw new IllegalArgumentException("Expected TextMessage");
}
String text = ((TextMessage) incoming).getText();
// Parse + validate using Jackson/Gson or an appropriate JSON library.
```

In real applications, **serialize DTOs via a JSON library** instead of manual string concatenation. Define a versioned schema and clear rules for required fields, null values, timestamps, monetary amounts, and extension fields.

### 2.2. Easy-to-miss details

- `getText()` can return `null` if no text was set; a **null body** differs from an empty string `""`.
- A Java `String` is a character sequence; how the provider represents it on the wire/storage depends on the protocol. Do not claim every `TextMessage` is always verbatim UTF-8 JSON bytes.
- Monetary values such as `129900` should follow a **smallest minor unit** (`amountMinor`) or decimal string convention per the contract, avoiding floating-point inference.
- For JSON consumed across multiple languages, test Unicode, large integers, time zones, and compatibility when adding fields.
- Very large bodies increase parse latency, memory usage, and broker pressure; large files are usually better suited to object storage + a reference message with checksum and proper access controls.

**Choose TextMessage when:** integrating JSON events between Java and Python/Node/.NET systems, needing easily observable payloads, and planning for schema evolution.

## 3. BytesMessage: defining exact format and framing

`BytesMessage` is a byte-containing body. JMS lets you write byte arrays directly or primitives sequentially, such as `writeInt`, `writeLong`, `writeUTF`. The receiver must know **which format was written**.

### 3.1. Sending binary data with format metadata

```java
byte[] protobufBytes = encodeOrderWithProtobuf(order); // Application function

BytesMessage outgoing = session.createBytesMessage();
outgoing.writeBytes(protobufBytes);
outgoing.setStringProperty("contentType", "application/x-protobuf");
outgoing.setStringProperty("schemaName", "OrderCreated");
outgoing.setIntProperty("schemaVersion", 3);
producer.send(outgoing);
```

Here `encodeOrderWithProtobuf` is an application function, not a JMS API. If sending Protobuf, the receiver needs the matching schema/generated code or compatible registry.

When reading, enforce a size limit **before** allocating memory:

```java
BytesMessage incoming = (BytesMessage) consumer.receive(5000);
if (incoming == null) {
    throw new IllegalStateException("No message");
}
long bodyLength = incoming.getBodyLength();
final long maxPayloadBytes = 1024 * 1024; // Application limit: 1 MiB

if (bodyLength > maxPayloadBytes) {
    throw new IllegalArgumentException("Payload too large");
}

java.io.ByteArrayOutputStream buffer =
        new java.io.ByteArrayOutputStream((int) bodyLength);

byte[] chunk = new byte[4096];
int count;
while ((count = incoming.readBytes(chunk)) != -1) {
    if (count == 0) {
        throw new IllegalStateException("No read progress");
    }
    buffer.write(chunk, 0, count);
}
byte[] payload = buffer.toByteArray();
// decodeOrderWithProtobuf(payload) according to actual schemaVersion.
```

Here the producer wrote **a single byte-array field** via `writeBytes`, so reading sequentially in chunks is appropriate. If the body contains multiple interleaved primitive/byte-array fields, the consumer must read the exact structure written rather than arbitrarily concatenating everything as Protobuf bytes.

### 3.2. Writing primitives differs from writing raw bytes

The following two producers create **two different body formats**:

```java
// Format A: a string written using JMS writeUTF.
BytesMessage a = session.createBytesMessage();
a.writeUTF("xin chào");

// Format B: plain UTF-8 bytes.
BytesMessage b = session.createBytesMessage();
b.writeBytes("xin chào".getBytes(
        java.nio.charset.StandardCharsets.UTF_8));
```

`writeUTF` applies framing/encoding per JMS/DataOutput UTF rules, including a length prefix, and **must not** be treated as raw UTF-8 bytes like `String.getBytes(UTF_8)`. If a non-Java application expects UTF-8 JSON, use the exact raw-bytes format specified in the contract rather than implicitly using `writeUTF`.

### 3.3. Read mode, write mode, and read position

- When newly created, `BytesMessage` is in **write-only body mode**; after receipt, the body is in **read-only mode**.
- `reset()` switches the body to read-only and resets the read cursor to the beginning; useful when a producer wants to inspect the body before sending.
- `clearBody()` clears the old body and makes it writable again (be careful not to accidentally discard a message being prepared).
- `readBytes(byte[])` uses a caller-supplied buffer and can return `-1` when reaching the end of the byte array/stream per JMS semantics; never loop infinitely or confuse the number of bytes read with `getBodyLength()` in a multi-field message.
- With primitive APIs such as `writeInt` followed by `writeUTF`, the consumer must call `readInt` then `readUTF` in the exact same order.

**Choose BytesMessage when:** you need compact binary data (Protobuf/Avro), media within broker size limits, or integration over an agreed byte-level format standard.

## 4. MapMessage: flat records with named, typed fields

`MapMessage` holds a map from **String field names** to JMS-supported values: primitives, corresponding wrappers, `String`, and `byte[]`. It is not a general `Map<String, Object>` capable of holding nested lists, nested maps, or custom DTOs.

```java
MapMessage outgoing = session.createMapMessage();
outgoing.setString("orderId", "O-100");
outgoing.setLong("amountMinor", 129900L);
outgoing.setString("currency", "VND");
outgoing.setBoolean("priority", false);
outgoing.setBytes("hash", new byte[] { 0x01, 0x02 });
producer.send(outgoing);

// Receiving side:
MapMessage incoming = (MapMessage) consumer.receive(5000);
String orderId = incoming.getString("orderId");
long amountMinor = incoming.getLong("amountMinor");
String currency = incoming.getString("currency");
boolean priority = incoming.getBoolean("priority");
byte[] hash = incoming.getBytes("hash");
```

### 4.1. Differences compared to JSON TextMessage

| Criterion | MapMessage | TextMessage with JSON |
|---|---|---|
| Field access | Accessed via `getString("key")`, `getLong("key")` | Deserialize JSON object then access keys |
| Types | Only types supported by JMS MapMessage | JSON object/array/null/number/string/boolean; schema adds constraints |
| Nested data | Cannot directly hold arbitrary nested objects/maps | Can represent nested structures |
| Non-Java integration | Depends on JMS/provider protocol mapping | Easier when parties agree on text/binary JSON |
| Schema evolution | Can add optional fields, but must define defaults/types | Can explicitly version schemas and use validators |
| Debugging | Tools must understand JMS map bodies | Text JSON is easy to read/log (once sensitive data is redacted) |

### 4.2. Rules to respect

- **Field names are case-sensitive**: `orderId` differs from `orderID`.
- `itemExists("field")` distinguishes an absent field from a field with a null value.
- Getter methods define JMS conversion rules for certain primitives/strings, but you **should not** rely on implicit coercion between producer and consumer. The contract should state explicitly that `amountMinor` is `long` and `priority` is `boolean`.
- `setObject` only accepts MapMessage-supported types; `setObject("order", new OrderDto(...))` is not a valid way to send arbitrary DTOs.
- JMS selectors inspect **message properties**, not `MapMessage` body fields directly. If the broker must filter by `currency`, set a `currency` property as well per the contract.

**Choose MapMessage when:** you have a flat record, simple field types, the entire exchange stays within tested JMS/provider ecosystems, and no nested schema is needed.

## 5. StreamMessage: ordered values without field names

`StreamMessage` stores a **sequence of typed values** in the exact order written. It differs from `BytesMessage` in that the API carries typed-field semantics, while sharing the requirement that producer and consumer agree on order.

```java
// Producer convention: field 1 = orderId, 2 = amountMinor, 3 = urgent.
StreamMessage outgoing = session.createStreamMessage();
outgoing.writeString("O-100");
outgoing.writeLong(129900L);
outgoing.writeBoolean(true);
producer.send(outgoing);

// Consumer must read in the exact same order:
StreamMessage incoming = (StreamMessage) consumer.receive(5000);
String orderId = incoming.readString();
long amountMinor = incoming.readLong();
boolean urgent = incoming.readBoolean();
```

### 5.1. Why is it fragile during version upgrades?

Version 1:

```text
[orderId:String] [amountMinor:long] [urgent:boolean]
```

If version 2 inserts `currency:String` in the middle without updating the consumer:

```text
[orderId:String] [currency:String] [amountMinor:long] [urgent:boolean]
```

The old consumer still reads element 2 with `readLong()`, but it is actually `String "VND"`. The result can be `MessageFormatException` or a conversion error, depending on JMS-supported conversions. There is no key to identify "this is currency."

Prevention when forced to use StreamMessage: freeze field order, document a strict type table, place a version field first and dispatch decoders by version, then test both new-producer/old-consumer and vice versa.

### 5.2. Byte-array fields in StreamMessage

`writeBytes(byte[])` writes a byte-array field. When reading with `readBytes(byte[])`, multiple calls may be required to consume the whole field; once the bytes end, JMS returns `-1`, and only then does the consumer proceed to read the next field in sequence. Never misread a byte-array field as a scalar type.

**Choose StreamMessage when:** the integration contract has standardized a very stable positional sequence, typically in legacy systems. For new events whose fields evolve over time, schema-backed JSON/Protobuf is usually much clearer.

## 6. ObjectMessage: convenient in legacy Java, but tightly coupled and high-risk

`ObjectMessage` carries the serialized representation of an object implementing `java.io.Serializable`. It looks attractive because the producer can send a DTO without writing a custom serializer:

```java
public final class OrderSnapshot
        implements java.io.Serializable {

    private static final long serialVersionUID = 1L;

    private final String orderId;
    private final long amountMinor;

    public OrderSnapshot(String orderId, long amountMinor) {
        this.orderId = orderId;
        this.amountMinor = amountMinor;
    }

    public String getOrderId() {
        return orderId;
    }

    public long getAmountMinor() {
        return amountMinor;
    }
}

// Producer:
ObjectMessage outgoing = session.createObjectMessage(
        new OrderSnapshot("O-100", 129900L));
producer.send(outgoing);

// Java consumer with the same compatible class:
ObjectMessage incoming = (ObjectMessage) consumer.receive(5000);
OrderSnapshot order = (OrderSnapshot) incoming.getObject();
```

### 6.1. Three layers of constraints

1. **Java classpath and binary compatibility.** The consumer needs the matching class and typically a compatible `serialVersionUID`. `serialVersionUID` does **not** replace a schema evolution plan or guarantee that new/old fields carry the right semantics.
2. **Poor cross-language interoperability.** A Python/Node consumer cannot automatically decode native Java serialization into a business DTO simply because the broker supports AMQP 1.0; it requires specialized decoders/mappings and format agreements.
3. **Deserialization security risks.** Deserializing objects from untrusted data can trigger gadget chains or runtime errors. ActiveMQ Classic clients provide trusted-packages controls, and Artemis also offers deserialization allow/deny configurations; exact mechanisms depend on client/broker versions.

**Never enable "trust all packages" options just to make a demo work.** For legacy systems forced to use ObjectMessage, allowlist only the minimal required packages, restrict publish permissions, keep dependencies updated, and verify deserialization policies across sender, receiver, and broker.

### 6.2. Cost and impact of changing a DTO

If a producer evolves `OrderSnapshot(String orderId, long amountMinor)` to a structure adding `BigDecimal total`, an old consumer may misread fields, silently receive null, or fail deserialization. Actual compatibility also depends on field types, `serialVersionUID`, custom serialization, and code versions.

**Choice for new systems:** move to `TextMessage` with JSON schema or `BytesMessage` with Protobuf/Avro so the contract stays independent of JVM class internals.

## 7. Running all five types with Java JMS

The lab below uses **ActiveMQ Classic JMS client 5.x** (OpenWire) so it runs easily on Classic or Artemis with an **OpenWire acceptor**. It lets you observe each received body type and how to read each properly. Note: **ObjectMessage is shown for legacy illustration**, not as a recommendation for new production flows.

### 7.1. Dependencies and prerequisites

Maven dependency:

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.5</version>
</dependency>
```

Uses `javax.jms` per the 5.x client. The broker should run at `tcp://localhost:61616`, or pass another URL via argument; credentials (if needed) come from `BROKER_USER`/`BROKER_PASSWORD`. Each run uses a unique queue name, requiring appropriate resource creation permissions; use a test broker with no competing consumers.

With this ActiveMQ Classic client version, the `ObjectMessage` section uses a specific package allowlist `demo.messaging`. Some brokers also enforce deserialization controls server-side and may need configuration; if your organization forbids ObjectMessage, **omit the ObjectMessage section in the demo rather than relaxing security policies**.

### 7.2. Complete producer/consumer program

Create `src/main/java/demo/messaging/MessageBodyTypesDemo.java`:

```java
package demo.messaging;

import java.io.ByteArrayOutputStream;
import java.io.Serializable;
import java.util.Arrays;
import java.util.UUID;
import javax.jms.*;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class MessageBodyTypesDemo {

    public static final class OrderSnapshot implements Serializable {
        private static final long serialVersionUID = 1L;
        private final String orderId;
        private final long amountMinor;

        public OrderSnapshot(String id, long amount) {
            this.orderId = id;
            this.amountMinor = amount;
        }

        @Override
        public String toString() {
            return orderId + ":" + amountMinor;
        }
    }

    public static void main(String[] args) throws Exception {
        String url = args.length > 0 ? args[0] : "tcp://localhost:61616";
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        // Allowlist for legacy ObjectMessage; avoid trustAllPackages.
        factory.setTrustedPackages(Arrays.asList(
                "demo.messaging", "java.lang", "java.util"));

        String user = System.getenv("BROKER_USER");
        String pass = System.getenv("BROKER_PASSWORD");
        Connection connection = (user == null || user.isEmpty())
                ? factory.createConnection()
                : factory.createConnection(user, pass);

        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                String queueName = "demo.bodytypes." + UUID.randomUUID();
                Queue queue = session.createQueue(queueName);
                MessageProducer producer = session.createProducer(queue);
                MessageConsumer consumer = session.createConsumer(queue);

                try {
                    TextMessage text = session.createTextMessage(
                            "{\"orderId\":\"O-100\",\"amountMinor\":129900}");
                    text.setStringProperty("bodyFormat", "json");
                    producer.send(text);

                    BytesMessage bytes = session.createBytesMessage();
                    bytes.writeBytes(new byte[] {1, 2, (byte) 255});
                    bytes.setStringProperty(
                            "bodyFormat", "application/octet-stream");
                    producer.send(bytes);

                    MapMessage map = session.createMapMessage();
                    map.setString("orderId", "O-100");
                    map.setLong("amountMinor", 129900L);
                    producer.send(map);

                    StreamMessage stream = session.createStreamMessage();
                    stream.writeString("O-100");
                    stream.writeLong(129900L);
                    stream.writeBoolean(true);
                    producer.send(stream);

                    ObjectMessage object = session.createObjectMessage(
                            new OrderSnapshot("O-100", 129900L));
                    producer.send(object);

                    session.commit(); // Commit all five sends.
                    connection.start();

                    for (int i = 0; i < 5; i++) {
                        Message incoming = consumer.receive(10_000L);
                        if (incoming == null) {
                            session.rollback();
                            throw new IllegalStateException(
                                    "Expected five messages");
                        }

                        try {
                            printBody(incoming);
                            session.commit(); // ACK this receipt.
                        } catch (Exception ex) {
                            session.rollback();
                            throw ex;
                        }
                    }
                } finally {
                    try {
                        producer.close();
                    } finally {
                        consumer.close();
                    }
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void printBody(Message m) throws Exception {
        if (m instanceof TextMessage) {
            String text = ((TextMessage) m).getText();
            System.out.println("TextMessage: " + text);

        } else if (m instanceof BytesMessage) {
            BytesMessage bytes = (BytesMessage) m;
            long length = bytes.getBodyLength();
            if (length > 1024 * 1024) {
                throw new IllegalArgumentException("Oversized bytes");
            }

            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] chunk = new byte[1024];
            int n;
            while ((n = bytes.readBytes(chunk)) != -1) {
                if (n <= 0) {
                    throw new IllegalStateException("No read progress");
                }
                out.write(chunk, 0, n);
            }
            System.out.println("BytesMessage: " +
                    Arrays.toString(out.toByteArray()));

        } else if (m instanceof MapMessage) {
            MapMessage map = (MapMessage) m;
            System.out.printf("MapMessage: %s %d%n",
                    map.getString("orderId"),
                    map.getLong("amountMinor"));

        } else if (m instanceof StreamMessage) {
            StreamMessage stream = (StreamMessage) m;
            System.out.printf("StreamMessage: %s %d %s%n",
                    stream.readString(),
                    stream.readLong(),
                    stream.readBoolean());

        } else if (m instanceof ObjectMessage) {
            Object value = ((ObjectMessage) m).getObject();
            if (!(value instanceof OrderSnapshot)) {
                throw new IllegalArgumentException("Unexpected class");
            }
            System.out.println("ObjectMessage: " + value);

        } else {
            throw new IllegalArgumentException(
                    "Unsupported JMS message type");
        }
    }
}
```

**Main flow:** send five messages of different body types to the same queue → commit producer transaction → receive each message → branch on the actual JMS type → commit after successful read. The consumer-side `session.commit()` calls here only illustrate JMS handling; if a real database or side effect exists, you must still apply idempotency/transaction design.

### 7.3. What to observe

On a test broker with no other consumers and default priorities, output looks roughly like:

```text
TextMessage: {"orderId":"O-100","amountMinor":129900}
BytesMessage: [1, 2, -1]
MapMessage: O-100 129900
StreamMessage: O-100 129900 true
ObjectMessage: O-100:129900
```

`-1` in the bytes output is how Java prints **signed byte 0xFF**, not a `readBytes()` error. Binary troubleshooting tools should usually display hex or Base64 for operators to avoid confusion.

Do not treat the send order observed from a **single producer** as a global ordering guarantee across a system with multiple producers, concurrent consumers, priorities, and redelivery.

If testing ObjectMessage on a broker/client with deserialization-blocking policies, that is an **active security policy**; do not work around it by trusting all packages.

## 8. Schema evolution: same data, different flexibility

Suppose version 1 of an event has `orderId` and `amountMinor`; the next version adds `currency`, and later adds an item list.

| Type | Adding `currency` | Adding `items[]` | Compatibility strategy |
|---|---|---|---|
| TextMessage JSON | Usually add property in object; old consumers can ignore unknown fields | JSON array supported natively | `schemaVersion`, optional/default, JSON Schema, contract tests |
| BytesMessage Protobuf | Add field with new tag per Protobuf rules | Repeated field, nested messages | Keep tags/types stable, manage schemas and generated code |
| MapMessage | Add a newly named key | Cannot directly represent nested object lists | Use flat records only; define getter types and defaults |
| StreamMessage | Appending may work if old consumers only read a prefix, but must be tested | Must invent custom encoding and positions | Include version and position-specific parsers |
| ObjectMessage | Class/serialVersionUID changes can break versions | Bound to Java class graph | Avoid as a public contract; plan format migration |

**Principle:** choose a **schema contract independent of whether the broker is Classic or Artemis**. When cross-language support or multi-team updates are needed, prefer a clear, versioned format and test compatibility across producer/consumer versions.

### 8.1. Test plan when changing message type

Never switch from `MapMessage` to `TextMessage` while keeping the same destination name and assuming old consumers will cope. A safer rollout path:

1. Define the new schema, content type, version, and conversion from old data.
2. Check whether old consumers can receive the new type; usually **no** if they hard-cast.
3. If incompatible, use a new versioned destination/topic or a tested adapter.
4. Deploy the new consumer first, testing replay/rollback for each message type.
5. Switch the producer after read capability is live; monitor message format errors and backlog.
6. Avoid mixing two body types on the same queue unless downstream already has a version/type-aware dispatcher.

## 9. Quick selection by real-world scenario

| Scenario | Recommended choice | Why |
|---|---|---|
| Java → Node.js/Python, needing easy-to-debug JSON | **TextMessage + JSON schema** | Easy integration, named fields, versionable |
| Compact binary payload, high messages/sec | **BytesMessage + Protobuf/Avro** | Explicit format, compact payload; requires schema registry/versioning |
| Flat order record, pure Java JMS | **MapMessage** | Named and typed getters, no JSON parser needed |
| Fixed positional format in a legacy system | **StreamMessage** | Sequential reads match an ordered contract |
| Legacy Java system already using Serializable DTOs | **ObjectMessage**, restricted to legacy | Must control deserialization, class versions, and permissions |
| Very large files or multi-MB/GB objects | **Reference message pointing to object storage** | Reduces memory, journal, and broker bandwidth pressure |

If deciding between **MapMessage** and **TextMessage JSON** for a new system, the deciding factors are **whether non-JMS technologies need to read it, whether nested data exists, and whether schema tooling is required**. If yes, JSON or a binary schema format is generally more flexible.

## 10. Common errors and how to verify

| Symptom | Possible cause | Resolution |
|---|---|---|
| `ClassCastException` on receive | Consumer assumed wrong `Message` subtype | Check `instanceof`/body type and align contract |
| `MessageFormatException` | `StreamMessage` read out of order, or invalid JMS type conversion | Verify field order, schema version, and getter types |
| `MessageEOFException` | Read past the end of Bytes/Stream body | Use explicit framing and avoid reading beyond field count |
| JSON parse error | TextMessage contains plain text or a different schema | Check `contentType` property, `schemaVersion`, and sample payloads |
| Selector fails to filter by body field | Body is not a message property | Set filterable properties when publishing |
| Binary decoded as garbled text | Producer/consumer disagree on charset/body section | Lock down binary format, UTF-8 policy, or Protobuf decoder |
| ObjectMessage rejected | Package/class untrusted or class missing | Review policy, narrow allowlist; never enable trust-all |
| Old consumer fails on new field | Bad schema evolution or body-type change | Run contract tests, version schemas, handle fallbacks |
| Oversized message causes slowdown/OOM | Allocating full payload, broker paging, or heavy consumer parsing | Set message limits, stream appropriately, or point to object storage |

### 10.1. Minimum end-to-end test checklist

- **Exact types:** send each of the five subtypes in turn; receiver never mis-casts.
- **Boundaries:** empty/null text, missing `MapMessage` field, empty binary, missing `StreamMessage` field, changed `ObjectMessage` class.
- **International data:** Vietnamese Unicode in Text/Map/Stream; verify no character loss.
- **Versions:** v1/v2 producers interacting with v1/v2 consumers across a compatibility matrix.
- **Resource limits:** messages near size limit, parse timeouts, consumer memory.
- **Interoperability:** JSON/Protobuf from non-Java clients if required; test both Artemis and Classic over actual protocols.
- **Security:** sensitive data not logged in full payloads; ObjectMessage never bypasses deserialization allowlist.

## 11. Practice questions

1. Why does sending JSON in a `TextMessage` not let a JMS selector filter on `orderId` inside the JSON?
2. Two `BytesMessage` instances both show "xin chào" when decoded manually, but one used `writeUTF` while the other used `writeBytes(UTF_8)`. Are their on-wire/body formats equivalent?
3. A `MapMessage` has `amountMinor` as `long` and an old consumer reads it via `getString`. What are the risks of implicit coercion, and how should the contract specify it?
4. A `StreamMessage` v2 inserts a new field before `amountMinor`. What errors might a v1 consumer encounter?
5. Why does `serialVersionUID=1L` not guarantee `ObjectMessage` is safe and compatible between two Java applications?
6. Design an `InventoryReserved` event requiring multiple line items and read by Python: which JMS body type, schema version, and application properties do you choose?
7. When migrating from Classic to Artemis, what must you verify if a new consumer reads messages over AMQP 1.0 instead of OpenWire, especially for `MapMessage` and `ObjectMessage`?

## 12. References

- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/) — defines `Message` and body subtypes, read/write modes, type conversions, and acknowledgment APIs.
- [Apache ActiveMQ Classic — JMS](https://activemq.apache.org/components/classic/documentation/jms) — JMS capabilities of ActiveMQ Classic.
- [Apache ActiveMQ Artemis — Using JMS or Jakarta Messaging](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html) — JMS/Jakarta clients and connections.
- [Apache ActiveMQ Classic — ObjectMessage security](https://activemq.apache.org/components/classic/documentation/objectmessage) — trusted-packages mechanism for deserializing ObjectMessage.
- [Apache ActiveMQ Artemis — AMQP](https://artemis.apache.org/components/artemis/documentation/latest/amqp.html) — mapping/integration when clients do not speak only Artemis Core.

**Takeaway:** **TextMessage** fits schema-backed text/JSON; **BytesMessage** suits well-defined binary formats; **MapMessage** represents flat named-field records; **StreamMessage** is an ordered sequence of fields; **ObjectMessage** couples you to Java serialization and requires strict security controls. When choosing a body type, prioritize **data contract clarity and evolvability** over API convenience.
