# Trusted Packages, Type Headers, and Preventing Unsafe Deserialization

## 1. Where Does the Security Issue Lie in a Spring AMQP Flow?

In the **Security** chapter of the **SPRING_AMQP** module, applications use RabbitMQ through `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings to transport asynchronous data. A message does not contain only a **body**; it also carries **properties/headers** such as `contentType`, `messageId`, `correlationId`, and metadata describing Java types.

When a consumer converts bytes received from RabbitMQ into a Java object, there are two independent questions:

1. **Is the payload valid against the business contract?** For example, does event `OrderPlacedV1` have valid `orderId`, `eventId`, and `total`?
2. **Who has the authority to decide which Java class gets instantiated?** A producer or any actor with publish rights can alter `__TypeId__`, or even send a Java-serialized object instead of JSON.

If a consumer **blindly trusts metadata from the message** and deserializes arbitrarily, it may instantiate unexpected types, fail during class resolution, trigger unsafe logic in libraries present on the classpath, or suffer resource attacks such as oversized payloads. Risk is higher when queues accept data from third parties, compromised systems, shared RabbitMQ accounts, or a misbehaving publisher.

Therefore, **never treat messages received from the broker as trusted data solely because the transport uses TLS**. TLS protects the channel; it does not make every publisher on that channel authorized to pick Java classes.

This lesson clarifies three layers of defense:

- **Trusted packages** on the Jackson JSON type mapper: restricting which packages/classes are allowed when **resolving Java types from type headers**.
- **Controlling type headers and message formats:** deciding when `__TypeId__` is used and when listeners only accept a fixed DTO.
- **Blocking dangerous Java native deserialization:** never automatically converting bodies with `contentType=application/x-java-serialized-object` into objects; if truly mandatory, use an allow-list and strict source isolation.

These measures **complement one another**; none of them alone replaces publisher authentication, vhost authorization, business validation, retry/DLQ, or dependency updates.

## 2. Which Conversion Steps Does a Message Pass Through?

```mermaid
flowchart LR
    P["Publisher<br/>RabbitTemplate"] --> M["AMQP Message<br/>body + properties + headers"]
    M --> B["RabbitMQ<br/>exchange → binding → queue"]
    B --> C["MessageConverter<br/>checks contentType/type headers"]
    C --> D["Java DTO<br/>@RabbitListener"]
    D --> V["Validation / Business rules"]
    V --> DB[("Database / API")]
    C -->|Invalid| E["Conversion error<br/>reject / DLQ per policy"]
    V -->|Invalid| E
```

**Two phases to distinguish in Spring AMQP:**

- `MessageConverter` at the AMQP layer turns bytes and properties into a Java object (for example, `Jackson2JsonMessageConverter` with Jackson 2 or `JacksonJsonMessageConverter` with Jackson 3).
- When invoking a `@RabbitListener` method, the annotation infrastructure also performs Spring Messaging parameter conversion if needed. A converter declared for `RabbitTemplate` is **not guaranteed** to be wired into the corresponding listener container.

Hence converter configuration must be explicitly applied to **both relevant sending and receiving sides**, or shared via verified auto-configuration.

### 2.1. A Typical JSON AMQP Message

```text
routing key: orders.placed
contentType: application/json
messageId: 8f4d...               (logical event identifier)
headers:
  __TypeId__: com.example.orders.events.OrderPlacedV1
body:
  {"eventId":"8f4d...","orderId":"ORD-42","total":125000}
