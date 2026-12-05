# Versioned JSON Converters: Jackson2JsonMessageConverter or JacksonJsonMessageConverter

When integrating RabbitMQ with Spring AMQP, calling `RabbitTemplate.convertAndSend(...)` with a Java object does not automatically turn that object into JSON. Likewise, `@RabbitListener` receiving a DTO only works when the message conversion layer knows how to transform bytes from RabbitMQ into the target Java type. Confusion grows easily when Spring AMQP documentation across different versions uses two very similar class names: **`Jackson2JsonMessageConverter`** and **`JacksonJsonMessageConverter`**.

This lesson belongs to the **Data Conversion** chapter of the **SPRING_AMQP** module. It helps you choose the JSON converter matching your actual Spring AMQP version, configure it consistently across `RabbitTemplate` and `@RabbitListener`, understand body/properties/headers, handle producer–consumer compatibility, and diagnose conversion errors before applying retries, acknowledgements, or dead-lettering in a reliable asynchronous system.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the exact `spring-amqp`, `spring-rabbit`, and Jackson versions present in your application.
2. Choose **`Jackson2JsonMessageConverter`** for the Jackson 2 line, or **`JacksonJsonMessageConverter`** for the Jackson 3 line.
3. Distinguish conversion on `RabbitTemplate`, on the listener container, and during `@RabbitListener` method argument resolution.
4. Explain the roles of the JSON body, `contentType`, `contentEncoding`, and type identification headers such as `__TypeId__`.
5. Write producer–consumer examples with DTOs, handle missing or mismatched metadata, and ensure non-Java producers/consumers can still read payloads.
6. Plan converter upgrades, test deserialization failures, and handle invalid messages without accidentally creating an infinite retry loop.

## 2. Where Does MessageConverter Sit in the Message Path?

RabbitMQ transmits **the message body as a `byte[]`**. Exchanges route based on routing keys, bindings, and headers; the broker normally does not care whether the body bytes represent JSON or a Java object.

~~~mermaid
flowchart LR
    O["OrderCreated<br/>Java object"] --> CT["RabbitTemplate.convertAndSend<br/>JSON MessageConverter"]
    CT --> MSG["AMQP Message<br/>body: UTF-8 JSON bytes<br/>properties: contentType<br/>headers: type metadata if present"]
    MSG --> EX["RabbitMQ<br/>exchange → queue"]
    EX --> CL["Listener container<br/>JSON MessageConverter"]
    CL --> DTO["OrderCreated<br/>Java DTO"]
    DTO --> H["@RabbitListener<br/>business logic"]
~~~

On the producer side, `convertAndSend(exchange, routingKey, object)` asks `MessageConverter` how to build an `org.springframework.amqp.core.Message` from the object. On the consumer side, the listener container uses the configured converter to read the message; the method invocation layer may perform an additional conversion step before calling `@RabbitListener`.

| Component | Primary Responsibility | Does Not Do Automatically |
|---|---|---|
| `RabbitTemplate.send(..., Message)` | Sends a pre-built message with body and properties | Does not JSON-serialize the body |
| `RabbitTemplate.convertAndSend(..., Object)` | Calls converter to build a `Message`, then publishes | Does not default to JSON unless configured |
| AMQP `MessageConverter` | Maps object ↔ body bytes and certain metadata | Does not create queues or bindings |
| `@RabbitListener` | Receives the message processed by the listener container and invokes the method | Does not guarantee a valid object merely because the broker routed it |
| RabbitMQ broker | Routes, stores, and delivers messages | Does not interpret Java DTOs by default |

**Do not confuse:** `org.springframework.amqp.support.converter.MessageConverter` is the **Spring AMQP** API; `org.springframework.messaging.converter.MessageConverter` is a different API used during Spring Messaging processing. Meanwhile, `MappingJackson2HttpMessageConverter` is for HTTP MVC, not a converter to configure directly on `RabbitTemplate`.

## 3. Version Decision Matrix

| Spring AMQP Version | Appropriate JSON Converter | Corresponding Jackson | Notes |
|---|---|---|---|
| **3.x line**, including 3.1/3.2 | `Jackson2JsonMessageConverter` | Jackson **2.x**, `com.fasterxml.jackson...` namespace | Class name includes **2**; do not substitute `JacksonJsonMessageConverter` from newer examples |
| **4.0+ line**, when using Jackson 3 | `JacksonJsonMessageConverter` | Jackson **3.x**, `tools.jackson...` namespace | New class introduced in Spring AMQP 4.0; use the matching branch's configuration |
| **Spring AMQP 4.0 with legacy Jackson 2 code** | `Jackson2JsonMessageConverter` is still present, marked **deprecated for removal** in the 4.0 API | Jackson 2 | Plan migration; deprecation does not mean the class is already deleted |
| **Post-4.0 releases** | Check the Javadoc for the **exact resolved version** | Per BOM/dependency tree | Do not assume Jackson 2 classes remain in all future versions |

