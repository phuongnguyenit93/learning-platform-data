# Content type, content encoding, and data formats

In the **Message Structure** chapter of **SPRING_AMQP**, a RabbitMQ message is not always a character string or a Java object. At the protocol level, a message consists of a **byte array body** accompanied by **properties** and **headers** describing what those bytes mean. Producers use **RabbitTemplate** to send messages; consumers can use **@RabbitListener** to retrieve the data and convert it back into an appropriate type.

The three most important decisions when designing a message are: **what format the body is serialized in**, **how content type expresses that format**, and **how content encoding indicates how the bytes are represented**. If the two sides interpret them differently, the system may still connect to RabbitMQ, route through exchanges/queues/bindings, and ACK successfully, yet process business data incorrectly.

Running example: Order Service emits an **OrderCreated** event in JSON for Billing Service to consume. The goal is for a Java producer, a Java consumer, and even consumers in other languages to decode the same data contract.

## 1. Structure of an AMQP 0-9-1 message

~~~mermaid
flowchart LR
    P["Order Service<br/>Java Object"] --> S["Serialize<br/>JSON UTF-8"]
    S --> B["Body: byte[]"]
    M["Properties:<br/>contentType<br/>contentEncoding<br/>messageId"] --> X["AMQP message"]
    B --> X
    H["Headers:<br/>schema-version<br/>event-type"] --> X
    X --> E["Exchange → Queue"]
    E --> C["Billing Consumer<br/>Decode + Validate"]
~~~

A message can be described in three parts:

| Component | Example | Role |
|---|---|---|
| **Body** | JSON bytes containing orderId | Business payload content |
| **Standard properties** | contentType, contentEncoding, messageId, correlationId, deliveryMode | Standard AMQP metadata guiding processing |
| **Application headers** | schema-version = 1, event-type = order.created | Application-defined metadata |

Note that **exchange** and **routing key** participate in publishing and routing; they do not determine whether the body is JSON or binary. The **queue** holds deliveries; the **consumer** is responsible for decoding the content according to the agreed contract.

### 1.1. The body is byte[], not a String by default

Suppose the payload is:

~~~json
{
  "eventId": "evt-2001",
  "orderId": "ord-1001",
  "customerName": "Nguyễn An",
  "schemaVersion": 1
}
~~~

Before sending, this data must be converted to bytes. With **UTF-8**, accented characters typically take more bytes than ASCII characters. If the consumer uses a different charset to decode, the content can turn into garbled characters.

~~~java
import java.nio.charset.StandardCharsets;

String json = "{\"customerName\":\"Nguyễn An\"}";

byte[] body = json.getBytes(StandardCharsets.UTF_8);

// Receiving side:
String restored = new String(body, StandardCharsets.UTF_8);
System.out.println(restored);
~~~

This simple example does not require RabbitMQ yet, but it explains the essence of exchanging data via messages. **RabbitMQ does not parse JSON or fix a mismatched charset** for the application.

### 1.2. Properties to recognize

| Property | Function | Example |
|---|---|---|
| **contentType** | Content type using MIME syntax | application/json |
| **contentEncoding** | Representation/decoding info per two-party convention | UTF-8 |
| **messageId** | Message identifier | evt-2001 |
| **correlationId** | Links messages in a workflow or request/reply | flow-901 |
| **replyTo** | Destination for replies in request/reply | reply.queue |
| **type** | Application-level message type label | order.created |
| **timestamp** | Timestamp attached by the producer | Publish/event time per contract |
| **deliveryMode** | Message-level persistence hint | PERSISTENT |
| **priority** | Message priority, if supported by the queue | 3 |
| **headers** | Extension key/value entries | schema-version = 1 |

**messageId** helps with tracing and duplicate prevention, but RabbitMQ **does not guarantee uniqueness** and **does not automatically deduplicate** just because two messages share an ID. The producer must have rules for generating IDs; the consumer must have an idempotency mechanism if required by business logic.

## 2. Content type: what format is in the body?

**Content type** (AMQP basic property **content_type**) is a string describing the data type, usually using a MIME media type.

| Content type | Typical body contents | Use case |
|---|---|---|
| **application/json** | JSON encoded as bytes | Cross-service events, commands, DTOs |
| **text/plain** | Plain text | Short text notifications/instructions |
| **application/octet-stream** | Generic binary bytes | Files/data chunks or custom codecs |
| **application/xml** | XML | Systems requiring XML compatibility |
| **application/protobuf** or an agreed media type | Protobuf binary | Explicit protobuf/schema contract |
| **application/x-java-serialized-object** | Java native serialization | Consider avoiding in cross-service integrations |

