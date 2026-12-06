# Mitigating Untrusted Data Deserialization Risks in Java

## Learning Objectives

A RabbitMQ message typically consists of a **byte array body** and properties such as `contentType`, `messageId`, and `headers`. A producer sends the message to an exchange; RabbitMQ routes it to a queue via bindings and routing keys; a Java Client or Spring AMQP consumer receives it and turns the bytes into a Java object. That conversion step is a **trust boundary**: a message arriving in a queue does not mean its contents or metadata are trustworthy.

This lesson belongs to the **Security** chapter of the RabbitMQ module and focuses on **deserialization** risks when Java processes untrusted messages. After this lesson, you will be able to:

1. Understand why `ObjectInputStream.readObject()` and Java native serialization pose risks when reading untrusted bytes.
2. Recognize how Spring AMQP's `SimpleMessageConverter` or `SerializerMessageConverter` can trigger Java deserialization based on `contentType`.
3. Replace Java-serialized messages with JSON/Protobuf/Avro using **explicit schemas and concrete DTOs**, never trusting producer-supplied class names.
4. Configure Spring AMQP JSON converters with **trusted packages** and distinguish Jackson 2 APIs (Spring AMQP 3.x) from Jackson 3 APIs (Spring AMQP 4.x).
5. Apply allowlists and `ObjectInputFilter` to reduce risk in legacy systems where Java serialization cannot yet be removed.
6. Combine size/depth limits, schema validation, broker permissions, retries/DLQs, observability, and negative tests.
7. Plan a message format migration without losing events, triggering poison-message loops, or breaking legacy consumers.

> **Protocol scope:** RabbitMQ AMQP 0-9-1 with Java or Spring Boot/Spring AMQP. On Spring Boot 3.x and 4.0–4.1, the AMQP 0-9-1 starter is `spring-boot-starter-amqp`; from Boot 4.2, use `spring-boot-starter-rabbitmq`. Deserialization security principles apply beyond RabbitMQ, though examples here focus on message consumers.

## 1. Threat Model: Who Controls the Bytes and Metadata?

Suppose Order Service emits an `OrderCreated` event to Billing Service. Upon receipt, Billing wants to convert the payload into `OrderCreatedV1` and persist an invoice.

```mermaid
flowchart LR
    P["Order Publisher"] -->|"basic.publish"| E{{"orders.events"}}
    E --> Q[("billing.order-created.q")]
    Q --> G{"Trust boundary<br/>inspect envelope + body"}
    G -->|"Valid"| DTO["Parse into concrete DTO"]
    DTO --> V["Schema & business validation"]
    V --> B["Billing Service<br/>idempotent"]
    G -->|"Invalid"| DLQ[("Quarantine / DLQ")]
    U["Compromised publisher<br/>or overly broad account"] -. "spoofed bytes and headers" .-> E
```

The broker authenticates users, enforces resource/topic permissions, and routes accurately, yet normally **does not interpret JSON or Java object graphs to keep applications safe**. Messages can originate from:

- A legitimate producer with a bug or security compromise.
- A publisher sharing an overly broad service account.
- A service on a shared vhost or exchange with unintended publish permissions.
- Old data replayed from a DLQ or a migration with a different contract.
- A connector/bridge ingesting external input into RabbitMQ.

Never treat `localhost`, private networks, durable queues, or TLS as reasons to skip validation. TLS protects data in transit and connection identity; it does not turn **producer-supplied content** into a safe Java object.

### Commonly Overlooked Attack Surfaces

| Surface | Producer-Controlled Value | What Can Happen If Consumer Trusts Blindly |
| --- | --- | --- |
| `body` | Java-serialized bytes, JSON, text, compressed bytes, protobuf | Unintended type instantiation, parser errors, CPU/RAM exhaustion |
| `contentType` | `application/x-java-serialized-object`, `application/json` | Message converter picks an **unexpected decoding branch** |
| `__TypeId__` and type headers | Java class names or type aliases | Converter attempts to resolve a class outside the contract |
| `schemaVersion` / `eventType` | Unsupported event or spoofed version | Wrong schema parsing, broken business invariants |
| `messageId` / `eventId` | Duplicate, oversized, or malformed IDs | Valid events skipped or corrupt idempotency records |
| Deep nesting / huge arrays | Deep JSON object graphs, huge strings | Memory exhaustion, parser DoS, elevated consumer latency |
| Replay via DLQ | Previously rejected old messages | Infinite poison-message loop without proper handling |

**Core principle:** every byte and header from a message is **untrusted input**, never a directive telling the app to load classes, invoke constructors, or run privileged business logic.

## 2. Why Is Java Native Serialization Dangerous?

Java provides a mechanism to turn objects implementing `java.io.Serializable` into bytes and reconstruct them via `ObjectInputStream.readObject()`. The danger lies in **reconstructing an object graph invoking code on classpath classes**, including custom deserialization hooks/logic. Given suitable classes and libraries on the classpath, untrusted bytes can trigger severe consequences.

Dangerous pattern when reading message bodies directly:

```java
// NEVER use for bytes received from untrusted publishers.
try (var stream = new java.io.ObjectInputStream(
        new java.io.ByteArrayInputStream(messageBody))) {
    Object value = stream.readObject();
    // By this line it is already too late for a cast to protect you.
    OrderCreatedV1 event = (OrderCreatedV1) value;
}
```