**Verification basis:** Spring AMQP 3.2 documentation describes `Jackson2JsonMessageConverter` using Jackson 2; Spring AMQP 4.0 documentation introduces `JacksonJsonMessageConverter` for Jackson 3. In the 4.0 API, the base classes `AbstractJackson2MessageConverter`, `Jackson2JsonMessageConverter`, and the `Jackson2JavaTypeMapper` family are marked **deprecated for removal** in favor of the Jackson 3 family. That marker signals the need to migrate; check the target release notes/Javadoc for the exact removal version.

Never choose a converter solely based on **Spring Boot's major version** or because you spot a `jackson-databind` artifact on the classpath. In your running project, inspect the **resolved Spring AMQP version**, the Jackson line in use, and the actual dependency management configuration.

### Dependency Self-Verification Workflow

With Gradle:

~~~powershell
.\gradlew.bat dependencyInsight --dependency spring-rabbit --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency spring-amqp --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency jackson-databind --configuration compileClasspath
~~~

With Maven:

~~~bash
./mvnw dependency:tree
./mvnw help:effective-pom
~~~

Include the module path in the task if your project has multiple modules. On macOS/Linux use `./gradlew`; on Windows use `.\gradlew.bat` or `mvnw.cmd`. Inspect the **selected/resolved** version and selection reason in the dependency graph rather than just reading a version declared in one build file.

In your IDE, open `Jackson2JsonMessageConverter` or `JacksonJsonMessageConverter`: if a class is absent from the resolved jar, imports will fail to compile. Never solve that by arbitrarily pinning a Spring AMQP artifact version outside the BOM; first verify the compatible Spring Boot/Spring Framework line.

## 4. Spring AMQP 3.x Line: Configuring Jackson2JsonMessageConverter

The example below applies to **Spring AMQP 3.x applications** using Jackson 2 and `spring-boot-starter-amqp`. Do not combine this configuration with the Jackson 3 configuration in section 5 within the same application.

~~~java
package com.example.orders.config;

import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AmqpJsonConfiguration {

    @Bean
    MessageConverter amqpJsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
~~~

Here `MessageConverter` is imported from **`org.springframework.amqp.support.converter`**. `Jackson2JsonMessageConverter` manages its own default mapper. If you need `JavaTimeModule`, custom field naming rules, or non-default deserialization policies, configure a Jackson 2 `ObjectMapper` and pass it into the converter; do not assume the `ObjectMapper` bean used for HTTP is automatically shared with this converter.

Illustrative Jackson 2 mapper setup if customization is needed:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

ObjectMapper jackson2Mapper = JsonMapper.builder()
        .findAndAddModules()
        .build();

Jackson2JsonMessageConverter converter =
        new Jackson2JsonMessageConverter(jackson2Mapper);
~~~

This snippet illustrates instantiation rather than adding a second bean verbatim to the prior configuration. `findAndAddModules()` only discovers Jackson modules already present on the classpath; it does not turn arbitrary Java types into valid wire contracts. Date/time modules and `BigDecimal` serialization should always be tested against real DTOs.

If your IDE marks `Jackson2JsonMessageConverter` as deprecated after upgrading to Spring AMQP 4.0, treat that as a cue to follow the Jackson 3 migration guide in the next section; do not delete the old converter while still passing a Jackson 2 `ObjectMapper` import to the new class.

## 5. Spring AMQP 4.x Line: Configuring JacksonJsonMessageConverter

For **Spring AMQP 4.0+ supporting Jackson 3**, the newly introduced class is **`JacksonJsonMessageConverter`** in the same Spring AMQP package:

~~~java
package com.example.orders.config;

import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AmqpJsonConfiguration {

    @Bean
    MessageConverter amqpJsonMessageConverter() {
        return new JacksonJsonMessageConverter();
    }
}
~~~

The **real difference** lies in the underlying Jackson library:

| Component | Jackson 2 | Jackson 3 |
|---|---|---|
| AMQP converter | `Jackson2JsonMessageConverter` | `JacksonJsonMessageConverter` |
| Mapper passed to converter | `com.fasterxml.jackson.databind.ObjectMapper` | `tools.jackson.databind.ObjectMapper` or matching mapper |
| Converter base class | `AbstractJackson2MessageConverter` | `AbstractJacksonMessageConverter` |
| Concrete type metadata mapper | `DefaultJackson2JavaTypeMapper` family | `DefaultJacksonJavaTypeMapper` family |
| Can copy configuration verbatim from the other line | No | No |

`JacksonJsonMessageConverter` can accept a customized Jackson 3 mapper if needed, but check the **constructor/Javadoc for your exact version** to supply the proper `ObjectMapper` type and Jackson 3 APIs. Jackson 2's `com.fasterxml.jackson.databind.ObjectMapper` cannot be passed into an API expecting `tools.jackson.databind.ObjectMapper` merely by renaming the converter.

For example, do not do this:

~~~java
// WRONG if the converter requires a Jackson 3 ObjectMapper:
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;

ObjectMapper jackson2Mapper = new ObjectMapper();
// new JacksonJsonMessageConverter(jackson2Mapper); // Wrong mapper type.
~~~

This is an **intentionally broken example**, not runnable code. If an application must temporarily run Jackson 2 and Jackson 3 side by side during an upgrade, explicitly qualify the mapper version for each API, verify the dependency tree, and avoid relying on simple class names alone.

## 6. Choosing a Consistent Converter for RabbitTemplate and @RabbitListener

In a Spring Boot application using auto-configuration, declaring a Spring AMQP `MessageConverter` bean is the standard way for the auto-configured `AmqpTemplate` to adopt that converter. On the listener side, verify that `RabbitListenerContainerFactory` is configured with the same or a compatible converter. Never assume a manually instantiated bean automatically picks up all Boot defaults.

### 6.1. Sample DTO

Use a `record` if your project targets a Java version supporting it:

~~~java
package com.example.orders.message;

import java.math.BigDecimal;

public record OrderCreated(
        String eventId,
        String orderId,
        BigDecimal total,
        int schemaVersion) {
}
~~~

Logical payload example:

~~~json
{
  "eventId": "evt-1001",
  "orderId": "O-1001",
  "total": 250000,
  "schemaVersion": 1
}
~~~

The JSON above is a **data contract**, not a Java object dump. All parties must agree on the semantics of `total` (currency unit, rounding), required fields, `schemaVersion`, and how new fields will be added over time.

### 6.2. Producer Using convertAndSend

~~~java
package com.example.orders.publisher;

import com.example.orders.message.OrderCreated;
import java.math.BigDecimal;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish() {
        OrderCreated event = new OrderCreated(
                "evt-1001", "O-1001", new BigDecimal("250000"), 1);

        rabbitTemplate.convertAndSend(
                "orders.events",    // Declared exchange.
                "order.created",    // Routing key.
                event);
    }
}
~~~

