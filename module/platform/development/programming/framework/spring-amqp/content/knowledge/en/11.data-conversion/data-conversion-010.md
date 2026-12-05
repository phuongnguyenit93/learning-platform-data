# ContentTypeDelegatingMessageConverter and Multiple Content Formats

**Chapter:** Data Conversion

**Scope:** Spring AMQP (`spring-rabbit`) with RabbitMQ; using `RabbitTemplate`, `@RabbitListener`, and `MessageConverter` in systems with multiple payload formats.

A RabbitMQ system may receive order events as JSON, simple notifications as plain text, attachments as binary bytes, and occasionally XML from a legacy system. If every message is decoded by a single converter, data can easily be misread or throw exceptions. **`ContentTypeDelegatingMessageConverter`** lets you configure **a converter dispatcher**: inspecting the `contentType` field in `MessageProperties` to choose the actual converter for each message.

This lesson explains how it works on both producer and consumer sides, how to wire it into Spring Boot/Spring AMQP, the limits of MIME-based routing, security considerations when decoding untrusted data, and how to handle malformed messages without causing infinite retry loops.

**After this lesson, you will be able to:**

1. Distinguish `contentType`, `contentEncoding`, payload, and headers such as `__TypeId__`.
2. Configure `ContentTypeDelegatingMessageConverter` for `application/json`, `application/xml`, `text/plain`, and `application/octet-stream`.
3. Know how to **set content type before outbound conversion** rather than relying on attaching the header too late.
4. Integrate the converter with `RabbitTemplate`, listener containers, and `@RabbitListener`.
5. Choose safe fallbacks, govern schema/type mappings, configure retries/DLQ, and monitor conversion failures.

> This lesson uses Spring AMQP's `spring-rabbit` API with RabbitMQ's AMQP 0-9-1 protocol. Generic AMQP 1.0 clients have a different converter set and metadata model; do not copy this configuration verbatim to `spring-amqp-client`.

## 1. Why Dispatch Converters by `contentType`?

Suppose an `integration.events` exchange routes messages to the `integration.inbox` queue. Producers from different systems emit their own formats:

| Producer | `contentType` on message | Sample body | Desired Java object |
| --- | --- | --- | --- |
| Order service | `application/json` | `{"orderId":"O-100","amount":75000}` | DTO/`Map` |
| Legacy ERP | `application/xml` | `<order><id>O-100</id></order>` | DTO/`Map` per XML config |
| Monitoring agent | `text/plain` | `payment gateway recovered` | `String` |
| Document service | `application/octet-stream` | Raw PDF bytes | `byte[]` |

A `JacksonJsonMessageConverter` should only parse JSON. Trying to apply it to XML or a PDF can make the consumer misread data, receive raw `byte[]`, or throw errors. Conversely, `SimpleMessageConverter` handles strings and bytes well yet **cannot automatically turn JSON into DTOs**.

There are two common designs:

- **Separate queues by format/contract:** each queue uses one fixed converter. Easy to operate and the right choice when you can route by routing key.
- **One queue must support multiple formats:** select the converter based on `contentType`, especially useful during gradual migrations or when receiving from multiple producers sharing an endpoint.

`ContentTypeDelegatingMessageConverter` solves the second scenario without forcing business handlers to write `if/else` format-parsing branches everywhere.

```mermaid
flowchart LR
    P[Producers from multiple systems]
    X{{RabbitMQ exchange}}
    Q[(integration.inbox)]
    D{ContentTypeDelegatingMessageConverter}
    J[Jackson JSON converter]
    XML[Jackson XML converter]
    TXT[SimpleMessageConverter for text]
    BIN[SimpleMessageConverter for binary]
    H[Business handler]
    P --> X --> Q --> D
    D -->|application/json| J --> H
    D -->|application/xml| XML --> H
    D -->|text/plain| TXT --> H
    D -->|application/octet-stream| BIN --> H
```

**Key takeaway:** RabbitMQ **does not convert JSON into Java objects itself**. The broker stores and forwards bodies and properties; selecting the converter is performed by **Spring AMQP on the application side**.

## 2. Understanding `Message`, `MessageProperties`, and Metadata

At the Spring AMQP layer:

```java
org.springframework.amqp.core.Message
org.springframework.amqp.core.MessageProperties
org.springframework.amqp.support.converter.MessageConverter
```

`Message` holds `byte[] body` and `MessageProperties`. `MessageConverter` defines two directions:

```java
Message toMessage(Object object, MessageProperties properties);
Object fromMessage(Message message);
```

- **`toMessage` (outbound):** Java object → body bytes and message properties before sending.
- **`fromMessage` (inbound):** body bytes plus properties → Java object upon receipt.
- **`contentType`:** payload format, such as `application/json` or `text/plain`.
- **`contentEncoding`:** typically specifies character encoding, such as `UTF-8`. A `contentType` may include a `charset=...` parameter; exact interpretation depends on the converter.
- **`__TypeId__` or type headers:** metadata that Jackson converters may use to infer Java types; **distinct from `contentType`**, not a MIME format.
- **`messageId`, `correlationId`, `headers`:** used for tracing, request/reply correlation, or business metadata; they do not drive delegate selection in `ContentTypeDelegatingMessageConverter`.

