# Documenting Application Event Contracts in Spring Modulith

## 1. Why Does an Event Contract Need Dedicated Documentation?

In a **SPRING_MODULITH_APPLICATION_EVENTS** system, Spring Modulith modules communicate via application events to reduce coupling and protect business boundaries. When the `order` module publishes `OrderSubmitted`, the `inventory` module can reserve stock, while `notification` can prepare a notice. The emitter does not need to know which listeners exist, yet all parties must understand **the same business meaning** of the event.

If documentation only says "`OrderSubmitted` contains `orderId`, `occurredAt`", critical questions remain unanswered: Does "Submitted" mean the order was saved or that sufficient stock was already reserved? Is the event emitted before or after commit? Can listeners receive duplicates? If a line item is later cancelled, is the old payload mutated? May a consumer use this event to send a "shipment dispatched" email?

An **event contract** is the published commitment between the module owning the event and consuming modules. Documenting the contract turns those commitments into a description that can be read, reviewed, and tested. For the **Event Contracts** chapter, this lesson aims to produce documentation that helps publishers, consumers, and operators interpret an event type accurately across versions.

After this lesson, you will be able to:

1. Fully describe an event's meaning, emission timing, ownership, and public scope.
2. Write a schema table with data types, constraints, semantics, requiredness, and examples.
3. Document transaction guarantees, after-commit processing, duplicate delivery, and retry conditions.
4. State contract evolution rules to avoid breaking consumers.
5. Combine documentation with Spring Modulith architecture and behavioral tests.

## 2. How Does Contract Documentation Differ from Javadoc and Java Records?

A Java class defines **data type shape**; Javadoc can describe fields and methods; however, a **contract** also defines the conditions under which the event is created, how it is interpreted, and consumer responsibilities. The exact same `OrderSubmitted(UUID orderId)` type can be interpreted in two completely different ways:

| Interpretation | Consequence for Consumers |
| --- | --- |
| Order accepted, awaiting inventory check | `inventory` starts reserving stock; `notification` cannot yet say "order confirmed" |
| Order confirmed and stock reserved successfully | `notification` can send confirmation, while `inventory` must not reserve stock again |

You cannot distinguish these two meanings from a record name and field list alone. You need a prose business definition, such as: **"`OrderSubmitted` occurs when the `order` module accepts and persists an order in `PENDING_STOCK` status; it does not confirm stock availability or payment."**

Three documentation layers complement one another:

| Layer | Question Answered | Example |
| --- | --- | --- |
| **Business documentation** | What fact occurred, what does it mean, and what does it *not* mean? | `OrderSubmitted` means only that the order was accepted |
| **Technical documentation** | Java type, package, fields, nullability, public API, version? | `com.example.shop.order.OrderSubmitted` with `UUID` and `Instant` |
| **Operational documentation** | When does it reach listeners, and what are retry, idempotency, timeout, and observability behaviors? | After-commit listener; may reprocess the same `eventId` |

Specifically, never write "events are delivered exactly once" merely because two modules live in the same JVM. Spring's `ApplicationEventPublisher` is not automatically a durable message broker; commitments regarding publication storage, retries, and delivery must match **actual configuration**.

## 3. Following One End-to-End Case: `OrderSubmitted`

Suppose a retail system has three modules:

```text
com.example.shop
├── ShopApplication.java
├── order/
│   ├── OrderSubmitted.java       # Public event contract
│   └── internal/
│       ├── CheckoutService.java  # Publisher
│       └── OrderRepository.java  # Persists order data
├── inventory/
│   └── internal/
│       └── OrderSubmittedListener.java
└── notification/
    └── internal/
        └── OrderNotificationListener.java
```

Under Spring Modulith's default model, direct subpackages under the application package typically represent **application modules**. A type placed directly in the root package such as `order.OrderSubmitted` belongs to the default public API; classes under `order.internal` are implementation details. If an event sits in a dedicated subpackage, expose it with `@NamedInterface`.

**Business decision for this example:** `order` accepts a valid order and saves it in `PENDING_STOCK` status. It emits `OrderSubmitted`, and `inventory` reserves stock asynchronously after commit. The `notification` module sends only an "order received" notice on this event; an "order confirmed" notice requires a different business fact.

