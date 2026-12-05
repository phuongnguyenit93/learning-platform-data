# MessageConversionException, Wrong Content Type, or JSON Shape

A producer sends an `OrderCreated` event via `RabbitTemplate`. In the RabbitMQ Management UI, the message is sitting in the queue and `@RabbitListener` is registered. Yet the consumer never enters the first line of its handler, logs repeatedly print `MessageConversionException`, and the message is rejected, redelivered, or routed to a dead-letter queue (DLQ).

This is usually **not an exchange–binding–queue routing failure**. The message arrived at its destination; failure occurs when Spring AMQP **interprets raw bytes into the Java type expected by the listener**. Causes include an incompatible `contentType`, JSON double-serialized as a string, non-JSON bytes, `__TypeId__` metadata pointing to the wrong class, DTO structure drift, or mismatched converter configurations between producer and consumer.

This article belongs to the **Troubleshooting** chapter of the **SPRING_AMQP** module. Its goal is a verification workflow from **raw AMQP message -> content type/encoding -> message converter -> listener argument -> business logic**, while protecting reliability with publisher confirms, timely ACKs, bounded retries, DLQs, and idempotency.

> **Version scope:** Java examples follow the Spring Boot 3.x / Spring AMQP 3.x style using `Jackson2JsonMessageConverter`. JSON converter class names and APIs may change in newer Spring AMQP/Jackson releases. Always check your actual dependencies; the principles around raw bytes, metadata, type inference, and pre-listener errors remain the same.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish errors in **publish/routing**, **AMQP message conversion**, **method argument conversion**, **validation**, and **business handlers**.
2. Inspect `contentType`, `contentEncoding`, body bytes, charset, compression, and type headers before blaming the DTO.
3. Explain the difference between `SimpleMessageConverter`, Jackson JSON converters, and converter wiring on `RabbitTemplate`/listener containers.
4. Spot valid JSON with the **wrong shape**: JSON string instead of object, array instead of object, or incompatible classes/fields.
5. Understand `__TypeId__`, inferred listener argument types, and type-mapping precedence; avoid coupling across services via Java class names.
6. Handle `MessageConversionException` thrown **before the `@RabbitListener` method executes**.
7. Classify unrecoverable errors for reject/DLQ; avoid infinite retries or requeues that let poison messages clog queues.
8. Design tests, metrics, safe logs, and a diagnostic runbook for payload conversion failures.

## 2. Message Path and Where Conversion Can Fail

A RabbitMQ AMQP 0-9-1 message fundamentally consists of:

- **Body**: a sequence of bytes.
- **Properties**: `contentType`, `contentEncoding`, `messageId`, `correlationId`, delivery mode, headers, timestamp, and other metadata.
- **Routing context**: published to an exchange with a routing key, then routed into queues via bindings.

The broker **does not need to understand business JSON schemas** to enqueue a message. It routes primarily on exchange/routing key/bindings and related policies.

~~~mermaid
flowchart LR
    P["RabbitTemplate / producer"] -->|"Serialized bytes + properties"| E["Exchange"]
    E -->|"Binding"| Q["Queue"]
    Q --> D["AMQP delivery"]
    D --> MC{"MessageConverter"}
    MC -->|"Valid DTO"| LA["Listener argument"]
    LA --> SV["Business service"]
    MC -->|"Wrong bytes/contentType/type"| ER["Conversion exception"]
    ER --> EH["Container error handling"]
    EH --> DLQ["Reject / DLX / DLQ"]
~~~

### 2.1. Conversion Layer 1: Java Object to AMQP Message

Producer calls:

~~~java
rabbitTemplate.convertAndSend(
        "orders.exchange", "orders.created", event);
~~~

`RabbitTemplate` uses **the message converter configured on that template** to produce bytes and properties. A JSON converter normally produces a body like `{"eventId":"..."}` and `contentType=application/json`. Another converter may send a `String` as plain text or `byte[]` as `application/octet-stream`.

If the producer calls:

~~~java
rabbitTemplate.send(
        "orders.exchange", "orders.created", rawAmqpMessage);
~~~

the message already carries its own body and properties; do not assume the template re-converts its content the way `convertAndSend()` does.

### 2.2. Conversion Layer 2: AMQP Bytes to Java Argument

Consumer:

~~~java
@RabbitListener(queues = "orders.queue")
public void handle(OrderCreated event) {
    orderService.apply(event);
}
~~~

Before `handle()` can be invoked, the listener adapter/converter must turn the message into `OrderCreated`. Two levels must be distinguished:

1. **AMQP message conversion:** from `org.springframework.amqp.core.Message` (bytes/properties) into a Java payload via a message converter (e.g., Jackson).
2. **Method argument conversion:** binding that payload to method parameters, potentially involving argument resolvers, conversion services, and validation.

A failure at either stage **prevents the handler from ever being called**. Putting `try/catch` inside `handle()` will not catch errors thrown before method invocation.

## 3. Symptom Table for Triage in the First Few Minutes

| Symptom | Likely failure point | First check |
| --- | --- | --- |
| Queue never receives messages | Producer/routing/binding, blocked publish | Check exchange, routing key, mandatory returns, publisher confirms |
| Queue has messages yet listener is never called | Conversion/argument mapping or container startup | Inspect full stack trace and content type |
| `Cannot convert from [[B] to [OrderCreated]` or similar | Body remains `byte[]`, converter cannot parse JSON | Check listener converter and `contentType` |
| `Unrecognized token` / `Unexpected character` | Body is not valid JSON | Safely inspect raw body, charset/compression |
| `Cannot deserialize value of type ... from String value` | JSON string instead of object, or wrong field type | Inspect JSON shape and sender code |
| `Cannot construct instance` / `InvalidDefinitionException` | DTO lacks creator, missing module, or non-instantiable type | Inspect record/constructors/Jackson modules |
| `InvalidTypeIdException` / unresolvable type id | Incompatible type header or polymorphic subtype | Check `__TypeId__`, allowlist, and schema |
| `ListenerExecutionFailedException` wrapping a conversion exception | Adapter/container failed before handler | Read *root cause*; do not handle based on wrapper alone |
| Payload enters handler yet validation fails | Bean Validation or business rules | Separate schema issues from invalid input and handler logic |
| Same message redelivers endlessly | Wrong requeue/retry policy for poison messages | Check error handler, reject behavior, DLX/DLQ |

**Key rule:** the exception name on the first log line may just be a wrapper; follow the `Caused by` chain down to the root cause. `MessageConversionException` exists in multiple packages—notably `org.springframework.amqp.support.converter` and `org.springframework.messaging.converter`—depending on the conversion layer.

## 4. Information to Collect Before Editing Code

For a failing message, record a minimal evidence bundle:

| Group | Fields to check | Why |
| --- | --- | --- |
| Origin | Producer service, version, deployment, timestamp | Separate new deployments from older queued data |
| Routing | Exchange, routing key, vhost, queue, binding | Confirm exact delivery path |
| Media | `contentType`, `contentEncoding`, body length | Verify wire format |
| Type metadata | `__TypeId__`, `__ContentTypeId__`, `__KeyTypeId__` if present | Identify Java type origin |
| Correlation | `messageId`, `correlationId`, `eventId` in payload | Track an event across retries/DLQ |
| Consumer | Spring AMQP version, converter bean, listener method signature | Inspect type inference behavior |
| Exception | Exception class, root cause, stack trace, Jackson field/path | Pinpoint exact failure point |
| Retry | Redelivered flag, `x-death`, retry attempts if tracked | Check for poison loops |
| Business | Entered handler or not, DB committed or not | Assess duplicate/lost side effects |