```

In this example, `__TypeId__` **is not a command from RabbitMQ forcing the JVM to instantiate that class**. It is a header that a Spring converter or another publisher can produce, and **the consumer** decides whether to use it.

If the header is changed to:

```text
__TypeId__: com.otherapp.internal.UnexpectedObject
```

the consumer must not automatically resolve classes outside the permitted DTO set, even if the JSON body looks valid. A safer practice is for the consumer to **know the accepted DTO type ahead of time** per queue and event contract.

## 3. Type Headers Used by the Jackson Converter

Default header names that typically appear when Spring AMQP encodes type information:

| Header | Meaning | Risk if trusted directly |
| --- | --- | --- |
| `__TypeId__` | Class/alias of the main object or element | Publisher can suggest an unexpected Java class |
| `__ContentTypeId__` | Element type of a collection | A `List<?>` could contain elements of an unpermitted class |
| `__KeyTypeId__` | Key type in a map | Could create unexpected key types or break mapping |
| `contentType` | Wire content type, such as `application/json` | Publisher can spoof it to trigger an unintended converter |
| `contentEncoding` or `contentType` charset | Hints how to decode bytes into text | Wrong values break parsing or skew schema handling |
| `messageId`/`correlationId` | Correlation/tracing or request-reply | Not authority to select a Java class |

The `__TypeId__` headers belong to **Spring AMQP's Jackson mapping**, not mandatory AMQP 0-9-1 rules. Producers written in Go, Node.js, or Python may not emit those headers at all. Using **Java class names as part of the cross-service protocol contract** also creates tight coupling and makes package refactoring painful.

A more durable approach is **event name + schema version**:

```json
{
  "eventId": "EVT-1001",
  "eventType": "order.placed",
  "schemaVersion": 1,
  "orderId": "ORD-42",
  "total": 125000
}
```

`eventType` and `schemaVersion` are business data that must be **matched against an explicit allow-list** to pick a DTO; they must never be passed into `Class.forName(...)`.

## 4. What Exactly Do Trusted Packages Protect?

Spring AMQP provides `DefaultJackson2JavaTypeMapper` (Jackson 2 branch) or `DefaultJacksonJavaTypeMapper` (Jackson 3 branch) to infer a Java type from information in `MessageProperties`.

Example configuration:

```java
mapper.setTrustedPackages(
    "java.lang",
    "java.util",
    "com.example.orders.events"
);
```

When **resolving a class from type headers**, the mapper only accepts classes matching the trusted packages instead of loading classes from arbitrary packages.

**Do not use**:

```java
mapper.setTrustedPackages("*");  // Trust all packages: unsafe for untrusted queues
```

The `*` wildcard is a "trust everything" compatibility switch for special scenarios, not a security-enhancing setting.

### 4.1. Trusted Packages Are Not an All-Purpose Firewall

| Behavior | Does trusted packages block it? |
| --- | --- |
| `__TypeId__` points to a class outside the allow-list | **Can block at header-to-class resolution** |
| Publisher sends JSON with a forged `orderId` using a valid DTO | **No**; requires source authentication and business validation |
| Huge payload causes memory exhaustion while parsing | **No**; requires size and depth limits |
| Jackson `ObjectMapper` has unsafe default typing / `@JsonTypeInfo` inside **JSON body** | **Does not fully protect**; polymorphic deserialization is a separate layer |
| Java native serialized object decoded by `SimpleMessageConverter` | **No**; requires `allowedListPatterns` or disabling Java serialization |
| Compromised broker admin or publisher account | **No**; requires network isolation, TLS, least privilege, and auditing |
| Replaying a valid event to credit an account twice | **No**; requires idempotent consumer/inbox |

**Depending on version and constructor, default trusted packages must be verified in the docs/Javadoc of your exact version.** Reference docs describe defaults limited to `java.lang`/`java.util`, while certain constructor Javadocs note broader trust modes. To avoid relying on default differences, **declare the allowed package set explicitly** and write tests confirming unknown classes are rejected.

### 4.2. Do Not Widen the Allow-List to the Entire Application

Allowing all of `com.example.*` or packages holding entities/domain/internal infrastructure is unnecessary. Isolate wire DTOs into a small dedicated package, such as:

```text
com.example.orders.messaging.dto
    OrderPlacedV1
    OrderCancelledV1
    PaymentCapturedV1
```

Permit only this package; exclude `com.example.orders.internal`, `com.example.orders.persistence`, or packages with objects carrying lifecycle side effects. Even if your DTOs are harmless, a narrow allow-list shrinks the surface of classes that can be selected unexpectedly.

## 5. `TypePrecedence`: `INFERRED` vs. `TYPE_ID`

When a listener is written as:

```java
@RabbitListener(queues = "orders.placed.q")
public void onMessage(OrderPlacedV1 event) {
    ...
}
```

Spring AMQP can **infer the `OrderPlacedV1` type from the method signature** and place that info in `MessageProperties.inferredArgumentType`.

Two type precedence modes:

| Mode | Main rule | Security impact |
| --- | --- | --- |
| `INFERRED` (usually default) | If a valid concrete parameter type is inferred, prefer it over the publisher's `__TypeId__` | Reduces reliance on sender-chosen headers |
| `TYPE_ID` | Prefer the type declared in type headers | Requires strict trust-list/alias mapping and validation since sender has more influence |

**Important exception:** by default, inferred type wins over inbound headers only when the parameter type is **concrete** (or a handled `java.util` container type). If the method takes an interface, abstract class, or container whose element type is not inferred clearly enough, the mapper may fall back to `__TypeId__` and related headers.

Example:

```java
// Suitable when each queue carries a concrete schema/DTO
@RabbitListener(queues = "orders.placed.q")
void onPlaced(OrderPlacedV1 event) { ... }

