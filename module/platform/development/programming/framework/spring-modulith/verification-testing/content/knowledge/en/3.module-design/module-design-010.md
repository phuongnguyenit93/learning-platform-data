# Module Relationships and Bounded Contexts

An e-commerce system may have `catalog`, `ordering`, `inventory`, `billing`, and `shipping` modules. The same word **"product"** sometimes means different things in each place: catalog manages sales information, inventory manages shippable units, and ordering stores **a product snapshot at the time of purchase**. If modules share a global `ProductEntity`, changes in catalog ripple into inventory and ordering, even though their business decisions differ.

A **bounded context** in Domain-Driven Design (DDD) identifies **the boundary within which a domain model and business language have consistent meaning**. Spring Modulith's **application module** is a **structural boundary in source code** where we can publish APIs and verify dependencies. The two concepts are closely related, yet **not identical** and do not automatically map one-to-one in every project.

This lesson belongs to the **Module Design** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will translate bounded-context understanding into package rules, public interfaces, `allowedDependencies`, and `ApplicationModules.verify()`, then pair them with `@ApplicationModuleTest`, event, database, and integration tests and CI quality gates to protect both code boundaries and business commitments.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **subdomain**, **bounded context**, **application module**, and **microservice**.
2. Explain why a term or entity can carry different meanings across two bounded contexts.
3. Choose how to map bounded contexts to application modules based on real scale and responsibilities.
4. Read a **context map** and distinguish business collaboration relationships from source-code dependency directions.
5. Design a Published Language, Open Host Service, or Anti-Corruption Layer to avoid leaking one context's model into another.
6. Express boundaries using API packages, `@NamedInterface`, and `allowedDependencies`, then verify them with `ApplicationModules.verify()`.
7. Choose module, event, database, and integration tests to protect rules that structural checks cannot prove alone.

## 2. What Does a Bounded Context Actually Bound?

In DDD, a **bounded context (BC)** is the scope within which terms, rules, and domain models share a single consistent meaning. It often aligns with a slice of responsibility and a group of domain stakeholders, yet it is not defined merely by department names or org charts.

Example with the same term `Order`:

| Context | What does `Order` mean? | Core states / rules |
| --- | --- | --- |
| `ordering` | Recorded purchase request with line items and locked prices | Can it be canceled, edited, or confirmed? |
| `fulfillment` | Packing and delivery completion work | Has stock been allocated and handed to the carrier? |
| `billing` | Reference for reconciling amounts to collect or refund | Which charges were processed, which requests are duplicates? |

Contexts may use the same `orderId` to correlate, yet **do not need to share a single `Order` class**. Inside `billing`, an `OrderPaymentReference` or `PayableOrder` may fit better than `ordering.internal.OrderEntity`.

### 2.1. Ubiquitous Language Is Scoped

*Ubiquitous Language* is the shared language between domain experts and developers **inside one bounded context**. "Reserve" in `inventory` may mean a time-bounded hold; in `ordering`, "placed" may mean the order was accepted and durably saved. These two states need not happen simultaneously.

When a meeting includes sentences like "confirmed, yet not confirmed in the warehouse's sense", that signals a need to clarify **semantic boundaries** and language. Never try to resolve it merely by adding a `GlobalStatus` enum with dozens of values spanning the whole system.

### 2.2. A Subdomain Is Not a Bounded Context

A **subdomain** describes part of the business problem space: e.g., sales, pricing, warehouse operations, or payments. A bounded context is **the boundary of a model built to solve that problem**. One subdomain may be supported by multiple contexts, or one context may handle related parts of multiple subdomains, depending on history and design.

Subdomain classifications—*core*, *supporting*, *generic*—help prioritize investment: areas creating competitive advantage deserve deep modeling; supporting capabilities can use simpler solutions. They **do not** directly dictate package counts or Spring Modulith configuration.

### 2.3. Bounded Context Does Not Mean Every Context Must Be a Network Service

A bounded context is a **semantic and ownership boundary**. It can be deployed inside one Java process, in a modular monolith, or in a distributed system. Splitting a context into a microservice is a deployment decision carrying operational overhead, distributed data complexity, and network communication.

Spring Modulith is particularly useful when you want to **preserve that separation inside one co-deployed application**: each application module has its API and internals, invalid dependencies are caught in tests, yet the entire application can still run inside one Spring Boot process.

## 3. How Are Application Modules and Bounded Contexts Similar and Different?

| Perspective | Bounded context (DDD) | Application module (Spring Modulith) |
| --- | --- | --- |
| Purpose | Keep models, vocabulary, and business decisions consistent | Organize source code, publish APIs, and restrict dependencies |
| How it is identified | Business analysis, ownership, models, and inter-context relationships | Spring Modulith module detection rules and configuration |
| Visible boundary | Language, events, contracts, and data ownership | Packages/modules, public types, named interfaces, dependency graph |
| Protection mechanism | Context map, domain reviews, contract and business tests | `ApplicationModules.verify()`, `@ApplicationModuleTest`, supporting tests |
| Must be a separate process? | No | No |
| Automatically detects semantic misuse? | Needs humans and dedicated tests | No; verifies primarily structural relationships |