When `RabbitTemplate` uses a matching JSON converter, the body is encoded as JSON bytes, typically with `contentType = application/json`. The converter may attach type-mapping headers depending on its configuration. Calling `convertAndSend` does not automatically create exchanges, queues, or bindings; declare the topology so messages route to the queue.

If `RabbitTemplate` is still using `SimpleMessageConverter`, behavior for a `Serializable` POJO differs from a JSON converter. For an object with no supported conversion path, the operation can fail. Always inspect the bytes and metadata of the **actual message** rather than guessing from method names.

### 6.3. Listener Receiving the DTO

~~~java
package com.example.orders.consumer;

import com.example.orders.message.OrderCreated;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    @RabbitListener(queues = "orders.created.q")
    public void onOrderCreated(OrderCreated event) {
        if (event.schemaVersion() != 1) {
            throw new IllegalArgumentException("Unsupported event schema");
        }
        // Persist eventId before or inside the processing transaction for deduplication.
        System.out.println("Received order: " + event.orderId());
    }
}
~~~

This listener only works as intended if its container has a compatible JSON converter attached and queue `orders.created.q` is declared and properly bound. A method parameter with a concrete DTO type helps the converter infer the target type, depending on version and listener setup.

**Reliability note:** throwing an exception on an unsupported schema does not automatically mean the broker dead-letters the message. Reject/requeue/retry/DLX behavior depends on the listener container, error handler, and broker setup. Define separate policies for **permanent data errors** versus **transient resource errors**.

## 7. When You Need Explicit Listener Container Factory Configuration

If you are not relying on auto-configuration or have multiple listener factories, attach **the right Spring AMQP `MessageConverter`** to the factory serving `@RabbitListener`:

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderListenerFactoryConfig {

    @Bean
    SimpleRabbitListenerContainerFactory orderListenerFactory(
            ConnectionFactory connectionFactory,
            MessageConverter amqpJsonMessageConverter) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(amqpJsonMessageConverter);
        return factory;
    }
}
~~~

Apply it to the listener:

~~~java
@RabbitListener(
    queues = "orders.created.q",
    containerFactory = "orderListenerFactory")
public void handle(OrderCreated event) {
    // ...
}
~~~

This snippet works with **either** JSON converter, since the parameter uses Spring AMQP's shared `MessageConverter` interface. In Spring Boot, creating a factory completely from scratch can bypass Boot's built-in customizations for concurrency, message conversion, retries, acknowledgements, observation, or transactions. In production projects, check how to use the **listener factory configurer** for your exact Spring Boot version and override only what you need.

In Spring AMQP versions supporting `@RabbitListener(messageConverter = "...")`, you can specify the converter bean name directly on the annotation:

~~~java
@RabbitListener(
    queues = "orders.created.q",
    messageConverter = "amqpJsonMessageConverter")
public void handle(OrderCreated event) {
    // ...
}
~~~

This does not mean both factory and annotation overrides should appear together. Pick one clear strategy, verify that the `messageConverter` attribute exists in your Spring AMQP version, and avoid configuring multiple converters unintentionally.

## 8. Two-Step Conversion Mechanism in @RabbitListener

When a listener uses a **method-level** annotation, data can pass through two steps:

~~~mermaid
flowchart TD
    A["AMQP Message<br/>body = bytes"] --> B["Step 1: AMQP MessageConverter<br/>container factory"]
    B --> C["Spring Messaging payload<br/>object / String / byte[]"]
    C --> D["Step 2: method argument conversion<br/>DefaultMessageHandlerMethodFactory"]
    D --> E["@RabbitListener(OrderCreated event)"]
~~~

**Step 1** uses `org.springframework.amqp.support.converter.MessageConverter` to turn the body and type metadata into the application-level message payload. The JSON converter replaces `SimpleMessageConverter` at this step.

**Step 2** resolves method parameters. The default converter at this layer is typically `GenericMessageConverter` backed by Spring `ConversionService`. These are two distinct concepts; an error like "JSON bytes were received but the method did not receive the DTO" can stem from Step 1 returning a `Map`/`byte[]`, or from Step 2 failing to convert that payload into `OrderCreated`.

Examples:

- Listener accepts `org.springframework.amqp.core.Message`: you read `getBody()` and `getMessageProperties()` directly; do not expect the body to already be a DTO.
- Listener accepts `String`: if you want the raw JSON string, understand that the converter may turn JSON into an object or string depending on content/type; a `String` signature alone does not guarantee receiving untouched JSON text.
- Listener accepts `OrderCreated`: requires a suitable JSON converter, matching schema, and resolvable target type.
- Class-level `@RabbitListener` with multiple `@RabbitHandler` methods: handler selection relies on the converted payload type, making type metadata and class mapping especially critical.

When debugging, inspect the **output of Step 1 conversion** and the method signature before adding a custom `ConversionService`. Many issues are solved simply by configuring the right AMQP JSON converter without touching Step 2.

## 9. Message Body, contentType, and Encoding

A JSON converter writes/reads **bytes**, while `MessageProperties` tells the consumer how to interpret those bytes.

| Component | Example Value | Role |
|---|---|---|
| `body` | `{"orderId":"O-1001"}` encoded in UTF-8 | Exchanged data |
| `contentType` | `application/json` | Hints the right converter/format |
| `contentEncoding` | `UTF-8` if set | Character decoding rule; may also appear as `charset` parameter in `contentType` |
| `__TypeId__` (header) | `com.example.orders.message.OrderCreated` or alias | Type metadata sent by Spring if configured |
| `correlationId` | `checkout-42` | Links workflows/requests; does not replace type metadata |
| `schemaVersion` | `1` inside body | Application's JSON contract version |

**Not all JSON messages are required to carry `__TypeId__`.** That header is metadata tied to Spring's type mapper mechanism. A Node.js, Go, or Python producer typically sends only a JSON body with `contentType`; the Java side must determine the target type via the listener method signature, a class mapper, or the contract.

### 9.1. Sending JSON Manually with send(...)

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

String json = """
        {"eventId":"evt-1001","orderId":"O-1001",
         "total":250000,"schemaVersion":1}
        """;

MessageProperties properties = new MessageProperties();
properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
properties.setContentEncoding(StandardCharsets.UTF_8.name());

Message message = new Message(
        json.getBytes(StandardCharsets.UTF_8), properties);

rabbitTemplate.send("orders.events", "order.created", message);
~~~

`RabbitTemplate.send(..., Message)` **does not invoke a converter to JSON-serialize a POJO**; the body here is already UTF-8 JSON bytes. When a producer constructs the body manually, that producer is responsible for ensuring `contentType`, charset, and schema match consumer expectations.

### 9.2. What If contentType Is Not JSON?

A JSON converter typically checks `contentType` before decoding. For unsupported content types, some versions return raw `byte[]` and log a warning; for malformed JSON or incompatible DTO types, the converter may throw an exception. Do not assume every wrong `contentType` emits the same error or always routes to a DLQ.

Some Spring AMQP versions include a mechanism to **assume `application/json`** when `contentType` is missing or defaults to `application/octet-stream`, governed by options such as `assumeSupportedContentType`. Because defaults vary by version, a solid inter-service contract should **set `contentType` explicitly** when sending JSON and verify behavior on the actual version in use.

### 9.3. Charsets and Vietnamese / Unicode Characters

