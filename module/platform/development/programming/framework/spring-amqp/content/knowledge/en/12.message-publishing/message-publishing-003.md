# MessagePostProcessor and Adding Properties Before Sending

A message does not consist of only a **body**. When an application publishes an `orders.created` event through RabbitMQ, consumers often need an event identifier, a request correlation ID, a schema version, an event type, or an expiration time. In **Spring AMQP**, `MessagePostProcessor` lets you add or modify such metadata **after the object is converted into a message and before it is published**.

This lesson belongs to the **Message Publishing** chapter of the **SPRING_AMQP** module. We will use `RabbitTemplate`, `convertAndSend()`, `send()`, `MessageProperties`, and `MessagePostProcessor` within a concrete exchange–queue–binding topology. We will also distinguish application metadata from RabbitMQ mechanisms such as publisher confirms, consumer acknowledgements, retries, dead-lettering, transactions, and observability to build reliable asynchronous processing.

## 1. Where does MessagePostProcessor sit in the publishing pipeline?

With `RabbitTemplate.convertAndSend(exchange, routingKey, object, processor)`, the general sequence is:

```mermaid
flowchart LR
    A["Java DTO"] --> B["MessageConverter.toMessage"]
    B --> C["Message: body byte[] + properties"]
    C --> D["Optional MessagePostProcessor"]
    D --> E["Before-publish processors on RabbitTemplate, if any"]
    E --> F["RabbitMQ exchange"]
    F -->|"routing key + binding"| G[("Queue")]
    G --> H["@RabbitListener"]
```

`MessagePostProcessor` is an interface in package `org.springframework.amqp.core` with a single method:

```java
@FunctionalInterface
public interface MessagePostProcessor {
    Message postProcessMessage(Message message) throws AmqpException;
}
```

The snippet above is an **abbreviated signature** for illustration; import the interface from Spring AMQP when coding. The method receives an `org.springframework.amqp.core.Message` already holding `byte[]` and `MessageProperties`, and returns the message to be sent. The standard usage is to add properties and **`return message;`**.

| Stage | Processing component | What happens |
| --- | --- | --- |
| Before conversion | Producer code | Creates DTO and decides `eventId`, `schemaVersion`, and routing key |
| Conversion | `MessageConverter` | Serializes the object to bytes and sets format metadata |
| After conversion | **`MessagePostProcessor`** passed to `convertAndSend` | Adds `messageId`, `correlationId`, `type`, headers, expiration, etc. |
| Right before publish | **Before-publish post-processors** registered on the template (if any) | Shared handling across publishes, such as controlled metadata injection/transformation |
| At the broker | RabbitMQ exchange and bindings | Decides destination queues; does not run Java `MessagePostProcessor` |
| After delivery | Converter / listener / error handler | Deserializes, validates payload, runs business logic, and acks/rejects |

**`MessagePostProcessor` runs inside the producer process**, not as a consumer, broker plugin, or routing step. Modifying `MessageProperties` can affect how a consumer interprets the message, but **the exchange still routes primarily by exchange, routing key, and bindings**. You cannot turn a `DirectExchange` into a fanout exchange just by adding an `eventType` header.

## 2. Distinguishing body, properties, and headers

A message is typically modeled as follows:

```text
AMQP Message
├── body: byte[]                  <- JSON, text, protobuf, etc.
└── MessageProperties
    ├── contentType               <- "application/json"
    ├── contentEncoding           <- "UTF-8"
    ├── deliveryMode              <- PERSISTENT / NON_PERSISTENT
    ├── messageId                 <- Event/message ID
    ├── correlationId             <- Processing-flow correlation ID
    ├── type                      <- Event type per contract
    ├── timestamp                 <- Timestamp supplied by publisher
    ├── expiration                <- Message TTL (milliseconds as a string)
    └── headers                   <- schemaVersion, tenantId, eventSource...
```