```mermaid
flowchart LR
    O["Order: OrderSubmitted"] --> B["Spring application event"]
    B --> I["Inventory: reserve stock"]
    B --> N["Notification: receipt notice"]
```

The diagram shows **runtime event flow**. Looking at Java dependency direction, listeners import `order`'s public type, while the publisher does not import listener classes. Contract documentation should state both where the type is owned and who is permitted to handle it, preventing modules from coupling to each other's implementations.

## 4. Required Sections in a Contract Document

There is no single template for every team, yet independently reviewable documentation should answer these groups of questions:

| Information Group | What to Record | Self-Check Question |
| --- | --- | --- |
| **Identity** | Event name, version, package or schema name, owning person/module | How do consumers locate the right contract? |
| **Semantics** | Fact that occurred, before/after states, what must **not** be inferred | How does `Submitted` differ from `Confirmed`? |
| **Publisher** | Emitting module, emission conditions, when snapshot data is captured | Within which transaction can the event be emitted? |
| **Payload** | Fields, types, required/optional, constraints, precision, units, examples | What does a given UUID or timestamp refer to? |
| **Relationships & security** | Correlation ID, sensitive data, visibility scope, retention | Should emails or payment details even be in the event? |
| **Delivery/transactions** | Synchronous vs. after-commit listeners, configured guarantees, errors and retries | Does source commit mean consumers have finished? |
| **Ordering/idempotency** | Deduplication key, aggregate version if needed, handling late events | Does receiving the event twice cause side effects twice? |
| **Compatibility** | Rules for adding/renaming/removing fields, version transition process | Will this change break old consumers? |
| **Examples & tests** | Valid/invalid payloads, typical use cases, acceptance criteria | Can someone write tests from the doc without asking the author? |
| **Operations** | Logs, metrics, correlation, how to find incomplete publications | When a listener fails, what can operators correlate? |

**Do not list current consumers as a fixed mandatory roster.** A contract may give examples of active or expected business consumers; one benefit of application events is that the publishing module need not change whenever a new listener is added.

## 5. Example Java Record as Part of the Contract

The `order` module exposes this record:

```java
// com/example/shop/order/OrderSubmitted.java
package com.example.shop.order;

import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderSubmitted(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        List<Line> lines
) {
    public OrderSubmitted {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));

        if (lines.isEmpty()) {
            throw new IllegalArgumentException("lines must not be empty");
        }
        if (lines.stream().anyMatch(line -> line.quantity() <= 0)) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }

    public record Line(UUID skuId, int quantity) {
        public Line {
            Objects.requireNonNull(skuId, "skuId");
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
        }
    }
}
```

This record is **illustrative code** for a custom application. It uses standard Java types with no dependency on JPA entities; `lines` is an unmodifiable structural copy, and `Line` is an immutable record. Core validations in code keep data consistent with documentation, yet still do not replace business interpretation.

A corresponding sample payload:

```json
{
  "eventId": "63a0d3fd-8ce9-4db8-b5dd-2ae91c12f3a1",
  "orderId": "9a27f69c-d517-4477-b2cf-10fd6e2d38e9",
  "occurredAt": "2026-11-25T08:00:00Z",
  "lines": [
    { "skuId": "113bc075-4640-4449-b773-e2f330037c52", "quantity": 2 }
  ]
}
```

This is a **JSON representation for documentation purposes**, not a claim that in-JVM Spring application events always pass through JSON. If using a persistent/serializing Event Publication Registry or integrating an external message broker, configure and test your application's actual serialized format.

### Distinguishing `eventId`, `orderId`, and `occurredAt`

- `eventId`: identifier of a single **published business fact occurrence**. Retrying the same publication preserves the ID; emitting a new business event creates a new ID.
- `orderId`: identifier of the order aggregate. One order can emit multiple events across its lifecycle, so `orderId` is not equivalent to `eventId`.
- `occurredAt`: `Instant` reflecting when the domain created the `OrderSubmitted` fact. It is not when a listener receives it, nor does it assert commit time.
- `lines`: snapshot of accepted line items at emission time. If the cart later changes, listeners must still interpret the payload as a snapshot rather than mutating historical values.

