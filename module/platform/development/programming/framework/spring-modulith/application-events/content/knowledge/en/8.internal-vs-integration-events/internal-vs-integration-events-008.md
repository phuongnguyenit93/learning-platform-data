# Hiding Implementation Details When Designing Internal Events and Integration Events

## 1. Why Hide Implementation Details?

In a Spring Boot application structured with **Spring Modulith**, modules like `orders`, `inventory`, and `billing` run in the same process yet hold distinct business responsibilities. Application events allow modules to react to one another's events without directly calling internal services or repositories.

Suppose `orders` publishes `OrderPlaced` so the inventory module reserves stock. Inventory only needs to know **which order was just placed** and **which line items need reserving**. It does not need to know which columns `OrderEntity` has, how `OrderJpaRepository` persists data, which enum represents order state, or the step-by-step implementation inside the ordering service.

**Hiding implementation details** means the publisher exposes a contract describing a **stable business fact**, while storage choices, algorithms, internal structures, and infrastructure remain behind the module boundary. Similarly, when sending events to another system, the integration contract should not become a mirror of Java entities or internal application events.

This is a key goal of the `SPRING_MODULITH_APPLICATION_EVENTS` learning module: reducing coupling, protecting business boundaries, and enabling controlled operation of publishers, listeners, post-commit execution, Event Publication Registry, retries, testing, and observability.

A well-designed event contract enables:

- **Independent implementation changes:** altering database tables, ORMs, or calculations in `orders` minimally impacts recipients.
- **Preventing inverted dependencies:** `inventory` does not import `orders.internal.OrderEntity` or call `orders`' repository.
- **Protecting data:** avoiding accidentally leaking sensitive attributes through events, logs, the publication registry, or message brokers.
- **Stability across independent deployments:** external systems are not locked to the monolith's Java class versions or package layouts.
- **Easier testing and recovery:** payloads carry immutable values containing enough information to verify behavior during delayed listener execution or retries.

> **Crucial boundary:** an event is a contract about *what happened*, not an interface for outsiders to control or inspect every detail of how the publisher executes business logic.

## 2. How Do Internal Events and Integration Events Differ?

In this lesson, an **internal event** is an application event emitted and consumed **inside the same Spring Boot application**, potentially across two application modules. An **integration event** is an event contract published across an **application/system** boundary for external services to receive, typically via a broker or integration channel.

| Aspect | Internal event | Integration event |
| --- | --- | --- |
| Recipients | Listeners in modules within the same application | External services/applications |
| Typical mechanism | `ApplicationEventPublisher`, `@ApplicationModuleListener` | Message broker, event bus, integration adapter |
| Boundary | Module boundary inside the monolith | Deployment, process, or organizational boundary |
| Data type | Can use Java records exposed in the module API | Payload in an agreed format and schema, e.g., JSON/Avro |
| Expected stability | Fits the application's build and change lifecycle | Typically requires compatibility across independently deployed versions |
| Exposed details | Minimal business facts for receiving modules | Minimal public facts for authorized consuming systems |
| Dependency control | `@NamedInterface`, `allowedDependencies`, `ApplicationModules.verify()` | Schema versioning, contract tests, access and compatibility policies |
| Reliability | Transactional listeners and publication registry when configured | Also requires broker/outbox delivery design, retries, idempotency, and monitoring |

The label "internal" **does not necessarily mean private within one module**. An internal application event can be exposed to other modules via an API or named interface while still not being an integration contract for external systems.

A module may also emit events used solely inside itself; those need not be exposed on the inter-module API. Visibility should reflect **who actually needs to consume the event**.

```mermaid
flowchart LR
    subgraph Shop["Spring Boot / Spring Modulith Application"]
        O["orders.internal<br/>Business logic & JPA"] -->|publish| E["orders::events<br/>OrderPlaced"]
        E -->|listener| I["inventory"]
        E -->|listener| B["billing"]
        E -->|listener| A["integration adapter"]
    end
    A -->|map to OrderCreatedV1| X["Message broker"]
    X --> C["External application"]
```

The diagram shows **two contract boundaries**: the boundary between internal modules and the boundary to external systems. Placing an adapter at the second boundary lets integration schemas evolve without forcing every internal module to change simultaneously.

