# Distinguishing Event Tests from Broker Contract Tests in Spring Modulith

## 1. Ask the Right Question Before Writing a Test

In a Spring Modulith application, the `ordering` module may publish `OrderConfirmed`. An adapter in the `messaging` module converts that event into JSON on Kafka, while the `billing` module receives the message to initiate a payment request.

Three claims are very easy to confuse:

1. “`@ApplicationModuleTest` observed `OrderConfirmed`, so the Kafka consumer can surely read the JSON.”
2. “JSON serializes and deserializes, so business logic surely emitted the right event.”
3. “The Kafka broker received the record, so the payment request surely committed.”

All three are **invalid inferences** without additional verification. They talk about three different boundaries: **application event behavior**, **transport data contracts**, and **the real integration path across a broker**.

The lesson **“Distinguishing Event Tests from Broker Contract Tests”** belongs to the **Messaging testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course. The course builds skills in verifying architectural boundaries with `ApplicationModules`, `ApplicationModules.verify()`, module dependency rules, `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to block invalid dependencies and regressions.

By the end of this lesson, you will be able to:

- Answer **what an event test proves**, and what lies outside its scope.
- Distinguish **brokerless contract tests** from **contract verification running over a real broker**.
- Write tests with `Scenario.stimulate(...)`, `Scenario.publish(...)`, fixed JSON fixtures, Jackson, and Kafka Testcontainers.
- Verify payloads, versions, keys, topics, headers, and serialization at the right boundary.
- Distinguish provider-side contracts, consumer-driven contracts, and end-to-end business tests.
- Design a quality gate matrix combining structural `verify()` checks and runtime tests.

## 2. Four Verification Layers: Do Not Lump Everything into One “Event Test”

| Layer | Question Verified | Common Tools | What Is **Not** Yet Proven |
| --- | --- | --- | --- |
| **Application event test** | Did the use case emit the right event? Did in-context listeners react properly? | JUnit, `@ApplicationModuleTest`, `Scenario`, Mockito | Bytes, schema, routing, Kafka consumer groups |
| **Wire/message contract test** | Does the serialized payload match the contract committed to consumers? | Golden fixtures, Jackson, JSON Schema, Avro/Protobuf, contract frameworks | Broker running, listener subscribed, DB committed |
| **Broker integration test** | Do producer and consumer really traverse topic, key, headers, serialization/deserialization? | Spring Kafka, Testcontainers, test consumers/probes | Final business transaction definitely succeeded |
| **Business integration/end-to-end test** | Does the flow produce accurate and durable business effects? | Broker + DB + real services, Awaitility | Package/module architecture stays unviolated |

Beyond those four runtime layers sits the **architecture test**: `ApplicationModules.verify()` validates dependencies detected via code/packages without checking message schemas or brokers.

**Test-selection rule:** start from the question you want to protect, then place trigger and observation points **on both sides of the relevant boundary**. You do not need to start Kafka to test pure-Java mapping; nor can a mocked `KafkaTemplate` prove real Kafka deserializes payloads properly.

## 3. Sample Flow with Domain Event, Transport Message, and Consumer

Example application:

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderConfirmed.java
│   └── OrderApplicationService.java
├── messaging
│   ├── OrderConfirmedV1.java
│   └── internal
│       └── OrderConfirmedKafkaPublisher.java
└── billing
    └── internal
        ├── OrderConfirmedKafkaConsumer.java
        └── BillingService.java
```

Three application modules under default package conventions: `ordering`, `messaging`, and `billing`. `OrderConfirmed` is `ordering`'s event API; `OrderConfirmedV1` is `messaging`'s transport contract API; adapters and use-case implementations reside in `internal` packages.

```mermaid
flowchart LR
    U["ordering: confirm order"] --> E["OrderConfirmed Java event"]
    E --> AD["messaging.internal publisher"]
    AD --> SER["JSON serializer"]
    SER --> K[("Kafka: orders.confirmed.v1")]
    K --> DE["JSON deserializer"]
    DE --> C["billing.internal consumer"]
    C --> B["BillingService / Database"]
    T1["Event test"] -.->|"Use case → event"| E
    T2["Contract test"] -.->|"Wire fields & compatibility"| SER
    T3["Broker integration"] -.->|"Kafka record + listener"| K
    T4["Business test"] -.->|"Committed effect"| B
```

A **Spring application event** can be dispatched directly as a Java object within the same context. Kafka transmits **record bytes** with a topic, partition, key, and headers.

Even when the Java class of a domain event and payload share the exact same fields, **the two paths do not share the same contract**. Renaming a package or internal field might leave Spring event tests green while breaking consumers in another process.

## 4. Event Tests: Verifying Event Emission from a Use Case

Public domain event of `ordering`:

```java
// src/main/java/com/example/shop/ordering/OrderConfirmed.java
package com.example.shop.ordering;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        BigDecimal total,
        String currency,
        Instant occurredAt
) {
}
```

Illustrative use case:

```java
// src/main/java/com/example/shop/ordering/OrderApplicationService.java
package com.example.shop.ordering;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final ApplicationEventPublisher events;

    public OrderApplicationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void confirm(UUID orderId, BigDecimal total, String currency) {
        if (orderId == null || total == null
                || total.signum() <= 0 || currency == null
                || currency.isBlank()) {
            throw new IllegalArgumentException("Invalid order");
        }

        // Demo: a real system also validates and persists order state.
        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                orderId,
                total,
                currency,
                Instant.now()
        ));
    }
}
```

An **event test** must prove **order confirmation produces the appropriate domain event**, rather than publishing an event itself and only seeing its own input event back.

Example placed under `com.example.shop.ordering`:

```java
// src/test/java/com/example/shop/ordering/OrderEventTests.java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderEventTests {

    @Autowired
    OrderApplicationService orders;

    @Test
    void confirmingOrderEmitsDomainEvent(Scenario scenario) {
        UUID orderId = UUID.randomUUID();
        var total = new BigDecimal("125000.00");

        scenario.stimulate(
                    () -> orders.confirm(orderId, total, "VND")
                )
                .andWaitForEventOfType(OrderConfirmed.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArrive();
    }
}
```

**What the test asserts:** Spring Modulith bootstraps the `ordering` module, real `confirm(...)` behavior executes, and an `OrderConfirmed` event with the expected `orderId` arrives.

**What the test does not assert:** that a Kafka record exists, topic/key are right, JSON is right, external consumers can read it, or a payment transaction committed. The event traveled via `ApplicationEventPublisher`, not a Kafka serializer.