Media types such as **application/json**, **text/plain**, and **application/octet-stream** have well-known meanings. For specialized binary formats, teams must agree on the media type name and schema version; **contentType is a label** and does not guarantee the consumer has the right decoder.

### 2.1. Content type is not a routing key

~~~text
Exchange: commerce.orders.events
Routing key: order.created.v1
Queue: billing.order-created.q
Content type: application/json
Content encoding: UTF-8
Body: {"eventId":"evt-2001","orderId":"ord-1001"}
~~~

Exchanges rely on **routing key/binding** to select queues. Content type helps the **consumer and message converter** know how to read the body. On common direct/topic/fanout exchanges, content type does not determine routing.

If routing by a header such as media type is needed, a **headers exchange** with matching header bindings can be used; that is a deliberate topology choice, not default behavior.

### 2.2. What can go wrong when declaring the wrong content type?

Suppose the actual body is JSON, yet the producer sets **text/plain**. With some converters, the consumer may receive a **String** instead of a DTO; with others, it may be rejected.

Conversely, if the actual body is a compressed file but labeled **application/json**, the JSON decoder will fail. Therefore, **contentType must match the actual bytes**, not merely be set based on the event name.

## 3. Content encoding and charset

**Content encoding** is a string-typed standard AMQP property. In Spring AMQP, it is commonly used to record the **charset of text content**, such as **UTF-8**. However, do not assume every system uses this field by the same convention, since it is sometimes used to describe transformations such as data compression.

Distinguish three layers:

| Layer | Question | Example |
|---|---|---|
| **Format** | What structure does the data have? | JSON |
| **Character encoding** | How is text turned into bytes? | UTF-8 |
| **Compression/transform** | Was the data transformed further? | gzip before publishing |

Example:

~~~text
Java object
   ↓ Serialize
JSON text
   ↓ UTF-8 encode
JSON bytes
   ↓ (optional) gzip
Compressed bytes
   ↓ Publish
AMQP body
~~~

A consumer must perform the **reverse of the steps applied by the producer**. If the producer compressed with gzip, the consumer must decompress before parsing JSON; merely setting a string **contentEncoding=gzip** does not cause every consumer and converter to decompress automatically.

### 3.1. UTF-8 is a sensible default for cross-service JSON

Example of a simple contract:

~~~text
contentType = application/json
contentEncoding = UTF-8
body = JSON bytes encoded as UTF-8
~~~

Prefer UTF-8 because it supports Unicode, is ubiquitous across languages, and works well with JSON. Consumers must be consistent about charset when decoding text; once UTF-8 is agreed upon, do not infer it from the OS locale.

For JSON exchanged across systems, the charset can also be specified as a media type parameter, such as **application/json; charset=UTF-8**, depending on the converter and integration protocol. **Choose one consistent convention** and avoid letting contentType and contentEncoding contradict each other.

### 3.2. When content encoding is missing

In many configurations, **contentEncoding** may be null or omitted. Consumers must have a fallback per the contract; for instance, JSON is agreed to be UTF-8. Do not automatically assume binary data is also UTF-8.

Example of safe handling for a message agreed to be UTF-8 JSON:

~~~java
String encoding = message.getMessageProperties().getContentEncoding();

if (encoding != null && !encoding.equalsIgnoreCase("UTF-8")) {
    throw new IllegalArgumentException(
            "Unsupported content encoding: " + encoding
    );
}
~~~

Afterward, you can parse **byte[]** directly using a configured JSON parser, or convert to a **String** via **StandardCharsets.UTF_8**.

### 3.3. Do not conflate text encoding with compression

If JSON compression is needed, clearly define:

- **Logical format** of the data after decompression is JSON.
- **Compression algorithm** represented in which property/header and with what standard value name.
- **Processing order**: decompress → decode/parse JSON.
- **Decompressed size limits** to prevent small compressed payloads from expanding excessively.
- **Producer/consumer** both use controlled codecs; do not ad-hoc combine converters that interpret contentEncoding differently.

Spring AMQP provides post-processors for compressing/decompressing messages; if used, configure them properly on both outbound and inbound sides. Never assume the RabbitMQ broker performs compression or decompression on the application's behalf.

