# send() with Message vs. convertAndSend() with Object

In **Spring AMQP**, the same `orders.created` event can be sent to RabbitMQ in two common ways: building an `org.springframework.amqp.core.Message` upfront and calling **`RabbitTemplate.send()`**, or passing a Java object to **`RabbitTemplate.convertAndSend()`** so the framework performs the conversion. Both approaches share the same exchange, routing key, queue, and binding model, yet they **differ in who is responsible for turning data into bytes and setting metadata**.

This lesson is part of the **Data Conversion** chapter of the **SPRING_AMQP** module. We will compare the two APIs, write runnable producer/consumer examples, explore `MessageConverter`, `MessageProperties`, `MessagePostProcessor`, and examine common data compatibility pitfalls. When building reliable asynchronous systems, you need a solid grasp of the conversion step before applying publisher confirms, acknowledgements, retries, dead-lettering, transactions, and monitoring.

## 1. Where Do the Two Sending Approaches Match and Differ?

```mermaid
flowchart TD
    A["Source data"] --> C{"RabbitTemplate API"}
    C -->|"send(exchange, key, Message)"| B["Application builds Message:<br/>body byte[] + MessageProperties"]
    C -->|"convertAndSend(exchange, key, Object)"| M["MessageConverter.toMessage(object)"]
    M --> B2["Message:<br/>body byte[] + MessageProperties"]
    B --> P["Shared AMQP publish path"]
    B2 --> P
    P --> E{{"RabbitMQ exchange"}}
    E -->|"routing key + binding"| Q[("Queue")]
    Q --> L["@RabbitListener / consumer"]
```

| Criterion | `send(..., Message)` | `convertAndSend(..., Object)` |
| --- | --- | --- |
| Input | `org.springframework.amqp.core.Message` already containing **body `byte[]`** and `MessageProperties` | Java object such as `String`, `byte[]`, or a DTO |
| Who converts payload to bytes? | **The application** or an upstream component | **`MessageConverter`** configured on `RabbitTemplate` |
| `contentType`, encoding, headers metadata | Application explicitly sets them on `MessageProperties` | Converter generates metadata; can be added/modified via `MessagePostProcessor` |
| Level of control | Explicit control over outgoing bytes and AMQP properties | Less boilerplate when sending diverse object types |
| Common pitfalls | Choosing wrong charset, wrong content type, or hand-crafting invalid JSON | Converter does not support object, wrong converter used, incompatible metadata/type mapping |
| When to use | Protocol-specific integrations, pre-serialized data, exact body/header control needed | Sending DTOs, everyday events, enforcing uniform JSON/schema conventions |

**Key takeaway:** `convertAndSend()` **is not a different publishing mechanism**. Once the object is converted into a `Message`, it publishes through an exchange and routing key just like `send()`. Neither API by itself guarantees that the broker routed the message into a queue or that the consumer processed it successfully.

## 2. Preparing the Application and Practice Topology

The example uses Spring Boot with `spring-boot-starter-amqp` (version managed by the Spring Boot parent/BOM):

```xml
<!-- pom.xml -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Assume local RabbitMQ is running on `localhost:5672` and the `app_local` account has permissions on the `orders_local` vhost. `application-local.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app_local
    password: local-demo-only
    virtual-host: orders_local
```

The username and password above **are purely for illustrating a prepared test environment**, not production credentials. In real deployments, use secrets and environment-specific configuration; verify the exact host, vhost, TLS settings, and account permissions.

We use a `DirectExchange`, a queue, and a binding so both publish calls follow the same routing path:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessageTopology {
    public static final String EXCHANGE = "orders.events.demo";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "orders.created.demo";

    @Bean
    DirectExchange orderExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue orderQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding orderBinding(Queue orderQueue, DirectExchange orderExchange) {
        return BindingBuilder.bind(orderQueue)
                .to(orderExchange)
                .with(ROUTING_KEY);
    }
}
```

When `RabbitAdmin` is configured by Spring Boot and runs with sufficient permissions, the topology beans can be declared on RabbitMQ. **Creating Java beans does not prove the broker declared them successfully**; verify the actual exchange, queue, and binding in RabbitMQ Management. To avoid competing consumption while inspecting raw messages, enable only one demo consumer at a time.

