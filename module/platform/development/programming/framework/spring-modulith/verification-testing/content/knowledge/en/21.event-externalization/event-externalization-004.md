# Format and versioning of external events

An event sent from Spring Modulith to Kafka, RabbitMQ, or another messaging system is no longer a Java object living only inside the JVM. For external consumers, it is a **wire data contract**: what the event is named, which destination it goes to, what fields it carries, what each field's type and meaning are, and whether older consumers can still read it when the producer upgrades.

For example, the `orders` module emits a successful payment event. If the producer changes `amountMinorUnits` from integer `1234` to string `"12.34"` without changing the contract, the producer's Java code may still compile and `ApplicationModules.verify()` may still pass, yet consumer revenue reports may become wrong or crash. Hence **format** and **versioning** must be treated as part of the architecture, not incidental serializer details.

This lesson belongs to the **Externalization** chapter in the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module aims at verifying Spring Modulith boundaries via `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates to prevent invalid dependencies and regressions. We focus on **designing, evolving, testing, and operating external event contracts** in that context.

## 1. Three layers of an external event

A message usually consists of three layers that must be managed separately:

1. **Payload (business data):** `orderId`, `paymentId`, `amountMinorUnits`, `currency`.
2. **Metadata/envelope:** `eventId`, `eventType`, `occurredAt`, `schemaVersion`, `source`, correlation/trace IDs.
3. **Transport metadata:** destination/topic, message key, content type, headers, broker offset/ack, and security settings.

```mermaid
flowchart LR
    D["Domain state<br/>Payment captured"] --> M["Integration mapper"]
    M --> E["Payload + envelope<br/>schema v1"]
    E --> S["Serializer"]
    S --> T["Broker<br/>topic/key/headers"]
    T --> C["Consumer v1/v2"]
```

Not every adapter represents metadata the same way. Some systems send payload alongside headers; others wrap everything inside a JSON envelope. **Spring Modulith does not automatically impose a common JSON envelope across all transports just because an event has `@Externalized`.** The contract must state the actual shape produced by the configured adapter.

| Layer | Example | Who needs to care? |
| --- | --- | --- |
| Business payload | `amountMinorUnits: 1234` | Domain owner and consumers |
| Envelope | `eventId`, `type`, `schemaVersion` | Producer, consumer, tracing, idempotency |
| Transport | `orders.payment-captured.v1`, key `orderId` | Integration adapter and broker operations |

## 2. Events must describe an unambiguous business fact

Suppose `orders` recorded that payment was successfully **captured**. The published event is `PaymentCapturedV1`, not `PaymentRequested` or `PaymentAuthorized`. These three states carry different meanings:

- `PaymentRequested`: a request was submitted; outcome is not yet known.
- `PaymentAuthorized`: payment method approved the authorization step; funds are not necessarily captured or settled yet.
- `PaymentCaptured`: the system recorded a successful capture step per business contract.

If analytics expects collected revenue, a `PaymentAuthorized` event may not satisfy that requirement. **Versioning cannot rescue an event whose semantics are wrong from the start.** Before choosing JSON, Avro, or Protobuf, clearly define **when the fact occurs** and the rollback/compensation policy.

Naming events in **past-tense business facts** is usually clearer than a generic name like `OrderEvent`, but terminology must be agreed upon with the domain team and consumers.

## 3. Illustrative contract: `PaymentCapturedV1`

A minimal integration contract:

```text
Event type:    orders.payment-captured.v1
Owner:         orders
Meaning:       Payment was captured and recorded successfully
Destination:   orders.payment-captured.v1 (illustrative)
Schema:        payment-captured-v1
Idempotency:   eventId
Aggregate key: orderId

Payload:
  eventId
  paymentId
  orderId
  amountMinorUnits
  currency
  occurredAt
