# Testing Data Converters and Message Compatibility in RabbitMQ

In an asynchronous messaging system, `order-service` might send an `orders.created` event to `billing-service` via RabbitMQ. Both applications run fine, and the exchange and queue exist, yet the consumer still fails if the producer renames `amountMinor` to `amount`, sends the wrong `contentType`, or changes a field from an integer to a string. A seemingly small DTO change can render **messages already sitting in queues and DLQs unreadable** after deploying a new version.

Therefore, RabbitMQ testing is not just verifying that `basicPublish` or `RabbitTemplate.convertAndSend` does not throw an exception. You must verify **the bytes sent, AMQP metadata, JSON ↔ Java conversion, data contracts, and multi-version message readability**. This lesson belongs to the **Testing** chapter of the RabbitMQ module, using Java, Spring Boot/Spring AMQP, and techniques applicable to producers/consumers in other languages.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish between testing **converters**, **schemas/contracts**, **version compatibility**, and **broker integration**.
- Accurately inspect the JSON body, `contentType`, `contentEncoding`, `messageId`, and application headers.
- Write JUnit 5 tests for `Jackson2JsonMessageConverter` and JSON messages **without** a Java `__TypeId__` header.
- Design golden fixtures and a **backward/forward compatibility** matrix for the `orders.created` event.
- Test invalid data: malformed JSON, missing required fields, wrong types, wrong versions, and invalid metadata.
- Use Testcontainers to verify the actual path through RabbitMQ without depending on a broker running on a developer's machine.
- Integrate contract tests into CI to avoid rollouts that break old consumers and to reduce the risk of lost or duplicate message processing.

## 2. Required Testing Layers

Spring AMQP's `MessageConverter` converts a Java object into `org.springframework.amqp.core.Message`, consisting of **body bytes** and **MessageProperties**. RabbitMQ routes those bytes by exchange, routing key, and binding; the broker **does not parse JSON to validate DTOs**.

```mermaid
flowchart LR
    P["Producer DTO"] --> PC["JSON MessageConverter"]
    PC --> W["AMQP message<br/>body + properties + headers"]
    W --> X["Exchange / routing key"]
    X --> Q["RabbitMQ queue"]
    Q --> CC["Consumer JSON converter"]
    CC --> V["DTO + contract validation"]
    V --> B["Business handler"]
    U["Unit converter tests"] -.-> PC
    S["Contract/schema tests"] -.-> W
    I["Broker integration tests"] -.-> Q
    C["Compatibility tests"] -.-> CC
```

| Testing layer | Needs to prove | Real RabbitMQ needed? | Failure example |
| --- | --- | :---: | --- |
| **Unit converter** | Object ↔ JSON bytes are accurate; metadata is set correctly | No | Amount accidentally serialized as a string |
| **Contract/schema** | Message complies with field, type, version, and value rules | No | Blank `orderId`, invalid `currency` format |
| **Compatibility** | Old and new producer/consumer versions can read each other as promised | No (integration may also be run) | Old consumer does not recognize a new required field |
| **Cross-language** | JSON/AMQP metadata readable from Java, Python, Node.js, etc. | Can test codec directly or via broker | Coupling to Java's `__TypeId__` |
| **Broker integration** | Exchange, binding, queue, publisher, and receiver work together properly | **Yes** | Wrong routing key, message never reaches queue |
| **Resilience/end-to-end** | Retry, DLQ, confirm, acknowledgement, safe redelivery | **Yes** | Corrupt message requeued infinitely |

No single test proves the entire table. A converter unit test can pass while the broker lacks a binding; a successful publish integration test can pass even if the new consumer can no longer read old messages.

## 3. Define the Message Contract Before Writing Tests

For example, `orders.created` has the following UTF-8 JSON format:

```json
{
  "eventId": "d6b2bb70-a908-4f6b-9f9f-7087e00b0111",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T07:00:00Z",
  "data": {
    "orderId": "ORD-1001",
    "amountMinor": 129900,
    "currency": "VND"
  }
}
```

The public contract must explicitly specify these elements:

| Element | Example convention | What to test |
| --- | --- | --- |
| Exchange/routing key | `orders.events` / `orders.created` | Binding exists leading to the target queue |
| Body | UTF-8 JSON object | Parseable; no Java serialization |
| `contentType` | `application/json` | Producer sets it correctly when publishing |
| `eventId` | Non-empty UUID/string | Kept **unchanged** when retrying the same event |
| `eventType` | `orders.created` | Consumer rejects other event names |
| `schemaVersion` | `1` | Do not silently accept unsupported versions |
| `occurredAt` | ISO 8601 UTC with timezone | Parseable, independent of machine timezone |
| `data.orderId` | Non-empty string | Order identifier never missing |
| `data.amountMinor` | Non-negative integer | Do not use floats for monetary amounts |
| `data.currency` | ISO 4217, e.g., `VND` | Matches agreed format and unit |
| `messageId` | Matches `eventId` or has clear mapping | Easy tracing and idempotency |
| Headers | Java `__TypeId__` not required for cross-language communication | Consumer can read raw JSON outside Spring |

