# Testing Application Event Contracts Across Spring Modulith Modules

## 1. Why Test Event Contracts?

In Spring Modulith, modules can communicate via `ApplicationEventPublisher` and listeners such as `@ApplicationModuleListener` instead of depending directly on each other's internal services. This communication style reduces call-site coupling, yet creates another critical dependency: **publishing and receiving modules must share the same understanding of the event's contract**.

Suppose the `orders` module emits `OrderPlaced`. The `notifications` module relies on `orderId` to send a confirmation email, and `inventory` relies on the same event to trigger stock reservation. If someone changes the meaning of `OrderPlaced` from "order recorded" to "customer just submitted an order request," both consumers may react too early even while Java code compiles cleanly. If someone else renames a field or changes the serialization format, events pending in the event publication registry may fail to deserialize.

**Contract testing** aims to detect changes that make producers and consumers incompatible in structure, semantics, and operational behavior. Within the scope of **SPRING_MODULITH_APPLICATION_EVENTS**, this lesson focuses on:

- Public event contracts: names, types, fields, nullability, versions, and sensitive data.
- Business semantics: what fact the event asserts, and where commit boundaries lie.
- Producer/consumer compatibility: how far legacy consumers understand new events and how new code reads legacy events.
- Testing publishers, listeners, after-commit transactions, retries/idempotency, and the event publication registry.
- Integrating appropriate checks into CI and contract-change review workflows.

> **Limitation:** Spring Modulith supports module detection, dependency verification, and event behavior testing; no single automated check guarantees every event change is business-compatible. Contract test suites must be designed and maintained by the development team according to your system's contract.

## 2. What Layers Make Up an Event Contract?

An event is more than a class name. The contract seen by consumers has at least five layers:

| Contract Layer | Questions to Verify | Example of a Breaking Change |
|---|---|---|
| **Shape** | Are the event name, data types, and required fields still compatible? | Changing `orderId` from `UUID` to a different object structure |
| **Semantics** | Does the event still express the committed business fact? | `OrderPlaced` emitted upon request receipt, before validation |
| **Timing** | In what context is the event published; must consumers run after commit? | Listener sends email before the order-creation transaction rolls back |
| **Delivery** | Can delivery be delayed/duplicated, fail, and replay; how do consumers react? | Resubmitted event causes two stock reservations |
| **Evolution and storage** | Can persisted legacy events still deserialize; do legacy consumers understand new events? | Renaming classes/fields prevents reading pending publications |

Distinguish three kinds of tests:

1. **Provider/producer contract test:** the publishing module verifies it emits the expected event and payload under valid business conditions.
2. **Consumer contract test:** the receiving module verifies it handles valid events accurately without relying on non-contract details.
3. **Compatibility/integration test:** verifies the contract across both sides' boundaries, storage formats, transactions, and retry/recovery scenarios.

Checking only `instanceof OrderPlaced` or passing compilation is insufficient. The Java type system catches some signature changes, yet cannot tell that "`OrderPlaced` may only be emitted after an order is accepted" or "consumers may receive the same event again."

### 2.1. Domain Events, Integration Events, and Commands

Within the same Spring Boot process, an *application event* can double as a public **domain event** across modules. When exposing events to a broker or external services, you should usually define a dedicated **integration contract** maintained by an adapter, with separate compatibility, security, retention, and deployment requirements.

| Message Type | Meaning | Contract Test Focus |
|---|---|---|
| `PlaceOrder` command | Request to place an order, which may be rejected | Preconditions, validation, response, request idempotency |
| `OrderPlaced` event | Fact that an order has been recorded | Payload and semantics, publishing authority, transaction boundaries, replay |
| `OrderPlacedIntegrationV1` | Contract emitted to external systems | Serialization, versioning, access control, cross-deployment compatibility |

Do not turn an internal Java record into a permanent wire contract simply because it "already exists." Two environments may require two distinct data models.

## 3. One Event Contract Used Throughout Examples

Suppose an e-commerce system has three modules: `orders`, `notifications`, and `inventory`. The `orders` module owns order state; the other two modules react to public events.

Conventional package layout:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java            // Public contract
│   └── internal
│       ├── Order.java
│       ├── OrderService.java       // Publisher
│       └── OrderRepository.java
├── notifications
│   └── internal
│       └── OrderNotificationListener.java
└── inventory
    └── internal
        └── StockReservationListener.java