**Never log raw message bodies in production by default.** JSON may contain PII, tokens, or payment details. Start by logging `eventId`, byte length, content type, schema version, error category, and a **controlled hash**; retain raw samples only in an encrypted, access-controlled quarantine store when truly needed.

### 4.1. A Useful Diagnostic Log Entry

~~~text
service=orders-consumer
queue=orders.events.queue
eventId=E42
producerVersion=orders-api-2.4
contentType=text/plain
contentEncoding=UTF-8
bodyBytes=187
typeId=com.example.shared.OrderCreated
stage=AMQP_MESSAGE_CONVERSION
errorClass=UNSUPPORTED_CONTENT_TYPE
redelivered=false
~~~

This is an **illustrative application log format**, not fields automatically emitted by Spring AMQP. Notably, if conversion fails before deserialization, `eventId` may not yet be readable from the payload; rely on `messageId` and correlation IDs set by the producer in message properties.

## 5. `contentType`: Metadata That Guides the Converter, Not a Guarantee

A message holding JSON-looking bytes does not guarantee a consumer will parse JSON. Converters also inspect **`contentType`** and related conditions.

| Content type | Example body | Expected outcome |
| --- | --- | --- |
| `application/json` | `{"orderId":"O-1"}` | Matching JSON converter normally deserializes |
| `application/octet-stream` | Bytes of JSON | Depends on converter and version; do not assume |
| `text/plain` | `{"orderId":"O-1"}` | May be treated as plain text/bytes instead of JSON |
| `application/x-protobuf` | Protobuf binary | Requires a Protobuf converter, not Jackson JSON |
| `application/gzip` or custom compression metadata | GZIP bytes | Must decompress before parsing |
| `application/json` | Java serialization bytes | Dishonest media type; JSON parsing will fail |

### 5.1. Missing Content Type

In some versions, Spring AMQP Jackson JSON converters have a mechanism to **assume JSON** when `contentType` is missing or `application/octet-stream`, such as the `assumeSupportedContentType` option. However, exact behavior and defaults **depend on converter class and version**, and non-Spring clients may not share that assumption.

Therefore **never teach an absolute rule** that "missing content type always breaks Jackson" or "always parses fine." Producer/consumer contracts should require an **explicit `contentType=application/json`** and include tests for legacy messages missing metadata.

### 5.2. Why Fixing Content Type Alone Is Sometimes Not Enough

Suppose the body is:

~~~text
"not-json"
~~~

This is a valid JSON **string**, yet the listener expects an **`OrderCreated` object**. Setting `contentType` to `application/json` only tells the converter it may parse JSON; it does not reshape the JSON. You must fix the producer to emit the proper object, or evolve the consumer contract through a controlled migration.

Conversely, if the body is actually Protobuf bytes mislabeled `application/json`, editing the DTO or type headers will never turn Protobuf bytes into JSON.

## 6. `contentEncoding` and Charset: Right Structure, Wrong Bytes

Producer and consumer must agree on:

- Text encoding, typically UTF-8.
- Whether the body is compressed or encrypted, and the decompression/decryption order.
- Content type and schema version.
- Non-ASCII handling: person names, Vietnamese diacritics, emoji characters.
- Absence of BOM or stray bytes before the opening JSON token.

Valid JSON example:

~~~json
{
  "eventId": "81dfe285-5bcc-4c94-aec5-e11b3ba5cc2c",
  "orderId": "ORD-1001",
  "customerNote": "Deliver before 5 PM"
}
~~~

If the producer encodes UTF-8 while the consumer decodes with another charset, text fields corrupt or the JSON parser fails on invalid byte sequences. For JSON business events, **UTF-8 is standard and should be enforced consistently**.

### 6.1. Compressed Body Sent as Plain JSON

A failure pattern:

~~~text
body: 1F 8B 08 ...        # GZIP bytes
contentType: application/json
contentEncoding: UTF-8   # broken contract if bytes are still compressed
~~~

Jackson cannot parse GZIP bytes directly. Agree on a **decompression step** ahead of JSON conversion and set compression metadata consistently. Never blindly "try every decoder" on untrusted payloads, as that creates security and resource risks.

## 7. `SimpleMessageConverter` vs `Jackson2JsonMessageConverter`

`SimpleMessageConverter` and JSON converters serve different purposes:

| Sent input | Producer converter | Typical wire body/properties | JSON DTO consumer |
| --- | --- | --- | --- |
| `String` | `SimpleMessageConverter` | Text bytes, `text/plain` | May fail to parse into DTO |
| `byte[]` | `SimpleMessageConverter` | Raw bytes, binary content type | Does not infer schema |
| Serializable Java object | `SimpleMessageConverter` | Java serialized representation | Incompatible with JSON; security risks |
| `OrderCreated` | Jackson JSON converter | JSON object + `application/json` | Works when DTO/schema/type match |
| JSON text `"{...}"` | Jackson JSON converter | **Escaped JSON string** | Fails if listener expects an object |
| Raw `Message` with explicit body/properties | `RabbitTemplate.send()` | Exact body and properties set | Depends on body and metadata |

**Never use Java native serialization as a long-term cross-service messaging format.** It couples classpath and versions and introduces deserialization vulnerabilities. For external inputs, strictly restrict deserializable types and prefer explicit formats/schemas.

### 7.1. Classic Bug: Publisher Sends an Already-Serialized JSON String

Producer builds JSON text upfront:

~~~java
String jsonText = """
        {"eventId":"81dfe285-5bcc-4c94-aec5-e11b3ba5cc2c",
         "orderId":"ORD-1001"}
        """;

rabbitTemplate.convertAndSend(
        "orders.exchange", "orders.created", jsonText);
~~~

If `RabbitTemplate` uses a Jackson converter, it receives a **Java String**, so it may serialize it into a **JSON string**:

~~~json
"{\"eventId\":\"81dfe285-5bcc-4c94-aec5-e11b3ba5cc2c\",\"orderId\":\"ORD-1001\"}"
~~~

A listener expecting `OrderCreated` fails with an error like "cannot deserialize object from String" or another conversion failure. This is **double serialization**: a JSON object wrapped inside a JSON string.

**Preferred fix:** pass the **DTO**, not JSON text, to `convertAndSend()`:

~~~java
OrderCreated event = new OrderCreated(
        UUID.fromString("81dfe285-5bcc-4c94-aec5-e11b3ba5cc2c"),
        "ORD-1001",
        Instant.parse("2026-11-26T02:00:00Z"));

rabbitTemplate.convertAndSend(
        "orders.exchange", "orders.created", event);
~~~

If you genuinely must send raw JSON bytes produced by another system, construct a `Message` with explicit `body`, `contentType`, encoding, and headers, and call `send()` instead of passing a `String` to `convertAndSend()` hoping the converter skips encoding it.

## 8. Java/DTO Types Can Fail Even When JSON and Content Type Are Valid

Syntactically valid JSON can still fail to instantiate a Java object:

| JSON | Expected DTO | Common error |
| --- | --- | --- |
| `{"eventId":"abc"}` | `UUID eventId` | Invalid UUID format |
| `{"createdAt":"yesterday"}` | `Instant createdAt` | Cannot parse timestamp |
| `{"quantity":"a lot"}` | `int quantity` | Invalid numeric value |
| `[]` | `OrderCreated` object | JSON array instead of object |
| `null` | Required parameter/validation | Deserializes null, then validation or business fails |
| `{"payment":{...}}` | Old DTO expecting `orderId` at root | Schema mismatch |
| `{"unknown":1,...}` | DTO configured to fail on unknown | Unrecognized field |
| `{"amount":0}` | Business requires positive amount | **Deserializes fine**, fails validation |

### 8.1. Records and Jackson Java Time

Java 17+ DTO example:

~~~java
package com.example.orders.contract;

import java.time.Instant;
import java.util.UUID;

public record OrderCreated(
        UUID eventId,
        String orderId,
        Instant occurredAt
) {}
~~~

Jackson requires appropriate configuration for Java Time (`Instant`), such as `jackson-datatype-jsr310` via Spring Boot's managed `ObjectMapper`. Instantiating a standalone `new ObjectMapper()` without registering the module causes `Instant` deserialization to fail, even while Spring MVC JSON endpoints in the same app work fine.

### 8.2. Conversion Differs from Bean Validation

Jackson can instantiate `OrderCreated(eventId=null, orderId=null, ...)` if no conversion-time constraint rejects nulls. If using Bean Validation:

~~~java
public record OrderCreated(
        @jakarta.validation.constraints.NotNull UUID eventId,
        @jakarta.validation.constraints.NotBlank String orderId,
        @jakarta.validation.constraints.NotNull Instant occurredAt
) {}
~~~

you need a configured validation mechanism on the listener or service. **`@NotNull` does not automatically cause Jackson to throw `MessageConversionException`.** Validation and conversion are separate steps, even though both can lead to message rejection.

## 9. `__TypeId__` and Listener Inferred Types

Spring AMQP JSON converters can attach headers describing Java types, such as:

~~~text
__TypeId__ = com.example.orders.contract.OrderCreated
__ContentTypeId__ = java.lang.String
__KeyTypeId__ = java.lang.String
~~~

These are **type metadata** for the converter, not RabbitMQ routing metadata. Exchanges and bindings never read `__TypeId__` to pick queues.

### 9.1. Producer and Consumer Do Not Share a Classpath

Producer:

~~~text
Header:
  __TypeId__ = com.orders.events.OrderCreatedV2
Body:
  {"eventId":"...","orderId":"ORD-1001"}
~~~

Consumer:

~~~text
Listener argument:
  com.billing.contract.OrderCreated
~~~

If the type mapper resolves the class from the header and that class does not exist or falls outside trusted packages, conversion can fail **even when the JSON object matches the schema**. This is the risk of turning producer Java class names into a cross-service contract.

### 9.2. Which Wins: Method Signature or Header?

~~~java
@RabbitListener(queues = "orders.events.queue")
public void onEvent(OrderCreated event) {
    // ...
}
~~~

In many Spring AMQP versions, the adapter infers a **concrete inferred type** from `OrderCreated` and the JSON converter can prioritize it over producer headers. However, when a method accepts `Object`, an interface, an abstract type, a generic collection, or uses multi-method `@RabbitHandler`, type headers and mapper rules apply differently.

There is no universal rule that "headers always win" or "listener signature always wins" across every method signature. Check `TypePrecedence`, inferred arguments, converter class, mapper, and your actual Spring AMQP version.

### 9.3. Never Blindly Set `trustedPackages("*")` to Silence Errors

~~~java
// Dangerous quick fix on untrusted data:
typeMapper.setTrustedPackages("*");
~~~

Allowing headers from untrusted sources to dictate which Java classes are deserialized widens your attack surface. Safer solutions:

1. Trust only **explicitly approved packages**.
2. Declare concrete DTO parameters on listeners where appropriate.
3. Use stable logical type IDs mapped via an explicit allowlist.
4. Never enable open polymorphic deserialization for untrusted messages.
5. Restrict which producers may publish to exchanges via vhosts and permissions.

## 10. Consistent JSON Converter Configuration in Spring Boot

A common root cause is the producer using a JSON converter while the listener still uses the default `SimpleMessageConverter` or an `ObjectMapper` missing the Java Time module.

Example for **Spring Boot 3.x / Spring AMQP 3.x**:

~~~java
package com.example.orders.messaging;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersRabbitJsonConfiguration {

    @Bean
    Jackson2JsonMessageConverter ordersJsonConverter(
            ObjectMapper objectMapper) {
        return new Jackson2JsonMessageConverter(objectMapper);
    }

    @Bean
    RabbitTemplate ordersRabbitTemplate(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter ordersJsonConverter) {
        var template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(ordersJsonConverter);
        template.setMandatory(true);
        return template;
    }

    @Bean("ordersJsonListenerFactory")
    SimpleRabbitListenerContainerFactory ordersJsonListenerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter ordersJsonConverter) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(ordersJsonConverter);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(20);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
~~~

This example reuses Spring Boot's managed `ObjectMapper` for consistent Java Time and Jackson configuration. **When defining custom `RabbitTemplate` or listener factory beans, never assume all Boot properties for auto-configured beans automatically apply untouched.** Inspect the exact injected beans.

### 10.1. Reference Boot Configuration

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    virtual-host: /orders
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        default-requeue-rejected: false
~~~

If an app has multiple connection factories, listener factories, custom templates, or multiple brokers, verify which actual beans publish and consume rather than guessing from YAML.

### 10.2. `ObjectMapper` and Schema Contracts

Constructing `new ObjectMapper()` can differ from Boot's configured `ObjectMapper`: `Instant`, naming strategies, enum formats, and other settings may behave differently. On the other hand, loosening every JSON check just "so it parses" can hide **breaking schema changes**.

For example, disabling `FAIL_ON_UNKNOWN_PROPERTIES` helps handle additive optional fields in some contracts, yet **cannot** repair changed field types, altered field semantics, or invalid event IDs.

## 11. Producer Sending DTOs vs Raw JSON

### 11.1. Sending a DTO with `convertAndSend()`

~~~java
package com.example.orders.messaging;

import com.example.orders.contract.OrderCreated;
import java.time.Instant;
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(UUID eventId, String orderId) {
        var event = new OrderCreated(
                eventId, orderId, Instant.now());

        template.convertAndSend(
                "orders.events.exchange",
                "order.created",
                event,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(event.eventId().toString());
                    return message;
                });
    }
}
~~~

With a matching JSON converter, wire output typically looks like:

~~~text
exchange: orders.events.exchange
routingKey: order.created
contentType: application/json
messageId: <eventId>
body: {"eventId":"...","orderId":"...","occurredAt":"..."}
~~~

Exact body and headers depend on `ObjectMapper` and converter version. Producers may add type headers; those never replace business `eventId`s.

### 11.2. Sending Raw JSON with `send()`, Without Re-Serializing

When a JSON body already comes from a trusted, validated source:

~~~java
package com.example.orders.messaging;

import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class RawJsonPublisher {

    private final RabbitTemplate template;

    public RawJsonPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void sendJson(String json, String eventId) {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);

        Message message = MessageBuilder.withBody(bytes)
                .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                .setContentEncoding("UTF-8")
                .setMessageId(eventId)
                .build();

        template.send(
                "orders.events.exchange", "order.created", message);
    }
}
~~~

