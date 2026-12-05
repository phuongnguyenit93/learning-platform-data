# Compatibility Guarantees for Event Contracts in Spring Modulith

## 1. Why Does an Event Need a Compatibility Guarantee?

A Spring Modulith application can be divided into `order`, `billing`, `inventory`, and `notification` modules. When `order` publishes `OrderConfirmed`, other modules can handle that event without directly calling `order`'s internal services. This reduces coupling and protects business boundaries.

However, that independence is sustainable only when **the event contract is sufficiently stable**. Suppose the `order` module initially emits:

```json
{
  "eventId": "53c1ba94-15a9-48ba-8e49-e7cde3237c0a",
  "orderId": "f4d22519-ac9d-42b6-9134-18c24a6c76a8",
  "totalAmount": 150000,
  "currency": "VND"
}
```

After a refactor, the publisher renames `orderId` to `purchaseId`, or silently switches `totalAmount` from **VND** to **thousands of VND**. Old consumers may fail to find the required field, or still parse the data yet miscalculate. With after-commit listeners, issues can even surface **after the application is deployed**: the registry stores an old publication, the listener fails, and it must be replayed once consumer code has already upgraded.

A **compatibility guarantee** clearly specifies which changes a publisher may make while supported consumers can still read and process events with accurate semantics. The guarantee must cover **data structure**, **business semantics**, and **event delivery behavior**, not merely whether JSON deserializes without throwing.

The goal of this lesson in the **Event Contracts** chapter of **SPRING_MODULITH_APPLICATION_EVENTS** is to help you:

- Distinguish backward, forward, and full compatibility along with their concrete limits.
- Design event Java records/DTOs with clear evolution rules and defaults.
- Know when you can add fields and when you must create a new contract version.
- Understand the impact of Spring Modulith's Event Publication Registry, after-commit listeners, and retries on legacy events.
- Write contract tests, replay tests, and safe rollout plans when publishing/consuming modules change.

> **Limitation to remember:** Spring Modulith provides application event mechanics, module boundaries, and a registry for supported publications. It **does not by default guarantee** that every Java event type remains compatible across all versions, nor does it automatically upcast legacy events to a new schema. The development team itself must define the contract and test those guarantees.

## 2. Backward, Forward, and Full Compatibility

Let `P1` be data produced by publisher version 1 and `P2` be data produced by version 2; let `C1` and `C2` be consumers reading the old and new versions.

| Term | What Must Be Proven | Illustrative Scenario |
| --- | --- | --- |
| **Backward compatibility** | New consumer `C2` still reads and understands old event `P1` | New listener version processes publications saved before an upgrade |
| **Forward compatibility** | Old consumer `C1` still reads and understands new event `P2` | Publisher added an optional field while old consumer has not upgraded |
| **Full compatibility** | Both `C2(P1)` and `C1(P2)` work properly | Team wants to deploy readers and writers without strict ordering |
| **Breaking change** | One or more supported reader/writer pairs stop working properly | Removing a required field, changing data type, altering monetary meaning |

Diagram of reading combinations:

```mermaid
flowchart LR
    P1["Publisher v1 / Old event"] -->|"backward?"| C2["Consumer v2"]
    P2["Publisher v2 / New event"] -->|"forward?"| C1["Consumer v1"]
    P1 --> C1
    P2 --> C2
```

A change is compatible only under **specific conditions**:

- Readers can ignore unknown fields or have explicit extensibility rules.
- New fields are optional, or have a semantically valid default when reading legacy data.
- Meanings and published values of existing fields remain unchanged.
- Consumers' assumptions regarding emission timing, execution multiplicity, and transaction relationship remain satisfied.
- The actual storage format and deserialization mechanism support those changes.

For example, adding `campaignCode` **can** be compatible; yet if an old consumer uses a JSON parser configured by default to reject unknown fields, it can still fail. Likewise, successful JSON parsing does not guarantee that substituting a missing value will avoid business bugs.

### 2.1. Compatibility Applies to Supported Version Pairs

There is no "absolute compatibility" with every consumer that has ever existed. A guarantee must define scope, such as:

> "Across two consecutive application versions, the `OrderConfirmed` producer preserves required fields and semantics; new fields are added only as optional. New consumers can read serialized events retained from the previous version. Schema-breaking changes are published under a new event type/version."

The example above is a **suggested policy**, not a guarantee built into Spring Modulith. Teams may choose a longer support window based on publication lifetime, external consumers, data-retention rules, and real migration timelines.

## 3. Three Compatibility Layers to Consider

### 3.1. Data Compatibility (Wire/Storage Compatibility)

This is the ability to read a serialized event (e.g., JSON, Avro, or Protobuf) when writer and reader schemas differ in version.

Questions to ask:

- Which fields are required? Which may be absent or null?
- Are field names, data types, number formats, and timestamp formats stable?
- How do readers handle unknown fields, unknown enums, and unknown event types?
- Does the persisted format embed Java class names or Java type metadata?
- Can pre-upgrade event records still deserialize after renaming a class or package?