// Needs explicit polymorphic mapping; do not blindly trust publisher type headers
@RabbitListener(queues = "orders.events.q")
void onAnyOrderEvent(OrderEvent event) { ... } // interface OrderEvent
```

When receiving multiple event types, prefer **eventType + schemaVersion + an explicit lookup table**, or separate contract-validated handlers, rather than enabling `TYPE_ID` and trusting arbitrary class names.

### 5.1. When Might `TYPE_ID` Be Needed?

Sometimes a listener accepts a base class while the actual payload is a subclass. If the inferred concrete base class takes precedence, subclass information could be lost. When switching to `TYPE_ID`:

- Accept only a controlled set of type aliases/classes.
- Never enable `*` trust just to make errors go away.
- Test disallowed classes across `__TypeId__`, `__ContentTypeId__`, and `__KeyTypeId__`.
- Audit Jackson polymorphism in the JSON body if DTOs use `@JsonTypeInfo`.

**`TypePrecedence` is a type-selection rule, not authentication or authorization.** A header claiming `OrderPlacedV1` does not prove the publisher is authorized to create orders.

## 6. Safe Example with Spring AMQP 3.x (Jackson 2)

This section uses Spring AMQP **3.x**, Java 17+, Jackson 2 (`com.fasterxml.jackson`), and the matching Boot `spring-boot-starter-amqp`. For Spring AMQP **4.x**, use the Jackson 3 classes in Section 7.

### 6.1. Data-Only DTO

```java
package com.example.orders.messaging.dto;

import java.math.BigDecimal;

public record OrderPlacedV1(
        String eventId,
        String orderId,
        BigDecimal total
) {}
```

DTOs should stay simple: no executable side effects in constructors/setters, no direct database or API calls, and no class-name fields editable by external senders. After parsing, **validate** `eventId`/`orderId`, `total`, and invariants before writing to the DB.

### 6.2. Jackson 2 Converter with an Explicit Allow-List

```java
package com.example.orders.messaging.config;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.DefaultJackson2JavaTypeMapper;
import org.springframework.amqp.support.converter.Jackson2JavaTypeMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SafeJsonMessagingConfig {

    @Bean
    Jackson2JsonMessageConverter safeJsonConverter() {
        DefaultJackson2JavaTypeMapper typeMapper =
                new DefaultJackson2JavaTypeMapper();

        typeMapper.setTrustedPackages(
                "java.lang",
                "java.util",
                "com.example.orders.messaging.dto"
        );
        typeMapper.setTypePrecedence(
                Jackson2JavaTypeMapper.TypePrecedence.INFERRED
        );

        Jackson2JsonMessageConverter converter =
                new Jackson2JsonMessageConverter();
        converter.setJavaTypeMapper(typeMapper);

        // When contentType is missing or application/octet-stream,
        // do not assume bytes are JSON by default.
        converter.setAssumeSupportedContentType(false);
        return converter;
    }

    @Bean("safeOrderListenerFactory")
    SimpleRabbitListenerContainerFactory safeOrderListenerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter safeJsonConverter) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(safeJsonConverter);
        factory.setPrefetchCount(20);
        return factory;
    }

    @Bean("safeOrderRabbitTemplate")
    RabbitTemplate safeOrderRabbitTemplate(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter safeJsonConverter) {

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(safeJsonConverter);
        return template;
    }
}
```

**Points to understand precisely:**

1. `setTrustedPackages(...)` restricts packages when the mapper needs to resolve a class from type headers; it is not full validation of the entire JSON payload.
2. `TypePrecedence.INFERRED` lets a listener receiving a concrete DTO avoid picking the class via the publisher's `__TypeId__`.
3. `setAssumeSupportedContentType(false)` stops the converter from **assuming** `application/octet-stream` or a missing content type is JSON. For unsupported content types, the converter may return `byte[]`; do not assume this method automatically rejects every wrong content type. When `application/json` must be enforced, check at the **entry point before conversion** as shown in Section 8.
4. The shared converter is explicitly wired to both `RabbitTemplate` and the listener factory. If relying on Boot auto-configuration, verify whether the converter bean is actually picked up by auto-configured templates and containers.
5. Never set mapper precedence to `TYPE_ID` or widen trusted packages to `*` just to silence errors from an incompatible publisher; fix the contract/schemas properly.

### 6.3. Queues, DLX, and Publisher

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderEventsTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.x", true, false);
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange("orders.dlx", true, false);
    }

    @Bean
    Queue placedQueue() {
        return QueueBuilder.durable("orders.placed.q")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.invalid")
                .build();
    }

    @Bean
    Queue invalidQueue() {
        return QueueBuilder.durable("orders.invalid.q").build();
    }

    @Bean
    Binding placedBinding(Queue placedQueue,
                          DirectExchange ordersExchange) {
        return BindingBuilder.bind(placedQueue)
                .to(ordersExchange)
                .with("orders.placed");
    }

    @Bean
    Binding invalidBinding(Queue invalidQueue,
                           DirectExchange ordersDlx) {
        return BindingBuilder.bind(invalidQueue)
                .to(ordersDlx)
                .with("orders.invalid");
    }
}
```

