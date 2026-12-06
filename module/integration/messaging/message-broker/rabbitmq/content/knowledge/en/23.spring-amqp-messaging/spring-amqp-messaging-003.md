# MessageConverter for JSON and Data Contract Alignment in Spring AMQP

In a RabbitMQ system, the producer might be written in Java/Spring Boot while the consumer runs in Java, Python, or another language. The producer knows how to instantiate an `OrderCreated` object in memory, but RabbitMQ **only transports bytes and metadata**; the broker does not understand Java classes, does not validate that JSON has all required fields, and does not automatically turn objects into a shared data contract.

**Spring AMQP's `MessageConverter`** converts Java objects into messages sent to RabbitMQ and converts received messages into objects for `@RabbitListener`. For two services to interact reliably over time, beyond configuring the converter, they must agree on the **JSON structure, event name, version, data types, encoding, compatibility rules, and handling of invalid messages**.

This lesson belongs to the **Messaging with Spring AMQP** chapter of the RabbitMQ module, using Spring Boot, `RabbitTemplate`, and `@RabbitListener` over the **AMQP 0-9-1** protocol. This is Spring AMQP's message body handling approach, distinct from raw Java serialization and not the dedicated API for RabbitMQ Streams.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish message body, message properties, application headers, and Java DTOs.
- Understand the default `SimpleMessageConverter` and how to use a JSON `MessageConverter`.
- Configure a JSON converter for `RabbitTemplate` and `@RabbitListener` in Spring Boot.
- Design a self-describing `orders.created` contract with `eventId`, `schemaVersion`, and a clear payload.
- Distinguish `contentType`, `__TypeId__`, and types inferred from listener parameters.
- Handle JSON messages arriving from non-Spring services, control type mapping, and mitigate deserialization risks.
- Evolve schemas while still supporting older consumers, classify conversion errors, and avoid infinite requeue loops.

## 2. Why Shouldn't You Send Raw Java Objects as an Inter-Service Format?

A common pitfall is letting Spring use the default converter, sending a `Serializable` object, and expecting another service to decode it properly. That approach has limitations:

1. The consumer must know the exact Java class, package, class version, and compatible Java serialization mechanism.
2. Python/Node.js services cannot directly consume Java serialized bytes the way they do JSON.
3. Renaming a class or refactoring a package can break reading older data.
4. Java deserialization on untrusted data poses security risks; serialized Java objects should not be treated as an inter-service communication standard.

JSON is a popular choice because its content is human-readable, supported across many languages, and straightforward for schema/contract testing. However, **JSON only solves representation**; it does not automatically define business semantics or guarantee backward compatibility.

```mermaid
flowchart LR
    JAVA["Order service<br/>OrderCreatedV1 DTO"] --> CONV1["JSON MessageConverter"]
    CONV1 --> AMQP["AMQP message<br/>body: UTF-8 JSON<br/>properties + headers"]
    AMQP --> EX["Exchange<br/>orders.events"]
    EX --> Q["Queue<br/>billing.orders.created.v1"]
    Q --> CONV2["JSON MessageConverter"]
    CONV2 --> LISTEN["Billing @RabbitListener<br/>OrderCreatedV1 DTO"]
```

**RabbitMQ does not run MessageConverter.** Conversion happens only on the producer/consumer side. The broker routes messages by exchange, routing key, and binding, independent of whether the body contains valid JSON.

## 3. Message Parts You Need to Distinguish

An AMQP message typically has a **body** and **properties**, which can include **headers**. When Spring converts a message, these parts serve different purposes:

| Part | Example Content | Purpose |
| --- | --- | --- |
| Body | `{"eventId":"e-001","eventType":"orders.created",...}` | Business data following the JSON schema |
| `contentType` | `application/json` | Hints the body format to the consumer |
| `contentEncoding` | `UTF-8` if specified | Helps decode bytes into characters; encoding must be agreed upon |
| Routing key | `orders.created` | Routing through the exchange; **not inside the JSON body** |
| `messageId` | `e-001` | Message identifier for observability and dedup; does not by itself create exactly-once |
| Application header | `event-type=orders.created`, `schema-version=1` | Stable metadata, independent of Java packages |
| Spring header | `__TypeId__` and related type headers | Assists Spring converter in picking a Java class for deserialization |