**Type checking via a cast after `readObject()` does not prevent dangerous deserialization**, because the object graph is already instantiated before the cast executes. Likewise, an `instanceof` check after deserialization does not replace checking classes **before** decoding.

Risk depends on the payload, classpath libraries, and library versions. Not every Java-serialized payload achieves arbitrary code execution, yet **there is no basis for treating deserialization of untrusted input as safe by default**.

### Why Is This Especially Acute with Message Brokers?

1. Messages can sit in queues for hours and be replayed after consumers upgrade libraries/classpaths.
2. Publishers and consumers often have different privileges, configs, and Java versions.
3. Operators may replay DLQ messages without inspecting their content types.
4. Consumers hold credentials for databases, APIs, and secrets; instantiating unexpected objects can have consequences far beyond a parsing error.
5. Multiple consumers share exchanges, so arriving in the right queue does not guarantee the payload conforms to contract.

**Top recommendation:** never use Java native serialization as an inter-service wire format. When structured data is needed, use **JSON, Protobuf, or Avro** with **schemas, fixed target types, validation, and resource bounds**.

## 3. Spring AMQP: `contentType` Can Trigger the Java Deserialization Branch

`RabbitTemplate` and listener containers rely on `MessageConverter` to map between bytes and Java values. Two converter families deserve close attention:

| Converter | On Receiving a Message | Risk and Mitigation |
| --- | --- | --- |
| `SimpleMessageConverter` | Converts `text/plain` to `String`; `application/x-java-serialized-object` can trigger deserialization; other types typically return `byte[]` | Never let untrusted messages enter Java serialization; if legacy, set `allowedListPatterns` |
| `SerializerMessageConverter` | Can use Spring `Deserializer`/`DefaultDeserializer` on Java-serialized bytes | Restrict allowed classes; never use with untrusted sources |
| `Jackson2JsonMessageConverter` | JSON → Java via Jackson 2 (Spring AMQP 3.x; legacy API) | Trusted packages, concrete DTOs, do not trust open type metadata |
| `JacksonJsonMessageConverter` | JSON → Java via Jackson 3 (Spring AMQP 4.x) | Explicitly specify trusted packages; control schema/type headers |
| Raw `Message`/`byte[]` | App receives bytes and chooses parser itself | Can inspect size, content type, and event type **before** parsing |

Spring AMQP documentation notes explicitly: `SimpleMessageConverter` may attempt deserialization upon receiving `content-type: application/x-java-serialized-object`. **Content type is publisher-controlled metadata**; never treat a header as a security guarantee. If a producer can send arbitrary headers, simply setting an unexpected `contentType` can route the consumer down an unintended converter path.

### Never Use Broad Deserialization Converters as Default

Unsafe design:

```text
RabbitMQ queue
  -> converter picks type from producer-supplied header
  -> deserialize Object / Serializable
  -> handler(Object value)
  -> cast / execute business logic
```

Preferred design:

```text
RabbitMQ queue per event contract
  -> check content type + body size + schemaVersion
  -> parser selected by trusted code
  -> concrete OrderCreatedV1 DTO
  -> bean validation / business validation
  -> idempotent processing and ACK
```

**Never** set `SPRING_AMQP_DESERIALIZATION_TRUST_ALL=true` or `-Dspring.amqp.deserialization.trust.all=true` as a "quick fix" for rejected classes. Both flags disable the allowlist safeguard for Java deserialization. In production or when handling untrusted messages, keep **trust-all disabled**.

## 4. Safer JSON Contract: `eventType` and Consumer-Selected DTOs

Instead of sending a serialized Java class, the producer emits a clearly structured JSON event:

```json
{
  "eventType": "order.created",
  "schemaVersion": 1,
  "eventId": "evt-7fe1",
  "orderId": "DH-1001",
  "occurredAtEpochMs": 1795000000000
}
```

**Rules:**

- Content type `application/json`, UTF-8 body, zero Java-serialized objects.
- `eventType` is a **business event name**, not a JVM class name.
- `schemaVersion` declares the schema supported by the consumer; unknown versions follow explicit policy rather than guesswork.
- `eventId` identifies **one logical event** and stays stable when the producer retries the same event.
- `orderId` must conform to contract; invalid data is rejected or quarantined.
- The consumer defines a corresponding **concrete DTO** and decodes strictly into that DTO.

Example DTO as a Java record:

```java
package com.example.orders.contract;

public record OrderCreatedV1(
        String eventType,
        int schemaVersion,
        String eventId,
        String orderId,
        long occurredAtEpochMs) {
}
```

A Java record is a plain DTO and does not need `Serializable`. **Records do not validate fields automatically**: the consumer must still validate string lengths, allowed characters, numeric bounds, event types, versions, and business rules.

### Schemas and Metadata Are Not Class-Execution Directives

Use a schema registry, AsyncAPI, JSON Schema, or versioned contracts to publish:

| Field | Example | Rule |
| --- | --- | --- |
| `eventType` | `order.created` | Must belong to event-name allowlist |
| `schemaVersion` | `1` | Version supported by consumer |
| `eventId` | `evt-7fe1` | Non-blank, bounded length, stable across retries |
| `orderId` | `DH-1001` | Matches business format; never trust free-form input |
| `occurredAtEpochMs` | Epoch ms number | Within reasonable clock/contract bounds |
| `contentType` | `application/json` | Checked before parsing |
| Body size | e.g., max `64 KiB` | Reject early if exceeded |