## 3. Details That Should Stay Inside the Module

There is no mechanical rule that every entity field is secret. Determine **which information holds business value for recipients** and **which serves only the current implementation**.

| Detail in the publishing module | Why it should not go directly into an event | Alternative contract |
| --- | --- | --- |
| `OrderEntity`, Hibernate proxies, lazy collections | Couples recipients to ORM, data relations, and persistence context state | Immutable DTO/record with required values |
| `OrderJpaRepository` or repository methods | Exposes persistence mechanisms and breaks data ownership | Module API for valid queries or business events |
| `OrderInternalState` enum describing technical steps | Recipients must understand internal state machines; brittle on refactoring | Business events like `OrderPlaced` or standardized statuses |
| Auto-increment `@Entity` ID tied to internal tables | May vary across environments/systems and leaks table structure | Stable business ID, such as `orderId` |
| Objects with setters, mutable lists/maps | Listeners may see payloads mutate after publish or alter data for other listeners | Immutable records, defensive copies, value types |
| Stack traces, exception classes, JDBC URLs | Operational/implementation details, not business facts | Appropriate logs, tracing, metrics, and alerts |
| Tokens, passwords, unnecessary personal data | Broadens data exposure across logs, registry, and brokers | Only authorized, necessary fields, identifiers, or minimized data |
| Package names `com.example.shop.orders.internal.*` | Recipients should not depend on the publisher's directory structure | Stable API in public package or independent integration schema |

A classic scenario is the billing module wanting the finalized order total. A `totalPayable` field with `currencyCode` can be a **valid business fact** in the event. Passing the entire `OrderEntity` so billing can call `getTotal()`, however, leaks a mutable object and implementation details.

## 4. Anti-Pattern: Publishing Entities or Internal Objects Directly

Example to avoid:

```java
package com.example.shop.orders.events;

import com.example.shop.orders.internal.OrderEntity;

// Anti-pattern: event contract exposes orders' implementation entity.
public record OrderPlaced(OrderEntity order) {}
```

When inventory uses the event:

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;

class StockHandler {
    void on(OrderPlaced event) {
        OrderEntity order = event.order();
        // Reads entity or invokes mutable/lazy-loaded methods...
    }
}
```

This design suffers from several issues:

1. **Internal type leakage:** `inventory` must know `orders.internal.OrderEntity`, violating Spring Modulith boundary verification.
2. **Mutability risk:** a record only holds a `final` reference; mutating the entity elsewhere still alters what listeners read.
3. **Transaction risk:** post-commit listeners can hit detached entities or uninitialized lazy attributes.
4. **Persistence/transport risk:** JPA proxies and cyclic relations make serializing events for publication storage or brokers hard to control.
5. **Refactoring fragility:** renaming fields or splitting entities can break consumers even when the "order was placed" business fact has not changed.

Another anti-pattern is **naming fields after database columns**:

```json
{
  "tbl_order_pk": 512,
  "state_code": 4,
  "fk_customer_row": 38
}
```

This payload forces consumers to understand database schemas and know what `state_code = 4` means. A proper integration contract uses semantic identifiers and field names, such as `orderId` and `occurredAt`, with clear definitions.

## 5. Designing Internal Events Using Immutable Business Values

The `orders` module can expose a small record containing only the facts other modules genuinely need. Java 17+ example:

```java
// orders/events/OrderPlaced.java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        List<Line> lines) {

    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(lines, "lines");

        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("lines must not be empty");
        }
    }

    public record Line(String sku, int quantity) {
        public Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                    "sku and quantity must be valid");
            }
        }
    }
}
```

Contract semantics:

- `eventId` is the ID of **one event occurrence**. When reprocessing this same event, the ID must stay unchanged.
- `orderId` is the business ID of the **order**. One order may appear across multiple event types.
- `occurredAt` is when the publisher determined the event occurred, **not automatically the commit or listener receipt time**.
- `lines` is a snapshot of the ordered line items. `sku` and `quantity` must have stable business definitions.

There are no `OrderEntity`, `OrderRepository`, `databaseId`, or internal service class names. `List.copyOf` protects the list structure from caller mutations; each `Line` is also a record composed solely of immutable types. If elements were mutable objects, `List.copyOf` alone would **not suffice** for deep immutability.

### 5.1. Exposing Events via Named Interfaces

`orders.events` is a subpackage of `orders`. If other modules need to import `OrderPlaced`, expose this group of contracts:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

In `inventory`, restrict dependencies strictly to the event group:

```java
// inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.inventory;
```

Thus `inventory` may use `orders::events` while being forbidden from importing `orders.internal.OrderRepository`. `@NamedInterface` defines API scope; it **does not** turn events into messages for external systems or automatically enable retries.

### 5.2. Publisher Creates Snapshots at the Module Boundary

Instead of passing entities out, the publisher reads the required data and constructs new values:

```java
// Excerpt inside orders.internal.OrderService.
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    OrderEntity order = repository.create(command);

    var lineSnapshots = order.getLines().stream()
        .map(line -> new OrderPlaced.Line(
            line.getSku(),
            line.getQuantity()))
        .toList();

    OrderPlaced event = new OrderPlaced(
        UUID.randomUUID(),
        order.getBusinessId(),
        clock.instant(),
        lineSnapshots
    );

    events.publishEvent(event);
    return order.getBusinessId();
}
```

`OrderEntity`, `repository`, `clock`, and `events` are assumed application implementation components; the snippet focuses on **translating an entity into a snapshot**. Production code must also save the order and ensure `OrderPlaced` accurately reflects the workflow's "order placed" semantics.

Future internal changes like switching from JPA to JDBC or altering table layouts will not force listeners to change, as long as the `OrderPlaced` contract preserves its semantics.

## 6. Inter-Module Listeners Read Only the Published Contract

The inventory module can receive the event via `@ApplicationModuleListener`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderPlaced {

    private final StockReservationService reservations;

    InventoryOnOrderPlaced(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveOnce(
            event.eventId(), event.orderId(), event.lines());
    }
}
```