`send()` dispatches a `Message` with explicit bytes/properties and **does not wrap the String as a new JSON string**. Raw JSON still requires schema validation, and untrusted producers must never dictate Java type headers.

### 11.3. Listener Must Reference the Right Factory

~~~java
package com.example.orders.messaging;

import com.example.orders.contract.OrderCreated;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    private final IdempotentOrderService orderService;

    public OrderCreatedListener(IdempotentOrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(
            queues = "orders.events.queue",
            containerFactory = "ordersJsonListenerFactory")
    public void onCreated(OrderCreated event) {
        orderService.applyOnce(event);
    }
}
~~~

`IdempotentOrderService` is the business service to implement; transactions must commit before the listener returns. If using Bean Validation, configure validation explicitly on the listener or service—never assume JSON conversion automatically runs validation annotations.

## 12. Allowlisted Type Mappers and Event Envelopes

### 12.1. Configuring a Mapper for Allowed DTOs

In Spring AMQP 3.x with matching mapper APIs:

~~~java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.Jackson2JavaTypeMapper;
import org.springframework.amqp.support.converter.DefaultJackson2JavaTypeMapper;

DefaultJackson2JavaTypeMapper typeMapper =
        new DefaultJackson2JavaTypeMapper();

typeMapper.setTrustedPackages("com.example.orders.contract");
typeMapper.setTypePrecedence(
        Jackson2JavaTypeMapper.TypePrecedence.INFERRED);

jsonConverter.setJavaTypeMapper(typeMapper);
~~~

This snippet belongs inside a configuration method where `jsonConverter` already exists; do not copy it as a standalone class. After changing type precedence or allowlists, test generic listeners, subtypes, older messages, and other producers.

### 12.2. Envelopes Avoid Coupling to Java Class Names

Instead of forcing consumers to know producer FQCNs, use contract identifiers:

~~~json
{
  "eventId": "81dfe285-5bcc-4c94-aec5-e11b3ba5cc2c",
  "eventType": "order.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-26T02:00:00Z",
  "payload": {
    "orderId": "ORD-1001"
  }
}
~~~

The consumer selects the schema/DTO from **`eventType` + `schemaVersion`** via an allowlist and then validates. Envelopes help manage migrations and quarantine unsupported events; they **do not automatically make every schema change compatible**. Keep `eventId` stable across retries, redeliveries, and DLQ replays.

## 13. Classifying Exceptions by Layer

Find the **root cause** in the stack trace rather than reacting to the outer wrapper exception name.

| Exception or error family | Typical layer | Investigation direction |
| --- | --- | --- |
| `org.springframework.amqp.support.converter.MessageConversionException` | AMQP converter | Bytes, content type, type headers, Jackson configuration |
| `org.springframework.messaging.converter.MessageConversionException` | Spring Messaging method argument | Payload failed conversion to listener parameter |
| `ListenerExecutionFailedException` | Adapter/container wrapper | Inspect `Caused by` for inner failure |
| Jackson `JsonParseException` | JSON syntax/bytes | Body, charset, compression/encoding |
| Jackson `MismatchedInputException` | JSON shape mismatches DTO | Object/array/string, nested structure |
| Jackson `InvalidFormatException` | Value unconvertible to target type | UUID, number, enum, timestamp |
| Jackson `InvalidDefinitionException` | DTO/module/constructor misconfigured | Java Time module, records, creators |
| Jackson `InvalidTypeIdException` | Subtype/type metadata mapping | `__TypeId__`, polymorphism, allowlist |
| Validation exception | Post-conversion validation | `@Valid`/validator and business constraints |
| `AmqpRejectAndDontRequeueException` | Listener error policy | Container instructed to reject without requeue |
| Connection/channel `AmqpException` | RabbitMQ infrastructure | Auth, permissions, closed channel, network |

**Note:** these errors may be wrapped inside `ListenerExecutionFailedException` or another framework exception. Logging only the first line without `Caused by` often sends you to the wrong layer.

### 13.1. Three Condensed Stack Traces

**Wrong converter or media type:**

~~~text
ListenerExecutionFailedException
  caused by MessageConversionException:
    Cannot convert from [[B] to [com.example.OrderCreated]
~~~

Check the listener's actual converter and `contentType`. Do not edit the DTO before the body is even parsed.

**JSON string instead of object:**

~~~text
MessageConversionException
  caused by MismatchedInputException:
    Cannot construct OrderCreated from String value
~~~

Check whether the producer passed an already-serialized JSON `String` to a Jackson converter.

**Java Time missing module:**

~~~text
MessageConversionException
  caused by InvalidDefinitionException:
    Java 8 date/time type java.time.Instant not supported
~~~

Check the actual `ObjectMapper` used by the converter and its Java Time module. Working MVC REST controllers **do not prove** the AMQP converter uses the same mapper.

### 13.2. Validation Is Distinct from Conversion

For instance, `orderId=""` deserializes cleanly into an empty `String`, after which `@Valid` or the service catches `@NotBlank`. Lumping both under "JSON parse error" skews dashboards and retry policies.

Classify separately: `malformed_json`, `unsupported_media_type`, `invalid_type_id`, `schema_mismatch`, `validation_failed`, `business_error`, and `transient_downstream`.

## 14. Pre-`@RabbitListener` Errors: Try/Catch Inside the Handler Is Not Enough

The code below **cannot catch conversion errors occurring before method invocation**:

~~~java
@RabbitListener(queues = "orders.events.queue")
public void onCreated(OrderCreated event) {
    try {
        orderService.applyOnce(event);
    } catch (Exception ex) {
        // Only sees errors AFTER event was already constructed into a DTO.
    }
}
~~~

When the converter cannot build `OrderCreated`, the framework cannot invoke the method with that parameter type. Failures flow to **listener adapter/container error handling**.

### 14.1. `ConditionalRejectingErrorHandler` and Fatal Errors

In many Spring AMQP versions, `ConditionalRejectingErrorHandler` treats certain failures—including message conversion and argument mapping errors—as **fatal**, allowing the container to reject without requeueing. This stops poison messages from infinitely cycling when they can never become valid DTOs.

Exact runtime behavior still depends on:

- Spring AMQP version and configured error handler class.
- Default or custom `FatalExceptionStrategy`.
- Listener container factory and advice chain.
- Presence of DLX/DLQ, queue type, and broker version.
- `x-death` headers / handling of previously dead-lettered messages.

**Never assume every conversion error automatically lands in a DLQ.** Run real tests, measure DLQ counts, and verify routing. Without a valid DLX, rejecting without requeue removes the message from the work queue **leaving no copy for investigation**.

### 14.2. `defaultRequeueRejected=false` Is Not a Cure-All for Every Exception

~~~java
factory.setDefaultRequeueRejected(false);
~~~

Depending on error flow, this prevents certain exceptions from triggering infinite requeues. However, it can also immediately discard/DLQ **transient failures** if you lack proper retries or error classification.

Classify clearly:

- **Permanent conversion/schema error:** reject without requeue; send to DLQ/quarantine; fix contract or data.
- **Transient DB/HTTP error:** bounded retry with backoff, or a budgeted delayed retry queue.
- **Already-committed duplicate:** skip side effects, succeed, and ACK.
- **Deployment mismatch rejecting valid older events:** halt rollout and restore compatibility; never purge messages.
- **Authentication/channel error:** fix connections/permissions; do not loosen type mappers arbitrarily.

### 14.3. Manual ACK Does Not Fix Conversion Errors Either

Switching to `AcknowledgeMode.MANUAL` will not make an invalid DTO parse. Failures still happen before the listener executes and require a concrete error handler. Never enable no-ack unconditionally just to shrink queue depth: marking unprocessed messages as delivered loses business data.

## 15. Dead-Letter Topology for Unconvertible Messages

A sound operational design is **work queue -> DLX -> terminal DLQ**:

~~~mermaid
flowchart LR
    P["Publisher / JSON DTO"] --> E["orders.events.exchange"]
    E -->|"order.created"| W["orders.events.queue"]
    W --> L["Converter + @RabbitListener"]
    L -->|"OK: DB commit then ACK"| OK["Processed"]
    L -->|"Fatal: reject without requeue"| X["orders.events.dlx"]
    X -->|"order.invalid"| D["orders.events.dlq"]
    D --> T["Triage / fix / replay"]
~~~

### 15.1. Declaring Topology in Spring AMQP

~~~java
package com.example.orders.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {

    static final String EXCHANGE = "orders.events.exchange";
    static final String KEY = "order.created";
    static final String QUEUE = "orders.events.queue";
    static final String DLX = "orders.events.dlx";
    static final String DLQ = "orders.events.dlq";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("order.invalid")
                .build();
    }

    @Bean
    Binding ordersBinding() {
        return BindingBuilder.bind(ordersQueue())
                .to(ordersExchange())
                .with(KEY);
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ordersDlq() {
        // Terminal DLQ does not dead-letter back into the source queue.
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersDlqBinding() {
        return BindingBuilder.bind(ordersDlq())
                .to(ordersDlx())
                .with("order.invalid");
    }
}
~~~

Note: hardcoding `x-dead-letter-exchange` in queue arguments is difficult to change once the queue exists. RabbitMQ policies are often better operationally to avoid redeclarations; check policy/argument precedence and queue type behavior. **Never redeclare a production queue with inequivalent arguments just while trying to fix a JSON error.**

### 15.2. Verify the DLQ End-to-End

Rejecting without requeue **does not prove** the message was safely retained:

1. Does the DLX exchange exist in the same vhost?
2. Are the binding and dead-letter routing key accurate?
3. Is the DLQ durable with appropriate retention policies?
4. Is there any dead-letter loop routing back to the work queue?
5. With your actual broker/queue type, does dead-lettering reliably deliver to the target?
6. Are message properties and diagnostic metadata preserved?
7. Are alerts wired when the DLQ receives new messages, with a triage/replay procedure?

If the DLX/target queue is misconfigured, messages may never arrive in the expected DLQ. Run fault-injection tests in staging rather than only reviewing Java code.

## 16. Bounded Retries for Business Errors, Not Infinite Retries on Broken JSON

Example in Spring AMQP 3.x using `RetryInterceptorBuilder`:

~~~java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetryingListenerConfiguration {

    @Bean("retryingOrdersFactory")
    SimpleRabbitListenerContainerFactory retryingOrdersFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter converter) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(converter);
        factory.setDefaultRequeueRejected(false);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(500L, 2.0, 2000L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());

        return factory;
    }
}
~~~