## 4. Choosing a data format based on requirements

| Format | Advantages | Limitations | When to consider |
|---|---|---|---|
| **JSON** | Human-readable, cross-language, rich tooling | Can be larger than binary; requires schema management | Events/commands between microservices |
| **Plain text** | Simple | Lacks structure and rich validation | Short notifications, ID-only jobs |
| **Protobuf/Avro** | Compact, explicit schema, code-generation tools | Requires schema/tooling ecosystem | High throughput, strict contracts |
| **XML** | Supports schemas and legacy integrations | Verbose | Integrating with XML systems |
| **Custom binary** | Can be heavily optimized | Hard to debug and prone to version drift | Domains with specialized codecs |
| **Java serialization** | Easy to pass objects in Java environments | Security risks, class/JVM coupling, poor interoperability | Generally **avoid** in multi-service systems |

**Recommended starting point for this lesson:** choose **JSON + UTF-8 + schemaVersion**. It fits Spring AMQP's goals: combining RabbitTemplate, @RabbitListener, message routing, and testing asynchronous processing. Only switch to binary when throughput, bandwidth, payload size, or schema metrics prove the benefit.

Do not pick a format based on one microservice's preference if services in other languages must consume it. The contract should describe field meanings, data types, and versioning rules.

## 5. Hands-on: sending JSON with content metadata

This example uses **Spring Boot + Spring AMQP** and Java 17. The producer serializes an object into JSON bytes and sends it with accurate descriptive properties. The consumer receives the raw message, verifies metadata, and then decodes it.

### 5.1. Dependencies and connection

With Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>

<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
~~~

Local RabbitMQ connection example:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: app_dev
    username: learn_amqp
    password: local-demo-only
~~~

The vhost/user/password values must be created and granted permissions beforehand on the broker. The password above is illustrative only; use environment variables or a secret manager in production.

### 5.2. Declaring exchange, queue, and binding

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class MessageStructureTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "order.created.v1";
    public static final String QUEUE = "billing.order-created.q";

    @Bean
    public Declarables messageStructureResources() {
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);
        Queue queue = QueueBuilder.durable(QUEUE).build();

        return new Declarables(
                exchange,
                queue,
                BindingBuilder.bind(queue)
                        .to(exchange)
                        .with(ROUTING_KEY)
        );
    }
}
~~~

A **Direct exchange** selects the queue by exact routing key match. Whether the queue receives JSON or text is determined by **message properties and consumer logic**, not by the exchange type. In standard Spring Boot configurations, RabbitAdmin can automatically declare these topology beans once a connection is established.

### 5.3. Defining the business payload

~~~java
public record OrderCreatedEvent(
        String eventId,
        String orderId,
        String customerName,
        int schemaVersion
) {}
~~~

This is a simple DTO for practice; real applications usually add **occurredAt**, status information, and required business fields. For cross-language contracts, specify timestamp formats (e.g., UTC/ISO 8601) and monetary/currency rules to avoid precision loss.

### 5.4. Producer: serialize JSON to bytes and attach properties

The example below uses **Jackson 2 ObjectMapper**, commonly found in Spring Boot 3.x projects. If your application uses Jackson 3/Spring Boot 4.x, use the mapper API matching that version; the idea of standardizing JSON bytes and AMQP metadata stays the same.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper objectMapper;

    public OrderEventPublisher(
            RabbitTemplate rabbitTemplate,
            ObjectMapper objectMapper
    ) {
        this.rabbitTemplate = rabbitTemplate;
        this.objectMapper = objectMapper;
    }

    public void publish(OrderCreatedEvent event) throws Exception {
        // Jackson produces valid JSON, avoiding manual string concatenation from input data.
        byte[] jsonBytes = objectMapper.writeValueAsBytes(event);

        Message message = MessageBuilder.withBody(jsonBytes)
                .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                .setContentEncoding(StandardCharsets.UTF_8.name())
                .setMessageId(event.eventId())
                .setHeader("schema-version", event.schemaVersion())
                .setHeader("event-type", "order.created")
                .build();

        rabbitTemplate.send(
                MessageStructureTopology.EXCHANGE,
                MessageStructureTopology.ROUTING_KEY,
                message
        );
    }
}
~~~