`StockReservationService.reserveOnce(...)` is an example **internal inventory API**. Stock reservation must be implemented with proper idempotency and transaction rules, never assuming an event is delivered only once.

In source code, only the **`inventory → orders::events`** dependency exists. The `orders` module never imports `inventory` listeners or knows `StockReservationService`. This is the difference between *publishing a business event* and *directly instructing a recipient to run a specific method*.

Spring Modulith provides `@ApplicationModuleListener` to support listeners running **post-commit, asynchronously, and in a separate transaction** when the transaction environment is configured properly. `ApplicationEventPublisher.publishEvent(...)` by itself does not turn every listener post-commit; a plain `@EventListener` runs synchronously by default. Keep the decision of *when* to handle an event separate from *hiding implementation details*.

## 7. Integration Events Should Have a Separate Schema

Another application may need to know "an order was created" to update an analytics system. Putting raw Java `OrderPlaced` or package-qualified class names like `com.example.shop.orders.events.OrderPlaced` onto a broker as a mandatory contract binds recipients to the monolith's internal model.

Instead, define an independent **integration event**, such as a payload carrying contract name `orders.created.v1`:

```json
{
  "eventId": "0cc84caf-a18e-421b-88c8-3888a6096d42",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "orderId": "70ad470e-27af-43ae-943d-9d592b45f7a9",
  "occurredAt": "2026-11-25T08:15:00Z",
  "items": [
    {"sku": "SKU-100", "quantity": 2},
    {"sku": "SKU-200", "quantity": 1}
  ]
}
```

The JSON above is an **illustrative contract**, not a mandatory standard imposed by Spring Modulith. Names like `eventType`, `schemaVersion`, and topic names are likewise decided by the integration architecture.

Crucial difference: outsiders know only **the agreed values and semantics**. Recipients do not need to know whether `OrderPlaced` is a Java record, which internal packages `orders` has, whether the DB is PostgreSQL or MySQL, or how inventory's internal listeners operate.

| Internal event | Integration event | Mapping rule |
| --- | --- | --- |
| `OrderPlaced.eventId` of type `UUID` | `eventId` as UUID string | Keep ID stable across retries of the same event |
| `OrderPlaced.orderId` of type `UUID` | `orderId` as UUID string | Preserve business identity |
| `OrderPlaced.occurredAt` of type `Instant` | `occurredAt` in ISO-8601 UTC | Preserve original business timestamp |
| `OrderPlaced.lines` | `items` with `sku` and `quantity` | Export only fields required by contract |
| No `schemaVersion` in internal record | `schemaVersion = 1` | Integration schema version has an independent lifecycle |
| Internal repositories/entities | Omitted | Never expose storage structure |

