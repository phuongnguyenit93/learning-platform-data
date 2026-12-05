# Testing Event Payload Serialization in Spring Modulith

## 1. Serialization Is a Contract Boundary, Not Just Converting Objects to JSON

In a Spring Modulith application, the `ordering` module may publish an `OrderPlaced` event when an order is confirmed. The `messaging` module forwards that event to Kafka or RabbitMQ for another consumer to process. Inside the same Spring application context, `ApplicationEventPublisher.publishEvent(...)` can pass **Java objects** directly to listeners; however, when an event crosses a broker, the system must convert objects into **bytes** and decode bytes on the receiving side.

An `@ApplicationModuleTest` observing `OrderPlaced` **does not by itself prove** that JSON sent to a broker contains the right field names, values, date-time formats, and schema version. A producer unit test can verify `KafkaTemplate.send(...)` was called with the right DTO while still missing serializer bugs. Likewise, a consumer may be instantiated as a Spring bean yet never receive an object because messages failed **during deserialization before the listener**.

Therefore, **testing event payload serialization** requires verifying three layers:

1. **Domain → transport:** business events are mapped to the right message contract.
2. **Transport → bytes → transport:** the *wire format* is valid, deserializable, and compatible with supported consumers.
3. **Broker → consumer:** serializers/deserializers in the real application work alongside topics, headers, trusted types, and malformed-message handling.

This lesson belongs to the **Messaging testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course. The overall goal is practicing boundary verification with `ApplicationModules.verify()` and dependency rules, applying `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent invalid dependencies and regressions.

After this lesson, you will be able to:

- Distinguish internal Spring application events from payloads serialized across a broker.
- Design message DTOs reasonably decoupled from JPA entities and implementation details.
- Test JSON contracts for `UUID`, `BigDecimal`, `Instant`, enums, required fields, and versions.
- Use **fixed golden fixtures** rather than relying solely on round-trips.
- Configure JSON serializers/deserializers for Spring Kafka according to contracts.
- Write unit/contract tests and broker integration tests for both producers and consumers.
- Define malformed-message handling, schema evolution, sensitive-data safeguards, and required quality gates.

## 2. Where Serialization Fits in an Event's Path

Example application with three application modules:

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderPlaced.java
│   └── OrderApplicationService.java
├── messaging
│   ├── OrderPlacedMessage.java
│   └── internal
│       └── OrderPlacedKafkaPublisher.java
└── payment
    └── internal
        ├── PaymentMessageListener.java
        └── PaymentService.java
```

Under default module structure, `ordering`, `messaging`, and `payment` are modules. `OrderPlaced` and `OrderPlacedMessage` in root packages are conventionally exposed APIs. Adapters and listeners belong to their owning modules' `internal` packages.

```mermaid
sequenceDiagram
    participant Order as ordering
    participant Event as Spring application events
    participant Adapter as messaging publisher
    participant Serializer as Kafka JSON serializer
    participant Broker as Kafka topic
    participant Deserializer as Kafka JSON deserializer
    participant Payment as payment listener
    Order->>Event: publishEvent(OrderPlaced object)
    Event->>Adapter: Internal Java event
    Adapter->>Serializer: OrderPlacedMessage
    Serializer->>Broker: JSON bytes + key/headers
    Broker->>Deserializer: Kafka record bytes
    Deserializer->>Payment: OrderPlacedMessage
    Payment->>Payment: Process use case
```

Here there are **two distinct boundaries**:

- **Application module boundary:** which classes may reference which types; `ApplicationModules.verify()` inspects this via bytecode/packages.
- **Wire contract boundary:** records on the broker must be readable by consumers on supported versions. This is the primary focus of serialization tests.

A test directly receiving an `OrderPlaced` object over the Spring event bus **does not traverse** Kafka's `JsonSerializer` or `JsonDeserializer`. Do not equate both paths merely because both carry an “order placed event”.

## 3. Separating Domain Events and Transport Messages for Out-of-Module Consumers

Domain event published by the `ordering` module:

```java
// src/main/java/com/example/shop/ordering/OrderPlaced.java
package com.example.shop.ordering;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        BigDecimal amount,
        String currency,
        Instant occurredAt
) {
}
```

Transport DTO belonging to the `messaging` module:

```java
// src/main/java/com/example/shop/messaging/OrderPlacedMessage.java
package com.example.shop.messaging;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlacedMessage(
        int schemaVersion,
        UUID eventId,
        UUID orderId,
        String currency,
        BigDecimal amount,
        Instant occurredAt
) {
    public OrderPlacedMessage {
        if (schemaVersion != 1) {
            throw new IllegalArgumentException(
                    "Unsupported schema version: " + schemaVersion
            );
        }
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(amount, "amount");

        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("currency is required");
        }
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
    }
}
```

This is an **illustrative V1 contract**. The constructor validates data to prevent invalid objects from being constructed; it does not replace all consumer-side validation/security. Real systems must add currency-code rules, amount limits, event ownership, and version handling per support policy.

**Why separate the two types?**

- The `ordering` module does not have to depend on serializers or Kafka topic names.
- The wire contract can stay stable while domain/JPA models evolve.
- There is a clear place to define `schemaVersion`, field names, and timestamp formats.
- Out-of-application consumers do not need to know `ordering`'s implementation packages.
- Contract tests have a dedicated target to protect independently of internal events.

For very small applications, sharing a single record may be acceptable. However, once messages cross to other processes, **directly publishing JPA entities** or `internal` classes typically introduces coupling and hard-to-control risks.

## 4. Mapping Domain Events to Payloads Must Be Tested

Example adapter receiving a domain event and sending to Kafka:

```java
// src/main/java/com/example/shop/messaging/internal/
// OrderPlacedKafkaPublisher.java
package com.example.shop.messaging.internal;

import com.example.shop.messaging.OrderPlacedMessage;
import com.example.shop.ordering.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedKafkaPublisher {

    static final String TOPIC = "orders.placed.v1";

    private final KafkaTemplate<String, OrderPlacedMessage> kafka;

    OrderPlacedKafkaPublisher(
            KafkaTemplate<String, OrderPlacedMessage> kafka) {
        this.kafka = kafka;
    }

    @EventListener
    void on(OrderPlaced event) {
        var message = new OrderPlacedMessage(
                1,
                event.eventId(),
                event.orderId(),
                event.currency(),
                event.amount(),
                event.occurredAt()
        );

        kafka.send(TOPIC, event.orderId().toString(), message);
    }
}
```

In this example, `KafkaTemplate.send(...)` operates asynchronously and returns a future. Returning from `on(...)` **does not prove the broker received bytes**, nor that the consumer decoded the payload. Production adapters need explicit policies for error reporting, retry/publication recovery, and transactions.

Points to test during mapping:

| Element | Source | Wire Payload | Common Bug |
| --- | --- | --- | --- |
| Event ID | `event.eventId()` | `eventId` | Generating a new UUID on every retry, breaking deduplication |
| Order ID | `event.orderId()` | `orderId` and Kafka key | Key diverges from payload, breaking ordering/correlation |
| Amount | `event.amount()` | `amount` | Precision loss or unit mismatch |
| Currency | `event.currency()` | `currency` | Missing currency causes misinterpretation by consumers |
| Timestamp | `event.occurredAt()` | ISO-8601 `occurredAt` | Using sender clock instead of event time |
| Version | Wire contract policy | `schemaVersion=1` | Producer changes format without updating/managing version |

**Mapping tests** and **serialization tests** are two different test types. A DTO with accurate fields can still serialize wrongly when serializers or JSON settings change.

## 5. A Golden JSON Payload as Reference Standard

Suppose the V1 contract agrees on this JSON object:

```json
{
  "schemaVersion": 1,
  "eventId": "11111111-1111-1111-1111-111111111111",
  "orderId": "22222222-2222-2222-2222-222222222222",
  "currency": "VND",
  "amount": 125000.00,
  "occurredAt": "2026-01-15T08:30:00Z"
}
```

This is a **golden fixture**: a controlled contract example used to catch unintended changes.

When inspecting JSON, check **field semantics** rather than comparing raw JSON strings character-by-character if the contract does not mandate fixed key ordering or whitespace. Two JSON payloads with different key orders can still represent the same object.

Decisions to make explicitly before writing tests:

- Field naming: `schemaVersion` or `schema_version`?
- `occurredAt` format: UTC ISO-8601 string or epoch milliseconds?
- `amount`: exact JSON number, decimal string, or integer minor units?
- `currency`: ISO currency string, enum, or custom code?
- Which fields are required, and which have defaults?
- When new fields appear, may older consumers ignore them or must they reject?
- Does schema version live in the payload, headers, or a registry?

An explicit schema contract prevents producer and consumer from accidentally “being wrong in the exact same way”.

## 6. Configuring Jackson for `Instant`, `UUID`, and `BigDecimal`

In projects using **Jackson 2**, a test `ObjectMapper` can register the time module and format dates as ISO-8601:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper json = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

- `UUID` is normally serialized as a JSON string.
- `BigDecimal` can be written as a JSON number without converting through `double` in Java code.
- `Instant` needs the matching Java Time module in Jackson 2 configuration; depending on settings, it writes either as an ISO-8601 string or a numeric timestamp.
- `WRITE_DATES_AS_TIMESTAMPS` is disabled in the example so `occurredAt` stays an ISO-8601 string.

**Version note:** the Java/Jackson examples here use Jackson 2 packages and assume a compatible runtime. Newer Spring Boot generations may introduce Jackson/dependency changes; use APIs, modules, and dependency management matching your project version. In Spring Boot tests, prefer **`ObjectMapper` configured from the application context** or a test codec reflecting the exact deployed serializer configuration.

In a running Spring Boot app, JSON settings can be affected by properties, auto-registered Jackson modules, or customizers. **Do not write tests with a default `new ObjectMapper()` and assume it matches the real serializer.**

## 7. Contract Test: Serialization Must Produce the Right Fields and Format

JUnit example without needing a Kafka broker:

```java
// src/test/java/com/example/shop/messaging/
// OrderPlacedMessageJsonTests.java
package com.example.shop.messaging;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderPlacedMessageJsonTests {

    private final ObjectMapper json = new ObjectMapper()
            .registerModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

    @Test
    void writesExpectedV1WireFields() throws Exception {
        var message = new OrderPlacedMessage(
                1,
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                UUID.fromString("22222222-2222-2222-2222-222222222222"),
                "VND",
                new BigDecimal("125000.00"),
                Instant.parse("2026-01-15T08:30:00Z")
        );

        byte[] bytes = json.writeValueAsBytes(message);
        var node = json.readTree(bytes);

        assertThat(node.path("schemaVersion").asInt()).isEqualTo(1);
        assertThat(node.path("eventId").asText())
                .isEqualTo("11111111-1111-1111-1111-111111111111");
        assertThat(node.path("orderId").asText())
                .isEqualTo("22222222-2222-2222-2222-222222222222");
        assertThat(node.path("currency").asText()).isEqualTo("VND");
        assertThat(node.path("amount").decimalValue())
                .isEqualByComparingTo("125000.00");
        assertThat(node.path("occurredAt").asText())
                .isEqualTo("2026-01-15T08:30:00Z");
    }
}
```

The test verifies the **shape and data semantics** of the JSON produced by the codec; renaming `amount` to `total` or switching timestamps to epoch fails the test.

Still, this tests an **`ObjectMapper` configured inside the test itself**, without yet proving `KafkaTemplate` uses the same codec. The broker integration test in a later section covers that boundary.

## 8. Round-Trip Tests Are Useful, but Never Use Them as the Sole Check

A round-trip check:

```java
@Test
void roundTripsMessage() throws Exception {
    var original = new OrderPlacedMessage(
            1,
            UUID.randomUUID(),
            UUID.randomUUID(),
            "VND",
            new BigDecimal("125000.00"),
            Instant.parse("2026-01-15T08:30:00Z")
    );

    byte[] bytes = json.writeValueAsBytes(original);
    var restored = json.readValue(bytes, OrderPlacedMessage.class);

    assertThat(restored.eventId()).isEqualTo(original.eventId());
    assertThat(restored.orderId()).isEqualTo(original.orderId());
    assertThat(restored.currency()).isEqualTo("VND");
    assertThat(restored.amount())
            .isEqualByComparingTo(original.amount());
    assertThat(restored.occurredAt())
            .isEqualTo(original.occurredAt());
}
```

Here, the test proves internal serializer and deserializer of the same version **understand each other**. Yet a system can simultaneously change both serializer and deserializer to a format incompatible with deployed consumers, and the round-trip still passes.

For example, if producer and consumer both switch `occurredAt` from ISO-8601 string to numeric epoch, they can still round-trip successfully. External consumers on older versions, however, will fail to read it.

**Include at least one independent fixture or consumer contract test** alongside round-trip tests to protect the published format.

## 9. Golden Fixture Test: Consumers Must Read Published Payloads

Place a fixed JSON fixture in test source (or store it under test resources in real projects):

```java
@Test
void acceptsPublishedV1Fixture() throws Exception {
    String goldenV1 = """
            {
              "schemaVersion": 1,
              "eventId": "11111111-1111-1111-1111-111111111111",
              "orderId": "22222222-2222-2222-2222-222222222222",
              "currency": "VND",
              "amount": 125000.00,
              "occurredAt": "2026-01-15T08:30:00Z"
            }
            """;

    var message = json.readValue(
            goldenV1, OrderPlacedMessage.class
    );

    assertThat(message.schemaVersion()).isEqualTo(1);
    assertThat(message.currency()).isEqualTo("VND");
    assertThat(message.amount())
            .isEqualByComparingTo("125000.00");
    assertThat(message.occurredAt())
            .isEqualTo(Instant.parse("2026-01-15T08:30:00Z"));
}
```

Golden fixtures should live in version control and change only **under contract review**. If you constantly regenerate “golden JSON” using the serializer at test runtime, it stops being independent and will miss breaking changes.

With multiple consumers or versions:

- Keep fixtures for all **currently supported** versions.
- Test that newer consumers read older fixtures when policy requires backward compatibility.
- Test that newer producers emit payloads accepted by older consumers when rolling deployments are needed.
- Test optional fields, defaults, and unusual values.
- If using Avro/Protobuf, verify compatibility with schemas/registries or dedicated tools, not just JSON round-trips.

## 10. `BigDecimal` and Currency: Avoid Losing Precision in Payloads

A common trap is passing `BigDecimal` through `double`:

```java
// Do not use this if preserving monetary precision.
double amount = new BigDecimal("0.1").doubleValue();
```

`double` uses binary floating-point representation and cannot accurately represent every decimal fraction. Code can look fine in logs yet diverge during arithmetic or repeated conversions.

For monetary messages, agree explicitly on format:

| Wire Format Option | Example | Notes |
| --- | --- | --- |
| JSON number | `"amount": 125000.00` | Consumer must parse as exact decimal without losing precision |
| Decimal string | `"amount": "125000.00"` | Preserves representation easily, needs format validation |
| Integer minor units | `"amountMinor": 125000` | Must define smallest unit per currency |

**There is no single default representation suitable for every currency.** Define currency, units, bounds, and rounding rules explicitly.

In Java, `BigDecimal.equals(...)` also compares `scale` (`1.0` and `1.00` are unequal), whereas `compareTo(...) == 0` compares numerical value. Tests should pick comparison semantics matching the contract; if **scale itself is part of the rule** (e.g., requiring 2 decimal places), assert `scale()` or format explicitly.

Also test overflow/precision, negative values, zero, `null` fields, and amounts outside business bounds.

## 11. `Instant` and Timezones: Prevent Implicit Shifts Across Environments

An `Instant` identifies **an exact point in time**. When serialized, a UTC ISO-8601 string like `2026-01-15T08:30:00Z` makes the timezone unambiguous to consumers.

Tests should fix a deterministic timestamp, avoiding:

```java
Instant.now(); // Makes fixtures vary across test runs.
```

For the wire contract, answer:

- Is UTC with `Z` suffix used?
- Are non-UTC offsets like `+07:00` representing the same instant allowed?
- Are milliseconds, microseconds, or nanoseconds preserved?
- Is backward compatibility with epoch millis required?
- Does any consumer depend on OS timezone or `LocalDateTime`?

If business logic requires preserving **local date/time in a specific timezone**, `Instant` alone may not suffice; include the timezone or offset in the contract. For **event timestamps**, a UTC `Instant` is usually straightforward to test.

A good contract test must fail if someone toggles `WRITE_DATES_AS_TIMESTAMPS` or changes `occurredAt`'s type without updating the contract.

## 12. Missing Fields, `null`, Enums, and Invalid Data

JSON can be **syntactically valid** yet violate the contract:

```json
{
  "schemaVersion": 1,
  "eventId": "11111111-1111-1111-1111-111111111111",
  "orderId": "22222222-2222-2222-2222-222222222222",
  "currency": "",
  "amount": -10,
  "occurredAt": "2026-01-15T08:30:00Z"
}
```

With `OrderPlacedMessage`'s constructor, blank `currency` or non-positive `amount` is rejected. In Jackson, exceptions thrown by constructors may be wrapped by mapping exceptions. Tests should check **deserialization fails per contract**, rather than hardcoding exact exception message text that can vary across versions.

Example:

```java
@Test
void rejectsInvalidBusinessPayload() {
    String invalid = """
            {
              "schemaVersion": 1,
              "eventId": "11111111-1111-1111-1111-111111111111",
              "orderId": "22222222-2222-2222-2222-222222222222",
              "currency": "",
              "amount": -10,
              "occurredAt": "2026-01-15T08:30:00Z"
            }
            """;

    assertThatThrownBy(() ->
            json.readValue(invalid, OrderPlacedMessage.class))
            .isInstanceOf(
                    com.fasterxml.jackson.databind.JsonMappingException.class
            );
}
```

In the test file, add static import `org.assertj.core.api.Assertions.assertThatThrownBy`.

**Other cases to include:**

1. `eventId` is not a valid UUID.
2. Missing `orderId`, `occurredAt`, or `amount`.
3. Missing `schemaVersion`: with primitive `int`, Jackson defaults to `0`, so validation must reject it.
4. Unknown `schemaVersion`, e.g., `99`.
5. `amount` too large or invalid precision for the contract.
6. New fields not yet supported by the consumer.
7. For enums, unknown values or changed casing.

If the contract contains enums, decide whether encountering a new value should **fail**, **map to UNKNOWN**, or use a versioning strategy. Do not enable a “lenient” deserialization option without evaluating business impact.

### Valid JSON Syntax Is Not Enough

Parsing checks only prove bytes can instantiate an object. Validation must also protect **semantics** (positive quantities, valid currency codes, existing IDs if needed). Some rules fit inside DTO constructors, while many require use-case or database verification.

## 13. Unknown Fields and Contract Evolution

Suppose a newer version adds a `salesChannel` field:

```json
{
  "schemaVersion": 1,
  "eventId": "11111111-1111-1111-1111-111111111111",
  "orderId": "22222222-2222-2222-2222-222222222222",
  "currency": "VND",
  "amount": 125000.00,
  "occurredAt": "2026-01-15T08:30:00Z",
  "salesChannel": "MOBILE"
}
```

What should an older consumer unaware of `salesChannel` do? This depends on Jackson settings and contract policy:

- **Strict:** reject unknown fields to catch uncoordinated changes.
- **Tolerant reader:** ignore unknown fields when policy permits additive extensions.

With Jackson 2, you can configure this in consumer tests:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;

ObjectMapper tolerant = json.copy()
        .configure(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
                false
        );
```

**Do not assume “ignoring unknown fields is always good”.** If a new field changes payment semantics, an older consumer ignoring it can make the wrong decision. Review business contracts, backward/forward compatibility, and service deployment order.

Adding an optional field is generally less risky than **renaming or changing the meaning of existing fields**. Even adding a field requires testing defaults, nullability, and older consumers.

## 14. Managing `schemaVersion` and Rolling Deployments

In a multi-consumer system, producers and consumers can run **different versions** during rollouts.

| Change | Risk | How to Test |
| --- | --- | --- |
| Add optional field with default | Old consumer does not understand new field | Test new payload fixture on old consumer per unknown-field policy |
| Rename `amount` to `totalAmount` | Old consumer misses required field | Contract regression and migration tests |
| Change `amount` from number to string | Old consumer parses wrongly or rejects | Before/after fixtures; two-way compatibility tests when needed |
| Change timestamp timezone/epoch | Time values get misinterpreted | Golden timestamp fixtures and semantic assertions |
| Add enum value | Old consumer does not know new action | Consumer compatibility tests |
| Remove required field | Consumer constructs incomplete objects | Negative fixtures/schema validation |
| Change schema V1 → V2 | Two generations coexist during rollout | Test consumers reading all committed versions |

The DTO example in this lesson only accepts `schemaVersion == 1`. That is an illustrative **strict V1 policy**. If V1 and V2 must both be accepted, build **version-branched decoders**, matching DTOs/adapters per version, and corresponding test fixtures. Never silently alter V1 semantics while still writing `schemaVersion: 1`.

**Schema version numbers do not magically make contracts compatible.** They only signal how the system should parse, validate, or migrate. Consumers still need code and tests for every supported version.

## 15. Spring Kafka JSON Serializer/Deserializer and Type Headers

In Spring Kafka, transport can use `JsonSerializer` and `JsonDeserializer`. Example configuration targeting **JSON payloads independent of Java class names in headers**:

```yaml
spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      properties:
        spring.json.add.type.headers: false
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      auto-offset-reset: earliest
      properties:
        spring.json.use.type.headers: false
        spring.json.value.default.type: com.example.shop.messaging.OrderPlacedMessage
        spring.json.trusted.packages: com.example.shop.messaging
```

Meaning:

- The producer serializes values as JSON and omits Java-class-based type headers in this example.
- The consumer uses an **explicitly configured DTO type** instead of relying on producer-sent type headers.
- Only trust appropriate packages; never open `spring.json.trusted.packages: "*"` carelessly.
- Schema versions and field names live in the **wire contract**, not Java class names.

**Distinction needed:** `spring.json.*` keys are Spring Kafka properties; versions can affect supported options and bindings. If using Spring Cloud Stream or Spring Modulith externalization, serializer/routing settings may belong to the corresponding binder or extension; test your application's actual transport path.

Some Spring-to-Spring systems leave default type headers enabled so consumers resolve classes automatically. That is convenient, yet couples both applications to **Java package/class names**. Tests must reflect the chosen strategy, rather than expecting type headers while disabling them.

## 16. Outbound Adapter Unit Tests Are Still Necessary

Verify mapping and routing before checking bytes:

```java
// src/test/java/com/example/shop/messaging/internal/
// OrderPlacedKafkaPublisherTests.java
package com.example.shop.messaging.internal;

import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import com.example.shop.messaging.OrderPlacedMessage;
import com.example.shop.ordering.OrderPlaced;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.kafka.core.KafkaTemplate;

class OrderPlacedKafkaPublisherTests {