```

Example Java record contract:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        int schemaVersion
) {
    public static final int CURRENT_SCHEMA = 1;

    public OrderPlaced {
        if (eventId == null || orderId == null || occurredAt == null) {
            throw new IllegalArgumentException("Required identifiers/time are missing");
        }
        if (schemaVersion < 1) {
            throw new IllegalArgumentException("Invalid schemaVersion");
        }
    }
}
```

This is an **illustrative contract**, not a built-in record provided by Spring Modulith. The event sits in the public `orders` package so listeners in other modules can import it without touching `orders.internal`.

| Field | Contract Commitment | What Must Not Be Inferred |
|---|---|---|
| `eventId` | Identifier of **one fact**; aids tracing/deduplication | Not every delivery has a distinct `eventId` |
| `orderId` | Identifier of the recorded order | Does not carry the full entity or guarantee payment succeeded |
| `occurredAt` | Fact creation timestamp per publisher definition | Not listener receipt time, strict commit time, or global order |
| `schemaVersion` | Contract structure version | Does not auto-upgrade old events or guarantee compatibility |

**Semantic commitment:** `OrderPlaced` is created after `orders` validates ordering rules and establishes valid state within a transaction. After-commit consumers execute only once the transaction commits successfully. It does **not** assert that payment or stock reservation has completed.

```mermaid
flowchart LR
    A["PlaceOrder command"] --> B["orders: validate + save"]
    B --> C["OrderPlaced event"]
    C --> D{"Transaction commits?"}
    D -->|"Succeeded"| E["notifications listener"]
    D -->|"Succeeded"| F["inventory listener"]
    D -->|"Rollback"| G["No AFTER_COMMIT processing"]
    E --> H["Notification side effect"]
    F --> I["Inventory side effect"]
```

## 4. Write the Contract Spec Before Writing Tests

To prevent tests from merely "snapshotting the implementation," first draft a **contract spec** containing commitments agreed upon by producer and consumers.

| Group | Rules for `OrderPlaced` | Appropriate Test |
|---|---|---|
| Name and owner | `orders` emits `OrderPlaced` when creating a valid order | Publisher/module test |
| Required fields | `eventId`, `orderId`, `occurredAt` non-null; valid version | Unit/serialization test |
| Public scope | Consumers import only `orders.OrderPlaced` or public APIs | `ApplicationModules.verify()` |
| Payload | No JPA entities, passwords, tokens, or card details | Contract reflection and serialization tests |
| Semantics | `OrderPlaced` does not mean `PaymentCaptured` | Business behavior/consumer test |
| Transactions | After-commit side effects do not run on rollback | Integration test with real transactions |
| Delivery | Same fact may be redelivered; consumers are idempotent | Retry/idempotency integration test |
| Evolution | New version and legacy events in registry remain readable | Backward compatibility test |
| Observability | Logs omit sensitive data; include event ID and consumer ID when needed | Appropriate logging/observability tests |

A good test must have a **business rationale**. For instance, testing `eventId != null` protects consumers deduplicating by event; testing "the record has exactly four fields" is helpful when a team enforces a strict field allowlist, yet can break valid additive fields. Therefore distinguish tests for **invariant requirements** from tests merely mirroring the current shape.

## 5. Testing the Structure Layer: Fields, Types, and Constraints

### 5.1. Testing Record Invariants

