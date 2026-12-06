# JSON, Encoding, and Data Type Conversion Across Applications

> **Chapter:** Message Design  
> **Context:** ActiveMQ Classic/Artemis transporting asynchronous messages between Java/JMS, JavaScript, Python, or other services.  
> **Goal:** Design **JSON payloads with explicit data-type contracts**, encode/decode UTF-8 properly, and prove the receiver faithfully reconstructs data semantics even across different languages or protocols.

## 1. Real problem: the message reaches the broker, yet consumer data is wrong

A Java service publishes a payment event:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "eventId": "evt-20261117-00042",
  "orderId": "9007199254740993",
  "occurredAt": "2026-11-17T07:30:00Z",
  "currency": "USD",
  "totalAmount": "129.90",
  "quantity": 2,
  "customerNote": "Giao tới quán Cà phê ☕",
  "promotionCode": null
}
```

The broker can store and deliver the message intact, yet the receiving system can still get it wrong:

- JavaScript converts `orderId` to `Number` and rounds `9007199254740993` to `9007199254740992`.
- Another service parses `totalAmount` as a floating-point number and computes money using `double`.
- A consumer decodes UTF-8 strings using a different charset, turning `Cà phê ☕` into garbled characters.
- Service A treats `promotionCode: null` as "no promo code applied," while Service B treats a missing field as a schema error and substitutes a default code.
- Service C deserializes the timestamp into local time while dropping the `Z` offset, shifting the instant.
- The producer emits JSON as a `TextMessage`, whereas a consumer written for `BytesMessage` over another protocol receives the wrong body type.

These issues live in the **payload contract, encoding, and type mapping**; scaling brokers or adding consumers will not fix the root cause.

The practical goal must be a **semantic round-trip**:

```text
Domain object (Java)
  -> JSON model + schema
  -> Unicode text
  -> UTF-8 bytes (if using a binary payload)
  -> JMS Message / broker transport
  -> UTF-8 decode
  -> JSON parser + type validation
  -> Domain object (JavaScript/Python/Java)
```

**Byte preservation** and **semantic preservation** are two distinct criteria. JSON can be reformatted, have fields reordered, or escape Unicode differently while remaining structurally equivalent; changing `"129.90"` to `129.9`, however, can violate the precision rules of a monetary contract.

## 2. Agree on the contract before picking a JSON library

Never define a contract as simply "the body is JSON" and leave services to guess data types. Specify at least these attributes:

| Field | JSON type | Example | Receiver rules |
| --- | --- | --- | --- |
| `eventType` | string | `"OrderPlaced"` | Enum from a supported value set |
| `schemaVersion` | integer within safe range | `1` | Determines schema/handler; never guessed |
| `eventId` | string | `"evt-..."` | Stable identifier for deduplication |
| `orderId` | string | `"9007199254740993"` | **Identifier**, never used in numeric arithmetic |
| `occurredAt` | string | `"2026-11-17T07:30:00Z"` | ISO 8601/RFC 3339 with offset, normalized to UTC when needed |
| `currency` | string | `"USD"` | Currency code per agreed standard |
| `totalAmount` | string | `"129.90"` | Exact decimal matching format and scale |
| `quantity` | integer | `2` | Integer within business bounds |
| `customerNote` | string | `"Cà phê ☕"` | Unicode, length-bounded, no silent character mutation |
| `promotionCode` | string or null | `null` | Explicit null meaning; distinct from missing field |

The example chooses **strings for large IDs and currency amounts** to avoid accidental coercion in JavaScript/JSON tooling. That is an **application contract decision**, not a limitation imposed by JSON syntax.

### 2.1. Field design rules

1. Keep field names and styles stable; e.g., stick to `camelCase` rather than mixing `order_id` and `orderId`.
2. Every field must document **units, valid range, nullability, and length limits**.
3. For money, choose **decimal string + currency** or **integer minor units + explicit scale**. Never send `double` and expect every runtime to reconstruct exact decimal values.
4. For timestamps, choose **one timestamp standard with offset** and define seconds/milliseconds/nanoseconds precision; never send ambiguous strings like `17/11/26 14:30`.
5. For IDs, even if digits-only, keep type `string` when the purpose is **identity comparison**.
6. Specify which fields are required, which are optional, what `null` means, and default values.
7. Services must inspect `schemaVersion` and reject or route unsupported versions cleanly.

### 2.2. JSON has only a small set of primitive types

Per RFC 8259, JSON types are **object, array, string, number, boolean, null**. JSON has no native types for:

- Java `BigDecimal`, `BigInteger`, or `UUID`.
- Java `Instant`/`LocalDateTime` or JavaScript Date objects.
- Binary byte arrays.
- Versioned enums with domain semantics.
- Monetary amounts with currency and rounding rules.
- 64-bit integers guaranteed portable across every language.

You therefore need a **type-mapping convention** followed by all consumers. For example, `occurredAt` is an RFC 3339 formatted string; it does **not automatically** become a date/time object after `JSON.parse`.

## 3. Number conversion: the subtlest bug between Java and JavaScript

### 3.1. JSON numbers lack a universal "long" type

JSON has a single `number` syntax, yet parsers map it differently:

| Receiver | Common parsing behavior | Risk |
| --- | --- | --- |
| Java + Jackson | `int`, `long`, `BigInteger`, `BigDecimal`, or `double` depending on target/configuration | Overflow, scale/precision loss if coerced to `double` |
| JavaScript | `Number` (IEEE-754 binary64) | Cannot represent all large integers accurately; decimal rounding errors |
| Python | Arbitrary-precision `int`; binary64 `float` by default for fractions | Integers are usually safe; decimals can round if parsed as `float` |
| Go / generic libraries | Often defaults to `float64` when decoding into `interface{}` | Precision loss on large integers; requires typed decoders |

In JavaScript, integers are guaranteed exact only within:

\[
-(2^{53}-1) \le n \le 2^{53}-1
\]

that is, from `-9007199254740991` to `9007199254740991`.

Example:

```javascript
const wrong = JSON.parse('{"orderId":9007199254740993}');
console.log(wrong.orderId);
// May print 9007199254740992 because Number loses precision.

