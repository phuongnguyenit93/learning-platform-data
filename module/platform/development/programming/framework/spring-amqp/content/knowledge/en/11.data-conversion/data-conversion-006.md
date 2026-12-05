# Migrating Jackson 2 to Jackson 3 When Upgrading Spring AMQP

In a RabbitMQ system, two applications can send and receive JSON while running different Java library versions. Therefore, when upgrading Spring AMQP from 3.x to 4.x and moving from **Jackson 2** to **Jackson 3**, the goal is not merely renaming the converter class so the code compiles. You must also preserve stability of the **message data contract**, including the JSON body, `contentType`, type headers, and how listeners choose the target Java type to deserialize.

This lesson belongs to the **Data Conversion** chapter of the **SPRING_AMQP** module. You will learn how to replace `Jackson2JsonMessageConverter` with `JacksonJsonMessageConverter`, configure producers using `RabbitTemplate` and consumers using `@RabbitListener`, handle Jackson 3 differences, and verify message exchange while running old and new application versions side by side. The final sections connect this to publisher confirms, retries, dead-lettering, transactions, idempotency, and observability.

**Target outcomes for this lesson:**

1. Accurately identify changes across Spring AMQP 3.x, 4.x, and the corresponding Spring Boot versions.
2. Recognize Jackson 2 APIs that must be replaced, along with the package exception for Jackson annotations.
3. Configure `JacksonJsonMessageConverter` for both `RabbitTemplate` and listeners.
4. Understand the difference between AMQP message conversion and `@RabbitListener` method argument conversion.
5. Handle type headers and test JSON compatibility when producer and consumer upgrade on different schedules.
6. Establish a rollout and rollback process that prevents deserialization failures from causing infinite retries or message loss.

## 1. Why Must Upgrading the JSON Converter Be Treated as a Data Protocol Change?

Suppose Order Service is running Spring Boot 3 and Spring AMQP 3 and publishes an event:

```json
{
  "eventId": "evt-104",
  "orderId": "order-42",
  "schemaVersion": 1
}
```

Notification Service reads that event to send notifications. When Order Service upgrades to Spring Boot 4 and Jackson 3, the body may look identical. However, **message properties** and deserialization rules may change:

```mermaid
flowchart LR
    A["Order Service<br/>Jackson 2 or 3"] --> B["Spring AMQP<br/>MessageConverter"]
    B --> C["AMQP Message<br/>body: JSON bytes<br/>properties: contentType, headers"]
    C --> D{"RabbitMQ exchange"}
    D --> E[("notification.queue")]
    E --> F["Listener container<br/>MessageConverter"]
    F --> G["@RabbitListener<br/>OrderCreatedEvent"]
```

RabbitMQ does not understand Java records, `ObjectMapper`, or `JsonMapper`. The broker routes and stores messages consisting of **bytes + metadata**. Consequently:

- **API compatibility**: Do Java imports, constructors, and mapper types match Jackson 3?
- **Wire compatibility**: Are the JSON and headers emitted by the producer still understood by old and new consumers?
- **Semantic compatibility**: Does the consumer still interpret values, dates/times, numbers, enums, nulls, and schema versions the same way?
- **Operational compatibility**: If conversion fails, are messages routed to a DLQ and recoverable/replayable?

A successful upgrade requires verifying all four dimensions. Calling `convertAndSend(...)` without throwing an exception at the producer does not prove the consumer deserialized the message successfully.

## 2. Know Your Versions Before Editing Dependencies

The Spring ecosystem makes Jackson 3 the default choice in the Spring Framework 7 / Spring Boot 4 generation; Spring AMQP 4 provides new converters built on Jackson 3. Spring AMQP 4.0 marks the legacy Jackson 2 converters as **deprecated for removal**.

| Environment | Key Status to Note |
|---|---|
| Spring Boot 3.x + Spring AMQP 3.x | Typically uses `Jackson2JsonMessageConverter`, Jackson 2, and `com.fasterxml.jackson.databind.ObjectMapper` |
| Spring Boot 4.0/4.1 + Spring AMQP 4.x | Supports Jackson 3 via `JacksonJsonMessageConverter`; `spring-boot-starter-amqp` still targets RabbitMQ AMQP 0-9-1 in these Boot releases |
| Spring Boot 4.2 + compatible Spring AMQP | The RabbitMQ AMQP 0-9-1 starter becomes **`spring-boot-starter-rabbitmq`**; `spring-boot-starter-amqp` now targets **generic AMQP 1.0**, not a drop-in equivalent |
| Transition period | Jackson 2 and Jackson 3 dependencies may coexist in certain version combinations, so check exact modules and deprecation status |

**Watch out for Spring Boot 4.2:** if you simply keep `spring-boot-starter-amqp` from an older project and bump Boot to 4.2, you may pull in AMQP 1.0 support instead of the `RabbitTemplate`/`@RabbitListener` model over RabbitMQ AMQP 0-9-1. Switching Jackson converters and switching **starters/protocols** are two independent decisions. This lesson uses **RabbitMQ AMQP 0-9-1**.

When using the Spring Boot BOM, let Boot manage compatible versions together; avoid forcing Spring AMQP 4.x or Jackson 3 into a Boot 3 application without verifying compatibility matrices.

### 2.1. Proper Dependency Configuration for the Lab