```

An illustrative JSON:

```json
{
  "eventId": "88d0b99f-3491-4f47-a476-d98d1dd8b058",
  "paymentId": "2d0c6245-06aa-4d6e-b2c6-429c5af4a11e",
  "orderId": "bb9a3de9-c8bb-4701-bcf2-f55a9e5e37e8",
  "amountMinorUnits": 1234,
  "currency": "USD",
  "occurredAt": "2026-11-26T02:00:00Z"
}
```

Java `UUID` and `Instant` fields can serialize into strings as above **if the serializer is configured appropriately**. This is the **desired contract shape**, not a claim that every Spring Modulith adapter automatically sends this exact JSON.

One decision to state explicitly: `amountMinorUnits = 1234` with `USD` means **12.34 USD**, not 1,234 USD. Consumers must never guess scale from a generic `amount` name.

## 4. Designing Java records for external events

In the `orders` module, you can define a public integration event:

```java
// com/example/shop/orders/PaymentCapturedV1.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.payment-captured.v1")
public record PaymentCapturedV1(
        UUID eventId,
        UUID paymentId,
        UUID orderId,
        long amountMinorUnits,
        String currency,
        Instant occurredAt
) {}
```

`@Externalized` marks the event type selected for externalization when the corresponding adapter and selection policy are enabled. The value `"orders.payment-captured.v1"` expresses the destination in the example; exact routing/key semantics still need to be checked against the transport and Spring Modulith version in use.

The record has clear Java types, yet **Java types do not automatically dictate wire format**: `Instant` can serialize to ISO-8601, epoch, or another representation depending on configuration. External consumers may be written in Python, JavaScript, Go, or another language, so **the published schema is the shared contract**.

An event intended for external parties should avoid containing:

- JPA entities, Hibernate proxies, lazy-loaded relationship collections.
- Classes in `orders.internal` that consumers cannot or should not know about.
- Java types whose representation depends on implementation/locale.
- Passwords, access tokens, card details, and unnecessary sensitive data fields.

## 5. Is a separate envelope needed?

Metadata can be packaged in an envelope while keeping only business data inside `data`:

```json
{
  "eventId": "88d0b99f-3491-4f47-a476-d98d1dd8b058",
  "eventType": "orders.payment-captured",
  "schemaVersion": 1,
  "source": "shop.orders",
  "occurredAt": "2026-11-26T02:00:00Z",
  "data": {
    "paymentId": "2d0c6245-06aa-4d6e-b2c6-429c5af4a11e",
    "orderId": "bb9a3de9-c8bb-4701-bcf2-f55a9e5e37e8",
    "amountMinorUnits": 1234,
    "currency": "USD"
  }
}
```

Advantage: consumers can read common metadata without knowing the contents of every event type. Drawback: an envelope increases payload size and requires governance for both metadata and `data`. In particular, `schemaVersion = 1` is meaningful only if the system has clearly agreed which schema that version refers to.

**The two JSONs in section 3 and section 5 are alternative designs**, not sent together by default. An adapter may serialize flat `PaymentCapturedV1` directly; if an envelope is desired, explicitly map/wrap it or use an appropriate event format ecosystem. Do not claim Spring Modulith automatically adds `schemaVersion` or `source` when not configured.

## 6. CloudEvents as a standardized envelope option

<em>CloudEvents</em> is an open specification for event metadata. If the system uses the CloudEvents JSON Event Format, an example could be:

```json
{
  "specversion": "1.0",
  "id": "88d0b99f-3491-4f47-a476-d98d1dd8b058",
  "source": "/shop/orders",
  "type": "orders.payment-captured.v1",
  "time": "2026-11-26T02:00:00Z",
  "datacontenttype": "application/json",
  "data": {
    "paymentId": "2d0c6245-06aa-4d6e-b2c6-429c5af4a11e",
    "orderId": "bb9a3de9-c8bb-4701-bcf2-f55a9e5e37e8",
    "amountMinorUnits": 1234,
    "currency": "USD"
  }
}
```

Distinguish **`specversion = "1.0"`** (the CloudEvents specification version) from **`type = "...v1"`** (the **business event type** version). They are **not the same version** and can evolve independently.

CloudEvents does not replace the JSON Schema/Avro/Protobuf contract for `data`. When using CloudEvents, you must still version the payload, define `id`/`source`, and test the concrete mapping/transport. Do not assume any Spring Modulith adapter automatically produces a CloudEvents envelope just from seeing `@Externalized`.

## 7. JSON: easy to use, yet data types must not be ignored

JSON is popular because it is readable across many languages, yet several decisions must be made early:

| Issue | Example | Policy to establish |
| --- | --- | --- |
| Number | `1234` | Unit, value range bounds, consumer representability |
| Decimal | `12.34` | Avoid floating point when exact money precision is required |
| Timestamp | `"2026-11-26T02:00:00Z"` | ISO-8601/RFC 3339 in UTC, timestamp meaning |
| Identifier | String UUID | Pattern/format and stability across retries |
| Null/missing | Missing `customerRef` | Distinguish absent, null, empty string |
| Enum | `"CAPTURED"` | How consumers handle new/unknown values |
| Unknown field | Producer adds `channel` | Do consumers ignore new fields? |
| Property name | `amountMinorUnits` | Case convention and rename policy |

### Currency and JSON number limits

Java `long` can represent integers larger than the **exact** range of JavaScript's `Number` type (for integers larger than `2^53 - 1`). If a contract can contain such large values, explicitly define whether the wire format uses an **integer number**, **decimal string**, or a 64-bit type preserved via schema/serializer. Never silently change a number to a string in v1 just because a new consumer shows up later.

For money, choosing `amountMinorUnits: 1234` and `currency: "USD"` is usually easy to standardize; however, some currencies/assets have custom scales or rounding rules. Ask the domain owner—do not infer from serializers or locales.

## 8. JSON Schema example for v1 payload

JSON Schema can express required fields and format constraints. Example contract for the **flat JSON** from section 3:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.org/shop/payment-captured-v1.json",
  "title": "PaymentCapturedV1",
  "type": "object",
  "required": [
    "eventId",
    "paymentId",
    "orderId",
    "amountMinorUnits",
    "currency",
    "occurredAt"
  ],
  "properties": {
    "eventId": { "type": "string", "format": "uuid" },
    "paymentId": { "type": "string", "format": "uuid" },
    "orderId": { "type": "string", "format": "uuid" },
    "amountMinorUnits": { "type": "integer", "minimum": 1 },
    "currency": {
      "type": "string",
      "pattern": "^[A-Z]{3}$"
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    }
  },
  "additionalProperties": true
}
```