Do not treat `__TypeId__` containing a fully qualified Java class name (such as `com.example.orders.OrderCreatedV1`) as an inter-service contract. The Java producer might change its package, while other services have no knowledge of that class. **Public contracts should rely on JSON schemas and stable event names/versions.**

## 4. Spring AMQP Processes Messages Through Two Conversion Layers

With `RabbitTemplate.convertAndSend(...)`, the converter turns a Java object into an `org.springframework.amqp.core.Message`; on receipt, the converter performs the reverse.

With a `@RabbitListener`, there can be **two stages**:

1. **AMQP message conversion:** from bytes and AMQP properties to a Java object or payload understood by Spring Messaging. This stage is handled by `org.springframework.amqp.support.converter.MessageConverter`.
2. **Method argument conversion:** from the converted payload to the listener method's parameter type if further conversion is needed. This is handled by Spring Messaging/`ConversionService`.

These two similarly named interfaces reside in different packages; make sure to use the right converter at the right stage.

| Converter | Common Behavior | When to Use |
| --- | --- | --- |
| `SimpleMessageConverter` | Receives/sends `String`, `byte[]`; supports Java serialization under specific conditions | Simple text/bytes payloads without DTO JSON conversion |
| `JacksonJsonMessageConverter` | Jackson 3 converts object ↔ JSON; Spring AMQP 4.x | Spring AMQP 4.x / matching Spring Boot projects |
| `Jackson2JsonMessageConverter` | Jackson 2 converts object ↔ JSON; common in Spring AMQP 3.x | Spring AMQP 3.x projects |
| `ContentTypeDelegatingMessageConverter` | Selects converter based on `contentType` | A system that needs to accept multiple different formats |

**Version note:** Spring AMQP 4.x introduces `JacksonJsonMessageConverter` based on Jackson 3; the legacy Jackson 2 APIs `Jackson2JsonMessageConverter` and `AbstractJackson2MessageConverter` are marked deprecated for removal in the 4.x branch. Do not copy an import for `JacksonJsonMessageConverter` into a Spring AMQP 3.x project where the class does not exist. Use the starter and library versions managed by your corresponding Spring Boot BOM.

## 5. Designing a JSON Contract: Order Created Event

Suppose `order-service` publishes an `orders.created` event so `billing-service` can create an invoice. We define an **event envelope** with identifying fields, version, and the specific data payload.

```json
{
  "eventId": "f722e1a7-831b-4aae-bc3d-6f21c1900010",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T06:00:00Z",
  "data": {
    "orderId": "ORD-1001",
    "amountMinor": 129900,
    "currency": "VND"
  }
}
```

| Field | JSON Type | Meaning / Rule |
| --- | --- | --- |
| `eventId` | string | Unique ID, stable across retries, for idempotency |
| `eventType` | string | Stable event name: `orders.created` |
| `schemaVersion` | integer | JSON contract version; starts at `1` |
| `occurredAt` | string | Occurrence timestamp in ISO 8601/RFC 3339, UTC (`Z` suffix) |
| `data.orderId` | string | Order key from the emitting system |
| `data.amountMinor` | integer | Monetary amount in the currency's smallest unit; avoid floats for currency |
| `data.currency` | string | ISO 4217 currency code, e.g., `VND` |

For `VND`, the smallest unit usually has 0 decimal places, so `129900` in the example represents 129,900 VND. For `USD`, a value of `1299` represents 12.99 USD when using cents. **How `amountMinor` is interpreted must be documented in the contract**; do not leave the consumer to guess.

### 5.1. The Contract Must Also Describe Non-JSON Details

The following details are also part of the communication contract:

- Exchange: `orders.events`; routing key: `orders.created`.
- `contentType=application/json`; body encoded in UTF-8.
- `eventType` and `schemaVersion` live **in the body**; headers are only a convenient copy if both sides agree to maintain them.
- Message ordering across queues/consumers is not guaranteed system-wide by default.
- The same `eventId` may be redelivered after ack/connection errors or producer retries; the consumer must be idempotent.
- Required/optional fields, default values, length limits, timestamp format, and schema evolution policy.

**Important:** A Java DTO is one implementation of the contract, not the single source of truth. Version a schema/specification independently of Java package structures when multiple teams or languages exchange messages.

## 6. Configuring Spring Boot to Use a JSON MessageConverter

In a Spring Boot project using `spring-boot-starter-amqp`, declare a Spring AMQP `MessageConverter` bean. Spring Boot attaches this bean to the auto-configured `RabbitTemplate` and default listener container factory when auto-configuration conditions are met.

### 6.1. Example with Spring AMQP 4.x

```java
package com.example.orders.config;

import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitJsonConfig {

    @Bean
    MessageConverter jsonMessageConverter() {
        return new JacksonJsonMessageConverter();
    }
}
```

`JacksonJsonMessageConverter` uses Jackson 3. Normally Spring Boot manages dependency versions via the starter; if selecting Spring AMQP/Jackson versions manually, ensure they are compatible.

### 6.2. Spring AMQP 3.x Projects

In Spring AMQP 3.x, replace the bean above with:

```java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;

@Bean
MessageConverter jsonMessageConverter() {
    return new Jackson2JsonMessageConverter();
}
```

This is a **version-based choice**—do not register both JSON converters and expect the framework to pick the order. Both examples use the Spring AMQP `org.springframework.amqp.support.converter.MessageConverter` interface.

### 6.3. When Creating a Custom `RabbitTemplate` or Listener Factory

If you instantiate `RabbitTemplate` manually rather than relying on Spring Boot auto-configuration, pass the converter into the template:

```java
RabbitTemplate template = new RabbitTemplate(connectionFactory);
template.setMessageConverter(jsonMessageConverter);
```

For a manually created `SimpleRabbitListenerContainerFactory`, you also need to call `factory.setMessageConverter(jsonMessageConverter)`. Conversely, if using the auto-configured template and default container factory, a `MessageConverter` bean is typically applied automatically; avoid creating a second bean with the same responsibility without controlling configuration.

**Very common mistake:** The producer uses a JSON converter while the consumer still uses the default `SimpleMessageConverter`. In that case, a `@RabbitListener` expecting a DTO may receive `byte[]` or fail conversion. Check **the converter attached on both sides**, not just whether the class is on the classpath.

## 7. Complete Example: Publishing and Receiving a DTO

The snippets below describe Java files within the same Spring Boot AMQP 0-9-1 project. Use the Spring AMQP 4.x converter configuration from Section 6.1; for Spring AMQP 3.x, substitute the bean from Section 6.2. The example uses ISO 8601 time strings to represent the contract directly, avoiding extra configuration for date/time types in the JSON mapper.

### 7.1. Java Records Representing the Contract

**`OrderCreatedData.java`**

```java
package com.example.orders.contract;

public record OrderCreatedData(
        String orderId,
        long amountMinor,
        String currency) {
}
```

**`OrderCreatedV1.java`**

```java
package com.example.orders.contract;

public record OrderCreatedV1(
        String eventId,
        String eventType,
        int schemaVersion,
        String occurredAt,
        OrderCreatedData data) {
}
```

Java `record`s make suitable immutable DTOs in this example. Spring AMQP's JSON mapper maps record component names to JSON properties using default settings. If naming customization is needed—for instance, `orderId` to `order_id`—both teams must agree on a naming strategy or use corresponding JSON annotations; do not change it unilaterally on one side.

### 7.2. Declaring the Exchange, Queue, and Binding

**`RabbitTopologyConfig.java`**