When using **RabbitTemplate.send(...)**, you pass a **Message that already has body bytes + properties**. In this example, Spring AMQP does not need to guess how to convert the object, because the code explicitly produced JSON bytes.

Key values:

~~~text
contentType     = application/json
contentEncoding = UTF-8
messageId       = evt-2001
headers:
  schema-version = 1
  event-type     = order.created
body:
  {"eventId":"evt-2001","orderId":"ord-1001", ...}
~~~

RabbitMQ forwards these properties with the message, but **does not validate whether the JSON conforms to a schema**. The producer must serialize properly and the consumer must validate.

### 5.5. Consumer: check content type, encoding, and parse body

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderListener {
    private final ObjectMapper objectMapper;

    public BillingOrderListener(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @RabbitListener(queues = MessageStructureTopology.QUEUE)
    public void receive(Message message) throws Exception {
        MessageProperties props = message.getMessageProperties();

        String contentType = props.getContentType();
        if (!MessageProperties.CONTENT_TYPE_JSON.equals(contentType)) {
            throw new IllegalArgumentException(
                    "Unsupported contentType: " + contentType
            );
        }

        String encoding = props.getContentEncoding();
        if (encoding != null && !encoding.equalsIgnoreCase("UTF-8")) {
            throw new IllegalArgumentException(
                    "Unsupported contentEncoding: " + encoding
            );
        }

        OrderCreatedEvent event = objectMapper.readValue(
                message.getBody(), OrderCreatedEvent.class
        );

        if (event.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                    "Unsupported schema version: " + event.schemaVersion()
            );
        }

        System.out.println(
                "Billing received order " + event.orderId()
        );

        // Here you would invoke an idempotent business service.
    }
}
~~~

This example intentionally requires **contentType = application/json exactly**. In production integrations you may accept media type syntax with parameters, such as **application/json; charset=UTF-8**, using a proper MIME parser; standardize the rule on both sides before relaxing it.

The listener receives **org.springframework.amqp.core.Message** so it can read the raw body, headers, and properties. After calling **objectMapper.readValue(byte[], ...)**, the JSON parser converts the data into **OrderCreatedEvent**.

In a typical AUTO listener configuration, returning **successfully** from the method causes the container to acknowledge the delivery. If deserialization or validation fails, the listener throws an exception; whether it requeues, retries, or dead-letters depends on container settings and error-handling strategy. **Do not assume every exception automatically goes to a DLQ**.

### 5.6. End-to-end testing

A simple runner to emit an event:

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PublishDemoRunner {
    @Bean
    ApplicationRunner publishExample(OrderEventPublisher publisher) {
        return args -> publisher.publish(
                new OrderCreatedEvent(
                        "evt-2001",
                        "ord-1001",
                        "Nguyễn An",
                        1
                )
        );
    }
}
~~~

Execution steps:

1. Start RabbitMQ and verify the vhost/account permissions.
2. Start Spring Boot with the classes from this lesson and verify exchange **orders.events**, queue **billing.order-created.q**, and binding **order.created.v1**.
3. Observe the listener log showing **Billing received order ord-1001**.
4. In the RabbitMQ Management UI, you can pause the consumer or use a test queue to inspect **content_type**, **content_encoding**, and headers while the message is queued.
5. Try changing **contentType** to **text/plain** while still sending JSON bytes; observe the listener rejecting it per contract.
6. Try sending an invalid JSON payload; observe the parse error and the active retry/requeue policy.

To avoid error message loops while testing, use a dedicated development queue/broker and define bounded retry or dead-letter policies before sending malformed messages.

## 6. MessageConverter: letting Spring AMQP convert for the application

In section 5, we used **RabbitTemplate.send(Message)** and **@RabbitListener(Message)** to make body bytes and metadata explicit. In everyday applications, Spring AMQP provides **MessageConverter** to automatically convert **object ↔ byte[]** according to configured rules.

~~~mermaid
flowchart LR
    O["Java Object"] -->|"toMessage()"| MC["MessageConverter"]
    MC --> AMQP["AMQP Message<br/>body + properties"]
    AMQP -->|"fromMessage()"| MC2["MessageConverter"]
    MC2 --> DTO["DTO / String / byte[]"]
~~~

### 6.1. What does SimpleMessageConverter do?

A default Spring AMQP setup often uses **SimpleMessageConverter**:

| Object on send | Typical behavior | Notes |
|---|---|---|
| **String** | Encodes using charset, text content type | Consumer needs the same charset |
| **byte[]** | Keeps body bytes as-is | Content type is typically binary/default unless explicitly set |
| **Serializable** | Java native serialization, dedicated content type | **Not recommended** for inter-microservice communication |

On receive, SimpleMessageConverter inspects the content type to decide whether to handle text or Java serialization; for unsupported types like third-party JSON, it may return **byte[]**. Thus, **convertAndSend(object)** does not mean Spring AMQP automatically produces JSON for every object.

**Do not rely on Java native deserialization of untrusted data.** It introduces security risks, depends on class names and Java versions, and integrates poorly with services in other languages. Prefer JSON with a clear schema or a controlled binary codec.

### 6.2. JSON MessageConverter

If the application uses Spring AMQP 3.x with Jackson 2, you can declare the converter:

~~~java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JsonMessageConverterConfig {
    @Bean
    public MessageConverter jsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
~~~

When this converter is used by both producer and listener, sending code becomes shorter:

~~~java
rabbitTemplate.convertAndSend(
        MessageStructureTopology.EXCHANGE,
        MessageStructureTopology.ROUTING_KEY,
        new OrderCreatedEvent("evt-2002", "ord-1002", "Linh", 1)
);
~~~

And the listener can receive the DTO directly:

~~~java
@RabbitListener(queues = MessageStructureTopology.QUEUE)
public void receive(OrderCreatedEvent event) {
    System.out.println(event.orderId());
}
~~~

**These two snippets are an alternative to raw Message in section 5**; do not register two listeners on the same queue in the same test if you expect both to receive a copy, as they will act as competing consumers.

Important condition: **RabbitTemplate** and the **listener container** must actually use the JSON converter. With standard auto-configuration, Spring Boot can detect the MessageConverter bean; if you manually create a RabbitTemplate or listener factory, assign the converter explicitly.

Example configuring a custom listener factory:

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;

@Bean
public SimpleRabbitListenerContainerFactory jsonListenerFactory(
        ConnectionFactory connectionFactory,
        MessageConverter jsonMessageConverter
) {
    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setMessageConverter(jsonMessageConverter);
    return factory;
}
~~~

When using this factory, specify **containerFactory="jsonListenerFactory"** on @RabbitListener. The snippet above is a sample bean method that must be placed inside a **@Configuration** class, not as a standalone Java file.

**Library versions matter.** Spring AMQP versions using Jackson 3 have different converter classes/APIs than versions using Jackson 2; choose the right converter from your project version's documentation. Do not copy Spring AMQP 3.x imports into a 4.x project without checking.

### 6.3. Java type headers are not a public schema contract

JSON converters may use internal headers such as **__TypeId__** and **__ContentTypeId__** to assist with type inference. These values can depend on Java class names or mapper settings.

If a Java producer communicates with a Node.js, Go, or Python consumer, treat **contentType**, **schemaVersion**, and **business fields in JSON** as the primary contract. Do not require other systems to know Java package names like **com.example.domain.OrderCreatedEvent** to parse events.

Additionally, **never trust self-declared type headers from external sources to deserialize arbitrary classes**. Use a fixed target DTO, an allowlist of permitted types, or tightly controlled type mapping policies.

## 7. What should a message contract describe?

A good message contract needs more information than contentType alone.

Example **OrderCreated v1** contract:

| Attribute | Specification |
|---|---|
| Exchange | **orders.events** |
| Routing key | **order.created.v1** |
| Content type | **application/json** |
| Encoding | **UTF-8** |
| Event name | **order.created** |
| Schema version | **1** |
| Event ID | **eventId** (unique per producer convention) |
| Business ID | **orderId** |
| Timestamp | **occurredAt**, ISO 8601 UTC |
| Payload | JSON with clearly defined required and optional fields |
| Retry rule | Bounded attempts and handling for undecodable payloads |
| Duplicate handling | Consumer idempotent by **eventId** |

Example JSON envelope:

~~~json
{
  "eventId": "evt-2001",
  "eventType": "order.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-26T01:30:00Z",
  "data": {
    "orderId": "ord-1001",
    "customerName": "Nguyễn An"
  }
}
~~~

You can place **eventType/schemaVersion** in headers or inside the payload, or even both for observability and compatibility. If placed in both, ensure they stay consistent; never let the header claim version 2 while the body follows schema version 1.

### 7.1. Changing schemas without breaking consumers

| Change | Risk level | How to control |
|---|---|---|
| Adding an optional field | Usually low if consumers ignore unknown fields | Test consumer deserializers |
| Removing a required field | High | Release a new version, plan a transition path |
| Changing **orderId** type from String to number | High | New schema/version |
| Switching from JSON to Protobuf | High | Update contract and contentType, support both during migration |
| Adding an auxiliary header | Usually low | Do not make older consumers depend on the new header |

When multiple services are involved, publishing an event is not just a Java method call: it is a contract change. Test **producer → serialized bytes → consumer decode** rather than only unit-testing DTOs.

### 7.2. Distinguishing event version from protocol version

- **AMQP 0-9-1**: protocol RabbitMQ uses to transport messages.
- **schemaVersion = 1/2**: version of the **business data** inside the message.
- **RabbitMQ server version**: broker version.
- **Spring AMQP / Jackson version**: serializer/deserializer library versions.

These are four different kinds of versions. For instance, upgrading Spring AMQP does not automatically bump schemaVersion for all events, though it may change how converters handle metadata; always run compatibility tests.

## 8. Handling wrong content types or payloads in consumers

When a consumer encounters a message it cannot decode:

~~~mermaid
flowchart TD
    A["Delivery from RabbitMQ"] --> B{"Content type supported?"}
    B -->|"No"| X["Incompatibility error"]
    B -->|"Yes"| C{"Encoding/transform valid?"}
    C -->|"No"| X
    C -->|"Yes"| D{"Decode + schema validation succeeds?"}
    D -->|"No"| X
    D -->|"Yes"| E["Process business logic"]
    E --> F{"Succeeded?"}
    F -->|"Yes"| G["ACK"]
    F -->|"No"| H["Bounded retry / DLQ"]
    X --> I["DLQ/quarantine + alert"]
~~~

Important error classification:

- **Unsupported contentType**, wrong charset, unparseable body, unsupported schemaVersion: usually **non-recoverable** if retrying the unchanged message. Route to a DLQ/quarantine and notify the producer or contract owners.
- **Temporary downstream Database/HTTP outage**: can be retried **a bounded number of times**, with delay/backoff.
- **Broker/consumer connection drop before ACK**: message may be redelivered, so processing must be idempotent.

**Do not immediately requeue broken JSON messages continuously**, as this creates an error loop and wastes CPU. Spring AMQP provides error handlers, retry interceptors, recoverers, and dead-lettering by configuration; design them explicitly in the application.

### 8.1. Only ACK after appropriate processing

A valid content type does not mean the work is done. The consumer should ACK via the listener container mechanism after deserialization, validation, and business processing succeed. If business logic uses a database transaction, coordinate ACK and commit under a reliable strategy.

If the database write completes but the consumer crashes before ACK, RabbitMQ can redeliver the message. **eventId** in the body or **messageId** in properties helps handle duplicates, but must be paired with storage constraints/transactions; the broker does not do this automatically.

## 9. Observing and diagnosing format errors

In the RabbitMQ Management UI, while a message is queued, you can inspect **Properties**, **Headers**, and **Payload** (depending on UI rendering and permissions). For binary payloads, the UI may display bytes/base64; that **does not prove the data is corrupted**.

| Symptom | Common cause | How to check |
|---|---|---|
| Accented text becomes garbled characters | Encode/decode charset mismatch | Verify UTF-8 end-to-end from producer to consumer |
| Listener receives byte[] despite expecting DTO | Default converter does not understand JSON | Check MessageConverter and contentType |
| JSON parse error | Payload is not valid JSON or wrong charset | Inspect body bytes and contract |
| Schema incompatibility error | Missing required field, mismatched type, newer version | Check schemaVersion and serializer |
| Consumer requires a missing Java class | Dependency on internal Java type header | Pin target DTO or use language-agnostic mapping |
| Publish succeeds but no message in queue | Routing key/binding mismatch | Check exchange, routing, and publisher returns |
| Duplicate delivery despite valid contentType | Lost ACK, redelivery/retry | Inspect redelivered flag and idempotency |
| Compressed payload read as plain text | Not decompressed or wrong codec used | Check compression convention |
| Only some instances fail to decode | Version/schema/converter drift across instances | Check rollout and compatibility |

### 9.1. Log enough to trace without leaking data

A useful log entry typically includes:

~~~text
eventId=evt-2001
eventType=order.created
schemaVersion=1
contentType=application/json
contentEncoding=UTF-8
routingKey=order.created.v1
bodySizeBytes=142
decodeStatus=success
~~~

Avoid logging the entire body if the message contains personal data, tokens, or payment details. Logging **messageId/eventId**, schema version, format, and size is usually sufficient to investigate most metadata issues; log payloads only with proper authorization and redaction controls.

## 10. Testing compatibility between producer and consumer

A useful test suite should cover:

1. **Happy path:** valid UTF-8 JSON, contentType = application/json, supported schemaVersion.
2. **Wrong contentType:** JSON body with text/plain metadata → consumer rejects in a controlled way.
3. **Missing contentEncoding:** handled per agreed fallback, independent of host machine locale.
4. **Wrong charset:** body is not valid UTF-8 or declares an invalid encoding → fails loudly instead of silently corrupting data.
5. **Malformed JSON:** missing brace, wrong field type → enters format error handling flow.
6. **Compatible version:** adding an optional field and verifying old consumers still read it.
7. **Incompatible version:** new schemaVersion with breaking changes → consumer does not ACK as if processed.
8. **Retry/DLQ routing:** malformed payload is not retried infinitely.
9. **Multiple consumers:** two implementations share the same contract without depending on the producer's Java package/class names.
10. **Large payload:** enforce size limits before and after decompression to avoid OOM.

Store a few **sample messages (fixtures)** per schema and test the real pipeline **serialize → publish or build Message → deserialize**. Unit tests comparing two Java objects can miss discrepancies in contentType, charset, and headers.

## 11. Hands-on Exercises

### Exercise A — Distinguish metadata and content

Given the following message:

~~~text
Exchange: orders.events
Routing key: order.created.v1
contentType: application/json
contentEncoding: UTF-8
messageId: evt-2001
header schema-version: 1
body: {"orderId":"ord-1001"}
~~~

Identify which parts are used for **routing**, which describe **format**, which are for **tracing**, and which hold **business data**. If you change the routing key without changing the body, can the event go to a different queue?

### Exercise B — Explore charsets

Create a payload containing the name **“Nguyễn An”**, send it as UTF-8, and read it back as UTF-8. Then intentionally decode it as ISO-8859-1 in a test environment and compare the resulting strings. Explain why contentType application/json alone is not always enough for any application to decode properly if systems do not follow the same convention.

### Exercise C — Switch converters

Try two approaches:

1. **MessageBuilder + RabbitTemplate.send(...)**, listener receives **Message** and reads the body.
2. **JSON MessageConverter + convertAndSend(object)**, listener receives a DTO.

Observe the actual **contentType**, **contentEncoding**, body bytes, and type headers. Ensure both approaches use **two separate test queues** or run sequentially so competing consumers do not obscure the results.

### Exercise D — Schema version and DLQ

Publish a message with **schemaVersion=99** while the consumer only supports v1. Have the consumer classify this as a contract error, route it to a DLQ or controlled quarantine, log the message ID, and avoid infinite retries. Then try adding an optional field in v1 to evaluate compatibility.

## 12. Key Takeaways

- **A RabbitMQ body is byte[]**; contentType and contentEncoding are metadata helping both sides interpret the body.
- **Content type** describes the data format such as JSON, text, or binary; **content encoding** must follow an explicit convention for charset or data transformation.
- **JSON + UTF-8 + schemaVersion** is a solid starting point for cross-language integration.
- **RabbitTemplate.send(Message)** fits when you want direct control over bytes/properties; **convertAndSend(object)** depends on the configured MessageConverter.
- **SimpleMessageConverter** does not automatically turn every DTO into JSON; when using a JSON converter, keep producer and listener configurations aligned.
- **Java type headers** can assist converters, but cross-service contracts should use language-agnostic event/schema definitions and avoid deserializing from untrusted type metadata.
- Successful decoding is only one part of a reliable system: combine it with routing, publisher confirms/returns, ACK, bounded retries, dead-lettering, idempotency, and observability.

### References

- [Spring AMQP Reference — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): message conversion and built-in converters.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): RabbitTemplate, listener containers, configuration, and error handling.
- [RabbitMQ — AMQP 0-9-1 Reference](https://www.rabbitmq.com/amqp-0-9-1-reference): properties and publishing/consuming messages.
- [RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259): JSON syntax, Unicode, and interoperability.