### 3.2. Java API Compatibility (Source/Binary Compatibility)

Spring Modulith runs inside a Java/Spring Boot application, so events are typically classes or records imported directly by other modules. Even when JSON is compatible, changing Java code can break callers.

For example, given:

```java
public record OrderConfirmed(
        java.util.UUID orderId,
        String currency) {}
```

If you add a `campaignCode` record component, **the canonical constructor signature changes**. Existing Java calls `new OrderConfirmed(orderId, "VND")` no longer compile unless a compatibility constructor is provided. Previously compiled bytecode loaded alongside the new class without the old constructor can also fail binary linkage.

In a modular monolith deployed as a single artifact, rebuilding all modules catches many source errors. Yet the application may still need to read **publications saved by a prior version** or share event DTOs with external systems. Thus checking Java source code does not replace testing legacy data.

### 3.3. Behavioral and Business-Semantic Compatibility

Suppose `OrderConfirmed.totalAmount` remains `BigDecimal` and JSON stays valid, yet the publisher silently changes its meaning from **tax-inclusive total** to **pre-tax subtotal**. No parser will catch this bug.

Similarly, changing an event from "order committed successfully" to "order request received, may still roll back" breaks **emission-timing semantics**, even without adding or removing a single field.

A sound guarantee therefore specifies:

| Aspect | What to Document in the Contract |
| --- | --- |
| What does the event state? | A business fact that occurred, not an unconfirmed intent |
| When is it emitted? | After which business step; whether tied to a transaction/commit |
| Monetary units and types | E.g., `BigDecimal totalAmount` in `currency` units, not thousands |
| Identity | Dedicated `eventId` per domain event; `orderId` is the business entity ID |
| Time | ISO-8601/UTC or specific timezone; whether publish time differs from occurrence time |
| Duplicates and retries | How consumers handle redelivery; which key governs idempotency |
| Ordering | Whether ordering across multiple events for the same `orderId` is guaranteed |
| Security and retention | Whether payloads carry personal data; how long history is retained |

## 4. Sample Contract: First Version of OrderConfirmed

Consider project `com.example.shop` with module `order` owning the event and `billing` listening. Packages are organized by domain:

```text
com.example.shop
├── ShopApplication.java
├── order/
│   ├── OrderConfirmed.java           ← API of the order module
│   ├── OrderManagement.java
│   └── internal/
│       └── OrderRepository.java
└── billing/
    └── internal/
        └── OrderConfirmedListener.java
```

The application bootstrap class in package `com.example.shop`, for example:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

With Gradle, the project needs appropriate Spring Boot, Spring Modulith, and JUnit/Jackson dependencies. An illustrative dependency set (versions resolved by compatible dependency management/BOM):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    implementation 'org.springframework.modulith:spring-modulith-events-api'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

When using Jackson in application code, ensure Jackson annotations/databind are present via appropriate dependencies. A persistent Event Publication Registry also requires its adapter/backend and database configuration; these dependencies alone do not imply publications are durably persisted.

In the first contract, the event has four fields:

```java
package com.example.shop.order;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.math.BigDecimal;
import java.util.UUID;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        BigDecimal totalAmount,
        String currency) {}
```

Corresponding serialized JSON (illustrative format):

```json
{
  "eventId": "53c1ba94-15a9-48ba-8e49-e7cde3237c0a",
  "orderId": "f4d22519-ac9d-42b6-9134-18c24a6c76a8",
  "totalAmount": 150000,
  "currency": "VND"
}
```

In this example, we explicitly define:

1. `eventId` is the immutable ID of **the event occurrence**, not the order's ID.
2. `orderId` is the business ID of the confirmed order.
3. `totalAmount` is the **total amount in VND**, not in "thousands of VND"; `BigDecimal` is used instead of `double` to avoid typical binary floating-point rounding errors.
4. `currency` follows a standard currency code accepted by the application, e.g., `"VND"`.
5. The event states that **the order has been confirmed under the publisher's business transaction**, not that an invoice has been issued or an email sent.
6. Consumers may receive the same `eventId` again on redelivery and must handle duplicates safely.

`@JsonIgnoreProperties(ignoreUnknown = true)` instructs a Jackson reader to ignore unknown properties when deserializing **this specific type**. The annotation does not govern all serializers, does not apply to non-Jackson consumers, and does not guarantee the semantics of new fields.

### 4.1. Exposing Events in the API Package

`order.OrderConfirmed` lives directly in the root `order` package, so under Spring Modulith's default closed-module rules, `billing` can use it as public API. If the event were placed in `order.internal` yet still imported from `billing`, `ApplicationModules.verify()` would report a boundary violation.

If you prefer an `order.events` package, expose an appropriate named interface. That mechanism controls **module dependency visibility**, which differs from ensuring **event data version compatibility**. Both requirements must be satisfied.