`additionalProperties: true` is an **intentional choice so consumers reading v1 can accept additional fields**; it does not mean the producer is free to emit sensitive data at will. The producer must still maintain a **field allowlist** and separate schema/contract tests. If `additionalProperties: false` is chosen for strictness, a v1 consumer may reject a v1 payload extended with a new field—impacting upgradeability.

Furthermore, whether a validator actually enforces `format: "uuid"` and `"date-time"` may depend on library configuration; do not assume every JSON Schema validator enables strict format assertions identically by default.

## 9. Avro and Protobuf: versioning tied to schemas

JSON is not the only option. Large Kafka systems often use Avro or Protobuf with a schema registry.

| Format | Strengths | Evolution notes |
| --- | --- | --- |
| JSON + JSON Schema | Easy to read/debug, broad consumer support | Compatibility still depends on how consumers handle unknown/missing fields |
| Avro | Compact binary, writer/reader schema support and schema registry | Adding fields requires checking defaults, schema resolution, and registry compatibility rules |
| Protobuf | Binary, stable field tags, works well cross-language | Never reuse field number meanings; when removing fields, consider `reserved` for numbers/names |

### Avro: merely adding a field is not enough

Example intent to add a `sourceChannel` field with a default:

```json
{
  "name": "sourceChannel",
  "type": ["null", "string"],
  "default": null
}
```

This is a **field fragment**, not a complete Avro schema. Defaults are critical when a newer reader encounters data written with an older schema. Check the actual schema registry's compatibility rules, especially across multi-version chains and transitive policies.

### Protobuf: keep field numbers stable

```proto
syntax = "proto3";

message PaymentCapturedV1 {
  string event_id = 1;
  string payment_id = 2;
  string order_id = 3;
  int64 amount_minor_units = 4;
  string currency = 5;
  string occurred_at = 6;
}
```

If removing `currency` in a future schema, do not reuse **field number 5** for a different meaning. Manage removed fields and the ability to distinguish defaults from unset values according to your Protobuf version's semantics.

**Spring Modulith does not automatically turn `@Externalized` into an Avro/Protobuf compatibility guarantee.** The adapter, serializer, schema registry, and consumers must all adhere to the governed contract.

## 10. Versions can appear in multiple places

In practice, there are at least four independent version axes:

| Axis | Example | Meaning |
| --- | --- | --- |
| **Business event type** | `orders.payment-captured.v1` | Semantic generation of the published event |
| **Payload schema** | `payment-captured-v1.json` | Data types/fields/constraints |
| **Envelope format** | `CloudEvents specversion 1.0` | Common metadata specification |
| **Producer/consumer software** | App release `2026.11` | Deployed code version |

Shipping a new producer release does not automatically mean the event must increment its version. If internal code is refactored while still producing a compatible v1 wire contract, **keeping event v1** usually keeps consumers more independent.

Conversely, changing `amountMinorUnits` to mean **net amount after fees** while keeping the old name/schema is an **incompatible semantic change** even though the JSON type did not change.

Recording the version in the **event type/destination**, **schema registry**, **header**, or **envelope** each has pros and cons. Pick a unified source of truth and clearly document how consumers choose a deserializer. Avoid sending a message that carries `v1` in the topic, `v2` in a header, and a payload matching schema v3 without an explicit precedence rule.

## 11. Backward, forward, and full compatibility

Do not use "backward compatible" as a synonym for "every consumer works." Common definitions:

- **Backward compatibility:** a **newer** consumer/reader can read data produced by an **older** producer/writer.
- **Forward compatibility:** an **older** consumer/reader can read data produced by a **newer** producer/writer.
- **Full compatibility:** both directions hold within the validation rules.

```text
Backward:  Reader v2  <-  Writer v1
Forward:   Reader v1  <-  Writer v2
Full:      Both directions compatible
```

With message brokers, consumers may read data stored **before a new producer was deployed**, making backward compatibility important when deploying consumers. Yet a new producer is often deployed while **older consumers** remain active, making forward compatibility important too.

Schema registries may define their own terminology and compatibility scopes, including **transitive** (checking against multiple historical versions, not just the immediate predecessor). Read your project's actual policy; "schema registry accepted it" does not prove **business semantic compatibility**.

## 12. Common change compatibility matrix

Suppose we have JSON `PaymentCapturedV1`. The table below is **conditional guidance**, not a guarantee for every JSON parser:

| Change | Old consumer reads new producer? | New consumer reads old data? | Notes |
| --- | --- | --- | --- |
| Add optional field `sourceChannel` | **Possible**, if old reader ignores unknown fields | **Possible**, if new reader has fallback | Usually a smooth upgrade path |
| Add required field `merchantId` with no default | Possible if old reader ignores unknown fields | **Usually no** | Old data lacks the new field |
| Remove previously required `currency` | **Usually no** | Possible if new reader no longer needs it | Requires new contract/version |
| Rename `orderId` to `purchaseId` | **Usually no** | **Usually no** | Needs alias/adapter/explicit version |
| Change `amountMinorUnits` number → string | **Unsafe** | **Unsafe** | Changes wire type |
| Change meaning of `amountMinorUnits` while keeping type | **Unsafe** | **Unsafe** | Schema validation may miss it |
| Add enum `REFUNDED` to status | Depends on whether consumer handles unknown values | Usually possible | Exhaustive switches can fail |
| Add optional metadata in envelope | Depends on parser/header contract | Depends on defaults | Do not skip serialization tests |

