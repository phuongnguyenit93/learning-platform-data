# Byte-Array Body and the Application's Serialization and Deserialization Responsibilities

## Learning Objectives

After this lesson, you will be able to:

- Explain why **a message body in RabbitMQ is byte data** and why the broker does not automatically know whether a byte array is JSON, plain text, an image, or a Java object.
- Distinguish between **body**, **message properties**, **headers**, **exchange**, **routing key**, and **binding**.
- Implement a consistent **serialize → encode → publish → consume → decode → deserialize** pipeline between publisher and consumer.
- Choose an explicit charset, typically UTF-8; use `contentType`, `contentEncoding`, `schemaVersion`, and `messageId` to describe the message contract.
- Write Java Client and Spring AMQP examples that send and receive JSON as `byte[]`; recognize decoding, schema, and data safety issues.

## 1. RabbitMQ Transports Bytes, While the Application Decides Meaning

Suppose the Order Service wants to announce that an order has been created. In Java code, the event might be an object:

```java
record OrderCreated(
        String eventId,
        String orderId,
        int schemaVersion,
        long totalVnd
) {}
```

RabbitMQ does not directly accept the "meaning" of a Java object. The application must convert the object into a **sequence of bytes**, such as UTF-8 encoded JSON:

```json
{
  "eventId": "evt-101",
  "orderId": "ord-1001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

The publisher sends the byte sequence along with message properties. RabbitMQ relies on **topology and routing metadata** to route the message to a queue; the consumer receives `byte[]` and decodes it according to the **agreed data contract**.

```mermaid
flowchart LR
    A["OrderCreated (Java object)"] --> B["Serialize to JSON"]
    B --> C["Encode JSON to UTF-8 byte[]"]
    C --> D["AMQP publish + properties + routing key"]
    D --> E{"Exchange / bindings"}
    E --> F[("Queue")]
    F --> G["Consumer receives byte[]"]
    G --> H["Decode + parse JSON"]
    H --> I["OrderCreated / DTO"]
    I --> J["Business processing"]
```

**Key principle:** RabbitMQ does not automatically parse JSON to understand `orderId`, does not automatically turn `byte[]` into an application DTO, and does not automatically guarantee that two services are using the same schema version. That part belongs to the **publisher and consumer**, or the data conversion library configured by the application.

### 1.1. What Parts Make Up a Message?

For AMQP 0-9-1, you can think of an application message in terms of:

| Part | Example | Role |
|---|---|---|
| **Body** | Byte array encoding a JSON string | Actual content to transmit |
| **Properties** | `contentType=application/json`, `contentEncoding=utf-8`, `messageId=evt-101` | Metadata describing the payload and how to handle it |
| **Headers** | `schemaVersion=1`, `tenantId=lab` | Additional metadata per the application contract |
| **Exchange** | `orders.events` | Publish target on the broker; the exchange evaluates routing rules |
| **Routing key** | `order.created` | Routing string supplied when the publisher publishes |
| **Binding** | Exchange `orders.events` → queue `billing.orders` with key `order.created` | Rule connecting an exchange to a queue |

The exchange and routing key are parameters of the publish operation, **not fields automatically embedded into the JSON body**. Some attributes can be observed by the consumer via the envelope and properties upon receiving the message.

A **direct/topic exchange** typically evaluates the routing key and bindings; a **headers exchange** evaluates configured headers. These exchange types **are not JSON body content filters**. If the system wants to route by event type, express the event type via the routing key/headers and appropriate topology conventions, rather than expecting the broker to inspect `body.eventType`.

## 2. What Is `byte[]`? The Same Bytes Can Carry Many Meanings

`byte[]` is a sequence of bytes and carries no self-proving information stating whether it is UTF-8, UTF-16, JSON, a PNG image, Protobuf, or compressed data.

For example, the string `Xin chào` when encoded as UTF-8 has the following bytes in hex:

```text
Unicode string : Xin chào
UTF-8 (hex)    : 58 69 6E 20 63 68 C3 A0 6F
UTF-8 decoded  : Xin chào
```

The two bytes `C3 A0` together represent the character `à` in UTF-8. If the receiving side decodes using an incompatible charset, the content may appear with corrupted Vietnamese diacritics (*mojibake*).

In Java:

```java
import java.nio.charset.StandardCharsets;