    @Test
    void mapsDomainEventToTransportContract() {
        @SuppressWarnings("unchecked")
        KafkaTemplate<String, OrderPlacedMessage> kafka =
                mock(KafkaTemplate.class);

        var publisher = new OrderPlacedKafkaPublisher(kafka);
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        var amount = new BigDecimal("125000.00");
        var time = Instant.parse("2026-01-15T08:30:00Z");

        publisher.on(new OrderPlaced(
                eventId, orderId, amount, "VND", time
        ));

        verify(kafka).send(
                eq("orders.placed.v1"),
                eq(orderId.toString()),
                argThat(message ->
                        message.schemaVersion() == 1
                                && message.eventId().equals(eventId)
                                && message.orderId().equals(orderId)
                                && message.currency().equals("VND")
                                && message.amount().compareTo(amount) == 0
                                && message.occurredAt().equals(time))
        );
    }
}
```

This is a **unit test for mapping and topic/key**, bypassing the Kafka serializer. Thus, even when it passes, keep JSON contract tests and broker integration tests.

**Note on event IDs:** when the same domain event is retried, the adapter must **preserve `eventId`**. If the adapter generates a fresh event ID on every send, `eventId`-based consumer deduplication fails to recognize redeliveries.

## 17. Consumer Tests: Distinguish Successful Deserialization from Successful Use-Case Execution

Consumer in the `payment` module:

```java
// src/main/java/com/example/shop/payment/internal/
// PaymentMessageListener.java
package com.example.shop.payment.internal;

import com.example.shop.messaging.OrderPlacedMessage;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class PaymentMessageListener {

    private final PaymentService payments;

    PaymentMessageListener(PaymentService payments) {
        this.payments = payments;
    }

    @KafkaListener(
        topics = "orders.placed.v1",
        groupId = "shop-payment"
    )
    void on(OrderPlacedMessage message) {
        payments.requestPayment(
                message.eventId(),
                message.orderId(),
                message.currency(),
                message.amount()
        );
    }
}
```

An illustrative internal service:

```java
// src/main/java/com/example/shop/payment/internal/PaymentService.java
package com.example.shop.payment.internal;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class PaymentService {

    void requestPayment(UUID eventId, UUID orderId,
                        String currency, BigDecimal amount) {
        // In production: idempotency, state persistence,
        // transactions, and payment gateway.
    }
}
```

If a unit test calls `new PaymentMessageListener(mockService).on(dto)`, you verify **DTO → use-case mapping**, not that the broker deserialized bytes. To test the real consumer boundary, send **messages through serializer/broker/deserializer** or directly test the active decoder.

With `@ApplicationModuleTest`, you can verify bean wiring and internal events, yet **`Scenario.publish(new OrderPlaced(...))` does not pass through Kafka's `JsonDeserializer`**. Use the right test layer for each boundary.

## 18. Broker Integration: Observing the Actual Bytes Sent by the Producer

A producer-to-broker test should read **raw bytes** using a test consumer with a **dedicated group**, rather than reading back through the application's own `JsonDeserializer`: if producer and consumer share the same bug, a typed round-trip test can pass falsely.

Model:

```mermaid
flowchart LR
    TEST["Test triggers OrderPlaced"] --> P["OrderPlacedKafkaPublisher"]
    P --> SER["Kafka JsonSerializer"]
    SER --> BROKER[("Kafka test broker")]
    BROKER --> PROBE["Test consumer using ByteArrayDeserializer"]
    PROBE --> JSON["Jackson reads JSON tree"]
    JSON --> ASSERT["Assert fields, version, UUID, amount, Instant"]
```

In a Kafka Testcontainers integration test:

1. Create the `orders.placed.v1` topic (via `NewTopic` bean or test provisioning).
2. Start a dedicated test consumer using `ByteArrayDeserializer` for values.
3. Wait for subscription/partition assignment; never use `Thread.sleep(...)` to guess readiness.
4. Publish the **domain event from the application**, rather than calling `kafka.send` directly with a pre-built payload.
5. Poll raw bytes and select the record with the test's `eventId`.
6. Check key, JSON content, and headers if required by the contract.
7. Set timeouts and fresh IDs to avoid picking up data from other tests.

Example **Kafka observer consumer setup** inside a `@SpringBootTest` with a Kafka container:

```java
import java.util.Properties;
import java.util.UUID;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.ByteArrayDeserializer;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties config = new Properties();
config.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
        kafkaContainer.getBootstrapServers());
config.put(ConsumerConfig.GROUP_ID_CONFIG,
        "wire-probe-" + UUID.randomUUID());
config.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
config.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class);
config.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        ByteArrayDeserializer.class);