**Important condition:** with JSON schemas using `additionalProperties: false` or Jackson failing on unknown properties by default, adding a field is **not** automatically safe. With Avro/Protobuf, analysis must follow schema resolution rules and the schema registry rather than applying a JSON table mechanically.

## 13. Evolution design rules: adding is easier than changing meaning

Practical rules that usually help:

1. **Prefer adding optional fields with clear defaults/semantics** when extending an existing contract.
2. **Never change the meaning of an existing field** just because it shares the same data type.
3. **Never silently change currency or time units**.
4. **Never reuse an old event type version** for an incompatible contract.
5. **Never delete or rename a required field** while old consumers still depend on it.
6. **Verify both payload and consumer behavior**, not only JSON Schema diffs.

Safer example when adding an origin channel:

```json
{
  "eventId": "88d0b99f-3491-4f47-a476-d98d1dd8b058",
  "paymentId": "2d0c6245-06aa-4d6e-b2c6-429c5af4a11e",
  "orderId": "bb9a3de9-c8bb-4701-bcf2-f55a9e5e37e8",
  "amountMinorUnits": 1234,
  "currency": "USD",
  "occurredAt": "2026-11-26T02:00:00Z",
  "sourceChannel": "WEB"
}
```

Consumer v1 must ignore the unknown `sourceChannel`; consumer v2 must accept old events **without `sourceChannel`**. If those two assumptions are not tested, adding a field can still break a rollout.

## 14. When is `PaymentCapturedV2` needed?

Suppose the business changes the contract from `amountMinorUnits` + `currency` to a money breakdown with **gross, fee, net**. If older consumers know only `amountMinorUnits` and interpret it as gross, keeping that field name while switching its value to net can severely corrupt reports.

A transparent way is creating a new event:

```java
// com/example/shop/orders/PaymentCapturedV2.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.payment-captured.v2")
public record PaymentCapturedV2(
        UUID eventId,
        UUID paymentId,
        UUID orderId,
        long grossMinorUnits,
        long feeMinorUnits,
        long netMinorUnits,
        String currency,
        Instant occurredAt
) {}
```

The v2 contract must define the invariant `grossMinorUnits = feeMinorUnits + netMinorUnits` according to concrete business rules (also accounting for refunds/discounts/rounding if applicable). **New field names do not automatically guarantee accurate numbers**; mappers and tests must verify them.

If the producer maintains v1 during migration, **v1 keeps its old semantics**. Never use a new Java record to alter the semantics of an existing v1 topic that still has consumers.

## 15. Zero-downtime producer–consumer upgrade path

A generally safer rollout:

```mermaid
flowchart TD
    A["1. Finalize v2 schema<br/>and contract tests"]
    B["2. Deploy consumers reading v2<br/>alongside v1 if needed"]
    C["3. Producer emits v1 and v2<br/>in a controlled way"]
    D["4. Monitor both streams<br/>and verify reconciliation"]
    E["5. Switch consumers to v2"]
    F["6. Retire v1 on deprecation schedule"]
    A --> B --> C --> D --> E --> F
```

Actual ordering depends on the compatibility strategy: sometimes the producer can deploy first if old consumers are guaranteed to read the new wire format. However, for **incompatible** changes, avoid abruptly altering a single topic without stream separation or a transition step.

Another option is keeping **one topic** and attaching schema ID/subject via a schema registry; consumers read multiple versions according to registry policy. **This is an alternative design**—you do not always need a v2 topic. Topic-per-major-version fits when strict contract isolation is needed or to guarantee older consumers never receive v2 messages.

### Two v1/v2 events for the same business fact

If the producer emits both v1 and v2 during migration, they are **two representations of the same payment**, not two independent payments. Document `eventId`, `paymentId`, `eventType`, and how analytics deduplicates:

- Maintaining a stable business fact/correlation identifier aids reconciliation.
- Consumers subscribed to **both v1 and v2** must avoid counting revenue twice.
- When deduplicating by `eventId`, decide whether to share the key across both representations or separate by `(eventType, eventId)` according to semantics.
- On replay or resubmission, the same publication must never generate a new ID.

Do not implement dual-publish while forgetting to test **duplicate information at the consumer**.

## 16. Identity, correlation, and time metadata

An external event often needs to distinguish:

| Field/concept | Purpose | Do not confuse with |
| --- | --- | --- |
| `eventId` | Identifies one business event for reconciliation/dedup | `orderId`: one order has many events |
| `orderId` | Aggregate/business reference | `paymentId`: one order can have multiple payments |
| `correlationId` | Links steps in one workflow/request | `eventId`: unique per event |
| `causationId` | Prior event/command that caused this event | Timestamp or message offset |
| `occurredAt` | Timestamp when the business fact occurred | `publishedAt`, `consumedAt` |
| `schemaVersion` | Wire contract version per policy | Spring Boot/CloudEvents version |