const correct = JSON.parse('{"orderId":"9007199254740993"}');
const id = BigInt(correct.orderId);
console.log(id.toString()); // "9007199254740993"
```

**Note:** `JSON.stringify` does not serialize JavaScript `BigInt` directly; when the contract specifies a string, output `bigIntValue.toString()`.

### 3.2. Currency: `0.1 + 0.2` is not exact `0.3` in binary64

```javascript
console.log(0.1 + 0.2 === 0.3); // false
```

For monetary amounts, choose one of two contracts:

**A. Decimal string with explicit scale**

```json
{"currency":"USD","totalAmount":"129.90"}
```

- Java: `new BigDecimal("129.90")`.
- Python: `Decimal("129.90")`.
- JavaScript: an exact decimal library, or validated parsing into `BigInt` of minor units when scale is fixed.
- Never use `new BigDecimal(0.1)` in Java because the argument is already an inexact binary float; use the **string** constructor or `BigDecimal.valueOf(...)` depending on source.

**B. Integer minor units with explicit bounds**

```json
{"currency":"USD","totalMinorUnits":"12990","minorUnitScale":2}
```

For example, `12990` cents corresponds to `129.90` USD. To remain accurate across all runtimes, use strings for minor units when values can exceed JavaScript's safe integer range. **Never assume every currency has 2 decimal places**; scale must be defined by the contract or currency policy.

### 3.3. Never rely on parser "auto-coercion"

Distinguish:

```json
{"quantity": 2}
```

from:

```json
{"quantity": "2"}
```

These values have **different types**, even though some libraries permit coercion. If the contract requires an integer, **reject** `"2"` rather than silently turning it into `2`. Conversely, if `orderId` is a string identifier, never coerce it to a number just because it contains only digits.

The receiver should validate **type first and then range**—for instance, integer, `1 ≤ quantity ≤ 10000`, rejecting fractions like `2.5` or booleans.

## 4. Unicode and UTF-8: standardizing the byte boundary

### 4.1. Separate logical strings from wire bytes

JSON text consists of Unicode characters. When transported as **bytes**, the system must pick an encoding; for open cross-system JSON exchange, **UTF-8** is mandatory per RFC 8259.

The string:

```text
Cà phê ☕
```

encodes into UTF-8 bytes per Unicode rules: ASCII characters take one byte, many Vietnamese characters take multiple bytes, and emoji take three or four bytes depending on code point. For example, `é` (U+00E9) is hex bytes `C3 A9` in UTF-8.

**Never** assume "one character = one byte" or "Java `String.length()` = visible character count." Java `String` stores UTF-16 code units; non-BMP emoji occupy two code units, and a visible grapheme may combine multiple code points.

### 4.2. Explicitly choose encode/decode boundaries

In Java:

```java
import java.nio.charset.StandardCharsets;

String json = "{\"note\":\"Cà phê ☕\"}";
byte[] utf8 = json.getBytes(StandardCharsets.UTF_8);

// When reading payload bytes from external sources:
String restored = new String(utf8, StandardCharsets.UTF_8);
```

This demonstrates round-tripping **valid** data. To catch invalid UTF-8 bytes instead of silently substituting `U+FFFD`, use a strict decoder:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] raw)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(raw))
            .toString();
}
```

In JavaScript receiving raw `Uint8Array`:

```javascript
const decoder = new TextDecoder("utf-8", { fatal: true });
const jsonText = decoder.decode(rawBytes);
const event = JSON.parse(jsonText);
```

If a library already returns a **properly decoded Unicode string**, do not re-encode/re-decode it arbitrarily. Above all, never rely on the host's default charset, since the same byte stream can be interpreted differently across hosts.

### 4.3. BOM, escaping, and Unicode normalization

- JSON exchanged between systems **should not emit a BOM** (Byte Order Mark). RFC 8259 states generators must not add a BOM; parsers may ignore one for compatibility. For strict contracts, reject a leading UTF-8 BOM `EF BB BF` before parsing.
- `"Cà phê"` and `"C\u00e0 ph\u00ea"` are equivalent string values after JSON parsing; escaping is a **JSON representation**, not a different encoding.
- Unicode allows visually identical strings to have different byte sequences via *combining marks*. When strings serve as identity keys or signature inputs, specify whether **NFC** normalization applies before generating IDs/hashes; never silently normalize user text unless the contract permits it.
- Never parse JSON manually by splitting commas or quotes: JSON strings allow escaping and Unicode. Always use a compliant JSON parser.
- For true binary payloads (PDFs/images), never embed raw bytes in a JSON string; use **Base64** with a documented encoding or switch to a binary message with the appropriate content type.