Example JSON message:

```text
AMQP properties:
  contentType      = application/json
  contentEncoding  = UTF-8
  messageId        = evt-8f5c...
  headers:
    eventType      = order.created
    schemaVersion  = 2
    __TypeId__     = ... (depending on Jackson configuration)

body (UTF-8 bytes):
  {"orderId":"O-100","amount":75000}
```

Producers **must emit a `contentType` matching the actual body**. Attaching `contentType=application/json` to a payload that is actually a Java-serialized object does not turn that data into JSON.

### 2.1. `contentType` Is Not a Routing Key

RabbitMQ exchanges route based on exchange type, routing key, and bindings. `ContentTypeDelegatingMessageConverter` does not alter exchanges, routing keys, or queues:

```text
RabbitTemplate.publish(exchange, routingKey, message)
                         |
                 RabbitMQ routing
                         |
                       Queue
                         |
              MessageConverter.fromMessage
                         |
                      Handler
```

If you want each format to land in a different queue, declare separate exchanges/queues and bindings. Only consider a delegating converter when **the same queue** must carry multiple formats.

## 3. How Does `ContentTypeDelegatingMessageConverter` Work?

`org.springframework.amqp.support.converter.ContentTypeDelegatingMessageConverter` has been available since **Spring AMQP 1.4.2** and implements `MessageConverter`. It maintains a map:

```text
content-type string -> MessageConverter
```

Key APIs:

| API | Meaning |
| --- | --- |
| `new ContentTypeDelegatingMessageConverter()` | Creates a composite with **a `SimpleMessageConverter` fallback** |
| `new ContentTypeDelegatingMessageConverter(defaultConverter)` | Creates a composite with a custom fallback; pass `null` to enforce strict matching |
| `addDelegate("application/json", jsonConverter)` | Registers a converter for a specific content type |
| `setDelegates(map)` | Configures multiple delegates from a map |
| `removeDelegate(contentType)` | Removes a delegate |
| `getDelegates()` | Inspects current delegates |
| `fromMessage(message)` | Picks a delegate using the incoming message's content type |
| `toMessage(object, properties)` | Picks a delegate using the content type **already on the input properties**, then encodes |

By default, if `contentType` is missing or matches no delegate, the composite falls back to `SimpleMessageConverter`. That helps compatibility with legacy data yet can **mask producers sending the wrong format**.

### 3.1. Inbound Flow Diagram

```mermaid
flowchart TD
    A[Message received from RabbitMQ]
    CT[Read MessageProperties.contentType]
    M{Matching delegate exists?}
    J[JSON converter]
    X[XML converter]
    T[Text converter]
    B[Binary converter]
    F{Default converter exists?}
    DF[Default converter]
    E[Unsupported format error]
    O[Java payload]
    A --> CT --> M
    M -->|application/json| J --> O
    M -->|application/xml| X --> O
    M -->|text/plain| T --> O
    M -->|application/octet-stream| B --> O
    M -->|No match| F
    F -->|Yes| DF --> O
    F -->|No| E
```

Inside the composite, delegate lookup matches on the **`contentType` string**. When managing multiple MIME types, never assume mapping `"application/json"` automatically catches variants like `"application/json; charset=utf-8"` or `"application/vnd.company+json"`. **Test exact matching behavior in your version** or normalize/register the supported keys explicitly. The fact that a Jackson JSON converter accepts compatible subtypes does not turn **the composite's map** into a wildcard MIME router.

### 3.2. Delegates Can Update Metadata After Conversion

On the outbound path, the composite uses the initial `contentType` to **select a delegate**, while the delegate may **update `contentType`/encoding** to match what it actually produced.

For example:

1. Input `MessageProperties.contentType="application/json"`.
2. The composite picks `JacksonJsonMessageConverter`.
3. Jackson encodes the Java object into JSON and updates properties as needed.
4. `RabbitTemplate` sends the body along with the final properties.

Do not expect the composite to leave every supplied property 100% untouched if a delegate needs to adjust content metadata accordingly.

## 4. Choosing the Right Converter per Format

| Format | Suggested Converter | Points to Watch |
| --- | --- | --- |
| JSON | `JacksonJsonMessageConverter` (Spring AMQP 4.x) | JSON → DTO/Map requires controlling type mapping and schemas |
| XML | `JacksonXmlMessageConverter` (Spring AMQP 4.x) | Requires Jackson XML dependency and safe type-mapping config |
| Plain text | `SimpleMessageConverter` | `text/plain` typically decodes to `String`; watch charsets |
| Binary bytes | `SimpleMessageConverter` or custom converter | `application/octet-stream` typically returns `byte[]` |
| Other formats like Avro, Protobuf | Custom converter backed by proper schema/serializer | No auto-conversion merely from setting `contentType`; requires custom codec and schema registry/compatibility |