You do not need to put **every** field into the payload if no consumer uses it. Some metadata belongs in headers/envelopes; however, **the contract must specify exactly where to read it** so consumers do not guess from incidental property names.

Security note: correlation/tracing IDs help debug errors, yet must never directly embed PII or secrets. Headers are also a published data surface, not just the body.

## 17. Kafka keys, ordering, and destination versions

If events for the same order must be processed in order in Kafka, a design can pick **`orderId` as the message key**, routing events with the same key to the same partition when topic/configuration align.

```text
Topic: orders.payment-captured.v1
Key:   bb9a3de9-c8bb-4701-bcf2-f55a9e5e37e8
Value: JSON / Avro / Protobuf PaymentCapturedV1
Headers: content-type, schema-id, trace-id (if any)
```

Yet `@Externalized("orders.payment-captured.v1")` **does not by default prove `orderId` became the Kafka key**. You must configure routing/keys per the actual adapter/version API and inspect broker messages in integration tests.

Kafka preserves ordering **within a single partition** under proper processing conditions, not global ordering across multiple partitions/topics. Dual-publishing v1/v2 into two topics can reach consumers **out of order**. Topic versioning does not replace state machines or sequence numbers when consumers must guard against out-of-order events.

With AMQP and JMS, exchange/route/queue, redelivery, and concurrency semantics differ from Kafka; do not assume a message key behaves identically across all transports.

## 18. Serializers are part of the contract

A Java record containing `Instant` and `UUID` can be serialized to JSON by Jackson when serialization modules and `ObjectMapper` are properly configured. Example of an **explicitly controlled** serializer test:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

This is an **illustrative test configuration**; in a real Spring Boot application, test the **actual `ObjectMapper`/message converter used by the real adapter**, rather than building a second `ObjectMapper` and assuming production behaves identically.

Changes that can affect wire format:

- Enabling/disabling writing timestamps as epochs or arrays.
- Changing naming strategy `camelCase` → `snake_case`.
- Changing enum or UUID serialization.
- Automatically stripping `null` fields.
- Changing serializers across a library/adapter upgrade.
- Adding type metadata or custom headers.

Therefore, **schema tests must assert against the wire representation**, not merely fields on the Java record.

## 19. Unit tests protecting the Java record schema

Example JUnit test constructing `PaymentCapturedV1` and inspecting JSON:

```java
// src/test/java/com/example/shop/orders/PaymentCapturedV1JsonTests.java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PaymentCapturedV1JsonTests {

    private final ObjectMapper mapper = new ObjectMapper()
            .registerModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

    @Test
    void serializesStableWireFieldsWithoutSensitiveData() throws Exception {
        var event = new PaymentCapturedV1(
                UUID.fromString("88d0b99f-3491-4f47-a476-d98d1dd8b058"),
                UUID.fromString("2d0c6245-06aa-4d6e-b2c6-429c5af4a11e"),
                UUID.fromString("bb9a3de9-c8bb-4701-bcf2-f55a9e5e37e8"),
                1234L,
                "USD",
                Instant.parse("2026-11-26T02:00:00Z"));

        JsonNode json = mapper.readTree(mapper.writeValueAsBytes(event));

        assertEquals(1234L, json.get("amountMinorUnits").asLong());
        assertEquals("USD", json.get("currency").asText());
        assertEquals("2026-11-26T02:00:00Z",
                json.get("occurredAt").asText());
        assertFalse(json.has("customerEmail"));
        assertFalse(json.has("cardToken"));
    }
}
```

This test catches certain representation drifts, yet does not replace a JSON Schema validator or broker integration test. If production uses Avro/Protobuf, test with the **actual serializer**, schema IDs, and matching consumer deserializer.

### Golden contract samples

You can maintain an **approved set of sample events** as contract test data: v1 produced by an old producer, v1 produced by the current producer, and new v2. These are test artifacts in a real implementation; this lesson solely illustrates the idea and does not create extra project files outside the assigned scope.

## 20. Testing old readers and new readers

To verify **adding an optional field is safe**, test both directions.

Suppose consumer v1 knows only fixed fields. With Jackson, one way for it to ignore new fields is:

```java
package com.example.analytics.contract;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.time.Instant;
import java.util.UUID;

@JsonIgnoreProperties(ignoreUnknown = true)
public record PaymentCapturedReaderV1(
        UUID eventId,
        UUID paymentId,
        UUID orderId,
        long amountMinorUnits,
        String currency,
        Instant occurredAt
) {}
```

When the producer adds `sourceChannel` to the event, consumer v1 with an appropriate reader configuration can ignore the unfamiliar field. **Not every consumer does this by default**, so testing is mandatory.

For consumer v2, if it needs to read older v1 data lacking `sourceChannel`, treat the new field as **optional** with an explicit fallback. A minimal test must assert:

```text
readerV1.parse(writerV2Example) -> PASS if unknown fields ignored
readerV2.parse(writerV1Example) -> PASS if sourceChannel is optional
readerV2.parse(writerV2Example) -> PASS
```

This verification concerns **wire readers/writers**; a Java compilation test cannot replace it.

## 21. Mapping domain events to integration versions

Versioning helps because the domain model can change while integration v1 stays stable.

```java
// orders/internal/PaymentCapturedMapper.java
package com.example.shop.orders.internal;

import com.example.shop.orders.PaymentCapturedV1;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import java.util.UUID;

final class PaymentCapturedMapper {

    PaymentCapturedV1 toV1(
            UUID eventId,
            UUID paymentId,
            UUID orderId,
            BigDecimal amount,
            Currency currency,
            Instant occurredAt) {

        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        int minorDigits = currency.getDefaultFractionDigits();
        if (minorDigits < 0) {
            throw new IllegalArgumentException("unsupported currency scale");
        }
        long minorUnits = amount.movePointRight(minorDigits)
                .longValueExact();

        return new PaymentCapturedV1(
                eventId,
                paymentId,
                orderId,
                minorUnits,
                currency.getCurrencyCode(),
                occurredAt);
    }
}
```

`USD 12.34` becomes `amountMinorUnits = 1234`. `longValueExact()` does not silently round an amount that cannot be represented exactly; it avoids silent monetary alteration. Add null validation for all required fields and real domain currency rules.

**Preserve `eventId` and `occurredAt` from the source business event.** If the mapper is invoked again after a retry, do not mint a new UUID or a fresh `Instant.now()` that makes two publications of the same event look like two distinct facts.

For v2 with gross/fee/net, you can add `toV2(...)` alongside during migration, while tests must ensure **v1 semantics stay unchanged**. You do not need to change Java domain event types simply because the integration contract is versioned.

## 22. Spring Modulith: from event to broker does not automatically guarantee schemas

A producer can publish a Spring event via `ApplicationEventPublisher`:

```java
events.publishEvent(paymentCapturedMapper.toV1(
        eventId, paymentId, orderId, amount, currency, occurredAt));
```

If `PaymentCapturedV1` is selected for externalization and the transport adapter is configured, Spring Modulith can deliver the event to the destination. However:

- `@Externalized` **does not automatically create a Kafka topic or schema registry subject**.
- `@Externalized` **does not automatically add a version envelope** when the event record lacks that field.
- `ApplicationEventPublisher.publishEvent(...)` **does not mean** broker ack.
- `ApplicationModules.verify()` **does not compare JSON v1/v2**.
- Event Publication Registry can help track/recover publications when properly configured, yet **does not guarantee end-to-end exactly-once by default**.

For stable schemas, combine **adapter configuration, schema contracts, serializers, consumer compatibility tests, and CI quality gates**.

## 23. Testing events with `@ApplicationModuleTest`

Example module test for a business service publishing `PaymentCapturedV1`:

```java
// src/test/java/com/example/shop/orders/PaymentEventsTests.java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class PaymentEventsTests {

    @Autowired
    PaymentCaptureWorkflow workflow;

    @Test
    void publishesV1Contract(PublishedEvents events) {
        workflow.captureTestPayment();

        assertThat(events.ofType(PaymentCapturedV1.class))
                .hasSize(1);
    }
}
```

`PaymentCaptureWorkflow` and `captureTestPayment()` are **test-fixtures/business workflows that must be implemented in the real application**; the snippet above only illustrates test structure, not a standalone compilable project. When running for real, provide valid workflows, repositories, and test data.

`PublishedEvents` observes Spring events published within test scope; it **does not confirm topic, key, headers, or payload on the broker**. If mapping runs directly inside the externalization adapter without publishing a separate `PaymentCapturedV1` onto the event bus, tests must observe the **source event** rather than assuming an extra v1 event is published.

## 24. Verifying module boundaries remains a separate layer

Java integration records should belong to the business module owning the contract, such as `orders.PaymentCapturedV1`, instead of exposing `orders.internal.PaymentEntity` in the event.

A Java listener in the `reporting` module accepting `orders.PaymentCapturedV1` creates an **`reporting → orders`** edge. If `orders` simultaneously imports an internal type from `reporting`, a cycle can occur. Externalization to a broker does not automatically remove these Java type edges.

Architecture test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks applicable architectural rules, such as no cycles between application modules, no access to internal implementation outside published APIs, and `allowedDependencies` if declared. Consumers **outside the JVM** are not in this module graph, so they must be verified with **contract/broker integration tests**, not just `verify()`.

## 25. Broker integration tests must observe the real wire format

A Testcontainers Kafka or equivalent RabbitMQ test should check:

```text
Given:
  test broker is running
  real Spring Modulith externalization adapter and serializer are enabled
  destination orders.payment-captured.v1 is provisioned
  business payment has valid fixtures

When:
  payment capture succeeds and transaction commits

Then:
  message arrives at the right destination within finite timeout
  key/headers/content-type match contract if applicable
  payload conforms to v1 JSON Schema or Avro/Protobuf schema
  eventId, paymentId, orderId, amountMinorUnits, currency are correct
  occurredAt matches source, not overwritten with send time
  no cardToken / customerEmail / internal entities

And:
  test listener/consumer can parse the message
  rejected events / transaction rollbacks do not emit false success messages
```