You can test the constructor directly without booting a Spring context:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderPlacedContractTests {

    @Test
    void rejectsMissingOrderId() {
        assertThatThrownBy(() -> new OrderPlaced(
                UUID.randomUUID(),
                null,
                Instant.now(),
                1
        )).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void rejectsInvalidVersion() {
        assertThatThrownBy(() -> new OrderPlaced(
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.now(),
                0
        )).isInstanceOf(IllegalArgumentException.class);
    }
}
```

This tests **data invariants**, not whether Spring emits the event at the right time. Constructor validation helps reject events missing required fields early, yet you must decide how to deserialize legacy events with incomplete data; avoid adding new validation that blocks recovering pending publications without a migration plan.

### 5.2. Testing a Field Allowlist When Data Security Requires It

Sometimes data-governance requirements specify that a public event may contain only approved fields. Java reflection provides a straightforward check:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Arrays;
import org.junit.jupiter.api.Test;

class OrderPlacedPayloadShapeTests {

    @Test
    void exposesOnlyApprovedFields() {
        var fields = Arrays.stream(OrderPlaced.class.getRecordComponents())
                .map(component -> component.getName())
                .toList();

        assertThat(fields).containsExactlyInAnyOrder(
                "eventId",
                "orderId",
                "occurredAt",
                "schemaVersion"
        );
    }
}
```

This test intentionally forces a review whenever fields are added, even non-breaking Java API additions. It is **not a comprehensive compatibility check**: an approved field name could still hold prohibited content, and serializers can inject additional metadata. For intentional contract extensions, update the allowlist after reviewing the change and re-run serialization tests.

### 5.3. Testing Public API Scope

The `notifications` module should reference `orders.OrderPlaced` and not import `orders.internal.OrderRepository`. Architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void respectsApplicationModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test verifies architectural constraints supported by Spring Modulith according to how application modules are configured. Passing confirms valid dependencies **under configured technical rules**, rather than verifying the meaning of `OrderPlaced`, JSON payloads, or publication recovery.

## 6. Testing Serialization and Round-Trips

Even if events travel only as Java objects inside a single Spring Boot process, the event publication registry infrastructure or integration adapters may **serialize payloads** for persistence and reprocessing. Thus testing only constructors/handlers is insufficient when production uses persistence.

### 6.1. Round-Trip Tests Using Actual Serializer Configuration

The following example uses Boot's configured `ObjectMapper` with the appropriate Java Time module for `Instant`. In a real project, if the registry uses another serializer, test **that exact serializer and configuration**.

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderPlacedSerializationTests {

    @Autowired ObjectMapper mapper;

    @Test
    void canSerializeAndReadBackEvent() throws Exception {
        var original = new OrderPlaced(
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                UUID.fromString("22222222-2222-2222-2222-222222222222"),
                Instant.parse("2026-01-02T03:04:05Z"),
                1
        );

        String json = mapper.writeValueAsString(original);
        OrderPlaced restored = mapper.readValue(json, OrderPlaced.class);

        assertThat(restored).isEqualTo(original);
        assertThat(json).contains("orderId", "occurredAt");
        assertThat(json).doesNotContain("password", "accessToken", "cardNumber");
    }
}
```

**Meaning of this test:** the event round-trips through a concrete format and familiar forbidden fields do not appear. This is not yet proof that all sensitive data is protected: `orderId` may link to personal data; logs, other serializers, or nested fields can still leak secrets.

**Execution constraints:** the example assumes Spring Boot, Jackson, and configuration supporting Java records and Java time. With newer Spring Boot releases or other serializers, adapt the test to the actual libraries. Never copy a test-only `ObjectMapper` configuration that differs from production, as tests could pass while the registry fails to read real events.

### 6.2. Testing Byte/JSON Contracts Instead of Only Comparing Objects

Round-tripping **the same new class** can pass even when old payloads fail to deserialize. Therefore add tests using recorded payloads as **contract fixtures**.

Example JSON in active use:

```json
{
  "eventId": "11111111-1111-1111-1111-111111111111",
  "orderId": "22222222-2222-2222-2222-222222222222",
  "occurredAt": "2026-01-02T03:04:05Z",
  "schemaVersion": 1
}
```

Keep this fixture stable and verify it with the exact serializer used when persisting publications. You can store fixtures in test resources during real test implementation; this lesson shows them inline to avoid depending on a specific repository layout.

When comparing JSON, distinguish **non-essential formatting differences** (key order unless consumers require it) from **contract-significant changes** (field names, types, enum values, timestamp formats). Character-by-character snapshot tests can be brittle; prefer comparing JSON trees or actual committed constraints.

## 7. Backward Compatibility and Forward Compatibility

The two directions of compatibility are often confused:

- **Backward compatibility:** **new** code still processes **old** payloads previously emitted or awaiting replay.
- **Forward compatibility:** **old** consumers still process **new** payloads during mixed-version producer/consumer rollouts.

In an in-process Spring Modulith application, modules typically deploy together; however, **persisted event publications** may hold records from prior releases. Thus backward compatibility with legacy events remains vital. Forward compatibility becomes critical with brokers, out-of-process adapters, or staggered rollouts.

| Change | Risk | Evaluation Strategy |
|---|---|---|
| Adding an optional field | Old consumers may reject unknown fields; old payloads omit the field | Test old→new and new→old; define valid defaults |
| Renaming `orderId` to `purchaseId` | Deserializers or consumers lose an expected field | Keep alias/migration/version; test legacy fixtures |
| Changing UUID to a number or differently typed string | Type/schema may fail parsing or alter identity | Define mapping; usually requires a new contract version |
| Changing the meaning of `OrderPlaced` | Code compiles while consumers make wrong decisions | Test business semantics; consider a new event |
| Removing a field already read by consumers | Old consumers fail or receive null | Check consumer ownership and deprecation roadmap |
| Renaming package/class name | Publications storing type names may fail deserialization | Test real serializer/replay; migrate type mappings |
| Adding an enum value | Exhaustive consumer switches or defaults break | Test unknown values and valid fallbacks |
| Changing timestamp/timezone format | Parsing or time interpretation breaks | Test fixtures and clear timestamp rules |

### 7.1. Example: Adding a Field While Still Reading Legacy JSON

Suppose the next release adds `sourceChannel` purely for analytics. A new record version can allow that field to be absent in legacy events:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

// Illustrative type for contract-evolution tests.
public record OrderPlacedV2(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        int schemaVersion,
        String sourceChannel
) {
}
```

When the active Jackson configuration supports Java record deserialization, a reference field absent from legacy JSON normally becomes `null`. Compatibility tests should verify this and confirm **whether `null` is permitted by business rules**:

```java
@Test
void newReaderAcceptsOldPayload() throws Exception {
    String oldJson = """
        {
          "eventId": "11111111-1111-1111-1111-111111111111",
          "orderId": "22222222-2222-2222-2222-222222222222",
          "occurredAt": "2026-01-02T03:04:05Z",
          "schemaVersion": 1
        }
        """;

    OrderPlacedV2 restored =
            mapper.readValue(oldJson, OrderPlacedV2.class);

    assertThat(restored.orderId()).isNotNull();
    assertThat(restored.sourceChannel()).isNull();
}
```

**Code context:** this method belongs inside a test class with an `ObjectMapper mapper` configured as in Section 6.1. This demonstrates backward compatibility of the **JSON shape**; it does not yet guarantee Modulith's persistence adapter resolves the Java type if the class itself was renamed. Do not rename `OrderPlaced` to `OrderPlacedV2` in production without checking how the registry stores type identifiers.

When choosing a default like `"UNKNOWN"`, verify it has valid business meaning and test consumer behavior with that default. Never fill in a synthetic value that causes analytics to misinterpret historical data.

### 7.2. Old Consumers Handling New Payloads

When an old consumer receives an unfamiliar field, behavior depends on the serializer. Jackson `ObjectMapper` has `FAIL_ON_UNKNOWN_PROPERTIES` and similar settings; Boot and other Java components may choose different defaults. Never claim that "adding a field is always compatible."

Run explicit tests with **the old consumer configuration** or retained old consumer artifacts. If a consumer uses an exhaustive enum switch, adding an enum value can also break behavior even if JSON parses cleanly.

### 7.3. Schema Version Is Not Magic

A `schemaVersion` field aids routing and migration, yet helps only when both producer and consumers **define and enforce version-specific rules**. If data is stored using Java serialization embedding full class names, a version field alone will not rescue a renamed package or class.

You can place versions in the payload, in headers/envelopes, in dedicated event names for new versions, or in upcasters. The right choice depends on serializers, semantic divergence, and where events are stored.

## 8. Semantic Contracts: Testing Facts Instead of Method Calls

A dangerous mistake is turning an event from a **fact** into a **request** while keeping the same class name.

For instance, `OrderPlaced` commits that the order was accepted under domain rules. A faulty implementation might publish before validation:

```java
// Semantically violates contract if validation can still reject the order.
publisher.publishEvent(new OrderPlaced(
        eventId, orderId, clock.instant(), 1
));
validateAndSaveOrder(command);
```

If validation fails, the event has already been published. With a synchronous `@EventListener`, side effects execute immediately; with after-commit listeners, semantics depend on transactions, yet emitting a fact before making the business decision remains an error-prone design.

The implementation should establish the fact first inside the transaction:

```java
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    Order order = orders.save(Order.createPlaced(command));

    publisher.publishEvent(new OrderPlaced(
            UUID.randomUUID(),
            order.id(),
            clock.instant(),
            OrderPlaced.CURRENT_SCHEMA
    ));
    return order.id();
}
```

`Order`, `PlaceOrderCommand`, `orders`, `publisher`, and `clock` are illustrative components belonging to the `orders` module implementation.

**Semantic tests must prove:**

1. Valid input and successful state transition → emits one fact with accurate data.
2. Input rejected prior to state transition → emits no `OrderPlaced`.
3. Transaction rollback → side effects designed for `AFTER_COMMIT` do not run.
4. `OrderPlaced` asserts only that the order was recorded; listeners do not infer "paid" unless the contract specifies that condition.
5. On command retries, do not emit multiple distinct facts for the same state transition if the domain forbids it.

A test asserting only `verify(publisher).publishEvent(any())` misses nearly all of these commitments.

## 9. Testing Publishers with Spring Modulith

Spring Modulith provides `@ApplicationModuleTest` to test an application module and `PublishedEvents` to inspect events emitted within the test context. It is the right tool to prove `orders` genuinely publishes its public contract.

```java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired OrderService orders;
    @Autowired PublishedEvents events;

    @Test
    void createsOrderAndPublishesExpectedFact() {
        // Illustrative fixture provided by the project.
        PlaceOrderCommand command = OrderFixtures.validCommand();

        var orderId = orders.placeOrder(command);

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.eventId()).isNotNull();
                    assertThat(event.occurredAt()).isNotNull();
                    assertThat(event.schemaVersion()).isEqualTo(1);
                });
    }
}
```

`OrderService` and `OrderFixtures` must be provided by the project alongside an appropriate datasource/repository or test double. The illustrative test lives in `orders.internal`, sharing a package with the implementation so it can reference package-private `OrderService`; `OrderPlaced` remains in the public `orders` API. When testing through a public use-case API, move the test to an appropriate package and call through the public interface rather than relaxing implementation visibility solely for tests.

**Limitation:** `PublishedEvents` confirms the event was published in the test; it **does not prove after-commit listeners finished**, does not guarantee durable persistence in the publication registry, and does not replace serialization tests. Keep these test layers separate so failures pinpoint clear causes.

### 9.1. Negative Paths Are Also Part of the Contract

When stock is missing or an order is invalid, if the module throws or returns an error yet still publishes `OrderPlaced`, the contract is broken. Test negative paths with invalid commands and assert no corresponding event appears in observed events or the event recorder.

Avoid asserting unverified test behavior, such as assuming `@ApplicationModuleTest` automatically commits every transaction. Configure transactions and contexts explicitly for each test.

## 10. Testing Consumers: How Does a Consumer Interpret the Contract?

A consumer contract tests more than the method signature `on(OrderPlaced event)`. Confirm the consumer uses **the intended semantics** and committed event data.

Listener example:

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final NotificationSender sender;

    OrderNotificationListener(NotificationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        sender.sendOrderReceivedOnce(event.orderId(), event.eventId());
    }
}
```

`NotificationSender` is an internal service of `notifications` with its own idempotency contract. The listener uses only published IDs; it neither imports `orders.internal.OrderRepository` nor infers that the order is paid.

### 10.1. Unit Testing Consumer Behavior

You can test the handler directly without booting Spring (JUnit + Mockito), placing the test in the same package to call the package-private method:

```java
package com.example.shop.notifications.internal;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import com.example.shop.orders.OrderPlaced;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderNotificationListenerTests {

    @Test
    void sendsConfirmationUsingPublicEventContract() {
        NotificationSender sender = mock(NotificationSender.class);
        OrderNotificationListener listener =
                new OrderNotificationListener(sender);

        var event = new OrderPlaced(
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                UUID.fromString("22222222-2222-2222-2222-222222222222"),
                Instant.parse("2026-01-02T03:04:05Z"),
                1
        );

        listener.on(event);

        verify(sender).sendOrderReceivedOnce(
                event.orderId(),
                event.eventId()
        );
    }
}
```

This test shows that the consumer uses public event fields to execute its defined business logic. It does not yet verify that Spring discovers the listener, prove `@ApplicationModuleListener` runs after commit, or test idempotency inside `NotificationSender`. Those belong in separate integration tests.

### 10.2. Consumer-Driven Contracts

A consumer can publish the minimal assumptions it relies upon:

- `orderId` is always present and stable within a fact.
- `eventId` stays unchanged across retries of the same publication.
- The name `OrderPlaced` means the order was created/accepted, not "order placement requested."
- Consumers can handle events after commit and be invoked again.

The producer must verify those assumptions and assess consumer impact before changing the contract. In a single-deploy application, implement this using shared CI tests and fixtures. With independently deployed consumers, apply consumer-driven contract testing with matching artifacts/versions. **Spring Modulith does not automatically turn every `@ApplicationModuleListener` into a full consumer-driven contract test.**

## 11. Testing Transaction and After-Commit Contracts

This is where unit tests easily pass while production breaks. When an event is published inside a `@Transactional` method, `publishEvent(...)` executes **before commit**. Plain `@EventListener` runs synchronously by default; `@TransactionalEventListener` with `AFTER_COMMIT` or `@ApplicationModuleListener` fits post-commit side effects.

### 11.1. Mandatory Scenario Table

| Scenario | Is `publishEvent` Called? | Source Transaction | Expected `AFTER_COMMIT` Listener Behavior |
|---|---|---|---|
| Valid order | Yes | Commits | May receive and process |
| Valid order, but failure after publish | Possibly yes | Rolls back | Must **not** handle as a committed fact |
| Command rejected before saving | Should not emit `OrderPlaced` | Does not commit changes | Does not process |
| Published outside a transaction | Yes | No active transaction | Follows `fallbackExecution`; by default transactional listeners normally do not run |

The last case is easy to miss when a refactor removes `@Transactional`, when `this`-based self-invocation bypasses the transaction proxy, or when logic executes on a separate thread lacking transaction context.

### 11.2. Controlling Commit/Rollback in Integration Tests

With a **synchronous** `@TransactionalEventListener(phase = AFTER_COMMIT)` listener and a thread-safe probe configured in the test context, you can use `TransactionTemplate` to verify timing. Idea:

```java
// Illustrative excerpt inside a configured @SpringBootTest:
// @Autowired TransactionTemplate transactions;
// @Autowired ApplicationEventPublisher publisher;
// @Autowired AfterCommitProbe probe;

