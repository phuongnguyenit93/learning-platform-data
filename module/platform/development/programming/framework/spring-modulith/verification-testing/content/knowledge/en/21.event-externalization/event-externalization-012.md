# Testing consumers with contract fixtures

A Spring Modulith producer externalizes `OrderAcceptedV1` to Kafka. The `fulfillment` consumer is deployed independently and must process that record. A test that directly constructs `new OrderAcceptedV1(...)` and calls a service may pass while still missing **wire contract** bugs: mismatched field names, wrong timestamp formats, missing version headers, changed serializers, or a message containing a new field that causes the consumer to reject it.

A **contract fixture** is a sample message locked to an integration contract—typically in JSON, binary Avro/Protobuf with a schema, or a pair of payload and metadata. **Testing consumers with contract fixtures** means feeding that exact representation through the consumer's decoding/dispatch path and verifying **the data is understood accurately, business logic is invoked properly, and invalid messages are handled in a controlled way**.

This lesson sits in the **Externalization** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module emphasizes `ApplicationModules.verify()`, dependency rules, `@ApplicationModuleTest`, event, database, and integration testing, paired with CI quality gates to prevent regressions. The scope here focuses on **testing consumers with versioned, provenance-tracked fixtures**, without repeating producer registry, retry, or idempotency implementation details.

## 1. Completion criteria for a consumer contract test

For topic `orders.accepted.v1`, the consumer must answer:

| Question | Evidence |
| --- | --- |
| Can it read the published v1 payload? | Parses v1 fixture into DTO with exact values |
| What if a required field is missing? | Rejects before executing any side effects |
| What if a new optional field appears? | Handles per agreed compatibility policy |
| What if event type/version is unsupported? | Rejects or routes to another handler; never misinterprets |
| Does the consumer read Kafka headers/keys properly? | Dispatch test with `ConsumerRecord` and broker test |
| Does the handler invoke the right business logic? | Asserts calls/side effects match fixture data |
| Do deserialization/validation errors get ACKed as processed? | Verify listener/error handler with integration tests |

**Contract tests do not by themselves prove the broker delivered messages per SLA or that the consumer prevents duplicate processing.** Those are separate invariants covered by additional integration tests when needed; the primary focus first is **whether published messages are still understood correctly by the consumer**.

## 2. Producer and consumer must agree on the *wire contract*

Suppose the producer defines:

```java
// Producer: com.example.shop.orders.OrderAcceptedV1
@Externalized("orders.accepted.v1")
public record OrderAcceptedV1(
        UUID eventId,
        UUID orderId,
        long totalMinorUnits,
        String currency,
        Instant occurredAt
) {}
```

This is an abbreviated code example; Java imports and `org.springframework.modulith.events.Externalized` must be declared in the producer project.

The **out-of-JVM contract** is defined specifically as follows:

| Component | Example v1 contract |
| --- | --- |
| Topic | `orders.accepted.v1` |
| `eventType` header | UTF-8 string `orders.accepted.v1` |
| Key | `orderId` as UUID string, **if the adapter is configured that way** |
| Value | UTF-8 JSON object |
| Required fields | `eventId`, `orderId`, `totalMinorUnits`, `currency`, `occurredAt` |
| `totalMinorUnits` | Positive integer, never floating point |
| `currency` | A currency code supported by the consumer, e.g., `VND` |
| `occurredAt` | RFC 3339/ISO-8601 timestamp with offset, convertible to `Instant` |
| Compatibility | Within v1, consumer allows **optional additive fields**, yet forbids missing or changed-meaning required fields |

These conventions are an **illustrative contract**, not defaults of Spring Modulith/Kafka adapters. For instance, `@Externalized` alone **does not guarantee the Kafka key is `orderId` or that an `eventType` header exists**. Fixtures and tests must originate from the **actual producer configuration**.

```mermaid
flowchart LR
    P["Spring Modulith producer"] --> W["Kafka record<br/>key, headers, value"]
    W --> F["Approved contract fixture"]
    F --> D["Consumer decoder"]
    D --> V["Validation"]
    V --> H["Business handler"]
    H --> A["Assertion"]
```

Never replace `W` by instantiating the consumer DTO directly: a Java DTO with matching field names does not prove the real producer emits the matching JSON/headers.

## 3. Organizing versioned, provenance-tracked fixtures

In the **consumer project**, you can organize:

```text
src/test/resources/contracts/orders/
├── accepted-v1.valid.json
├── accepted-v1.additive.json
├── accepted-v1.missing-event-id.json
├── accepted-v1.invalid-amount.json
├── accepted-v1.renamed-field.json
└── accepted-v1.malformed.json

src/test/java/com/example/fulfillment/
├── OrderAcceptedWireDecoderTest.java
├── OrderAcceptedConsumerTest.java
└── OrderAcceptedKafkaIT.java
```

**The paths above are an example structure for learners.** This Markdown lesson presents **fixture contents and test code only**, without creating extra files in the learning-material repository.

Fixtures should be:

1. **Exported from serialized producer messages** or verified by producer contract tests; never guessed.
2. Stored in version control with clear version/intent names.
3. Reviewed by both producer and consumer owners when contracts change.
4. Retained for older supported versions to catch breaking changes.
5. Free of real user data, secrets, tokens, or unnecessary PII.

Hand-authored fixtures remain useful for negative tests, yet **golden fixtures** need proof they genuinely represent messages the producer can emit.

## 4. Valid v1 fixture: verbatim JSON payload

Expected content of `accepted-v1.valid.json`:

```json
{
  "eventId": "de528cbe-c045-4ec9-8ae4-2471ff858a11",
  "orderId": "63dc31a5-2a8d-4abc-88c8-c7d85aae8abc",
  "totalMinorUnits": 125000,
  "currency": "VND",
  "occurredAt": "2026-11-26T03:00:00Z"
}
```

This payload is the **message value**, not the entire `ConsumerRecord`. In Kafka, topic, key, and headers are stored separately. For complete tests, verify both **value fixtures and metadata fixtures**:

```text
topic     = orders.accepted.v1
key       = 63dc31a5-2a8d-4abc-88c8-c7d85aae8abc
header    = eventType: orders.accepted.v1 (UTF-8 bytes)
value     = bytes of accepted-v1.valid.json (UTF-8)
```

Do not stuff fake metadata inside JSON and assume the broker automatically promotes it into keys/headers. The test harness must construct records matching the real transport format.

## 5. Evolving fixture within v1: adding an optional field

Suppose the producer begins adding `salesChannel` while keeping v1 fields and semantics intact:

```json
{
  "eventId": "de528cbe-c045-4ec9-8ae4-2471ff858a11",
  "orderId": "63dc31a5-2a8d-4abc-88c8-c7d85aae8abc",
  "totalMinorUnits": 125000,
  "currency": "VND",
  "occurredAt": "2026-11-26T03:00:00Z",
  "salesChannel": "WEB"
}
```

This is `accepted-v1.additive.json`. The example's policy: consumer v1 **ignores unfamiliar fields** while processing required ones. This is a **declared compatibility choice**, not a universal default across all systems.

If a contract enforces strict schemas rejecting any unknown field, the proper test will **reject the additive fixture**, and the producer must coordinate a version bump. What matters is **matching tests to real policy**, never forcing `ignoreUnknown=true` unconditionally for every domain.

**Never equate adding fields with harmless changes:** an added field can expose PII or alter data meaning. Producers still need to review new fields and published contracts even when consumers can ignore them.

## 6. Negative fixture suite: intentional and with expected outcomes

### 6.1. Missing `eventId`

`accepted-v1.missing-event-id.json`:

```json
{
  "orderId": "63dc31a5-2a8d-4abc-88c8-c7d85aae8abc",
  "totalMinorUnits": 125000,
  "currency": "VND",
  "occurredAt": "2026-11-26T03:00:00Z"
}
```

**Expected:** deserialization may construct the Java record with `eventId=null` depending on Jackson config; **validation must reject it**. Do not rely on assuming every Jackson version throws on missing record components.

### 6.2. Invalid amount

`accepted-v1.invalid-amount.json`:

```json
{
  "eventId": "de528cbe-c045-4ec9-8ae4-2471ff858a11",
  "orderId": "63dc31a5-2a8d-4abc-88c8-c7d85aae8abc",
  "totalMinorUnits": -10,
  "currency": "VND",
  "occurredAt": "2026-11-26T03:00:00Z"
}
```

**Expected:** parsing may succeed, yet **business input validation** rejects before triggering any fulfillment action.

### 6.3. Renamed required field

`accepted-v1.renamed-field.json`:

```json
{
  "eventId": "de528cbe-c045-4ec9-8ae4-2471ff858a11",
  "orderId": "63dc31a5-2a8d-4abc-88c8-c7d85aae8abc",
  "amountMinorUnits": 125000,
  "currency": "VND",
  "occurredAt": "2026-11-26T03:00:00Z"
}
```