| Property | Meaning | What must **not** be assumed |
| --- | --- | --- |
| `messageId` | Message identifier, useful for logging and application idempotency | Broker does not automatically deduplicate messages by ID by default |
| `correlationId` | Associates a message with a request or workflow | Does not automatically enable distributed tracing or publisher confirms |
| `type` | Describes the message type, e.g., `orders.created` | Does not select a routing key or queue by itself |
| `contentType` / `contentEncoding` | Describes how to interpret the bytes | Does not turn a malformed body into valid JSON |
| `deliveryMode` | Requests message persistence mode | Does not replace durable queues, confirms, or replication |
| `expiration` | Per-message TTL, as a string representing milliseconds | Not a guaranteed minimum delay before a consumer receives the message |
| `priority` | Priority level if supported by queue type and configuration | Does not guarantee strict priority in every queue |
| `headers` | Business/technical key–value metadata | Does not automatically validate data or secure the message |

**Application headers** are key–value pairs you define, such as `schemaVersion=1`. They are distinct from standard AMQP properties like `messageId` or `correlationId`. Headers used by RabbitMQ or Spring for retries, dead-lettering, and conversion (for example, `x-death`, `x-delivery-count`, or type-mapping headers) should be handled according to protocol rules and not arbitrarily overwritten.

## 3. Preparing Spring Boot and topology for practice

The application uses the dependency managed by the Spring Boot parent/BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Example local configuration in `application-local.yml`, assuming the broker already has the corresponding user and virtual host:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app_local
    password: local-demo-only
    virtual-host: orders_local
```

These are **illustrative credentials** for local/test RabbitMQ only. Production environments require proper secret management, TLS where appropriate, and least-privilege permissions on the virtual host.

To clearly observe which queue receives the message, declare a `DirectExchange`, a queue, and a binding:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderPublishTopology {
    public static final String EXCHANGE = "orders.publish.events";
    public static final String KEY = "orders.created";
    public static final String QUEUE = "orders.publish.created";

    @Bean
    DirectExchange ordersPublishExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersPublishQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersPublishBinding(Queue ordersPublishQueue,
                                 DirectExchange ordersPublishExchange) {
        return BindingBuilder.bind(ordersPublishQueue)
                .to(ordersPublishExchange)
                .with(KEY);
    }
}
```

Spring Boot can auto-configure `RabbitAdmin` to declare these topology beans on the broker once connected with sufficient permissions. Check RabbitMQ Management before publishing; **creating a Java `Queue` bean does not mean the queue already exists on the broker**.

## 4. convertAndSend() with a per-message MessagePostProcessor

### 4.1. Sending a JSON DTO

Suppose the producer emits an event:

```java
public record OrderCreatedEvent(
        String eventId,
        String orderId,
        String occurredAt,
        int schemaVersion
) {}
```

If using **Spring AMQP 3.x and Jackson 2**, you can declare the converter:

```java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitJsonConverterConfig {
    @Bean
    MessageConverter rabbitJsonConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
```

Newer Spring AMQP releases may use **Jackson 3** converter APIs (such as `JacksonJsonMessageConverter`). Choose the class matching your **actual Spring Boot/Spring AMQP version**, ensure the JSON dependency is present, and ensure the converter is used on both producer and consumer. The example does not imply that the default `SimpleMessageConverter` will automatically serialize a Java record to JSON.