@Test
void listenerRunsOnlyAfterSuccessfulCommit() {
    probe.clear();

    var committed = new OrderPlaced(
            UUID.randomUUID(), UUID.randomUUID(), Instant.now(), 1
    );

    transactions.executeWithoutResult(status -> {
        publisher.publishEvent(committed);
        assertThat(probe.received()).isEmpty();
    });

    assertThat(probe.received()).contains(committed);

    probe.clear();

    var rolledBack = new OrderPlaced(
            UUID.randomUUID(), UUID.randomUUID(), Instant.now(), 1
    );

    transactions.executeWithoutResult(status -> {
        publisher.publishEvent(rolledBack);
        status.setRollbackOnly();
    });

    assertThat(probe.received()).isEmpty();
}
```

**This illustrates a test technique**, not a standalone class: you must define `AfterCommitProbe`, configure a synchronous `@TransactionalEventListener` recording to the probe, inject beans, and add JUnit/AssertJ imports. This test deliberately uses a synchronous probe to verify transaction phase semantics; do not use it to infer completion timing of an asynchronous `@ApplicationModuleListener`.

For asynchronous listeners, await **a business condition with a timeout** (such as notification rows in the database) rather than fixed `Thread.sleep`. Do not put `@Transactional` on the test method itself and assume it commits: Spring Test typically rolls back test transactions at the end unless configured otherwise.

## 12. Contracts for Retries, the Registry, and Idempotency

An event contract should state clearly that consumers may be called again with the same fact. The event publication registry helps track incomplete publications when paired with proper persistence, yet **does not guarantee every side effect occurs only once**.

Example:

1. Listener receives `OrderPlaced(eventId=A, orderId=O)`.
2. Listener invokes the email service; the email is actually sent.
3. Application stops before marking the publication complete.
4. The publication is resubmitted; consumer receives event A again.
5. Without consumer idempotency, the email may be sent twice.

### 12.1. Idempotent Consumer Contract

For the rule "one confirmation email per order," the idempotency key can be `(orderId, notificationType)`. For "process each fact once," the key can be `(consumerId, eventId)`. Document the chosen key explicitly in the contract.

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    // Illustrative application API: guarantees atomic/unique persistence.
    notificationJobs.enqueueOnce(
            event.orderId(),
            "ORDER_RECEIVED",
            event.eventId()
    );
}
```