```java
package com.example.orders.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitTopologyConfig {

    @Bean
    TopicExchange orderEventsExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingOrderCreatedQueue() {
        return QueueBuilder.durable("billing.orders.created.v1")
                .quorum()
                .build();
    }

    @Bean
    Binding orderCreatedBinding(
            Queue billingOrderCreatedQueue,
            TopicExchange orderEventsExchange) {
        return BindingBuilder.bind(billingOrderCreatedQueue)
                .to(orderEventsExchange)
                .with("orders.created");
    }
}
```

Spring Boot configures `RabbitAdmin`/`AmqpAdmin` to declare topology from `Queue`, `Exchange`, and `Binding` beans when the connection is established. Whether the queue already exists, vhost permissions, and attribute compatibility must still be verified separately.

This is a **quorum** queue because the example targets critical business data. If a `classic` queue with the same name already exists, redeclaring it can trigger `406 PRECONDITION_FAILED`. Use a separate test vhost; changing queue types requires an intentional migration.

### 7.3. Publisher Using `convertAndSend`

**`OrderCreatedPublisher.java`**

```java
package com.example.orders.messaging;

import com.example.orders.contract.OrderCreatedData;
import com.example.orders.contract.OrderCreatedV1;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.UUID;

@Service
public class OrderCreatedPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderCreatedPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId, long amountMinor,
                               String currency) {

        OrderCreatedV1 event = new OrderCreatedV1(
                UUID.randomUUID().toString(),
                "orders.created",
                1,
                Instant.now().toString(),
                new OrderCreatedData(orderId, amountMinor, currency));

        rabbitTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                event,
                message -> {
                    // Metadata independent of Java FQCN, understood across services.
                    var properties = message.getMessageProperties();
                    properties.setMessageId(event.eventId());
                    properties.setHeader("event-type", event.eventType());
                    properties.setHeader("schema-version", event.schemaVersion());
                    return message;
                });
    }
}
```

`RabbitTemplate.convertAndSend` invokes the JSON converter to produce a JSON byte body; the converter also sets the appropriate `contentType`. The `MessagePostProcessor` adds `messageId` and business headers. Spring converters may add `__TypeId__` headers for Java type mapping, but **do not rely on them as a required part of a polyglot contract**.

**Note on idempotency:** `eventId` in the example is generated when creating the event. In a real application, if publishing fails and **the exact same event** needs to be retried, preserve the original event object and `eventId` (e.g., stored via an outbox) instead of calling this method again to generate a different UUID. Otherwise, the consumer will not recognize the two deliveries as the same event.

### 7.4. Consumer Receiving the DTO Directly

**`BillingOrderCreatedListener.java`**

```java
package com.example.orders.messaging;

import com.example.orders.contract.OrderCreatedV1;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderCreatedListener {

    @RabbitListener(queues = "billing.orders.created.v1")
    public void handle(OrderCreatedV1 event) {
        if (event == null
                || !"orders.created".equals(event.eventType())
                || event.schemaVersion() != 1
                || event.eventId() == null || event.eventId().isBlank()
                || event.data() == null
                || event.data().orderId() == null
                || event.data().orderId().isBlank()
                || event.data().amountMinor() < 0) {

            // Record fails contract validation; quarantine for investigation.
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid orders.created v1 event");
        }

        // In production: idempotent processing by event.eventId(),
        // persist business state inside a transaction before letting container ack.
        System.out.println("Create billing record for order "
                + event.data().orderId());
    }
}
```

With `@RabbitListener` placed on a **method** taking a single concrete DTO payload parameter, Spring AMQP can infer the `OrderCreatedV1` type from the listener signature. Thus, even if a non-Spring publisher omits `__TypeId__` while sending matching JSON, the consumer can still deserialize directly into the DTO.

This snippet only illustrates the conversion flow and basic validation; it does not implement database persistence, transactions, or idempotency. `AmqpRejectAndDontRequeueException` tells the container to reject the message without requeuing; the message goes to a **dead-letter exchange** if the queue has an appropriate DLX configured, or otherwise may be dropped. Set up an actual DLX/DLQ before expecting failed messages to be quarantined.

## 8. The `__TypeId__` Type Header and Listener-Inferred Types

Spring's JSON converter can use headers containing type information, especially when the target class is unknown. Default example in certain usages:

```text
contentType: application/json
__TypeId__: com.example.orders.contract.OrderCreatedV1
```

If the consumer resides in a different package, the producer's class name in `__TypeId__` is no longer valid on the consumer side. For listeners with a single **concrete** payload parameter, Spring AMQP by default prefers the **inferred type** from the method over the `__TypeId__` header under supported conditions.

| Consumer Context | Type Resolution Source | Note |
| --- | --- | --- |
| `@RabbitListener` on method with one `OrderCreatedV1` parameter | Typically inferred as `OrderCreatedV1` | Minimal coupling to producer's Java FQCN |
| Consumer calls `RabbitTemplate.receiveAndConvert()` without specifying type | May require `__TypeId__` or mapper/default type | Without metadata, may receive only a `Map` |
| Listener accepts an interface/abstract class | May require type header, custom mapper, or custom deserializer | Does not automatically guess the exact subtype |
| Class-level `@RabbitListener`, multiple `@RabbitHandler`s | Selects handler based on already-converted payload | Does not apply type inference like a single-method listener |
| Non-Spring publisher | Usually only JSON + `contentType` | Standardize the contract first; do not require external senders to emit Java class names |

Never blindly trust class names sent in headers by an untrusted publisher. If an application uses header-driven type mapping, restrict allowed types/packages or declare stable type name aliases. Avoid trusting all packages (such as `*`) when senders are not strictly controlled.

### Stable Type Name Mapping (Optional)

When multiple event types share a single stream and you want to rely on a type header, map business aliases to DTOs:

```java
import com.example.orders.contract.OrderCreatedV1;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import java.util.Map;

DefaultClassMapper classMapper = new DefaultClassMapper();
classMapper.setIdClassMapping(
        Map.of("orders.created.v1", OrderCreatedV1.class));
classMapper.setTrustedPackages("com.example.orders.contract");

JacksonJsonMessageConverter converter = new JacksonJsonMessageConverter();
converter.setClassMapper(classMapper);
```

This illustrates **Spring AMQP 4.x**, and is not a required addition to the concrete-parameter method listener example. If a producer uses this alias, it must configure a compatible mapper so the type header actually carries `orders.created.v1`. The contract version inside the body remains primary, and any reliance on type headers must be explicitly agreed upon by both sides.

## 9. Non-Spring AMQP Producers Must Still Send Proper Metadata

A Python, Node.js, or raw Java Client service can publish the exact JSON from Section 5 without knowing Java DTOs. It needs to send:

```text
exchange: orders.events
routingKey: orders.created
properties.contentType: application/json
properties.contentEncoding: UTF-8 (if setting this property)
properties.messageId: f722e1a7-831b-4aae-bc3d-6f21c1900010
headers.event-type: orders.created
headers.schema-version: 1
body: UTF-8 bytes of the contract JSON
```

Per Spring AMQP documentation, the Jackson converter has fallback behavior when `contentType` is omitted or defaults to `application/octet-stream`, but **you should not rely on fallback** in cross-language communication. Set `contentType=application/json` explicitly so operators and all consumers interpret the body properly.

If `contentType` is not recognized as JSON by the converter, it may return raw `byte[]` and a listener expecting a DTO will fail conversion. If a charset is specified in `contentType`, the converter can use that charset; when absent, fallback depends on version and configuration. Contracts should consistently standardize on UTF-8 to avoid unexpectedly sending UTF-16 JSON simply due to an OS default charset.

### Testing at the Message Layer Before Testing RabbitMQ

You can instantiate a DTO, call `jsonMessageConverter.toMessage(event, new MessageProperties())`, and verify:

1. `getBody()` decodes as UTF-8 JSON with the right fields.
2. `getMessageProperties().getContentType()` is `application/json` or a compatible JSON media type.
3. `fromMessage(...)` yields the expected object when type headers/target type are properly configured.
4. Money, timestamp, and version values are not unintentionally altered.

This is a codec check; it does not replace testing routing, broker persistence, retries, and acks in a real application.