**Version differences:** starting in Spring AMQP 4.0, `JacksonJsonMessageConverter` and `JacksonXmlMessageConverter` built on **Jackson 3** are the new choices. On the Spring AMQP 3.x branch, the matching classes are `Jackson2JsonMessageConverter` and `Jackson2XmlMessageConverter` (Jackson 2). Never mix classes across different Jackson generations and dependencies.

### 4.1. What Does `SimpleMessageConverter` Do?

When receiving a message whose `contentType` starts with `text/`, the converter typically decodes bytes into `String` using `contentEncoding` or its default charset. For unrecognized content types, it normally returns `byte[]`.

When sending, it selects encoding based on the Java type (`String`, `byte[]`, etc.) and sets a matching `contentType`.

**Important warning:** `SimpleMessageConverter` also has a **Java deserialization** branch for `application/x-java-serialized-object`. Deserializing bytes produced by untrusted parties introduces security vulnerabilities. Production systems should prefer JSON/Protobuf/Avro with controlled DTOs or schemas, and tightly restrict allowed types if Java serialization must remain.

### 4.2. Jackson Converters Do Not Automatically Enforce Data Contracts

A JSON object can be syntactically valid yet violate the business schema:

```json
{"orderId":"","amount":-1}
```

`JacksonJsonMessageConverter` may still convert it into a Java object. **Validation and semantic checks** remain the application's responsibility:

- Ensure `orderId` is non-blank.
- Ensure amounts are positive with valid currency units.
- Ensure `schemaVersion` is supported.
- Prevent duplicate processing of the same `eventId`.

Never equate "deserialization succeeded" with "the message is valid for business logic."

## 5. Java Configuration for Multiple Formats

The examples below target **Spring AMQP 4.x** and Jackson 3 classes. The application requires compatible dependencies, including `spring-rabbit` and Jackson JSON/XML modules matching your Spring Boot/Spring AMQP version.

### 5.1. Creating the Composite Converter

```java
import org.springframework.amqp.support.converter.ContentTypeDelegatingMessageConverter;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.amqp.support.converter.JacksonXmlMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.amqp.support.converter.SimpleMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MultiFormatConverterConfig {

    @Bean("mixedConverter")
    ContentTypeDelegatingMessageConverter mixedConverter() {
        // Strict mode: prevent unknown messages from falling back to default Java deserialization.
        ContentTypeDelegatingMessageConverter converter =
                new ContentTypeDelegatingMessageConverter((MessageConverter) null);

        converter.addDelegate(
                "application/json", new JacksonJsonMessageConverter());

        converter.addDelegate(
                "application/xml", new JacksonXmlMessageConverter());

        converter.addDelegate(
                "text/plain", new SimpleMessageConverter());

        converter.addDelegate(
                "application/octet-stream", new SimpleMessageConverter());

        return converter;
    }
}
```

Strict mode (`defaultConverter = null`) means **there is no fallback for undeclared MIME types**. If the system must accept a new format, register its delegate before sending traffic. Depending on implementation/version, unrecognized content types trigger conversion errors; the application needs logging/error handling rather than infinite retries.

**Backward-compatible** example if you want to retain the default fallback behavior:

```java
ContentTypeDelegatingMessageConverter converter =
        new ContentTypeDelegatingMessageConverter();

converter.addDelegate("application/json", new JacksonJsonMessageConverter());
// Unregistered contentTypes will be handled by SimpleMessageConverter.
```

**Recommendation:** for untrusted data sources, do not let the fallback silently deserialize Java objects. Instead, use strict mode or a **controlled default converter** that returns bytes or quarantines messages; restrict allowed content types and payload sizes.

### 5.2. Wiring onto `RabbitTemplate`

When configuring `RabbitTemplate` explicitly:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.ContentTypeDelegatingMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class RabbitProducerConfig {

    @Bean
    RabbitTemplate rabbitTemplate(
            ConnectionFactory connectionFactory,
            ContentTypeDelegatingMessageConverter mixedConverter) {

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(mixedConverter);
        return template;
    }
}
```

If Spring Boot already supplies `RabbitTemplate`, customize it instead of creating extra beans. The goal is ensuring the producer uses **the right converter**, not proliferating `RabbitTemplate` beans.

### 5.3. Configuring the Listener Container

On the consumer side, `SimpleRabbitListenerContainerFactory` is configured so **the first conversion step** uses the composite:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.support.converter.ContentTypeDelegatingMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class RabbitConsumerConfig {

    @Bean("rabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            ContentTypeDelegatingMessageConverter mixedConverter) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(mixedConverter);
        factory.setDefaultRequeueRejected(false); // only when a DLQ plan is in place
        return factory;
    }
}
```

**Caution with `setDefaultRequeueRejected(false)`:** this deliberately prevents looping invalid messages, but should only be applied when a DLX/DLQ or dedicated error channel is configured. Without a DLX, rejecting without requeue can drop messages. Never treat this setting alone as "toggle on for instant reliability."

**Important:** configuring a converter on `RabbitTemplate` **does not automatically ensure every `@RabbitListener` uses the same converter**. Configure the actual listener factory or endpoint in use. When multiple factories exist, a listener can specify `containerFactory = "..."` or pick a converter bean with `messageConverter` where supported by the version.