If using `__TypeId__` between Spring apps, treat it as **untrusted metadata** and constrain values to an allowlist of aliases/types. Never let an arbitrary FQCN header dictate which object gets instantiated from the classpath.

## 5. Spring Boot 4.2+: Jackson 3 with Explicit Trusted Packages

In Spring AMQP 4.x, the new JSON converter is `org.springframework.amqp.support.converter.JacksonJsonMessageConverter`, backed by Jackson 3. Some constructors in the API configure broad trusted packages; **never rely on unchecked defaults**. Explicitly specify only the required DTO package when building the converter.

### Dependency

```xml
<!-- For Spring Boot 4.2+, RabbitMQ AMQP 0-9-1 -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Let the Spring Boot parent/BOM manage compatible Spring AMQP and Jackson versions. If the project includes separate Jackson JSON starters, inspect the dependency tree to avoid mixing Jackson 2 and 3 inadvertently.

### Configuring the Converter and Listener Container

```java
package com.example.orders.config;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SafeRabbitJsonConfiguration {

    @Bean
    JacksonJsonMessageConverter safeJsonConverter() {
        // Only the tightly controlled contract DTO package.
        // NEVER use "*" or overly broad "com.example".
        return new JacksonJsonMessageConverter(
                "com.example.orders.contract");
    }

    @Bean("safeOrderListenerFactory")
    SimpleRabbitListenerContainerFactory safeOrderListenerFactory(
            ConnectionFactory connectionFactory,
            JacksonJsonMessageConverter safeJsonConverter) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(safeJsonConverter);
        factory.setPrefetchCount(10);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

This example creates a minimal factory to highlight the converter and rejection policy. In an existing Spring Boot project with custom retry, observation, or concurrency settings, merge those into the real factory so they are not accidentally dropped.

The listener declares a **concrete type**:

```java
package com.example.orders.consumer;

import com.example.orders.contract.OrderCreatedV1;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final OrderService service;

    public OrderCreatedListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.created.v1.q",
            containerFactory = "safeOrderListenerFactory")
    public void onEvent(OrderCreatedV1 event) {
        if (!"order.created".equals(event.eventType())
                || event.schemaVersion() != 1
                || event.eventId() == null
                || event.eventId().isBlank()
                || event.eventId().length() > 128
                || event.orderId() == null
                || !event.orderId().matches("DH-[A-Za-z0-9-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid OrderCreatedV1 contract");
        }

        service.processOnce(event);
    }
}
```

`OrderService` is an application business bean that must implement **idempotent** processing keyed by `eventId`. In real projects, use a validation layer / Bean Validation on DTOs instead of putting every check inside the listener.

**Security rationale:** the signature `onEvent(OrderCreatedV1 event)` provides the expected target type so the Spring converter can infer the destination type. Trusted packages add another guardrail when type metadata is consulted. **Never** change the signature to `Object` or `Serializable` with type precedence favoring `__TypeId__` just to handle arbitrary messages flexibly.

### Spring AMQP 3.x / Spring Boot 3.x

In Spring AMQP 3.x, the equivalent JSON converter is `Jackson2JsonMessageConverter` (Jackson 2):

```java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

@Bean
Jackson2JsonMessageConverter safeJsonConverter() {
    return new Jackson2JsonMessageConverter(
            "com.example.orders.contract");
}
```

In Spring AMQP 4.x, Jackson 2 APIs are deprecated for removal; when upgrading, switch to the Jackson 3 converter/type mapper and verify how type headers map. Never copy Jackson 2 imports into a 4.x codebase and rely long-term on deprecated classes.

## 6. Never Trust the `__TypeId__` Header: Alias Mapping and Type Restriction

Spring AMQP JSON converters can consult headers like `__TypeId__` (and container type headers) to infer a Java class when needed. If a publisher sends:

```text
contentType = application/json
__TypeId__  = com.some.package.UnexpectedType
body        = { ... }
```

the application **must not** treat that header as free choice of Java class. Safer options are **concrete listener parameter types** or code-controlled alias mappings.

### Restricting Aliases with `DefaultClassMapper`

If the system must use a type ID header to distinguish an agreed list of events, map explicit aliases to permitted classes:

```java
import com.example.orders.contract.OrderCreatedV1;
import java.util.Map;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;

@Bean
JacksonJsonMessageConverter contractJsonConverter() {
    var mapper = new DefaultClassMapper();
    mapper.setTrustedPackages("com.example.orders.contract");
    mapper.setIdClassMapping(Map.of(
            "order.created.v1", OrderCreatedV1.class));

    var converter = new JacksonJsonMessageConverter(
            "com.example.orders.contract");
    converter.setClassMapper(mapper);
    return converter;
}
```

Here, `__TypeId__=order.created.v1` maps cleanly. Note the distinctions:

- `trustedPackages` restricts **by package**, not an allowlist of individual event schemas.
- `idClassMapping` defines aliases recognized by code; **it does not necessarily reject every other FQCN** if the type mapper falls back to class-name resolution.
- A listener with a **concrete parameter** plus schema validation remains the primary defense.
- If policy demands **only specific valid aliases**, validate `__TypeId__`/`eventType` against an allowlist before invoking the converter, or use a custom mapper that never falls back to arbitrary class names.

Never trust `@JsonTypeInfo` driven by untrusted input to select arbitrary classes, and never enable Jackson default typing or unsafe polymorphic deserialization for `Object` or broad interfaces without an explicit subtype allowlist. JSON **is not immune** to deserialization vulnerabilities if input can choose classes.

## 7. Validating the Envelope Before Calling the JSON Parser

Even with JSON and concrete DTOs, a massive message body or deeply nested structure can exhaust consumer resources. When you want to reject **before any converter runs**, receive raw `org.springframework.amqp.core.Message` instead of letting `MessageConverter` construct objects prior to calling the listener.

### Pre-Processing Guard Layer

Manual-ACK listener example separating **validation failures** from **business failures**:

```java
package com.example.orders.consumer;

import com.example.orders.contract.OrderCreatedV1;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class GuardedRawOrderListener {
    private static final int MAX_BODY_BYTES = 64 * 1024;

    private final SafeOrderPayloadParser parser;
    private final OrderService service;

    public GuardedRawOrderListener(
            SafeOrderPayloadParser parser, OrderService service) {
        this.parser = parser;
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.created.v1.q",
            ackMode = "MANUAL")
    public void onRaw(Message raw, Channel channel) throws IOException {
        long tag = raw.getMessageProperties().getDeliveryTag();
        byte[] body = raw.getBody();
        String contentType =
                raw.getMessageProperties().getContentType();

        // Reject before any Java deserialization or JSON parsing runs.
        if (body == null
                || body.length == 0
                || body.length > MAX_BODY_BYTES
                || !"application/json".equals(contentType)) {
            channel.basicReject(tag, false);
            return;
        }

        OrderCreatedV1 event;
        try {
            // Parser decodes into concrete type and validates schema.
            event = parser.parseAndValidate(body);
        }
        catch (InvalidOrderPayloadException invalid) {
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Complete business transaction / inbox before ACKing.
            service.processOnce(event);
        }
        catch (Exception processingFailure) {
            // Assumes queue has an appropriate DLX/retry policy.
            channel.basicNack(tag, false, false);
            return;
        }

        // Kept outside business catch so an ACK failure does not send NACK.
        channel.basicAck(tag, false);
    }
}
```

`SafeOrderPayloadParser`, `OrderCreatedV1`, `InvalidOrderPayloadException`, and `OrderService` are application contract/business types; supply concrete beans when running the full project. **Never run both `GuardedRawOrderListener` and Section 5's `OrderCreatedListener` on the same queue in one test**, as they become competing consumers.

### Minimal Parser Contract

```java
package com.example.orders.consumer;

import com.example.orders.contract.OrderCreatedV1;

public interface SafeOrderPayloadParser {
    // Parse JSON only and construct OrderCreatedV1.
    // Validate schemaVersion, eventType, and field limits.
    // On invalid input: throw InvalidOrderPayloadException.
    OrderCreatedV1 parseAndValidate(byte[] body);
}
```

Two supporting contract types for the listener:

```java
package com.example.orders.consumer;

public class InvalidOrderPayloadException extends RuntimeException {
    public InvalidOrderPayloadException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
package com.example.orders.consumer;

import com.example.orders.contract.OrderCreatedV1;

public interface OrderService {
    // Implementations must use transactions and idempotency by eventId.
    void processOnce(OrderCreatedV1 event);
}
```

Real parser implementations must select `OrderCreatedV1.class` in **code**, never from producer `__TypeId__`. With Jackson, configure limits on **nesting depth, string length, number length, and object properties**, distinguish parser errors from business errors, and validate fields post-decode. A JSON parser checking syntax alone does not guarantee a valid event. Have the parser translate syntax/schema errors into `InvalidOrderPayloadException`; the business service must run inside a transaction and detect duplicate `eventId` values before applying side effects.

**Note:** Spring listener conversion can fail **before the listener method is invoked** if using a DTO parameter and an unsafe/unsupported converter. In that case, `try/catch` inside the listener never runs; configure container error handlers/rejection policies and test them independently. Using raw `Message` as above inspects the body right inside the handler.

### Multi-Layer Resource Bounds

| Layer | Required Protection | Limitation |
| --- | --- | --- |
| Producer/Ingress | Contracts, pre-publish size limits | Does not stop a compromised producer with broker write rights |
| RabbitMQ | Max message size/broker policies, quotas, vhost permissions | Does not replace schema validation |
| Pre-parse consumer | `body.length`, content type, `eventType` allowlist | Does not inspect JSON object graph |
| JSON parser | Max depth, string length, number length, token limits | Does not understand business invariants |
| DTO/business validation | Required fields, enums, timestamps, ID formats, referential checks | Does not replace idempotency |
| Runtime | CPU/memory limits, prefetch, concurrency, timeouts | Does not automatically classify malicious payloads |

Never trust a producer-supplied `contentLength` header: **measure the actual `byte[]` length** received. If bodies are compressed, cap both **decompressed size** and compression ratio to defeat decompression bombs. In memory-constrained services, enforce limits at ingress/broker so oversized payloads are never buffered into JVM memory before checking `body.length`.

## 8. Legacy Systems Unable to Drop Java Serialization Yet: Spring AMQP Allowlists

If a legacy system still carries Java-serialized payloads, prioritize **migrating to JSON/schemas**. During transition, Spring AMQP lets you set `allowedListPatterns` on `SimpleMessageConverter` and `SerializerMessageConverter` to constrain which classes can be Java-deserialized.

Example **strictly for an isolated legacy consumer**:

```java
package com.example.legacy.config;

import java.util.List;
import org.springframework.amqp.support.converter.SimpleMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class LegacyDeserializerConfiguration {

    @Bean("legacyRestrictedConverter")
    SimpleMessageConverter legacyRestrictedConverter() {
        var converter = new SimpleMessageConverter();
        converter.setAllowedListPatterns(List.of(
                "com.example.legacy.dto.ApprovedCommandV1",
                "com.example.legacy.dto.ApprovedResultV1"));
        return converter;
    }
}
```

**Important allowlist notes:**

1. Patterns here are **Spring simple class name patterns**, not RabbitMQ topic-permission regexes. Never mix syntaxes.
2. Account for the **nested object graph**, collections, and helper classes required by legacy DTOs. Blocking an inner class breaks deserialization.
3. Avoid `*`, broad `com.example.*`, and especially allowing the entire classpath.
4. **Never** enable `SPRING_AMQP_DESERIALIZATION_TRUST_ALL=true` or `spring.amqp.deserialization.trust.all=true` to bypass errors.
5. Allowlists reduce attack surface, yet **do not guarantee allowed classes are safe**, nor do they replace size/depth limits.
6. If a converter serves only one listener, attach it to a dedicated factory rather than registering it as the global default for all queues.

**Set right expectations:** Spring AMQP defaults to an empty allowed list for Java deserialization class checks (certain simple types receive special handling). Adding a broad package to the allowlist can widen policy more than intended. Verify your exact Spring AMQP version and write negative tests.

### Do Not Treat Allowlists as an Excuse to Keep Legacy Wire Formats Forever

Renaming a DTO's package or class during a deploy can render Java-serialized messages **sitting in the backlog** unreadable. That tightly couples publishers/consumers to JDK/classpath versions. Schema-driven JSON/Protobuf/Avro manages evolution far better.

When receiving a queue with mixed formats, never let one converter auto-dispatch based on untrusted `contentType`. Establish a **clear routing contract**: separate queues, matching vhosts/permissions, or a legacy adapter accepting only authenticated sources and checking formats before parsing.

## 9. Java `ObjectInputFilter`: Defense in Depth, Not a Replacement

The JDK provides `java.io.ObjectInputFilter` to check **class names** and **graph limits** (depth, reference count, array length, bytes read) during Java deserialization. Oracle stresses avoiding deserializing untrusted data altogether; filters are strictly a risk-reduction layer when the mechanism cannot be removed immediately.

### Per-Stream Filter Example

```java
package com.example.legacy;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;

public final class RestrictedLegacyDecoder {
    private static final int MAX_MESSAGE_BYTES = 64 * 1024;

    public Object decode(byte[] bytes)
            throws IOException, ClassNotFoundException {
        if (bytes == null || bytes.length == 0
                || bytes.length > MAX_MESSAGE_BYTES) {
            throw new IllegalArgumentException("Invalid body length");
        }

        // Bound the graph and permit only the required classes.
        // This list is illustrative; test with your real object graph.
        ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
                "maxdepth=12;maxrefs=500;maxbytes=65536;"
                + "maxarray=1024;"
                + "com.example.legacy.dto.ApprovedCommandV1;"
                + "java.base/java.util.ArrayList;!*");

        try (var input = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            input.setObjectInputFilter(filter);
            return input.readObject();
        }
    }
}
```

This illustrates attaching a filter **before** `readObject()`; review actual class graphs carefully, as indirect JDK types may be blocked. **Never** expose this method to untrusted messages as a standard choice. In particular, if a filter protects only one code path while another library opens its own `ObjectInputStream`, the attack surface remains.

The JVM also supports a global filter property:

```bash
java '-Djdk.serialFilter=maxdepth=12;maxrefs=500;maxbytes=65536;maxarray=1024;com.example.legacy.dto.*;!*' \
  -jar billing-service.jar
```

These patterns follow JDK `ObjectInputFilter` syntax, **not** Spring's `allowedListPatterns`. The trailing `!*` rejects any class not matched by earlier rules. Test framework components that also use Java serialization so you do not break them unintentionally.

### Limitations to Remember

- Filters **do not make Java-serialized input inherently safe**; even an allowlisted class can contain dangerous logic or app bugs.
- Filters run during graph construction, not as semantic validators for business events.
- Filters do not protect JSON, XML, YAML, or other parsers not using `ObjectInputStream`.
- Third-party libraries may deserialize outside your configured stream/filter.
- If a JVM-wide custom filter factory is set, verify how it merges with per-stream filters and active limits.
- **Prefer isolating a legacy worker** with narrow broker permissions, minimal secrets, and a deprecation plan for legacy serialization.

## 10. JSON Is Not Automatically Safe: Type Metadata and Parser Limits

Moving to JSON removes Java native serialization risks, yet vulnerabilities persist if the app:

- Enables broad polymorphic/default typing on `Object` or shared interfaces.
- Resolves class names from `__TypeId__`, `@class`, or sender-controlled JSON fields.
- Trusts all packages via `trustedPackages("*")` and deserializes unknown types.
- Ignores payload size, deep nesting, collection lengths, and number lengths.
- Binds JSON directly onto entities with immutable/sensitive fields (mass assignment).
- Runs outdated libraries with known CVEs without patching dependencies.

### Select Parsers by Contract, Not Class Names in Headers

```text
DON'T:
  read header "__TypeId__" = "some.full.ClassName"
  -> Class.forName(header)
  -> deserialize JSON into input-chosen class

DO:
  route/queue = orders.created.v1.q
  eventType = "order.created" (allowlisted)
  schemaVersion = 1
  -> parser bound in trusted code to OrderCreatedV1.class
  -> validate fields and invariants
```

When multiple subtypes are genuinely required, declare an **explicit subtype allowlist** in reviewed code/config and verify unlisted types are rejected; never use broad root patterns like `com.*` or `*`.

### Specific Input Validation Checks

| Data | Check | Reason |
| --- | --- | --- |
| UTF-8 text | Strict decoding when required by contract | Prevents invalid bytes from silently turning into replacement chars |
| Integers, timestamps | Min/max, overflow checks | Prevents abnormal values or logic errors |
| String fields | Length, allowed chars, format | Prevents log spam and corrupt data |
| Arrays/collections | Max element count | Prevents oversized allocations |
| Nested JSON | Max depth | Reduces parser/resource exhaustion risk |
| Event version | Version allowlist, migration rules | Prevents old consumers misreading new payloads |
| Arbitrary extra fields | Intentional reject/ignore policy | Prevents silently accepting out-of-contract data |
| PII/secrets | Logging and retention limits | Prevents leaks through DLQs, logs, and dashboards |

Note that JSON converters often **ignore unknown fields** by default depending on Jackson settings; if strict contracts are required, configure the parser/validator explicitly rather than relying on defaults.

## 11. Poison-Message Handling: Never Requeue Infinitely

An unparseable message or one carrying a forbidden type ID is a **data/contract error**, not a transient broker failure. If the consumer repeatedly calls `nack(requeue=true)`, the exact same message is redelivered immediately, creating a **redelivery loop**.

### Illustrative Workflow

```mermaid
flowchart TD
    R["RabbitMQ delivery"] --> C{"Valid content type / size<br/>and schema?"}
    C -->|"No"| REJ["Reject, requeue=false"]
    REJ --> DLX{{"Dead Letter Exchange"}}
    DLX --> DLQ[("Quarantine/DLQ<br/>restricted access")]
    C -->|"Yes"| B["Business processing"]
    B -->|"Success"| ACK["basic.ack"]
    B -->|"Transient error"| RET["Bounded retry/backoff<br/>or DLQ per policy"]
    RET --> DLX
```

With Spring container-managed `AcknowledgeMode.AUTO`, conversion errors happen **before `@RabbitListener` runs**. Configure container error handlers/retry advice and dead-lettering properly. With manual ack, code must ACK/NACK with the exact delivery tag/channel; never call ACK inside a `finally` block unconditionally.

### DLQ/Quarantine Is Not Automatically Safe

- Provision the DLX, DLQ, and bindings ahead of time; missing routes can drop rejected messages.
- Restrict DLQ read permissions: it can hold sensitive data or malicious payloads.
- Never feed raw serialized bytes straight into automated inspection tools running a Java deserializer.
- Display only escaped/sanitized metadata; limit logging of bodies and headers.
- When operators replay messages, replay **only after fixing the root cause**, checking source/schema, bounding batches, and preserving event IDs.
- Quarantine sample failures with bounded retention/disk quotas instead of letting DLQs grow unbounded.

**Error observability must be categorized:** `invalid_content_type`, `payload_too_large`, `unsupported_schema`, `untrusted_type_id`, `parser_exception`, `business_retryable`. Never put `eventId` or raw payloads into metric labels to avoid high cardinality and data leaks.

## 12. Protecting RabbitMQ Ingress with Least Privilege

Deserialization safety is **one layer**. If untrusted producers can publish freely to every exchange, bad payloads still reach many consumers.

| Layer | Recommended Action | Limitation |
| --- | --- | --- |
| TLS/mTLS | Encrypt channels, verify endpoints/certs | Does not replace payload validation |
| Vhost isolation | Separate domains/tenants with different trust levels | Does not inspect message bodies |
| Resource permissions | Limit `configure/write/read` on exchanges/queues | Schema-unaware |
| Topic permissions | Limit routing/binding keys on **topic exchanges** | Does not filter individual messages already in a queue |
| Queue ownership | Producers cannot create/delete consumer queues | Does not protect consumers from buggy authorized producers |
| Typed DTO + allowlist | Restrict constructed Java types | Does not cover all business validation |
| Inbox/idempotency | Protect side effects during redelivery/retries | Does not stop parsers running on bad payloads |
| DLQ/retry/backoff | Isolate poison messages | Requires runbooks, permissions, and retention |

**Avoid admin credentials in runtime producers/consumers.** Separate accounts by service, grant only needed publish/consume/bind permissions, rotate secrets, and review stable broker/queue names.

In multi-tenant systems, restrict `routingKey` via topic permissions and validate event type/version inside the body. Remember that **a consumer permitted to read a queue can read every message routed into it**, including those routed via broad bindings created by another account.

## 13. Security Testing in Java and Spring Boot

Tests with RabbitMQ Testcontainers or a lab broker must include both valid data and rejected payloads. **You do not need exploit gadget chains or malicious payloads** to verify defenses; simply send an unlisted class/type and confirm the consumer rejects it cleanly.

### Test Matrix

| Test Input | Expected Outcome | Evidence |
| --- | --- | --- |
| Valid `OrderCreatedV1` JSON | Parsed cleanly, processed once, ACKed | Event ID in inbox/DB |
| Empty body | Rejected/quarantined | Business service never called |
| Body over 64 KiB | Rejected before JSON parsing | `payload_too_large` metric |
| `contentType=application/x-java-serialized-object` | Not deserialized in JSON-only pipeline | DLQ/quarantine; never hits service |
| `__TypeId__` from unlisted package | Rejected if type header consulted; unknown class never built | Conversion/error handler fired |
| Unsupported `schemaVersion` | Rejected or routed to intentional compatibility handler | Not processed under wrong version |
| Malformed JSON syntax | Rejected/quarantined without hot requeue | Queue free of poison loop |
| Deeply nested JSON / huge array | Controlled parser/validation error | Resource limits respected |
| Duplicate `eventId` after redelivery | Exactly one side effect | Unique constraint / inbox |
| Retry with same `eventId` but altered payload | Conflict/alert; old data not overwritten | Fingerprint or business validation |
| DLQ holding untrusted payload | Inspection tooling **does not** auto Java-deserialize | Runbook and DLQ permissions |

### JUnit Example for Body Size and Content-Type Guards

```java
package com.example.orders.consumer;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class EnvelopeGuardTest {
    private static final int MAX_BYTES = 64 * 1024;

    static boolean isAccepted(
            byte[] body, String contentType) {
        return body != null
                && body.length > 0
                && body.length <= MAX_BYTES
                && "application/json".equals(contentType);
    }

    @Test
    void acceptsSmallJsonButRejectsJavaSerializationContentType() {
        byte[] json = "{}".getBytes(
                java.nio.charset.StandardCharsets.UTF_8);

        assertTrue(isAccepted(json, "application/json"));
        assertFalse(isAccepted(
                json, "application/x-java-serialized-object"));
        assertFalse(isAccepted(
                new byte[MAX_BYTES + 1], "application/json"));
    }
}
```

This tests only the **envelope guard**; it does not yet prove the parser rejects invalid JSON or unlisted classes. Add converter/handler tests plus a real broker integration test against a test queue verifying the DLX and absence of infinite redelivery.

### Testing Legacy Java Deserialization

Never use exploit payloads. Create a test DTO implementing `Serializable` that is **outside the allowlist**, serialize it with `ObjectOutputStream` in JUnit, and assert the converter **rejects** it before business logic runs. Assert according to your library version (`SecurityException` or converter-wrapped exception); never "fix" failing tests with trust-all.

For `ObjectInputFilter`, test at minimum:

1. A valid object graph matching the allowlist.
2. An unlisted class.
3. An array exceeding `maxarray`.
4. A graph deeper than `maxdepth`.
5. A body exceeding `MAX_MESSAGE_BYTES` checked before opening `ObjectInputStream`.

Run tests in isolated environments—never publish test data to shared production queues.

## 14. Migration Plan Off Java-Serialized Messages

Legacy systems often have backlogs of Java-serialized objects. Switching converters straight to JSON renders queued legacy messages unreadable, while enabling trust-all introduces new risks.

### Controlled Migration Strategy

1. **Survey** which producers/consumers/queues still use `application/x-java-serialized-object`, which Java classes appear, and retention windows.
2. **Define the new contract:** `eventType`, `schemaVersion`, DTOs, JSON/Protobuf/Avro, and compatibility rules.
3. **Stop new legacy traffic:** updated producers emit only the safe format with stable event IDs and publisher confirms.
4. **Separate queues or version-route** for parallel processing rather than letting one converter resolve arbitrary classes from headers.
5. **Isolate the legacy consumer** in a dedicated worker/service with narrow RabbitMQ permissions, allowlist + `ObjectInputFilter` + resource bounds.
6. **Drain/backfill the backlog** in bounded batches, tracking completion; never ACK legacy messages before conversion persists or processing finishes.
7. **Recover from outbox/source of truth** if committed events need replay.
8. **Monitor** remaining legacy depth, conversion failures, DLQs, retry rates, processing latency, and memory.
9. **Remove Java deserialization completely** once legacy publishers and backlogs reach zero; clean up unused configs/permissions.
10. **Run negative tests and a security review** post-migration, focusing on type-header inputs and trust-all flags.

```mermaid
flowchart LR
    O["Legacy Java serialized queue"] --> L["Isolated legacy adapter<br/>allowlist + JDK filter"]
    L -->|"Validated business event"| N["Safe JSON exchange / queue"]
    N --> C["New consumer<br/>typed DTO"]
    P["New publishers"] -->|"application/json"| N
    L -. "Drain + disable" .-> END["Remove legacy deserializer"]
```

**Avoid bundling format migration and full business logic rewrites in one release** whenever possible. Narrowing scope simplifies root-cause analysis and lowers message-loss risk; still check for races and duplicates while adapter and consumer run concurrently.

## 15. Common Errors and How to Handle Them

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Converter builds unexpected objects | Received `application/x-java-serialized-object` or trusted header classes | Block that format, use typed JSON DTOs; allowlist only for forced legacy |
| `SecurityException: unauthorized class` in legacy consumer | Class absent from allowlist | Check contract; add only reviewed classes; **never enable trust-all** |
| JSON converter deserializes an odd type | Type metadata header trusted too broadly | Restrict trusted packages, use typed listeners, alias allowlists |
| Unparseable message loops forever | Container requeues all exceptions | Reject without requeue for invalid payloads; route to DLQ/quarantine |
| Listener `try/catch` misses converter errors | Exception throws before method invocation | Use container error handler or raw `Message` handler |
| High JVM memory with large JSON | Missing body/parser limits | Enforce byte/depth/collection caps and prefetch |
| Syntactically valid JSON creates invalid invoices | Missing schema/business validation | Validate `eventType`/`version`/`orderId` and invariants |
| DLQ overflows or leaks data | Broad DLQ read access, unlimited retention | Narrow DLQ ACLs, alerts, retention, sanitize logs |
| Same event creates two invoices | Consumer redelivery after DB commit | Inbox/unique constraint and ACK after commit |
| New deploy cannot read backlog | Java-serialized DTO coupled to old classpath | Controlled legacy adapter and contract migration |
| Team "fixes" error with `trustedPackages("*")` | Unconditional trust opened | Trust only reviewed packages/subtypes; test spoofed headers |
| Broker authenticated publisher yet bad body reached consumer | Authn/authz does not check payload schemas | Defense in depth: broker ACLs + parser/DTO validation |

## 16. Production Deployment Checklist

- [ ] Never deserialize Java objects from untrusted publisher bytes.
- [ ] Never enable `SPRING_AMQP_DESERIALIZATION_TRUST_ALL` or equivalent trust-all flags.
- [ ] Choose a safer wire format with contract-defined schemas and `eventType/schemaVersion`.
- [ ] Listeners use concrete DTOs or raw `Message` pre-parse guards; never open-ended `Object` deserialization.
- [ ] Configure narrow trusted packages/class aliases when using Jackson type mapping.
- [ ] Never pass type names from `__TypeId__` or JSON to `Class.forName`/arbitrary instantiation.
- [ ] Enforce bounds on actual body bytes, parser nesting, strings, numbers, and arrays.
- [ ] Validate all fields and business invariants before writing to DB or calling downstream services.
- [ ] Legacy `SimpleMessageConverter`/`SerializerMessageConverter` use allowlists and `ObjectInputFilter` where needed.
- [ ] Separate non-retryable data errors from transient errors; enforce DLQ/quarantine and rate limits.
- [ ] Reprocessing/DLQ viewer tools never auto-deserialize untrusted payloads.
- [ ] RabbitMQ accounts split per service/vhost with least-privilege exchange/queue/routing-key rights, TLS, and secrets.
- [ ] Test valid inputs, spoofed type headers, spoofed content types, size limits, deep JSON, and unsupported schemas.
- [ ] Enforce idempotency via stable event IDs and ACK only after side effects complete.
- [ ] Maintain a drain/migration plan to eliminate legacy Java-serialized formats.

## Self-Check Questions

1. Why is `ObjectInputStream.readObject()` dangerous on bytes from untrusted sources? Does casting after `readObject()` prevent unexpected classes from being instantiated?
2. What does `SimpleMessageConverter` do when receiving a message with `contentType=application/x-java-serialized-object`?
3. Why do TLS and RabbitMQ resource permissions not replace payload validation?
4. How should contract `eventType` be distinguished from Spring converter `__TypeId__`?
5. Why should `trustedPackages("*")` or `SPRING_AMQP_DESERIALIZATION_TRUST_ALL=true` never be used?
6. How do Spring AMQP 3.x and 4.x differ regarding Jackson JSON converters?
7. What advantage does a listener taking concrete `OrderCreatedV1` have over one taking `Object`?
8. If a JSON converter fails **before invoking `@RabbitListener`**, will a `try/catch` inside that method catch it?
9. In legacy setups, how do `allowedListPatterns` and JDK `ObjectInputFilter` differ in capability and scope?
10. Why is `ObjectInputFilter` still not an absolute defense?
11. When a message arrives with a spoofed content type or deeply nested JSON, how should the error be classified and ACKed/NACKed to prevent a poison loop?
12. Why must a duplicate `eventId` after redelivery never produce a second side effect?
13. When migrating wire formats from Java serialization to JSON, how should old backlogs and legacy worker permissions be handled?
14. Why is JSON not inherently safe if an application enables polymorphic typing on `Object` and trusts input subtypes?

## References

- [Spring AMQP — Message Converters and Java Deserialization](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring AMQP — Receiving Messages with @RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html)
- [Spring AMQP — Exception Handling and Message Rejection](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP 4.x — JacksonJsonMessageConverter Java API](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/support/converter/JacksonJsonMessageConverter.html)
- [Oracle Java — ObjectInputFilter API and Serial Filters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/ObjectInputFilter.html)
- [Oracle Java — Serialization Filtering](https://docs.oracle.com/en/java/javase/25/core/serialization-filtering1.html)
- [OWASP — Deserialization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring Boot — AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