## 5. Contract Change Evaluation Matrix

The table below provides a decision guide **assuming JSON and consumers designed for evolution**. "Potentially compatible" changes always require contract tests and semantic rules.

| Producer Change | Default Assessment | Condition or Handling |
| --- | --- | --- |
| Adding an **optional** `campaignCode` field | Potentially full-compatible | Old readers ignore new field; new readers have a valid default when absent |
| Adding a **required** `paymentMethod` field | Likely breaks backward compatibility | Legacy events lack the field; requires default or new event version |
| Removing `currency` field | Breaking for readers using it | Retain old field until support expires or create a new contract |
| Renaming `orderId` to `purchaseId` | Breaking | Dual-read/alias during transition or new type |
| Changing `totalAmount` from number to string | Breaking for typed parsers/schemas | Do only with intentional migration and tests |
| Changing `totalAmount` meaning from "tax-inclusive" to "pre-tax" | **Semantic breaking change** | New contract name and version; never alter silently |
| Adding a `status` enum value | Potentially breaking | Old consumers must have an `UNKNOWN`/fallback branch |
| Renaming event type from `OrderConfirmed` to `OrderAccepted` | Breaking if listeners subscribe strictly to old type | Needs transition period, routing/mapping support |
| Adding a new consumer | No payload change | Still increases publications and requires idempotency tests |
| Changing publisher to emit before commit instead of after commit | Timing/semantic breaking change | Re-evaluate transactions and consumer reactions |
| Changing event ID when retrying the same publication | Identity breaking change | Retries must preserve original event ID; attempt count is operational data |
| Renaming the event's Java package/class | High risk | Imports, persisted type metadata, and listener routing may break |

### 5.1. "Adding an Optional Field" Still Requires Verification

A change is truly safe only if:

- **New producers** emit the optional field when known.
- **Old consumers** can ignore unknown fields (or serialization defines how they are handled).
- **New consumers** do not mandatorily depend on that value when reading legacy events.
- If the field is missing and a default is applied, that default does not distort business outcomes.
- When events reside in a registry or audit log, the deserializer handles the version being read.

For example, adding `campaignCode` can default to `null` meaning "none or not provided"; never default it to `"FREE_ORDER"`, as doing so would alter business value when replaying legacy events.

## 6. Extending a Record Compatibly

Keep the type name `OrderConfirmed`, add optional `campaignCode`, and preserve the four original fields' names, types, and semantics:

```java
package com.example.shop.order;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        BigDecimal totalAmount,
        String currency,
        String campaignCode) {

    public OrderConfirmed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(totalAmount, "totalAmount");
        Objects.requireNonNull(currency, "currency");

        if (totalAmount.signum() < 0) {
            throw new IllegalArgumentException("totalAmount must be >= 0");
        }
        if (currency.isBlank()) {
            throw new IllegalArgumentException("currency is required");
        }

        // Absent or blank string means no campaign.
        campaignCode = campaignCode == null || campaignCode.isBlank()
                ? null
                : campaignCode;
    }

    // Preserve the four-argument constructor for existing Java callers.
    public OrderConfirmed(
            UUID eventId,
            UUID orderId,
            BigDecimal totalAmount,
            String currency) {

        this(eventId, orderId, totalAmount, currency, null);
    }
}
```

Key points:

- Old JSON missing `campaignCode` is deserialized with `null` by standard record-aware Jackson, then normalized by the compact constructor.
- New JSON containing `campaignCode` can still be read by **old consumers configured to ignore unknown fields** using the four-field record.
- The four-argument constructor preserves `new OrderConfirmed(eventId, orderId, totalAmount, currency)` in new Java code while keeping the old signature for prior callers.
- New consumers must still handle `campaignCode == null`; do not convert it from "optional" to "required" simply because the new producer usually populates it.
- Keeping the constructor solves only part of **Java API** compatibility. A record also changes `equals()`, `hashCode()`, `toString()`, and component count; code relying on component count, reflection, schema generators, or persistence serializers still needs checking.

**Do not infer that every record becomes compatible merely by adding an old constructor.** This example uses **Jackson with Java record support** to illustrate one option; other serializers may have different creator rules, required-field behavior, and type metadata.

### 6.1. Old JSON vs. New JSON

**Data before adding the field:**

```json
{
  "eventId": "53c1ba94-15a9-48ba-8e49-e7cde3237c0a",
  "orderId": "f4d22519-ac9d-42b6-9134-18c24a6c76a8",
  "totalAmount": 150000,
  "currency": "VND"
}
```

**Data after adding the field:**

```json
{
  "eventId": "53c1ba94-15a9-48ba-8e49-e7cde3237c0a",
  "orderId": "f4d22519-ac9d-42b6-9134-18c24a6c76a8",
  "totalAmount": 150000,
  "currency": "VND",
  "campaignCode": "TET2026"
}
```