## 10. Aligning Schemas and Evolving Contracts Over Time

Two applications both using JSON **does not** guarantee they interpret an event identically. Consider an example before making changes:

```json
{
  "eventId": "e-1001",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T06:00:00Z",
  "data": {
    "orderId": "ORD-1001",
    "amountMinor": 129900,
    "currency": "VND"
  }
}
```

Older consumers may still be reading **v1** messages from the queue after a new producer is deployed. Compatibility must therefore be evaluated in both directions:

- **Backward compatibility:** A new consumer can read messages emitted by an old producer.
- **Forward compatibility:** An old consumer can read messages emitted by a new producer, within the schema scope the consumer supports.

| Proposed Change | Risk | Management Approach |
| --- | --- | --- |
| Add optional field `couponCode` | Old consumers may reject unknown properties if mapper is configured strictly | Test old consumers; intentionally allow ignoring unknown fields |
| Add required field `customerId` | Old messages lack the field; new consumer cannot infer it | Provide an explicit default or introduce a new schema version |
| Change `amountMinor` from integer to string | Consumer parses incorrectly or fails | Treat as a breaking contract change; requires versioning |
| Rename `orderId` to `id` | Old consumer cannot find `orderId` | Use a parallel transition period or emit a new version |
| Change meaning of `orders.created` to "paid" | Wrong business semantics even though JSON still parses | Create a distinct event such as `orders.paid` |
| Change `currency` from `VND` to a non-standard value | Incorrect currency processing | Validate ISO 4217 and unit conventions |
| Change `occurredAt` format | Timezone parsing errors | Keep ISO 8601 UTC or version explicitly |

### 10.1. Versioning Strategy

Multiple strategies exist, but **pick one and publish it clearly in the contract**:

1. Put `schemaVersion` in the body and always check it before business processing; optionally copy it to a header for filtering/routing.
2. For semantically breaking changes, introduce a new eventType/version such as `orders.created.v2` or create dedicated queues/bindings/handlers.
3. Deploy consumers capable of reading both old and new versions first, before switching producers to emit the new version.
4. Keep support for older queued backlog messages and DLQ messages long enough before retiring old handlers.

Do not rename a Java class and assume you have released a new schema version. Likewise, do not bump a version header alone while leaving the body structure incompatible.

### 10.2. JSON Schema and Contract Tests

Across multiple teams, maintain **JSON Schemas** in a repository or schema registry alongside canonical JSON examples. Useful contract tests should:

- Verify the producer actually emits JSON conforming to the published schema.
- Verify the current consumer can read messages from the previous version.
- Test unknown fields, missing required fields, `null`, empty strings, and out-of-range values.
- Prove malformed messages are quarantined rather than retried infinitely.
- Prove redelivery of the same `eventId` does not write business data a second time.

In polyglot systems, contract tests using **raw JSON bytes** help uncover hidden dependencies on Spring `__TypeId__` metadata.

## 11. Validation Is Not an Automatic Feature of a JSON Converter

A converter only translates representation; a syntactically valid JSON payload like this can still be **business-invalid**:

```json
{
  "eventId": "",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "not-a-time",
  "data": {
    "orderId": "",
    "amountMinor": -500,
    "currency": "???"
  }
}
```

Therefore, consumers must distinguish:

- **Syntax/codec errors:** unparseable JSON, wrong content type, mismatched field types.
- **Contract errors:** missing `eventId`, unsupported version, wrong eventType, blank required data.
- **Retryable business errors:** temporary database disconnect, downstream 503, lock timeout.
- **Permanent business errors:** invalid data regardless of retries, potentially routed to a DLQ for investigation.

You can use Bean Validation (add `spring-boot-starter-validation`, annotate the DTO and use `@Valid` depending on version) or validate in code as in Section 7. **Successful deserialization does not mean the data is fit to commit to business state.**

Do not throw every exception indiscriminately into infinite retry. Classify errors by recoverability and handling strategy, especially for payment and billing events.

## 12. Handling Malformed Messages, Retries, and Dead-Letters