Never claim `@ApplicationModule` **creates** a bounded context. An annotation is only part of representing a module; if all modules still edit the same table and share one entity model, bounded contexts are not yet genuinely protected.

### 3.1. Common Mapping: One Context, One Application Module

For a medium-sized application, picking one application module per bounded context is an **accessible starting point**:

```text
com.example.commerce/
├── CommerceApplication.java
├── catalog/       # Catalog BC
├── ordering/      # Ordering BC
├── inventory/     # Inventory BC
├── billing/       # Billing BC
└── shipping/      # Shipping BC
```

Each module controls its own model and database logic; outsiders interact only through published APIs or events. This approach makes the context map align closely with the dependency graph, yet **the two diagrams still answer different questions**.

### 3.2. One Bounded Context Can Contain Multiple Modules

A large context, such as `fulfillment`, can have multiple internal functional groups like packing planning, warehouse allocation, and carrier dispatch. If they share one language and semantic boundary, you do not automatically have to call each group an independent bounded context.

They can be organized as **internal packages** inside one `fulfillment` application module, or designed as **multiple application modules** inside the same bounded context when finer-grained dependency limits are desired. When using multiple application modules, explain both layers: which module may call which, and which shared business context they belong to. Nested module detection depends on Spring Modulith configuration; never assume a subfolder automatically becomes a peer application module.

### 3.3. One Module Containing Multiple Contexts Is a Warning Sign

A `commerce` module handling promotion formulas, inventory writes, payment reconciliation, and order placement likely reflects an **overly broad technical boundary**. It causes changes across different specialties to collide and obscures who owns each invariant.

Still, in a small system or during transition, a large package might temporarily hold multiple models. Explicitly record what needs separating, prioritizing areas with **conflicting semantics, separate lifecycles, or cross-written data**. Never split mechanically merely to match context names on a diagram.

## 4. Example: One "Product", Three Different Models

Consider a commerce app with these contexts:

- **Catalog:** manages SKU, display name, sales status, list price.
- **Inventory:** manages stock units, available quantity, stock reservations.
- **Ordering:** manages order lines, locked prices, order placement/cancellation lifecycle.

Using one system-wide `ProductEntity` merges marketing, stock, and order-line columns into one model. A JPA mapping change in catalog can break inventory code; a list-price update can accidentally alter the meaning of historical orders.

### 4.1. Distinguishing Owned Types

| Context | Illustrative internal type | Data it owns | Why not share one single class? |
| --- | --- | --- | --- |
| `catalog` | `Product` | Name, sellability rules, list price | Marketing info and separate lifecycle |
| `inventory` | `StockItem`, `Reservation` | Available quantity, stock holds/releases | Concurrency invariants, independent of catalog mapping |
| `ordering` | `OrderLine` | Referenced SKU, locked name and price | Past orders must not change when catalog changes |

**Sharing an identifier** like `sku` does not mean sharing aggregates, repositories, or update authority. `inventory` may need to recognize valid SKUs without importing `catalog.internal.ProductEntity`. `ordering` can store `sku`, `displayName`, and `priceAtPurchase` as a snapshot it owns itself.

### 4.2. Necessary Communication Boundaries

```mermaid
flowchart LR
    O["Ordering BC<br/>Order / OrderLine"]
    C["Catalog BC<br/>Product / Offer"]
    I["Inventory BC<br/>Stock / Reservation"]
    B["Billing BC<br/>Payment"]
    O -->|"looks up sellable product"| C
    O -->|"requests stock reservation"| I
    B -->|"references order event"| O
```

The diagram shows **source-code dependencies toward contracts**: `ordering` references APIs of catalog and inventory; `billing` references ordering's public event type. For **runtime events**, the `OrderPlaced` notification flows from ordering to billing, meaning information flow runs opposite to the event-type import direction.

No shared `GlobalOrderAndProduct` class across all contexts is needed. The **exchange contract** itself is where their separate models meet.

## 5. Context Map: Relationships Between Bounded Contexts

DDD uses a **context map** to describe contexts and how they collaborate, including organizational relationships, contract influence, and integration mechanisms. A good context map is more than a function-call graph.

### 5.1. Common Relationship Patterns

| Pattern in DDD | Meaning | Example and implementation impact |
| --- | --- | --- |
| **Customer–Supplier** | Provider context actively accommodates a consumer context's needs | `inventory` supplies a reservation API to `ordering`; teams coordinate contract versions |
| **Open Host Service** | Context exposes an intentional integration interface for multiple consumers | `catalog` publishes `CatalogOffers` rather than each caller reading its repository |
| **Published Language** | Parties agree on a clear, stable interchange representation | `ProductOffer`, `OrderPlaced`, or event schemas with public meaning |
| **Anti-Corruption Layer (ACL)** | Consumer translates the external model into its own language | `ordering` maps `CatalogOffer` into `OrderLine` data |
| **Conformist** | Consumer adopts the provider's model when unable to influence it | Legacy system integration; understand coupling cost and often wrap with an adapter |
| **Shared Kernel** | Two contexts intentionally share a small model subset under shared change control | Foundational value objects, with strict ownership governance |
| **Partnership** | Two teams coordinate deeply, planning and evolving together | Two capabilities forced to align releases/contracts under a unified schedule |
| **Separate Ways** | Avoid unnecessary integration | Two contexts with similar-looking data but no real exchange use case |