## 6. Outbound: Set `contentType` **Before** Composite Conversion

This is the subtlest bug when using `ContentTypeDelegatingMessageConverter` on a producer.

### 6.1. Why `MessagePostProcessor` Is Not Always Suitable

Code that looks right at first glance:

```java
rabbitTemplate.convertAndSend(
        "integration.events",
        "event.created",
        orderEvent,
        message -> {
            message.getMessageProperties()
                   .setContentType("application/json");
            return message;
        });
```

In `convertAndSend(..., MessagePostProcessor)` overloads, `RabbitTemplate` **converts the object into a `Message` first**, and only afterward invokes the post-processor on the already-created message. When the composite needs `contentType` to **choose a converter upfront**, setting it inside the post-processor is **too late**.

Consequences:

- The composite already picked a fallback or another branch based on the initial content type.
- The post-processor relabels the content type as JSON while **the actual body may not be JSON**.
- The consumer selects Jackson because of the JSON header and fails to parse.

**Rule:** select the converter **before** conversion, or build `MessageProperties` with the desired content type and call `toMessage` before `RabbitTemplate.send(...)`.

### 6.2. Sending JSON Properly

```java
import java.util.Map;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.ContentTypeDelegatingMessageConverter;
import org.springframework.stereotype.Service;

@Service
class MixedEventPublisher {

    private final RabbitTemplate rabbitTemplate;
    private final ContentTypeDelegatingMessageConverter converter;

    MixedEventPublisher(
            RabbitTemplate rabbitTemplate,
            ContentTypeDelegatingMessageConverter converter) {
        this.rabbitTemplate = rabbitTemplate;
        this.converter = converter;
    }

    void publishJson(String orderId) {
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setMessageId("order-" + orderId);

        Map<String, Object> event =
                Map.of("eventType", "order.created", "orderId", orderId);

        Message outbound = converter.toMessage(event, props);
        rabbitTemplate.send("integration.events", "event.created", outbound);
    }
}
```

Here the converter sees `application/json` **before constructing the body**, so it picks Jackson. `RabbitTemplate.send(...)` receives a `Message` that already holds bytes and properties, and **does not invoke `convertAndSend` to convert the body again**.

Setting `messageId` aids tracing; in production, also include a unique, stable `eventId` and `schemaVersion` per the business contract.

### 6.3. Sending Text and Binary

```java
void publishText(
        RabbitTemplate rabbitTemplate,
        ContentTypeDelegatingMessageConverter converter) {

    MessageProperties props = new MessageProperties();
    props.setContentType("text/plain");
    props.setContentEncoding("UTF-8");

    Message outbound =
            converter.toMessage("System ready", props);

    rabbitTemplate.send("integration.events", "event.text", outbound);
}

void publishBinary(
        RabbitTemplate rabbitTemplate,
        ContentTypeDelegatingMessageConverter converter,
        byte[] data) {

    MessageProperties props = new MessageProperties();
    props.setContentType("application/octet-stream");

    Message outbound = converter.toMessage(data, props);

    rabbitTemplate.send("integration.events", "event.binary", outbound);
}
```

For binary payloads, `SimpleMessageConverter` takes `byte[]` and emits body bytes. If the payload is actually a PDF, `application/pdf` is a more accurate media type, though **you must register a delegate** or send a `Message` directly in strict setups while enforcing message size limits and storage policies.

### 6.4. Sending XML

```java
MessageProperties props = new MessageProperties();
props.setContentType("application/xml");

Message outbound =
        mixedConverter.toMessage(orderEvent, props);

rabbitTemplate.send("integration.events", "event.xml", outbound);
```

Here `JacksonXmlMessageConverter` requires `orderEvent` to be cleanly representable by Jackson XML and producer/consumer to agree on schema. Never assume XML automatically converts into any arbitrary DTO solely from the content type.

## 7. Inbound: Conversion Before the Listener Runs

With `@RabbitListener`, Spring AMQP typically has **two conversion layers**:

1. **AMQP message conversion:** `org.springframework.amqp.core.Message` carrying body bytes is converted into a Java payload by `MessageConverter`. `ContentTypeDelegatingMessageConverter` operates at this layer.
2. **Method argument conversion:** Spring Messaging adapts or binds that payload to the listener method's declared parameter type via `HandlerMethodArgumentResolver`/`ConversionService` when needed.

These two layers are distinct. A message with `contentType=application/json` can select the right Jackson converter yet still fail because the payload cannot bind to the parameter type or violates listener validation.

```mermaid
flowchart LR
    Q[(RabbitMQ queue)]
    AMQP[AMQP Message + properties]
    CT[ContentTypeDelegatingMessageConverter]
    PAYLOAD[Java payload: String, Map, byte array, DTO]
    ARG[Method argument conversion]
    LISTENER["@RabbitListener handler"]
    Q --> AMQP --> CT --> PAYLOAD --> ARG --> LISTENER
```

### 7.1. One Listener Handling Multiple Formats

For a queue carrying multiple formats, a listener can accept **the payload already converted by the converter**:

```java
import java.util.Map;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class MixedInboxConsumer {

    @RabbitListener(
            queues = "integration.inbox",
            containerFactory = "rabbitListenerContainerFactory")
    void handle(Object payload) {
        if (payload instanceof String text) {
            handleText(text);
        } else if (payload instanceof byte[] bytes) {
            handleBinary(bytes);
        } else if (payload instanceof Map<?, ?> map) {
            handleMap(map);
        } else {
            handleTypedEvent(payload);
        }
    }

    private void handleText(String text) { /* ... */ }
    private void handleBinary(byte[] bytes) { /* ... */ }
    private void handleMap(Map<?, ?> map) { /* ... */ }
    private void handleTypedEvent(Object event) { /* ... */ }
}
```

**This example illustrates payload dispatch logic.** The actual Java type returned by Jackson depends on type headers, class mappers, schemas, and listener type inference. For untrusted inputs, **never allow producers to arbitrarily dictate instantiated Java classes** via `__TypeId__`. Use controlled DTOs/schemas, aliases/type mappers with allowlisted classes, and validation.

If you need to inspect `contentType` even before decoding, you can accept raw `org.springframework.amqp.core.Message` in an ingress listener, validate against an allowed MIME list, and **call `converter.fromMessage(raw)` explicitly**. When doing so, avoid running automatic conversion a second time or losing metadata needed for logging.

### 7.2. Dedicated Listeners and Queues

Often you do not need one `Object` listener with many branches. If the publisher sets routing keys:

```text
exchange integration.events
    |-- routing key event.json --> integration.json.q
    |-- routing key event.xml  --> integration.xml.q
    |-- routing key event.text --> integration.text.q
```

Each listener can then declare a concrete parameter (`OrderEvent`, `String`, etc.) and an appropriate converter. This makes it easy to apply separate SLOs, retries, DLQs, and resource limits per data format.

**Note:** registering multiple `@RabbitListener` methods on the same queue does not mean each method receives only its matching format. They act as **competing consumers**; a message may be delivered to a listener that cannot handle its format. Use a single ingress consumer or route to dedicated queues from the exchange.

### 7.3. `messageConverter` on `@RabbitListener`

Supported Spring AMQP versions let you specify a converter bean directly on the listener:

```java
@RabbitListener(
        queues = "integration.inbox",
        messageConverter = "mixedConverter")
public void receive(Object event) {
    // Payload has passed through this endpoint's converter.
}
```

This avoids changing the shared converter across the entire listener container, fitting cases where only one endpoint handles multiple formats. When combining a custom `containerFactory` with `messageConverter`, check the precedence rules for your Spring AMQP version so the two settings do not conflict.

### 7.4. Request/Reply and `replyContentType`

When a listener method **returns an object** for Spring AMQP to send as a reply, the composite also needs to know **the desired content type of the reply**. `@RabbitListener` supports `replyContentType`:

```java
@RabbitListener(
        queues = "rpc.requests",
        messageConverter = "mixedConverter",
        replyContentType = "application/json")
public OrderReply handle(OrderRequest request) {
    return new OrderReply(request.orderId(), "ACCEPTED");
}
```

This assumes `OrderRequest` and `OrderReply` are defined DTOs, the converter supports JSON, and request/reply infrastructure is configured.

`replyContentType` feeds into the composite so it **picks the right outbound delegate**. The listener's `converterWinsContentType` attribute governs whether the content type produced by the delegate takes precedence or gets overridden by the configured reply value; when returning a `String` already containing JSON, this is a common spot where an unwanted `text/plain` header can appear.

These attributes do not replace managing `replyTo`, correlation, reply timeouts, and RPC idempotency.

## 8. A MIME Type Is Not a Complete "API Contract"

`ContentTypeDelegatingMessageConverter` selects **a byte-representation codec**, not schema versions or business semantics. Two messages both marked `application/json` can have completely different schemas:

```json
{"orderId":"O-100","amount":75000}
```

and:

```json
{"id":"O-100","total":{"value":75000,"currency":"VND"}}
```

Both are valid JSON, yet they may not deserialize into the same DTO or carry identical meanings.

Therefore, also standardize:

- **`eventType`**: `order.created`, `order.cancelled`, etc.
- **`schemaVersion`**: business payload version.
- **`eventId`/`messageId`**: identifiers for tracing and deduplication.
- **Charset**: e.g., UTF-8 for text/JSON.
- **Type mapping**: approved aliases/DTOs, rather than trusting arbitrary Java class names sent by external producers.
- **Schema validation**: required fields, value bounds, payload size, and backward compatibility.

### 8.1. `application/*+json` and Vendor Media Types

A producer might send:

```text
application/vnd.rental.order+json
application/json; charset=utf-8
application/cloudevents+json
```

A Jackson JSON converter can support several JSON-compatible MIME types, yet **the composite's dispatch table must be configured to route those keys to Jackson**.

To support a fixed vendor type:

```java
ContentTypeDelegatingMessageConverter converter =
        new ContentTypeDelegatingMessageConverter((MessageConverter) null);

MessageConverter json = new JacksonJsonMessageConverter();

converter.addDelegate("application/json", json);
converter.addDelegate("application/vnd.rental.order+json", json);
```