Do not include JPA entities, Spring bean instances, passwords, card numbers, or unnecessary personal data in payloads. Events are cross-module exchange contracts and may be persisted for recovery; minimizing payloads protects boundaries and reduces impact when storage models evolve.

## 6. Writing a Review-Ready Contract Document

Below is a content template for `OrderSubmitted` itself. In a real project, teams can place it alongside the owning module or in architecture docs with an explicit owner. **The example below is documentation content to maintain alongside code**, not a schema source that automatically enforces itself simply by being written.

### Contract: `OrderSubmitted` — Version 1

**Owner:** `order` module. **Java Type:** `com.example.shop.order.OrderSubmitted`. **Status:** application-internal public contract.

**Business meaning:** The order passed input validation and was recorded in `PENDING_STOCK` status. Line items are a snapshot of the accepted request. The event **does not assert** that inventory has been reserved, payment has been captured, or goods have shipped.

**Publishing conditions:** A valid checkout action creates a new order; the `order` module creates the event within the order-persistence transaction. `occurredAt` is captured when the domain confirms acceptance, not when listeners start.

**Consumption scope:** Modules interested in order acceptance may listen to this public type. For example, `inventory` evaluates stock reservation; `notification` sends a receipt notice. The emitter does not need to import listeners.

| Field | Java Type / JSON Representation | Required | Constraints and Semantics |
| --- | --- | --- | --- |
| `eventId` | `UUID` / UUID string | Yes | Unique event identifier; preserved across retries |
| `orderId` | `UUID` / UUID string | Yes | Order identifier owned by `order` |
| `occurredAt` | `Instant` / ISO 8601 UTC | Yes | Business occurrence timestamp; e.g., `2026-11-25T08:00:00Z` |
| `lines` | `List<Line>` / JSON array | Yes | At least one line; immutable snapshot list once published |
| `lines[].skuId` | `UUID` / UUID string | Yes | Requested product/variant SKU identifier |
| `lines[].quantity` | `int` / JSON integer | Yes | Positive integer quantity, in product units |

**Valid example:** JSON in Section 5. **Invalid examples:** `lines=[]`, `quantity=0`, `occurredAt=null`, non-UUID `eventId`. With the example Java record, these are rejected by the constructor; an out-of-process JSON consumer needs equivalent validation if the system supports JSON delivery.

**Delivery guarantees:** With listeners using `@ApplicationModuleListener`, listener execution runs asynchronously **after the source transaction commits**. If the publisher rolls back, there is no business success for after-commit listeners to process. A single `publishEvent` call does not guarantee all consumers have finished and is not inherently exactly-once delivery.

**Reprocessing:** Consumers must anticipate reprocessing of the same event and design idempotency. `inventory` can use `orderId` as a business key to prevent reserving stock twice; observability can use `eventId` to correlate attempts.

**Ordering:** No guarantee that all listeners process in strict chronological order unless proper mechanisms and tests exist. Consumers must not rely solely on `occurredAt` to impose aggregate update order.

**Compatibility:** Renaming/redefining fields, removing required fields, changing types, or altering the meaning of `Submitted` all require impact analysis and a versioning plan. Adding new fields must also evaluate Java consumers, serialization, and persisted publication records.

**Verification criteria:** `order` emits the event only for valid orders; events carry accurate timestamps/IDs; after-commit listeners execute no success actions on transaction rollback; duplicate consumer deliveries do not reserve stock twice; module structure violates no boundaries.

This template emphasizes **what is guaranteed** and **what must not be inferred**. Those are the two most important sections for preventing consumers from making assumptions the emitter never promised.

## 7. Documenting Transaction and Listener Lifecycles

An event may be created inside the publisher's transaction, yet listeners may receive and process it at a different time. The contract should separate **event creation**, **source state commit**, and **event handling in the receiving module**.