**Expected:** `totalMinorUnits` is missing. With Java primitive `long`, a parser config may default it to `0`. Validation `totalMinorUnits > 0` must catch this instead of silently creating a 0-VND shipment order.

### 6.4. Malformed JSON syntax

`accepted-v1.malformed.json` (intentionally invalid):

```text
{"eventId": "de528cbe-c045-4ec9-8ae4-2471ff858a11",
 "orderId": "63dc31a5-2a8d-4abc-88c8-c7d85aae8abc",
```

**Expected:** parse error; domain handler is never invoked. The consumer error handler must decide retry/quarantine/DLT per policy; **never ACK as successfully processed** just because the test parser threw an exception.

## 7. Consumer DTOs do not depend on producer Java classes

In the fulfillment application, the contract is defined independently:

```java
// com/example/fulfillment/contracts/OrderAcceptedV1.java
package com.example.fulfillment.contracts;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.time.Instant;
import java.util.UUID;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderAcceptedV1(
        UUID eventId,
        UUID orderId,
        long totalMinorUnits,
        String currency,
        Instant occurredAt
) {}
```

`@JsonIgnoreProperties(ignoreUnknown = true)` expresses the **example's compatibility policy**, permitting additive fields **only within the approved event type/version**. It does not make a v2 message compatible, check non-negativity, or authenticate event sources.

Never import `com.example.shop.orders.internal.OrderEntity` from the producer. Two applications communicate over the **wire contract**; if a shared contract library is used, it must have clear versioning and leak no internal models.

## 8. Decoder: verify event type first, data second

A small decoder allows testing decoupled from the broker:

```java
// com/example/fulfillment/OrderAcceptedWireDecoder.java
package com.example.fulfillment;

import com.example.fulfillment.contracts.OrderAcceptedV1;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Objects;
import org.springframework.stereotype.Component;

@Component
public final class OrderAcceptedWireDecoder {

    public static final String EVENT_TYPE = "orders.accepted.v1";
    private final ObjectMapper mapper;

    public OrderAcceptedWireDecoder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public OrderAcceptedV1 decode(String payload, String eventType) {
        if (!EVENT_TYPE.equals(eventType)) {
            throw new IllegalArgumentException(
                    "Unsupported external event type");
        }
        Objects.requireNonNull(payload, "payload");

        final OrderAcceptedV1 event;
        try {
            event = mapper.readValue(payload, OrderAcceptedV1.class);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(
                    "Malformed OrderAcceptedV1 payload", ex);
        }

        if (event == null
                || event.eventId() == null
                || event.orderId() == null
                || event.occurredAt() == null
                || event.totalMinorUnits() <= 0
                || !"VND".equals(event.currency())) {
            throw new IllegalArgumentException(
                    "Invalid OrderAcceptedV1 contract");
        }
        return event;
    }
}
```

**Verification points:**

- Unknown `eventType` is rejected **before** decoding as the wrong event type.
- Parsing and validation are **two distinct steps**: syntactically valid JSON can still violate the business contract.
- Error messages do not print entire payloads or personal fields.
- `ObjectMapper` must be configured with `JavaTimeModule` to read `Instant`, as Spring Boot normally does when Jackson's Java Time module is present; in tests we configure it explicitly.

If events use CloudEvents, Avro, or Protobuf, replace the decoder with an implementation for that exact format; **never force binary payloads into JSON strings** just to reuse the test pattern here.

## 9. Testing the parser with real fixtures instead of constructing DTOs

JUnit 5 test reading files verbatim from `src/test/resources`:

```java
// com/example/fulfillment/OrderAcceptedWireDecoderTest.java
package com.example.fulfillment;

import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderAcceptedWireDecoderTest {

    private final OrderAcceptedWireDecoder decoder =
            new OrderAcceptedWireDecoder(
                    new ObjectMapper().registerModule(new JavaTimeModule()));

    private String fixture(String name) throws Exception {
        String path = "/contracts/orders/" + name;
        try (var input = getClass().getResourceAsStream(path)) {
            assertNotNull(input, "Missing fixture: " + path);
            return new String(
                    input.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    @Test
    void readsApprovedV1WirePayload() throws Exception {
        var event = decoder.decode(
                fixture("accepted-v1.valid.json"),
                OrderAcceptedWireDecoder.EVENT_TYPE);

        assertEquals(
                UUID.fromString("de528cbe-c045-4ec9-8ae4-2471ff858a11"),
                event.eventId());
        assertEquals(
                UUID.fromString("63dc31a5-2a8d-4abc-88c8-c7d85aae8abc"),
                event.orderId());
        assertEquals(125000L, event.totalMinorUnits());
        assertEquals("VND", event.currency());
        assertEquals(
                Instant.parse("2026-11-26T03:00:00Z"),
                event.occurredAt());
    }

    @Test
    void acceptsAdditiveOptionalFieldWithinV1() throws Exception {
        var event = decoder.decode(
                fixture("accepted-v1.additive.json"),
                OrderAcceptedWireDecoder.EVENT_TYPE);

        assertEquals(125000L, event.totalMinorUnits());
        assertNotNull(event.orderId());
    }
}
```