Both payloads share `eventId` solely to **compare two schema representations of the same sample event**. In a real system, every **new** business event occurrence must have its own `eventId`; never share one ID across distinct events.

### 6.2. Lower-Risk Rollout Order

Adding an optional field is usually safer when deployed in sequence:

1. **Consumers first:** support missing fields, unknown fields, and legacy data.
2. **Add contract tests** reading legacy data with the new code.
3. **Producers afterward:** only once supported consumers are ready should the publisher include the new field in payloads.
4. **Monitor** deserialization errors and post-deployment event processing; if un-upgraded external consumers exist, do not assume they ignore new fields.

In a co-deployed modular monolith, several steps can ship in a single release. Even so, if **events remain stored in a registry**, un-upgraded consumers exist, or events are externalized to other systems, think in terms of coexisting reader/writer versions.

## 7. Contract Tests for Both Directions of Compatibility

A more meaningful check than merely compiling the project is using **golden events**: frozen JSON fixtures from every supported producer/consumer version. Example using Java 17+, JUnit 5, and Jackson.

Create `src/test/java/com/example/shop/order/OrderConfirmedCompatibilityTests.java`:

```java
package com.example.shop.order;

import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderConfirmedCompatibilityTests {

    private final ObjectMapper mapper = new ObjectMapper();

    private static final String EVENT_ID =
            "53c1ba94-15a9-48ba-8e49-e7cde3237c0a";

    private static final String OLD_JSON = """
        {
          "eventId": "53c1ba94-15a9-48ba-8e49-e7cde3237c0a",
          "orderId": "f4d22519-ac9d-42b6-9134-18c24a6c76a8",
          "totalAmount": 150000,
          "currency": "VND"
        }
        """;

    private static final String NEW_JSON = """
        {
          "eventId": "53c1ba94-15a9-48ba-8e49-e7cde3237c0a",
          "orderId": "f4d22519-ac9d-42b6-9134-18c24a6c76a8",
          "totalAmount": 150000,
          "currency": "VND",
          "campaignCode": "TET2026"
        }
        """;

    // Acts as the legacy contract reader in this example.
    @JsonIgnoreProperties(ignoreUnknown = true)
    private record OldOrderConfirmed(
            UUID eventId,
            UUID orderId,
            BigDecimal totalAmount,
            String currency) {}

    @Test
    void newReaderAcceptsOldJsonWithoutCampaignCode() throws Exception {
        OrderConfirmed event =
                mapper.readValue(OLD_JSON, OrderConfirmed.class);

        assertEquals(UUID.fromString(EVENT_ID), event.eventId());
        assertEquals(new BigDecimal("150000"), event.totalAmount());
        assertEquals("VND", event.currency());
        assertNull(event.campaignCode());
    }

    @Test
    void oldTolerantReaderAcceptsNewOptionalField() throws Exception {
        OldOrderConfirmed event =
                mapper.readValue(NEW_JSON, OldOrderConfirmed.class);

        assertEquals(UUID.fromString(EVENT_ID), event.eventId());
        assertEquals(new BigDecimal("150000"), event.totalAmount());
        assertEquals("VND", event.currency());
    }

    @Test
    void newReaderPreservesNewField() throws Exception {
        OrderConfirmed event =
                mapper.readValue(NEW_JSON, OrderConfirmed.class);

        assertEquals("TET2026", event.campaignCode());
    }

    @Test
    void legacyJavaConstructorStillWorks() {
        var event = new OrderConfirmed(
                UUID.randomUUID(),
                UUID.randomUUID(),
                new BigDecimal("150000"),
                "VND");

        assertNull(event.campaignCode());
    }
}
```

This test proves a **specific** case: the JSON payloads and two readers shown in code. It does not prove every legacy external consumer is compatible, nor that Spring Modulith successfully deserializes publications from the database.

A thorough contract test suite should also verify:

- JSON missing **required** fields is rejected rather than creating an object with silently wrong data.
- JSON with unknown fields is read per policy.
- `totalAmount`, `currency`, and `eventId` values retain their meaning across serialization/deserialization.
- Consumers handle `campaignCode = null`, blank strings (if permitted), and valid values.
- The `ObjectMapper` configured in tests matches or comes from the serializer **actually** used at runtime when testing replay capability.
- If code uses a non-Jackson serializer or strict binding settings, write tests matching that serializer.

## 8. When Must You Create a New Event Version?

A new contract is the safe choice when a change **cannot reasonably be expressed as adding an optional field**. For instance, the business splits "order confirmed" into a two-step workflow of "request accepted" and "payment confirmed"; altering `OrderConfirmed` while keeping old consumers would cause listeners to act at the wrong milestone.

One approach is publishing a separate event type, such as:

```java
package com.example.shop.order;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

// Already-published contract, retained to read still-supported events/consumers.
public record OrderConfirmedV1(
        UUID eventId,
        UUID orderId,
        BigDecimal totalAmount,
        String currency) {}
```