```mermaid
sequenceDiagram
    participant Client
    participant Order as Order module
    participant DB as Order database
    participant Inventory as Inventory listener
    Client->>Order: submitOrder()
    Order->>Order: Create OrderSubmitted(eventId, occurredAt)
    Order->>DB: Persist Order(PENDING_STOCK)
    Order->>Order: publishEvent(OrderSubmitted)
    DB-->>Order: Transaction commit
    Order-->>Client: Return order ID
    Note over Order,Inventory: Transactional listener runs after commit
    Order-->>Inventory: OrderSubmitted
    Inventory->>Inventory: reserveOnce(orderId, lines)
```

This diagram illustrates responsibility boundaries, not a line-by-line execution schedule across all infrastructure setups. In particular, calling `publishEvent` inside a transaction does not by itself prove the event was durably persisted or received by every consumer.

### 7.1. Publisher Example: Persisting Data and Emitting the Event

```java
// Example method in com.example.shop.order.internal.CheckoutService
@Transactional
public UUID submit(CheckoutCommand command) {
    Order order = Order.submitPendingStock(command);
    orders.save(order);

    var items = order.lines().stream()
            .map(line -> new OrderSubmitted.Line(
                    line.skuId(), line.quantity()))
            .toList();

    var event = new OrderSubmitted(
            UUID.randomUUID(),
            order.id(),
            clock.instant(),
            items
    );

    applicationEventPublisher.publishEvent(event);
    return order.id();
}
```

`Order`, `CheckoutCommand`, `orders`, `clock`, and `applicationEventPublisher` are assumed components declared/injected in the application's service. Documentation must state clearly: `OrderSubmitted` is constructed **after the use case validates inputs and business state**, while the source transaction can still roll back after `publishEvent`.

### 7.2. Listener Example: Protecting Receiving Module Behavior

```java
// com/example/shop/inventory/internal/OrderSubmittedListener.java
package com.example.shop.inventory.internal;

import com.example.shop.order.OrderSubmitted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderSubmittedListener {

    private final ReservationService reservations;

    OrderSubmittedListener(ReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void handle(OrderSubmitted event) {
        var items = event.lines().stream()
                .map(line -> new ReservationItem(line.skuId(), line.quantity()))
                .toList();

        reservations.reserveOnce(event.orderId(), items);
    }
}
```

In this example, `ReservationService` and `ReservationItem` are internal types built by `inventory`. `@ApplicationModuleListener` supports **asynchronous after-commit** processing with a dedicated listener transaction when Spring Modulith is used appropriately.

The contract should not require listeners to import `order.internal.OrderRepository` to look up additional persistence details. If an event lacks needed information, both teams must agree to extend the payload or design an intentional public API.

### 7.3. Transaction Scenario Table to Document Explicitly

| Scenario | What Happened | What Consumers May Assume |
| --- | --- | --- |
| `submit` input validation fails | No valid order created | Must not be treated as a valid `OrderSubmitted` |
| Publisher calls `publishEvent`, then transaction rolls back | Source transaction did not complete | After-commit transactional listeners do not handle the event as committed |
| Source transaction commits, listener has not run yet | Order is persisted | `inventory` may **not yet** have reserved stock |
| Listener fails stock reservation due to transient error | Source order may already be committed | Requires configured retry/recovery operations |
| Listener rejects due to insufficient stock | Valid business outcome | Do not infinitely retry the same request hoping it succeeds |
| Listener receives the same event again | Possible during recovery | Reprocessing must not reserve stock twice |

Documentation should also state **consistency expectations**: in this example, `order` accepts `PENDING_STOCK` before reservation completes; hence there is an **eventual consistency** window between the two modules. If business rules require stock to be reserved before accepting the order, use a synchronous contract or different workflow instead of calling `OrderSubmitted` "confirmed."

## 8. Documenting Delivery, Idempotency, and Failure Policies

In Spring Modulith, `ApplicationEventPublisher` publishes events in-process; it can be paired with transactional listeners and the **Event Publication Registry** to track publications when the application configures supporting storage components. The registry helps identify incomplete publications and drive reprocessing per configured strategy. It does not automatically turn every event into a Kafka/RabbitMQ message or guarantee side effects execute only once.

For each contract, documentation must clearly distinguish:

- **Active dispatch mechanism:** internal Spring events, transactional listeners, or message broker/outbox.
- **Permitted listener execution time:** immediate vs. after-commit; whether the listener gets its own transaction.
- **Completion criteria:** e.g., listener throws no exception and the publication is marked complete by configured infrastructure.
- **Retry conditions:** recoverable technical errors, incomplete publications; frequency, limits, and final escalation defined by the system.
- **Business rejections:** e.g., out of stock; return a business outcome to the orchestration workflow rather than treating it as a retryable technical fault.
- **Idempotency key:** which field(s) prevent duplicate database writes or duplicate notifications.
- **Observability and recovery:** which logs/metrics identify stuck publications, who owns them, and which recovery actions are supported.

### 8.1. Event ID and Business ID Serve Different Purposes

When receiving duplicate `OrderSubmitted` events with **the same `eventId`**, consumers normally treat them as the same publication. However, one order might emit two distinct events (e.g., on intentional modifications). To uphold the invariant "at most one active reservation per order for a reservation step," `inventory` must choose an appropriate **business key** such as `(orderId, reservationPurpose)` and enforce it at the storage layer.

Example:

```text
Receive OrderSubmitted(eventId=E1, orderId=O9):
  → No reservation for O9 → create reservation and reserve stock

Receive OrderSubmitted(eventId=E1, orderId=O9) again:
  → Reservation already exists for O9 → return recorded outcome

Receive OrderSubmitted(eventId=E2, orderId=O9):
  → Check business policy: does E2 represent a new action?
```

Relying solely on `existsByOrderId()` followed by `save()` without concurrency protection invites race conditions. Documentation must specify which invariants are enforced via unique constraints, optimistic locking, or equivalent mechanisms.

### 8.2. Timestamps and Processing Order

`occurredAt` is an `Instant` marking business occurrence time, not when a listener starts. A retry preserves `occurredAt`, whereas `receivedAt`, `attemptStartedAt`, and `processedAt` may differ.

A contract should never promise "consumers always receive events in creation order" without an enforced mechanism. For events updating the same aggregate's state, you may need an owner-generated `aggregateVersion` or sequence plus a state machine validating transitions. A timestamp alone cannot replace a business version number.

### 8.3. Handling Failures Outside Transactions

Sending emails, calling external APIs, or writing to another system can succeed before the consumer records completion. If execution retries, the side effect risks happening again. Contracts should highlight this so consumers choose suitable deduplication, outbox, or idempotency-key mechanisms. Documentation saying only "retries enabled" while ignoring external side effects is incomplete.

## 9. Versioning and Contract Compatibility Management

A public contract needs **evolution rules**, even when modules run in the same Spring Boot application. Within the same JVM, changing a record class can prevent consuming modules from compiling; with persisted publications or external consumers, changes also affect legacy data that still needs deserialization.

| Change | Risk | Recommended Approach |
| --- | --- | --- |
| Fixing typos in prose without changing meaning | Low | Update docs; still review to ensure semantics didn't shift |
| Adding an **optional** field to a JSON schema | Depends on consumers and parser config | Verify parsers ignore unknown fields; document clear defaults |
| Adding a component to a public **Java record** | May break constructors/call sites even if semantically optional | Treat Java API as its own contract; consider overloads/factories or a new event version |
| Renaming a field or changing `UUID` to `String` | May break source/binary compatibility and stored data | Coordinate migration; never change silently |
| Redefining `occurredAt` to consumer processing time | Breaks **semantics**, even if Java type is unchanged | Add a new field and preserve the old field's meaning |
| Changing `OrderSubmitted` meaning from "accepted" to "stock reserved" | Breaks listener business logic | Create an accurately named event/version, e.g., `OrderConfirmed` |
| Removing a published field or event | Consumers may break or fail to read legacy publications | Plan deprecation, migration, and verified sunsetting |

### 9.1. Every Change Must Evaluate Three Consumer Groups

1. **Java consumers compiled with the application:** Do constructors, accessors, packages, or nested types change?
2. **Consumers reading persisted event data:** Can the current serializer/deserializer handle legacy-version payloads?
3. **External consumers (if any):** Do other services or jobs rely on the JSON schema, field meanings, or delivery guarantees?

Do not assume a change is "backward compatible" merely because JSON allows adding fields: for a Java `record`, altering its component list also changes its canonical constructor and requires callers to adapt.