`maxAttempts(3)` **includes the initial attempt**, meaning at most two in-process retries for error paths passing through the retry advice. It is not **three broker redeliveries**. For pre-listener conversion failures, the error handler / fatal exception strategy may act differently, so **do not assume every JSON error will be retried three times**.

If a JSON body is permanently schema-invalid, retrying three times cannot repair the bytes. It is better to **fail fast** to a DLQ/quarantine and flag the broken contract; save retries for self-healing transient DB/HTTP errors.

### 16.1. In-Process Retry vs Delayed Retry

| Mechanism | Condition | Impact |
| --- | --- | --- |
| Stateless Spring Retry around handler | Brief transient failures | Holds consumer thread during backoff |
| Immediate requeue into work queue | Message may redeliver instantly | Easily loops and starves valid messages |
| TTL + DLX / delayed retry queue | Need deferred retry spacing | Needs clear topology/limits; risks loops if misconfigured |
| Terminal DLQ/quarantine | Permanent errors or exhausted retry budget | Held for investigation, never endlessly replayed |
| Application outbox retry | Publish lacks confirmation | Different purpose from consumer business retries |

For deserialization errors, **you cannot make an invalid payload turn into a valid DTO by increasing retry counts**. Fix the schema, producer, converter, or run a controlled legacy migration.

## 17. Inspecting Raw AMQP Messages Without Corrupting Production Queues

When conversion errors prevent DTO listeners from executing, diagnose with a **raw `org.springframework.amqp.core.Message`** in a test environment, or inspect a **quarantined copy**.

Never attach an ad-hoc raw listener "just to peek" onto the **live production queue**: that new consumer competes with business consumers and can steal messages. Use staging, a dedicated debug queue bound appropriately, or read copies from DLQ/quarantine per runbook.

### 17.1. Raw Listener Example Without JSON Parsing in the Handler

~~~java
package com.example.orders.diagnostics;

import java.util.Arrays;
import java.util.HexFormat;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RawMessageDiagnostics {

    @RabbitListener(
            queues = "orders.diagnostics.queue",
            containerFactory = "rawDiagnosticsFactory")
    public void inspect(Message message) {
        var props = message.getMessageProperties();
        byte[] body = message.getBody();

        String prefixHex = HexFormat.of().formatHex(
                Arrays.copyOf(body, Math.min(12, body.length)));

        System.out.printf(
                "type=%s encoding=%s bytes=%d prefixHex=%s%n",
                props.getContentType(),
                props.getContentEncoding(),
                body.length,
                prefixHex);

        // Metadata and bounded prefix only; never log JSON bodies with PII.
    }
}
~~~

`HexFormat` is built into Java 17+. Define `rawDiagnosticsFactory` with a raw-friendly converter/config and point it at a diagnostic queue **isolated** from business queues. Do not treat this handler as always-on production logging; it is an access-controlled diagnostic tool.

### 17.2. With a DLQ, Preserve Copies for Replay

To investigate a DLQ message:

1. Record message ID / correlation ID and affected message count.
2. Back up/quarantine raw body + properties **safely** before modifying anything.
3. Inspect `contentType`, encoding, and leading bytes (magic bytes if compressed).
4. Read `x-death` accurately as dead-letter history, not a count of every exception.
5. Check schema/version and producer release.
6. Test parsing offline with the expected converter and DTO.
7. Replay only after an approved correction plan and verified idempotency.

**Never run `basic.get` or attach an extra consumer casually on production queues** because reading alters delivery/ACK/requeue states and message ordering.

## 18. Standalone Converter Tests to Separate JSON Bugs from Broker Bugs

A converter test requires no RabbitMQ server: construct a `Message` with bytes and properties and invoke the converter to see if it builds the DTO.

**JUnit 5** example (Spring AMQP 3.x):

~~~java
package com.example.orders.messaging;

import static org.junit.jupiter.api.Assertions.assertInstanceOf;

import java.nio.charset.StandardCharsets;
import com.example.orders.contract.OrderCreated;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.DefaultJackson2JavaTypeMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

class OrderJsonConversionTest {