An external system may need more or fewer fields than internal consumers. That is normal: **two contracts serve two different consumer audiences**.

## 8. Adapter Translating Internal Events into Integration Events

One way to organize this is an `integration` module responsible for contract translation and broker communication. It listens to `orders::events`, maps to the external DTO, and calls an outbound messaging port.

```mermaid
flowchart LR
    O["Orders internal publisher"] --> I["OrderPlaced<br/>internal contract"]
    I --> A["Integration adapter<br/>mapping + validation"]
    A --> X["OrderCreatedV1<br/>external contract"]
    X --> M["Message broker"]
    M --> C["External consumer"]
```

Example integration DTO (class name, location, and schema are application choices):

```java
// integration/internal/OrderCreatedV1.java
package com.example.shop.integration.internal;

import java.util.List;

record OrderCreatedV1(
        String eventId,
        String eventType,
        String orderId,
        String occurredAt,
        List<ItemV1> items,
        int schemaVersion) {

    OrderCreatedV1 {
        items = List.copyOf(items);
    }

    record ItemV1(String sku, int quantity) {}
}
```

Adapter listening to the internal event:

```java
// integration/internal/OrderIntegrationRelay.java
package com.example.shop.integration.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderIntegrationRelay {

    private final OrderEventTransport transport;

    OrderIntegrationRelay(OrderEventTransport transport) {
        this.transport = transport;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        var items = event.lines().stream()
            .map(line -> new OrderCreatedV1.ItemV1(
                line.sku(), line.quantity()))
            .toList();

        var externalEvent = new OrderCreatedV1(
            event.eventId().toString(),
            "orders.created",
            event.orderId().toString(),
            event.occurredAt().toString(),
            items,
            1
        );

        transport.publish(
            "orders.created.v1",
            event.orderId().toString(),
            externalEvent
        );
    }
}
```

Example infrastructure port the adapter depends on:

```java
// integration/internal/OrderEventTransport.java
package com.example.shop.integration.internal;

interface OrderEventTransport {
    void publish(
        String destination,
        String partitionKey,
        OrderCreatedV1 event);
}
```

The application implements `OrderEventTransport` using a broker producer or appropriate event publisher. Define clearly when `publish(...)` counts as **succeeded**: the producer accepting a call does not necessarily mean the broker confirmed persisting the message. If consumers require strong consistency guarantees, design matching confirmation and retry mechanisms.

To restrict `integration` to depend only on the published internal contract, declare:

```java
// integration/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.integration;
```

Architecturally, the integration adapter is allowed to import `OrderPlaced`, yet remains barred from calling `orders.internal.OrderRepository`. From an integration standpoint, the `OrderCreatedV1` schema and broker destination live inside the adapter without leaking into `orders`.

Spring Modulith also provides **event externalization** capabilities when paired with compatible components and infrastructure. Whether using configured externalization or a custom adapter, the team must still decide schemas, routing, emission conditions, version compatibility, and reliable delivery requirements. Never assume every `ApplicationEventPublisher` automatically publishes to a broker.

## 9. Separating Change Lifecycles of Internal and Integration Contracts

Suppose `orders` refactors its entities from:

```text
OrderEntity -> List<OrderLineEntity>
```

to:

```text
OrderHeaderEntity + OrderItemEntity + PriceSnapshotEntity
```

Because the internal event already carries stable business values, this storage change may touch only the snapshot builder inside `orders`. The integration adapter and external recipients continue using the exact same schema.

Another scenario: the internal module decides to change `OrderPlaced.lines` from SKU to `productId`. The adapter may need to map back to preserve `items[].sku` on the external contract, provided valid lookup data exists and business requirements permit. **Never silently change the meaning of `sku`** or reuse the same `schemaVersion` for a breaking change.