String text = "Xin chào";
byte[] body = text.getBytes(StandardCharsets.UTF_8);  // Encode
String decoded = new String(body, StandardCharsets.UTF_8); // Decode

System.out.println(decoded); // Xin chào
```

**Always specify an explicit charset when sending and receiving text.** Avoid writing `text.getBytes()` or `new String(body)` and relying on the runtime/server's default charset. That is a common cause of corrupted Vietnamese text across different environments.

### 2.1. JSON Bytes Are Still Just Bytes

The body may be a JSON string:

```json
{"eventType":"order.created","orderId":"ord-1001"}
```

However, RabbitMQ has no reason to understand `eventType` or `orderId` inside those bytes. If a publisher sends an image, a PDF file, or a Protobuf record, RabbitMQ still handles it at the message level; the receiving application must know the format and how to read it.

| Payload to Send | Body Creation Step | How Consumer Interprets It |
|---|---|---|
| Plain text | String → UTF-8 bytes | Bytes → UTF-8 string |
| JSON | Object → JSON → UTF-8 bytes | Bytes → parse JSON → DTO |
| Protobuf | Message → protobuf binary | Protobuf parser with the right schema |
| Avro binary | Record → binary per schema/codec | Avro decoder with matching schema |
| Image or binary file | Read file bytes | Based on media type and appropriate format handler |
| Compressed data | Serialize → compress | Decompress → deserialize in reverse order |

No single encoding/decoding format fits every payload. When integrating across multiple languages, UTF-8 JSON is usually easy to observe and interoperate with; for workloads requiring size/performance optimization, Protobuf/Avro can be considered, at the cost of stricter schema and codec management.

### 2.2. Why Not Send Java Objects Directly?

A Java object in memory holds references, runtime types, and JVM-specific structures. RabbitMQ cannot keep an object intact in RAM and transfer it to another JVM. A library can **serialize** the object for you, but in reality it still produces bytes.

Avoid relying on **Java native serialization** (`ObjectOutputStream`/`ObjectInputStream`) as an inter-service exchange format, especially for data received from untrusted sources: it depends on class structure, is hard to interoperate with across languages, and carries security risks during deserialization. Prefer formats with an explicit contract, schema validation, and deserialization that only instantiates types explicitly permitted by the application.

## 3. Properties and Headers Tell the Consumer How to Read the Body

AMQP 0-9-1 provides metadata such as `content_type`, `content_encoding`, `message_id`, `type`, `correlation_id`, `timestamp`, and `headers`. In the RabbitMQ Java Client, these names are typically accessed via `AMQP.BasicProperties` using methods like `getContentType()` and `getMessageId()`.

| Property / Header | Suggested Value | Application-Layer Meaning |
|---|---|---|
| `contentType` | `application/json` | The body is expected to be JSON |
| `contentEncoding` | `utf-8` | Charset convention when the body is text |
| `messageId` | `evt-101` | Identifier for tracing/duplicate-processing control |
| `type` | `order.created` | Message or event type |
| `correlationId` | `req-907` | Links a message to a request/processing flow |
| `timestamp` | Publish timestamp | Time metadata; requires defining the clock source |
| `headers.schemaVersion` | `1` | Schema version used by the sender |
| `deliveryMode` | `2` | Requests persistent mode in AMQP 0-9-1 |

**Do not confuse metadata with automatic enforcement:** merely setting `contentType=application/json` does not make RabbitMQ verify that the body is valid JSON. Setting `contentEncoding=utf-8` does not make the Java Client automatically decode data when calling `getBody()`. These values are **hints/contracts** for the consumer or framework to select a codec and validate the message.

Some systems use `contentEncoding` to describe **compression** (such as gzip) instead of charset. Therefore, conventions must be agreed upon in the integration contract: for example, `contentType=application/json; charset=utf-8` for JSON content, paired with a separate header `compression=gzip` when the body is compressed. Publisher and consumer must agree on the exact way to describe the format; do not assume every case follows an implicit default.

### 3.1. When Should Data Go in the Body vs. Headers?

The **body** should contain business data the consumer needs to process, such as `orderId`, `totalVnd`, order status, and domain payload. **Properties/headers** should contain data supporting transport, decoding, or routing, such as format, version, correlation ID, tracing, and tenant.

Some values may appear in both the body and metadata, such as `eventId`. If you do this, there must be a clear reconciliation rule to avoid a situation where the header states one ID while the body states another. The broker does not automatically verify that they match.

Do not put secrets, access tokens, or sensitive information in headers just because "headers are metadata": headers also pass through the broker, clients, and monitoring systems; they must be protected, access-controlled, and kept out of arbitrary logs.

## 4. A Consistent Encoding/Decoding Pipeline

A typical contract for the `order.created` event:

```text
Exchange     : orders.events
Routing key  : order.created
Content-Type : application/json
Charset      : UTF-8
Event type   : order.created
Schema       : 1
Body         : JSON object
Required     : eventId, orderId, schemaVersion, totalVnd
```

The publisher performs:

1. Construct a DTO/event with valid data.
2. Serialize the DTO according to the **exact schema** into JSON.
3. Encode the JSON into UTF-8 bytes.
4. Attach metadata (`contentType`, version, `messageId`) and publish to the exchange with the routing key.
5. When publisher-side guarantees are required, wait for **publisher confirm**, handling publish failures or unroutable messages.

The consumer performs:

1. Receive the `byte[]` body and metadata.
2. Check `contentType`, charset, version, and size limits before parsing.
3. Decode/deserialize using the agreed codec.
4. Validate schema and business constraints; do not blindly trust every field sent by the publisher.
5. Execute business logic with duplicate protection based on `eventId`/`messageId`.
6. **Ack after successful processing** per the consumer policy; on failure, classify into retry, reject, or dead-letter.

### At Which Step Should Invalid Messages Be Handled?

| Scenario | Common Error Type | Handling Approach |
|---|---|---|
| Unsupported `contentType` | Contract/format mismatch | Reject and record for investigation; do not retry infinitely |
| Bytes are not valid JSON | Deserialization error | Reject and route to DLQ if configured |
| Valid JSON but missing `orderId` | Schema/validation error | Reject or handle per compatibility policy |
| New schema version consumer does not understand | Version incompatibility | Route to appropriate handling branch; alert on deployment mismatch |
| Database temporarily disconnected | Transient infrastructure error | Bounded retry with backoff delay |
| Consumer committed DB but has not acked yet | Potential redelivery | Deduplicate/process idempotently by event ID |

**Note:** `basicReject(requeue=false)` does not automatically create a dead-letter queue. A message is only routed to a dead-letter exchange if the queue has an appropriate DLX policy/configuration; otherwise, it may be discarded. For critical business data, design the error-handling path before choosing reject.

## 5. Complete Example with RabbitMQ Java Client and JSON

This example targets Java 17+ and uses:

- RabbitMQ Java Client (artifact `com.rabbitmq:amqp-client`).
- Jackson Databind (artifact `com.fasterxml.jackson.core:jackson-databind`) to convert DTO ↔ JSON.
- RabbitMQ running at `localhost:5672` and user `lab_student` having permissions on virtual host `rabbitmq_lab`, as in the account lab.

The program uses exchange `lab.events`, queue `lab.order-created`, and routing key `lab.order-created`. All names fall within the `lab.` scope when the user is granted the regex `^lab[.].*`. For clarity, both producer and consumer reside in a single demo program, though they can be separated into two services in a real system.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.util.Map;

public class MessageBodyLab {
    record OrderCreated(
            String eventId,
            String orderId,
            int schemaVersion,
            long totalVnd
    ) {}

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Chua dat RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        ObjectMapper mapper = new ObjectMapper();
        OrderCreated event = new OrderCreated("evt-101", "ord-1001", 1, 125000);
        byte[] payload = mapper.writeValueAsBytes(event);

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding("utf-8")
                .type("order.created")
                .messageId(event.eventId())
                .headers(Map.of("schemaVersion", event.schemaVersion()))
                .deliveryMode(2)
                .build();

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare("lab.events", "direct", true);
            channel.queueDeclare("lab.order-created", true, false, false, null);
            channel.queueBind(
                    "lab.order-created", "lab.events", "lab.order-created");

            channel.confirmSelect();
            channel.basicPublish(
                    "lab.events", "lab.order-created", props, payload);
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Da publish " + payload.length + " bytes");

            GetResponse response = channel.basicGet("lab.order-created", false);
            if (response == null) {
                System.out.println("Queue hien khong co message de doc");
                return;
            }

            long deliveryTag = response.getEnvelope().getDeliveryTag();
            try {
                AMQP.BasicProperties metadata = response.getProps();
                if (!"application/json".equals(metadata.getContentType())
                        || !"utf-8".equalsIgnoreCase(
                                metadata.getContentEncoding())) {
                    throw new IllegalArgumentException(
                            "Content type/encoding khong hop le");
                }

                // Jackson reads JSON directly from byte[].
                OrderCreated received =
                        mapper.readValue(response.getBody(), OrderCreated.class);
                if (received.schemaVersion() != 1
                        || received.orderId() == null
                        || received.orderId().isBlank()) {
                    throw new IllegalArgumentException("Schema khong hop le");
                }

                // DEMO: in practice, persist/process with eventId deduplication.
                System.out.println("Da nhan don: " + received.orderId());
                channel.basicAck(deliveryTag, false);
            } catch (JsonProcessingException | IllegalArgumentException ex) {
                System.err.println("Payload loi: " + ex.getMessage());
                // Only dead-lettered if the queue has DLX configured.
                channel.basicReject(deliveryTag, false);
            }
        }
    }
}
```