### 4.4. Compression is separate from charset

When payloads are large and gzip is applied:

```text
JSON object -> UTF-8 bytes -> gzip bytes -> broker -> gunzip -> UTF-8 decode -> JSON parse
```

Metadata must distinguish **content type `application/json`** from **content encoding `gzip`**. Consumers must never run `new String(gzipBytes, UTF_8)`, because gzip bytes are not UTF-8 JSON.

In JMS, application properties like `payloadContentType`, `payloadCharset`, and `payloadEncoding` are **custom design conventions**, not standard JMS headers automatically mapped by every bridge/protocol to AMQP/STOMP/MQTT headers. Always test the real end-to-end path.

## 5. `TextMessage` vs. `BytesMessage`: picking a transport contract

The same JSON can be packaged in two primary ways:

| Criterion | JMS `TextMessage` | JMS `BytesMessage` |
| --- | --- | --- |
| Body received by app | Unicode `String` via `getText()` | `byte[]` read via `readBytes(...)` |
| App directly controls encoding? | Not directly; provider encodes string to wire format | **Yes**: explicitly controls `UTF-8`, gzip, framing |
| Best suited for | Both ends using JMS text semantics with compatible broker/clients | Explicit UTF-8 byte contracts or multi-protocol consumers |
| Risks | Cross-protocol mapping may expose an unexpected body type | Wrong charset, partial byte reads, or forgetting decompression |
| Key integration test | Test mapping `TextMessage` to AMQP/STOMP body | Test raw bytes and metadata across protocol bridges |

### 5.1. `TextMessage`: convenient, but does not dictate wire bytes

```java
TextMessage message =
        session.createTextMessage("{\"eventType\":\"OrderPlaced\"}");
message.setStringProperty("payloadContentType", "application/json");
producer.send(message);
```

A compatible JMS consumer reads:

```java
Message incoming = consumer.receive(5_000);
if (!(incoming instanceof TextMessage)) {
    throw new IllegalStateException("Expected TextMessage");
}
String json = ((TextMessage) incoming).getText();
```

Here the application reads a **Java `String`**, with no need for `new String(bytes, "UTF-8")`. The provider handles encoding underneath. Do not assume every AMQP client reading the same message will see a UTF-8 AMQP `data` section or identical metadata without translation.

### 5.2. `BytesMessage`: explicit byte contract

```java
String json = "{\"eventType\":\"OrderPlaced\"}";
byte[] raw = json.getBytes(StandardCharsets.UTF_8);

BytesMessage message = session.createBytesMessage();
message.writeBytes(raw);
message.setStringProperty("payloadContentType", "application/json");
message.setStringProperty("payloadCharset", "UTF-8");
producer.send(message);
```

When reading, ensure you read **all bytes** from `BytesMessage` and validate payload size before allocating memory. A single `readBytes(...)` call may not read the entire body; never assume one read suffices.

**Never support both body types ambiguously for one message.** Consumers should agree on one contract—either `TextMessage` holding JSON text or `BytesMessage` holding UTF-8 JSON bytes—rather than guessing unchecked casts.

### 5.3. Other message types are poor cross-language defaults

- `MapMessage` is a JMS convenience API with its own type mapping; it is not a universal JSON object.
- `ObjectMessage` serializes Java objects using provider/JVM rules, is difficult for JavaScript/Python to consume, and introduces deserialization risks on untrusted data. Never use it as a multi-language contract.
- `StreamMessage` also has its own JMS contract and is not inherently a JSON array.

When multiple runtimes participate, JSON text/UTF-8 bytes with an explicit schema are much easier to test than Java serialization.

## 6. Separating JSON body from JMS headers/properties

An event can be structured as:

```text
JMSMessageID          : assigned by broker/provider
JMSCorrelationID      : request/response correlation value (if used)
JMSDestination        : target queue/topic
application property  : eventType="OrderPlaced"
application property  : schemaVersion=1
application property  : payloadContentType="application/json"
Body                  : JSON containing eventId, schemaVersion, eventType, data...
```

### 6.1. Use metadata to route/observe, body for business truth

Producer example:

```java
BytesMessage message = session.createBytesMessage();
message.writeBytes(json.getBytes(StandardCharsets.UTF_8));
message.setStringProperty("eventType", "OrderPlaced");
message.setIntProperty("schemaVersion", 1);
message.setStringProperty("payloadContentType", "application/json");
message.setStringProperty("payloadCharset", "UTF-8");
message.setJMSCorrelationID("trace-17-abc");
producer.send(queue, message);
```

- `schemaVersion` in the body keeps the payload self-describing and meaningful when exported or replayed from files.
- `schemaVersion` in a property assists selectors, routing, or observability; if present in both, **they must match**.
- `JMSMessageID` is provider/broker metadata and should not replace business `eventId` across retries or migrations.
- `JMSCorrelationID` suits request/response or tracing by convention, not necessarily business identity.
- JMS properties support only primitive/string types, unlike JSON nested objects/arrays; do not cram the entire payload into headers.

**Protocol note:** Artemis can accept Core, AMQP 1.0, STOMP, or MQTT. How message types, content-type, and properties map **depends on the protocol adapter**. A custom application property named `payloadContentType` does not automatically become the standard AMQP 1.0 `content-type` field or STOMP `content-type` header. Across protocols, verify with message traces and real consumers.