```java
import com.example.orders.messaging.dto.OrderPlacedV1;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class OrderEventPublisher {
    private final RabbitTemplate template;

    OrderEventPublisher(
        @Qualifier("safeOrderRabbitTemplate") RabbitTemplate template) {
        this.template = template;
    }

    void publish(OrderPlacedV1 event) {
        template.convertAndSend(
                "orders.x", "orders.placed", event,
                message -> {
                    message.getMessageProperties().setMessageId(
                            event.eventId());
                    return message;
                });
    }
}
```

The Jackson converter normally sets `contentType=application/json` and adds corresponding type metadata when publishing objects. **Never treat a producer sending `__TypeId__` as authentication of the class.** Accepted types are decided by the consumer's contract.

### 6.4. Listener Receiving a Concrete DTO

```java
import com.example.orders.messaging.dto.OrderPlacedV1;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class SafeOrderListener {

    private final OrderService orderService;

    SafeOrderListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(
            queues = "orders.placed.q",
            containerFactory = "safeOrderListenerFactory")
    public void onOrderPlaced(OrderPlacedV1 event) {
        if (event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.total() == null
                || event.total().signum() <= 0) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid OrderPlacedV1 business contract");
        }

        // Method persists to DB using an idempotency key per event/order.
        orderService.applyOnce(event);
    }
}
```

Here `OrderService` is the project's business service that atomically records the event ID and applies database effects. When the synchronous listener returns cleanly, the `AUTO` container can ack; when parsing/validation fails, reject/nack according to policy.

**Watch when conversion errors occur:** if a type header points to a disallowed class and the mapper resolves that header, the failure happens **before `onOrderPlaced` is invoked**. A `try/catch` inside the listener method **will not catch pre-invocation `MessageConverter` errors**. Configure the container error handler and DLX/DLQ, and verify exact behavior for your version.

Some conversion errors are treated as fatal by `ConditionalRejectingErrorHandler` and rejected without requeuing; never assume **every exception** automatically lands in a DLQ. Declare the DLX, classify errors, and verify messages follow the intended branch.

## 7. Version 4.x: Jackson 3 and New Class Names

Spring AMQP **4.0** introduces converters built on **Jackson 3**:

| Spring AMQP 3.x (Jackson 2) | Spring AMQP 4.x (Jackson 3) |
| --- | --- |
| `Jackson2JsonMessageConverter` | `JacksonJsonMessageConverter` |
| `DefaultJackson2JavaTypeMapper` | `DefaultJacksonJavaTypeMapper` |
| `Jackson2JavaTypeMapper.TypePrecedence` | `JacksonJavaTypeMapper.TypePrecedence` |
| `com.fasterxml.jackson.databind.*` | `tools.jackson.databind.*` |

Some legacy classes are marked deprecated-for-removal in 4.0, so new code should use the Jackson 3 APIs instead of mixing mappers from two generations.

Equivalent converter bean on **Spring AMQP 4.0+**:

```java
import org.springframework.amqp.support.converter.DefaultJacksonJavaTypeMapper;
import org.springframework.amqp.support.converter.JacksonJavaTypeMapper;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.context.annotation.Bean;

@Bean
JacksonJsonMessageConverter secureJackson3Converter() {
    DefaultJacksonJavaTypeMapper mapper =
            new DefaultJacksonJavaTypeMapper();

    mapper.setTrustedPackages(
            "java.lang",
            "java.util",
            "com.example.orders.messaging.dto"
    );
    mapper.setTypePrecedence(
            JacksonJavaTypeMapper.TypePrecedence.INFERRED
    );

    JacksonJsonMessageConverter converter =
            new JacksonJsonMessageConverter();
    converter.setJavaTypeMapper(mapper);
    converter.setAssumeSupportedContentType(false);
    return converter;
}
```

This bean is a **replacement** for `safeJsonConverter()` in Section 6.2, not a second converter to run concurrently. Wire it to matching `RabbitTemplate` and listener factories. When upgrading, check Jackson dependencies, `ObjectMapper` setup, and custom serializer/deserializer modules because Jackson 3 uses a different package namespace.

**Do not deduce default trusted-package behavior solely from a constructor or a blog post about another version.** Explicit narrow configuration like the example plus unit tests for disallowed headers are much easier to verify.

## 8. A Safer Pattern: Receive Bytes, Validate Envelope, Parse into Fixed DTO

For lower-trust sources, multi-publisher queues, or strict header enforcement, the clearest approach is **never using type headers to pick Java classes**. The listener receives a raw `org.springframework.amqp.core.Message` and parses JSON into **one fixed DTO chosen beforehand by queue/contract**.