`enqueueOnce` is not a Spring Modulith API. The implementation requires a unique constraint or equivalent atomic mechanism. A naive `if (!exists) insert` without keys or constraints races during concurrent retries.

**Contract test:** deliver the same `eventId` twice, then verify only one notification job was created. If the consumer sends emails via an external system, also test "sent successfully without marking completion" and design receiver-side idempotency keys or a reconciliation process.

### 12.2. Testing the Event Publication Registry in a Realistic Environment

When configuring a Spring Modulith persistence starter (JDBC/JPA or the option matching your release), integration tests should verify:

| Condition | What to Check |
|---|---|
| Producer commits; listener succeeds | Publication is marked complete per registry contract |
| Listener throws an exception | Publication remains detectable as incomplete |
| Configured resubmission runs | Listener retries the right publication and executes idempotently |
| Legacy event persisted before upgrade | Can deserialize/replay or migrate per plan |
| Multiple listeners on one event | One listener failing does not falsely mark another listener incomplete |
| Producer rolls back | No after-commit side effects run as if committed |

Query APIs, retry strategies, and publication cleanup mechanisms **depend on version, starter, and configuration**. Never hardcode registry method names from a different release into current tests without checking dependencies. Match datasources/testcontainers and transactions to production where atomicity matters.

### 12.3. Old Events Must Not Automatically Become New Events