For production logic, add assertions for remaining event properties (`eventId`, `total`, `currency`) where the scenario API and fixtures permit. To control timestamps deterministically, inject a `Clock` into the service instead of hardcoding `Instant.now()`.

## 5. Event Tests for Listeners: Trigger an Input Event, Check the **Reaction**

When a module consumes **internal Spring application events**, `Scenario.publish(...)` works well to isolate the consumer side. Suppose another listener receives `OrderConfirmed` and **emits an outcome event** `ShipmentScheduled`:

```java
// Separate example for a listener receiving an application event in context.
@EventListener
void on(OrderConfirmed event) {
    // Execute shipping logic, then emit outcome.
    events.publishEvent(new ShipmentScheduled(event.orderId()));
}
```

Conceptual test:

```java
scenario.publish(
            new OrderConfirmed(
                    eventId, orderId, total, "VND", occurredAt
            )
        )
        .andWaitForEventOfType(ShipmentScheduled.class)
        .matching(result -> result.orderId().equals(orderId))
        .toArrive();
```

Here `ShipmentScheduled` and the listener belong to **a separate illustrative variant** that must be defined in the application if you want to run the snippet. They do **not** exist in section 3's minimal package layout.

What to check is the **output event or business state** created by the listener. That is a true consumer-side event test.

A weak test:

```java
scenario.publish(orderConfirmed)
        .andWaitForEventOfType(OrderConfirmed.class)
        .toArrive();
```

It may merely observe **`OrderConfirmed` published by the test itself**, without proving any listener executed business logic.

**Do not attach an extra application-event listener for billing while simultaneously running a Kafka consumer for the same action without idempotency**: when both paths are active, one intent can create two payment requests. Choose an explicit topology and test the deployed path.

## 6. Contract Tests: Verifying What Is Exposed Externally

Between a broker producer and consumer sits a **message contract** encompassing more than Java fields:

- **Payload format:** JSON, Avro, Protobuf, or another format.
- **Schema:** field names, data types, required fields, defaults, versions, encodings.
- **Semantics:** `eventId` identifies one event, `orderId` is the order, `total` is in which currency unit, and what `currency` means.
- **Destination:** topic/exchange/queue and versioning/routing policies.
- **Key:** partitioning/ordering key, e.g., `orderId`.
- **Headers:** schema ID, content type, correlation/trace ID, tenant if required by contract.
- **Error policy:** whether schema/version mismatches are rejected, quarantined, or routed to a DLT.
- **Compatibility:** can concurrently deployed producer and consumer versions read each other's messages?

A **contract test** verifies a **shared commitment** between parties. The test can run completely in-memory with a serializer/decoder and golden fixtures, **without requiring a broker to start**.

Conversely, a Testcontainers test checking only “a record appeared in the topic” without comparing payload/headers/schema against the contract is **not yet a strong contract test**.

### What Does “Broker Contract Test” Mean Precisely?

In practice, this phrase is sometimes used to mean either:

1. **Message contract test:** format and semantics of messages committed between producer and consumer—usually **brokerless**.
2. **Broker-backed contract verification:** executing that contract across real Kafka/RabbitMQ to confirm serializer, routing, key, and listener configurations.

Name the test type clearly in class names or CI reports so it is not confused with unit event tests or full end-to-end tests.

## 7. Creating a Transport DTO Independent of the Domain Model

Transport contract `OrderConfirmedV1` of the `messaging` module:

```java
// src/main/java/com/example/shop/messaging/OrderConfirmedV1.java
package com.example.shop.messaging;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderConfirmedV1(
        int schemaVersion,
        UUID eventId,
        UUID orderId,
        BigDecimal total,
        String currency,
        Instant occurredAt
) {
    public OrderConfirmedV1 {
        if (schemaVersion != 1) {
            throw new IllegalArgumentException("Only schema V1 is supported");
        }
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(total, "total");
        Objects.requireNonNull(occurredAt, "occurredAt");
        if (total.signum() <= 0
                || currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Invalid order payload");
        }
    }
}
```

Differences between the two event types:

| Domain Event `OrderConfirmed` | Wire DTO `OrderConfirmedV1` |
| --- | --- |
| Expresses business facts within modules | Serves communication between producer/consumer at boundaries |
| Evolves alongside the domain model | Requires versioning and compatibility management |
| Dispatched as a Java object over Spring's event bus | Serialized to bytes, then deserialized |
| May carry domain-convenient Java types | Should use only types supported by the wire contract |
| Does not need to know Kafka topics/headers | Tied to topics, keys, formats, versions/schemas |
| Tested via `Scenario` | Tested via fixtures/schemas/codecs and broker verification |

Never serialize JPA entities, lazy-loading proxies, or types from `ordering.internal` directly onto a broker when consumers do not need them. Doing so leaks internal schemas, increases coupling, and can violate module direction even while an isolated serialization test stays green.

## 8. Adapter Converting Domain Events into Wire Messages

Example outbound adapter inside the `messaging` module:

```java
// src/main/java/com/example/shop/messaging/internal/
// OrderConfirmedKafkaPublisher.java
package com.example.shop.messaging.internal;

import com.example.shop.messaging.OrderConfirmedV1;
import com.example.shop.ordering.OrderConfirmed;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.event.EventListener;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedKafkaPublisher {

    private final KafkaTemplate<String, OrderConfirmedV1> kafka;
    private final String topic;

    OrderConfirmedKafkaPublisher(
            KafkaTemplate<String, OrderConfirmedV1> kafka,
            @Value("${app.messaging.orders-topic}") String topic) {
        this.kafka = kafka;
        this.topic = topic;
    }

    @EventListener
    void on(OrderConfirmed event) {
        var wire = new OrderConfirmedV1(
                1,
                event.eventId(),
                event.orderId(),
                event.total(),
                event.currency(),
                event.occurredAt()
        );

        kafka.send(topic, event.orderId().toString(), wire);
    }
}
```

In this setup:

- `messaging → ordering` is a static dependency edge because the publisher uses `OrderConfirmed` from `ordering`'s API.
- The adapter maps data into `OrderConfirmedV1`, picking topic and key.
- `KafkaTemplate.send(...)` returns an asynchronous result; returning **does not mean the broker succeeded in receiving it**.
- Send errors, retries, publication registries, or outboxes need dedicated production policies.

A **mapping test** can prove the adapter constructs the right DTO, yet still checks neither JSON bytes nor deployed consumers.

