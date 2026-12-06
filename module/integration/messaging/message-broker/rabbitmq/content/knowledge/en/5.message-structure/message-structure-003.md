# `contentType`, `contentEncoding`, and Agreeing on Data Formats

In asynchronous messaging systems with RabbitMQ, a publisher may send a JSON string, plain text, a Protobuf message, or a binary file. At the AMQP 0-9-1 level, **the body of a message is still just a sequence of bytes**. RabbitMQ receives it, routes it through exchanges, bindings, and queues, and delivers those bytes to a consumer; the broker does not automatically know which Java object the application intends to interpret them as.

Consequently, a message can be routed accurately yet still be mishandled by the consumer: the publisher writes JSON in UTF-8 while the consumer reads with another encoding; the producer sends compressed data while the consumer reads it straight as a string; or two services interpret the same JSON field as different data types. The **`contentType`** and **`contentEncoding`** properties describe how to interpret the payload, but they only work when both sides **follow the same data contract**.

This lesson belongs to the **Message Structure** chapter of the RabbitMQ module. After this lesson, you will know how to declare and verify message metadata, design a consistent payload contract for Java/Spring AMQP, distinguish character encoding from data compression, and handle conversion failures without causing infinite retry loops.

## 1. What Information Layers Make Up an AMQP Message?

An AMQP 0-9-1 message can be viewed in three logical parts:

```mermaid
flowchart LR
    A["Publisher: business object"] --> B["Serialize to byte[]"]
    B --> C["Message: properties + headers + body bytes"]
    C --> D["Exchange + routing key"]
    D --> E["Binding to queue"]
    E --> F["Consumer: check metadata, decode, validate"]
    F --> G["Business processing and acknowledgement"]
```

| Component | Example | Purpose |
| --- | --- | --- |
| **Body** | UTF-8 byte sequence of `{"orderId":"O-1001"}` | Contains serialized business data |
| **Basic properties** | `contentType`, `contentEncoding`, `messageId`, `correlationId`, `deliveryMode`, `type` | Describes the message and certain protocol semantics |
| **Application headers** | `schema-version: 1`, `producer: order-service` | Application-defined metadata, usable for schema checks or business handling |
| **Publish routing info** | Exchange `orders.events`, routing key `orders.created` | Lets the broker select queues via bindings |

**Key distinction:** the exchange and routing key belong to the publish command; they are not JSON fields inside the body. Basic properties and application headers are also distinct: `contentType` is a standard basic property, whereas `schema-version` is an application-defined header. A headers exchange can use application headers to route via bindings, but the broker does not inspect `orderId` inside the body to pick a queue.

At the protocol layer, the body may travel across one or more content-body frames. The frame count does not alter how programmers receive the payload: RabbitMQ Java Client and Spring AMQP typically supply **`byte[]`** or an object converted from bytes by a message converter. Do not treat frame boundaries as business message boundaries.

## 2. `contentType`: What Format Is the Payload?

`contentType` is a **basic property** representing the MIME media type of the body. It tells the consumer what format the byte sequence should be interpreted as, such as JSON, plain text, or binary. Choose an explicit value and use it consistently on both sides.

| Example `contentType` | Intended Meaning | Consumer Action |
| --- | --- | --- |
| `application/json` | JSON document | Decode bytes per agreed encoding, parse JSON, and validate schema |
| `text/plain` | Plain text | Decode characters per agreed charset |
| `application/octet-stream` | Unspecified binary data | Read bytes directly per the application contract |
| `application/x-protobuf` | Example convention for Protocol Buffers payload | Decode using agreed schema/message type |
| `application/vnd.example.order-created+json` | Example custom media type for an event JSON | Consumer must understand the custom type and configure a matching converter |

Custom MIME types are **conventions between systems**, not values auto-generated or verified by RabbitMQ. In Spring AMQP, a converter may support only specific media types; if you use a custom type, verify that the converter in your **exact library version** recognizes and handles it. A valid-looking MIME string unsupported by the consumer will still fail decoding.

For example, the publisher sends:

```text
exchange        = orders.events
routingKey      = orders.created
contentType     = application/json
contentEncoding = UTF-8
body            = {"orderId":"O-1001","totalMinor":259900}
```