**How to read this code:**

- `mapper.writeValueAsBytes(event)` converts the Java object into **JSON bytes** via Jackson's serialization mechanism.
- `props.contentType("application/json")` and `contentEncoding("utf-8")` inform the consumer of the **payload contract**; RabbitMQ does not inspect the content itself.
- `type("order.created")`, `messageId`, and `headers` supply metadata for tracing, versioning, and business processing.
- `basicPublish(..., props, payload)` passes the body strictly as `byte[]`; the exchange and routing key are arguments to the publish call.
- `mapper.readValue(response.getBody(), OrderCreated.class)` decodes JSON into a DTO when the expected schema is known.
- `basicAck` executes after the demo processing succeeds; `basicReject(..., false)` handles malformed payloads that should not be immediately requeued forever.

The demo assumes **an isolated single publisher/consumer** and a queue free of older out-of-contract messages. When a queue holds multiple messages, `basicGet` may return a previously queued message rather than the one just published. In real systems, use an independent consumer, identify correlation/message IDs, and design idempotency instead of relying on "just sent means reading that exact message."

Regarding **publisher confirm**: `waitForConfirmsOrDie` only confirms that the broker acknowledged the publish at the corresponding boundary; it **does not prove the consumer succeeded**. Nor does it prove the message reached an intended queue when no binding exists; in real deployments, handle *unroutable* cases with `mandatory`/`basic.return` or an alternate exchange where appropriate.