    @Test
    void convertsRawJsonObjectToOrderCreated() {
        var mapper = new ObjectMapper().findAndRegisterModules();
        var converter = new Jackson2JsonMessageConverter(mapper);
        var typeMapper = new DefaultJackson2JavaTypeMapper();
        typeMapper.setTrustedPackages("com.example.orders.contract");
        converter.setJavaTypeMapper(typeMapper);

        String body = """
                {
                  "eventId": "81dfe285-5bcc-4c94-aec5-e11b3ba5cc2c",
                  "orderId": "ORD-1001",
                  "occurredAt": "2026-11-26T02:00:00Z"
                }
                """;

        Message raw = MessageBuilder
                .withBody(body.getBytes(StandardCharsets.UTF_8))
                .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                .setContentEncoding("UTF-8")
                .setHeader("__TypeId__", OrderCreated.class.getName())
                .build();

        Object value = converter.fromMessage(raw);

        assertInstanceOf(OrderCreated.class, value);
    }
}
~~~

This test assumes `jackson-datatype-jsr310` is on the classpath so `findAndRegisterModules()` supports `Instant`. Adjust for your project's converter/API version.

### 18.1. Tests Should Cover Failure Cases Too

- Valid raw JSON object with right type/media -> deserializes into DTO.
- JSON string wrapping JSON text -> **must** catch the shape mismatch.
- `text/plain` with JSON body -> document actual converter behavior.
- Missing `contentType` -> verify `assumeSupportedContentType` behavior for your version.
- Invalid UTF-8 or GZIP bytes with wrong media type -> must not pass as valid JSON.
- Type header naming an untrusted Java class -> must not silently bypass the allowlist.
- JSON with invalid UUID/Instant -> exception gives clear cause.
- Newer JSON schema version -> handled per migration contract or quarantined.

If a unit test parses fine while the live listener still fails, check **which converter bean is actually wired** and the argument conversion step. Never blame the broker for corrupting JSON when a hand-built test converter differs from production.

## 19. Schema Evolution: Producer Upgrades Before Consumer

Many `MessageConversionException` incidents surface right after deployment because producer and consumer no longer share the same contract.

| Change | Potentially compatible? | Risk |
| --- | --- | --- |
| Add an optional field | Often yes | Consumer fails if strict unknown-properties checking is on |
| Add a required field | Needs migration | Older messages lack the field |
| Change `int amount` to `String amount` | Breaking without adapter | Jackson coercion may silently corrupt semantics |
| Rename `orderId` to `id` | Needs alias/versioning | Old consumer misses required field |
| Change ISO-8601 date to epoch integer | Needs agreement/module | Wrong parsing or timezone distortion |
| Change object to array | Breaking | Mismatched JSON shape |
| Change `eventType` or type header | Potentially breaking | Consumer cannot resolve class/schema |
| Remove enum value or add new enum | Needs compatibility plan | Old consumer rejects unknown enum constant |

### 19.1. Safe Compatible Rollout Workflow

A generally safe rollout sequence:

1. Define **`schemaVersion`** and a compatibility policy (backward/forward/both as required).
2. Deploy the new consumer first if it can read both old and new payload versions.
3. Upgrade the producer once the new consumer is fully rolled out.
4. Monitor conversion failures by producer version, event type, and schema version.
5. Wait out retention/retry/replay windows; new consumers may still receive old messages from DLQs.
6. Remove legacy compatibility paths only after no old producers or historical replays remain.
7. Maintain controlled migration/replay scripts for quarantined messages.

**Never assume "both services deployed together" guarantees safety**: RabbitMQ may hold messages queued before deployment, and DLQs may hold data from last month. Consumers must be tested against **historical messages**, not only fresh payloads from the matching producer version.

### 19.2. Alias Example for Field Renames

With Jackson:

~~~java
package com.example.orders.contract;

import com.fasterxml.jackson.annotation.JsonAlias;
import java.time.Instant;
import java.util.UUID;

public record OrderCreated(
        UUID eventId,
        @JsonAlias({"id"}) String orderId,
        Instant occurredAt
) {}
~~~

`@JsonAlias` accepts alternative input names during deserialization. It works as a **transitional bridge**, not a guarantee that two names share identical business semantics or handle messages containing both fields simultaneously. Test precedence behavior and avoid keeping ambiguous aliases forever.

### 19.3. Collections, Generics, and Polymorphism

Listeners expecting `List<OrderCreated>` or `Map<String,OrderCreated>` need full type preservation; plain `List.class` can yield `List<LinkedHashMap>`. For polymorphic hierarchies, enforce allowed subtypes with an explicit allowlist and schema contract.

If a listener switches from a concrete DTO to `Object` just to "dodge errors," conversion yields a generic map while downstream code breaks on casts or loses validation. **Never treat switching to `Map` as fixing compatibility** unless the app explicitly classifies schemas and validates each variant.

## 20. Observing Errors Before the Listener Is Invoked

To pinpoint where messages fail, instrument metrics and logs across **producer, container/error handler, DLQ, and business service**.

| Metric (illustrative name) | Source | Meaning |
| --- | --- | --- |
| `app_amqp_conversion_failed_total` | Listener container / error handler instrumentation | Count of unconvertible messages |
| `app_amqp_handler_failed_total` | Business service | Failures after DTO creation |
| `app_amqp_handler_completed_total` | Business service | Completed/committed events |
| `app_amqp_duplicate_suppressed_total` | Consumer inbox | Previously processed messages deduplicated |
| `app_amqp_publisher_returned_total` | RabbitTemplate returns | Unroutable publishes |
| `app_amqp_publish_confirm_timeout_total` | Producer | Unknown publish outcomes |
| `app_amqp_dlq_arrivals_total` | DLQ monitor | Quarantined messages |
| `rabbitmq_detailed_queue_messages_ready` | RabbitMQ Prometheus (when enabled) | Ready queue depth |

`app_` names in this table are **application conventions**, not metrics automatically exported by Spring Boot/Micrometer. Never attach `eventId` or raw exception messages as Prometheus counter labels, or cardinality will explode.

### 20.1. Useful Log Classification

A conversion error log should capture:

~~~text
level=ERROR
stage=AMQP_MESSAGE_CONVERSION
queue=orders.events.queue
eventId=E42
producerService=orders-api
producerVersion=2.6.1
schemaVersion=2
contentType=application/json
contentEncoding=UTF-8
bodyBytes=243
typeId=order.created.v2
errorClass=INVALID_FORMAT
jsonPath=$.occurredAt
redelivered=false
action=REJECT_TO_DLQ
~~~

`jsonPath` and `typeId` are not always available; log them only when safely extracted from exceptions/metadata. **Never log PII, secrets, or raw JSON** unless redacted and governed by access policies.

### 20.2. Conversion Failures Can Coincide with Resource Alarms or Missing Consumers

If DLQs spike right after a deployment, suspect conversion mismatch. If queue `ready` grows with no DLQ entries and `consumers=0`, listeners likely never subscribed due to startup/auth/topology errors—never reaching deserialization. If publishers hit broker resource alarms, messages may **not even be reaching queues**. Check together:

1. Publisher confirms/returns and outbox age.
2. Queue ready/unacked, consumer count, and broker alarms.
3. Listener container logs and conversion error counts.
4. DLQ routing and message IDs.
5. DB commits and business SLOs.

**Never infer from an empty queue that all JSON parsed cleanly.** Messages may have been dead-lettered/dropped or never routed to the work queue.

## 21. Diagnostic Decision Tree