If producers include charset parameters, adopt a **content-type normalization policy and test with real payloads**. Never claim the composite automatically matches `*+json` wildcards. For large numbers of formats, you may need an adapter/custom converter that normalizes via `MimeType` and checks an allowlist before choosing a delegate, instead of registering hundreds of unmanaged strings.

### 8.2. Never Trust Data Based Solely on Format Name

Even `contentType=application/json` can carry invalid syntax, wrong encoding, or maliciously oversized payloads. Enforce:

- Limits on body size, element counts, and nesting depth.
- Charset validation and malformed-data detection.
- Allowed content types per producer.
- Schema validation, JSON parser constraints, and XML parser hardening.
- Permissions per vhost, exchange, routing key, and producer authentication.
- Prevention of untrusted inputs triggering **Java deserialization**.

When using XML, harden the parser (for instance, disabling external entities/XXE where applicable), test the library behavior, and disallow unnecessary polymorphic extensions.

## 9. Handling Conversion Errors, ACKs, Retries, and Dead-Lettering

### 9.1. Errors Can Happen Before the Listener Method Is Called

Suppose a message carries `contentType=application/json` with body:

```text
{orderId: O-100, missing quote}
```

Jackson may throw `MessageConversionException`. When the converter runs inside the listener container, **the business handler may never be invoked**. Putting a `try/catch` solely inside `@RabbitListener` is not guaranteed to catch errors from the preceding conversion step.

Build handling at the listener/error-handler infrastructure level for cases like:

- Disallowed content types.
- Unparseable JSON/XML.
- Type headers pointing to disallowed or non-existent classes.
- Payloads that cannot bind to the listener parameter.
- Failed validation.

### 9.2. Never Retry Unrecoverable Format Errors Infinitely

An unparseable message will usually **keep failing to parse** on every redelivery unless code or schema changes. Infinite immediate retries create a **poison message loop**, burning CPU, connections/channels, and blocking valid messages.

Baseline strategy:

| Error Type | Recommended Response |
| --- | --- |
| JSON/XML syntax error, unsupported MIME | Classify as permanent error; reject without requeue or route to quarantine/DLQ |
| Missing `schemaVersion` or invalid type mapping | Log `eventId`/`contentType`/`schemaVersion`; route to DLQ for analysis |
| DB/HTTP dependency timeout | Bounded retry with backoff, eventually DLQ if threshold exceeded |
| Valid message rejected by business rule | Record business error code; do not retry like a network glitch |
| Buggy new converter deployment | Consider pausing consumption/rolling back, then replaying from DLQ in a controlled manner |

Spring AMQP offers error handlers and `ConditionalRejectingErrorHandler` to classify certain fatal listener exceptions; exact behavior depends on container settings, retry advice, and version. Always **test** to confirm failed messages actually enter the DLQ rather than being silently dropped.

### 9.3. DLQ Topology and Payload Immutability

Recommended error flow:

```mermaid
flowchart LR
    P[Producer]
    X{{integration.events}}
    Q[(integration.inbox)]
    C[Converter + @RabbitListener]
    DLX{{integration.dlx}}
    DLQ[(integration.dlq)]
    P --> X --> Q --> C
    C -->|ACK on success| OK[Done]
    C -->|Reject/NACK without requeue per policy| DLX --> DLQ
```

A DLQ typically retains body/properties and adds broker dead-letter metadata to aid analysis. Still, how reliably messages reach a DLQ depends on queue type, dead-letter configuration, permissions, and broker state. Never equate "a DLQ exists" with "every failed message is guaranteed to be durably stored."

When replaying from a DLQ after fixing a converter:

1. Inspect format, schema, and the original root cause.
2. Preserve **`eventId`** to protect idempotency.
3. Verify `contentType`/`contentEncoding` match the actual body.
4. Replay with rate limits and watch repeat-error counts.
5. Never purge the entire DLQ before reconciling.

### 9.4. Converters Do Not Replace ACKs and Publisher Confirms

`ContentTypeDelegatingMessageConverter` only encodes/decodes bodies; the following remain independent:

- `RabbitTemplate` publishes using exchanges, routing keys, and bindings.
- Publisher confirms/returns detect cases where the broker has not confirmed or a message is unroutable.
- Listener ACK/NACK settles delivery outcomes on success/failure.
- Retries/backoff, dead-lettering, and idempotency handle redeliveries.
- Transactional outbox bridges the gap between DB commits and publishing.
- Queue depth/age metrics, conversion failures, and DLQ counts demonstrate whether the service operates reliably.

If a Java object converts cleanly yet publishing is unconfirmed, address the send failure. If publishing is confirmed yet the consumer cannot decode it, that is a **schema/content contract** bug, not a TCP issue.

## 10. Operational Observability and Diagnostics

Add metrics and structured logs around the conversion path:

| Signal | Meaning |
| --- | --- |
| `message_conversion_success_total{contentType, direction}` | Count of successful encodes/decodes per format |
| `message_conversion_failure_total{contentType, cause}` | Unknown MIME, parse errors, type mapping, or schema failures |
| `unknown_content_type_total` | Producer emitted an unapproved format |
| `message_body_size_bytes` | Oversized or anomalous payloads by format |
| `queue_ready`, `queue_unacked`, `queue_age` | Backlog/consumer bottlenecks beyond just conversion |
| `dlq_messages_total`, `redelivery_count` | Poison messages or infinite retry loops |
| `publish_confirm_latency`, `publisher_returns` | Broker acceptance and routability health |

These metric names are **suggestions**, not claims that Spring AMQP emits those exact names out of the box. Use Micrometer/Observation or custom application interceptors to record them.

Error logs should include `messageId`, `correlationId`, `eventType`, `schemaVersion`, `contentType`, queue/routing key, and **error code**, while **never dumping sensitive bodies** (PII, tokens, file contents). Keep metric label cardinality bounded: never use `messageId` as a metric tag.

### 10.1. Common Failure Scenarios Table

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| JSON payload arrives at listener as `byte[]` | Composite did not pick JSON delegate, MIME mismatch | Log actual `getContentType()`, inspect `getDelegates()` |
| `convertAndSend` sends body in wrong format | Producer only set content type inside post-processor after conversion | Build `MessageProperties` before `toMessage` or pick converter directly |
| Jackson JSON active yet object type fails | Wrong `__TypeId__`, untrusted type, DTO/schema mismatch | Inspect type mapper, inferred type, and producer–consumer contract |
| XML payload fails to parse | Missing Jackson XML, schema mismatch, missing type hint | Check dependencies, XML mapper, and trusted packages |
| Text turns into garbled characters | Mismatched `contentEncoding`/charset | Standardize UTF-8 and test Unicode strings |
| New MIME handled as raw bytes | Default `SimpleMessageConverter` active or missing delegate | Register MIME or enable strict mode |
| Listener inactive yet queue holds messages | Pre-handler conversion failure, exception retrying endlessly | Check container logs, redeliveries, and DLQ |
| `application/json` content still fails parsing | Producer sent wrong content type or non-JSON body | Compare input bytes with converter output |
| RPC reply returns wrong `contentType` | `replyContentType` unset or overridden by converter | Inspect listener config and reply headers |
| Failed messages missing from DLQ | Missing DLX/binding/permissions or unexpected reject policy | Inspect topology, `defaultRequeueRejected`, and error handler |

## 11. Step-by-Step Practice

### Exercise A — Testing the Converter Without a Broker

The goal is proving the composite chooses the right delegate and performs round-trip conversion.

```java
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.ContentTypeDelegatingMessageConverter;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.amqp.support.converter.SimpleMessageConverter;
import static org.junit.jupiter.api.Assertions.*;

class MultiFormatConverterTest {

    @Test
    void jsonAndTextUseDifferentConverters() {
        var converter =
                new ContentTypeDelegatingMessageConverter(
                        (org.springframework.amqp.support.converter.MessageConverter) null);

        converter.addDelegate(
                "application/json", new JacksonJsonMessageConverter());
        converter.addDelegate(
                "text/plain", new SimpleMessageConverter());

        MessageProperties jsonProps = new MessageProperties();
        jsonProps.setContentType("application/json");
        Message json = converter.toMessage(
                Map.of("orderId", "O-100"), jsonProps);

        assertEquals("application/json",
                json.getMessageProperties().getContentType());
        assertNotNull(converter.fromMessage(json));

        MessageProperties textProps = new MessageProperties();
        textProps.setContentType("text/plain");
        Message text = converter.toMessage("hello", textProps);

        assertEquals("hello", converter.fromMessage(text));
    }
}
```

This test checks wiring behavior, not production schema/type mappings. If Jackson resolves a DTO instead of `Map` based on type headers and type mappers, adjust assertions to match your system's contract.

**Extension:** test `application/xml`, `application/octet-stream`, an unsupported MIME type, `application/json; charset=utf-8`, and `application/vnd.rental.order+json`. Record which formats match a delegate and which are rejected.

### Exercise B — Producer Sending Multiple Formats Through One Exchange

1. Create a topic or direct exchange `integration.events`.
2. Create queue `integration.inbox` and bind the routing keys you want to receive.
3. Build `mixedConverter` with JSON/text/binary; add XML only if the dependency and DTO are prepared.
4. Publish a JSON message by setting `MessageProperties` **before** calling `converter.toMessage`.
5. Publish text and `byte[]` with matching MIME types.
6. Inspect body and content type in the RabbitMQ Management UI or debug logs.
7. Intentionally call `convertAndSend` and set content type inside a post-processor; analyze why the wire format can go wrong.

### Exercise C — Consumer Handling Mixed Formats and Errors

1. Wire the converter onto `SimpleRabbitListenerContainerFactory`.
2. Configure an `@RabbitListener` accepting multi-format payloads or accepting raw `Message` and converting via an allowlist.
3. Send valid JSON, UTF-8 text, and a message with `contentType=application/json` whose body is invalid.
4. Observe the pre-handler failure and inspect `MessageConversionException` and the error handler.
5. Configure DLX/DLQ and non-requeuing rejection per your verified strategy.
6. Inspect the failed message in the DLQ, fix the root cause, and perform a rate-limited replay.