```java
package com.example.shop.order;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

// New contract illustrating an event with different semantics:
// request accepted, without guaranteeing payment has completed.
public record OrderAcceptedV2(
        UUID eventId,
        UUID orderId,
        BigDecimal requestedAmount,
        String currency,
        Instant acceptedAt) {}
```

The two snippets represent **two separate Java files** in the `order` package. In real code, do not put both `public` declarations in the same file.

Because semantics differ, `OrderAcceptedV2` should be treated as a **new event type**, rather than merely renaming a class and expecting old listeners to behave as before.

### 8.1. Three Strategies for Handling Breaking Changes

| Strategy | When Appropriate | What Must Be Managed |
| --- | --- | --- |
| **New event type** like `OrderAcceptedV2` | Semantics changed substantially or old consumers cannot understand it | Update publishers/listeners; sunsetting process for old type |
| **Adapter/upcaster** for persisted data | Old events still need replay into the new model | Well-grounded data transformation rules; handling underivable fields |
| **Time-boxed parallel v1/v2 support** | Consumers must migrate on different schedules | Avoid duplicate side effects; set end date and measure v1 traffic |

An **upcaster** reads old data and transforms it into a representation new code understands. This mechanism **must be built and configured for your actual serializer and event store**. Spring Modulith does not provide a built-in universal migration ruleset for all user-defined event types.

Do not silently "fix" an old event by fabricating data that never existed. For instance, if v1 lacked `acceptedAt`, filling in replay time as `acceptedAt` falsifies the business timestamp. Leave the field unknown per policy, enrich from reliable historical data, or maintain a dedicated adapter for old events.

### 8.2. Be Careful When Dual-Publishing

During a transition period, a publisher may temporarily emit both `OrderConfirmedV1` and `OrderAcceptedV2` for the same business activity. If both events reach a consumer that creates an invoice or sends an email, the consumer might execute the action **twice**.

Therefore, clarify:

1. Do the two events describe the exact same business occurrence or two distinct milestones?
2. Which consumers still subscribe to v1, and which have migrated to v2?
3. Is there a **business occurrence ID** or cross-version idempotency key when both represent the same action?
4. Test migration with pending publications, retries, and application restarts.
5. When are we certain no consumers still need v1 and no unprocessed v1 data remains?

Do not assume that because v1 and v2 have distinct `eventId` values, `eventId`-based idempotency prevents business duplication: if both express the same action, use a **stable business identifier** for cross-version deduplication.

## 9. Spring Modulith-Specific Context

### 9.1. In-JVM Internal Events

With `ApplicationEventPublisher`, an event object is a Java object dispatched to registered listeners in the Spring application context. In a simple flow without persistence or externalization, consumers receive an object of the exact same Java type with no network JSON serialization step.

This changes the risk profile compared to a broker:

- Modules built and deployed together have direct Java dependencies checked by the compiler.
- Adding a record component may require updating direct callers/consumers in the same build.
- Listeners subscribe by the published Java type; removing or renaming a class or package can break compilation of importing code.
- **That does not make contracts timeless**: persisted publications or external consumers may still rely on old data or types.

### 9.2. Event Publication Registry and Legacy Publications

Spring Modulith provides the **Event Publication Registry** to track publications for supported transactional listeners. When configured with a persistence backend, the registry stores metadata to track incomplete publications; a publication can be reprocessed after failures or restarts depending on configuration and version.

Suppose:

```mermaid
sequenceDiagram
    participant O as order v1
    participant R as Publication Registry
    participant B as billing
    participant D as Deployment

    O->>R: Persist OrderConfirmed v1 publication
    O-->>B: Deliver event after commit
    B--xR: Listener fails, incomplete
    D->>B: Deploy billing v2
    R-->>B: Replay v1 publication
    Note over R,B: v2 must read and process v1
```

At replay time, the running code is **the new consumer**, while the data was created by **the old producer**. Thus backward compatibility is a real requirement even inside a single-artifact modular monolith.

Easy-to-miss details:

- A persistence implementation/serializer may store payloads alongside **Java class names** or type metadata. Renaming a package/class or deleting an old class can break deserialization of historical events.
- One event delivered to multiple listeners can correspond to multiple publication records. Changing a listener's identity can affect how infrastructure identifies pending work.
- Database setup, serialization, cleanup, completion, and resubmission behavior vary by version and adapter. Do not infer from this article that **every publication retries automatically**.
- The Event Publication Registry aids delivery reliability, yet **does not convert old event schemas into new schemas** and does not replace idempotency for external side effects.

Before deleting a v1 class, changing its FQCN, or altering required structure, determine **whether serialized v1 publications still exist** and build a safe handling path for them. Test against the actual registry backend and serializer used by the application, not just an ad-hoc `ObjectMapper`.

### 9.3. After-Commit Listeners and "Behavioral Compatibility"

Consumer example:

```java
package com.example.shop.billing.internal;

import com.example.shop.order.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedListener {

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        // Add idempotency, validate orderId, and
        // create the invoice per real business rules.
        if (event.campaignCode() != null) {
            // Optional field; may not exist in legacy events.
        }
    }
}
```

`@ApplicationModuleListener` combines a post-commit transactional listener, asynchronous execution, and a separate transaction per Spring Modulith mechanics. Events must be published inside an appropriate source transaction for default listeners to fire after commit; publishing from non-transactional code may prevent the listener from running under `@TransactionalEventListener`'s default semantics.

If a publisher changes emission timing from **after successfully saving the order** to **immediately upon receiving the request before commit is assured**, the payload may look identical while the listener ends up invoicing cancelled orders. That is a breaking change to the **business commitment**.

### 9.4. Events Externalized Beyond the JVM

When using Spring Modulith event externalization or broker/HTTP integration, the contract becomes a **wire contract** across processes. Explicitly define:

- Whether external event type names are stable and independent of Java FQCNs.
- Which JSON/schema headers, format, and naming policies are used.
- Whether older readers ignore new fields or reject them.
- Whether there is a schema registry, golden fixtures, envelope version, or version-based routing.
- Whether broker latency/retention windows can outlast application deployment cycles.

Do not assume external event types are derived by one fixed algorithm: naming, routing, serialization, and headers depend on the externalization mechanism and application config. Treat the protocol published to subscribers as a contract requiring dedicated tests.

## 10. Compatibility Commitments for Identity, Ordering, and Retries

An event contract often includes more than domain fields. Metadata may include `eventId`, `correlationId`, `causationId`, `occurredAt`, and a `schemaVersion` field when needed:

```json
{
  "type": "shop.order.confirmed",
  "schemaVersion": 1,
  "eventId": "53c1ba94-15a9-48ba-8e49-e7cde3237c0a",
  "correlationId": "c4168fb1-832d-4367-a9ce-6a1c6ac4ed95",
  "causationId": "71e8662c-706a-4ae1-982e-0c3247ca441d",
  "occurredAt": "2026-01-10T10:15:30Z",
  "payload": {
    "orderId": "f4d22519-ac9d-42b6-9134-18c24a6c76a8",
    "totalAmount": 150000,
    "currency": "VND"
  }
}
```

This is an **illustrative application-designed envelope**. `schemaVersion` and these IDs are not default fields automatically injected by Spring's `ApplicationEventPublisher` into every event.

Commitments to clarify:

| Attribute | Recommended Commitment |
| --- | --- |
| `eventId` | Redelivering the same domain event preserves the same ID; a new event gets a new ID |
| `correlationId` | Events in the same workflow link through a stable ID |
| `causationId` | Points to the direct cause per command/event conventions |
| `occurredAt` | Timestamp when the business fact was recorded; never overwritten with retry time |
| `schemaVersion` | Indicates serialization contract version, **not** delivery attempt count |
| Processing order | Without an explicit ordering mechanism, consumers must not assume global ordering |
| Duplicate delivery | Consumers must implement idempotency when repeated side effects cause harm |
| After-commit delivery | When committing to after-commit listeners, publishers/consumers must test rollback |

**Event ID is not publication ID.** The registry can manage multiple publications for a single event, one per matching listener. `eventId` belongs to the domain event; the database/publication row ID serves infrastructure and the two must not be conflated.

### 10.1. Idempotency Is Part of Compatibility

Suppose a listener already generated an invoice successfully, then crashed before recording publication completion. After restart, the event may be redelivered. If new code accidentally drops the `(listener, eventId)` check or changes the deduplication key without migration, the consumer's behavior is no longer compatible with prior data/side effects.

To implement idempotency:

1. Keep `eventId` immutable across reprocessing of the same event.
2. Persist processing markers keyed by consumer and event ID when appropriate.
3. When sharing the same database, place the marker and business update in an appropriately atomic transaction.
4. For external side effects (email, payments), use destination idempotency keys/reconciliation state if available; a local DB transaction **does not create exactly-once across two systems**.
5. For v1/v2 dual-publishing representing the same action, use a cross-version business key because two distinct events may carry different `eventId` values.

## 11. Safe Workflow for Changing and Rolling Out Contracts

A change can be organized into four phases:

```mermaid
flowchart TD
    A["Propose event change"] --> B["Classify additive vs. breaking"]
    B --> C["Identify consumers and legacy publications"]
    C --> D["Write golden fixtures and contract tests"]
    D --> E{"Old/new readers interpret properly?"}
    E -->|"Yes"| F["Deploy readers tolerant of legacy data"]
    E -->|"No"| G["Design new version or adapter"]
    G --> D
    F --> H["Deploy publisher changes"]
    H --> I["Monitor deserialization, retries, completion"]
    I --> J["Retire old version support when safe"]
```

### 11.1. Preflight Before Changing an Event