~~~mermaid
flowchart TD
    A["Is message in expected queue?"] -->|"No"| B["Check exchange/key/binding, confirms, returns, outbox"]
    A -->|"Yes"| C["Is consumer registered and receiving deliveries?"]
    C -->|"No"| D["Check vhost, auth, listener container, queue declare"]
    C -->|"Yes"| E{"Did handler enter line 1?"}
    E -->|"Yes"| F["Business validation, DB/API, transaction"]
    E -->|"No"| G["Inspect conversion/argument root cause"]
    G --> H{"Are body bytes valid JSON?"}
    H -->|"No"| I["Fix producer format/charset/compression"]
    H -->|"Yes"| J{"Do contentType and converter match?"}
    J -->|"No"| K["Fix media type/bean/factory"]
    J -->|"Yes"| L{"Are DTO/type headers/schema valid?"}
    L -->|"No"| M["Fix DTO/type mapper/version; quarantine"]
    L -->|"Yes"| N["Check method arguments and validation"]
~~~

### 21.1. Evidence-First Sequence

**Step 1 — Define scope.** One message ID, one queue, one producer version, or all consumers? Did errors start after a producer or consumer deployment?

**Step 2 — Inspect original data.** Use staging/DLQ or an authorized raw copy to check content type, charset, byte length, JSON shape, and type headers. Never consume ad hoc from production queues.

**Step 3 — Verify live converters.** Check the actual `RabbitTemplate` bean, selected `containerFactory`, and configured `ObjectMapper`, not just YAML files.

**Step 4 — Reproduce offline.** Write a unit test for the converter/DTO using the exact body, properties, and dependency versions, then verify full listener adapter behavior with an integration test when needed.

**Step 5 — Classify retries.** Permanent schema/type errors must never requeue forever; transient infrastructure/business errors belong under bounded retry budgets.

**Step 6 — Recover and reconcile.** After fixing code/config, selectively replay DLQ messages preserving original event IDs and idempotency before closing the incident.

## 22. Fourteen Hands-On Test Scenarios

Run these scenarios in staging with isolated broker/vhost/exchange/queue and test data. For each, record **root cause**, conversion error, DLQ count, message ID, ACK/reject outcome, and business commit.

### A. Valid JSON, Matching Converter

1. Producer sends `OrderCreated` via Jackson converter with `application/json`.
2. Listener expects concrete DTO with matching converter contract.
3. Verify body is a JSON object, listener runs, DB commits.
4. Check ACK and success metrics.

**Expected:** baseline healthy path; reference point for all failure scenarios.

### B. JSON Bytes with `text/plain`

1. Send raw JSON body with `contentType=text/plain`.
2. Listener expects DTO using Jackson converter.
3. Observe version-specific conversion/argument mapping behavior.
4. Fix producer to `application/json` and retest.

**Expected:** understand media type impact; avoid blaming JSON bytes when only a property is wrong.

### C. Missing `contentType`

1. Send raw JSON without setting media type.
2. Test against your actual converter/version.
3. Check `assumeSupportedContentType` behavior if present.
4. Compare against explicit `application/json`.

**Expected:** do not generalize one version's fallback assumption across all systems.

### D. Double Serialization of a Java String

1. Pass a String already containing JSON to `convertAndSend()` using a Jackson converter.
2. Observe raw body as a quoted JSON string.
3. Listener expecting `OrderCreated` fails conversion.
4. Fix producer to pass the DTO or use `send()` with a raw `Message`.

**Expected:** distinguish a JSON object from a JSON string containing JSON text.

### E. GZIP Body Marked as JSON

1. Compress a JSON body and mistakenly label it `application/json`.
2. Let the converter parse it directly.
3. Observe parser/byte-signature errors.
4. Add contract-compliant decompression in the test.

**Expected:** recognize compression/content-encoding errors vs DTO bugs.

### F. Malformed UUID and Instant

1. Send `eventId="abc"` or `occurredAt="yesterday"`.
2. Observe Jackson `InvalidFormatException` / related failure.
3. Fix payload to match schema.
4. Add post-conversion validation for business constraints.

**Expected:** never retry invalid field formats indefinitely.

### G. Missing Java Time Module in `ObjectMapper`

1. Build converter with plain `new ObjectMapper()` without registering the time module.
2. Deserialize a DTO containing `Instant`.
3. Compare with a properly configured `ObjectMapper`.
4. Verify the actual converter bean wired into the listener.

**Expected:** catch mismatches between MVC object mappers and AMQP converters.

### H. Type Header Pointing to Nonexistent Class

1. Send valid JSON body with `__TypeId__` naming a producer-only class.
2. Configure consumer so the test actually exercises header-based type lookup.
3. Observe class-resolution/type-mapping or trusted-package failures.
4. Switch to inferred DTOs or an allowlisted type mapping.

**Expected:** never open `trustedPackages("*")` recklessly.

### I. Producer Evolves DTO Fields or Enums

1. Producer adds/changes a field under a new schema.
2. Older consumer pulls message from the queue.
3. Observe conversion/validation failures if incompatible.
4. Apply compatible schema versions/aliases/migration and retest.
5. Also test old DLQ messages after deploying the new consumer.

**Expected:** evaluate compatibility across deployments and retention windows.

### J. Handler Never Invoked so Try/Catch Never Runs

1. Send unparseable JSON to a typed listener.
2. Place a metric/log on line 1 of the method.
3. Verify line 1 never executes.
4. Inspect container/error handler logs and rejection behavior.

**Expected:** place observability hooks ahead of the listener method.

### K. Poison Message and Terminal DLQ

1. Send a permanently invalid payload.
2. Check error handler / fatal strategy on your actual version.
3. Verify message enters DLQ cleanly with no requeue loop.
4. Inspect body/properties from authorized quarantine.
5. Fix and replay using original ID.

**Expected:** zero lost error messages and no retry storms.

### L. Misconfigured DLX/Binding

1. Intentionally misconfigure DLX or dead-letter routing key on a test queue.
2. Send a conversion-failing message.
3. Check work queue, DLQ, and broker logs.
4. Fix topology through a valid migration.
5. Retest with a new test event.

**Expected:** reject does not guarantee the message landed in a DLQ.

### M. DB Commits Yet Consumer ACK Is Lost

1. Process and commit a valid event to DB.
2. Simulate connection drop before the broker receives ACK.
3. Allow redelivery.
4. Verify inbox/unique constraint blocks duplicate side effects.
5. Distinguish valid redeliveries from poison messages.

**Expected:** connection failures are not misdiagnosed as conversion errors.

### N. Publish/Routing Bug Instead of Conversion Bug

1. Send a valid event with an unbound routing key.
2. Enable mandatory/returns and correlated publisher confirms.
3. Verify the event never reached the work queue.
4. Fix routing and replay from outbox with original event ID.
5. Verify DTO listener succeeds once routed.

**Expected:** fix the right layer; do not touch converters when messages never reached the consumer.

## 23. Runbook When Conversion Errors Spike After Deploy

Scenario: minutes after a release, `orders.events.queue` begins filling the DLQ, events stall, and logs emit `MessageConversionException`.

**Goal:** contain blast radius, lose no data, isolate the producer/consumer/schema mismatch, and verify recovery.

### Phase 1 — Protect Data