Wire JSON should standardize on UTF-8. When encoder and decoder use different charsets, fields such as `customerName = "Nguyễn An"` can get corrupted even when the JSON structure looks intact. Converters may consult `contentEncoding`, a `charset` parameter on `contentType`, or a default charset in an order documented per release.

Test accented characters, emojis, escaped characters, and long strings end-to-end across **producer → RabbitMQ → consumer**, rather than testing only ASCII names.

## 10. Type Inference, __TypeId__, and Deserialization Safety

Spring AMQP has a type mapping mechanism to turn JSON into Java classes. Converters may store a class name or logical type ID in the `__TypeId__` header; related headers may also describe key/value types for collections and maps.

### 10.1. When the Listener Infers the Type from the Method

For a `@RabbitListener` method with **a single concrete payload parameter**, Spring AMQP can infer the target type `OrderCreated` and prioritize it over any type header from the producer. That is why two services can use DTOs in different packages and still read the same JSON body as long as schemas are compatible.

However, type inference has limitations, especially with:

- Parameters typed as interfaces or abstract classes.
- Complex nested generics/collections lacking sufficient runtime type information.
- Class-level `@RabbitListener` with multiple `@RabbitHandler` methods.
- Listeners receiving payloads via custom conversion pipelines.

When the inferred type is insufficient, the converter may fall back to type headers, a default type, or a configured `ClassMapper`/`JavaTypeMapper`. Never design inter-service contracts around the producer's Java fully qualified class name, since class names and packages vary across applications.

### 10.2. Using Logical Type Aliases Instead of Java Class Names

One design approach uses stable aliases like `order-created.v1` mapped to DTOs within each service. Spring AMQP provides `DefaultClassMapper` and id–class mappings; conceptually:

~~~text
Producer A:
  body: {"eventId":"evt-1001","orderId":"O-1001",...}
  __TypeId__: "order-created.v1"

Consumer B:
  "order-created.v1" -> com.billing.contract.OrderCreatedEvent
~~~

Each side must use the **mapper matching its Jackson branch** and agree on the alias convention. If you prefer not to exchange Spring-specific type headers, use an application-level `eventType` field or schema version in the body/headers and configure explicit target listener types. Either way, define clear rules for missing fields, new fields, and incompatible schemas.

### 10.3. Never Trust Type Headers from Untrusted Sources

A producer can send any arbitrary `__TypeId__` header. If a converter loads classes and deserializes them without proper restrictions, the application risks instantiating unintended types. Spring AMQP provides safeguards such as `trustedPackages` to restrict which packages are allowed when mapping type headers.

- Declare a **narrow** list of trusted packages matching your application DTOs.
- Avoid configuring `*` to trust all packages in environments receiving untrusted messages.
- Never treat a message header as proof of producer identity; connection/vhost permissions and message security must be enforced separately.
- When a listener has an **inferred concrete type**, prefer the known code type over trusting a Java class name supplied by the sender, if the contract allows it.
- Defaults for `trustedPackages` and constructors can vary by version and configuration path; check the Javadoc and actual config before claiming how a converter is protected.

## 11. Migrating from Jackson 2 to Jackson 3

Switching the converter is **one piece** of the migration; it is more than changing a single import name.

| Item | Before Migration | Work Required | Completion Evidence |
|---|---|---|---|
| BOM/dependencies | Running Spring AMQP and Jackson 2 | Select an AMQP/Boot branch supporting Jackson 3; read release notes | Consistent dependency tree |
| Converter | `Jackson2JsonMessageConverter` | Switch to `JacksonJsonMessageConverter` | Code compiles against new class |
| ObjectMapper | `com.fasterxml.jackson...` | Use equivalent Jackson 3 mapper/modules | Mapper deserializes DTO accurately |
| Class/type mapping | `DefaultJackson2JavaTypeMapper` | Use equivalent Jackson 3 API where needed | Header aliases and class mappings work |
| JSON schema | Existing JSON bodies | Compare serialized bytes, field names, numbers, dates/times | Old and new producers stay compatible |
| Converter wiring | Template + listener container | Confirm both use the intended converter | Integration test sends/receives POJOs |
| Retry/DLQ | Deserialization error messages | Verify error handler/requeue/reject behavior | Bad payloads do not cause infinite loops |
| Observability | Pre-upgrade logs/metrics | Track conversion errors, latency, DLQ | Before/after comparison metrics available |

### 11.1. Changes That Commonly Cause Breakage

**Wrong mapper namespace:** Spring AMQP 4 uses the Jackson 3 converter while code still passes `com.fasterxml.jackson.databind.ObjectMapper`. This fails as a Java compile-time type error.

**Missing modules for special data types:** The new Jackson mapper is not configured equivalently to the old one, changing how `Instant`, `LocalDateTime`, enums, or custom serializers behave. Standardize wire encoding and test with real payloads.