| Change | Must the integration event change? | How to evaluate |
| --- | --- | --- |
| Renaming a repository or table | Usually no | Does not alter event meaning |
| Switching from Hibernate to JDBC | Usually no | Adapter has no ORM dependency |
| Renaming an internal service | Usually no | Outsiders cannot see internal services |
| Adding an internal accounting-only field | Not necessarily | Export only when consumers are authorized and need it |
| Changing meaning of `OrderPlaced` or `quantity` | Possibly yes | Assess business impact and compatibility |
| Removing required `orderId` from external payload | Usually breaking | Requires a new version or migration path |
| Changing timestamp format from ISO-8601 to arbitrary number | Likely breaking | Check contracts and current consumers |

A helpful rule is that **integration events belong to the integration contract**, even though source data originates from a business module. Internal code changes are not automatically a reason to change external schemas.

### 9.1. When a New Version Is Needed

Suppose the system currently publishes:

```json
{"eventType": "orders.created", "schemaVersion": 1, "orderId": "abc"}
```

A new requirement forces recipients to understand `currencyCode` and `totalPayable` with updated semantics. The team must determine whether this is a compatible addition or a breaking change. If breaking, consider `v2`, translation adapters, a parallel transition period, or a consumer upgrade policy.

You do not need to version every internal event; what must be managed is **how recipients are affected by changes**, especially when external systems deploy on separate schedules or older messages sit in backlogs.

## 10. Hiding Details Does Not Mean Ignoring Reliability

Suppose `orders` committed the order-creation transaction, yet the broker adapter hits a network error. If the design has only an untracked post-commit callback, outbound synchronization can be silently dropped.

Spring Modulith provides the **Event Publication Registry** to track publications for transactional event listeners when configured with appropriate persistent storage. The registry can help identify incomplete publications for reprocessing per policy. However:

- Publication persistence and recovery must be configured properly for your Spring Modulith version and infrastructure.
- Marking a listener complete only holds meaning if the adapter defines **outbound send success** according to required transport guarantees.
- Resending events or messages can cause **duplicate delivery** at the broker/consumer; never assume end-to-end exactly-once.
- For durability across infrastructure outages, evaluate a **transactional outbox** or suitable externalization/registry setup, inspecting failure windows between commit, message send, and completion recording.

```mermaid
sequenceDiagram
    participant O as Orders
    participant R as Publication Registry
    participant A as Integration Adapter
    participant M as Broker
    O->>O: Save order, publish OrderPlaced
    O->>R: Record publication (when configured)
    O-->>O: Commit succeeded
    R-->>A: Dispatch event post-commit
    A->>M: Send OrderCreatedV1
    alt Send succeeds per chosen guarantee
        A-->>R: Complete publication
    else Error / confirmation missing
        Note over R,A: Must inspect and reprocess publication
    end
```

The diagram depicts only **a logical flow when the registry is configured**; it does not guarantee every emitted event will automatically resend. Even when outbound messages retry, **`eventId` for the same occurrence must remain stable** so consumers can deduplicate.

### 10.1. Idempotency on Both Sides

An integration contract carrying `eventId` is helpful, yet the ID itself does not prevent duplicate side effects. For example, a consumer sends an email whenever it receives `orders.created`; if the broker redelivers the message, check `eventId` (and consumer identity) before triggering the side effect.

At the integration adapter, you may need to guard against duplicate sends or intentionally tolerate resends. At the external consumer, persist `(consumerName, eventId)` within the same state-changing transaction when possible. If business rules dictate one order produces at most one analytics record, `orderId` or a domain key adds another defense layer.

Idempotency is defined **by side effects**, not merely by the presence of a field.

## 11. Testing to Prove Implementations Are Not Leaked

The goal of hiding implementation details should be backed by boundary and contract tests, not just code-review comments.

### 11.1. Spring Modulith Boundary Verification

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifyPublishedModuleApis() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check catches the adapter or inventory module importing classes from `orders.internal`, using APIs outside `allowedDependencies`, or introducing module cycles. It does not itself verify external JSON contracts, broker delivery, or removal of sensitive data.

### 11.2. Testing Internal Contracts and Integration DTOs