The consumer can check `contentType == application/json` before parsing the body. However, **RabbitMQ does not convert JSON strings into Java objects**, does not verify that the body is valid JSON, and does not turn a message into binary Protobuf just by changing `contentType`.

### `contentType` Does Not Determine Durability or Routing

A message with `contentType=application/json` does not thereby become persistent, receive publisher confirms, or go to a queue named `json`. Standard routing depends on exchange type, routing key, and bindings; durability depends on queue configuration, appropriate message properties, and confirmation mechanisms. Content properties address **data interpretation**.

## 3. `contentEncoding`: How Were the Bytes Encoded?

`contentEncoding` is also a **basic property**. In AMQP 0-9-1, it is a string describing how content is represented/encoded by convention between parties. In practice, there are **two easily confused usages**:

1. **Character encoding:** For text-based messages, Spring AMQP and many Java applications commonly use `contentEncoding=UTF-8` to state that the string was converted to bytes using UTF-8.
2. **Content encoding/compression:** Another system might use `contentEncoding=gzip` to signal that the body is GZIP-compressed data requiring decompression before parsing.

This metadata field does not perform compression, decompression, or charset conversion. **The publisher must produce the right bytes and the consumer must interpret them properly.** Moreover, because there is only one `contentEncoding` value, the contract must clarify whether it denotes a **charset or a compression algorithm**, and if compressed, how the post-decompression charset is determined. Avoid letting two teams use the same property with conflicting meanings without alignment.

### Example A — Uncompressed UTF-8 JSON

```text
contentType     = application/json
contentEncoding = UTF-8
body            = byte[] of {"message":"Đã tạo đơn hàng"} in UTF-8
```

In this contract, `UTF-8` specifies character encoding. After receiving the body, the consumer reads JSON as UTF-8. UTF-8 suits cross-system JSON exchange; when handling Vietnamese text, never rely on the OS/JVM default charset.

### Example B — GZIP-Compressed UTF-8 JSON

```text
contentType     = application/json
contentEncoding = gzip
body            = gzip(UTF-8 JSON byte[])
```

Contract B must clearly specify **GZIP decompression followed by UTF-8 reading**, e.g., through the message contract version or agreed metadata. A consumer that only inspects `contentType=application/json` and calls a JSON parser directly on the body will fail because the body holds compressed bytes. Do not set `contentEncoding=UTF-8` when the body is actually GZIP merely to preserve an old convention.

> **Compatibility note:** The `contentEncoding` value is transmitted by AMQP as a string; specific libraries/converters may interpret it differently. Spring AMQP's convention of `UTF-8` does not mean every client or other protocol treats this property as a charset. For multi-language or multi-protocol interoperability, document encoding and compression rules explicitly in the inter-service contract and test against your actual clients.

### Decoding Decision Table

| Received Metadata | Actual Body | What Should the Consumer Do? |
| --- | --- | --- |
| JSON + UTF-8 | UTF-8 JSON | Decode UTF-8, parse, and validate JSON |
| JSON + gzip (per contract) | GZIP of UTF-8 JSON | Enforce size limit, decompress, parse UTF-8 JSON |
| JSON + UTF-8 | GZIP data | Reject for mismatched metadata or report contract error; do not guess |
| `text/plain` + UTF-8 | UTF-8 text | Convert to string with UTF-8 and process as text |
| `application/octet-stream` | Binary payload | Use the binary decoder defined by the contract |
| Unsupported content type/encoding | Any | Handle as incompatible message with an explicit reject/DLQ policy |

## 4. Data Format Is a Contract, Not Just Metadata

Two services can both send `application/json` and `UTF-8` yet still be **schema-incompatible**. For example, the publisher sends `totalMinor` as an integer in the smallest currency unit, while the consumer interprets it as major currency units. This bug does not surface as a charset error, yet can cause severe business discrepancies.

A minimal contract for the `orders.created` event should agree on:

- **Event name and ownership:** who owns `orders.created`, when it is emitted, and the meaning of each message.
- **Body format:** uncompressed UTF-8 JSON; field naming conventions and concrete data types.
- **Schema version:** a version in the header or body, with rules for bumping versions and backward compatibility.
- **Identifiers:** an immutable `eventId` across retries so consumers detect duplicates; `orderId` as the business identifier.
- **Timestamps:** RFC 3339/ISO 8601 format with timezone, preferring UTC and defining precision clearly.
- **Numeric values:** money in minor units (`totalMinor`), `currency` using standard currency codes; avoid binary floating point for money.
- **Missing/null/unknown fields:** which fields are required, defaults, and whether consumers accept new fields.
- **Access control and sensitive data:** do not embed passwords, tokens, or unnecessary personal information in messages.
- **Size limits:** limits on message bytes, JSON nesting depth, and decompressed payload size.

Example event JSON:

```json
{
  "eventId": "e8b4f985-3f13-43a1-a73f-14cd938ecad8",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:10:00Z",
  "data": {
    "orderId": "O-1001",
    "totalMinor": 259900,
    "currency": "VND"
  }
}
```

In this example, the schema version is stored **in the body**. If the system also places `schema-version` in an application header, both must match; ideally there is **a single source of truth** for the version or a rule verifying they match. `eventType` describes business meaning, whereas AMQP `type` or the routing key is protocol/routing metadata; if all three are used, define their relationship explicitly.

## 5. Java Client Publisher: Serialize First, Attach Properties After

Example sending UTF-8 JSON via RabbitMQ Java Client; assume exchange `orders.events` and the target queue/binding are already configured properly. In real applications, use a JSON library such as Jackson to serialize objects; here a sample JSON string clarifies the bytes sent.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public class JsonPublisher {
    public static void main(String[] args) throws Exception {
        String json = "{\"eventId\":\"evt-1001\","
                + "\"schemaVersion\":1,\"data\":{\"orderId\":\"O-1001\"}}";
        byte[] body = json.getBytes(StandardCharsets.UTF_8);

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .deliveryMode(2) // persistent message; also depends on queue/persistence.
                .messageId(UUID.randomUUID().toString())
                .type("orders.created")
                .headers(Map.of("schema-version", 1))
                .build();

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost"); // Configure credentials/TLS per environment.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            channel.basicPublish("orders.events", "orders.created", true, props, body);
            channel.waitForConfirmsOrDie(5000);
        }
    }
}
```

**Keep in mind when applying this example:**

1. `contentType("application/json")` and `contentEncoding("UTF-8")` **do not produce JSON or UTF-8**; actual conversion occurs in `getBytes(StandardCharsets.UTF_8)` or the JSON serializer.
2. `deliveryMode(2)` requests durable message handling per broker/queue semantics, but does not replace a **durable queue**, appropriate replication, and publisher confirms.
3. The example sets `mandatory=true`, so real applications must **register and handle `basic.return`** to detect unroutable messages. A publisher confirm alone does not prove a destination queue received the message.
4. `messageId` should be a stable ID for the same event across possible retries. The code above generates an ID per execution; in real systems, source the event ID from business data or an outbox so it **remains constant across retries**.
5. If exchange `orders.events` does not exist, the broker may close the channel with `404 NOT_FOUND`; routing or permission errors are completely different from payload encoding errors.

## 6. Java Consumer: Never Guess Format from `byte[]`

Java offers several ways to convert `byte[]` into `String`. **Avoid `new String(bytes)`** because it depends on the environment's default charset. For JSON under a UTF-8 contract, check properties first and decode explicitly as UTF-8.

```java
import com.rabbitmq.client.AMQP;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class PayloadDecoder {
    public static String jsonUtf8(AMQP.BasicProperties props, byte[] body)
            throws CharacterCodingException {
        if (!"application/json".equalsIgnoreCase(props.getContentType())) {
            throw new IllegalArgumentException("Unsupported contentType");
        }
        if (!"UTF-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new IllegalArgumentException("Unsupported contentEncoding");
        }
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(body))
                .toString();
    }
}
```

This decoder uses `CodingErrorAction.REPORT` to **fail on invalid UTF-8 bytes**. Some default string conversions replace bad bytes with a replacement character (`�`), masking publisher defects. After decoding, the consumer must still parse JSON with a library, validate the schema, check duplicate IDs, and execute business logic.

This decoder is for an **uncompressed UTF-8 JSON contract**. If the payload uses GZIP, bounded decompression must run before decoding. If `contentEncoding` is absent, a default rule may be applied only if the contract **explicitly specifies it**; never silently try multiple charsets until output looks readable.

## 7. Spring AMQP: When Does a Converter Interpret Data?

Spring AMQP commonly uses `RabbitTemplate`, listener containers, and **`MessageConverter`**. An appropriate converter can serialize/deserialize payloads and populate or read message properties. Different converters handle byte arrays, `String`, Java objects, JSON type metadata, and charsets differently; exact behavior also depends on the Spring AMQP version and converter setup.

It is important to distinguish:

- **`convertAndSend(...)`:** converts a Java object into a message using the configured converter and publishes it. Resulting body and properties depend on the converter.
- **`send(...)`:** sends an `org.springframework.amqp.core.Message` that already has a body and properties; suitable when you want exact control over `contentType`, `contentEncoding`, and bytes.
- **`@RabbitListener` receiving `Message`:** your code receives raw body and properties to validate the contract directly.
- **`@RabbitListener` receiving a DTO:** the framework generally needs an appropriate converter to turn the body into the DTO; never assume `contentType=application/json` alone creates the right object type automatically.

### Spring AMQP Publisher with Explicit Format

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventSender {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventSender(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendJson(String validatedJson, String eventId) {
        Message message = MessageBuilder
                .withBody(validatedJson.getBytes(StandardCharsets.UTF_8))
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setMessageId(eventId)
                .setHeader("schema-version", 1)
                .build();

        rabbitTemplate.send("orders.events", "orders.created", message);
    }
}
```