**Type headers carrying old Java class names:** A newer producer uses a different class/package and older consumers fail to recognize the type name. Verify type precedence or adopt logical aliases/schema versions.

**Producer and consumer deployed at different versions:** JSON bodies may remain compatible across branches while type headers and deserialization rules differ. Verify both *old producer → new consumer* and *new producer → old consumer* directions during rolling deployments.

**JSON POJO mismatch with DTO:** Field name differences, missing constructors, nested generics, or numeric fields overflowing types. Compiling cleanly does not prove wire compatibility.

### 11.2. Upgrade Test Matrix

| Producer | Consumer | What to Verify |
|---|---|---|
| Jackson 2 | Jackson 2 | Baseline continues working |
| Jackson 2 | Jackson 3 | New consumer reads JSON/headers from old producer |
| Jackson 3 | Jackson 2 | Old consumer reads messages from new producer during rolling deploy |
| Jackson 3 | Jackson 3 | Fully upgraded path works |
| Non-Java JSON producer | Spring AMQP consumer | DTO is inferred from method or mapper without relying on producer Java class names |

Do not merely check that `JacksonJsonMessageConverter` constructs without error. Inspect **actual JSON bytes and properties**, how Jackson handles nulls/unknown fields, encoding, and listener behavior on unsupported schemas.

## 12. Handling Conversion Errors in Asynchronous Systems

Conversion errors can occur **before the `@RabbitListener` method body runs**. For example, a syntactically broken JSON body:

~~~text
{"eventId":"evt-1001","orderId":}
~~~

Or valid JSON where the DTO requires `orderId` per application validation rules:

~~~json
{
  "eventId": "evt-1001",
  "total": 250000,
  "schemaVersion": 1
}
~~~

The first case fails during parsing/deserialization. The second case may deserialize into an object yet **violate the business contract**; Jackson does not enforce all validation constraints automatically unless explicitly configured or checked.

~~~mermaid
flowchart TD
    M["Message from queue"] --> C{"AMQP JSON converter succeeds?"}
    C -->|No| ERR["Conversion error<br/>before listener method"]
    C -->|Yes| L["@RabbitListener DTO"]
    L --> V{"Schema and data valid?"}
    V -->|No| BAD["Business validation error"]
    V -->|Yes| OK["Execute business logic"]
    ERR --> POLICY["Error handler / reject / retry / DLX<br/>per actual configuration"]
    BAD --> POLICY
    OK --> ACK["Ack per listener mode"]
~~~

| Error Category | Example | Handling Approach |
|---|---|---|
| Malformed JSON | Missing brace, invalid characters | Treat as permanently invalid payload; never requeue infinitely |
| Wrong content type | `text/plain` or binary bytes sent to a JSON consumer | Check producer contract and converter settings |
| Unsafe type header | Class outside trusted packages | Reject/investigate producer and tighten type mapping |
| Incompatible DTO type | JSON object received by listener expecting unmapped interface | Fix DTO/class mapping/type inference |
| Unsupported schema version | `schemaVersion=9` sent to app supporting only v1 | Version routing/compatibility or DLQ for analysis |
| Transient failure outside converter | Database/API unavailable after deserialization | Bounded retry/backoff, idempotency |

Spring AMQP includes `ConditionalRejectingErrorHandler` and mechanisms recognizing certain fatal conversion exceptions in supported versions. Nonetheless, the final outcome (ack, reject, requeue, or dead-letter) depends on the container, error handler, retry interceptor, and broker setup. Never claim that "all JSON errors automatically go to the DLQ."

To reliably recover failed messages:

1. Declare the source queue along with actual DLX/DLQ/bindings.
2. Choose a reject/requeue policy for unrecoverable errors, separate from retries for transient failures.
3. Monitor the DLQ, recording correlation ID/message ID and safe diagnostic error info.
4. After fixing the schema or configuration, follow a replay process with deduplication.

**Note:** Publisher confirms report how the broker handled publishing, while consumer acknowledgements report how delivery was settled per consumer settings. Neither guarantees **exactly-once** processing on its own. For critical events, enforce idempotency by event ID and consider a transactional outbox.

## 13. Hands-On Verification of the Active Converter

### 13.1. Inspecting Body and Properties at the Producer

You can use `RabbitTemplate` with the configured JSON converter and a `MessagePostProcessor` to inspect the message **after conversion and before sending**:

~~~java
OrderCreated event = new OrderCreated(
        "evt-1001", "O-1001", new BigDecimal("250000"), 1);

rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        event,
        message -> {
            var properties = message.getMessageProperties();
            System.out.println("contentType=" + properties.getContentType());
            System.out.println("headers=" + properties.getHeaders().keySet());
            System.out.println("bodyBytes=" + message.getBody().length);
            return message;
        });
~~~