- Identify the **owner**: which module creates and is accountable for the event.
- Inventory **internal consumers** in code plus any externalized consumers.
- Check the lifetime of pending events in the registry, queues, audit logs, or outbox.
- Verify active Java/Spring/Jackson/serializer versions; never assume every parser handles unknown fields identically.
- Check which transaction publishes the event and whether listeners run after commit.
- Explicitly choose **compatible extension**, **new event type**, or **adapter**.
- Define observable criteria for ending legacy version support.

### 11.2. When Only Adding an Optional Field

With independently lifecycle-managed consumers, the safer order is usually:

1. **Consumers first:** support missing fields, unknown fields, and legacy data.
2. **Producers afterward:** start populating the optional field.
3. **Observe:** deserialization error rate, listener retries, incomplete publications, business errors, and duplicate side effects.
4. **Verify support scope:** confirm all supported consumers meet the new commitment before tightening requirements.

For modules built into the same Spring Boot artifact, code can ship together, yet golden fixtures from old events should still verify persisted data.

### 11.3. When Making a Breaking Change

1. Publish a new event type/schema version with explicit semantics.
2. Build an adapter/upcaster if legacy data maps faithfully, or maintain a dedicated handling path for v1.
3. Migrate consumers individually and test failures, rollbacks, and restarts.
4. During dual-publishing, guard against duplicate side effects.
5. Retire v1 support only once v1-dependent consumers have migrated and pending publications/historical data have a clear strategy.

Changing schemas and deleting backlogged records to "solve" deserialization errors is a serious business/retention decision requiring proper recovery mechanisms and approval. In standard workflows, prioritize **preserving readability of legacy data** and migrating under control.

## 12. Multi-Layer Testing

A single JSON test does not confirm full compatibility. Split tests by objective:

| Test Group | Question | Example |
| --- | --- | --- |
| **Schema/serialization contract test** | Can the current reader parse payloads from supported versions? | Jackson test with old and new golden JSON |
| **Semantic test** | Does omitting an optional field yield accurate processing? | `campaignCode = null` does not apply a fake discount |
| **Architecture test** | Do consumers depend only on public event APIs? | `ApplicationModules.of(ShopApplication.class).verify()` |
| **Publisher test** | Is the event emitted under the right business conditions? | Successful order confirmation publishes `OrderConfirmed` |
| **Listener integration test** | Do legacy events still trigger listeners properly after commit? | Replay legacy event through real event-handling config |
| **Registry recovery test** | Are old incomplete publications read and retried post-deploy? | Save with v1 code, upgrade to v2, recover against test backend |
| **Idempotency test** | Does receiving an event twice cause double side effects? | Two attempts with the same `eventId` create only one invoice |
| **External contract test** | Can external subscribers read the new schema? | Partner consumer-driven contracts / golden events |

### 12.1. Architecture Tests with Spring Modulith

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test catches boundary violations and cyclic module dependencies. It **does not know** whether legacy JSON deserializes into a new record, nor does it automatically detect semantic changes like switching currency units.

### 12.2. Testing Publishers and Listeners After Commit

When using `@ApplicationModuleListener`, integration tests must:

- Configure a real Spring transaction manager and persistence, publishing events inside an actual source transaction.
- Verify listeners process only events from **committed** transactions, not rolled-back ones under default settings.
- Test serialized, stored, and redelivered legacy events against **the real registry backend in use**.
- Verify `eventId`, `correlationId`, and `causationId` metadata remain unchanged across retries.
- Verify failures in one or more consumers do not cause unintended duplicate side effects.

If the project configures `@TransactionalEventListener(fallbackExecution = true)` or another listener style, those assumptions may shift; document them explicitly in the contract and test against actual deployment configuration.

### 12.3. Manage Golden Fixtures Like a Public API

For each supported event type, store sample payloads:

```text
contracts/
└── order-confirmed/
    ├── v1-minimal.json
    ├── v1-with-optional-fields.json
    ├── v2-minimal.json
    ├── invalid-missing-order-id.json
    └── README.md
```

This is an **illustrative project structure**, not files you must create within this lesson's scope. Each fixture should document version, producer, business assumptions, and expected consumer behavior. When bumping versions, never edit v1 fixtures to "make tests pass"; if v1 was actually emitted in production, the fixture must continue reflecting that version.

## 13. Common Compatibility Pitfalls

