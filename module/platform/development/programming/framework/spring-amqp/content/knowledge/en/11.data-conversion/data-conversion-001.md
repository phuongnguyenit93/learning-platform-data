# MessageConverter and the Payload Conversion Boundary

## 1. Why Understand the Conversion Boundary?

In a Spring AMQP application, a producer typically wants to send a Java object such as `OrderCreatedEvent`, while a consumer wants to receive a Java object with the same structure. However, RabbitMQ does not transmit objects residing in JVM memory directly. The broker receives and stores **a message whose body is a byte array** along with properties, headers, and routing metadata.

Suppose the Order Service writes:

```java
rabbitTemplate.convertAndSend("orders.events", "orders.created", event);
```

and the Notification Service writes:

```java
@RabbitListener(queues = "notifications.order-created.q")
public void handle(OrderCreatedEvent event) {
    // Business logic processing.
}
```

Why can both applications work with `OrderCreatedEvent` when RabbitMQ only transports messages? The answer is **`MessageConverter`**: the component that converts between the **application payload** and the **AMQP message** at the communication boundary.

This is the first lesson in the **Data Conversion** chapter of the **SPRING_AMQP** module. The topic connects directly to `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings. Understanding conversion helps the system exchange data accurately and serves as the foundation for error handling, retries, dead-lettering, security, transactions, and observing reliable message flows.

After this lesson, you will be able to:

1. Distinguish between **Java payload**, **AMQP body**, **message properties**, **headers**, and **routing metadata**.
2. Understand `MessageConverter.toMessage(...)` and `fromMessage(...)`, and the difference between `send` and `convertAndSend`.
3. Distinguish the AMQP listener conversion step from the `@RabbitListener` method parameter resolution step.
4. Configure a consistent JSON converter across both producer and consumer.
5. Recognize errors caused by wrong `contentType`, invalid JSON, schema mismatch, untrusted type headers, and mismatched converters.
6. Design conversion failure handling so that it neither triggers infinite retries nor drops messages unintentionally.

## 2. What Parts Make Up a Message?

An **AMQP 0-9-1 message** has a body and properties/system headers. When publishing, RabbitMQ also needs an exchange and a routing key to decide which queue receives the message. These concepts have distinct roles:

| Component | Example | Role |
| --- | --- | --- |
| **Producer-side payload** | `new OrderCreatedEvent("evt-1", "order-101", 1)` | Java object before being converted into a message |
| **Body** | `{"eventId":"evt-1","orderId":"order-101","schemaVersion":1}` as UTF-8 bytes | Data transported and stored by the broker |
| **Content type** | `application/json` or `text/plain` | Hint on how to interpret the body upon receipt |
| **Content encoding** | `UTF-8`, if set | Character encoding information when converting bytes ↔ text |
| **Headers** | `event-name=orders.created`, `schema-version=1` | Application metadata; may be used for processing routing or selecting a converter |
| **Message properties** | `messageId`, `correlationId`, `deliveryMode` | Metadata supporting tracing, message correlation, and delivery characteristics |
| **Exchange + routing key** | `orders.events` + `orders.created` | Publish parameters used for routing in RabbitMQ, independent of how the body is serialized |

**`MessageConverter` focuses on the body and conversion-related metadata.** It does not determine the exchange, binding, consumer ack, or whether the broker has persisted the message durably.

```mermaid
flowchart LR
    A["Java object<br/>OrderCreatedEvent"] --> B["MessageConverter<br/>toMessage"]
    B --> C["AMQP Message<br/>body bytes + properties + headers"]
    C -->|"RabbitTemplate publish<br/>exchange + routing key"| D["RabbitMQ<br/>exchange → queue"]
    D --> E["AMQP Message<br/>body bytes + properties + headers"]
    E --> F["MessageConverter<br/>fromMessage"]
    F --> G["Java payload<br/>OrderCreatedEvent"]
    G --> H["@RabbitListener<br/>business logic"]