## 3. send(): The Application Builds the Complete Message

Common `RabbitTemplate` signature:

```java
void send(String exchange, String routingKey, Message message);
```

Spring AMQP's `Message` holds a **`byte[]` body** and a **`MessageProperties`** object. It is **different** from `org.springframework.messaging.Message<T>` in Spring Messaging; make sure to import the right package.

### 3.1. Example: Sending Pre-Serialized JSON

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class RawOrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public RawOrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendRawJson(String eventJson, String eventId) {
        // eventJson must be valid JSON produced by a safe serializer.
        byte[] body = eventJson.getBytes(StandardCharsets.UTF_8);

        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setMessageId(eventId);
        properties.setHeader("eventType", "orders.created");
        properties.setHeader("schemaVersion", 1);

        Message message = new Message(body, properties);
        rabbitTemplate.send(
                OrderMessageTopology.EXCHANGE,
                OrderMessageTopology.ROUTING_KEY,
                message);
    }
}
```

Sample input payload for the method:

```json
{
  "eventId": "7635cdb3-a59c-47e0-a243-7134d5e8e1ca",
  "type": "orders.created",
  "orderId": "ORD-1001",
  "schemaVersion": 1
}
```

With `send()`, the application **has already decided** the exact bytes before calling `RabbitTemplate`. Publishing neither validates whether the JSON is well-formed nor calls `MessageConverter.toMessage()` to turn a DTO into JSON. However, other configured components such as **before-publish post-processors** may still act on the message along the send path; do not assume the body is always immutable under every `RabbitTemplate` configuration.

### 3.2. Understanding Each MessageProperties Field

| Property | Function | Notes |
| --- | --- | --- |
| `contentType=application/json` | Informs the consumer that the payload format is JSON | **Metadata**; does not turn invalid bytes into valid JSON |
| `contentEncoding=UTF-8` | Describes how strings were encoded into bytes | Producer and consumer must agree on the charset |
| `deliveryMode=PERSISTENT` | Requests durable message persistence per broker rules | Does not replace durable queues, publisher confirms, or HA |
| `messageId` | Identifies the message | RabbitMQ does not deduplicate by ID by default |
| `eventType` header | Classifies the event for the consumer | Does not replace the exchange routing key |
| `schemaVersion` header | Helps interpret payload according to version | Services must share a clear versioning convention |

Other AMQP properties such as `correlationId`, `replyTo`, `expiration`, and `priority` serve distinct purposes; set them when business or broker requirements call for them. For example, `priority` has no effect if the queue does not support or has not been configured for priority.

**Do not concatenate JSON strings manually from untrusted data**, such as customer names containing double quotes. Use a JSON serializer to escape properly and enforce schema. `send()` fits well when an upstream serializer or integration layer has already produced `byte[]`.

## 4. convertAndSend(): Letting MessageConverter Handle the Object

Common overloads:

```java
void convertAndSend(String exchange, String routingKey, Object object);

void convertAndSend(
        String exchange, String routingKey,
        Object object, MessagePostProcessor messagePostProcessor);