### 9.2. A Verifiable Versioning Workflow

Suppose `OrderSubmitted` v1 has no monetary amount, and a new module needs the amount:

1. Check whether the amount truly belongs in the event or should be queried from a public API of the owning module.
2. Define exact names, units, and ownership (e.g., minor currency integer units + ISO currency code), avoiding ambiguous `amount` fields.
3. Identify affected consumers and persisted publications.
4. Choose between a verified compatible field addition or introducing a new event type such as `OrderSubmittedV2` with a transition period.
5. Update docs, payload examples, tests, migrations, and the sunset schedule for the old version before rollout.

There is no rule forcing every event to embed a `version` number in its payload. For internal contracts existing solely as Java types, type names, packages, and changelogs may suffice. When multiple payload versions must coexist, version documentation and discrimination mechanisms become essential.

## 10. Tests Verifying Contract Documentation

Good documentation should produce **executable test criteria**. For `OrderSubmitted`, combine checks at multiple levels:

| Test Level | What Is Verified | Example |
| --- | --- | --- |
| **Unit contract test** | Fields and invariants match documentation | Disallow empty `lines` or `quantity <= 0` |
| **Publisher test** | Event emitted only under valid domain rules; accurate snapshot | Order created in `PENDING_STOCK`; event uses source ID and timestamp |
| **Transaction test** | After-commit listeners respect transaction boundaries | Rollback does not trigger after-commit listener actions |
| **Consumer test** | Receiver interprets contract properly and handles duplicates safely | `inventory` receiving the same event twice creates one reservation |
| **Architecture test** | No internal imports from other modules; no cycles | Spring Modulith `ApplicationModules.verify()` |
| **Compatibility test** | Persisted payloads/events remain readable across version upgrades | Round-trip legacy data with current serializer and schema |