A malformed JSON message can cause the converter to throw an exception **before the `@RabbitListener` method is ever invoked**, so a `try/catch` inside the listener will not catch it. Spring AMQP includes a default `ConditionalRejectingErrorHandler` to detect certain fatal errors, including `MessageConversionException`, and reject them without requeuing under its default strategy.

```mermaid
flowchart TD
    IN["Broker delivers AMQP message"] --> C{"Convert JSON to DTO?"}
    C -->|"Converter error / malformed data"| F["Fatal conversion error<br/>Container error handler"]
    C -->|"Success"| V{"Validate contract?"}
    V -->|"Wrong version / field"| R["Reject without requeue"]
    V -->|"Valid"| B{"Process business logic?"}
    B -->|"Success"| A["Ack per container"]
    B -->|"Transient error"| RETRY["Bounded retry"]
    F --> DLX{"Queue has DLX?"}
    R --> DLX
    RETRY -->|"Retries exhausted"| DLX
    DLX -->|"Yes"| DLQ["DLQ for inspection/replay"]
    DLX -->|"No"| DROP["Message may be dropped"]
```

**Dead-lettering does not appear automatically just because you declared a JSON converter.** To retain rejected messages, configure a DLX/DLQ on the broker according to policy and verify a valid route exists. Without dead-lettering, a message rejected without requeue may be discarded.

Distinguish clearly:

- Malformed JSON syntax is an issue to investigate on the producer side, not something to retry thousands of times with the same bytes.
- Temporary database unavailability is retryable; use backoff, attempt limits, and an exhaustion policy.
- If the listener commits successfully and then fails before acking, the message can be redelivered; processing keyed by `eventId` must be idempotent.

Publisher confirms, consumer acknowledgements, quorum queues, and DLQs are **reliability mechanisms**; they do not fix a breaking JSON schema change.

## 13. Security Configuration and Interoperability

For messages arriving from external sources, you should:

1. Control who can publish to exchanges and vhosts, using TLS where appropriate.
2. Limit body sizes; validate inputs and bound string lengths and nesting depth.
3. Never perform Java native deserialization on untrusted data without proper safeguards.
4. Do not trust arbitrary `__TypeId__` headers to load any Java class; prefer concrete listener DTOs or allowlisted type mappings.
5. Avoid printing passwords, personal data, or sensitive payloads in converter error logs.
6. Set `contentType`, encoding, and schema version accurately; test with producers/consumers in different languages.

**Sensitive data** in events should be minimized according to purpose. Only include fields the consumer genuinely needs for its business logic.

## 14. Common Troubleshooting

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `@RabbitListener(OrderCreatedV1)` hits conversion error | Template and listener use different converters, wrong content type | Check `MessageConverter` bean and container factory |
| Consumer receives `byte[]` instead of DTO | Body/content type not treated as JSON | Set `application/json` and configure Jackson converter |
| `ClassNotFoundException` referencing producer package | Converter attempted to use `__TypeId__` containing absent FQCN | Infer type from concrete listener or use alias mapping |
| Expected `@RabbitHandler` not selected | Class-level multi-method listener needs deserialized type beforehand | Use explicit type mapping and inspect payload post-conversion |
| Malformed messages redeliver infinitely | Retry/requeue lacks error classification or error handler was replaced | Check `ConditionalRejectingErrorHandler` and DLX/DLQ |
| Deserialization succeeds but fields are empty or wrong | Missing validation / schema mismatch | Validate contract before business processing |
| Producer renames field and old consumer fails | Schema change lacked compatibility testing | Create a new version or perform a compatible rollout |
| Consumer writes duplicate data | Replay/redelivery with same eventId | Enforce idempotency via unique constraint/transaction |
| JSON is a string but consumer gets an object map | Missing concrete target type or type metadata | Check inferred type and `@RabbitListener` signature |

## 15. Hands-on Lab: Verifying the Converter and Data Contract