1. Identify **vhost, queue, producer version, consumer version, and start time**.
2. Check broker resource alarms, consumer counts, and publisher confirms/returns to separate broker issues from converter failures.
3. Verify DLX and DLQ are functioning; if DLQ is missing/misconfigured, **halt the failing flow per runbook** before more messages are dropped.
4. Never purge work queues or DLQs to "clear red alerts."
5. Keep events in producer outboxes whenever publish outcomes are uncertain.
6. Safely capture a few protected message IDs/samples without dumping sensitive payloads.

### Phase 2 — Find Root Cause

1. Read the root cause in stack traces; separate AMQP conversion from method argument/validation failures.
2. Compare raw body and properties between one succeeding message and one failing message.
3. Check `contentType`, `contentEncoding`, `__TypeId__`, and `schemaVersion`.
4. Verify whether the producer sends DTOs, raw JSON, or double-serialized Strings.
5. Identify which converters `RabbitTemplate` and `containerFactory` actually use.
6. Check `ObjectMapper`, Java Time module, type mapping, and trusted packages.
7. Reproduce in a converter unit test; add a real-broker integration test when needed.

### Phase 3 — Restore Compatibility

1. If a new producer emits incompatible payloads, **roll back the producer** or deploy a dual-reading consumer.
2. If converter/listener beans are miswired, fix config and canary deploy.
3. If media type is wrong, fix the producer first; use controlled adapters/migrations for legacy queued messages.
4. If schema drifted, update DTOs, envelope/schema registry policies, or versioned deserializers; never weaken type allowlists unsafely.
5. Keep retries for transient failures; send permanent conversion errors to DLQ/quarantine with a clear stop.

### Phase 4 — Replay and Sign-Off

1. Verify a previously failing message now deserializes in staging.
2. Replay a small batch from DLQ preserving **original `eventId`**.
3. Watch duplicate suppression, DB commits, ACKs, publisher confirms, and DLQ counts.
4. Scale replay speed only within downstream capacity without triggering resource alarms.
5. Reconcile source events against targets by ID, not raw message counts alone.
6. Audit all active producer versions and older messages remaining in backlogs/DLQs.
7. Document root cause, regression tests, guardrails, and owners.

**Incident closure criteria:** conversion failures return to baseline, DLQs are triaged or owned, valid events commit within SLO, and zero source events are lost or left with unreconciled duplicate side effects.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading only the outermost exception | Fixes the wrong layer | Follow `Caused by` to root cause |
| Assuming the broker validates JSON | Confuses routing with conversion | Inspect consumer body/properties |
| Ignoring `contentType` when body looks like JSON | Converter may return raw `byte[]` | Verify media type and converter version |
| Passing JSON `String` to Jackson `convertAndSend()` | JSON wrapped inside a JSON string | Send DTO or raw `Message` via `send()` |
| Using `SimpleMessageConverter` for JSON DTOs | No automatic DTO mapping | Configure Jackson converter consistently |
| Creating custom `ObjectMapper` without modules | `Instant`/enum/format failures | Share Boot-configured mapper and test |
| Changing `__TypeId__` casually | Consumer misses class or resolves wrong type | Use versioned contracts and allowlists |
| Enabling `trustedPackages("*")` | Widens deserialization attack surface | Minimal trusted package allowlist |
| Accepting `Object`/`Map` to dodge schema checks | Errors move to runtime casts/missing validation | Explicit DTO/versions and contract tests |
| Putting try/catch inside listener for pre-listener errors | Catch block never runs | Use container error handlers and DLQs |
| Infinitely requeueing every exception | Poison messages clog queues | Separate permanent vs transient; bound retries |
| Disabling retries for all errors | Transient DB errors prematurely hit DLQ | Retry with backoff per error class |
| Assuming reject guarantees DLQ delivery | DLX/binding may be broken | Test DLX routing and monitor DLQ |
| Enabling no-ack just to empty queues | Messages lost before business commits | ACK post-commit with idempotency |
| Watching queue depth alone | Messages may be unrouted or DLQ'd | Track confirms/returns, outbox, DLQ |
| Using `eventId` as a Prometheus label | Cardinality explosion | Log/trace `eventId`; label by error class |
| Replaying DLQ with new event IDs | Duplicate side effects | Keep IDs stable and dedup in storage |
| Forgetting older messages after schema rollout | Backlog/delay queues stay unreadable | Test compatibility against historical messages |

## 25. Production Checklist for JSON Contracts and Conversion Errors

### Before Releasing Producer

- [ ] Producer uses explicit DTOs and converters; no accidental double serialization.
- [ ] Body matches published format; `contentType` and encoding set consistently.
- [ ] Events carry stable `eventId`, `eventType`, and `schemaVersion` as needed.
- [ ] No reliance on producer Java FQCNs as universal consumer contracts.
- [ ] Contract tests run against compatible consumers or shared fixtures.
- [ ] Publisher confirms/returns and outbox protect events that cannot be lost.

### Before Releasing Consumer

- [ ] Listener uses the verified `containerFactory` and converter bean.
- [ ] `ObjectMapper` has proper Java Time, modules, enum, and naming configuration.
- [ ] DTO has valid constructors/records and validation rules.
- [ ] Type mapper precedence is explicit; allowlists never open arbitrary packages.
- [ ] Unit tests cover valid/invalid bodies/properties, type headers, JSON strings, and schema evolution.
- [ ] Integration tests verify conversion failures trigger **before the listener method**.
- [ ] Permanent errors reject/quarantine cleanly; transient errors retry with backoff.
- [ ] DLX/terminal DLQ tested with wrong content types and malformed JSON.
- [ ] Consumer commits before ACK; inbox/idempotency protects redeliveries and replays.

### Operations and Observability

- [ ] Dashboards track conversion error rates, handler failures, DLQ arrivals, and queue age.
- [ ] Safe structured logs record content type, byte length, type metadata, and error class.
- [ ] Never log sensitive payloads or use `eventId` as metric labels.
- [ ] Alerts fire when conversion errors spike after producer/consumer deployments.
- [ ] Clear ownership exists for DLQ triage, retention, and replay policy.
- [ ] Runbooks exist for producer rollbacks, converter canaries, and historical message handling.
- [ ] Tested lost-ACK-after-commit and unknown-publisher-confirm recovery without duplicates/losses.
- [ ] Acceptance criteria verify **business commits and reconciliation**, not just empty queues.

## 26. References and Summary

Official resources to verify against your **running Spring AMQP, Spring Boot, Jackson, and RabbitMQ versions**:

- [Spring AMQP Reference — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring AMQP Reference — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP Reference — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Jackson Databind Documentation](https://github.com/FasterXML/jackson-databind)

**`MessageConversionException` is not one single error.** It can stem from non-JSON bytes, a `contentType` rejected by the converter, charset/compression mismatches, double-serialized JSON strings, incompatible type headers/trusted packages, or drifted DTO/Jackson modules. Sometimes the failure shifts into argument binding or validation, so inspect **the root cause and layer** rather than just the outer exception name.

In **SPRING_AMQP**, an effective diagnostic flow is: **verify publish and routing -> safely inspect raw body/properties -> verify live converters -> check method signature, type mapper, and JSON schema -> reproduce in tests -> apply proper fatal/retry/DLQ policy -> replay idempotently and reconcile business outcomes**.

Malformed messages need isolation and repair, never infinite requeues. Valid messages can also redeliver after lost ACKs, so consumers must guard side effects with **stable `eventId`s, transactions, and idempotency**. The ultimate goal is not "zero stack traces," but **events accurately parsed, durably processed, and safely recoverable when part of the pipeline fails**.