For example, `129900` with `currency=VND` is 129,900 VND since VND has 0 decimal places by convention. With USD, `amountMinor=1299` is 12.99 USD. **Currency units must be a contract rule**, not ambiguously inferred from the `long` type or field name.

In practice, a contract should have a canonical JSON **golden fixture**, a versioned schema (such as JSON Schema), and a description of behavior when a message has unrecognized fields or a new version. Do not treat Java package/class names as a cross-service API.

## 4. Sample DTOs Used in the Tests

The following examples use Java 17+ with `record` and **Spring AMQP 3.x** (`Jackson2JsonMessageConverter` / Jackson 2) for a consistent test suite. With **Spring AMQP 4.x**, replace with `JacksonJsonMessageConverter` based on Jackson 3 and adjust Jackson imports accordingly; do not mix both API generations in one project.

**`OrderDataV1.java`**

```java
package com.example.contract;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderDataV1(
        String orderId,
        long amountMinor,
        String currency) {
}
```

**`OrderCreatedV1.java`**

```java
package com.example.contract;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderCreatedV1(
        String eventId,
        String eventType,
        int schemaVersion,
        String occurredAt,
        OrderDataV1 data) {
}
```

`@JsonIgnoreProperties(ignoreUnknown = true)` in the example is an **intentional compatibility decision**: consumer v1 can ignore optional JSON fields added later. Do not use this annotation to ignore missing required fields or ignore unsupported versions.

**`OrderEventValidator.java`**

```java
package com.example.contract;

import java.time.Instant;
import java.util.Currency;

public final class OrderEventValidator {
    private OrderEventValidator() {}

    public static void validate(OrderCreatedV1 event) {
        if (event == null
                || event.eventId() == null || event.eventId().isBlank()
                || !"orders.created".equals(event.eventType())
                || event.schemaVersion() != 1
                || event.occurredAt() == null
                || event.occurredAt().isBlank()
                || event.data() == null
                || event.data().orderId() == null
                || event.data().orderId().isBlank()
                || event.data().amountMinor() < 0
                || event.data().currency() == null) {
            throw new IllegalArgumentException("Invalid orders.created v1");
        }
        // Date-time and currency code must not be treated as valid just for being Strings.
        Instant.parse(event.occurredAt());
        Currency.getInstance(event.data().currency());
    }
}
```

This is an illustrative validator and does not check all business constraints (such as length, amount limits, or order existence). `Currency.getInstance` may accept some ISO codes not supported by the business system; if only `VND` and `USD` are allowed, check a separate allowlist.

**Attention:** When Jackson deserializes a missing integer into a Java primitive `int` or `long`, the value may become `0` depending on mapper configuration. Therefore, `long amountMinor` does not by itself prove the JSON field `amountMinor` was present. A **required fields** check must be performed on JSON Schema/JSON tree or use nullable DTOs/strict validation as appropriate.

## 5. Unit Tests: Java Data to JSON Bytes and Metadata

First, test the converter **without a broker**. In a project using Spring Boot 3.x, add `spring-boot-starter-amqp` and `spring-boot-starter-test`; tests use JUnit Jupiter and Jackson 2 managed by the BOM.

**`OrderConverterTest.java`**

```java
package com.example.contract;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

class OrderConverterTest {
    private final Jackson2JsonMessageConverter converter =
            new Jackson2JsonMessageConverter();
    private final ObjectMapper mapper = new ObjectMapper();

    private OrderCreatedV1 sample() {
        return new OrderCreatedV1(
                UUID.fromString(
                    "d6b2bb70-a908-4f6b-9f9f-7087e00b0111").toString(),
                "orders.created",
                1,
                "2026-11-28T07:00:00Z",
                new OrderDataV1("ORD-1001", 129900L, "VND"));
    }

    @Test
    void writesPortableJsonAndContentType() throws Exception {
        MessageProperties properties = new MessageProperties();
        properties.setMessageId(sample().eventId());

        Message outbound = converter.toMessage(sample(), properties);

        assertEquals(MessageProperties.CONTENT_TYPE_JSON,
                outbound.getMessageProperties().getContentType());
        assertEquals(sample().eventId(),
                outbound.getMessageProperties().getMessageId());

        String body = new String(
                outbound.getBody(), StandardCharsets.UTF_8);
        JsonNode json = mapper.readTree(body);

        assertEquals("orders.created",
                json.path("eventType").asText());
        assertEquals(1,
                json.path("schemaVersion").asInt());
        assertEquals("ORD-1001",
                json.path("data").path("orderId").asText());
        assertTrue(json.path("data").path("amountMinor").isIntegralNumber());
        assertEquals(129900L,
                json.path("data").path("amountMinor").asLong());
        assertEquals("VND",
                json.path("data").path("currency").asText());
    }

    @Test
    void roundTripWithinSameSpringConverter() {
        Message outbound =
                converter.toMessage(sample(), new MessageProperties());
        Object decoded = converter.fromMessage(outbound);

        assertInstanceOf(OrderCreatedV1.class, decoded);
        assertEquals(sample(), decoded);
    }
}
```

Intentional assertions:

1. Compare the **JSON tree** rather than raw strings, because key order and whitespace formatting are not semantic parts of a JSON object.
2. Verify `amountMinor` is actually a JSON integer; `"129900"` is not the same as `129900`.
3. Confirm `contentType` is set by the converter; `messageId` is decided by the producer/test, not necessarily generated by the converter.
4. Round-trip is a useful test but **not enough**: both sides using the same buggy converter can still pass. Independent fixtures from the contract are needed.

If the system uses a custom `ObjectMapper`, you must use **the exact production mapper** in tests. Creating a separate default mapper in tests can miss naming strategies, custom serializers, datetime modules, or actual deserialization options.

## 6. Testing Raw JSON from Non-Spring Producers

A Python/Node.js service typically sends JSON with `contentType=application/json`, but **does not send the Java `__TypeId__` header**. A consumer with `@RabbitListener(OrderCreatedV1 event)` can infer the type from the listener signature, provided the converter is configured appropriately.

To test the equivalent mechanism at the converter layer, set the **inferred argument type** on the test message's `MessageProperties`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

class ExternalProducerContractTest {
    private final Jackson2JsonMessageConverter converter =
            new Jackson2JsonMessageConverter();

    @Test
    void consumesPortableJsonWithoutJavaTypeHeader() {
        String rawJson = """
            {
              "eventId": "evt-101",
              "eventType": "orders.created",
              "schemaVersion": 1,
              "occurredAt": "2026-11-28T07:00:00Z",
              "data": {
                "orderId": "ORD-1001",
                "amountMinor": 129900,
                "currency": "VND"
              }
            }
            """;

        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setInferredArgumentType(OrderCreatedV1.class);
        // Intentionally do NOT add __TypeId__.

        Message message = new Message(
                rawJson.getBytes(StandardCharsets.UTF_8), properties);
        OrderCreatedV1 event =
                (OrderCreatedV1) converter.fromMessage(message);

        assertEquals("ORD-1001", event.data().orderId());
        assertEquals(1, event.schemaVersion());
        OrderEventValidator.validate(event);
    }
}
```

`setInferredArgumentType(...)` simulates the type metadata a concrete listener method provides to the converter, **not a property that non-Spring producers need to send**. In class-level listeners with multiple `@RabbitHandler` methods or abstract/interface types, inference behaves differently; you may need stable type mappings/aliases and dedicated contract tests.

Do not let the converter arbitrarily instantiate classes just because a message carries a `__TypeId__` header containing a class name supplied by an untrusted publisher. When actually using type headers, restrict trusted packages or alias mappings, and verify authorization at the vhost/producer level. Valid JSON can still carry malicious data if the business handler blindly trusts the payload.

## 7. Golden Fixtures and Version Compatibility Testing

Store JSON samples **independently of converter code** (for example in `src/test/resources/contracts/orders-created/` in a real project). Fixtures should use **fixed** IDs, timestamps, and values so tests are reproducible; do not randomly generate expected content on every run.

Suppose there are three samples:

| Fixture | Meaning | Used to test |
| --- | --- | --- |
| `orders-created-v1.json` | Original contract with required fields | New consumer reads old message |
| `orders-created-v1-optional.json` | Same v1 contract, adding **optional** `data.couponCode` | Old consumer still reads new message |
| `orders-created-v2-breaking.json` | A **new** schema, e.g., changing `amountMinor` structure | Ensures it is not silently misread as v1 |

Example v1 JSON with a new optional field that **does not break the contract**:

```json
{
  "eventId": "evt-102",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T07:00:00Z",
  "data": {
    "orderId": "ORD-1002",
    "amountMinor": 250000,
    "currency": "VND",
    "couponCode": "WELCOME10"
  }
}
```

So the new consumer version can read both old v1 and v1 with the optional field, create an extended DTO:

**`OrderDataExtended.java`**

```java
package com.example.contract;

public record OrderDataExtended(
        String orderId,
        long amountMinor,
        String currency,
        String couponCode) {
}
```

**`OrderCreatedExtended.java`**

```java
package com.example.contract;

public record OrderCreatedExtended(
        String eventId,
        String eventType,
        int schemaVersion,
        String occurredAt,
        OrderDataExtended data) {
}
```

Here `schemaVersion=1` can still be kept if the team commits that **adding optional fields** is a compatible change within a schema line; when a breaking change occurs, a new version must be published and separate version handlers tested. Numbering v1/v1.1/v2 is a contract decision, not automatically inferred from Java class names.

### Backward and Forward Compatibility

| Test direction | Definition | Expectation with optional `couponCode` |
| --- | --- | --- |
| **Backward**: **new** consumer + **old** message | New consumer can read data sent by previous producer version | `couponCode == null`, old fields remain accurate |
| **Forward**: **old** consumer + **new** message | Unupgraded consumer can still read data sent by new producer | Consumer intentionally ignores `couponCode` |

**Caution:** Forward compatibility does not come for free just from JSON. If the old consumer configures Jackson `FAIL_ON_UNKNOWN_PROPERTIES=true` and lacks an ignore-unknown annotation, adding `couponCode` can still break the old consumer. Therefore both directions must be tested with **the mapper configuration of the exact version actually running**, not tested with the new mapper and extrapolated to the old service.

### 7.1. Automated Unit Tests for Both Compatibility Directions

Place the two JSONs above at:

```text
src/test/resources/contracts/orders-created-v1.json
src/test/resources/contracts/orders-created-v1-optional.json
```

In `orders-created-v1.json`, use the sample message from section 3; in `orders-created-v1-optional.json`, use the message with `couponCode` from section 7.

```java
package com.example.contract;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import com.fasterxml.jackson.databind.ObjectMapper;