If you alter `OrderPlaced` semantics after an upgrade, replaying a legacy publication through new consumer logic may be wrong. Alongside deserialization, test **semantic migration**:

- New consumers understand the semantics that the old event originally promised.
- If handling differs, provide a versioned handler or adapter.
- Never "promote" a past fact into something that never happened.
- Provide a way to identify unrecoverable publications and handle them manually per procedure.

## 13. Contract Tests for Ordering, Time, and State Evolution

After-commit events can execute asynchronously. Hence publish order, commit order, and listener execution order do not always match, especially with retries and multiple listeners.

Suppose the same order has:

```text
OrderPlaced(orderId = O, orderVersion = 1)
OrderCancelled(orderId = O, orderVersion = 2)
```

If a consumer handles `OrderCancelled` before `OrderPlaced`, it must know whether to accept the stale event afterward. Never infer global ordering from `Instant.now()`: node clocks can skew and event creation time differs from commit/delivery time.

If the domain requires per-aggregate ordering, the contract can specify a monotonically increasing `orderVersion` so consumers reject stale events. Tests should cover:

- Event version 2 arrives before version 1.
- A version 1 event is redelivered.
- Two events share the same version yet differ in `eventId` and content.
- Snapshot/state queried when the consumer runs differs from when the fact occurred.