Not every project needs all of these patterns. Relationship patterns help teams **express trade-offs and costs**, rather than serving as a Spring Modulith annotation checklist. For instance, `@NamedInterface` exposes a Java package; it does not turn a contract into a good *Published Language* if the payload is still a JPA entity.

### 5.2. Upstream/Downstream Must Tie to Specific Contracts

In a Customer–Supplier relationship, one context typically **provides** a model/interface (upstream) and the other **consumes** it (downstream). For example, in the product-lookup contract, catalog provides `ProductOffer` and ordering consumes it. For another contract, a context can switch roles.

Do not assume upstream/downstream always matches **runtime call direction**, or that the same team is always upstream for everything. Specify the **exact contract** and **which model is the source of truth**.

### 5.3. Context Maps and Dependency Graphs Answer Different Questions

**Context map:** Who owns the meaning of `ProductOffer`, who has authority to change the schema, and how do teams negotiate contracts?

**Dependency graph:** Which application modules and named interfaces do bytecode/Java types in `ordering` reference, and do they introduce cycles or `internal` access?

The desired outcome is for both diagrams to **align**, yet never treat an `ApplicationModules` graph as automatic proof that every DDD semantic and organizational relationship is healthy.

## 6. Designing Cross-Context Contracts: Translate, Do Not Export Entities

A public contract should express **sufficient data and behavior for the relationship**, without forcing consumers to understand the provider's entire model.

### 6.1. Catalog Exposes a Small Interchange Language

Structure:

```text
com/example/commerce/
├── CommerceApplication.java
├── catalog/
│   ├── package-info.java
│   ├── offers/
│   │   ├── package-info.java           # @NamedInterface("offers")
│   │   ├── CatalogOffers.java
│   │   └── ProductOffer.java
│   └── internal/
│       ├── CatalogOfferService.java
│       ├── Product.java
│       └── ProductRepository.java
├── inventory/
│   ├── package-info.java
│   ├── reservations/
│   │   ├── package-info.java           # @NamedInterface("reservations")
│   │   ├── InventoryReservations.java
│   │   ├── ReserveStock.java
│   │   └── ReservationReceipt.java
│   └── internal/
│       ├── StockReservationService.java
│       └── StockRepository.java
├── ordering/
│   ├── package-info.java
│   ├── OrderingOperations.java
│   ├── events/
│   │   ├── package-info.java           # @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── PlaceOrderService.java
│       ├── CatalogOfferTranslator.java
│       ├── Order.java
│       └── OrderRepository.java
└── billing/
    ├── package-info.java
    └── internal/OrderPlacedListener.java
```

`catalog`, `inventory`, `ordering`, and `billing` are direct sub-packages of the package containing `CommerceApplication`, matching standard application module detection. `internal` packages hold each context's implementation, not cross-context API surfaces.

Named interface definitions:

```java
// catalog/offers/package-info.java
@org.springframework.modulith.NamedInterface("offers")
package com.example.commerce.catalog.offers;
```

```java
// catalog/offers/ProductOffer.java
package com.example.commerce.catalog.offers;

import java.math.BigDecimal;
import java.util.Currency;

public record ProductOffer(
    String sku,
    String displayName,
    BigDecimal listPrice,
    Currency currency,
    boolean sellable
) {}
```

```java
// catalog/offers/CatalogOffers.java
package com.example.commerce.catalog.offers;

import java.util.Optional;

public interface CatalogOffers {
    Optional<ProductOffer> findBySku(String sku);
}
```

These records/interfaces contain no `ProductEntity`, JPA annotations, table names, or `JpaRepository`. They are **interchange contracts**, not duplicates of catalog's entire domain. Consumers must clearly know the rules: `Optional.empty()` corresponds to a nonexistent SKU; `sellable=false` corresponds to an existing product that cannot be sold.

In a real commerce app, order-time pricing may require `PriceQuote`, validity expiration, taxes, promotions, or price locking. Design a dedicated quote API or `pricing` context depending on responsibility. **Never treat `listPrice` automatically as a valid finalized transaction price.**

### 6.2. Inventory Exposes Behavior, Not Internal State

```java
// inventory/reservations/package-info.java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.commerce.inventory.reservations;
```

```java
// inventory/reservations/ReserveStock.java
package com.example.commerce.inventory.reservations;

public record ReserveStock(String sku, int quantity) {
    public ReserveStock {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid stock reservation request");
        }
    }
}
```

```java
// inventory/reservations/ReservationReceipt.java
package com.example.commerce.inventory.reservations;

import java.util.UUID;

public record ReservationReceipt(UUID reservationId) {}
```

```java
// inventory/reservations/InventoryReservations.java
package com.example.commerce.inventory.reservations;

public interface InventoryReservations {
    ReservationReceipt reserve(ReserveStock command);
}
```

`inventory` owns transactions, locks/conditional updates, and anti-over-reservation rules. Returning `ReservationReceipt` avoids handing `StockEntity` to `ordering`. A production API must also define out-of-stock behavior, expiration, release, idempotency keys on retries, and result semantics after failures; these snippets illustrate contract boundaries only.