This is an example **ready to adapt into a consumer project** after creating the fixtures from sections 4–6 and adding JUnit/Jackson dependencies. `getResourceAsStream` requires exact classpath paths; missing files fail loudly rather than falling back to hide bugs.

**Never construct a Java DTO in a test and serialize it as your only test input.** When the test shares the same consumer model and serializer, both can suffer the exact same field-rename bug and tests stay green. Fixtures locked **independently from the producer contract** catch drift.

## 10. Negative tests: parse failures must be caught

Inside the same `OrderAcceptedWireDecoderTest` class, add:

```java
@Test
void rejectsBrokenContractFixtures() throws Exception {
    for (String name : java.util.List.of(
            "accepted-v1.missing-event-id.json",
            "accepted-v1.invalid-amount.json",
            "accepted-v1.renamed-field.json",
            "accepted-v1.malformed.json")) {

        String payload = fixture(name);
        assertThrows(IllegalArgumentException.class, () ->
                decoder.decode(
                        payload,
                        OrderAcceptedWireDecoder.EVENT_TYPE),
                "Expected rejection for " + name);
    }
}

@Test
void rejectsDifferentEventTypeEvenIfPayloadLooksCompatible()
        throws Exception {
    String payload = fixture("accepted-v1.valid.json");

    var error = assertThrows(IllegalArgumentException.class,
            () -> decoder.decode(
                    payload, "orders.accepted.v2"));

    assertEquals(
            "Unsupported external event type",
            error.getMessage());
}

@Test
void rejectsAbsentEventTypeHeader() throws Exception {
    assertThrows(IllegalArgumentException.class,
            () -> decoder.decode(
                    fixture("accepted-v1.valid.json"), null));
}
```

All of these tests **use wire data from fixtures**, never constructing DTOs via constructors. They catch three classes of bugs:

- Unparseable JSON.
- Parseable JSON that violates **semantic validation**.
- Payloads shaped like v1 yet carrying a **different message type/version**.

**Why not just assert `ObjectMapper.readValue(...)` throws?** Errors such as missing `eventId` or missing `long` fields can be defaulted by Jackson to `null`/`0` depending on config. If the consumer only parses without validating, tests produce false passes.

### What extra steps if a strict schema is required?

This example uses `@JsonIgnoreProperties(ignoreUnknown = true)` and therefore intentionally accepts `salesChannel`. If the producer must send an exact field set and the consumer wants to **forbid type coercion** (e.g., string `"125000"` coerced to `long`), add schema validation or version-appropriate Jackson coercion configuration. **Never infer from Java types alone that every mistyped JSON scalar is rejected.**

## 11. Test all the way to consumer behavior, don't stop at the decoder

The consumer must turn the contract into action. Use a small business-processing interface to test the invocation:

```java
// com/example/fulfillment/FulfillmentPort.java
package com.example.fulfillment;

import java.util.UUID;

public interface FulfillmentPort {
    void schedule(
            UUID orderId, UUID eventId,
            long totalMinorUnits, String currency);
}
```

```java
// com/example/fulfillment/OrderAcceptedConsumer.java
package com.example.fulfillment;

import org.springframework.stereotype.Service;

@Service
public class OrderAcceptedConsumer {

    private final OrderAcceptedWireDecoder decoder;
    private final FulfillmentPort fulfillment;

    public OrderAcceptedConsumer(
            OrderAcceptedWireDecoder decoder,
            FulfillmentPort fulfillment) {
        this.decoder = decoder;
        this.fulfillment = fulfillment;
    }

    public void consume(String payload, String eventType) {
        var event = decoder.decode(payload, eventType);
        fulfillment.schedule(
                event.orderId(),
                event.eventId(),
                event.totalMinorUnits(),
                event.currency());
    }
}
```