This example uses Jackson 2 (Spring Boot 3.x) to illustrate the pattern; with Jackson 3, substitute `tools.jackson.databind.json.JsonMapper` and corresponding exceptions.

```java
import com.example.orders.messaging.dto.OrderPlacedV1;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class StrictJsonOrderListener {

    private static final int MAX_BODY_BYTES = 64 * 1024;

    // Dedicated mapper for message DTOs;
    // DO NOT enable default typing from class names in payloads.
    private final ObjectMapper mapper = new ObjectMapper();
    private final OrderService orderService;

    StrictJsonOrderListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "orders.placed.q")
    public void onRawMessage(Message raw) {
        String contentType =
                raw.getMessageProperties().getContentType();
        byte[] body = raw.getBody();

        if (contentType == null
                || !contentType.split(";", 2)[0].trim()
                        .equalsIgnoreCase("application/json")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Expected application/json");
        }

        if (body.length == 0 || body.length > MAX_BODY_BYTES) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid JSON message size");
        }

        final OrderPlacedV1 event;
        try {
            event = mapper.readValue(body, OrderPlacedV1.class);
        }
        catch (JsonProcessingException ex) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid OrderPlacedV1 JSON", ex);
        }

        if (event == null
                || event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.total() == null
                || event.total().signum() <= 0) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid event fields");
        }

        // Only one concrete DTO is parsed, ignoring __TypeId__.
        orderService.applyOnce(event);
    }
}
```

**Use only one of the two listener options**: `SafeOrderListener` in Section 6 and `StrictJsonOrderListener` in Section 8 are **alternatives**. Running both on the same queue makes RabbitMQ compete-deliver messages between them rather than passing each message through two checks.

Benefits of raw parsing:

- Ignores `__TypeId__`, `__ContentTypeId__`, and `__KeyTypeId__` when choosing the DTO.
- Enforces `contentType` prior to parsing; never accidentally accepts Java-serialized bytes.
- Rejects oversized bodies before Jackson allocates large object graphs.
- Makes it straightforward to validate `schemaVersion`, tenant, signatures, and identity before business logic runs.

**Limitations:** body size checks in the listener do not replace **broker/gateway message size limits**, because the bytes have already been delivered to the JVM. Beyond byte length, constrain JSON nesting depth, string/array sizes, and field counts, and avoid uncontrolled default typing or polymorphic deserialization. For multi-tenant systems, a `tenantId` in the body/header is not proof of origin; authenticate and authorize based on publisher identity.

## 9. When Multiple Event Types Are Needed: Alias Mapping Instead of Java FQCNs

Some systems share one queue across multiple events. In that case, use a schema registry or **explicit type aliases** instead of raw Java class names in headers.

Example mapping:

```text
Header contract:
  eventType: "order.placed"
  schemaVersion: 1

Server-side mapping:
  ("order.placed", 1) -> OrderPlacedV1.class
  ("order.cancelled", 1) -> OrderCancelledV1.class
```

Safe pseudocode structure:

```java
switch (eventType + ":" + schemaVersion) {
    case "order.placed:1" -> mapper.readValue(body, OrderPlacedV1.class);
    case "order.cancelled:1" -> mapper.readValue(body, OrderCancelledV1.class);
    default -> throw new UnsupportedEventTypeException();
}
```

Values from the publisher are **matched only against known keys**, never concatenated into class names or passed to `Class.forName`.

Spring AMQP also supports `setIdClassMapping(Map<String, Class<?>>)` on type mappers (or `DefaultClassMapper`), using aliases like `orderPlacedV1` instead of FQCNs in `__TypeId__`. Example on Spring AMQP 3.x:

```java
DefaultJackson2JavaTypeMapper mapper =
        new DefaultJackson2JavaTypeMapper();

mapper.setTrustedPackages(
        "java.lang",
        "java.util",
        "com.example.orders.messaging.dto"
);
mapper.setIdClassMapping(
        java.util.Map.of(
            "orderPlacedV1",
            OrderPlacedV1.class,
            "orderCancelledV1",
            OrderCancelledV1.class
        )
);
```

**Security note:** alias mapping and trusted packages do not automatically turn a general-purpose mapper into **strictly-only-these-two-types** in every code path. Some mappers still accept Java FQCNs or fall back to inferred types. If an **exact per-event allow-list** is required, inspect the alias yourself before selecting the DTO as in raw parsing, or implement a custom type mapper that **rejects any ID missing from the mapping table**.

Do not assume `setIdClassMapping` verifies whether a producer is authorized to emit that event. Publisher A could send a valid alias it is **not permitted** to emit; authorization must be handled separately.

## 10. Separate Risk: Java Native Serialization

`SimpleMessageConverter`—the common default converter when none is configured—supports:

- `text/*`: converts bytes to `String`.
- `application/octet-stream` or other types: usually leaves `byte[]`.
- `application/x-java-serialized-object`: can perform **Java native deserialization** if security filters allow.
- When sending an object implementing `Serializable`: can automatically produce a Java-serialized payload.

Java native serialization has a long history of **gadget chain** risks when input comes from untrusted sources. **Never use Java object serialization as a public or cross-service message format.** Using JSON with fixed DTOs, Protobuf, or governed schemas is far better for compatibility and code isolation.

### 10.1. Allowed List for Java Serialization Differs from JSON Trusted Packages

Spring AMQP provides `AllowedListDeserializingMessageConverter` and `allowedListPatterns` to constrain classes deserializable by `SimpleMessageConverter` or `SerializerMessageConverter`.

Example **only if a legacy system is forced to read Java-serialized objects in a fully trusted scope**:

```java
import org.springframework.amqp.support.converter.SimpleMessageConverter;

SimpleMessageConverter legacyConverter =
        new SimpleMessageConverter();

legacyConverter.setAllowedListPatterns(java.util.List.of(
        "java.lang.*",
        "java.util.*",
        "com.example.legacy.messages.SafeEvent"
));
```

Notes:

1. **This is not a recommended setup for messages from untrusted sources.** Even with an allow-list, retaining Java serialization creates tight coupling and potential risks depending on allowed classes.
2. Allow-list patterns for Java deserialization **are not the same** as Jackson's trusted packages list. Never assume `setTrustedPackages` on the JSON mapper blocks `application/x-java-serialized-object` in `SimpleMessageConverter`.
3. Current Spring AMQP documentation states the **allow-list defaults to empty, allowing no classes**; actual behavior in **older versions** used to differ. Verify your running version and add regression tests rather than guessing defaults.
4. Avoid enabling `SPRING_AMQP_DESERIALIZATION_TRUST_ALL` or system property `spring.amqp.deserialization.trust.all=true` in production. They broaden trust in Java deserialization and weaken defenses.
5. If the application **does not need Java-serialized payloads**, block `contentType=application/x-java-serialized-object` at ingress and use a converter supporting only contracted formats.

### 10.2. `ContentTypeDelegatingMessageConverter` Requires Checking Fallbacks

`ContentTypeDelegatingMessageConverter` selects a converter by `contentType`. When no matching delegate exists, default behavior may **fall back to `SimpleMessageConverter`**. This is easy to overlook: someone thinks "we only configured JSON", yet a message with a different content type routes into a branch supporting Java serialization.

For queues restricted to `application/json`:

- Define a content-type acceptance policy **before conversion** if strict mode is needed.
- Never allow unexpected delegates to use Java native deserialization.
- Use raw `Message` + explicit JSON DTOs or a custom converter that rejects unsupported types.
- Test `null`, missing content type, `application/octet-stream`, `application/x-java-serialized-object`, and unknown MIME types.

**Setting `setAssumeSupportedContentType(false)` on the Jackson converter is not fully equivalent to a "strict reject".** When the type does not match, the converter may return `byte[]` for downstream handling; control the entire pipeline.

## 11. Jackson Polymorphism: An Attack Surface Outside `__TypeId__`

A JSON object can carry type metadata directly inside the body when Jackson polymorphism is enabled, such as `@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)` or global default typing. In that case, the selected class can come from the **JSON body**, not the Spring `__TypeId__` header.

Therefore:

- Never enable `ObjectMapper.activateDefaultTyping(...)` with a permissive policy on untrusted payloads.
- If polymorphism is strictly required, restrict subtypes with `PolymorphicTypeValidator` / explicit `@JsonSubTypes` and test every allowed subtype; verify APIs per Jackson 2/3.
- Inbound DTOs should represent plain data only, without unnecessary behavior.
- Avoid `@JsonTypeInfo(use = Id.CLASS)` by default in public contracts, as it leaks Java class names and increases coupling.
- Keep Jackson and parser dependencies up to date; trusted packages cannot patch library-level vulnerabilities.

**Distinct defense boundaries:**

```text
AMQP headers __TypeId__
    -> Spring DefaultJackson...JavaTypeMapper + trustedPackages

JSON body with polymorphic type metadata
    -> Jackson ObjectMapper + PolymorphicTypeValidator / explicit subtype mapping

Java native serialized bytes
    -> SimpleMessageConverter / SerializerMessageConverter + allowedListPatterns
```

These three mechanisms **cannot substitute for one another**.

## 12. Retries, Dead-Lettering, and Logging on Suspicious Messages

Never let unconvertible data cause an **infinite requeue loop**. For malformed JSON, untrusted classes, oversized bodies, or disallowed content types:

1. Record metric `message_conversion_rejected_total` tagged by **queue, normalized reason, and schemaVersion**.
2. Log correlation/event IDs and causes with enough detail to investigate; avoid logging raw bodies, secrets, or unvalidated raw type headers.
3. Reject without requeuing for non-recoverable errors; if the queue has a DLX/DLQ, messages move to quarantine for inspection.
4. For transient DB/API errors, use bounded retries with backoff; never lump business errors together with parse/type failures.
5. Govern DLQ read access, retention age, replay procedures, and ownership, since DLQs can hold sensitive or malicious payloads.

Spring AMQP commonly uses `ConditionalRejectingErrorHandler` in listener containers; severe conversion errors can be classified as fatal and not requeued. However, whether an exception is classified that way or lands in a DLQ depends on **version, error handler, `defaultRequeueRejected`, and actual DLX config**. Do not assume all conversion errors share one default outcome.

### 12.1. Never Inspect DLQs with a Broader Deserializer

If a DLQ holds a message rejected for a dangerous `__TypeId__`, an automated replay tool configured with `trustedPackages("*")` "for easy reading" can become a second attack vector.

Safe workflow:

- Store/display payloads as **bytes or escaped text**, never deserializing into arbitrary classes.
- Allow only authorized operators to review message types and replay targets.
- When replaying, republish only after fixing contracts/sanitizing and keep the event ID so consumers handle duplicates safely.
- Separate permission to publish to sensitive queues from read-only metrics access.

## 13. Security Test Suite to Execute

Run the following tests in an isolated environment using benign JSON/headers that **simulate untrusted metadata**; there is no need for real gadget payloads or live exploits.

| Scenario | Expected outcome |
| --- | --- |
| Valid JSON, type header matches permitted DTO | Conversion succeeds; validation and business logic run |
| Valid JSON, `__TypeId__` names a class outside trusted packages | When mapper reads the header, it rejects; no unexpected object is created |
| Valid JSON, spoofed `__TypeId__`, listener takes concrete `INFERRED` DTO | Listener uses inferred DTO; verify header class was not instantiated |
| Listener takes interface/abstract type with untrusted header | Does not fall back to an arbitrary class |
| List/Map with `__ContentTypeId__`/`__KeyTypeId__` outside allow-list | Rejected when type mapper resolves those headers |
| Missing `contentType` or `application/octet-stream` | Under strict policy, not processed as valid JSON |
| `application/x-java-serialized-object` from unknown publisher | Blocked or rejected by safe Java deserializer |
| Huge JSON / excessive elements / overly deep nesting | Blocked by configured limits without excessive memory pressure |
| Valid JSON with `total < 0` | Rejected by business validation without committing |
| Same valid event re-sent after reconnect | Idempotent consumer prevents duplicate side effects |
| Pre-invocation conversion error before listener method | Container error handler and DLQ behave as configured |
| Spoofed `eventType` or `tenantId` metadata | Blocked by schema allow-list and authorization, not just class mapping |

### 13.1. Unit Test Focused on the Spring AMQP 3.x Mapper

The example below **does not use a listener with `inferredArgumentType`**, specifically to test the case where the mapper must resolve the type header:

```java
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.DefaultJackson2JavaTypeMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

import static org.junit.jupiter.api.Assertions.assertThrows;

class TrustedTypeHeadersTest {

    @Test
    void rejectsTypeHeaderOutsideTrustedPackages() {
        var typeMapper = new DefaultJackson2JavaTypeMapper();
        typeMapper.setTrustedPackages(
                "java.lang", "java.util",
                "com.example.orders.messaging.dto");

        var converter = new Jackson2JsonMessageConverter();
        converter.setJavaTypeMapper(typeMapper);

        var properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setHeader("__TypeId__",
                "com.untrusted.example.UnexpectedType");

        var message = new Message(
                "{\"eventId\":\"EVT-1\",\"orderId\":\"ORD-1\",\"total\":10}"
                    .getBytes(StandardCharsets.UTF_8),
                properties);

        assertThrows(RuntimeException.class,
                () -> converter.fromMessage(message));
    }
}
```

This test exercises a **header-resolution** scenario. In a real project, add specific assertions on exception type and message for your library version. If a listener method takes a concrete DTO and uses `INFERRED`, the type header might not be consulted; **never conclude from that kind of test that trusted packages are disabled**.

### 13.2. Integration Testing with RabbitMQ

1. Start a RabbitMQ test container with the queue + DLQ topology from Section 6.
2. Send a schema-valid JSON event via `RabbitTemplate` and wait for processing.
3. Resend the same event ID; verify idempotency.
4. Send messages with an unknown type header, wrong content type, and oversized body; observe the container error handler.
5. Confirm invalid messages are not business-committed, are rejected along the right branch, and appear in the DLQ when DLX is configured.
6. Send a burst of invalid JSON payloads to check heap usage, log rate, and absence of redelivery storms.
7. Repeat on your target Spring AMQP version (3.x or 4.x), since converters and defaults can change across upgrades.