### 6.3. Ordering Uses an Anti-Corruption Layer to Keep Its Own Model

Place a translator/adapter on the **consumer side** when the goal is shielding ordering's domain from catalog's language:

```java
// ordering/internal/CatalogOfferTranslator.java
package com.example.commerce.ordering.internal;

import com.example.commerce.catalog.offers.ProductOffer;
import java.math.BigDecimal;
import java.util.Currency;

final class CatalogOfferTranslator {

    OrderLineDraft toOrderLine(ProductOffer offer, int quantity) {
        if (!offer.sellable()) {
            throw new IllegalStateException("Product cannot be ordered");
        }
        return new OrderLineDraft(
            offer.sku(), offer.displayName(),
            offer.listPrice(), offer.currency(), quantity
        );
    }

    record OrderLineDraft(
        String sku, String name,
        BigDecimal agreedUnitPrice, Currency currency,
        int quantity
    ) {}
}
```

`OrderLineDraft` is **ordering's internal model**, not a catalog type forcing ordering's entire lifecycle. In a real system, the name `agreedUnitPrice` fits only when the workflow has an explicit price-locking policy; the translator might need a **confirmed price quote** instead of `listPrice`. Those details belong to the concrete system's contract logic.

`PlaceOrderService` can consume the contracts:

```java
// ordering/internal/PlaceOrderService.java
package com.example.commerce.ordering.internal;

import com.example.commerce.catalog.offers.CatalogOffers;
import com.example.commerce.inventory.reservations.InventoryReservations;
import com.example.commerce.inventory.reservations.ReserveStock;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {
    private final CatalogOffers catalog;
    private final InventoryReservations inventory;
    private final CatalogOfferTranslator translator = new CatalogOfferTranslator();

    PlaceOrderService(CatalogOffers catalog, InventoryReservations inventory) {
        this.catalog = catalog;
        this.inventory = inventory;
    }

    void place(String sku, int quantity) {
        var offer = catalog.findBySku(sku)
            .orElseThrow(() -> new IllegalArgumentException("SKU does not exist"));
        var line = translator.toOrderLine(offer, quantity);
        var reservation = inventory.reserve(new ReserveStock(sku, quantity));

        // ordering saves the order itself with line and reservation.reservationId().
        // Price locking, transactions, errors, and events must be implemented separately.
    }
}
```

This is **code illustrating responsibility separation**, not a runnable standalone use case: aggregates, repositories, price validation, error handling, and transaction conditions are omitted. The architectural gain is that `ordering` does **not** import `catalog.internal.Product`, `catalog.internal.ProductRepository`, or `inventory.internal.StockRepository`.

**An ACL does not have to be a class named `AntiCorruptionLayer`.** It is a translation responsibility at the boundary: a small mapper, facade, or complex adapter depending on how much two models diverge. Do not build empty wrapper classes for every DTO if both sides share a stable contract with no semantic differences to shield.

## 7. Expressing Boundaries in Spring Modulith

Defining a context map tells us **which relationships make sense**; Spring Modulith turns that decision into **an executable dependency policy**.

### 7.1. Target Modules Expose Required Interfaces

On `catalog` and `inventory`, we annotated:

```java
@org.springframework.modulith.NamedInterface("offers")
package com.example.commerce.catalog.offers;
```

```java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.commerce.inventory.reservations;
```

For default `CLOSED` application modules, the **root-package** API is the default public slice; sub-packages like `offers` and `reservations` must be intentionally exposed. Having a `public` modifier on a class inside `internal` does not make it a valid closed-module API.

### 7.2. Source Modules Constrain Dependencies

In `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog::offers",
        "inventory::reservations"
    }
)
package com.example.commerce.ordering;
```

The identifier `"catalog::offers"` means **application module `catalog` + named interface `offers`**, not a Java package or class name. Thus `ordering` can import `CatalogOffers`, yet cannot access `catalog.internal.ProductRepository` or another unapproved named interface under this policy.

### 7.3. Publishing Events from Ordering to Billing

In `ordering/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.commerce.ordering.events;
```

```java
// ordering/events/OrderPlaced.java
package com.example.commerce.ordering.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

And in `billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "ordering::events"
)
package com.example.commerce.billing;
```

The listener can receive the event using a public type:

```java
// billing/internal/OrderPlacedListener.java
package com.example.commerce.billing.internal;