```

When calling `convertAndSend(..., object)`, `RabbitTemplate` converts the object into a `Message` via **`MessageConverter.toMessage()`**. It converts the payload **before publishing**; the broker does not run Java code to serialize objects.

### 4.1. Defining the Event Type

Java 17+ example, placed in a separate Java file in the demo application:

```java
public record OrderCreatedEvent(
        String eventId,
        String type,
        String orderId,
        int schemaVersion
) {}
```

This record is **not automatically serialized into JSON by `SimpleMessageConverter`**. For `convertAndSend` to accept a DTO and produce JSON, an appropriate converter must be configured.

### 4.2. Configuring a JSON MessageConverter

The example below uses **Spring AMQP 3.x with Jackson 2**:

```java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitJsonConfiguration {

    @Bean
    MessageConverter rabbitMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
```

Ensure the project includes the corresponding Jackson dependency managed by Spring Boot. In newer Spring AMQP lines that adopt **Jackson 3**, converter class names/APIs may differ (such as `JacksonJsonMessageConverter`). Use classes matching your **current Spring Boot/Spring AMQP version** rather than manually bumping `spring-rabbit`, `spring-amqp`, and `amqp-client` independently just to copy an example.

Spring Boot auto-configuration detects a suitable `MessageConverter` bean and applies it to `RabbitTemplate` and the default listener factory when appropriate; if your application defines a custom `RabbitTemplate` or a custom listener container factory, **explicitly verify the converter on both sender and receiver sides**. Do not assume both sides use the same converter merely because a bean named `rabbitMessageConverter` exists.

### 4.3. Sending the DTO Concisely

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConvertedOrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ConvertedOrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(OrderCreatedEvent event) {
        rabbitTemplate.convertAndSend(
                OrderMessageTopology.EXCHANGE,
                OrderMessageTopology.ROUTING_KEY,
                event);
    }
}
```

In this example, the JSON converter builds a message from the record, typically attaching `contentType=application/json` and metadata to help the receiver deserialize it. Exact header names, type information, and target-inference rules depend on the converter and version; do not treat the producer's Java class name as a stable cross-microservice protocol.

**Core comparison:** With `send()`, you pass a prepared `Message`. With `convertAndSend()`, you pass **`OrderCreatedEvent`** and the converter determines the bytes and message properties.

## 5. Adding Headers with MessagePostProcessor

Sometimes you want the convenience of a JSON converter while also attaching `messageId`, `correlationId`, or business headers. `MessagePostProcessor` allows modifying the **message after conversion** and before publishing:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisherWithHeaders {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisherWithHeaders(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(OrderCreatedEvent event) {
        rabbitTemplate.convertAndSend(
                OrderMessageTopology.EXCHANGE,
                OrderMessageTopology.ROUTING_KEY,
                event,
                message -> {
                    var props = message.getMessageProperties();
                    props.setMessageId(event.eventId());
                    props.setHeader("eventType", event.type());
                    props.setHeader("schemaVersion", event.schemaVersion());
                    return message;
                });
    }
}
```

Each publish should use **one stable `eventId` for the same business event**. When retrying a publish whose outcome is uncertain, generating a fresh ID on each attempt makes duplicate detection difficult for the consumer. If you need exact control over raw bytes, protocol metadata, or special body formats, `send()` is usually clearer.

### When to Use Each Approach?

| Need | Recommendation |
| --- | --- |
| Already have JSON `byte[]`, Avro/Protobuf, or a payload built by another SDK | `send(Message)` with agreed-upon `contentType` and metadata |
| Have a Java DTO and want a consistent serializer | `convertAndSend(Object)` with a configured JSON/binary converter |
| Sending a DTO while adding `messageId`, `schemaVersion`, or tracing headers | `convertAndSend(..., MessagePostProcessor)` |
| Integrating with a legacy system expecting exact AMQP headers/body | `send(Message)` for direct control |
| Sending a simple text string | Can use `convertAndSend(String)` with the default converter while verifying content type/charset |

## 6. How Does the Consumer Receive Data?

**The consumer must know the actual wire format sent**, not just which queue receives the message. `@RabbitListener` can receive the raw message or ask Spring to convert the payload into a specific Java type, depending on the listener signature and converter.

### 6.1. Receiving the Raw Message to Inspect Bytes and Headers

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("raw-demo")
public class RawOrderEventListener {

    @RabbitListener(queues = OrderMessageTopology.QUEUE)
    public void consume(Message message) {
        var props = message.getMessageProperties();
        String body = new String(message.getBody(), StandardCharsets.UTF_8);

        System.out.println("contentType=" + props.getContentType());
        System.out.println("messageId=" + props.getMessageId());
        System.out.println("schemaVersion=" + props.getHeaders().get("schemaVersion"));
        System.out.println("body=" + body);
        // Production: parse JSON using an appropriate schema/serializer; avoid logging sensitive payloads.
    }
}
```

This example intentionally uses **UTF-8** because the producer in section 3 declared and used UTF-8. In systems with multiple producers, verify `contentEncoding` and protocol agreements before decoding bytes. **A raw `@RabbitListener(Message)` does not automatically treat the body as `OrderCreatedEvent`.**

### 6.2. Receiving a DTO Decoded by the JSON Converter

When the consumer has a compatible JSON converter and knows the target type:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("dto-demo")
public class ConvertedOrderEventListener {

    @RabbitListener(queues = OrderMessageTopology.QUEUE)
    public void consume(OrderCreatedEvent event) {
        System.out.println("Order created: " + event.orderId());
        // Validate schemaVersion and eventId before executing business logic.
    }
}
```

In this learning exercise, enable **only one of the `raw-demo` or `dto-demo` profiles**, because two listeners reading from `orders.created.demo` simultaneously act as **competing consumers** rather than each receiving every message. When multiple business domains need events independently, create separate queues and bind them to the appropriate exchange.

When producer and consumer are **two microservices** that do not share packages/classes, avoid hard reliance on type headers carrying the producer's fully qualified class name. Instead use **event name + schema version**, contract DTOs, or managed type mappings; test compatibility whenever payloads change. Some converters can infer the target type from the `@RabbitListener` method, though exact behavior depends on the version and listener declaration.

## 7. The Default MessageConverter and Common Misconceptions

Spring AMQP uses `SimpleMessageConverter` in many default setups if no other converter is declared. It handles several basic types, **not general-purpose JSON serialization**.

| Input to `convertAndSend` with `SimpleMessageConverter` | Typical conversion | Points to watch |
| --- | --- | --- |
| `String` | Encoded into `byte[]`, usually with `text/plain` | Charset/content encoding must stay consistent |
| `byte[]` | Sent as binary data, usually `application/octet-stream` | Consumer must know the actual byte format |
| `Serializable` object | May use Java native serialization with matching content type | Poor cross-language compatibility and **deserialization security risks** |
| Non-`Serializable` DTO | Not supported as JSON by default converter | May throw conversion exception before publishing |

**Java native serialization is discouraged for inter-service messages**, especially if payloads can come from untrusted sources. Deserializing Java types can introduce severe security risks without strict controls. With JSON, configure a clear converter, restrict allowed deserialized types, and apply consumer-side validation/schemas.

### Subtle Differences Often Overlooked

1. **`contentType` does not perform serialization:** sending non-JSON bytes labeled `application/json` is still invalid data.
2. **Switching converters changes the message on the wire:** the same DTO serialized by Jackson, Protobuf, or native Java serialization produces different bodies and headers. Consumers must deploy a matching schema/converter version.
3. **Type headers are not an authorization system:** do not let external metadata arbitrarily specify which Java classes can be instantiated. Configure safe type mappings/trusted packages.
4. **Inconsistent charsets corrupt data:** strings with Vietnamese diacritics can become garbled if the producer encodes in UTF-8 while the consumer reads with a different charset.
5. **`MessagePostProcessor` can alter headers/body:** use it intentionally for metadata, and avoid overwriting `contentType` inconsistently with the body produced by the converter.

## 8. Comparing the Publish and Receive Paths

Consider both producers sending order information:

```text
Approach A — send():
  JSON serializer -> UTF-8 bytes -> Message(body, properties)
  -> RabbitTemplate.send("orders.events.demo", "orders.created", message)

Approach B — convertAndSend():
  OrderCreatedEvent DTO -> MessageConverter.toMessage(...)
  -> RabbitTemplate.convertAndSend("orders.events.demo", "orders.created", event)

Both:
  DirectExchange -> Binding("orders.created") -> Queue("orders.created.demo")
  -> @RabbitListener -> business logic -> acknowledgement
```

Several behaviors are **independent** of choosing `send()` or `convertAndSend()`:

- **Routing** is determined by the exchange, routing key, and binding; the converter does not pick the destination queue on the broker's behalf.
- **Message delivery** is still governed by durable queues, delivery mode, queue type, publisher confirms, and broker state.
- **Consumer ack/requeue** relates to the listener container and RabbitMQ mechanics, not the initial publish method used.
- **Dead-lettering/retries** must be configured and verified separately; an undeserializable message typically fails before or during listener invocation, so inspect the actual error handler/recoverer.

A very common failure mode is when the producer publishes successfully yet the consumer fails to parse the payload. That is a **data contract** or conversion issue, not by default an exchange/binding error. Conversely, a consumer receiving nothing despite valid JSON may stem from a wrong routing key, binding, vhost, or permissions—entirely independent of the converter.

## 9. Reliability: Successful Serialization Is Not Successful Delivery

`convertAndSend()` completes conversion and then invokes publish; `send()` takes pre-built bytes. In both cases, normal method return **does not guarantee** the consumer received or committed the message. Separate three milestones:

1. **Conversion:** the object is converted to a `Message` (or the application prepares bytes). JSON/schema failures here can prevent publishing altogether.
2. **Publisher/broker:** the message is published and the broker may acknowledge via **publisher confirms**; **returns** help when a message is unroutable and the producer enables `mandatory` along with a return handler.
3. **Consumer/DB:** the listener converts and executes business logic, then acks/nacks per configuration. Consumer ack **does not imply** the DB transaction and downstream publish form a single distributed transaction.

In a Spring Boot application using Spring Rabbit, illustrative properties to enable publisher confirmations/returns are:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

These properties **do not surface results by themselves**; the producer must use callbacks, `CorrelationData`, or the appropriate Spring AMQP API for its version to actually inspect confirms and returns. **A publisher confirm does not tell you a consumer group persisted data to a DB.** Add idempotency keyed by `eventId` plus retry and DLQ observability.

### Consumer-Side Conversion Errors Are a Special Case

Raw JSON messages can be valid byte sequences yet incompatible with the current `OrderCreatedEvent`, or contain untrusted data. Some errors happen **before the `@RabbitListener` method is invoked**, for example when the converter cannot instantiate the DTO. Thus, a `try/catch` inside the listener method **will not catch all deserialization failures**.

For errors that cannot be fixed by retrying, configure an error handler/recoverer to reject without requeuing and route to a DLQ (when DLX/bindings are declared). For transient failures, use bounded retries with backoff. Avoid endlessly requeuing schema-invalid payloads. On quorum queues, also verify delivery limits and how the broker/Spring AMQP version settles failures.

If a consumer finishes processing but crashes before acking, RabbitMQ may redeliver the message; **`messageId` does not automatically prevent duplicate processing**. Design database uniqueness constraints, idempotent handlers, or a transactional outbox according to the consistency needed between DB writes and event publishing.

## 10. Common Errors and Diagnostic Steps

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| `convertAndSend(dto)` throws before publish | Default converter does not support the DTO | Check `RabbitTemplate.getMessageConverter()`, bean config, object type |
| JSON was sent but listener receives string/bytes instead of DTO | Consumer uses a different converter or method signature mismatches | Compare `contentType`, listener class, converter, and type mapping |
| Listener throws `MessageConversionException` | Malformed body, schema mismatch, missing/wrong type metadata | Inspect raw message in test env, `schemaVersion`, converter; fix bug and DLQ |
| Vietnamese diacritics garbled | Producer's UTF-8 differs from consumer's read charset | Inspect bytes, `contentEncoding`, and serializer |
| `send()` sends JSON but consumer fails to deserialize | JSON converter not configured on consumer; wrong metadata | Check content type and listener factory converter |
| DTO uses Java serialization and another service cannot read it | Different runtime/class or deserialization restrictions | Switch to JSON or a cross-language schema format |
| No messages received despite valid payload | Wrong exchange, routing key, binding/vhost; listener not running | Check RabbitMQ Management UI, broker logs, and active consumers |
| Producer returns normally yet queue remains empty | Unroutable message, returns/`mandatory` not configured | Enable publisher returns, verify routing and binding |
| Failing message keeps returning | Consumer error handler requeues/retries infinitely | Configure bounded retries, classify errors, set up DLX/DLQ |
| Same event causes duplicate side effects | At-least-once delivery and retries create duplicates | Handle idempotently via `eventId`/business key |

Logging note: log only `eventId`, `schemaVersion`, content type, body size, and error category when needed. Avoid printing full payloads containing customer data or secrets into application logs or DLQ dashboards.

## 11. Hands-On Verification of Both APIs

Run these exercises inside a **local/test** virtual host and queue. Never use production business queues.

1. **Prepare topology:** start the broker, verify exchange `orders.events.demo`, queue `orders.created.demo`, and binding key `orders.created`.
2. **Send via `send()`:** construct valid UTF-8 JSON, set `contentType=application/json`, `messageId`, `schemaVersion`, and call `RawOrderEventPublisher.sendRawJson(...)`.
3. **Read raw:** enable the `raw-demo` profile and inspect the raw body and headers in the consumer. Compare the byte string against the JSON sent.
4. **Send via `convertAndSend()`:** configure the JSON converter, construct `OrderCreatedEvent`, and call `ConvertedOrderEventPublisher.publish(event)`.
5. **Read DTO:** stop the raw consumer, enable the `dto-demo` profile, and verify the consumer reads `orderId`, `eventId`, and `schemaVersion` accurately.
6. **Try post-processor:** call `OrderPublisherWithHeaders.publish(event)` and verify `messageId`, `eventType`, and schema metadata after conversion.
7. **Test invalid data:** send controlled schema-invalid JSON, observe the converter error and retry/DLQ behavior. Avoid infinite requeue loops in experiments.
8. **Test wrong routing key:** send to the right exchange with an unmatched key; compare the outcome with converter errors to clearly distinguish *conversion failure* from *unroutable publish*.

To inspect bytes/properties when **no other listener is consuming**, you can use `RabbitTemplate`'s polling API in a test environment:

```java
import org.springframework.amqp.core.Message;

Message received = rabbitTemplate.receive(OrderMessageTopology.QUEUE, 5000);
if (received != null) {
    System.out.println(received.getMessageProperties().getContentType());
    System.out.println(received.getMessageProperties().getHeaders());
    // received.getBody() is the raw bytes delivered by the broker to the queue.
}
```

`receive(...)` **consumes the message from the queue** per template receive semantics; it is a destructive read, not a non-intrusive peek. Do not run polling alongside `@RabbitListener` on the same queue when comparing deterministic outputs: they will compete for messages.

### Pre-Production Checklist

- [ ] Clearly distinguish the roles of `send(Message)` and `convertAndSend(Object)` in the producer.
- [ ] Producer and consumer agree on content type, encoding, and message schema contract.
- [ ] Explicit converter configured for DTO/JSON exchange; mapping verified across services with different packages or versions.
- [ ] Native Java deserialization disabled for untrusted payloads; trusted types/packages and validation configured.
- [ ] `eventId`, `schemaVersion`, and tracing/correlation metadata attached where needed; no secrets in headers.
- [ ] Routing, publisher confirms/returns, consumer acks, retries, and DLQ verified independently of serialization.
- [ ] Idempotency and a policy for handling undeserializable messages implemented without infinite loops.

## 12. Takeaways and Self-Check Questions

**`send()`** fits when the payload is already a **`Message` with explicit body bytes and properties**. **`convertAndSend()`** fits when the producer holds a **Java object** and wants **`MessageConverter`** to serialize consistently. `MessagePostProcessor` bridges the gap when you want the converter to handle the DTO while still customizing AMQP metadata.

Self-check:

- If you use `send()` with a `Message` containing JSON `byte[]`, does RabbitMQ validate the JSON automatically? Why or why not?
- If you call `convertAndSend(new OrderCreatedEvent(...))` with `SimpleMessageConverter`, what can happen?
- Why is setting `contentType=application/json` not enough to turn an arbitrary body into valid JSON?
- Does `MessagePostProcessor` execute before or after converting the object into a `Message`?
- Once a publisher confirm succeeds, can you conclude that `@RabbitListener` successfully wrote to the DB?
- Why should consumer deserialization failures be handled via an error handler/DLQ rather than solely catching exceptions inside the listener method?

**Conclusion:** Choose the API based on where you want to control serialization. In a Spring AMQP system backed by RabbitMQ, both publish methods must be paired with proper exchange/queue/binding design, publish confirmations, conversion error handling, acknowledgements, retry/dead-lettering, idempotency, and observability to ensure asynchronous flows remain verifiable and operable.