### 6.2. Consumer contract

Consumers should validate in sequence:

1. Check expected **destination/message type**.
2. Check size and encoding/metadata per contract; decompress if applicable.
3. Decode UTF-8 (if body is bytes); reject malformed byte sequences.
4. Parse JSON and validate top-level object, required fields, types, and value ranges.
5. Cross-check `schemaVersion`/`eventType` between body and application properties when both exist.
6. Convert decimal/date/ID strings into internal types **with validation**.
7. Ack/commit only after business processing succeeds; route permanent errors via bounded retry/DLQ policies.

Never ack merely because `JSON.parse` did not throw: JSON can be syntactically valid yet violate the contract, such as `quantity: -3` or `totalAmount: 1.2` (wrong JSON type).

## 7. ActiveMQ Artemis lab: sending UTF-8 JSON bytes and verifying round-trip

This lab uses **JMS 2.0 / `javax.jms`**, the **Apache ActiveMQ Artemis** Java client, and **Jackson** for JSON. The goal is to verify basic schema, Unicode, decimal strings, and byte limits. Run an Artemis broker with a CORE listener at `tcp://localhost:61616` and permissions to create temporary queues and send/receive. Pass credentials via environment variables if authentication is enabled.

### 7.1. Illustrative Maven dependencies

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.artemis</groupId>
        <artifactId>artemis-jms-client</artifactId>
        <version>2.50.0</version>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.2</version>
    </dependency>
</dependencies>
```

This example uses **`org.apache.artemis:artemis-jms-client`** from Artemis 2.50.0; older releases use a different Maven groupId, and `jakarta.jms` applications require the corresponding Jakarta client/imports. Select security-vetted versions for non-lab use.

### 7.2. Complete Java code: validating the body before ack

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import javax.jms.BytesMessage;
import javax.jms.Connection;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.TemporaryQueue;

import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;

public final class JsonUtf8JmsProbe {
    private static final int MAX_BYTES = 1024 * 1024;

    // Reject duplicate keys within a JSON object.
    private static final ObjectMapper JSON = new ObjectMapper(
            JsonFactory.builder()
                .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
                .build());

    private static void require(boolean ok, String why) {
        if (!ok) throw new IllegalArgumentException(why);
    }

    private static byte[] readBody(BytesMessage message) throws Exception {
        long length = message.getBodyLength();
        require(length > 0 && length <= MAX_BYTES,
                "Payload exceeds limit or is empty: " + length);

        byte[] body = new byte[(int) length];
        int offset = 0;

        while (offset < body.length) {
            byte[] chunk = new byte[Math.min(8192, body.length - offset)];
            int read = message.readBytes(chunk);
            require(read > 0, "EOF before reading full body");
            System.arraycopy(chunk, 0, body, offset, read);
            offset += read;
        }
        return body;
    }

    private static JsonNode parseStrictUtf8(byte[] body) throws Exception {
        // JSON text interchange should not include a UTF-8 BOM.
        require(!(body.length >= 3
                && (body[0] & 0xff) == 0xef
                && (body[1] & 0xff) == 0xbb
                && (body[2] & 0xff) == 0xbf),
                "UTF-8 BOM not accepted");

        String text = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(body)).toString();

        JsonNode root = JSON.readTree(text);
        require(root != null && root.isObject(), "Root must be a JSON object");
        return root;
    }

    private static String requiredText(JsonNode root, String key) {
        JsonNode node = root.get(key);
        require(node != null && node.isTextual() && !node.asText().isBlank(),
                "Invalid string field: " + key);
        return node.textValue();
    }

    private static void validate(JsonNode root) {
        JsonNode version = root.get("schemaVersion");
        require(version != null && version.isInt()
                && version.intValue() == 1,
                "Only schemaVersion=1 is supported");

        require("OrderPlaced".equals(requiredText(root, "eventType")),
                "Invalid eventType");
        requiredText(root, "eventId");
        requiredText(root, "orderId");
        require("USD".equals(requiredText(root, "currency")),
                "Invalid currency in lab");

        JsonNode quantity = root.get("quantity");
        require(quantity != null && quantity.isIntegralNumber()
                && quantity.canConvertToInt()
                && quantity.intValue() >= 1
                && quantity.intValue() <= 10000,
                "Invalid quantity");

        String amountText = requiredText(root, "totalAmount");
        require(amountText.matches("(0|[1-9][0-9]*)\\.[0-9]{2}"),
                "totalAmount requires exactly 2 decimal places");
        BigDecimal amount = new BigDecimal(amountText);
        require(amount.signum() >= 0, "Negative amount");

        Instant.parse(requiredText(root, "occurredAt"));

        JsonNode note = root.get("customerNote");
        require(note == null || note.isTextual(),
                "customerNote must be a string or omitted");
    }

    public static void main(String[] args) throws Exception {
        String url = args.length == 0
                ? "tcp://localhost:61616" : args[0];

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        String user = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");
        Connection connection = user == null
                ? factory.createConnection()
                : factory.createConnection(user, password);

        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            TemporaryQueue queue = session.createTemporaryQueue();

            ObjectNode order = JSON.createObjectNode();
            order.put("eventType", "OrderPlaced");
            order.put("schemaVersion", 1);
            order.put("eventId", "evt-" + UUID.randomUUID());
            order.put("orderId", "9007199254740993");
            order.put("occurredAt", "2026-11-17T07:30:00Z");
            order.put("currency", "USD");
            order.put("totalAmount", "129.90");
            order.put("quantity", 2);
            order.put("customerNote", "Giao tới quán Cà phê ☕");

            String jsonText = JSON.writeValueAsString(order);
            byte[] utf8 = jsonText.getBytes(StandardCharsets.UTF_8);

            BytesMessage outbound = session.createBytesMessage();
            outbound.writeBytes(utf8);
            outbound.setStringProperty(
                    "payloadContentType", "application/json");
            outbound.setStringProperty("payloadCharset", "UTF-8");
            outbound.setStringProperty("eventType", "OrderPlaced");
            outbound.setIntProperty("schemaVersion", 1);

            MessageProducer producer = session.createProducer(queue);
            MessageConsumer consumer = session.createConsumer(queue);
            connection.start();

            producer.send(outbound);
            Message incoming = consumer.receive(5_000);
            require(incoming instanceof BytesMessage,
                    "Did not receive BytesMessage");

            require("application/json".equals(incoming.getStringProperty(
                    "payloadContentType")), "Wrong content type");
            require("UTF-8".equals(incoming.getStringProperty(
                    "payloadCharset")), "Wrong charset");

            JsonNode decoded = parseStrictUtf8(
                    readBody((BytesMessage) incoming));
            validate(decoded);

            require(incoming.getIntProperty("schemaVersion")
                    == decoded.get("schemaVersion").intValue(),
                    "Header/schemaVersion mismatch");
            require("9007199254740993".equals(
                    decoded.get("orderId").textValue()),
                    "orderId lost precision");

            System.out.println("PASS JSON UTF-8 round-trip");
            System.out.println(decoded.toPrettyString());
        } finally {
            connection.close();
        }
    }
}
```