```

RabbitMQ typically does not need to inspect the `orderId` field structure inside the JSON to route a message. Exchanges apply bindings using routing keys or headers depending on the exchange type. Deserializing JSON is the application's responsibility.

## 3. Distinguishing Message Types in Spring

The name "Message" appears in several Java packages, which can easily cause confusion:

| Type | Namespace | Purpose |
| --- | --- | --- |
| **AMQP Message** | `org.springframework.amqp.core.Message` | Contains `byte[] body` and `MessageProperties`; represents a message in Spring AMQP |
| **AMQP MessageProperties** | `org.springframework.amqp.core.MessageProperties` | Stores `contentType`, `headers`, `messageId`, `correlationId`, and AMQP metadata |
| **Spring Messaging Message** | `org.springframework.messaging.Message<T>` | Abstract message with payload of type `T` and headers; used at the method/annotation processing layer |
| **Spring AMQP MessageConverter** | `org.springframework.amqp.support.converter.MessageConverter` | Converts object ↔ `org.springframework.amqp.core.Message` |
| **Spring Messaging MessageConverter** | `org.springframework.messaging.converter.MessageConverter` | Converts payload of a Spring Messaging message; a separate mechanism |

The last two interfaces **do not share the same namespace or API contract**. When configuring `RabbitTemplate`, make sure to import the **Spring AMQP MessageConverter**.

Conceptually, the AMQP converter interface has two core operations:

```java
// org.springframework.amqp.support.converter.MessageConverter
Message toMessage(Object object, MessageProperties properties);

Object fromMessage(Message message);
```

Some implementations also support advanced conversion capabilities or context-aware type handling. Therefore, a converter is not just calling `toString()` and storing the body; it can inspect the payload type, content type, and headers to produce the appropriate data representation.

## 4. Producer: From Java Payload to AMQP Message

### 4.1. Difference Between `send(...)` and `convertAndSend(...)`

`RabbitTemplate` provides two common groups of APIs:

```java
// Send a pre-constructed AMQP Message.
rabbitTemplate.send(
    "orders.events",
    "orders.created",
    amqpMessage
);

// Pass a Java object to MessageConverter to convert into an AMQP Message.
rabbitTemplate.convertAndSend(
    "orders.events",
    "orders.created",
    orderCreatedEvent
);
```

- **`send`:** the caller prepares `org.springframework.amqp.core.Message`, including its body and properties. The template is not asked to serialize an object at this step.
- **`convertAndSend`:** the template uses the configured converter to transform the object into a `Message`, then publishes it.
- **`convertAndSend(..., MessagePostProcessor)`:** allows modifying the AMQP message after conversion and before sending, such as attaching a `messageId` or business headers.

Example of sending raw body bytes manually:

```java
byte[] body = "hello".getBytes(StandardCharsets.UTF_8);

MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
props.setContentEncoding(StandardCharsets.UTF_8.name());