## 9. Publisher Mapping Unit Tests: Necessary but Insufficient

A Mockito test inside the same `messaging.internal` package:

```java
// src/test/java/com/example/shop/messaging/internal/
// OrderConfirmedKafkaPublisherTests.java
package com.example.shop.messaging.internal;

import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import com.example.shop.messaging.OrderConfirmedV1;
import com.example.shop.ordering.OrderConfirmed;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.kafka.core.KafkaTemplate;

class OrderConfirmedKafkaPublisherTests {

    @Test
    void mapsEventToTransportMessageAndRoutingKey() {
        @SuppressWarnings("unchecked")
        KafkaTemplate<String, OrderConfirmedV1> kafka =
                mock(KafkaTemplate.class);

        var adapter = new OrderConfirmedKafkaPublisher(
                kafka, "orders.confirmed.v1"
        );
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        var total = new BigDecimal("125000.00");
        Instant time = Instant.parse("2026-01-15T08:30:00Z");

        adapter.on(new OrderConfirmed(
                eventId, orderId, total, "VND", time
        ));

        verify(kafka).send(
                eq("orders.confirmed.v1"),
                eq(orderId.toString()),
                argThat(wire ->
                        wire.schemaVersion() == 1
                                && wire.eventId().equals(eventId)
                                && wire.orderId().equals(orderId)
                                && wire.total().compareTo(total) == 0
                                && wire.currency().equals("VND")
                                && wire.occurredAt().equals(time))
        );
    }
}
```

**Valid conclusions:** the Java adapter maps fields accurately, targets the right topic/key, and passes the right DTO to the mocked `KafkaTemplate`.

**Invalid conclusions:** that Kafka's `JsonSerializer` produced valid JSON, a DLT is configured, Kafka received the record, the consumer can deserialize it, or the DB committed.

Because the tester invokes `adapter.on(...)` directly, this test also does not prove `@EventListener` is registered by Spring. Add a dedicated module/context test to verify wiring when configuration changes carry risk.

## 10. Golden Fixtures: A Standard Independent of Current Code

For wire V1, producer and consumer teams agree on a fixed sample JSON:

```json
{
  "schemaVersion": 1,
  "eventId": "11111111-1111-1111-1111-111111111111",
  "orderId": "22222222-2222-2222-2222-222222222222",
  "total": 125000.00,
  "currency": "VND",
  "occurredAt": "2026-01-15T08:30:00Z"
}
```

This is a **golden fixture** for contract verification. Explicit decisions captured here:

- `schemaVersion` is an integer, not a string.
- `eventId`/`orderId` are canonical UUID strings.
- `total` uses a decimal JSON number; consumers must read with suitable precision.
- `currency` is a string validated per contract.
- `occurredAt` is a UTC ISO-8601 string, not a local date string or epoch milliseconds.

Fixtures must be managed **independently of the running producer serializer**. If tests regenerate golden JSON from the latest class on every run, a breaking change updates both actual output and “expected”, turning the test falsely green.

To protect wire contracts, compare **JSON semantics and data types**; exact field order/whitespace need not match unless mandated by the contract. When text formatting, canonicalization, or digital signatures are part of the contract, comparison must be stricter.

## 11. Provider-Side Contract Testing with Jackson

In a project using Jackson 2, build a reference mapper:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

Example brokerless contract test:

```java
// src/test/java/com/example/shop/messaging/OrderWireContractTests.java
package com.example.shop.messaging;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderWireContractTests {

    private final ObjectMapper mapper = new ObjectMapper()
            .registerModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

    private static final String GOLDEN_V1 = """
        {
          "schemaVersion": 1,
          "eventId": "11111111-1111-1111-1111-111111111111",
          "orderId": "22222222-2222-2222-2222-222222222222",
          "total": 125000.00,
          "currency": "VND",
          "occurredAt": "2026-01-15T08:30:00Z"
        }
        """;

    @Test
    void producerOutputMatchesPublishedContract() throws Exception {
        var wire = new OrderConfirmedV1(
                1,
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                UUID.fromString("22222222-2222-2222-2222-222222222222"),
                new BigDecimal("125000.00"),
                "VND",
                Instant.parse("2026-01-15T08:30:00Z")
        );

        var actual = mapper.readTree(mapper.writeValueAsBytes(wire));
        var expected = mapper.readTree(GOLDEN_V1);

        assertThat(actual).isEqualTo(expected);
    }

    @Test
    void consumerCanReadPublishedV1Fixture() throws Exception {
        var parsed = mapper.readValue(
                GOLDEN_V1, OrderConfirmedV1.class
        );

        assertThat(parsed.schemaVersion()).isEqualTo(1);
        assertThat(parsed.total())
                .isEqualByComparingTo("125000.00");
        assertThat(parsed.orderId())
                .isEqualTo(UUID.fromString(
                        "22222222-2222-2222-2222-222222222222"));
        assertThat(parsed.occurredAt())
                .isEqualTo(Instant.parse("2026-01-15T08:30:00Z"));
    }
}
```

**Test scope:** a reference codec can produce and read V1 payloads against a fixed fixture, checking fields/values independently of Kafka.

**Limitation:** `new ObjectMapper()` inside a test may not match the mapper used by Spring Kafka's `JsonSerializer`/`JsonDeserializer` at runtime. If the app adds custom Jackson modules/naming strategies or upgrades libraries, test the **real configured codec** and broker integration below.

## 12. Why Same-Codec Round-Trips Easily Produce False Greens

The following test helps, yet is weak standing alone:

```java
byte[] bytes = mapper.writeValueAsBytes(wire);
var restored = mapper.readValue(bytes, OrderConfirmedV1.class);

assertThat(restored).isEqualTo(wire);
```

Suppose current producer and consumer simultaneously switch `occurredAt` from an ISO-8601 string to epoch milliseconds. Both sides in the test still understand each other so the round-trip passes, yet **older consumers** in production cannot read it.

Or the producer renames `total` to `amount`, the same-version consumer changes too, and the test stays green. An external service not yet upgraded will break.

**Published golden fixtures or consumer contracts** guard cross-version stability far better than pure round-trips. Multi-team systems should treat fixtures/schemas as **reviewed APIs**, not test files edited casually whenever code changes.

## 13. Consumer-Driven Contracts: Consumers Define Their Needs

From a **consumer-driven contract testing** perspective, the consumer states the minimal message it needs to execute business logic. For example, `billing` requires:

```text
When topic orders.confirmed.v1 receives an OrderConfirmedV1:
  - schemaVersion belongs to supported versions;
  - eventId and orderId are valid UUIDs;
  - total is a decimal > 0;
  - currency is valid;
  - occurredAt has the defined format;
  - key is orderId;
  - eventId is preserved across retries/replays.
```

The producer team must prove **emitted payloads** satisfy that contract. Ways to organize this:

- **Shared schemas/fixtures:** consumer and provider reference a version-controlled contract.
- **Contract broker/service:** consumer publishes expectations and provider verifies before releasing; e.g., workflows using Pact message contracts or Spring Cloud Contract where ecosystems fit.
- **Schema Registry:** producer/consumer verify compatibility of Avro/Protobuf/JSON Schema against defined rules.

The term **contract broker** in tools like Pact Broker refers to a **repository managing contract verifications**, not a **Kafka/RabbitMQ message broker**. Never confuse the two infrastructures simply because both contain the word *broker*.

**Benefit:** consumers do not need to run a full end-to-end stack to catch breaking schema changes. **Limitation:** verified contracts can still miss network, ACL, topic provisioning, or runtime listener issues; broker integration tests cover those.

## 14. Compatibility Is More Than “Valid JSON”

Common changes:

| Change | Could Event Tests Still Pass? | What Must Contract Tests Do? |
| --- | --- | --- |
| Rename `total` → `amount` in wire payload | Yes | Golden V1 or consumer expectations must catch it |
| Change `Instant` ISO string → epoch | Yes | Check format and time semantics |
| Change `BigDecimal` to `double` | Yes | Check precision, scale/units, and large values |
| Add optional field | Yes | Check whether old consumers accept unknown fields/defaults |
| Remove required field | Yes | Fixture/schema compatibility must fail |
| Change topic `orders.confirmed.v1` | Yes | Routing contract/broker test must fail unless migrated |
| Change Kafka key from `orderId` to random UUID | Yes | Producer mapping/broker key test must detect |
| Bump schema version without updating consumer | Yes | Consumer fixture/version test must fail |
| Alter business meaning of `total` | Yes | Verify semantic contract, not just field type |

In the example, `OrderConfirmedV1` **only supports `schemaVersion=1`**. To support V2, design per-version decoders/DTOs and test all published fixtures rather than silently altering V1 semantics.

**Backward compatibility** and **forward compatibility** mean different things; consider producer/consumer deployment order. For instance, a new consumer reading V1 does not mean an old consumer can read V2.

## 15. Negative Contracts: Syntactically Valid Data Is Not Enough

JSON can parse cleanly yet violate business rules:

```json
{
  "schemaVersion": 1,
  "eventId": "11111111-1111-1111-1111-111111111111",
  "orderId": "22222222-2222-2222-2222-222222222222",
  "total": -100,
  "currency": "",
  "occurredAt": "2026-01-15T08:30:00Z"
}
```

Because `OrderConfirmedV1`'s compact constructor enforces validation, constructing this object fails under the example's contract.

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void rejectsInvalidV1BusinessPayload() {
    String invalid = """
        {
          "schemaVersion": 1,
          "eventId": "11111111-1111-1111-1111-111111111111",
          "orderId": "22222222-2222-2222-2222-222222222222",
          "total": -100,
          "currency": "",
          "occurredAt": "2026-01-15T08:30:00Z"
        }
        """;

    assertThatThrownBy(() ->
            mapper.readValue(invalid, OrderConfirmedV1.class))
            .isInstanceOf(
                    com.fasterxml.jackson.databind.JsonMappingException.class
            );
}
```

Additional cases to test:

- Invalid UUID, `null`, or missing `orderId`.
- Unknown version, e.g., `schemaVersion=99`.
- Timestamp string unparseable as `Instant`.
- Total exceeding business precision/range, zero, or negative values.
- Unsupported currency.
- Unknown enum value, unknown field, or changed field type.
- Oversized payload, malformed JSON, or wrong content-type.

**Note:** the compact constructor only enforces constraints written inside it. To restrict currency scale, currency codes, or field lengths, add contract validation; tests do not conjure rules not yet implemented.

## 16. When Do Contract Tests Need Real Kafka or RabbitMQ?

Not every contract test needs a broker. However, **broker-backed contract verification** is very valuable when the contract covers **transport paths and metadata**:

- Topic is genuinely `orders.confirmed.v1` or an equivalent versioned destination.
- Kafka key is genuinely `orderId`.
- Serializer transmits the **right bytes** and JSON shape.
- Type headers, schema IDs, content types, or correlation IDs follow policy.
- Consumers in a real process subscribe and decode into the right DTO.
- Records route to the right queue/exchange when using RabbitMQ.
- Security/ACLs, partitioning, or group names do not drift due to config.

In this test style, the broker **is part of the test fixture**, not an end in itself. Assertions must still inspect the contract, not merely check “send threw no error”.

```mermaid
flowchart TD
    CONTRACT["Golden fixture / published schema"] --> UNIT["Brokerless contract test"]
    CONTRACT --> BROKER["Broker-backed contract verification"]
    UNIT --> FIELDS["Fields, types, decimals, timestamps, version"]
    BROKER --> TRANSPORT["Topic, key, raw bytes, headers, consumer serde"]
    TRANSPORT --> BIZ["Separate business integration test: DB commit"]
```

A broker test can use Testcontainers to create a production-like environment; it does not verify every field automatically if assertions only count records.

## 17. Configuring Spring Kafka for an Explicit Wire Contract

Example app using JSON payloads with Java class type headers disabled so consumers do not need to know provider class names:

```yaml
app:
  messaging:
    orders-topic: orders.confirmed.v1
    billing-group: billing-orders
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
        spring.json.value.default.type: com.example.shop.messaging.OrderConfirmedV1
        spring.json.trusted.packages: com.example.shop.messaging
```

Meaning:

1. The producer JSON serializer writes payloads without injecting Java type-name metadata per policy.
2. The consumer uses the **exact configured wire DTO** rather than relying on class names sent by the producer.
3. Trusted packages constrain which types can be deserialized.
4. Topic/group are parameterized so tests can use dedicated namespaces.
5. `auto-offset-reset: earliest` **does not reset a group with existing committed offsets**; integration tests need fresh/isolated group IDs.

**Version note:** examples use common Spring Kafka/Jackson setups from modern Spring Boot ecosystems. Some Spring Boot/Spring Modulith/serializer versions use different APIs and properties; align with your BOM and verify which consumer factory is active. If using Spring Cloud Stream or Spring Modulith's externalization extension, serializers/routing may be managed by another adapter/binder.

**Security:** never set `spring.json.trusted.packages: "*"` carelessly, especially when message sources are not fully trusted.

## 18. Consumer Adapters: Testing DTO Reception Differs from Testing Byte Decoding

Consumer in the `billing` module:

```java
// src/main/java/com/example/shop/billing/internal/
// OrderConfirmedKafkaConsumer.java
package com.example.shop.billing.internal;