### 10.1. Unit Tests Guided by the Schema Table

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderSubmittedContractTest {

    @Test
    void rejectsEmptyOrderLines() {
        assertThrows(IllegalArgumentException.class, () ->
                new OrderSubmitted(
                        UUID.randomUUID(),
                        UUID.randomUUID(),
                        Instant.parse("2026-11-25T08:00:00Z"),
                        List.of()
                ));
    }

    @Test
    void preservesOccurredAtFromPublisher() {
        Instant occurredAt = Instant.parse("2026-11-25T08:00:00Z");
        OrderSubmitted event = new OrderSubmitted(
                UUID.randomUUID(),
                UUID.randomUUID(),
                occurredAt,
                List.of(new OrderSubmitted.Line(UUID.randomUUID(), 2))
        );

        assertEquals(occurredAt, event.occurredAt());
    }
}
```

This is a JUnit example for the record defined in Section 5; place the test in the package and imports matching your real module. Add publisher tests using `Clock.fixed(...)` to confirm deterministic timestamps, and tests proving snapshots do not change when order data is later updated.

### 10.2. Spring Modulith Boundary Verification

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {

    @Test
    void respectsPublishedEventContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the `@SpringBootApplication` class in the example application's root package. `verify()` catches illegal dependencies and module cycles. If the `inventory` listener imports `order.internal.OrderRepository`, fix the design because it crosses beyond the published contract surface.

### 10.3. Using Integration Tests for Operational Commitments

To verify after-commit behavior, calling the listener method directly in a unit test is not enough. You need a real test with a source transaction and transactional listener, deterministic condition waiting, rollback verification, and reprocessing checks. If the project enables the Event Publication Registry, include a scenario where a listener fails and is reprocessed without duplicating publications or side effects. Results depend on actual persistence module configuration; do not claim the registry is active simply because a Spring Modulith dependency is present.

Link these tests from the contract document so reviewers know which criteria are guarded by CI and which are still design expectations.

## 11. Keeping Documentation Synchronized with Code and Architecture

Contract documentation quickly loses value if written once and left stale as events evolve. Embed a **contract governance workflow** directly into the development lifecycle:

1. **Owning module proposes changes:** Whoever modifies `OrderSubmitted` explains why semantics, payload, or emission behavior must change.
2. **Review consumer impact:** Identify modules importing the event, including infrequently triggered listeners. For external integrations, audit schemas and stored messages.
3. **Update docs before or alongside code:** Update field tables, payload examples, emission conditions, compatibility, and failure policies.
4. **Add commitment tests:** If adding a constraint like `quantity > 0`, test constructors/validation; if changing after-commit behavior, test transactions; if changing schemas, test serialization against legacy data.
5. **Verify boundaries:** `ApplicationModules.verify()` keeps passing; publisher imports neither listeners nor internal implementation of other modules.
6. **Attach contract changes in review:** Reviewers inspect code, documentation, and relevant test outcomes together.
7. **Record version history on compatibility changes:** Document what changed, its impact, and when consumers must transition to the new format.

### 11.1. Where Should Documentation Live?

An easy-to-find convention places docs close to the owning module, such as a `docs/events/` folder under `order`, or an architecture doc page with assigned ownership. Files can be named `OrderSubmitted.md`, linking to the Java types and associated tests.

Depending on the version used, Spring Modulith provides tools to **describe and generate application module structure documentation**, such as module dependency diagrams. Diagrams generated from the module model help check **which module depends on which**, whereas **semantics, invariants, delivery, and error handling** still require human authoring and review. Do not treat package diagrams as complete contract documentation.

If the application also exposes OpenAPI or AsyncAPI for external integrations, align the schema source of truth; do not assume Spring internal application events automatically appear in OpenAPI or get published to a broker. External integration docs and internal event docs can cross-link while keeping scopes distinct.

### 11.2. Short Changelog Template for a Contract

| Version / Status | Change | Impact |
| --- | --- | --- |
| `v1` — initial publication | `eventId`, `orderId`, `occurredAt`, `lines` | Consumers process snapshot when order is in `PENDING_STOCK` |
| **Proposed** extension | Add delivery policy details | Must review Java record compatibility, serialization, and consumers |
| **Proposed** semantic change | `Submitted` would mean "confirmed" | Do not alter silently; consider a distinct accurately named event |

This table illustrates how to log plans and history. Rows marked **Proposed** do not imply those changes have been implemented.

## 12. Contracts Must Support Event Observability

Documentation also serves incident responders. When a listener fails to complete, they need to know **which event this is, which business flow emitted it, which consumer handled it, and whether it can be retried**.

For `OrderSubmitted`, you can use:

| Observable Data | Source | Purpose |
| --- | --- | --- |
| `eventId` | Payload created by `order` | Correlate logs for the same event across attempts |
| `orderId` | Business payload | Look up related order and reservation state |
| `occurredAt` | Source payload | Reference when the business fact occurred |
| `receivedAt` | Listener/telemetry | Estimate latency before processing started |
| `attemptId`, `attemptNumber` (if any) | Processing/retry system | Distinguish attempts of the same publication |
| Publication status | Registry/observability if configured | Find incomplete publications or ones needing recovery |
| Business outcome | `inventory` or related module | Separate successful reservation, out-of-stock, and technical errors |

**Note:** `receivedAt` is an observation timestamp and does not alter `occurredAt`. If the two timestamps come from different clocks, computed latency can be skewed by clock drift. Measure processing duration with appropriate metrics tooling. Avoid logging full payloads indiscriminately if they contain personal or sensitive data.

Conceptual log entry example:

```text
eventType=OrderSubmitted
eventId=63a0d3fd-8ce9-4db8-b5dd-2ae91c12f3a1
aggregateId=9a27f69c-d517-4477-b2cf-10fd6e2d38e9
consumer=inventory.OrderSubmittedListener
outcome=RETRYABLE_FAILURE
reason=DATABASE_TIMEOUT
```

To support effective triage, documentation should state which errors are **retryable**, which are **valid business outcomes**, and who owns recovery actions. For instance, a database timeout differs from an out-of-stock warehouse. Do not let one generic technical exception dictate every handling strategy.

## 13. Common Mistakes When Documenting Contracts

| Poor Writing | Problem | More Useful Phrasing |
| --- | --- | --- |
| "Event signals order is done" | Unclear whether "done" means created, reserved, or shipped | "Order persisted in `PENDING_STOCK`; stock not yet guaranteed" |
| "`orderId`: ID" | Missing type, owner, and relation to `eventId` | "UUID identifying the Order aggregate owned by `order` module" |
| "Timestamp: send time" | Unclear whether occurrence, publish, commit, or processing | "`occurredAt`: `Instant` when business accepted the order" |
| "Listener runs after emitting event" | Misleading when transactions roll back | "Transactional listener processes after source transaction commits" |
| "Registry guarantees exactly-once" | Overpromises on delivery and side effects | "Publications can be tracked/recovered per config; listener must be idempotent" |
| "New field is optional so always compatible" | Java records may change canonical constructors | "Verify both Java API and persisted schemas/payloads" |
| "Consumers are A, B and no one else" | Turns pub/sub into a hardcoded list | "Public contract open to permitted listeners; e.g., A and B currently use it" |
| Copy-pasting only a JSON sample | Missing constraints, errors, and business meaning | Add field table, emission conditions, invalid cases, and tests |
| Generating only module diagrams | Omits event semantics and delivery commitments | Use diagrams as supplements; add business and operational docs |

Another risk is documentation saying "event v1" while code and persisted records lack any way to distinguish versions when multiple versions must coexist. Choose a versioning mechanism fitting **your real scope**: internal Java types, payloads persisted in the registry, or external integration contracts.

## 14. Hands-On Exercise: Writing and Verifying a Contract

**Context:** A system has `order`, `inventory`, and `notification`. After accepting an order in `PENDING_STOCK`, `order` emits `OrderSubmitted`. `inventory` may reserve stock after commit; `notification` sends a receipt notice. A listener execution may fail and be re-run.

**Tasks:**

1. Write `OrderSubmitted` v1 documentation using the Section 6 template. Explicitly state owner, event type, emission conditions, and facts **that must not be inferred**.
2. Build a schema table with `eventId`, `orderId`, `occurredAt`, `lines[].skuId`, and `lines[].quantity`; specify types, requiredness, validation, and units.
3. Provide one valid JSON sample and at least three invalid JSON samples: malformed UUID, empty list, negative quantity.
4. Document transaction guarantees: event created in the order-persistence use case; listener runs after commit and may be re-executed.
5. Propose an idempotency key for `inventory`, protected by appropriate storage rules; describe handling for late events.
6. Suppose you want to add `deliveryAddress`: determine whether the event truly needs this field, its personal-data impact, and Java record compatibility.
7. Write unit tests for payload validation, publisher/rollback/listener tests, and verify `ApplicationModules.of(ShopApplication.class).verify()`.
8. Create a short review checklist specifying who must approve contract changes.

**Additional analysis scenario:** A developer changes the meaning of `OrderSubmitted` from "accepted" to "stock reserved," while keeping the Java type and fields unchanged. Does this change break the contract?

**Suggested answer:** Yes. That is a **semantic** change, causing `inventory` consumers to reserve stock redundantly or `notification` consumers to send misleading notices. Publish an accurately named event—such as `OrderConfirmed` if the business state is genuinely confirmed—and run a tested transition rather than silently changing semantics.

### Self-Evaluation Criteria

- Readers know precisely **when** the event exists and **what** is not guaranteed.
- Constructor validation and business tests can be written directly from the documentation.
- Time units, timestamp formats, and event identity are described unambiguously.
- Duplicate listener deliveries cause no duplicate side effects; technical errors and business rejections have distinct handling paths.
- Every field or semantic change is evaluated across Java consumers, persisted event data, and any external consumers.
- Documentation specifies the owning module, public API, test locations, and observability data for recovery.

## 15. Key Takeaways

Documenting an event contract means **describing verifiable business and technical commitments**, covering event name and meaning, owner, publishing conditions, payload, transactions, delivery, deduplication, failures, versioning, and examples. Java records and JSON represent only part of that commitment.

In Spring Modulith, exposing clear contracts frees publishers from knowing listeners, preserves module boundaries, and allows consumers to react independently. After-commit listeners, the Event Publication Registry, and retries are reliable only when all parties accurately understand event timing, reprocessing possibilities, and idempotency responsibilities. When documentation, source code, and tests are maintained together, events can evolve across many changes while preserving consistent business meaning.