import com.example.commerce.ordering.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Billing decides how to initiate/reconcile the payment request.
        // Ensure idempotency by orderId and real policy.
    }
}
```

This is a **listener skeleton**, containing no real payment handling and no retry or idempotency tests yet. Event publication, transaction, and retry configurations must be verified against your application's Spring Modulith version/dependencies.

**Source-code dependency direction:** `billing → ordering::events`, because the listener imports `OrderPlaced`. **Runtime notification direction:** the event is published in `ordering` and delivered to `billing`'s listener. Keep these two directions distinct to avoid accidentally creating `ordering → billing → ordering`.

### 7.4. Do Not Abuse `OPEN` Modules to Mask Mixed Contexts

Switching `catalog` to `OPEN` relaxes encapsulation checks at the application-module level, yet **does not solve** `ordering` needing to understand `ProductEntity` or multiple contexts writing to the same table. In legacy systems, `OPEN` can be used **temporarily** under a migration plan; it does not replace a context map, Published Language, or ACL.

## 8. Interface Surface Matrix Between Contexts

A pragmatic practice is documenting **published model**, **consumer model**, and **who translates**:

| Provider context | Public contract | Consumer context | Consumer model | Who translates? |
| --- | --- | --- | --- | --- |
| Catalog | `ProductOffer` via `catalog::offers` | Ordering | `OrderLine` and locked price | Ordering's adapter/translator |
| Inventory | `ReservationReceipt` via `inventory::reservations` | Ordering | Reservation link on order | Ordering interprets receipt without editing stock |
| Ordering | `OrderPlaced` via `ordering::events` | Billing | Payment/reconciliation request | Billing's listener/service |
| Ordering | `OrderPlaced` or suitable event | Shipping | Shipment preparation request | Shipping decides its own workflow |

Never pass `OrderEntity` to `billing` to read private fields; never let `ordering` write to the `stock` table directly to "save an API call". A small, well-guarded contract is usually far cheaper than cross-context coupling to internal schemas.

### 8.1. Dependency Classification Table

| Dependency | Accepted in sample design? | Reason |
| --- | --- | --- |
| `ordering → catalog::offers` | **Yes** | Published lookup contract matching order placement need |
| `ordering → inventory::reservations` | **Yes** | Inventory owns stock reservation rules |
| `billing → ordering::events` | **Yes** | Consumes published event |
| `ordering → catalog.internal.ProductRepository` | **No** | Intrudes on another context's model/persistence |
| `ordering → inventory.internal.StockEntity` | **No** | Mixes update authority and invariants |
| `ordering → billing.internal.PaymentService` | **No in sample graph** | Internal access; risks cycle with `billing → ordering` |
| `billing` runs SQL directly reading `ordering.orders` | **No under ownership rules here** | Hidden data dependency not necessarily caught by `verify()` |

Another system might require `ordering` to call a public `billing` API synchronously to authorize before placing an order. In that case, **redesign the edges** to prevent cycles and define contracts and commitment points; never reject it mechanically just because this sample table lacks that edge.

## 9. Data, Transactions, and Consistency Across Bounded Contexts

**Separating models does not automatically separate databases.** A modular monolith can share one physical datasource while still maintaining **logical ownership** over data.

### 9.1. Ownership and Snapshots

`catalog` owns current list prices. `ordering` owns locked prices on order lines. If catalog changes a price after an order is confirmed, ordering retains its snapshot to preserve historical truth. Two contexts storing a price at different points in time is not automatically bad duplication; it can represent two distinct **business meanings**.

Conversely, two modules directly running `UPDATE stock` or mutating the same order-status column can break invariants. Assign one owner for writes, or design a clear synchronization/orchestration flow.

### 9.2. Synchronous or Asynchronous?

| Need | Common choice | What must be verified |
| --- | --- | --- |
| Placing an order is valid only once stock is reserved | Synchronous command `InventoryReservations.reserve(...)` | Out-of-stock errors, race conditions, rollback/compensation |
| Payment starts after an order is confirmed | Event `OrderPlaced` | Event payload, reprocessing, ordering, retries |
| Billing needs order details for reconciliation | Query API or owned read model | Data freshness, access rights, contract compatibility |
| Shipping tracks its own fulfillment progress | Shipping's business events/commands | Commitment point, intermediate states, idempotency |

`@Transactional` against a shared datasource can coordinate some cross-module operations within one transaction if every component genuinely participates in it. **Do not generalize** this to HTTP calls, brokers, or independent datasources. Where eventual consistency is needed, design intermediate states, retries, compensation, and failure observability.

### 9.3. Events Are Business Contracts, Not Entity Serialization

Avoid event types like:

```java
// Anti-pattern: event leaks JPA entity and entire internal model.
public record OrderPlaced(OrderEntity order) {}
```

Replace them with public facts sufficient for consumers to react. If billing needs the locked total amount, add a contract fitting billing semantics with clear versioning/schema and ownership; never pass the whole entity "for convenience".

Events can be reprocessed or fail depending on publication and listener configuration. `@NamedInterface` only publishes **referenceable types**; it does not guarantee *exactly-once* delivery or fix async handling errors.

## 10. Verifying Source-Code Boundaries with `ApplicationModules`

To turn package/module-graph policies into a repeatable quality gate, add a JUnit 5 test:

```java
// src/test/java/com/example/commerce/ModularityTests.java
package com.example.commerce;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void modulesRespectBoundedContextContracts() {
        ApplicationModules.of(CommerceApplication.class).verify();
    }
}
```

In the standard closed application module model, `verify()` detects architectural violations such as:

1. **Cyclic dependencies** between application modules.
2. **Access to internals** of another module instead of published API surfaces.
3. **Dependencies exceeding `allowedDependencies`** when the source module declares limits.

### 10.1. Trying an Invalid Dependency

For example, in `ordering`:

```java
package com.example.commerce.ordering.internal;

import com.example.commerce.catalog.internal.ProductRepository;

class WrongOrderingDependency {
    private final ProductRepository products;