import com.example.shop.messaging.OrderConfirmedV1;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedKafkaConsumer {

    private final BillingService billing;

    OrderConfirmedKafkaConsumer(BillingService billing) {
        this.billing = billing;
    }

    @KafkaListener(
        topics = "${app.messaging.orders-topic}",
        groupId = "${app.messaging.billing-group}"
    )
    void on(OrderConfirmedV1 wire) {
        billing.requestPayment(
                wire.eventId(),
                wire.orderId(),
                wire.total(),
                wire.currency()
        );
    }
}
```

Illustrative use case:

```java
// src/main/java/com/example/shop/billing/internal/BillingService.java
package com.example.shop.billing.internal;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class BillingService {

    void requestPayment(
            UUID eventId, UUID orderId,
            BigDecimal total, String currency) {
        // Production: validation, idempotency, transaction, persistence.
    }
}
```

A unit test calling `new OrderConfirmedKafkaConsumer(mockBilling).on(wire)` directly only tests **DTO → use-case mapping**. It never touches the Kafka listener container or JSON decoder.

A contract test using `ObjectMapper.readValue(...)` tests the decoder against fixtures, without proving the `@KafkaListener` subscribed.

A broker integration test can send an **independent JSON fixture** to the topic and observe `billing.requestPayment(...)`. Each layer complements the others; never lump them under “event test” and declare complete coverage.

## 19. Kafka Broker Tests: Using a Dedicated Observer to Inspect Raw Bytes

A producer-side broker test should:

1. Start a Kafka test broker and dedicated topic.
2. Create a test consumer in a **separate group** from the business consumer.
3. Use `ByteArrayDeserializer` for values to read **actual bytes**.
4. Wait for the consumer to receive partition assignments.
5. Call `orders.confirm(...)` to trigger the real domain event and adapter.
6. Poll the record matching `orderId`/`eventId` within a deadline.
7. Assert topic, key, `schemaVersion`, decimals, `Instant`, and headers if contracted.
8. Close the consumer after the test.

```mermaid
flowchart LR
    TEST["Test calls orders.confirm"] --> EVENT["OrderConfirmed event"]
    EVENT --> P["OrderConfirmedKafkaPublisher"]
    P --> K[("Kafka test broker")]
    K --> PROBE["Dedicated observer group"]
    PROBE --> JSON["ByteArrayDeserializer → JSON tree"]
    JSON --> ASSERT["Compare golden contract and key"]
    K --> LIVE["Separate billing listener group"]
```

**Never let the observer share the billing consumer group**, because Kafka divides partitions among members of one group. Two distinct groups keep independent progress and can both observe the same topic.

Per-class/run dedicated topics prevent picking up stale records, yet still filter by the test's `orderId`/`eventId` to prove the exact stimulus caused the record.

## 20. Broker Integration Skeleton with Kafka Testcontainers

Example placing the test in `billing.internal` so the package-private service can be mocked. The skeleton starts Kafka, configures fresh topic/group names, and creates the topic:

```java
// src/test/java/com/example/shop/billing/internal/
// WireContractKafkaIT.java
package com.example.shop.billing.internal;

import com.example.shop.ordering.OrderApplicationService;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Import;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;
import java.util.UUID;

@SpringBootTest
@Testcontainers
@Import(WireContractKafkaIT.TestTopics.class)
class WireContractKafkaIT {

    static final String TOPIC =
            "orders.confirmed.it." + UUID.randomUUID();
    static final String GROUP =
            "billing-it-" + UUID.randomUUID();