`FulfillmentPort` needs a real implementation in the live application. `schedule(...)` here is solely the **business port** to observe the exact arguments passed by the consumer; DB writes, redelivery handling, or downstream transport calls must be tested on that implementation.

**Important design point:** the decoder runs **before** `fulfillment.schedule(...)`. When a fixture breaks the contract, no shipment or partial side effect may be created.

## 12. Mockito test: fixture drives the exact business call

Standalone test class example, reusing `accepted-v1.valid.json`:

```java
// com/example/fulfillment/OrderAcceptedConsumerTest.java
package com.example.fulfillment;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderAcceptedConsumerTest {

    private final FulfillmentPort fulfillment =
            mock(FulfillmentPort.class);

    private final OrderAcceptedConsumer consumer =
            new OrderAcceptedConsumer(
                    new OrderAcceptedWireDecoder(
                            new ObjectMapper()
                                    .registerModule(new JavaTimeModule())),
                    fulfillment);

    private String read(String name) throws Exception {
        try (var stream = getClass().getResourceAsStream(
                "/contracts/orders/" + name)) {
            if (stream == null) {
                throw new IllegalArgumentException(
                        "Missing contract fixture: " + name);
            }
            return new String(
                    stream.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    @Test
    void fixtureSchedulesOnlyExpectedOrder() throws Exception {
        consumer.consume(
                read("accepted-v1.valid.json"),
                "orders.accepted.v1");

        verify(fulfillment, times(1)).schedule(
                UUID.fromString(
                        "63dc31a5-2a8d-4abc-88c8-c7d85aae8abc"),
                UUID.fromString(
                        "de528cbe-c045-4ec9-8ae4-2471ff858a11"),
                125000L,
                "VND");
        verifyNoMoreInteractions(fulfillment);
    }

    @Test
    void invalidFixtureProducesNoBusinessAction() throws Exception {
        assertThrows(IllegalArgumentException.class, () ->
                consumer.consume(
                        read("accepted-v1.invalid-amount.json"),
                        "orders.accepted.v1"));

        verifyNoInteractions(fulfillment);
    }
}
```

The first test proves not only parsing succeeds, but also **passing the exact `eventId`/`orderId`/`amount`/`currency`** to the processing port. The second proves contract errors **create zero side effects** at this boundary.

However, Mockito observes only the call to `FulfillmentPort`. It **does not prove DB commit, right Kafka offset ACK, or task idempotency**. Those require integration tests with real implementations/transactions if covered by SLAs.

## 13. Fixtures including headers: testing the Kafka listener path itself

The real path is typically:

```mermaid
flowchart LR
    K["Kafka ConsumerRecord<br/>topic/key/headers/value"] --> L["@KafkaListener"]
    L --> D["OrderAcceptedWireDecoder"]
    D --> V["Contract validation"]
    V --> F["FulfillmentPort"]
```

An illustrative listener wrapper:

```java
// com/example/fulfillment/OrderAcceptedKafkaListener.java
package com.example.fulfillment;

import java.nio.charset.StandardCharsets;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

@Component
public class OrderAcceptedKafkaListener {

    private final OrderAcceptedConsumer consumer;

    public OrderAcceptedKafkaListener(
            OrderAcceptedConsumer consumer) {
        this.consumer = consumer;
    }

    @KafkaListener(
            topics = "orders.accepted.v1",
            groupId = "fulfillment-orders")
    public void on(
            ConsumerRecord<String, String> record,
            Acknowledgment acknowledgment) {

        var header = record.headers().lastHeader("eventType");
        String eventType = header == null
                ? null
                : new String(header.value(), StandardCharsets.UTF_8);

        consumer.consume(record.value(), eventType);

        // Runs only when consumer.consume() returns normally.
        acknowledgment.acknowledge();
    }
}
```

This is a **sample listener with manual acknowledgement**. To run, configure a compatible manual ACK mode on the listener container, a `String` value deserializer, disable auto-commit if policy requires manual acknowledgement, and provide a real `FulfillmentPort` implementation. `acknowledge()` runs after `consume(...)` returns, though that **does not prove** business DB commit if the port executes asynchronously or swallows exceptions.

If source events lack an `eventType` header and instead encode version in the topic/envelope, **adapt the adapter and fixtures to match the real contract**, never adding fake headers in tests just to turn them green.

## 14. Unit testing the Kafka listener with a `ConsumerRecord` built from fixtures

You do not need a broker to test header extraction:

```java
// Test body in package com.example.fulfillment
// with Mockito mocks and corresponding Kafka imports.
String payload = read("accepted-v1.valid.json");

var record = new ConsumerRecord<String, String>(
        "orders.accepted.v1",
        0,
        42L,
        "63dc31a5-2a8d-4abc-88c8-c7d85aae8abc",
        payload);

record.headers().add(
        "eventType",
        "orders.accepted.v1".getBytes(StandardCharsets.UTF_8));

var listener = new OrderAcceptedKafkaListener(consumer);
Acknowledgment ack = mock(Acknowledgment.class);

listener.on(record, ack);

verify(fulfillment).schedule(
        UUID.fromString("63dc31a5-2a8d-4abc-88c8-c7d85aae8abc"),
        UUID.fromString("de528cbe-c045-4ec9-8ae4-2471ff858a11"),
        125000L, "VND");
verify(ack).acknowledge();
```

In this snippet `read(...)`, `consumer`, and `fulfillment` come from section 12's fixtures/helpers and mocks. Additional imports are `org.apache.kafka.clients.consumer.ConsumerRecord`, `org.springframework.kafka.support.Acknowledgment`, and `java.nio.charset.StandardCharsets`. This is a **test method body**, not a standalone Java class.

Corresponding metadata error case:

```java
var record = new ConsumerRecord<String, String>(
        "orders.accepted.v1", 0, 43L,
        "63dc31a5-2a8d-4abc-88c8-c7d85aae8abc",
        read("accepted-v1.valid.json"));

record.headers().add(
        "eventType",
        "orders.accepted.v2".getBytes(StandardCharsets.UTF_8));

Acknowledgment ack = mock(Acknowledgment.class);

assertThrows(IllegalArgumentException.class,
        () -> new OrderAcceptedKafkaListener(consumer)
                .on(record, ack));

verifyNoInteractions(fulfillment, ack);
```

**Valid conclusions:** the listener reads the header accurately; event type v2 is not misread as v1; contract errors neither call the business port nor trigger manual ACK in this method.

**Invalid conclusions:** the Kafka consumer group actually redelivers, the offset remained uncommitted, or DLT routing works. To verify those, run broker integration tests with the real error handler/container.

## 15. Check topic/key too, not just payload

A contract fixture usually has **two parts**:

1. **Payload fixture**: `accepted-v1.valid.json` read by the decoder.
2. **Metadata contract**: topic, key, headers, encoding, and schema ID if any.

| Attribute | Consumer unit test | Integration test |
| --- | --- | --- |
| JSON fields | Deserialize fixture and assert values | Read real value from broker |
| Event type/version | Pass header to decoder; assert v2 rejected | Inspect real record headers |
| Topic | Test config/handler mapping | Publish to right topic, consumer receives |
| Key | Build `ConsumerRecord` with approved key | Verify producer route/key or consumer record |
| Encoding | Use UTF-8 fixture bytes | Broker/deserializer uses real format |
| Timestamp | Parse to right `Instant` | Inspect wire timestamp/offset |

In the example listener, **the Kafka key is not used by the business processor**. If design requires enforcing `record.key() == event.orderId().toString()` to guard ordering or prevent misrouted messages, add explicit validation and negative tests. **Never assert a key in tests and claim runtime checks it if the listener actually ignores it.**

Similarly, if schema IDs ride in headers for Avro/Protobuf, fixtures must capture that metadata; JSON-body-only tests cannot verify schema registry negotiation.

## 16. How should contract fixtures be reconciled with the producer?

A workflow applicable across two repositories:

```text
Producer PR:
  updates event serializer/mapping
  |
  v
  producer contract test produces wire message/candidate snapshot
  |
  v
  verifies version, fields, topic, headers/key
  |
  v
  reviews and approves candidate fixture
  |
  v
Consumer CI:
  runs supported fixtures
  |
  v
  valid/additive accepted; invalid/breaking rejected
```

Points to guarantee:

- **Fixture provenance:** producer/contract/schema version, approval date, destination, and serialization.
- **Never auto-overwrite golden fixtures** whenever a test fails. If a test auto-updates snapshots and passes, it hides breaking changes.
- Producer and consumer owners **agree on compatibility**. Adding optional fields does not mean consumers accept arbitrary type changes or altered meanings.
- If the real format is Avro/Protobuf, fixtures need the right **binary representation and schema/version** instead of copying JSON that misrepresents the transport.
- For contract files with mock data, **never use real user accounts, emails, or tokens**.