Java 17+ example verifying the mapping preserves IDs and snapshots:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.example.shop.orders.events.OrderPlaced;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class EventMappingTest {

    @Test
    void internalEventContainsOnlyBusinessSnapshot() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        var lines = new java.util.ArrayList<OrderPlaced.Line>();
        lines.add(new OrderPlaced.Line("SKU-100", 2));

        var event = new OrderPlaced(
            eventId, orderId,
            Instant.parse("2026-01-01T00:00:00Z"), lines);

        lines.clear();

        assertEquals(eventId, event.eventId());
        assertEquals(orderId, event.orderId());
        assertEquals(1, event.lines().size());
        assertThrows(UnsupportedOperationException.class,
            () -> event.lines().clear());
    }
}
```

This is a unit test for the **internal payload**; real mapping tests should invoke the implemented mapper/adapter and assert exact `OrderCreatedV1` JSON/schema output—verifying `eventId` and `orderId` remain unchanged, `occurredAt` uses a consistent timestamp format, and no internal or sensitive fields appear in the JSON.

| Test category | What to prove |
| --- | --- |
| Architecture test | `inventory` and `integration` depend only on `orders::events`, never importing `orders.internal` |
| Publisher test | Event is constructed from valid business snapshots, carrying no entities/proxies |
| Listener test | `inventory` reads the event for its own logic without mutating the payload |
| Contract/serialization test | Outbound payload matches schema version and leaks no internal details |
| Compatibility test | Consumers still support old event schemas per upgrade plan |
| After-commit test | Publisher rollback produces no side effects configured to run only post-commit |
| Failure/retry test | Broker/adapter errors are detected, publications are tracked, and resends produce no duplicate effects |
| Security test | Sensitive/unauthorized data never appears in events, logs, or external messages |

When testing brokers, specifically simulate **the broker receiving the message while the adapter misses the confirmation**. That scenario can produce redeliveries even when event contents are completely immutable.

## 12. Selection Scenarios and Design Checklist

| Need | Typically suitable approach |
| --- | --- |
| An internal `orders` method must notify a component in the same module | Module-scoped internal event or direct internal call, depending on complexity |
| Inventory must react to accepted orders | Internal event `OrderPlaced` exposed via module API |
| Standalone analytics system needs new order notifications | Adapter converts `OrderPlaced` to integration event `orders.created.v1` |
| External consumer needs data as of order placement | Integration payload containing an appropriate business snapshot |
| External consumer asks for direct access to `OrderEntity` | Define the necessary API/data contract; never export internal entities |
| System needs stock-reservation result immediately to confirm order | Synchronous API or multi-step workflow with explicit states |

Before publishing an event, walk through each check:

1. **Who is the consumer?** Same-module component, another module in the monolith, or external application?
2. **What is the business fact?** The event name expresses what happened rather than service class names or implementation commands.
3. **What information is truly needed?** Select business IDs, snapshots, units, and timestamps with clear meanings.
4. **Is implementation leaking?** Strip entities, repositories, Hibernate proxies, internal enums, DB schemas, and unrelated data.
5. **Are source boundaries accurate?** Use API packages/`@NamedInterface` and verify `allowedDependencies`.
6. **Does the external contract have its own lifecycle?** Separate external DTOs, event names, schemas, and versions from Java internal events when needed.
7. **What happens on commit, failure, and retry?** Choose post-commit listeners, appropriate registry/outbox/externalization, reliable transport, and idempotency.
8. **Do tests prove it?** Test architecture, serialization, compatibility, network failures, and duplicate handling.

### Scenario Exercise

One team publishes `OrderEntity` directly to Kafka on every order placement. Another team proposes modifying the entity to add `databaseShard` and `internalFraudFlag`. Answer:

1. Why should Kafka consumers not have to receive those new fields?
2. Redesign internal `OrderPlaced` and external `orders.created.v1` with what minimal data?
3. Which fields must the adapter transform, and which fields must never be exported?
4. If the analytics system fails to receive the message after the order commits, where are observability, retries, and idempotency needed?
5. If the entity is renamed or the ORM changes, which components are allowed to change without breaking the integration contract?

**Takeaway:** Hiding implementation details means keeping events focused on **deliberately published business facts** rather than accidentally carrying code and database structures. Spring Modulith verifies boundaries between modules via public APIs and allowed dependencies; integration adapters further protect boundaries to external systems. For reliable event flows, pair these contracts with post-commit transactions, an appropriate Event Publication Registry or outbox, retries, idempotency, testing, and observability.