    @Container
    static final KafkaContainer KAFKA = new KafkaContainer(
            DockerImageName.parse("apache/kafka:3.8.0")
    );

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                KAFKA::getBootstrapServers);
        registry.add("app.messaging.orders-topic", () -> TOPIC);
        registry.add("app.messaging.billing-group", () -> GROUP);
    }

    @TestConfiguration
    static class TestTopics {
        @Bean
        NewTopic ordersTopic() {
            return TopicBuilder.name(TOPIC)
                    .partitions(1).replicas(1).build();
        }
    }

    @Autowired
    OrderApplicationService orders;

    @MockitoBean
    BillingService billing;

    // Tests with broker observer and fixtures in the next sections.
}
```

**Runtime prerequisites:** Spring Boot + Spring Kafka, JUnit Jupiter, Testcontainers Kafka/JUnit and Docker, JSON serde configured as in section 17, Spring Modulith if running module tests, and database dependencies if required by other Spring context paths. `@MockitoBean` fits Spring Framework 6.2+; on older generations, use the corresponding mock bean mechanism.

`KafkaContainer` and image versions must align with your Testcontainers/Kafka BOM. `@SpringBootTest` may bootstrap additional listeners in a real app; control their topics/groups so tests do not affect external environments.

`TestTopics` creates the topic on the connected Kafka broker when Spring Kafka admin is properly configured. This is an integration skeleton, not a substitute for the serializer/observer/timeout setup below.

## 21. Observing Raw JSON and Topic/Key in Broker Tests

Example **test body** using a dedicated byte-reading Kafka consumer (assuming inside `WireContractKafkaIT` with `ObjectMapper mapper` injected):

```java
@Test
void actualProducerHonorsWireContract() throws Exception {
    UUID orderId = UUID.randomUUID();
    BigDecimal amount = new BigDecimal("125000.00");

    Properties props = new Properties();
    props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            KAFKA.getBootstrapServers());
    props.put(ConsumerConfig.GROUP_ID_CONFIG,
            "probe-" + UUID.randomUUID());
    props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
    props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class);
    props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            ByteArrayDeserializer.class);

    try (var probe = new KafkaConsumer<String, byte[]>(props)) {
        probe.subscribe(List.of(TOPIC));

        // Poll and wait for partition assignment before the stimulus.
        long readyUntil = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(10);
        while (probe.assignment().isEmpty()
                && System.nanoTime() < readyUntil) {
            probe.poll(Duration.ofMillis(100));
        }
        assertThat(probe.assignment()).isNotEmpty();

        orders.confirm(orderId, amount, "VND");

        ConsumerRecord<String, byte[]> found = null;
        long until = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(15);

        while (found == null && System.nanoTime() < until) {
            for (var rec : probe.poll(Duration.ofMillis(200))) {
                var json = mapper.readTree(rec.value());
                if (orderId.toString().equals(
                        json.path("orderId").asText())) {
                    found = rec;
                    break;
                }
            }
        }

        assertThat(found).isNotNull();
        assertThat(found.topic()).isEqualTo(TOPIC);
        assertThat(found.key()).isEqualTo(orderId.toString());

        var json = mapper.readTree(found.value());
        assertThat(json.path("schemaVersion").asInt()).isEqualTo(1);
        assertThat(json.path("currency").asText()).isEqualTo("VND");
        assertThat(json.path("total").decimalValue())
                .isEqualByComparingTo(amount);
        assertThat(json.path("occurredAt").asText()).endsWith("Z");
    }
}
```

Additional imports for the test body:

```java
import static org.assertj.core.api.Assertions.assertThat;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.ByteArrayDeserializer;
import org.junit.jupiter.api.Test;
```

**Proven scope:** the app producer genuinely publishes a message onto Kafka with the right topic/key, and raw bytes contain the observed JSON fields.

**Points to tighten in production:** replace the `endsWith("Z")` timestamp check with explicit parsing/format assertions, verify all schemas/headers, and compare against the golden contract. The example uses fresh UUIDs from the use case so `eventId`/timestamp are dynamic; you can inject a `Clock` and event ID provider in tests to verify full golden fixtures.

An important point: `KafkaConsumer` is not thread-safe. The example polls readiness and polls records **both on the test thread**, rather than passing one consumer across multiple polling threads without synchronization.

## 22. Testing Consumers with Fixtures Passing Through a Real Broker

A producer-side test may read valid JSON while consumer-side settings are still broken. To test the receiving side, **do not invoke the domain producer**: send a published raw JSON fixture and wait for the listener to invoke the use case.

Example test body:

```java
@Test
void publishedV1JsonCanReachBillingConsumer() throws Exception {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    String fixture = """
        {
          "schemaVersion": 1,
          "eventId": "%s",
          "orderId": "%s",
          "total": 125000.00,
          "currency": "VND",
          "occurredAt": "2026-01-15T08:30:00Z"
        }
        """.formatted(eventId, orderId);

    // rawProducer must use StringSerializer for both key and value.
    rawProducer.send(
            TOPIC, orderId.toString(), fixture
    ).get(10, TimeUnit.SECONDS);

    verify(billing, timeout(15000)).requestPayment(
            eq(eventId),
            eq(orderId),
            argThat(total ->
                    total.compareTo(new BigDecimal("125000.00")) == 0),
            eq("VND")
    );
}
```

This is an **illustrative test body**: `rawProducer` is a `KafkaTemplate<String, String>` or test Kafka producer configured **separately** with `StringSerializer`, not the publisher's `KafkaTemplate<String, OrderConfirmedV1>` bean. Mockito imports need `verify`, `timeout`, `eq`, and `argThat`. Listener, topic, broker, JSON deserializer, and `@MockitoBean BillingService` must be bootstrapped as in the previous section.

**What the test proves:** a contract-compliant JSON message, constructed by the test **independently of the provider's mapper**, travels through the broker to the listener and maps accurately into the use case.

**What the test does not prove:** that the billing database committed, because `BillingService` is mocked. To verify durable side effects, use the real service/repository and DB integration tests.

## 23. Message Contracts Do Not Live Only in the JSON Body

A Kafka record includes **topic, partition, key, value, headers, and timestamp**. When designing a contract, specify which parts are committed and test each part at the right level.

For example, if the consumer requires a `schema-version` header:

```java
import java.nio.charset.StandardCharsets;
import org.apache.kafka.clients.producer.ProducerRecord;