### Exercise D — Multi-Format Migration

A legacy system emits XML while a new service transitions to JSON:

1. Document both schemas and payload versions.
2. Register both `application/xml` and `application/json` in the composite.
3. Run the updated consumer handling both side by side and log conversions by format.
4. Gradually shift producers to JSON; monitor XML/JSON ratios and schema errors.
5. Remove the XML delegate only after zero XML messages remain in backlogs/DLQs and legacy producers are decommissioned.
6. Define rollback: if the JSON producer fails, can it revert to XML while the consumer stays compatible?

**Lesson learned:** a delegating converter assists incremental **wire-format transitions**, yet it cannot handle **business schema evolution** for you without explicit contracts and migration planning.

## 12. Production Design Checklist

Before taking a multi-format messaging system to production:

1. **Contract:** Which `contentType` values does each event type use? Are `schemaVersion` and charset standardized?
2. **Routing:** Do multiple formats truly need the same queue, or should queues be separated via exchanges/bindings?
3. **Outbound:** Does the producer set `contentType` before `toMessage`, or is it attaching labels post-conversion?
4. **Inbound:** Do `RabbitTemplate` and listener factories/endpoints use the right converter? Are both conversion layers accounted for?
5. **Security:** Are Java deserialization, type headers, Jackson trusted packages, and XML parsing hardened?
6. **Fail-fast:** Are unsupported MIME types blocked or quarantined? Could any fallback silently return `byte[]` and corrupt business logic?
7. **Reliability:** Have publisher confirms/returns, ACK/NACK, bounded retries, DLX/DLQ, and idempotency been tested with malformed payloads?
8. **Versioning:** Are Spring AMQP/Jackson versions pinned, and have `Jackson2*` ↔ `Jackson*` changes been checked if upgrading 3.x to 4.x?
9. **Observability:** Are conversion error metrics tracked by MIME/schema, with payload size limits and `correlationId` in logs?
10. **Rollout:** Can you support old/new formats concurrently, reconcile backlogs/DLQs, and roll back if the new producer emits errors?

## 13. Self-Check Questions

1. Does `ContentTypeDelegatingMessageConverter` pick a delegate based on routing key, Java class, or `MessageProperties.contentType`?
2. Why can a `MessagePostProcessor` inside `convertAndSend` be too late to choose the JSON converter?
3. When should you use the `SimpleMessageConverter` fallback constructor vs. strict mode?
4. Does `application/vnd.rental.order+json` automatically match the `application/json` key in the composite?
5. How does `contentEncoding` differ from `contentType`? If Vietnamese text renders as garbled characters, what should you inspect?
6. Why must the `__TypeId__` header be governed separately from MIME format?
7. What are the pros and cons of one listener taking `Object` vs. separate queues/listeners per event type?
8. If malformed JSON makes the converter throw before `@RabbitListener` executes, is a `try/catch` inside the listener sufficient?
9. Why can a message land in a DLQ even after the producer received a successful publisher confirm?
10. During an XML → JSON migration, what must you verify before removing the XML delegate?

## 14. Takeaways

**`ContentTypeDelegatingMessageConverter` is an application-layer converter router:** it reads **`MessageProperties.contentType`** and delegates encoding/decoding to the corresponding registered `MessageConverter`. An application can handle JSON, XML, text, and binary within the same Spring AMQP module.

However, **MIME routing is not business routing**: exchanges, queues, and bindings still decide where messages travel; `contentType` only guides how the body is decoded. On the outbound path, **set `contentType` before the composite builds the `Message`**. On the inbound path, understand `@RabbitListener`'s two conversion layers and restrict allowed classes and schemas. For production, prefer controlled fallbacks, never allow Java deserialization from untrusted sources, and avoid infinite retries on malformed payloads.

Combine message conversion with publisher confirms/returns, ACKs, retries/DLQ, idempotency, transactional outbox, and metrics so your RabbitMQ/Spring AMQP system handles asynchronous workflows **in the right format, with accurate business logic, and full visibility when errors occur**.

### Official References

- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): `SimpleMessageConverter`, Jackson JSON/XML, `ContentTypeDelegatingMessageConverter`, and Java deserialization.
- [Spring AMQP — `ContentTypeDelegatingMessageConverter` Javadoc](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/support/converter/ContentTypeDelegatingMessageConverter.html): constructors, fallback, `addDelegate`, and `toMessage`/`fromMessage`.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): two-stage conversion and listener converter configuration.
- [Spring AMQP — Reply ContentType](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply-content-type.html): `replyContentType` and `converterWinsContentType` when replying with a delegating converter.
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `RabbitTemplate`, `send`, `convertAndSend`, and message post-processing.
- [Spring AMQP 4.0 — Message Converters](https://docs.spring.io/spring-amqp/reference/4.0/amqp/message-converters.html): differences between `JacksonJsonMessageConverter`/`JacksonXmlMessageConverter` and the Jackson 2 generation.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): routing rejected/expired messages to DLX/DLQ.