Fixture changes must be reviewed as **integration interface changes**, never dismissed as harmless test-data tweaks.

## 17. Compatibility levels: expected outcome matrix

| Case | Payload fixture | Type header | Expected outcome |
| --- | --- | --- | --- |
| Standard V1 | `valid.json` | v1 | **Accept** |
| V1 with added optional field | `additive.json` | v1 | **Accept**, ignore new field per policy |
| Missing `eventId` | `missing-event-id.json` | v1 | **Reject** |
| Negative amount | `invalid-amount.json` | v1 | **Reject** |
| Renamed required field | `renamed-field.json` | v1 | **Reject** |
| Syntax-broken JSON | `malformed.json` | v1 | **Reject** |
| V1 payload with v2 header | `valid.json` | v2 | **Reject/route to v2**, do not invoke v1 handler |
| Missing type header | `valid.json` | absent | **Reject** per example contract |

**Expected outcomes are part of the contract test.** Never write tests asserting only "did not throw" and claim the contract is verified. For error fixtures, prove **the failure happens at the right layer with zero business actions**.

If a consumer supports v1 and v2 side by side, design a dispatcher picking the **right decoder per version** rather than letting the v1 decoder "try parsing" every message arriving on the topic.

## 18. Broker integration: real fixtures flowing through a container

The unit tests above test only decoder/handler/listener methods. To verify the real consumer setup:

```text
Given:
  Kafka Testcontainers (or equivalent test broker)
  topic orders.accepted.v1 created
  Spring Kafka listener container running
  isolated consumer group/test database
  v1 fixture stored byte-for-byte from source contract

When:
  test producer sends raw UTF-8 JSON fixture
  with eventType=v1 and contract key

Then:
  fulfillment consumer writes the right business state
  eventId/orderId/amount/occurredAt remain unaltered
  no errors appear in deserializer/error handler

When:
  missing-event-id/invalid-amount/malformed fixtures are sent

Then:
  no fulfillment action is created
  error handler applies retry/quarantine/DLT per policy
  message is NOT ACKed as successfully processed
```

Only by running **real broker + real Spring listener + real serializer/converter** do tests catch misconfigured deserializers, topics, header converters, error handlers, or ACK modes. Constructing a `ConsumerRecord` in code **does not prove broker integration**.

### A pitfall of negative data tests

If the listener rejects a malformed message while the error handler retries infinitely on the same partition, valid fixtures behind it can get blocked. Use isolated test topics/consumer groups and observable error flows; verify the **error path neither drops nor stalls valid messages** per policy.

## 19. Idempotency/replay: test at the right contract level

The v1 fixture has a stable `eventId`. When the same payload is resent, the consumer can receive it again due to producer retries or broker redeliveries.

For the **contract fixture** suite, verify at minimum:

1. The decoder always preserves the **same `eventId`** for the same bytes.
2. The handler receives identical data on re-reads.
3. No fresh event ID is minted during deserialization/dispatch.

If the consumer writes to a DB, a **separate integration test** must verify that re-receiving the same event does not duplicate side effects. That belongs to **consumer idempotency**, never inferred from parser tests. Likewise, event ordering across multiple aggregates needs dedicated ordering/replay tests when business rules require it.

This lesson's goal is building a **fixture suite verifying contracts**, without expanding into a full inbox/retry system.

## 20. Protecting Spring Modulith boundaries and CI

In a Spring Modulith producer, `@ApplicationModuleTest`/`PublishedEvents` can prove an application event was emitted. **It does not replace consumer fixture tests**, because `PublishedEvents` observes JVM objects rather than the JSON/header/binary representation received by consumers.

Inside a modular monolith, run:

```java
// Architecture test inside the Spring Modulith app:
@Test
void moduleGraphIsValid() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

This test requires the matching imports and a real root application class. It checks declared module dependency/named interface/`allowedDependencies` rules, **not** whether consumers read JSON properly.

When the consumer is a **separate application**, the producer's `ApplicationModules.verify()` does not scan the consumer's module graph or code. The consumer needs its **own contract and integration tests**, while the producer needs schema/serialization contract tests so both sides protect the shared interface.

Suggested quality gate:

```text
Producer CI                         Consumer CI
-----------                         -----------
ApplicationModules.verify()         JSON fixture decoder tests
@ApplicationModuleTest              Valid + additive compatibility
Wire/schema contract tests  ----->  Missing/broken/version negative tests
Broker routing/headers             Listener/header dispatch tests
                                    Broker + error-handler integration
             \                     /
              Contract review / approval
                       |
                       v
                   Release gate