If a test only asserts `PublishedEvents` has one `PaymentCapturedV1`, it **has not proven externalization**. If a test only observes a message on the broker without validating schema/monetary units, it has not proven the contract either.

**Testing version migration:** consumer v1 reads messages from the upgraded producer when forward compatibility is required; consumer v2 reads archived old v1 events when backward compatibility is required. Use real samples/serialization, not merely in-memory Java objects.

## 26. Transactions, publication registry, and replay

External events may have to cross database transaction boundaries. Distinct milestones:

```text
1. Domain transaction COMMIT
2. Externalization adapter sends and broker acknowledges
3. Consumer reads and processes side effect
4. Producer/registry marks publication complete (per mechanism)
```

The exact sequence of milestones 3 and 4 **is not fixed as a global order**; a consumer may process very quickly before the producer marks the publication complete. What matters is **which milestone serves as the success condition** and how crash retry/recovery works.

When Event Publication Registry and durable persistence are properly configured, the application can track incomplete publications for reprocessing. Yet this can happen:

```text
broker receives PaymentCapturedV1(eventId=E)
producer crashes before marking complete
resubmission resends PaymentCapturedV1(eventId=E)
```

**Do not generate a new ID when replaying the same event.** Consumers need idempotency by `eventId` or a business key with well-defined semantics; unique constraints and transactions must protect recording the processed marker and side effects. Do not advertise "exactly-once" solely because schema versions or a registry exist.

If historical data is replayed after the producer upgrades to v2, establish an explicit rule on whether to **replay v1 as v1** or **transform to v2 using a tested mapper**. Reading historical data with an incompatible schema is a key reason to keep older contracts alive for an appropriate period.

## 27. Security, privacy, and schema governance

Versioning fails easily when teams focus solely on technical compatibility while overlooking **publication authorization**. A `customerEmail` field can be added to a payload in a way a schema registry accepts, yet consumers are not necessarily authorized to receive it.

An event review must confirm:

- **Data minimization:** include only fields consumers truly need.
- **Data classification:** PII, payment info, secrets, and identifiers linkable to individuals.
- **Authorization:** which destinations may producers publish to and consumers subscribe to?
- **Retention/replay:** how long is data kept, and can it appear in dead-letter topics or logs?
- **Metadata:** could PII leak into Kafka keys, AMQP headers, trace baggage, or exception logs?
- **Schema ownership:** who approves adding/removing fields, and who coordinates v1/v2 and notifies consumers?

**Passing schema compatibility does not mean passing privacy review.** A technically valid field addition can still be an unauthorized security change.

## 28. CI quality gate for format and versioning

A pipeline aligned with `SPRING_MODULITH_VERIFICATION_TESTING` can look like:

```text
Pull request
    |
    v
Compile + mapper unit tests
    |-- amount/currency accurate?
    '-- eventId/time stable?
    |
    v
JSON Schema / Avro / Protobuf validation
    '-- Current writer matches approved contract?
    |
    v
Compatibility tests
    |-- Reader v2 reads writer v1?
    |-- Reader v1 reads writer v2 per policy?
    '-- Event semantically compatible?
    |
    v
ApplicationModules.verify()
    '-- No dependency rule violations?
    |
    v
@ApplicationModuleTest + PublishedEvents
    '-- Producer publishes right type/version?
    |
    v
Broker integration test
    |-- Real topic/key/headers/format?
    |-- Schema ID and payload?
    '-- Rollback/retry/replay if required?
    |
    v
Merge when required gates PASS
```

With a schema registry, verify compatibility against the **actual policy** before updating production schemas. With transitive compatibility, check not only against the latest v1, but across relevant historical versions as well.

CI must **actually run** `ModularityTests`, contract tests, and selected integration tests; jobs must not silently skip them via `skipTests` or filters. Likewise, a v1→v2 migration must be reviewed as a **cross-system change**, not just a Java record refactoring.

## 29. Checklist when changing an external event

| Question | Expected outcome |
| --- | --- |
| Does the event have clear meaning and timing? | Producer and consumer agree on one business fact |
| Is there a contract owner? | Owning module and approving team are clear |
| Is there a formal schema? | Governed JSON Schema, Avro, or Protobuf |
| Is there a version convention? | Type/schema/destination/envelope do not conflict |
| Do currency/time fields specify units? | Consumers do not have to guess |
| Is the change compatible? | Two-way writer/reader tests per policy |
| Removing/renaming fields or changing semantics? | Requires new version/adapter/deprecation plan |
| Any sensitive data in payload/headers? | Reviewed and removed if unnecessary |
| Is Event ID preserved across retries? | Clear idempotency rule exists |
| Do adapter/broker serialize properly? | Tests observe real wire messages |
| Are rollback/replay scenarios covered? | Appropriate consistency and recovery tests |
| Is there a CI gate? | Schema/compatibility violations block merge |