**Prerequisites:** Spring Boot with `spring-boot-starter-amqp`, RabbitMQ running in a test vhost, Java compatible with your Spring Boot version, the matching Jackson converter, and Management UI (optional). For Spring AMQP 4.x, use `JacksonJsonMessageConverter`; for Spring AMQP 3.x, use `Jackson2JsonMessageConverter`.

### Exercise A — Successful JSON Flow

1. Create the two records `OrderCreatedData` and `OrderCreatedV1`.
2. Declare the JSON converter bean, topic exchange `orders.events`, queue `billing.orders.created.v1`, and binding `orders.created`.
3. Send an event via `OrderCreatedPublisher.publishCreated("ORD-1001", 129900, "VND")`.
4. Observe `BillingOrderCreatedListener.handle(OrderCreatedV1)` receiving the DTO with accurate `eventId`, `schemaVersion=1`, `orderId`, and `amountMinor`.
5. Inspect the raw message/body in the test environment: UTF-8 JSON and `contentType=application/json`.

### Exercise B — Interacting with a Non-Spring Publisher

1. Use the RabbitMQ Management UI or a raw Java Client to publish **raw JSON** matching Section 5 to exchange `orders.events`, routing key `orders.created`, `contentType=application/json`.
2. Do not add Spring's `__TypeId__` header.
3. Verify the listener method with parameter `OrderCreatedV1` still receives it when the Spring JSON converter and inferred type signature are properly configured.
4. Try changing `contentType` to `text/plain` and note the conversion behavior/error, then restore the contract format.

### Exercise C — Schema and Version Changes

1. Add an optional field `couponCode` to a new message; check whether the old consumer ignores the field or errors under your actual mapper settings.
2. Change `schemaVersion` from 1 to 2 without updating the listener; verify the reject/DLQ routing policy.
3. Omit `orderId` or change `amountMinor` to a non-numeric string; compare mapping errors against validation errors.
4. Send the same `eventId` twice, then add an idempotency table or unique constraint to prove no duplicate business record is created.
5. Set up a DLX/DLQ in the test vhost and confirm malformed messages are retained for investigation instead of looping infinitely via requeue.

**Completion criteria:** You can explain which parts of a message the converter processes, how Spring chooses the DTO type, why non-Spring consumers do not need Java class names, and how to evolve schemas without losing data or misprocessing events.

## 16. Self-Check Questions

1. Does RabbitMQ parse JSON and map it into `OrderCreatedV1` itself?
2. Why is `SimpleMessageConverter` a poor choice for exchanging Java POJOs across languages?
3. Which JSON converters do Spring AMQP 4.x and 3.x use? Why can't imports be swapped arbitrarily?
4. What is the difference between `contentType`, routing key, `eventType` in the body, and `__TypeId__`?
5. Why can a `@RabbitListener` with a concrete DTO parameter still process JSON lacking `__TypeId__`?
6. When must you configure a type mapper/alias rather than relying solely on method type inference?
7. Why must `eventId` remain unchanged when a producer retries the same event?
8. Is adding an optional field always compatible with all legacy consumers?
9. If a message has invalid JSON bytes from the start, can a `try/catch` inside the handler catch that conversion error?
10. Does rejecting without requeue guarantee the message is saved in a DLQ?
11. Why doesn't a converter replace schema validation, publisher confirms, and consumer acks?

## References

- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): `SimpleMessageConverter`, `JacksonJsonMessageConverter`, `contentType`, type mappers, and charset handling.
- [Spring AMQP 3.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): Jackson 2 converters in Spring AMQP 3.x projects.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): two-stage conversion and type inference in `@RabbitListener`.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/4.0/reference/messaging/amqp.html): auto-configuration of `RabbitTemplate`, listener factories, and `MessageConverter` bean usage.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): conversion error handling, `ConditionalRejectingErrorHandler`, and dead-lettering.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): message delivery and acknowledgements.

**Takeaway:** `MessageConverter` converts Java objects to JSON bytes and back, while the **data contract** defines what those bytes mean. Two services interact reliably when they align on `contentType`, schema, event/version, encoding, upgrade rules, idempotency, and invalid message handling—without depending on producer class names.