| Mistake | Why Dangerous | Remedy |
| --- | --- | --- |
| Running only compile checks and declaring events compatible | Current code compiles, yet legacy publications fail to read | Test deserialization/replay against previously saved data |
| Adding a new field while consumers reject unknown fields | Forward compatibility breaks | Configure tolerant readers and write contract tests |
| Giving a new field a default that alters business behavior | Schema parses, yet behavior is wrong | Use a semantically accurate default or a new event version |
| Switching `totalAmount` to thousands of VND while keeping the field name | Business calculation error missed by parsers | Bump contract/version and document units explicitly |
| Renaming an event package/class without checking the registry | Legacy publications may fail deserialization | Check type metadata and migration plan |
| Assuming `@ApplicationModuleListener` means exactly-once delivery | Side effects can repeat on retries | Implement idempotency, completion tracking, and side-effect guards |
| Assuming `schemaVersion` upcasts automatically | Readers still need to map old data | Provide adapters or version-specific handling |
| Sharing `eventId` across two new v1/v2 events without rules | Breaks tracing and deduplication | Define business occurrence IDs and clear identity policies |
| Putting event classes in `internal` and letting other modules import them | Violates API/module boundaries | Move events to the API package or a named interface |
| Deleting v1 events immediately after changing the publisher | Legacy consumers and publications may still exist | Check retention, backlogs, and sunset schedule |
| Dual-publishing without controlling consumers | Double emails or double invoicing | Track subscriptions and enforce cross-version idempotency |
| Comparing field names only | Misses commit timing, ordering, duplicates, and value semantics | Write behavioral contracts and integration tests |

## 14. Hands-On Exercise: Adding a Field Without Breaking Old Consumers

**Context:** system `com.example.booking` contains `reservation`, `payment`, and `email` modules. `reservation` emits `ReservationConfirmed` with `eventId`, `reservationId`, `totalAmount`, and `currency`. `payment` records payment; `email` sends a confirmation email after commit. Legacy incomplete publications may still be pending.

### Requirements

1. Design an **optional** `couponCode` field for `ReservationConfirmed`. Rewrite the record and provide the legacy constructor so four-argument Java calls remain valid.
2. Define clearly how consumers behave when `couponCode` is absent; avoid inferring "coupon applied" from an empty value.
3. Create two JSON fixtures before and after adding the field. Write tests verifying new consumers read old payloads and old consumers ignore the new field.
4. Explain why old payloads already persisted in the Event Publication Registry may still be replayed post-deploy; identify which serializer must be tested.
5. Suppose the publisher wants to change `totalAmount` to **post-discount amount** when it was previously **pre-discount amount**. Classify the change and propose a new contract.
6. Design `eventId` and idempotency keys for `payment`, including when the listener receives the same event again after failure.
7. Run `ApplicationModules.verify()` to confirm `email`/`payment` import only `reservation`'s public event API, not internal repositories.

### Solution Guidance

`couponCode` is additive and can be compatible when old consumers tolerate unknown fields and new consumers handle missing values explicitly. Changing the meaning of `totalAmount` is a **breaking semantic change**, requiring distinct fields/contracts such as `grossAmount`/`netAmount` or a new event version with a migration plan.

When the registry replays the same `ReservationConfirmed`, the event's `eventId` must remain intact. `payment` should enforce corresponding idempotency so it never records duplicate payments. Testing current Java code alone is insufficient; test historical data against your actual serializer and persistence adapter.

## 15. Release Checklist for an Event Contract Change

Before merging or publishing a change:

- [ ] Documentation identifies the **event owner**, meaning, emission conditions, and supported consumers.
- [ ] **Required/optional** fields, defaults, units, formats, nullability, and enums are clear.
- [ ] The change is classified as **backward/forward/full compatible** or **breaking** under explicit assumptions.
- [ ] No silent changes to **business semantics**, emission timing, ordering, identity, or retry guarantees.
- [ ] Golden fixtures from all still-supported versions remain intact.
- [ ] New consumers handle legacy data; old consumers handle new data if forward compatibility is promised.
- [ ] When modifying Java records/classes, source/binary compatibility and persisted type metadata have been reviewed.
- [ ] When using a registry/broker/outbox, pending data and retention windows have been checked.
- [ ] Breaking changes have a new event type/version or a proven adapter.
- [ ] Any dual-publish window has a plan to prevent duplicate side effects and a clear end date.
- [ ] `ApplicationModules.verify()`, serialization/replay tests, after-commit tests, and idempotency tests all pass for the change.
- [ ] Monitoring covers failed publications, deserialization errors, un-migrated consumers, and legacy data handling.

**Core principle:** an event is **a contract between modules**. Spring Modulith helps modules communicate via events and track reliable publishing/delivery, yet compatibility must be safeguarded by the development team through clear schemas, semantic commitments, versioning roadmaps, and tests against legacy data. Done right, modules can evolve without accidentally breaking active consumers or publications awaiting recovery.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): application events, transactional listeners, Event Publication Registry, and communication mechanics.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): module boundaries and dependency verification.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): transaction phases and `@TransactionalEventListener` activation rules.
- [Jackson — JsonIgnoreProperties](https://fasterxml.github.io/jackson-annotations/javadoc/2.15/com/fasterxml/jackson/annotation/JsonIgnoreProperties.html): behavior for ignoring unknown fields in Jackson.
- [CloudEvents — Specification](https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/spec.md): event envelope model for external delivery, including `id`, `source`, `type`, and extension attributes.