Message message = new Message(body, props);
rabbitTemplate.send("demo.exchange", "demo.hello", message);
```

Here, **the caller is responsible** for building the body and declaring accurate metadata. If the content type is set to `application/json` while the actual body is the non-JSON string `hello`, a JSON consumer may fail when decoding it.

### 4.2. MessagePostProcessor Does Not Replace MessageConverter

For example, with a JSON converter configured, the producer can attach metadata:

```java
rabbitTemplate.convertAndSend(
    "orders.events",
    "orders.created",
    event,
    message -> {
        MessageProperties props = message.getMessageProperties();
        props.setMessageId(event.eventId());
        props.setCorrelationId(event.orderId());
        props.setHeader("event-name", "orders.created");
        props.setHeader("schema-version", event.schemaVersion());
        return message;
    }
);
```

Distinguish the steps:

1. **Converter** creates the body and conversion metadata such as `contentType=application/json`.
2. **MessagePostProcessor** adds or modifies properties or headers of the converted message.
3. **RabbitTemplate** publishes to the exchange with the given routing key.

Neither `messageId` nor `correlationId` automatically guarantees exactly-once processing. To prevent duplicate processing, the consumer must enforce idempotency rules keyed by a business ID.

## 5. SimpleMessageConverter: Default Behavior You Must Know

In standard Spring AMQP configurations, `SimpleMessageConverter` is used when no custom converter is provided. It can handle common types, but it is **not a JSON converter for business DTOs**.

| Producer-side data | Typical behavior when sent by `SimpleMessageConverter` | Received value may be |
| --- | --- | --- |
| `String` | Encoded into bytes with a text-like content type | `String` when content type/encoding matches |
| `byte[]` | Uses bytes directly as body; binary metadata | `byte[]` |
| Java `Serializable` | May use Java native serialization with corresponding content type | Object when deserialization is permitted and safe |
| DTO that is not `Serializable`, String, or bytes | No suitable automatic conversion path | May throw `MessageConversionException` |

**Recommendation:** do not use Java native serialization as an inter-service communication contract. It couples services to Java classes, breaks easily across versions, and poses security risks when deserializing untrusted data. In newer configurations/frameworks, this kind of deserialization may be restricted or require explicit configuration.

When receiving, `SimpleMessageConverter` inspects metadata such as `contentType`:

- Text-based messages may be decoded into `String` using the content encoding or default charset.
- Java-serialized messages may be deserialized if the environment permits it.
- Other body formats are typically returned as `byte[]`.

**If the producer sends JSON bytes while the consumer only uses `SimpleMessageConverter`, the consumer will not automatically receive an `OrderCreatedEvent`.** In that situation, it may only get `byte[]`/`String` or encounter a parameter conversion error. Configure a JSON converter and keep both sides aligned.

## 6. JSON Converter: Data Contract Between Services

For business events, JSON is an observable and language-agnostic choice. Spring AMQP provides implementations backed by Jackson.

**Note on library versions:**

- For Spring AMQP **3.x / Jackson 2**, the commonly used class name is `Jackson2JsonMessageConverter`.
- For Spring AMQP **4.x / Jackson 3**, use the corresponding JSON converter API such as `JacksonJsonMessageConverter`.
- The examples below target **Spring AMQP 3.x** to focus on the underlying mechanics. When a project uses a different Spring Boot/Spring AMQP version, choose the right dependencies/imports according to that version's documentation. Do not register two JSON converters simultaneously and expect the framework to pick the right one automatically.

### 6.1. Define a DTO with a Clear Schema

Example of an order-created event. Using a `record` (Java 17+) with simple JSON data types:

```java
package com.example.conversion;

public record OrderCreatedEvent(
        String eventId,
        String orderId,
        int schemaVersion,
        long occurredAtEpochMillis
) {}
```

Corresponding sample JSON body:

```json
{
  "eventId": "evt-001",
  "orderId": "order-101",
  "schemaVersion": 1,
  "occurredAtEpochMillis": 1764000000000
}
```

Remember that **JSON is the data contract**, not an in-memory snapshot of the Java record. A consumer written in another language can still understand the JSON if it follows the field contract, formatting, and semantics.

**Why include `schemaVersion`?** When the schema evolves, the consumer knows which version the payload belongs to and can migrate forward or fail deliberately. Define clear policies for missing fields, unknown fields, numeric types, enums, and timestamps rather than relying entirely on the JSON mapper's defaults.

### 6.2. Declare the JSON MessageConverter

Example in Spring AMQP 3.x:

```java
package com.example.conversion;