Regarding **permissions**: if the user only has `read` on a queue without `configure`, the example will fail when trying to declare the queue itself. In that case, the topology must be pre-created by a component with appropriate permissions. Do not escalate administrative privileges merely to "fix" a program that does not need to declare resources.

## 6. UTF-8 Strings, Corrupted Bytes, and Strict Decoding

Java commonly converts `byte[]` to `String` via:

```java
String text = new String(body, StandardCharsets.UTF_8);
```

This form is convenient, but for invalid UTF-8 byte sequences, the decoder may replace corrupted bytes with replacement characters. When data requires strict validation, use `CharsetDecoder` with the `REPORT` policy:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;

static String strictUtf8(byte[] bytes) throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
```

If the publisher sends JSON, use a JSON parser that accepts `byte[]` directly, like Jackson in the main example. If the system uses plain-text payloads, strict UTF-8 decoding catches malformed messages instead of silently substituting characters.

**Three representations commonly confused:**

1. Actual `byte[]`: the payload transported by the broker.
2. **Hex string**: a representation for debugging bytes, e.g., `C3 A0`.
3. **Base64 string**: represents bytes as ASCII characters, often needed when transporting binary data over text-only APIs. When sending bytes directly through RabbitMQ, **there is no need to Base64-encode manually**; Base64 also increases payload size.

### 6.1. Compressing the Body

For large or highly repetitive payloads, the application may compress **before publishing**:

```text
Producer: DTO → JSON UTF-8 bytes → GZIP bytes → publish
Consumer: receive GZIP bytes → GZIP decompress → JSON bytes → DTO
```

The consumer needs to know whether a message is compressed via metadata agreed upon by both sides, such as a `compression=gzip` header. **RabbitMQ does not automatically gzip/ungzip messages at the application semantics level**, and `contentType=application/json` does not mean the received body can be parsed as JSON immediately if it is compressed.

Do not compress unconditionally: small payloads can cost more CPU than the size savings justify. Before decompressing, enforce **decompressed size limits** to prevent abnormal compressed data from exhausting memory (*decompression bomb*).

## 7. Same Rules in Spring AMQP: Converters Help, but Do Not Replace the Contract

Spring AMQP provides APIs such as `RabbitTemplate` and `@RabbitListener`. These APIs can work with Java objects via a **MessageConverter**, yet ultimately the broker still receives and delivers a **byte body** accompanied by properties.

There are two approaches:

| Approach | Publisher | Consumer | When to Use |
|---|---|---|---|
| **Explicit byte handling** | App serializes, builds `Message(byte[], properties)`, and calls `RabbitTemplate.send` | Listener receives `Message`/`byte[]` and parses manually | When you want protocol visibility and strict control over schema and encoding |
| **Using a converter** | `RabbitTemplate.convertAndSend` converts an object into a message | Spring converts the message into the listener parameter type | When both sides agree on converter, content type, and DTO |

**Common pitfall:** `convertAndSend` does not mean Spring always converts every object to JSON. The default converter and configured converters behave differently; for example, `SimpleMessageConverter` handles types like strings or `byte[]`, but is not a general-purpose JSON serializer for arbitrary DTOs. To exchange JSON using objects, configure a **JSON MessageConverter** compatible with your Spring AMQP version and align the schema between parties.

### 7.1. Explicit Byte Sending/Receiving Example in Spring

The example below assumes a Spring Boot application already has `spring-boot-starter-amqp`, Jackson Databind, a `RabbitTemplate` bean configured to connect to the broker, and queue `lab.order-created`/exchange `lab.events` already created with binding `lab.order-created`. Both classes can reside in the same application package:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

record OrderCreated(String eventId, String orderId,
                    int schemaVersion, long totalVnd) {}

@Component
class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper mapper;

    OrderEventPublisher(RabbitTemplate rabbitTemplate, ObjectMapper mapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.mapper = mapper;
    }

    void publish(OrderCreated event) throws Exception {
        byte[] body = mapper.writeValueAsBytes(event);
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setType("order.created");
        props.setMessageId(event.eventId());
        props.setHeader("schemaVersion", event.schemaVersion());

        Message message = new Message(body, props);
        rabbitTemplate.send("lab.events", "lab.order-created", message);
    }
}

@Component
class OrderEventConsumer {
    private final ObjectMapper mapper;

    OrderEventConsumer(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @RabbitListener(queues = "lab.order-created")
    public void handle(Message message) throws Exception {
        MessageProperties props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())
                || !"utf-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new IllegalArgumentException("Dinh dang payload khong dung");
        }

        OrderCreated event =
                mapper.readValue(message.getBody(), OrderCreated.class);
        if (event.schemaVersion() != 1 || event.orderId() == null) {
            throw new IllegalArgumentException("Schema chua duoc ho tro");
        }

        // Process with eventId deduplication in a real system.
        System.out.println("Order received: " + event.orderId());
    }
}
```