    WrongOrderingDependency(ProductRepository products) {
        this.products = products;
    }
}
```

If `ProductRepository` has Java modifiers permitting import, the code may **compile** yet still **violate boundaries** because `ordering` reached into `catalog`'s internals. Creating an actual field/constructor establishes a reliable type dependency for the checker; an unused import alone may produce no bytecode dependency.

Fix it by having `ordering` depend on `CatalogOffers` and letting catalog access its repository itself. **Never** open `catalog.internal` into an API or mark the module `OPEN` merely to make the error disappear.

### 10.2. Is a Green `verify()` Enough to Confirm Bounded Contexts Are Right?

**No.** The tool does not automatically know that "list price" and "locked price" must be distinct models, or that an `OrderEntity` is used with conflicting meanings across two contexts. It also does not catch every raw SQL string reading/writing another context's tables, HTTP calls, JSON data leaks, or transaction handling bugs.

**Two evaluation layers** are needed:

- **Semantic evaluation:** domain experts and engineering agree on names, ownership, invariants, context map, and contract promises.
- **Execution evaluation:** Spring Modulith verifies dependencies, while module and integration tests verify runtime behavior.

Using `verify()` to block `ordering → catalog.internal` is right; treating it as proof that the entire DDD design is automatically sound goes too far.

## 11. Testing the Application Along Bounded Context Boundaries

### 11.1. `@ApplicationModuleTest` in the Owning Context

Example testing catalog's contract within module scope:

```java
// src/test/java/com/example/commerce/catalog/CatalogModuleTests.java
package com.example.commerce.catalog;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.commerce.catalog.offers.CatalogOffers;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class CatalogModuleTests {

    @Autowired CatalogOffers catalog;

    @Test
    void unknownSkuProducesNoOffer() {
        // Fixture must ensure SKU-NOT-FOUND is absent from test data.
        assertThat(catalog.findBySku("SKU-NOT-FOUND")).isEmpty();
    }
}
```

This is a **structural example with an assertion**; adapters, repositories, datasource, and fixtures must be implemented and configured before running. Follow-up critical tests include an existing product with `sellable=false`, accurate price/currency data, and confirming persistence-mapping edits do not alter the committed contract.

### 11.2. Testing Ordering with Direct Dependencies

```java
// src/test/java/com/example/commerce/ordering/OrderingModuleTests.java
package com.example.commerce.ordering;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingModuleTests {

    @Test
    void orderingUsesPublishedCatalogAndInventoryContracts() {
        // Arrange: product, stock, and order fixtures.
        // Act: invoke OrderingOperations via published API.
        // Assert: order saves snapshot accurately, stock is reserved, and errors are handled.
    }
}
```

`DIRECT_DEPENDENCIES` can start the module under test together with its direct dependency modules; `STANDALONE` fits isolated testing with test doubles, while `ALL_DEPENDENCIES` supports integration tests needing transitive dependencies. A test body containing only comments above is a **configuration skeleton**, not a completed behavioral test.

A well-designed bounded context usually lets you test a capability without loading every persistence/domain detail of other contexts, unless the test **intentionally** tests integration contracts between them.

### 11.3. Testing the Anti-Corruption Layer

Because ordering translates `ProductOffer` into `OrderLineDraft`, test the semantics:

- SKU and display name are copied accurately at order time.
- Price, currency, and price-locking rules apply properly without mutating retroactively when catalog changes later.
- Unsellable products are never turned into valid order lines.
- A new field on catalog's DTO does not cause ordering to accidentally depend on unneeded details.

When catalog changes ORMs, these tests confirm the semantic boundary remains stable. When catalog **changes the meaning** of `sellable` or `listPrice`, that is a contract change requiring coordinated review and consumer tests, not merely an adapter refactor.

### 11.4. Database and Event Testing

| Contract / invariant | Owner | Required tests |
| --- | --- | --- |
| Never reserve over available stock | Inventory | Two requests reserving the last stock concurrently; proper locking/transactions |
| Order price does not change with new catalog price | Ordering | Save order, update catalog price, reload order verifying snapshot holds |
| `OrderPlaced` event reflects an accepted order | Ordering | Valid payload, and no confirmation event emitted when use case rolls back |
| Never charge twice on duplicate event | Billing | Process same `orderId`/event ID repeatedly; only one side effect |
| Cross-context schema/DTO compatibility | Provider + consumer | Contract and integration tests including failure scenarios |

If contexts share a datasource, transaction tests must verify **real data changes** and real rollbacks. If integrating via brokers or external systems, test retries, replay, dropped connections, and idempotency. **`ApplicationModules.verify()` cannot replace these tests.**

## 12. Roadmap from Shared Models to Clear Bounded Contexts

Many legacy systems have `com.example.common.ProductEntity`, `OrderEntity`, and `GlobalService` used everywhere. Migrate incrementally to reduce regression risk.

### Step 1 — Detect Semantic Conflicts

Interview domain experts and inspect use cases: does "product" mean different things across catalog, inventory, and ordering? What does "confirmed" confirm? Who is accountable for updating rules and handling broken invariants?

Write a table: **term → meaning in context → owned data → permitted decisions**.

### Step 2 — Draw a Context Map Based on Real Contracts

Document providers, consumers, relationship patterns (e.g., Customer–Supplier or ACL), channels, contract-change conditions, and error-handling duties. An event named `OrderPlaced` must carry clear business meaning, not merely notify "entity was saved".

### Step 3 — Separate Internal Models

Let `catalog` own product entities; `inventory` own stock/reservations; `ordering` own orders/order lines. You can keep the same physical database initially, yet other modules **must not read/write internal tables directly** without an explicitly designed policy.

### Step 4 — Define Published Language and ACLs

Create meaningful APIs/DTOs for relationships, such as `catalog::offers` and `inventory::reservations`. Consumers translate from contracts into internal models instead of holding entities from other contexts. Pay close attention to error contracts, null/empty semantics, currencies, data-locking points, and repeated calls.

### Step 5 — Migrate Callers Vertical Slice by Vertical Slice

Gradually move callers off cross-context `common` or `internal` classes. For each slice, write before/after behavioral tests and check related database/transaction behavior. If architectural debt remains in a brownfield app, list imports slated for removal and exit criteria to return modules to `CLOSED`.

### Step 6 — Lock Dependency Constraints and Enforce in CI

Add `@NamedInterface`, `allowedDependencies`, `ApplicationModules.verify()`, and module/integration tests. Do not consider merely moving packages done if multiple contexts still write to the same table or an unowned `GlobalOrderStatus` model remains.

## 13. Quality Gates to Keep Context Maps and Code Aligned

| Protection layer | What does it prove? | Example regression to block |
| --- | --- | --- |
| **Context map review** | Meanings, owners, and provider/consumer ties are clearly documented | Placing refund rules in Ordering when Billing is the owner |
| **`ApplicationModules.verify()`** | No cycles, no internal imports, no exceeding declared dependencies | Ordering imports `catalog.internal.ProductRepository` |
| **API / ACL review** | No leaked internal models or conflicting semantics | Public DTO returns JPA entity or ambiguous status |
| **`@ApplicationModuleTest`** | Module behavior through published contracts | `CatalogOffers` returns wrong sellable status |
| **Database / concurrency tests** | Transactions and invariants hold at the right owner | Two orders reserve past the final unit of stock |
| **Event / integration tests** | Payloads, transactions, retries, and consumer idempotency hold | Duplicate event charges twice |
| **CI** | Mandatory checks execute before merge | Pull request reintroduces invalid dependency yet passes pipeline |

For instance, a Maven project can run `./mvnw -B test` to execute JUnit, including `ModularityTests`, when properly configured; Gradle projects use the matching test task. Suites needing real databases/brokers can sit in separate stages. What matters is that **boundary tests actually run and can fail the pipeline**.

### 13.1. What Should Be Reviewed on Every Cross-Context API Change?

1. Does the new type belong to the **published language** or drag an internal model outward?
2. Which party owns the semantics and has authority to alter fields/enums?
3. Which consumers depend on the contract, including via JSON/event schemas?
4. Does changing the data alter historical meaning or business lock-in timing?
5. Are versioning, a compatibility phase, migrations, or consumer contract tests required?
6. Is the new dependency edge permitted by `allowedDependencies`, and does it introduce a cycle?

Treat the context map as a **living document**: when real relationships between contexts change, update shared understanding and contracts accordingly—do not merely tweak annotations.

## 14. Common Anti-Patterns

| Anti-pattern | Problem | Correction |
| --- | --- | --- |
| **One global domain model** for products, orders, payments | Context-specific vocabulary is forced into one shape | Keep internal models per BC; exchange intentional DTOs/events |
| **One table written directly by many modules** | Invariants lose a single owner | Pick logical owner; use APIs or consistent workflows |
| **One table equals one BC** | Ignores business rules and lifecycles | Split by model/decisions, not database schema |
| **One package equals one BC** | Confuses Java structure with semantic boundaries | Analyze Ubiquitous Language, responsibilities, and context maps |
| **Every BC must be a microservice** | Adds unnecessary distributed overhead | Use a modular monolith when single-process deployment fits |
| **Putting every DTO in `shared`** | Unclear contract ownership; cascading changes | Keep contracts with providers or use a tiny governed Shared Kernel |
| **Using entities as event payloads** | Leaks persistence/lazy loading and excess fields | Immutable events carrying public business facts |
| **Switching to `OPEN` when `verify()` fails** | Legalizes internal coupling instead of fixing models | Design named interfaces/ACLs; migrate with clear criteria |
| **Forcing all communication to events** | Decisions needing immediate outcomes are awkwardly delayed | Synchronous calls when outcome is a precondition; events for reactions |
| **Assuming green `verify()` equals sound DDD** | Tool does not understand business meaning | Review semantics, API contracts, and run behavioral tests |

## 15. Practice Exercise: Context Map for a Ticket-Booking System

A ticketing application uses these terms:

- **Booking:** reserve tickets, cancel tickets, request status.
- **Seating:** selectable seats and seat holds, with a rule against holding the same seat for two buyers.
- **Pricing:** ticket prices by showtime and discount policies.
- **Payment:** payment capture and refunds, retrying when the payment gateway times out.
- **Notification:** send confirmation or cancellation notices.

The team currently uses one giant `TicketEntity` storing booking status, price, seat number, payment state, and email-sent flags. `BookingService` directly calls `SeatRepository`, `PaymentRepository`, and `EmailSender`.

### 15.1. Requirements

1. Propose bounded contexts and identify key responsibilities/rules for each context.
2. Point out **two cases of the same term carrying different meanings**, e.g., "confirmed ticket" in Booking vs. "paid ticket" in Payment.
3. Draw a context map with at least three exchange contracts and distinguish provider/downstream roles.
4. Propose a Spring Modulith layout with root-level application modules, APIs, named interfaces, and internal packages.
5. Declare `allowedDependencies` for Booking, Payment, and Notification without creating source-code cycles.
6. Propose an ACL allowing Booking to use quote results without importing `PricingEntity`.
7. Write an `ApplicationModules.verify()` test and list critical tests for seats, payments, events, and transactions.

### 15.2. One Reference Solution

You can define contexts `booking`, `seating`, `pricing`, `payment`, and `notification`, with boundaries as follows:

| Context | Owns | Proposed public contracts |
| --- | --- | --- |
| Booking | Booking/cancellation lifecycle, ticket IDs, locked ticket data | `BookingOperations`, `booking::events` |
| Seating | Seat map, availability, seat holds | `seating::reservations` |
| Pricing | List prices, promotions, contextual quotes | `pricing::quotes` |
| Payment | Payment/refund transactions, idempotency | Can consume `booking::events` or expose a command API if use cases require |
| Notification | Templates, channels, delivery status | Can simply consume `booking::events` |

Illustrative `package-info.java` files:

```java
// booking/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "seating::reservations",
        "pricing::quotes"
    }
)
package com.example.tickets.booking;
```

```java
// payment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "booking::events"
)
package com.example.tickets.payment;
```

```java
// notification/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "booking::events"
)
package com.example.tickets.notification;
```

Assume `seating.reservations`, `pricing.quotes`, and `booking.events` have matching `@NamedInterface` annotations. Under this design, Booking does not import Payment's internal services, avoiding a `booking → payment → booking` cycle.

Booking's ACL translates Pricing's `TicketQuote` into an internal `BookedTicketPrice`, keeping **the locked price, currency, and confirmation timestamp**. When Pricing updates campaigns, Booking does not recalculate prices on sold tickets. Seating owns the invariant against holding one seat for two requests; Payment is accountable for preventing duplicate payment capture records.

Architecture test:

```java
package com.example.tickets;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void boundedContextsKeepTheirDependencies() {
        ApplicationModules.of(TicketsApplication.class).verify();
    }
}
```

Supporting tests include `@ApplicationModuleTest` for booking/quoting, concurrency tests with two requests for the same seat, tests verifying locked ticket prices stay unchanged when price tables update, confirmation/cancellation event tests, and Payment listener tests for safe duplicate handling. When refunds span multiple systems, test intermediate states, retries, and compensation per real workflows.

### 15.3. Challenge Questions

- If `seating` and `booking` share the `tickets` table, are they necessarily the same bounded context? **No**; identify write ownership and data meanings, then choose appropriate storage or synchronization.
- If Pricing exposes `PriceQuote`, must Booking store that exact object forever? **No**; Booking can translate it into its own locked-price value.
- If `payment` receives `BookingConfirmed`, which module's source code depends on which module's event type? **Payment depends on Booking** when the listener imports the event.
- If `ApplicationModules.verify()` passes, can you conclude a seat can never be sold twice? **No**; database/concurrency tests are required.
- If both Booking and Seating frequently change together when adding a "change seat" feature, must both contexts merge? **Not necessarily**; this may be a legitimate cross-context use case. Weigh invariants, ownership, contracts, and coordination costs.

## 16. Checklist Before Locking Module and Bounded Context Relationships

- [ ] Each bounded context has its own documented language, model, responsibilities, and invariants.
- [ ] Subdomain, bounded context, application module, and microservice are not mechanically equated.
- [ ] Each application module has a clear place in the context map or a concrete technical rationale.
- [ ] Homonymous terms with distinct meanings are not forced into one global entity or enum.
- [ ] A context map documents providers/consumers, contracts, and how they evolve.
- [ ] Data and write decisions have clear owners; no arbitrary cross-repository access exists.
- [ ] Published Language/DTOs/events or ACLs exist when two contexts' models differ.
- [ ] Public APIs reside intentionally in the root package or named interfaces; `internal` is never exposed accidentally.
- [ ] `allowedDependencies` reflects valid source-code edges without forming dependency cycles.
- [ ] Runtime event flow is distinguished from event-type import direction.
- [ ] `ApplicationModules.verify()` is part of the CI quality gate.
- [ ] `@ApplicationModuleTest` covers behavior inside contexts and consumer contract tests exist.
- [ ] Database/concurrency tests protect invariants; event/integration tests protect payloads, transactions, retries, and idempotency.
- [ ] Context maps are reviewed periodically when semantics or ownership boundaries shift.

**Key takeaway:** **Bounded contexts define where a business model makes sense and who owns decisions; application modules define source-code boundaries that can be published and verified.** Use context maps to design relationships, use contracts/ACLs to translate models, and use Spring Modulith to catch invalid dependencies. Only by combining architectural verification with business, data, and event tests can contexts collaborate without losing their distinct responsibilities.