try (var probe = new KafkaConsumer<String, byte[]>(config)) {
    // Subscribe, poll until assigned, then publish event.
    // Poll record by eventId and assert raw bytes via ObjectMapper.
}
```

This is a **code skeleton**, not a complete test. `kafkaContainer` is an instantiated Kafka Testcontainer; ensure topic, listener, and broker readiness. Depending on the project, start the observer consumer before triggering the event to avoid offset races.

### What Must a Poll Helper Do?

A test helper does not merely call `poll(Duration)` once and expect a record:

- Wait for assignment with a deadline.
- Poll repeatedly within a **finite deadline**.
- Iterate records in the batch to locate the matching `eventId`.
- Assert content after finding the record.
- Close the consumer via `try-with-resources`.
- Never share the application's consumer group, avoiding partition contention.

That is why integration tests require more setup than JSON unit tests. In return, they protect the **actual wire path to the broker**.

## 19. Broker Integration: Sending Real JSON to Test the Consumer

The opposite direction is **broker → deserializer → consumer listener**. A test can send a V1 fixture payload to Kafka and verify `PaymentService` is called.

Draft test body assuming configured Kafka, `KafkaTemplate<String, String> rawJsonKafka` with `StringSerializer` for values, and `@MockitoBean PaymentService payments`:

```java
@Test
void jsonFixtureReachesPaymentUseCase() throws Exception {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    String fixture = """
            {
              "schemaVersion": 1,
              "eventId": "%s",
              "orderId": "%s",
              "currency": "VND",
              "amount": 125000.00,
              "occurredAt": "2026-01-15T08:30:00Z"
            }
            """.formatted(eventId, orderId);

    rawJsonKafka.send(
            "orders.placed.v1", orderId.toString(), fixture
    ).get(10, TimeUnit.SECONDS);

    verify(payments, timeout(15000)).requestPayment(
            eq(eventId),
            eq(orderId),
            eq("VND"),
            argThat(amount ->
                    amount.compareTo(new BigDecimal("125000.00")) == 0)
    );
}
```

This is an **illustrative test body**, not a full class. The project must provide `KafkaTemplate<String, String>` with `StringSerializer`, Mockito imports, `@SpringBootTest`, Kafka broker, topic, listener, JSON deserializer, and mock bean support. `@MockitoBean` belongs to modern Spring Test; older versions need matching bean-replacement mechanisms.

**Strength:** the fixture **is not constructed from `OrderPlacedMessage`** and passes through a real broker/JSON consumer, catching deserialization, type-mapping, and listener-registration bugs.

**Limitation:** `PaymentService` is mocked; the test does not prove database commit or payment gateway success. Use integration tests with the real service and transactions for those business invariants.

## 20. Testing Invalid Bytes and Pre-Listener Error Handling

A Kafka record may contain **invalid JSON**:

```text
{"schemaVersion":1,"eventId":
```

This error happens **before** Spring Kafka can construct `OrderPlacedMessage` and call `PaymentMessageListener.on(...)`. Therefore:

- Listener unit tests with invalid DTOs **do not test the deserializer**.
- A JSON unit test calling `readValue(...)` and asserting an exception tests the codec, yet **does not test the Kafka container/error handler**.
- To test real recovery paths, send **malformed raw bytes** through the broker and observe the configured error handler/DLT or recovery policy.

In Spring Kafka, `ErrorHandlingDeserializer` can wrap the real deserializer to forward deserialization error info to container mechanisms:

```yaml
spring:
  kafka:
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      properties:
        spring.deserializer.value.delegate.class: org.springframework.kafka.support.serializer.JsonDeserializer
        spring.json.use.type.headers: false
        spring.json.value.default.type: com.example.shop.messaging.OrderPlacedMessage
        spring.json.trusted.packages: com.example.shop.messaging
```

**Do not automatically assume corrupted data lands in the DLT**: you need an error handler/recoverer, topic/queue, and serializer tailored for failing records. When deserialization fails, the recoverer may need to publish **raw `byte[]`** rather than a DTO object, so the DLT Kafka producer needs matching serializer configuration.

Important tests:

| Input | Expectation | Test Scope |
| --- | --- | --- |
| Golden JSON V1 | Decodes to `OrderPlacedMessage` accurately | Contract + broker consumer |
| Malformed UUID | Deserializer rejects per policy | Negative codec/broker |
| Truncated JSON | Payment use case not invoked; error observed | Broker error handler/DLT |
| Negative/zero `amount` | Constructor or validation rejects | Contract/consumer |
| Unsupported version | Not misinterpreted semantically | Version compatibility/recovery |
| Untrusted Java type header | Arbitrary types are not trusted | Security/serde config |
| Payload with out-of-contract field | Strict/tolerant per policy | Backward/forward compatibility |

**An error handler that “catches and logs” is not automatically a complete recovery policy.** Distinguish retries for transient faults from DLT/quarantine for unfixable contract errors.

## 21. Using Spring Modulith Event Externalization in the Right Scope

Spring Modulith supports **event externalization** with matching transports and starters. Depending on version/configuration, applications can declare which events are externalized, routing, and payload transformation without hand-writing a full Kafka adapter like in section 4.

This **does not eliminate the need for serialization tests**. Whether using a manual adapter or Spring Modulith externalization, you still must prove:

- Which domain events are selected for externalization?
- Which topic/exchange does routing target?
- Which V1/V2 contract is the payload mapped into?
- What actual JSON serializer or codec is used?
- Do headers, keys, and content types meet consumer requirements?
- If externalization fails, how are event publication/recovery handled?

**Never enable both mechanisms for the same event simultaneously** unless duplicate records are intended. An integration test observing raw bytes helps catch accidental duplicates or payloads diverging from the contract.

`@ApplicationModuleTest` with `Scenario.stimulate(...)` checks that business logic **genuinely emits the domain event**. A follow-up broker integration test verifies the **externalized wire payload**. Keep the boundary between both tests clear.

## 22. Protecting Module Boundaries and Data Ownership

Java type relationships in the example:

```mermaid
flowchart LR
    O["ordering.OrderPlaced (API)"] <--|"Java reference"| A["messaging.internal.OrderPlacedKafkaPublisher"]
    M["messaging.OrderPlacedMessage (API)"] <--|"Java reference"| C["payment.internal.PaymentMessageListener"]
    A --> K[("Kafka")]
    K --> C
    T["ApplicationModules.verify()"] -.->|"checks static edges"| A
    T -.->|"checks static edges"| C
```

From the code:

- `messaging → ordering` because the publisher adapter uses `ordering.OrderPlaced`.
- `payment → messaging` because the consumer uses `messaging.OrderPlacedMessage`.
- Sending messages through a broker **does not directly create a type edge** `ordering → payment`.
- Types in `internal` packages should not be imported by other modules as public contracts.

JUnit architecture test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleBoundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

**`ApplicationModules.verify()` does not prove V1 JSON is valid, Kafka deserializes properly, or money amounts stay uncorrupted.** Conversely, a valid payload could still be built by a module illegally accessing internal repositories. Thus, **both static checks and contract/runtime tests** are required.

Beyond wire contracts, protect **data ownership**: never serialize JPA entities, lazy proxies, or entire internal module structures onto a broker just to avoid writing DTOs. That leaks database schemas, triggers lazy-loading errors, and increases coupling.

## 23. Security and Privacy of Event Payloads

Serialization tests check not only “can it be read?”, but also **“does it avoid leaking unpublished data?”**

Principles:

1. **Minimal data:** send only fields consumers actually need.
2. **No secrets:** tokens, passwords, card details, or secrets do not belong in event contracts.
3. **No unconditional trust:** avoid `trusted.packages=*` unless justified and guarded.
4. **Keep internal implementation names out of wire formats** when consumers do not need Java class names.
5. **Do not log full sensitive payloads** on deserialization failures.
6. **Control payload size:** avoid oversized messages or unbounded object graphs.
7. **Protect version/contract integrity:** unknown fields or enums must never bypass critical validation.

You can write a **deny-list field test** against the JSON tree:

```java
@Test
void payloadDoesNotExposeInternalFields() throws Exception {
    var message = new OrderPlacedMessage(
            1, UUID.randomUUID(), UUID.randomUUID(),
            "VND", new BigDecimal("125000"),
            Instant.parse("2026-01-15T08:30:00Z")
    );

    var tree = json.readTree(json.writeValueAsBytes(message));

    assertThat(tree.has("cardNumber")).isFalse();
    assertThat(tree.has("accessToken")).isFalse();
    assertThat(tree.has("jpaEntity")).isFalse();
}
```

This test is an **additional safeguard**, not a replacement for allow-list schema reviews, security test data, or broker ACL policies. For critical contracts, verify the **exact set of permitted fields** rather than checking just three banned names.

## 24. Choosing the Right Test Type for Each Serialization Risk

| Risk | Suitable Test Type | Required Assertion |
| --- | --- | --- |
| Wrong domain → DTO mapping | Adapter unit test | Event ID, key, amount, currency, time |
| Wrong `Instant` format | Jackson contract test | ISO string/epoch matches contract |
| `BigDecimal` precision loss | Contract/fixture test | Exact value, scale/unit per convention |
| Field/schema renamed | Golden fixture + compatibility | Required fields/versions stay intact |
| Producer uses different serializer than test config | Producer broker integration raw bytes | Actual JSON bytes/headers transmitted |
| Consumer cannot read fixture | Consumer broker integration | Listener gets DTO and invokes right use case |
| Malformed JSON | Codec negative + broker error handler | Use case not called; DLT/recovery per policy |
| Incompatible type headers | Spring Kafka serde integration | Consumer applies right type strategy |
| Internal event never emitted | `@ApplicationModuleTest` + `Scenario` | Real stimulus produces domain event |
| Module API/package violation | `ApplicationModules.verify()` | Throws no architectural violations |
| Consumer processes duplicates | DB/business integration | One effective change per event ID |
| Regression on pull request | CI required checks | All critical tests run and fail when broken |

A single object round-trip test is **not** enough to guard against every risk in the table. Choose a **layered test suite** for both speed and accurate wire-contract verification.

## 25. Integrating CI and Clear Failure Reporting

A quality gate can be ordered for fast feedback:

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Fail"| BLOCK["Required check red"]
    ARCH -->|"Pass"| MAP["Mapping + JSON contract tests"]
    MAP -->|"Fail"| BLOCK
    MAP -->|"Pass"| COMPAT["Golden fixture + compatibility tests"]
    COMPAT -->|"Fail"| BLOCK
    COMPAT -->|"Pass"| MODULE["ApplicationModuleTest + Scenario"]
    MODULE -->|"Fail"| BLOCK
    MODULE -->|"Pass"| KAFKA["Kafka/Testcontainers producer & consumer"]
    KAFKA -->|"Fail"| BLOCK
    KAFKA -->|"Pass"| DB["DB/business effects when needed"]
    DB -->|"Fail"| BLOCK
    DB -->|"Pass"| DONE["Required checks passed"]
```

Example build commands:

```bash
# Maven unit, module, and tests configured in the test phase
./mvnw test

# Maven lifecycle through verify; integration tests need Failsafe/matching config
./mvnw verify

# Gradle test and declared verification tasks
./gradlew test
./gradlew check
```

**Never assume `mvn verify` runs every `*IT` test.** If broker tests live in Failsafe or a dedicated Gradle `integrationTest` task, confirm the task is wired into CI and reports list actual test names.

With Testcontainers, CI runners need Docker and image access; use isolated topics/groups, fresh IDs, and deadline-bound readiness/polling. **Never use `Thread.sleep(...)` as proof that broker/consumer readiness succeeded.**

To keep gates effective:

- Never mark critical tests `@Disabled` or skip them via `-DskipTests`/`-x test`.
- Never use `continue-on-error: true` or catch exceptions and merely log.
- Configure jobs as **required status checks** in branch protection/rulesets.
- When changing schemas or serializers, run **both contract tests and broker integration tests**.
- Verify on a scratch branch: does renaming `amount` or changing `occurredAt` format turn tests red? Then revert.

## 26. Payload Failure Diagnostic Workflow

Suppose the `payment` consumer never receives `OrderPlacedMessage`. Narrow down the layer:

1. **Publisher:** was domain event `OrderPlaced` emitted by the real use case?
2. **Mapping:** did the adapter populate all `OrderPlacedMessage` fields and the right version?
3. **Routing:** are topic/key and broker bootstrap servers right?
4. **Serializer:** does the producer use `JsonSerializer` or another serializer? Any `Instant`/Jackson module errors?
5. **Raw bytes:** can an independent test consumer read the record? What is the actual JSON content?
6. **Headers:** are type headers enabled/disabled consistently across producer and consumer?
7. **Deserializer:** are default type, trusted packages, and schema right?
8. **Validation:** did the DTO constructor reject null, amount, or an unsupported version?
9. **Listener:** is the `@KafkaListener` bean registered, and are group/partition assignments right?
10. **Error handler:** did the error occur before the listener, get routed to DLT, or retry infinitely?
11. **Use case:** did the listener receive the DTO, yet payment service/DB failed?
12. **Test:** did the test catch another test's record, get skipped, or generate fixtures from current code?

```mermaid
flowchart TD
    FAIL["Consumer does not process event"] --> RAW{"Does broker have raw record?"}
    RAW -->|"No"| P["Check publisher, routing, serializer, send result"]
    RAW -->|"Yes"| JSON{"Do bytes match contract?"}
    JSON -->|"No"| CONTRACT["Fix schema/formatter/version mapping"]
    JSON -->|"Yes"| DEC{"Can it deserialize?"}
    DEC -->|"No"| SERDE["Type headers, trusted packages, JavaTime, error handler"]
    DEC -->|"Yes"| LISTENER{"Was listener invoked?"}
    LISTENER -->|"No"| GROUP["Topic, group, assignment, wiring"]
    LISTENER -->|"Yes"| EFFECT["Business validation, transaction, DB outcome"]
```

A `DeserializationException` indicates a pre-listener failure; a `ConditionTimeoutException` while polling the database could be a listener, transaction, or predicate bug. **Do not simply raise timeouts** without confirming which record exists and which layer failed.

## 27. Self-Check Exercises

**Question 1.** `@ApplicationModuleTest` publishes `OrderPlaced` and the listener receives the object cleanly. Does this prove Kafka JSON payloads are readable?

**Answer:** No. That is an in-Spring-context event path, bypassing `JsonSerializer`/`JsonDeserializer` and the broker.

**Question 2.** `mapper.readValue(mapper.writeValueAsBytes(message))` passes. Does it guarantee older consumer versions can read new messages?

**Answer:** No. Producer and consumer sharing the same codebase can simultaneously change formats and still round-trip. Independent fixture/schema compatibility tests are needed.

**Question 3.** The consumer reads `amount` as `double`, while the producer sends `BigDecimal`. What is the risk?

**Answer:** Risk of decimal precision loss or rounding discrepancies during arithmetic. Standardize on decimal strings, minor units, or precision-preserving numeric decoders.

**Question 4.** `Instant` gets serialized as epoch millis in one build while the golden fixture requires UTC ISO-8601. Which test should fail?

**Answer:** The Jackson contract/golden fixture test comparing `occurredAt` against the published format.

**Question 5.** The producer disables type headers while the consumer still depends on type headers to resolve classes. What can happen?

**Answer:** The consumer fails to resolve the DTO or deserializes wrongly. Agree on one strategy, e.g., fixed default type on the consumer and disabled type headers on both sides per contract.

**Question 6.** JSON has `schemaVersion=1` and `amount=-10`. Does successful JSON parsing mean the payload is valid?

**Answer:** No. DTO/consumer must check business semantics; the illustrative constructor rejects non-positive amounts.

**Question 7.** A JSON message is truncated mid-stream. Can you test this by calling `PaymentMessageListener.on(dto)` directly?

**Answer:** No. The failure occurs in the deserializer before any DTO exists. Negative codec tests and broker/error-handler tests with malformed raw bytes are needed.

**Question 8.** A Mockito producer unit test confirms `KafkaTemplate.send` was called with the right DTO. Has the real Kafka serializer been tested?

**Answer:** No. You need a broker producer integration test observing raw bytes, or a direct test on the real configured serializer.

**Question 9.** Why should JPA entities from `ordering.internal` not be published as wire payloads?

**Answer:** Leaks implementation/schema, increases coupling, risks lazy-loading or whole-graph serialization failures, and breaks module boundaries.

**Question 10.** You add a `salesChannel` field to JSON. Are older consumers always compatible?

**Answer:** No. Compatibility depends on unknown-field settings, optionality/defaults, and the new field's semantics; compatibility tests are needed.

**Question 11.** With `ApplicationModules.verify()` green, can serialization tests be skipped?

**Answer:** No. `verify()` checks static relationships, not bytes, date formats, precision, schemas, or consumer runtime.

**Question 12.** To be sure the consumer business effect completed, is waiting for `kafka.send(...).get(...)` enough?

**Answer:** No. Producer send results do not signal that the payment service committed; observe business events/state or run database integration tests.

## 28. Pre-Merge Checklist for Event Serialization Changes

- **Contracts:** domain events and transport messages have clear responsibilities; never expose entities/internal classes onto brokers.
- **Schema:** field names, types, required/default rules, versions, and compatibility are defined.
- **Identity:** preserve `eventId` when retrying the same event; `orderId` and keys stay consistent.
- **Money:** exact decimal representation, currency, and scale/rounding rules are explicit.
- **Time:** `Instant`/timestamp formats and timezones are verified with fixed fixtures.
- **Validation:** nulls, malformed UUIDs, unsupported versions, unknown enums, and invalid amounts have tests.
- **Producer:** unit mapping tests and broker raw-byte tests cover real serializers/routing.
- **Consumer:** fixture/golden tests and broker integration cover deserialization/dispatch.
- **Error paths:** malformed bytes, type headers, and DLT/recovery are verified per configuration.
- **Security:** minimal payloads; no wildcard trust or sensitive data leaks.
- **Architecture:** `ApplicationModules.verify()` protects module APIs and dependency directions.
- **Module testing:** `@ApplicationModuleTest`/`Scenario` protects in-Spring-context event emission/reception.
- **CI:** critical contract, compatibility, broker, and database tests actually run, and failures turn required checks red.

**Key takeaway:** A valid Java event does not automatically become a valid wire payload. Serialization testing must **protect both the shape and semantics of bytes**, use golden fixtures to prevent “producer and consumer being wrong together”, and verify real serializers/deserializers across a broker. Combine those tests with `ApplicationModules.verify()`, `@ApplicationModuleTest`, database/integration tests, and CI to protect both module boundaries and messaging contracts across versions.