import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JsonConversionConfig {

    @Bean
    public MessageConverter jsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
```

For Spring AMQP 4.x, check `JacksonJsonMessageConverter` and the Jackson 3 API in the official documentation for your version; the **object → JSON bytes → object** flow remains similar.

In a typical Spring Boot application with AMQP auto-configuration, a `org.springframework.amqp.support.converter.MessageConverter` bean is detected by Boot and can be applied to both `RabbitTemplate` and Boot's default listener factory. If you manually instantiate `RabbitTemplate` or a listener container factory, attach the converter **explicitly** so that one side does not accidentally fall back to `SimpleMessageConverter`.

Be cautious if your application handles multiple payload types with different schemas or legacy binary messages on the same queue: a single JSON converter may not fit every message. In those cases, choose a clear topology, a converter capable of branching by content type, or design a migration pipeline.

## 7. Complete Spring Boot Example: Sending and Receiving OrderCreatedEvent

### 7.1. Prerequisites

- Java 17+ and a compatible Spring Boot version.
- Local RabbitMQ at `localhost:5672`; can be run via Docker.
- Maven/Gradle with the Spring AMQP starter.
- The example uses **Spring AMQP 3.x/Jackson 2** for converter configuration.

Run a local broker (if RabbitMQ is not already running):

```bash
docker run -d --name rabbitmq-conversion-demo \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

Add the Maven dependency in your Spring Boot project:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Create `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: spring-amqp-conversion-demo
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      simple:
        acknowledge-mode: auto
```

`guest/guest` is only suitable for local environments where the default configuration allows it. When deploying, use dedicated accounts and secrets with appropriate permissions.

### 7.2. Demo Project Structure

```text
src/main/java/com/example/conversion/
    ConversionApplication.java
    OrderCreatedEvent.java
    JsonConversionConfig.java
    MessagingConfig.java
    OrderEventPublisher.java
    OrderEventListener.java
```

All classes belong to the `com.example.conversion` package.

### 7.3. Declare the Topology

Create `MessagingConfig.java`:

```java
package com.example.conversion;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MessagingConfig {

    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "notifications.order-created.q";

    @Bean
    DirectExchange orderEventsExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue orderCreatedQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding orderCreatedBinding(
            Queue orderCreatedQueue,
            DirectExchange orderEventsExchange) {
        return BindingBuilder.bind(orderCreatedQueue)
                .to(orderEventsExchange)
                .with(ROUTING_KEY);
    }
}
```

Exchanges and bindings still process routing keys just as in any other Spring AMQP setup. **The JSON converter does not participate in determining the destination queue.** Spring Boot usually provides `RabbitAdmin` to declare topology beans upon connecting to the broker; alternatively, the topology can be pre-provisioned in operational environments.

### 7.4. Publisher Sending the DTO as JSON

Create `OrderEventPublisher.java`:

```java
package com.example.conversion;

import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(OrderCreatedEvent event) {
        rabbitTemplate.convertAndSend(
                MessagingConfig.EXCHANGE,
                MessagingConfig.ROUTING_KEY,
                event,
                message -> {
                    MessageProperties properties =
                            message.getMessageProperties();
                    properties.setMessageId(event.eventId());
                    properties.setCorrelationId(event.orderId());
                    properties.setHeader("event-name", "orders.created");
                    properties.setHeader("schema-version", event.schemaVersion());
                    return message;
                }
        );
    }
}
```

What happens:

1. `RabbitTemplate` calls the JSON `MessageConverter` to serialize `OrderCreatedEvent`.
2. The converter builds the AMQP body bytes and sets conversion metadata, typically including `contentType=application/json`.
3. `MessagePostProcessor` attaches metadata for observability and processing flow selection.
4. RabbitMQ receives the message at exchange `orders.events` and routes it by `orders.created`.
5. The message lands in queue `notifications.order-created.q` for the listener.

Do not call `setContentType("text/plain")` after JSON conversion unless that is truly the wire format. Incorrect metadata can cause the consumer to reject a valid body.

### 7.5. Consumer Receiving the DTO and Headers

Create `OrderEventListener.java`:

```java
package com.example.conversion;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    @RabbitListener(queues = MessagingConfig.QUEUE)
    public void handle(
            @Payload OrderCreatedEvent event,
            @Header(name = "event-name", required = false) String eventName) {

        System.out.printf(
                "[CONSUMER] type=%s eventId=%s orderId=%s version=%d%n",
                eventName,
                event.eventId(),
                event.orderId(),
                event.schemaVersion()
        );
    }
}
```

`@Payload` marks the parameter receiving the business data. `@Header` extracts metadata separate from the JSON body; it does not alter the payload. In this example, Spring AMQP reads the message, the JSON converter deserializes the body into the DTO, and then the listener infrastructure invokes the corresponding method.

Always validate `schemaVersion` and required fields before writing to a database or sending an email. If a payload converts into a DTO successfully but lacks required business content, **conversion success does not imply validation success**.

### 7.6. Starting Up and Publishing a Message

Create `ConversionApplication.java`:

```java
package com.example.conversion;

import java.util.UUID;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class ConversionApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConversionApplication.class, args);
    }

    @Bean
    ApplicationRunner publishOnce(OrderEventPublisher publisher) {
        return args -> publisher.publish(new OrderCreatedEvent(
                UUID.randomUUID().toString(),
                "order-101",
                1,
                System.currentTimeMillis()
        ));
    }
}
```

Together with `OrderCreatedEvent.java` in section 6.1 and `JsonConversionConfig.java` in section 6.2, these classes form a complete example of the DTO → JSON body → DTO conversion path. Run the application:

```bash
./mvnw spring-boot:run
```

On Windows PowerShell:

```powershell
.\mvnw.cmd spring-boot:run
```

Expected log output is similar to:

```text
[CONSUMER] type=orders.created eventId=... orderId=order-101 version=1
```

Each startup triggers `ApplicationRunner` to publish a new event with a fresh ID. If a message arrives before the listener is ready, it may wait in the queue; do not assume publishing and consuming always happen synchronously on the same thread.

Open the Management UI at `http://localhost:15672` to inspect the queue, consumer count, Ready/Unacked counts, rates, and message details. If the consumer processes very quickly, the Ready count may be 0 even though the message passed through the queue. Do not rely solely on the Ready count to conclude whether conversion occurred.

## 8. @RabbitListener Can Convert Across Two Layers

When using a method-based `@RabbitListener`, there can be **two steps**:

```mermaid
flowchart TD
    A["AMQP Message<br/>byte[] body + MessageProperties"] --> B["AMQP MessageConverter<br/>fromMessage"]
    B --> C["Payload / Spring Messaging Message"]
    C --> D["Listener method argument resolution<br/>and converter if needed"]
    D --> E["handle(@Payload DTO,<br/>@Header String)"]
```

### Layer 1 — AMQP MessageConverter

The listener container receives `org.springframework.amqp.core.Message`, then applies the AMQP converter to interpret the body. With a JSON converter, this layer can turn the JSON body into a DTO or an intermediate structure based on metadata and target type context.

### Layer 2 — Method Parameter Resolution

Spring processes `@Payload` and `@Header` annotations and maps the payload to the method parameters. In certain configurations, **Spring Messaging method argument conversion** may participate in this step.

This explains why:

- The converter on `RabbitTemplate` and the converter on the **listener factory** must be compatible.
- Declaring an `org.springframework.messaging.converter.MessageConverter` bean does not mean you have changed `RabbitTemplate`'s converter.
- A method with a concrete parameter type like `OrderCreatedEvent` helps the JSON converter know the target type; when a listener has multiple payload parameters, ambiguous interfaces/generics, or multiple overloads, type inference can become unclear.

### Type Inference and Type Headers

The Jackson converter can use type metadata sent by the producer (such as Spring AMQP type headers) or **the parameter type inferred from the listener method**. Precedence rules depend on the converter, type mapper configuration, and target type compatibility. Never treat every externally supplied type header as trustworthy.

For example, if a producer sends a type header containing its internal Java package/class name, a consumer in a different service may **not have that class**. A better design is to build a stable JSON contract, determine the target type on the consumer side, or use a controlled logical type ID mapping (`order-created-v1`).

**Do not confuse a class-name header with a business event name.** A header like `event-name=orders.created` is application-defined metadata; it does not mean Jackson automatically knows which class to deserialize into.

## 9. Common Conversion Boundary Pitfalls

### 9.1. The Wire Format Is the Contract; the Java Class Is an Implementation

Two services can use different class names while understanding the same JSON:

```json
{
  "eventId": "evt-002",
  "orderId": "order-202",
  "schemaVersion": 1,
  "occurredAtEpochMillis": 1764000000000
}
```

A Kotlin, Java, Python, or Go consumer does not need to know that the producer has a class named `OrderCreatedEvent`. Therefore, the contract should specify **field names, JSON types, semantics, required fields, and versioning rules**, rather than just sharing a Java serialized object.

### 9.2. Content Type Is Metadata Used to Choose How to Read the Body

| Actual body | Declared content type | Consequence |
| --- | --- | --- |
| Valid JSON object | `application/json` | The JSON converter has a clear basis to interpret the data |
| Plain text string | `text/plain` | A text converter can return `String` |
| Binary bytes | `application/octet-stream` | The receiver needs a custom codec or `byte[]` handling |
| Non-JSON text | `application/json` | The JSON converter may throw a parse/conversion error |
| JSON bytes | No proper content type declared | Behavior depends on the converter; may return bytes or fail |

Do not force a fake `contentType` just to "get past" a listener. Fix producer serialization and the consumer converter so they align.

### 9.3. Schema Mismatches Do Not Always Surface as Conversion Errors

Suppose a producer adds `paymentMethod` or changes `orderId` from a string to an object. The JSON may still parse, yet:

- An older consumer might ignore the new field, depending on `ObjectMapper` configuration.
- The consumer might fail due to an incompatible type.
- The consumer might receive `null` or a default value and trigger a business error later.
- A new enum value might cause mapping to fail.

You need a **forward/backward compatibility** strategy, field versioning, contract testing, and required-data verification. Do not rely on Jackson defaults across all versions.

### 9.4. Encoding and Large Payloads

- For text/JSON, standardize on UTF-8 and the matching content type.
- For binary/Avro/Protobuf, use a schema-aware codec and appropriate metadata; a JSON converter cannot automatically understand bytes in other formats.
- Avoid sending large object graphs or large files directly inside messages unless necessary. Store large payloads in object storage and send an ID/URI with controlled access.
- Avoid logging the entire body when it contains personal data, tokens, or payment details; use event ID, schema version, and size for tracing.

## 10. Do Conversion Errors Happen Before or Inside @RabbitListener?

This distinction is critical when designing retries and dead-lettering:

```mermaid
flowchart TD
    A["Broker delivers message"] --> B["Converter parses body"]
    B -->|"Success"| C["Resolve @Payload/@Header"]
    B -->|"Failure"| E["Listener container<br/>error handling"]
    C -->|"Success"| D["Invoke handle business logic"]
    C -->|"Failure"| E
    D -->|"Success"| F["Ack per container mode"]
    D -->|"Error"| E
    E --> G{"Retry / requeue /<br/>reject / DLQ policy"}
```

A **conversion error** occurs when the body/properties cannot be turned into the target values. When it fails at this stage, **the `handle(...)` method may never have been invoked at all**. Placing a `try/catch` inside the listener method will not catch every deserialization error.

Examples:

- The producer sends the body `not-json` with content type `application/json`; JSON parsing fails.
- The JSON is valid, but `orderId` is an object while the DTO expects a `String`.
- A type header references a non-existent or untrusted class.
- The consumer requires a class that cannot be instantiated under the converter's configuration.

A **business error** happens after the payload has been validly converted: DB timeout, HTTP 503, failed business validation. Both error groups require **different handling policies**:

| Error | Recoverable by retrying the exact same message? | Typically appropriate handling |
| --- | --- | --- |
| Malformed JSON | Usually no | Reject/quarantine/DLQ, investigate producer/schema |
| Schema incompatibility | Usually no until contract/code is fixed | Isolate message, deploy compatible consumer or migration |
| Untrusted type header | Must not retry infinitely | Reject safely, raise security and contract alerts |
| Temporary DB disconnect | Possibly | Bounded retry, backoff, circuit breaker if needed |
| External API returns 429/503 | Possibly | Retry with backoff, max attempts, and DLQ when exhausted |
| Duplicate event received | No need to re-execute side effects | Idempotency/deduplication and ack based on business outcome |

The Spring AMQP listener container has an error handler and mechanisms for handling fatal conversion exceptions; exact reject/requeue behavior depends on the version, `defaultRequeueRejected`, retry advice, and the thrown exception. Do not assume **every conversion error automatically goes to a DLQ**. A DLQ only receives messages when appropriate reject/nack/expiration happens and the broker has an active DLX and binding configured.

### Poison Messages and Retry Loops

A corrupted JSON message will **not fix itself** when redelivered. If infinite requeue is configured, the same message can enter an error loop, consuming worker resources and blocking the queue.

Good design practices:

1. Classify conversion errors as non-recoverable structural errors or transient configuration issues.
2. Retry with a strict bound only when there is reason to believe retrying will succeed.
3. Route invalid messages to a **DLQ/quarantine** for analysis alongside `messageId`, `correlationId`, version, and failure cause.
4. Alert when conversion error rates spike after a schema rollout.
5. When replaying messages after fixing a converter, continue using idempotency keys to avoid duplicate side effects.

## 11. Security in Data Conversion

Message bodies and headers may originate from other applications or pass through multiple systems. Never treat them as unconditionally trustworthy.

### 11.1. Restrict Java Native Serialization

Do not use native `Serializable` as an inter-service wire format merely to avoid configuring JSON. Deserializing untrusted classes carries risks of executing unintended behavior and couples services to Java/classpath versions.

If you must interoperate with legacy data, restrict the deserializable classes, lock down broker connection permissions, verify message origins, and build a migration plan toward a schema-backed wire format.

### 11.2. Do Not Trust Arbitrary Type Headers

JSON converters/type mappers may use type headers. If a consumer dynamically loads classes based on values supplied by an external producer, it risks being forced to process unintended types.

Appropriate safeguards:

- Use an explicit target DTO in the listener whenever possible.
- If using type ID mapping, choose registered/whitelisted logical IDs.
- Restrict trusted packages or configure the type mapper with an allowlist of classes.
- Never set `trustedPackages("*")` indiscriminately in environments handling untrusted messages.
- Combine with business validation and payload size limits.

### 11.3. Protect Sensitive Content

Do not print entire customer JSON payloads, access tokens, or payment details to the console on parse failure. Log enough for investigation using `eventId`, `messageId`, routing key, queue, content type, schema version, exception type, and trace ID while adhering to data policies.

## 12. Observing and Verifying Through Experiments

### Experiment A — SimpleMessageConverter with String

With only the default AMQP starter configured, send:

```java
rabbitTemplate.convertAndSend(
    "demo.events",
    "demo.hello",
    "Hello Spring AMQP"
);
```

Receive using `@RabbitListener(queues = "demo.hello.q")` with a `String` parameter. Inspect the message body and content type in the RabbitMQ Management UI. **What to observe:** `String` can be converted to text bytes and back to `String` without needing a JSON DTO.

### Experiment B — JSON Object → DTO

Use the JSON converter and the `OrderCreatedEvent` example from section 7. In the Management UI, observe the JSON `content_type`, headers, body, and incoming/acked message counts.

If the listener runs very fast, the queue may empty immediately. Do not use queue depth alone to infer whether a message arrived or not.

### Experiment C — Intentionally Sending a Wrong Content Type or Body

On a **dedicated lab queue** (to avoid clogging business queues), send a non-JSON body labeled as JSON:

```java
MessageProperties properties = new MessageProperties();
properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);

Message invalid = new Message(
    "not-json".getBytes(StandardCharsets.UTF_8),
    properties
);

rabbitTemplate.send(
    "lab.events",
    "lab.invalid-json",
    invalid
);
```

The JSON consumer will fail to parse valid data in this scenario. Observe the stack trace, error handler, and reject/requeue/DLQ outcome. **Do not enable infinite requeue** for poison messages in the lab.

### Experiment D — Schema Version Changes

Have the producer send JSON with a new field or a changed type for `orderId`. Run the consumer with the older DTO and check:

- Does conversion fail?
- Is the new field retained, ignored, or rejected with an error?
- Do any required fields receive `null`/default values?
- Can a dual-version compatible consumer be deployed before updating the producer?

Conclusion: **successful JSON parsing does not guarantee a message is valid for business logic**, and a conversion failure may not appear where expected if `ObjectMapper` is configured differently.

## 13. Common Configuration Mistakes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Listener expects DTO but gets `byte[]` or conversion error | Producer uses JSON while consumer still uses `SimpleMessageConverter` | Check `MessageConverter` bean, content type, listener container factory |
| `NoSuchMessageConverter` or ambiguous bean | Wrong interface imported or multiple converter beans with no clear choice | Check `org.springframework.amqp.support.converter` package and Boot config |
| JSON parse error | Body is not JSON, data corrupted, wrong encoding | Inspect content type, raw bytes, producer-side codec |
| Type/class mapping error | Type headers contain a different or untrusted package/class | Define target DTO, logical IDs, and trusted mapping |
| Listener method is never called | Conversion or parameter binding fails before invocation | Check listener container exceptions, error handler, and DLQ |
| Adding a JSON field breaks older consumers | `ObjectMapper` rejects unknown fields or schema is incompatible | Check contract and unknown-field handling config |
| Consumer runs with wrong or null data | Schema drift or missing validation | Add `schemaVersion`, check required fields and validation |
| Producer logs send but queue has no message | Wrong routing key/binding or broker rejected publish | Check publisher confirms/returns and topology; conversion does not guarantee routing |
| Failed message redelivered infinitely | Unbounded requeue/retry | Classify conversion failures, use bounded retries, DLQ/quarantine |
| Two services use different class names so JSON fails to deserialize | Relying on Java class type headers instead of a JSON contract | Use a stable schema and explicit type mapping |

## 14. Conversion Contract Design Checklist

Before promoting a new event type to production, answer these questions:

1. **What is the body?** JSON, String, Avro, Protobuf, or binary? Is the encoding explicitly specified?
2. **Is the content type accurate?** Is any producer sending bytes while declaring a different format?
3. **Where is the converter configured?** Do `RabbitTemplate` and the listener container factory use compatible configurations?
4. **Is the DTO/schema versioned?** How are required fields, optional fields, enums, nulls, timestamps, and numeric types specified?
5. **Are type headers trustworthy?** Is there an explicit whitelist/target type, or is there a risk of deserializing arbitrary classes?
6. **At which layer are conversion errors handled?** Does the listener's error handler distinguish poison messages from transient errors?
7. **Does the DLQ actually work?** Have the DLX, binding, retention, alerts, and replay procedure been tested?
8. **What about reliability beyond conversion?** Are publisher confirms/returns, acks, idempotency, and outbox appropriate for the business domain?
9. **How is data observed?** Do logs record event ID, schema version, queue, content type, and errors without exposing sensitive payloads?
10. **Has cross-version contract testing been done?** Can an old consumer process a new event and a new consumer process an old event?

## 15. Summary

`MessageConverter` is the boundary between **Java objects** and **AMQP messages carrying body bytes and metadata**:

```text
Producer Java object
   → Spring AMQP MessageConverter.toMessage(...)
   → AMQP body + properties + headers
   → RabbitTemplate publish(exchange, routingKey)
   → RabbitMQ exchange → binding → queue
   → Spring AMQP MessageConverter.fromMessage(...)
   → @RabbitListener parameter resolution
   → DTO in business method
```

**`SimpleMessageConverter`** suits basic text/bytes; for inter-service DTOs, **a JSON converter and a unified schema** are far easier to maintain than Java native serialization. Configure both sides properly, keep content type/encoding consistent, restrict trusted types, and handle conversion errors deliberately.

Successful conversion **does not prove that a publish was confirmed by the broker or that business processing succeeded**. Building a reliable asynchronous system still requires proper exchange/queue/binding setup, publisher confirms/returns, consumer acknowledgements, retry/dead-letter handling, transactions/outbox, idempotency, and end-to-end monitoring.

### Official Documentation

- [Spring AMQP Reference — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP — Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