Do not add sequence numbers to every event if consumers have no ordering requirement; extra fields complicate contracts and introduce unnecessary error-handling machinery.

## 14. Organizing the Test Suite in a Spring Modulith Application

The test suite should reflect **who owns each commitment**, so every failure has a clear owner.

| Test Layer | Scope | When to Run |
|---|---|---|
| Unit contract | Constructor invariants, DTO shape, validation | Every commit |
| Serialization compatibility | Old and new JSON/serialized payloads | Every PR changing events, CI |
| Module architecture | `ApplicationModules.verify()` | Every commit or PR |
| Publisher module test | Fact emitted with accurate payload and conditions | Every commit |
| Consumer behavior test | Consumer reacts per contract, handles null/optional fields | Every commit |
| Transaction integration | Commit/rollback and after-commit listeners | Integration CI |
| Registry/recovery test | Durable publications, failures, resubmission, idempotency | Integration CI and pre-release |
| End-to-end workflow | Multi-module flows; timeouts and final state | Pre-release / major changes |

**Not every event needs every test layer.** For example, an internal non-persisted event with minor side effects may need fewer layers. Yet with a durable registry and consumers affecting money, inventory, or email, rollback/retry/versioning must be treated as part of the contract.

### 14.1. Avoid Tests That Mirror the Implementation Too Closely

Tests like "method calls `publishEvent` exactly once" can break on valid refactors or pass while emitting the wrong semantic event. Prefer tests based on **observable outcomes**: valid order creation yields the right fact; rollback sends no notification; retrying the same fact creates no duplicate side effects.

Call-count tests remain useful when call multiplicity is itself a domain invariant, provided you explain clearly why call count is part of the contract.

### 14.2. Separate Producer and Consumer Tests to Reduce Test Coupling

If every `orders` test must boot the entire email/payment infrastructure, your tests are overly coupled. Module tests verify the producer within a narrow scope. Separate consumer tests can feed event fixtures as inputs. Integration tests then prove the real wiring.

Consider three levels:

```mermaid
flowchart TD
    A["Contract spec + fixtures"] --> B["Producer module tests"]
    A --> C["Consumer contract tests"]
    B --> D["Integration: Spring Boot + Modulith"]
    C --> D
    D --> E["Commit / rollback"]
    D --> F["Serialization / registry / retry"]
    D --> G["Observability / security checks"]
```

## 15. Reviewing and Deploying Event Contract Changes

An event change typically affects more than the record class itself. Recommended sequence:

1. **State the current commitment.** Who emits it? What does the event mean? Required/optional fields? Which consumers use it?
2. **Classify the change.** Optional field addition, type change, rename, publish-timing change, or business-meaning change?
3. **Audit consumers.** Which consumers rely on changed fields or semantics? Are there out-of-process consumers?
4. **Check pending data.** Do the registry, outbox, broker, DLQ, or backups hold old events?
5. **Prepare fixtures and compatibility tests.** Test old payloads read by new code; if staggered rollouts apply, test old consumers reading new payloads.
6. **Maintain a safe migration path.** Adapters, optional fields, upcasters, temporary dual-version support, or a new event when semantics diverge.
7. **Test operations.** Commit/rollback, retries, idempotency, deserialization failures, and observing incomplete publications.
8. **Deploy and monitor.** Plan code rollback and handling for stuck publications before removing compatibility paths.

### 15.1. Quick Decision Table

| Requested Change | Recommendation |
|---|---|
| Add an optional field for a new consumer | Test old→new/new→old with actual serializer and defaults |
| Add a sensitive field | Review purpose, recipient permissions, logging, and persistence; prefer restricted APIs/dedicated snapshots |
| Change meaning from "created" to "paid" | Create a new semantically accurate event rather than silently redefining `OrderPlaced` |
| Change identifier structure | Plan versioning/migration and test dependent consumers |
| Switch listener to async after-commit | Add commit/rollback, timeout, duplicate, and failure-path tests |
| Enable publication registry | Test serializer, storage schema, resubmission, retention, and legacy event replay |

## 16. Hands-On Exercises

### Exercise 1 — Identifying Breaking Changes

An old record:

```java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

A team proposes changing it to:

```java
public record OrderPlaced(
        UUID eventId,
        String orderId,
        Instant occurredAt,
        String customerEmail
) {}
```

List the impacts on types, sensitive data, serializers, and consumers. Write **at least three tests** proving compatibility or catching breaking changes, including reading legacy payloads from the registry.

**Hint:** changing `UUID` to `String` can break the type contract; adding email requires controlling distribution scope; round-tripping the new class does not prove legacy events remain readable.

### Exercise 2 — Testing Rollback

`OrderService.placeOrder` published `OrderPlaced` and then threw an exception causing the transaction to roll back. A listener sent a confirmation email before commit.

Explain why the publisher test might pass while business behavior is wrong. Design tests confirming the after-commit consumer sends no email on rollback and creates exactly one confirmation job on commit. Explain why fixed `Thread.sleep` should not be used to await async conditions.

### Exercise 3 — Redelivered Events

A publication `OrderPlaced(eventId=A, orderId=O)` completed stock reservation, then the listener crashed before marking completion. Later the registry resubmits event A.

Design the idempotency key, database constraint, and test proving stock is not reserved twice. If the business allows an order to have multiple valid stock-reservation requests, how must the key be adjusted so it **does not accidentally block new facts**?

### Exercise 4 — Building a Test Matrix for Schema Changes

Create a table covering two producer versions P1/P2 and consumers C1/C2. Identify which combinations coexist during deployment, which cases must read legacy fixtures, which must accept new fields, and which must fail cleanly in a controlled way.

Then write a policy forbidding removal of migration code until supported legacy publications have completed or been processed under an explicit procedure.

## 17. Pre-Merge Contract Review Checklist

- [ ] Event has a clear name and business meaning, asserting a fact at the right milestone.
- [ ] Producer owns the data and state-transition boundary producing the event.
- [ ] Required fields, optional fields, defaults, types, and nullability are defined.
- [ ] Consumers use only public contracts, without relying on internal entities/repositories.
- [ ] Payloads contain no unnecessary sensitive data.
- [ ] Tests cover valid data, rejected data, and event invariants.
- [ ] Real serializer tests exist if registry/outbox/broker persists events.
- [ ] Persisted legacy events remain readable or have a migration plan.
- [ ] After-commit listeners are tested with real commits and rollbacks.
- [ ] If reprocessing can occur, consumers have verified idempotency.
- [ ] Module architecture tests and appropriate publisher/consumer tests all pass.
- [ ] Monitoring and procedures exist to handle failed publications after deployment.

## 18. Summary

**Application event contract testing** protects the commitments between Spring Modulith modules. That contract covers **payload structure, business semantics, after-commit timing, duplicate-delivery handling, and readability of persisted legacy data**. Passing compilation or calling `publishEvent` the right number of times does not prove consumers receive the right fact and process it safely.

For loosely coupled and reliable inter-module communication, combine unit contract tests, serialization compatibility tests, `ApplicationModules.verify()`, `@ApplicationModuleTest`/`PublishedEvents`, consumer tests, and integration tests for transactions, the registry, retries, and idempotency. Maintain fixtures representing actually emitted events and treat every event change as a **public contract** change that both producers and consumers must verify together.