For **Spring Boot 4.2.x** with RabbitMQ AMQP 0-9-1:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    implementation 'org.springframework.boot:spring-boot-starter-json'
}
```

`spring-boot-starter-json` ensures Jackson 3 integration and Boot's `JsonMapper` are available for the examples below. If a web starter already pulls this in, check the dependency tree to avoid redundant declarations.

For **Spring Boot 4.0/4.1**, replace the RabbitMQ starter line above with:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

For **Spring Boot 3.x**, `spring-boot-starter-amqp` is also used, but the Jackson 3 converter examples below target **Spring AMQP 4.x** once the corresponding upgrade is completed.

> In a real project, pick **one** starter configuration matching your Spring Boot version. The two Gradle snippets above are alternatives, not two dependencies to add together.

### 2.2. What Stays the Same

The following AMQP 0-9-1 components do not change their semantics merely because JSON moves from Jackson 2 to Jackson 3:

- `RabbitTemplate` still publishes to an exchange with a routing key.
- `DirectExchange`, queues, and bindings still determine message routing.
- `@RabbitListener` still processes deliveries from the configured queue.
- Publisher confirms, returns, ACK/NACK, DLX, and retries remain Spring AMQP/RabbitMQ delivery mechanisms.
- RabbitMQ still does not deserialize JSON into POJOs on the application's behalf.

Changing Jackson affects the **payload conversion layer**, not broker routing rules.

## 3. Jackson 2 to Jackson 3 Mapping Table

### 3.1. Spring AMQP Classes

| Previously (Jackson 2) | After Moving to Jackson 3 | Role |
|---|---|---|
| `Jackson2JsonMessageConverter` | `JacksonJsonMessageConverter` | Converts POJO ↔ JSON message |
| `AbstractJackson2MessageConverter` | `AbstractJacksonMessageConverter` | Converter base class |
| `Jackson2JavaTypeMapper` | `JacksonJavaTypeMapper` | Maps Java type metadata to AMQP headers |
| `DefaultJackson2JavaTypeMapper` | `DefaultJacksonJavaTypeMapper` | Standard type mapping implementation |
| `Jackson2XmlMessageConverter` | `JacksonXmlMessageConverter` | XML converter, if used by the application |

The classes in the new column belong to `org.springframework.amqp.support.converter`. The legacy names are marked deprecated in Spring AMQP 4.0 and subject to removal in the next generation; avoid relying on them in new code.

Example import update:

```java
// Before upgrade:
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

// After upgrade:
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
```

### 3.2. Jackson Core/Databind Namespace Changes

Jackson 3 changes many group IDs and packages from `com.fasterxml.jackson` to `tools.jackson`:

| Jackson 2 | Jackson 3 |
|---|---|
| `com.fasterxml.jackson.databind.ObjectMapper` | Typically `tools.jackson.databind.json.JsonMapper` |
| `com.fasterxml.jackson.databind.JsonNode` | `tools.jackson.databind.JsonNode` |
| `com.fasterxml.jackson.databind.module.SimpleModule` | `tools.jackson.databind.module.SimpleModule` |
| `com.fasterxml.jackson.core.JsonParser` | `tools.jackson.core.JsonParser` |
| `com.fasterxml.jackson.core.JsonGenerator` | `tools.jackson.core.JsonGenerator` |

**Important exception:** Jackson annotations remain in the `com.fasterxml.jackson.annotation` namespace in Jackson 3. Do not replace annotation imports with an imaginary `tools.jackson.annotation` package.

Example:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

// This annotation remains under com.fasterxml.jackson.annotation.
public record OrderCreatedEvent(
        @JsonProperty("eventId") String eventId,
        @JsonProperty("orderId") String orderId,
        @JsonProperty("schemaVersion") int schemaVersion
) {}
```

Beyond package renames, Jackson 3 also introduces API and default behavior changes. For custom serializers/deserializers, do not just rename imports: check method signatures, `JsonMapper` builders, module registration, and read/write behavior against the actual library version.

### 3.3. Spring Boot 4's JsonMapper

In Spring Boot 4, Jackson 3 is the default JSON mapper; Boot configures a **`tools.jackson.databind.json.JsonMapper`** bean when the appropriate dependencies are present.

Example injection:

```java
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

@Component
public class JsonCodecProbe {
    public JsonCodecProbe(JsonMapper mapper) {
        // This mapper belongs to Jackson 3, not Jackson 2's ObjectMapper.
    }
}
```

If prior code manually constructed `com.fasterxml.jackson.databind.ObjectMapper`, keeping Jackson 2 dependencies alongside Jackson 3 can cause both mapper types to exist. **The two classes live in different packages and are not interchangeable.** The `JacksonJsonMessageConverter(JsonMapper)` constructor requires a Jackson 3 mapper; do not pass a Jackson 2 `ObjectMapper` into it.

Spring Boot provides a transitional property:

```yaml
spring:
  jackson:
    use-jackson2-defaults: true
```

This property configures Jackson 3's `JsonMapper` with defaults closer to Boot 3.x's Jackson 2 behavior. It **does not turn Jackson 3 into Jackson 2**, does not change converter APIs, and does not guarantee byte-for-byte identical JSON under all settings. Always write explicit comparison tests.

## 4. Two Conversion Layers in @RabbitListener

Before modifying configuration, distinguish **the two `MessageConverter` interfaces** in Spring:

| Layer | Interface/Package | Responsibility |
|---|---|---|
| AMQP message conversion | `org.springframework.amqp.support.converter.MessageConverter` | `byte[]` + `MessageProperties` ↔ POJO or other payload types |
| Messaging method argument conversion | `org.springframework.messaging.converter.MessageConverter` | Converts Spring Messaging payload into listener method parameters if needed |

With `RabbitTemplate.convertAndSend(...)`, the AMQP converter builds the message body and properties before publishing.

With `@RabbitListener`, the listener container uses the AMQP converter to read the message; the adapter mechanism then resolves method parameters. In standard scenarios, declaring the right **Spring AMQP `JacksonJsonMessageConverter` bean** is sufficient to convert JSON payloads into concrete record/POJO parameters.

```mermaid
flowchart LR
    A["RabbitTemplate.convertAndSend(event)"] --> B["AMQP MessageConverter<br/>JacksonJsonMessageConverter"]
    B --> C["AMQP Message<br/>JSON bytes + properties"]
    C --> D[("RabbitMQ queue")]
    D --> E["Listener container<br/>AMQP MessageConverter"]
    E --> F["Listener method adapter<br/>argument resolution"]
    F --> G["@RabbitListener(OrderCreatedEvent)"]
```

**Common mistake:** declaring an `org.springframework.messaging.converter.MappingJackson2MessageConverter` bean and expecting it to replace RabbitMQ's `Jackson2JsonMessageConverter`. Those converters belong to two different abstractions; always verify the exact package of the bean you configure.

## 5. Minimal Example: Moving to JacksonJsonMessageConverter

This section targets **Spring Boot 4.2.x + RabbitMQ AMQP 0-9-1 + compatible Spring AMQP**. If using Boot 4.0/4.1, swap the starter per section 2 while keeping the converter configuration pattern.

### 5.1. Running RabbitMQ for Testing

If Docker is available, start a local learning broker:

```bash
docker run -d --rm --name rabbitmq-jackson-migration -p 5672:5672 -p 15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-local-only rabbitmq:4-management
```

The default Management UI is `http://localhost:15672`; the AMQP port is `5672`. Use `demo` / `demo-local-only` only in a personal local environment; real environments must use secrets, TLS, and scoped permissions.

Configure `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

The three confirms/returns/mandatory properties prepare the setup for extended publish verification. They **do not** make HTTP/CLI calls wait for consumer completion, nor do they automatically handle confirmation callbacks in your code.

### 5.2. Defining a Stable Event Payload

Create `OrderCreatedEvent.java` in package `com.example.messaging`:

```java
package com.example.messaging;

import com.fasterxml.jackson.annotation.JsonProperty;

public record OrderCreatedEvent(
        @JsonProperty("eventId") String eventId,
        @JsonProperty("orderId") String orderId,
        @JsonProperty("schemaVersion") int schemaVersion
) {}
```

A simple three-field record keeps focus on converter compatibility. In production business domains, include occurrence timestamps and required fields under a **versioned schema**, deciding date/time formats and compatibility rules upfront before making changes.

### 5.3. Registering the Jackson 3 Converter

Create `JsonMessagingConfiguration.java`:

```java
package com.example.messaging;

import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import tools.jackson.databind.json.JsonMapper;