class OrderCompatibilityTest {
    private final ObjectMapper mapper = new ObjectMapper();

    private String fixture(String name) throws Exception {
        try (var stream = getClass().getResourceAsStream(
                "/contracts/" + name)) {
            assertNotNull(stream, "Missing contract fixture: " + name);
            return new String(
                    stream.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    @Test
    void newConsumerCanReadOldProducerMessage() throws Exception {
        String oldJson = fixture("orders-created-v1.json");

        OrderCreatedExtended decoded =
                mapper.readValue(oldJson, OrderCreatedExtended.class);

        assertEquals("ORD-1001", decoded.data().orderId());
        assertEquals(129900L, decoded.data().amountMinor());
        assertNull(decoded.data().couponCode());
    }

    @Test
    void oldConsumerCanReadCompatibleNewMessage() throws Exception {
        String newJson = fixture("orders-created-v1-optional.json");

        OrderCreatedV1 decoded =
                mapper.readValue(newJson, OrderCreatedV1.class);

        assertEquals("ORD-1002", decoded.data().orderId());
        assertEquals(250000L, decoded.data().amountMinor());
        OrderEventValidator.validate(decoded);
    }
}
```

When a producer emits **schemaVersion=2** with a breaking change, do not merely check that Jackson can still parse it and conclude compatibility. The v1 consumer in the example calls `OrderEventValidator.validate(...)`, which will **reject versions other than 1**. Consumers capable of reading multiple versions need to select the appropriate decoder and handler per the contract, rather than silently mapping v2 fields into v1 semantics.

### 7.2. Release Test Matrix

| Producer | Consumer | Data type | Expectation |
| --- | --- | --- | --- |
| v1 | v1 | v1 contract | Reads and processes correctly |
| v1 | Extended | v1 contract without `couponCode` | Readable; `couponCode=null` |
| Extended | v1 | Adds optional `couponCode` | Readable if old consumer allows unknown fields |
| v2 breaking | v1 | Renames `amountMinor` → `amount` | **Must not** silently misprocess |
| v2 breaking | v2 | Valid new schema version | Reads and validates per v2 |
| Python producer | Java consumer | UTF-8 JSON, no `__TypeId__` | Readable via contract/explicit target type |
| Java producer | Non-Spring consumer | JSON + standard metadata | Readable without knowing Java FQCN |

Tests must run **before** the new producer emits events that old consumers cannot read. In multi-replica systems, account for the **rolling deployment** window when old and new producers/consumers run concurrently and old messages still sit in queues or DLQs.

## 8. Verifying Contracts with JSON Schema

Jackson may coerce types or assign default values under some configurations, so successful deserialization alone is **not** a complete schema check. You can use JSON Schema (e.g., draft 2020-12) as a machine-readable specification and run an independent validator before or alongside unit tests.

Example partial schema for `orders.created` v1:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": [
    "eventId", "eventType", "schemaVersion", "occurredAt", "data"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "minLength": 1
    },
    "eventType": {
      "const": "orders.created"
    },
    "schemaVersion": {
      "const": 1
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    },
    "data": {
      "type": "object",
      "required": ["orderId", "amountMinor", "currency"],
      "properties": {
        "orderId": {
          "type": "string",
          "minLength": 1
        },
        "amountMinor": {
          "type": "integer",
          "minimum": 0
        },
        "currency": {
          "type": "string",
          "pattern": "^[A-Z]{3}$"
        },
        "couponCode": {
          "type": ["string", "null"]
        }
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": true
}
```

Both `additionalProperties: true` entries represent a decision to **allow compatible extensions**. If a contract adopts a strict unknown-field policy, it can set `false`, but the impact on forward compatibility when adding fields must be evaluated. `format: date-time` requires the validator to support/enable format checking per configuration; not all JSON Schema implementations assert formats by default.

Automating schema tests requires a JSON Schema validator library compatible with the chosen draft. **RabbitMQ and `Jackson2JsonMessageConverter` do not automatically enforce this JSON Schema**. In practice, you should:

1. Read JSON fixtures and validate against the corresponding version.
2. Take JSON **actually serialized by the current producer** and validate against the public schema.
3. Check for missing required properties even if primitive DTO fields receive default values.
4. Ensure no out-of-contract sensitive fields are emitted, such as `internalPassword`.
5. Run contract tests against JSON sets of supported older producers/consumers as well.

For example, a message with `"amountMinor": "129900"` may be coerced by default Jackson from string to number depending on configuration, whereas JSON Schema `type: integer` will **reject it**. This is crucial to ensure non-Java consumers do not have to guess data semantics.

## 9. Negative Tests: The Converter Must Fail in the Right Place

Do not test only happy inputs. A reliable test suite needs intentionally malformed inputs and must define what the application should do in each case.

| Test data | Error to detect | Expectation |
| --- | --- | --- |
| `{"eventId":` | Malformed JSON | Conversion fails, business listener not invoked |
| Valid JSON but `contentType=text/plain` | Wrong metadata, converter may return raw bytes | Do not silently treat as a valid DTO |
| Missing `data.orderId` | Required-field violation | Reject/contract error |
| `"amountMinor":"129900"` | Wrong JSON type | Schema validator fails even if Jackson might coerce |
| `"amountMinor":-1` | Invalid business value | Validation fails |
| `schemaVersion=99` | Unsupported version | Do not process as v1 |
| `eventType=orders.cancelled` | Wrong event type | Reject or route to another handler |
| `data.currency=null` | Required field is `null` | Reject/validation error |
| UTF-8 containing Vietnamese text | Potential charset/Unicode bug | Round-trip preserves characters |
| `__TypeId__` header pointing to unknown Java class | Type spoofing | Do not instantiate disallowed classes |
| Very large message | Payload/memory limit | Controlled rejection/limit |

### JUnit: Malformed JSON Must Raise an Error

```java
package com.example.contract;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConversionException;

class InvalidMessageTest {
    private final Jackson2JsonMessageConverter converter =
            new Jackson2JsonMessageConverter();

    private Message incoming(String json, String contentType) {
        MessageProperties props = new MessageProperties();
        props.setContentType(contentType);
        props.setContentEncoding("UTF-8");
        props.setInferredArgumentType(OrderCreatedV1.class);
        return new Message(
                json.getBytes(StandardCharsets.UTF_8), props);
    }

    @Test
    void malformedJsonIsNotDeliveredAsDto() {
        Message message = incoming(
                "{\"eventId\": ", MessageProperties.CONTENT_TYPE_JSON);

        assertThrows(MessageConversionException.class,
                () -> converter.fromMessage(message));
    }

    @Test
    void unsupportedContentTypeDoesNotSilentlyYieldExpectedDto() {
        String validBody = """
            {
              "eventId":"evt-1", "eventType":"orders.created",
              "schemaVersion":1,
              "occurredAt":"2026-11-28T07:00:00Z",
              "data":{"orderId":"ORD-1","amountMinor":1200,
                      "currency":"VND"}
            }
            """;
        Object decoded = converter.fromMessage(
                incoming(validBody, "text/plain"));

        assertFalse(decoded instanceof OrderCreatedV1,
                "Unexpected DTO with unsupported content type");
    }
}
```

This test illustrates typical behavior of `Jackson2JsonMessageConverter` in Spring AMQP 3.x when the content type is **not** recognized as JSON: returning the raw payload instead of parsing as a DTO. Depending on configuration and version, an application may apply a different converter or the `assumeSupportedContentType` option. Therefore, tests must run against **the actual converter in use** with expectations clearly defined by the contract.

**Distinguish two error types:** unparseable JSON typically throws `MessageConversionException`; when a JSON body is read into an object/payload but the `@RabbitListener` argument cannot be mapped, it may fail during **Spring Messaging method argument conversion**. Both can occur **before the listener method is invoked**.

### Validation Tests for Business-Invalid Data

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderContractValidationTest {
    @Test
    void unknownVersionIsRejectedEvenWhenDtoCanBeCreated() {
        OrderCreatedV1 event = new OrderCreatedV1(
                "evt-200", "orders.created", 99,
                "2026-11-28T07:00:00Z",
                new OrderDataV1("ORD-200", 1000, "VND"));

        assertThrows(IllegalArgumentException.class,
                () -> OrderEventValidator.validate(event));
    }

    @Test
    void negativeAmountIsRejected() {
        OrderCreatedV1 event = new OrderCreatedV1(
                "evt-201", "orders.created", 1,
                "2026-11-28T07:00:00Z",
                new OrderDataV1("ORD-201", -1, "VND"));

        assertThrows(IllegalArgumentException.class,
                () -> OrderEventValidator.validate(event));
    }
}
```

This test does not replace JSON Schema required-field checks. In particular, **a value of 0 may be valid**, whereas JSON missing `amountMinor` can also map to 0 when using `long`; you must check field **presence** at the JSON layer or switch DTO/mapper fields to nullable types and enable strict validation.

## 10. Integration Tests with Real RabbitMQ Using Testcontainers

Unit tests cannot detect a wrong exchange type, a missing binding, or a message not reaching a queue. An integration test using an **isolated RabbitMQ container** verifies routing and metadata over **real AMQP**, independent of whether localhost has a broker running.

Environment prerequisites:

- JUnit 5, `spring-amqp`, matching version of Jackson converter.
- Testcontainers with the RabbitMQ and JUnit Jupiter modules, compatible Docker/Podman runtime.
- A RabbitMQ Docker image pinned/controlled by version in CI (e.g., 4.x line).
- A dedicated queue per test to avoid leftover data from other runs.

The following example uses **Spring AMQP 3.x**, `org.testcontainers.containers.RabbitMQContainer`, and `CachingConnectionFactory`. It does not require booting a full Spring Boot application context:

```java
package com.example.contract;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class OrderRabbitIntegrationTest {
    @Container
    static final RabbitMQContainer broker = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4-management"));

    @Test
    void routesJsonWithExpectedMetadata() throws Exception {
        CachingConnectionFactory factory =
                new CachingConnectionFactory(broker.getHost());
        factory.setPort(broker.getAmqpPort());
        factory.setUsername(broker.getAdminUsername());
        factory.setPassword(broker.getAdminPassword());

        try {
            String exchangeName = "it.orders.events";
            String queueName = "it.orders." + UUID.randomUUID();
            String routingKey = "orders.created";

            TopicExchange exchange =
                    new TopicExchange(exchangeName, true, false);
            Queue queue = new Queue(queueName, false, false, true);
            Binding binding = BindingBuilder.bind(queue)
                    .to(exchange).with(routingKey);

            RabbitAdmin admin = new RabbitAdmin(factory);
            admin.declareExchange(exchange);
            admin.declareQueue(queue);
            admin.declareBinding(binding);

            RabbitTemplate template = new RabbitTemplate(factory);
            template.setMessageConverter(
                    new Jackson2JsonMessageConverter());

            OrderCreatedV1 event = new OrderCreatedV1(
                    "evt-integration-1", "orders.created", 1,
                    "2026-11-28T07:00:00Z",
                    new OrderDataV1("ORD-300", 4000, "VND"));

            template.convertAndSend(
                    exchangeName, routingKey, event, message -> {
                        message.getMessageProperties()
                                .setMessageId(event.eventId());
                        return message;
                    });

            Message received = template.receive(queueName, 5_000L);
            assertNotNull(received, "Expected a routed message");
            assertEquals("application/json",
                    received.getMessageProperties().getContentType());
            assertEquals(event.eventId(),
                    received.getMessageProperties().getMessageId());

            String rawJson = new String(
                    received.getBody(), StandardCharsets.UTF_8);
            assertEquals("ORD-300",
                    new ObjectMapper().readTree(rawJson)
                            .path("data").path("orderId").asText());
        } finally {
            factory.destroy();
        }
    }
}
```

**Limitation of the example:** `receive(...)` fetches the message directly via `basic.get` rather than running `@RabbitListener`. It tests **publish → exchange → binding → queue → receive** and metadata; it **does not prove** the listener container is configured properly, that conversion errors happen prior to invocation, or that manual ACKs work properly. Additional listener tests against a real container are required if those properties are needed.

With Testcontainers, do not use `Thread.sleep(3000)` to guess when a message has arrived. `RabbitTemplate.receive(queueName, timeout)` or a deadline-bounded wait gives tests a clear stopping condition. If testing an asynchronous `@RabbitListener`, use `CountDownLatch` or Awaitility with a **bounded timeout**, not fixed sleeps.

In CI, **pin the image by specific version/digest** instead of using a moving tag like `rabbitmq:4-management` shown in the illustration, so results are reproducible and broker upgrades are controlled.

## 11. Testing Faulty Messages, DLQ, and Delivery Semantics

For a `@RabbitListener(OrderCreatedV1 event)`, a malformed JSON message can cause a converter error **before the method runs**. Spring AMQP's default `ConditionalRejectingErrorHandler` usually treats `MessageConversionException` as a fatal error and rejects with `requeue=false`. If the queue has a valid DLX, the broker can move the message to the DLQ.

Create dedicated integration test scenarios:

| Case | Data/condition | Required assertion |
| --- | --- | --- |
| Valid message | Correct JSON/metadata | Listener runs; business outcome correct; ACK at proper time |
| Malformed JSON | Unparseable body, `application/json` | Business method **not** invoked; message enters DLQ if configured |
| Wrong version | `schemaVersion=99` | Consumer does not write business state; isolated per policy |
| Transient DB error | Handler throws temporary exception | Bounded retries; no lost/duplicated result |
| Consumer crash before ACK | Received but not yet ACKed | Broker may redeliver; idempotency prevents duplicate write |
| Lost publisher confirm | Broker may have received message | Producer retry may create duplicate; `eventId` unchanged |
| Unroutable message | Exchange exists, no matching binding | `mandatory=true` causes return; do not check only publisher confirm |
| DLQ missing binding | Reject without requeue | Test catches broken dead-letter path instead of assuming saved |

Important notes:

- **DLQ is not created automatically by `MessageConverter`.** You must declare/configure policies for the dead-letter exchange, queue, and proper binding.
- **Reject without requeue** does not guarantee the message reached the DLQ if the topology/broker does not support the required route.
- **Publisher confirm** does not prove the consumer processed successfully or that the message reached the right business queue.
- **Consumer ACK** after processing does not provide exactly-once semantics if the broker could redeliver on connection loss.
- Idempotency tests must put **the same `eventId`** in two deliveries and verify only one business record is created.

If using quorum queues, you can also test broker delivery limits, but do not confuse `x-delivery-count` with the retry count of an internal Spring interceptor. For testing malicious/bad messages, use a dedicated test vhost/queue; do not send malformed payloads into production systems.

## 12. Two-Sided Testing Across Multiple Languages or Teams

For a Python service to communicate with a Java consumer:

1. The producer **does not** need to know the class name `com.example.contract.OrderCreatedV1`.
2. Both sides share knowledge of the JSON Schema, `eventType`, `schemaVersion`, encoding, and metadata conventions.
3. The Java consumer has concrete DTOs or stable mapper aliases, without trusting arbitrary type headers.
4. Each side tests **golden JSON published by the other side**, in addition to its own encode/decode tests.

One way to organize a contract suite is to store:

```text
contracts/
  orders.created/
    v1/
      schema.json
      valid/
        order-created-basic.json
        order-created-with-coupon.json
      invalid/
        missing-order-id.json
        amount-as-string.json
        unsupported-version.json
    v2/
      schema.json
      valid/
        order-created-v2-basic.json
```

This is **an illustration of contract layout**, not a requirement to create every file upfront. In multi-service projects, the contract package can live in a shared repository, a versioned artifact, or a schema registry; avoid letting each service modify its own private JSON Schema copy without cross-checks.

### Comparing Byte-Level vs. Semantic-Level

| Purpose | Comparison approach | Reason |
| --- | --- | --- |
| Verify characters and charset | Decode raw bytes as UTF-8; assert Unicode content | Detect mojibake, wrong encoding |
| Verify JSON object | Parse into JSON tree, compare fields and types | Key order/whitespace does not matter |
| Verify `BigDecimal`/amounts | Assert JSON number/scale and unit convention | Avoid drift from floats or conversion to strings |
| Verify `occurredAt` | Parse ISO 8601 and compare `Instant` | Avoid JVM timezone dependency |
| Verify body signature/hashing | Compare **canonicalized** bytes or exact bytes per agreement | When signatures depend on bytes, key order/whitespace matters |
| Verify application headers | Compare key, type, value | Headers exchanges may match differently if types are wrong |

If the protocol uses digital signatures or hashing over the body, the consumer must not re-normalize JSON on its own: two valid JSON serializations may differ in bytes. You must agree on a canonicalization process or use the exact signed bytes.

### Changes That Easily Break Integration

- Renaming `orderId` to `order_id` after enabling a new naming strategy.
- Replacing `long` with `double`/`float` and rounding monetary amounts.
- Changing from UTC `2026-11-28T07:00:00Z` to local time without timezone.
- Changing from `contentType=application/json` to `text/plain`.
- Dropping headers that another consumer relies on for routing via a headers exchange.
- Adding a new Java `__TypeId__` assuming old consumers need no update.
- Using `null` instead of an omitted field when the contract distinguishes the two states.
- Deploying a new producer before old consumers support the new schema, while queues/DLQs still contain messages from the previous version.

## 13. Integrating Contract Testing into CI/CD

A message verification pipeline can be divided by speed and environment dependency:

| Order | CI step | Pass criteria |
| --- | --- | --- |
| 1 | JSON converter unit tests | Body, metadata, byte encoding accurate |
| 2 | JSON Schema validation | Valid fixtures pass; invalid rejected |
| 3 | Compatibility matrix | Old producer/new consumer and new producer/old consumer meet commitments |
| 4 | Cross-language fixture tests | Java/Python/Node.js read the same canonical JSON |
| 5 | Testcontainers integration | Broker routes to queue, `contentType`/properties correct |
| 6 | Negative integration | Malformed message does not invoke business handler; DLQ has message |
| 7 | Reliability/rollout tests | Retry/redelivery does not duplicate business effects, handles old messages post-upgrade |

Do not wait until integration tests run in staging after merge: **compatibility unit/contract tests should block contract-breaking changes right at the pull request**. Tests that start a real broker should run in CI with container support and a managed RabbitMQ version.

### Testing Rolling Upgrades

For systems requiring continuous availability:

1. Keep the old consumer version running and push fixtures from the new producer into the queue.
2. Run the new consumer version against old producer fixtures, including backlog/DLQ messages.
3. Test when some replicas are upgraded while others are not.
4. Test rollback: the new producer already sent messages; can a consumer rolled back to the old version handle them properly?
5. Maintain a replay policy for failed messages and a compatibility matrix during the version support window.

If a new producer adds a **required** field that old consumers do not understand, deploying **consumers able to read both formats first** before emitting new messages is one risk-reduction strategy. For major breaking changes, consider a separate routing key/event type or queue for `v2` rather than silently altering the body of `v1`.

## 14. Hands-On Lab: Building a Trustworthy Test Suite

**Setup:** Java 17+, JUnit 5, Spring AMQP 3.x or 4.x per project BOM, matching Jackson converter, and RabbitMQ Testcontainers if running integration tests. Java examples in this lesson use **Spring AMQP 3.x/Jackson 2**. Do not use production brokers, queues, or DLQs to send invalid inputs.

### Practice A — Fully Offline Converter Tests

1. Create `OrderDataV1`, `OrderCreatedV1` records and validator as in section 4.
2. Create `OrderConverterTest`, checking `contentType`, `messageId`, JSON tree, and round-trip.
3. Change `amountMinor` from `long` to `String` in an experimental DTO; observe whether the JSON number test catches the change.
4. Test a Unicode string like `"Đơn hàng số 01"` in a field added to the experimental contract; verify UTF-8 round-trip.
5. Send raw JSON without `__TypeId__` as in section 6; confirm the converter still deserializes when the target type is known.

### Practice B — Compatibility Matrix

1. Create two fixtures: v1 and v1 with optional `couponCode`.
2. Run both directions of `OrderCompatibilityTest`; record results.
3. Temporarily remove `@JsonIgnoreProperties(ignoreUnknown=true)` on DTO v1 and enable strict unknown-field handling. Observe why old consumers can fail when encountering new fields.
4. Create a **breaking** v2 (rename `amountMinor` to `amount`). Confirm the validator/schema rejects trying to read v2 as v1.
5. Design a rollout plan that does not cause old consumers to misread v2 messages.

### Practice C — Negative Cases

1. Run `InvalidMessageTest` with syntactically invalid JSON.
2. Test `contentType=text/plain` and inspect the difference between converter errors and method argument errors.
3. Test missing `data.orderId`, `amountMinor` as string, `schemaVersion=99`, and malformed `occurredAt`.
4. Check required-field **presence** using schema/tree; do not rely solely on Java primitives receiving default values.
5. Inject an invalid `__TypeId__` header on a test vhost and verify the consumer does not blindly trust publisher class names.

### Practice D — RabbitMQ Integration and Error Handling

1. Run `OrderRabbitIntegrationTest` with Testcontainers; verify the raw message from the queue matches schema/metadata.
2. Write a `@RabbitListener` with the converter, using a `CountDownLatch` to verify invocation.
3. Declare DLX/DLQ on the test queue. Send malformed JSON, confirm the business method is **not** called and the message reaches the DLQ.
4. Send the same `eventId` twice and verify a unique constraint/idempotency guard prevents creating two records.
5. Stop the consumer or broker before ACK, then restart and check redelivery behavior.
6. If the application uses quorum queues and retries, test broker delivery limits **separately** from Spring's retry interceptor.

**Completion criteria:** A contract-breaking change must fail at least one test with a clear message; passing tests must prove exact bytes/metadata/semantics, and integration tests must use an isolated test vhost or queue.

## 15. Pre-Release Testing Checklist

| Check question | Passes when |
| --- | --- |
| Does the producer really send JSON bytes matching the contract? | JSON tree/Schema tests pass |
| Are `contentType` and UTF-8 consistent? | Assertions on `MessageProperties` and raw bytes pass |
| Do Jackson DTOs depend on Java type headers? | Non-Spring fixtures without `__TypeId__` are still read by supported consumers |
| Are old v1 messages still readable after upgrading the consumer? | Backward compatibility tests pass |
| Do compatible new messages break old consumers? | Forward compatibility tests pass as committed |
| Are breaking versions accidentally processed as old versions? | Validator/handler rejects or picks the proper decoder |
| Are missing required fields detected? | Schema validation fails appropriately |
| Does invalid JSON cause infinite requeue? | Pre-listener failure handled and DLQ verified |
| Are exchange/queue/binding correct? | Testcontainers routes to target queue |
| Is publisher confirm mistaken for consumer ACK? | Tests separate publish/routing/consume into distinct assertions |
| Does redelivery cause duplicate business effects? | Idempotency test passes |
| Do tests run stably in CI? | Fixed fixtures, bounded timeouts, managed broker/container versions |

## 16. Self-Check Questions

1. Why does a passing `toMessage` → `fromMessage` round-trip not prove compatibility between Java and Python?
2. State the difference between converter unit tests and integration tests with a real RabbitMQ broker.
3. In which parts of a message/publish do `contentType`, `messageId`, `__TypeId__`, exchange, and routing key reside?
4. Why is comparing a JSON tree more reliable than comparing raw JSON strings in most contract tests?
5. Does `"amountMinor":129900` have the same JSON data type as `"amountMinor":"129900"`?
6. Is adding an optional `couponCode` always compatible with all old consumers? What determines this?
7. How do backward compatibility and forward compatibility differ in terms of producer/consumer versions?
8. Why can using `long amountMinor` hide a missing `amountMinor` JSON field?
9. Does a non-Spring producer need to send `__TypeId__=com.example.OrderCreatedV1`?
10. When JSON has invalid syntax, why can't a `try/catch` inside `@RabbitListener` catch the error?
11. Does rejecting without requeue guarantee the message exists in the DLQ?
12. After a consumer ACK is lost due to a dropped connection, what prevents duplicate business writes?
13. If Testcontainers tests pass but production consumers fail to read old messages, what kind of test should you add?
14. When deploying a breaking v2 schema, why must you check existing queues, DLQs, and rollback?

## References

- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): converters, `contentType`, Jackson/type mapping, and charset handling.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): inferred argument types and two-stage conversion for `@RabbitListener`.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): pre-listener conversion errors, fatal exceptions, and reject/requeue.
- [Spring Boot — Testing With Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): organizing integration tests with containers.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): `RabbitMQContainer` for testing on an isolated broker.
- [JSON Schema — Draft 2020-12](https://json-schema.org/draft/2020-12): schema/validation and data contract versioning.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): routing, publisher confirms, and returned messages.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery semantics and limits of acknowledgements.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): isolating rejected messages, DLX policies, and routing to DLQ.

**Takeaway:** Testing converter code must prove **exact bytes and metadata**, while compatibility testing must prove **producer and consumer versions understand the same data contract**. Use independent fixtures and schemas, unit-test both valid and malformed inputs, integration-test with real RabbitMQ, verify DLQ/idempotency, and run the compatibility matrix in CI **before deploying changes**.