The producer adds metadata using a `MessagePostProcessor` lambda:

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(OrderCreatedEvent event, String requestId) {
        rabbitTemplate.convertAndSend(
                OrderPublishTopology.EXCHANGE,
                OrderPublishTopology.KEY,
                event,
                message -> {
                    var properties = message.getMessageProperties();
                    properties.setMessageId(event.eventId());
                    properties.setCorrelationId(requestId);
                    properties.setType("orders.created");
                    properties.setHeader("eventType", "orders.created");
                    properties.setHeader("schemaVersion", event.schemaVersion());
                    properties.setHeader("sourceService", "order-service");
                    properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

Suppose `event` has the following data:

```json
{
  "eventId": "f037cb75-c4ce-40aa-9baa-96ca09447cfb",
  "orderId": "ORD-1001",
  "occurredAt": "2026-11-26T02:00:00Z",
  "schemaVersion": 1
}
```

With a properly working JSON converter, the converted body is JSON and `contentType` is typically `application/json`. The lambda **does not need to re-serialize the body**: it attaches metadata to the `Message` already built by the converter.

Notes:

- `eventId` should be generated **once for the business event** and kept stable if the application has to resend. Do not generate a new UUID on every retry callback if the goal is duplicate prevention.
- `requestId` helps correlate logs, though it is not automatically a standard trace context; if your application uses Micrometer tracing, follow its propagation mechanism instead of overwriting tracing headers manually.
- `setDeliveryMode(PERSISTENT)` requests durable storage; it does **not** by itself guarantee message survival against every failure and does **not** replace publisher confirms.
- `schemaVersion` in headers helps consumers pick the right payload-reading rules; schema evolution still requires a compatibility policy.
- This MPP runs **only on sends going through this overload**. If another producer calls `convertAndSend` without an MPP, the extra headers will not appear automatically.

### 4.2. Avoiding accidental changes to contentType

Suppose the JSON converter sets `contentType=application/json`. If an MPP later changes it to `text/plain` without changing the body, the consumer may pick the wrong converter or fail to decode. Similarly, do not set `contentEncoding=UTF-8` when the actual body is another binary format.

**Rule:** The converter is responsible for bytes and format metadata; the MPP adds **business metadata**. Only modify `contentType`, `contentEncoding`, body, or type-mapping headers when you intentionally redesign the wire format contract and test both producer and consumer.

## 5. Using send() with a pre-built Message

`RabbitTemplate.send(exchange, routingKey, Message)` accepts a complete **`org.springframework.amqp.core.Message`**. There is no `MessageConverter.toMessage(object)` step as in `convertAndSend`. When you already have JSON bytes from a serializer, you can set properties directly:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public void publishRaw(RabbitTemplate template, String json, String eventId) {
    MessageProperties properties = new MessageProperties();
    properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
    properties.setContentEncoding(StandardCharsets.UTF_8.name());
    properties.setMessageId(eventId);
    properties.setHeader("schemaVersion", 1);
    properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

    Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8),
            properties
    );
    template.send(OrderPublishTopology.EXCHANGE, OrderPublishTopology.KEY, message);
}
```

With `send()`, metadata setup can happen before calling the template. If you want to **reuse a `MessagePostProcessor`**, you can invoke it directly:

```java
import org.springframework.amqp.core.MessagePostProcessor;

MessagePostProcessor addSource = message -> {
    message.getMessageProperties().setHeader("sourceService", "order-service");
    return message;
};

Message preparedMessage = addSource.postProcessMessage(message);
rabbitTemplate.send(
        OrderPublishTopology.EXCHANGE,
        OrderPublishTopology.KEY,
        preparedMessage);
```

The second snippet is an **illustrative code fragment**, assuming `message` and `rabbitTemplate` are already in scope. Do not call `send(..., Message)` expecting it to automatically run a separate MPP if the overload you call takes no MPP argument; process the message beforehand or use a template-wide processor.

### How does a per-message MessagePostProcessor differ from a global processor?

`RabbitTemplate` also supports **before-publish post-processors** configured on the template to run across many publish operations, including flows sending a pre-built `Message`. This fits shared metadata or cross-cutting processing, with a few boundaries:

| Configuration style | Scope | Pros | Caveats |
| --- | --- | --- | --- |
| Pass MPP directly to `convertAndSend(..., processor)` | **Single send** | Clear which properties belong to which event | Must be passed at each call site needing metadata |
| Process message before `send(..., Message)` | **One specific message** | Full control over body/properties | Application is responsible for keeping bytes and format valid |
| Register before-publish processors on `RabbitTemplate` | **All publishes using that template** | Applies shared rules, reduces duplication | Must consider processor order, avoid overwriting headers, and preserve existing config |

Some Spring AMQP versions provide `setBeforePublishPostProcessors(...)` and corresponding add operations. When managing `RabbitTemplate` yourself, check the API for your exact version; avoid calling `set...` just to add one processor and accidentally replacing processors already registered by the framework or other code.

**Scope is only the current template:** if there are multiple `RabbitTemplate` beans, producers using raw client APIs, or another application publishing messages, a processor on template A will not automatically apply to them.

## 6. Special properties: expiration, priority, and correlation

### 6.1. Per-message TTL

`MessageProperties.setExpiration(String)` takes **milliseconds as a string**, for example `"30000"` for 30 seconds:

```java
rabbitTemplate.convertAndSend(
        OrderPublishTopology.EXCHANGE,
        OrderPublishTopology.KEY,
        event,
        message -> {
            message.getMessageProperties().setExpiration("30000");
            return message;
        });
```

RabbitMQ can apply TTL per message or per queue/policy. Expired messages can be discarded or dead-lettered if a suitable DLX is configured. **TTL is not a mechanism for delaying message delivery by exactly 30 seconds** and does not promise a message will always be consumed before expiring. With mixed TTLs and queue structures, when a message is actually evicted also depends on how the queue handles expiration.

### 6.2. Priority only matters when the queue supports it

```java
message.getMessageProperties().setPriority(5);
```

Priority requires queue support and corresponding configuration, such as `x-max-priority` on a classic queue in a supported RabbitMQ version. **Do not assume** quorum or stream queues support classic queue priority mechanics, or that priority makes a message overtake messages already delivered to consumers.

### 6.3. Correlation ID is application metadata

`correlationId` in AMQP properties usually links a message to a workflow or request. Meanwhile, Spring Rabbit's **`CorrelationData`** links a publisher confirm/return callback to a publish call through the template mechanism. Both concepts can share the same value for observability, but they **are not automatically identical and do not populate each other**.

| Value | Where used | Question answered |
| --- | --- | --- |
| `messageId` | In AMQP message properties | "What is this message/event?" |
| `correlationId` | In AMQP message properties | "Which request/workflow does this message relate to?" |
| `CorrelationData` | Spring Rabbit object on the producer side when using confirms | "Which publish call did the broker confirm?" |
| `traceId`/tracing context | Configured observability system | "Which operations belong to the same trace?" |

Do not write business logic assuming that **having a `correlationId` means the publisher confirm succeeded**. Publish confirmation must be configured and its result observed through its own mechanism.

## 7. How does a consumer read properties?

To verify the added metadata, a demo consumer can receive the **raw message**:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderMetadataConsumer {
    private static final Logger log =
            LoggerFactory.getLogger(OrderMetadataConsumer.class);

    @RabbitListener(queues = OrderPublishTopology.QUEUE)
    public void consume(Message message) {
        var properties = message.getMessageProperties();
        Object schemaVersion = properties.getHeaders().get("schemaVersion");

        log.info(
                "eventId={}, type={}, correlationId={}, schemaVersion={}, contentType={}, bodyBytes={}",
                properties.getMessageId(),
                properties.getType(),
                properties.getCorrelationId(),
                schemaVersion,
                properties.getContentType(),
                message.getBody().length);

        // Parse/validate payload here according to contentType and schemaVersion.
        // Do not log entire payloads that may contain personal data.
    }
}
```

The listener receives `org.springframework.amqp.core.Message` to inspect `MessageProperties`. If you want to receive `OrderCreatedEvent` directly, configure a converter on the consumer side and ensure a compatible JSON contract. Some consumers also read headers in listener methods via `@Header`, but you should not assume optional headers are always present; provide explicit validation and default policies.

Example valid log output:

```text
eventId=f037cb75-c4ce-40aa-9baa-96ca09447cfb,
type=orders.created, correlationId=req-20261126-001,
schemaVersion=1, contentType=application/json, bodyBytes=143
```

**Body size is only an example**; actual size varies by converter and field values. If the producer uses raw `send()`, the consumer still reads the same properties when they are set on the `Message`.

### Be careful with broker-added headers

When a message is retried or dead-lettered, the broker can add metadata such as `x-death` or redelivery-related headers. Those headers are **different from metadata attached by the producer before sending**. Do not manually fabricate `x-death` to "pretend" a message was dead-lettered; consumers should only interpret these headers per RabbitMQ specification while maintaining independent idempotency.

## 8. Common mistakes when using MessagePostProcessor

| Symptom | Typical cause | How to resolve |
| --- | --- | --- |
| `NullPointerException`/message not published | Processor returns `null` or corrupts the message | Always return a valid `Message`; check processor logic |
| JSON DTO treated as plain text by consumer | MPP overwrote `contentType` set by converter | Keep format metadata consistent with the body |
| Consumer sees stale headers from a previous publish | Reusing a shared `Message`/properties mutated unsafely across sends | Create message/properties per publish; never share mutable state carelessly |
| Multiple retries have different `messageId`s | Generating a new ID inside the MPP on every call | Generate `eventId` once in business logic; reuse it for the same event |
| Added `expiration=30` but no 30s delay observed | TTL value is interpreted as **30 milliseconds**, not 30 seconds | Use `"30000"`; do not rely on TTL as a guaranteed delay |
| Message has priority but is not processed in expected order | Queue does not support priority or consumer already prefetched others | Check queue type and `x-max-priority` |
| Correlation ID is present but no confirm callback fires | AMQP property does not enable publisher confirms | Enable confirm type and use `CorrelationData`/callbacks properly |
| Header attached but consumer does not see it | Producer used another template, MPP wasn't passed, or converter/header mapper altered metadata | Check call site, template, before-publish processors, and raw message |
| High CPU usage or publishing stalls | Processor makes synchronous API/DB calls, re-serializes, or does heavy work | Keep processor lightweight with no slow I/O; precompute in service layer |
| Sensitive data leaked in properties/logs | Putting passwords, tokens, or customer PII into headers | Attach only minimal metadata; apply redaction and security policies |

### Should you modify the body directly inside a processor?

You can return a new `Message` with a transformed body, but then you must **re-synchronize content type, encoding, and type metadata**; the consumer must also understand the exact wire format. If you need to convert DTOs into JSON/Avro/Protobuf, in most cases use a proper `MessageConverter` or a dedicated serialization step. Do not use an MPP to silently change the data contract without downstream consumers knowing.

## 9. Reliability: metadata does not replace acknowledgements

A message with `messageId`, `correlationId`, `PERSISTENT`, and complete headers **can still fail to reach the queue**, or reach the queue and fail in the consumer. Distinguish these milestones:

```text
DTO -> converter -> MPP -> RabbitTemplate publish
                              |
                              +--> publisher confirm/return (if configured)
                              |
                              v
                        RabbitMQ exchange
                              |
                              v
                            Queue
                              |
                              v
                      Consumer @RabbitListener
                              |
                              +--> DB/business effect
                              |
                              +--> ack / reject / retry / DLQ
```

- **Publisher confirms** tell the producer whether the broker confirmed the publish at the broker level. If the outcome is unknown after a disconnect, resending can create duplicates; keep a stable `eventId` and idempotent consumers.
- **Publisher returns** (with `mandatory` and appropriate config enabled) detect messages that could not be routed to any queue. A message with the right `eventType` header **cannot rescue** a wrong routing key on a direct exchange.
- **Consumer ack/nack** reflects delivery processing on the consumer side per listener container configuration; it does not by itself prove a database transaction committed exactly once.
- **Retry/dead-letter** must be configured at the listener, queue/policy, exchange/binding, or error-handler level. An MPP does not replace a retry interceptor or DLX/DLQ.
- **Transaction boundaries** between DB and RabbitMQ require separate design. When DB writes and event publishing must remain consistent, consider the transactional outbox pattern.
- **Observability** should record `eventId`/`correlationId`, publish outcomes, queue depth, conversion errors, redeliveries, and DLQ counts; do not merely log "called convertAndSend".

With Spring Boot supporting the corresponding properties, an illustrative configuration enabling confirms and returns is:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

You must then configure the confirm/return callbacks/APIs matching your Spring AMQP version. Enabling those three properties alone **does not automatically ensure** the application handles failed publishes properly.

## 10. Testing MessagePostProcessor with controlled experiments

### 10.1. Test the publishing paths

In local/test:

1. Start RabbitMQ and verify exchange `orders.publish.events`, queue `orders.publish.created`, and binding `orders.created` in the right virtual host.
2. Publish `OrderCreatedEvent` using `convertAndSend(..., processor)`. Inspect consumer logs for `messageId`, `correlationId`, `type`, `schemaVersion`, and `contentType`.
3. Use `send(Message)` with pre-built JSON bytes and equivalent properties. Compare the body and properties seen by the consumer.
4. Temporarily omit the MPP from one `convertAndSend` call to observe that custom metadata disappears while the converter still sets format properties.
5. Create an MPP that is not passed at any call site and verify it **is not applied automatically** simply because the class exists in the application. To share it, register it on the template or invoke it explicitly.
6. Intentionally set an incorrect `contentType`, try having a consumer deserialize a DTO, observe the conversion failure, and restore the correct configuration.

### 10.2. Test TTL, routing key, and failure scenarios

1. Emit an event with `expiration="30000"` via MPP and observe behavior on a test queue; do not treat 30 seconds as a fixed delivery delay.
2. Send the same payload to the right exchange with an **unmatched** routing key while publisher returns/mandatory are enabled, to distinguish routing failures from metadata errors.
3. Have the consumer throw an exception after receiving a message; observe requeue, retry, or DLQ behavior per your configured policy without creating an infinite loop.
4. Resend the same `eventId` to verify consumer deduplication in business logic; `messageId` alone does not activate RabbitMQ deduplication.

### Pre-deployment checklist

- [ ] Clearly separate properties set by the converter from properties added by the MPP.
- [ ] Keep `messageId`/`eventId` stable for the same event; use `correlationId` for related workflows.
- [ ] Include `schemaVersion` and maintain a compatible payload contract between producer and consumer.
- [ ] Do not arbitrarily overwrite `contentType`/encoding/type-mapping headers.
- [ ] Do not put unnecessary secrets/PII into headers or application logs.
- [ ] Understand that TTL, priority, and delivery mode only take effect as supported by broker features/configuration.
- [ ] Verify the actual exchange, queue, binding, routing key, and virtual host.
- [ ] Implement publisher confirms/returns, consumer acks, retry/DLQ, idempotency, and per-stage metrics.

## 11. Self-check questions

1. Why does `MessagePostProcessor` in `convertAndSend` normally run after `MessageConverter`, and what happens if you set an incorrect `contentType`?
2. How do `messageId`, `correlationId`, and `CorrelationData` differ? Does the broker deduplicate by `messageId` by default?
3. If you want every publish from a `RabbitTemplate` to carry the same source header, should you use a per-call MPP or a shared before-publish processor? Why must you consider already-registered processors?
4. With `send(Message)`, what must the application prepare itself? Does it call `MessageConverter.toMessage` again?
5. How long is `expiration="5000"`? Does TTL guarantee the message arrives at the consumer after exactly that duration?
6. How can you prove a newly published message **was routed into a queue**, rather than relying solely on a producer log saying it was sent?
7. A consumer may receive the same event again after committing to the DB but before acking; which metadata should the MPP supply, and what must the application do to handle it safely?

## 12. API reference documentation

- [Spring AMQP Reference – Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `RabbitTemplate`, `convertAndSend`, `MessagePostProcessor`, and publishing.
- [Spring AMQP API – RabbitTemplate](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html): `send`, `convertAndSend`, and processor overloads.
- [Spring AMQP API – MessageProperties](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/core/MessageProperties.html): `contentType`, `correlationId`, `expiration`, `messageId`, headers, and delivery mode.
- [RabbitMQ – Publishers and Message Properties](https://www.rabbitmq.com/docs/publishers): publishing, routing, and message properties.
- [RabbitMQ – TTL](https://www.rabbitmq.com/docs/ttl): message expiration, queue TTL, and expiration-based dead-lettering.

**Key takeaway:** `MessagePostProcessor` is the **post-conversion, pre-publish** extension point for adding `MessageProperties` and headers in a controlled manner. Use the `convertAndSend(..., processor)` overload when metadata varies per event; use `send(Message)` when bytes/properties are already prepared; consider before-publish processors for template-wide rules. Accurate metadata supports tracing, schema compatibility, and deduplication, while Spring AMQP reliability still requires publisher confirms, acks, retry/dead-lettering, explicit transaction boundaries, and dedicated observability.