Especially when **retiring an old version**, know which consumers still subscribe and how long they may replay historical data. Removing `@Externalized` from v1 as soon as v2 exists can break an unmigrated consumer.

## 30. Exercises and answers

### Exercise 1 — Adding an optional field

Producer v2 adds `sourceChannel` to JSON; consumer v1 is configured to fail on unknown properties.

**Question:** Can we declare the change backward/forward compatible?

**Answer:** **No.** Consumer v1 may reject messages from writer v2. Either adjust the reader policy or version/route, and test against real instances before rollout. "Adding a field" is generally safe only when older consumers accept unknown fields.

### Exercise 2 — Distinguishing compatibility directions

Reader v2 can read data from writer v1. Reader v1 cannot read data from writer v2.

**Question:** Which direction is compatible?

**Answer:** There is **backward compatibility** (new reader reads old writer); **not forward compatibility**. It cannot be called full compatibility.

### Exercise 3 — Removing the currency field

Event v1 had `amountMinorUnits` and `currency`. The producer drops `currency` while still publishing to the v1 topic.

**Question:** What is the risk?

**Answer:** Older consumers may be unable to determine the currency unit and fail or miscalculate revenue. This is an unsafe contract change; evaluate a new version or transition period with a proper schema.

### Exercise 4 — Changing meaning without changing type

`amountMinorUnits` previously meant gross captured amount; the producer changes it to net amount after fees while keeping it a `long`.

**Question:** Is JSON Schema validation sufficient protection?

**Answer:** **No.** Keeping the same integer type can still break the **semantic contract**. Introduce a new event version/fields such as `grossMinorUnits`, `feeMinorUnits`, `netMinorUnits`, along with business contract tests.

### Exercise 5 — `specversion` and business version

A CloudEvents message has `"specversion": "1.0"` and `"type": "orders.payment-captured.v2"`.

**Question:** Is there a conflict?

**Answer:** **No.** `specversion` describes the CloudEvents specification version; the v2 suffix describes the business event version. Those two version axes are independent.

### Exercise 6 — Kafka key

The Java record has an `orderId` field and `@Externalized("orders.payment-captured.v1")`.

**Question:** Is that enough to conclude the Kafka key equals `orderId`?

**Answer:** **Not yet.** You must configure routing/keys per the adapter and inspect messages on the broker. The annotation's destination string does not by itself prove the key or partition.

### Exercise 7 — Dual-publish

During migration, the producer emits `PaymentCapturedV1` and `PaymentCapturedV2` for the same payment, and analytics subscribes to both topics.

**Question:** What bug can occur?

**Answer:** The consumer may double-count revenue. Recognize these as two representations of the **same business fact**, define identity/correlation and a deduplication strategy, and test before rollout.

### Exercise 8 — Replaying from history

After deploying consumer v2, it replays `PaymentCapturedV1` events stored from last month.

**Question:** Which test is critical?

**Answer:** Verify **reader v2 reads writer v1** with historical data/schemas, including missing/default fields and timestamp/amount formats. Testing only newly produced v2 events is insufficient.

### Exercise 9 — Registry and duplicate delivery

The broker received the v1 message, yet the app crashed before marking the publication complete; recovery resends the message.

**Question:** Does the schema version prevent duplicates?

**Answer:** **No.** Versioning only defines the contract; a stable `eventId`, idempotent consumer, and appropriate transaction/unique constraint are needed to prevent duplicate side effects.

### Exercise 10 — Adding sensitive data

A developer adds `customerEmail` to event v1; JSON Schema allows additional properties and consumers still parse it.

**Question:** Should this be merged because it is technically compatible?

**Answer:** **Not automatically.** This widens published data, requiring data minimization/privacy/ACL reviews and confirmation that consumers genuinely need it; technical compatibility does not override access permissions.

## 31. Summary

**External event format** encompasses payload, metadata/envelope, and transport details. **External event versioning** is not merely a `v1` suffix; it is a commitment on **types, semantics, schemas, and how older/newer consumers read data**. Whether using JSON, Avro, or Protobuf, enforce matching compatibility rules, coordinated versioning/deprecation, and contract tests against real wire representations.

In Spring Modulith, `@Externalized` and adapters help move events out of the JVM to external transports, yet **do not automatically guarantee schema compatibility, Kafka keys, exactly-once delivery, or data publication authorization**. Producers should use integration events with stable fields, unambiguous IDs/units/timestamps, decoupled from internal entities, preserving event identity across retries.

To prevent regressions, use **`ApplicationModules.verify()`** for module boundaries, **`@ApplicationModuleTest`/`PublishedEvents`** for published events, **schema/consumer compatibility tests** for versioning, and **broker/transaction/failure integration tests** for real wire messages. Put all required checks into **CI quality gates** so a "small" JSON change does not disrupt dependent systems.

## References

- [Spring Modulith — Application Events & Event Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [CloudEvents — Specification](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md)
- [JSON Schema — Specification](https://json-schema.org/specification)
- [Apache Avro — Specification](https://avro.apache.org/docs/current/specification/)
- [Protocol Buffers — Updating a Message Type](https://protobuf.dev/programming-guides/proto3/#updating)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/)