**Expected result:** logs `PASS JSON UTF-8 round-trip`, preserving `"9007199254740993"`, `"129.90"`, and the Vietnamese string with emoji. `TemporaryQueue` isolates the lab from business data and is deleted when the connection closes.

**Example limitations:** `AUTO_ACKNOWLEDGE` is used here to demonstrate the send/receive loop; the message can already be JMS-acked as `receive()` returns, **before** `validate` runs. In a production consumer, use transacted sessions or client acknowledgment and commit/ack **after** parsing, validation, and business processing succeed. You also need error handling and DLQ routing for payloads that retries cannot fix.

On brokers with security enabled, `ARTEMIS_USER` and `ARTEMIS_PASSWORD` must be provided in the test environment or via your system's credential mechanism. If temporary destinations are disallowed, configure a dedicated lab queue on the broker and use its explicit name.

### 7.3. Fixed queue configuration for testing Java → JavaScript via AMQP

If two processes must share **the same physical queue**, an Artemis `broker.xml` fragment:

```xml
<!-- Fragment inside <addresses> of Artemis broker.xml -->
<address name="lab.json.orders">
    <anycast>
        <queue name="lab.json.orders" durable="true"/>
    </anycast>
</address>
```

Lab protocol acceptors example:

```xml
<!-- Fragment inside <acceptors>; two illustrative ports -->
<acceptor name="core">
    tcp://127.0.0.1:61616?protocols=CORE
</acceptor>
<acceptor name="amqp">
    tcp://127.0.0.1:5672?protocols=AMQP
</acceptor>
```

Java uses the Artemis JMS client (Core wire protocol) to send a `BytesMessage` to this queue; another service uses an AMQP 1.0 client to receive. Across protocol boundaries, verify the mapping of **JMS message body/type, application properties, and content-type** on your Artemis version. Sharing an address/queue name does not guarantee the AMQP library exposes the payload directly as a `Uint8Array`; the adapter must extract the **binary body** per the agreed contract.

Never run test code against production queues: test consumers can steal messages from real workers.

## 8. JavaScript receiver: validate before type conversion

Assume an AMQP client adapter has already extracted the **raw JSON bytes** from `lab.json.orders` (exact body extraction depends on the SDK). The Node.js contract handler can be written standalone:

```javascript
function decodeOrderPlaced(rawBytes) {
  const text = new TextDecoder("utf-8", { fatal: true })
    .decode(rawBytes);
  const event = JSON.parse(text);

  if (event === null || Array.isArray(event) ||
      typeof event !== "object") {
    throw new Error("JSON root must be an object");
  }

  if (event.schemaVersion !== 1 ||
      event.eventType !== "OrderPlaced") {
    throw new Error("Unsupported schema/eventType");
  }

  if (typeof event.orderId !== "string" ||
      !/^[0-9]+$/.test(event.orderId)) {
    throw new Error("orderId must be a digit string");
  }

  if (!Number.isSafeInteger(event.quantity) ||
      event.quantity < 1 || event.quantity > 10000) {
    throw new Error("Invalid quantity");
  }

  if (typeof event.totalAmount !== "string") {
    throw new Error("totalAmount must be a decimal string");
  }
  const m = /^(0|[1-9][0-9]*)\.([0-9]{2})$/
    .exec(event.totalAmount);
  if (!m) throw new Error("Invalid amount format");

  // Compute exact cents; never use Number for money.
  const amountInCents = BigInt(m[1]) * 100n + BigInt(m[2]);

  if (typeof event.occurredAt !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T/.test(event.occurredAt)) {
    throw new Error("occurredAt requires an explicitly formatted timestamp");
  }
  // Use a real RFC 3339 parser/validator before writing to DB.

  return {
    eventId: event.eventId,
    orderId: event.orderId,
    amountInCents,
    occurredAt: event.occurredAt
  };
}

// Standalone demo independent of AMQP SDK:
const payload = new TextEncoder().encode(
  '{"eventType":"OrderPlaced","schemaVersion":1,' +
  '"orderId":"9007199254740993","totalAmount":"129.90",' +
  '"quantity":2,"occurredAt":"2026-11-17T07:30:00Z"}'
);
const parsed = decodeOrderPlaced(payload);
console.log(parsed.orderId);                // 9007199254740993
console.log(parsed.amountInCents.toString()); // 12990
```