Expected output: `contentType` reflects JSON, `bodyBytes` shows a reasonable length, and type headers may appear depending on the converter/mapper. Printing **header names** helps avoid leaking payloads containing sensitive data. In test environments, you can decode UTF-8 bytes to verify JSON structure when permitted.

### 13.2. Verifying Whether the Consumer Receives a DTO or byte[]

Test each step sequentially:

1. Listener receives `OrderCreated` and asserts `orderId = O-1001`, `schemaVersion = 1`.
2. Send valid JSON **without `__TypeId__`**, with `contentType=application/json`; verify method-based type inference.
3. Send a non-JSON body with `contentType=application/json`; observe the error handler and how the message is settled.
4. Send UTF-8 JSON containing Vietnamese names; confirm characters are not corrupted.
5. Change `schemaVersion` to an unsupported value; verify validation logic and DLQ behavior.
6. Test a Jackson 2 producer against a Jackson 3 consumer if preparing a migration.

To test real behavior rather than only mocking the converter, run a test RabbitMQ instance with dedicated queues/exchanges/bindings matching your target broker version. Pure conversion tests can invoke the converter directly, but **routing, retries, nacks, and DLQs** require integration tests since they involve broker and container behavior.

### 13.3. Unit-Testing Converter Round-Trips

Example checking round-trip conversion **on a converter configured for the active branch**:

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.MessageConverter;
import static org.assertj.core.api.Assertions.assertThat;

MessageConverter converter = /* the application's JSON converter bean */;
OrderCreated original = new OrderCreated(
        "evt-1001", "O-1001", new BigDecimal("250000"), 1);

Message message = converter.toMessage(original, new MessageProperties());

assertThat(message.getMessageProperties().getContentType())
        .contains("json");

Object converted = converter.fromMessage(message);
assertThat(converted).isInstanceOf(OrderCreated.class);
~~~

This snippet is **illustrative test code**, not a full Java class: variables come from test fixtures, and `fromMessage` relies on type headers/mappers. If testing JSON from a non-Spring producer lacking type headers, test the converter with `@RabbitListener` type inference or configure a suitable class mapper; raw `fromMessage` is not guaranteed to infer the DTO on its own.

## 14. Common Errors and Fixes

| Symptom | Common Cause | What to Do |
|---|---|---|
| `Cannot resolve symbol JacksonJsonMessageConverter` | Project still uses Spring AMQP 3.x | Use `Jackson2JsonMessageConverter` for that version or plan an upgrade |
| `Jackson2JsonMessageConverter` deprecated | On 4.0 branch with legacy Jackson 2 API | Follow the migration guide to Jackson 3 |
| `ObjectMapper cannot be converted...` | Mixing Jackson 2 mapper with Jackson 3 converter | Choose the matching `tools.jackson...` or `com.fasterxml...` mapper |
| `ClassCastException` with `LinkedHashMap` | Converter lacks target DTO type information | Configure inferred type, class mapper, headers, or explicit target type |
| Listener receives `byte[]` instead of object | Converter is not JSON, mismatched `contentType`, or miswired bean | Inspect template/container factory wiring and message metadata |
| Dates/times broken or formatted differently | Mapper/module/serialization config differs across services | Align JSON contract and test date/time payloads |
| Consumer reports untrusted type | Type header outside trusted packages | Audit sender and configure allowed package list |
| Failing message keeps requeuing | Retry/error handler does not distinguish permanent payload errors | Bound retries, configure reject and DLQ |
| Publish succeeds yet listener does not run | Wrong exchange/binding/routing key or no active consumer on queue | Check topology, publisher returns, logs, and consumer count |
| `__TypeId__` header carries class name from another package | Using Java class names as wire contract | Prefer listener inferred DTOs or logical aliases with schema versions |

Specifically, **never try to fix a JSON error merely by tweaking the retry policy**. If a payload is permanently undeserializable, retrying the exact same bytes with the same converter will fail repeatedly; fix the producer contract, the converter, or route the message to an appropriate error-handling flow.

## 15. Practice Exercises with Suggested Answers

### Exercise 1 — Choosing the Branch-Appropriate Converter

Your project's resolved `spring-rabbit` belongs to Spring AMQP 3.2, and the IDE cannot find `JacksonJsonMessageConverter`. Should you manually add Spring AMQP 4 to individual dependencies?

**Suggested answer:** No, not just for a class name. On 3.2, use `Jackson2JsonMessageConverter` for Jackson 2. If you want to move to Jackson 3, verify full Spring Boot/Spring Framework/JDK compatibility and upgrade via the BOM and release notes.

### Exercise 2 — Explaining convertAndSend

A producer calls `convertAndSend("orders.events", "order.created", orderEvent)` yet produces a Java-serialized body. Where is the mistake?

**Suggested answer:** Check `RabbitTemplate.getMessageConverter()` or template configuration; `SimpleMessageConverter` does not automatically convert POJOs to JSON. Configure the branch-appropriate JSON converter and inspect the actual `contentType` and body.