Never treat these scenarios as **already executed** simply because test code appears in the lesson. Execute them and store results in a dedicated QA pipeline.

## 14. Defense in Depth at Broker and System Level

Trusted packages are a safeguard **inside the JVM**. A reliable messaging system also needs:

- **Virtual hosts and least-privilege permissions:** producers only get `write` on needed exchanges; consumers only get `read` from their queues; topology `configure` goes to separate admin/deployment workflows when possible.
- **TLS and credential management:** protect the transport and rotate secrets; avoid `guest` or shared external credentials.
- **Network segmentation:** allow only authorized services to reach broker ports; restrict Management UI access.
- **Message size, quotas, and resource limits:** enforce payload limits across producer, broker, and consumer; monitor queue depth, disk/memory alarms, prefetch, and concurrent consumers.
- **Schema versions and validation:** reject invalid enums/fields/values; keep schema compatibility without accepting arbitrary objects.
- **Dependency hygiene:** keep Spring AMQP, Jackson, Java, and serialization libraries updated; track CVEs, SBOMs, and patch policies.
- **Publisher confirms, consumer acks, retry/DLQ, idempotency:** ensure end-to-end reliability; even a JSON message passing the type mapper can be redelivered.
- **Observability:** track rejected headers, conversion errors, invalid schemas, DLQ depth, retry rate, and p99 latency; never put raw payloads or arbitrary type headers into metric labels due to cardinality and log-injection risks.

## 15. Consumer Design Checklist

1. **Who is the data source?** Which publishers are permitted to send to the exchange/queue, and are RabbitMQ permissions sufficiently narrow?
2. **What is the wire format?** JSON/Protobuf/Avro; are Java native serialized objects strictly avoided?
3. **Does the consumer know the DTO beforehand?** If so, use a concrete `@RabbitListener` parameter + `INFERRED`, or raw bytes + explicit DTO.
4. **Is `__TypeId__` used?** If required, keep `trustedPackages` very narrow with alias/allow-list mapping; never use `*`.
5. **What happens on wrong content types?** Have missing content type, `application/octet-stream`, and serialized objects been tested?
6. **Is Jackson polymorphism used?** If so, are subtypes/default typing constrained separately rather than relying only on type headers?
7. **Could Java-serialized payloads appear?** If mandatory, are `allowedListPatterns` and version behavior tested?
8. **Are message sizes and JSON structure bounded?** Broker size limits, DTO validation, JSON parser depth, and element counts?
9. **How are pre-invocation conversion errors handled?** Have the error handler, requeue policy, and DLQ been verified in a real environment?
10. **Is end-to-end reliability assured?** Publisher confirms, consumer acks, retries with backoff, and idempotency after redelivery?
11. **Upgrading Spring AMQP 3.x → 4.x?** Did you switch properly from Jackson 2 to Jackson 3 converters/mappers and re-run type-header regression tests?
12. **Is logging safe?** No sensitive payloads, secrets, or unescaped raw type headers logged; no `eventId` in high-cardinality metric labels?

**Conclusion:** `trustedPackages` restricts which Java classes Spring AMQP's JSON type mapper may select from type headers; `TypePrecedence.INFERRED` and concrete DTOs reduce reliance on publisher metadata, but do not cover every deserialization path. **Do not accept Java native serialization from untrusted sources, do not enable broad Jackson default typing, validate schemas/sizes/origins, and route invalid messages through controlled reject/DLQ handling.** This security foundation works alongside routing, delivery confirmations, retries, and observability for safe asynchronous processing on RabbitMQ.

## References

- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): `SimpleMessageConverter`, `JacksonJsonMessageConverter`, trusted packages, `TypePrecedence`, `allowedListPatterns`, and Java deserialization.
- [Spring AMQP 3.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): `Jackson2JsonMessageConverter`, inferred type rules, and type headers before Jackson 3.
- [Spring AMQP 3.2 API — DefaultJackson2JavaTypeMapper](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/support/converter/DefaultJackson2JavaTypeMapper.html): `setTrustedPackages`, `setTypePrecedence`, `setIdClassMapping`.
- [Spring AMQP 4.0 API — DefaultJacksonJavaTypeMapper](https://docs.spring.io/spring-amqp/docs/4.0.0-M4/api/org/springframework/amqp/support/converter/DefaultJacksonJavaTypeMapper.html): Jackson 3 type mapper and package trust options.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): two-step conversion in `@RabbitListener` and wiring converters into listener factories.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): users/vhosts/permissions, authentication, and controlling who may publish/consume.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): routing non-requeued rejected messages to a DLX/DLQ.