@Configuration
public class JsonMessagingConfiguration {
    @Bean
    JacksonJsonMessageConverter jacksonJsonMessageConverter(JsonMapper mapper) {
        return new JacksonJsonMessageConverter(
                mapper,
                "com.example.messaging"
        );
    }
}
```

Key points in this example:

1. `JsonMapper` is provided by Boot, allowing shared JSON rules rather than instantiating an arbitrary mapper.
2. `JacksonJsonMessageConverter` is Spring AMQP's **Jackson 3** converter.
3. `"com.example.messaging"` scopes the trusted package range for reading type headers; never open all packages indiscriminately just to "make it work."

With Spring Boot's RabbitMQ auto-configuration in straightforward setups, a single AMQP `MessageConverter` bean gets wired into `RabbitTemplate` and the default `@RabbitListener` factory. If the application defines custom templates/factories or multiple converters, inspect the actual beans in use and wire the right converter on both sides.

**Security note:** some default constructors of Jackson JSON converters may trust all packages when processing type metadata in messages. Never use an overly broad trust policy for messages from untrusted sources; prefer predefined DTOs/schemas, explicit class mapping, and restricted trusted packages.

### 5.4. Declaring Exchange, Queue, and Binding

Create `OrderRoutes.java`:

```java
package com.example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRoutes {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.json.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersJsonQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding orderCreatedBinding(
            Queue ordersJsonQueue,
            DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersJsonQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

The exchange, queue, and binding are declared identically to before the Jackson upgrade. RabbitMQ routes by routing key `order.created`; it **does not read the `schemaVersion` field inside JSON** and does not inspect payload Java classes to choose a queue.

### 5.5. Producer and Consumer

Create `OrderPublisher.java`:

```java
package com.example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(OrderCreatedEvent event) {
        rabbitTemplate.convertAndSend(
                OrderRoutes.EXCHANGE,
                OrderRoutes.ROUTING_KEY,
                event
        );
    }
}
```

Create `OrderConsumer.java`:

```java
package com.example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {
    @RabbitListener(queues = OrderRoutes.QUEUE)
    public void onOrderCreated(OrderCreatedEvent event) {
        System.out.printf(
                "eventId=%s orderId=%s version=%d%n",
                event.eventId(),
                event.orderId(),
                event.schemaVersion()
        );
    }
}
```

The consumer accepts the concrete parameter `OrderCreatedEvent`; Spring AMQP can infer the target type from the method-level `@RabbitListener` parameter and deserialize the JSON into that record. Inference has conditions: with multiple payload parameters, abstract/interface types, multi-method listeners, or explicit type headers, inspect the type selection mechanics described in section 6.

To publish one event on application startup, create `DemoApplication.java`:

```java
package com.example.messaging;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class DemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(DemoApplication.class, args);
    }

    @Bean
    CommandLineRunner publishExample(OrderPublisher publisher) {
        return args -> publisher.publish(
                new OrderCreatedEvent("evt-104", "order-42", 1)
        );
    }
}
```

Place all files in the same `com.example.messaging` package (or appropriate subpackages), start RabbitMQ, and run the Spring Boot application.

Expected output:

```text
eventId=evt-104 orderId=order-42 version=1
```

If the listener is not ready yet, a durable queue holds the message until the listener starts, provided the broker accepted the publish and topology/retention settings allow it. Do not treat a producer log line as proof that delivery succeeded.

### 5.6. Observing Actual JSON on the Wire

The Jackson 3 converter produces JSON bytes such as:

```json
{"eventId":"evt-104","orderId":"order-42","schemaVersion":1}
```

An AMQP message also carries properties and headers. Check at least:

| Property | Expectation / How to Verify |
|---|---|
| Body | UTF-8 JSON with the agreed field names and values |
| `contentType` | Typically `application/json` |
| `contentEncoding` or charset | Consistent UTF-8 decoding; may be governed by converter or content type |
| `__TypeId__` | May carry converter-generated type metadata; **not a business event identifier** |
| Exchange/routing key | Matches `orders.events` / `order.created` |
| `eventId` in payload | Business identifier for tracing and idempotency |
| Publisher confirm | Only meaningful when the application actively tracks confirm results |

From the RabbitMQ Management UI, you can inspect queues and message properties. When a consumer processes fast, messages may be ACKed before you view them; to inspect raw messages, use a test queue and pause the consumer in a controlled manner.

## 6. Type Headers: The Fragile Part During Distributed Upgrades

A characteristic issue with Spring AMQP Jackson converters is **type mapping**.

When sending a Java object, the converter may write a header like `__TypeId__` describing the payload type. Suppose an older producer emits:

```text
contentType: application/json
__TypeId__: com.legacy.order.events.OrderCreated
body: {"eventId":"evt-104","orderId":"order-42","schemaVersion":1}
```

If the upgraded consumer only defines `com.example.messaging.OrderCreatedEvent`, relying directly on the old class-name header can cause conversion to fail even though the JSON itself is completely valid.

### 6.1. Inferring from @RabbitListener Parameters

For a method-level `@RabbitListener` with a single **concrete** payload parameter, the converter can use the inferred method type. In many cases, the inferred type takes precedence over Java class metadata in headers.

```java
@RabbitListener(queues = OrderRoutes.QUEUE)
public void handle(OrderCreatedEvent event) {
    // Concrete type is inferred from the method argument.
}
```

However, never assume every method signature infers cleanly. Inference has constraints regarding parameter count, annotations, `Object` types, interfaces/abstract classes, collections, and listener adapters. When shifting from header-based class resolution to inferred types, retest with the exact legacy messages.

### 6.2. Using Stable Type IDs Instead of Internal Class Names

One way to reduce inter-service coupling is mapping stable IDs to Java types:

```java
package com.example.messaging;

import java.util.Map;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StableTypeMappingConfiguration {
    @Bean
    DefaultClassMapper eventClassMapper() {
        DefaultClassMapper mapper = new DefaultClassMapper();
        mapper.setIdClassMapping(Map.of(
                "order.created.v1", OrderCreatedEvent.class
        ));
        mapper.setTrustedPackages("com.example.messaging");
        return mapper;
    }

    // Use this bean INSTEAD of the simple converter bean in section 5.3.
    // Do not declare two AMQP converter beans simultaneously without explicit qualifiers.
    @Bean
    JacksonJsonMessageConverter jacksonJsonMessageConverter(
            DefaultClassMapper eventClassMapper) {
        JacksonJsonMessageConverter converter =
                new JacksonJsonMessageConverter(
                        "com.example.messaging"
                );
        converter.setClassMapper(eventClassMapper);
        return converter;
    }
}
```

In this example, the `order.created.v1` identifier can remain constant even if internal package or record names change. For cross-service usage, producer and consumer **must agree on the mapping**. `DefaultClassMapper` and `JacksonJavaTypeMapper` offer different capabilities; pick an intentional mapping strategy instead of mixing untested mechanisms.

**Important note:** this snippet uses a constructor that does not inject Boot's `JsonMapper` to keep focus on `ClassMapper`. If your app relies on custom Jackson settings, pass the configured `JsonMapper` and trusted packages into the constructor before calling `setClassMapper(...)`, e.g., `new JacksonJsonMessageConverter(jsonMapper, "com.example.messaging")`. Avoid accidentally resetting mapper defaults when you only intend to customize type IDs.

### 6.3. Trusted Packages Do Not Filter All Bad Data

Restricting trusted packages lowers the risk of the converter instantiating unexpected types from type headers. You must still:

- Validate schema, format, and payload size.
- Restrict allowed event types at the business layer rather than blindly trusting headers from external producers.
- Never enable broad Jackson polymorphic default typing on untrusted input.
- Never fall back to Java native serialization to sidestep JSON conversion.
- Monitor conversion failures and route malformed messages to an investigation pipeline.

When sharing messages across multiple languages or Java versions, prefer **`eventType`/`schemaVersion` at the contract layer**, keeping Java class names purely as a consumer implementation detail.

## 7. Default Behavior Differences to Test When Moving from Jackson 2 → 3

Both converters may emit identical JSON for a simple record, yet real applications involve richer data types.

| Area | Upgrade Risk | How to Verify |
|---|---|---|
| Dates/times | ISO-8601 vs. numeric timestamps, timezones, precision | Golden samples for `Instant`, `LocalDateTime`, offsets |
| Unknown fields | Old/new consumers may accept or reject new fields differently | Messages containing future fields like `sourceSystem` |
| Nulls and defaults | Missing fields, `null`, and primitive/record defaults may behave differently | Tests for missing/null/empty-string values |
| Enums | Renamed enums or unknown enum values | Tests with new values from producers |
| Numbers | Large integers, decimal precision, string → number coercion | Boundary tests for `long`, `BigDecimal`, and invalid strings |
| Polymorphic payloads | Invalid type headers or discriminators | Tests for abstract/interface types and mapping security |
| Property naming | `snake_case` vs. `camelCase` or custom naming strategies | Byte-level JSON comparison against contract |
| Collections/generics | Payload falling back to `Map`/`List` instead of DTO | Tests for method targets and nested generics |
| Custom serializers | Different Jackson 3 API signatures or unregistered modules | Recompile and run serialization fixtures |
| Content type | Consumer gets `byte[]` instead of POJO if metadata mismatches | Verify `contentType` / encoding |

Do not treat this table as a list of behaviors **guaranteed to have changed** in every project. Treat it as a risk checklist to measure with tests, since outcomes depend on mapper configuration, annotations, schemas, and real payloads.

### 7.1. Reading Messages Missing contentType

Jackson converters inspect `contentType` to decide whether a message is eligible for JSON conversion. Spring AMQP documentation explains that converters may assume JSON when `contentType` is missing or `application/octet-stream` by default, with `assumeSupportedContentType` controlling that behavior.

**Do not rely on fallbacks when you control the producer.** Always publish `contentType=application/json` and agree on encoding. If external producers send raw bytes, add explicit tests covering missing or wrong `contentType` values.

### 7.2. Records/POJOs and Inferred Types

For concrete records or POJOs, method-level listeners usually help the framework infer the type. For interfaces, abstract classes, or complex collections, use a proper mapping strategy or a simple wrapper DTO. Avoid relying on legacy class names in headers just because a Jackson 2 converter happened to handle them previously.

### 7.3. Custom ObjectMappers and Module Registration

If prior code had:

```java
// Jackson 2: legacy code example
com.fasterxml.jackson.databind.ObjectMapper oldMapper =
        new com.fasterxml.jackson.databind.ObjectMapper();
```

when migrating to Jackson 3, prefer the Spring Boot–configured `JsonMapper` or a Jackson 3 builder aligned with the new contract. Avoid manually instantiating a fresh mapper for each converter; doing so easily drifts date/time modules, naming policies, and serializers.

When migrating custom Jackson serializers/deserializers, consult the Jackson 3 API rather than blindly replacing imports. In Spring Boot 4, `@JacksonComponent` and Jackson 3 types like `ValueSerializer`/`ValueDeserializer` have different APIs from familiar Jackson 2 types.

## 8. Contract Testing Before Rolling Upgrades

Two services rarely upgrade at the exact same instant. A release cycle can produce four combinations:

| Producer | Consumer | Required Verification |
|---|---|---|
| Jackson 2 | Jackson 2 | Current baseline works |
| Jackson 2 | Jackson 3 | New consumer reads old messages |
| Jackson 3 | Jackson 2 | Old consumer reads new messages |
| Jackson 3 | Jackson 3 | Post-upgrade steady state works |

**Always test both cross-version directions** when simultaneous deployment is impossible. A new producer may emit valid JSON yet inadvertently add a type header an older consumer fails to understand; a new consumer may fail on older messages already sitting in the queue.

### 8.1. Golden JSON Fixtures

Maintain a representative fixture suite containing both **raw bodies** and **message properties**:

```text
fixtures/
  order-created-v1-body.json
  order-created-v1-properties.json
  order-created-v1-with-unknown-field.json
  order-created-v1-with-null.json
  order-created-v1-with-old-type-id.json
```

Example fixture body:

```json
{
  "eventId": "evt-104",
  "orderId": "order-42",
  "schemaVersion": 1,
  "sourceSystem": "legacy-order-service"
}
```

An extensible consumer must clearly define whether an unknown `sourceSystem` field is ignored or rejected, and keep that behavior identical across both mapper versions.

### 8.2. Direct Converter Tests in Java

To test messages **without type headers**, you can use `DefaultClassMapper` to set a default target type and verify JSON fixtures in isolation from RabbitMQ:

```java
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import tools.jackson.databind.json.JsonMapper;

import static org.junit.jupiter.api.Assertions.assertEquals;

class JsonConversionContractTest {

    @Test
    void readsLegacyJsonWithoutJavaTypeHeader() {
        JsonMapper mapper = new JsonMapper();
        JacksonJsonMessageConverter converter =
                new JacksonJsonMessageConverter(
                        mapper, "com.example.messaging"
                );

        DefaultClassMapper classMapper = new DefaultClassMapper();
        classMapper.setDefaultType(OrderCreatedEvent.class);
        classMapper.setTrustedPackages("com.example.messaging");
        converter.setClassMapper(classMapper);

        String json = """
                {"eventId":"evt-104","orderId":"order-42","schemaVersion":1}
                """;

        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8),
                properties
        );

        OrderCreatedEvent actual =
                (OrderCreatedEvent) converter.fromMessage(message);

        assertEquals("evt-104", actual.eventId());
        assertEquals("order-42", actual.orderId());
        assertEquals(1, actual.schemaVersion());
    }
}
```

Place the test and `OrderCreatedEvent` in the same package or add matching imports. If using a Spring Boot test starter, bring in JUnit 5 via that Boot version's dependency management.

**Limitation of this test:** it only verifies one JSON fixture and one mapping strategy. It does not replace bidirectional tests with real producers/consumers, real type headers, charsets, dates, numbers, metadata, and listener container error behavior.

### 8.3. Integration Testing with RabbitMQ

A meaningful integration test should verify:

1. `RabbitTemplate` actually uses the configured Jackson 3 converter.
2. Exchange, queue, and binding exist; the routing key delivers messages to the expected queue.
3. `@RabbitListener` receives the proper DTO and succeeds.
4. When legacy messages arrive, the upgraded consumer reads them or fails cleanly per contract.
5. When malformed JSON or invalid schemas arrive, the system does not enter an infinite retry loop.
6. Publisher confirms, returns, and consumer ACKs behave independently and are observed accurately.

For critical data, also test against **queues containing pre-deployment backlog messages**. Testing only fresh messages emitted right after upgrade can miss failures from historical backlog items.

## 9. Step-by-Step Upgrade Plan

A risk-reducing sequence:

```mermaid
flowchart TD
    A["Inventory converters, ObjectMappers,<br/>serializers, type headers"] --> B["Freeze JSON schemas + fixtures"]
    B --> C["Upgrade Spring Boot / AMQP dependencies<br/>with matching versions and starters"]
    C --> D["Replace Jackson 2 converter with Jackson 3<br/>configure producer + consumer consistently"]
    D --> E["Test J2→J3 and J3→J2"]
    E --> F{"Contract passes?"}
    F -->|"No"| G["Fix mapper, DTO,<br/>type ID, or schema"]
    G --> E
    F -->|"Yes"| H["Monitored rollout + canary"]
    H --> I["Monitor conversion failures,<br/>DLQ, retries, ACKs, and backlog"]
```

### Step 1 — Inventory

Search the codebase for markers (using your standard code search tools):

```text
Jackson2JsonMessageConverter
AbstractJackson2MessageConverter
Jackson2JavaTypeMapper
DefaultJackson2JavaTypeMapper
com.fasterxml.jackson.databind
ObjectMapper
JsonSerializer / JsonDeserializer
__TypeId__
MessageConverter
RabbitTemplate
RabbitListenerContainerFactory
```

Classify which converters serve AMQP versus HTTP/REST or Spring Messaging. Never batch-rename classes in one module without checking impacts on other modules.

### Step 2 — Lock Down Data Contracts

For each critical event, document:

- Event name and schema version.
- Required fields, optional fields, and rules for adding fields.
- Representations for date/time, decimals, enums, and nulls.
- `contentType` and encoding.
- Type header conventions if used, favoring stable identifiers over Java FQCNs.
- Behavior for unknown versions or unparseable messages.

### Step 3 — Upgrade Dependencies and Update Converters

Select the starter dependency matching your Spring Boot version. Replace the Jackson 2 converter with the Jackson 3 converter. Inject the configured `JsonMapper`, re-register required serializers/modules, and restrict trusted packages.

If you must temporarily keep Jackson 2 during a Spring Boot 4.0/4.1 upgrade, Spring Boot offers a transitional `spring-boot-jackson2` module with `spring.jackson2.*` properties. That is a **temporary, deprecated bridge** whose support status must be checked for your exact Boot release; never treat it as a long-term architecture.

### Step 4 — Bidirectional Testing and Backlog Handling

Run unit/contract tests plus RabbitMQ integration tests. If queues still hold messages produced under Jackson 2, the upgraded consumer must be able to read them, or you need a controlled drain/migrate/replay plan.

### Step 5 — Rollback-Safe Rollout

If you may still need to roll back consumers to the previous version, ensure the new producer does not emit schemas or headers the old consumer cannot parse. Keep payloads at schema v1 until all consumers are upgraded; avoid bundling schema changes and mapper upgrades in the same deployment if doing so obscures root causes.

Changes such as altering queue types, TTL policies, or topology are unrelated to Jackson. Avoid bundling unrelated infrastructure changes into the same migration rollout.

## 10. When JSON Conversion Fails, Where Does the Message Go?

Conversion errors can occur **before the handler is invoked**. For instance, the listener expects `OrderCreatedEvent` while the body is invalid JSON, `__TypeId__` fails to map, or a required field fails deserialization.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Listener container
    participant M as JacksonJsonMessageConverter
    participant H as @RabbitListener
    Q->>C: Deliver message
    C->>M: Deserialize body + properties
    alt Conversion succeeds
        M->>H: OrderCreatedEvent
        H-->>C: Processing complete
        C-->>Q: ACK per configuration
    else Conversion fails
        M-->>C: MessageConversionException
        Note over C,Q: Error handler / retry / reject / requeue
        C-->>Q: Reject/NACK per policy
    end
```

Never assume failed messages automatically go to a DLQ. Actual behavior depends on the listener container, error handler, retry settings, `defaultRequeueRejected`, dead-letter exchange, and queue policies.

### 10.1. Classify Errors to Prevent Infinite Retries

| Error Category | Example | Handling Approach |
|---|---|---|
| Invalid JSON | Truncated body, syntax error | Route to investigation; retrying identical bytes will not fix it |
| Unrecognized legacy type header | `__TypeId__` carries a removed FQCN | Fix class mapping or deploy compatible converter |
| Unsupported schema | `schemaVersion=3` when consumer only knows v1 | DLQ/quarantine and upgrade consumer or transform schema |
| Transient business error | Database timeout after deserialization | Bounded retry with backoff |
| Permanent business error | Field violates business invariant | Reject and route to DLQ per policy |
| Connection/ACK loss after DB write | Handler may already have completed | Idempotency to prevent duplicate side effects |

Continuously NACKing and requeuing an undeserializable message can spin up a hot loop, wasting CPU and delaying valid messages. Define an **unrecoverable error policy** paired with DLX/DLQ and alerts.

### 10.2. Publisher Confirms Do Not Validate Consumer JSON

A producer can receive a positive publisher confirm once the broker accepts a message per confirm semantics, yet the consumer can still fail later due to broken JSON or schema mismatch. Publisher returns likewise only reflect routability when `mandatory`/returns are enabled. Consumer ACKs happen after the listener settles delivery per container configuration.

Observe each stage separately: publish → routing → conversion → business logic → ACK.

### 10.3. Outbox and Idempotency Still Matter After Migration

If a producer commits a database write and then publishes an event, a crash window exists if publishing fails even with a flawless JSON converter. A transactional outbox stores business state changes and event records in the same database transaction, then publishes while tracking confirms.

If a consumer writes to the database but loses the ACK, the broker can redeliver the message. Keep stable `eventId` values, unique constraints, and proper transactions to prevent duplicate application. Moving to Jackson 3 does not automatically provide exactly-once semantics.

## 11. Observing the System During Migration

Track metrics before and after upgrading:

| Metric | Signal to Watch |
|---|---|
| Conversion exceptions / deserialization failures | Spike after deploy points to mapper, type headers, or schema issues |
| DLQ depth and dead-letter rate | Failed messages accumulating or being discarded |
| Retry/redelivery rate | Processing failure loops or lost ACKs |
| Consumer count and container restarts | Whether listeners are stopping or restarting on errors |
| Queue ready/unacknowledged counts and message age | Growing backlog when upgraded consumers fall behind |
| Publish confirm latency/returns | Separates producer/routing failures from conversion errors |
| Event type/schema version | Identifies which event type generates the most failures |
| Trace ID / eventId / correlation ID | Links producer → queue → consumer logs |

In logs, avoid dumping entire payloads containing sensitive data. Prefer `eventId`, `schemaVersion`, class/type ID, queue name, routing key, and exception type; store raw payloads only in access-controlled diagnostic stores when necessary.

**Incident triage tip:** when backlog spikes right after a deployment, do not immediately scale up consumer concurrency. Inspect conversion exceptions and header/type mappings first; raising concurrency on structurally broken messages may only make failures loop faster.

## 12. Common Misconceptions

| Misconception | Accurate Explanation |
|---|---|
| "Renaming `Jackson2JsonMessageConverter` to `JacksonJsonMessageConverter` finishes the job." | Must also verify mappers, dependencies, schemas, type headers, listeners, and legacy backlog |
| "Spring Boot 4.2 still uses `spring-boot-starter-amqp` for `RabbitTemplate` just like before." | Boot 4.2 moves RabbitMQ AMQP 0-9-1 to `spring-boot-starter-rabbitmq` |
| "Every `com.fasterxml.jackson.*` package moved to `tools.jackson.*`." | Jackson annotations remain in `com.fasterxml.jackson.annotation` |
| "A Jackson 2 `ObjectMapper` can be passed to a Jackson 3 converter." | Jackson 2 mappers and Jackson 3 `JsonMapper` are different APIs/types |
| "Having a Jackson 3 bean means listeners automatically receive JSON." | Verify the AMQP converter bean is actually attached to the active listener factory and template |
| "RabbitMQ reads JSON and knows the schema version." | The broker routes by exchange/binding/routing key and does not interpret POJOs |
| "`__TypeId__` is the event ID." | It is converter type/mapping metadata, not a business `eventId` |
| "A publisher confirm means the consumer parsed the JSON." | Confirms occur at the broker before conversion and handler execution |
| "Unparseable JSON automatically goes to the DLQ." | Requires properly configured error handlers and DLX/DLQ topology |
| "Upgrading to Jackson 3 prevents duplicate messages." | Redeliveries and publish retries can still create duplicates; idempotency is required |

## 13. Practice Exercises

### Exercise 1 — Mapping Dependencies

A project runs Spring Boot 3.5, `spring-boot-starter-amqp`, `Jackson2JsonMessageConverter`, and Jackson 2 `ObjectMapper`. List the changes needed to move to Spring Boot 4.2 for **RabbitMQ AMQP 0-9-1**, covering starter, converter, mapper, and JSON tests. Explain why simply bumping the version of the old dependency can alter protocol integration.

### Exercise 2 — Running Two Versions Side by Side

An old producer emits valid JSON with `__TypeId__=com.old.events.OrderCreated`; the upgraded consumer only defines `com.example.messaging.OrderCreatedEvent`. Propose at least two compatibility strategies (listener type inference, stable class mapping, or header adjustments) and describe how to test them.

### Exercise 3 — Jackson Annotations

Given a Java record using `@JsonProperty`, `@JsonCreator`, and `@JsonFormat`, identify the annotation package when migrating to Jackson 3. Why would rewriting them to `tools.jackson.annotation.*` cause compilation errors?

### Exercise 4 — Distinguishing Converters

A developer declares an `org.springframework.messaging.converter.MessageConverter` bean and expects `RabbitTemplate.convertAndSend(event)` to emit JSON. Explain the mistake and write the configuration using `org.springframework.amqp.support.converter.JacksonJsonMessageConverter`.

### Exercise 5 — Contract Compatibility

Prepare fixtures covering a valid event, an event with a new field, an event missing a field, an event with nulls, and an event with an unknown `schemaVersion`. Test both Jackson 2 → Jackson 3 and Jackson 3 → Jackson 2. Record differences in JSON bodies, type headers, and listener behavior.

### Exercise 6 — Pre-Handler Failures

A consumer with `@RabbitListener(OrderCreatedEvent)` receives a message whose body is `{"eventId":`. Is the handler invoked? Which configuration determines reject/requeue? Design a DLQ for conversion failures and a recovery workflow after fixing the producer.

### Exercise 7 — Rollback-Safe Upgrade

Suppose three consumer instances are upgraded one by one. During the mixed-version window, what schema and header rules must the producer preserve? Propose metrics and rollback triggers if conversion exceptions spike.

### Exercise 8 — End-to-End Reliability

A new producer using Jackson 3 publishes an event and loses its connection before receiving the confirm. The consumer reads the event and writes to the DB successfully but loses the ACK. Identify both places where duplicate messages or duplicate side effects can arise, design `eventId` + outbox + a processed-events table, and distinguish those mechanisms from the JSON converter.

## 14. Version Reference Documentation

When carrying out an upgrade, consult the release notes for your specific version. These official sources help prevent mixing API names across generations:

- [Spring AMQP 4.0 — Message Converters](https://docs.spring.io/spring-amqp/reference/4.0/amqp/message-converters.html): Jackson 3 converters and type mapping.
- [Spring AMQP 4.0 — What's New](https://docs.spring.io/spring-amqp/reference/4.0/whats-new.html): Jackson changes, retries, and major differences in AMQP 4.
- [JacksonJsonMessageConverter API — Spring AMQP 4.0](https://docs.spring.io/spring-amqp/docs/4.0.0/api/org/springframework/amqp/support/converter/JacksonJsonMessageConverter.html): constructors taking `JsonMapper` and trusted packages.
- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide): Jackson 3, annotation packages, and temporary compatibility options.
- [Spring Boot 4.2 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes): RabbitMQ AMQP 0-9-1 starter change.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): distinguishing AMQP 0-9-1 and AMQP 1.0 in newer Spring Boot versions.
- [Spring Boot — JSON](https://docs.spring.io/spring-boot/reference/features/json.html): `JsonMapper`, custom serializers/deserializers, and Jackson 3 configuration.

## 15. Core Takeaways

- In Spring AMQP 4, the JSON converter for Jackson 3 is **`JacksonJsonMessageConverter`**, replacing **`Jackson2JsonMessageConverter`** from the Jackson 2 generation.
- Jackson 3 moves many APIs to **`tools.jackson.*`**, while annotations remain in **`com.fasterxml.jackson.annotation.*`**.
- For **Spring Boot 4.2**, choose **`spring-boot-starter-rabbitmq`** if continuing with RabbitMQ AMQP 0-9-1 and `RabbitTemplate`/`@RabbitListener`.
- Declare the proper **AMQP `MessageConverter`** and verify it is active on both producer and consumer; sharing Boot's configured `JsonMapper` reduces default-behavior drift.
- Ensure **JSON body, content type, schema version, and type headers** stay compatible across mixed versions. Do not blindly rely on Java class names inside `__TypeId__`.
- A reliable data upgrade tests all four producer/consumer directions, historical backlogs, conversion errors, retry/DLQ handling, and rollback safety.
- Jackson is only one part of the pipeline. **Publisher confirms, consumer ACKs, outbox, and idempotency** remain independent mechanisms required for resilient asynchronous systems.

By migrating from Jackson 2 to Jackson 3 with a focus on **preserving the JSON contract and verifying both outbound and inbound paths**, you can upgrade Spring AMQP smoothly while maintaining cross-service interoperability and keeping failed messages under control during rollout.