### Exercise 3 — Consumer Without the Producer's Class Name

Service A uses DTO `com.checkout.events.OrderCreated`; Service B uses `com.billing.contract.OrderCreated`. Both share the same JSON schema. Does B strictly need A's class?

**Suggested answer:** No. A method-level listener with a single concrete DTO parameter can infer B's target type. Still verify type-precedence/converter settings and actual schemas; never treat a Java class name as an inter-service contract.

### Exercise 4 — Distinguishing Two Conversion Steps

The AMQP converter returns `byte[]`, while the `@RabbitListener(OrderCreated event)` method expects a DTO. Why doesn't the method run automatically?

**Suggested answer:** Converting body bytes into an object is misconfigured; `GenericMessageConverter` at the method-parameter stage does not automatically parse JSON from `byte[]`. Configure the version-appropriate AMQP JSON converter on the listener container or listener annotation.

### Exercise 5 — Securing Type Headers

A message from an untrusted source carries a `__TypeId__` pointing to an internal class outside the contract. Should you enable `trustedPackages("*")` to stop the error?

**Suggested answer:** No. Restrict packages, authenticate sources, use explicit DTOs/controlled type mappings, or reject the message; a broad wildcard expands the set of classes eligible for deserialization.

### Exercise 6 — Jackson 2 → Jackson 3 Migration

Write a test checklist for `OrderCreated` covering `BigDecimal`, `Instant`, Vietnamese text, missing `schemaVersion`, and unknown new fields.

**Suggested answer:** Test both old–new producer/consumer directions, serialized bytes, charset, Jackson time modules, numeric precision, unknown fields/null handling, type headers, DLQ routing, and `schemaVersion` validation. Compiling cleanly is not enough.

### Exercise 7 — How Should JSON Errors Be Retried?

A consumer receives `{"orderId":}` and hits a parser exception. The queue is continuously requeuing. Propose an operational response.

**Suggested answer:** Treat this as a permanent payload error; inspect the message at the source, configure bounded error handling/rejection to a DLQ or quarantine, collect safe metadata for investigation, and replay only after the payload is fixed. Never infinitely retry the broken payload.

## 16. Spring AMQP Project Adoption Checklist

- [ ] Verify the **resolved versions** of `spring-amqp`, `spring-rabbit`, Jackson, the Spring Boot BOM, and the JDK.
- [ ] Pick `Jackson2JsonMessageConverter` for the Jackson 2 line or `JacksonJsonMessageConverter` for the Jackson 3 line matching your version.
- [ ] Check the Jackson mapper namespace: `com.fasterxml.jackson...` and `tools.jackson...` are not drop-in substitutes.
- [ ] Wire the JSON converter onto **both the right `RabbitTemplate`** and **the right listener container factory**/annotation.
- [ ] Confirm bodies are UTF-8 JSON with an explicit `contentType`; monitor `contentEncoding` or charset where needed.
- [ ] Do not assume every JSON message includes `__TypeId__` or that producer and consumer share Java packages.
- [ ] Use explicit DTO/schema versions and field contracts; manage type aliases if the app relies on type headers.
- [ ] Restrict trusted packages when handling untrusted sources; avoid opening `*` indiscriminately.
- [ ] Test Java Time types, `BigDecimal`, nulls, unknown fields, nested collections, and Vietnamese characters.
- [ ] Test mismatched producer/consumer versions during rolling deployments.
- [ ] Distinguish converter errors from routing, connection, publisher confirm, and consumer business-logic errors.
- [ ] Define clear error handlers/retries/requeue/DLX rules for permanently broken payloads to prevent poison-message loops.
- [ ] Read documentation **for your exact version** instead of copying classes from the newest branch into an older project.

## 17. Official References

- [Spring AMQP 3.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): `Jackson2JsonMessageConverter` and Jackson 2.
- [Spring AMQP 4.0 — Message Converters](https://docs.spring.io/spring-amqp/reference/4.0/amqp/message-converters.html): `JacksonJsonMessageConverter` and Jackson 3; Jackson 2 API deprecation details.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): two-step conversion and `@RabbitListener` type inference.
- [Spring AMQP — API/Javadoc](https://docs.spring.io/spring-amqp/api/): constructors, class mappers, and version-specific method changes.
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `RabbitTemplate`, auto-configuration, and `MessageConverter` bean wiring.

**Remember:** `Jackson2JsonMessageConverter` and `JacksonJsonMessageConverter` share the same goal of converting object ↔ JSON message, yet belong to **two different Jackson generations**. Check your Spring AMQP version, pick the compatible class, configure publisher and listener consistently, and test both JSON bodies and type metadata on real message paths. Getting the boundary right between conversion, routing, and acknowledgement makes upgrading Spring AMQP smoother and reduces the risk of misprocessed payloads or infinite retry loops.