This snippet builds a message with consistent body, type, encoding, and schema version. The caller is responsible for supplying serialized/validated JSON and a stable `eventId`. A successful `send()` call **does not mean the consumer has finished processing**; for high reliability, configure publisher confirms, mandatory returns, and appropriate outbox/retry mechanisms.

### Spring AMQP Consumer Validating the Contract

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.core.JsonProcessingException;
import java.io.IOException;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {
    private final ObjectMapper mapper;

    public OrderEventListener(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @RabbitListener(queues = "billing.orders")
    public void onMessage(Message message) throws IOException {
        MessageProperties props = message.getMessageProperties();
        if (!"application/json".equalsIgnoreCase(props.getContentType())
                || !"UTF-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new AmqpRejectAndDontRequeueException("Unsupported message format");
        }

        JsonNode event;
        try {
            event = mapper.readTree(message.getBody());
        } catch (JsonProcessingException ex) {
            throw new AmqpRejectAndDontRequeueException("Invalid JSON", ex);
        }
        if (event == null || !event.hasNonNull("eventId")
                || !event.hasNonNull("data")) {
            throw new AmqpRejectAndDontRequeueException("Invalid event schema");
        }

        // Next: validate schemaVersion, enforce data bounds,
        // check duplicate eventId, and commit business logic idempotently.
    }
}
```

This example uses the common default listener container acknowledgement mode **`AcknowledgeMode.AUTO`**: the container acks when the listener completes normally and can reject/nack when the listener throws according to configuration. `AmqpRejectAndDontRequeueException` signals an error that should be rejected without requeueing under appropriate error handling; the message only enters a **dead-letter queue** if the topology has a corresponding dead-letter exchange/binding. Otherwise, it may be discarded.

This pattern illustrates the format validation boundary, **not a complete production consumer**: real code must validate the schema deeper (data types, required fields), enforce payload size limits, and separate transient business errors from format errors. The example also does not show explicit charset checking before Jackson parses; Jackson reads JSON bytes via its own mechanism, while the mutual contract remains UTF-8 JSON. If invalid UTF-8 bytes must be strictly rejected, apply the decoder from the previous section before parsing.

## 8. Evolving Schemas Without Breaking Older Consumers

`contentType=application/json` does not fully describe a message's **structure and version**. Especially in multi-service architectures, publishers and consumers may be deployed at different times. Designing for schema evolution lets both sides keep operating during transitions.

| Data Change | Risk Level | Safer Deployment Approach |
| --- | --- | --- |
| Add an **optional** field with a clear default | Usually lower | Old consumer ignores unknown fields; new consumer handles missing field |
| Rename/remove a currently required field | High | Add new field, keep old field during transition, remove only after migration |
| Change type of `totalMinor` from integer to string | High | Create a new schema version and test both producer and consumer thoroughly |
| Change field meaning while keeping same name/type | Very high | Create a new field/event with an unambiguous contract; avoid silent changes |
| Switch from JSON to Protobuf | High | Align content type, schema, codec, and compatible deployment timing |
| Enable GZIP for an existing event | High if old consumers lack decompression | Enable only once all target consumers understand `contentEncoding` and decompress safely |

A common rollout strategy is to **upgrade consumers to support both old and new versions first**, then have the publisher emit the new format, and remove legacy support only after backlog drains and rollout completes. This is especially vital when queues hold **backlogs**, delayed retries, dead-letter replays, or multiple consumer groups on separate release cycles.

Schemas can be documented with JSON Schema, Protobuf, Avro, or dedicated contract docs. If using a Schema Registry, agree on how schema ID/version is embedded and what happens if the registry is unavailable. RabbitMQ **does not provide automatic JSON schema validation just from `contentType`**; validation belongs to the producer, consumer, or dedicated integration tooling.

## 9. Should Format Errors Be Retried?

Not every consumer error is transient. Typically, **syntactically invalid JSON, bad charsets, incompatible schemas, or unsupported codecs** will fail every single time the same bytes are read. Immediate infinite requeue only creates a hot queue loop, spikes CPU, occupies prefetch slots, and starves valid messages.

Classify errors clearly:

| Error | Usually Is | Handling Approach |
| --- | --- | --- |
| Body is not JSON despite declaring JSON | Permanent contract error | Reject without requeue; DLQ or quarantine with reason |
| Corrupted UTF-8 or unsupported encoding | Permanent contract error | Do not "guess" charset; record metadata and alert publisher |
| Unsupported schema version | Deployment incompatibility | Route to quarantine/wait for consumer upgrade per policy; avoid tight loops |
| Corrupted GZIP body | Permanent payload error | Reject/quarantine, limit logged data, inspect sender |
| Database temporarily down | Transient infrastructure error | Bounded retry with backoff and monitoring |
| Downstream API timeout | Possibly transient or indeterminate | Controlled retry with idempotency; avoid duplicate business actions |

In RabbitMQ, **dead-lettering** is commonly configured via queue policies/arguments plus a dead-letter exchange and binding. Verify the path to the error queue, retry counts, and observability of rejected messages. With **quorum queues**, delivery-limit mechanisms can help curb infinite poison-message loops depending on configuration/version; they do not replace distinguishing schema errors from business errors.

### Publisher Confirms and Consumer Acknowledgements Do Not Validate Schemas

A publisher confirm acknowledges publish status at the broker per protocol semantics—it **does not state that the JSON is valid** or that the consumer understands the version. A consumer acknowledgement informs the broker that the delivery was handled per ACK semantics—it **does not prove the payload was processed validly in business logic**. If a consumer acks before parsing, validating, and committing, malformed data may be treated as completed. For unacked messages when a connection drops, RabbitMQ may redeliver them; consumer design still requires **idempotency**.

## 10. Inspecting Encoding and Formats in Operations

A practical diagnostic workflow when "the consumer cannot read the message":

1. **Identify the target message:** exchange, routing key, queue, vhost, and publish timestamp. Do not confuse `404/return` routing failures with deserialization errors.
2. **Read properties and headers:** `contentType`, `contentEncoding`, `type`, `messageId`, `schema-version`; compare against the published contract.
3. **Inspect the body safely:** log **byte size, hash, eventId, and a redacted preview**; avoid printing full untrusted bodies or personal data.
4. **Decode in the right order:** if compressed, check and enforce decompressed size limits; if text, verify charset; then parse format.
5. **Validate schema:** verify version, required fields, types, string/number bounds, and business semantics.
6. **Classify errors:** permanent format errors → reject/DLQ; transient dependencies → bounded retry. Watch `ready`, `unacknowledged`, redeliveries, dead-letters, and listener errors.
7. **Verify with the publisher:** reproduce in staging with equivalent payload/metadata; also test old messages in backlog or DLQ before rollout.

CLI commands can help check queue health, though **you cannot deduce the right encoding from queue depth alone**:

```bash
# Is the broker / node healthy?
rabbitmq-diagnostics status

# Backlog, unacked deliveries, consumers in the default vhost.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Inspect topology (does not validate content schemas).
rabbitmqctl list_exchanges -p / name type
rabbitmqctl list_bindings -p / source_name destination_name routing_key
```

RabbitMQ Management UI/HTTP API (if enabled) can help inspect properties and payloads of sample messages for diagnostics, though fetching messages from a queue can affect state/ack/requeue if the wrong option is chosen. Practice on test queues or use safe inspection procedures that protect payloads and never treat the Management UI as a schema validator.

## 11. Common Mistakes When Services Disagree on Contracts

| Symptom | Possible Cause | Fix at the Right Layer |
| --- | --- | --- |
| Vietnamese text turns into garbled characters | Producer/consumer use different charsets or decode with default charset | Standardize on UTF-8, inspect bytes, specify explicit charset in all clients |
| `JsonParseException` on the very first byte | Body is actually binary/GZIP or invalid JSON | Check `contentType`, `contentEncoding`, safely dump bytes, use right decoder |
| JSON parses but throws `ClassCastException` | Field has different type or mismatched DTO/converter | Align schema, verify version and type mapping |
| Only old consumers fail after a publisher release | Publisher made a breaking schema change | Consumer-first rollout, support two versions, migrate events/queues |
| Messages continuously enter DLQ | Rejected due to format or validation failure | Inspect DLQ reason, test body/metadata, fix producer/consumer, replay safely |
| Large JSON causes consumer OOM | Oversized payload or high compression expansion ratio | Bound compressed/decompressed size, offload large payloads to storage, send reference |
| Duplicate messages after retry | Consumer committed before ACK was lost, or publisher retried after missing confirm | Use stable `eventId`, idempotent consumer, outbox/inbox |
| Changed `contentType` yet data remains old | Only changed property without re-serializing body | Fix actual serializer/codec and update contract |

## 12. Thought Exercises and Self-Check Questions

**Scenario A — Routed properly, deserialization failed:** Order Service publishes to `orders.events`, and queue `billing.orders` receives the message. Management shows `contentType=application/json`, yet the body begins with gzip bytes. What will you check/fix on the publisher and consumer? Should it be requeued indefinitely?

**Scenario B — Valid JSON, wrong money:** Two services both parse UTF-8 JSON, yet `total=259900` is interpreted as VND by one and a different minor unit by the other. Does `contentType` catch this mismatch? What should the data contract add?

**Scenario C — Rolling deployment:** The publisher starts sending `schemaVersion=2` with a new required field while old consumers are not yet upgraded. How do you design the rollout and backlog handling to avoid losing or misprocessing messages?

**Scenario D — Consumer using default converter:** A Java publisher creates Protobuf `byte[]` yet still sets `contentType=application/json`. Spring `@RabbitListener` expects a DTO and fails. Must you fix the body, metadata, or converter? Why won't merely changing the property to JSON solve it?

**Quick questions:**

1. Do `contentType` and `contentEncoding` reside in basic properties or in the body? Does the broker automatically validate JSON based on these two fields?
2. What is the difference between UTF-8 character encoding and GZIP compression? If both are needed, how would you write the contract?
3. Why can `new String(bytes)` fail when publisher and consumer run in different environments?
4. When should you use `RabbitTemplate.send(...)` instead of `convertAndSend(...)` to control metadata?
5. Why shouldn't schema-invalid JSON be retried immediately forever? How should DLQ and replay capability be prepared?
6. Does a successful publisher confirm guarantee `@RabbitListener` can parse the JSON and commit to the database?

## 13. Key Takeaways and Implementation Principles

**`contentType` states what kind of data the body holds; `contentEncoding` describes how the body is represented/decoded by convention; the body is the actual bytes produced by the publisher.** RabbitMQ moves messages across exchanges, queues, and consumers without converting or validating business meaning on your behalf. For Java/Spring AMQP services to interoperate reliably, lock down a contract specifying format, charset, compression, schema version, identifiers, and error rules; validate immediately at the consumer; handle malformed data with appropriate DLQs/quarantine; and combine publisher confirms, acknowledgements, bounded retries, and idempotency for asynchronous delivery guarantees.