var record = new ProducerRecord<String, OrderConfirmedV1>(
        topic,
        orderId.toString(),
        wire
);
record.headers().add(
        "schema-version",
        "1".getBytes(StandardCharsets.UTF_8)
);
kafka.send(record);
```

This is a **publisher variant**, not an existing header in section 8's `OrderConfirmedKafkaPublisher` implementation. Only assert headers when the real system **actually writes** headers per contract.

In broker contract tests you can verify:

- `record.key().equals(orderId.toString())`.
- The `schema-version` header and decoding its `byte[]` under the agreed encoding.
- Topic/versioned destination.
- Records with the same `orderId` land on the expected partition when ordering is part of the contract.
- The producer **does not depend** on Java class type headers when an independent schema was chosen.
- Messages contain no tokens, card data, or internal entities.

**Never assume a consumer can infer the schema from the JSON payload if the version/schema ID sits in a separate header.** Every contract element must be documented and tested consistently.

## 24. Serialization Failures Differ from Business Failures

A Kafka message can be syntactically invalid JSON:

```text
{"schemaVersion":1,"eventId":
```

Failures can happen **before** `OrderConfirmedKafkaConsumer.on(...)` receives an object. Calling the listener manually in a unit test never catches this deserializer error.

With Spring Kafka, you can configure `ErrorHandlingDeserializer`:

```yaml
spring:
  kafka:
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      properties:
        spring.deserializer.value.delegate.class: org.springframework.kafka.support.serializer.JsonDeserializer
        spring.json.use.type.headers: false
        spring.json.value.default.type: com.example.shop.messaging.OrderConfirmedV1
        spring.json.trusted.packages: com.example.shop.messaging
```

To verify error paths:

1. **Contract/codec negative tests:** `readValue(...)` rejects malformed bytes or unsupported versions.
2. **Broker error-handling tests:** send malformed raw bytes and inspect the error handler, retry/quarantine/DLT.
3. **Business negative tests:** schema-valid JSON violating business rules; listener/use case or DTO validation rejects it.
4. **Recovery tests:** when a DLT is used, assert the real record in the DLT, original topic/partition, error metadata, and preserved payload.

**Do not assume `ErrorHandlingDeserializer` creates a DLT automatically.** You need a `CommonErrorHandler`, recoverer, producer serializer supporting raw bytes from deserialization failures, topic, and proper commit/ack policy. Those belong to **runtime integration**, not guaranteed by golden fixture tests alone.

## 25. Event Publication Transactions Lie Outside the Wire Contract's Scope

If `ordering` emits `OrderConfirmed` before the order-saving transaction commits, the adapter may send the message before the transaction rolls back.

```mermaid
sequenceDiagram
    participant Order as Ordering transaction
    participant DB as Database
    participant Event as Spring event listener
    participant Kafka as Kafka
    Order->>DB: Save order (uncommitted)
    Order->>Event: Publish OrderConfirmed
    Event->>Kafka: Externalize payload
    Kafka-->>Event: Broker accepted
    Order->>DB: Rollback
    Note over DB,Kafka: Message exists even though order rolled back
```

The JSON contract test **stays green**: the payload can be 100% schema-valid even when emitted at the wrong time. The `Scenario.stimulate(...)` event test can also pass because the event was emitted.

To verify business consistency, write transaction tests:

- On successful order commit, the publication is created or sent per design.
- On rollback, a cancelled business fact is not externalized if that is policy.
- On broker errors after DB commit, appropriate logging/retry/publication recovery exists.
- When the same event is re-emitted, the consumer is idempotent by `eventId`.

`@TransactionalEventListener(AFTER_COMMIT)` shifts listener timing yet **does not atomically commit DB and Kafka**. Options such as an outbox or Spring Modulith's event publication registry/recovery must be verified per version/config and dedicated fault tests.

**Never use “contract test passed” to infer transactional correctness.** Contracts only state **which messages are understood**, not **when you are allowed to emit them**.

## 26. Module Boundary Verification Remains a Separate Test

From the example's code:

- `messaging.internal.OrderConfirmedKafkaPublisher` references `ordering.OrderConfirmed` → Java edge **`messaging → ordering`**.
- `billing.internal.OrderConfirmedKafkaConsumer` references `messaging.OrderConfirmedV1` → Java edge **`billing → messaging`**.
- There is no reason for `billing` to import `ordering.internal.OrderRepository` directly.
- Kafka topic/group values are runtime config and **do not create** direct Java dependencies between `ordering` and `billing`.

Structural test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks static rules recognized by Spring Modulith: dependency cycles, access to unexposed APIs, and `allowedDependencies` when configured.

**It does not serialize messages**, validate V1 schemas, topics, partitions, or offsets. Conversely, a consumer receiving valid JSON could still belong to a module violating architecture by accessing another module's internal package.

Therefore, architecture verification is a **parallel gate**, not a “stronger version” of event tests or contract tests.

## 27. Decision Matrix: When to Use Which Test Type?

| Change / Requirement | Event Test | Contract Test | Broker Integration | Business / Architecture |
| --- | --- | --- | --- | --- |
| Does use case emit `OrderConfirmed`? | **Primary** | Not required | Unnecessary for this question | `@ApplicationModuleTest` |
| Is `OrderConfirmed` → DTO mapping right? | Can assist | Adapter unit + payload | When runtime serde risk exists | Does not replace DB |
| Rename `total` field | May stay green | **Golden fixture/schema** | Verify real bytes when needed | Compatibility regression |
| Change `Instant` ISO → epoch | May stay green | **Time contract test** | Verify JSON bytes | Outside `verify()` |
| Change Kafka topic/key | Insufficient | Routing contract | **Mandatory if tied to runtime config** | Ordering/partition tests |
| Can consumer deserialize JSON? | Insufficient | Fixture decoder | **Broker → consumer** | Separate use case |
| Is listener business logic right? | If internal app event | Does not prove | Can mock service for isolation | DB test when persistence needed |
| Does producer send after commit? | Event test insufficient | JSON stays valid | Publication/fault integration | **Transaction test** |
| Retries, DLT, duplicates, acks? | Insufficient | Codec errors help | **Error/recovery integration** | DB idempotency |
| Change package/`allowedDependencies` | Not the goal | Not the goal | May still pass | **`ApplicationModules.verify()`** |
| Is old data still compatible? | No | **Versioned consumer contract** | Broker compatibility if integrated | Deployment strategy |
| Does CI run the tests? | Needs report | Needs report | Needs report | Required checks |

Read the matrix by **what must be protected**, not “every change runs one giant end-to-end test”. With only one long test from REST to database, failures make it hard to tell whether the bug lies in the use case, schema, producer, broker, or consumer.

## 28. Common Cases That Cause False-Green Tests

| Weak Test | Why Conclusion Is Invalid | Replace With |
| --- | --- | --- |
| Publish `OrderConfirmed` and wait for `OrderConfirmed` | May only see self-published input | `Scenario.stimulate` calling use case or waiting for **outcome** event |
| Mockito verify `kafka.send(...)` | No serialization or network | Mapping unit + broker raw-byte observer |
| Same-mapper round-trip | Producer and consumer can drift together | Golden fixtures / consumer-driven contracts |
| Assert broker has any record | Old records or other tests pass it falsely | Dedicated topic/group + `eventId`/`orderId` |
| Check only that JSON parses | Skips fields/versions/meaning | Schema, validation, and business semantics |
| Broker consumer shares app's group | Partition contention, random timeouts | Dedicated observer group |
| Send fixture built by provider's own serializer | Not truly independent | Fixed raw JSON byte fixtures |
| Mock consumer service was invoked | Does not prove DB commit | DB integration with real service |
| `Thread.sleep(500)` then assert | No completion signal | Awaitility / `Scenario` with deadline |
| Test V2 schema while deleting V1 fixture | Drops regression compatibility | Keep fixtures for all supported versions |
| Run only `verify()` | Does not inspect payloads | Architecture + contract + integration |
| `*IT` broker test not discovered by runner | Pipeline green while test never ran | Configure Maven Failsafe/Gradle task and inspect reports |

A helpful check during reviews: **if you intentionally rename `total` or use the wrong Kafka key, which test must turn red?** If no test fails, that boundary is not genuinely protected.

## 29. Organizing CI Quality Gates by Cost and Risk

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Fail"| BLOCK["Required check red"]
    ARCH -->|"Pass"| EVENT["ApplicationModuleTest + Scenario"]
    EVENT -->|"Fail"| BLOCK
    EVENT -->|"Pass"| CONTRACT["Golden fixture / provider-consumer contract"]
    CONTRACT -->|"Fail"| BLOCK
    CONTRACT -->|"Pass"| BROKER["Kafka/RabbitMQ broker integration"]
    BROKER -->|"Fail"| BLOCK
    BROKER -->|"Pass"| DB["DB/transaction/idempotency tests"]
    DB -->|"Fail"| BLOCK
    DB -->|"Pass"| READY["Required checks passed"]
```

Example build commands depending on the project:

```bash
# Maven unit, module, contract tests configured under Surefire
./mvnw test

# Maven verify if Failsafe/integration tests are declared
./mvnw verify

# Declared Gradle verification tasks
./gradlew test
./gradlew check
```

**Do not assume** `*IT` classes run during `mvn test`: Maven Surefire and Failsafe have different patterns and lifecycles. Likewise, `./gradlew check` only runs verification tasks linked in the project.

A reliable quality gate requires:

- Golden fixtures/schemas version-controlled and reviewed with consumers when changed.
- Fast event/module tests for quick feedback.
- Broker tests running with Docker/Testcontainers, dedicated topics and groups, and conditional readiness.
- Database tests running with isolated schemas/transactions and data.
- Failures/timeouts failing the job, never `@Disabled` or `continue-on-error: true`.
- Required checks in branch protection/rulesets blocking merges on failure.
- Logs and JUnit reports confirming **the tests actually executed**, not just pretty pipeline names.

If contracts are distributed via a contract management system, provider CI must verify contracts **for all currently supported consumers**, rather than checking only the latest schema.

## 30. Self-Check Exercises

**Question 1.** `@ApplicationModuleTest` sees `OrderConfirmed` emitted by the use case. Is that enough to prove Kafka payloads have the right format?

**Answer:** No. Event tests primarily verify Spring application event behavior. Contract/codec tests and broker verification are needed to check runtime serializers.

**Question 2.** Producer and consumer share the latest `OrderConfirmedV1` class; JSON round-tripping passes. Are older consumer versions guaranteed to read it?

**Answer:** No. Independent fixture/schema compatibility tests across supported versions are required.

**Question 3.** Golden JSON tests pass, yet `@KafkaListener` subscribes to the wrong topic. Which test layer must catch this?

**Answer:** Broker integration or routing/listener configuration tests; pure JSON contract tests do not check real subscriptions.

**Question 4.** A mocked `KafkaTemplate` receives the right DTO, yet runtime sends JSON timestamps as numbers instead of ISO strings. Which test should turn red?

**Answer:** The golden serialization contract test or broker raw-byte test exercising the real serializer.

**Question 5.** The broker returns a producer acknowledgment. Does it prove the consumer created the payment record?

**Answer:** No. Wait for the consumer business effect and database commit via integration tests with the real service.

**Question 6.** How does a consumer-driven contract differ from a producer unit test?

**Answer:** A consumer-driven contract states what the **consumer** needs from the message, which the provider must verify. Producer unit tests only test provider logic in isolation, without guarding consumer expectations.

**Question 7.** You change the Kafka key from `orderId` to a random UUID. The JSON body stays valid. Can the contract break?

**Answer:** Yes, if keys guarantee partitioning/ordering or correlation. Verify keys in broker/routing contract tests.

**Question 8.** JSON is corrupted before the listener is called; will a unit test calling `listener.on(wire)` directly catch it?

**Answer:** No. Negative codec tests or broker tests covering the deserializer/error handler/DLT are needed.

**Question 9.** Why should you not immediately update a golden fixture whenever renaming a field turns the test red, treating it as a harmless refactor?

**Answer:** The fixture represents a contract with deployed consumers; changing it can be a breaking change. Review compatibility/migration and check supported consumers.

**Question 10.** `ApplicationModules.verify()` passes, yet a module still sends incompatible messages. Is there a contradiction?

**Answer:** No. `verify()` checks static dependencies, not wire bytes or runtime schemas.

**Question 11.** Both event tests and contract tests pass. Why are broker integration tests still needed when using Kafka?

**Answer:** Runtime serializers, topics, keys, headers, consumer groups, subscriptions, and deserializers can still be misconfigured even when event logic and reference schemas are right.

**Question 12.** A broker contract test reads raw records cleanly while `BillingService` is mocked. Have DB transactions been proven?

**Answer:** Not yet. It only proves transport/dispatch. Database integration tests with the real service are required.

**Question 13.** In Pact, is the “contract broker” a Kafka broker?

**Answer:** No. A contract broker manages and shares contract verifications; Kafka/RabbitMQ are message brokers transporting actual messages.

**Question 14.** A test waits for an output event using `Thread.sleep(200)`. How should you improve it?

**Answer:** Use `Scenario.andWaitForEventOfType(...)` or Awaitility with a deadline and correlation ID; never guess processing time.

## 31. Pre-Merge Checklist

- **Event behavior:** real use cases emit events under the right business conditions; listeners are tested via independent reactions/outputs.
- **Contract ownership:** clear who owns schemas, which consumers depend on them, and which versions remain supported.
- **Wire format:** fields, types, amount precision, timestamps, currencies, nullability, and versions are tested.
- **Golden fixtures:** store fixtures independent of the current serializer; never regenerate expected output from new code.
- **Provider mapping:** unit tests ensure `eventId`/`orderId`/`total`/`currency`/time are never dropped or altered.
- **Routing:** topic/exchange, Kafka key, and headers match when part of the contract.
- **Runtime serde:** broker tests use real producer/consumer factories; include raw-byte observers when independent verification is needed.
- **Consumer compatibility:** V1/V2 fixtures read per policy; unknown fields and unsupported versions have tests.
- **Error paths:** malformed bytes, deserialization failures, and retry/quarantine/DLT match the real error handler.
- **Business effects:** DB commits, acks, transactions, and idempotency are verified separately when needed.
- **Module boundaries:** `ApplicationModules.verify()` and `allowedDependencies` protect packages/APIs.
- **Module behavior:** `@ApplicationModuleTest`/`Scenario` protects application events, never confused with Kafka tests.
- **Isolation:** dedicated topics/groups/DBs/correlation IDs; observers never compete in the app's group.
- **CI:** tests are discovered and genuinely executed; failures/timeouts turn required checks red.

**Key takeaway:** **Event tests** answer “does module behavior emit and handle events properly?”, **contract tests** answer “do published messages have the right shape, semantics, and compatibility?”, and **broker integration tests** answer “do Kafka/RabbitMQ transport and serializer/listener configurations truly obey the contract?”. Run each test at its exact boundary, use independent golden fixtures and consumer expectations, and combine `ApplicationModules.verify()`, `@ApplicationModuleTest`, database/integration tests, and CI quality gates to prevent both architectural errors and cross-version messaging bugs.