This Node.js snippet **does not connect to Artemis itself**; it is the **payload adapter** plugged behind your chosen AMQP library's message callback. This keeps type-mapping tests unclouded by connection/settlement issues. When integrating, **ack/accept** delivery only after validation and business processing succeed; classify permanent schema errors separately to prevent infinite redelivery.

**Note:** The regex in the example checks only part of the timestamp format; real timestamp validation must verify valid calendar dates, offsets, and ranges. `Date.parse` varies across formats; adhere to RFC 3339 and use a chosen date library to avoid timezone misinterpretation.

## 9. Schemas: catching errors early and upgrading safely

### 9.1. JSON Schema validating types and minimum contract

Example schema in JSON Schema Draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.org/schemas/order-placed/v1",
  "type": "object",
  "required": [
    "eventType",
    "schemaVersion",
    "eventId",
    "orderId",
    "occurredAt",
    "currency",
    "totalAmount",
    "quantity"
  ],
  "properties": {
    "eventType": { "const": "OrderPlaced" },
    "schemaVersion": { "const": 1 },
    "eventId": { "type": "string", "minLength": 1 },
    "orderId": { "type": "string", "pattern": "^[0-9]+$" },
    "occurredAt": { "type": "string", "format": "date-time" },
    "currency": { "enum": ["USD"] },
    "totalAmount": {
      "type": "string",
      "pattern": "^(0|[1-9][0-9]*)\\.[0-9]{2}$"
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 10000
    },
    "customerNote": { "type": "string", "maxLength": 2000 },
    "promotionCode": { "type": ["string", "null"] }
  },
  "additionalProperties": true
}
```

- `required` distinguishes a **missing field** from `null`. Since `promotionCode` is not required, omitting the field is valid under this schema; the application must define how to interpret each state.
- `additionalProperties: true` allows new fields to be ignored by older consumers. If a strict contract must reject any unknown field, switch it to `false`, though schema evolution becomes harder.
- `format: "date-time"` in Draft 2020-12 can act merely as an **annotation**; the validator must enable format assertion if invalid timestamps should fail validation.
- This schema illustrates USD; production systems must manage supported currency lists and scale rules per business logic rather than hardcoding a single currency.

JSON Schema verifies data shape; business validation (does the order ID exist, is the total accurate, does the tenant have permission) is a separate layer.

### 9.2. Schema evolution rules

| Change | Compatible with old consumers? | Rollout approach |
| --- | --- | --- |
| Adding an **optional** field with sensible default | Usually yes, if consumer ignores unknown fields | Verify consumers accept extra fields |
| Changing `totalAmount` from string to number | **Breaking** | Increment `schemaVersion`, write adapter |
| Changing `orderId` from string to number | **Breaking and loses precision** | Do not change silently; keep as string |
| Changing meaning of `promotionCode: null` | Can be breaking even with unchanged type | Document new contract and version |
| Changing `occurredAt` from UTC string to epoch milliseconds number | Breaking | Use new version and migrate carefully |
| Adding new value to `eventType`/enum | Can break consumers with exhaustive switches | Define unknown-enum policy |
| Renaming `customerNote` | Breaking if field was expected | Support transition period or explicit version |

Safe rollout steps for asynchronous messages:

1. Identify which versions active consumers currently read.
2. Deploy consumers supporting the new version **before** producers emit the new payload, if two-way compatibility is needed.
3. Optionally **dual-read** v1/v2 with dedicated validators rather than silently parsing into one DTO and defaulting unknown fields.
4. Emit `schemaVersion=2` on breaking changes, with metrics tracking unsupported versions.
5. Test **existing queued/DLQ messages** on the old version before removing v1 handling branches.

When replaying messages from a DLQ, **never apply a new decoder blindly** if payloads are still on an older version; handlers must select the matching schema.

## 10. Null, missing, enums, and collection types

### 10.1. Three distinct states of an attribute

```json
{}
```

```json
{"promotionCode": null}
```

```json
{"promotionCode": ""}
```

These three payloads can carry different meanings:

- **Missing:** producer is unaware of the field, or an older client omitted it.
- **Null:** producer explicitly states "no value."
- **Empty string:** present, but blank (potentially invalid).

In Java, plain DTO mapping cannot distinguish missing from explicit null if using a simple `String` field defaulting to `null`. When the contract distinguishes them, use `JsonNode.has(...)` and `JsonNode.get(...).isNull()`, or presence-aware wrapper types.

### 10.2. Booleans, enums, and arrays must preserve types

```json
{
  "isGift": false,
  "fulfillment": "DELIVERY",
  "items": [
    {"sku":"SKU-1","quantity":2},
    {"sku":"SKU-2","quantity":1}
  ]
}
```

- `false` differs from `"false"` and from `0`.
- `"DELIVERY"` must be checked against supported enum values; never silently map unknown values to a dangerous default.
- `items` must be an **array**; every element must be a valid object, rejecting `null` inside the array if forbidden by schema.
- For dynamic maps/objects, cap entry count, nesting depth, and size to guard against oversized payloads.

### 10.3. Unicode in properties and keys

JSON keys may contain Unicode, yet public cross-runtime contracts should use stable ASCII keys (`eventId`, `customerNote`), while **string values** support Vietnamese and multilingual text. When keys map to DTO fields or queries, avoid accidental spelling or normalization mismatches.

## 11. Testing data across applications: don't just test "message received"

### 11.1. Minimum test matrix

| Test case | Payload / condition | Expectation |
| --- | --- | --- |
| Vietnamese Unicode and emoji | `"Cà phê ☕"` | Decodes with exact code points and renders properly |
| Integer beyond JavaScript safe range | `orderId="9007199254740993"` | Remains a string, not rounded |
| Decimal with trailing zero | `"129.90"` | Parses to exact value and scale per contract |
| Wrong number type | `totalAmount: 129.90` | **Reject** if schema requires string |
| Wrong integer type | `quantity: "2"` or `2.5` | **Reject**, no silent coercion |
| Null/missing field | `promotionCode: null`, key absent | Distinguished per contract rules |
| Timestamp with offset | `"2026-11-17T14:30:00+07:00"` | Resolves to same instant as `"2026-11-17T07:30:00Z"` |
| Timestamp without timezone | `"2026-11-17T14:30:00"` | Reject if contract requires offset |
| Invalid UTF-8 | Body has invalid byte sequence | Strict decoder reports error |
| UTF-8 BOM | Body starts with `EF BB BF` | Follows chosen policy; lab rejects |
| Duplicate JSON key | `{"quantity":1,"quantity":9}` | Reject; never let parser silently apply "last wins" |
| Wrong JSON root | `[]` or `"hello"` | Reject if contract requires object |
| Compression mismatch | Header says gzip, body is uncompressed | Detect rather than parsing raw bytes as text |
| Unsupported new schema | `schemaVersion=99` | Reject/route appropriately with metric |
| Body and header conflict | Property version=1, body version=2 | Reject for contract inconsistency |

### 11.2. Testing through the real broker and protocols

To prove interoperability, build isolated checks:

1. Java Artemis JMS producer → Java Artemis JMS consumer: verify baseline serializer/validator.
2. Java Artemis JMS producer (Core) → non-Java AMQP 1.0 consumer on the **same Artemis queue**: verify body type, content type, Unicode, and numeric contract.
3. Non-Java producer emitting the same payload → Java consumer: catch JSON serializer differences in representation and date/decimal mapping.
4. Stop the consumer, send a persistent message, reconnect, and parse: confirm encoding **survives broker persistence/retrieval unchanged**.
5. Inject invalid payloads into a test queue: confirm poison-message classification, bounded retries, and DLQ behavior per policy; never infinitely redeliver schema-invalid JSON.

Record **`eventId`, `schemaVersion`, `content-type`, byte size, lab payload checksum**, and validation outcomes. Never log full bodies containing PII or credentials. Use stable event IDs to reconcile published, processed, rejected, and DLQ counts.

### 11.3. Byte equality is not the only criterion

Two producers can emit:

```json
{"quantity":2,"eventType":"OrderPlaced"}
```

and:

```json
{"eventType":"OrderPlaced","quantity":2}
```

Both represent the same JSON object value despite different raw bytes and hashes. If signing or deduplicating by payload, define **canonical JSON** or sign normalized fields/business IDs rather than hashing arbitrary serializer output across languages.

To test **byte-for-byte** preservation when sending `BytesMessage` through the broker, compare raw bytes before/after; to test **semantics**, parse/validate JSON and compare contract values, especially decimal strings, datetimes, and large IDs.

## 12. Handling JSON errors in consumers without turning DLQ into an infinite retry loop

Error classification:

| Error category | Example | Typical action |
| --- | --- | --- |
| **Transient transport** | Broker/DB connection drop | Retry with backoff, preserving ack/transaction semantics |
| **Permanent encoding** | Invalid UTF-8 / forbidden BOM | Record metric, isolate bad message, DLQ/quarantine |
| **Permanent JSON syntax** | Missing brace, duplicate key per policy | Do not retry infinitely; DLQ/quarantine |
| **Schema/type mismatch** | Amount sent as number instead of string | DLQ/quarantine; fix producer or adapter |
| **Unsupported version** | `schemaVersion=3` | Route to appropriate handler or quarantine and alert for upgrade |
| **Business validation** | `quantity=-1`, unsupported currency | Reject with explicit error code |
| **Transient downstream** | DB timeout, rate limit | Bounded retry with idempotency |

Processing pattern:

```text
receive message
  -> enforce size limit
  -> strict UTF-8 decode
  -> parse JSON
  -> validate schema & business types
      +-- invalid: log reason + eventId -> quarantine/DLQ per policy
      |
      +-- valid: process idempotently -> commit/ack
                                   |
                              transient failure -> rollback/bounded retry