```

Ensure **fixture tests actually execute in CI**, never bypassed by `skipTests`, test filters, or `@Disabled`. With Maven/Gradle, attach the necessary suites to release jobs and clearly separate **contract** errors from **broker infrastructure** errors.

## 21. Checklist before considering a consumer contract verified

| Item | Required evidence |
| --- | --- |
| Do fixtures represent real producer bytes? | Golden captures, producer serialization tests, or joint approval |
| Do contracts have versions and owners? | Docs/schemas and change reviews |
| Is there a valid fixture? | Exact IDs, amount, currency, and timestamp asserted |
| Is there an additive fixture? | Result matches unknown-field policy |
| Is there a fixture missing required fields? | Validation rejects; zero business actions |
| Is there a wrong type/version fixture? | Dispatch rejects or routes to right handler |
| Is there a malformed/invalid payload fixture? | Error classified, never falsely ACKed |
| Are topic/key/headers checked? | `ConsumerRecord`/broker metadata tests |
| Is the handler after decoding tested? | Verify exact arguments/business results |
| Is there broker integration with real converters? | Testcontainers/broker tests pass |
| Are fixtures free of sensitive data? | Data classification review |
| Do producer and consumer both approve changes? | Contract reviews and CI gates |

**Scope lock:** there is no need to pull the entire fulfillment/analytics system into decoder unit tests. Include only what is needed to prove **a contract-compliant message is understood accurately and delivered to business logic with exact values**.

## 22. Short exercises with answers

**Exercise 1.** A consumer test constructs `new OrderAcceptedV1(...)` and calls the service; everything passes. Later, the producer renames JSON field `totalMinorUnits` to `amountMinorUnits`. Why didn't the test catch it?

**Answer:** The test bypassed **wire deserialization**. Use golden JSON fixtures with the original fields, decoder validation, and renamed-field negative fixtures to catch mismatches.

**Exercise 2.** JSON omits `eventId`, yet Jackson constructs the record with `eventId=null`. What should the test check?

**Answer:** Semantic validation must **reject** it; simultaneously assert zero calls to `FulfillmentPort` or business side effects.

**Exercise 3.** The producer adds optional `salesChannel` in v1, and the consumer uses `@JsonIgnoreProperties(ignoreUnknown = true)`. Is this guaranteed to be a safe change?

**Answer:** The consumer can keep parsing per policy, yet the producer must still review schema/version, field semantics, and data exposure. **Passing parsing does not prove a change is authorized for publication.**

**Exercise 4.** A payload has v1 shape yet header `eventType=orders.accepted.v2`. Should the v1 decoder try parsing it?

**Answer:** Not under the example contract. Either **reject or dispatch to v2**; avoid conflating two different semantics based on accidental similarity of JSON fields.

**Exercise 5.** A Mockito test constructs a `ConsumerRecord` with the right header and the listener ACKs, yet the production listener fails to read Kafka messages. Which test is missing?

**Answer:** **Broker integration tests** with the real deserializer, converter, topic, consumer group, and error handler.

**Exercise 6.** A golden fixture is automatically overwritten every time CI fails. What is the risk?

**Answer:** Breaking changes can be silently "accepted." Golden fixtures need provenance, review, and producer/consumer approval; never auto-overwrite when contract tests fail.

## 23. Summary

**Testing consumers with contract fixtures** verifies the exact boundary external events cross: **published bytes and metadata → decoder/validator → business handler**. A test-instantiated Java DTO or producer-side `PublishedEvents` is insufficient to prove consumers understand the wire contract.

Maintain a fixture suite with **clear versions, provenance, mock data, and explicit expected outcomes**: valid v1, same-version additive, missing/renamed fields, invalid values, malformed payloads, and wrong event types. Test the decoder with JUnit, test business dispatch with mocks/fixtures, and run broker integration tests to prove listeners, headers, and error handling work for real.

In `SPRING_MODULITH_VERIFICATION_TESTING`, producer `ApplicationModules.verify()` and `@ApplicationModuleTest` protect the module graph and event source, while **consumer contract fixture tests** protect the inter-system interface. Combining them in **CI quality gates** catches schema drift and regressions before release.

## References

- [Spring Modulith — Application Events and Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html)
- [Jackson — Annotations](https://github.com/FasterXML/jackson-annotations)
- [JSON Schema — Specification](https://json-schema.org/specification)
- [Testcontainers — Kafka Module](https://java.testcontainers.org/modules/kafka/)