This example illustrates:

1. `Message` holds the **`byte[]` body** and **MessageProperties**.
2. `RabbitTemplate.send` sends the exact message encoded by the application; it does not replace `body` with a DTO.
3. The listener receives `Message` so it sees the bytes and metadata, then parses with Jackson.
4. Whether the listener **returns normally or throws an exception** is handled by Spring according to the listener container's acknowledgement/error handling configuration. The example does not yet configure retry and DLQ, so **it should not be used as-is as a production poison-message policy**.

If you want to pass objects directly to `convertAndSend` and receive DTOs directly in `@RabbitListener`, configure the JSON converter explicitly on both producer and consumer and verify type mapping, schema version, trusted packages, null handling, and compatibility across framework versions. Do not allow untrusted data to instruct the framework to instantiate arbitrary internal application classes.

### 7.2. Example `application.yml` for a Lab Environment

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
```

If the application runs in another Docker container, `localhost` refers to that container itself; you must configure the reachable RabbitMQ hostname on the network. When configuring converters and charsets, check behavior changes across Spring AMQP versions rather than inferring solely from the `@RabbitListener` annotation.

## 8. Designing Data Contracts and Safe Schema Evolution

Two services may share a queue/exchange while being deployed independently. Therefore, decoding bytes properly is **not enough** if both sides do not agree on the data's meaning and version.

Example schema version 1:

```json
{
  "eventId": "evt-101",
  "orderId": "ord-1001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

An upgrade might add `currency`:

```json
{
  "eventId": "evt-101",
  "orderId": "ord-1001",
  "schemaVersion": 2,
  "totalVnd": 125000,
  "currency": "VND"
}
```

If an older consumer rejects unknown fields, it may fail when receiving version 2; if the consumer ignores unknown fields, it still needs to know whether the meaning of `totalVnd` changed. Both are valid JSON, yet **the business contract may already be incompatible**.

### 8.1. Rules Publisher and Consumer Should Agree On

- **Event name and semantics:** `order.created` describes something that already happened, distinct from a command `invoice.issue` requesting an action.
- **Required vs. optional:** which fields must always be present, and which may be omitted or `null`.
- **Schema version:** version number/string in the body, header, or both; unsupported versions must be handled deterministically.
- **Timestamp format:** prefer timestamp strings with explicit timezone/UTC, such as ISO 8601; avoid depending on JVM timezone.
- **Numeric format:** monetary amounts should specify units and numeric types; e.g., `totalVnd` as integer VND, avoiding arbitrary conversion to floating-point that introduces precision errors.
- **Identifiers:** `eventId` must be stable and unique per convention so consumers prevent duplicate processing; `orderId` is a business identity distinct from the event ID.
- **Compatible changes:** adding optional fields is usually safer than changing field types or removing required fields; test new publishers against old consumers during staggered deployments.
- **Payload limits:** define body size limits, JSON depth, collection element counts, and fields that could carry large data.

**Implementation tip:** maintain schemas/contracts in a shared repository across teams or a schema management system; run contract tests against multiple consumer versions if services are deployed independently. This is the responsibility of the integration system, not an automatic feature of RabbitMQ.

### 8.2. Identifiers and Redelivery Mechanisms

RabbitMQ may redeliver a message if the consumer has not acked or if the connection drops. A publisher may also resend because it did not receive a publisher confirm, even though the broker already accepted the message.

When a consumer sees the same `eventId` a second time, valid JSON decoding does not prevent the business action from running twice. For example, charging twice or issuing a duplicate invoice is an **idempotency** failure, not a charset failure.

Therefore, design consumers to record processed state by `eventId` or a reliable business key. Where possible, write the deduplication record and the business state change inside the same database transaction to reduce the risk of "processed but not yet acked."

## 9. Notes on Size, Security, and Sensitive Data

### 9.1. Do Not Put Arbitrarily Large Payloads into Queues

RabbitMQ has message size limits and memory/disk consumption constraints depending on version, configuration, and queue type. Oversized bodies increase network transfer cost, storage, quorum queue replication overhead, and processing time; many large messages can cause severe backlogs.

For large files, you can **store the file in object storage** and send a message containing an ID, a controlled path, and sufficient metadata for the consumer to retrieve it. Do not send URLs containing long-lived credentials or bypass access controls on object storage.

One design pattern:

```text
Producer
  ├─ Upload file → Object storage → objectId
  └─ Publish JSON { "objectId": "...", "eventId": "...", "schemaVersion": 1 }

RabbitMQ → Queue → Consumer
                    ├─ Check contract and object access permissions
                    ├─ Download file within size limits
                    └─ Process data
```

### 9.2. Do Not Trust Body or Metadata Just Because They Came from the Broker

RabbitMQ handles authentication/authorization at the broker layer; **data submitted by publishers still needs validation**. Consumers must:

1. Check body size before deserializing, limiting structural depth and potential memory usage.
2. Validate `contentType`, version, schema, and business constraints.
3. Avoid deserializing untrusted objects with Java native serialization or polymorphic deserialization without an explicit allowlist.
4. Route invalid data to an observable error path; avoid infinite immediate retries.
5. Limit logging: do not print entire bodies if they contain emails, addresses, tokens, or customer data; instead log `messageId`, `eventId`, event type, and safe error codes.
6. Use TLS, vhost/resource-scoped permissions, dedicated accounts, and environment-appropriate secret management.

If a consumer uses metadata such as `type` or a `className` header to decide which Java class to instantiate, only permit predefined and controlled types. Headers are **publisher-supplied data**, not a trusted class list generated by the JVM.

## 10. Troubleshooting Body and Encoding Errors

| Symptom | Possible Cause | How to Check or Fix |
|---|---|---|
| Vietnamese characters turn into garbled symbols | Publisher and consumer use different charsets | Inspect actual UTF-8 bytes; decode consistently as `UTF-8` |
| JSON parser reports syntax error | Body is not JSON, bytes are corrupted, or payload is compressed | Inspect `contentType`, safe byte preview, and codec |
| Consumer receives `byte[]` despite expecting a DTO | Missing converter configuration or handler selects byte type | Configure a compatible JSON converter or parse explicitly |
| `ClassCastException` / type conversion error | Converter/type mapping does not match DTO | Verify schema, type mapping, and client versions |
| Java field is `null` or `0` even though JSON parsed | Missing field, wrong name, wrong type, or schema version mismatch | Apply validation/compatibility checks |
| Handler works on machine A but fails on machine B | Reliance on default charset or different dependency versions | Specify explicit charset, pin dependencies, test across environments |
| Message keeps returning after JSON error | Consumer immediately requeues on every parse failure | Distinguish permanent errors; reject/DLQ with bounded policy |
| Message not visible in queue | Wrong binding/routing key, unroutable message | Check exchange/bindings, mandatory return/alternate exchange |
| Publish succeeds but cannot parse after enabling gzip | Consumer skips decompression or applies codecs in wrong order | Standardize compression metadata and decompress before parsing |
| Message appears "lost" after ack | Ack occurred before business processing finished or consumer swallowed error | Align ack timing, transactions, and processing observability |

### Inspecting Bytes Without Exposing Sensitive Data

In a lab environment, you can print the length and a short hex prefix to inspect a payload:

```java
byte[] body = "Xin chào".getBytes(java.nio.charset.StandardCharsets.UTF_8);
System.out.println("Body length: " + body.length);
int previewLength = Math.min(body.length, 16);
for (int i = 0; i < previewLength; i++) {
    System.out.printf("%02X ", body[i] & 0xFF);
}
System.out.println();
```

**Do not log entire payloads in production** without controlling sensitive data; even partial hex output can expose data and must obey logging policies. On parser errors, log `eventId`/`messageId`, version, content type, byte length, and error category instead of the full body.

## 11. Self-Check Practice Exercises

### Exercise 1 — Compare Bytes Before and After Conversion

Create the string `"Đơn hàng đã tạo"`, encode it using `StandardCharsets.UTF_8`, print the byte length, and decode it back. Try simulating a consumer using a different charset to observe diacritic corruption; explain why character count and byte count may differ.

**Expected result:** decoding properly with UTF-8 yields the exact original string; `byte[]` length can exceed character count because Unicode characters may occupy multiple bytes.

### Exercise 2 — Passing JSON Between Java and Another Language

Have a Java publisher use Jackson to emit an `order.created` message, and have a consumer in another language read the bytes, parse JSON, and check `schemaVersion=1`. Try adding an optional `currency` field; note whether the old consumer still handles it and why.

**Expected result:** both sides interoperate when using UTF-8 JSON and compatible schemas. Adding a new field is not automatically safe if the receiving side uses a parser/validator that rejects unknown fields.

### Exercise 3 — Malformed Messages

Send three messages in sequence to a lab queue: a valid JSON body; a non-JSON text body with `contentType=application/json`; and a valid JSON body with `schemaVersion=99`.

**Expected result:** the consumer processes the valid message; the other two are identified as format/schema errors. During testing, clearly configure or decide reject, DLQ, and error-record storage policies—never requeue immediately forever.

### Exercise 4 — Publish/Consumer Failure and Duplicate Handling

Suppose a publisher sends JSON with `eventId=evt-101`, loses connection before receiving confirm, and resends. The consumer receives two messages with the same ID.

**Question:** can both messages have completely valid JSON bodies? What stops the business service from processing twice?

**Hint:** both can be valid JSON under the same contract; deduplication/idempotency by `eventId`, combined with persisted processing state in the database, is required.

## 12. Quick Review Questions

**Q1.** Does RabbitMQ automatically convert `byte[]` into an `OrderCreated` DTO?

**Answer:** No. The consumer or framework converter must use an appropriate codec and schema.

**Q2.** Does setting `contentType=application/json` alone guarantee the body is valid JSON?

**Answer:** No. The property is metadata; the receiver must parse and validate.

**Q3.** Must the routing key `order.created` appear inside the JSON body?

**Answer:** No. It is a parameter of the publish operation. An application may repeat the event name inside the body per contract, but RabbitMQ does not inject it automatically.

**Q4.** Why is `new String(body)` risky when transmitting Vietnamese text?

**Answer:** Because it may depend on the runtime's default charset; explicitly specify `StandardCharsets.UTF_8` or use an appropriate decoder.

**Q5.** If a consumer calls `basicAck` as soon as it receives bytes before persisting data, what can happen?

**Answer:** If the consumer fails after acking, the broker considers delivery complete while the business action never succeeded. Only ack at the defined processing point and policy.

**Q6.** Can a JSON message be processed twice even if its content is completely valid?

**Answer:** Yes. Redelivery after a missing ack or publisher resend after a lost confirm can cause duplicates; idempotency is required.

## 13. Summary

In RabbitMQ, **the body is a sequence of bytes**. The publisher decides how to **serialize and encode** data; the consumer is responsible for **decoding, deserializing, and validating** per the shared contract. `contentType`, `contentEncoding`, `messageId`, `headers`, and routing key provide context for the exchange of messages but do not make RabbitMQ understand or guarantee content validity.

When building asynchronous messaging systems with RabbitMQ using Java or Spring AMQP, standardize **codec, UTF-8, schema version, size limits, invalid-data handling, and idempotency**. Together with **publisher confirms, consumer acknowledgements, retry/dead-lettering, authorization, and observability**, these conventions form an integration pipeline that can be operated reliably.