```

**Anti-pattern:** Calling `rollback()` infinitely on every exception. A payload with `"quantity":"abc"` will never turn into a number after 100 retries, yet it wastes broker/consumer capacity and delays healthy messages.

When coordinating synchronously with JMS transactions, ensure moving to DLQ/quarantine and acking the original message obey appropriate transaction/reliability semantics; never "swallow" an error and ack without preserving the bad payload for investigation.

## 13. Security and resource limits when parsing JSON

Payloads arriving from a broker are not implicitly trustworthy: publish permissions may be misconfigured, a producer may have bugs, or data may cross multiple bridges. Essential safeguards:

- **Enforce byte-size limits before parsing** (e.g., 1 MiB in the lab). Production limits depend on SLAs, memory, and broker message-size caps.
- Limit **nesting depth**, array/map element counts, string lengths, and batch event counts. Parsers can allocate huge object graphs for small, deeply nested JSON.
- Reject duplicate keys if duplicates can alter security or business semantics.
- Disable arbitrary class-name deserialization from payloads unless strictly allowlisted and justified; prevent polymorphic type injection.
- Verify message type, schema version, and ID fields before invoking sensitive APIs.
- Keep secrets, access tokens, and unauthorized personal data out of messages and logs.
- Enforce send/receive permissions on Artemis addresses/queues; JSON Schema checks **data shape only**, never replacing authorization.

Valid JSON can still carry malicious payloads for downstream sinks (SQL queries, HTML, command arguments). JSON parsing never replaces escaping and parameterization at the sink.

## 14. Pre-handoff contract checklist

- [ ] Includes sample JSON payloads and field documentation: type, required/optional, nullability, bounds, units.
- [ ] Long IDs remain **strings**; never passed through JavaScript `Number`.
- [ ] Currency uses **decimal strings** or integer minor units with scale, never binary floating point.
- [ ] Timestamps carry offsets or UTC standard; parsed into real time types without stripping timezone.
- [ ] All JSON bytes use UTF-8 with explicit decisions on BOM, malformed UTF-8, and compression.
- [ ] Explicitly chose JMS `TextMessage` or `BytesMessage`; tested body type across AMQP/STOMP bridges.
- [ ] Defined `eventType`/`schemaVersion`/content-type metadata and rules keeping it aligned with the body.
- [ ] Receiver validates **types before coercion**, enforces payload limits, and verifies schema version.
- [ ] Has evolution strategy for v1/v2, unknown enums/fields, and replaying older messages.
- [ ] Tested Unicode, large integers, decimals, null/missing, malformed payloads, and invalid schemas.
- [ ] Has retry/DLQ classification, safe logging, and idempotency by `eventId`.
- [ ] Cross-language behavior proven using **real messages through the broker**, not serializer unit tests alone.

## 15. Self-check questions

1. Why can JSON `{"orderId":9007199254740993}` go wrong in JavaScript even though Java `long` stores that number accurately?
2. When a Java JMS producer sends a `TextMessage`, who is responsible for turning the Java `String` into wire bytes?
3. When sending JSON inside a `BytesMessage`, why must UTF-8 be explicitly declared and decoded?
4. How does `totalAmount: 129.90` differ from `totalAmount: "129.90"` in terms of schema and currency handling?
5. How does an omitted `promotionCode` differ from `promotionCode: null`?
6. What does the trailing `Z` in `occurredAt` signify? Why must you not drop the offset when parsing?
7. If the body says `schemaVersion=2` while the JMS property says `schemaVersion=1`, what should the consumer do?
8. Why should JSON with invalid types go to DLQ/quarantine rather than rolling back infinitely?
9. Must two JSON objects with different field orders but identical values produce identical bytes?
10. Does an MQTT or AMQP client receiving bytes from an Artemis broker automatically understand all JMS headers and application properties?

**Hints:** (1) JS `Number` is exact only up to `2^53−1`; (2) the JMS provider; (3) raw bytes carry no reliable implicit charset; (4) numbers risk precision/scale loss, strings preserve the decimal contract; (5) presence semantics; (6) UTC, preventing instant shifts; (7) reject/check inconsistency; (8) error cannot self-heal via retry; (9) no, compare parsed values or canonical form; (10) no, protocol mapping must be tested.

## 16. References

- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): JSON types, number/string syntax, UTF-8, and BOM.
- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): offset timestamps and cross-system time interchange.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): `type`, `required`, `properties`, `format`, and validation mechanics.
- [Oracle Java EE 7 — `TextMessage`](https://docs.oracle.com/javaee/7/api/javax/jms/TextMessage.html): JMS text payload.
- [Oracle Java EE 7 — `BytesMessage`](https://docs.oracle.com/javaee/7/api/javax/jms/BytesMessage.html): byte messages, `getBodyLength()`, `readBytes()`, and `writeBytes()`.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): address/queue/routing mapping.
- [Apache ActiveMQ Artemis — Protocols & Interoperability](https://artemis.apache.org/components/artemis/documentation/latest/protocols-interoperability.html): exchanging messages across protocols/clients.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind): JSON tree/model binding and strict parsing options.

> **Key takeaway:** The broker transports messages, while the **payload contract** protects data meaning. A resilient integration clearly defines **JSON types → UTF-8 bytes → JMS message body → protocol adapter → consumer parser/DTO**, and verifies exact behavior for **large IDs, decimals, timestamps, Unicode, null/missing fields, and schema versions**.
